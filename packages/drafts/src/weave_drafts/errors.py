"""Draft-stage error types and capability diagnostics."""

from __future__ import annotations

from collections.abc import Mapping

from weave_domain.diagnostics import Diagnostic, ErrorCode, Severity, Stage
from weave_patterns.artifact import Frozen, freeze_data, thaw_data
from weave_validation.report import ValidationReport


class DraftError(ValueError):
    """Base class for draft/profile contract failures."""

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


class DraftArtifactError(DraftError):
    """Raised when a DraftArtifact violates its immutable contract."""

    def __init__(self, message: str) -> None:
        super().__init__(ErrorCode.DRAFT_INVALID_ARTIFACT, message)


class DraftProfileError(DraftError):
    """Raised when a loom profile or profile selection is invalid."""

    def __init__(
        self,
        message: str,
        *,
        code: ErrorCode = ErrorCode.DRAFT_INVALID_PROFILE,
        expected: tuple[str, ...] = (),
        actual: str | None = None,
    ) -> None:
        super().__init__(code, message, expected=expected, actual=actual)


class DraftConfigError(DraftError):
    """Raised when draft generation options are invalid."""

    def __init__(self, message: str) -> None:
        super().__init__(ErrorCode.DRAFT_INVALID_OPTIONS, message)


class DraftVerificationError(DraftError):
    """Raised when a generated draft fails its own verification contract."""

    def __init__(self, message: str, *, report: ValidationReport | None = None) -> None:
        super().__init__(ErrorCode.DRAFT_VERIFICATION_FAILED, message)
        self.report = report


class DraftCapabilityError(DraftError):
    """Actionable capability failure carrying minimum known requirements."""

    def __init__(
        self,
        code: ErrorCode,
        message: str,
        *,
        resource: str,
        required: int | None = None,
        available: int | None = None,
        required_shafts: int | None = None,
        required_treadles: int | None = None,
        available_shafts: int | None = None,
        available_treadles: int | None = None,
        distinct_signatures: int | None = None,
        signature_count: int | None = None,
        profile_id: str | None = None,
        details: Mapping[str, object] | None = None,
        expected: tuple[str, ...] = (),
        actual: str | None = None,
    ) -> None:
        super().__init__(code, message, expected=expected, actual=actual)
        self.resource = resource
        self.required = required
        self.available = available
        self.required_shafts = required_shafts
        self.required_treadles = required_treadles
        self.available_shafts = available_shafts
        self.available_treadles = available_treadles
        self.distinct_signatures = distinct_signatures
        self.signature_count = signature_count
        self.profile_id = profile_id
        frozen = freeze_data(dict(details or {}))
        if not isinstance(frozen, Mapping):
            raise DraftError(
                ErrorCode.DRAFT_INVALID_ARTIFACT, "capability details must be a mapping"
            )
        self.details: Mapping[str, Frozen] = frozen

    def to_diagnostic(self, *, stage: Stage = Stage.CAPABILITY) -> Diagnostic:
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
            "status": "capability_error",
            "code": self.code.value,
            "message": self.message,
            "resource": self.resource,
            "required": self.required,
            "available": self.available,
            "required_shafts": self.required_shafts,
            "required_treadles": self.required_treadles,
            "available_shafts": self.available_shafts,
            "available_treadles": self.available_treadles,
            "distinct_signatures": self.distinct_signatures,
            "signature_count": self.signature_count,
            "profile_id": self.profile_id,
            "expected": list(self.expected),
            "actual": self.actual,
            "details": thaw_data(self.details),
        }


__all__ = [
    "DraftArtifactError",
    "DraftCapabilityError",
    "DraftConfigError",
    "DraftError",
    "DraftProfileError",
    "DraftVerificationError",
]
