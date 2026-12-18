from __future__ import annotations

from collections.abc import Callable
from dataclasses import FrozenInstanceError
from typing import Any

import pytest
from weave_domain import Boundary, Matrix, Repeat
from weave_domain.canonical import canonical_json
from weave_domain.diagnostics import Severity, ValidationStatus
from weave_validation import (
    DEFAULT_REGISTRY,
    RULE_SET_VERSION,
    VALIDATION_SCHEMA_VERSION,
    VALIDATOR_VERSION,
    Finding,
    RuleRegistry,
    RuleScope,
    ValidationConfigError,
    ValidationConstraints,
    ValidationContext,
    ValidationOptions,
    ValidationReport,
    ValidationReportError,
    create_report,
    render_human_summary,
    validate_context,
)

REPORT_KEYS = {
    "artifact_type",
    "schema_version",
    "report_id",
    "report_hash",
    "artifact_hash",
    "scope",
    "status",
    "summary",
    "findings",
    "validator_version",
    "rule_set_version",
    "rule_set_hash",
    "boundary",
    "constraints",
    "options",
    "rules_evaluated",
    "created_at",
}


def _context(
    rows: tuple[str, ...] = ("10", "01"),
    **kwargs: Any,
) -> ValidationContext:
    matrix = Matrix.from_rows(rows)
    return ValidationContext.from_raw(
        matrix,
        Repeat(warp=matrix.columns, weft=matrix.rows),
        **kwargs,
    )


def test_report_document_has_stable_schema_and_verifies() -> None:
    report = validate_context(_context())
    document = report.to_document()
    assert set(document) == REPORT_KEYS
    assert document["artifact_type"] == "validation_report"
    assert document["schema_version"] == VALIDATION_SCHEMA_VERSION
    assert document["validator_version"] == VALIDATOR_VERSION
    assert document["rule_set_version"] == RULE_SET_VERSION
    assert document["scope"] == "pattern"
    assert document["status"] == "valid"
    assert document["summary"] == {
        "errors": 0,
        "warnings": 0,
        "info": 0,
        "inconclusive": 0,
        "total": 0,
    }
    assert document["findings"] == []
    assert document["boundary"] == "both"
    assert document["constraints"] == ValidationConstraints().to_document()
    assert document["options"] == ValidationOptions().to_document()
    assert document["rules_evaluated"] == list(report.rules_evaluated)
    assert len(document["rules_evaluated"]) == 14
    assert document["created_at"] is None
    assert report.report_hash() == document["report_hash"]
    assert report.verify() is True
    assert canonical_json(document) == report.canonical_json()
    restored = ValidationReport.from_document(document)
    assert restored == report
    assert restored.to_document() == document
    assert restored.report_hash() == report.report_hash()


def test_report_creation_links_artifact_hash() -> None:
    context = _context()
    report = validate_context(context)
    assert report.artifact_hash == context.artifact_hash
    assert len(report.artifact_hash) == 64
    assert len(report.report_hash()) == 64
    assert report.report_id.startswith("val_")
    assert len(report.report_id) == 28

    other = validate_context(_context(("10", "10")))
    assert other.artifact_hash != report.artifact_hash
    assert other.report_id != report.report_id


def test_created_at_is_excluded_from_report_id_and_hash() -> None:
    context = _context()
    first = validate_context(context)
    stamped = validate_context(context, created_at="2026-12-18T12:00:00Z")
    later = validate_context(context, created_at="2027-01-01T00:00:00Z")
    assert stamped.report_id == first.report_id == later.report_id
    assert stamped.report_hash() == first.report_hash() == later.report_hash()
    assert stamped.created_at == "2026-12-18T12:00:00Z"
    assert stamped.to_document()["created_at"] == "2026-12-18T12:00:00Z"
    assert first.to_document()["created_at"] is None
    assert stamped.to_document()["report_hash"] == first.to_document()["report_hash"]
    restored = ValidationReport.from_document(stamped.to_document())
    assert restored.created_at == "2026-12-18T12:00:00Z"
    assert restored.report_hash() == first.report_hash()


def test_report_is_immutable_and_isolated_from_callers() -> None:
    report = validate_context(_context())
    with pytest.raises(FrozenInstanceError):
        report.status = ValidationStatus.INVALID  # type: ignore[misc]
    with pytest.raises(FrozenInstanceError):
        report.findings = ()  # type: ignore[misc]
    document = report.to_document()
    document["findings"].append({"tampered": True})
    document["summary"]["errors"] = 99
    assert report.to_document()["findings"] == []
    assert report.to_document()["summary"]["errors"] == 0


def test_report_hash_changes_when_findings_or_options_change() -> None:
    base = validate_context(
        _context(),
        registry=RuleRegistry([]),
    )
    # Both empty-rule reports over the same artifact share identity, but changing
    # scope or constraints changes the hashed report payload.
    other_scope = validate_context(
        _context(scope=RuleScope.DRAFT),
        registry=RuleRegistry([]),
    )
    assert other_scope.report_hash() != base.report_hash()
    assert other_scope.status == ValidationStatus.INCONCLUSIVE

    constrained = validate_context(
        _context(constraints=ValidationConstraints(max_float_warp=1)),
        registry=RuleRegistry([]),
    )
    assert constrained.report_hash() != base.report_hash()


