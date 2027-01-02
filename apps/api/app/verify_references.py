"""Read-only operator check for the private drafts. Output contains aggregate status only."""
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.bank_models import PrivateAnswer, Question, QuestionSource
from app.coding import evaluate_cases
from app.database import database_engine
from app.publication import CAMPAIGN, VERSION
from app.runner import verified
from app.inventory import developer_pilot


def main():
    if not verified():
        raise SystemExit("Runner unavailable")
    with Session(database_engine()) as db:
        db.execute(text("SET TRANSACTION READ ONLY"))
        if developer_pilot(db) and db.scalar(text("SELECT current_database()")) != "placepilot_pilot":
            raise SystemExit("Unexpected pilot database")
        rows = db.execute(
            select(Question, PrivateAnswer).join(PrivateAnswer, PrivateAnswer.question_id == Question.id)
            .join(QuestionSource, QuestionSource.id == Question.source_id)
            .where(QuestionSource.campaign == CAMPAIGN, QuestionSource.drive_version == VERSION,
                   Question.format == "coding", QuestionSource.origin == "original_practice",
                   QuestionSource.scope == "assessment")
            .order_by(Question.locator)
        ).all()
        if len(rows) != 4:
            raise SystemExit("Unexpected reference inventory")
        for index, (question, answer) in enumerate(rows, 1):
            sample, expected = question.prompt.split("Sample input\n", 1)[1].split("\nSample output\n", 1)
            cases = [{"stdin": sample, "expected": expected}, *answer.cases]
            result = evaluate_cases(answer.reference_solution, cases)
            print("Reference", index, result.status, result.passed, "of", result.total, flush=True)
            if result.status != "accepted":
                raise SystemExit("Reference verification incomplete")


if __name__ == "__main__":
    main()
