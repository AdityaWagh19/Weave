"""Immutable validation context, constraints, findings and report value types (P3)."""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from enum import StrEnum
from types import MappingProxyType
from typing import Protocol, cast

from weave_domain.canonical import sha256_hex
from weave_domain.diagnostics import Severity, ValidationStatus
from weave_domain.floats import Boundary
from weave_domain.matrix import Matrix
from weave_domain.repeat import Repeat, fundamental_repeat
from weave_patterns.artifact import Frozen as Frozen
from weave_patterns.artifact import (
    PatternArtifact,
    TransformationStep,
    YarnMetadata,
    freeze_data,
    thaw_data,
)

from weave_validation.errors import ValidationConfigError, ValidationReportError

VALIDATION_SCHEMA_VERSION = "1.0"
VALIDATOR_VERSION = "0.1.0"
RULE_SET_VERSION = "1.0"
ENCODING = "warp_over=1"
SYSTEM_RULE_ID = "VAL-SYS-001"

RULE_ID_PATTERN = r"^VAL-[A-Z]{3,8}-[0-9]{3}$"
_RULE_ID_RE = re.compile(RULE_ID_PATTERN)
_HASH_RE = re.compile(r"^[0-9a-f]{64}$")


def is_rule_id(value: object) -> bool:
    """Return whether a value is a stable validation rule identifier."""
    return isinstance(value, str) and _RULE_ID_RE.fullmatch(value) is not None


class RuleScope(StrEnum):
    PATTERN = "pattern"
    DRAFT = "draft"
    SIMULATION = "simulation"


class RuleCategory(StrEnum):
    MATRIX = "matrix"
    REPEAT = "repeat"
    FLOAT = "float"
    SYMMETRY = "symmetry"
    CONFLICT = "conflict"
    DRAFT = "draft"
    CAPABILITY = "capability"
    SIMULATION = "simulation"
    SYSTEM = "system"


class SymmetryMode(StrEnum):
    NONE = "none"
    VERTICAL = "vertical"
    HORIZONTAL = "horizontal"
    BOTH = "both"
    POINT = "point"


@dataclass(frozen=True, slots=True)
class Coordinate:
    """Zero-based matrix coordinate: ``pick`` is a row, ``end`` is a column."""

    pick: int
    end: int

    def __post_init__(self) -> None:
        if isinstance(self.pick, bool) or not isinstance(self.pick, int) or self.pick < 0:
            raise ValidationReportError("coordinate pick must be a non-negative integer")
        if isinstance(self.end, bool) or not isinstance(self.end, int) or self.end < 0:
            raise ValidationReportError("coordinate end must be a non-negative integer")

    def to_document(self) -> dict[str, int]:
        return {"pick": self.pick, "end": self.end}

    @classmethod
    def from_document(cls, value: object) -> Coordinate:
        if not isinstance(value, Mapping) or set(value) != {"pick", "end"}:
            raise ValidationReportError("coordinate must contain exactly pick and end")
        pick = value.get("pick")
        end = value.get("end")
        if isinstance(pick, bool) or not isinstance(pick, int):
            raise ValidationReportError("coordinate pick must be an integer")
        if isinstance(end, bool) or not isinstance(end, int):
            raise ValidationReportError("coordinate end must be an integer")
        return cls(pick=pick, end=end)


@dataclass(frozen=True, slots=True)
class FindingSpan:
    """Inclusive start/end coordinates for a run or sequence span."""

    start: Coordinate
    end: Coordinate

    def __post_init__(self) -> None:
        if not isinstance(self.start, Coordinate) or not isinstance(self.end, Coordinate):
            raise ValidationReportError("span start/end must be Coordinate values")

    def to_document(self) -> dict[str, object]:
        return {"start": self.start.to_document(), "end": self.end.to_document()}

    @classmethod
    def from_document(cls, value: object) -> FindingSpan:
        if not isinstance(value, Mapping) or set(value) != {"start", "end"}:
            raise ValidationReportError("span must contain exactly start and end")
        return cls(
            start=Coordinate.from_document(value["start"]),
            end=Coordinate.from_document(value["end"]),
        )