def test_report_ordering_and_summary_counts(raw_context: Callable[..., ValidationContext]) -> None:
    from conftest import SyntheticRule, make_finding
    from weave_validation import Coordinate

    findings = (
        make_finding(
            "VAL-ORD-001",
            coordinates=(Coordinate(2, 1),),
            message="later",
            severity=Severity.WARNING,
        ),
        make_finding(
            "VAL-ORD-001",
            coordinates=(Coordinate(0, 3),),
            message="earlier",
            severity=Severity.ERROR,
        ),
        make_finding(
            "VAL-ORD-001",
            severity=Severity.INFO,
            message="no coordinate",
        ),
    )
    registry = RuleRegistry([SyntheticRule("VAL-ORD-001", lambda context: findings)])
    report = validate_context(raw_context(), registry=registry)
    assert [finding.message for finding in report.findings] == [
        "earlier",
        "later",
        "no coordinate",
    ]
    assert report.status == ValidationStatus.INVALID
    assert report.summary.errors == 1
    assert report.summary.warnings == 1
    assert report.summary.info == 1
    assert report.summary.inconclusive == 0
    assert report.summary.total == 3
    assert report.rule_ids_fired == ("VAL-ORD-001",)
    assert report.ok is False


def test_report_rejects_mismatched_status() -> None:
    identity = validate_context(_context()).to_document()
    with pytest.raises(ValidationReportError, match="does not match"):
        ValidationReport(
            report_id=identity["report_id"],
            artifact_hash=identity["artifact_hash"],
            scope=RuleScope.PATTERN,
            status=ValidationStatus.INVALID,
            findings=(),
            validator_version=identity["validator_version"],
            rule_set_version=identity["rule_set_version"],
            rule_set_hash=identity["rule_set_hash"],
            boundary=identity["boundary"],
            constraints=ValidationConstraints(),
            options=ValidationOptions(),
            rules_evaluated=tuple(identity["rules_evaluated"]),
        )


def test_report_tampering_is_rejected_on_reload() -> None:
    report = validate_context(_context())
    document = report.to_document()

    with pytest.raises(ValidationReportError, match="unknown validation report field"):
        ValidationReport.from_document({**document, "extra": True})
    with pytest.raises(ValidationReportError, match="report_hash"):
        ValidationReport.from_document({**document, "report_hash": "0" * 64})
    with pytest.raises(ValidationReportError, match="summary does not match"):
        ValidationReport.from_document(
            {**document, "summary": {**document["summary"], "errors": 1}}
        )
    with pytest.raises(ValidationReportError, match="schema version"):
        ValidationReport.from_document({**document, "schema_version": "2.0"})
    with pytest.raises(ValidationReportError, match="artifact_type"):
        ValidationReport.from_document({**document, "artifact_type": "other"})
    with pytest.raises(ValidationReportError, match="report_hash must be"):
        ValidationReport.from_document({**document, "report_hash": "bad"})
    with pytest.raises(ValidationReportError, match="created_at"):
        ValidationReport.from_document({**document, "created_at": 123})
    missing = dict(document)
    del missing["report_id"]
    with pytest.raises(ValidationReportError):
        ValidationReport.from_document(missing)

    tampered_artifact = {**document, "artifact_hash": "1" * 64}
    with pytest.raises(ValidationReportError, match="report_id"):
        ValidationReport.from_document(tampered_artifact)

    with pytest.raises(ValidationReportError, match="status"):
        ValidationReport.from_document({**document, "status": "invalid"})


def test_report_verify_detects_corrupted_instance() -> None:
    report = validate_context(_context())
    corrupted = object.__new__(ValidationReport)
    for field_name in (
        "report_id",
        "artifact_hash",
        "scope",
        "status",
        "findings",
        "validator_version",
        "rule_set_version",
        "rule_set_hash",
        "boundary",
        "constraints",
        "options",
        "rules_evaluated",
        "schema_version",
        "created_at",
    ):
        object.__setattr__(corrupted, field_name, getattr(report, field_name))
    object.__setattr__(corrupted, "report_id", "val_" + "0" * 24)
    assert corrupted.verify() is False


def test_create_report_rejects_invalid_arguments() -> None:
    with pytest.raises(ValidationReportError):
        create_report(
            artifact_hash="not-a-hash",
            scope=RuleScope.PATTERN,
            findings=(),
            rule_set_version=RULE_SET_VERSION,
            rule_set_hash=DEFAULT_REGISTRY.rule_set_hash(),
            boundary=Boundary.BOTH,
            constraints=ValidationConstraints(),
            options=ValidationOptions(),
            rules_evaluated=(),
        )
    with pytest.raises(ValidationReportError):
        ValidationReport.from_document(
            {
                **validate_context(_context()).to_document(),
                "rules_evaluated": ["BAD"],
            }
        )


