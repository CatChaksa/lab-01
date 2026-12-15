from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException
from fastapi.encoders import jsonable_encoder
import logging

from app.api import cultivar, planting, auth
from app.core.database import engine
from app.middleware import RequestIdMiddleware
from app.errors import AppError, problem

from app.api import cultivar, planting, auth, cultivar_v2

@asynccontextmanager
async def lifespan(app: FastAPI):
    yield
    await engine.dispose()

app = FastAPI(title="Насіннєва лабораторія", lifespan=lifespan)

app.add_middleware(RequestIdMiddleware)
app.include_router(cultivar.router, prefix="/api/v1")
app.include_router(planting.router, prefix="/api/v1")
app.include_router(auth.router, prefix="/api/v1")
app.include_router(cultivar_v2.router)

@app.exception_handler(AppError)
async def on_app_error(request: Request, exc: AppError):
    return problem(
        request,
        exc.status,
        title=exc.title,
        type=f"https://seed-lab.local/errors/{exc.code}",
        detail=exc.detail,
        **exc.extra,
    )

@app.exception_handler(RequestValidationError)
async def on_validation(request: Request, exc: RequestValidationError):
    return problem(
        request,
        422,
        title="Помилка валідації",
        type="https://seed-lab.local/errors/validation-error",
        detail="Тіло запиту не пройшло перевірку",
        errors=jsonable_encoder(exc.errors()),
    )

@app.exception_handler(StarletteHTTPException)
async def on_http(request: Request, exc: StarletteHTTPException):
    return problem(
        request,
        exc.status_code,
        title="Помилка запиту",
        type=f"https://seed-lab.local/errors/http-{exc.status_code}",
        detail=str(exc.detail),
    )

@app.exception_handler(Exception)
async def on_crash(request: Request, exc: Exception):
    cid = getattr(request.state, "case_id", "unknown")
    logging.exception("Необроблений виняток cid=%s", cid)
    return problem(
        request,
        500,
        title="Внутрішня помилка",
        type="https://seed-lab.local/errors/internal",
        detail=f"Випадок {cid}",
    )

@app.get("/health")
async def health_check():
    return {"status": "ok"}

@app.get("/boom")
async def boom():
    return 1 / 0