from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from types import MappingProxyType, SimpleNamespace
from typing import Any

import pytest
from conftest import SyntheticRule, make_finding
from weave_domain import Boundary, Matrix, Repeat
from weave_domain.diagnostics import Severity, ValidationStatus
from weave_validation import (
    DEFAULT_REGISTRY,
    ENCODING,
    RULE_SET_VERSION,
    ConstraintRecord,
    Coordinate,
    Finding,
    FindingSpan,
    RuleCategory,
    RuleRegistry,
    RuleScope,
    ValidationConfigError,
    ValidationConstraints,
    ValidationContext,
    ValidationOptions,
    ValidationReportError,
    validate_context,
    validate_pattern_from_ir,
)


def _context(raw_context: Callable[..., ValidationContext], **kwargs: Any) -> ValidationContext:
    return raw_context(**kwargs)


def test_registry_orders_rules_by_rule_id_and_selects_scope() -> None:
    rule_b = SyntheticRule("VAL-BBB-001", lambda context: ())
    rule_a = SyntheticRule("VAL-AAA-001", lambda context: ())
    draft = SyntheticRule(
        "VAL-LOOM-001",
        lambda context: (),
        category=RuleCategory.CAPABILITY,
        scope=RuleScope.DRAFT,
    )
    simulation = SyntheticRule(
        "VAL-SIM-001",
        lambda context: (),
        category=RuleCategory.SIMULATION,
        scope=RuleScope.SIMULATION,
    )
    registry = RuleRegistry([rule_b, draft, rule_a, simulation])
    assert registry.rule_ids() == (
        "VAL-AAA-001",
        "VAL-BBB-001",
        "VAL-LOOM-001",
        "VAL-SIM-001",
    )
    assert registry.rule_ids(RuleScope.PATTERN) == ("VAL-AAA-001", "VAL-BBB-001")
    assert registry.rule_ids("draft") == ("VAL-LOOM-001",)
    assert [rule.rule_id for rule in registry.rules_for(RuleScope.SIMULATION)] == [
        "VAL-SIM-001"
    ]
    assert registry.rules_for("pattern") == (rule_a, rule_b)


def test_registry_default_pattern_rules_are_stable() -> None:
    assert DEFAULT_REGISTRY.rule_ids(RuleScope.PATTERN) == (
        "VAL-CON-001",
        "VAL-FLT-001",
        "VAL-FLT-002",
        "VAL-FLT-003",
        "VAL-MAT-001",
        "VAL-MAT-002",
        "VAL-MAT-003",
        "VAL-REP-001",
        "VAL-REP-002",
        "VAL-REP-003",
        "VAL-SYM-001",
        "VAL-SYM-002",
        "VAL-SYM-003",
        "VAL-SYM-004",
    )
    assert DEFAULT_REGISTRY.rule_ids(RuleScope.DRAFT) == ()
    assert DEFAULT_REGISTRY.rule_ids(RuleScope.SIMULATION) == ()
    document = DEFAULT_REGISTRY.rule_set_document()
    assert document["rule_set_version"] == RULE_SET_VERSION
    rules = document["rules"]
    assert isinstance(rules, list)
    assert len(rules) == 14
    parameters = {item["rule_id"]: item["parameters"] for item in rules}
    assert parameters["VAL-MAT-001"] == {}


def test_registry_rule_set_snapshot_is_immutable() -> None:
    mutable_parameters: dict[str, Any] = {"limit": 1}

    @dataclass(frozen=True, slots=True)
    class Rule:
        rule_id: str = "VAL-MUT-001"
        category: RuleCategory = RuleCategory.MATRIX
        scope: RuleScope = RuleScope.PATTERN
        severity: Severity = Severity.ERROR
        parameters: dict[str, Any] = field(default_factory=dict)

        def evaluate(self, context: ValidationContext) -> tuple[Finding, ...]:
            return ()

    rule = Rule(parameters=mutable_parameters)
    registry = RuleRegistry([rule])
    before_document = registry.rule_set_document()
    before_hash = registry.rule_set_hash()
    mutable_parameters["limit"] = 99
    assert registry.rule_set_document() == before_document
    assert registry.rule_set_hash() == before_hash
    assert before_document["rules"][0]["parameters"] == {"limit": 1}
    # Callers receive a fresh document that cannot mutate the snapshot.
    before_document["rules"][0]["parameters"]["limit"] = 5
    assert registry.rule_set_document()["rules"][0]["parameters"] == {"limit": 1}


