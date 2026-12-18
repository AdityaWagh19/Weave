from __future__ import annotations

from dataclasses import replace

import pytest
from _helpers import twill_pattern
from weave_domain.diagnostics import ValidationStatus
from weave_drafts import (
    DraftArtifact,
    DraftConfigError,
    DraftOptions,
    DraftResult,
    DraftVerificationError,
    build_draft_context,
    draft_context_document,
    ensure_draft_valid,
    generate_draft,
    verify_draft,
)
from weave_validation import (
    DEFAULT_DRAFT_REGISTRY,
    DEFAULT_REGISTRY,
    DRAFT_RULE_IDS,
    ValidationReport,
    ValidationReportError,
)


def test_generated_draft_verification_report_is_valid_and_hash_linked() -> None:
    pattern = twill_pattern()
    result = generate_draft(pattern, "dobby-4")
    report = result.verification
    assert result.ok
    assert isinstance(report, ValidationReport)
    assert report.scope.value == "draft"
    assert report.status == ValidationStatus.VALID
    assert report.ok is True
    assert report.findings == ()
    assert report.rules_evaluated == tuple(sorted(DRAFT_RULE_IDS))
    assert report.rule_set_hash == DEFAULT_DRAFT_REGISTRY.rule_set_hash()
    assert report.rule_set_hash != DEFAULT_REGISTRY.rule_set_hash()
    assert report.artifact_hash == result.draft.artifact_hash()
    assert report.verify() is True
    assert report.report_hash() == report.report_hash()

    document = report.to_document()
    assert document["artifact_type"] == "validation_report"
    assert document["scope"] == "draft"
    assert document["status"] == "valid"
    assert document["summary"] == {
        "errors": 0,
        "warnings": 0,
        "info": 0,
        "inconclusive": 0,
        "total": 0,
    }
    restored = ValidationReport.from_document(document)
    assert restored == report
    assert restored.report_hash() == report.report_hash()
    assert "valid" in report.human_summary().lower()


def test_verify_draft_is_deterministic_and_created_at_is_not_hashed() -> None:
    pattern = twill_pattern()
    draft = generate_draft(pattern, "dobby-4").draft
    first = verify_draft(draft, pattern)
    second = verify_draft(draft, pattern)
    assert first == second
    assert first.report_id == second.report_id
    assert first.report_hash() == second.report_hash()
    stamped = verify_draft(draft, pattern, created_at="2026-12-18T12:00:00Z")
    assert stamped.created_at == "2026-12-18T12:00:00Z"
    assert stamped.report_id == first.report_id
    assert stamped.report_hash() == first.report_hash()
    assert stamped.status == ValidationStatus.VALID


def test_parent_hash_mismatch_returns_invalid_system_report() -> None:
    from _helpers import plain_pattern

    twill = twill_pattern()
    draft = generate_draft(twill, "dobby-4").draft
    plain = plain_pattern()

    # A draft claiming the plain pattern hash but carrying twill topology is
    # still verified and rejected by the draft rules (reconstruction mismatch).
    tampered = replace(draft, pattern_hash=plain.artifact_hash(), draft_id="")
    report = verify_draft(tampered, plain)
    assert report.status == ValidationStatus.INVALID
    assert report.scope.value == "draft"
    assert report.artifact_hash == tampered.artifact_hash()
    assert report.verify() is True
    assert "VAL-DRF-005" in report.rule_ids_fired

    # A mismatch between draft.pattern_hash and the supplied pattern is reported
    # under the internal system rule rather than raising or claiming validity.
    system_report = verify_draft(draft, plain)
    assert system_report.status == ValidationStatus.INVALID
    assert system_report.rules_evaluated == ("VAL-SYS-001",)
    assert system_report.rule_ids_fired == ("VAL-SYS-001",)
    assert system_report.findings[0].evidence["failure"] == "parent-hash-mismatch"  # type: ignore[index]
    assert system_report.verify() is True