def test_human_summary_is_deterministic_and_explains_status() -> None:
    report = validate_context(
        _context(
            ("1", "1", "0", "1"),
            constraints=ValidationConstraints(max_float_warp=2),
            options=ValidationOptions(max_coordinates=1),
        )
    )
    assert report.status == ValidationStatus.INVALID
    summary = report.human_summary()
    assert summary == render_human_summary(report)
    assert summary == render_human_summary(report)
    assert f"WEAVE validation report {report.report_id}" in summary
    assert "Status: invalid" in summary
    assert "Scope: pattern" in summary
    assert f"Artifact: {report.artifact_hash}" in summary
    assert f"Report hash: {report.report_hash()}" in summary
    assert "Validator: 0.1.0" in summary
    assert "Boundary: both" in summary
    assert "Summary: errors=1, warnings=0, info=0, inconclusive=0, total=1" in summary
    assert "Rules evaluated: VAL-CON-001, VAL-FLT-001" in summary
    assert "[ERROR] VAL-FLT-003: Warp float of 3 crossings" in summary
    assert "coordinates: (pick=1, end=0)" in summary
    assert "span: (pick=3, end=0) -> (pick=1, end=0)" in summary
    assert "boundary_crossing: true" in summary
    assert "evidence:" in summary
    assert "suggested_action:" in summary
    assert "Findings: (none)" not in summary


def test_human_summary_for_empty_and_inconclusive_reports() -> None:
    empty = validate_context(_context(), registry=RuleRegistry([]))
    summary = empty.human_summary()
    assert "Status: inconclusive" in summary
    assert "Rules evaluated: (none)" in summary
    assert "Summary: errors=0, warnings=0, info=0, inconclusive=0, total=0" in summary
    assert "Findings: (none)" in summary
    assert "did not establish" in summary

    valid = validate_context(_context())
    valid_summary = valid.human_summary()
    assert "Status: valid" in valid_summary
    assert "Findings: (none)" in valid_summary
    assert "did not establish" not in valid_summary


def test_human_summary_shows_coordinate_sampling_and_inconclusive() -> None:
    report = validate_context(
        _context(
            ("10", "01"),
            constraints=ValidationConstraints(symmetry="vertical"),  # type: ignore[arg-type]
            options=ValidationOptions(
                boundary=Boundary.LINEAR,
                max_coordinates=1,
            ),
        )
    )
    assert report.status == ValidationStatus.INVALID
    summary = report.human_summary()
    assert "showing 1 of 2" in summary
    assert "(pick=0, end=0)" in summary

    inconclusive = validate_context(
        _context(
            generator_family="satin",
            generator_variant="12-end",
            generator_parameters={"face": "warp"},
            constraints=ValidationConstraints(max_float_warp=3),
            options=ValidationOptions(boundary=Boundary.LINEAR),
        )
    )
    assert inconclusive.status == ValidationStatus.INCONCLUSIVE
    text = inconclusive.human_summary()
    assert "inconclusive: true" in text
    assert "inconclusive=2" in text
    assert "Status: inconclusive" in text


def test_finding_document_roundtrip_with_span_evidence_and_bounds() -> None:
    from weave_validation import Coordinate, FindingSpan, RuleCategory

    finding = Finding(
        rule_id="VAL-TST-001",
        category=RuleCategory.FLOAT,
        severity=Severity.ERROR,
        message="bounded sample",
        expected=("<= 2",),
        actual="3",
        coordinates=(Coordinate(1, 0),),
        span=FindingSpan(Coordinate(3, 0), Coordinate(1, 0)),
        boundary_crossing=True,
        evidence={"boundary": "cyclic", "nested": {"limit": 2}},
        suggested_action="reduce",
        total_occurrences=5,
    )
    document = finding.to_document()
    assert set(document) == {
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
    assert document["coordinates"] == [{"pick": 1, "end": 0}]
    assert document["span"] == {
        "start": {"pick": 3, "end": 0},
        "end": {"pick": 1, "end": 0},
    }
    restored = Finding.from_document(document)
    assert restored == finding
    assert restored.to_document() == document


def test_report_document_accepts_defaults_for_missing_optional_fields() -> None:
    report = validate_context(_context())
    document = report.to_document()
    minimal = {
        key: document[key]
        for key in (
            "report_id",
            "artifact_hash",
            "scope",
            "status",
            "validator_version",
            "rule_set_version",
            "rule_set_hash",
            "rules_evaluated",
            "report_hash",
        )
    }
    minimal["findings"] = document["findings"]
    restored = ValidationReport.from_document(minimal)
    assert restored == report
    assert restored.created_at is None


def test_validation_config_errors_are_distinct() -> None:
    with pytest.raises(ValidationConfigError):
        validate_context("not a context")  # type: ignore[arg-type]
    with pytest.raises(ValidationConfigError):
        validate_context(_context(), registry="not a registry")  # type: ignore[arg-type]