@dataclass(frozen=True, slots=True)
class Finding:
    """One deterministic validation finding with bounded evidence."""

    rule_id: str
    category: RuleCategory
    severity: Severity
    message: str
    expected: tuple[str, ...] = ()
    actual: str | None = None
    coordinates: tuple[Coordinate, ...] = ()
    span: FindingSpan | None = None
    boundary_crossing: bool = False
    evidence: Mapping[str, Frozen] = field(default_factory=dict)
    suggested_action: str | None = None
    inconclusive: bool = False
    total_occurrences: int = 1

    def __post_init__(self) -> None:
        if not is_rule_id(self.rule_id):
            raise ValidationReportError("finding rule_id is not a stable validation rule ID")
        if not isinstance(self.category, RuleCategory):
            raise ValidationReportError("finding category must be a RuleCategory")
        if not isinstance(self.severity, Severity):
            raise ValidationReportError("finding severity must be a Severity")
        if not isinstance(self.message, str) or not self.message:
            raise ValidationReportError("finding message must be a non-empty string")
        if isinstance(self.expected, (str, bytes)):
            raise ValidationReportError("finding expected must be a sequence of strings")
        expected = tuple(self.expected)
        if any(not isinstance(item, str) for item in expected):
            raise ValidationReportError("finding expected must contain only strings")
        object.__setattr__(self, "expected", expected)
        if self.actual is not None and not isinstance(self.actual, str):
            raise ValidationReportError("finding actual must be a string or None")
        if isinstance(self.coordinates, (str, bytes)):
            raise ValidationReportError("finding coordinates must be a sequence")
        coordinates = tuple(self.coordinates)
        if any(not isinstance(item, Coordinate) for item in coordinates):
            raise ValidationReportError("finding coordinates must contain Coordinate values")
        object.__setattr__(self, "coordinates", coordinates)
        if self.span is not None and not isinstance(self.span, FindingSpan):
            raise ValidationReportError("finding span must be a FindingSpan or None")
        if not isinstance(self.evidence, Mapping):
            raise ValidationReportError("finding evidence must be a mapping")
        object.__setattr__(self, "evidence", freeze_evidence(self.evidence))
        if self.suggested_action is not None and not isinstance(self.suggested_action, str):
            raise ValidationReportError("suggested_action must be a string or None")
        if not isinstance(self.inconclusive, bool):
            raise ValidationReportError("inconclusive must be a boolean")
        if (
            isinstance(self.total_occurrences, bool)
            or not isinstance(self.total_occurrences, int)
            or self.total_occurrences < 1
        ):
            raise ValidationReportError("total_occurrences must be a positive integer")
        if self.total_occurrences < len(coordinates):
            raise ValidationReportError(
                "total_occurrences cannot be smaller than the recorded coordinate count"
            )

    def sort_key(self) -> tuple[str, int, int, str]:
        if self.coordinates:
            first = self.coordinates[0]
            return (self.rule_id, first.pick, first.end, self.message)
        return (self.rule_id, 1 << 30, 1 << 30, self.message)

    def to_document(self) -> dict[str, object]:
        return {
            "rule_id": self.rule_id,
            "category": self.category.value,
            "severity": self.severity.value,
            "message": self.message,
            "expected": list(self.expected),
            "actual": self.actual,
            "coordinates": [coordinate.to_document() for coordinate in self.coordinates],
            "span": self.span.to_document() if self.span is not None else None,
            "boundary_crossing": self.boundary_crossing,
            "evidence": thaw_data(self.evidence),
            "suggested_action": self.suggested_action,
            "inconclusive": self.inconclusive,
            "total_occurrences": self.total_occurrences,
        }

    @classmethod
    def from_document(cls, value: object) -> Finding:
        if not isinstance(value, Mapping):
            raise ValidationReportError("finding must be an object")
        unknown = set(value) - _FINDING_FIELDS
        if unknown:
            raise ValidationReportError(
                "unknown finding field(s): " + ", ".join(sorted(str(key) for key in unknown))
            )
        try:
            raw_coordinates = value.get("coordinates", [])
            if not isinstance(raw_coordinates, list):
                raise ValidationReportError("finding coordinates must be a list")
            raw_evidence = value.get("evidence", {})
            if not isinstance(raw_evidence, Mapping):
                raise ValidationReportError("finding evidence must be an object")
            raw_span = value.get("span")
            return cls(
                rule_id=_require_string(value.get("rule_id"), "finding.rule_id"),
                category=RuleCategory(
                    _require_string(value.get("category"), "finding.category")
                ),
                severity=Severity(_require_string(value.get("severity"), "finding.severity")),
                message=_require_string(value.get("message"), "finding.message"),
                expected=_string_tuple(value.get("expected", []), "finding.expected"),
                actual=_optional_string(value.get("actual"), "finding.actual"),
                coordinates=tuple(
                    Coordinate.from_document(item) for item in raw_coordinates
                ),
                span=FindingSpan.from_document(raw_span) if raw_span is not None else None,
                boundary_crossing=_require_bool(
                    value.get("boundary_crossing", False), "finding.boundary_crossing"
                ),
                evidence=cast("Mapping[str, Frozen]", dict(raw_evidence)),
                suggested_action=_optional_string(
                    value.get("suggested_action"), "finding.suggested_action"
                ),
                inconclusive=_require_bool(
                    value.get("inconclusive", False), "finding.inconclusive"
                ),
                total_occurrences=_require_int(
                    value.get("total_occurrences", 1), "finding.total_occurrences"
                ),
            )
        except (ValueError, TypeError) as error:
            if isinstance(error, ValidationReportError):
                raise
            raise ValidationReportError(f"malformed finding: {error}") from error


