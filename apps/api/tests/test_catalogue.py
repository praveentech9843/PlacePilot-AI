from secrets import token_urlsafe
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, func, select, text
from sqlalchemy.orm import Session

from app import main
from app import publication
from app.database import database_engine
from app.models import Campaign, Claim, Company, Drive, Source, Target, User
from app.publication import publish, withdraw

ORIGIN = "http://127.0.0.1:5173"
CATALOGUE = "/api/v1/catalogue"
TARGET = "/api/v1/target"
ISSUE = "/api/v1/source-issues"
CHOICE = {"campaign": "tcs-india-nqt-2026", "version": 1, "goal": "Ninja"}


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(main, "database_engine", lambda: database_engine(test=True))
    monkeypatch.setenv("PLACEPILOT_WEB_ORIGIN", ORIGIN)
    with TestClient(main.app, headers={"Origin": ORIGIN}) as client:
        engine = main.app.state.engine
        with Session(engine) as db, db.begin():
            assert db.execute(text("SELECT current_database(), current_user")).one() == (
                "placepilot_test", "placepilot_test"
            )
            assert not db.scalar(select(func.count()).select_from(Company))
            publish(db)
        ids = []
        def register(browser):
            result = browser.post("/api/v1/auth/register", json={
                "email": f"{uuid4().hex}@example.com", "password": token_urlsafe(24), "full_name": "Test"
            })
            assert result.status_code == 201
            ids.append(result.json()["id"])
            browser.headers["X-CSRF-Token"] = result.json()["csrf_token"]
            assert browser.put("/api/v1/profile", json={
                "college_name": "Test", "degree": "Test", "department": "Test",
                "graduation_year": 2026, "technical_skills": ["SQL"]
            }).status_code == 200
        try:
            yield client, register
        finally:
            with engine.begin() as connection:
                connection.execute(delete(User).where(User.id.in_(ids)))
                for model in (Target, Drive, Claim, Source, Campaign, Company):
                    connection.execute(delete(model))


def test_authentication_and_read_only_catalogue(client):
    browser, register = client
    assert browser.get(CATALOGUE).status_code == 401
    assert browser.put(TARGET, json=CHOICE).status_code == 401
    assert browser.post(ISSUE, json={"campaign": CHOICE["campaign"], "version": 1,
                                     "claim": "A1", "description": "Review"}).status_code == 401
    register(browser)
    assert browser.put(CATALOGUE, json={}).status_code == 405
    assert browser.put(TARGET, json=CHOICE, headers={"X-CSRF-Token": ""}).status_code == 403
    assert browser.post(ISSUE, json={"campaign": CHOICE["campaign"], "version": 1, "claim": "A1",
                                     "description": "Review"}, headers={"Origin": "https://example.org"}).status_code == 403


def test_provenance_and_publication(client):
    browser, register = client
    register(browser)
    release = browser.get(CATALOGUE).json()["drives"][0]
    assert release["url"] == "https://www.tcs.com/careers/india/tcs-all-india-nqt-hiring"
    assert release["publisher"] == "Tata Consultancy Services"
    assert release["reviewed_on"] == "2026-12-29"
    assert release["cohort"] == "2024, 2025 and 2026"
    assert set(release["goals"]) == {"Digital", "Prime", "Ninja"}
    claims = {c["code"]: c for c in release["claims"]}
    assert all(c["locator"] for c in claims.values())
    assert "closed" in claims["A1"]["statement"]
    assert "unclear" in claims["A4"]["statement"]
    assert [c["minutes"] for c in claims.values() if c["minutes"]] == [190, 75, 25, 25, 25, 115, 25, 90]
    with Session(main.app.state.engine) as db, db.begin():
        with pytest.raises(ValueError):
            publish(db)
    assert browser.put(TARGET, json=CHOICE).status_code == 200
    with Session(main.app.state.engine) as db, db.begin():
        withdraw(db, "Withdrawal test")
    result = browser.get(CATALOGUE).json()
    assert result["drives"] == [] and result["selection"]["available"] is False
    assert browser.put(TARGET, json=CHOICE).status_code == 409


def test_incomplete_release_is_rejected(client, monkeypatch):
    monkeypatch.setattr(publication, "CLAIMS", publication.CLAIMS[:-1])
    with Session(main.app.state.engine) as db, pytest.raises(ValueError, match="missing"):
        publish(db)


def test_selection_and_invalid_combinations(client):
    browser, register = client
    register(browser)
    for invalid, status in [({"version": 2}, 409), ({"campaign": "invalid"}, 409),
                            ({"goal": "invalid"}, 422), ({"user_id": str(uuid4())}, 422),
                            ({"skill_focus": "unknown"}, 422)]:
        assert browser.put(TARGET, json={**CHOICE, **invalid}).status_code == status
    for goal in ("Ninja", "Digital", "Prime"):
        choice = {**CHOICE, "goal": goal, "skill_focus": "SQL"}
        assert browser.put(TARGET, json=choice).status_code == 200
        assert browser.get(CATALOGUE).json()["selection"] == {**choice, "available": True}


def test_private_selection_and_issues(client):
    browser, register = client
    register(browser)
    browser.put(TARGET, json=CHOICE)
    issue = {"campaign": CHOICE["campaign"], "version": 1, "claim": "A4", "description": "Review"}
    assert browser.post(ISSUE, json={**issue, "claim": "invalid"}).status_code == 422
    assert browser.post(ISSUE, json=issue).status_code == 201
    assert browser.post(ISSUE, json=issue).status_code == 409
    other = TestClient(main.app, headers={"Origin": ORIGIN})
    try:
        register(other)
        data = other.get(CATALOGUE).json()
        assert data["selection"] is None and data["issues"] == []
        assert other.put(TARGET, json={**CHOICE, "goal": "Prime"}).status_code == 200
        assert other.post(ISSUE, json={**issue, "user_id": str(uuid4())}).status_code == 422
        data = browser.get(CATALOGUE).json()
        assert data["selection"]["goal"] == "Ninja"
        assert data["issues"][0]["status"] == "open"
        assert "description" not in data["issues"][0]
    finally:
        other.close()
