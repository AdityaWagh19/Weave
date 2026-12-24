"""Structured API errors and the stable JSON error envelope.

Envelope (architecture §6.1 / workflows §7):

    {"error": {"code", "message", "stage", "details", "findings",
               "correlation_id"}}

No stack traces, filesystem paths, secrets or raw prompts are ever included in
responses.
"""

from __future__ import annotations

import logging
from collections.abc import Mapping, Sequence
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from weave_api.context import get_correlation_id

logger = logging.getLogger("weave_api.errors")


class ApiError(Exception):
    """Controlled API error mapped to the stable error envelope."""

    def __init__(
        self,
        status_code: int,
        code: str,
        message: str,
        *,
        stage: str = "api",
        details: Mapping[str, Any] | None = None,
        findings: Sequence[Mapping[str, Any]] | None = None,
        headers: Mapping[str, str] | None = None,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message
        self.stage = stage
        self.details = dict(details) if details else {}
        self.findings = [dict(item) for item in findings] if findings else []
        self.headers = dict(headers) if headers else {}

    def to_envelope(self, correlation_id: str) -> dict[str, Any]:
        return {
            "error": {
                "code": self.code,
                "message": self.message,
                "stage": self.stage,
                "details": self.details,
                "findings": self.findings,
                "correlation_id": correlation_id,
            }
        }


def _correlation(request: Request | None = None) -> str:
    from_context = get_correlation_id()
    if from_context:
        return from_context
    if request is not None:
        state = getattr(request, "state", None)
        state_id = getattr(state, "correlation_id", None) if state is not None else None
        if isinstance(state_id, str) and state_id:
            return state_id
        header = request.headers.get("x-request-id")
        if header:
            return header[:128]
    return "unknown"


def error_envelope(
    code: str,
    message: str,
    *,
    stage: str = "api",
    details: Mapping[str, Any] | None = None,
    findings: Sequence[Mapping[str, Any]] | None = None,
    correlation_id: str | None = None,
) -> dict[str, Any]:
    return {
        "error": {
            "code": code,
            "message": message,
            "stage": stage,
            "details": dict(details) if details else {},
            "findings": [dict(item) for item in findings] if findings else [],
            "correlation_id": correlation_id or get_correlation_id() or "unknown",
        }
    }


def _json_error(
    status_code: int,
    envelope: Mapping[str, Any],
    *,
    correlation_id: str,
    headers: Mapping[str, str] | None = None,
) -> JSONResponse:
    response_headers = {"X-Request-ID": correlation_id, "X-Correlation-ID": correlation_id}
    if headers:
        response_headers.update(headers)
    return JSONResponse(
        status_code=status_code, content=envelope, headers=response_headers
    )


def register_exception_handlers(app: FastAPI) -> None:
    """Install the structured error handlers for HTTP and validation errors."""

    @app.exception_handler(ApiError)
    async def _api_error_handler(request: Request, exc: ApiError) -> JSONResponse:
        correlation_id = _correlation(request)
        return _json_error(
            exc.status_code,
            exc.to_envelope(correlation_id),
            correlation_id=correlation_id,
            headers=exc.headers,
        )

    @app.exception_handler(RequestValidationError)
    async def _validation_error_handler(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        correlation_id = _correlation(request)
        # Redact raw input values (they may contain user prompts) from details.
        errors: list[dict[str, Any]] = []
        for item in exc.errors():
            loc = ".".join(str(part) for part in item.get("loc", ()))
            errors.append(
                {
                    "location": loc,
                    "message": str(item.get("msg", "invalid value")),
                    "type": str(item.get("type", "value_error")),
                }
            )
        details: dict[str, Any] = {"errors": errors}
        body = exc.body if isinstance(exc.body, Mapping) else None
        if body is None and isinstance(exc.body, (str, bytes)):
            details["body"] = "malformed JSON or unsupported content type"
        envelope = error_envelope(
            "REQUEST_INVALID",
            "Request validation failed.",
            stage="request",
            details=details,
            correlation_id=correlation_id,
        )
        return _json_error(400, envelope, correlation_id=correlation_id)

    @app.exception_handler(StarletteHTTPException)
    async def _http_exception_handler(
        request: Request, exc: StarletteHTTPException
    ) -> JSONResponse:
        correlation_id = _correlation(request)
        status_code = int(exc.status_code)
        if status_code == 404:
            code = "NOT_FOUND"
            message = "Resource not found."
        elif status_code == 405:
            code = "METHOD_NOT_ALLOWED"
            message = "Method not allowed for this resource."
        elif status_code == 413:
            code = "REQUEST_TOO_LARGE"
            message = "Request body exceeds the configured limit."
        elif status_code < 500:
            code = "REQUEST_INVALID"
            message = str(exc.detail) if exc.detail else "Request failed."
        else:
            code = "INTERNAL_ERROR"
            message = "Internal server error."
        envelope = error_envelope(
            code, message, stage="request", correlation_id=correlation_id
        )
        headers = dict(getattr(exc, "headers", None) or {})
        return _json_error(
            status_code, envelope, correlation_id=correlation_id, headers=headers
        )

    @app.exception_handler(Exception)
    async def _unhandled_exception_handler(
        request: Request, exc: Exception
    ) -> JSONResponse:
        correlation_id = _correlation(request)
        # Structured log with exception type only; no stack trace or prompt data
        # in the API response and no raw request data in logs.
        logger.error(
            "unhandled_api_error",
            extra={
                "correlation_id": correlation_id,
                "stage": "internal",
                "error_type": type(exc).__name__,
                "method": request.method,
                "path": request.url.path,
            },
            exc_info=logger.isEnabledFor(logging.DEBUG),
        )
        envelope = error_envelope(
            "INTERNAL_ERROR",
            "Internal server error.",
            stage="internal",
            details={},
            correlation_id=correlation_id,
        )
        return _json_error(500, envelope, correlation_id=correlation_id)

    from sqlalchemy.exc import OperationalError, SQLAlchemyError

    from weave_api.artifacts import (
        ArtifactCorruptError,
        ArtifactNotFoundError,
        ArtifactReferencedError,
        ArtifactStoreUnavailableError,
    )

    @app.exception_handler(ArtifactNotFoundError)
    async def _artifact_not_found_handler(
        request: Request, exc: ArtifactNotFoundError
    ) -> JSONResponse:
        correlation_id = _correlation(request)
        return _json_error(
            404,
            error_envelope(
                "NOT_FOUND",
                "Artifact not found.",
                stage="artifact",
                correlation_id=correlation_id,
            ),
            correlation_id=correlation_id,
        )

    @app.exception_handler(ArtifactCorruptError)
    async def _artifact_corrupt_handler(
        request: Request, exc: ArtifactCorruptError
    ) -> JSONResponse:
        correlation_id = _correlation(request)
        logger.error(
            "artifact_integrity_error",
            extra={"correlation_id": correlation_id, "stage": "artifact"},
        )
        return _json_error(
            500,
            error_envelope(
                "ARTIFACT_INTEGRITY_ERROR",
                "Artifact integrity check failed; refusing to load corrupt data.",
                stage="artifact",
                correlation_id=correlation_id,
            ),
            correlation_id=correlation_id,
        )

    @app.exception_handler(ArtifactReferencedError)
    async def _artifact_referenced_handler(
        request: Request, exc: ArtifactReferencedError
    ) -> JSONResponse:
        correlation_id = _correlation(request)
        return _json_error(
            409,
            error_envelope(
                "STATE_CONFLICT",
                "Artifact is still referenced and cannot be deleted.",
                stage="artifact",
                correlation_id=correlation_id,
            ),
            correlation_id=correlation_id,
        )

    @app.exception_handler(ArtifactStoreUnavailableError)
    async def _artifact_unavailable_handler(
        request: Request, exc: ArtifactStoreUnavailableError
    ) -> JSONResponse:
        correlation_id = _correlation(request)
        return _json_error(
            503,
            error_envelope(
                "DEPENDENCY_ARTIFACT_STORE",
                "Artifact store is unavailable.",
                stage="artifact",
                correlation_id=correlation_id,
            ),
            correlation_id=correlation_id,
        )

    @app.exception_handler(OperationalError)
    async def _database_operational_handler(
        request: Request, exc: OperationalError
    ) -> JSONResponse:
        correlation_id = _correlation(request)
        logger.error(
            "database_unavailable",
            extra={"correlation_id": correlation_id, "stage": "database"},
        )
        return _json_error(
            503,
            error_envelope(
                "DEPENDENCY_DATABASE",
                "Database is unavailable.",
                stage="database",
                correlation_id=correlation_id,
            ),
            correlation_id=correlation_id,
        )

    @app.exception_handler(SQLAlchemyError)
    async def _database_error_handler(
        request: Request, exc: SQLAlchemyError
    ) -> JSONResponse:
        correlation_id = _correlation(request)
        logger.error(
            "database_error",
            extra={
                "correlation_id": correlation_id,
                "stage": "database",
                "error_type": type(exc).__name__,
            },
        )
        return _json_error(
            500,
            error_envelope(
                "INTERNAL_DATABASE_ERROR",
                "Internal server error.",
                stage="database",
                correlation_id=correlation_id,
            ),
            correlation_id=correlation_id,
        )


__all__ = [
    "ApiError",
    "error_envelope",
    "register_exception_handlers",
]
