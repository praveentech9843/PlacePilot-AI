"""Run with python -m tests.browser_flow from apps/api after building apps/web."""
import os
import socket
import subprocess
import threading
import time
from uuid import uuid4

import uvicorn
from sqlalchemy import delete, select, text
from sqlalchemy.orm import Session

from app import main
from app.database import API_DIR, database_engine
from app.models import Campaign, Claim, Company, Drive, Source, Target, User
from app.publication import CAMPAIGN, VERSION, publish


def run():
    os.environ["PLACEPILOT_ENVIRONMENT"] = "development"
    os.environ["PLACEPILOT_WEB_ORIGIN"] = "http://127.0.0.1:5175"
    engine = database_engine(test=True)
    with engine.connect() as connection:
        identity = connection.execute(text("SELECT current_database(), current_user")).one()
        if identity != ("placepilot_test", "placepilot_test"):
            raise RuntimeError("Expected the dedicated PostgreSQL test service")
    main.database_engine = lambda: engine
    email = f"browser-{uuid4().hex}@example.com"
    server = uvicorn.Server(uvicorn.Config(main.app, log_level="warning"))
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 8012))
        with Session(engine) as db, db.begin():
            if db.scalar(select(Company.code).limit(1)):
                raise RuntimeError("Browser test requires an empty test catalogue")
            publish(db)
            db.flush()
            source_id = db.get(Drive, (CAMPAIGN, VERSION)).source_id
        worker = threading.Thread(target=server.run, kwargs={"sockets": [listener]}, daemon=True)
        worker.start()
        try:
            for _ in range(100):
                if server.started:
                    break
                time.sleep(0.1)
            if not server.started or main.app.state.engine is not engine:
                raise RuntimeError("Isolated API failed to start")
            subprocess.run(
                ["node", "scripts/browser-flow.mjs"], cwd=API_DIR.parents[1],
                env={**os.environ, "PLACEPILOT_BROWSER_EMAIL": email}, check=True, timeout=150,
            )
        finally:
            server.should_exit = True
            worker.join(timeout=10)
            with engine.begin() as connection:
                connection.execute(delete(User).where(User.email == email))
                connection.execute(delete(Target).where(Target.campaign == CAMPAIGN, Target.version == VERSION))
                connection.execute(delete(Drive).where(Drive.source_id == source_id))
                connection.execute(delete(Claim).where(Claim.source_id == source_id))
                connection.execute(delete(Source).where(Source.id == source_id))
                connection.execute(delete(Campaign).where(Campaign.code == CAMPAIGN))
                connection.execute(delete(Company).where(Company.code == "TCS"))
            engine.dispose()


if __name__ == "__main__":
    run()
