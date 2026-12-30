from datetime import datetime
from typing import Any, Optional
from uuid import UUID

from pydantic import BaseModel, Field, field_validator


def _normalize_email(value: str) -> str:
    email = value.strip().lower()
    if "@" not in email or "." not in email.split("@")[-1]:
        raise ValueError("Invalid email address")
    return email


class RegisterRequest(BaseModel):
    email: str
    password: str = Field(min_length=8)
    full_name: str = Field(min_length=1, max_length=200)
    organisation_name: str = Field(min_length=1, max_length=200)

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str) -> str:
        return _normalize_email(value)


class LoginRequest(BaseModel):
    email: str
    password: str

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str) -> str:
        return _normalize_email(value)


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class UserOut(BaseModel):
    id: UUID
    email: str
    full_name: str
    is_platform_admin: bool

    class Config:
        from_attributes = True


class OrgOut(BaseModel):
    id: UUID
    name: str
    slug: str
    role: str


class WorkspaceOut(BaseModel):
    id: UUID
    organisation_id: UUID
    name: str
    slug: str
    role: str


class ProjectCreate(BaseModel):
    workspace_id: UUID
    name: str = Field(min_length=1, max_length=200)
    description: str = ""


class ProjectUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None


class ProjectOut(BaseModel):
    id: UUID
    workspace_id: UUID
    name: str
    description: str
    created_by: UUID
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class DatasetConfigUpdate(BaseModel):
    target_column: Optional[str] = None
    feature_columns: Optional[list[str]] = None
    split_config: Optional[dict[str, Any]] = None


class ValidationRulesUpdate(BaseModel):
    name: str = "Default rules"
    rules: dict[str, Any]


class TrainingRequest(BaseModel):
    project_id: UUID
    dataset_version_id: UUID
    name: str
    task_type: str
    algorithm: str
    target_column: str
    feature_columns: list[str]
    test_size: float = 0.2
    random_seed: int = 42
    cv_folds: int = 3
    hyperparameters: dict[str, Any] = Field(default_factory=dict)
    preprocessing: dict[str, Any] = Field(
        default_factory=lambda: {
            "missing_numeric": "median",
            "missing_categorical": "most_frequent",
            "encoding": "onehot",
            "scaling": "standard",
        }
    )


class RegisterModelRequest(BaseModel):
    experiment_id: UUID
    name: str
    description: str = ""


class StageChangeRequest(BaseModel):
    stage: str
    reason: str = ""


class DeployRequest(BaseModel):
    project_id: UUID
    model_version_id: UUID
    name: str
    config: dict[str, Any] = Field(default_factory=dict)


class PredictRequest(BaseModel):
    features: dict[str, Any]
    label: Optional[str] = None


class DriftRequest(BaseModel):
    project_id: UUID
    reference_dataset_version_id: UUID
    current_dataset_version_id: Optional[UUID] = None
    deployment_id: Optional[UUID] = None
    thresholds: dict[str, Any] = Field(
        default_factory=lambda: {
            "psi": 0.2,
            "ks_pvalue": 0.05,
            "chi2_pvalue": 0.05,
            "missing_delta": 0.1,
            "prediction_psi": 0.2,
        }
    )


class RetrainRequest(BaseModel):
    project_id: UUID
    model_id: UUID
    dataset_version_id: UUID
    trigger: str = "manual"


class ScheduleRequest(BaseModel):
    project_id: UUID
    model_id: UUID
    dataset_id: UUID
    interval_minutes: int = 1440
    enabled: bool = True


class SettingsUpdate(BaseModel):
    max_upload_bytes: Optional[int] = None
    max_dataset_rows: Optional[int] = None
    production_min_metrics: Optional[dict[str, float]] = None
    require_validation_pass: Optional[bool] = None


class SelectExperimentRequest(BaseModel):
    criteria: str = "highest primary metric"
