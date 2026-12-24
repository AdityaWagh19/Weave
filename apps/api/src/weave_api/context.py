"""Request correlation ID context shared by middleware, errors and logs."""

from __future__ import annotations

from contextvars import ContextVar

correlation_id_var: ContextVar[str | None] = ContextVar(
    "weave_correlation_id", default=None
)


def get_correlation_id() -> str | None:
    return correlation_id_var.get()


def set_correlation_id(value: str | None) -> None:
    correlation_id_var.set(value)


__all__ = ["correlation_id_var", "get_correlation_id", "set_correlation_id"]
