from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app import assessment, assessment_worker as worker, main, runner
from app.assessment_models import Allocation, Result
from app.bank_models import Family, PrivateAnswer, Question
from app.diagnosis import skill_finding
from app.diagnosis_models import Feedback, Finding
from app.publication import withdraw
from tests import test_assessment
from tests.test_assessment import ROOT, api, ready, register, client_time, select_target
from tests.test_catalogue import ORIGIN


@pytest.mark.parametrize("outcomes, kind", [
    (["incorrect", "incorrect", "correct"], "practice"),
    (["incorrect", "correct", "correct"], "isolated"),
    (["incorrect", "incorrect", "unanswered"], "insufficient"),
    (["correct", "correct", "correct"], "strength"),
    (["unanswered"] * 3, "insufficient"),
])
def test_minimum_evidence(outcomes, kind):
    assert skill_finding([{"outcome": value} for value in outcomes])[0] == kind


@pytest.mark.parametrize("state", ["abandoned", "interrupted", "pending"])
def test_unfinished_drive(ready, state):
    client, engine, _ = ready
    path = ROOT + "/" + client.post(ROOT).json()["id"]
    if state == "abandoned":
        client.post(path + "/abandon", json={"revision": 0})
    elif state == "interrupted":
        with Session(engine) as db, db.begin():
            withdraw(db, "Technical withdrawal")
    else:
        for section in range(1, 5):
            client.post(path + f"/sections/{section}/complete", json={"revision": section - 1})
        client.post(path + "/submit", json={"revision": 4})
    assert client.get(path + "/diagnosis").status_code == 409
    with Session(engine) as db:
        assert not db.scalar(select(func.count()).select_from(Finding))


def test_frozen_result_and_feedback(api, monkeypatch):
    client, engine = api
    register(client)
    select_target(client)
    payload = test_assessment.payload

    def partial_cases(section):
        data = payload(section)
        if section == "A3g":
            data["cases"].append({"stdin": "technical", "expected": "1"})
        return data

    monkeypatch.setattr(test_assessment, "payload", partial_cases)
    test_assessment.inventory(engine)
    monkeypatch.setattr(assessment.scoring, "policy_reviewed", lambda: True)
    monkeypatch.setattr(worker.evaluation, "policy_reviewed", lambda: True)
    monkeypatch.setattr(runner, "verified", lambda: True)
    monkeypatch.setattr(runner, "recorded_verification", lambda: True)
    with Session(engine) as db:
        worker.heartbeat(db)
    start = client.post(ROOT).json()
    path = ROOT + "/" + start["id"]
    address = path + "/diagnosis"
    assert client.get(address).status_code == 409
    clock = [client_time(start["server_time"])]
    monkeypatch.setattr(assessment, "now", lambda db: clock[0])
    with Session(engine) as db:
        allocations = db.scalars(select(Allocation).join(Question, Allocation.question_id == Question.id)
                                 .join(Family, Family.id == Question.family_id)
                                 .where(Family.skill == "Arithmetic")).all()
        assert len(allocations) == 3
        answers = [(item.id, item.option_order.index(db.get(PrivateAnswer, item.question_id).correct_option) + 1)
                   for item in allocations]
    for revision, (key, option) in enumerate(answers):
        assert client.put(path + "/responses/" + str(key), json={
            "revision": revision, "option": option if revision == 2 else 3 - option, "flagged": False
        }).status_code == 200
    clock[0] = client_time(start["section"]["deadline"])
    saved = client.get(path).json()
    for ordinal in range(2, 5):
        saved = client.post(path + f"/sections/{ordinal}/complete", json={"revision": saved["revision"]}).json()
    code = saved["section"]["items"][0]["id"]
    response = client.put(path + "/responses/" + code, json={"revision": saved["revision"], "code": "pass", "flagged": False})
    client.post(path + "/submit", json={"revision": response.json()["revision"]})
    with Session(engine) as db:
        monkeypatch.setattr(runner, "run_case", lambda *_: runner.FAILURE)
        worker.run_once(db)
        assert client.get(address).status_code == 409
        assert not db.scalar(select(func.count()).select_from(Result))
        clock[0] += timedelta(seconds=31)
        monkeypatch.setattr(runner, "run_case", lambda *_: runner.Result("completed", b"1"))
        worker.run_once(db)
    with ThreadPoolExecutor(2) as pool:
        first, second = pool.map(lambda _: client.get(address).json(), range(2))
    assert first == second
    found = first["findings"]
    skill = next(f for f in found if f["skill"] == "Arithmetic")
    assert skill["kind"] == "practice" and skill["evidence_count"] == 3
    assert sum(i["outcome"] == "incorrect" for i in skill["items"]) == 2
    assert any(f["expired"] for f in found)
    assert any(f["kind"] == "insufficient" for f in found)
    assert any(i["verdict"] == "wrong_answer" for f in found for i in f["items"])
    coding = next(f for f in found if f["kind"] == "coding" and f["items"][0]["outcome"] == "incorrect")
    assert "partial credit" in coding["interpretation"] and float(coding["items"][0]["marks"]) == 10
    assert any(i["outcome"] == "unanswered" for f in found for i in f["items"])
    assert not any(k in str(first) for k in ("correct_option", "reference_solution", "expected", "allocation", "prompt"))
    feedback = address + "/" + skill["id"] + "/feedback"
    other = TestClient(main.app, headers={"Origin": ORIGIN})
    register(other)
    assert other.get(address).status_code == 404
    assert other.post(feedback, json={"kind": "context", "body": "Test"}).status_code == 404
    assert client.post(feedback, json={"kind": "dispute", "body": "Test"}, headers={"X-CSRF-Token": ""}).status_code == 403
    assert client.post(feedback, json={"kind": "context", "body": "  "}).status_code == 422
    for kind in ("context", "dispute", "dispute"):
        assert client.post(feedback, json={"kind": kind, "body": "Technical marker"}).status_code == 200
    with Session(engine) as db:
        assert db.scalar(select(func.count()).select_from(Feedback)) == 2
        assert db.scalar(select(func.count()).select_from(Finding)) == len(found)
        original = db.scalar(select(Result))
        # Re-evaluate the exact frozen inputs for a superseding revision.
        recomputed = worker.grade(db, original.attempt_id)
        assert recomputed.total_marks == original.marks
        db.add(Result(attempt_id=original.attempt_id, version=original.version + 1,
                      policy=original.policy, input_revision=original.input_revision,
                      evaluated_at=assessment.now(db), marks=recomputed.total_marks,
                      percentage=recomputed.percentage, evidence=original.evidence))
        db.commit()
    new = client.get(address).json()
    assert new["result_version"] == 2 and all(not f["feedback"] for f in new["findings"])
    assert client.post(feedback, json={"kind": "context", "body": "Test"}).status_code == 404
    with Session(engine) as db:
        assert db.scalar(select(func.count()).select_from(Feedback)) == 2
        assert db.scalar(select(func.count()).select_from(Finding)) == len(found) * 2
