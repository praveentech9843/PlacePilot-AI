from typing import Annotated
from uuid import UUID

from email_validator import validate_email
from pydantic import BaseModel, ConfigDict, Field, SecretStr, StringConstraints, field_validator


def clean_text(value: str) -> str:
    if not value.isprintable():
        raise ValueError("Use printable text")
    return value


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)


class Login(Input):
    email: Annotated[str, StringConstraints(strip_whitespace=True, max_length=254)]
    password: SecretStr = Field(min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        address = validate_email(value, check_deliverability=False, allow_smtputf8=False)
        return address.ascii_email.lower()


class Register(Login):
    full_name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
    password: SecretStr = Field(min_length=12, max_length=128)

    @field_validator("full_name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        return clean_text(value)

    @field_validator("password")
    @classmethod
    def validate_password(cls, value: SecretStr) -> SecretStr:
        if not value.get_secret_value().strip():
            raise ValueError("Password cannot be blank")
        return value


class Identity(BaseModel):
    id: UUID
    full_name: str
    email: str
    csrf_token: str


class Profile(Input):
    model_config = ConfigDict(from_attributes=True)
    college_name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
    degree: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
    department: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
    graduation_year: int = Field(strict=True, ge=1900, le=2100)
    technical_skills: list[
        Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=64)]
    ] = Field(max_length=50)

    @field_validator("college_name", "degree", "department")
    @classmethod
    def validate_text(cls, value: str) -> str:
        return clean_text(value)

    @field_validator("technical_skills")
    @classmethod
    def validate_skills(cls, skills: list[str]) -> list[str]:
        if len({clean_text(skill).casefold() for skill in skills}) != len(skills):
            raise ValueError("Skills must be unique")
        return skills
