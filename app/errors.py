from typing import Any
from fastapi import Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict


class Problem(BaseModel):
    model_config = ConfigDict(
        extra="allow",
        json_schema_extra={
            "example": {
                "type": "https://seed-lab.local/errors/not-found",
                "title": "Ресурс не знайдено",
                "status": 404,
                "detail": "Висадку не знайдено",
                "instance": "/api/v1/plantings/999",
            }
        },
    )

    type: str = "about:blank"
    title: str
    status: int
    detail: str = ""
    instance: str = ""


def problem(r: Request, st: int, **kw: Any) -> JSONResponse:
    instance = case_uri(r)
    p = Problem(status=st, instance=instance, **kw)
    return JSONResponse(
        p.model_dump(),
        st,
        media_type="application/problem+json",
    )

class AppError(Exception):
    status: int = 500
    code: str = "internal"
    title: str = "Внутрішня помилка"

    def __init__(self, detail: str = "", **extra: Any):
        super().__init__(detail)
        self.detail = detail
        self.extra = extra


class NotFound(AppError):
    status, code, title = 404, "not-found", "Ресурс не знайдено"


class ValidationError(AppError):
    status, code, title = 422, "validation-error", "Помилка валідації"


class CopiesExhausted(AppError):
    status, code, title = 409, "copies-exhausted", "Немає вільних примірників"


class PlantingClosed(AppError):
    status, code, title = 409, "planting-closed", "Висадка вже завершена"


class DuplicateRegistration(AppError):
    status, code, title = 409, "duplicate-registration", "Реєстраційний номер вже існує"


class Unauthorized(AppError):
    status, code, title = 401, "unauthorized", "Не автентифіковано"


class Forbidden(AppError):
    status, code, title = 403, "forbidden", "Доступ заборонено"


class DependencyUnavailable(AppError):
    status, code, title = 503, "dependency-unavailable", "Сервіс недоступний"

    def __init__(self, detail: str = "", retry_after: int = 30, **extra):
        super().__init__(detail, retry_after=retry_after, **extra)
        self.retry_after = retry_after

def case_id(r: Request) -> str:
    return getattr(r.state, "case_id", "unknown")

def case_uri(r: Request) -> str:
    return getattr(r.state, "case_uri", r.url.path)

class Gone(AppError):
    status, code, title = 410, "gone", "Версію вимкнено"