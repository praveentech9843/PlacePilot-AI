from datetime import datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID

from fastapi import APIRouter
from pydantic import BaseModel, Field, model_validator
from sqlalchemy import select

from app import assessment
from app.assessment_models import Allocation, Attempt, IntegrityEvent, Job, Receipt, Reflection, Response, Result
from app.models import StudentProfile
from app.auth import Current, DB, Writer
from app.bank_models import Option, Question
from app.errors import ApiError, Error
from app.schemas import Input

router = APIRouter(prefix="/api/v1/attempts", tags=["Placement drives"],
                   responses={code: {"model": Error} for code in (401, 403, 404, 409, 422, 503)})


class Revision(Input):
    revision: int = Field(strict=True, ge=0)


class Save(Revision):
    option: int | None = Field(default=None, strict=True, ge=1)
    code: str | None = Field(default=None, strict=True, max_length=65536)
    flagged: bool = Field(strict=True)

    @model_validator(mode="after")
    def valid_response(self):
        if self.code is not None and (self.option is not None or "\0" in self.code
                                      or len(self.code.encode()) > 65536):
            raise ValueError("Invalid answer")
        return self


class Observation(Input):
    event_id: UUID
    kind: Literal["fullscreen_exit", "visibility_change", "connection_interruption"]
    visibility: Literal["hidden", "visible"] | None = None

    @model_validator(mode="after")
    def valid_observation(self):
        if (self.kind == "visibility_change") != (self.visibility is not None):
            raise ValueError("Invalid visibility")
        return self


class Acknowledgement(BaseModel):
    revision: int
    saved_at: datetime


class Ticket(BaseModel):
    id: UUID
    revision: int
    submitted_at: datetime
    reason: str


class Item(BaseModel):
    id: UUID
    position: int
    format: Literal["mcq", "coding"]
    prompt: str
    options: list[str]
    option: int | None
    code: str | None
    flagged: bool


class Window(BaseModel):
    ordinal: int
    code: str
    opened_at: datetime
    deadline: datetime
    cursor: int
    items: list[Item]


class Entry(BaseModel):
    id: UUID
    campaign: str
    version: int
    goal: str
    policy: str
    state: Literal["active", "submitted", "evaluating", "evaluated", "abandoned", "interrupted"]
    revision: int
    started_at: datetime
    skill_focus: str | None


class History(BaseModel):
    attempts: list[Entry]
    blockers: list[str]


class Notes(Input):
    skill: str = Field(min_length=1, max_length=64)
    notes: str = Field(max_length=3000)


class Snapshot(Entry):
    server_time: datetime
    section: Window | None
    receipt: Ticket | None


class Evidence(BaseModel):
    correct: int
    incorrect: int
    unanswered: int
    marks: Decimal
    maximum: int


class Skill(Evidence):
    section: str
    skill: str


class Report(BaseModel):
    version: int
    policy: str
    evaluated_at: datetime
    marks: Decimal
    percentage: Decimal
    sections: dict[str, Evidence]
    skills: list[Skill]
    totals: Evidence


class Outcome(BaseModel):
    status: Literal["pending", "unavailable", "evaluated"]
    result: Report | None = None


def ticket(db: DB, attempt: Attempt) -> Ticket | None:
    row = db.get(Receipt, attempt.id)
    if row:
        return Ticket.model_validate(row, from_attributes=True)
    return None


def window(db: DB, attempt: Attempt) -> Window:
    current = assessment.section(db, attempt)
    saved = assessment.responses(db, attempt)
    rows = db.execute(
        select(Allocation, Question.prompt, Question.format)
        .join(Question, Question.id == Allocation.question_id)
        .where(Allocation.attempt_id == attempt.id, Allocation.ordinal == current.ordinal)
        .order_by(Allocation.position)
    ).all()
    options = {(key, pos): body for key, pos, body in db.execute(
        select(Option.question_id, Option.position, Option.body)
        .where(Option.question_id.in_([item.question_id for item, _, _ in rows]))
    )}
    items = []
    for allocation, prompt, kind in rows:
        response = saved.get(allocation.id)
        selection = None
        if response and response.option_position is not None:
            selection = allocation.option_order.index(response.option_position) + 1
        items.append(Item(id=allocation.id, position=allocation.position, prompt=prompt, format=kind,
                          options=[options[allocation.question_id, i] for i in allocation.option_order], option=selection,
                          code=response.code if response else None, flagged=response.flagged if response else False))
    return Window(ordinal=current.ordinal, code=current.code, opened_at=current.opened_at,
                  deadline=current.deadline, cursor=attempt.cursor, items=items)


