"""Consent-gated coaching. No database transaction is held during provider I/O."""
from datetime import datetime, timedelta
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Query, Request
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import func, select

from app import assessment, mentor_context, mentor_provider, preparation
from app.assessment_models import Attempt
from app.auth import Current, DB, Writer, current_principal
from app.errors import ApiError, Error
from app.mentor_models import Consent, Conversation, Message, Suggestion, Turn
from app.models import StudentProfile
from app.diagnosis_models import Finding
from app.preparation_models import Task
from app.schemas import Input

router = APIRouter(prefix="/api/v1/mentor", tags=["Mentor"],
                   responses={code: {"model": Error} for code in (401, 403, 404, 409, 422, 429, 502, 503)})


class Permission(Input):
    granted: bool = Field(strict=True)
    notice: Literal["gemini-paid-v1"]
    model: str = Field(max_length=80)
    revision: int = Field(strict=True, ge=0)


class Question(Input):
    result_version: int = Field(strict=True, ge=1)
    revision: int = Field(strict=True, ge=0)
    consent_revision: int = Field(strict=True, ge=1)
    finding_id: UUID
    question: str = Field(min_length=1, max_length=480)
    minutes: int = Field(strict=True, ge=5, le=600)
    style: Literal["step by step", "brief", "example first"]

    @field_validator("question")
    @classmethod
    def text(cls, value):
        if not value.strip() or not value.isprintable():
            raise ValueError("Use a short, single-line learning question.")
        return value.strip()


class Decision(Input):
    decision: Literal["accepted", "dismissed"]
    minutes: int | None = Field(default=None, strict=True, ge=5, le=600)
    activity: str | None = Field(default=None, max_length=600)


class Citation(BaseModel):
    finding_id: UUID
    skill: str
    reason: str
    practice: dict[str, int]


