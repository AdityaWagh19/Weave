"""Deterministic creative-design error types."""

from __future__ import annotations

from collections.abc import Mapping
from types import MappingProxyType


class DesignError(ValueError):
    """Base error for the deterministic creative design layer."""

    def __init__(
        self,
        code: str,
        message: str,
        *,
        details: Mapping[str, object] | None = None,
    ) -> None:
        super().__init__(message)
        if not isinstance(code, str) or not code:
            raise ValueError("design error code must be a non-empty string")
        if not isinstance(message, str) or not message:
            raise ValueError("design error message must be a non-empty string")
        self.code = code
        self.message = message
        self.details: Mapping[str, object] = MappingProxyType(dict(details or {}))

    def to_document(self) -> dict[str, object]:
        return {
            "status": "error",
            "code": self.code,
            "message": self.message,
            "details": dict(self.details),
        }


class LoweringError(DesignError):
    """Raised when creative intent cannot be lowered at all."""


class PreviewError(DesignError):
    """Raised when a design preview cannot be built."""


class SessionError(DesignError):
    """Raised when a DesignSession transition is invalid."""


__all__ = [
    "DesignError",
    "LoweringError",
    "PreviewError",
    "SessionError",
]
