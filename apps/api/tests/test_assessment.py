"""Technical markers only, in a disposable schema on the isolated PostgreSQL service."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from datetime import datetime, timedelta
from secrets import token_urlsafe
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session
from sqlalchemy.schema import CreateSchema, DropSchema

from app import assessment, assessment_worker as worker, evaluation, main, runner, scoring
from app.assessment_models import Allocation, Attempt, Exposure, IntegrityEvent, Job, Response, Result
from app.bank_models import Family, Option, PrivateAnswer, Question, QuestionSource, Review
from app.blueprint import PER_FORM, TIMING
from app.database import database_engine
from app.models import Base
from app.publication import publish, withdraw
from tests.test_bank import payload
from tests.test_catalogue import CHOICE, ORIGIN, TARGET

ROOT = "/api/v1/attempts"


@contextmanager
def isolated_schema():
    engine = database_engine(test=True)
    schema = "drive_" + uuid4().hex
    with engine.begin() as connection:
        assert connection.execute(text("SELECT current_database(), current_user")).one() == (
            "placepilot_test", "placepilot_test"
        )
        connection.execute(CreateSchema(schema))
    try:
        isolated = engine.execution_options(schema_translate_map={None: schema})
        Base.metadata.create_all(isolated)
        with Session(isolated) as db, db.begin():
            publish(db)
        yield isolated, schema
    finally:
        with engine.begin() as connection:
            connection.execute(DropSchema(schema, cascade=True))
        engine.dispose()


@pytest.fixture
def api(monkeypatch):
    with isolated_schema() as (isolated, _):
        monkeypatch.setattr(main, "database_engine", lambda: isolated)
        monkeypatch.setenv("PLACEPILOT_WEB_ORIGIN", ORIGIN)
        with TestClient(main.app, headers={"Origin": ORIGIN}) as client:
            yield client, isolated


def register(client):
    credentials = {"email": f"{uuid4().hex}@example.com", "password": token_urlsafe(24)}
    response = client.post("/api/v1/auth/register", json=dict(credentials, full_name="Test"))
    assert response.status_code == 201
    client.headers["X-CSRF-Token"] = response.json()["csrf_token"]
    return credentials


def select_target(client):
    assert client.put("/api/v1/profile", json={
        "college_name": "Test", "degree": "Test", "department": "Test",
        "graduation_year": 2026, "technical_skills": ["SQL"]
    }).status_code == 200
    assert client.put(TARGET, json=CHOICE).status_code == 200


def inventory(engine, published=True, pilot=False):
    # Bulk-load opaque markers only. Publication transitions are tested separately.
    with Session(engine) as db, db.begin():
        rows = []
        for section, difficulty, skill in PER_FORM:
            for form in ("A", "B"):
                data = payload(section)
                if section == "A3g":
                    data["prompt"] += ("\nInput\nTechnical marker\nConstraints\nIsolated test only"
                                       "\nOutput\nTechnical marker\nSample input\nA\nSample output\nB")
                source = data["source"].copy()
                source.pop("rights_verified")
                if pilot:
                    source.pop("url")
                    source.pop("verified_on")
                    source.update(origin="original_practice", publisher="PlacePilot AI",
                                  author="Technical marker", ai_assistance="Technical marker")
                family = Family(id=uuid4(), fingerprint=uuid4().hex, concept=data["concept"], topic="test",
                                section=section, difficulty=difficulty, skill=skill)
                origin = QuestionSource(id=uuid4(), campaign=data["campaign"], drive_version=data["drive_version"],
                                        **source)
                question = Question(id=uuid4(), source_id=origin.id, family_id=family.id, revision=1,
                                    form=form if pilot else None,
                                    locator=data["locator"], fingerprint=uuid4().hex, prompt=data["prompt"],
                                    format="coding" if section == "A3g" else "mcq")
                db.add_all([family, origin])
                rows.append((question, data))
        db.flush()
        db.add_all(question for question, _ in rows)
        rows = [(question.id, data) for question, data in rows]
        db.flush()
        for key, data in rows:
            db.add_all(Option(question_id=key, position=i, body=body)
                       for i, body in enumerate(data.get("options", []), 1))
        db.flush()
        for key, data in rows:
            db.add(PrivateAnswer(question_id=key, correct_option=data.get("correct_option"),
                                 reference_solution=data.get("reference_solution"), cases=data.get("cases"),
                                 explanation=data["explanation"]))
            db.add(Review(question_id=key, status="submitted", operator="test", note="Technical marker"))
        db.flush()
        if published:
            for status in ("approved", "published"):
                db.add_all(Review(question_id=key, status=status, operator="test", note="Technical marker")
                           for key, _ in rows)
                db.flush()


@pytest.fixture
def ready(api, monkeypatch):
    client, engine = api
    credentials = register(client)
    select_target(client)
    inventory(engine)
    # Test doubles only. Never write an approval or runner proof.
    for module in (scoring, evaluation):
        monkeypatch.setattr(module, "policy_reviewed", lambda: True)
    monkeypatch.setattr(runner, "verified", lambda: True)
    monkeypatch.setattr(runner, "recorded_verification", lambda: True)
    with Session(engine) as db:
        worker.heartbeat(db)
    return client, engine, credentials


def test_release_gates(api, monkeypatch):
    client, engine = api
    assert client.post(ROOT).status_code == 401
    register(client)
    assert client.post(ROOT).json()["code"] == "profile_missing"
    select_target(client)
    monkeypatch.setattr(scoring, "policy_reviewed", lambda: False)
    assert client.post(ROOT).json()["code"] == "policy_pending"
    monkeypatch.setattr(scoring, "policy_reviewed", lambda: True)
    inventory(engine, published=False)
    assert "inventory_shortage" in client.get(ROOT).json()["blockers"]
    assert client.post(ROOT).json()["code"] == "inventory_shortage"
    inventory(engine)
    monkeypatch.setattr(runner, "recorded_verification", lambda: True)
    assert client.post(ROOT).json()["code"] == "evaluation_unavailable"
    with Session(engine) as db:
        assert not db.scalar(select(func.count()).select_from(Attempt))


def test_concurrent_starts_refresh_and_ownership(ready):
    client, engine, credentials = ready
    assert client.post(ROOT, headers={"X-CSRF-Token": ""}).status_code == 403
    assert client.post(ROOT, headers={"Origin": "https://example.org"}).status_code == 403
    with ThreadPoolExecutor(2) as pool:
        starts = list(pool.map(lambda _: client.post(ROOT).json(), range(2)))
    first, second = starts
    assert client.get(ROOT).json()["attempts"][0]["id"] == first["id"]
    assert first["id"] == second["id"]
    assert first["section"] == second["section"]
    assert len(first["section"]["items"]) == 15
    path = ROOT + "/" + first["id"]
    assert client.get(ROOT + "/active").json()["section"] == first["section"]
    assert client.put(TARGET, json=dict(CHOICE, goal="Prime")).status_code == 409
    with Session(engine) as db:
        assert db.scalar(select(func.count()).select_from(Attempt)) == 1
        assert db.scalar(select(func.count()).select_from(Exposure)) == 62
        assert db.scalar(select(func.count()).select_from(Exposure).where(Exposure.exposed_at.is_not(None))) == 15
        for answer in db.scalars(select(PrivateAnswer)):
            assert answer.explanation not in str(first)
            if answer.cases:
                assert answer.cases[0]["expected"] not in str(first)
    other = TestClient(main.app, headers={"Origin": ORIGIN})
    register(other)
    assert not other.get(ROOT).json()["attempts"]
    assert other.get(path + "/reflection").status_code == 404
    assert other.put(path + "/reflection", json=dict(skill="SQL", notes="")).status_code == 404
    assert other.get(path).status_code == other.get(path + "/result").status_code == 404
    assert other.post(path + "/submit", json={"revision": 0}).status_code == 404
    login = other.post("/api/v1/auth/login", json=credentials)
    other.headers["X-CSRF-Token"] = login.json()["csrf_token"]
    assert other.post(path + "/resume").status_code == 409
    assert client.post("/api/v1/auth/logout").status_code == 204
    resumed = other.post(path + "/resume").json()
    assert resumed["section"] == first["section"]
    assert resumed["revision"] == 1
    assert other.post(path + "/abandon", json={"revision": 1}).json()["state"] == "abandoned"
    assert other.get(path + "/result").json()["result"] is None
    assert other.post(ROOT).status_code == 409


def test_campaign_withdrawal_interrupts_without_grading(ready):
    client, engine, _ = ready
    start = client.post(ROOT).json()
    with Session(engine) as db:
        withdraw(db, "Test withdrawal")
        db.commit()
        worker.sweep(db)
        assert not db.scalar(select(func.count()).select_from(Job))
    path = ROOT + "/" + start["id"]
    assert client.get(path).json()["state"] == "interrupted"
    assert client.post(ROOT).json()["code"] == "drive_unavailable"


def test_deadlines_observations_and_late_answers(ready, monkeypatch):
    client, engine, _ = ready
    start = client.post(ROOT).json()
    path = ROOT + "/" + start["id"]
    clock = [client_time(start["started_at"])]
    monkeypatch.setattr(assessment, "now", lambda db: clock[0])
    for kind in ("fullscreen_exit", "connection_interruption", "visibility_change"):
        event = dict(kind=kind, event_id=str(uuid4()))
        if kind == "visibility_change":
            event["visibility"] = "hidden"
        assert client.post(path + "/events", json=event).status_code == 200
        assert client.post(path + "/events", json=event).status_code == 200
    assert client.post(path + "/events", json=dict(kind="visibility_change", event_id=str(uuid4()))).status_code == 422
    with Session(engine) as db:
        assert db.scalar(select(func.count()).select_from(IntegrityEvent)) == 3
    clock[0] += timedelta(minutes=25)
    answer = path + "/responses/" + start["section"]["items"][0]["id"]
    assert client.put(answer, json=dict(revision=0, option=1, flagged=False)).status_code == 409
    assert client.get(path).json()["section"]["ordinal"] == 2
    clock[0] += timedelta(minutes=75)
    coding = client.get(path).json()["section"]
    assert coding["ordinal"] == 5 and len(coding["items"]) == 2
    assert client_time(coding["deadline"]) - client_time(start["started_at"]) == timedelta(minutes=sum(TIMING.values()))
    clock[0] += timedelta(minutes=91)
    with Session(engine) as db:
        worker.sweep(db)
        assert db.scalar(select(func.count()).select_from(Response)) == 0
    final = client.get(path).json()
    assert final["state"] == "submitted" and final["section"] is None
    assert final["receipt"]["submitted_at"] == coding["deadline"]
    assert client.post(path + "/submit", json={"revision": 0}).json() == final["receipt"]


def client_time(value):
    return datetime.fromisoformat(value)


def test_save_submit_and_recover(ready, monkeypatch):
    client, engine, _ = ready
    start = client.post(ROOT).json()
    path = ROOT + "/" + start["id"]
    first, second = start["section"]["items"][:2]
    answer = path + "/responses/" + first["id"]
    with Session(engine) as db:
        item = db.get(Allocation, first["id"])
        correct = item.option_order.index(db.get(PrivateAnswer, item.question_id).correct_option) + 1
    assert client.put(answer, json=dict(revision=0, option=3, flagged=True)).status_code == 422
    assert client.put(answer, json=dict(revision=0, option=3-correct, flagged=True)).status_code == 200
    assert client.put(answer, json=dict(revision=0, option=correct, flagged=True)).status_code == 409
    assert client.put(answer, json=dict(revision=1, option=correct, flagged=True)).status_code == 200
    assert client.put(path + "/cursor/" + second["id"], json={"revision": 2}).status_code == 200
    saved = client.get(path).json()
    assert saved["section"]["cursor"] == 2
    assert saved["section"]["items"][0]["option"] == correct
    assert saved["section"]["items"][0]["flagged"]
    assert client.post(path + "/submit", json={"revision": 3}).status_code == 409
    for ordinal in range(1, 5):
        saved = client.post(path + f"/sections/{ordinal}/complete", json={"revision": saved["revision"]}).json()
    assert client.put(answer, json=dict(revision=saved["revision"], option=1, flagged=False)).status_code == 404
    coding = path + "/responses/" + saved["section"]["items"][0]["id"]
    assert client.put(coding, json=dict(revision=7, code="pass", flagged=False)).status_code == 200
    assert client.get(path).json()["section"]["items"][0]["code"] == "pass"
    assert client.put(coding, json=dict(revision=8, code=None, flagged=False)).status_code == 200
    with ThreadPoolExecutor(2) as pool:
        receipts = list(pool.map(lambda _: client.post(path + "/submit", json={"revision": 9}).json(), range(2)))
    assert receipts[0] == receipts[1]
    assert client.put(coding, json=dict(revision=10, code="pass", flagged=False)).status_code == 409
    assert client.get(path + "/result").json() == {"status": "pending", "result": None}
    with Session(engine) as db:
        assert db.scalar(select(func.count()).select_from(Job)) == 1
        assert db.scalar(select(func.count()).select_from(Response)) == 4
        lost = worker.claim(db)
        assert lost
        db.get(Job, lost[0]).lease_until = assessment.now(db) - timedelta(seconds=1)
        db.commit()
        monkeypatch.setattr(runner, "verified", lambda: False)
        worker.run_once(db)
        assert not db.scalar(select(func.count()).select_from(Result))
        assert db.get(Job, lost[0]).state == "queued"
        db.get(Job, lost[0]).available_at = assessment.now(db)
        db.commit()
        monkeypatch.setattr(runner, "verified", lambda: True)
        worker.run_once(db)
        worker.finish(db, lost, None)
        assert db.scalar(select(func.count()).select_from(Result)) == 1
    result = client.get(path + "/result").json()["result"]
    assert result["totals"]["correct"] == 1 and result["totals"]["unanswered"] == 61
    assert float(result["marks"]) == float(result["percentage"]) == 1
    assert len(result["sections"]) == 5 and len(result["skills"]) == 22
    assert "correct_option" not in str(result) and "expected" not in str(result)
    note = dict(skill="SQL", notes=uuid4().hex)
    assert client.put(path + "/reflection", json=note).status_code == 200
    assert client.get(path + "/reflection").json() == note
    assert client.get(path + "/result").json()["result"] == result
