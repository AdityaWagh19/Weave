"""Structured JSON logging with correlation IDs and prompt redaction policy.

API logs record metadata only: method, route template/path, status, duration,
correlation ID, stage, artifact hashes and error codes. Request/response bodies
(including user prompts), credentials and environment secrets are never logged.
"""

from __future__ import annotations

import json
import logging
import sys
from datetime import UTC, datetime
from typing import Any

from weave_api.config import Settings
from weave_api.context import get_correlation_id

_RESERVED = frozenset(
    {
        "name",
        "msg",
        "args",
        "levelname",
        "levelno",
        "pathname",
        "filename",
        "module",
        "exc_info",
        "exc_text",
        "stack_info",
        "lineno",
        "funcName",
        "created",
        "msecs",
        "relativeCreated",
        "thread",
        "threadName",
        "processName",
        "process",
        "message",
        "taskName",
    }
)


class JsonLogFormatter(logging.Formatter):
    """Minimal deterministic JSON log line formatter."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "timestamp": datetime.fromtimestamp(record.created, tz=UTC)
            .isoformat()
            .replace("+00:00", "Z"),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        correlation_id = getattr(record, "correlation_id", None) or get_correlation_id()
        if correlation_id:
            payload["correlation_id"] = correlation_id
        for key, value in record.__dict__.items():
            if key in _RESERVED or key.startswith("_"):
                continue
            if key in {"correlation_id"}:
                continue
            if (
                isinstance(value, (str, int, float, bool))
                or value is None
                or key in {"details", "findings", "counters"}
            ):
                payload[key] = value
        if record.exc_info:
            # Keep exception class names in structured logs; avoid dumping
            # arbitrary exception messages that may embed user input.
            exc_type = record.exc_info[0]
            if exc_type is not None:
                payload["exception_type"] = exc_type.__name__
        return json.dumps(payload, sort_keys=True, default=str)


def configure_logging(settings: Settings) -> None:
    """Configure the package logger without clobbering pytest capture."""

    logger = logging.getLogger("weave_api")
    logger.setLevel(getattr(logging, settings.log_level.upper(), logging.INFO))
    logger.propagate = True
    formatter: logging.Formatter
    if settings.log_json:
        formatter = JsonLogFormatter()
    else:
        formatter = logging.Formatter(
            "%(asctime)s %(levelname)s %(name)s correlation_id=%(correlation_id)s %(message)s"
        )
    # Replace only handlers installed by this function to remain idempotent.
    existing = [h for h in logger.handlers if getattr(h, "_weave_handler", False)]
    for handler in existing:
        logger.removeHandler(handler)
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(formatter)
    handler._weave_handler = True  # type: ignore[attr-defined]
    logger.addHandler(handler)


__all__ = ["JsonLogFormatter", "configure_logging"]