@pytest.mark.parametrize(
    ("rule", "message"),
    [
        (SimpleNamespace(rule_id="BAD-001"), "stable validation rule ID"),
        (SimpleNamespace(rule_id="VAL-AB-001"), "stable validation rule ID"),
        (SimpleNamespace(rule_id="VAL-TOOLONGNAME-001"), "stable validation rule ID"),
        (
            SimpleNamespace(
                rule_id="VAL-X-001",
                category=RuleCategory.MATRIX,
                scope=RuleScope.PATTERN,
                severity=Severity.ERROR,
                parameters={},
                evaluate=lambda context: (),
            ),
            "stable validation rule ID",
        ),
    ],
)
def test_registry_rejects_invalid_rule_ids(rule: object, message: str) -> None:
    with pytest.raises(ValidationConfigError, match=message):
        RuleRegistry([rule])  # type: ignore[list-item]


def test_registry_validates_rule_contract_fields() -> None:
    good = dict(
        rule_id="VAL-AAA-001",
        category=RuleCategory.MATRIX,
        scope=RuleScope.PATTERN,
        severity=Severity.ERROR,
        parameters={},
        evaluate=lambda context: (),
    )
    bad_cases = [
        ({**good, "category": "matrix"}, "category must be RuleCategory"),
        ({**good, "scope": "pattern"}, "scope must be RuleScope"),
        ({**good, "severity": "error"}, "severity must be Severity"),
        ({**good, "parameters": []}, "parameters must be a mapping"),
        ({**good, "parameters": {"value": 1.5}}, "parameters are not canonical"),
        ({key: value for key, value in good.items() if key != "evaluate"}, "evaluate"),
    ]
    for fields, message in bad_cases:
        with pytest.raises(ValidationConfigError, match=message):
            RuleRegistry([SimpleNamespace(**fields)])
    duplicate = SimpleNamespace(**good)
    with pytest.raises(ValidationConfigError, match="duplicate validation rule"):
        RuleRegistry([duplicate, duplicate])


def test_registry_rejects_unknown_scope() -> None:
    with pytest.raises(ValidationConfigError, match="unsupported rule scope"):
        DEFAULT_REGISTRY.rules_for("unknown")


def test_engine_runs_rules_in_rule_id_order_and_orders_findings(raw_context: Any) -> None:
    execution_order: list[str] = []

    def first(context: ValidationContext) -> Sequence[Finding]:
        execution_order.append("VAL-BBB-001")
        return (
            make_finding(
                "VAL-BBB-001",
                coordinates=(Coordinate(1, 1),),
                message="later coordinate",
            ),
            make_finding(
                "VAL-BBB-001",
                coordinates=(Coordinate(0, 2),),
                message="earlier coordinate",
            ),
        )

    def second(context: ValidationContext) -> Sequence[Finding]:
        execution_order.append("VAL-AAA-001")
        return (make_finding("VAL-AAA-001", message="aa"),)

    registry = RuleRegistry(
        [
            SyntheticRule("VAL-BBB-001", first),
            SyntheticRule("VAL-AAA-001", second),
        ]
    )
    report = validate_context(_context(raw_context), registry=registry)
    assert execution_order == ["VAL-AAA-001", "VAL-BBB-001"]
    assert report.rules_evaluated == ("VAL-AAA-001", "VAL-BBB-001")
    assert [finding.rule_id for finding in report.findings] == [
        "VAL-AAA-001",
        "VAL-BBB-001",
        "VAL-BBB-001",
    ]
    bbb = [finding for finding in report.findings if finding.rule_id == "VAL-BBB-001"]
    assert [finding.message for finding in bbb] == [
        "earlier coordinate",
        "later coordinate",
    ]
    assert report.status == ValidationStatus.INVALID
    assert report.rule_ids_fired == ("VAL-AAA-001", "VAL-BBB-001")