_FINDING_FIELDS = frozenset(
    {
        "rule_id",
        "category",
        "severity",
        "message",
        "expected",
        "actual",
        "coordinates",
        "span",
        "boundary_crossing",
        "evidence",
        "suggested_action",
        "inconclusive",
        "total_occurrences",
    }
)


@dataclass(frozen=True, slots=True)
class ValidationSummary:
    errors: int
    warnings: int
    info: int
    inconclusive: int
    total: int

    @classmethod
    def from_findings(cls, findings: Sequence[Finding]) -> ValidationSummary:
        return cls(
            errors=sum(1 for finding in findings if finding.severity == Severity.ERROR),
            warnings=sum(1 for finding in findings if finding.severity == Severity.WARNING),
            info=sum(1 for finding in findings if finding.severity == Severity.INFO),
            inconclusive=sum(1 for finding in findings if finding.inconclusive),
            total=len(findings),
        )

    def to_document(self) -> dict[str, int]:
        return {
            "errors": self.errors,
            "warnings": self.warnings,
            "info": self.info,
            "inconclusive": self.inconclusive,
            "total": self.total,
        }


def aggregate_status(
    findings: Sequence[Finding], rules_evaluated: Sequence[str]
) -> ValidationStatus:
    """Aggregate findings into the only status the report may claim."""
    if any(finding.severity == Severity.ERROR for finding in findings):
        return ValidationStatus.INVALID
    if any(finding.inconclusive for finding in findings):
        return ValidationStatus.INCONCLUSIVE
    if not rules_evaluated:
        return ValidationStatus.INCONCLUSIVE
    return ValidationStatus.VALID


@dataclass(frozen=True, slots=True)
class ConstraintRecord:
    """One raw constraint before typed validation configuration is built."""

    name: str
    value: Frozen = None


class ConstraintLike(Protocol):
    name: str
    value: object


class IRLike(Protocol):
    constraints: Sequence[ConstraintLike]


