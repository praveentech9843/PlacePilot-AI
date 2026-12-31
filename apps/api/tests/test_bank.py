"""Opaque technical markers only. All writes roll back on the isolated test service."""
from datetime import date, timedelta
from secrets import token_urlsafe
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy import select, text, update
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from app import inventory, main, question_bank
from app.auth import get_db
from app.bank_models import Question, Review
from app.blueprint import COUNTS, PER_FORM, TIMING
from app.database import database_engine
from app.publication import CAMPAIGN, VERSION, publish, withdraw
from app.question_bank import Submission, ingest, transition


@pytest.fixture
def db():
    engine = database_engine(test=True)
    with engine.connect() as connection, connection.begin() as transaction:
        assert connection.execute(text("SELECT current_database(), current_user")).one() == (
            "placepilot_test", "placepilot_test"
        )
        with Session(connection, join_transaction_mode="create_savepoint") as session:
            publish(session)
            session.flush()
            yield session
        transaction.rollback()
    engine.dispose()


def payload(section="A3b", scope="assessment"):
    marker = uuid4().hex
    data = dict(campaign=CAMPAIGN, drive_version=VERSION, section=section, concept=marker,
                skill="test", topic="test", difficulty="medium", prompt=marker, locator=marker,
                explanation=uuid4().hex, source=dict(
                    origin="candidate_reported", url="https://example.org/" + marker,
                    publisher=marker, published_on=None, year=date.today().year,
                    verified_on=date.today(), authorization=marker, evidence=marker,
                    rights_verified=True, scope=scope))
    if section == "A3g":
        data.update(reference_solution=uuid4().hex, cases=[dict(stdin="", expected=uuid4().hex)])
    else:
        data.update(options=[uuid4().hex, uuid4().hex], correct_option=1)
    return data


def release(db, data):
    key = ingest(db, Submission(**data), "submitter")
    transition(db, key, "approved", "reviewer", "review")
    transition(db, key, "published", "operator", "release")
    db.flush()
    return key


@pytest.mark.parametrize("change", [
    {"origin": "unverified"}, {"origin": "verified_previous_year"}, {"origin": "official_sample"},
    {"url": "http://example.org"}, {"evidence": "  "}, {"authorization": ""},
    {"rights_verified": False}, {"verified_on": date.today() + timedelta(days=1)},
    {"expires_on": date.today() - timedelta(days=1)}, {"scope": "unknown"},
])
def test_source_gate(change):
    item = payload()
    item["source"].update(change)
    with pytest.raises(ValidationError):
        Submission(**item)


@pytest.mark.parametrize("change", [
    {"correct_option": 0}, {"options": ["x", " X "]}, {"explanation": " "},
    {"difficulty": "unknown"}, {"section": "A3a"}, {"skill": ""}, {"topic": ""},
    {"section": "A3g"}, {"drive_version": 2}, {"campaign": "invalid"},
])
def test_invalid_content(change):
    with pytest.raises(ValidationError):
        Submission(**{**payload(), **change})


def test_lifecycle_and_duplicates(db):
    data = payload()
    key = ingest(db, Submission(**data), "submitter")
    with pytest.raises(ValueError):
        transition(db, key, "published", "operator", "release")
    with pytest.raises(ValueError):
        transition(db, key, "approved", "submitter", "review")
    with pytest.raises(ValueError, match="Duplicate prompt"):
        ingest(db, Submission(**{**payload(), "prompt": " " + data["prompt"].upper()}), "submitter")
    with pytest.raises(ValueError, match="Duplicate family"):
        ingest(db, Submission(**{**payload(), "concept": data["concept"].upper()}), "submitter")
    transition(db, key, "approved", "reviewer", "review")
    transition(db, key, "published", "operator", "release")
    successor = ingest(db, Submission(**{**payload(), "concept": data["concept"], "revision_of": key}), "submitter")
    transition(db, successor, "approved", "reviewer", "review")
    with pytest.raises(ValueError, match="Withdraw"):
        transition(db, successor, "published", "operator", "release")
    transition(db, key, "withdrawn", "operator", "withdraw")
    transition(db, successor, "published", "operator", "release")
    assert inventory.summary(db, CAMPAIGN, VERSION).assessment_families == 1
    assert list(db.scalars(select(Review.status).where(Review.question_id == key).order_by(Review.id))) == [
        "submitted", "approved", "published", "withdrawn"
    ]
    with pytest.raises(DBAPIError), db.begin_nested():
        db.execute(update(Question).where(Question.id == key).values(prompt="changed"))


