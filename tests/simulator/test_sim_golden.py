from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from weave_domain import Repeat
from weave_drafts import generate_draft
from weave_patterns import resolve_generator
from weave_simulator import (
    SIMULATOR_VERSION,
    SimulationResult,
    SimulationSession,
    SimulatorOptions,
    simulate_draft,
)
from weave_validation import ValidationReport

GOLDEN = Path(__file__).resolve().parents[1] / "golden"


def _load() -> dict[str, Any]:
    with (GOLDEN / "p5-simulations.json").open(encoding="utf-8") as handle:
        document = json.load(handle)
    assert isinstance(document, dict)
    return document


def _draft_for(source: dict[str, Any]) -> Any:
    params = dict(source["parameters"])
    generator = resolve_generator(source["family"], source["variant"], params)
    pattern = generator.generate(
        params,
        Repeat(
            warp=source["repeat"]["warp"], weft=source["repeat"]["weft"]
        ),
        Repeat(
            warp=source["dimensions"]["warp"], weft=source["dimensions"]["weft"]
        ),
    )
    return generate_draft(pattern).draft


def _assert_case(case: dict[str, Any], draft: Any) -> None:
    expected = case["expected"]
    options = SimulatorOptions.from_document(case["options"])
    session = SimulationSession(draft, options)
    session.run()
    result = session.result()
    document = result.to_document()

    assert result.simulation_id == expected["simulation_id"]
    assert result.status.value == expected["status"]
    assert result.state.to_document() == expected["final_state"]
    assert [event.logical_document() for event in result.events] == expected["events"]
    assert list(result.final_matrix) == expected["final_matrix"]
    assert list(result.expected_matrix) == expected["expected_matrix"]
    assert result.final_matrix_hash == expected["final_matrix_hash"]
    assert result.expected_matrix_hash == expected["expected_matrix_hash"]
    assert result.matches is expected["matches"]
    assert result.simulation_hash == expected["simulation_hash"]
    assert result.artifact_hash() == expected["simulation_hash"]

    verification = expected["verification"]
    assert document["verification"]["status"] == verification["status"]
    assert document["verification"]["scope"] == verification["scope"]
    assert document["verification"]["artifact_hash"] == verification["artifact_hash"]
    assert document["verification"]["report_id"] == verification["report_id"]
    assert document["verification"]["report_hash"] == verification["report_hash"]
    assert document["verification"]["rule_set_hash"] == verification["rule_set_hash"]
    assert document["verification"]["rules_evaluated"] == verification["rules_evaluated"]
    assert list(result.verification.rule_ids_fired) == verification["rule_ids_fired"]
    assert document["verification"]["summary"] == verification["summary"]
    assert document["verification"]["findings"] == verification["findings"]

    snapshots = [
        {
            "snapshot_id": snapshot.snapshot_id,
            "sequence_number": snapshot.sequence_number,
            "pick_index": snapshot.pick_index,
            "command_index": snapshot.command_index,
            "committed_row_count": len(snapshot.committed_rows),
            "fabric_matrix_hash": snapshot.fabric_matrix_hash,
        }
        for snapshot in session.snapshots
    ]
    assert snapshots == expected["snapshots"]
    assert all(snapshot.verify() for snapshot in session.snapshots)

    restored_report = ValidationReport.from_document(document["verification"])
    assert restored_report == result.verification
    assert restored_report.verify() is True
    assert result.verify() is True

    restored_result = SimulationResult.from_document(document)
    assert restored_result == result
    assert restored_result.verify() is True

    direct = simulate_draft(draft, options)
    assert direct.to_document() == document


def test_p5_golden_corpus_header() -> None:
    corpus = _load()
    assert corpus["schema_version"] == "1.0"
    assert corpus["simulator_version"] == SIMULATOR_VERSION
    assert corpus["provisional"] is True
    assert corpus["provenance"]["review_status"] == "domain-review-pending"
    assert corpus["provenance"]["source"].startswith("docs/p5-simulator.md")
    assert {case["id"] for case in corpus["cases"]} == {
        "plain-2x2-full-run",
        "twill-2-2-4x4-full-run",
    }
    assert corpus["fault_cases"]


@pytest.mark.parametrize(
    "case",
    _load()["cases"],
    ids=lambda case: case["id"],
)
def test_p5_golden_full_run_trace(case: dict[str, Any]) -> None:
    draft = _draft_for(case["source"])
    _assert_case(case, draft)
    result = simulate_draft(draft)
    assert result.ok is True


@pytest.mark.parametrize(
    "case",
    _load()["fault_cases"],
    ids=lambda case: case["id"],
)
def test_p5_golden_fault_trace(case: dict[str, Any]) -> None:
    draft = _draft_for(case["source"])
    _assert_case(case, draft)
    options = SimulatorOptions.from_document(case["options"])
    final = simulate_draft(draft, options)
    assert final.ok is False
    assert final.verification.status.value == "invalid"
