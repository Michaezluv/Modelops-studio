from __future__ import annotations

import io
from pathlib import Path

import pandas as pd

from app.config import get_settings
from app.database import SessionLocal
from app.ml.profile import infer_schema, profile_dataframe
from app.ml.validation import DEFAULT_RULES
from app.models import (
    Dataset,
    DatasetVersion,
    Organisation,
    OrganisationMember,
    PlatformSetting,
    Project,
    ProjectPermission,
    User,
    ValidationRuleSet,
    Workspace,
    WorkspaceMember,
)
from app.security import hash_password
from app.storage import get_storage


def _demo_dir() -> Path:
    candidates = [
        Path("/app/data/demo"),
        Path(__file__).resolve().parents[2] / "data" / "demo",
        Path("data/demo"),
    ]
    for c in candidates:
        if (c / "synthetic_churn_train.csv").exists():
            return c
    return candidates[1]


def seed() -> None:
    settings = get_settings()
    if not settings.seed_demo:
        return
    db = SessionLocal()
    try:
        if db.query(User).filter(User.email == settings.demo_email.lower()).first():
            return
        user = User(
            email=settings.demo_email.lower(),
            full_name=settings.demo_full_name,
            password_hash=hash_password(settings.demo_password),
            is_platform_admin=True,
        )
        db.add(user)
        db.flush()
        org = Organisation(name="ModelOps Demo Org", slug="modelops-demo")
        db.add(org)
        db.flush()
        db.add(OrganisationMember(organisation_id=org.id, user_id=user.id, role="owner"))
        ws = Workspace(organisation_id=org.id, name="Production Workspace", slug="production")
        db.add(ws)
        db.flush()
        db.add(WorkspaceMember(workspace_id=ws.id, user_id=user.id, role="admin"))
        project = Project(
            workspace_id=ws.id,
            name="Synthetic Churn Classifier",
            description="Demo project using clearly identified synthetic customer-churn data.",
            created_by=user.id,
        )
        db.add(project)
        db.flush()
        db.add(ProjectPermission(project_id=project.id, user_id=user.id, role="owner"))
        db.add(
            ValidationRuleSet(
                project_id=project.id,
                name="Churn validation",
                rules={
                    **DEFAULT_RULES,
                    "expected_columns": [
                        "customer_id",
                        "tenure_months",
                        "monthly_charges",
                        "support_tickets",
                        "contract_type",
                        "internet_service",
                        "paperless_billing",
                        "churn",
                    ],
                    "allowed_categories": {
                        "contract_type": ["month-to-month", "one-year", "two-year"],
                        "internet_service": ["dsl", "fiber", "none"],
                        "paperless_billing": ["yes", "no"],
                    },
                    "numeric_ranges": {
                        "tenure_months": {"min": 0, "max": 120},
                        "monthly_charges": {"min": 0, "max": 250},
                        "support_tickets": {"min": 0, "max": 30},
                    },
                    "target_column": "churn",
                    "max_missing_fraction": 0.2,
                    "allow_duplicate_rows": True,
                },
            )
        )
        db.merge(PlatformSetting(key="limits", value={"max_upload_bytes": settings.max_upload_bytes, "max_dataset_rows": settings.max_dataset_rows}))
        db.merge(
            PlatformSetting(
                key="promotion",
                value={"require_validation_pass": True, "production_min_metrics": {"classification": {"f1": 0.30}}},
            )
        )

        demo_dir = _demo_dir()
        storage = get_storage()
        for name, filename, desc in [
            ("synthetic_churn_baseline", "synthetic_churn_train.csv", "SYNTHETIC baseline classification dataset"),
            ("synthetic_churn_drifted", "synthetic_churn_drifted.csv", "SYNTHETIC drifted dataset for drift checks"),
        ]:
            path = demo_dir / filename
            if not path.exists():
                continue
            raw = path.read_bytes()
            df = pd.read_csv(io.BytesIO(raw))
            ds = Dataset(project_id=project.id, name=name, description=desc, created_by=user.id)
            db.add(ds)
            db.flush()
            key = f"datasets/{project.id}/{ds.id}/v1.csv"
            storage.put_bytes(key, raw)
            features = [c for c in df.columns if c not in {"customer_id", "churn"}]
            db.add(
                DatasetVersion(
                    dataset_id=ds.id,
                    version=1,
                    storage_key=key,
                    original_filename=filename,
                    row_count=int(len(df)),
                    column_count=int(df.shape[1]),
                    schema_json=infer_schema(df),
                    profile_json=profile_dataframe(df),
                    target_column="churn",
                    feature_columns=features,
                    split_config={"test_size": 0.2, "random_seed": 42},
                    created_by=user.id,
                )
            )
        db.commit()
        print("Seeded demo user and synthetic project")
    finally:
        db.close()


if __name__ == "__main__":
    seed()
