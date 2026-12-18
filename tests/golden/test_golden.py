from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from weave_domain import Matrix, Repeat, analyze_repeat, check_floats, fundamental_repeat

GOLDEN = Path(__file__).parent


def _load(name: str) -> Any:
    with (GOLDEN / name).open(encoding="utf-8") as handle:
        return json.load(handle)


def _stats(stats: Any) -> dict[str, int]:
    return {"warp": stats.warp, "weft": stats.weft}


@pytest.mark.parametrize("record", _load("structures.json"), ids=lambda record: record["id"])
def test_structure_reference_record(record: dict[str, Any]) -> None:
    matrix = Matrix.from_rows(record["matrix"])
    assert matrix.columns == record["dimensions"]["warp"]
    assert matrix.rows == record["dimensions"]["weft"]

    declared = Repeat(
        warp=record["declared_repeat"]["warp"],
        weft=record["declared_repeat"]["weft"],
    )
    analysis = analyze_repeat(matrix, declared)
    assert analysis.exact_tiling
    assert analysis.compatible
    assert analysis.fundamental == Repeat(
        warp=record["expected"]["fundamental_repeat"]["warp"],
        weft=record["expected"]["fundamental_repeat"]["weft"],
    )
    assert fundamental_repeat(matrix) == analysis.fundamental

    report = check_floats(matrix)
    assert _stats(report.max_linear) == record["expected"]["max_linear"]
    assert _stats(report.max_cyclic) == record["expected"]["max_cyclic"]

    assert record["provenance"]["source"].startswith("docs/domain-model.md")
    assert record["provenance"]["review_status"] == "domain-review-pending"
    assert record["provisional"] is True


@pytest.mark.parametrize("case", _load("floats.json"), ids=lambda case: case["id"])
def test_float_reference_case(case: dict[str, Any]) -> None:
    from weave_domain import Boundary

    matrix = Matrix.from_rows(case["matrix"])
    report = check_floats(
        matrix,
        max_warp=case["limits"]["warp"],
        max_weft=case["limits"]["weft"],
        boundary=Boundary(case["boundary"]),
    )
    assert report.ok is case["expected"]["ok"]
    assert _stats(report.max_linear) == case["expected"]["max_linear"]
    assert _stats(report.max_cyclic) == case["expected"]["max_cyclic"]
    assert len(report.violations) == len(case["expected"]["violations"])
    for violation, expected in zip(report.violations, case["expected"]["violations"], strict=True):
        assert violation.boundary.value == expected["boundary"]
        assert violation.direction.value == expected["direction"]
        assert violation.run.length == expected["length"]
        assert violation.limit == expected["limit"]
        assert violation.run.wraps is expected["wraps"]


def test_draft_reference_record_reconstructs_matrix() -> None:
    record = _load("drafts.json")
    threading = record["threading"]
    lift_plan = record["lift_plan"]
    assert len(threading) == len(record["expected_matrix"][0])
    assert len(lift_plan) == len(record["expected_matrix"])

    reconstructed = [
        "".join(
            "1" if threading[end] in lift_plan[pick] else "0"
            for end in range(len(threading))
        )
        for pick in range(len(lift_plan))
    ]
    assert reconstructed == record["expected_matrix"]

    tie_up = {int(treadle): shafts for treadle, shafts in record["tie_up"].items()}
    derived_lift = [tie_up[treadle] for treadle in record["treadling"]]
    assert derived_lift == lift_plan
    assert record["provisional"] is True


@pytest.mark.parametrize(
    "case",
    _load("validations.json")["cases"],
    ids=lambda case: case["id"],
)
def test_validation_reference_report(case: dict[str, Any]) -> None:
    from weave_domain.diagnostics import ValidationStatus
    from weave_validation import (
        RULE_SET_VERSION,
        VALIDATOR_VERSION,
        ValidationConstraints,
        ValidationContext,
        ValidationOptions,
        ValidationReport,
        validate_context,
    )

    corpus = _load("validations.json")
    assert corpus["validator_version"] == VALIDATOR_VERSION
    assert corpus["rule_set_version"] == RULE_SET_VERSION
    assert corpus["provisional"] is True
    assert corpus["provenance"]["review_status"] == "domain-review-pending"

    matrix = Matrix.from_rows(case["matrix"])
    repeat = Repeat(
        warp=case["declared_repeat"]["warp"],
        weft=case["declared_repeat"]["weft"],
    )
    generator = case["generator"]
    context = ValidationContext.from_raw(
        matrix,
        repeat,
        generator_family=generator["family"] if generator else None,
        generator_variant=generator["variant"] if generator else None,
        generator_parameters=generator["parameters"] if generator else None,
        constraints=ValidationConstraints.from_document(case["constraints"]),
        options=ValidationOptions.from_document(case["options"]),
    )
    report = validate_context(context)
    expected = case["expected"]

    assert report.status == ValidationStatus(expected["status"])
    assert report.ok is expected["ok"]
    assert report.scope.value == expected["scope"]
    assert report.boundary.value == expected["boundary"]
    assert report.summary.to_document() == expected["summary"]
    assert report.rules_evaluated == tuple(expected["rules_evaluated"])
    assert report.artifact_hash == expected["artifact_hash"]
    assert report.report_id == expected["report_id"]
    assert report.report_hash() == expected["report_hash"]
    document = report.to_document()
    assert document["findings"] == expected["findings"]
    assert report.verify() is True
    restored = ValidationReport.from_document(document)
    assert restored == report
    assert restored.report_hash() == expected["report_hash"]
