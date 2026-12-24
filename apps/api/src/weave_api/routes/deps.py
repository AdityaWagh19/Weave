"""FastAPI route dependencies."""

from __future__ import annotations

from collections.abc import Callable
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy.orm import Session

from weave_api.artifacts import ArtifactService
from weave_api.config import Settings
from weave_api.db.session import get_db_session
from weave_api.errors import ApiError
from weave_api.metrics import Metrics
from weave_api.orchestration import Orchestrator
from weave_api.rate_limit import limit_for_bucket
from weave_api.simulation_manager import SimulationManager

DbSession = Annotated[Session, Depends(get_db_session)]


def get_settings(request: Request) -> Settings:
    return request.app.state.settings


def get_artifacts(request: Request) -> ArtifactService:
    return request.app.state.artifacts


def get_orchestrator(request: Request) -> Orchestrator:
    return request.app.state.orchestrator


def get_manager(request: Request) -> SimulationManager:
    return request.app.state.simulation_manager


def get_metrics(request: Request) -> Metrics:
    return request.app.state.metrics


def make_rate_limit_dependency(bucket: str) -> Callable[[Request], None]:
    def _dependency(request: Request) -> None:
        settings: Settings = request.app.state.settings
        if not settings.rate_limit_enabled:
            return
        client_host = request.client.host if request.client else "local"
        key = f"{bucket}:{client_host}"
        limiter = request.app.state.rate_limiter
        allowed, retry_after = limiter.check(
            key,
            limit_for_bucket(settings, bucket),
            settings.rate_limit_window_seconds,
        )
        if not allowed:
            request.app.state.metrics.inc("rate_limited_total")
            raise ApiError(
                429,
                "RATE_LIMITED",
                "Rate limit exceeded; retry later.",
                stage=bucket,
                details={"retry_after_seconds": round(retry_after, 3)},
                headers={"Retry-After": str(max(1, int(retry_after + 0.999)))},
            )

    return _dependency


nlp_rate_limit = make_rate_limit_dependency("nlp")
simulation_rate_limit = make_rate_limit_dependency("simulation")


def correlation_id_from_request(request: Request) -> str | None:
    from weave_api.context import get_correlation_id

    return get_correlation_id()


__all__ = [
    "DbSession",
    "correlation_id_from_request",
    "get_artifacts",
    "get_manager",
    "get_metrics",
    "get_orchestrator",
    "get_settings",
    "nlp_rate_limit",
    "simulation_rate_limit",
]
