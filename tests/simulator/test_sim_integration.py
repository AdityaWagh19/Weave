from __future__ import annotations

from pathlib import Path

import pytest
from _sim_helpers import twill_draft
from weave_compiler import compile_file
from weave_domain.diagnostics import ValidationStatus
from weave_drafts import DraftOptions, generate_draft, verify_draft
from weave_patterns import generate_pattern
from weave_simulator import (
    EventType,
    FaultInjection,
    FaultKind,
    LoomPhase,
    Operation,
    SimulationSession,
    SimulationStatus,
    SimulatorOptions,
    simulate_draft,
)
from weave_validation import validate_pattern

GOLDEN = Path(__file__).resolve().parents[1] / "golden"
VALID_DSL = sorted(
    path
    for path in (GOLDEN / "dsl").glob("*.weave")
    if not path.name.startswith("invalid-")
)


@pytest.mark.parametrize("path", VALID_DSL, ids=[path.stem for path in VALID_DSL])
def test_vertical_slice_compile_pattern_draft_simulate(path: Path) -> None:
    compiled = compile_file(path)
    assert compiled.ok and compiled.ir is not None
    pattern = generate_pattern(compiled.ir)
    pattern_report = validate_pattern(pattern)
    assert pattern_report.status == ValidationStatus.VALID
    draft_result = generate_draft(pattern)
    assert draft_result.ok
    draft = draft_result.draft
    assert verify_draft(draft, pattern).status == ValidationStatus.VALID
    result = simulate_draft(draft)
    assert result.ok is True
    assert result.status == SimulationStatus.COMPLETED
    assert result.state.phase == LoomPhase.COMPLETED
    assert result.draft_hash == draft.artifact_hash()
    assert result.expected_matrix == pattern.matrix.to_rows()
    assert result.final_matrix == pattern.matrix.to_rows()
    assert result.final_matrix_hash is not None
    assert result.final_matrix_hash == result.expected_matrix_hash
    assert len(result.events) == draft.rows * 6
    assert all(event.event_type != EventType.FAULT for event in result.events)
    assert result.verification.scope.value == "simulation"
    assert result.verification.status == ValidationStatus.VALID
    assert result.verification.artifact_hash == result.simulation_hash
    assert result.verification.rules_evaluated == (
        "VAL-SIM-001",
        "VAL-SIM-002",
        "VAL-SIM-003",
    )
    assert result.verify() is True


def test_vertical_slice_direct_and_treadle_drafts_simulate_identically() -> None:
    compiled = compile_file(GOLDEN / "dsl" / "twill-22.weave")
    assert compiled.ok and compiled.ir is not None
    pattern = generate_pattern(compiled.ir)
    direct = generate_draft(
        pattern, options=DraftOptions(realization="direct_lift_plan")
    ).draft
    combined = generate_draft(
        pattern, options=DraftOptions(realization="treadle_tie_up")
    ).draft
    direct_result = simulate_draft(direct)
    combined_result = simulate_draft(combined)
    assert direct_result.ok and combined_result.ok
    assert direct_result.final_matrix == combined_result.final_matrix
    assert direct_result.expected_matrix == pattern.matrix.to_rows()
    assert direct_result.verification.status == ValidationStatus.VALID
    assert combined_result.verification.status == ValidationStatus.VALID


def test_vertical_slice_fault_never_claims_completion() -> None:
    draft = twill_draft()
    session = SimulationSession(
        draft,
        SimulatorOptions(
            fault_injection=FaultInjection(
                kind=FaultKind.INVALID_PHASE,
                at_pick=2,
                at_operation=Operation.BEAT_UP,
            )
        ),
    )
    session.run()
    result = session.result()
    assert result.ok is False
    assert result.status == SimulationStatus.FAILED
    assert result.state.phase == LoomPhase.FAULTED
    assert result.verification.status == ValidationStatus.INVALID
    assert "VAL-SIM-001" in result.verification.rule_ids_fired
    assert result.final_matrix != result.expected_matrix
    assert result.matches is False
