"""Strict placement drives. The caller owns the transaction and the attempt lock."""
from collections import defaultdict
from datetime import datetime, timedelta
from secrets import SystemRandom
from uuid import UUID

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app import runner, scoring
from app.assessment_models import Allocation, Attempt, Exposure, IntegrityEvent, Job, Receipt, Response, Section
from app.auth import Principal
from app.bank_models import Family, Option, Question, QuestionSource, Review
from app.blueprint import PER_FORM, TIMING
from app.errors import ApiError
from app.evaluation import evaluate_form, resolve
from app.inventory import assessment_status, developer_pilot, inventory, shortages, worker_available
from app.models import Claim, Drive, LoginSession, Selection, Source, StudentProfile
from app.publication import CAMPAIGN, PUBLISHER, URL, VERSION
from app.preparation_models import Practice

random = SystemRandom()


def now(db: Session) -> datetime:
    return db.scalar(select(func.clock_timestamp()))


def active(db: Session, owner: UUID) -> Attempt | None:
    return db.scalar(select(Attempt).where(Attempt.user_id == owner, Attempt.state == "active").with_for_update())


def section(db: Session, attempt: Attempt) -> Section:
    return db.get(Section, (attempt.id, attempt.current_section))


def open_section(db: Session, attempt: Attempt, at: datetime):
    current = section(db, attempt)
    current.opened_at = at
    current.deadline = at + timedelta(minutes=current.minutes)
    attempt.cursor = 1
    db.execute(update(Exposure).where(Exposure.allocation_id.in_(
        select(Allocation.id).where(Allocation.attempt_id == attempt.id,
                                   Allocation.ordinal == current.ordinal)
    )).values(exposed_at=at))


def finish(db: Session, attempt: Attempt, at: datetime, reason: str):
    attempt.ended_at = at
    attempt.state = "submitted"
    db.add(Receipt(attempt_id=attempt.id, revision=attempt.revision, submitted_at=at, reason=reason))
    db.flush()
    db.add(Job(attempt_id=attempt.id, available_at=at))


def close_section(db: Session, attempt: Attempt, at: datetime, reason: str):
    current = section(db, attempt)
    current.closed_at = at
    attempt.revision += 1
    if current.ordinal == len(TIMING):
        finish(db, attempt, at, reason)
    else:
        attempt.current_section += 1
        open_section(db, attempt, at)


def terminate(db: Session, attempt: Attempt, at: datetime, state: str):
    section(db, attempt).closed_at = at
    attempt.ended_at = at
    attempt.state = state
    attempt.revision += 1


def advance(db: Session, attempt: Attempt, at: datetime):
    if attempt.state != "active":
        return
    withdrawn = db.scalar(select(Drive.withdrawn_at).where(
        Drive.campaign == attempt.campaign, Drive.version == attempt.version))
    if withdrawn:
        terminate(db, attempt, min(at, section(db, attempt).deadline), "interrupted")
        return
    while attempt.state == "active":
        deadline = section(db, attempt).deadline
        if deadline > at:
            break
        close_section(db, attempt, deadline, "deadline")


def bind(db: Session, attempt: Attempt, principal: Principal, at: datetime, resume: bool = False):
    if attempt.state != "active" or attempt.session_hash == principal.session.token_hash:
        return
    prior = db.get(LoginSession, attempt.session_hash)
    if resume and (not prior or prior.revoked_at or prior.expires_at <= at):
        attempt.session_hash = principal.session.token_hash
        attempt.revision += 1
        return
    db.add(IntegrityEvent(attempt_id=attempt.id, kind="session_conflict", recorded_at=at))
    db.commit()
    raise ApiError(409, "session_conflict", "An assessment is bound to another session.")


def owned(db: Session, principal: Principal, attempt_id: UUID, resume: bool = False) -> Attempt:
    attempt = db.scalar(select(Attempt).where(Attempt.id == attempt_id, Attempt.user_id == principal.user.id)
                        .with_for_update())
    if not attempt:
        raise ApiError(404, "attempt_missing", "Assessment unavailable.")
    at = now(db)
    advance(db, attempt, at)
    bind(db, attempt, principal, at, resume)
    return attempt


def check_write(db: Session, attempt: Attempt, revision: int):
    if attempt.state != "active" or revision != attempt.revision:
        db.commit()
        raise ApiError(409, "stale_attempt", "Refresh the assessment before continuing.")


def write_time(db: Session, attempt: Attempt, revision: int) -> datetime:
    at = now(db)
    advance(db, attempt, at)
    check_write(db, attempt, revision)
    return at


