from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import activity, get_current_user, require_project
from app.jobs import enqueue_training
from app.ml.algorithms import CLASSIFIERS, REGRESSORS
from app.models import Dataset, DatasetVersion, Experiment, TrainingJob, User
from app.schemas import SelectExperimentRequest, TrainingRequest

router = APIRouter(prefix="/api", tags=["training"])


@router.get("/algorithms")
def algorithms():
    return {"classification": list(CLASSIFIERS), "regression": list(REGRESSORS)}


@router.post("/training-jobs")
def create_training_job(body: TrainingRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    project = require_project(db, user, body.project_id, min_role="data_scientist")
    version = db.get(DatasetVersion, body.dataset_version_id)
    if not version:
        raise HTTPException(status_code=404, detail="Dataset version not found")
    dataset = db.get(Dataset, version.dataset_id)
    if dataset.project_id != project.id:
        raise HTTPException(status_code=403, detail="Dataset does not belong to this project")
    catalog = CLASSIFIERS if body.task_type == "classification" else REGRESSORS
    if body.algorithm not in catalog:
        raise HTTPException(status_code=400, detail="Unsupported algorithm for task type")
    cols = set(version.profile_json.get("columns") or [])
    if body.target_column not in cols:
        raise HTTPException(status_code=400, detail="Target column missing from dataset")
    unknown = [c for c in body.feature_columns if c not in cols]
    if unknown:
        raise HTTPException(status_code=400, detail=f"Unknown features: {unknown}")
    if body.target_column in body.feature_columns:
        raise HTTPException(status_code=400, detail="Target column cannot also be a feature")
    config = body.model_dump(mode="json")
    job = TrainingJob(
        project_id=project.id,
        dataset_version_id=version.id,
        name=body.name,
        task_type=body.task_type,
        algorithm=body.algorithm,
        config=config,
        created_by=user.id,
    )
    db.add(job)
    db.flush()
    activity(db, project.workspace_id, project.id, user.id, "train", "training_job", job.id, {"algorithm": body.algorithm})
    db.commit()
    enqueue_training(job.id)
    return {"id": str(job.id), "status": job.status}


@router.get("/training-jobs")
def list_jobs(project_id: UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    require_project(db, user, project_id)
    jobs = db.query(TrainingJob).filter(TrainingJob.project_id == project_id).order_by(TrainingJob.created_at.desc()).all()
    return [
        {
            "id": str(j.id),
            "name": j.name,
            "algorithm": j.algorithm,
            "task_type": j.task_type,
            "status": j.status,
            "error_message": j.error_message,
            "retry_count": j.retry_count,
            "experiment_id": str(j.experiment_id) if j.experiment_id else None,
            "mlflow_run_id": j.mlflow_run_id,
            "created_at": j.created_at.isoformat(),
            "started_at": j.started_at.isoformat() if j.started_at else None,
            "finished_at": j.finished_at.isoformat() if j.finished_at else None,
        }
        for j in jobs
    ]


@router.get("/training-jobs/{job_id}")
def get_job(job_id: UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    job = db.get(TrainingJob, job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    require_project(db, user, job.project_id)
    return {
        "id": str(job.id),
        "status": job.status,
        "error_message": job.error_message,
        "experiment_id": str(job.experiment_id) if job.experiment_id else None,
        "retry_count": job.retry_count,
    }


@router.get("/experiments")
def list_experiments(project_id: UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    require_project(db, user, project_id)
    rows = db.query(Experiment).filter(Experiment.project_id == project_id).order_by(Experiment.created_at.desc()).all()
    return [_exp_out(e) for e in rows]


@router.get("/experiments/{experiment_id}")
def get_experiment(experiment_id: UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    exp = db.get(Experiment, experiment_id)
    if not exp:
        raise HTTPException(status_code=404, detail="Experiment not found")
    require_project(db, user, exp.project_id)
    return _exp_out(exp)


@router.post("/experiments/{experiment_id}/select")
def select_experiment(
    experiment_id: UUID,
    body: SelectExperimentRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    exp = db.get(Experiment, experiment_id)
    if not exp:
        raise HTTPException(status_code=404, detail="Experiment not found")
    require_project(db, user, exp.project_id, min_role="data_scientist")
    db.query(Experiment).filter(Experiment.project_id == exp.project_id).update({"selected": False})
    exp.selected = True
    exp.selection_criteria = body.criteria
    db.commit()
    return {"ok": True, "selected": str(exp.id), "criteria": body.criteria}


@router.get("/experiments-compare")
def compare_experiments(project_id: UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    require_project(db, user, project_id)
    rows = db.query(Experiment).filter(Experiment.project_id == project_id).all()
    selected = next((e for e in rows if e.selected), None)
    return {
        "experiments": [_exp_out(e) for e in rows],
        "selected": _exp_out(selected) if selected else None,
        "criteria": selected.selection_criteria if selected else None,
    }


def _exp_out(e: Experiment) -> dict:
    return {
        "id": str(e.id),
        "name": e.name,
        "task_type": e.task_type,
        "algorithm": e.algorithm,
        "dataset_version_id": str(e.dataset_version_id),
        "mlflow_run_id": e.mlflow_run_id,
        "params": e.params,
        "metrics": e.metrics,
        "artefacts": e.artefacts,
        "evaluation": e.evaluation,
        "feature_schema": e.feature_schema,
        "selected": e.selected,
        "selection_criteria": e.selection_criteria,
        "created_at": e.created_at.isoformat(),
    }
