from argparse import Namespace
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import inspect, text
from sqlalchemy.exc import OperationalError

from app import main
from app.database import database_engine
from app.models import Base


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(main, "database_engine", lambda: database_engine(test=True))
    with TestClient(main.app) as client:
        yield client


def test_liveness_and_http_errors(client):
    assert client.get("/health/live").json() == {"status": "live"}
    response = client.get("/missing")
    assert response.status_code == 404
    assert response.json()["code"] == "http_error"
    assert response.json()["request_id"]


def test_database_error_is_redacted(client, monkeypatch):
    def unavailable():
        raise OperationalError(None, None, RuntimeError("private diagnostic"))

    monkeypatch.setattr(main.app.state.engine, "connect", unavailable)
    response = client.get("/health/ready")
    assert response.status_code == 503
    assert response.json()["code"] == "database_unavailable"
    assert "private diagnostic" not in response.text
    assert client.get("/health/live").status_code == 200


def test_test_database_migrations_and_recovery(client):
    engine = main.app.state.engine
    with engine.connect() as connection:
        assert connection.scalar(text("SELECT current_database()")) == "placepilot_test"
        assert connection.scalar(text("SELECT current_user")) == "placepilot_test"
    config = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
    config.cmd_opts = Namespace(x=["target=test"])
    command.upgrade(config, "head")
    assert client.get("/health/ready").json() == {"status": "ready"}
    assert set(inspect(engine).get_table_names()) == {"alembic_version", *Base.metadata.tables}
    with engine.connect() as connection:
        assert connection.scalar(text("SELECT count(*) FROM users")) == 0
        assert connection.scalar(text("SELECT count(*) FROM companies")) == 0
        assert connection.scalar(text("SELECT count(*) FROM question_families")) == 0
        assert connection.scalar(text("SELECT count(*) FROM question_sources")) == 0
        assert connection.scalar(text("SELECT count(*) FROM assessment_attempts")) == 0
    try:
        command.downgrade(config, "0001_baseline")
        assert inspect(engine).get_table_names() == ["alembic_version"]
        response = client.get("/health/ready")
        assert response.status_code == 503
        assert response.json()["code"] == "migration_mismatch"
    finally:
        command.upgrade(config, "head")
    assert client.get("/health/ready").json() == {"status": "ready"}
    command.check(config)
