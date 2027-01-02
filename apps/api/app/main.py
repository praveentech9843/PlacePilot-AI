from contextlib import asynccontextmanager
from typing import Literal

from alembic.runtime.migration import MigrationContext
from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from sqlalchemy.exc import SQLAlchemyError
from starlette.exceptions import HTTPException

from app.assessment_routes import router as assessment_router
from app.auth import AttemptLimiter
from app.catalogue import router as catalogue_router
from app.database import Settings, database_engine, expected_heads
from app.diagnosis_routes import router as diagnosis_router
from app.errors import ApiError, Error, error
from app.mentor import router as mentor_router
from app.preparation import router as preparation_router
from app.routes import router


class Health(BaseModel):
    status: Literal["live", "ready"]


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.settings = Settings()
    app.state.limiter = AttemptLimiter()
    app.state.engine = database_engine()
    app.state.heads = expected_heads()
    try:
        yield
    finally:
        app.state.engine.dispose()


app = FastAPI(title="PlacePilot AI", lifespan=lifespan, debug=False)
app.include_router(router)
app.include_router(catalogue_router)
app.include_router(assessment_router)
app.include_router(diagnosis_router)
app.include_router(preparation_router)
app.include_router(mentor_router)


@app.middleware("http")
async def prevent_private_caching(request: Request, call_next):
    if request.app.state.settings.pilot:
        if not request.client or request.client.host != "127.0.0.1" or request.headers.get("host") not in {
            "127.0.0.1:8010", "127.0.0.1:5176"
        }:
            return error(403, "origin_rejected", "Developer pilot requires local access.")
    response = await call_next(request)
    if request.url.path.startswith("/api/v1/"):
        response.headers["Cache-Control"] = "no-store"
    return response


@app.exception_handler(ApiError)
async def api_error(request: Request, exc: ApiError):
    return error(exc.status, exc.code, exc.message)


@app.exception_handler(RequestValidationError)
async def validation_error(request: Request, exc: RequestValidationError):
    # Validation details may contain submitted passwords.
    return error(422, "invalid_input", "Check the submitted fields.")


@app.exception_handler(SQLAlchemyError)
async def database_error(request: Request, exc: SQLAlchemyError):
    return error(503, "database_unavailable", "Database operation unavailable.")


@app.exception_handler(HTTPException)
async def http_error(request: Request, exc: HTTPException):
    response = error(exc.status_code, "http_error", "Request could not be completed.")
    if exc.headers:
        response.headers.update(exc.headers)
    return response


@app.exception_handler(Exception)
async def internal_error(request: Request, exc: Exception):
    return error(500, "internal_error", "Unexpected service error.")


@app.get("/health/live")
def live() -> Health:
    return Health(status="live")


@app.get("/health/mode")
def mode(request: Request, response: Response) -> dict[str, bool]:
    response.headers["Cache-Control"] = "no-store"
    return {"developer_pilot": request.app.state.settings.pilot}


@app.get("/health/ready", response_model=Health, responses={503: {"model": Error}})
def ready(request: Request, response: Response) -> Health | JSONResponse:
    response.headers["Cache-Control"] = "no-store"
    try:
        with request.app.state.engine.connect() as connection:
            current = set(MigrationContext.configure(connection).get_current_heads())
    except SQLAlchemyError:
        return error(503, "database_unavailable", "Database connection unavailable.")
    if not current or current != request.app.state.heads:
        return error(503, "migration_mismatch", "Database revision is out of date.")
    return Health(status="ready")
