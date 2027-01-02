"""Run separately from FastAPI. Leases fence workers that finish after a retry."""
import argparse
import time
from dataclasses import asdict
from datetime import timedelta
from uuid import UUID, uuid4

from fastapi.encoders import jsonable_encoder
from sqlalchemy import and_, or_, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app import assessment, evaluation, learning, runner, scoring
from app.assessment_models import Allocation, Attempt, Job, Receipt, Result, Section, WorkerStatus
from app.database import database_engine
from app.models import Drive

MAX_RUNS = 3
LEASE = timedelta(minutes=15)


def heartbeat(db: Session):
    verified = runner.verified() and callable(evaluation.evaluate_form)
    at = assessment.now(db)
    until = at + timedelta(seconds=45) if verified else at
    statement = insert(WorkerStatus).values(policy_digest=scoring.policy_digest(), verified_until=until)
    db.execute(statement.on_conflict_do_update(index_elements=[WorkerStatus.policy_digest],
                                               set_={"verified_until": until}))
    db.commit()


def sweep(db: Session):
    at = assessment.now(db)
    expired = db.scalars(
        select(Attempt).join(Section, and_(Section.attempt_id == Attempt.id,
                                          Section.ordinal == Attempt.current_section))
        .join(Drive, and_(Drive.campaign == Attempt.campaign, Drive.version == Attempt.version))
        .where(Attempt.state == "active", or_(Section.deadline <= at, Drive.withdrawn_at.is_not(None)))
        .order_by(Section.deadline).limit(50).with_for_update(of=Attempt, skip_locked=True)
    ).all()
    for attempt in expired:
        assessment.advance(db, attempt, at)
    db.commit()


def claim(db: Session) -> tuple[UUID, UUID] | None:
    at = assessment.now(db)
    job = db.scalar(select(Job).where(or_(
        and_(Job.state == "queued", Job.available_at <= at),
        and_(Job.state == "running", Job.lease_until <= at)
    )).order_by(Job.available_at).limit(1).with_for_update(skip_locked=True))
    if not job:
        db.commit()
        return None
    attempt = db.get(Attempt, job.attempt_id, with_for_update=True)
    if job.runs >= MAX_RUNS:
        job.state = "blocked"
        attempt.state = "submitted"
        db.commit()
        return None
    job.runs += 1
    job.state = "running"
    job.lease_id = uuid4()
    job.lease_until = at + LEASE
    attempt.state = "evaluating"
    lease = (job.attempt_id, job.lease_id)
    db.commit()
    return lease


def grade(db: Session, attempt_id: UUID) -> evaluation.Evaluation | None:
    attempt = db.get(Attempt, attempt_id)
    receipt = db.get(Receipt, attempt_id)
    if (attempt.policy != scoring.POLICY.version or attempt.policy_digest != scoring.policy_digest()
            or receipt.revision != attempt.revision):
        return None
    allocations = db.scalars(select(Allocation).where(Allocation.attempt_id == attempt_id)).all()
    responses = assessment.responses(db, attempt)
    answers = {}
    for item in allocations:
        response = responses.get(item.id)
        if response:
            if response.revision >= receipt.revision:
                return None
            answers[item.question_id] = response.code if response.code is not None else response.option_position
    return evaluation.evaluate_form(db, [item.question_id for item in allocations], answers)


def finish(db: Session, lease: tuple[UUID, UUID], result: evaluation.Evaluation | None):
    attempt_id, lease_id = lease
    job = db.get(Job, attempt_id, with_for_update=True, populate_existing=True)
    if not job or job.state != "running" or job.lease_id != lease_id:
        db.rollback()
        return
    attempt = db.get(Attempt, attempt_id, with_for_update=True, populate_existing=True)
    at = assessment.now(db)
    job.lease_id = job.lease_until = None
    if not result or result.status != "complete" or result.version != attempt.policy:
        job.state = "blocked" if job.runs >= MAX_RUNS else "queued"
        job.available_at = at + timedelta(seconds=30 * job.runs)
        attempt.state = "submitted"
    else:
        evidence = jsonable_encoder({
            "items": {str(key): {"outcome": outcome, "verdict": result.coding[key].status,
                                 "marks": str(result.coding[key].marks)} if key in result.coding
                      else {"outcome": outcome} for key, outcome in result.outcomes.items()},
            "sections": {code: asdict(value) for code, value in result.sections.items()},
            "skills": [dict(section=code, skill=skill, **asdict(value))
                       for (code, skill), value in result.skills.items()],
            "totals": asdict(result.totals),
        })
        db.add(Result(attempt_id=attempt_id, version=1, policy=attempt.policy, input_revision=attempt.revision,
                      evaluated_at=at, marks=result.total_marks, percentage=result.percentage, evidence=evidence))
        job.state = "done"
        attempt.state = "evaluated"
    db.commit()


def run_once(db: Session):
    sweep(db)
    heartbeat(db)
    lease = claim(db)
    if lease:
        try:
            result = grade(db, lease[0])
        except Exception:
            # Never print a runner exception containing code, inputs or private output.
            result = None
        db.rollback()
        finish(db, lease, result)
    learning.grade_one(db)


def run_worker(once: bool = False):
    engine = database_engine()
    try:
        while True:
            with Session(engine) as db:
                run_once(db)
            if once:
                return
            time.sleep(5)
    finally:
        engine.dispose()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--once", action="store_true")
    run_worker(parser.parse_args().once)
