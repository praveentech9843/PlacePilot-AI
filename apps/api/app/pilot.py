"""Local operator entry point for the isolated developer pilot."""
import argparse
import os
import time
from collections import Counter
from pathlib import Path
from secrets import token_hex

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app import assessment_worker, runner, verify_references
from app.bank_models import Family, Option, PrivateAnswer, Question, QuestionSource, Review
from app.blueprint import PER_FORM
from app.database import PILOT_DIR, Settings, database_engine
from app.inventory import developer_pilot, summary
from app.models import Drive, Target
from app.publication import CAMPAIGN, GOALS, VERSION, publish
from app.question_bank import Submission, ingest


def initialize():
    PILOT_DIR.mkdir(parents=True, exist_ok=True)
    path = PILOT_DIR / "db.env"
    if not path.exists():
        with path.open("x", encoding="ascii") as output:
            output.write("PLACEPILOT_PILOT_PASSWORD=" + token_hex(32) + "\n")


def drafts(path: Path):
    items = {}
    for file in sorted(path.glob("*.jsonl")):
        for line in file.read_text(encoding="utf8").splitlines():
            item = Submission.model_validate_json(line)
            if (item.locator in items or item.source.origin != "original_practice"
                    or item.source.scope != "assessment" or item.revision_of or item.form not in ("A", "B")):
                raise ValueError("Expected distinct, original assessment drafts")
            items[item.locator] = item
    for form in ("A", "B"):
        counts = Counter((i.section, i.difficulty, i.skill) for i in items.values() if i.form == form)
        if counts != PER_FORM:
            raise ValueError("Incomplete pilot blueprint")
    if len({item.concept for item in items.values()}) != len(items):
        raise ValueError("Repeated family")
    return items


def check_import(db: Session, items, scope="assessment"):
    rows = db.execute(select(Question, Family, QuestionSource, PrivateAnswer, Review)
                      .join(Family, Question.family_id == Family.id)
                      .join(QuestionSource, Question.source_id == QuestionSource.id)
                      .join(PrivateAnswer, PrivateAnswer.question_id == Question.id)
                      .join(Review, Review.question_id == Question.id)
                      .where(QuestionSource.scope == scope)).all()
    if len(rows) != len(items) or {q.locator for q, *_ in rows} != items.keys():
        raise ValueError("Pilot inventory differs from the private drafts")
    for question, family, source, answer, review in rows:
        item = items[question.locator]
        values = item.model_dump()
        if review.status != "submitted" or question.revision != 1:
            raise ValueError("Expected submitted drafts only")
        for row, keys in ((question, ("form", "prompt")), (family, ("skill", "section", "topic", "concept", "difficulty")),
                          (answer, ("explanation", "correct_option", "reference_solution"))):
            if any(getattr(row, key) != values[key] for key in keys):
                raise ValueError("Pilot draft mismatch")
        if any(getattr(source, key) != value for key, value in values["source"].items()):
            raise ValueError("Pilot provenance mismatch")
        options = db.scalars(select(Option.body).where(Option.question_id == question.id)
                             .order_by(Option.position)).all()
        if options != item.options or (answer.cases or []) != values["cases"]:
            raise ValueError("Pilot answer mismatch")
    status = summary(db, CAMPAIGN, VERSION)
    count = status.assessment_families if scope == "assessment" else status.learning_families
    if status.pair_shortage or count != len(items):
        raise ValueError("Pilot inventory unavailable")
    if set(db.scalars(select(Target.goal).where(Target.campaign == CAMPAIGN, Target.version == VERSION))) != set(GOALS):
        raise ValueError("Pilot target mismatch")


def load_inventory():
    items = drafts(PILOT_DIR.parent / "4a")
    with Session(database_engine()) as db, db.begin():
        if not developer_pilot(db):
            raise RuntimeError("Expected pilot engine")
        db.execute(text("SELECT pg_advisory_xact_lock(55436)"))
        if not db.get(Drive, (CAMPAIGN, VERSION)):
            publish(db)
            db.flush()
        if not db.scalar(select(Question.id).join(QuestionSource, Question.source_id == QuestionSource.id)
                         .where(QuestionSource.scope == "assessment").limit(1)):
            for item in items.values():
                ingest(db, item, "developer-pilot-import")
            db.flush()
        check_import(db, items)
    print("Validated", len(items), "submitted pilot drafts across two forms.")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["init", "import", "learning", "verify", "references", "api", "worker", "status"])
    parser.add_argument("--wait", action="store_true", help="Wait for the initial worker heartbeat")
    args = parser.parse_args()
    action = args.action
    if os.environ.get("PLACEPILOT_PILOT") != "1" or not Settings().pilot:
        raise SystemExit("Explicit developer pilot configuration required")
    if action == "init":
        initialize()
    elif action == "import":
        load_inventory()
    elif action == "learning":
        from app.learning import load_learning
        load_learning()
    elif action == "verify":
        runner.verify()
    elif action == "references":
        verify_references.main()
    elif action == "api":
        import uvicorn
        uvicorn.run("app.main:app", host="127.0.0.1", port=8010, proxy_headers=False, access_log=False)
    elif action == "worker":
        assessment_worker.run_worker()
    else:
        engine = database_engine()
        deadline = time.monotonic() + (90 if args.wait else 0)
        while True:
            with Session(engine) as db:
                state = summary(db, CAMPAIGN, VERSION)
            if state.worker_available or time.monotonic() >= deadline:
                break
            time.sleep(1)
        print(state.model_dump_json())
        if not state.assessment_enabled or not runner.verified():
            raise SystemExit("Pilot readiness incomplete")


if __name__ == "__main__":
    main()
