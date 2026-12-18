"""Repeat validation rules VAL-REP-001..003 (P3 T3.2/T3.5)."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from types import MappingProxyType

from weave_domain.diagnostics import Severity
from weave_domain.repeat import fundamental_repeat

from weave_validation.rules._util import (
    bounded_coordinates,
    structural_repeat_compatibility,
    swaps_repeat_axes,
)
from weave_validation.types import (
    Coordinate,
    Finding,
    Frozen,
    RuleCategory,
    RuleScope,
    ValidationContext,
    freeze_evidence,
)


def _empty_parameters() -> Mapping[str, Frozen]:
    return MappingProxyType({})


@dataclass(frozen=True, slots=True)
class RepeatTilingRule:
    rule_id: str = "VAL-REP-001"
    category: RuleCategory = RuleCategory.REPEAT
    scope: RuleScope = RuleScope.PATTERN
    severity: Severity = Severity.ERROR
    parameters: Mapping[str, Frozen] = field(default_factory=_empty_parameters)

    def evaluate(self, context: ValidationContext) -> tuple[Finding, ...]:
        declared = context.declared_repeat
        dimensions = context.dimensions
        if (
            dimensions.warp % declared.warp != 0
            or dimensions.weft % declared.weft != 0
        ):
            return (
                Finding(
                    rule_id=self.rule_id,
                    category=self.category,
                    severity=self.severity,
                    message=(
                        "Generated dimensions are not whole multiples of the declared "
                        f"repeat ({dimensions.warp}x{dimensions.weft} vs "
                        f"{declared.warp}x{declared.weft})."
                    ),
                    expected=(f"whole multiples of {declared.warp}x{declared.weft}",),
                    actual=f"{dimensions.warp}x{dimensions.weft}",
                    evidence={
                        "declared_repeat": declared.as_dict(),
                        "dimensions": dimensions.as_dict(),
                    },
                ),
            )

        mismatches: list[Coordinate] = []
        expected_tile: dict[str, object] = {}
        matrix = context.matrix
        for pick in range(dimensions.weft):
            for end in range(dimensions.warp):
                expected = matrix.cell(pick % declared.weft, end % declared.warp)
                actual = matrix.cell(pick, end)
                if actual != expected:
                    coordinate = Coordinate(pick=pick, end=end)
                    mismatches.append(coordinate)
                    if not expected_tile:
                        expected_tile = {
                            "coordinate": coordinate.to_document(),
                            "expected": expected,
                            "actual": actual,
                            "source": {
                                "pick": pick % declared.weft,
                                "end": end % declared.warp,
                            },
                        }
        if not mismatches:
            return ()
        sample, omitted = bounded_coordinates(mismatches, context.options.max_coordinates)
        return (
            Finding(
                rule_id=self.rule_id,
                category=self.category,
                severity=self.severity,
                message=(
                    f"Expanded matrix is not an exact tiling of the declared repeat "
                    f"({len(mismatches)} mismatching cell(s))."
                ),
                expected=("exact whole-number tiling of the declared repeat",),
                actual=f"{len(mismatches)} mismatching cell(s)",
                coordinates=sample,
                evidence=freeze_evidence(
                    {
                        "declared_repeat": declared.as_dict(),
                        "dimensions": dimensions.as_dict(),
                        "mismatch_count": len(mismatches),
                        "first_mismatch": expected_tile,
                        "omitted_coordinates": omitted,
                    }
                ),
                total_occurrences=len(mismatches),
            ),
        )


@dataclass(frozen=True, slots=True)
class FundamentalRepeatRule:
    rule_id: str = "VAL-REP-002"
    category: RuleCategory = RuleCategory.REPEAT
    scope: RuleScope = RuleScope.PATTERN
    severity: Severity = Severity.INFO
    parameters: Mapping[str, Frozen] = field(default_factory=_empty_parameters)

    def evaluate(self, context: ValidationContext) -> tuple[Finding, ...]:
        if not context.options.check_fundamental:
            return ()
        recorded = context.fundamental_repeat
        if recorded is None:
            return ()
        try:
            computed = fundamental_repeat(context.matrix)
        except (AttributeError, TypeError, ValueError) as error:
            return (
                Finding(
                    rule_id=self.rule_id,
                    category=self.category,
                    severity=Severity.WARNING,
                    message="Fundamental period could not be computed from the matrix.",
                    expected=("computable smallest period",),
                    actual=type(error).__name__,
                    evidence={"exception": type(error).__name__},
                    inconclusive=True,
                ),
            )
        if computed == recorded:
            return ()
        if computed.divides(recorded):
            return (
                Finding(
                    rule_id=self.rule_id,
                    category=self.category,
                    severity=self.severity,
                    message=(
                        f"Recorded fundamental repeat {recorded.warp}x{recorded.weft} "
                        f"is not minimal; computed period is {computed.warp}x{computed.weft}."
                    ),
                    expected=(f"{computed.warp}x{computed.weft}",),
                    actual=f"{recorded.warp}x{recorded.weft}",
                    evidence={
                        "recorded_fundamental": recorded.as_dict(),
                        "computed_fundamental": computed.as_dict(),
                        "kind": "non-minimal-recorded-period",
                    },
                ),
            )
        return (
            Finding(
                rule_id=self.rule_id,
                category=self.category,
                severity=Severity.WARNING,
                message=(
                    f"Recorded fundamental repeat {recorded.warp}x{recorded.weft} is "
                    f"inconsistent with the computed period {computed.warp}x{computed.weft}."
                ),
                expected=(f"{computed.warp}x{computed.weft}",),
                actual=f"{recorded.warp}x{recorded.weft}",
                evidence={
                    "recorded_fundamental": recorded.as_dict(),
                    "computed_fundamental": computed.as_dict(),
                    "kind": "inconsistent-recorded-period",
                },
            ),
        )


@dataclass(frozen=True, slots=True)
class RepeatCompatibilityRule:
    rule_id: str = "VAL-REP-003"
    category: RuleCategory = RuleCategory.REPEAT
    scope: RuleScope = RuleScope.PATTERN
    severity: Severity = Severity.ERROR
    parameters: Mapping[str, Frozen] = field(default_factory=_empty_parameters)

    def evaluate(self, context: ValidationContext) -> tuple[Finding, ...]:
        findings: list[Finding] = []
        fundamental = context.fundamental_repeat
        declared = context.declared_repeat
        if fundamental is not None and not fundamental.divides(declared):
            findings.append(
                Finding(
                    rule_id=self.rule_id,
                    category=self.category,
                    severity=self.severity,
                    message=(
                        f"Fundamental repeat {fundamental.warp}x{fundamental.weft} does "
                        f"not divide declared repeat {declared.warp}x{declared.weft}."
                    ),
                    expected=(f"fundamental divides {declared.warp}x{declared.weft}",),
                    actual=f"{fundamental.warp}x{fundamental.weft}",
                    evidence={
                        "declared_repeat": declared.as_dict(),
                        "fundamental_repeat": fundamental.as_dict(),
                    },
                )
            )
        axes_swapped = swaps_repeat_axes(context.transformations)
        compatibility = structural_repeat_compatibility(
            context.generator_family,
            context.generator_variant,
            context.generator_parameters,
            declared,
            axes_swapped=axes_swapped,
        )
        if compatibility is not None:
            if compatibility.compatible is False:
                expected_message = compatibility.reason
                findings.append(
                    Finding(
                        rule_id=self.rule_id,
                        category=self.category,
                        severity=self.severity,
                        message=(
                            f"Declared repeat {declared.warp}x{declared.weft} is "
                            f"incompatible with the generator metadata: {expected_message}."
                        ),
                        expected=(expected_message,),
                        actual=f"{declared.warp}x{declared.weft}",
                        evidence={
                            "declared_repeat": declared.as_dict(),
                            "generator_family": context.generator_family,
                            "generator_variant": context.generator_variant,
                            "axes_swapped": axes_swapped,
                            "reason": expected_message,
                        },
                    )
                )
            elif compatibility.compatible is None:
                findings.append(
                    Finding(
                        rule_id=self.rule_id,
                        category=self.category,
                        severity=Severity.INFO,
                        message=(
                            "Declared repeat compatibility could not be decided: "
                            f"{compatibility.reason}."
                        ),
                        expected=("known generator family/variant",),
                        actual=f"{context.generator_family}/{context.generator_variant}",
                        evidence={
                            "declared_repeat": declared.as_dict(),
                            "generator_family": context.generator_family,
                            "generator_variant": context.generator_variant,
                            "axes_swapped": axes_swapped,
                            "reason": compatibility.reason,
                        },
                        inconclusive=True,
                    )
                )
        return tuple(findings)