@pytest.mark.parametrize(
    ("findings", "expected"),
    [
        ((), ValidationStatus.VALID),
        ((make_finding(severity=Severity.INFO),), ValidationStatus.VALID),
        ((make_finding(severity=Severity.WARNING),), ValidationStatus.VALID),
        (
            (make_finding(severity=Severity.INFO, inconclusive=True),),
            ValidationStatus.INCONCLUSIVE,
        ),
        (
            (make_finding(severity=Severity.WARNING, inconclusive=True),),
            ValidationStatus.INCONCLUSIVE,
        ),
        (
            (
                make_finding(severity=Severity.INFO, inconclusive=True),
                make_finding(severity=Severity.ERROR),
            ),
            ValidationStatus.INVALID,
        ),
        (
            (make_finding(severity=Severity.ERROR, inconclusive=True),),
            ValidationStatus.INVALID,
        ),
    ],
)
def test_status_aggregation_rules(
    raw_context: Callable[..., ValidationContext],
    findings: tuple[Finding, ...],
    expected: ValidationStatus,
) -> None:
    registry = RuleRegistry([SyntheticRule("VAL-AGG-001", lambda context: findings)])
    report = validate_context(raw_context(), registry=registry)
    assert report.status == expected
    assert report.ok is (expected == ValidationStatus.VALID)


def test_empty_rule_set_is_inconclusive_not_valid(
    raw_context: Callable[..., ValidationContext],
) -> None:
    report = validate_context(raw_context(), registry=RuleRegistry([]))
    assert report.status == ValidationStatus.INCONCLUSIVE
    assert report.rules_evaluated == ()
    assert report.findings == ()
    assert report.summary.total == 0
    summary = report.human_summary()
    assert "Status: inconclusive" in summary
    assert "Rules evaluated: (none)" in summary
    assert "did not establish" in summary


def test_scope_selection_yields_inconclusive_for_unimplemented_scopes(
    raw_context: Callable[..., ValidationContext],
) -> None:
    for scope in (RuleScope.DRAFT, RuleScope.SIMULATION):
        context = raw_context(scope=scope)
        report = validate_context(context, registry=DEFAULT_REGISTRY)
        assert report.scope == scope
        assert report.rules_evaluated == ()
        assert report.status == ValidationStatus.INCONCLUSIVE


def test_rule_exception_becomes_invalid_error_finding(
    raw_context: Callable[..., ValidationContext],
) -> None:
    def fail(context: ValidationContext) -> Sequence[Finding]:
        raise RuntimeError("boom")

    registry = RuleRegistry([SyntheticRule("VAL-ERR-001", fail)])
    report = validate_context(raw_context(), registry=registry)
    assert report.status == ValidationStatus.INVALID
    assert report.rules_evaluated == ("VAL-ERR-001",)
    (finding,) = report.findings
    assert finding.rule_id == "VAL-ERR-001"
    assert finding.severity == Severity.ERROR
    assert finding.category == RuleCategory.MATRIX
    assert "failed: RuntimeError" in finding.message
    assert finding.evidence["failure"] == "rule-exception"
    assert finding.evidence["exception"] == "RuntimeError"


@pytest.mark.parametrize(
    ("result", "expected_actual"),
    [
        (None, "None"),
        (42, "int"),
        (("not a finding",), "invalid finding value"),
    ],
)
def test_rule_contract_violations_become_invalid_error_findings(
    raw_context: Callable[..., ValidationContext],
    result: Any,
    expected_actual: str,
) -> None:
    def bad(context: ValidationContext) -> Any:
        return result

    registry = RuleRegistry([SyntheticRule("VAL-CNT-001", bad)])
    report = validate_context(raw_context(), registry=registry)
    assert report.status == ValidationStatus.INVALID
    (finding,) = report.findings
    assert finding.rule_id == "VAL-CNT-001"
    assert finding.severity == Severity.ERROR
    assert finding.actual == expected_actual
    assert finding.evidence["failure"] == "rule-contract"


