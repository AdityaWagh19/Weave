"""Application configuration for the WEAVE R1 API.

R1 deployment baseline (D-14): single-user, local/trusted-network deployment,
one API worker, no user accounts. The service MUST bind to localhost or a
trusted interface; exposing it to an untrusted network requires authentication
and per-project authorization first.

All configuration comes from environment variables (or explicit Settings
passed by tests). No secrets are stored in source or logs.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field, replace
from pathlib import Path

DEFAULT_CORS_ORIGINS: tuple[str, ...] = (
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "http://localhost:3000",
    "http://127.0.0.1:3000",
)


def _env_bool(name: str, default: bool) -> bool:
    raw = os.environ.get(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def _env_int(name: str, default: int) -> int:
    raw = os.environ.get(name)
    if raw is None or not raw.strip():
        return default
    try:
        value = int(raw)
    except ValueError:
        return default
    return value if value >= 0 else default


def _env_float(name: str, default: float) -> float:
    raw = os.environ.get(name)
    if raw is None or not raw.strip():
        return default
    try:
        value = float(raw)
    except ValueError:
        return default
    return value if value > 0 else default


def _env_list(name: str, default: tuple[str, ...]) -> tuple[str, ...]:
    raw = os.environ.get(name)
    if raw is None:
        return default
    items = tuple(item.strip() for item in raw.split(",") if item.strip())
    return items or default


@dataclass(frozen=True, slots=True)
class Settings:
    """Immutable runtime settings for the API process."""

    database_url: str = "sqlite:///./artifacts/weave.db"
    artifact_root: Path = Path("./artifacts/store")
    environment: str = "development"
    api_host: str = "127.0.0.1"
    api_port: int = 8000
    auto_create_schema: bool = True

    cors_origins: tuple[str, ...] = DEFAULT_CORS_ORIGINS

    # Request/input bounds (applied before and alongside core validation).
    max_body_bytes: int = 1_000_000
    max_prompt_chars: int = 4000
    max_dsl_chars: int = 100_000
    max_string_chars: int = 4096
    max_list_items: int = 512
    max_matrix_dimension: int = 256
    max_matrix_cells: int = 65536
    max_events_per_query: int = 5000
    max_events_per_simulation: int = 20_000
    max_fast_forward_picks: int = 4096
    max_operations_list: int = 100

    # Simple in-memory per-client sliding-window rate limiter.
    rate_limit_enabled: bool = True
    rate_limit_requests: int = 10_000
    rate_limit_window_seconds: float = 60.0
    rate_limit_nlp_requests: int | None = None
    rate_limit_simulation_requests: int | None = None

    # WebSocket / simulation streaming behavior.
    ws_heartbeat_seconds: float = 15.0
    ws_poll_seconds: float = 0.05
    ws_idle_timeout_seconds: float | None = None

    # Observability.
    log_level: str = "INFO"
    log_json: bool = True

    # Runtime storage/backup locals (kept out of API responses).
    extra: dict[str, str] = field(default_factory=dict)

    @property
    def is_sqlite(self) -> bool:
        return self.database_url.startswith("sqlite")

    def with_overrides(self, **kwargs: object) -> Settings:
        return replace(self, **kwargs)  # type: ignore[arg-type]

    @classmethod
    def from_env(cls) -> Settings:
        database_url = (
            os.environ.get("WEAVE_DATABASE_URL")
            or os.environ.get("DATABASE_URL")
            or "sqlite:///./artifacts/weave.db"
        )
        raw_root = os.environ.get("WEAVE_ARTIFACT_ROOT") or "./artifacts/store"
        artifact_root = Path(raw_root)
        nlp_limit_raw = os.environ.get("WEAVE_RATE_LIMIT_NLP")
        sim_limit_raw = os.environ.get("WEAVE_RATE_LIMIT_SIMULATION")
        nlp_limit = (
            int(nlp_limit_raw)
            if nlp_limit_raw and nlp_limit_raw.strip().isdigit()
            else None
        )
        sim_limit = (
            int(sim_limit_raw)
            if sim_limit_raw and sim_limit_raw.strip().isdigit()
            else None
        )
        heartbeat = _env_float("WEAVE_WS_HEARTBEAT_SECONDS", 15.0)
        idle_raw = os.environ.get("WEAVE_WS_IDLE_TIMEOUT_SECONDS")
        idle_timeout: float | None = None
        if idle_raw and idle_raw.strip():
            try:
                parsed_idle = float(idle_raw)
                if parsed_idle > 0:
                    idle_timeout = parsed_idle
            except ValueError:
                idle_timeout = None
        return cls(
            database_url=database_url,
            artifact_root=artifact_root,
            environment=os.environ.get("WEAVE_ENV", "development"),
            api_host=os.environ.get("WEAVE_API_HOST", "127.0.0.1"),
            api_port=_env_int("WEAVE_API_PORT", 8000),
            auto_create_schema=_env_bool("WEAVE_AUTO_CREATE_SCHEMA", True),
            cors_origins=_env_list("WEAVE_CORS_ORIGINS", DEFAULT_CORS_ORIGINS),
            max_body_bytes=_env_int("WEAVE_MAX_BODY_BYTES", 1_000_000),
            max_prompt_chars=_env_int("WEAVE_MAX_PROMPT_CHARS", 4000),
            max_dsl_chars=_env_int("WEAVE_MAX_DSL_CHARS", 100_000),
            max_string_chars=_env_int("WEAVE_MAX_STRING_CHARS", 4096),
            max_list_items=_env_int("WEAVE_MAX_LIST_ITEMS", 512),
            max_matrix_dimension=_env_int("WEAVE_MAX_MATRIX_DIMENSION", 256),
            max_matrix_cells=_env_int("WEAVE_MAX_MATRIX_CELLS", 65536),
            max_events_per_query=_env_int("WEAVE_MAX_EVENTS_PER_QUERY", 5000),
            max_events_per_simulation=_env_int(
                "WEAVE_MAX_EVENTS_PER_SIMULATION", 20_000
            ),
            max_fast_forward_picks=_env_int("WEAVE_MAX_FAST_FORWARD_PICKS", 4096),
            rate_limit_enabled=_env_bool("WEAVE_RATE_LIMIT_ENABLED", True),
            rate_limit_requests=_env_int("WEAVE_RATE_LIMIT_REQUESTS", 10_000),
            rate_limit_window_seconds=_env_float(
                "WEAVE_RATE_LIMIT_WINDOW_SECONDS", 60.0
            ),
            rate_limit_nlp_requests=nlp_limit,
            rate_limit_simulation_requests=sim_limit,
            ws_heartbeat_seconds=heartbeat,
            ws_poll_seconds=_env_float("WEAVE_WS_POLL_SECONDS", 0.05),
            ws_idle_timeout_seconds=idle_timeout,
            log_level=os.environ.get("WEAVE_LOG_LEVEL", "INFO"),
            log_json=_env_bool("WEAVE_LOG_JSON", True),
        )


__all__ = ["DEFAULT_CORS_ORIGINS", "Settings"]
