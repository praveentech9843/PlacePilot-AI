"""Availability calculations only. No question text or private payloads are queried."""
from collections import Counter
from datetime import date

from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.bank_models import Family, Question, QuestionSource, Review
from app.models import Drive

SECTIONS = ("A3b", "A3c", "A3d", "A3f", "A3g")
Bucket = tuple[str, str, str]


class Summary(BaseModel):
    reviewed: int
    published: int
    assessment_families: int
    learning_families: int
    sections: dict[str, int]


def inventory(db: Session, campaign: str, version: int):
    last = select(Review.question_id, func.max(Review.id).label("event")).group_by(Review.question_id).subquery()
    rows = db.execute(
        select(Family.id, Family.section, Family.difficulty, Family.skill, QuestionSource.origin,
               QuestionSource.scope, QuestionSource.expires_on, Review.status, Drive.withdrawn_at)
        .select_from(Question)
        .join(Family, Question.family_id == Family.id)
        .join(QuestionSource, Question.source_id == QuestionSource.id)
        .join(Drive, (Drive.campaign == QuestionSource.campaign) & (Drive.version == QuestionSource.drive_version))
        .join(last, last.c.question_id == Question.id)
        .join(Review, Review.id == last.c.event)
        .where(Drive.campaign == campaign, Drive.version == version)
    )
    counts = Counter()
    available = {}
    breakdown = Counter()
    today = date.today()
    for family, section, difficulty, skill, origin, scope, expiry, status, withdrawn in rows:
        counts[status] += 1
        eligible = status == "published" and not withdrawn and (not expiry or expiry >= today)
        breakdown[section, difficulty, skill, origin, scope, status, eligible] += 1
        if eligible:
            available[family] = ((section, difficulty, skill), scope)
    return counts, available, breakdown


def summary(db: Session, campaign: str, version: int) -> Summary:
    counts, available, _ = inventory(db, campaign, version)
    sections = dict.fromkeys(SECTIONS, 0)
    learning = 0
    for bucket, scope in available.values():
        if scope == "assessment":
            sections[bucket[0]] += 1
        else:
            learning += 1
    return Summary(
        reviewed=sum(counts[k] for k in ("approved", "published", "withdrawn", "rejected")),
        published=counts["published"], assessment_families=sum(sections.values()),
        learning_families=learning, sections=sections,
    )


def report(db: Session, campaign: str, version: int) -> dict:
    counts, available, breakdown = inventory(db, campaign, version)
    return {
        "imported": sum(counts.values()),
        "reviewed": sum(counts[k] for k in ("approved", "published", "withdrawn", "rejected")),
        "published": counts["published"], "rejected": counts["rejected"],
        "withdrawn": counts["withdrawn"], "unavailable": sum(counts.values()) - len(available),
        "assessment_families": sum(scope == "assessment" for _, scope in available.values()),
        "learning_families": sum(scope == "learning" for _, scope in available.values()),
        "sections": {key: sum(1 for (bucket, scope) in available.values()
                              if bucket[0] == key and scope == "assessment") for key in SECTIONS},
        "breakdown": [
            dict(section=s, difficulty=d, skill=k, origin=o, scope=u, status=r, available=a, versions=n)
            for (s, d, k, o, u, r, a), n in breakdown.items()
        ],
    }


def pair_shortages(db: Session, campaign: str, version: int, per_form: dict[Bucket, int],
                   excluded: set) -> dict[Bucket, int]:
    """Check two disjoint forms, excluding prior exposures and reservations supplied by the caller."""
    if {key[0] for key in per_form} != set(SECTIONS) or any(type(n) is not int or n < 1 for n in per_form.values()):
        raise ValueError("Provide positive per-form requirements for all five sections")
    _, available, _ = inventory(db, campaign, version)
    pool = Counter(bucket for family, (bucket, scope) in available.items()
                   if scope == "assessment" and family not in excluded)
    return {key: 2 * count - pool[key] for key, count in per_form.items() if pool[key] < 2 * count}
