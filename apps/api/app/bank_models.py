"""Private, versioned content. Only aggregated inventory reaches the catalogue."""
from datetime import date, datetime
from uuid import UUID, uuid4

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, ForeignKeyConstraint, String, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models import Base


class QuestionSource(Base):
    __tablename__ = "question_sources"
    __table_args__ = (
        ForeignKeyConstraint(["campaign", "drive_version"], ["drive_profiles.campaign", "drive_profiles.version"]),
        CheckConstraint("origin IN ('official_sample','verified_previous_year','candidate_reported','original_practice')", name="ck_origin"),
        CheckConstraint(
            "(origin = 'original_practice' AND url IS NULL AND author IS NOT NULL AND ai_assistance IS NOT NULL "
            "AND verified_on IS NULL AND published_on IS NULL) OR "
            "(origin <> 'original_practice' AND url IS NOT NULL AND verified_on IS NOT NULL "
            "AND author IS NULL AND ai_assistance IS NULL)", name="ck_source_provenance"),
        CheckConstraint("scope IN ('assessment','learning')", name="ck_rights_scope"),
        CheckConstraint("expires_on IS NULL OR expires_on >= verified_on", name="ck_rights_expiry"),
    )
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    campaign: Mapped[str]
    drive_version: Mapped[int]
    origin: Mapped[str]
    url: Mapped[str | None]
    author: Mapped[str | None]
    ai_assistance: Mapped[str | None]
    publisher: Mapped[str]
    published_on: Mapped[date | None]
    year: Mapped[int]
    evidence: Mapped[str]
    verified_on: Mapped[date | None]
    authorization: Mapped[str]
    scope: Mapped[str]
    expires_on: Mapped[date | None]


class Family(Base):
    __tablename__ = "question_families"
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    fingerprint: Mapped[str] = mapped_column(String(64), unique=True)
    concept: Mapped[str]
    section: Mapped[str]
    skill: Mapped[str]
    topic: Mapped[str]
    difficulty: Mapped[str]
    __table_args__ = (
        CheckConstraint("section IN ('A3b','A3c','A3d','A3f','A3g')", name="ck_family_section"),
        CheckConstraint("difficulty IN ('easy','medium','hard')", name="ck_family_difficulty"),
    )


class Question(Base):
    __tablename__ = "question_versions"
    __table_args__ = (
        UniqueConstraint("family_id", "revision"),
        CheckConstraint("revision > 0", name="ck_question_revision"),
        CheckConstraint("form IN ('A','B')", name="ck_question_form"),
        CheckConstraint("format IN ('mcq','coding')", name="ck_question_format"),
    )
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    family_id: Mapped[UUID] = mapped_column(ForeignKey("question_families.id"))
    source_id: Mapped[UUID] = mapped_column(ForeignKey("question_sources.id"))
    revision: Mapped[int]
    form: Mapped[str | None] = mapped_column(String(1))
    locator: Mapped[str]
    fingerprint: Mapped[str] = mapped_column(String(64), unique=True)
    format: Mapped[str]
    prompt: Mapped[str]


class Option(Base):
    __tablename__ = "question_options"
    question_id: Mapped[UUID] = mapped_column(ForeignKey("question_versions.id"), primary_key=True)
    position: Mapped[int] = mapped_column(primary_key=True)
    body: Mapped[str]


class PrivateAnswer(Base):
    __tablename__ = "question_answers"
    question_id: Mapped[UUID] = mapped_column(ForeignKey("question_versions.id"), primary_key=True)
    correct_option: Mapped[int | None]
    reference_solution: Mapped[str | None]
    cases: Mapped[list | None] = mapped_column(JSONB(none_as_null=True))
    explanation: Mapped[str]
    __table_args__ = (
        ForeignKeyConstraint(["question_id", "correct_option"], ["question_options.question_id", "question_options.position"]),
        CheckConstraint(
            "(correct_option IS NOT NULL AND reference_solution IS NULL AND cases IS NULL) OR "
            "(correct_option IS NULL AND reference_solution IS NOT NULL AND cases IS NOT NULL)",
            name="ck_answer_type",
        ),
    )


class Review(Base):
    __tablename__ = "question_reviews"
    __table_args__ = (
        UniqueConstraint("question_id", "status"),
        CheckConstraint("status IN ('submitted','approved','rejected','published','withdrawn')", name="ck_review_status"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    question_id: Mapped[UUID] = mapped_column(ForeignKey("question_versions.id"))
    status: Mapped[str]
    operator: Mapped[str]
    note: Mapped[str]
    rights_reference: Mapped[str | None]
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
