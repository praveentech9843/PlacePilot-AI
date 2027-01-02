"""Owner-only preparation from the current finalized diagnosis."""
from collections import Counter
from datetime import datetime
from typing import Literal
from uuid import UUID

from fastapi import APIRouter
from pydantic import BaseModel, Field, model_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import assessment, diagnosis, learning
from app.assessment_models import Attempt
from app.auth import Current, DB, Writer
from app.bank_models import Option, Question
from app.diagnosis_models import Finding
from app.errors import ApiError, Error
from app.inventory import developer_pilot
from app.preparation_models import Plan, PlanVersion, Practice, PracticeResponse, Task, TaskEvent
from app.schemas import Input

router = APIRouter(prefix="/api/v1/preparation", tags=["Preparation"],
                   responses={code: {"model": Error} for code in (401, 403, 404, 409, 422)})
RULE = "placepilot-preparation-v1"
Status = Literal["accepted", "postponed", "completed", "dismissed"]
OBJECTIVES = {
    "Arithmetic": "Check the order of operations and estimate the result.",
    "Proportional reasoning": "Identify the base quantity and compare equivalent ratios.",
    "Data interpretation": "Match the figures to the correct rows, units and totals.",
    "Rates": "Express the quantities in a common unit before calculating a rate.",
    "Measurement": "Convert units and check the dimensions of the result.",
    "Grammar": "Identify the subject and check agreement with the verb.",
    "Vocabulary": "Use nearby words to infer the intended meaning.",
    "Reading": "Identify the passage evidence supporting your conclusion.",
    "Editing": "Revise a sentence while preserving its intended meaning.",
    "Coherence": "Connect the main idea to its supporting sentences.",
    "Deduction": "Separate what must follow from what is merely possible.",
    "Ordering": "Draw the relative positions implied by each clue.",
    "Patterns": "Test a proposed rule against every given term.",
    "Spatial reasoning": "Track orientation and position after each transformation.",
    "Constraints": "Eliminate candidates that violate a stated condition.",
    "Algebra": "Translate the conditions into equations and verify by substitution.",
    "Counting": "Partition possibilities into disjoint cases.",
    "Probability": "Define the sample space and count favourable outcomes.",
    "Optimization": "Compare feasible alternatives and check the boundary cases.",
    "Logical reasoning": "Check each implication with a counterexample.",
    "Sequence processing": "Trace the sequence in Python and test the first and last elements.",
    "State tracking": "Trace state changes in Python and check the initial and final states.",
}


class Accept(Input):
    result_version: int = Field(strict=True, ge=1)
    minutes: int = Field(strict=True, ge=5, le=600)
    priorities: list[UUID] = Field(min_length=1, max_length=22)


class Change(Input):
    revision: int = Field(strict=True, ge=1)
    status: Status
    minutes: int = Field(strict=True, ge=5, le=600)
    activity: str = Field(min_length=1, max_length=600)

    @model_validator(mode="after")
    def validate_activity(self):
        if not self.activity.strip() or "\0" in self.activity:
            raise ValueError("Enter a study activity.")
        return self


class Answer(Input):
    choice: int | None = Field(default=None, strict=True, ge=1)
    code: str | None = Field(default=None, max_length=65536)

    @model_validator(mode="after")
    def validate_answer(self):
        if (self.choice is None) == (self.code is None):
            raise ValueError("Choose an option or submit code.")
        if self.code is not None and (not self.code.strip() or "\0" in self.code or len(self.code.encode()) > 65536):
            raise ValueError("Invalid Python response.")
        return self


class Recommendation(BaseModel):
    finding_id: UUID
    skill: str
    section: str
    reason: str
    objective: str
    activity: str
    criteria: str
    available: int
    priority: str


class Exercise(BaseModel):
    id: UUID
    state: str
    prompt: str | None
    options: list[str]
    format: str
    choice: int | None
    outcome: str | None
    explanation: str | None
    exposed_at: datetime


class TaskView(Recommendation):
    id: UUID
    status: Status
    minutes: int
    practice: list[Exercise]


class Overview(BaseModel):
    attempt_id: UUID
    result_version: int
    goal: str
    pilot: bool
    rule: str
    revision: int | None
    budget: int | None
    coding_available: bool
    recommendations: list[Recommendation]
    tasks: list[TaskView]


def evidence(db, principal, attempt_id):
    if attempt_id is None:
        attempt_id = db.scalar(select(Attempt.id).where(Attempt.user_id == principal.user.id,
                                                        Attempt.state == "evaluated")
                               .order_by(Attempt.started_at.desc()).limit(1))
        if not attempt_id:
            raise ApiError(404, "preparation_missing", "Complete a drive to prepare from its evidence.")
    attempt = assessment.owned(db, principal, attempt_id)
    result = diagnosis.current_result(db, attempt)
    plan = db.scalar(select(Plan).where(Plan.attempt_id == attempt_id, Plan.result_version == result.version))
    return attempt, result, plan


