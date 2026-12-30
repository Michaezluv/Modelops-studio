import io


CSV = """tenure_months,monthly_charges,support_tickets,contract_type,churn
1,29.5,0,month-to-month,1
12,70.1,2,one-year,0
24,80.0,1,two-year,0
3,99.9,4,month-to-month,1
8,55.0,1,one-year,0
"""


def _project(client, headers):
    ws = client.get("/api/workspaces", headers=headers).json()[0]
    project = client.post(
        "/api/projects",
        headers=headers,
        json={"workspace_id": ws["id"], "name": "P1", "description": "demo"},
    ).json()
    return project


def test_upload_preview_and_limits(client, auth_header):
    project = _project(client, auth_header)
    files = {"file": ("data.csv", io.BytesIO(CSV.encode()), "text/csv")}
    data = {"project_id": project["id"], "name": "sample", "description": "synthetic"}
    res = client.post("/api/datasets/upload", headers=auth_header, data=data, files=files)
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["profile"]["row_count"] == 5
    version = client.get(f"/api/datasets/versions/{body['version_id']}", headers=auth_header)
    assert version.status_code == 200
    assert version.json()["column_count"] == 5


def test_reject_non_csv(client, auth_header):
    project = _project(client, auth_header)
    files = {"file": ("notes.txt", io.BytesIO(b"hello"), "text/plain")}
    res = client.post(
        "/api/datasets/upload",
        headers=auth_header,
        data={"project_id": project["id"], "name": "bad"},
        files=files,
    )
    assert res.status_code == 400


def test_validation_retains_records(client, auth_header):
    project = _project(client, auth_header)
    files = {"file": ("data.csv", io.BytesIO(CSV.encode()), "text/csv")}
    uploaded = client.post(
        "/api/datasets/upload",
        headers=auth_header,
        data={"project_id": project["id"], "name": "sample"},
        files=files,
    ).json()
    client.patch(
        f"/api/datasets/versions/{uploaded['version_id']}",
        headers=auth_header,
        json={"target_column": "churn", "feature_columns": ["tenure_months", "monthly_charges"]},
    )
    report = client.post(f"/api/validation/run/{uploaded['version_id']}", headers=auth_header)
    assert report.status_code == 200
    assert report.json()["summary"]["records_retained"] is True
    names = [c["name"] for c in report.json()["checks"]]
    for required in [
        "missing_values",
        "unexpected_columns",
        "incorrect_types",
        "duplicates",
        "invalid_categoricals",
        "numerical_ranges",
        "target_leakage",
        "schema_changes",
    ]:
        assert required in names
