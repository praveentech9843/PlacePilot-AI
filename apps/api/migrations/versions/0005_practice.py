"""Original practice provenance, form assignment and human authorization."""
import sqlalchemy as sa
from alembic import op

revision = "0005_practice"
down_revision = "0004_bank"
branch_labels = None
depends_on = None


def upgrade():
    for key in ("url", "verified_on"):
        op.alter_column("question_sources", key, nullable=True)
    for key in ("author", "ai_assistance"):
        op.add_column("question_sources", sa.Column(key, sa.String()))
    op.add_column("question_reviews", sa.Column("rights_reference", sa.String()))
    op.add_column("question_versions", sa.Column("form", sa.String(1)))
    op.create_check_constraint("ck_question_form", "question_versions", "form IN ('A','B')")
    op.drop_constraint("ck_origin", "question_sources", type_="check")
    op.create_check_constraint("ck_origin", "question_sources",
        "origin IN ('official_sample','verified_previous_year','candidate_reported','original_practice')")
    op.create_check_constraint("ck_source_provenance", "question_sources",
        "(origin = 'original_practice' AND url IS NULL AND author IS NOT NULL AND ai_assistance IS NOT NULL "
        "AND verified_on IS NULL AND published_on IS NULL) OR "
        "(origin <> 'original_practice' AND url IS NOT NULL AND verified_on IS NOT NULL "
        "AND author IS NULL AND ai_assistance IS NULL)")
    op.execute("""
        CREATE FUNCTION enforce_original_review() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            IF NEW.status IN ('approved','published') AND EXISTS (
                SELECT 1 FROM question_versions q JOIN question_sources s ON q.source_id = s.id
                WHERE q.id = NEW.question_id AND s.origin = 'original_practice'
            ) THEN
                IF NEW.status = 'approved' AND (NULLIF(btrim(NEW.rights_reference), '') IS NULL OR
                    NOT EXISTS (SELECT 1 FROM question_reviews r WHERE r.question_id = NEW.question_id
                        AND r.status = 'submitted' AND lower(btrim(r.operator)) <> lower(btrim(NEW.operator)))
                ) THEN RAISE EXCEPTION 'Independent review and rights required'; END IF;
                IF NEW.status = 'published' AND NOT EXISTS (
                    SELECT 1 FROM question_reviews r WHERE r.question_id = NEW.question_id
                    AND r.status = 'approved' AND NULLIF(btrim(r.rights_reference), '') IS NOT NULL
                ) THEN RAISE EXCEPTION 'Approval required'; END IF;
            END IF;
            RETURN NEW;
        END $$;
    """)
    op.execute("""
        CREATE TRIGGER original_review BEFORE INSERT ON question_reviews
        FOR EACH ROW EXECUTE FUNCTION enforce_original_review()
    """)


def downgrade():
    op.execute("DROP TRIGGER original_review ON question_reviews")
    op.execute("DROP FUNCTION enforce_original_review()")
    op.drop_constraint("ck_source_provenance", "question_sources", type_="check")
    op.drop_constraint("ck_origin", "question_sources", type_="check")
    op.create_check_constraint("ck_origin", "question_sources",
        "origin IN ('official_sample','verified_previous_year','candidate_reported')")
    for key in ("url", "verified_on"):
        op.alter_column("question_sources", key, nullable=False)
    for key in ("author", "ai_assistance"):
        op.drop_column("question_sources", key)
    op.drop_column("question_reviews", "rights_reference")
    op.drop_constraint("ck_question_form", "question_versions", type_="check")
    op.drop_column("question_versions", "form")
