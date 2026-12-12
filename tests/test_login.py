def test_login_success(client):
    res = client.post("/api/auth/login", json={"login": "walseg01", "password": "walseg01"})
    assert res.status_code == 200
    body = res.json()
    assert body["ok"] is True
    assert body["profile"]["login"] == "walseg01"
    me = client.get("/api/auth/me")
    assert me.status_code == 200
    assert me.json()["profile"]["login"] == "walseg01"


def test_login_fail(client):
    res = client.post("/api/auth/login", json={"login": "walseg01", "password": "wrong"})
    assert res.json()["ok"] is False
