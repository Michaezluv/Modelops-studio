from __future__ import annotations

import io
from datetime import datetime, timezone
from uuid import UUID

import mlflow
import pandas as pd
from sqlalchemy.orm import Session

from app.config import get_settings
from app.logging_config import get_logger
from app.ml.train import train_model
from app.models import DatasetVersion, Experiment, TrainingJob
from app.storage import get_storage

log = get_logger("training")


def load_dataset_frame(version: DatasetVersion) -> pd.DataFrame:
    raw = get_storage().get_bytes(version.storage_key)
    return pd.read_csv(io.BytesIO(raw))


def run_training_job(db: Session, job_id: UUID) -> None:
    job = db.get(TrainingJob, job_id)
    if not job:
        return
    job.status = "running"
    job.started_at = datetime.now(timezone.utc)
    db.commit()
    settings = get_settings()
    try:
        version = db.get(DatasetVersion, job.dataset_version_id)
        if not version:
            raise ValueError("Dataset version not found")
        df = load_dataset_frame(version)
        result = train_model(df, job.config)
        artefact_key = f"models/{job.project_id}/{job.id}/model.joblib"
        get_storage().put_bytes(artefact_key, result["artefact_bytes"])

        mlflow.set_tracking_uri(settings.mlflow_tracking_uri)
        exp_name = f"{settings.mlflow_experiment_prefix}-{job.project_id}"
        mlflow.set_experiment(exp_name)
        with mlflow.start_run(run_name=job.name) as run:
            mlflow.log_params(
                {
                    "algorithm": job.algorithm,
                    "task_type": job.task_type,
                    "dataset_version_id": str(job.dataset_version_id),
                    "target": job.config.get("target_column"),
                    "seed": job.config.get("random_seed"),
                    "test_size": job.config.get("test_size"),
                    "cv_folds": job.config.get("cv_folds"),
                }
            )
            for k, v in (result["metrics"] or {}).items():
                if isinstance(v, (int, float)) and v is not None:
                    mlflow.log_metric(k, float(v))
            mlflow.log_dict(result["metrics"], "metrics.json")
            mlflow.log_dict({"features": job.config.get("feature_columns")}, "features.json")
            local_path = get_storage().local_path(artefact_key)
            mlflow.log_artifact(str(local_path), artifact_path="model")
            run_id = run.info.run_id
            experiment_id = run.info.experiment_id

        experiment = Experiment(
            project_id=job.project_id,
            training_job_id=job.id,
            name=job.name,
            task_type=job.task_type,
            algorithm=job.algorithm,
            dataset_version_id=job.dataset_version_id,
            mlflow_run_id=run_id,
            mlflow_experiment_id=str(experiment_id),
            params=job.config,
            metrics=result["metrics"],
            artefacts={"model": artefact_key, "mlflow_run_id": run_id},
            evaluation={
                "cv": result["cv"],
                "feature_importance": result["feature_importance"],
                "learning_curve": result["learning_curve"],
                "error_analysis": result["error_analysis"],
                "primary_metric": result["primary_metric"],
                "n_train": result["n_train"],
                "n_test": result["n_test"],
            },
            feature_schema=result["feature_schema"],
            created_by=job.created_by,
        )
        db.add(experiment)
        db.flush()
        job.status = "succeeded"
        job.mlflow_run_id = run_id
        job.experiment_id = experiment.id
        job.finished_at = datetime.now(timezone.utc)
        job.error_message = None
        db.commit()
        log.info("training_succeeded", job_id=str(job.id), experiment_id=str(experiment.id))
    except Exception as exc:
        db.rollback()
        job = db.get(TrainingJob, job_id)
        if not job:
            return
        job.retry_count += 1
        job.error_message = str(exc)
        if job.retry_count <= job.max_retries:
            job.status = "queued"
            db.commit()
            from app.jobs import enqueue_training

            enqueue_training(job.id)
            log.info("training_retry", job_id=str(job.id), retry=job.retry_count, error=str(exc))
        else:
            job.status = "failed"
            job.finished_at = datetime.now(timezone.utc)
            db.commit()
            log.info("training_failed", job_id=str(job.id), error=str(exc))
