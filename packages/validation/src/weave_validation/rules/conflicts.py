"""Known constraint conflict classes VAL-CON-001 (P3 T3.5)."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from types import MappingProxyType

from weave_domain.diagnostics import Severity
from weave_domain.repeat import analyze_repeat

from weave_validation.rules._util import (
    bounded_coordinates,
    required_shafts_and_treadles,
    structural_float_minima,
    symmetry_mismatches,
)
from weave_validation.types import (
    Finding,
    Frozen,
    RuleCategory,
    RuleScope,
    SymmetryMode,
    ValidationContext,
    freeze_evidence,
)

_TRANSFORMS = {
    "horizontal": "M[j,i] == M[P-1-j,i]",
    "vertical": "M[j,i] == M[j,E-1-i]",
    "point": "M[j,i] == M[P-1-j,E-1-i]",
    "both": "M[j,i] == M[P-1-j,i] and M[j,i] == M[j,E-1-i]",
}

_MODE_FOR_SYMMETRY = {
    SymmetryMode.HORIZONTAL: "horizontal",
    SymmetryMode.VERTICAL: "vertical",
    SymmetryMode.POINT: "point",
    SymmetryMode.BOTH: "both",
}


def _empty_parameters() -> Mapping[str, Frozen]:
    return MappingProxyType({})


@dataclass(frozen=True, slots=True)
class ConstraintConflictRule:
    rule_id: str = "VAL-CON-001"
    category: RuleCategory = RuleCategory.CONFLICT
    scope: RuleScope = RuleScope.PATTERN
    severity: Severity = Severity.ERROR
    parameters: Mapping[str, Frozen] = field(default_factory=_empty_parameters)

    def evaluate(self, context: ValidationContext) -> tuple[Finding, ...]:
        findings: list[Finding] = []
        findings.extend(self._contradictory_constraints(context))
        findings.extend(self._float_minima(context))
        findings.extend(self._symmetry_incompatibility(context))
        findings.extend(self._repeat_conflict(context))
        findings.extend(self._shaft_treadle_caps(context))
        findings.extend(self._yarn_sequences(context))
        return tuple(findings)

    def _contradictory_constraints(
        self, context: ValidationContext
    ) -> list[Finding]:
        findings: list[Finding] = []
        for conflict in context.constraint_conflicts:
            findings.append(
                Finding(
                    rule_id=self.rule_id,
                    category=self.category,
                    severity=self.severity,
                    message=f"Contradictory constraints: {conflict}.",
                    expected=("one consistent value per constraint",),
                    actual=conflict,
                    evidence={
                        "class": "contradictory-constraints",
                        "detail": conflict,
                        "constraint": conflict,
                    },
                )
            )
        return findings

    def _float_minima(self, context: ValidationContext) -> list[Finding]:
        constraints = context.constraints
        requested = (
            ("max_float_warp", constraints.max_float_warp),
            ("max_float_weft", constraints.max_float_weft),
        )
        if all(value is None for _, value in requested):
            return []
        minima = structural_float_minima(
            context.generator_family,
            context.generator_variant,
            context.generator_parameters,
        )
        if minima is None:
            if context.generator_family is None:
                # No structure metadata was declared, so the structural-minimum
                # conflict class has nothing to compare against.
                return []
            reason = (
                f"no proven structural minimum for "
                f"{context.generator_family}/{context.generator_variant}"
            )
            findings: list[Finding] = []
            for name, value in requested:
                if value is None:
                    continue
                findings.append(
                    Finding(
                        rule_id=self.rule_id,
                        category=self.category,
                        severity=Severity.INFO,
                        message=(
                            f"Constraint {name}={value} could not be checked "
                            f"against a proven structural minimum: {reason}."
                        ),
                        expected=("proven structural minimum",),
                        actual="undecidable",
                        evidence={
                            "class": "float-minimum-undecidable",
                            "constraint": name,
                            "limit": value,
                            "generator_family": context.generator_family,
                            "generator_variant": context.generator_variant,
                            "reason": reason,
                            "decision_bound": {
                                "max_coordinates": context.options.max_coordinates,
                                "max_findings_per_rule": (
                                    context.options.max_findings_per_rule
                                ),
                            },
                        },
                        suggested_action=(
                            "Add a proven structural definition or review the "
                            "constraint manually; the validator will not claim "
                            "the constraint conflict-free."
                        ),
                        inconclusive=True,
                    )
                )
            return findings
        warp_min, weft_min = minima
        findings = []
        if constraints.max_float_warp is not None and constraints.max_float_warp < warp_min:
            findings.append(
                Finding(
                    rule_id=self.rule_id,
                    category=self.category,
                    severity=self.severity,
                    message=(
                        f"max_float_warp={constraints.max_float_warp} is below the "
                        f"structural minimum {warp_min} for "
                        f"{context.generator_family}/{context.generator_variant}."
                    ),
                    expected=(f">= {warp_min}",),
                    actual=str(constraints.max_float_warp),
                    evidence={
                        "class": "float-minimum",
                        "constraint": "max_float_warp",
                        "limit": constraints.max_float_warp,
                        "minimum": warp_min,
                        "generator_family": context.generator_family,
                        "generator_variant": context.generator_variant,
                    },
                )
            )
        if constraints.max_float_weft is not None and constraints.max_float_weft < weft_min:
            findings.append(
                Finding(
                    rule_id=self.rule_id,
                    category=self.category,
                    severity=self.severity,
                    message=(
                        f"max_float_weft={constraints.max_float_weft} is below the "
                        f"structural minimum {weft_min} for "
                        f"{context.generator_family}/{context.generator_variant}."
                    ),
                    expected=(f">= {weft_min}",),
                    actual=str(constraints.max_float_weft),
                    evidence={
                        "class": "float-minimum",
                        "constraint": "max_float_weft",
                        "limit": constraints.max_float_weft,
                        "minimum": weft_min,
                        "generator_family": context.generator_family,
                        "generator_variant": context.generator_variant,
                    },
                )
            )
        return findings

    def _symmetry_incompatibility(self, context: ValidationContext) -> list[Finding]:
        mode = _MODE_FOR_SYMMETRY.get(context.constraints.symmetry)
        if mode is None:
            return []
        mismatches = symmetry_mismatches(context.matrix, mode)
        if not mismatches:
            return []
        sample, omitted = bounded_coordinates(
            tuple(item[0] for item in mismatches), context.options.max_coordinates
        )
        return [
            Finding(
                rule_id=self.rule_id,
                category=self.category,
                severity=self.severity,
                message=(
                    f"Requested symmetry {context.constraints.symmetry.value!r} is "
                    f"incompatible with the generated matrix "
                    f"({len(mismatches)} mismatching cell(s))."
                ),
                expected=("matrix satisfying the requested symmetry",),
                actual=f"{len(mismatches)} mismatching cell(s)",
                coordinates=sample,
                evidence={
                    "class": "symmetry-incompatibility",
                    "constraint": "symmetry",
                    "mode": context.constraints.symmetry.value,
                    "transform": _TRANSFORMS[mode],
                    "dimensions": context.dimensions.as_dict(),
                    "mismatch_count": len(mismatches),
                    "omitted_coordinates": omitted,
                    "decision_bound": {
                        "max_coordinates": context.options.max_coordinates,
                    },
                },
                total_occurrences=len(mismatches),
            )
        ]

    def _repeat_conflict(self, context: ValidationContext) -> list[Finding]:
        analysis = analyze_repeat(context.matrix, context.declared_repeat)
        if analysis.ok:
            return []
        return [
            Finding(
                rule_id=self.rule_id,
                category=self.category,
                severity=self.severity,
                message=(
                    "Declared repeat is not a valid exact tiling of the matrix: "
                    + "; ".join(analysis.diagnostics)
                ),
                expected=("exact whole-number tiling of the declared repeat",),
                actual="; ".join(analysis.diagnostics),
                evidence=freeze_evidence(
                    {
                        "class": "repeat-tiling",
                        "constraint": "declared_repeat",
                        "declared_repeat": context.declared_repeat.as_dict(),
                        "dimensions": context.dimensions.as_dict(),
                        "fundamental_repeat": analysis.fundamental.as_dict(),
                        "diagnostics": list(analysis.diagnostics),
                        "decision_bound": {
                            "max_coordinates": context.options.max_coordinates,
                        },
                    }
                ),
            )
        ]

    def _shaft_treadle_caps(self, context: ValidationContext) -> list[Finding]:
        constraints = context.constraints
        check_shafts = constraints.max_shafts is not None
        check_treadles = (
            constraints.max_treadles is not None and constraints.max_treadles > 0
        )
        if not (check_shafts or check_treadles):
            return []
        required_shafts, required_treadles = required_shafts_and_treadles(
            context.matrix
        )
        findings: list[Finding] = []
        if constraints.max_shafts is not None and constraints.max_shafts < required_shafts:
            findings.append(
                Finding(
                    rule_id=self.rule_id,
                    category=self.category,
                    severity=self.severity,
                    message=(
                        f"max_shafts={constraints.max_shafts} is below the known "
                        f"minimum {required_shafts} distinct shaft signatures."
                    ),
                    expected=(f">= {required_shafts}",),
                    actual=str(constraints.max_shafts),
                    evidence={
                        "class": "shaft-cap",
                        "constraint": "max_shafts",
                        "required": required_shafts,
                        "limit": constraints.max_shafts,
                        "decision_bound": {
                            "max_coordinates": context.options.max_coordinates,
                        },
                    },
                )
            )
        if (
            constraints.max_treadles is not None
            and constraints.max_treadles > 0
            and constraints.max_treadles < required_treadles
        ):
            findings.append(
                Finding(
                    rule_id=self.rule_id,
                    category=self.category,
                    severity=self.severity,
                    message=(
                        f"max_treadles={constraints.max_treadles} is below the known "
                        f"minimum {required_treadles} distinct lift sets."
                    ),
                    expected=(f">= {required_treadles}",),
                    actual=str(constraints.max_treadles),
                    evidence={
                        "class": "treadle-cap",
                        "constraint": "max_treadles",
                        "required": required_treadles,
                        "limit": constraints.max_treadles,
                        "decision_bound": {
                            "max_coordinates": context.options.max_coordinates,
                        },
                    },
                )
            )
        return findings

    def _yarn_sequences(self, context: ValidationContext) -> list[Finding]:
        findings: list[Finding] = []
        declared = context.declared_repeat
        for yarn in context.yarn_systems:
            axis = declared.warp if yarn.system == "warp" else declared.weft
            for name, sequence in (
                ("colour_repeat", yarn.colour_repeat),
                ("repeat_sequence", yarn.repeat_sequence),
            ):
                length = len(sequence)
                if length and axis % length != 0 and length % axis != 0:
                    findings.append(
                        Finding(
                            rule_id=self.rule_id,
                            category=self.category,
                            severity=self.severity,
                            message=(
                                f"{yarn.system} {name} length {length} is incompatible "
                                f"with declared repeat axis {axis}."
                            ),
                            expected=(f"length divides {axis} or is a multiple of {axis}",),
                            actual=str(length),
                            evidence={
                                "class": "yarn-sequence-length",
                                "constraint": f"{yarn.system}.{name}",
                                "system": yarn.system,
                                "sequence": name,
                                "length": length,
                                "axis": axis,
                                "decision_bound": {
                                    "max_coordinates": context.options.max_coordinates,
                                },
                            },
                        )
                    )
            if yarn.colour_repeat and yarn.colours:
                missing = sorted(
                    {
                        colour
                        for colour in yarn.colour_repeat
                        if colour not in yarn.colours
                    }
                )
                if missing:
                    findings.append(
                        Finding(
                            rule_id=self.rule_id,
                            category=self.category,
                            severity=self.severity,
                            message=(
                                f"{yarn.system} colour_repeat references colour(s) "
                                f"not listed in yarn colours: {', '.join(missing)}."
                            ),
                            expected=("every colour_repeat entry is listed in colours",),
                            actual=", ".join(missing),
                            evidence=freeze_evidence(
                                {
                                    "class": "colour-sequence-membership",
                                    "constraint": f"{yarn.system}.colour_repeat",
                                    "system": yarn.system,
                                    "missing_colours": missing,
                                    "listed_colours": list(yarn.colours),
                                    "decision_bound": {
                                        "max_coordinates": (
                                            context.options.max_coordinates
                                        ),
                                    },
                                }
                            ),
                        )
                    )
        return findings
