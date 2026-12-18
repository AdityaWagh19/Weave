from __future__ import annotations

from collections.abc import Callable, Sequence
from typing import Any

from weave_domain import Boundary, Matrix, Repeat
from weave_domain.diagnostics import Severity, ValidationStatus
from weave_validation import (
    CyclicFloatRule,
    RuleRegistry,
    ValidationConstraints,
    ValidationContext,
    ValidationOptions,
    WarpFloatRule,
    WeftFloatRule,
    validate_context,
)

FLOAT_RULES = RuleRegistry([WarpFloatRule(), WeftFloatRule(), CyclicFloatRule()])
ONLY_LINEAR_WARP = RuleRegistry([WarpFloatRule()])
ONLY_LINEAR_WEFT = RuleRegistry([WeftFloatRule()])
ONLY_CYCLIC = RuleRegistry([CyclicFloatRule()])


def _context(
    rows: Sequence[str] | Matrix,
    *,
    constraints: ValidationConstraints | None = None,
    options: ValidationOptions | None = None,
) -> ValidationContext:
    matrix = rows if isinstance(rows, Matrix) else Matrix.from_rows(rows)
    return ValidationContext.from_raw(
        matrix,
        Repeat(warp=matrix.columns, weft=matrix.rows),
        constraints=constraints,
        options=options,
    )


def test_warp_run_of_k_is_legal_but_k_plus_one_is_invalid() -> None:
    for limit in (1, 2, 3, 4):
        legal = ["0"] + ["1"] * limit
        report = validate_context(
            _context(
                tuple(legal),
                constraints=ValidationConstraints(max_float_warp=limit),
                options=ValidationOptions(boundary=Boundary.LINEAR),
            ),
            registry=ONLY_LINEAR_WARP,
        )
        assert report.status == ValidationStatus.VALID

        violating = ["0"] + ["1"] * (limit + 1)
        report = validate_context(
            _context(
                tuple(violating),
                constraints=ValidationConstraints(max_float_warp=limit),
                options=ValidationOptions(boundary=Boundary.LINEAR),
            ),
            registry=ONLY_LINEAR_WARP,
        )
        assert report.status == ValidationStatus.INVALID
        (finding,) = report.findings
        assert finding.rule_id == "VAL-FLT-001"
        assert finding.coordinates[0].to_document() == {"pick": limit + 1, "end": 0}
        assert finding.span is not None
        assert finding.span.start.to_document() == {"pick": 1, "end": 0}
        assert finding.span.end.to_document() == {"pick": limit + 1, "end": 0}
        assert finding.boundary_crossing is False
        assert finding.evidence["length"] == limit + 1
        assert finding.evidence["limit"] == limit


def test_weft_run_of_k_zeroes_is_legal_but_k_plus_one_is_invalid() -> None:
    for limit in (1, 2, 3, 4):
        legal = ("1" + "0" * limit,)
        report = validate_context(
            _context(
                legal,
                constraints=ValidationConstraints(max_float_weft=limit),
                options=ValidationOptions(boundary=Boundary.LINEAR),
            ),
            registry=ONLY_LINEAR_WEFT,
        )
        assert report.status == ValidationStatus.VALID

        violating = ("1" + "0" * (limit + 1),)
        report = validate_context(
            _context(
                violating,
                constraints=ValidationConstraints(max_float_weft=limit),
                options=ValidationOptions(boundary=Boundary.LINEAR),
            ),
            registry=ONLY_LINEAR_WEFT,
        )
        assert report.status == ValidationStatus.INVALID
        (finding,) = report.findings
        assert finding.rule_id == "VAL-FLT-002"
        assert finding.coordinates[0].to_document() == {"pick": 0, "end": limit + 1}
        assert finding.span is not None
        assert finding.span.start.to_document() == {"pick": 0, "end": 1}
        assert finding.span.end.to_document() == {"pick": 0, "end": limit + 1}
        assert finding.boundary_crossing is False
        assert finding.evidence["direction"] == "weft"


def test_weft_float_counts_zeroes_not_ones() -> None:
    legal = _context(
        ("111", "000"),
        constraints=ValidationConstraints(max_float_weft=3),
        options=ValidationOptions(boundary=Boundary.LINEAR),
    )
    assert validate_context(legal, registry=ONLY_LINEAR_WEFT).status == ValidationStatus.VALID
    report = validate_context(
        _context(
            ("111", "000"),
            constraints=ValidationConstraints(max_float_weft=2),
            options=ValidationOptions(boundary=Boundary.LINEAR),
        ),
        registry=ONLY_LINEAR_WEFT,
    )
    (finding,) = report.findings
    assert finding.rule_id == "VAL-FLT-002"
    assert finding.coordinates[0].to_document() == {"pick": 1, "end": 2}
    assert finding.evidence["length"] == 3


def test_k_is_legal_in_both_linear_and_cyclic_scopes() -> None:
    context = _context(
        ("1100", "0110", "0011", "1001"),
        constraints=ValidationConstraints(max_float_warp=2, max_float_weft=2),
    )
    report = validate_context(context, registry=FLOAT_RULES)
    assert report.status == ValidationStatus.VALID
    assert report.findings == ()


