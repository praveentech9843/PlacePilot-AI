"""Private, versioned coaching records. A turn records an attempted call, even on failure."""
from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, ForeignKeyConstraint, String, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models import Base

UTC = DateTime(timezone=True)


class Consent(Base):
    __tablename__ = "mentor_consents"
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    revision: Mapped[int] = mapped_column(primary_key=True)
    granted: Mapped[bool]
    notice: Mapped[str]
    model: Mapped[str]
    recorded_at: Mapped[datetime] = mapped_column(UTC, server_default=func.now())


class Conversation(Base):
    __tablename__ = "mentor_conversations"
    __table_args__ = (
        ForeignKeyConstraint(["attempt_id", "result_version"],
                             ["evaluation_results.attempt_id", "evaluation_results.version"], ondelete="CASCADE"),
        UniqueConstraint("attempt_id", "result_version"),
    )
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    attempt_id: Mapped[UUID]
    result_version: Mapped[int]
    revision: Mapped[int] = mapped_column(default=0)


class Turn(Base):
    __tablename__ = "mentor_turns"
    __table_args__ = (
        ForeignKeyConstraint(["user_id", "consent_revision"], ["mentor_consents.user_id", "mentor_consents.revision"],
                             ondelete="CASCADE"),
        CheckConstraint("state IN ('pending','failed','complete')", name="ck_mentor_turn_state"),
    )
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(index=True)
    consent_revision: Mapped[int]
    conversation_id: Mapped[UUID] = mapped_column(ForeignKey("mentor_conversations.id", ondelete="CASCADE"))
    state: Mapped[str] = mapped_column(default="pending")
    started_at: Mapped[datetime] = mapped_column(UTC, server_default=func.clock_timestamp())


class Message(Base):
    __tablename__ = "mentor_messages"
    conversation_id: Mapped[UUID] = mapped_column(ForeignKey("mentor_conversations.id", ondelete="CASCADE"),
                                                   primary_key=True)
    revision: Mapped[int] = mapped_column(primary_key=True)
    turn_id: Mapped[UUID] = mapped_column(ForeignKey("mentor_turns.id", ondelete="CASCADE"), unique=True)
    question: Mapped[str] = mapped_column(String(480))
    focus: Mapped[dict] = mapped_column(JSONB)
    response: Mapped[dict] = mapped_column(JSONB)
    evidence: Mapped[list] = mapped_column(JSONB)
    rule: Mapped[str]
    created_at: Mapped[datetime] = mapped_column(UTC, server_default=func.now())


class Suggestion(Base):
    __tablename__ = "mentor_suggestions"
    __table_args__ = (
        ForeignKeyConstraint(["conversation_id", "message_revision"],
                             ["mentor_messages.conversation_id", "mentor_messages.revision"], ondelete="CASCADE"),
        CheckConstraint("status IN ('pending','accepted','dismissed')", name="ck_mentor_suggestion_status"),
        CheckConstraint("minutes BETWEEN 5 AND 600", name="ck_mentor_suggestion_time"),
    )
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    conversation_id: Mapped[UUID]
    message_revision: Mapped[int]
    task_id: Mapped[UUID] = mapped_column(ForeignKey("preparation_tasks.id", ondelete="CASCADE"))
    plan_revision: Mapped[int]
    minutes: Mapped[int]
    activity: Mapped[str] = mapped_column(String(600))
    status: Mapped[str] = mapped_column(default="pending")
    decided_at: Mapped[datetime | None] = mapped_column(UTC)