def snapshot(db: DB, attempt: Attempt) -> Snapshot:
    at = assessment.now(db)
    assessment.advance(db, attempt, at)
    result = Snapshot(id=attempt.id, campaign=attempt.campaign, version=attempt.version, goal=attempt.goal,
                      policy=attempt.policy, state=attempt.state, revision=attempt.revision,
                      server_time=at, started_at=attempt.started_at, skill_focus=attempt.skill_focus,
                      section=window(db, attempt) if attempt.state == "active" else None,
                      receipt=ticket(db, attempt))
    db.commit()
    return result


@router.get("")
def history(principal: Current, db: DB) -> History:
    owner = principal.user.id
    active = assessment.active(db, owner)
    if active:
        assessment.advance(db, active, assessment.now(db))
    rows = db.scalars(select(Attempt).where(Attempt.user_id == owner).order_by(Attempt.started_at.desc()))
    entries = [Entry.model_validate(row, from_attributes=True) for row in rows]
    reasons = assessment.blockers(db, owner)
    db.commit()
    return History(attempts=entries, blockers=reasons)


@router.get("/{attempt_id}/reflection")
def reflection(attempt_id: UUID, principal: Current, db: DB) -> Notes | None:
    assessment.owned(db, principal, attempt_id)
    row = db.get(Reflection, attempt_id)
    return Notes.model_validate(row, from_attributes=True) if row else None


@router.put("/{attempt_id}/reflection")
def reflect(attempt_id: UUID, data: Notes, principal: Writer, db: DB) -> Notes:
    attempt = assessment.owned(db, principal, attempt_id)
    if attempt.state != "evaluated":
        raise ApiError(409, "result_pending", "Wait for a finalized assessment.")
    profile = db.get(StudentProfile, principal.user.id)
    if "\0" in data.notes or data.skill not in [attempt.skill_focus, *profile.technical_skills]:
        raise ApiError(422, "invalid_input", "Check your notes and skill.")
    db.merge(Reflection(attempt_id=attempt_id, **data.model_dump()))
    db.commit()
    return data


@router.post("")
def start(principal: Writer, db: DB) -> Snapshot:
    return snapshot(db, assessment.start(db, principal))


@router.get("/active")
def find_active(principal: Current, db: DB) -> Snapshot | None:
    attempt = assessment.active(db, principal.user.id)
    if not attempt:
        return None
    at = assessment.now(db)
    assessment.advance(db, attempt, at)
    assessment.bind(db, attempt, principal, at)
    return snapshot(db, attempt)


@router.get("/{attempt_id}")
def read(attempt_id: UUID, principal: Current, db: DB) -> Snapshot:
    return snapshot(db, assessment.owned(db, principal, attempt_id))


@router.post("/{attempt_id}/resume")
def resume(attempt_id: UUID, principal: Writer, db: DB) -> Snapshot:
    return snapshot(db, assessment.owned(db, principal, attempt_id, resume=True))


def current_item(db: DB, attempt: Attempt, allocation_id: UUID) -> Allocation:
    item = db.get(Allocation, allocation_id)
    if not item or item.attempt_id != attempt.id or item.ordinal != attempt.current_section:
        raise ApiError(404, "item_missing", "Question unavailable in this section.")
    return item


@router.put("/{attempt_id}/responses/{allocation_id}")
def save(attempt_id: UUID, allocation_id: UUID, data: Save, principal: Writer, db: DB) -> Acknowledgement:
    attempt = assessment.owned(db, principal, attempt_id)
    assessment.check_write(db, attempt, data.revision)
    item = current_item(db, attempt, allocation_id)
    if (item.option_order and data.code is not None) or (data.option and data.option > len(item.option_order)):
        raise ApiError(422, "invalid_answer", "Check the response format.")
    option = item.option_order[data.option - 1] if data.option else None
    at = assessment.write_time(db, attempt, data.revision)
    attempt.revision += 1
    attempt.cursor = item.position
    db.add(Response(allocation_id=item.id, revision=attempt.revision, saved_at=at,
                    option_position=option, code=data.code, flagged=data.flagged))
    db.commit()
    return Acknowledgement(revision=attempt.revision, saved_at=at)


