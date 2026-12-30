from __future__ import annotations

import time
from datetime import datetime, timezone
from uuid import UUID

from app.database import SessionLocal
from app.jobs import dequeue, enqueue_retraining, enqueue_training
from app.logging_config import configure_logging, get_logger
from app.models import DatasetVersion, ModelVersion, RegisteredModel, RetrainingJob, RetrainingSchedule, TrainingJob
from app.services.training import run_training_job

configure_logging()
log = get_logger("worker")


def process_retrain(db, job_id: UUID) -> None:
    job = db.get(RetrainingJob, job_id)
    if not job:
        return
    job.status = "running"
    db.commit()
    model = db.get(RegisteredModel, job.model_id)
    prod = (
        db.query(ModelVersion)
        .filter(ModelVersion.model_id == job.model_id, ModelVersion.stage == "Production")
        .order_by(ModelVersion.version.desc())
        .first()
    )
    source_exp = None
    if prod:
        from app.models import Experiment

        source_exp = db.get(Experiment, prod.experiment_id)
    config = dict(source_exp.params) if source_exp else {}
    if not config:
        version = db.get(DatasetVersion, job.dataset_version_id)
        config = {
            "target_column": version.target_column,
            "feature_columns": version.feature_columns,
            "task_type": model.task_type,
            "algorithm": "random_forest" if model.task_type == "classification" else "random_forest_regressor",
            "test_size": 0.2,
            "random_seed": 42,
            "cv_folds": 3,
            "hyperparameters": {},
            "preprocessing": {
                "missing_numeric": "median",
                "missing_categorical": "most_frequent",
                "encoding": "onehot",
                "scaling": "standard",
            },
        }
    config["task_type"] = model.task_type
    train = TrainingJob(
        project_id=job.project_id,
        dataset_version_id=job.dataset_version_id,
        name=f"retrain-{model.name}-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}",
        task_type=model.task_type,
        algorithm=config.get("algorithm") or ("random_forest" if model.task_type == "classification" else "random_forest_regressor"),
        config=config,
        created_by=job.created_by,
    )
    db.add(train)
    db.flush()
    job.training_job_id = train.id
    job.production_version_id = prod.id if prod else None
    db.commit()
    run_training_job(db, train.id)
    db.refresh(train)
    if train.status != "succeeded" or not train.experiment_id:
        job.status = "failed"
        job.finished_at = datetime.now(timezone.utc)
        db.commit()
        return
    from app.models import Experiment

    candidate = db.get(Experiment, train.experiment_id)
    comparison = {
        "candidate_metrics": candidate.metrics if candidate else {},
        "production_metrics": prod.metrics if prod else {},
        "note": "Production is never replaced automatically. Approval is required.",
    }
    job.candidate_experiment_id = candidate.id if candidate else None
    job.comparison = comparison
    job.status = "awaiting_approval"
    job.finished_at = datetime.now(timezone.utc)
    db.commit()


def tick_schedules(db) -> None:
    now = datetime.now(timezone.utc)
    schedules = db.query(RetrainingSchedule).filter(RetrainingSchedule.enabled.is_(True)).all()
    for sched in schedules:
        due = sched.last_run_at is None or (now - sched.last_run_at).total_seconds() >= sched.interval_minutes * 60
        if not due:
            continue
        latest = (
            db.query(DatasetVersion)
            .filter(DatasetVersion.dataset_id == sched.dataset_id)
            .order_by(DatasetVersion.version.desc())
            .first()
        )
        if not latest:
            continue
        job = RetrainingJob(
            project_id=sched.project_id,
            model_id=sched.model_id,
            dataset_version_id=latest.id,
            trigger="scheduled",
            created_by=sched.created_by,
        )
        db.add(job)
        db.flush()
        sched.last_run_at = now
        db.commit()
        enqueue_retraining(job.id)


def requeue_stuck(db) -> None:
    queued = db.query(TrainingJob).filter(TrainingJob.status == "queued").all()
    for job in queued:
        enqueue_training(job.id)


def main() -> None:
    log.info("worker_started")
    last_sched = 0.0
    while True:
        db = SessionLocal()
        try:
            if time.time() - last_sched > 30:
                tick_schedules(db)
                last_sched = time.time()
            item = dequeue(timeout=5)
            if not item:
                continue
            if item["type"] == "train":
                run_training_job(db, UUID(item["payload"]["job_id"]))
            elif item["type"] == "retrain":
                process_retrain(db, UUID(item["payload"]["job_id"]))
        except Exception as exc:
            log.info("worker_error", error=str(exc))
        finally:
            db.close()


if __name__ == "__main__":
    main()
