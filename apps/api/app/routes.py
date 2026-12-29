from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy import func
from sqlalchemy.dialects.postgresql import insert

from app.auth import (
    DB, Current, Writer, authenticate, identity, issue_session, register, require_origin,
)
from app.errors import ApiError, Error
from app.models import StudentProfile
from app.schemas import Identity, Login, Profile, Register

router = APIRouter(
    prefix="/api/v1",
    responses={code: {"model": Error} for code in (401, 403, 422, 503)},
)


@router.post("/auth/register", status_code=201, dependencies=[Depends(require_origin)],
             responses={409: {"model": Error}, 429: {"model": Error}})
def create_account(data: Register, request: Request, response: Response, db: DB) -> Identity:
    request.app.state.limiter.check(request, data.email)
    return issue_session(db, register(db, data), request, response)


@router.post("/auth/login", dependencies=[Depends(require_origin)], responses={429: {"model": Error}})
def login(data: Login, request: Request, response: Response, db: DB) -> Identity:
    request.app.state.limiter.check(request, data.email)
    return issue_session(db, authenticate(db, data), request, response)


@router.get("/auth/me")
def me(principal: Current) -> Identity:
    return identity(principal.user, principal.token)


@router.post("/auth/logout", status_code=204)
def logout(request: Request, response: Response, principal: Writer, db: DB) -> None:
    principal.session.revoked_at = func.now()
    db.commit()
    settings = request.app.state.settings
    response.delete_cookie(
        settings.cookie_name, secure=settings.secure_cookie, httponly=True, samesite="strict",
    )


@router.get("/profile", responses={404: {"model": Error}})
def get_profile(principal: Current, db: DB) -> Profile:
    profile = db.get(StudentProfile, principal.user.id)
    if profile is None:
        raise ApiError(404, "profile_missing", "Create your student profile first.")
    return Profile.model_validate(profile)


@router.put("/profile")
def put_profile(data: Profile, principal: Writer, db: DB) -> Profile:
    fields = data.model_dump()
    statement = insert(StudentProfile).values(user_id=principal.user.id, **fields)
    db.execute(statement.on_conflict_do_update(index_elements=[StudentProfile.user_id], set_=fields))
    db.commit()
    return data
