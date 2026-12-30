from uuid import UUID

import numpy as np
import pandas as pd
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import get_current_user, require_project
from app.ml.drift import detect_drift
from app.models import Dataset, DatasetVersion, Deployment, DriftReport, PredictionLog, User
from app.schemas import DriftRequest
from app.services.training import load_dataset_frame

router = APIRouter(prefix="/api/drift", tags=["drift"])


@router.post("/run")
def run_drift(body: DriftRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    project = require_project(db, user, body.project_id, min_role="data_scientist")
    ref_ver = db.get(DatasetVersion, body.reference_dataset_version_id)
    if not ref_ver:
        raise HTTPException(status_code=404, detail="Reference dataset version not found")
    ref_ds = db.get(Dataset, ref_ver.dataset_id)
    if ref_ds.project_id != project.id:
        raise HTTPException(status_code=403, detail="Reference dataset is outside the project")
    reference = load_dataset_frame(ref_ver)
    current = None
    if body.current_dataset_version_id:
        cur_ver = db.get(DatasetVersion, body.current_dataset_version_id)
        if not cur_ver:
            raise HTTPException(status_code=404, detail="Current dataset version not found")
        current = load_dataset_frame(cur_ver)
    elif body.deployment_id:
        logs = (
            db.query(PredictionLog)
            .filter(PredictionLog.deployment_id == body.deployment_id, PredictionLog.status == "ok")
            .all()
        )
        rows = [(log.input_payload or {}).get("features") or {} for log in logs]
        if not rows:
            raise HTTPException(status_code=400, detail="No prediction logs available for drift comparison")
        current = pd.DataFrame(rows)
    else:
        raise HTTPException(status_code=400, detail="Provide current_dataset_version_id or deployment_id")

    target = ref_ver.target_column
    ref_features = reference.drop(columns=[target], errors="ignore") if target else reference
    cur_features = current.drop(columns=[target], errors="ignore") if target and target in current.columns else current

    ref_preds = cur_preds = None
    if body.deployment_id:
        dep = db.get(Deployment, body.deployment_id)
        if dep:
            logs = db.query(PredictionLog).filter(PredictionLog.deployment_id == dep.id, PredictionLog.status == "ok").all()
            preds = []
            for log in logs:
                p = (log.prediction or {}).get("probability")
                if p is None:
                    p = (log.prediction or {}).get("prediction")
                try:
                    preds.append(float(p))
                except (TypeError, ValueError):
                    continue
            if preds:
                cur_preds = np.array(preds)
                ref_preds = np.array(preds[: max(1, len(preds) // 2)] or preds)

    result = detect_drift(ref_features, cur_features, body.thresholds, ref_preds, cur_preds)
    report = DriftReport(
        project_id=project.id,
        deployment_id=body.deployment_id,
        reference_dataset_version_id=ref_ver.id,
        current_dataset_version_id=body.current_dataset_version_id,
        status=result["status"],
        thresholds=body.thresholds,
        results=result,
        created_by=user.id,
    )
    db.add(report)
    db.commit()
    db.refresh(report)
    return {
        "id": str(report.id),
        "status": report.status,
        "results": report.results,
        "created_at": report.created_at.isoformat(),
        "detection_time": report.created_at.isoformat(),
    }


@router.get("")
def list_drift(project_id: UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    require_project(db, user, project_id)
    rows = db.query(DriftReport).filter(DriftReport.project_id == project_id).order_by(DriftReport.created_at.desc()).all()
    return [
        {
            "id": str(r.id),
            "status": r.status,
            "results": r.results,
            "thresholds": r.thresholds,
            "created_at": r.created_at.isoformat(),
            "affected_features": (r.results or {}).get("affected_features", []),
        }
        for r in rows
    ]