@dataclass(frozen=True, slots=True)
class ValidationConstraints:
    """Typed constraints consumed by the pattern rules."""

    max_float_warp: int | None = None
    max_float_weft: int | None = None
    symmetry: SymmetryMode = SymmetryMode.NONE
    require_periodic_repeat: bool = False
    max_shafts: int | None = None
    max_treadles: int | None = None
    max_dimension_warp: int = 256
    max_dimension_weft: int = 256

    def __post_init__(self) -> None:
        if isinstance(self.symmetry, str) and not isinstance(self.symmetry, SymmetryMode):
            try:
                object.__setattr__(self, "symmetry", SymmetryMode(self.symmetry))
            except ValueError as error:
                raise ValidationConfigError(
                    f"unsupported symmetry mode {self.symmetry!r}"
                ) from error
        if not isinstance(self.symmetry, SymmetryMode):
            raise ValidationConfigError("symmetry must be a SymmetryMode")
        for name in ("max_float_warp", "max_float_weft"):
            value = getattr(self, name)
            if value is not None and (
                isinstance(value, bool) or not isinstance(value, int) or value < 1
            ):
                raise ValidationConfigError(f"{name} must be a positive integer or None")
        for name in ("max_shafts", "max_treadles"):
            value = getattr(self, name)
            minimum = 1 if name == "max_shafts" else 0
            if value is not None and (
                isinstance(value, bool) or not isinstance(value, int) or value < minimum
            ):
                raise ValidationConfigError(
                    f"{name} must be an integer >= {minimum} or None"
                )
        for name in ("max_dimension_warp", "max_dimension_weft"):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, int) or value < 1:
                raise ValidationConfigError(f"{name} must be a positive integer")
        if not isinstance(self.require_periodic_repeat, bool):
            raise ValidationConfigError("require_periodic_repeat must be a boolean")

    def to_document(self) -> dict[str, object]:
        return {
            "max_float_warp": self.max_float_warp,
            "max_float_weft": self.max_float_weft,
            "symmetry": self.symmetry.value,
            "require_periodic_repeat": self.require_periodic_repeat,
            "max_shafts": self.max_shafts,
            "max_treadles": self.max_treadles,
            "max_dimension_warp": self.max_dimension_warp,
            "max_dimension_weft": self.max_dimension_weft,
        }

    @classmethod
    def from_document(cls, value: object) -> ValidationConstraints:
        if not isinstance(value, Mapping):
            raise ValidationConfigError("constraints must be an object")
        unknown = set(value) - _CONSTRAINT_FIELDS
        if unknown:
            raise ValidationConfigError(
                "unknown constraint field(s): "
                + ", ".join(sorted(str(key) for key in unknown))
            )
        try:
            return cls(
                max_float_warp=_optional_positive_int(
                    value.get("max_float_warp"), "max_float_warp"
                ),
                max_float_weft=_optional_positive_int(
                    value.get("max_float_weft"), "max_float_weft"
                ),
                symmetry=SymmetryMode(
                    _require_string(value.get("symmetry", "none"), "symmetry")
                ),
                require_periodic_repeat=_require_bool(
                    value.get("require_periodic_repeat", False),
                    "require_periodic_repeat",
                ),
                max_shafts=_optional_positive_int(value.get("max_shafts"), "max_shafts"),
                max_treadles=_optional_non_negative_int(
                    value.get("max_treadles"), "max_treadles"
                ),
                max_dimension_warp=_positive_int(
                    value.get("max_dimension_warp", 256), "max_dimension_warp"
                ),
                max_dimension_weft=_positive_int(
                    value.get("max_dimension_weft", 256), "max_dimension_weft"
                ),
            )
        except (ValueError, TypeError) as error:
            if isinstance(error, ValidationConfigError):
                raise
            raise ValidationConfigError(f"malformed constraints: {error}") from error

    @classmethod
    def from_records(cls, records: Iterable[ConstraintRecord]) -> ValidationConstraints:
        """Parse raw constraint records, rejecting duplicates and unknown names.

        Duplicate maxima are contradictory in R1; the compiler/IR already rejects
        them, and this parser refuses to guess if a document bypasses that path.
        """
        parsed: dict[str, object] = {}
        for record in records:
            if not isinstance(record, ConstraintRecord):
                raise ValidationConfigError("constraint records must be ConstraintRecord values")
            if record.name in parsed:
                raise ValidationConfigError(
                    f"duplicate/contradictory constraint {record.name!r}"
                )
            parsed[record.name] = _parse_constraint_value(record.name, record.value)
        allowed = _CONSTRAINT_FIELDS
        unknown = set(parsed) - allowed
        if unknown:
            raise ValidationConfigError(
                "unknown constraint name(s): " + ", ".join(sorted(unknown))
            )
        return cls(
            max_float_warp=cast("int | None", parsed.get("max_float_warp")),
            max_float_weft=cast("int | None", parsed.get("max_float_weft")),
            symmetry=SymmetryMode(cast("str", parsed.get("symmetry", "none"))),
            require_periodic_repeat=cast(
                "bool", parsed.get("require_periodic_repeat", False)
            ),
            max_shafts=cast("int | None", parsed.get("max_shafts")),
            max_treadles=cast("int | None", parsed.get("max_treadles")),
            max_dimension_warp=cast(
                "int", parsed.get("max_dimension_warp", 256)
            ),
            max_dimension_weft=cast(
                "int", parsed.get("max_dimension_weft", 256)
            ),
        )

    @classmethod
    def from_ir(cls, ir: IRLike) -> ValidationConstraints:
        """Build typed constraints from a compiled IR-like object."""
        return cls.from_records(
            ConstraintRecord(name=item.name, value=cast("Frozen", item.value))
            for item in ir.constraints
        )


