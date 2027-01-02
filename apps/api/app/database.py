import os
from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit

from alembic.script import ScriptDirectory
from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL, create_engine, event
from sqlalchemy.engine import Engine

API_DIR = Path(__file__).resolve().parents[1]
MIGRATIONS = API_DIR / "migrations"
PILOT_DIR = API_DIR.parents[1] / ".private" / "pilot"
PILOT_ORIGIN = "http://127.0.0.1:5176"
PILOT_PORT = 55436


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=API_DIR.parents[1] / ".env",
        env_prefix="PLACEPILOT_",
        extra="ignore",
        hide_input_in_errors=True,
    )
    db_port: int = Field(default=55434, ge=1, le=65535)
    test_db_port: int = Field(default=55435, ge=1, le=65535)
    db_password: SecretStr = Field(min_length=32)
    test_db_password: SecretStr = Field(min_length=32)
    environment: Literal["development", "production"] = "development"
    web_origin: str = "http://127.0.0.1:5173"
    session_hours: int = Field(default=12, ge=1, le=168)
    pilot: bool = False
    gemini_api_key: SecretStr | None = None
    gemini_model: str = "gemini-3.8-flash"
    gemini_reviewed: bool = False

    @model_validator(mode="after")
    def validate_origin(self):
        if self.pilot and os.environ.get("PLACEPILOT_PILOT") != "1":
            raise ValueError("Explicit local pilot opt-in required")
        if self.pilot and (self.environment != "development" or self.web_origin != PILOT_ORIGIN
                           or PILOT_PORT in (self.db_port, self.test_db_port)):
            raise ValueError("Developer pilot requires development, its exact loopback origin and a dedicated port")
        origin = urlsplit(self.web_origin)
        if not origin.hostname or origin.username or origin.port == 0:
            raise ValueError("Expected a web origin")
        if self.web_origin != f"{origin.scheme}://{origin.netloc}" or "*" in origin.netloc:
            raise ValueError("Expected an exact web origin without a path")
        if self.environment == "production" and origin.scheme != "https":
            raise ValueError("Production requires HTTPS")
        if origin.scheme == "http" and origin.hostname not in {"localhost", "127.0.0.1", "::1"}:
            raise ValueError("HTTP is restricted to local development")
        if origin.scheme not in {"http", "https"}:
            raise ValueError("Expected HTTP or HTTPS")
        return self

    @property
    def secure_cookie(self) -> bool:
        return self.web_origin.startswith("https://")

    @property
    def cookie_name(self) -> str:
        if self.pilot:
            return "placepilot_pilot_session"
        return "__Host-placepilot" if self.secure_cookie else "placepilot_session"


def database_engine(*, test: bool = False) -> Engine:
    settings = Settings()
    if settings.pilot:
        if test or os.environ.get("PLACEPILOT_PILOT") != "1":
            raise ValueError("Require explicit local pilot opt-in and a separate database")
        return pilot_engine(settings)
    if settings.db_port == settings.test_db_port:
        raise ValueError("Use distinct development and test ports")
    name = "placepilot_test" if test else "placepilot"
    password = settings.test_db_password if test else settings.db_password
    url = URL.create(
        "postgresql+psycopg",
        username=name,
        password=password.get_secret_value(),
        host="127.0.0.1",
        port=settings.test_db_port if test else settings.db_port,
        database=name,
    )
    return create_engine(
        url, pool_pre_ping=True, hide_parameters=True, connect_args={"connect_timeout": 3}
    )


def pilot_engine(settings: Settings) -> Engine:
    if not settings.pilot or os.environ.get("PLACEPILOT_PILOT") != "1":
        raise ValueError("Pilot mode is disabled")
    key, password = (PILOT_DIR / "db.env").read_text(encoding="ascii").strip().split("=", 1)
    if (key != "PLACEPILOT_PILOT_PASSWORD" or len(password) < 32 or password in
            (settings.db_password.get_secret_value(), settings.test_db_password.get_secret_value())):
        raise ValueError("Require a unique pilot database password")
    name = "placepilot_pilot"
    url = URL.create("postgresql+psycopg", username=name, password=password,
                     host="127.0.0.1", port=PILOT_PORT, database=name)
    engine = create_engine(url, pool_pre_ping=True, hide_parameters=True, connect_args={"connect_timeout": 3},
                           execution_options={"developer_pilot": True})

    @event.listens_for(engine, "connect")
    def verify_identity(connection, _):
        with connection.cursor() as cursor:
            cursor.execute("SELECT current_database(), current_user")
            if cursor.fetchone() != (name, name):
                raise RuntimeError("Unexpected pilot database identity")
        connection.rollback()

    return engine


def expected_heads() -> set[str]:
    return set(ScriptDirectory(str(MIGRATIONS)).get_heads())
