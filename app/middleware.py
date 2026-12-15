import uuid
from starlette.middleware.base import BaseHTTPMiddleware
from fastapi import Request


class RequestIdMiddleware(BaseHTTPMiddleware):

    async def dispatch(self, request: Request, call_next):
        rid = request.headers.get("X-Request-ID") or uuid.uuid4().hex[:12]
        request.state.case_id = rid
        request.state.case_uri = f"/cases/{rid}"
        response = await call_next(request)
        response.headers["X-Request-ID"] = rid
        return response