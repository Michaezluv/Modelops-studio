from collections import defaultdict
from datetime import datetime, timedelta, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import get_current_user, require_project
from app.models import Deployment, ModelVersion, PredictionLog, User

router = APIRouter(prefix="/api/monitoring", tags=["monitoring"])


@router.get("/{deployment_id}")
def monitoring(deployment_id: UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    dep = db.get(Deployment, deployment_id)
    if not dep:
        raise HTTPException(status_code=404, detail="Deployment not found")
    require_project(db, user, dep.project_id)
    version = db.get(ModelVersion, dep.model_version_id)
    logs = db.query(PredictionLog).filter(PredictionLog.deployment_id == deployment_id).all()
    total = len(logs)
    errors = [log for log in logs if log.status != "ok"]
    latencies = [log.latency_ms for log in logs if log.status == "ok"]
    expected = [f["name"] for f in (version.feature_schema or {}).get("features", [])]
    missing_features = 0
    schema_changes = 0
    feature_values: dict[str, list] = defaultdict(list)
    pred_values = []
    labeled = [log for log in logs if log.label is not None]
    correct = 0
    for log in logs:
        feats = (log.input_payload or {}).get("features") or {}
        if any(c not in feats or feats.get(c) is None for c in expected):
            missing_features += 1
        extra = [k for k in feats if k not in expected]
        absent = [k for k in expected if k not in feats]
        if extra or absent:
            schema_changes += 1
        for k, v in feats.items():
            feature_values[k].append(v)
        pred = (log.prediction or {}).get("prediction")
        if pred is not None:
            pred_values.append(pred)
        if log.label is not None and str(pred) == str(log.label):
            correct += 1

    by_hour: dict[str, dict] = {}
    for log in logs:
        hour = log.created_at.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:00:00Z")
        bucket = by_hour.setdefault(hour, {"volume": 0, "errors": 0, "latency_sum": 0.0})
        bucket["volume"] += 1
        bucket["latency_sum"] += log.latency_ms
        if log.status != "ok":
            bucket["errors"] += 1
    history = [
        {
            "hour": h,
            "volume": v["volume"],
            "errors": v["errors"],
            "avg_latency_ms": v["latency_sum"] / max(v["volume"], 1),
        }
        for h, v in sorted(by_hour.items())
    ]

    feature_distributions = {}
    for name, values in feature_values.items():
        nums = []
        cats: dict[str, int] = {}
        for v in values:
            try:
                nums.append(float(v))
            except (TypeError, ValueError):
                cats[str(v)] = cats.get(str(v), 0) + 1
        if nums and not cats:
            feature_distributions[name] = {
                "type": "numeric",
                "count": len(nums),
                "mean": sum(nums) / len(nums),
                "min": min(nums),
                "max": max(nums),
            }
        else:
            feature_distributions[name] = {"type": "categorical", "counts": cats}

    pred_dist: dict[str, int] = {}
    for p in pred_values:
        pred_dist[str(p)] = pred_dist.get(str(p), 0) + 1

    measured = None
    if labeled:
        measured = {
            "kind": "measured_performance",
            "labeled_count": len(labeled),
            "accuracy": correct / len(labeled),
        }

    return {
        "deployment_id": str(dep.id),
        "model_version": version.version if version else None,
        "prediction_volume": total,
        "error_rate": (len(errors) / total) if total else 0,
        "avg_latency_ms": (sum(latencies) / len(latencies)) if latencies else 0,
        "p95_latency_ms": sorted(latencies)[int(0.95 * (len(latencies) - 1))] if latencies else 0,
        "missing_feature_requests": missing_features,
        "schema_change_requests": schema_changes,
        "feature_distributions": feature_distributions,
        "prediction_distribution": pred_dist,
        "history": history,
        "measured_performance": measured,
        "proxy_indicators": {
            "kind": "proxy",
            "note": "Volume, latency, missing features, and distribution shift are proxy indicators. They are not measured model performance.",
            "error_rate": (len(errors) / total) if total else 0,
        },
        "window_hint": (datetime.now(timezone.utc) - timedelta(days=7)).isoformat(),
    }
