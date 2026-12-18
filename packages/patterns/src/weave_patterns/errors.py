"""Pattern-stage error types and diagnostic helpers."""

from __future__ import annotations

from weave_domain.diagnostics import Diagnostic, ErrorCode, Severity, Stage


class PatternError(ValueError):
    """Raised when a pattern request cannot produce a valid artifact."""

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


class PatternArtifactError(ValueError):
    """Raised when a PatternArtifact violates its immutable contract."""


def diagnostic(
    code: ErrorCode,
    message: str,
    *,
    stage: Stage = Stage.SEMANTIC,
    expected: tuple[str, ...] = (),
    actual: str | None = None,
) -> Diagnostic:
    return Diagnostic(
        code=code,
        severity=Severity.ERROR,
        message=message,
        stage=stage,
        expected=expected,
        actual=actual,
    )