def recommendations(db, attempt, result):
    available = Counter((f.section, f.skill) for _, f in learning.pool(db, attempt.user_id))
    records = []
    for finding in diagnosis.findings_for(db, attempt, result):
        if not finding.skill:
            continue
        skill = finding.skill
        counts = Counter(i["outcome"] for i in finding.observations["items"])
        reason = f"{counts['correct']} correct · {counts['incorrect']} incorrect · {counts['unanswered']} unanswered. "
        reason += f"{finding.interpretation} {finding.uncertainty}"
        objective = OBJECTIVES[skill]
        activity = finding.priority
        records.append(Recommendation(finding_id=finding.id, skill=skill, section=finding.section, reason=reason,
                                      objective=objective, activity=activity, criteria="Complete one example and explain your approach.",
                                      available=available[finding.section, skill], priority=finding.kind))
    order = {"practice": 0, "coding": 1, "isolated": 2, "insufficient": 3, "strength": 4}
    return sorted(records, key=lambda r: (order[r.priority], r.skill))


def current_event(db, task):
    return db.scalar(select(TaskEvent).where(TaskEvent.task_id == task.id).order_by(TaskEvent.revision.desc()))


def exercise(db, session):
    question = db.get(Question, session.question_id)
    try:
        answer = learning.private_answer(db, session)
    except ApiError as error:
        if error.code != "learning_unavailable":
            raise
        return Exercise(id=session.id, state="unavailable", prompt=None,
                        options=[], format=question.format, choice=None, outcome=None, explanation=None,
                        exposed_at=session.exposed_at)
    response = db.get(PracticeResponse, session.id)
    options = db.scalars(select(Option.body).where(Option.question_id == question.id).order_by(Option.position)).all()
    return Exercise(id=session.id, state=session.state, prompt=question.prompt, options=options, format=question.format,
                    choice=response.choice if response else None, outcome=response.outcome if response else None,
                    explanation=answer.explanation if session.state == "graded" else None, exposed_at=session.exposed_at)


def overview(db, attempt, result, plan):
    proposals = recommendations(db, attempt, result)
    tasks = []
    budget = None
    if plan:
        budget = db.get(PlanVersion, (plan.id, plan.revision)).minutes
        indexed = {item.finding_id: item for item in proposals}
        for task in db.scalars(select(Task).where(Task.plan_id == plan.id)):
            event = current_event(db, task)
            details = indexed[task.finding_id].model_dump()
            details.update(reason=task.reason, objective=task.objective, criteria=task.criteria, activity=event.activity)
            sessions = db.scalars(select(Practice).where(Practice.task_id == task.id,
                                                       Practice.user_id == attempt.user_id).order_by(Practice.exposed_at))
            tasks.append(TaskView(**details, id=task.id, status=event.status, minutes=event.minutes,
                                  practice=[exercise(db, session) for session in sessions]))
        tasks.sort(key=lambda t: list(indexed).index(t.finding_id))
    return Overview(attempt_id=attempt.id, result_version=result.version, goal=attempt.goal,
                    pilot=developer_pilot(db), rule=RULE, revision=plan.revision if plan else None,
                    budget=budget, coding_available=learning.coding_ready(db), recommendations=proposals, tasks=tasks)


@router.get("")
def read(principal: Current, db: DB, attempt_id: UUID | None = None) -> Overview:
    response = overview(db, *evidence(db, principal, attempt_id))
    db.commit()
    return response


@router.post("/{attempt_id}")
def accept(attempt_id: UUID, data: Accept, principal: Writer, db: DB) -> Overview:
    attempt, result, plan = evidence(db, principal, attempt_id)
    if plan or data.result_version != result.version:
        raise ApiError(409, "plan_conflict", "Refresh the current preparation plan.")
    selected = set(data.priorities)
    items = [r for r in recommendations(db, attempt, result) if r.finding_id in selected]
    if len(items) != len(data.priorities) or data.minutes < len(items) * 5:
        raise ApiError(422, "invalid_plan", "Choose current priorities and allow five minutes per task.")
    plan = Plan(attempt_id=attempt.id, result_version=result.version, rule=RULE)
    db.add(plan)
    db.flush()
    db.add(PlanVersion(plan_id=plan.id, revision=1, minutes=data.minutes))
    share, remainder = divmod(data.minutes, len(items))
    for index, item in enumerate(items):
        task = Task(plan_id=plan.id, finding_id=item.finding_id, reason=item.reason,
                    objective=item.objective, criteria=item.criteria)
        db.add(task)
        db.flush()
        db.add(TaskEvent(task_id=task.id, revision=1, status="accepted",
                         activity=item.activity, minutes=share + int(index < remainder)))
    db.flush()
    result_view = overview(db, attempt, result, plan)
    db.commit()
    return result_view


