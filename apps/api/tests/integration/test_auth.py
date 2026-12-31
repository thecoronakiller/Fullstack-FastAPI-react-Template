from unittest.mock import patch


def test_register_login_and_me(client, reg_payload):
    reg = client.post("/api/auth/register", json=reg_payload)
    assert reg.status_code == 201
    token = reg.json()["access_token"]

    # Duplicate email rejected
    dup = client.post("/api/auth/register", json=reg_payload)
    assert dup.status_code == 409

    # Login succeeds
    login = client.post("/api/auth/login", json={"email": reg_payload["email"], "password": reg_payload["password"]})
    assert login.status_code == 200

    # Wrong password & unknown email rejected
    assert client.post("/api/auth/login", json={"email": reg_payload["email"], "password": "wrongpassword"}).status_code == 401
    assert client.post("/api/auth/login", json={"email": "nobody@example.com", "password": "wrongpassword"}).status_code == 401

    # Profile read & security / cache-control headers
    headers = {"Authorization": f"Bearer {token}"}
    me = client.get("/api/auth/me", headers=headers)
    assert me.status_code == 200
    assert me.json()["email"] == reg_payload["email"]
    assert me.headers["X-Content-Type-Options"] == "nosniff"
    assert me.headers["X-Frame-Options"] == "DENY"
    assert "default-src 'none'" in me.headers["Content-Security-Policy"]
    assert "Permissions-Policy" in me.headers
    assert me.headers["Cache-Control"] == "no-store"
    assert me.headers["Pragma"] == "no-cache"

    # Profile update validation (rejects invalid username / empty name / extra fields)
    assert client.patch("/api/auth/me", headers=headers, json={"username": "../bad<script>"}).status_code == 422
    assert client.patch("/api/auth/me", headers=headers, json={"name": "   "}).status_code == 422
    assert client.patch("/api/auth/me", headers=headers, json={"name": "Ok", "is_admin": True}).status_code == 422

    upd = client.patch("/api/auth/me", headers=headers, json={"name": "Updated Name", "username": "valid_user"})
    assert upd.status_code == 200
    assert upd.json()["name"] == "Updated Name"
    assert upd.json()["username"] == "valid_user"


def test_overlong_password_rejected_without_500(client, reg_payload):
    too_long = "a" * 73
    bad_reg = {**reg_payload, "password": too_long}
    assert client.post("/api/auth/register", json=bad_reg).status_code == 422
    assert client.post("/api/auth/login", json={"email": reg_payload["email"], "password": too_long}).status_code == 422


def test_malformed_email_and_whitespace_password_rejected(client, reg_payload):
    assert client.post("/api/auth/register", json={**reg_payload, "email": "a@."}).status_code == 422
    assert client.post("/api/auth/register", json={**reg_payload, "email": "bad\r\n@example.com"}).status_code == 422
    assert client.post("/api/auth/register", json={**reg_payload, "password": "        "}).status_code == 422
    assert client.post("/api/auth/register", json={**reg_payload, "password": "goodpass\n"}).status_code == 422


def test_logout_revokes_token(client, auth_headers):
    assert client.get("/api/auth/me", headers=auth_headers).status_code == 200
    assert client.post("/api/auth/logout", headers=auth_headers).status_code == 204
    assert client.get("/api/auth/me", headers=auth_headers).status_code == 401


def test_password_change_revokes_all_sessions_immediately_and_allows_relogin(client, reg_payload):
    reg = client.post("/api/auth/register", json=reg_payload)
    old_headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}

    # A second concurrent session issued in the exact same second
    second_login = client.post(
        "/api/auth/login",
        json={"email": reg_payload["email"], "password": reg_payload["password"]},
    )
    second_headers = {"Authorization": f"Bearer {second_login.json()['access_token']}"}

    bad = client.post(
        "/api/auth/me/password",
        headers=old_headers,
        json={"current_password": "wrongpassword", "new_password": "newpassword123"},
    )
    assert bad.status_code == 400

    same = client.post(
        "/api/auth/me/password",
        headers=old_headers,
        json={"current_password": reg_payload["password"], "new_password": reg_payload["password"]},
    )
    assert same.status_code == 400

    ok = client.post(
        "/api/auth/me/password",
        headers=old_headers,
        json={"current_password": reg_payload["password"], "new_password": "newpassword123"},
    )
    assert ok.status_code == 204

    # Both the caller's token and the other same-second session token are immediately rejected
    assert client.get("/api/auth/me", headers=old_headers).status_code == 401
    assert client.get("/api/auth/me", headers=second_headers).status_code == 401

    # Immediate re-login within the same second succeeds and its token is accepted
    login = client.post("/api/auth/login", json={"email": reg_payload["email"], "password": "newpassword123"})
    assert login.status_code == 200
    new_headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
    assert client.get("/api/auth/me", headers=new_headers).status_code == 200


def test_per_account_login_rate_limiting_returns_429(client, reg_payload):
    client.post("/api/auth/register", json=reg_payload)
    with patch("src.routers.auth.hit_rate_limit", return_value=False):
        resp = client.post(
            "/api/auth/login",
            json={"email": reg_payload["email"], "password": reg_payload["password"]},
        )
    assert resp.status_code == 429
    assert resp.headers["Retry-After"] == "60"