_CONSTRAINT_FIELDS = frozenset(
    {
        "max_float_warp",
        "max_float_weft",
        "symmetry",
        "require_periodic_repeat",
        "max_shafts",
        "max_treadles",
        "max_dimension_warp",
        "max_dimension_weft",
    }
)


def _parse_constraint_value(name: str, value: object) -> object:
    if name in ("max_float_warp", "max_float_weft"):
        if not isinstance(value, Mapping) or set(value) != {"amount", "unit"}:
            raise ValidationConfigError(
                f"{name} must be an object with exactly amount and unit"
            )
        amount = value.get("amount")
        unit = value.get("unit")
        if isinstance(amount, bool) or not isinstance(amount, int) or amount < 1:
            raise ValidationConfigError(f"{name}.amount must be a positive integer")
        if unit != "crossings":
            raise ValidationConfigError(f"{name}.unit must be 'crossings'")
        return amount
    if name == "symmetry":
        if not isinstance(value, str):
            raise ValidationConfigError("symmetry must be a string")
        try:
            return SymmetryMode(value).value
        except ValueError as error:
            raise ValidationConfigError(f"unsupported symmetry mode {value!r}") from error
    if name == "require_periodic_repeat":
        if not isinstance(value, bool):
            raise ValidationConfigError("require_periodic_repeat must be a boolean")
        return value
    if name == "max_shafts":
        if isinstance(value, bool) or not isinstance(value, int) or value < 1:
            raise ValidationConfigError("max_shafts must be a positive integer")
        return value
    if name == "max_treadles":
        if isinstance(value, bool) or not isinstance(value, int) or value < 0:
            raise ValidationConfigError("max_treadles must be a non-negative integer")
        return value
    if name in ("max_dimension_warp", "max_dimension_weft"):
        if isinstance(value, bool) or not isinstance(value, int) or value < 1:
            raise ValidationConfigError(f"{name} must be a positive integer")
        return value
    raise ValidationConfigError(f"unknown constraint name {name!r}")


