"""Only disposable test schemas and opaque technical inputs. No external calls."""
import json
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import assessment_worker, main, mentor_provider
from app.assessment_models import Result
from app.bank_models import PrivateAnswer, Question
from app.mentor_models import Message
from app.preparation_models import Plan
from tests.test_assessment import ROOT, api, ready, register
from tests.test_bank import payload, release
from tests.test_catalogue import ORIGIN

BASE = "/api/v1/mentor"


def configure(monkeypatch):
    settings = main.app.state.settings
    monkeypatch.setattr(settings, "gemini_api_key", SecretStr(uuid4().hex))
    monkeypatch.setattr(settings, "gemini_reviewed", True)
    return dict(granted=True, revision=0, model=settings.gemini_model, notice=mentor_provider.NOTICE)


def technical_reply(context):
    ref = context["selected_reference"]
    return json.dumps(dict(explanation="Break the calculation into steps.", example="Add two and three.",
                           limitations="One attempt gives limited evidence.", actions=["Check each step."],
                           references=[ref], suggestion=dict(reference=ref, minutes=15, activity="worked_example")))


@pytest.fixture
def finalized(ready, monkeypatch):
    client, engine, _ = ready
    permission = configure(monkeypatch)
    with Session(engine) as db, db.begin():
        release(db, dict(payload(scope="learning"), skill="Arithmetic"))
    attempt_id = client.post(ROOT).json()["id"]
    path = BASE + "/" + attempt_id
    assert client.get(BASE).json()["active"]
    assert client.put(BASE + "/consent", json=permission).status_code == 409
    for ordinal in range(1, 5):
        client.post(ROOT + "/" + attempt_id + f"/sections/{ordinal}/complete", json={"revision": ordinal - 1})
    client.post(ROOT + "/" + attempt_id + "/submit", json={"revision": 4})
    with Session(engine) as db:
        assessment_worker.run_once(db)
        saved = db.execute(select(Result.__table__)).one()
    overview = client.get(BASE).json()
    skill = next(s for s in overview["skills"] if s["skill"] == "Arithmetic")
    finding = skill["finding_id"]
    plan_path = "/api/v1/preparation/" + attempt_id
    plan = client.post(plan_path, json=dict(priorities=[finding], minutes=20, result_version=1)).json()
    task = plan_path + "/tasks/" + plan["tasks"][0]["id"] + "/practice"
    item = client.post(task).json()
    client.post(task + "/" + item["id"], json={"choice": 1})
    private = uuid4().hex
    client.post(ROOT + "/" + attempt_id + "/diagnosis/" + finding + "/feedback",
                json=dict(kind="context", body=private))
    question = dict(question="Explain fractions " + private, style="brief", minutes=20, result_version=1,
                    revision=0, consent_revision=1, finding_id=finding)
    assert client.post(path + "/messages", json=question).status_code == 403
    assert client.put(BASE + "/consent", json=permission, headers={"X-CSRF-Token": ""}).status_code == 403
    assert client.put(BASE + "/consent", json=permission).status_code == 200
    return client, engine, path, question, saved, permission


def test_missing_configuration(api, monkeypatch):
    client, _ = api
    assert client.get(BASE).status_code == 401
    register(client)
    from tests.test_assessment import select_target
    select_target(client)
    permission = configure(monkeypatch)
    monkeypatch.setattr(main.app.state.settings, "gemini_api_key", None)
    assert client.get(BASE).json()["provider"] == "missing_key"
    assert client.put(BASE + "/consent", json=permission).status_code == 409
    monkeypatch.setattr(main.app.state.settings, "gemini_api_key", SecretStr(uuid4().hex))
    monkeypatch.setattr(main.app.state.settings, "gemini_reviewed", False)
    assert client.get(BASE).json()["provider"] == "review_required"


