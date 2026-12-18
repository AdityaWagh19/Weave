"""Explicit symmetry validation rules VAL-SYM-001..004 (P3 T3.4)."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from types import MappingProxyType

from weave_domain.diagnostics import Severity

from weave_validation.rules._util import bounded_coordinates, symmetry_mismatches
from weave_validation.types import (
    Finding,
    Frozen,
    RuleCategory,
    RuleScope,
    SymmetryMode,
    ValidationContext,
)


def _empty_parameters() -> Mapping[str, Frozen]:
    return MappingProxyType({})


_TRANSFORMS = {
    "horizontal": "M[j,i] == M[P-1-j,i]",
    "vertical": "M[j,i] == M[j,E-1-i]",
    "point": "M[j,i] == M[P-1-j,E-1-i]",
    "both": "M[j,i] == M[P-1-j,i] and M[j,i] == M[j,E-1-i]",
}

_OPERATIONS = {
    "horizontal": "mirror_warp (reverse rows)",
    "vertical": "mirror_weft (reverse columns)",
    "point": "rotate_180 (reverse rows and columns)",
    "both": "mirror_warp and mirror_weft combined",
}


def _symmetry_finding(
    *,
    rule_id: str,
    mode: str,
    context: ValidationContext,
) -> tuple[Finding, ...]:
    mismatches = symmetry_mismatches(context.matrix, mode)
    if not mismatches:
        return ()
    coordinates = tuple(item[0] for item in mismatches)
    sample, omitted = bounded_coordinates(coordinates, context.options.max_coordinates)
    first_coordinate, first_counterpart = mismatches[0]
    transform = _TRANSFORMS[mode]
    return (
        Finding(
            rule_id=rule_id,
            category=RuleCategory.SYMMETRY,
            severity=Severity.ERROR,
            message=(
                f"Matrix does not satisfy {mode} symmetry ({transform}); "
                f"{len(mismatches)} mismatching cell(s)."
            ),
            expected=(transform,),
            actual=f"{len(mismatches)} mismatching cell(s)",
            coordinates=sample,
            evidence={
                "mode": mode,
                "operation": _OPERATIONS[mode],
                "transform": transform,
                "mismatch_count": len(mismatches),
                "first_mismatch": {
                    "coordinate": first_coordinate.to_document(),
                    "counterpart": first_counterpart.to_document(),
                },
                "omitted_coordinates": omitted,
            },
            suggested_action=(
                "Change the matrix or the requested symmetry mode; symmetry is "
                "never silently skipped."
            ),
            total_occurrences=len(mismatches),
        ),
    )


@dataclass(frozen=True, slots=True)
class HorizontalSymmetryRule:
    """``mirror_warp``: reverse rows, ``VAL-SYM-001``."""

    rule_id: str = "VAL-SYM-001"
    category: RuleCategory = RuleCategory.SYMMETRY
    scope: RuleScope = RuleScope.PATTERN
    severity: Severity = Severity.ERROR
    parameters: Mapping[str, Frozen] = field(default_factory=_empty_parameters)

    def evaluate(self, context: ValidationContext) -> tuple[Finding, ...]:
        if context.constraints.symmetry != SymmetryMode.HORIZONTAL:
            return ()
        return _symmetry_finding(rule_id=self.rule_id, mode="horizontal", context=context)


@dataclass(frozen=True, slots=True)
class VerticalSymmetryRule:
    """``mirror_weft``: reverse columns, ``VAL-SYM-002``."""

    rule_id: str = "VAL-SYM-002"
    category: RuleCategory = RuleCategory.SYMMETRY
    scope: RuleScope = RuleScope.PATTERN
    severity: Severity = Severity.ERROR
    parameters: Mapping[str, Frozen] = field(default_factory=_empty_parameters)

    def evaluate(self, context: ValidationContext) -> tuple[Finding, ...]:
        if context.constraints.symmetry != SymmetryMode.VERTICAL:
            return ()
        return _symmetry_finding(rule_id=self.rule_id, mode="vertical", context=context)


@dataclass(frozen=True, slots=True)
class PointSymmetryRule:
    """``rotate_180``: reverse both axes, ``VAL-SYM-003``."""

    rule_id: str = "VAL-SYM-003"
    category: RuleCategory = RuleCategory.SYMMETRY
    scope: RuleScope = RuleScope.PATTERN
    severity: Severity = Severity.ERROR
    parameters: Mapping[str, Frozen] = field(default_factory=_empty_parameters)

    def evaluate(self, context: ValidationContext) -> tuple[Finding, ...]:
        if context.constraints.symmetry != SymmetryMode.POINT:
            return ()
        return _symmetry_finding(rule_id=self.rule_id, mode="point", context=context)


@dataclass(frozen=True, slots=True)
class CombinedSymmetryRule:
    """Named combination ``both``: both reflections, ``VAL-SYM-004``."""

    rule_id: str = "VAL-SYM-004"
    category: RuleCategory = RuleCategory.SYMMETRY
    scope: RuleScope = RuleScope.PATTERN
    severity: Severity = Severity.ERROR
    parameters: Mapping[str, Frozen] = field(default_factory=_empty_parameters)

    def evaluate(self, context: ValidationContext) -> tuple[Finding, ...]:
        if context.constraints.symmetry != SymmetryMode.BOTH:
            return ()
        return _symmetry_finding(rule_id=self.rule_id, mode="both", context=context)
