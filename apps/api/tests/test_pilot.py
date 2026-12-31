from datetime import datetime
from uuid import uuid4

import pytest
from pydantic import ValidationError
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app import inventory, main, runner
from app.assessment_worker import heartbeat
from app.assessment_models import Allocation, Section
from app.bank_models import Review
from app.database import PILOT_ORIGIN, Settings, database_engine
from app.publication import CAMPAIGN, VERSION
from tests.test_assessment import ROOT, api, inventory as technical_inventory, register, select_target


def test_opt_in_and_production_rejection(monkeypatch):
    monkeypatch.delenv("PLACEPILOT_PILOT", raising=False)
    with pytest.raises(ValidationError):
        Settings(pilot=True, web_origin=PILOT_ORIGIN)
    monkeypatch.setenv("PLACEPILOT_PILOT", "1")
    monkeypatch.setenv("PLACEPILOT_WEB_ORIGIN", PILOT_ORIGIN)
    with pytest.raises(ValidationError):
        Settings(environment="production")
    with pytest.raises(ValidationError):
        Settings(web_origin="http://0.0.0.0:5176")
    with pytest.raises(ValidationError):
        Settings(db_port=55436)
    with pytest.raises(ValueError):
        database_engine(test=True)
    assert Settings(environment="development").cookie_name == "placepilot_pilot_session"


def test_pilot_eligibility_and_standard_lock(api, monkeypatch):
    client, engine = api
    technical_inventory(engine, published=False, pilot=True)
    register(client)
    select_target(client)
    pilot_engine = engine.execution_options(developer_pilot=True)
    with Session(engine) as db:
        assert inventory.summary(db, CAMPAIGN, VERSION).assessment_families == 0
        assert "inventory_shortage" in client.get(ROOT).json()["blockers"]
    monkeypatch.setattr(main.app.state, "engine", pilot_engine)
    with Session(pilot_engine) as db:
        status = inventory.summary(db, CAMPAIGN, VERSION)
        assert status.assessment_families == 124 and status.pair_shortage == 0
        assert status.reviewed == status.published == 0
        assert not status.policy_reviewed and not status.content_reviewed
        assert not status.assessment_enabled
    assert client.post(ROOT).json()["code"] == "evaluation_unavailable"
    assert client.post("/api/v1/auth/register", json={
        "email": f"{uuid4().hex}@example.com", "password": uuid4().hex, "full_name": "Test"
    }).json()["code"] == "pilot_registered"
    monkeypatch.setattr(runner, "recorded_verification", lambda: True)
    monkeypatch.setattr(inventory, "recorded_verification", lambda: True)

    monkeypatch.setattr(runner, "verified", lambda: True)
    with Session(pilot_engine) as db:
        heartbeat(db)
        assert inventory.summary(db, CAMPAIGN, VERSION).assessment_enabled
    start = client.post(ROOT).json()
    assert len(start["section"]["items"]) == 15
    assert datetime.fromisoformat(start["section"]["deadline"]) > datetime.fromisoformat(start["server_time"])
    with Session(pilot_engine) as db:
        assert db.scalar(select(func.count()).select_from(Allocation)) == 62
        assert db.scalar(select(func.sum(Section.minutes))) == 190
        assert set(db.scalars(select(Review.status))) == {"submitted"}