class ProposalView(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    minutes: int
    activity: str
    status: str
    plan_revision: int
    skill: str


class Exchange(BaseModel):
    revision: int
    question: str
    explanation: str
    example: str
    limitations: str
    actions: list[str]
    evidence: list[Citation]
    suggestion: ProposalView | None
    created_at: datetime


class Overview(BaseModel):
    provider: str
    model: str
    notice: str
    consent: bool
    consent_revision: int
    active: bool
    attempt_id: UUID | None = None
    result_version: int | None = None
    goal: str | None = None
    plan_revision: int | None = None
    revision: int = 0
    skills: list[preparation.Recommendation] = []
    messages: list[Exchange] = []
    more: bool = False


def consent(db, owner):
    return db.scalar(select(Consent).where(Consent.user_id == owner).order_by(Consent.revision.desc()).limit(1))


def permitted(record, settings):
    return bool(record and record.granted and record.notice == mentor_provider.NOTICE
                and record.model == settings.gemini_model)


def lock_student(db, owner):
    # Also serializes with assessment admission, including starts in another browser session.
    if not db.get(StudentProfile, owner, with_for_update=True):
        raise ApiError(409, "profile_missing", "Complete your profile first.")


def active(db, owner):
    return bool(db.scalar(select(Attempt.id).where(Attempt.user_id == owner, Attempt.state == "active")))


def conversation(db, attempt, result):
    return db.scalar(select(Conversation).where(Conversation.attempt_id == attempt.id,
                                                Conversation.result_version == result.version))


def exchange(db, message):
    proposal = db.scalar(select(Suggestion).where(Suggestion.conversation_id == message.conversation_id,
                                                  Suggestion.message_revision == message.revision))
    view = None
    if proposal:
        task = db.get(Task, proposal.task_id)
        skill = db.get(Finding, task.finding_id).skill
        view = ProposalView(id=proposal.id, minutes=proposal.minutes, activity=proposal.activity,
                            status=proposal.status, plan_revision=proposal.plan_revision, skill=skill)
    return Exchange(revision=message.revision, created_at=message.created_at, question=message.question,
                    evidence=message.evidence, suggestion=view, **message.response)


def history(db, thread, limit, before=None):
    if not thread:
        return []
    query = select(Message).where(Message.conversation_id == thread.id)
    if before:
        query = query.where(Message.revision < before)
    return list(reversed(db.scalars(query.order_by(Message.revision.desc()).limit(limit)).all()))


@router.get("")
def read(request: Request, principal: Current, db: DB, attempt_id: UUID | None = None,
         before: int | None = Query(None, ge=1)) -> Overview:
    owner = principal.user.id
    settings = request.app.state.settings
    lock_student(db, owner)
    record = consent(db, owner)
    view = Overview(provider=mentor_provider.status(settings), model=settings.gemini_model,
                    notice=mentor_provider.NOTICE, consent=permitted(record, settings),
                    consent_revision=record.revision if record else 0, active=active(db, owner))
    if view.active or not attempt_id and not db.scalar(select(Attempt.id).where(
            Attempt.user_id == owner, Attempt.state == "evaluated")):
        return view
    attempt, result, plan = preparation.evidence(db, principal, attempt_id)
    view.attempt_id, view.result_version, view.goal = attempt.id, result.version, attempt.goal
    view.plan_revision = plan.revision if plan else None
    view.skills = preparation.recommendations(db, attempt, result)
    thread = conversation(db, attempt, result)
    if thread and view.consent:
        messages = history(db, thread, 21, before)
        view.more = len(messages) > 20
        view.messages = [exchange(db, m) for m in messages[-20:]]
        view.revision = thread.revision
    db.commit()
    return view


@router.put("/consent")
def decide_consent(data: Permission, request: Request, principal: Writer, db: DB):
    settings = request.app.state.settings
    owner = principal.user.id
    lock_student(db, owner)
    record = consent(db, owner)
    revision = record.revision if record else 0
    if data.granted:
        if data.revision != revision or data.model != settings.gemini_model:
            raise ApiError(409, "mentor_stale", "Review the current consent notice.")
        if active(db, owner) or mentor_provider.status(settings) != "configured":
            raise ApiError(409, "mentor_unavailable", "Mentoring is unavailable.")
    db.add(Consent(user_id=owner, revision=revision + 1, granted=data.granted,
                   notice=data.notice, model=settings.gemini_model))
    db.commit()
    return {"consent": data.granted, "consent_revision": revision + 1}


def authorized(request, db, principal, attempt_id, consent_revision=None):
    owner = principal.user.id
    settings = request.app.state.settings
    lock_student(db, owner)
    if active(db, owner):
        raise ApiError(409, "mentor_active", "Finish the timed drive before using the mentor.")
    record = consent(db, owner)
    if not permitted(record, settings) or consent_revision is not None and record.revision != consent_revision:
        raise ApiError(403, "mentor_consent", "Review the consent notice before using the mentor.")
    return preparation.evidence(db, principal, attempt_id)


def reserve(db, owner, thread, consent_revision):
    now = assessment.now(db)
    recent = db.scalars(select(Turn).where(Turn.user_id == owner, Turn.started_at > now - timedelta(minutes=1))).all()
    if len(recent) >= 5 or any(t.state == "pending" and t.started_at > now - timedelta(seconds=30) for t in recent):
        raise ApiError(429, "mentor_rate", "Wait before sending another question.")
    turn = Turn(user_id=owner, conversation_id=thread.id, consent_revision=consent_revision)
    db.add(turn)
    db.flush()
    db.commit()
    return turn.id


def build(db, attempt, result, plan, thread, data):
    if result.version != data.result_version or (thread.revision if thread else 0) != data.revision:
        raise ApiError(409, "mentor_stale", "Refresh the current result and conversation.")
    observations = mentor_context.skills(db, attempt, result, plan)
    selected = next((s for s in observations if s.finding_id == data.finding_id), None)
    if not selected:
        raise ApiError(404, "finding_missing", "Choose a skill from your current result.")
    return mentor_context.context(db, attempt, result, plan, observations, selected, data, history(db, thread, 3))


@router.post("/{attempt_id}/messages")
def send(attempt_id: UUID, data: Question, request: Request, principal: Writer, db: DB) -> Exchange:
    settings = request.app.state.settings
    attempt, result, plan = authorized(request, db, principal, attempt_id, data.consent_revision)
    if mentor_provider.status(settings) != "configured":
        raise ApiError(503, "mentor_unavailable", "The provider is unavailable.")
    thread = conversation(db, attempt, result)
    context, _ = build(db, attempt, result, plan, thread, data)
    if not thread:
        thread = Conversation(attempt_id=attempt.id, result_version=result.version)
        db.add(thread)
        db.flush()
    turn_id = reserve(db, principal.user.id, thread, data.consent_revision)
    try:
        # Recheck immediately before dispatch. Release the connection so withdrawal can proceed.
        db.expire_all()
        principal = current_principal(request, db)
        attempt, result, plan = authorized(request, db, principal, attempt_id, data.consent_revision)
        thread = conversation(db, attempt, result)
        current, _ = build(db, attempt, result, plan, thread, data)
        if context != current:
            raise ApiError(409, "mentor_stale", "The study evidence changed.")
        db.commit()
        reply = mentor_provider.ask(mentor_provider.Gemini(settings), context)
        db.expire_all()
        principal = current_principal(request, db)
        attempt, result, plan = authorized(request, db, principal, attempt_id, data.consent_revision)
        thread = conversation(db, attempt, result)
        current, allowed = build(db, attempt, result, plan, thread, data)
        turn = db.get(Turn, turn_id)
        if current != context or assessment.now(db) - turn.started_at > timedelta(seconds=30):
            raise ApiError(409, "mentor_stale", "The study evidence changed or the request expired.")
        citations = mentor_context.validate(reply, context, allowed)
        turn.state = "complete"
        thread.revision += 1
        message = Message(conversation_id=thread.id, revision=thread.revision, turn_id=turn.id,
                          question=data.question, focus=context["request"], evidence=citations,
                          response=reply.model_dump(exclude={"references", "suggestion"}), rule=mentor_provider.RULE)
        db.add(message)
        db.flush()
        if reply.suggestion:
            proposal = reply.suggestion
            db.add(Suggestion(conversation_id=thread.id, message_revision=message.revision,
                              task_id=allowed[proposal.reference].task.id, plan_revision=plan.revision,
                              activity=mentor_context.ACTIVITIES[proposal.activity], minutes=proposal.minutes))
            db.flush()
        view = exchange(db, message)
        db.commit()
        return view
    except Exception:
        db.rollback()
        turn = db.get(Turn, turn_id)
        if turn and turn.state == "pending":
            turn.state = "failed"
            db.commit()
        raise


@router.put("/{attempt_id}/suggestions/{suggestion_id}")
def decide(attempt_id: UUID, suggestion_id: UUID, data: Decision, request: Request,
           principal: Writer, db: DB):
    attempt, result, plan = authorized(request, db, principal, attempt_id)
    thread = conversation(db, attempt, result)
    proposal = db.get(Suggestion, suggestion_id, with_for_update=True)
    if not thread or not proposal or proposal.conversation_id != thread.id:
        raise ApiError(404, "mentor_missing", "This suggestion is unavailable.")
    if proposal.status != "pending":
        raise ApiError(409, "mentor_stale", "This suggestion has already been decided.")
    if data.decision == "accepted":
        task = db.get(Task, proposal.task_id)
        if not plan or task.plan_id != plan.id or plan.revision != proposal.plan_revision:
            raise ApiError(409, "plan_conflict", "The plan has changed.")
        event = preparation.current_event(db, task)
        activity = data.activity if data.activity is not None else proposal.activity
        if not activity.strip() or "\0" in activity:
            raise ApiError(422, "invalid_plan", "Enter an activity.")
        preparation.apply_change(db, plan, task, preparation.Change(
            revision=proposal.plan_revision, status=event.status, minutes=data.minutes or proposal.minutes,
            activity=activity))
    proposal.status = data.decision
    proposal.decided_at = assessment.now(db)
    db.commit()
    return {"status": proposal.status}