def test_rule_may_return_any_iterable_of_findings(
    raw_context: Callable[..., ValidationContext],
) -> None:
    def gen(context: ValidationContext) -> Any:
        yield make_finding("VAL-GEN-001")

    registry = RuleRegistry([SyntheticRule("VAL-GEN-001", gen)])
    report = validate_context(raw_context(), registry=registry)
    assert report.status == ValidationStatus.INVALID
    assert [finding.rule_id for finding in report.findings] == ["VAL-GEN-001"]


def test_coordinate_bounds_cap_sample_but_keep_total(
    raw_context: Callable[..., ValidationContext],
) -> None:
    coordinates = tuple(Coordinate(pick=index, end=0) for index in range(100))
    finding = make_finding(
        "VAL-BND-001",
        coordinates=coordinates,
        total_occurrences=100,
    )
    registry = RuleRegistry([SyntheticRule("VAL-BND-001", lambda context: (finding,))])
    options = ValidationOptions(max_coordinates=5, max_findings_per_rule=10)
    report = validate_context(raw_context(options=options), registry=registry)
    (bounded,) = report.findings
    assert len(bounded.coordinates) == 5
    assert bounded.coordinates[0] == Coordinate(0, 0)
    assert bounded.coordinates[-1] == Coordinate(4, 0)
    assert bounded.total_occurrences == 100
    assert bounded.evidence["coordinates_omitted"] == 95


def test_finding_count_bound_keeps_ordered_sample_and_summary(
    raw_context: Callable[..., ValidationContext],
) -> None:
    findings = tuple(
        make_finding(
            "VAL-MNY-001",
            coordinates=(Coordinate(pick=index, end=0),),
            message=f"finding {index}",
            severity=Severity.ERROR if index == 9 else Severity.WARNING,
        )
        for index in range(10)
    )
    reversed_findings = tuple(reversed(findings))
    registry = RuleRegistry(
        [SyntheticRule("VAL-MNY-001", lambda context: reversed_findings)]
    )
    options = ValidationOptions(max_findings_per_rule=3, max_coordinates=64)
    report = validate_context(raw_context(options=options), registry=registry)
    assert len(report.findings) == 4
    assert [finding.message for finding in report.findings[:3]] == [
        "finding 0",
        "finding 1",
        "finding 2",
    ]
    summary = report.findings[3]
    assert summary.evidence["failure"] == "finding-bound"
    assert summary.evidence["omitted"] == 7
    assert summary.evidence["limit"] == 3
    assert summary.severity == Severity.ERROR
    assert summary.total_occurrences == 7
    assert report.status == ValidationStatus.INVALID
    assert report.summary.total == 4
    # The omitted error is preserved by the summary finding's severity.
    assert report.summary.errors == 1
    assert report.summary.warnings == 3


def test_inconclusive_finding_omitted_by_bound_is_preserved_in_summary(
    raw_context: Callable[..., ValidationContext],
) -> None:
    findings = (
        make_finding(
            "VAL-INC-001",
            coordinates=(Coordinate(0, 0),),
            severity=Severity.INFO,
            inconclusive=True,
            message="undecided",
        ),
        make_finding(
            "VAL-INC-001",
            coordinates=(Coordinate(1, 0),),
            severity=Severity.INFO,
            message="second undecided",
            inconclusive=True,
        ),
    )
    registry = RuleRegistry([SyntheticRule("VAL-INC-001", lambda context: findings)])
    options = ValidationOptions(max_findings_per_rule=1)
    report = validate_context(raw_context(options=options), registry=registry)
    assert report.status == ValidationStatus.INCONCLUSIVE
    assert report.summary.inconclusive == 2
    summary = report.findings[-1]
    assert summary.inconclusive is True
    assert summary.evidence["failure"] == "finding-bound"


