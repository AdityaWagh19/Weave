"""Float validation rules VAL-FLT-001..003 (P3 T3.3, D-02)."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from types import MappingProxyType

from weave_domain.diagnostics import Severity
from weave_domain.floats import Boundary, check_floats

from weave_validation.rules._util import float_violation_finding
from weave_validation.types import (
    Finding,
    Frozen,
    RuleCategory,
    RuleScope,
    ValidationContext,
)


def _empty_parameters() -> Mapping[str, Frozen]:
    return MappingProxyType({})


@dataclass(frozen=True, slots=True)
class WarpFloatRule:
    """Linear warp-over float runs (``VAL-FLT-001``)."""

    rule_id: str = "VAL-FLT-001"
    category: RuleCategory = RuleCategory.FLOAT
    scope: RuleScope = RuleScope.PATTERN
    severity: Severity = Severity.ERROR
    parameters: Mapping[str, Frozen] = field(default_factory=_empty_parameters)

    def evaluate(self, context: ValidationContext) -> tuple[Finding, ...]:
        limit = context.constraints.max_float_warp
        if limit is None or context.options.boundary == Boundary.CYCLIC:
            return ()
        report = check_floats(
            context.matrix,
            max_warp=limit,
            max_weft=None,
            boundary=Boundary.LINEAR,
        )
        return tuple(
            float_violation_finding(
                rule_id=self.rule_id,
                boundary=Boundary.LINEAR,
                run=violation.run,
                limit=limit,
                rows=context.matrix.rows,
                columns=context.matrix.columns,
            )
            for violation in report.violations
        )


@dataclass(frozen=True, slots=True)
class WeftFloatRule:
    """Linear weft-over float runs (``VAL-FLT-002``)."""

    rule_id: str = "VAL-FLT-002"
    category: RuleCategory = RuleCategory.FLOAT
    scope: RuleScope = RuleScope.PATTERN
    severity: Severity = Severity.ERROR
    parameters: Mapping[str, Frozen] = field(default_factory=_empty_parameters)

    def evaluate(self, context: ValidationContext) -> tuple[Finding, ...]:
        limit = context.constraints.max_float_weft
        if limit is None or context.options.boundary == Boundary.CYCLIC:
            return ()
        report = check_floats(
            context.matrix,
            max_warp=None,
            max_weft=limit,
            boundary=Boundary.LINEAR,
        )
        return tuple(
            float_violation_finding(
                rule_id=self.rule_id,
                boundary=Boundary.LINEAR,
                run=violation.run,
                limit=limit,
                rows=context.matrix.rows,
                columns=context.matrix.columns,
            )
            for violation in report.violations
        )


@dataclass(frozen=True, slots=True)
class CyclicFloatRule:
    """Cyclic repeat-boundary float runs (``VAL-FLT-003``)."""

    rule_id: str = "VAL-FLT-003"
    category: RuleCategory = RuleCategory.FLOAT
    scope: RuleScope = RuleScope.PATTERN
    severity: Severity = Severity.ERROR
    parameters: Mapping[str, Frozen] = field(default_factory=_empty_parameters)

    def evaluate(self, context: ValidationContext) -> tuple[Finding, ...]:
        if context.options.boundary == Boundary.LINEAR:
            return ()
        max_warp = context.constraints.max_float_warp
        max_weft = context.constraints.max_float_weft
        if max_warp is None and max_weft is None:
            return ()
        report = check_floats(
            context.matrix,
            max_warp=max_warp,
            max_weft=max_weft,
            boundary=Boundary.CYCLIC,
        )
        findings: list[Finding] = []
        for violation in report.violations:
            direction_limit = (
                max_warp if violation.direction.value == "warp" else max_weft
            )
            if direction_limit is None:
                continue
            findings.append(
                float_violation_finding(
                    rule_id=self.rule_id,
                    boundary=Boundary.CYCLIC,
                    run=violation.run,
                    limit=direction_limit,
                    rows=context.matrix.rows,
                    columns=context.matrix.columns,
                )
            )
        return tuple(findings)
