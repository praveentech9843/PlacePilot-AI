"""Internal server-side evaluator for an exact set of immutable, eligible versions."""
from collections import Counter
from dataclasses import dataclass, field
from decimal import Decimal
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app import runner
from app.bank_models import Family, Option, PrivateAnswer, Question, QuestionSource, Review
from app.blueprint import PER_FORM
from app.coding import CodingResult, evaluate_cases
from app.inventory import assessment_status, developer_pilot, inventory
from app.publication import CAMPAIGN, VERSION
from app.scoring import POLICY, policy_reviewed


@dataclass
class Evidence:
    correct: int = 0
    incorrect: int = 0
    unanswered: int = 0
    marks: Decimal = Decimal(0)
    maximum: int = 0

    def record(self, outcome: str, marks: Decimal, maximum: int):
        if outcome == "correct":
            self.correct += 1
        elif outcome == "unanswered":
            self.unanswered += 1
        else:
            self.incorrect += 1
        self.marks += marks
        self.maximum += maximum


@dataclass
class Evaluation:
    version: str = POLICY.version
    sections: dict[str, Evidence] = field(default_factory=dict)
    skills: dict[tuple[str, str], Evidence] = field(default_factory=dict)
    outcomes: dict[UUID, str] = field(default_factory=dict)
    coding: dict[UUID, CodingResult] = field(default_factory=dict)
    totals: Evidence = field(default_factory=Evidence)
    total_marks: Decimal | None = None
    percentage: Decimal | None = None
    status: str = "pending"

    def record(self, family: Family, outcome: str, marks: Decimal, maximum: int):
        self.sections.setdefault(family.section, Evidence()).record(outcome, marks, maximum)
        self.skills.setdefault((family.section, family.skill), Evidence()).record(outcome, marks, maximum)
        self.totals.record(outcome, marks, maximum)


def resolve(db: Session, ids: list[UUID], expected: dict):
    if len(ids) != sum(expected.values()) or len(set(ids)) != len(ids):
        raise ValueError("Incomplete or duplicate assignment")
    if any(not isinstance(key, UUID) for key in ids):
        raise ValueError("Invalid assignment ID")
    _, eligible, _, _ = inventory(db, CAMPAIGN, VERSION, for_assessment=True)
    last = (select(Review.question_id, func.max(Review.id).label("event"))
            .where(Review.question_id.in_(ids)).group_by(Review.question_id).subquery())
    rows = db.execute(
        select(Question, Family, PrivateAnswer)
        .join(Family, Family.id == Question.family_id)
        .join(PrivateAnswer, PrivateAnswer.question_id == Question.id)
        .join(QuestionSource, QuestionSource.id == Question.source_id)
        .join(last, last.c.question_id == Question.id)
        .join(Review, Review.id == last.c.event)
        .where(Question.id.in_(ids), QuestionSource.campaign == CAMPAIGN,
               QuestionSource.drive_version == VERSION, Review.status == assessment_status(db))
        .order_by(Question.id)
    ).all()
    if (len(rows) != len(ids) or len({f.id for _, f, _ in rows}) != len(ids)
            or any(f.id not in eligible or eligible[f.id][1] != "assessment" for _, f, _ in rows)
            or Counter((f.section, f.difficulty, f.skill) for _, f, _ in rows) != expected):
        raise ValueError("Assignment unavailable or inconsistent with blueprint")
    if len({q.form for q, _, _ in rows if q.form}) > 1:
        raise ValueError("Mixed practice forms")
    for q, family, answer in rows:
        if q.format != ("coding" if family.section == "A3g" else "mcq"):
            raise ValueError("Invalid assigned version")
    return rows


def objective(db: Session, rows, responses: dict[UUID, int | None]) -> Evaluation:
    options = db.execute(select(Option.question_id, Option.position)
                         .where(Option.question_id.in_([q.id for q, _, _ in rows])))
    positions = set(options)
    result = Evaluation()
    for question, family, answer in rows:
        selected = responses.get(question.id)
        if selected is not None and (type(selected) is not int or (question.id, selected) not in positions):
            raise ValueError("Invalid option")
        if (question.id, answer.correct_option) not in positions:
            raise ValueError("Unavailable key")
        outcome = "unanswered" if selected is None else "correct" if selected == answer.correct_option else "incorrect"
        marks = Decimal(POLICY.objective_marks if outcome == "correct" else 0)
        result.outcomes[question.id] = outcome
        result.record(family, outcome, marks, POLICY.objective_marks)
    return result


def evaluate_objective(db: Session, ids: list[UUID], responses: dict[UUID, int | None]) -> Evaluation:
    if not responses.keys() <= set(ids):
        raise ValueError("Unassigned response")
    rows = resolve(db, ids, {k: n for k, n in PER_FORM.items() if k[0] != "A3g"})
    result = objective(db, rows, responses)
    result.total_marks = result.totals.marks
    result.percentage = (result.total_marks * 100 / result.totals.maximum).quantize(Decimal("0.01"))
    result.status = "complete"
    return result


def evaluate_form(db: Session, ids: list[UUID], responses: dict[UUID, int | str | None]) -> Evaluation:
    """The caller supplies a trusted assignment. Inputs carry no marks or answer keys."""
    if not responses.keys() <= set(ids):
        raise ValueError("Unassigned response")
    rows = resolve(db, ids, PER_FORM)
    coding = [row for row in rows if row[0].format == "coding"]
    for question, _, _ in coding:
        code = responses.get(question.id)
        if code is not None and (not isinstance(code, str) or len(code.encode()) > 65536):
            raise ValueError("Invalid submission")
    result = objective(db, [row for row in rows if row[0].format == "mcq"], responses)
    if not (developer_pilot(db) or policy_reviewed()) or not runner.verified():
        return Evaluation()
    for question, family, answer in coding:
        source = responses.get(question.id)
        if source and source.strip():
            graded = evaluate_cases(source, answer.cases)
            if graded.marks is None:
                return Evaluation()
            outcome = "correct" if graded.status == "accepted" else "incorrect"
        else:
            graded = CodingResult("unanswered", Decimal(0), 0, len(answer.cases))
            outcome = "unanswered"
        result.coding[question.id] = graded
        result.outcomes[question.id] = outcome
        result.record(family, outcome, graded.marks, POLICY.coding_marks)
    if result.totals.maximum != POLICY.maximum:
        raise ValueError("Policy and blueprint disagree")
    result.total_marks = result.totals.marks
    result.percentage = result.total_marks * 100 / POLICY.maximum
    result.status = "complete"
    return result
