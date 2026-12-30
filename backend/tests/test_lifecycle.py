import io

from app.database import SessionLocal
from app.services.training import run_training_job


SYN_CSV = None


def _synthetic_csv() -> bytes:
    rng_rows = []
    for i in range(120):
        tenure = (i % 60) + 1
        charges = 40 + (i % 50)
        tickets = i % 5
        contract = ["month-to-month", "one-year", "two-year"][i % 3]
        churn = 1 if tickets >= 3 or contract == "month-to-month" and tenure < 12 else 0
        rng_rows.append(f"{tenure},{charges},{tickets},{contract},{churn}")
    header = "tenure_months,monthly_charges,support_tickets,contract_type,churn\n"
    return (header + "\n".join(rng_rows)).encode()


def test_full_lifecycle(client, auth_header):
    ws = client.get("/api/workspaces", headers=auth_header).json()[0]
    project = client.post(
        "/api/projects",
        headers=auth_header,
        json={"workspace_id": ws["id"], "name": "Lifecycle", "description": "synthetic"},
    ).json()
    files = {"file": ("synthetic.csv", io.BytesIO(_synthetic_csv()), "text/csv")}
    uploaded = client.post(
        "/api/datasets/upload",
        headers=auth_header,
        data={"project_id": project["id"], "name": "synthetic_lifecycle", "description": "SYNTHETIC"},
        files=files,
    ).json()
    version_id = uploaded["version_id"]
    client.patch(
        f"/api/datasets/versions/{version_id}",
        headers=auth_header,
        json={
            "target_column": "churn",
            "feature_columns": ["tenure_months", "monthly_charges", "support_tickets", "contract_type"],
        },
    )
    report = client.post(f"/api/validation/run/{version_id}", headers=auth_header).json()
    assert report["status"] in {"passed", "warning"}

    job = client.post(
        "/api/training-jobs",
        headers=auth_header,
        json={
            "project_id": project["id"],
            "dataset_version_id": version_id,
            "name": "lifecycle-rf",
            "task_type": "classification",
            "algorithm": "random_forest",
            "target_column": "churn",
            "feature_columns": ["tenure_months", "monthly_charges", "support_tickets", "contract_type"],
            "test_size": 0.25,
            "random_seed": 7,
            "cv_folds": 2,
            "hyperparameters": {"n_estimators": 20, "max_depth": 4},
            "preprocessing": {
                "missing_numeric": "median",
                "missing_categorical": "most_frequent",
                "encoding": "onehot",
                "scaling": "standard",
            },
        },
    ).json()
    db = SessionLocal()
    run_training_job(db, job["id"])
    db.close()
    status = client.get(f"/api/training-jobs/{job['id']}", headers=auth_header).json()
    assert status["status"] == "succeeded", status
    experiments = client.get(f"/api/experiments?project_id={project['id']}", headers=auth_header).json()
    assert experiments
    exp = experiments[0]
    assert "f1" in exp["metrics"]
    assert exp["mlflow_run_id"]

    registered = client.post(
        "/api/registry/register",
        headers=auth_header,
        json={"experiment_id": exp["id"], "name": "lifecycle-model"},
    ).json()
    promote = client.post(
        f"/api/registry/versions/{registered['version_id']}/stage",
        headers=auth_header,
        json={"stage": "Production", "reason": "lifecycle"},
    )
    assert promote.status_code == 200, promote.text

    deployed = client.post(
        "/api/deployments",
        headers=auth_header,
        json={"project_id": project["id"], "model_version_id": registered["version_id"], "name": "lifecycle-dep"},
    )
    # Serving may not be running during unit/integration tests; status must not be falsely "running".
    if deployed.status_code == 200:
        body = deployed.json()
        if not body.get("healthy"):
            assert body["status"] != "running"
