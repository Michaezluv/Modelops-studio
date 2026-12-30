from functools import lru_cache
from typing import List

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_name: str = "ModelOps Studio"
    environment: str = "local"
    log_level: str = "INFO"
    secret_key: str = Field(default="local-only-change-me-modelops-studio-dev-secret")
    access_token_expire_minutes: int = 480
    refresh_token_expire_days: int = 7

    database_url: str = "postgresql+psycopg://modelops:modelops_local_only@localhost:5432/modelops"
    redis_url: str = "redis://localhost:6379/0"

    storage_backend: str = "local"
    storage_local_root: str = "/tmp/modelops-storage"
    s3_endpoint_url: str = ""
    s3_bucket: str = "modelops"
    s3_access_key: str = ""
    s3_secret_key: str = ""
    s3_region: str = "us-east-1"

    mlflow_tracking_uri: str = "http://localhost:5000"
    mlflow_experiment_prefix: str = "modelops"

    serving_base_url: str = "http://localhost:8001"
    serving_public_url: str = "http://localhost:8001"
    prediction_rate_limit_per_minute: int = 60

    max_upload_bytes: int = 52_428_800
    max_dataset_rows: int = 200_000

    cors_origins: str = "http://localhost:3000,http://127.0.0.1:3000"

    seed_demo: bool = True
    demo_email: str = "demo@modelops.local"
    demo_password: str = "DemoPass123!"
    demo_full_name: str = "Demo Operator"

    @property
    def cors_origin_list(self) -> List[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
