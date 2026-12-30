from datetime import datetime
from decimal import Decimal
from uuid import UUID, uuid4

from sqlalchemy import (CheckConstraint, DateTime, ForeignKey, ForeignKeyConstraint, Index, Integer,
                        Numeric, String, UniqueConstraint, text)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models import Base

UTC = DateTime(timezone=True)


class Attempt(Base):
    __tablename__ = "assessment_attempts"
    __table_args__ = (
        ForeignKeyConstraint(["campaign", "version", "goal"],
                             ["preparation_targets.campaign", "preparation_targets.version",
                              "preparation_targets.goal"]),
        Index("uq_active_student", "user_id", unique=True, postgresql_where=text("state = 'active'")),
        CheckConstraint("state IN ('active','submitted','evaluating','evaluated','abandoned','interrupted')",
                        name="ck_attempt_state"),
        CheckConstraint("current_section BETWEEN 1 AND 5 AND revision >= 0", name="ck_attempt_cursor"),
    )
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    campaign: Mapped[str]
    version: Mapped[int]
    goal: Mapped[str]
    skill_focus: Mapped[str | None]
    policy: Mapped[str]
    policy_digest: Mapped[str]
    session_hash: Mapped[str] = mapped_column(String(64))
    state: Mapped[str] = mapped_column(default="active")
    started_at: Mapped[datetime] = mapped_column(UTC)
    ended_at: Mapped[datetime | None] = mapped_column(UTC)
    current_section: Mapped[int] = mapped_column(default=1)
    revision: Mapped[int] = mapped_column(default=0)
    cursor: Mapped[int] = mapped_column(default=1)


class Reflection(Base):
    __tablename__ = "interview_reflections"
    attempt_id: Mapped[UUID] = mapped_column(ForeignKey("assessment_attempts.id", ondelete="CASCADE"),
                                            primary_key=True)
    skill: Mapped[str] = mapped_column(String(64))
    notes: Mapped[str] = mapped_column(String(3000))


class Section(Base):
    __tablename__ = "attempt_sections"
    __table_args__ = (
        UniqueConstraint("attempt_id", "code"),
        CheckConstraint("ordinal BETWEEN 1 AND 5 AND minutes > 0", name="ck_section_duration"),
        CheckConstraint("deadline > opened_at AND (closed_at IS NULL OR closed_at <= deadline)",
                        name="ck_section_window"),
    )
    attempt_id: Mapped[UUID] = mapped_column(ForeignKey("assessment_attempts.id", ondelete="CASCADE"),
                                            primary_key=True)
    ordinal: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str]
    minutes: Mapped[int]
    opened_at: Mapped[datetime | None] = mapped_column(UTC)
    deadline: Mapped[datetime | None] = mapped_column(UTC, index=True)
    closed_at: Mapped[datetime | None] = mapped_column(UTC)


class Allocation(Base):
    __tablename__ = "attempt_questions"
    __table_args__ = (
        ForeignKeyConstraint(["attempt_id", "ordinal"], ["attempt_sections.attempt_id", "attempt_sections.ordinal"],
                             ondelete="CASCADE"),
        UniqueConstraint("attempt_id", "ordinal", "position"),
        UniqueConstraint("attempt_id", "question_id"),
    )
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    attempt_id: Mapped[UUID]
    ordinal: Mapped[int]
    position: Mapped[int]
    question_id: Mapped[UUID] = mapped_column(ForeignKey("question_versions.id"))
    option_order: Mapped[list[int]] = mapped_column(ARRAY(Integer))


class Exposure(Base):
    __tablename__ = "family_exposures"
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    family_id: Mapped[UUID] = mapped_column(ForeignKey("question_families.id"), primary_key=True)
    allocation_id: Mapped[UUID] = mapped_column(ForeignKey("attempt_questions.id", ondelete="CASCADE"), unique=True)
    reserved_at: Mapped[datetime] = mapped_column(UTC)
    exposed_at: Mapped[datetime | None] = mapped_column(UTC)


class Response(Base):
    __tablename__ = "attempt_responses"
    __table_args__ = (
        CheckConstraint("option_position IS NULL OR code IS NULL", name="ck_response_type"),
    )
    allocation_id: Mapped[UUID] = mapped_column(ForeignKey("attempt_questions.id", ondelete="CASCADE"),
                                               primary_key=True)
    revision: Mapped[int] = mapped_column(primary_key=True)
    saved_at: Mapped[datetime] = mapped_column(UTC)
    option_position: Mapped[int | None]
    code: Mapped[str | None]
    flagged: Mapped[bool]


class IntegrityEvent(Base):
    __tablename__ = "integrity_events"
    __table_args__ = (
        UniqueConstraint("attempt_id", "event_id"),
        CheckConstraint("kind IN ('fullscreen_exit','visibility_change','session_conflict','connection_interruption')",
                        name="ck_integrity_kind"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    attempt_id: Mapped[UUID] = mapped_column(ForeignKey("assessment_attempts.id", ondelete="CASCADE"))
    event_id: Mapped[UUID] = mapped_column(default=uuid4)
    kind: Mapped[str]
    visibility: Mapped[str | None]
    recorded_at: Mapped[datetime] = mapped_column(UTC)


class Receipt(Base):
    __tablename__ = "submission_receipts"
    attempt_id: Mapped[UUID] = mapped_column(ForeignKey("assessment_attempts.id", ondelete="CASCADE"),
                                            primary_key=True)
    id: Mapped[UUID] = mapped_column(default=uuid4, unique=True)
    revision: Mapped[int]
    submitted_at: Mapped[datetime] = mapped_column(UTC)
    reason: Mapped[str]


class WorkerStatus(Base):
    __tablename__ = "grading_readiness"
    policy_digest: Mapped[str] = mapped_column(primary_key=True)
    verified_until: Mapped[datetime] = mapped_column(UTC)


class Job(Base):
    __tablename__ = "grading_jobs"
    __table_args__ = (
        CheckConstraint("state IN ('queued','running','done','blocked')", name="ck_grading_state"),
    )
    attempt_id: Mapped[UUID] = mapped_column(ForeignKey("submission_receipts.attempt_id", ondelete="CASCADE"),
                                            primary_key=True)
    state: Mapped[str] = mapped_column(default="queued")
    runs: Mapped[int] = mapped_column(default=0)
    available_at: Mapped[datetime] = mapped_column(UTC, index=True)
    lease_until: Mapped[datetime | None] = mapped_column(UTC)
    lease_id: Mapped[UUID | None]


class Result(Base):
    __tablename__ = "evaluation_results"
    __table_args__ = (
        CheckConstraint("marks BETWEEN 0 AND 100 AND percentage BETWEEN 0 AND 100", name="ck_result_range"),
    )
    attempt_id: Mapped[UUID] = mapped_column(ForeignKey("submission_receipts.attempt_id", ondelete="CASCADE"),
                                            primary_key=True)
    version: Mapped[int] = mapped_column(primary_key=True)
    policy: Mapped[str]
    input_revision: Mapped[int]
    evaluated_at: Mapped[datetime] = mapped_column(UTC)
    marks: Mapped[Decimal] = mapped_column(Numeric(5, 2))
    percentage: Mapped[Decimal] = mapped_column(Numeric(5, 2))
    evidence: Mapped[dict] = mapped_column(JSONB)
