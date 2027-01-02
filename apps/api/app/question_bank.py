"""Operator-only ingestion and review. This module never serves question content."""
import argparse
import json
import unicodedata
from datetime import date
from hashlib import sha256
from pathlib import Path
from typing import Annotated, Literal
from uuid import UUID

from pydantic import Field, HttpUrl, StringConstraints, ValidationError, model_validator
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.bank_models import Family, Option, PrivateAnswer, Question, QuestionSource, Review
from app.blueprint import PER_FORM
from app.database import database_engine
from app.models import Drive
from app.publication import CAMPAIGN, VERSION
from app.schemas import Input

Label = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=160)]
Content = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=30000)]
Section = Literal["A3b", "A3c", "A3d", "A3f", "A3g"]


class Provenance(Input):
    origin: Literal["official_sample", "verified_previous_year", "candidate_reported"]
    url: HttpUrl
    publisher: Label
    published_on: date | None
    year: int = Field(strict=True, ge=2000)
    evidence: Content
    verified_on: date
    authorization: Content
    rights_verified: Literal[True]
    scope: Literal["assessment", "learning"]
    expires_on: date | None = None

    @model_validator(mode="after")
    def check_evidence(self):
        today = date.today()
        if self.url.scheme != "https" or self.url.username or self.url.password or self.url.query:
            raise ValueError("Expected an HTTPS source without credentials")
        if self.verified_on > today or self.year > self.verified_on.year:
            raise ValueError("Invalid review date or year")
        if self.published_on and self.published_on > self.verified_on:
            raise ValueError("Publication must precede verification")
        if self.expires_on and self.expires_on < today:
            raise ValueError("Rights expired")
        if self.origin != "candidate_reported" and self.url.host not in {
            "www.tcs.com", "tcs.com", "www.tcsion.com", "tcsion.com"
        }:
            raise ValueError("Official material needs a verified publisher domain")
        return self


class OriginalPractice(Input):
    origin: Literal["original_practice"]
    publisher: Literal["PlacePilot AI"]
    author: Label
    ai_assistance: Label
    year: int = Field(strict=True, ge=2026)
    evidence: Content
    authorization: Content
    scope: Literal["assessment", "learning"]

    @model_validator(mode="after")
    def check_date(self):
        if self.year > date.today().year:
            raise ValueError("Future authorship year")
        return self


class Case(Input):
    stdin: str
    expected: Content


class Submission(Input):
    campaign: Literal["tcs-india-nqt-2026"]
    drive_version: Literal[1]
    source: Provenance | OriginalPractice = Field(discriminator="origin")
    form: Literal["A", "B"] | None = None
    locator: Label
    concept: Label
    section: Section
    skill: Label
    topic: Label
    difficulty: Literal["easy", "medium", "hard"]
    prompt: Content
    explanation: Content
    options: list[Content] = Field(default_factory=list, max_length=30)
    correct_option: int | None = Field(default=None, strict=True)
    reference_solution: Content | None = None
    cases: list[Case] = Field(default_factory=list, max_length=100)
    revision_of: UUID | None = None

    @model_validator(mode="after")
    def validate_format(self):
        if self.form and (self.source.scope != "assessment" or
                          (self.section, self.difficulty, self.skill) not in PER_FORM):
            raise ValueError("Invalid form classification")
        if isinstance(self.source, OriginalPractice) and self.source.scope == "assessment" and not self.form:
            raise ValueError("Original assessment material requires a form")
        if self.section == "A3g":
            if self.options or self.correct_option is not None or not self.reference_solution or not self.cases:
                raise ValueError("Coding requires a solution and private cases")
        elif (len(self.options) < 2 or len({normalize(s) for s in self.options}) != len(self.options)
              or self.correct_option not in range(1, len(self.options) + 1)
              or self.cases or self.reference_solution):
            raise ValueError("MCQ requires distinct options and a valid 1-based key")
        return self


def normalize(value: str) -> str:
    return " ".join(unicodedata.normalize("NFKC", value).casefold().split())


def fingerprint(value: str) -> str:
    return sha256(normalize(value).encode()).hexdigest()


def check_drive(db: Session, campaign: str, version: int):
    drive = db.get(Drive, (campaign, version), with_for_update=True)
    if not drive or drive.withdrawn_at:
        raise ValueError("Drive unavailable")


def latest(db: Session, question_id: UUID) -> Review:
    return db.scalar(select(Review).where(Review.question_id == question_id).order_by(Review.id.desc()).limit(1))


