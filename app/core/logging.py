from contextvars import ContextVar
import logging
import sys
from typing import Any

import structlog

rid_var: ContextVar[str] = ContextVar("rid", default="-")

HIDE_KEYS = {
    "password",
    "token",
    "access_token",
    "refresh_token",
    "authorization",
    "card_number",
    "secret",
    "api_key",
}


def censor_sensitive_data(
    logger: Any, method_name: str, event_dict: dict[str, Any]
) -> dict[str, Any]:
    def _sanitize(obj: Any) -> Any:
        if isinstance(obj, dict):
            return {
                k: ("***" if str(k).lower() in HIDE_KEYS else _sanitize(v))
                for k, v in obj.items()
            }
        if isinstance(obj, list):
            return [_sanitize(item) for item in obj]
        return obj

    sanitized = _sanitize(event_dict)
    event_dict.clear()
    event_dict.update(sanitized)
    return event_dict


def inject_request_id(
    logger: Any, method_name: str, event_dict: dict[str, Any]
) -> dict[str, Any]:
    event_dict.setdefault("request_id", rid_var.get("-"))
    return event_dict


def configure_logging(log_level: str = "INFO") -> None:
    level_num = getattr(logging, log_level.upper(), logging.INFO)

    logging.basicConfig(
        format="%(message)s",
        stream=sys.stdout,
        level=level_num,
    )

    structlog.configure(
        processors=[
            censor_sensitive_data,
            inject_request_id,
            structlog.stdlib.add_log_level,
            structlog.processors.TimeStamper(fmt="iso", utc=True),
            structlog.processors.format_exc_info,
            structlog.processors.JSONRenderer(),
        ],
        wrapper_class=structlog.make_filtering_bound_logger(level_num),
        context_class=dict,
        logger_factory=structlog.PrintLoggerFactory(file=sys.stdout),
        cache_logger_on_first_use=True,
    )


logger = structlog.get_logger()