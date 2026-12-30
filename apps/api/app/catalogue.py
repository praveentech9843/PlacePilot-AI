from datetime import date
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter
from pydantic import BaseModel, Field, StringConstraints
from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert

from app import assessment
from app.auth import Current, DB, Writer
from app.errors import ApiError, Error
from app.inventory import Summary, summary
from app.models import Campaign, Claim, Company, Drive, Selection, Source, SourceIssue, StudentProfile, Target
from app.schemas import Input

router = APIRouter(prefix="/api/v1", responses={code: {"model": Error} for code in (401, 403, 409, 422)})
Code = Annotated[str, StringConstraints(min_length=1, max_length=64)]


class Evidence(BaseModel):
    code: str
    locator: str
    statement: str
    minutes: int | None


class DriveDetails(BaseModel):
    campaign: str
    version: int
    company: str
    name: str
    title: str
    cohort: str
    location: str
    publisher: str
    url: str
    reviewed_on: date
    goals: list[str]
    claims: list[Evidence]
    inventory: Summary


class Choice(Input):
    campaign: Code
    version: int = Field(strict=True, ge=1, le=2147483647)
    goal: Code
    skill_focus: Code | None = None


class Saved(Choice):
    available: bool


class IssueInput(Input):
    campaign: Code
    version: int = Field(strict=True, ge=1, le=2147483647)
    claim: Code
    description: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1000)]


class Issue(BaseModel):
    id: UUID
    campaign: str
    version: int
    claim: str
    status: Literal["open", "resolved"]


class Catalogue(BaseModel):
    drives: list[DriveDetails]
    selection: Saved | None
    issues: list[Issue]


def current_drive(db: DB, campaign: str, version: int) -> Drive:
    drive = db.get(Drive, (campaign, version), with_for_update=True)
    if not drive or drive.withdrawn_at:
        raise ApiError(409, "drive_unavailable", "This drive version is unavailable. Refresh the catalogue.")
    return drive


@router.get("/catalogue")
def catalogue(principal: Current, db: DB) -> Catalogue:
    drives = []
    rows = db.execute(select(Drive, Campaign, Company, Source).join(
        Campaign, Drive.campaign == Campaign.code
    ).join(Company, Company.code == Campaign.company).join(
        Source, Source.id == Drive.source_id
    ).where(Drive.withdrawn_at.is_(None)).order_by(Campaign.code))
    for drive, campaign, company, source in rows:
        claims = db.scalars(select(Claim).where(Claim.source_id == source.id).order_by(Claim.code))
        goals = db.scalars(select(Target.goal).where(
            Target.campaign == drive.campaign, Target.version == drive.version
        ).order_by(Target.goal))
        ordered_goals = sorted(goals, key=lambda goal: (goal != "Ninja", goal))
        drives.append(DriveDetails(
            campaign=campaign.code, version=drive.version, company=company.code, name=company.name,
            title=campaign.title, cohort=campaign.cohort, location=campaign.location,
            publisher=source.publisher, url=source.url, reviewed_on=source.reviewed_on,
            goals=ordered_goals, claims=[Evidence.model_validate(c, from_attributes=True) for c in claims],
            inventory=summary(db, drive.campaign, drive.version),
        ))
    selection = db.get(Selection, principal.user.id)
    saved = None
    if selection:
        available = any(d.campaign == selection.campaign and d.version == selection.version for d in drives)
        saved = Saved(campaign=selection.campaign, version=selection.version, goal=selection.goal,
                      skill_focus=selection.skill_focus, available=available)
    issues = db.execute(select(SourceIssue, Drive).join(
        Drive, Drive.source_id == SourceIssue.source_id
    ).where(SourceIssue.user_id == principal.user.id).order_by(SourceIssue.created_at))
    return Catalogue(drives=drives, selection=saved, issues=[
        Issue(id=i.id, campaign=d.campaign, version=d.version, claim=i.claim, status=i.status)
        for i, d in issues
    ])


@router.put("/target")
def save_target(data: Choice, principal: Writer, db: DB) -> Saved:
    current_drive(db, data.campaign, data.version)
    if not db.get(Target, (data.campaign, data.version, data.goal)):
        raise ApiError(422, "invalid_target", "Choose a goal listed for this drive.")
    profile = db.get(StudentProfile, principal.user.id, with_for_update=True)
    if not profile:
        raise ApiError(409, "profile_missing", "Complete your profile first.")
    attempt = assessment.active(db, principal.user.id)
    if attempt:
        assessment.advance(db, attempt, assessment.now(db))
        if attempt.state == "active":
            raise ApiError(409, "target_locked", "Finish the active drive before changing your target.")
    if data.skill_focus and data.skill_focus not in profile.technical_skills:
        raise ApiError(422, "invalid_skill", "Choose a skill from your profile.")
    values = data.model_dump()
    statement = insert(Selection).values(user_id=principal.user.id, **values)
    db.execute(statement.on_conflict_do_update(index_elements=[Selection.user_id],
                                               set_={**values, "saved_at": func.now()}))
    db.commit()
    return Saved(**values, available=True)


@router.post("/source-issues", status_code=201)
def report_issue(data: IssueInput, principal: Writer, db: DB) -> Issue:
    drive = current_drive(db, data.campaign, data.version)
    if not db.get(Claim, (drive.source_id, data.claim)) or "\x00" in data.description:
        raise ApiError(422, "invalid_claim", "Check the source and description.")
    statement = insert(SourceIssue).values(
        user_id=principal.user.id, source_id=drive.source_id, claim=data.claim, description=data.description
    ).on_conflict_do_nothing().returning(SourceIssue)
    issue = db.scalar(statement)
    if not issue:
        raise ApiError(409, "already_reported", "You already reported this claim.")
    db.commit()
    return Issue(id=issue.id, campaign=data.campaign, version=data.version, claim=issue.claim, status=issue.status)
