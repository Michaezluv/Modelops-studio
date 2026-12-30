from __future__ import annotations

import time
import uuid
from collections import defaultdict, deque
from typing import Any, Optional
from uuid import UUID

import joblib
import pandas as pd
from fastapi import FastAPI, Header, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest
from pydantic import BaseModel
from sqlalchemy.orm import Session
from starlette.responses import Response

from app.config import get_settings
from app.database import SessionLocal
from app.logging_config import configure_logging, get_logger
from app.models import ApiKey, Deployment, ModelVersion, PredictionLog
from app.security import verify_api_key
from app.storage import get_storage

configure_logging()
log = get_logger("serving")

app = FastAPI(title="ModelOps Studio Serving", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=get_settings().cors_origin_list + ["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

PRED_COUNT = Counter("modelops_predictions_total", "Prediction requests", ["deployment_id", "status"])
PRED_LATENCY = Histogram("modelops_prediction_latency_seconds", "Prediction latency", ["deployment_id"])

_cache: dict[str, Any] = {}
_rate: dict[str, deque] = defaultdict(deque)


class PredictBody(BaseModel):
    features: dict[str, Any]
    label: Optional[str] = None
    source: str = "api"


def load_deployments() -> None:
    db = SessionLocal()
    try:
        deps = db.query(Deployment).filter(Deployment.status != "stopped").all()
        live = set()
        for dep in deps:
            version = db.get(ModelVersion, dep.model_version_id)
            if not version:
                continue
            path = get_storage().local_path(version.artefact_key)
            bundle = joblib.load(path)
            _cache[str(dep.id)] = {"bundle": bundle, "version": version, "deployment": dep}
            live.add(str(dep.id))
        for key in list(_cache):
            if key not in live:
                _cache.pop(key, None)
        log.info("serving_reloaded", count=len(_cache))
    finally:
        db.close()


@app.on_event("startup")
def startup():
    try:
        load_deployments()
    except Exception as exc:
        log.info("serving_startup_load_failed", error=str(exc))


@app.get("/health")
def health():
    return {"status": "ok", "loaded": len(_cache)}


@app.get("/health/deployments/{deployment_id}")
def deployment_health(deployment_id: UUID):
    item = _cache.get(str(deployment_id))
    if not item:
        try:
            load_deployments()
        except Exception:
            pass
        item = _cache.get(str(deployment_id))
    ready = item is not None
    return {"ready": ready, "deployment_id": str(deployment_id)}


@app.post("/internal/reload")
def reload():
    load_deployments()
    return {"ok": True, "loaded": len(_cache)}


@app.get("/metrics")
def metrics():
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)


def _check_rate(key: str) -> None:
    limit = get_settings().prediction_rate_limit_per_minute
    now = time.time()
    q = _rate[key]
    while q and now - q[0] > 60:
        q.popleft()
    if len(q) >= limit:
        raise HTTPException(status_code=429, detail="Rate limit exceeded")
    q.append(now)


def _authorize(db: Session, deployment_id: UUID, api_key: Optional[str], internal: Optional[str]) -> None:
    settings = get_settings()
    if internal and internal == settings.secret_key:
        return
    if not api_key:
        raise HTTPException(status_code=401, detail="API key required")
    keys = db.query(ApiKey).filter(ApiKey.deployment_id == deployment_id, ApiKey.is_active.is_(True)).all()
    if not any(verify_api_key(api_key, k.key_hash) for k in keys):
        raise HTTPException(status_code=401, detail="Invalid API key")


@app.post("/v1/deployments/{deployment_id}/predict")
def predict(
    deployment_id: UUID,
    body: PredictBody,
    x_api_key: Optional[str] = Header(default=None, alias="X-API-Key"),
    x_internal_token: Optional[str] = Header(default=None, alias="X-Internal-Token"),
):
    db = SessionLocal()
    started = time.perf_counter()
    request_id = str(uuid.uuid4())
    try:
        dep = db.get(Deployment, deployment_id)
        if not dep or dep.status == "stopped":
            raise HTTPException(status_code=404, detail="Deployment not found or stopped")
        _authorize(db, deployment_id, x_api_key, x_internal_token)
        _check_rate(str(deployment_id))
        item = _cache.get(str(deployment_id))
        if not item:
            load_deployments()
            item = _cache.get(str(deployment_id))
        if not item:
            raise HTTPException(status_code=503, detail="Model is not loaded")
        bundle = item["bundle"]
        version: ModelVersion = item["version"]
        expected = [f["name"] for f in (version.feature_schema or {}).get("features", [])] or bundle.get("features")
        missing = [c for c in expected if c not in body.features]
        extra = [c for c in body.features if c not in expected]
        if missing or extra:
            raise HTTPException(
                status_code=400,
                detail={
                    "message": "Input schema validation failed. Features are not reordered or discarded.",
                    "missing": missing,
                    "unexpected": extra,
                    "expected": expected,
                },
            )
        frame = pd.DataFrame([{c: body.features[c] for c in expected}])
        pipe = bundle["pipeline"]
        pred = pipe.predict(frame)[0]
        probability = None
        if bundle.get("task_type") == "classification" and hasattr(pipe, "predict_proba"):
            proba = pipe.predict_proba(frame)[0]
            probability = float(max(proba))
        latency = (time.perf_counter() - started) * 1000
        payload = {
            "request_id": request_id,
            "prediction": pred.item() if hasattr(pred, "item") else pred,
            "probability": probability,
            "model_version": version.version,
            "latency_ms": latency,
        }
        db.add(
            PredictionLog(
                deployment_id=dep.id,
                model_version_id=version.id,
                request_id=request_id,
                input_payload={"features": body.features},
                prediction={"prediction": payload["prediction"], "probability": probability},
                latency_ms=latency,
                status="ok",
                source=body.source,
                label=body.label,
            )
        )
        db.commit()
        PRED_COUNT.labels(str(deployment_id), "ok").inc()
        PRED_LATENCY.labels(str(deployment_id)).observe(latency / 1000)
        return payload
    except HTTPException as exc:
        latency = (time.perf_counter() - started) * 1000
        dep = db.get(Deployment, deployment_id)
        if dep:
            db.add(
                PredictionLog(
                    deployment_id=dep.id,
                    model_version_id=dep.model_version_id,
                    request_id=request_id,
                    input_payload={"features": body.features},
                    prediction={},
                    latency_ms=latency,
                    status="error",
                    error_message=str(exc.detail),
                    source=body.source,
                )
            )
            db.commit()
        PRED_COUNT.labels(str(deployment_id), "error").inc()
        raise
    finally:
        db.close()


@app.get("/v1/deployments/{deployment_id}/schema")
def schema(deployment_id: UUID):
    item = _cache.get(str(deployment_id))
    if not item:
        raise HTTPException(status_code=404, detail="Deployment not loaded")
    version: ModelVersion = item["version"]
    return {"feature_schema": version.feature_schema, "model_version": version.version}
