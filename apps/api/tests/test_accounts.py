from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from secrets import token_urlsafe
from threading import Barrier
from uuid import uuid4

import pytest
from argon2 import PasswordHasher
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy import delete, select, text, update
from sqlalchemy.exc import IntegrityError

from app import main
from app.database import Settings, database_engine
from app.models import LoginSession, User

REGISTER = "/api/v1/auth/register"
LOGIN = "/api/v1/auth/login"
ME = "/api/v1/auth/me"
LOGOUT = "/api/v1/auth/logout"
PROFILE = "/api/v1/profile"
ORIGIN = "http://127.0.0.1:5173"
PROFILE_INPUT = {
    "college_name": "  Test College  ",
    "degree": "B.Tech",
    "department": "Computing",
    "graduation_year": 2026,
    "technical_skills": ["Python", "SQL"],
}


@pytest.fixture
def account():
    return {
        "email": f"{uuid4().hex}@example.com",
        "full_name": "Test Principal",
        "password": token_urlsafe(24),
    }


@pytest.fixture
def client(monkeypatch, account):
    monkeypatch.setenv("PLACEPILOT_ENVIRONMENT", "development")
    monkeypatch.setenv("PLACEPILOT_WEB_ORIGIN", ORIGIN)
    monkeypatch.setenv("PLACEPILOT_SESSION_HOURS", "12")
    monkeypatch.setattr(main, "database_engine", lambda: database_engine(test=True))
    with TestClient(main.app, headers={"Origin": ORIGIN}) as client:
        engine = main.app.state.engine
        with engine.connect() as connection:
            assert connection.execute(text("SELECT current_database(), current_user")).one() == (
                "placepilot_test", "placepilot_test"
            )
        try:
            yield client
        finally:
            with engine.begin() as connection:
                connection.execute(delete(User).where(User.email == account["email"]))


def csrf(response):
    return {"X-CSRF-Token": response.json()["csrf_token"]}


def test_registration_login_and_hashes(client, account, caplog):
    response = client.post(REGISTER, json={**account, "email": f" {account['email'].upper()} "})
    assert response.status_code == 201
    assert response.json()["email"] == account["email"]
    assert response.headers["cache-control"] == "no-store"
    assert set(response.json()) == {"id", "full_name", "email", "csrf_token"}
    cookie = response.headers["set-cookie"].lower()
    assert all(flag in cookie for flag in ("httponly", "samesite=strict", "path=/", "max-age=43200"))
    assert "domain=" not in cookie and "secure" not in cookie
    token = client.cookies["placepilot_session"]
    assert token not in response.text
    with main.app.state.engine.connect() as connection:
        stored = connection.scalar(select(User.password_hash).where(User.email == account["email"]))
        assert stored.startswith("$argon2id$")
        assert PasswordHasher().verify(stored, account["password"])
        digest = connection.scalar(select(LoginSession.token_hash).join(User).where(
            User.email == account["email"]
        ))
        assert digest == sha256(token.encode()).hexdigest()
    assert client.get(ME).json() == response.json()
    login = client.post(LOGIN, json={"email": account["email"].upper(), "password": account["password"]})
    assert login.status_code == 200
    assert login.json()["id"] == response.json()["id"]
    assert login.json()["csrf_token"] != response.json()["csrf_token"]
    assert client.cookies["placepilot_session"] != token
    assert account["password"] not in response.text + login.text + caplog.text
    client.cookies.clear()
    client.cookies.set("placepilot_session", token)
    assert client.get(ME).status_code == 401


def test_duplicate_and_database_constraint(client, account):
    assert client.post(REGISTER, json=account).status_code == 201
    duplicate = client.post(REGISTER, json={**account, "email": account["email"].upper()})
    assert duplicate.status_code == 409
    with pytest.raises(IntegrityError), main.app.state.engine.begin() as connection:
        connection.execute(User.__table__.insert().values(
            email=account["email"], full_name="Duplicate", password_hash="unused"
        ))


def test_concurrent_registration(client, account):
    barrier = Barrier(2)

    def submit(email):
        with_client = TestClient(main.app, headers={"Origin": ORIGIN})
        try:
            barrier.wait(timeout=5)
            return with_client.post(REGISTER, json={**account, "email": email}).status_code
        finally:
            with_client.close()

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(submit, [account["email"], account["email"].upper()]))
    assert sorted(results) == [201, 409]


def test_invalid_credentials_and_limit(client, account):
    assert client.post(REGISTER, json=account).status_code == 201
    client.cookies.clear()
    credentials = {"email": account["email"], "password": token_urlsafe(20)}
    unknown = client.post(LOGIN, json={**credentials, "email": f"{uuid4().hex}@example.com"})
    for _ in range(9):
        wrong = client.post(LOGIN, json=credentials)
        assert wrong.status_code == unknown.status_code == 401
        assert wrong.json()["code"] == unknown.json()["code"] == "invalid_credentials"
        assert wrong.json()["message"] == unknown.json()["message"]
        assert "set-cookie" not in wrong.headers
    assert client.post(LOGIN, json=credentials).status_code == 429


@pytest.mark.parametrize("invalid", [
    {"full_name": " "}, {"email": "bad"}, {"password": "short"},
    {"password": " " * 12}, {"password": "x" * 129}, {"user_id": "other"},
])
def test_validation_redacts_input(client, account, invalid, caplog):
    data = {**account, **invalid}
    response = client.post(REGISTER, json=data)
    assert response.status_code == 422
    assert set(response.json()) == {"code", "message", "request_id"}
    assert data["password"] not in response.text + caplog.text