@dataclass(frozen=True, slots=True)
class ValidationOptions:
    """Execution options that affect scopes and report bounds, not rule truth."""

    boundary: Boundary = Boundary.BOTH
    check_fundamental: bool = True
    max_findings_per_rule: int = 256
    max_coordinates: int = 64

    def __post_init__(self) -> None:
        if isinstance(self.boundary, str) and not isinstance(self.boundary, Boundary):
            try:
                object.__setattr__(self, "boundary", Boundary(self.boundary))
            except ValueError as error:
                raise ValidationConfigError(
                    f"unsupported boundary mode {self.boundary!r}"
                ) from error
        if not isinstance(self.boundary, Boundary):
            raise ValidationConfigError("boundary must be a Boundary")
        if not isinstance(self.check_fundamental, bool):
            raise ValidationConfigError("check_fundamental must be a boolean")
        for name in ("max_findings_per_rule", "max_coordinates"):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, int) or value < 1:
                raise ValidationConfigError(f"{name} must be a positive integer")

    def to_document(self) -> dict[str, object]:
        return {
            "boundary": self.boundary.value,
            "check_fundamental": self.check_fundamental,
            "max_findings_per_rule": self.max_findings_per_rule,
            "max_coordinates": self.max_coordinates,
        }

    @classmethod
    def from_document(cls, value: object) -> ValidationOptions:
        if not isinstance(value, Mapping):
            raise ValidationConfigError("options must be an object")
        unknown = set(value) - {
            "boundary",
            "check_fundamental",
            "max_findings_per_rule",
            "max_coordinates",
        }
        if unknown:
            raise ValidationConfigError(
                "unknown option field(s): " + ", ".join(sorted(str(key) for key in unknown))
            )
        try:
            return cls(
                boundary=Boundary(_require_string(value.get("boundary", "both"), "boundary")),
                check_fundamental=_require_bool(
                    value.get("check_fundamental", True), "check_fundamental"
                ),
                max_findings_per_rule=_positive_int(
                    value.get("max_findings_per_rule", 256),
                    "max_findings_per_rule",
                ),
                max_coordinates=_positive_int(
                    value.get("max_coordinates", 64), "max_coordinates"
                ),
            )
        except (ValueError, TypeError) as error:
            if isinstance(error, ValidationConfigError):
                raise
            raise ValidationConfigError(f"malformed options: {error}") from error


