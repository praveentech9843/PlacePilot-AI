from collections import OrderedDict
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from secrets import compare_digest, token_urlsafe
from threading import Lock
from time import monotonic
from typing import Annotated

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from fastapi import Depends, Request, Response
from sqlalchemy import func, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.database import Settings
from app.errors import ApiError
from app.models import LoginSession, User
from app.schemas import Identity, Login, Register

hasher = PasswordHasher(time_cost=3, memory_cost=65536, parallelism=2)
unknown_user_hash = hasher.hash(token_urlsafe(32))


class AttemptLimiter:
    """Bounded, process-local fixed windows for credential submissions."""

    def __init__(self):
        self.lock = Lock()
        self.windows: OrderedDict[bytes, tuple[float, int]] = OrderedDict()

    def check(self, request: Request, email: str) -> None:
        peer = request.client.host if request.client else "unknown"
        with self.lock:
            now = monotonic()
            while self.windows and next(iter(self.windows.values()))[0] <= now:
                self.windows.popitem(last=False)
            for key, limit in ((peer, 60), (f"{peer}|{email}", 10)):
                digest = sha256(key.encode()).digest()
                expiry, count = self.windows.get(digest, (now + 60, 0))
                if count >= limit or (not count and len(self.windows) >= 10000):
                    raise ApiError(429, "rate_limited", "Too many attempts. Try again in a minute.")
                self.windows[digest] = (expiry, count + 1)


def get_db(request: Request):
    with Session(request.app.state.engine, expire_on_commit=False) as db:
        yield db


DB = Annotated[Session, Depends(get_db)]


def require_origin(request: Request) -> None:
    if request.headers.getlist("origin") != [request.app.state.settings.web_origin]:
        raise ApiError(403, "origin_rejected", "Request origin is not allowed.")


def register(db: Session, data: Register) -> User:
    if db.get_bind().get_execution_options().get("developer_pilot"):
        db.execute(select(func.pg_advisory_xact_lock(5176)))
        if db.scalar(select(User.id).limit(1)):
            raise ApiError(409, "pilot_registered", "The pilot owner has registered. Please sign in.")
    statement = insert(User).values(
        email=data.email,
        full_name=data.full_name,
        password_hash=hasher.hash(data.password.get_secret_value()),
    ).on_conflict_do_nothing(index_elements=[User.email]).returning(User)
    user = db.scalar(statement)
    if user is None:
        raise ApiError(409, "email_unavailable", "This email is already registered.")
    return user


def authenticate(db: Session, data: Login) -> User:
    user = db.scalar(select(User).where(User.email == data.email))
    password = data.password.get_secret_value()
    try:
        hasher.verify(user.password_hash if user else unknown_user_hash, password)
    except VerifyMismatchError:
        user = None
    if user is None:
        raise ApiError(401, "invalid_credentials", "Invalid email or password.")
    if hasher.check_needs_rehash(user.password_hash):
        user.password_hash = hasher.hash(password)
    return user


def token_hash(token: str) -> str:
    return sha256(token.encode()).hexdigest()


def csrf_token(token: str) -> str:
    return sha256(b"placepilot-csrf:" + token.encode()).hexdigest()


def identity(user: User, token: str) -> Identity:
    return Identity(id=user.id, email=user.email, full_name=user.full_name, csrf_token=csrf_token(token))


def issue_session(db: Session, user: User, request: Request, response: Response) -> Identity:
    settings: Settings = request.app.state.settings
    previous = request.cookies.get(settings.cookie_name)
    if previous:
        db.execute(update(LoginSession).where(
            LoginSession.token_hash == token_hash(previous), LoginSession.revoked_at.is_(None)
        ).values(revoked_at=func.now()))
    token = token_urlsafe(32)
    lifetime = timedelta(hours=settings.session_hours)
    db.add(LoginSession(
        user_id=user.id, token_hash=token_hash(token),
        expires_at=datetime.now(timezone.utc) + lifetime,
    ))
    db.commit()
    response.set_cookie(
        settings.cookie_name, token, max_age=int(lifetime.total_seconds()),
        httponly=True, secure=settings.secure_cookie, samesite="strict", path="/",
    )
    return identity(user, token)


@dataclass(frozen=True)
class Principal:
    user: User
    session: LoginSession
    token: str


def current_principal(request: Request, db: DB) -> Principal:
    token = request.cookies.get(request.app.state.settings.cookie_name)
    if token:
        statement = select(User, LoginSession).join(LoginSession).where(
            LoginSession.token_hash == token_hash(token),
            LoginSession.expires_at > func.now(),
            LoginSession.revoked_at.is_(None),
        )
        if request.method != "GET":
            statement = statement.with_for_update(of=LoginSession)
        row = db.execute(statement).one_or_none()
        if row:
            return Principal(row.User, row.LoginSession, token)
    raise ApiError(401, "unauthorized", "Sign in to continue.")


Current = Annotated[Principal, Depends(current_principal)]


def protected_write(request: Request, principal: Current) -> Principal:
    require_origin(request)
    supplied = request.headers.get("x-csrf-token", "")
    if not compare_digest(supplied.encode(), csrf_token(principal.token).encode()):
        raise ApiError(403, "csrf_invalid", "Missing or invalid CSRF token.")
    return principal


Writer = Annotated[Principal, Depends(protected_write)]
