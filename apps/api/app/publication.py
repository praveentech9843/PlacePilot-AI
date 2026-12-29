"""Operator-only publication of the reviewed TCS snapshot. See docs/catalogue.md."""
import argparse
from datetime import date
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.database import database_engine
from app.models import Campaign, Claim, Company, Drive, Source, SourceIssue, Target

CAMPAIGN = "tcs-india-nqt-2026"
VERSION = 1
PUBLISHER = "Tata Consultancy Services"
URL = "https://www.tcs.com/careers/india/tcs-all-india-nqt-hiring"
REVIEWED = date(2026, 12, 29)
GOALS = ("Ninja", "Digital", "Prime")
# Ordered claims retain the source locator for each fact and the timing split.
CLAIMS = (
    ("A1", "Event header · FAQ 2", "Registration is closed. Deadline 20 March 2026.", None),
    ("A2", "Hiring categories · FAQs 26–27",
     "TCS focused on Prime and Digital. Ninja offers depended on performance. The chosen skill could shape the interview, with the same test for all.", None),
    ("A3", "Test features · Test pattern · FAQ 6",
     "One integrated test at a TCS iON centre", 190),
    ("A3a", "Test pattern · Part A", "Foundation", 75),
    ("A3b", "Test pattern · Part A", "Numerical ability", 25),
    ("A3c", "Test pattern · Part A", "Verbal ability", 25),
    ("A3d", "Test pattern · Part A", "Reasoning ability", 25),
    ("A3e", "Test pattern · Part B", "Advanced", 115),
    ("A3f", "Test pattern · Part B", "Advanced quantitative and reasoning ability", 25),
    ("A3g", "Test pattern · Part B", "Advanced coding", 90),
    ("A4", "Test features · FAQ 4",
     "The overview requires Advanced for Digital and Prime. FAQ 4 says both parts are compulsory. The requirement for Ninja remains unclear.", None),
    ("A5", "Test features · FAQ 20",
     "TCS said it would shortlist candidates for interviews based on test performance and contact them by email.", None),
)


def publish(db: Session) -> None:
    if not URL.startswith("https://www.tcs.com/careers/india/") or not PUBLISHER or REVIEWED > date.today():
        raise ValueError("A reviewed official source is required")
    if {row[0] for row in CLAIMS} != {"A1", "A2", "A3", "A3a", "A3b", "A3c", "A3d",
                                       "A3e", "A3f", "A3g", "A4", "A5"}:
        raise ValueError("Required claims are missing")
    if any(not locator.strip() or not statement.strip() for _, locator, statement, _ in CLAIMS):
        raise ValueError("Every claim needs a statement and source locator")
    timing = {code: minutes for code, _, _, minutes in CLAIMS if minutes}
    if (timing["A3"] != timing["A3a"] + timing["A3e"]
            or timing["A3a"] != timing["A3b"] + timing["A3c"] + timing["A3d"]
            or timing["A3e"] != timing["A3f"] + timing["A3g"]):
        raise ValueError("Inconsistent section timings")
    if db.get(Drive, (CAMPAIGN, VERSION)):
        raise ValueError("Version already recorded. Use a newly reviewed version for changes.")
    if not db.get(Company, "TCS"):
        db.add(Company(code="TCS", name=PUBLISHER))
        db.flush()
    if not db.get(Campaign, CAMPAIGN):
        db.add(Campaign(code=CAMPAIGN, company="TCS", title="All India NQT Hiring",
                        location="India", cohort="2024, 2025 and 2026"))
        db.flush()
    source = Source(publisher=PUBLISHER, url=URL, reviewed_on=REVIEWED)
    db.add(source)
    db.flush()
    db.add(Drive(campaign=CAMPAIGN, version=VERSION, source_id=source.id))
    db.flush()
    db.add_all(Claim(source_id=source.id, code=code, locator=locator, statement=statement, minutes=minutes)
               for code, locator, statement, minutes in CLAIMS)
    db.add_all(Target(campaign=CAMPAIGN, version=VERSION, goal=goal) for goal in GOALS)


def withdraw(db: Session, reason: str) -> None:
    if not reason.strip():
        raise ValueError("A withdrawal reason is required")
    drive = db.get(Drive, (CAMPAIGN, VERSION), with_for_update=True)
    if not drive or drive.withdrawn_at:
        raise ValueError("No active version to withdraw")
    drive.withdrawn_at = func.now()
    drive.withdrawal_reason = reason.strip()


def main():
    parser = argparse.ArgumentParser(description="Manage the reviewed TCS release")
    parser.add_argument("action", choices=["publish", "withdraw", "issues", "resolve"])
    parser.add_argument("--issue", type=UUID)
    parser.add_argument("--test", action="store_true")
    parser.add_argument("--reason", default="")
    args = parser.parse_args()
    engine = database_engine(test=args.test)
    with Session(engine) as db, db.begin():
        expected = "placepilot_test" if args.test else "placepilot"
        if db.scalar(select(func.current_database())) != expected:
            raise RuntimeError("Unexpected database")
        if args.action == "publish":
            publish(db)
        elif args.action == "withdraw":
            withdraw(db, args.reason)
        elif args.action == "issues":
            for issue in db.scalars(select(SourceIssue).where(SourceIssue.status == "open")):
                print(issue.id, issue.source_id, issue.claim, repr(issue.description))
        else:
            issue = db.get(SourceIssue, args.issue) if args.issue else None
            if not issue or issue.status != "open":
                raise ValueError("Supply an open issue ID")
            issue.status = "resolved"
    print(expected, CAMPAIGN, VERSION, args.action, "committed")


if __name__ == "__main__":
    main()
