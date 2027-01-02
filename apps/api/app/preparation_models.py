"""Preparation owns its activity history. Assessment records are read-only inputs."""
from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, ForeignKeyConstraint, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.models import Base

UTC = DateTime(timezone=True)


class Plan(Base):
    __tablename__ = "preparation_plans"
    __table_args__ = (
        ForeignKeyConstraint(["attempt_id", "result_version"],
                             ["evaluation_results.attempt_id", "evaluation_results.version"], ondelete="CASCADE"),
        UniqueConstraint("attempt_id", "result_version"),
    )
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    attempt_id: Mapped[UUID]
    result_version: Mapped[int]
    revision: Mapped[int] = mapped_column(default=1)
    rule: Mapped[str]


class PlanVersion(Base):
    __tablename__ = "preparation_versions"
    __table_args__ = (CheckConstraint("minutes BETWEEN 5 AND 600", name="ck_plan_minutes"),)
    plan_id: Mapped[UUID] = mapped_column(ForeignKey("preparation_plans.id", ondelete="CASCADE"), primary_key=True)
    revision: Mapped[int] = mapped_column(primary_key=True)
    minutes: Mapped[int]
    created_at: Mapped[datetime] = mapped_column(UTC, server_default=func.now())


class Task(Base):
    __tablename__ = "preparation_tasks"
    __table_args__ = (UniqueConstraint("plan_id", "finding_id"),)
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    plan_id: Mapped[UUID] = mapped_column(ForeignKey("preparation_plans.id", ondelete="CASCADE"))
    finding_id: Mapped[UUID] = mapped_column(ForeignKey("diagnosis_findings.id", ondelete="CASCADE"))
    reason: Mapped[str]
    objective: Mapped[str]
    criteria: Mapped[str]


class TaskEvent(Base):
    __tablename__ = "preparation_task_events"
    __table_args__ = (
        CheckConstraint("status IN ('accepted','postponed','completed','dismissed')", name="ck_task_status"),
        CheckConstraint("minutes BETWEEN 5 AND 600", name="ck_task_minutes"),
    )
    task_id: Mapped[UUID] = mapped_column(ForeignKey("preparation_tasks.id", ondelete="CASCADE"), primary_key=True)
    revision: Mapped[int] = mapped_column(primary_key=True)
    status: Mapped[str]
    activity: Mapped[str] = mapped_column(String(600))
    minutes: Mapped[int]
    created_at: Mapped[datetime] = mapped_column(UTC, server_default=func.now())


class Practice(Base):
    __tablename__ = "practice_sessions"
    __table_args__ = (
        UniqueConstraint("user_id", "family_id"),
        CheckConstraint("state IN ('open','queued','running','graded','unavailable')", name="ck_practice_state"),
    )
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    task_id: Mapped[UUID] = mapped_column(ForeignKey("preparation_tasks.id", ondelete="CASCADE"), index=True)
    family_id: Mapped[UUID] = mapped_column(ForeignKey("question_families.id"))
    question_id: Mapped[UUID] = mapped_column(ForeignKey("question_versions.id"))
    exposed_at: Mapped[datetime] = mapped_column(UTC, server_default=func.now())
    state: Mapped[str] = mapped_column(default="open")
    runs: Mapped[int] = mapped_column(default=0)
    lease_id: Mapped[UUID | None]
    available_at: Mapped[datetime | None] = mapped_column(UTC)


class PracticeResponse(Base):
    __tablename__ = "practice_responses"
    __table_args__ = (
        CheckConstraint("(choice IS NULL) <> (code IS NULL)", name="ck_practice_response"),
        CheckConstraint("choice > 0", name="ck_practice_choice"),
    )
    session_id: Mapped[UUID] = mapped_column(ForeignKey("practice_sessions.id", ondelete="CASCADE"), primary_key=True)
    choice: Mapped[int | None]
    code: Mapped[str | None]
    submitted_at: Mapped[datetime] = mapped_column(UTC, server_default=func.now())
    outcome: Mapped[str | None]
    graded_at: Mapped[datetime | None] = mapped_column(UTC)
