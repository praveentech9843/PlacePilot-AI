from datetime import date, datetime
from uuid import UUID, uuid4

from sqlalchemy import (CheckConstraint, DateTime, ForeignKey, ForeignKeyConstraint, Index,
                        String, UniqueConstraint, func, text)
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint("email = lower(btrim(email))", name="ck_users_email_normalized"),
        CheckConstraint("length(btrim(full_name)) > 0", name="ck_users_name"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    full_name: Mapped[str] = mapped_column(String(120))
    email: Mapped[str] = mapped_column(String(254), unique=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class StudentProfile(Base):
    __tablename__ = "student_profiles"
    __table_args__ = (
        CheckConstraint("graduation_year BETWEEN 1900 AND 2100", name="ck_profile_year"),
        CheckConstraint("cardinality(technical_skills) <= 50", name="ck_profile_skills"),
        CheckConstraint(
            "length(btrim(college_name)) > 0 AND length(btrim(degree)) > 0 "
            "AND length(btrim(department)) > 0", name="ck_profile_text"
        ),
    )

    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    college_name: Mapped[str] = mapped_column(String(200))
    degree: Mapped[str] = mapped_column(String(100))
    department: Mapped[str] = mapped_column(String(120))
    graduation_year: Mapped[int]
    technical_skills: Mapped[list[str]] = mapped_column(ARRAY(String(64)))


class LoginSession(Base):
    __tablename__ = "sessions"
    __table_args__ = (
        CheckConstraint("expires_at > created_at", name="ck_session_expiry"),
    )

    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Company(Base):
    __tablename__ = "companies"
    code: Mapped[str] = mapped_column(String(32), primary_key=True)
    name: Mapped[str] = mapped_column(String(160), unique=True)


class Campaign(Base):
    __tablename__ = "campaigns"
    code: Mapped[str] = mapped_column(String(64), primary_key=True)
    company: Mapped[str] = mapped_column(ForeignKey("companies.code"))
    title: Mapped[str] = mapped_column(String(160))
    cohort: Mapped[str] = mapped_column(String(80))
    location: Mapped[str] = mapped_column(String(80))


class Source(Base):
    __tablename__ = "source_references"
    id: Mapped[int] = mapped_column(primary_key=True)
    publisher: Mapped[str] = mapped_column(String(160))
    url: Mapped[str]
    reviewed_on: Mapped[date]


class Drive(Base):
    __tablename__ = "drive_profiles"
    __table_args__ = (
        CheckConstraint("version > 0", name="ck_drive_version"),
        Index("uq_current_drive", "campaign", unique=True, postgresql_where=text("withdrawn_at IS NULL")),
    )
    campaign: Mapped[str] = mapped_column(ForeignKey("campaigns.code"), primary_key=True)
    version: Mapped[int] = mapped_column(primary_key=True)
    source_id: Mapped[int] = mapped_column(ForeignKey("source_references.id"), unique=True)
    published_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    withdrawn_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    withdrawal_reason: Mapped[str | None]


class Claim(Base):
    __tablename__ = "reviewed_claims"
    source_id: Mapped[int] = mapped_column(ForeignKey("source_references.id"), primary_key=True)
    code: Mapped[str] = mapped_column(String(16), primary_key=True)
    locator: Mapped[str]
    statement: Mapped[str]
    minutes: Mapped[int | None]
    __table_args__ = (CheckConstraint("minutes > 0", name="ck_claim_minutes"),)


class Target(Base):
    __tablename__ = "preparation_targets"
    __table_args__ = (ForeignKeyConstraint(["campaign", "version"],
                                           ["drive_profiles.campaign", "drive_profiles.version"]),)
    campaign: Mapped[str] = mapped_column(primary_key=True)
    version: Mapped[int] = mapped_column(primary_key=True)
    goal: Mapped[str] = mapped_column(String(40), primary_key=True)


class Selection(Base):
    __tablename__ = "student_selections"
    __table_args__ = (ForeignKeyConstraint(["campaign", "version", "goal"],
                                           ["preparation_targets.campaign", "preparation_targets.version",
                                            "preparation_targets.goal"]),)
    user_id: Mapped[UUID] = mapped_column(ForeignKey("student_profiles.user_id", ondelete="CASCADE"),
                                          primary_key=True)
    campaign: Mapped[str]
    version: Mapped[int]
    goal: Mapped[str]
    skill_focus: Mapped[str | None] = mapped_column(String(64))
    saved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class SourceIssue(Base):
    __tablename__ = "source_issues"
    __table_args__ = (
        ForeignKeyConstraint(["source_id", "claim"], ["reviewed_claims.source_id", "reviewed_claims.code"]),
        UniqueConstraint("user_id", "source_id", "claim"),
        CheckConstraint("status IN ('open', 'resolved')", name="ck_issue_status"),
    )
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    source_id: Mapped[int]
    claim: Mapped[str]
    description: Mapped[str] = mapped_column(String(1000))
    status: Mapped[str] = mapped_column(String(16), server_default="open")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
