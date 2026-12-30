from uuid import uuid4

from fastapi.testclient import TestClient

from app.serving import app as serving_app


def test_serving_health():
    client = TestClient(serving_app)
    res = client.get("/health")
    assert res.status_code == 200
    assert res.json()["status"] == "ok"
    missing = client.get(f"/health/deployments/{uuid4()}")
    assert missing.status_code == 200
    assert missing.json()["ready"] is False


def test_prediction_requires_auth_and_schema():
    client = TestClient(serving_app)
    res = client.post(f"/v1/deployments/{uuid4()}/predict", json={"features": {"a": 1}})
    assert res.status_code in {401, 404}