def choose(db: Session, owner: UUID) -> list[tuple[Question, Family]]:
    _, available, _, _ = inventory(db, CAMPAIGN, VERSION, for_assessment=True)
    excluded = set(db.scalars(select(Exposure.family_id).where(Exposure.user_id == owner)))
    learned = set(db.scalars(select(Practice.family_id).where(Practice.user_id == owner)))
    if shortages(available, PER_FORM, excluded | learned):
        raise ApiError(409, "inventory_shortage", "Two independent forms are required.")
    # Only the first assessment is supported. Preserve the other form for a future phase.
    if excluded:
        raise ApiError(409, "reassessment_unavailable", "Fresh reassessment is unavailable.")
    pool = defaultdict(list)
    latest = select(Review.question_id, func.max(Review.id).label("event")).group_by(Review.question_id).subquery()
    questions = db.scalars(
        select(Question).join(QuestionSource, Question.source_id == QuestionSource.id)
        .join(latest, latest.c.question_id == Question.id).join(Review, Review.id == latest.c.event)
        .where(QuestionSource.campaign == CAMPAIGN, QuestionSource.drive_version == VERSION,
               QuestionSource.scope == "assessment", Review.status == assessment_status(db))
    )
    for q in questions:
        if q.family_id not in learned and q.family_id in available and available[q.family_id][1] == "assessment":
            pool[q.form, available[q.family_id][0]].append(q)
    if all(len(pool[form, key]) >= n for form in ("A", "B") for key, n in PER_FORM.items()):
        form = random.choice(("A", "B"))
    elif all(len(pool[None, key]) >= 2 * n for key, n in PER_FORM.items()):
        form = None
    else:
        raise ApiError(409, "inventory_shortage", "No complete matched form is available.")
    selected = [q for key, count in PER_FORM.items() for q in random.sample(pool[form, key], count)]
    try:
        rows = resolve(db, [q.id for q in selected], PER_FORM)
    except ValueError:
        raise ApiError(409, "inventory_shortage", "Question versions are unavailable.") from None
    return [(q, family) for q, family, _ in rows]


def checked_target(db: Session, profile: StudentProfile, lock: bool) -> Selection:
    target = db.get(Selection, profile.user_id, with_for_update=lock)
    if not target or (target.skill_focus and target.skill_focus not in profile.technical_skills):
        raise ApiError(409, "target_missing", "Select a current preparation target.")
    drive = db.get(Drive, (target.campaign, target.version), with_for_update=lock)
    source = db.get(Source, drive.source_id) if drive else None
    timings = dict(db.execute(select(Claim.code, Claim.minutes).where(
        Claim.source_id == source.id, Claim.code.in_(TIMING))).all()) if source else {}
    if (not drive or drive.withdrawn_at or (target.campaign, target.version) != (CAMPAIGN, VERSION)
            or not source or source.url != URL or source.publisher != PUBLISHER or timings != TIMING):
        raise ApiError(409, "drive_unavailable", "The reviewed campaign is unavailable.")
    return target


def blockers(db: Session, owner: UUID) -> list[str]:
    reasons = []
    profile = db.get(StudentProfile, owner)
    if not profile:
        return ["profile_missing"]
    try:
        checked_target(db, profile, lock=False)
    except ApiError as error:
        reasons.append(error.code)
    if db.scalar(select(Exposure.family_id).where(Exposure.user_id == owner).limit(1)):
        reasons.append("reassessment_unavailable")
    else:
        try:
            choose(db, owner)
        except ApiError as error:
            reasons.append(error.code)
    if not developer_pilot(db) and not scoring.policy_reviewed():
        reasons.append("policy_pending")
    if not callable(evaluate_form):
        reasons.append("evaluator_unavailable")
    if not runner.recorded_verification():
        reasons.append("runner_unverified")
    if not worker_available(db):
        reasons.append("worker_unavailable")
    return reasons


def start(db: Session, principal: Principal) -> Attempt:
    owner = principal.user.id
    profile = db.get(StudentProfile, owner, with_for_update=True)
    if not profile:
        raise ApiError(409, "profile_missing", "Complete your profile first.")
    existing = active(db, owner)
    if existing:
        at = now(db)
        advance(db, existing, at)
        bind(db, existing, principal, at)
        return existing
    target = checked_target(db, profile, lock=True)
    if not developer_pilot(db) and not scoring.policy_reviewed():
        raise ApiError(409, "policy_pending", "Scoring policy review is pending.")
    selected = choose(db, owner)
    if not callable(evaluate_form) or not runner.recorded_verification() or not worker_available(db):
        raise ApiError(503, "evaluation_unavailable", "Evaluation services are unavailable.")
    at = now(db)
    attempt = Attempt(user_id=owner, campaign=target.campaign, version=target.version, goal=target.goal,
                      skill_focus=target.skill_focus, policy=scoring.POLICY.version,
                      policy_digest=scoring.policy_digest(), session_hash=principal.session.token_hash,
                      started_at=at)
    db.add(attempt)
    db.flush()
    db.add_all(Section(attempt_id=attempt.id, ordinal=i, code=code, minutes=minutes)
               for i, (code, minutes) in enumerate(TIMING.items(), 1))
    db.flush()
    options_by_question = defaultdict(list)
    for question_id, position in db.execute(select(Option.question_id, Option.position)
                                            .where(Option.question_id.in_([q.id for q, _ in selected]))):
        options_by_question[question_id].append(position)
    reservations = []
    for ordinal, code in enumerate(TIMING, 1):
        items = [(q, f) for q, f in selected if f.section == code]
        random.shuffle(items)
        for position, (question, family) in enumerate(items, 1):
            options = options_by_question[question.id]
            random.shuffle(options)
            allocation = Allocation(attempt_id=attempt.id, ordinal=ordinal, position=position,
                                    question_id=question.id, option_order=options)
            db.add(allocation)
            reservations.append((allocation, family.id))
    db.flush()
    db.add_all(Exposure(user_id=owner, family_id=family_id, allocation_id=allocation.id, reserved_at=at)
               for allocation, family_id in reservations)
    db.flush()
    attempt.started_at = now(db)
    open_section(db, attempt, attempt.started_at)
    return attempt


def responses(db: Session, attempt: Attempt) -> dict[UUID, Response]:
    rows = db.scalars(select(Response).join(Allocation, Allocation.id == Response.allocation_id)
                      .where(Allocation.attempt_id == attempt.id).order_by(Response.revision))
    return {r.allocation_id: r for r in rows}