def test_large_uniform_matrix_findings_are_bounded() -> None:
    matrix = Matrix.from_rows(tuple("1" * 64 for _ in range(64)))
    context = ValidationContext.from_raw(
        matrix,
        Repeat(warp=64, weft=64),
        constraints=ValidationConstraints(max_float_warp=1, max_float_weft=1),
        options=ValidationOptions(
            boundary=Boundary.BOTH,
            max_findings_per_rule=5,
            max_coordinates=4,
        ),
    )
    report = validate_context(context)
    assert report.status == ValidationStatus.INVALID
    for rule_id in ("VAL-FLT-001", "VAL-FLT-003"):
        rule_findings = [item for item in report.findings if item.rule_id == rule_id]
        assert len(rule_findings) == 6  # 5 kept findings + 1 summary
        summary = rule_findings[-1]
        assert summary.evidence["failure"] == "finding-bound"
        assert summary.total_occurrences == 59
    assert report.summary.total <= 12
    for finding in report.findings:
        assert len(finding.coordinates) <= 4
    assert len(report.canonical_json()) < 50_000


def test_constraints_record_parser_supports_dimension_bounds() -> None:
    constraints = ValidationConstraints.from_records(
        [
            ConstraintRecord("max_float_warp", {"amount": 3, "unit": "crossings"}),
            ConstraintRecord("symmetry", "horizontal"),
            ConstraintRecord("require_periodic_repeat", True),
            ConstraintRecord("max_shafts", 8),
            ConstraintRecord("max_treadles", 0),
            ConstraintRecord("max_dimension_warp", 128),
            ConstraintRecord("max_dimension_weft", 64),
        ]
    )
    assert constraints.max_float_warp == 3
    assert constraints.max_float_weft is None
    assert constraints.symmetry.value == "horizontal"
    assert constraints.require_periodic_repeat is True
    assert constraints.max_shafts == 8
    assert constraints.max_treadles == 0
    assert constraints.max_dimension_warp == 128
    assert constraints.max_dimension_weft == 64
    assert ValidationConstraints.from_document(constraints.to_document()) == constraints


@pytest.mark.parametrize(
    "records",
    [
        [ConstraintRecord("max_float_warp", {"amount": 0, "unit": "crossings"})],
        [ConstraintRecord("max_float_warp", {"amount": 2, "unit": "cm"})],
        [ConstraintRecord("max_float_warp", 2)],
        [ConstraintRecord("symmetry", "diagonal")],
        [ConstraintRecord("require_periodic_repeat", 1)],
        [ConstraintRecord("max_shafts", 0)],
        [ConstraintRecord("max_treadles", -1)],
        [ConstraintRecord("max_dimension_warp", 0)],
        [ConstraintRecord("unknown", 1)],
        [ConstraintRecord("max_shafts", 4), ConstraintRecord("max_shafts", 4)],
    ],
)
def test_constraints_record_parser_rejects_invalid_records(
    records: list[ConstraintRecord],
) -> None:
    with pytest.raises(ValidationConfigError):
        ValidationConstraints.from_records(records)