def test_directional_limits_are_independent() -> None:
    rows = ("1111", "1000", "1000", "1000")
    linear = ValidationOptions(boundary=Boundary.LINEAR)
    warp_only = validate_context(
        _context(
            rows,
            constraints=ValidationConstraints(max_float_warp=3, max_float_weft=3),
            options=linear,
        ),
        registry=FLOAT_RULES,
    )
    assert warp_only.status == ValidationStatus.INVALID
    assert [finding.rule_id for finding in warp_only.findings] == ["VAL-FLT-001"]
    assert warp_only.findings[0].evidence["length"] == 4
    assert warp_only.findings[0].coordinates[0].to_document() == {"pick": 3, "end": 0}

    weft_only = validate_context(
        _context(
            rows,
            constraints=ValidationConstraints(max_float_warp=4, max_float_weft=2),
            options=linear,
        ),
        registry=FLOAT_RULES,
    )
    assert weft_only.status == ValidationStatus.INVALID
    assert [finding.rule_id for finding in weft_only.findings] == [
        "VAL-FLT-002",
        "VAL-FLT-002",
        "VAL-FLT-002",
    ]
    assert all(
        finding.evidence["direction"] == "weft" for finding in weft_only.findings
    )


def test_cyclic_warp_run_wraps_across_boundary() -> None:
    context = _context(
        ("1", "1", "0", "1"),
        constraints=ValidationConstraints(max_float_warp=2),
    )
    report = validate_context(context, registry=FLOAT_RULES)
    assert report.status == ValidationStatus.INVALID
    assert [finding.rule_id for finding in report.findings] == ["VAL-FLT-003"]
    finding = report.findings[0]
    assert finding.coordinates[0].to_document() == {"pick": 1, "end": 0}
    assert finding.span is not None
    assert finding.span.start.to_document() == {"pick": 3, "end": 0}
    assert finding.span.end.to_document() == {"pick": 1, "end": 0}
    assert finding.boundary_crossing is True
    assert finding.evidence["boundary"] == "cyclic"
    assert finding.evidence["wraps"] is True
    assert finding.evidence["length"] == 3
    assert finding.evidence["limit"] == 2
    assert finding.evidence["direction"] == "warp"
    assert finding.evidence["constraint"] == "max_float_warp"


def test_cyclic_weft_run_wraps_across_boundary() -> None:
    context = _context(
        ("0110",),
        constraints=ValidationConstraints(max_float_weft=1),
    )
    report = validate_context(context, registry=FLOAT_RULES)
    assert report.status == ValidationStatus.INVALID
    assert [finding.rule_id for finding in report.findings] == ["VAL-FLT-003"]
    finding = report.findings[0]
    assert finding.coordinates[0].to_document() == {"pick": 0, "end": 0}
    assert finding.span is not None
    assert finding.span.start.to_document() == {"pick": 0, "end": 3}
    assert finding.span.end.to_document() == {"pick": 0, "end": 0}
    assert finding.boundary_crossing is True
    assert finding.evidence["wraps"] is True
    assert finding.evidence["length"] == 2
    assert finding.evidence["direction"] == "weft"


def test_uniform_column_cyclic_length_is_capped_at_cycle_length() -> None:
    context = _context(
        ("1", "1", "1"),
        constraints=ValidationConstraints(max_float_warp=2),
    )
    report = validate_context(context, registry=FLOAT_RULES)
    assert report.status == ValidationStatus.INVALID
    findings = {finding.rule_id: finding for finding in report.findings}
    assert set(findings) == {"VAL-FLT-001", "VAL-FLT-003"}
    linear = findings["VAL-FLT-001"]
    cyclic = findings["VAL-FLT-003"]
    assert linear.evidence["boundary"] == "linear"
    assert linear.evidence["length"] == 3
    assert linear.boundary_crossing is False
    assert linear.coordinates[0].to_document() == {"pick": 2, "end": 0}
    assert cyclic.evidence["boundary"] == "cyclic"
    assert cyclic.evidence["length"] == 3
    assert cyclic.boundary_crossing is True
    assert cyclic.evidence["wraps"] is True
    assert cyclic.coordinates[0].to_document() == {"pick": 2, "end": 0}


def test_uniform_row_cyclic_length_is_capped_at_cycle_length() -> None:
    context = _context(
        ("000",),
        constraints=ValidationConstraints(max_float_weft=2),
    )
    report = validate_context(context, registry=FLOAT_RULES)
    findings = {finding.rule_id: finding for finding in report.findings}
    assert set(findings) == {"VAL-FLT-002", "VAL-FLT-003"}
    assert findings["VAL-FLT-002"].evidence["length"] == 3
    assert findings["VAL-FLT-003"].evidence["length"] == 3
    assert findings["VAL-FLT-003"].boundary_crossing is True
    assert findings["VAL-FLT-003"].coordinates[0].to_document() == {
        "pick": 0,
        "end": 2,
    }


