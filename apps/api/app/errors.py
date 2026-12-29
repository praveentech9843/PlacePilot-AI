from uuid import uuid4

from fastapi.responses import JSONResponse
from pydantic import BaseModel


class Error(BaseModel):
    code: str
    message: str
    request_id: str


class ApiError(Exception):
    def __init__(self, status: int, code: str, message: str):
        self.status = status
        self.code = code
        self.message = message


def error(status: int, code: str, message: str) -> JSONResponse:
    body = Error(code=code, message=message, request_id=uuid4().hex)
    return JSONResponse(body.model_dump(), status_code=status, headers={"Cache-Control": "no-store"})
