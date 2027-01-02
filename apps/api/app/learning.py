"""Learning inventory and grading. Only the worker invokes the coding runner."""
from collections import Counter
from datetime import timedelta
from uuid import uuid4

from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app import coding, runner
from app.assessment import now
from app.assessment_models import Exposure, Result
from app.bank_models import Family, PrivateAnswer, Question, QuestionSource, Review
from app.blueprint import SKILLS
from app.database import PILOT_DIR, database_engine
from app.errors import ApiError
from app.inventory import assessment_status, developer_pilot, inventory, worker_available
from app.preparation_models import Plan, Practice, PracticeResponse, Task
from app.publication import CAMPAIGN, VERSION
from app.question_bank import Submission, ingest, latest

BATCH = PILOT_DIR.parent / "6b" / "learning.jsonl"


def load_learning():
    items = [Submission.model_validate_json(line) for line in BATCH.read_text(encoding="utf8").splitlines()]
    required = {(code, skill): 2 for code, group in SKILLS.items() for skill in group}
    if Counter((i.section, i.skill) for i in items) != required:
        raise ValueError("Expected two learning exercises per skill")
    if any(i.source.origin != "original_practice" or i.source.scope != "learning" or i.revision_of for i in items):
        raise ValueError("Only new original learning material is eligible")
    if len({i.concept for i in items}) != len(items) or len({i.locator for i in items}) != len(items):
        raise ValueError("Duplicate learning family or locator")
    if not runner.verified():
        raise ValueError("Verify the pilot runner first")
    checked = 0
    for item in items:
        if item.section == "A3g":
            sample, output = item.prompt.split("Sample input\n", 1)[1].split("\nSample output\n", 1)
            cases = [{"stdin": sample, "expected": output}, *[case.model_dump() for case in item.cases]]
            grade = coding.evaluate_cases(item.reference_solution, cases)
            if grade.status != "accepted":
                raise ValueError("Learning reference verification failed")
            checked += grade.passed
    with Session(database_engine()) as db, db.begin():
        if not developer_pilot(db):
            raise ValueError("Expected developer pilot")
        db.execute(text("SELECT pg_advisory_xact_lock(55436)"))
        existing = db.scalars(select(Question).join(QuestionSource, Question.source_id == QuestionSource.id)
                              .where(QuestionSource.scope == "learning")).all()
        if not existing:
            for item in items:
                ingest(db, item, "developer-pilot-learning")
            db.flush()
        from app.pilot import check_import
        check_import(db, {i.locator: i for i in items}, scope="learning")
    print("Validated", len(items), "learning drafts and", checked, "isolated coding checks.")


def pool(db: Session, user_id):
    _, eligible, _, _ = inventory(db, CAMPAIGN, VERSION, for_learning=True)
    excluded = set(db.scalars(select(Exposure.family_id).where(Exposure.user_id == user_id)))
    excluded.update(db.scalars(select(Practice.family_id).where(Practice.user_id == user_id)))
    last = select(func.max(Review.id)).where(Review.question_id == Question.id).correlate(Question).scalar_subquery()
    candidates = db.execute(select(Question, Family).join(Family, Family.id == Question.family_id)
                            .join(QuestionSource, QuestionSource.id == Question.source_id)
                            .join(Review, Review.id == last)
                            .where(QuestionSource.scope == "learning", QuestionSource.campaign == CAMPAIGN,
                                   QuestionSource.drive_version == VERSION,
                                   Review.status == assessment_status(db)).order_by(Question.locator))
    available = []
    for question, family in candidates:
        if family.id not in excluded and family.id in eligible and eligible[family.id][1] == "learning":
            available.append((question, family))
    return available


def private_answer(db: Session, session: Practice):
    question = db.get(Question, session.question_id)
    source = db.get(QuestionSource, question.source_id)
    _, eligible, _, _ = inventory(db, CAMPAIGN, VERSION, for_learning=True)
    if (source.scope != "learning" or question.family_id != session.family_id
            or session.family_id not in eligible or eligible[session.family_id][1] != "learning"
            or latest(db, question.id).status != assessment_status(db)):
        raise ApiError(409, "learning_unavailable", "This learning exercise is unavailable.")
    return db.get(PrivateAnswer, question.id)


def coding_ready(db: Session):
    return worker_available(db) and runner.recorded_verification()


def current_plan(db, session):
    plan = db.get(Plan, db.get(Task, session.task_id).plan_id)
    latest_result = db.scalar(select(func.max(Result.version)).where(Result.attempt_id == plan.attempt_id))
    return plan.result_version == latest_result


def grade_one(db: Session):
    """Claim one coding submission, fence expired leases and never score infrastructure failures."""
    at = now(db)
    session = db.scalar(select(Practice).where(Practice.state.in_(("queued", "running")),
                                              Practice.available_at <= at)
                        .order_by(Practice.available_at).limit(1).with_for_update(skip_locked=True))
    if not session:
        db.commit()
        return
    if session.runs >= 3 or not current_plan(db, session):
        session.state = "unavailable"
        db.commit()
        return
    session.runs += 1
    session.state = "running"
    session.available_at = at + timedelta(minutes=15)
    lease = session.lease_id = uuid4()
    identifier = session.id
    db.commit()
    try:
        response = db.get(PracticeResponse, identifier)
        answer = private_answer(db, session)
        grade = coding.evaluate_cases(response.code, answer.cases) if runner.verified() else None
    except Exception:
        grade = None
    db.rollback()
    session = db.get(Practice, identifier, with_for_update=True, populate_existing=True)
    if not session or session.lease_id != lease or session.state != "running":
        db.rollback()
        return
    session.lease_id = None
    if not current_plan(db, session):
        session.state = "unavailable"
    elif grade is None or grade.marks is None:
        session.state = "unavailable" if session.runs >= 3 else "queued"
        session.available_at = now(db) + timedelta(seconds=30 * session.runs)
    else:
        response = db.get(PracticeResponse, identifier)
        response.outcome = grade.status
        response.graded_at = now(db)
        session.state = "graded"
    db.commit()
