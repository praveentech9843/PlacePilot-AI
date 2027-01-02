"""Local-only Edge verification. Use disposable technical markers and the verified Docker worker."""
import os
import socket
import sys
import subprocess
import threading
import time
from datetime import timedelta
from multiprocessing import Process
from unittest.mock import patch

import uvicorn
from sqlalchemy import select, text
from sqlalchemy.orm import Session
from pydantic import SecretStr

from app import assessment, assessment_worker, evaluation, inventory as availability, main, runner, scoring
from app.assessment_models import IntegrityEvent, Job, Result
from app.bank_models import Question
from app.preparation_models import Practice
from app.database import API_DIR, database_engine
from app.question_bank import Submission, ingest
from app.mentor_provider import Gemini
from app.mentor_models import Message
from tests.test_mentor import technical_reply
from tests.test_assessment import isolated_schema, inventory
from tests.test_bank import payload, release


def add_learning(engine, pilot):
    with Session(engine) as db, db.begin():
        for section, skill in (("A3b", "Arithmetic"), ("A3g", "State tracking")):
            data = dict(payload(section, scope="learning"), skill=skill)
            if pilot:
                source = data["source"]
                data["source"] = dict(origin="original_practice", publisher="PlacePilot AI", scope="learning",
                                      author="Technical marker", ai_assistance="Technical marker",
                                      year=source["year"], evidence=source["evidence"],
                                      authorization=source["authorization"])
                ingest(db, Submission(**data), "technical")
            else:
                release(db, data)


def grade(schema, pilot):
    engine = database_engine(test=True).execution_options(schema_translate_map={None: schema})
    if pilot:
        engine = engine.execution_options(developer_pilot=True)
    with Session(engine) as db, patch.object(evaluation, "policy_reviewed", return_value=not pilot):
        assert db.scalar(text("SELECT current_database()")) == "placepilot_test"
        deadline = time.monotonic() + 240
        finalized = None
        while time.monotonic() < deadline:
            job = db.scalar(select(Job))
            if job and job.state == "blocked":
                raise RuntimeError("Technical grading exhausted its retries")
            if job and job.state == "queued" and job.available_at <= assessment.now(db):
                time.sleep(3)
                assessment_worker.run_once(db)
                finalized = db.execute(select(Result.__table__)).one()
            if db.scalar(select(Practice.id).where(Practice.state == "queued",
                                                  Practice.available_at <= assessment.now(db))):
                assessment_worker.run_once(db)
            if db.scalar(select(Practice.id).join(Question, Question.id == Practice.question_id)
                         .where(Question.format == "coding", Practice.state == "graded")):
                assert finalized == db.execute(select(Result.__table__)).one()
                return
            db.rollback()
            time.sleep(1)
        raise TimeoutError("No test submission")


def run():
    pilot = "--pilot" in sys.argv
    # Force the test adapter and discard any local provider configuration in this process.
    os.environ["PLACEPILOT_GEMINI_API_KEY"] = ""
    os.environ["PLACEPILOT_GEMINI_REVIEWED"] = "false"
    os.environ["PLACEPILOT_ENVIRONMENT"] = "development"
    os.environ["PLACEPILOT_WEB_ORIGIN"] = "http://127.0.0.1:5175"
    if not runner.verified():
        raise RuntimeError("Verify the local runner before this test")
    original_open = assessment.open_section

    def short_window(db, attempt, at):
        original_open(db, attempt, at)
        if attempt.current_section == 2:
            assessment.section(db, attempt).deadline = at + timedelta(seconds=5)

    with isolated_schema() as (engine, schema), socket.socket() as listener, \
            patch.object(main, "database_engine", return_value=engine), \
            patch.object(scoring, "policy_reviewed", return_value=not pilot), \
            patch.object(availability, "policy_reviewed", return_value=not pilot), \
            patch.object(Gemini, "generate", lambda self, context: technical_reply(context)), \
            patch.object(assessment, "open_section", short_window):
        listener.bind(("127.0.0.1", 8012))
        if pilot:
            engine = engine.execution_options(developer_pilot=True)
            main.database_engine.return_value = engine
        inventory(engine, published=not pilot, pilot=pilot)
        add_learning(engine, pilot)
        server = uvicorn.Server(uvicorn.Config(main.app, log_level="warning"))
        thread = threading.Thread(target=server.run, kwargs={"sockets": [listener]}, daemon=True)
        thread.start()
        worker = Process(target=grade, args=(schema, pilot))
        worker.start()
        try:
            for _ in range(100):
                if server.started:
                    break
                time.sleep(0.1)
            assert server.started and main.app.state.engine is engine
            if "--mentor" in sys.argv:
                main.app.state.settings.gemini_api_key = SecretStr("isolated-browser-test")
                main.app.state.settings.gemini_reviewed = True
                main.app.state.settings.gemini_model = "gemini-3.8-flash"
            with Session(engine) as db:
                assessment_worker.heartbeat(db)
            subprocess.run(["node", "scripts/assessment-browser.mjs", *sys.argv[1:]], cwd=API_DIR.parents[1],
                           check=True, timeout=360)
            worker.join(10)
            assert worker.exitcode == 0
            with Session(engine) as db:
                observed = set(db.scalars(select(IntegrityEvent.kind)))
                if "--mentor" in sys.argv:
                    assert len(db.scalars(select(Message)).all()) == 2
                assert len(db.scalars(select(Practice).where(Practice.state == "graded")).all()) == 2
                assert {"visibility_change", "fullscreen_exit", "connection_interruption"} <= observed, observed
                print("Worker finalized one technical submission. Verified observations:", sorted(observed))
        finally:
            if worker.is_alive():
                worker.join(3)
            if worker.is_alive():
                worker.terminate()
                worker.join()
            server.should_exit = True
            thread.join(10)


if __name__ == "__main__":
    run()
