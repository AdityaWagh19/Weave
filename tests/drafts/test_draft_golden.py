from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from weave_domain import Repeat
from weave_domain.diagnostics import ValidationStatus
from weave_drafts import (
    DOMAIN_REVIEW_STATUS,
    DRAFT_ALGORITHM,
    DRAFT_ALGORITHM_VERSION,
    DRAFT_COMPILER_VERSION,
    DRAFT_SCHEMA_VERSION,
    DraftArtifact,
    DraftCapabilityError,
    generate_draft,
)
from weave_patterns import resolve_generator
from weave_validation import ValidationReport

GOLDEN = Path(__file__).resolve().parents[1] / "golden"


def _load() -> dict[str, Any]:
    with (GOLDEN / "p4-drafts.json").open(encoding="utf-8") as handle:
        document = json.load(handle)
    assert isinstance(document, dict)
    return document


def _pattern(structure: dict[str, Any]) -> Any:
    params = dict(structure["parameters"])
    generator = resolve_generator(structure["family"], structure["variant"], params)
    repeat = Repeat(
        warp=structure["repeat"]["warp"], weft=structure["repeat"]["weft"]
    )
    dimensions = Repeat(
        warp=structure["dimensions"]["warp"], weft=structure["dimensions"]["weft"]
    )
    return generator.generate(params, repeat, dimensions)


def _reconstruct_from_document(document: dict[str, Any]) -> tuple[str, ...]:
    threading = document["threading"]
    rows = []
    for lift_set in document["lift_plan"]:
        raised = set(lift_set)
        rows.append(
            "".join("1" if shaft in raised else "0" for shaft in threading)
        )
    return tuple(rows)


def test_p4_golden_corpus_header() -> None:
    corpus = _load()
    assert corpus["schema_version"] == DRAFT_SCHEMA_VERSION
    assert corpus["compiler_version"] == DRAFT_COMPILER_VERSION
    assert corpus["algorithm"] == DRAFT_ALGORITHM
    assert corpus["algorithm_version"] == DRAFT_ALGORITHM_VERSION
    assert corpus["provisional"] is True
    assert corpus["provenance"]["review_status"] == DOMAIN_REVIEW_STATUS
    assert corpus["provenance"]["source"].startswith("docs/p4-draft-generation.md")
    ids = {case["id"] for case in corpus["cases"]}
    assert {
        "plain-2x2",
        "twill-2-2-4x4",
        "basket-2-2-4x4",
        "satin-5-end-5x5",
    } <= ids
    assert corpus["capability_failures"]


@pytest.mark.parametrize(
    "case",
    _load()["cases"],
    ids=lambda case: case["id"],
)
def test_p4_golden_draft_case(case: dict[str, Any]) -> None:
    pattern = _pattern(case["structure"])
    result = generate_draft(pattern, case["profile"])
    draft_document = result.draft.to_document()
    report_document = result.verification.to_document()
    expected = case["expected"]

    assert result.ok
    assert result.verification.status == ValidationStatus.VALID
    assert draft_document["loom_profile"]["profile_id"] == expected["profile_id"]
    assert (
        draft_document["loom_profile"]["profile_version"]
        == expected["profile_version"]
    )
    assert (
        draft_document["loom_profile_ref"]["profile_hash"]
        == expected["profile_hash"]
    )
    assert draft_document["profile_selection"] == expected["profile_selection"]
    assert draft_document["realization"] == expected["realization"]
    assert draft_document["shaft_count"] == expected["shaft_count"]
    assert draft_document["treadle_count"] == expected["treadle_count"]
    assert draft_document["threading"] == expected["threading"]
    assert draft_document["lift_plan"] == expected["lift_plan"]
    assert draft_document["tie_up"] == expected["tie_up"]
    assert draft_document["treadling"] == expected["treadling"]
    assert draft_document["reed"] == expected["reed"]
    assert draft_document["draft_id"] == expected["draft_id"]
    assert draft_document["draft_hash"] == expected["draft_hash"]
    assert result.draft.artifact_hash() == expected["draft_hash"]

    verification = expected["verification"]
    assert report_document["status"] == verification["status"]
    assert report_document["scope"] == verification["scope"]
    assert report_document["artifact_hash"] == verification["artifact_hash"]
    assert report_document["report_id"] == verification["report_id"]
    assert report_document["report_hash"] == verification["report_hash"]
    assert report_document["rule_set_hash"] == verification["rule_set_hash"]
    assert report_document["rules_evaluated"] == verification["rules_evaluated"]
    assert report_document["summary"] == verification["summary"]

    assert DraftArtifact.from_document(draft_document) == result.draft
    restored_report = ValidationReport.from_document(report_document)
    assert restored_report == result.verification
    assert restored_report.verify() is True
    assert result.draft.verify() is True
    assert _reconstruct_from_document(draft_document) == pattern.matrix.to_rows()

    assert result.draft.shaft_count == len(pattern.matrix.distinct_column_signatures())
    assert result.draft.treadle_count == len(
        {pattern.matrix.row(pick) for pick in range(pattern.matrix.rows)}
    )
    assert result.draft.to_document()["provenance"]["algorithm"] == DRAFT_ALGORITHM


@pytest.mark.parametrize(
    "case",
    _load()["capability_failures"],
    ids=lambda case: case["id"],
)
def test_p4_golden_capability_failure(case: dict[str, Any]) -> None:
    pattern = _pattern(case["structure"])
    with pytest.raises(DraftCapabilityError) as excinfo:
        generate_draft(pattern, case["profile"])
    error = excinfo.value
    document = error.to_document()
    expected = case["expected"]
    for key, value in expected.items():
        assert document[key] == value
    assert document["status"] == "capability_error"
    assert document["code"] == "DRAFT_CAPABILITY_SHAFTS"
    assert "4" in error.message
    assert "2" in error.message
    assert error.to_diagnostic().code == error.code
    assert "draft" not in document
