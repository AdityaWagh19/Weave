"""Health, readiness and lightweight metrics endpoints."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from weave_api import __version__
from weave_api.context import get_correlation_id
from weave_api.errors import error_envelope
from weave_api.routes.deps import get_metrics, get_settings

router = APIRouter(tags=["health"])


@router.get("/health")
def health(request: Request) -> dict[str, Any]:
    settings = request.app.state.settings
    return {
        "status": "ok",
        "service": "weave-api",
        "version": __version__,
        "environment": settings.environment,
        "correlation_id": get_correlation_id(),
    }


@router.get("/ready")
def ready(request: Request) -> JSONResponse:
    database = request.app.state.db
    artifacts = request.app.state.artifacts
    settings = request.app.state.settings
    db_ok = database.health_check()
    store = artifacts.store
    store_ok = bool(getattr(store, "check_writable", lambda: True)())
    checks = {
        "database": "ok" if db_ok else "unavailable",
        "artifact_store": "ok" if store_ok else "unavailable",
    }
    correlation_id = get_correlation_id() or "unknown"
    if db_ok and store_ok:
        return JSONResponse(
            {
                "status": "ok",
                "checks": checks,
                "version": __version__,
                "environment": settings.environment,
                "correlation_id": correlation_id,
            }
        )
    code = "DEPENDENCY_UNAVAILABLE"
    if not db_ok:
        code = "DEPENDENCY_DATABASE"
    elif not store_ok:
        code = "DEPENDENCY_ARTIFACT_STORE"
    body: dict[str, Any] = {
        "status": "unavailable",
        "checks": checks,
        "correlation_id": correlation_id,
        "error": error_envelope(
            code,
            "A required dependency is unavailable.",
            stage="readiness",
            details={"checks": checks},
            correlation_id=correlation_id,
        )["error"],
    }
    return JSONResponse(body, status_code=503)


@router.get("/metrics")
def metrics(request: Request) -> dict[str, Any]:
    snapshot = get_metrics(request).snapshot()
    snapshot["service"] = "weave-api"
    snapshot["version"] = __version__
    snapshot["settings"] = {
        "rate_limit_enabled": get_settings(request).rate_limit_enabled,
        "rate_limit_requests": get_settings(request).rate_limit_requests,
        "max_prompt_chars": get_settings(request).max_prompt_chars,
    }
    return snapshot


__all__ = ["router"]
