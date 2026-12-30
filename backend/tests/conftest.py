import os
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

os.environ.setdefault("DATABASE_URL", "postgresql+psycopg://modelops:modelops_local_only@localhost:5432/modelops_test")
os.environ.setdefault("REDIS_URL", "redis://localhost:6379/1")
os.environ.setdefault("STORAGE_LOCAL_ROOT", "/tmp/modelops-test-storage")
os.environ.setdefault("MLFLOW_TRACKING_URI", "file:///tmp/modelops-test-mlruns")
os.environ.setdefault("SEED_DEMO", "false")
os.environ.setdefault("SECRET_KEY", "test-secret-key-modelops")
os.environ.setdefault("SERVING_BASE_URL", "http://localhost:8001")

from app.config import get_settings

get_settings.cache_clear()

from app.database import Base, engine
from app.main import app
from app import models  # noqa: F401


@pytest.fixture(scope="session", autouse=True)
def setup_db():
    Path("/tmp/modelops-test-storage").mkdir(parents=True, exist_ok=True)
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)


@pytest.fixture
def client():
    return TestClient(app)


@pytest.fixture
def auth_header(client):
    email = "tester@example.com"
    client.post(
        "/api/auth/register",
        json={
            "email": email,
            "password": "Password123!",
            "full_name": "Tester",
            "organisation_name": "Test Org",
        },
    )
    res = client.post("/api/auth/login", json={"email": email, "password": "Password123!"})
    token = res.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}