@dataclass(frozen=True, slots=True)
class ValidationContext:
    """Immutable input shared by independent validation rules."""

    matrix: Matrix
    declared_repeat: Repeat
    fundamental_repeat: Repeat | None = None
    encoding: str = ENCODING
    artifact_hash: str | None = None
    generator_family: str | None = None
    generator_variant: str | None = None
    generator_parameters: Mapping[str, Frozen] = field(default_factory=dict)
    transformations: tuple[TransformationStep, ...] = ()
    yarn_systems: tuple[YarnMetadata, ...] = ()
    constraints: ValidationConstraints = field(default_factory=ValidationConstraints)
    options: ValidationOptions = field(default_factory=ValidationOptions)
    scope: RuleScope = RuleScope.PATTERN
    constraint_conflicts: tuple[str, ...] = ()
    draft: Mapping[str, Frozen] | None = None
    simulation: Mapping[str, Frozen] | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.declared_repeat, Repeat):
            raise ValidationConfigError("declared_repeat must be a Repeat")
        if not isinstance(self.constraints, ValidationConstraints):
            raise ValidationConfigError("constraints must be ValidationConstraints")
        if not isinstance(self.options, ValidationOptions):
            raise ValidationConfigError("options must be ValidationOptions")
        if isinstance(self.scope, str) and not isinstance(self.scope, RuleScope):
            try:
                object.__setattr__(self, "scope", RuleScope(self.scope))
            except ValueError as error:
                raise ValidationConfigError(f"unsupported scope {self.scope!r}") from error
        if not isinstance(self.scope, RuleScope):
            raise ValidationConfigError("scope must be a RuleScope")
        if not isinstance(self.encoding, str) or not self.encoding:
            raise ValidationConfigError("encoding must be a non-empty string")
        if self.fundamental_repeat is None:
            object.__setattr__(
                self, "fundamental_repeat", fundamental_repeat(self.matrix)
            )
        if not isinstance(self.fundamental_repeat, Repeat):
            raise ValidationConfigError("fundamental_repeat must be a Repeat or None")
        if self.artifact_hash is None:
            object.__setattr__(
                self,
                "artifact_hash",
                sha256_hex(
                    {
                        "matrix": list(self.matrix.to_rows()),
                        "declared_repeat": self.declared_repeat.as_dict(),
                    }
                ),
            )
        if not isinstance(self.artifact_hash, str) or not _HASH_RE.fullmatch(
            self.artifact_hash
        ):
            raise ValidationConfigError(
                "artifact_hash must be a lowercase SHA-256 hex digest"
            )
        if self.generator_family is not None and (
            not isinstance(self.generator_family, str) or not self.generator_family
        ):
            raise ValidationConfigError("generator_family must be a non-empty string or None")
        if self.generator_variant is not None and (
            not isinstance(self.generator_variant, str) or not self.generator_variant
        ):
            raise ValidationConfigError("generator_variant must be a non-empty string or None")
        if isinstance(self.transformations, (str, bytes)):
            raise ValidationConfigError("transformations must be a sequence")
        try:
            steps = tuple(self.transformations)
        except TypeError as error:
            raise ValidationConfigError(
                "transformations must be a sequence of TransformationStep values"
            ) from error
        if any(not isinstance(step, TransformationStep) for step in steps):
            raise ValidationConfigError(
                "transformations must contain TransformationStep values"
            )
        object.__setattr__(self, "transformations", steps)
        if not isinstance(self.generator_parameters, Mapping):
            raise ValidationConfigError("generator_parameters must be a mapping")
        try:
            frozen = freeze_data(dict(self.generator_parameters))
        except ValueError as error:
            raise ValidationConfigError(
                f"generator_parameters are not canonical: {error}"
            ) from error
        if not isinstance(frozen, Mapping):
            raise ValidationConfigError("generator_parameters must be a mapping")
        object.__setattr__(self, "generator_parameters", frozen)
        if isinstance(self.yarn_systems, (str, bytes)):
            raise ValidationConfigError("yarn_systems must be a sequence")
        yarns = tuple(self.yarn_systems)
        if any(not isinstance(yarn, YarnMetadata) for yarn in yarns):
            raise ValidationConfigError("yarn_systems must contain YarnMetadata values")
        object.__setattr__(self, "yarn_systems", yarns)
        if isinstance(self.constraint_conflicts, (str, bytes)):
            raise ValidationConfigError("constraint_conflicts must be a sequence of strings")
        conflicts = tuple(self.constraint_conflicts)
        if any(not isinstance(item, str) for item in conflicts):
            raise ValidationConfigError("constraint_conflicts must contain only strings")
        object.__setattr__(self, "constraint_conflicts", conflicts)
        for name in ("draft", "simulation"):
            value = getattr(self, name)
            if value is None:
                continue
            if not isinstance(value, Mapping):
                raise ValidationConfigError(f"{name} must be a mapping or None")
            try:
                frozen_value = freeze_data(dict(value))
            except ValueError as error:
                raise ValidationConfigError(f"{name} is not canonical: {error}") from error
            if not isinstance(frozen_value, Mapping):
                raise ValidationConfigError(f"{name} must be a mapping or None")
            object.__setattr__(self, name, frozen_value)

    @property
    def dimensions(self) -> Repeat:
        return Repeat(warp=self.matrix.columns, weft=self.matrix.rows)

    @classmethod
    def from_artifact(
        cls,
        artifact: PatternArtifact,
        *,
        constraints: ValidationConstraints | None = None,
        options: ValidationOptions | None = None,
        scope: RuleScope = RuleScope.PATTERN,
    ) -> ValidationContext:
        if not isinstance(artifact, PatternArtifact):
            raise ValidationConfigError("artifact must be a PatternArtifact")
        return cls(
            matrix=artifact.matrix,
            declared_repeat=artifact.declared_repeat,
            fundamental_repeat=artifact.fundamental_repeat,
            encoding=artifact.encoding,
            artifact_hash=artifact.artifact_hash(),
            generator_family=artifact.generator.family,
            generator_variant=artifact.generator.variant,
            generator_parameters=artifact.parameters,
            transformations=artifact.transformations,
            yarn_systems=artifact.yarn_systems,
            constraints=constraints or ValidationConstraints(),
            options=options or ValidationOptions(),
            scope=scope,
        )

    @classmethod
    def from_raw(
        cls,
        matrix: Matrix,
        declared_repeat: Repeat,
        *,
        fundamental_repeat_value: Repeat | None = None,
        encoding: str = ENCODING,
        artifact_hash: str | None = None,
        generator_family: str | None = None,
        generator_variant: str | None = None,
        generator_parameters: Mapping[str, Frozen] | None = None,
        transformations: Sequence[TransformationStep] = (),
        yarn_systems: tuple[YarnMetadata, ...] = (),
        constraints: ValidationConstraints | None = None,
        options: ValidationOptions | None = None,
        scope: RuleScope = RuleScope.PATTERN,
        constraint_conflicts: tuple[str, ...] = (),
        draft: Mapping[str, Frozen] | None = None,
        simulation: Mapping[str, Frozen] | None = None,
    ) -> ValidationContext:
        return cls(
            matrix=matrix,
            declared_repeat=declared_repeat,
            fundamental_repeat=fundamental_repeat_value,
            encoding=encoding,
            artifact_hash=artifact_hash,
            generator_family=generator_family,
            generator_variant=generator_variant,
            generator_parameters=generator_parameters or MappingProxyType({}),
            transformations=tuple(transformations),
            yarn_systems=yarn_systems,
            constraints=constraints or ValidationConstraints(),
            options=options or ValidationOptions(),
            scope=scope,
            constraint_conflicts=constraint_conflicts,
            draft=draft,
            simulation=simulation,
        )


