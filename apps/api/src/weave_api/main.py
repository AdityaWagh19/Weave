"""FastAPI application factory for the WEAVE R1 API."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from weave_api import __version__
from weave_api.artifacts import ArtifactService, FilesystemArtifactStore
from weave_api.config import Settings
from weave_api.db.session import create_database
from weave_api.errors import register_exception_handlers
from weave_api.logging_config import configure_logging
from weave_api.metrics import Metrics
from weave_api.middleware import RequestContextMiddleware
from weave_api.orchestration import Orchestrator
from weave_api.rate_limit import SlidingWindowRateLimiter
from weave_api.routes import artifacts as artifacts_routes
from weave_api.routes import designs as designs_routes
from weave_api.routes import health as health_routes
from weave_api.routes import manual as manual_routes
from weave_api.routes import operations as operations_routes
from weave_api.routes import simulations as simulations_routes
from weave_api.routes.health import health, metrics, ready
from weave_api.simulation_manager import SimulationManager

logger = logging.getLogger("weave_api.main")

API_PREFIX = "/api/v1"


def create_app(settings: Settings | None = None) -> FastAPI:
    effective_settings = settings or Settings.from_env()
    configure_logging(effective_settings)

    database = create_database(
        effective_settings, create_schema=effective_settings.auto_create_schema
    )
    store = FilesystemArtifactStore(effective_settings.artifact_root)
    artifacts = ArtifactService(store)
    metrics_registry = Metrics()
    limiter = SlidingWindowRateLimiter()
    manager = SimulationManager(effective_settings, database, artifacts)
    orchestrator = Orchestrator(
        effective_settings, artifacts, manager, metrics=metrics_registry
    )

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> Any:
        try:
            interrupted = manager.recover_interrupted_runs()
            if interrupted:
                logger.info(
                    "recovered_interrupted_simulations",
                    extra={"stage": "startup", "count": interrupted},
                )
        except Exception as error:  # pragma: no cover - defensive startup
            logger.error(
                "startup_recovery_failed",
                extra={"stage": "startup", "error_type": type(error).__name__},
            )
        yield
        database.dispose()

    app = FastAPI(
        title="WEAVE API",
        description=(
            "WEAVE R1 deterministic design compiler, draft/simulation pipeline, "
            "persisted versioned artifacts and exports. Local/trusted single-user "
            "boundary by default (D-14)."
        ),
        version=__version__,
        lifespan=lifespan,
    )
    app.state.settings = effective_settings
    app.state.db = database
    app.state.artifact_store = store
    app.state.artifacts = artifacts
    app.state.metrics = metrics_registry
    app.state.rate_limiter = limiter
    app.state.simulation_manager = manager
    app.state.orchestrator = orchestrator

    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(effective_settings.cors_origins),
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=[
            "X-Request-ID",
            "X-Correlation-ID",
            "Content-Disposition",
            "X-Artifact-Hash",
            "X-Weave-Export-Format",
            "X-Weave-Version-Id",
        ],
    )
    app.add_middleware(
        RequestContextMiddleware,
        max_body_bytes=effective_settings.max_body_bytes,
        metrics=metrics_registry,
    )
    register_exception_handlers(app)

    app.include_router(health_routes.router, prefix=API_PREFIX)
    app.include_router(designs_routes.router, prefix=API_PREFIX)
    app.include_router(manual_routes.router, prefix=API_PREFIX)
    app.include_router(simulations_routes.router, prefix=API_PREFIX)
    app.include_router(artifacts_routes.router, prefix=API_PREFIX)
    app.include_router(operations_routes.router, prefix=API_PREFIX)

    # Convenience unversioned aliases for local probes/ops.
    app.add_api_route("/health", health, methods=["GET"], include_in_schema=False)
    app.add_api_route("/ready", ready, methods=["GET"], include_in_schema=False)
    app.add_api_route("/metrics", metrics, methods=["GET"], include_in_schema=False)
    return app


app = create_app()


__all__ = ["API_PREFIX", "app", "create_app"]
