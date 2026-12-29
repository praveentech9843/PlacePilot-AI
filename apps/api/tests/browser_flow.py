"""Run with python -m tests.browser_flow from apps/api after building apps/web."""
import os
import socket
import subprocess
import threading
import time
from uuid import uuid4

import uvicorn
from sqlalchemy import delete, text

from app import main
from app.database import API_DIR, database_engine
from app.models import User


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
            engine.dispose()


if __name__ == "__main__":
    run()
