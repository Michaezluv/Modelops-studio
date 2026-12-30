from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import audit, get_current_user, require_project
from app.models import (
    Experiment,
    ModelVersion,
    PlatformSetting,
    RegisteredModel,
    User,
    ValidationReport,
)
from app.schemas import RegisterModelRequest, StageChangeRequest

router = APIRouter(prefix="/api/registry", tags=["registry"])

STAGES = {"Development", "Staging", "Production", "Archived"}


def _prod_requirements(db: Session) -> dict:
    row = db.get(PlatformSetting, "promotion")
    defaults = {"require_validation_pass": True, "production_min_metrics": {"classification": {"f1": 0.5}, "regression": {"r2": 0.0}}}
    if row:
        defaults.update(row.value)
    return defaults


@router.get("")
def list_models(project_id: UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    require_project(db, user, project_id)
    models = db.query(RegisteredModel).filter(RegisteredModel.project_id == project_id).all()
    out = []
    for m in models:
        versions = db.query(ModelVersion).filter(ModelVersion.model_id == m.id).order_by(ModelVersion.version.desc()).all()
        out.append(
            {
                "id": str(m.id),
                "name": m.name,
                "task_type": m.task_type,
                "description": m.description,
                "created_at": m.created_at.isoformat(),
                "versions": [_ver(v) for v in versions],
            }
        )
    return out


@router.post("/register")
def register_model(body: RegisterModelRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    exp = db.get(Experiment, body.experiment_id)
    if not exp:
        raise HTTPException(status_code=404, detail="Experiment not found")
    project = require_project(db, user, exp.project_id, min_role="ml_engineer")
    model = (
        db.query(RegisteredModel)
        .filter(RegisteredModel.project_id == project.id, RegisteredModel.name == body.name)
        .first()
    )
    if not model:
        model = RegisteredModel(
            project_id=project.id,
            name=body.name,
            task_type=exp.task_type,
            description=body.description,
            created_by=user.id,
        )
        db.add(model)
        db.flush()
        version_num = 1
    else:
        last = db.query(ModelVersion).filter(ModelVersion.model_id == model.id).order_by(ModelVersion.version.desc()).first()
        version_num = (last.version + 1) if last else 1
    artefact = (exp.artefacts or {}).get("model")
    if not artefact:
        raise HTTPException(status_code=400, detail="Experiment has no stored artefact")
    version = ModelVersion(
        model_id=model.id,
        version=version_num,
        experiment_id=exp.id,
        dataset_version_id=exp.dataset_version_id,
        algorithm=exp.algorithm,
        metrics=exp.metrics,
        artefact_key=artefact,
        feature_schema=exp.feature_schema,
        stage="Development",
        owner_id=user.id,
    )
    db.add(version)
    db.flush()
    audit(db, user.id, "model.register", "model_version", str(version.id), {"name": model.name, "version": version_num}, project.workspace_id)
    db.commit()
    return {"model_id": str(model.id), "version_id": str(version.id), "version": version_num, "stage": "Development"}


@router.post("/versions/{version_id}/stage")
def change_stage(version_id: UUID, body: StageChangeRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    version = db.get(ModelVersion, version_id)
    if not version:
        raise HTTPException(status_code=404, detail="Model version not found")
    model = db.get(RegisteredModel, version.model_id)
    project = require_project(db, user, model.project_id, min_role="ml_engineer")
    if body.stage not in STAGES:
        raise HTTPException(status_code=400, detail="Invalid stage")
    if body.stage == "Production":
        reqs = _prod_requirements(db)
        if reqs.get("require_validation_pass"):
            report = (
                db.query(ValidationReport)
                .filter(ValidationReport.dataset_version_id == version.dataset_version_id)
                .order_by(ValidationReport.created_at.desc())
                .first()
            )
            if not report or report.status == "failed":
                raise HTTPException(
                    status_code=400,
                    detail="Production promotion blocked: dataset validation must pass (or only warn) first",
                )
        mins = (reqs.get("production_min_metrics") or {}).get(model.task_type) or {}
        for metric, minimum in mins.items():
            value = (version.metrics or {}).get(metric)
            if value is None or float(value) < float(minimum):
                raise HTTPException(
                    status_code=400,
                    detail=f"Production promotion blocked: {metric}={value} is below required {minimum}",
                )
        current_prod = (
            db.query(ModelVersion)
            .filter(ModelVersion.model_id == model.id, ModelVersion.stage == "Production")
            .all()
        )
        for other in current_prod:
            other.stage = "Archived"
            audit(db, user.id, "model.archive", "model_version", str(other.id), {"reason": "replaced_in_production"}, project.workspace_id)
    version.stage = body.stage
    audit(
        db,
        user.id,
        "model.stage",
        "model_version",
        str(version.id),
        {"stage": body.stage, "reason": body.reason},
        project.workspace_id,
    )
    db.commit()
    return {"ok": True, "stage": version.stage}


def _ver(v: ModelVersion) -> dict:
    return {
        "id": str(v.id),
        "version": v.version,
        "experiment_id": str(v.experiment_id),
        "dataset_version_id": str(v.dataset_version_id),
        "algorithm": v.algorithm,
        "metrics": v.metrics,
        "artefact_location": v.artefact_key,
        "stage": v.stage,
        "owner_id": str(v.owner_id),
        "created_at": v.created_at.isoformat(),
        "feature_schema": v.feature_schema,
    }
