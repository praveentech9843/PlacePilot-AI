from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, ForeignKeyConstraint, String, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models import Base


class Finding(Base):
    __tablename__ = "diagnosis_findings"
    __table_args__ = (
        ForeignKeyConstraint(["attempt_id", "result_version"],
                             ["evaluation_results.attempt_id", "evaluation_results.version"], ondelete="CASCADE"),
        UniqueConstraint("attempt_id", "result_version", "rule", "kind", "scope"),
        CheckConstraint("evidence_count > 0", name="ck_diagnosis_evidence"),
    )
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    attempt_id: Mapped[UUID]
    result_version: Mapped[int]
    rule: Mapped[str]
    kind: Mapped[str]
    scope: Mapped[str]
    section: Mapped[str]
    skill: Mapped[str | None]
    evidence_count: Mapped[int]
    observations: Mapped[dict] = mapped_column(JSONB)
    interpretation: Mapped[str]
    uncertainty: Mapped[str]
    priority: Mapped[str]


class Feedback(Base):
    __tablename__ = "diagnosis_feedback"
    __table_args__ = (
        CheckConstraint("kind IN ('context','dispute')", name="ck_diagnosis_feedback"),
        UniqueConstraint("finding_id", "kind", "body"),
    )
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    finding_id: Mapped[UUID] = mapped_column(ForeignKey("diagnosis_findings.id", ondelete="CASCADE"))
    kind: Mapped[str]
    body: Mapped[str] = mapped_column(String(1000))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
