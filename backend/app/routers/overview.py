from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import get_current_user, require_workspace
from app.models import (
    Dataset,
    Deployment,
    DriftReport,
    Experiment,
    PredictionLog,
    Project,
    RegisteredModel,
    TrainingJob,
    User,
)

router = APIRouter(prefix="/api/overview", tags=["overview"])


@router.get("")
def overview(workspace_id: UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    require_workspace(db, user, workspace_id)
    projects = db.query(Project).filter(Project.workspace_id == workspace_id).all()
    project_ids = [p.id for p in projects]
    empty = UUID(int=0)
    ids = project_ids or [empty]
    datasets = db.query(Dataset).filter(Dataset.project_id.in_(ids)).count()
    experiments = db.query(Experiment).filter(Experiment.project_id.in_(ids)).all()
    models = db.query(RegisteredModel).filter(RegisteredModel.project_id.in_(ids)).count()
    deployments = db.query(Deployment).filter(Deployment.project_id.in_(ids)).all()
    running = [d for d in deployments if d.status == "running" and d.last_health_ok]
    pred_count = 0
    if deployments:
        pred_count = db.query(PredictionLog).filter(PredictionLog.deployment_id.in_([d.id for d in deployments])).count()
    failed = db.query(TrainingJob).filter(TrainingJob.project_id.in_(ids), TrainingJob.status == "failed").count()
    drift_alerts = db.query(DriftReport).filter(DriftReport.project_id.in_(ids), DriftReport.status == "drifted").count()

    exp_compare = [
        {
            "name": e.name,
            "algorithm": e.algorithm,
            "metric": (e.evaluation or {}).get("primary_metric"),
            "metrics": e.metrics,
        }
        for e in experiments
    ]
    return {
        "projects": len(projects),
        "datasets": datasets,
        "experiments": len(experiments),
        "registered_models": models,
        "production_deployments": len(running),
        "prediction_requests": pred_count,
        "failed_training_runs": failed,
        "drift_alerts": drift_alerts,
        "experiment_comparison": exp_compare,
        "deployment_status": [
            {"id": str(d.id), "name": d.name, "status": d.status, "healthy": d.last_health_ok} for d in deployments
        ],
    }
