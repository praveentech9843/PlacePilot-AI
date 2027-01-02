"""Availability calculations only. No question text or private payloads are queried."""
from collections import Counter
from datetime import date

from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.bank_models import Family, Question, QuestionSource, Review
from app.blueprint import COUNTS, PER_FORM, TIMING
from app.models import Drive
from app.scoring import POLICY, policy_reviewed, policy_digest
from app.assessment_models import WorkerStatus
from app.runner import recorded_verification

SECTIONS = ("A3b", "A3c", "A3d", "A3f", "A3g")
Bucket = tuple[str, str, str]


def developer_pilot(db: Session) -> bool:
    return db.get_bind().get_execution_options().get("developer_pilot") is True


def assessment_status(db: Session) -> str:
    return "submitted" if developer_pilot(db) else "published"


class Summary(BaseModel):
    developer_pilot: bool
    worker_available: bool
    policy_version: str
    policy_reviewed: bool
    evaluator_available: bool
    runner_verified: bool
    content_reviewed: bool
    assessment_enabled: bool
    drafted: int
    original_drafts: int
    per_form: dict[str, int]
    minutes: dict[str, int]
    pair_shortage: int
    reviewed: int
    published: int
    assessment_families: int
    learning_families: int
    sections: dict[str, int]


def inventory(db: Session, campaign: str, version: int, *, for_assessment: bool = False, for_learning: bool = False):
    pilot = (for_assessment or for_learning) and developer_pilot(db)
    last = select(Review.question_id, func.max(Review.id).label("event")).group_by(Review.question_id).subquery()
    rows = db.execute(
        select(Family.id, Family.section, Family.difficulty, Family.skill, QuestionSource.origin,
               QuestionSource.scope, QuestionSource.expires_on, Review.status, Drive.withdrawn_at,
               Question.form, Family.topic)
        .select_from(Question)
        .join(Family, Question.family_id == Family.id)
        .join(QuestionSource, Question.source_id == QuestionSource.id)
        .join(Drive, (Drive.campaign == QuestionSource.campaign) & (Drive.version == QuestionSource.drive_version))
        .join(last, last.c.question_id == Question.id)
        .join(Review, Review.id == last.c.event)
        .where(Drive.campaign == campaign, Drive.version == version)
    )
    counts = Counter()
    drafted = set()
    originals = set()
    reviewed = set()
    available = {}
    breakdown = Counter()
    today = date.today()
    for family, section, difficulty, skill, origin, scope, expiry, status, withdrawn, form, topic in rows:
        counts[status] += 1
        if status == "submitted":
            drafted.add(family)
            if origin == "original_practice":
                originals.add(family)
        else:
            reviewed.add(family)
        eligible = status == "published"
        if pilot:
            eligible = (status == "submitted" and origin == "original_practice" and
                        ((for_assessment and scope == "assessment" and form in ("A", "B"))
                         or (for_learning and scope == "learning" and form is None)))
        eligible = eligible and not withdrawn and (not expiry or expiry >= today)
        breakdown[section, difficulty, skill, origin, scope, status, eligible, form, topic] += 1
        if eligible:
            available[family] = ((section, difficulty, skill), scope)
    return counts, available, breakdown, (len(drafted), len(originals), len(reviewed))


def worker_available(db: Session) -> bool:
    return bool(db.scalar(select(WorkerStatus.policy_digest).where(
        WorkerStatus.policy_digest == policy_digest(), WorkerStatus.verified_until > func.clock_timestamp())))


def summary(db: Session, campaign: str, version: int) -> Summary:
    from app.evaluation import evaluate_form
    pilot = developer_pilot(db)
    counts, available, _, (drafted, originals, reviewed) = inventory(db, campaign, version, for_assessment=True)
    if pilot:
        _, learning_pool, _, _ = inventory(db, campaign, version, for_learning=True)
        available.update(learning_pool)
    sections = dict.fromkeys(SECTIONS, 0)
    learning = 0
    for bucket, scope in available.values():
        if scope == "assessment":
            sections[bucket[0]] += 1
        else:
            learning += 1
    shortage = sum(shortages(available, PER_FORM, set()).values())
    reviewed_policy = not pilot and policy_reviewed()
    verified = recorded_verification()
    evaluator = callable(evaluate_form)
    worker = worker_available(db)
    return Summary(
        developer_pilot=pilot, worker_available=worker,
        policy_version=POLICY.version, policy_reviewed=reviewed_policy,
        evaluator_available=evaluator, runner_verified=verified,
        content_reviewed=not pilot and shortage == 0,
        assessment_enabled=shortage == 0 and (pilot or reviewed_policy) and verified and evaluator and worker,
        drafted=drafted, original_drafts=originals,
        per_form=COUNTS, minutes=TIMING, pair_shortage=shortage,
        reviewed=reviewed,
        published=counts["published"], assessment_families=sum(sections.values()),
        learning_families=learning, sections=sections,
    )


def report(db: Session, campaign: str, version: int) -> dict:
    counts, available, breakdown, _ = inventory(db, campaign, version)
    return {
        "imported": sum(counts.values()),
        "drafted": counts["submitted"],
        "pair_shortage": sum(shortages(available, PER_FORM, set()).values()),
        "reviewed": sum(counts[k] for k in ("approved", "published", "withdrawn", "rejected")),
        "published": counts["published"], "rejected": counts["rejected"],
        "withdrawn": counts["withdrawn"], "unavailable": sum(counts.values()) - len(available),
        "assessment_families": sum(scope == "assessment" for _, scope in available.values()),
        "learning_families": sum(scope == "learning" for _, scope in available.values()),
        "sections": {key: sum(1 for (bucket, scope) in available.values()
                              if bucket[0] == key and scope == "assessment") for key in SECTIONS},
        "breakdown": [
            dict(section=s, difficulty=d, skill=k, origin=o, scope=u, status=r, available=a, versions=n,
                 form=f, topic=t)
            for (s, d, k, o, u, r, a, f, t), n in breakdown.items()
        ],
    }


def pair_shortages(db: Session, campaign: str, version: int, per_form: dict[Bucket, int],
                   excluded: set) -> dict[Bucket, int]:
    """Check two disjoint forms, excluding prior exposures and reservations supplied by the caller."""
    if {key[0] for key in per_form} != set(SECTIONS) or any(type(n) is not int or n < 1 for n in per_form.values()):
        raise ValueError("Provide positive per-form requirements for all five sections")
    _, available, _, _ = inventory(db, campaign, version)
    return shortages(available, per_form, excluded)


def shortages(available, per_form, excluded):
    pool = Counter(bucket for family, (bucket, scope) in available.items()
                   if scope == "assessment" and family not in excluded)
    return {key: 2 * count - pool[key] for key, count in per_form.items() if pool[key] < 2 * count}
