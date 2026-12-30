"""Local-only Edge verification. Use disposable technical markers and the verified Docker worker."""
import os
import socket
import subprocess
import threading
import time
from datetime import timedelta
from multiprocessing import Process
from unittest.mock import patch

import uvicorn
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app import assessment, assessment_worker, evaluation, inventory as availability, main, runner, scoring
from app.assessment_models import IntegrityEvent, Job, Result
from app.database import API_DIR, database_engine
from tests.test_assessment import isolated_schema, inventory


def grade(schema):
    engine = database_engine(test=True).execution_options(schema_translate_map={None: schema})
    with Session(engine) as db, patch.object(evaluation, "policy_reviewed", return_value=True):
        assert db.scalar(text("SELECT current_database()")) == "placepilot_test"
        for _ in range(180):
            if db.scalar(select(Job.attempt_id)):
                time.sleep(3)
                assessment_worker.run_once(db)
                assert db.scalar(select(Result.attempt_id))
                return
            db.rollback()
            time.sleep(1)
        raise TimeoutError("No test submission")


def run():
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
            patch.object(scoring, "policy_reviewed", return_value=True), \
            patch.object(availability, "policy_reviewed", return_value=True), \
            patch.object(assessment, "open_section", short_window):
        listener.bind(("127.0.0.1", 8012))
        inventory(engine)
        server = uvicorn.Server(uvicorn.Config(main.app, log_level="warning"))
        thread = threading.Thread(target=server.run, kwargs={"sockets": [listener]}, daemon=True)
        thread.start()
        worker = Process(target=grade, args=(schema,))
        worker.start()
        try:
            for _ in range(100):
                if server.started:
                    break
                time.sleep(0.1)
            assert server.started and main.app.state.engine is engine
            with Session(engine) as db:
                assessment_worker.heartbeat(db)
            subprocess.run(["node", "scripts/assessment-browser.mjs"], cwd=API_DIR.parents[1],
                           check=True, timeout=180)
            worker.join(10)
            assert worker.exitcode == 0
            with Session(engine) as db:
                observed = set(db.scalars(select(IntegrityEvent.kind)))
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
