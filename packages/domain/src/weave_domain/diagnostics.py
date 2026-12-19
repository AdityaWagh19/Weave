"""Stable diagnostic and validation contracts (P0)."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class Severity(StrEnum):
    ERROR = "error"
    WARNING = "warning"
    INFO = "info"


class Stage(StrEnum):
    LEXICAL = "lexical"
    SYNTAX = "syntax"
    TYPE = "type"
    SEMANTIC = "semantic"
    CONFLICT = "conflict"
    CAPABILITY = "capability"
    VERSION = "version"
    RUNTIME = "runtime"


class ValidationStatus(StrEnum):
    VALID = "valid"
    INVALID = "invalid"
    INCONCLUSIVE = "inconclusive"


class ErrorCode(StrEnum):
    DSL_LEXICAL_INVALID_CHARACTER = "DSL_LEXICAL_INVALID_CHARACTER"
    DSL_LEXICAL_MALFORMED_NUMBER = "DSL_LEXICAL_MALFORMED_NUMBER"
    DSL_LEXICAL_MALFORMED_DIMENSION = "DSL_LEXICAL_MALFORMED_DIMENSION"
    DSL_SYNTAX_UNEXPECTED_TOKEN = "DSL_SYNTAX_UNEXPECTED_TOKEN"
    DSL_TYPE_EXPECTED_INTEGER = "DSL_TYPE_EXPECTED_INTEGER"
    DSL_TYPE_EXPECTED_BOOLEAN = "DSL_TYPE_EXPECTED_BOOLEAN"
    DSL_TYPE_EXPECTED_DIMENSION = "DSL_TYPE_EXPECTED_DIMENSION"
    DSL_TYPE_EXPECTED_QUANTITY = "DSL_TYPE_EXPECTED_QUANTITY"
    DSL_TYPE_EXPECTED_IDENTIFIER = "DSL_TYPE_EXPECTED_IDENTIFIER"
    DSL_SEMANTIC_UNKNOWN_FIELD = "DSL_SEMANTIC_UNKNOWN_FIELD"
    DSL_SEMANTIC_UNKNOWN_STRUCTURE = "DSL_SEMANTIC_UNKNOWN_STRUCTURE"
    DSL_SEMANTIC_UNKNOWN_TRANSFORM = "DSL_SEMANTIC_UNKNOWN_TRANSFORM"
    DSL_SEMANTIC_DUPLICATE_DECLARATION = "DSL_SEMANTIC_DUPLICATE_DECLARATION"
    DSL_SEMANTIC_DUPLICATE_FIELD = "DSL_SEMANTIC_DUPLICATE_FIELD"
    DSL_SEMANTIC_MISSING_DECLARATION = "DSL_SEMANTIC_MISSING_DECLARATION"
    DSL_SEMANTIC_MISSING_FIELD = "DSL_SEMANTIC_MISSING_FIELD"
    DSL_SEMANTIC_INVALID_REPEAT = "DSL_SEMANTIC_INVALID_REPEAT"
    DSL_SEMANTIC_INVALID_VALUE = "DSL_SEMANTIC_INVALID_VALUE"
    DSL_LIMIT_EXCEEDED = "DSL_LIMIT_EXCEEDED"
    DSL_CONFLICT_CONSTRAINTS = "DSL_CONFLICT_CONSTRAINTS"
    DSL_CAPABILITY_SHAFTS = "DSL_CAPABILITY_SHAFTS"
    DSL_CAPABILITY_TREADLES = "DSL_CAPABILITY_TREADLES"
    DSL_VERSION_UNSUPPORTED = "DSL_VERSION_UNSUPPORTED"
    DSL_IO_ERROR = "DSL_IO_ERROR"
    ARTIFACT_HASH_MISMATCH = "ARTIFACT_HASH_MISMATCH"
    ARTIFACT_SCHEMA_UNSUPPORTED = "ARTIFACT_SCHEMA_UNSUPPORTED"
    PATTERN_UNKNOWN_FAMILY = "PATTERN_UNKNOWN_FAMILY"
    PATTERN_UNKNOWN_VARIANT = "PATTERN_UNKNOWN_VARIANT"
    PATTERN_INVALID_PARAMETER = "PATTERN_INVALID_PARAMETER"
    PATTERN_INVALID_REPEAT = "PATTERN_INVALID_REPEAT"
    PATTERN_INVALID_TRANSFORM = "PATTERN_INVALID_TRANSFORM"
    PATTERN_LIMIT_EXCEEDED = "PATTERN_LIMIT_EXCEEDED"
    DRAFT_INVALID_ARTIFACT = "DRAFT_INVALID_ARTIFACT"
    DRAFT_INVALID_PROFILE = "DRAFT_INVALID_PROFILE"
    DRAFT_UNKNOWN_PROFILE = "DRAFT_UNKNOWN_PROFILE"
    DRAFT_INVALID_OPTIONS = "DRAFT_INVALID_OPTIONS"
    DRAFT_CAPABILITY_SHAFTS = "DRAFT_CAPABILITY_SHAFTS"
    DRAFT_CAPABILITY_TREADLES = "DRAFT_CAPABILITY_TREADLES"
    DRAFT_CAPABILITY_MECHANISM = "DRAFT_CAPABILITY_MECHANISM"
    DRAFT_CAPABILITY_REED_WIDTH = "DRAFT_CAPABILITY_REED_WIDTH"
    DRAFT_CAPABILITY_MAX_PICKS = "DRAFT_CAPABILITY_MAX_PICKS"
    DRAFT_CAPABILITY_REPEAT = "DRAFT_CAPABILITY_REPEAT"
    DRAFT_CAPABILITY_EMPTY_LIFT = "DRAFT_CAPABILITY_EMPTY_LIFT"
    DRAFT_CAPABILITY_UNKNOWN = "DRAFT_CAPABILITY_UNKNOWN"
    DRAFT_VERIFICATION_FAILED = "DRAFT_VERIFICATION_FAILED"
    SIM_INVALID_CONFIG = "SIM_INVALID_CONFIG"
    SIM_INVALID_ARTIFACT = "SIM_INVALID_ARTIFACT"
    SIM_INVALID_STATE = "SIM_INVALID_STATE"
    SIM_INVALID_EVENT = "SIM_INVALID_EVENT"
    SIM_ILLEGAL_TRANSITION = "SIM_ILLEGAL_TRANSITION"
    SIM_FAULT = "SIM_FAULT"
    SIM_VERIFICATION_FAILED = "SIM_VERIFICATION_FAILED"
    NLP_INVALID_INPUT = "NLP_INVALID_INPUT"
    NLP_SCHEMA_INVALID = "NLP_SCHEMA_INVALID"
    NLP_UNSUPPORTED = "NLP_UNSUPPORTED"
    NLP_CLARIFICATION_REQUIRED = "NLP_CLARIFICATION_REQUIRED"
    NLP_MODEL_TIMEOUT = "NLP_MODEL_TIMEOUT"
    NLP_MODEL_REPAIR_EXHAUSTED = "NLP_MODEL_REPAIR_EXHAUSTED"
    NLP_DSL_INVALID = "NLP_DSL_INVALID"
    NLP_PROVIDER_UNAVAILABLE = "NLP_PROVIDER_UNAVAILABLE"
    NLP_RATE_LIMITED = "NLP_RATE_LIMITED"
    NLP_CONCURRENCY_EXCEEDED = "NLP_CONCURRENCY_EXCEEDED"


@dataclass(frozen=True, slots=True)
class Position:
    """One-based line/column; zero-based byte offset."""

    line: int
    column: int
    offset: int


@dataclass(frozen=True, slots=True)
class Span:
    start: Position
    end: Position


@dataclass(frozen=True, slots=True)
class Diagnostic:
    code: ErrorCode
    severity: Severity
    message: str
    stage: Stage
    span: Span | None = None
    expected: tuple[str, ...] = ()
    actual: str | None = None
    artifact_hash: str | None = None

    def sort_key(self) -> tuple[int, int, str]:
        if self.span is None:
            return (1 << 30, 1 << 30, self.code.value)
        return (self.span.start.offset, self.span.end.offset, self.code.value)

    def to_dict(self) -> dict[str, object]:
        document: dict[str, object] = {
            "code": self.code.value,
            "severity": self.severity.value,
            "message": self.message,
            "stage": self.stage.value,
            "expected": list(self.expected),
            "actual": self.actual,
            "artifact_hash": self.artifact_hash,
        }
        if self.span is not None:
            document["span"] = {
                "start": {
                    "line": self.span.start.line,
                    "column": self.span.start.column,
                    "offset": self.span.start.offset,
                },
                "end": {
                    "line": self.span.end.line,
                    "column": self.span.end.column,
                    "offset": self.span.end.offset,
                },
            }
        else:
            document["span"] = None
        return document


@dataclass(frozen=True, slots=True)
class DiagnosticReport:
    status: ValidationStatus
    diagnostics: tuple[Diagnostic, ...] = ()
    scope: str = "dsl"

    def __post_init__(self) -> None:
        ordered = tuple(sorted(self.diagnostics, key=Diagnostic.sort_key))
        object.__setattr__(self, "diagnostics", ordered)

    @property
    def ok(self) -> bool:
        return self.status == ValidationStatus.VALID and not any(
            diagnostic.severity == Severity.ERROR for diagnostic in self.diagnostics
        )

    @property
    def errors(self) -> tuple[Diagnostic, ...]:
        return tuple(
            diagnostic
            for diagnostic in self.diagnostics
            if diagnostic.severity == Severity.ERROR
        )

    def to_dict(self) -> dict[str, object]:
        return {
            "scope": self.scope,
            "status": self.status.value,
            "diagnostics": [diagnostic.to_dict() for diagnostic in self.diagnostics],
        }
