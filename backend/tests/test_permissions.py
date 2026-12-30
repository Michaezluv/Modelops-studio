def test_workspace_isolation(client):
    client.post(
        "/api/auth/register",
        json={"email": "one@example.com", "password": "Password123!", "full_name": "One", "organisation_name": "Org One"},
    )
    client.post(
        "/api/auth/register",
        json={"email": "two@example.com", "password": "Password123!", "full_name": "Two", "organisation_name": "Org Two"},
    )
    t1 = client.post("/api/auth/login", json={"email": "one@example.com", "password": "Password123!"}).json()["access_token"]
    t2 = client.post("/api/auth/login", json={"email": "two@example.com", "password": "Password123!"}).json()["access_token"]
    h1 = {"Authorization": f"Bearer {t1}"}
    h2 = {"Authorization": f"Bearer {t2}"}
    ws1 = client.get("/api/workspaces", headers=h1).json()[0]
    project = client.post(
        "/api/projects",
        headers=h1,
        json={"workspace_id": ws1["id"], "name": "Secret", "description": "private"},
    ).json()
    denied = client.get(f"/api/projects/{project['id']}", headers=h2)
    assert denied.status_code == 403
    listed = client.get("/api/projects", headers=h2).json()
    assert all(p["id"] != project["id"] for p in listed)