def owned_task(db, principal, attempt_id, task_id):
    attempt, result, plan = evidence(db, principal, attempt_id)
    task = db.get(Task, task_id)
    if not task or not plan or task.plan_id != plan.id:
        raise ApiError(404, "task_missing", "This task is unavailable for the current result.")
    return attempt, result, plan, task


@router.put("/{attempt_id}/tasks/{task_id}")
def edit(attempt_id: UUID, task_id: UUID, data: Change, principal: Writer, db: DB) -> Overview:
    attempt, result, plan, task = owned_task(db, principal, attempt_id, task_id)
    apply_change(db, plan, task, data)
    response = overview(db, attempt, result, plan)
    db.commit()
    return response


def apply_change(db: Session, plan: Plan, task: Task, data: Change):
    if data.revision != plan.revision:
        raise ApiError(409, "plan_conflict", "Refresh the current preparation plan.")
    budget = db.get(PlanVersion, (plan.id, plan.revision)).minutes
    total = budget - current_event(db, task).minutes + data.minutes
    if total > 600:
        raise ApiError(422, "invalid_plan", "Keep the plan within ten hours.")
    plan.revision += 1
    db.add(PlanVersion(plan_id=plan.id, revision=plan.revision, minutes=total))
    db.add(TaskEvent(task_id=task.id, revision=plan.revision, status=data.status,
                     minutes=data.minutes, activity=data.activity.strip()))
    db.flush()


@router.post("/{attempt_id}/tasks/{task_id}/practice")
def start(attempt_id: UUID, task_id: UUID, principal: Writer, db: DB) -> Exercise:
    attempt, _, _, task = owned_task(db, principal, attempt_id, task_id)
    if current_event(db, task).status != "accepted":
        raise ApiError(409, "task_inactive", "Resume the task to practise.")
    existing = db.scalar(select(Practice).where(Practice.task_id == task.id, Practice.user_id == attempt.user_id,
                                               Practice.state.in_(("open", "queued", "running"))))
    if not existing:
        finding = db.get(Finding, task.finding_id)
        candidates = [(q, f) for q, f in learning.pool(db, attempt.user_id)
                      if (f.section, f.skill) == (finding.section, finding.skill)]
        if not candidates or (finding.section == "A3g" and not learning.coding_ready(db)):
            raise ApiError(409, "learning_unavailable", "No eligible exercise is available for this skill.")
        question, family = candidates[0]
        existing = Practice(user_id=attempt.user_id, task_id=task.id, family_id=family.id, question_id=question.id)
        db.add(existing)
        db.flush()
    response = exercise(db, existing)
    db.commit()
    return response


@router.post("/{attempt_id}/tasks/{task_id}/practice/{session_id}")
def submit(attempt_id: UUID, task_id: UUID, session_id: UUID, data: Answer, principal: Writer, db: DB) -> Exercise:
    attempt, _, _, task = owned_task(db, principal, attempt_id, task_id)
    session = db.get(Practice, session_id, with_for_update=True)
    if not session or session.task_id != task.id or session.user_id != attempt.user_id:
        raise ApiError(404, "practice_missing", "This practice session is unavailable.")
    answer = learning.private_answer(db, session)
    saved = db.get(PracticeResponse, session.id)
    if saved:
        if (saved.choice, saved.code) != (data.choice, data.code):
            raise ApiError(409, "practice_closed", "This response is already submitted.")
    else:
        if current_event(db, task).status != "accepted" or session.state != "open":
            raise ApiError(409, "task_inactive", "Resume the task before submitting.")
        saved = PracticeResponse(session_id=session.id, choice=data.choice, code=data.code)
        if answer.correct_option is not None:
            if not data.choice or not db.get(Option, (session.question_id, data.choice)):
                raise ApiError(422, "invalid_answer", "Choose an available option.")
            saved.outcome = "correct" if data.choice == answer.correct_option else "incorrect"
            saved.graded_at = assessment.now(db)
            session.state = "graded"
        else:
            if not data.code or not learning.coding_ready(db):
                raise ApiError(409, "learning_unavailable", "Python practice needs a verified worker.")
            session.state = "queued"
            session.available_at = assessment.now(db)
        db.add(saved)
        db.flush()
    response = exercise(db, session)
    db.commit()
    return response