def test_verify_draft_detects_reconstruction_mismatch_and_blocks() -> None:
    pattern = twill_pattern()
    base = generate_draft(pattern, "dobby-4").draft
    broken = replace(base, threading=(2, 3, 4, 1), draft_id="")
    assert broken.verify() is True
    report = verify_draft(broken, pattern)
    assert report.status == ValidationStatus.INVALID
    assert report.rule_ids_fired == ("VAL-DRF-005",)
    finding = report.findings[0]
    assert finding.rule_id == "VAL-DRF-005"
    assert finding.coordinates
    assert finding.total_occurrences > 0
    assert finding.evidence["mismatch_count"] == finding.total_occurrences  # type: ignore[index]
    assert "first_mismatch" in finding.evidence

    with pytest.raises(DraftVerificationError) as excinfo:
        ensure_draft_valid(broken, pattern)
    error = excinfo.value
    assert error.report is not None
    assert error.report.status == ValidationStatus.INVALID
    assert error.code.value == "DRAFT_VERIFICATION_FAILED"


def test_build_draft_context_exposes_draft_payload_and_pattern_matrix() -> None:
    pattern = twill_pattern()
    result = generate_draft(pattern, "dobby-4")
    draft = result.draft
    context = build_draft_context(draft, pattern)
    assert context.scope.value == "draft"
    assert context.artifact_hash == draft.artifact_hash()
    assert context.matrix == pattern.matrix
    assert context.draft is not None
    payload = draft_context_document(draft)
    assert payload == draft.to_document()
    assert context.draft["threading"] == tuple(payload["threading"])
    assert context.draft["lift_plan"] == tuple(
        tuple(row) for row in payload["lift_plan"]
    )
    assert context.draft["loom_profile"]["profile_id"] == "dobby-4"  # type: ignore[index]


def test_verification_configuration_errors_and_result_type_checks() -> None:
    pattern = twill_pattern()
    draft = generate_draft(pattern, "dobby-4").draft
    with pytest.raises(DraftConfigError):
        verify_draft("not-a-draft", pattern)  # type: ignore[arg-type]
    with pytest.raises(DraftConfigError):
        verify_draft(draft, "not-a-pattern")  # type: ignore[arg-type]
    with pytest.raises(DraftConfigError):
        verify_draft(draft, pattern, registry="not-a-registry")  # type: ignore[arg-type]
    with pytest.raises(DraftConfigError):
        verify_draft(draft, pattern, options="not-options")  # type: ignore[arg-type]
    with pytest.raises(DraftConfigError):
        build_draft_context("not-a-draft", pattern)  # type: ignore[arg-type]
    with pytest.raises(DraftConfigError):
        build_draft_context(draft, "not-a-pattern")  # type: ignore[arg-type]
    with pytest.raises(DraftConfigError):
        draft_context_document("not-a-draft")  # type: ignore[arg-type]
    report = verify_draft(draft, pattern)
    with pytest.raises(DraftConfigError):
        DraftResult(draft="not-a-draft", verification=report)  # type: ignore[arg-type]
    with pytest.raises(DraftConfigError):
        DraftResult(draft=draft, verification="not-a-report")  # type: ignore[arg-type]
    result = DraftResult(draft=draft, verification=report)
    assert result.to_document()["artifact_type"] == "draft_result"
    assert result.to_document()["draft"] == draft.to_document()  # type: ignore[index]
    assert result.canonical_json().startswith("{")
    restored = DraftArtifact.from_document(draft.to_document())
    assert restored == draft
    assert DraftOptions(realization="treadle_tie_up").require_treadle_realization


def test_verify_draft_report_rejects_tampered_document() -> None:
    pattern = twill_pattern()
    result = generate_draft(pattern, "dobby-4")
    document = result.verification.to_document()
    document["status"] = "invalid"
    with pytest.raises(ValidationReportError):
        ValidationReport.from_document(document)