def test_both_scope_reports_linear_and_cyclic_findings_separately() -> None:
    context = _context(
        ("1100", "0110", "0011", "1001"),
        constraints=ValidationConstraints(max_float_warp=1, max_float_weft=1),
    )
    report = validate_context(context, registry=FLOAT_RULES)
    assert report.status == ValidationStatus.INVALID
    by_rule: dict[str, list[Any]] = {}
    for finding in report.findings:
        by_rule.setdefault(finding.rule_id, []).append(finding)
    assert len(by_rule["VAL-FLT-001"]) == 3
    assert len(by_rule["VAL-FLT-002"]) == 3
    assert len(by_rule["VAL-FLT-003"]) == 8
    assert all(
        finding.evidence["boundary"] == "linear"
        for finding in by_rule["VAL-FLT-001"] + by_rule["VAL-FLT-002"]
    )
    assert all(
        finding.evidence["boundary"] == "cyclic" for finding in by_rule["VAL-FLT-003"]
    )
    assert any(finding.boundary_crossing for finding in by_rule["VAL-FLT-003"])


def test_linear_and_cyclic_boundary_options_select_rule_scopes() -> None:
    rows = ("1", "1", "0", "1")
    constraints = ValidationConstraints(max_float_warp=2)
    linear = validate_context(
        _context(
            rows,
            constraints=constraints,
            options=ValidationOptions(boundary=Boundary.LINEAR),
        ),
        registry=FLOAT_RULES,
    )
    assert linear.status == ValidationStatus.VALID
    assert linear.findings == ()

    cyclic = validate_context(
        _context(
            rows,
            constraints=constraints,
            options=ValidationOptions(boundary=Boundary.CYCLIC),
        ),
        registry=FLOAT_RULES,
    )
    assert cyclic.status == ValidationStatus.INVALID
    assert [finding.rule_id for finding in cyclic.findings] == ["VAL-FLT-003"]

    both = validate_context(
        _context(
            rows,
            constraints=constraints,
            options=ValidationOptions(boundary=Boundary.BOTH),
        ),
        registry=FLOAT_RULES,
    )
    assert both.status == ValidationStatus.INVALID
    assert [finding.rule_id for finding in both.findings] == ["VAL-FLT-003"]


def test_require_periodic_repeat_forces_both_scopes() -> None:
    context = _context(
        ("1", "1", "0", "1"),
        constraints=ValidationConstraints(
            max_float_warp=2,
            require_periodic_repeat=True,
        ),
        options=ValidationOptions(boundary=Boundary.LINEAR),
    )
    report = validate_context(context, registry=FLOAT_RULES)
    assert report.boundary == Boundary.BOTH
    assert report.options.boundary == Boundary.BOTH
    assert report.status == ValidationStatus.INVALID
    (finding,) = report.findings
    assert finding.rule_id == "VAL-FLT-003"
    assert finding.evidence["boundary"] == "cyclic"


def test_float_findings_are_bounded_on_large_uniform_matrix() -> None:
    matrix = Matrix.from_rows(tuple("1" * 16 for _ in range(16)))
    context = ValidationContext.from_raw(
        matrix,
        Repeat(warp=16, weft=16),
        constraints=ValidationConstraints(max_float_warp=1, max_float_weft=1),
        options=ValidationOptions(max_findings_per_rule=3, max_coordinates=2),
    )
    report = validate_context(context, registry=FLOAT_RULES)
    assert report.status == ValidationStatus.INVALID
    for rule_id in ("VAL-FLT-001", "VAL-FLT-003"):
        findings = [finding for finding in report.findings if finding.rule_id == rule_id]
        assert len(findings) == 4
        assert findings[-1].evidence["failure"] == "finding-bound"
        assert findings[-1].total_occurrences == 13
    for finding in report.findings:
        assert len(finding.coordinates) <= 2


def test_float_rules_without_constraints_do_nothing(
    raw_context: Callable[..., ValidationContext],
) -> None:
    report = validate_context(
        raw_context(rows=("111", "111", "111")),
        registry=FLOAT_RULES,
    )
    assert report.status == ValidationStatus.VALID
    assert report.findings == ()


def test_float_violation_evidence_has_expected_fields() -> None:
    report = validate_context(
        _context(
            ("100",),
            constraints=ValidationConstraints(max_float_weft=1),
            options=ValidationOptions(boundary=Boundary.LINEAR),
        ),
        registry=ONLY_LINEAR_WEFT,
    )
    (finding,) = report.findings
    assert finding.category.value == "float"
    assert finding.severity == Severity.ERROR
    assert set(finding.evidence) == {
        "constraint",
        "direction",
        "boundary",
        "length",
        "limit",
        "wraps",
        "first_violating_coordinate",
        "span_start",
        "span_end",
    }
    assert finding.expected == ("<= 1",)
    assert finding.actual == "2"
    assert finding.suggested_action is not None
