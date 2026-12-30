def test_register_login_logout(client):
    res = client.post(
        "/api/auth/register",
        json={
            "email": "alice@example.com",
            "password": "Password123!",
            "full_name": "Alice",
            "organisation_name": "Alice Org",
        },
    )
    assert res.status_code == 200
    assert "access_token" in res.json()
    bad = client.post("/api/auth/login", json={"email": "alice@example.com", "password": "wrong-password"})
    assert bad.status_code == 401
    ok = client.post("/api/auth/login", json={"email": "alice@example.com", "password": "Password123!"})
    assert ok.status_code == 200
    token = ok.json()["access_token"]
    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["email"] == "alice@example.com"
    out = client.post("/api/auth/logout", headers={"Authorization": f"Bearer {token}"})
    assert out.status_code == 200


def test_unauthenticated_rejected(client):
    res = client.get("/api/projects")
    assert res.status_code == 401
