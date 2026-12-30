"""Keep private self-reports separate from grading evidence."""
import sqlalchemy as sa
from alembic import op

revision = "0007_reflection"
down_revision = "0006_drive"


def upgrade():
    op.create_table(
        "interview_reflections",
        sa.Column("attempt_id", sa.Uuid(), sa.ForeignKey("assessment_attempts.id", ondelete="CASCADE"),
                  primary_key=True),
        sa.Column("skill", sa.String(64), nullable=False),
        sa.Column("notes", sa.String(3000), nullable=False),
    )


def downgrade():
    op.drop_table("interview_reflections")