def test_original_requires_human_authorization(db):
    data = payload()
    data.update(form="A", skill="Arithmetic")
    data["source"] = dict(origin="original_practice", publisher="PlacePilot AI",
                          author="technical test", ai_assistance="test", year=date.today().year,
                          evidence=uuid4().hex, authorization=uuid4().hex, scope="assessment")
    key = ingest(db, Submission(**data), "submitter")
    assert inventory.summary(db, CAMPAIGN, VERSION).original_drafts == 1
    with pytest.raises(ValueError, match="authorization"):
        transition(db, key, "approved", "reviewer", "review")
    with pytest.raises(ValueError, match="separate"):
        transition(db, key, "approved", "submitter", "review", "rights")
    with pytest.raises(DBAPIError), db.begin_nested():
        db.add(Review(question_id=key, status="published", operator="operator", note="test"))
        db.flush()
    transition(db, key, "approved", "reviewer", "review", "rights")
    assert inventory.summary(db, CAMPAIGN, VERSION).assessment_families == 0
    transition(db, key, "published", "operator", "release")
    assert inventory.summary(db, CAMPAIGN, VERSION).pair_shortage == 123
    transition(db, key, "withdrawn", "operator", "withdraw")
    assert inventory.summary(db, CAMPAIGN, VERSION).pair_shortage == 124


def test_approved_blueprint(db):
    assert list(COUNTS.values()) == [15, 15, 15, 15, 2]
    assert list(TIMING.values()) == [25, 25, 25, 25, 90]
    assert sum(PER_FORM.values()) == 62
    assert sum(inventory.pair_shortages(db, CAMPAIGN, VERSION, PER_FORM, set()).values()) == 124
    for section, difficulty, skill in PER_FORM:
        for _ in range(2):
            release(db, {**payload(section), "difficulty": difficulty, "skill": skill})
    assert inventory.pair_shortages(db, CAMPAIGN, VERSION, PER_FORM, set()) == {}
    excluded = set(db.scalars(select(Question.family_id).limit(62)))
    assert sum(inventory.pair_shortages(db, CAMPAIGN, VERSION, PER_FORM, excluded).values()) == 62


def test_availability_and_expiry(db, monkeypatch):
    plan = {(section, "medium", "test"): 1 for section in inventory.SECTIONS}
    assert len(inventory.pair_shortages(db, CAMPAIGN, VERSION, plan, set())) == 5
    for section in inventory.SECTIONS:
        assessment_id = release(db, payload(section))
        release(db, payload(section))
    learning = payload(scope="learning")
    learning["source"]["expires_on"] = date.today()
    release(db, learning)
    rejected = ingest(db, Submission(**payload()), "submitter")
    transition(db, rejected, "rejected", "reviewer", "reject")
    assert inventory.pair_shortages(db, CAMPAIGN, VERSION, plan, set()) == {}
    family = db.get(Question, assessment_id).family_id
    assert sum(inventory.pair_shortages(db, CAMPAIGN, VERSION, plan, {family}).values()) == 1
    result = inventory.report(db, CAMPAIGN, VERSION)
    assert result["assessment_families"] == 10 and result["learning_families"] == 1
    assert result["rejected"] == 1 and result["unavailable"] == 1
    class Tomorrow(date):
        @classmethod
        def today(cls):
            return date.today() + timedelta(days=1)
    monkeypatch.setattr(inventory, "date", Tomorrow)
    monkeypatch.setattr(question_bank, "date", Tomorrow)
    assert inventory.summary(db, CAMPAIGN, VERSION).learning_families == 0
    with pytest.raises(ValidationError):
        Submission(**learning)
    withdraw(db, "test")
    assert inventory.summary(db, CAMPAIGN, VERSION).assessment_families == 0


def test_student_secrecy(db, monkeypatch):
    items = [payload(), payload("A3g"), payload()]
    for item in items[:2]:
        release(db, item)
    ingest(db, Submission(**items[2]), "submitter")
    monkeypatch.setattr(main, "database_engine", lambda: database_engine(test=True))
    monkeypatch.setenv("PLACEPILOT_WEB_ORIGIN", "http://127.0.0.1:5173")
    main.app.dependency_overrides[get_db] = lambda: db
    try:
        with TestClient(main.app, headers={"Origin": "http://127.0.0.1:5173"}) as client:
            assert client.get("/api/v1/catalogue").status_code == 401
            assert client.post("/api/v1/auth/register", json={
                "email": f"{uuid4().hex}@example.com", "password": token_urlsafe(24), "full_name": "Test"
            }).status_code == 201
            response = client.get("/api/v1/catalogue")
            assert response.status_code == 200
            assert response.json()["drives"][0]["inventory"]["assessment_families"] == 2
            for item in items:
                assert item["prompt"] not in response.text and item["explanation"] not in response.text
                assert all(option not in response.text for option in item.get("options", []))
            assert items[1]["reference_solution"] not in response.text
            assert items[1]["cases"][0]["expected"] not in response.text
            assert "correct_option" not in response.text
            assert client.post("/api/v1/questions", json={}).status_code == 404
            assert client.get("/api/v1/questions").status_code == 404
    finally:
        main.app.dependency_overrides.pop(get_db)
