from datetime import datetime, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import audit, get_current_user, require_project
from app.jobs import enqueue_retraining
from app.models import Experiment, ModelVersion, RegisteredModel, RetrainingJob, RetrainingSchedule, User
from app.schemas import RetrainRequest, ScheduleRequest

router = APIRouter(prefix="/api/retraining", tags=["retraining"])


@router.get("")
def list_retraining(project_id: UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    require_project(db, user, project_id)
    jobs = db.query(RetrainingJob).filter(RetrainingJob.project_id == project_id).order_by(RetrainingJob.created_at.desc()).all()
    schedules = db.query(RetrainingSchedule).filter(RetrainingSchedule.project_id == project_id).all()
    return {
        "jobs": [_job(j) for j in jobs],
        "schedules": [
            {
                "id": str(s.id),
                "model_id": str(s.model_id),
                "dataset_id": str(s.dataset_id),
                "interval_minutes": s.interval_minutes,
                "enabled": s.enabled,
                "last_run_at": s.last_run_at.isoformat() if s.last_run_at else None,
            }
            for s in schedules
        ],
    }


@router.post("")
def start_retraining(body: RetrainRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    project = require_project(db, user, body.project_id, min_role="ml_engineer")
    model = db.get(RegisteredModel, body.model_id)
    if not model or model.project_id != project.id:
        raise HTTPException(status_code=404, detail="Model not found")
    job = RetrainingJob(
        project_id=project.id,
        model_id=model.id,
        dataset_version_id=body.dataset_version_id,
        trigger=body.trigger,
        created_by=user.id,
    )
    db.add(job)
    db.commit()
    enqueue_retraining(job.id)
    return {"id": str(job.id), "status": job.status}


@router.post("/{job_id}/approve")
def approve(job_id: UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    job = db.get(RetrainingJob, job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Retraining job not found")
    project = require_project(db, user, job.project_id, min_role="ml_engineer")
    if job.status != "awaiting_approval":
        raise HTTPException(status_code=400, detail="Job is not awaiting approval")
    if not job.candidate_experiment_id:
        raise HTTPException(status_code=400, detail="No candidate experiment")
    exp = db.get(Experiment, job.candidate_experiment_id)
    model = db.get(RegisteredModel, job.model_id)
    last = db.query(ModelVersion).filter(ModelVersion.model_id == model.id).order_by(ModelVersion.version.desc()).first()
    version = ModelVersion(
        model_id=model.id,
        version=(last.version + 1) if last else 1,
        experiment_id=exp.id,
        dataset_version_id=exp.dataset_version_id,
        algorithm=exp.algorithm,
        metrics=exp.metrics,
        artefact_key=(exp.artefacts or {}).get("model"),
        feature_schema=exp.feature_schema,
        stage="Staging",
        owner_id=user.id,
    )
    db.add(version)
    db.flush()
    job.candidate_version_id = version.id
    job.status = "approved"
    job.finished_at = datetime.now(timezone.utc)
    audit(
        db,
        user.id,
        "retraining.approve",
        "retraining_job",
        str(job.id),
        {"candidate_version_id": str(version.id), "note": "Production is not replaced until an explicit promotion."},
        project.workspace_id,
    )
    db.commit()
    return {
        "ok": True,
        "candidate_version_id": str(version.id),
        "stage": "Staging",
        "note": "Candidate registered in Staging. Promote to Production separately after review.",
    }


@router.post("/{job_id}/reject")
def reject(job_id: UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    job = db.get(RetrainingJob, job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Retraining job not found")
    project = require_project(db, user, job.project_id, min_role="ml_engineer")
    job.status = "rejected"
    job.finished_at = datetime.now(timezone.utc)
    audit(db, user.id, "retraining.reject", "retraining_job", str(job.id), {}, project.workspace_id)
    db.commit()
    return {"ok": True}


@router.post("/schedules")
def create_schedule(body: ScheduleRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    require_project(db, user, body.project_id, min_role="ml_engineer")
    sched = RetrainingSchedule(
        project_id=body.project_id,
        model_id=body.model_id,
        dataset_id=body.dataset_id,
        interval_minutes=body.interval_minutes,
        enabled=body.enabled,
        created_by=user.id,
    )
    db.add(sched)
    db.commit()
    return {"id": str(sched.id)}


def _job(j: RetrainingJob) -> dict:
    return {
        "id": str(j.id),
        "status": j.status,
        "trigger": j.trigger,
        "model_id": str(j.model_id),
        "dataset_version_id": str(j.dataset_version_id),
        "comparison": j.comparison,
        "candidate_experiment_id": str(j.candidate_experiment_id) if j.candidate_experiment_id else None,
        "candidate_version_id": str(j.candidate_version_id) if j.candidate_version_id else None,
        "created_at": j.created_at.isoformat(),
        "finished_at": j.finished_at.isoformat() if j.finished_at else None,
    }