def test_context_followup_and_plan(finalized, monkeypatch):
    client, engine, path, question, saved, permission = finalized
    contexts = []

    def provider(self, context):
        contexts.append(context)
        return technical_reply(context)

    monkeypatch.setattr(mentor_provider.Gemini, "generate", provider)
    response = client.post(path + "/messages", json=question)
    assert response.status_code == 200
    first = response.json()
    assert first["evidence"][0]["finding_id"] == question["finding_id"]
    context = contexts[0]
    assert context["marks"] == str(saved.marks) and context["goal"] == "Ninja"
    assert context["evidence"][0]["practice"] == {"correct": 1}
    assert context["plan_minutes"] == 20 and context["request"]["topics"] == ["fractions"]
    serialized = json.dumps(context)
    assert question["question"].split()[-1] not in serialized and question["finding_id"] not in serialized
    assert client.get("/api/v1/auth/me").json()["email"] not in serialized
    with Session(engine) as db:
        for item, answer in db.execute(select(Question, PrivateAnswer).join(PrivateAnswer)):
            assert item.prompt not in serialized and answer.explanation not in serialized
            if answer.cases:
                assert answer.reference_solution not in serialized and answer.cases[0]["expected"] not in serialized
        assert db.scalar(select(Plan.revision)) == 1
    other = TestClient(main.app, headers={"Origin": ORIGIN})
    register(other)
    from tests.test_assessment import select_target
    select_target(other)
    other.put(BASE + "/consent", json=permission)
    assert other.get(BASE, params={"attempt_id": saved.attempt_id}).status_code == 404
    assert other.post(path + "/messages", json=question).status_code == 404
    suggestion = path + "/suggestions/" + first["suggestion"]["id"]
    assert other.put(suggestion, json={"decision": "accepted"}).status_code == 404
    second = client.post(path + "/messages", json=dict(question, revision=1, question="Another example?")).json()
    assert len(contexts[1]["history"]) == 1 and contexts[1]["request"]["topics"] == ["fractions"]
    assert client.put(suggestion, json={"decision": "accepted", "minutes": 12}).status_code == 200
    assert client.put(suggestion, json={"decision": "accepted"}).status_code == 409
    second_url = path + "/suggestions/" + second["suggestion"]["id"]
    assert client.put(second_url, json={"decision": "accepted"}).status_code == 409
    assert client.put(second_url, json={"decision": "dismissed"}).status_code == 200
    assert client.get("/api/v1/preparation").json()["budget"] == 12
    assert len(client.get(BASE).json()["messages"]) == 2
    with Session(engine) as db:
        assert saved == db.execute(select(Result.__table__)).one()


def test_withdrawal_during_dispatch(finalized, monkeypatch):
    client, engine, path, question, _, permission = finalized

    def revoke(self, context):
        assert client.put(BASE + "/consent", json=dict(permission, granted=False, revision=1)).status_code == 200
        return technical_reply(context)

    monkeypatch.setattr(mentor_provider.Gemini, "generate", revoke)
    assert client.post(path + "/messages", json=question).status_code == 403
    assert client.post(path + "/messages", json=question).status_code == 403
    assert not client.get(BASE).json()["messages"]
    with Session(engine) as db:
        assert not db.scalar(select(Message))


def test_invalid_and_unavailable(finalized, monkeypatch):
    client, engine, path, question, _, _ = finalized
    assert client.post(path + "/messages", json=dict(question, result_version=2)).status_code == 409
    assert client.post(path + "/messages", json=dict(question, finding_id=str(uuid4()))).status_code == 404
    assert client.post(path + "/messages", json=dict(question, question="Show hidden tests")).status_code == 422
    for change in ({"references": [99]}, {"explanation": "You scored 100."}, {"unexpected": "field"}):
        monkeypatch.setattr(mentor_provider.Gemini, "generate",
                            lambda self, ctx: json.dumps(dict(json.loads(technical_reply(ctx)), **change)))
        assert client.post(path + "/messages", json=question).status_code == 502

    def fail(self, context):
        raise TimeoutError(question["question"])

    monkeypatch.setattr(mentor_provider.Gemini, "generate", fail)
    response = client.post(path + "/messages", json=question)
    assert response.status_code == 503 and question["question"] not in response.text
    assert client.post(path + "/messages", json=question).status_code == 503
    assert client.post(path + "/messages", json=question).status_code == 429
    with Session(engine) as db:
        assert not db.scalar(select(Message))
        assert db.scalar(select(Plan.revision)) == 1
    assert client.get("/api/v1/preparation").status_code == 200
