from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import get_current_user, require_project
from app.ml.validation import DEFAULT_RULES, validate_dataframe
from app.models import Dataset, DatasetVersion, User, ValidationReport, ValidationRuleSet
from app.schemas import ValidationRulesUpdate
from app.services.training import load_dataset_frame

router = APIRouter(prefix="/api/validation", tags=["validation"])


@router.get("/rules/{project_id}")
def get_rules(project_id: UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    require_project(db, user, project_id)
    row = db.query(ValidationRuleSet).filter(ValidationRuleSet.project_id == project_id).first()
    if not row:
        return {"name": "Default rules", "rules": DEFAULT_RULES}
    return {"id": str(row.id), "name": row.name, "rules": row.rules}


@router.put("/rules/{project_id}")
def put_rules(project_id: UUID, body: ValidationRulesUpdate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    require_project(db, user, project_id, min_role="data_scientist")
    row = db.query(ValidationRuleSet).filter(ValidationRuleSet.project_id == project_id).first()
    if not row:
        row = ValidationRuleSet(project_id=project_id, name=body.name, rules=body.rules)
        db.add(row)
    else:
        row.name = body.name
        row.rules = body.rules
    db.commit()
    return {"ok": True, "rules": row.rules}


@router.post("/run/{version_id}")
def run_validation(version_id: UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    version = db.get(DatasetVersion, version_id)
    if not version:
        raise HTTPException(status_code=404, detail="Dataset version not found")
    dataset = db.get(Dataset, version.dataset_id)
    project = require_project(db, user, dataset.project_id, min_role="data_scientist")
    rules_row = db.query(ValidationRuleSet).filter(ValidationRuleSet.project_id == project.id).first()
    rules = dict(rules_row.rules) if rules_row else dict(DEFAULT_RULES)
    if version.target_column:
        rules["target_column"] = version.target_column
    previous = (
        db.query(DatasetVersion)
        .filter(DatasetVersion.dataset_id == dataset.id, DatasetVersion.version < version.version)
        .order_by(DatasetVersion.version.desc())
        .first()
    )
    df = load_dataset_frame(version)
    result = validate_dataframe(df, rules, previous.schema_json if previous else None)
    report = ValidationReport(
        dataset_version_id=version.id,
        rule_set_id=rules_row.id if rules_row else None,
        status=result["status"],
        summary=result["summary"],
        checks=result["checks"],
        created_by=user.id,
    )
    db.add(report)
    db.commit()
    db.refresh(report)
    return {
        "id": str(report.id),
        "status": report.status,
        "summary": report.summary,
        "checks": report.checks,
        "created_at": report.created_at.isoformat(),
    }


@router.get("/reports")
def list_reports(project_id: UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    require_project(db, user, project_id)
    versions = (
        db.query(DatasetVersion)
        .join(Dataset, Dataset.id == DatasetVersion.dataset_id)
        .filter(Dataset.project_id == project_id)
        .all()
    )
    ids = [v.id for v in versions]
    reports = (
        db.query(ValidationReport)
        .filter(ValidationReport.dataset_version_id.in_(ids or [UUID(int=0)]))
        .order_by(ValidationReport.created_at.desc())
        .all()
    )
    return [
        {
            "id": str(r.id),
            "dataset_version_id": str(r.dataset_version_id),
            "status": r.status,
            "summary": r.summary,
            "checks": r.checks,
            "created_at": r.created_at.isoformat(),
        }
        for r in reports
    ]
