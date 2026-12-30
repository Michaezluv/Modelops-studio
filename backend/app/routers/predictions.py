import csv
import io
from uuid import UUID

import httpx
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.deps import get_current_user, require_project
from app.models import Deployment, ModelVersion, PredictionLog, User
from app.schemas import PredictRequest

router = APIRouter(prefix="/api/predictions", tags=["predictions"])


def _validate_features(schema: dict, features: dict) -> None:
    expected = [f["name"] for f in (schema or {}).get("features", [])]
    incoming = list(features.keys())
    missing = [c for c in expected if c not in features]
    extra = [c for c in incoming if c not in expected]
    if missing or extra:
        raise HTTPException(
            status_code=400,
            detail={
                "message": "Feature schema mismatch. Features are not reordered or discarded.",
                "missing": missing,
                "unexpected": extra,
                "expected": expected,
            },
        )


@router.post("/{deployment_id}")
def playground_predict(
    deployment_id: UUID,
    body: PredictRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    dep = db.get(Deployment, deployment_id)
    if not dep:
        raise HTTPException(status_code=404, detail="Deployment not found")
    require_project(db, user, dep.project_id)
    version = db.get(ModelVersion, dep.model_version_id)
    _validate_features(version.feature_schema, body.features)
    settings = get_settings()
    try:
        resp = httpx.post(
            f"{settings.serving_base_url.rstrip('/')}{dep.endpoint_path}",
            json={"features": body.features, "label": body.label, "source": "playground"},
            headers={"X-Internal-Token": settings.secret_key},
            timeout=15.0,
        )
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"Serving service unavailable: {exc}") from exc
    if resp.status_code >= 400:
        raise HTTPException(status_code=resp.status_code, detail=resp.json() if resp.headers.get("content-type", "").startswith("application/json") else resp.text)
    return resp.json()


@router.post("/{deployment_id}/batch")
async def batch_predict(
    deployment_id: UUID,
    file: UploadFile = File(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    dep = db.get(Deployment, deployment_id)
    if not dep:
        raise HTTPException(status_code=404, detail="Deployment not found")
    require_project(db, user, dep.project_id)
    version = db.get(ModelVersion, dep.model_version_id)
    raw = await file.read()
    try:
        text = raw.decode("utf-8")
        reader = csv.DictReader(io.StringIO(text))
        rows = list(reader)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"CSV could not be parsed: {exc}") from exc
    if not rows:
        raise HTTPException(status_code=400, detail="CSV contains no rows")
    expected = [f["name"] for f in (version.feature_schema or {}).get("features", [])]
    header = reader.fieldnames or []
    missing = [c for c in expected if c not in header]
    extra = [c for c in header if c not in expected and c != "label"]
    if missing or extra:
        raise HTTPException(
            status_code=400,
            detail={"message": "Batch CSV schema mismatch", "missing": missing, "unexpected": extra, "expected": expected},
        )
    settings = get_settings()
    results = []
    for row in rows:
        features = {k: _coerce(row[k]) for k in expected}
        resp = httpx.post(
            f"{settings.serving_base_url.rstrip('/')}{dep.endpoint_path}",
            json={"features": features, "source": "batch"},
            headers={"X-Internal-Token": settings.secret_key},
            timeout=15.0,
        )
        if resp.status_code >= 400:
            raise HTTPException(status_code=resp.status_code, detail=resp.text)
        payload = resp.json()
        results.append({**features, "prediction": payload.get("prediction"), "probability": payload.get("probability")})
    return {"count": len(results), "results": results}


@router.get("/{deployment_id}/history")
def history(deployment_id: UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    dep = db.get(Deployment, deployment_id)
    if not dep:
        raise HTTPException(status_code=404, detail="Deployment not found")
    require_project(db, user, dep.project_id)
    logs = (
        db.query(PredictionLog)
        .filter(PredictionLog.deployment_id == deployment_id)
        .order_by(PredictionLog.created_at.desc())
        .limit(200)
        .all()
    )
    dist: dict[str, int] = {}
    for log in logs:
        key = str((log.prediction or {}).get("prediction"))
        dist[key] = dist.get(key, 0) + 1
    return {
        "history": [
            {
                "id": str(log.id),
                "request_id": log.request_id,
                "prediction": log.prediction,
                "latency_ms": log.latency_ms,
                "status": log.status,
                "source": log.source,
                "created_at": log.created_at.isoformat(),
            }
            for log in logs
        ],
        "distribution": dist,
    }


@router.get("/{deployment_id}/download")
def download(deployment_id: UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    dep = db.get(Deployment, deployment_id)
    if not dep:
        raise HTTPException(status_code=404, detail="Deployment not found")
    require_project(db, user, dep.project_id)
    logs = db.query(PredictionLog).filter(PredictionLog.deployment_id == deployment_id).order_by(PredictionLog.created_at.desc()).all()
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["request_id", "created_at", "status", "latency_ms", "prediction", "source"])
    for log in logs:
        writer.writerow([log.request_id, log.created_at.isoformat(), log.status, log.latency_ms, log.prediction, log.source])
    buf.seek(0)
    return StreamingResponse(iter([buf.getvalue()]), media_type="text/csv", headers={"Content-Disposition": "attachment; filename=predictions.csv"})


def _coerce(value: str):
    if value is None or value == "":
        return None
    try:
        if "." in value:
            return float(value)
        return int(value)
    except ValueError:
        return value