def test_config_value_validation() -> None:
    with pytest.raises(ValidationConfigError):
        ValidationConstraints(symmetry="diagonal")  # type: ignore[arg-type]
    with pytest.raises(ValidationConfigError):
        ValidationConstraints(max_float_warp=0)
    with pytest.raises(ValidationConfigError):
        ValidationConstraints(max_treadles=-1)
    with pytest.raises(ValidationConfigError):
        ValidationConstraints.from_document({"unknown": 1})
    with pytest.raises(ValidationConfigError):
        ValidationConstraints.from_document({"max_dimension_warp": 0})
    with pytest.raises(ValidationConfigError):
        ValidationOptions(boundary="bad")  # type: ignore[arg-type]
    with pytest.raises(ValidationConfigError):
        ValidationOptions(max_coordinates=0)
    with pytest.raises(ValidationConfigError):
        ValidationOptions.from_document({"unknown": True})
    with pytest.raises(ValidationConfigError):
        ValidationContext.from_raw(
            Matrix.from_rows(("10", "01")),
            Repeat(warp=2, weft=2),
            scope="bad",  # type: ignore[arg-type]
        )
    with pytest.raises(ValidationConfigError):
        ValidationContext.from_raw(
            Matrix.from_rows(("10", "01")),
            Repeat(warp=2, weft=2),
            transformations=("rotate",),  # type: ignore[arg-type]
        )
    with pytest.raises(ValidationConfigError):
        ValidationContext.from_raw(
            Matrix.from_rows(("10", "01")),
            Repeat(warp=2, weft=2),
            yarn_systems=("warp",),  # type: ignore[arg-type]
        )
    with pytest.raises(ValidationConfigError):
        ValidationContext.from_raw(
            Matrix.from_rows(("10", "01")),
            Repeat(warp=2, weft=2),
            artifact_hash="not-a-hash",
        )


def test_finding_validation_and_serialization_roundtrip() -> None:
    coordinate = Coordinate(1, 2)
    span = FindingSpan(start=Coordinate(0, 2), end=Coordinate(1, 2))
    finding = Finding(
        rule_id="VAL-TST-001",
        category=RuleCategory.FLOAT,
        severity=Severity.WARNING,
        message="example",
        expected=("<= 2",),
        actual="3",
        coordinates=(coordinate,),
        span=span,
        boundary_crossing=True,
        evidence={"nested": {"values": [1, 2]}},
        suggested_action="reduce float",
        inconclusive=True,
        total_occurrences=2,
    )
    document = finding.to_document()
    restored = Finding.from_document(document)
    assert restored.to_document() == document
    assert restored.coordinates == (coordinate,)
    assert restored.span == span
    assert restored.evidence["nested"]["values"] == (1, 2)  # type: ignore[index]
    with pytest.raises(ValidationReportError):
        Finding(
            rule_id="VAL-TST-001",
            category=RuleCategory.FLOAT,
            severity=Severity.ERROR,
            message="bad",
            coordinates=(coordinate, Coordinate(1, 3)),
            total_occurrences=1,
        )
    with pytest.raises(ValidationReportError):
        Finding(
            rule_id="BAD",
            category=RuleCategory.FLOAT,
            severity=Severity.ERROR,
            message="bad",
        )
    with pytest.raises(ValidationReportError):
        Finding.from_document({**document, "unknown": 1})
    with pytest.raises(ValidationReportError):
        Coordinate(-1, 0)


def test_validate_pattern_from_ir_turns_bad_constraints_into_invalid_report() -> None:
    from weave_patterns import resolve_generator

    artifact = resolve_generator("plain").generate({}, Repeat(warp=2, weft=2))
    fake_ir = SimpleNamespace(
        constraints=(
            SimpleNamespace(
                name="max_float_warp",
                value={"amount": 0, "unit": "crossings"},
            ),
        )
    )
    report = validate_pattern_from_ir(artifact, fake_ir)  # type: ignore[arg-type]
    assert report.status == ValidationStatus.INVALID
    assert report.rules_evaluated == ()
    (finding,) = report.findings
    assert finding.rule_id == "VAL-SYS-001"
    assert finding.category == RuleCategory.SYSTEM
    assert finding.evidence["failure"] == "configuration"
    assert finding.evidence["detail"]
    assert report.artifact_hash == artifact.artifact_hash()


def test_context_defaults_and_dimensions(raw_context: Callable[..., ValidationContext]) -> None:
    context = raw_context()
    assert context.encoding == ENCODING
    assert context.dimensions == Repeat(warp=2, weft=2)
    assert context.fundamental_repeat == Repeat(warp=2, weft=2)
    assert len(context.artifact_hash or "") == 64
    assert context.generator_parameters == MappingProxyType({})
    assert context.transformations == ()