@router.put("/{attempt_id}/cursor/{allocation_id}")
def navigate(attempt_id: UUID, allocation_id: UUID, data: Revision, principal: Writer, db: DB) -> Acknowledgement:
    attempt = assessment.owned(db, principal, attempt_id)
    assessment.check_write(db, attempt, data.revision)
    item = current_item(db, attempt, allocation_id)
    at = assessment.write_time(db, attempt, data.revision)
    attempt.cursor = item.position
    attempt.revision += 1
    db.commit()
    return Acknowledgement(revision=attempt.revision, saved_at=at)


@router.post("/{attempt_id}/sections/{ordinal}/complete")
def complete(attempt_id: UUID, ordinal: int, data: Revision, principal: Writer, db: DB) -> Snapshot:
    attempt = assessment.owned(db, principal, attempt_id)
    assessment.check_write(db, attempt, data.revision)
    if ordinal != attempt.current_section:
        raise ApiError(409, "section_locked", "Only the current section can be completed.")
    at = assessment.write_time(db, attempt, data.revision)
    assessment.close_section(db, attempt, at, "completed")
    return snapshot(db, attempt)


@router.post("/{attempt_id}/events")
def observe(attempt_id: UUID, data: Observation, principal: Writer, db: DB) -> Acknowledgement:
    attempt = assessment.owned(db, principal, attempt_id)
    event = db.scalar(select(IntegrityEvent).where(IntegrityEvent.attempt_id == attempt.id,
                                                  IntegrityEvent.event_id == data.event_id))
    if event and (event.kind, event.visibility) != (data.kind, data.visibility):
        raise ApiError(409, "event_conflict", "Event identifier already used.")
    if not event:
        if attempt.state != "active":
            db.commit()
            raise ApiError(409, "attempt_closed", "This assessment has ended.")
        event = IntegrityEvent(attempt_id=attempt.id, recorded_at=assessment.now(db), **data.model_dump())
        db.add(event)
    db.commit()
    return Acknowledgement(revision=attempt.revision, saved_at=event.recorded_at)


@router.post("/{attempt_id}/submit")
def submit(attempt_id: UUID, data: Revision, principal: Writer, db: DB) -> Ticket:
    attempt = assessment.owned(db, principal, attempt_id)
    if attempt.state == "active":
        assessment.check_write(db, attempt, data.revision)
        if attempt.current_section != len(assessment.TIMING):
            raise ApiError(409, "section_required", "Complete the earlier sections first.")
        at = assessment.write_time(db, attempt, data.revision)
        assessment.close_section(db, attempt, at, "submitted")
    receipt = ticket(db, attempt)
    if not receipt:
        raise ApiError(409, "attempt_closed", "This assessment has ended without submission.")
    db.commit()
    return receipt


@router.post("/{attempt_id}/abandon")
def abandon(attempt_id: UUID, data: Revision, principal: Writer, db: DB) -> Snapshot:
    attempt = assessment.owned(db, principal, attempt_id)
    at = assessment.write_time(db, attempt, data.revision)
    assessment.terminate(db, attempt, at, "abandoned")
    return snapshot(db, attempt)


@router.get("/{attempt_id}/result")
def result(attempt_id: UUID, principal: Current, db: DB) -> Outcome:
    attempt = assessment.owned(db, principal, attempt_id)
    if attempt.state == "evaluated":
        row = db.scalar(select(Result).where(Result.attempt_id == attempt.id).order_by(Result.version.desc()))
        report = Report(version=row.version, policy=row.policy, evaluated_at=row.evaluated_at,
                        marks=row.marks, percentage=row.percentage, sections=row.evidence["sections"],
                        skills=row.evidence["skills"], totals=row.evidence["totals"])
        outcome = Outcome(status="evaluated", result=report)
    elif attempt.state in ("submitted", "evaluating"):
        job = db.get(Job, attempt.id)
        outcome = Outcome(status="unavailable" if job.state == "blocked" else "pending")
    else:
        outcome = Outcome(status="unavailable")
    db.commit()
    return outcome
