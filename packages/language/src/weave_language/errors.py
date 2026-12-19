"""Language-gateway error and diagnostic types (P6)."""

from __future__ import annotations

from weave_domain.diagnostics import Diagnostic, ErrorCode, Severity, Stage


class LanguageError(ValueError):
    """Base class for deterministic P6 language-stage contract failures."""

    def __init__(
        self,
        code: ErrorCode,
        message: str,
        *,
        expected: tuple[str, ...] = (),
        actual: str | None = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.expected = expected
        self.actual = actual

    def to_diagnostic(self, *, stage: Stage = Stage.SEMANTIC) -> Diagnostic:
        return Diagnostic(
            code=self.code,
            severity=Severity.ERROR,
            message=self.message,
            stage=stage,
            expected=self.expected,
            actual=self.actual,
        )

    def to_document(self) -> dict[str, object]:
        return {
            "status": "error",
            "code": self.code.value,
            "message": self.message,
            "expected": list(self.expected),
            "actual": self.actual,
        }


class DesignSpecError(LanguageError):
    """Raised when a DesignSpec document violates its versioned contract."""

    def __init__(self, message: str, *, actual: str | None = None) -> None:
        super().__init__(ErrorCode.NLP_SCHEMA_INVALID, message, actual=actual)


class EmitterError(LanguageError):
    """Raised when a DesignSpec is not emittable into canonical DSL."""

    def __init__(
        self,
        message: str,
        *,
        expected: tuple[str, ...] = (),
        actual: str | None = None,
    ) -> None:
        super().__init__(
            ErrorCode.NLP_DSL_INVALID,
            message,
            expected=expected,
            actual=actual,
        )


class AdapterError(LanguageError):
    """Raised when a model/adapter fails or cannot be used."""

    def __init__(
        self,
        message: str,
        *,
        code: ErrorCode = ErrorCode.NLP_PROVIDER_UNAVAILABLE,
        expected: tuple[str, ...] = (),
        actual: str | None = None,
    ) -> None:
        super().__init__(code, message, expected=expected, actual=actual)


class AdapterTimeoutError(AdapterError):
    """Raised when an adapter call exceeds its configured timeout."""

    def __init__(self, message: str) -> None:
        super().__init__(message, code=ErrorCode.NLP_MODEL_TIMEOUT)


class GatewayError(LanguageError):
    """Raised for invalid gateway input/options/config."""

    def __init__(
        self,
        message: str,
        *,
        code: ErrorCode = ErrorCode.NLP_INVALID_INPUT,
        expected: tuple[str, ...] = (),
        actual: str | None = None,
    ) -> None:
        super().__init__(code, message, expected=expected, actual=actual)


__all__ = [
    "AdapterError",
    "AdapterTimeoutError",
    "DesignSpecError",
    "EmitterError",
    "GatewayError",
    "LanguageError",
]