def ingest(db: Session, item: Submission, operator: str) -> UUID:
    if not operator.strip():
        raise ValueError("Operator required")
    check_drive(db, item.campaign, item.drive_version)
    digest = fingerprint(item.prompt)
    if db.scalar(select(Question.id).where(Question.fingerprint == digest)):
        raise ValueError("Duplicate prompt")
    family_key = fingerprint(item.concept)
    family = db.scalar(select(Family).where(Family.fingerprint == family_key))
    fields = ("section", "skill", "topic", "difficulty")
    if family:
        previous = db.get(Question, item.revision_of) if item.revision_of else None
        if not previous or previous.family_id != family.id:
            raise ValueError("Duplicate family. Explicitly identify the previous version.")
        if db.get(QuestionSource, previous.source_id).scope != item.source.scope:
            raise ValueError("A family cannot change its usage scope")
        if any(getattr(item, key) != getattr(family, key) for key in fields):
            raise ValueError("Family classification must remain stable")
        revision = db.scalar(select(func.max(Question.revision)).where(Question.family_id == family.id)) + 1
        if previous.revision != revision - 1:
            raise ValueError("Use the latest version")
    else:
        if item.revision_of:
            raise ValueError("Unknown family")
        family = Family(fingerprint=family_key, concept=item.concept, **{k: getattr(item, k) for k in fields})
        db.add(family)
        revision = 1
    source = QuestionSource(campaign=item.campaign, drive_version=item.drive_version,
                            **item.source.model_dump(exclude={"rights_verified"}))
    if isinstance(item.source, Provenance):
        source.url = str(item.source.url)
    db.add(source)
    db.flush()
    question = Question(family_id=family.id, source_id=source.id, revision=revision, form=item.form,
                        locator=item.locator, fingerprint=digest, prompt=item.prompt,
                        format="coding" if item.section == "A3g" else "mcq")
    db.add(question)
    db.flush()
    db.add_all(Option(question_id=question.id, position=i, body=body) for i, body in enumerate(item.options, 1))
    db.flush()
    db.add(PrivateAnswer(question_id=question.id, correct_option=item.correct_option,
                         reference_solution=item.reference_solution, explanation=item.explanation,
                         cases=[case.model_dump() for case in item.cases] or None))
    db.flush()
    db.add(Review(question_id=question.id, operator=operator, status="submitted", note="Ingested"))
    return question.id


def transition(db: Session, question_id: UUID, status: str, operator: str, note: str,
               rights_reference: str | None = None):
    question = db.get(Question, question_id)
    if not question or not operator.strip() or not note.strip():
        raise ValueError("Question, operator and review note required")
    db.get(Family, question.family_id, with_for_update=True)
    previous = latest(db, question_id)
    allowed = {"approved": "submitted", "rejected": "submitted", "published": "approved", "withdrawn": "published"}
    if previous.status != allowed.get(status):
        raise ValueError("Invalid review transition")
    if status in {"approved", "published"}:
        source = db.get(QuestionSource, question.source_id)
        check_drive(db, source.campaign, source.drive_version)
        if source.expires_on and source.expires_on < date.today():
            raise ValueError("Rights expired")
        if not db.get(PrivateAnswer, question_id):
            raise ValueError("Missing private answer")
        if status == "approved" and previous.operator.strip().casefold() == operator.strip().casefold():
            raise ValueError("A separate reviewer must approve")
        if source.origin == "original_practice":
            if status == "approved" and (not rights_reference or not rights_reference.strip()):
                raise ValueError("Human review and usage authorization reference required")
            if status == "published" and not previous.rights_reference:
                raise ValueError("Missing authorization record")
        if status == "published":
            siblings = db.scalars(select(Question.id).where(Question.family_id == question.family_id))
            if any(latest(db, sibling).status == "published" for sibling in siblings):
                raise ValueError("Withdraw the previously published version first")
    db.add(Review(question_id=question_id, status=status, operator=operator, note=note,
                  rights_reference=rights_reference))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["ingest", "inspect", "approved", "rejected", "published", "withdrawn", "inventory"])
    parser.add_argument("--rights-reference")
    parser.add_argument("--operator", required=True)
    parser.add_argument("--file", type=Path)
    parser.add_argument("--id", type=UUID)
    parser.add_argument("--note")
    parser.add_argument("--verified", action="store_true",
                        help="Attest to independent source, rights, classification and answer review")
    parser.add_argument("--test", action="store_true")
    args = parser.parse_args()
    operator = args.operator.strip()
    if not operator:
        parser.error("Operator required")
    if args.action in {"approved", "published"} and not args.verified:
        parser.error("Independent review confirmation required")
    with Session(database_engine(test=args.test)) as db, db.begin():
        if db.get_bind().get_execution_options().get("developer_pilot"):
            raise SystemExit("Use the separate pilot inventory command.")
        expected = "placepilot_test" if args.test else "placepilot"
        if db.scalar(select(func.current_database())) != expected:
            raise SystemExit("Unexpected database")
        if args.action == "inventory":
            from app.inventory import report
            print(json.dumps(report(db, CAMPAIGN, VERSION), indent=2))
            return
        try:
            if args.action == "inspect":
                question = db.get(Question, args.id) if args.id else None
                if not question:
                    raise ValueError("Provide a valid question ID")
                source = db.get(QuestionSource, question.source_id)
                family = db.get(Family, question.family_id)
                answer = db.get(PrivateAnswer, question.id)
                options = db.scalars(select(Option.body).where(Option.question_id == question.id).order_by(Option.position))
                history = db.scalars(select(Review).where(Review.question_id == question.id).order_by(Review.id))
                def fields(row):
                    return {column.name: getattr(row, column.name) for column in row.__table__.columns}
                print(json.dumps(dict(question=fields(question), family=fields(family), source=fields(source),
                                      options=list(options), answer=fields(answer), history=[fields(r) for r in history]),
                                 default=str, indent=2))
                return
            if args.action == "ingest":
                if not args.file:
                    parser.error("Provide a private JSON file")
                item = Submission.model_validate_json(args.file.read_bytes())
                question_id = ingest(db, item, operator)
            else:
                question_id = args.id
                transition(db, question_id, args.action, operator, args.note or "", args.rights_reference)
            db.flush()
        except ValidationError as exc:
            raise SystemExit("Invalid submission fields: " + ", ".join(
                ".".join(map(str, issue["loc"])) or "format" for issue in exc.errors()
            )) from None
        except IntegrityError:
            raise SystemExit("Duplicate or invalid bank record") from None
        except ValueError as exc:
            raise SystemExit(str(exc)) from None
    print(expected, question_id, args.action, "committed")


if __name__ == "__main__":
    main()