def freeze_evidence(value: Mapping[str, object]) -> Mapping[str, Frozen]:
    """Freeze JSON-shaped evidence and expose the registry's canonical type."""
    try:
        frozen = freeze_data(dict(value))
    except ValueError as error:
        raise ValidationReportError(f"evidence is not canonical: {error}") from error
    if not isinstance(frozen, Mapping):
        raise ValidationReportError("evidence must be a mapping")
    return frozen


def _require_string(value: object, name: str) -> str:
    if not isinstance(value, str):
        raise ValidationReportError(f"{name} must be a string")
    return value


def _optional_string(value: object, name: str) -> str | None:
    if value is None:
        return None
    if not isinstance(value, str):
        raise ValidationReportError(f"{name} must be a string or null")
    return value


def _string_tuple(value: object, name: str) -> tuple[str, ...]:
    if not isinstance(value, list) or any(not isinstance(item, str) for item in value):
        raise ValidationReportError(f"{name} must be a list of strings")
    return tuple(value)


def _require_bool(value: object, name: str) -> bool:
    if not isinstance(value, bool):
        raise ValidationReportError(f"{name} must be a boolean")
    return value


def _require_int(value: object, name: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValidationReportError(f"{name} must be an integer")
    return value


def _positive_int(value: object, name: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise ValidationReportError(f"{name} must be a positive integer")
    return value


def _optional_positive_int(value: object, name: str) -> int | None:
    if value is None:
        return None
    return _positive_int(value, name)


def _optional_non_negative_int(value: object, name: str) -> int | None:
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValidationReportError(f"{name} must be a non-negative integer or null")
    return value
