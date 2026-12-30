import secrets
from datetime import datetime, timezone
from uuid import UUID

import httpx
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.deps import audit, get_current_user, require_project
from app.models import ApiKey, Deployment, ModelVersion, RegisteredModel, User
from app.schemas import DeployRequest
from app.security import hash_api_key

router = APIRouter(prefix="/api/deployments", tags=["deployments"])


def refresh_health(db: Session, dep: Deployment) -> Deployment:
    settings = get_settings()
    url = f"{settings.serving_base_url.rstrip('/')}/health/deployments/{dep.id}"
    try:
        resp = httpx.get(url, timeout=3.0)
        ok = resp.status_code == 200 and resp.json().get("ready") is True
    except Exception:
        ok = False
    dep.last_health_at = datetime.now(timezone.utc)
    dep.last_health_ok = ok
    if dep.status == "stopped":
        db.commit()
        return dep
    dep.status = "running" if ok else ("unhealthy" if dep.status in {"running", "unhealthy", "starting"} else dep.status)
    if dep.status == "pending":
        dep.status = "starting" if not ok else "running"
    dep.updated_at = datetime.now(timezone.utc)
    db.commit()
    return dep


@router.get("")
def list_deployments(project_id: UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    require_project(db, user, project_id)
    rows = db.query(Deployment).filter(Deployment.project_id == project_id).order_by(Deployment.created_at.desc()).all()
    out = []
    for dep in rows:
        refresh_health(db, dep)
        version = db.get(ModelVersion, dep.model_version_id)
        model = db.get(RegisteredModel, version.model_id) if version else None
        out.append(_out(dep, version, model))
    return out


@router.post("")
def create_deployment(body: DeployRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    project = require_project(db, user, body.project_id, min_role="ml_engineer")
    version = db.get(ModelVersion, body.model_version_id)
    if not version:
        raise HTTPException(status_code=404, detail="Model version not found")
    model = db.get(RegisteredModel, version.model_id)
    if model.project_id != project.id:
        raise HTTPException(status_code=403, detail="Model does not belong to project")
    if version.stage == "Archived":
        raise HTTPException(status_code=400, detail="Archived models cannot be deployed")
    dep = Deployment(
        project_id=project.id,
        model_version_id=version.id,
        name=body.name,
        status="starting",
        endpoint_path="",
        config=body.config,
        created_by=user.id,
    )
    db.add(dep)
    db.flush()
    dep.endpoint_path = f"/v1/deployments/{dep.id}/predict"
    raw_key = "mos_" + secrets.token_urlsafe(24)
    db.add(
        ApiKey(
            deployment_id=dep.id,
            name="default",
            key_prefix=raw_key[:10],
            key_hash=hash_api_key(raw_key),
            created_by=user.id,
        )
    )
    audit(db, user.id, "deployment.create", "deployment", str(dep.id), {"model_version_id": str(version.id)}, project.workspace_id)
    db.commit()
    settings = get_settings()
    try:
        httpx.post(f"{settings.serving_base_url.rstrip('/')}/internal/reload", timeout=5.0)
    except Exception:
        pass
    refresh_health(db, dep)
    return {**_out(dep, version, model), "api_key": raw_key, "note": "Store this API key now; it is not shown again."}


@router.post("/{deployment_id}/stop")
def stop_deployment(deployment_id: UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    dep = db.get(Deployment, deployment_id)
    if not dep:
        raise HTTPException(status_code=404, detail="Deployment not found")
    project = require_project(db, user, dep.project_id, min_role="ml_engineer")
    dep.status = "stopped"
    dep.last_health_ok = False
    db.commit()
    settings = get_settings()
    try:
        httpx.post(f"{settings.serving_base_url.rstrip('/')}/internal/reload", timeout=5.0)
    except Exception:
        pass
    audit(db, user.id, "deployment.stop", "deployment", str(dep.id), {}, project.workspace_id)
    db.commit()
    return {"ok": True}


@router.get("/{deployment_id}")
def get_deployment(deployment_id: UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    dep = db.get(Deployment, deployment_id)
    if not dep:
        raise HTTPException(status_code=404, detail="Deployment not found")
    require_project(db, user, dep.project_id)
    refresh_health(db, dep)
    version = db.get(ModelVersion, dep.model_version_id)
    model = db.get(RegisteredModel, version.model_id) if version else None
    settings = get_settings()
    sample = {
        "method": "POST",
        "url": f"{settings.serving_public_url}{dep.endpoint_path}",
        "headers": {"X-API-Key": "<deployment-api-key>", "Content-Type": "application/json"},
        "body": {
            "features": {
                f["name"]: 0 if f.get("type") == "numeric" else "value"
                for f in (version.feature_schema or {}).get("features", [])
            }
        },
    }
    return {**_out(dep, version, model), "sample_request": sample, "docs_url": f"{settings.serving_public_url}/docs"}


def _out(dep: Deployment, version: ModelVersion | None, model: RegisteredModel | None) -> dict:
    settings = get_settings()
    actually_running = dep.status == "running" and dep.last_health_ok
    return {
        "id": str(dep.id),
        "name": dep.name,
        "status": "running" if actually_running else dep.status,
        "healthy": dep.last_health_ok,
        "last_health_at": dep.last_health_at.isoformat() if dep.last_health_at else None,
        "endpoint": f"{settings.serving_public_url}{dep.endpoint_path}",
        "model_name": model.name if model else None,
        "model_version": version.version if version else None,
        "model_version_id": str(dep.model_version_id),
        "stage": version.stage if version else None,
        "created_at": dep.created_at.isoformat(),
        "feature_schema": version.feature_schema if version else {},
    }
