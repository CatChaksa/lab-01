import re
from time import perf_counter
import uuid

from fastapi import Request
import structlog
from starlette.middleware.base import BaseHTTPMiddleware

from app.core.logging import rid_var

_RID_PATTERN = re.compile(r"^[A-Za-z0-9._-]{1,128}$")
logger = structlog.get_logger()


def _resolve_request_id(raw_rid: str | None) -> str:
    if raw_rid:
        candidate = raw_rid.strip()
        if _RID_PATTERN.fullmatch(candidate):
            return candidate
    return uuid.uuid4().hex


def _resolve_route_path(request: Request) -> str:
    route = request.scope.get("route")
    route_path = getattr(route, "path", None)
    if isinstance(route_path, str) and route_path:
        return route_path
    return request.url.path


class RequestIdMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        rid = _resolve_request_id(request.headers.get("X-Request-ID"))
        request.state.case_id = rid
        request.state.case_uri = f"/cases/{rid}"

        structlog.contextvars.clear_contextvars()
        structlog.contextvars.bind_contextvars(request_id=rid)
        token = rid_var.set(rid)
        started_at = perf_counter()
        try:
            response = await call_next(request)
        except Exception:
            duration_ms = round((perf_counter() - started_at) * 1000, 2)
            logger.info(
                "request_completed",
                method=request.method,
                path=_resolve_route_path(request),
                status_code=500,
                duration_ms=duration_ms,
                request_id=rid,
            )
            raise
        finally:
            rid_var.reset(token)
            structlog.contextvars.clear_contextvars()

        duration_ms = round((perf_counter() - started_at) * 1000, 2)
        response.headers["X-Request-ID"] = rid
        logger.info(
            "request_completed",
            method=request.method,
            path=_resolve_route_path(request),
            status_code=response.status_code,
            duration_ms=duration_ms,
            request_id=rid,
        )
        return response