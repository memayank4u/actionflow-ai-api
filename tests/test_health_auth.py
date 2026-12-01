from __future__ import annotations

from fastapi.testclient import TestClient

from tests.conftest import register_and_login


def test_health_endpoint(client: TestClient) -> None:
    res = client.get("/health")
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "ok"
    assert data["database"] == "connected"
    assert data["ai_provider"] == "mock"


def test_register_login_and_me(client: TestClient) -> None:
    headers, user = register_and_login(
        client,
        name="Alex Doe",
        email="alex@example.com",
        timezone="Asia/Kolkata",
    )
    assert user["email"] == "alex@example.com"
    assert user["timezone"] == "Asia/Kolkata"

    me_res = client.get("/auth/me", headers=headers)
    assert me_res.status_code == 200
    assert me_res.json()["id"] == user["id"]

    login_res = client.post(
        "/auth/login",
        json={"email": "ALEX@example.com", "password": "StrongPass123!"},
    )
    assert login_res.status_code == 200
    assert "access_token" in login_res.json()


def test_duplicate_email_and_bad_credentials(client: TestClient) -> None:
    register_and_login(client, email="dup@example.com")

    dup = client.post(
        "/auth/register",
        json={
            "name": "Other",
            "email": "dup@example.com",
            "password": "StrongPass123!",
            "timezone": "UTC",
        },
    )
    assert dup.status_code == 409
    assert dup.json()["error"]["code"] == "EMAIL_EXISTS"

    bad_pw = client.post(
        "/auth/login",
        json={"email": "dup@example.com", "password": "WrongPassword!"},
    )
    assert bad_pw.status_code == 401
    assert bad_pw.json()["error"]["code"] == "INVALID_CREDENTIALS"


def test_auth_required_and_invalid_timezone(client: TestClient) -> None:
    unauth = client.get("/auth/me")
    assert unauth.status_code == 401

    bad_token = client.get("/auth/me", headers={"Authorization": "Bearer invalid.jwt.token"})
    assert bad_token.status_code == 401

    bad_tz = client.post(
        "/auth/register",
        json={
            "name": "Bad TZ",
            "email": "badtz@example.com",
            "password": "StrongPass123!",
            "timezone": "Mars/Olympus",
        },
    )
    assert bad_tz.status_code == 422
