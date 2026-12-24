"""ASGI middleware: correlation IDs, body-size guard, structured request logs."""

from __future__ import annotations

import json
import logging
import re
import time
import uuid

from starlette.types import ASGIApp, Message, Receive, Scope, Send

from weave_api.context import correlation_id_var
from weave_api.metrics import Metrics

logger = logging.getLogger("weave_api.request")
_REQUEST_ID_RE = re.compile(r"^[A-Za-z0-9._:-]{1,128}$")


def _new_correlation_id() -> str:
    return "req_" + uuid.uuid4().hex


class RequestContextMiddleware:
    """Pure ASGI middleware so WebSockets and streaming responses work too."""

    def __init__(
        self,
        app: ASGIApp,
        *,
        max_body_bytes: int,
        metrics: Metrics,
    ) -> None:
        self.app = app
        self.max_body_bytes = max_body_bytes
        self.metrics = metrics

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] not in {"http", "websocket"}:
            await self.app(scope, receive, send)
            return

        incoming_id: str | None = None
        for name, value in scope.get("headers", []):
            if name.lower() == b"x-request-id":
                try:
                    decoded = value.decode("latin-1").strip()
                except Exception:
                    decoded = ""
                if _REQUEST_ID_RE.fullmatch(decoded):
                    incoming_id = decoded
                break
        correlation_id = incoming_id or _new_correlation_id()
        token = correlation_id_var.set(correlation_id)
        state = scope.setdefault("state", {})
        if isinstance(state, dict):
            state["correlation_id"] = correlation_id

        if scope["type"] == "websocket":
            try:
                await self.app(scope, receive, send)
            finally:
                correlation_id_var.reset(token)
            return

        # Body-size precheck from Content-Length. Field/matrix bounds are
        # additionally enforced by Pydantic models and artifact validators.
        headers = {k.lower(): v for k, v in scope.get("headers", [])}
        raw_length = headers.get(b"content-length")
        if raw_length is not None:
            try:
                content_length = int(raw_length.decode("latin-1"))
            except (ValueError, UnicodeDecodeError):
                content_length = 0
            if content_length > self.max_body_bytes:
                body = json.dumps(
                    {
                        "error": {
                            "code": "REQUEST_TOO_LARGE",
                            "message": "Request body exceeds the configured limit.",
                            "stage": "request",
                            "details": {"max_body_bytes": self.max_body_bytes},
                            "findings": [],
                            "correlation_id": correlation_id,
                        }
                    }
                ).encode("utf-8")
                await send(
                    {
                        "type": "http.response.start",
                        "status": 413,
                        "headers": [
                            (b"content-type", b"application/json"),
                            (b"content-length", str(len(body)).encode("ascii")),
                            (b"x-request-id", correlation_id.encode("latin-1")),
                            (b"x-correlation-id", correlation_id.encode("latin-1")),
                        ],
                    }
                )
                await send({"type": "http.response.body", "body": body})
                self.metrics.inc("requests_total")
                self.metrics.status_code(413)
                correlation_id_var.reset(token)
                return

        started = time.perf_counter()
        status_code = 500
        response_started = False

        async def send_wrapper(message: Message) -> None:
            nonlocal status_code, response_started
            if message["type"] == "http.response.start":
                response_started = True
                status_code = int(message["status"])
                raw_headers = list(message.get("headers", []))
                existing = {key.lower() for key, _ in raw_headers}
                if b"x-request-id" not in existing:
                    raw_headers.append((b"x-request-id", correlation_id.encode("latin-1")))
                if b"x-correlation-id" not in existing:
                    raw_headers.append(
                        (b"x-correlation-id", correlation_id.encode("latin-1"))
                    )
                message = {**message, "headers": raw_headers}
            await send(message)

        try:
            await self.app(scope, receive, send_wrapper)
        except Exception:
            # If headers were already sent, re-raise so Starlette can terminate
            # the connection; otherwise let the error handler produce the JSON
            # envelope. Log metadata only (never request bodies/prompts).
            logger.error(
                "request_unhandled_exception",
                extra={
                    "correlation_id": correlation_id,
                    "method": scope.get("method"),
                    "path": scope.get("path"),
                },
                exc_info=False,
            )
            raise
        finally:
            duration_ms = round((time.perf_counter() - started) * 1000.0, 3)
            self.metrics.inc("requests_total")
            if response_started:
                self.metrics.status_code(status_code)
                if status_code >= 500:
                    self.metrics.inc("errors_total")
                elif status_code >= 400:
                    self.metrics.inc("client_errors_total")
            logger.info(
                "http_request",
                extra={
                    "correlation_id": correlation_id,
                    "method": scope.get("method"),
                    "path": scope.get("path"),
                    "route": scope.get("route", {}).path
                    if hasattr(scope.get("route"), "path")
                    else scope.get("path"),
                    "status_code": status_code,
                    "duration_ms": duration_ms,
                },
            )
            correlation_id_var.reset(token)


__all__ = ["RequestContextMiddleware"]
