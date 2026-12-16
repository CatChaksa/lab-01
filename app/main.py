import asyncio
from contextlib import asynccontextmanager
from time import monotonic, perf_counter

from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy import text
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.logging import configure_logging, logger, rid_var

configure_logging()

from app.api import auth, cultivar, cultivar_v2, planting
from app.core.database import SessionFactory, engine
from app.core.metrics import (
    HTTP_REQUEST_DURATION_SECONDS,
    HTTP_REQUESTS_TOTAL,
    metrics_response,
    update_db_pool_gauge,
)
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
    {"url": "/", "description": "Поточний сервер"},
    {"url": "https://staging.seed-lab.local", "description": "Staging"},
    {"url": "http://127.0.0.1:8000", "description": "Локальний сервер"},
],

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

_READY_CACHE_TTL_SEC = 3.0
_is_ready = False
_ready_cache_expires_at = 0.0
_ready_cache_ok = False


async def _ping_db() -> bool:
    async with SessionFactory() as session:
        await session.execute(text("SELECT 1"))
    return True


async def _check_db_ready() -> bool:
    global _ready_cache_expires_at, _ready_cache_ok
    now = monotonic()
    if now < _ready_cache_expires_at:
        return _ready_cache_ok

    try:
        ok = await asyncio.wait_for(_ping_db(), timeout=1.0)
    except Exception:
        ok = False

    _ready_cache_ok = ok
    _ready_cache_expires_at = monotonic() + _READY_CACHE_TTL_SEC
    return ok


def _metric_route_label(request: Request) -> str:
    route = request.scope.get("route")
    route_path = getattr(route, "path", None)
    if isinstance(route_path, str) and route_path:
        return route_path
    return "other"


@asynccontextmanager
async def lifespan(app: FastAPI):
    global _is_ready, _ready_cache_expires_at, _ready_cache_ok
    await task_queue.start_worker()
    try:
        await asyncio.wait_for(_ping_db(), timeout=2.0)
        _is_ready = True
        _ready_cache_ok = True
        _ready_cache_expires_at = monotonic() + _READY_CACHE_TTL_SEC
    except Exception:
        _is_ready = False
        _ready_cache_ok = False
        _ready_cache_expires_at = 0.0

    try:
        yield
    finally:
        _is_ready = False
        await asyncio.sleep(2)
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


@app.get("/livez", include_in_schema=False)
async def livez():
    return {"status": "alive"}


@app.get("/readyz", include_in_schema=False)
async def readyz():
    if not _is_ready:
        return JSONResponse(
            status_code=503,
            content={"status": "not_ready", "reason": "startup_not_complete"},
        )
    db_ok = await _check_db_ready()
    if not db_ok:
        return JSONResponse(
            status_code=503,
            content={"status": "not_ready", "db": "unavailable"},
        )
    return {"status": "ready", "db": "ok"}


@app.get("/boom", include_in_schema=False)
async def boom():
    return 1 / 0


@app.get("/metrics", include_in_schema=False)
async def metrics_endpoint():
    update_db_pool_gauge(engine)
    return metrics_response()


@app.middleware("http")
async def profile(request: Request, call_next):
    reset_counter()
    t0 = perf_counter()
    try:
        response = await call_next(request)
    except Exception:
        duration_sec = perf_counter() - t0
        route_label = _metric_route_label(request)
        if route_label != "/metrics":
            HTTP_REQUESTS_TOTAL.labels(
                method=request.method,
                path=route_label,
                status_code="500",
            ).inc()
            HTTP_REQUEST_DURATION_SECONDS.labels(
                method=request.method,
                path=route_label,
                status_code="500",
            ).observe(duration_sec)
        update_db_pool_gauge(engine)
        raise

    duration_sec = perf_counter() - t0
    response.headers["X-Elapsed-ms"] = f"{duration_sec * 1000:.1f}"
    response.headers["X-SQL-Count"] = str(get_counter())

    route_label = _metric_route_label(request)
    if route_label != "/metrics":
        status_label = str(response.status_code)
        HTTP_REQUESTS_TOTAL.labels(
            method=request.method,
            path=route_label,
            status_code=status_label,
        ).inc()
        HTTP_REQUEST_DURATION_SECONDS.labels(
            method=request.method,
            path=route_label,
            status_code=status_label,
        ).observe(duration_sec)

    update_db_pool_gauge(engine)
    return response


app.add_middleware(RequestIdMiddleware)