from contextlib import asynccontextmanager
from time import perf_counter

from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.logging import configure_logging, logger, rid_var

configure_logging()

from app.api import auth, cultivar, cultivar_v2, planting
from app.core.database import engine
from app.core.profiling import get_counter, reset_counter
from app.core.task_queue import task_queue
from app.errors import AppError, problem
from app.middleware import RequestIdMiddleware

API_DESCRIPTION = """
API насіннєвої лабораторії для роботи з сортами рослин та висадками партій.

- Автентифікація: Bearer JWT (`access` та `refresh` токени).
- Помилки: формат `application/problem+json` (RFC 9457).
"""

SERVERS = [
    {"url": "https://staging.seed-lab.local", "description": "Staging"},
    {"url": "http://127.0.0.1:8000", "description": "Локальний сервер"},
]

OPENAPI_TAGS = [
    {
        "name": "cultivars",
        "description": "Каталог сортів: створення, перегляд, пошук/фільтрація, оновлення та видалення.",
    },
    {
        "name": "plantings",
        "description": "Облік висадок партій насіння та контроль доступу власника ресурсу.",
    },
    {
        "name": "auth",
        "description": "Реєстрація, вхід, оновлення/відкликання refresh-токенів і профіль користувача.",
    },
    {
        "name": "v2",
        "description": "Друга версія окремих маршрутів каталогу сортів.",
    },
]


@asynccontextmanager
async def lifespan(app: FastAPI):
    await task_queue.start_worker()
    try:
        yield
    finally:
        await task_queue.stop_worker()
        await engine.dispose()


app = FastAPI(
    title="Насіннєва лабораторія",
    version="1.0.0",
    description=API_DESCRIPTION.strip(),
    servers=SERVERS,
    openapi_tags=OPENAPI_TAGS,
    lifespan=lifespan,
)

app.include_router(cultivar.router, prefix="/api/v1")
app.include_router(planting.router, prefix="/api/v1")
app.include_router(auth.router, prefix="/api/v1")
app.include_router(cultivar_v2.router)


@app.exception_handler(AppError)
async def on_app_error(request: Request, exc: AppError):
    response = problem(
        request,
        exc.status,
        title=exc.title,
        type=f"https://seed-lab.local/errors/{exc.code}",
        detail=exc.detail,
        **exc.extra,
    )
    if hasattr(exc, "retry_after"):
        response.headers["Retry-After"] = str(exc.retry_after)
    return response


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
    rid = getattr(request.state, "case_id", rid_var.get("-"))
    logger.error(
        "unhandled_exception",
        path=request.url.path,
        method=request.method,
        request_id=rid,
        exc_info=True,
    )
    response = problem(
        request,
        500,
        title="Внутрішня помилка",
        type="https://seed-lab.local/errors/internal",
        detail=f"Випадок {rid}",
        request_id=rid,
    )
    response.headers["X-Request-ID"] = rid
    return response


@app.get("/health", include_in_schema=False)
async def health_check():
    return {"status": "ok"}


@app.get("/boom", include_in_schema=False)
async def boom():
    return 1 / 0


@app.middleware("http")
async def profile(request: Request, call_next):
    reset_counter()
    t0 = perf_counter()
    response = await call_next(request)
    elapsed = (perf_counter() - t0) * 1000
    response.headers["X-Elapsed-ms"] = f"{elapsed:.1f}"
    response.headers["X-SQL-Count"] = str(get_counter())
    return response


app.add_middleware(RequestIdMiddleware)