"""Validation-stage error types."""

from __future__ import annotations


class ValidationError(ValueError):
    """Base class for validation-stage contract failures."""


class ValidationConfigError(ValidationError):
    """Raised when validation constraints/options cannot be interpreted."""


class ValidationReportError(ValidationError):
    """Raised when a ValidationReport violates its immutable contract."""
