from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from types import MappingProxyType
from typing import Any

import pytest
from weave_domain import Matrix, Repeat
from weave_domain.diagnostics import Severity
from weave_patterns.artifact import Frozen
from weave_validation import (
    Finding,
    RuleCategory,
    RuleScope,
    ValidationContext,
)

PLAIN_2X2 = ("10", "01")
PLAIN_4X4 = ("1010", "0101", "1010", "0101")
BASKET_4X4 = ("1100", "1100", "0011", "0011")
TWILL_2_2 = ("1100", "0110", "0011", "1001")
TWILL_2_1 = ("110", "011", "101")
SATIN_5 = ("01111", "11011", "11110", "10111", "11101")


@dataclass(frozen=True, slots=True)
class SyntheticRule:
    """Configurable stateless rule for framework tests."""

    rule_id: str
    handler: Callable[[ValidationContext], Any]
    category: RuleCategory = RuleCategory.MATRIX
    scope: RuleScope = RuleScope.PATTERN
    severity: Severity = Severity.ERROR
    parameters: dict[str, Any] = field(default_factory=dict)

    def evaluate(self, context: ValidationContext) -> Sequence[Finding]:
        result: Sequence[Finding] = self.handler(context)
        return result


def make_finding(
    rule_id: str = "VAL-SYN-001",
    *,
    severity: Severity = Severity.ERROR,
    message: str = "synthetic finding",
    category: RuleCategory = RuleCategory.MATRIX,
    coordinates: tuple[Any, ...] = (),
    total_occurrences: int = 1,
    inconclusive: bool = False,
    evidence: dict[str, object] | None = None,
) -> Finding:
    return Finding(
        rule_id=rule_id,
        category=category,
        severity=severity,
        message=message,
        coordinates=coordinates,
        total_occurrences=total_occurrences,
        inconclusive=inconclusive,
        evidence=evidence or {},
    )


@pytest.fixture
def raw_context() -> Callable[..., ValidationContext]:
    def build(
        rows: Sequence[str] | Matrix = PLAIN_2X2,
        repeat: tuple[int, int] | Repeat | None = None,
        **kwargs: Any,
    ) -> ValidationContext:
        matrix = rows if isinstance(rows, Matrix) else Matrix.from_rows(rows)
        if isinstance(repeat, Repeat):
            declared = repeat
        elif repeat is not None:
            declared = Repeat(warp=repeat[0], weft=repeat[1])
        else:
            declared = Repeat(warp=matrix.columns, weft=matrix.rows)
        return ValidationContext.from_raw(matrix, declared, **kwargs)

    return build


@pytest.fixture
def empty_parameters() -> MappingProxyType[str, Frozen]:
    return MappingProxyType({})
