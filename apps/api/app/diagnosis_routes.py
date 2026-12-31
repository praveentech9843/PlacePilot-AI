from datetime import datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID

from fastapi import APIRouter
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import select

from app import assessment, diagnosis
from app.auth import Current, DB, Writer
from app.diagnosis_models import Feedback, Finding
from app.errors import ApiError, Error
from app.inventory import developer_pilot
from app.schemas import Input

router = APIRouter(prefix="/api/v1/attempts", tags=["Diagnosis"],
                   responses={code: {"model": Error} for code in (401, 403, 404, 409, 422)})


class Note(Input):
    kind: Literal["context", "dispute"]
    body: str = Field(max_length=1000)

    @field_validator("body")
    @classmethod
    def validate_body(cls, value: str) -> str:
        if not value.strip() or "\0" in value:
            raise ValueError("A description is required.")
        return value.strip()


class Recorded(Note):
    created_at: datetime


class Item(BaseModel):
    position: int
    outcome: Literal["correct", "incorrect", "unanswered"]
    revision: int | None
    changes: int
    verdict: str | None
    marks: Decimal
    maximum: int


class Detail(BaseModel):
    id: UUID
    kind: str
    skill: str | None
    section: str
    evidence_count: int
    interpretation: str
    uncertainty: str
    priority: str
    expired: bool | None
    items: list[Item]
    feedback: list[Recorded]


class Diagnosis(BaseModel):
    goal: str
    started_at: datetime
    marks: Decimal
    correct: int
    incorrect: int
    unanswered: int
    result_version: int
    rule: str
    developer_pilot: bool
    findings: list[Detail]


@router.get("/{attempt_id}/diagnosis")
def read_diagnosis(attempt_id: UUID, principal: Current, db: DB) -> Diagnosis:
    attempt = assessment.owned(db, principal, attempt_id)
    result = diagnosis.current_result(db, attempt)
    findings = diagnosis.findings_for(db, attempt, result)
    notes = db.scalars(select(Feedback).where(Feedback.finding_id.in_([f.id for f in findings]))
                       .order_by(Feedback.created_at)).all()
    details = [
        Detail(id=f.id, kind=f.kind, section=f.section, skill=f.skill, evidence_count=f.evidence_count,
               interpretation=f.interpretation, uncertainty=f.uncertainty, priority=f.priority,
               expired=f.observations["expired"], items=f.observations["items"],
               feedback=[Recorded.model_validate(n, from_attributes=True) for n in notes if n.finding_id == f.id])
        for f in findings
    ]
    totals = result.evidence["totals"]
    response = Diagnosis(goal=attempt.goal, started_at=attempt.started_at, marks=result.marks,
                         correct=totals["correct"], incorrect=totals["incorrect"], unanswered=totals["unanswered"],
                         result_version=result.version, rule=diagnosis.RULE,
                         developer_pilot=developer_pilot(db), findings=details)
    db.commit()
    return response


@router.post("/{attempt_id}/diagnosis/{finding_id}/feedback")
def save_feedback(attempt_id: UUID, finding_id: UUID, note: Note, principal: Writer, db: DB) -> Recorded:
    attempt = assessment.owned(db, principal, attempt_id)
    result = diagnosis.current_result(db, attempt)
    finding = db.scalar(select(Finding).where(Finding.id == finding_id, Finding.attempt_id == attempt.id,
                                             Finding.rule == diagnosis.RULE, Finding.result_version == result.version))
    if not finding:
        raise ApiError(404, "finding_missing", "This finding is unavailable. Refresh the diagnosis.")
    existing = db.scalar(select(Feedback).where(Feedback.finding_id == finding.id,
                                                Feedback.kind == note.kind, Feedback.body == note.body))
    if not existing:
        existing = Feedback(finding_id=finding.id, **note.model_dump())
        db.add(existing)
        db.flush()
    response = Recorded.model_validate(existing, from_attributes=True)
    db.commit()
    return response
