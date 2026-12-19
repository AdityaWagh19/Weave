"""Simulation-stage error types."""

from __future__ import annotations

from weave_domain.diagnostics import Diagnostic, ErrorCode, Severity, Stage
from weave_validation.report import ValidationReport


class SimulationError(ValueError):
    """Base class for simulator contract/config/state failures."""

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

    def to_diagnostic(self, *, stage: Stage = Stage.RUNTIME) -> Diagnostic:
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
            "status": "simulation_error",
            "code": self.code.value,
            "message": self.message,
            "expected": list(self.expected),
            "actual": self.actual,
        }


class SimulationConfigError(SimulationError):
    """Raised when simulator options/configuration are invalid."""

    def __init__(
        self,
        message: str,
        *,
        expected: tuple[str, ...] = (),
        actual: str | None = None,
    ) -> None:
        super().__init__(
            ErrorCode.SIM_INVALID_CONFIG,
            message,
            expected=expected,
            actual=actual,
        )


class SimulationArtifactError(SimulationError):
    """Raised when a draft/artifact/reference is invalid or tampered."""

    def __init__(
        self,
        message: str,
        *,
        code: ErrorCode = ErrorCode.SIM_INVALID_ARTIFACT,
        expected: tuple[str, ...] = (),
        actual: str | None = None,
    ) -> None:
        super().__init__(code, message, expected=expected, actual=actual)


class SimulationStateError(SimulationError):
    """Raised when a LoomState violates its immutable schema."""

    def __init__(self, message: str) -> None:
        super().__init__(ErrorCode.SIM_INVALID_STATE, message)


class SimulationEventError(SimulationError):
    """Raised when a SimulationEvent violates its immutable schema."""

    def __init__(self, message: str) -> None:
        super().__init__(ErrorCode.SIM_INVALID_EVENT, message)


class SimulationCommandError(SimulationError):
    """Raised when a command argument violates configuration bounds."""

    def __init__(
        self,
        message: str,
        *,
        expected: tuple[str, ...] = (),
        actual: str | None = None,
    ) -> None:
        super().__init__(
            ErrorCode.SIM_INVALID_CONFIG,
            message,
            expected=expected,
            actual=actual,
        )


class SimulationVerificationError(SimulationError):
    """Raised when a simulation result fails simulation-scope verification."""

    def __init__(self, message: str, *, report: ValidationReport | None = None) -> None:
        super().__init__(ErrorCode.SIM_VERIFICATION_FAILED, message)
        self.report = report


__all__ = [
    "SimulationArtifactError",
    "SimulationCommandError",
    "SimulationConfigError",
    "SimulationError",
    "SimulationEventError",
    "SimulationStateError",
    "SimulationVerificationError",
]