def test_unauthorized(client):
    for method, path in [("GET", ME), ("GET", PROFILE), ("PUT", PROFILE), ("POST", LOGOUT)]:
        response = client.request(method, path, json=PROFILE_INPUT if method == "PUT" else None)
        assert response.status_code == 401
    client.cookies.set("placepilot_session", token_urlsafe(32))
    assert client.get(ME).status_code == 401


def test_expiration(client, account):
    assert client.post(REGISTER, json=account).status_code == 201
    past = datetime.now(timezone.utc) - timedelta(hours=1)
    with main.app.state.engine.begin() as connection:
        connection.execute(update(LoginSession).where(
            LoginSession.token_hash == sha256(client.cookies["placepilot_session"].encode()).hexdigest()
        ).values(created_at=past - timedelta(hours=1), expires_at=past))
    assert client.get(ME).status_code == 401
    assert client.get(PROFILE).status_code == 401


def test_logout_revokes_session(client, account):
    registered = client.post(REGISTER, json=account)
    token = client.cookies["placepilot_session"]
    response = client.post(LOGOUT, headers=csrf(registered))
    assert response.status_code == 204 and not response.content
    assert "Max-Age=0" in response.headers["set-cookie"]
    assert client.get(ME).status_code == 401
    client.cookies.set("placepilot_session", token)
    assert client.get(ME).status_code == 401


def test_origin_and_csrf(client, account):
    client.headers.pop("Origin")
    for path, data in [(REGISTER, account), (LOGIN, {"email": account["email"], "password": account["password"]})]:
        assert client.post(path, json=data).status_code == 403
        assert client.post(path, json=data, headers={"Origin": ORIGIN + ".invalid"}).status_code == 403
    client.headers["Origin"] = ORIGIN
    registered = client.post(REGISTER, json=account)
    for headers in [{}, {"X-CSRF-Token": "wrong"}, {**csrf(registered), "Origin": "https://example.org"}]:
        assert client.put(PROFILE, json=PROFILE_INPUT, headers=headers).status_code == 403
        assert client.post(LOGOUT, headers=headers).status_code == 403
    assert client.get(ME).status_code == 200
    assert client.get(PROFILE).status_code == 404


def test_profile_creation_validation_and_update(client, account):
    headers = csrf(client.post(REGISTER, json=account))
    assert client.get(PROFILE).json()["code"] == "profile_missing"
    for invalid in [{"graduation_year": "2026"}, {"graduation_year": 2101}, {"department": " "},
                    {"technical_skills": ["SQL", " sql "]}, {"technical_skills": [""]},
                    {"technical_skills": ["x"] * 51}, {"college_name": "a\x00b"}]:
        assert client.put(PROFILE, headers=headers, json={**PROFILE_INPUT, **invalid}).status_code == 422
    created = client.put(PROFILE, json=PROFILE_INPUT, headers=headers)
    assert created.status_code == 200
    assert created.json()["college_name"] == "Test College"
    assert client.get(PROFILE).json() == created.json()
    updated = {**created.json(), "department": "Engineering", "technical_skills": []}
    assert client.put(PROFILE, json=updated, headers=headers).status_code == 200
    assert client.get(PROFILE).json() == updated


def test_cross_student_isolation(client, account):
    first = client.post(REGISTER, json=account)
    assert client.put(PROFILE, json=PROFILE_INPUT, headers=csrf(first)).status_code == 200
    other = {**account, "email": f"{uuid4().hex}@example.com"}
    with main.app.state.engine.connect() as connection:
        assert connection.scalar(text("SELECT current_database()")) == "placepilot_test"
    second = TestClient(main.app, headers={"Origin": ORIGIN})
    try:
        registered = second.post(REGISTER, json=other)
        assert second.get(PROFILE).status_code == 404
        assert second.put(PROFILE, json=PROFILE_INPUT, headers=csrf(first)).status_code == 403
        forged = {**PROFILE_INPUT, "user_id": first.json()["id"]}
        assert second.put(PROFILE, json=forged, headers=csrf(registered)).status_code == 422
        changed = {**PROFILE_INPUT, "degree": "M.Tech"}
        assert second.put(PROFILE, json=changed, headers=csrf(registered)).status_code == 200
        assert second.get(PROFILE).json()["degree"] == "M.Tech"
        assert client.get(PROFILE).json()["degree"] == "B.Tech"
        assert second.get(PROFILE + "/" + first.json()["id"]).status_code == 404
    finally:
        second.close()
        with main.app.state.engine.begin() as connection:
            connection.execute(delete(User).where(User.email == other["email"]))


def test_production_cookie(client, account, monkeypatch):
    monkeypatch.setenv("PLACEPILOT_ENVIRONMENT", "production")
    with pytest.raises(ValidationError):
        Settings()
    origin = "https://app.example.org"
    monkeypatch.setenv("PLACEPILOT_WEB_ORIGIN", origin)
    monkeypatch.setattr(main.app.state, "settings", Settings())
    secure = TestClient(main.app, base_url=origin, headers={"Origin": origin})
    try:
        response = secure.post(REGISTER, json=account)
        assert response.status_code == 201
        cookie = response.headers["set-cookie"]
        assert cookie.startswith("__Host-placepilot=")
        assert "Secure" in cookie and "HttpOnly" in cookie and "SameSite=strict" in cookie
        assert "Path=/" in cookie and "Domain=" not in cookie
        assert secure.get(ME).status_code == 200
        assert "Secure" in secure.post(LOGOUT, headers=csrf(response)).headers["set-cookie"]
    finally:
        secure.close()
