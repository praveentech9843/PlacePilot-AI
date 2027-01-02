from uuid import uuid4

from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app import main, runner, assessment_worker as worker, learning, preparation
from app.blueprint import SKILLS
from app.question_bank import Submission, ingest, transition
from app.assessment_models import Exposure, Result
from app.preparation_models import PlanVersion, Practice, TaskEvent
from tests.test_assessment import ROOT, api, ready, register
from tests.test_bank import payload, release
from tests.test_catalogue import ORIGIN


def test_learning_gate_and_coverage(api):
    _, engine = api
    assert set(preparation.OBJECTIVES) == {skill for group in SKILLS.values() for skill in group}
    data = dict(payload(scope="learning"), skill="Arithmetic")
    source = data["source"]
    data["source"] = dict(origin="original_practice", publisher="PlacePilot AI", scope="learning",
                          author="Technical marker", ai_assistance="Technical marker",
                          year=source["year"], evidence=source["evidence"], authorization=source["authorization"])
    with Session(engine) as db, db.begin():
        ingest(db, Submission(**data), "technical")
        db.flush()
        assert not learning.pool(db, uuid4())
    with Session(engine.execution_options(developer_pilot=True)) as db:
        assert len(learning.pool(db, uuid4())) == 1


def test_plan_practice_and_supersession(ready, monkeypatch):
    client, engine, _ = ready
    assert client.get("/api/v1/preparation").status_code == 404
    with Session(engine) as db, db.begin():
        for section, skill in (("A3b", "Arithmetic"), ("A3g", "State tracking")):
            for _ in range(2):
                release(db, dict(payload(section, scope="learning"), skill=skill))
    start = client.post(ROOT).json()
    for ordinal in range(1, 5):
        client.post(ROOT + "/" + start["id"] + f"/sections/{ordinal}/complete", json={"revision": ordinal - 1})
    client.post(ROOT + "/" + start["id"] + "/submit", json={"revision": 4})
    with Session(engine) as db:
        worker.run_once(db)
        finalized = db.execute(select(Result.__table__)).one()
    address = "/api/v1/preparation/" + start["id"]
    overview = client.get("/api/v1/preparation").json()
    assert not overview["tasks"]
    chosen = [r for r in overview["recommendations"] if r["skill"] in ("Arithmetic", "State tracking")]
    assert len(chosen) == 2 and all(r["available"] == 2 for r in chosen)
    assert any(r["priority"] == "insufficient" for r in chosen)
    data = dict(priorities=[r["finding_id"] for r in chosen], result_version=1, minutes=25)
    assert client.post(address, json=dict(data, minutes=5)).status_code == 422
    assert client.post(address, json=dict(data, priorities=[str(uuid4())])).status_code == 422
    plan = client.post(address, json=data).json()
    assert plan["revision"] == 1 and sum(t["minutes"] for t in plan["tasks"]) == 25
    assert client.post(address, json=data).status_code == 409
    task = next(t for t in plan["tasks"] if t["skill"] == "Arithmetic")
    task_url = address + "/tasks/" + task["id"]
    change = dict(revision=1, status="postponed", minutes=14, activity="Technical marker")
    assert client.put(task_url, json=change).json()["revision"] == 2
    assert client.put(task_url, json=change).status_code == 409
    assert client.post(task_url + "/practice").status_code == 409
    assert client.put(task_url, json=dict(change, revision=2, status="accepted")).status_code == 200
    practice = client.post(task_url + "/practice").json()
    assert practice["explanation"] is None and practice["outcome"] is None
    assert client.post(task_url + "/practice").json()["id"] == practice["id"]
    path = task_url + "/practice/" + practice["id"]
    assert client.post(path, json={"choice": 99}).status_code == 422
    assert client.post(path, json={"choice": 1}, headers={"X-CSRF-Token": ""}).status_code == 403
    result = client.post(path, json={"choice": 1}).json()
    assert result["outcome"] == "correct" and result["explanation"]
    assert client.post(path, json={"choice": 2}).status_code == 409
    assert client.post(path, json={"choice": 1}).json() == result
    second = client.post(task_url + "/practice").json()
    assert second["id"] != practice["id"]
    assert client.post(task_url + "/practice/" + second["id"], json={"choice": 2}).json()["outcome"] == "incorrect"
    assert client.post(task_url + "/practice").status_code == 409
    assert client.put(task_url, json=dict(change, revision=3, status="completed")).status_code == 200
    other = TestClient(main.app, headers={"Origin": ORIGIN})
    register(other)
    assert other.get("/api/v1/preparation?attempt_id=" + start["id"]).status_code == 404
    assert other.post(path, json={"choice": 1}).status_code == 404
    coding = next(t for t in plan["tasks"] if t["skill"] == "State tracking")
    code_url = address + "/tasks/" + coding["id"] + "/practice"
    item = client.post(code_url).json()
    pending = client.post(code_url + "/" + item["id"], json={"code": "pass"}).json()
    assert pending["state"] == "queued" and not pending["explanation"]
    with Session(engine) as db:
        monkeypatch.setattr(runner, "run_case", lambda *_: runner.FAILURE)
        worker.run_once(db)
        assert db.get(Practice, item["id"]).state == "queued"
        db.get(Practice, item["id"]).available_at = worker.assessment.now(db)
        db.commit()
        monkeypatch.setattr(runner, "run_case", lambda *_: runner.Result("completed", b""))
        worker.run_once(db)
        assert db.get(Practice, item["id"]).state == "graded"
        assert db.scalar(select(func.count()).select_from(Exposure)) == 62
        assert db.scalar(select(func.count()).select_from(Practice)) == 3
        assert db.scalar(select(func.count()).select_from(PlanVersion)) == 4
        assert db.scalar(select(func.count()).select_from(TaskEvent)) == 5
        assert not db.scalar(select(Practice.id).join(Exposure, Exposure.family_id == Practice.family_id))
        question = db.get(Practice, practice["id"]).question_id
        transition(db, question, "withdrawn", "operator", "technical withdrawal")
        db.commit()
        saved = client.get("/api/v1/preparation").json()
        history = next(t["practice"] for t in saved["tasks"] if t["skill"] == "Arithmetic")
        assert history[0]["prompt"] is None and history[0]["explanation"] is None
        original = db.scalar(select(Result))
        assert finalized == db.execute(select(Result.__table__)).one()
        db.add(Result(attempt_id=original.attempt_id, version=2, policy=original.policy,
                      input_revision=original.input_revision, evaluated_at=worker.assessment.now(db),
                      marks=original.marks, percentage=original.percentage, evidence=original.evidence))
        db.commit()
    assert not client.get("/api/v1/preparation").json()["tasks"]
    assert client.put(task_url, json=dict(change, revision=4)).status_code == 404
    assert client.post(address, json=data).status_code == 409
