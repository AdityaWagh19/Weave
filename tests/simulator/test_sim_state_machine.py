from __future__ import annotations

import copy

import pytest
from _sim_helpers import make_draft, twill_draft
from weave_domain import LoomProfile, Matrix, Repeat
from weave_drafts import ReedMetadata, generate_draft
from weave_patterns import GeneratorInfo, create_artifact
from weave_patterns.artifact import thaw_data
from weave_simulator import (
    EventType,
    ExecutionStatus,
    FaultInjection,
    FaultKind,
    LoomPhase,
    Operation,
    SimulationSession,
    SimulationStatus,
    SimulatorOptions,
    simulate_draft,
)


def test_initial_state_and_step_executes_six_ordered_operations() -> None:
    draft = twill_draft()
    session = SimulationSession(draft)
    state = session.state
    assert session.status == SimulationStatus.CREATED
    assert session.simulation_id.startswith("sim_")
    assert len(session.simulation_id) == 28
    assert state.phase == LoomPhase.IDLE
    assert state.execution_status == ExecutionStatus.STOPPED
    assert state.current_pick == 0
    assert state.shaft_positions == (False, False, False, False)
    assert state.current_shed == (False, False, False, False)
    assert state.selected_lift_set is None
    assert state.next_operation is None
    assert state.weft_inserted is False
    assert state.committed_row_count == 0
    assert state.fabric_length_picks == 0
    assert state.reed_position == 0
    assert state.fabric_matrix_hash is None
    assert session.committed_rows == ()
    assert session.expected_matrix == ("1100", "0110", "0011", "1001")
    assert len(session.events) == 0
    assert len(session.snapshots) == 1
    assert session.snapshots[0].sequence_number == 0

    events = session.step()
    assert len(events) == 6
    assert [event.operation for event in events] == [
        Operation.SELECT_SHED,
        Operation.OPEN_SHED,
        Operation.INSERT_WEFT,
        Operation.BEAT_UP,
        Operation.TAKE_UP,
        Operation.ADVANCE,
    ]
    assert [event.event_type for event in events] == [
        EventType.PHASE_TRANSITION,
        EventType.PHASE_TRANSITION,
        EventType.PHASE_TRANSITION,
        EventType.PICK_COMMIT,
        EventType.PHASE_TRANSITION,
        EventType.PHASE_TRANSITION,
    ]
    assert [event.pick_index for event in events] == [0] * 6
    assert [event.sequence_number for event in events] == [1, 2, 3, 4, 5, 6]
    assert events[0].payload["from_phase"] == "idle"
    assert events[0].payload["to_phase"] == "shedding"
    assert events[0].payload["lift_set"] == (1, 2)
    assert events[3].payload["row"] == "1100"
    assert events[3].payload["committed_row_count"] == 1
    assert sessions_states(session) == (
        LoomPhase.SHEDDING,
        ExecutionStatus.RUNNING,
        1,
        1,
        1,
    )
    assert session.status == SimulationStatus.RUNNING
    assert session.committed_rows == ("1100",)
    assert session.state.current_shed == (False, False, False, False)
    assert session.state.last_sequence_number == 6


def sessions_states(session: SimulationSession) -> tuple[object, ...]:
    state = session.state
    return (
        state.phase,
        state.execution_status,
        state.current_pick,
        state.committed_row_count,
        state.fabric_length_picks,
    )


def test_phase_by_phase_preconditions_and_postconditions() -> None:
    draft = twill_draft()
    session = SimulationSession(draft)

    event = session.step_phase()[0]
    assert event.operation == Operation.SELECT_SHED
    assert event.event_type == EventType.PHASE_TRANSITION
    state = session.state
    assert state.phase == LoomPhase.SHEDDING
    assert state.next_operation == Operation.OPEN_SHED
    assert state.selected_lift_set == (1, 2)
    assert state.shaft_positions == (False, False, False, False)
    assert state.current_shed == (False, False, False, False)

    event = session.step_phase()[0]
    assert event.operation == Operation.OPEN_SHED
    state = session.state
    assert state.phase == LoomPhase.SHEDDING
    assert state.next_operation == Operation.INSERT_WEFT
    assert state.shaft_positions == (True, True, False, False)
    assert state.current_shed == (True, True, False, False)

    event = session.step_phase()[0]
    assert event.operation == Operation.INSERT_WEFT
    state = session.state
    assert state.phase == LoomPhase.WEFT_INSERTION
    assert state.weft_inserted is True
    assert state.next_operation == Operation.BEAT_UP
    assert state.committed_row_count == 0

    # No row exists before BEAT_UP.
    assert session.committed_rows == ()

    event = session.step_phase()[0]
    assert event.operation == Operation.BEAT_UP
    assert event.event_type == EventType.PICK_COMMIT
    state = session.state
    assert state.phase == LoomPhase.BEAT_UP
    assert state.weft_inserted is False
    assert state.committed_row_count == 1
    assert state.fabric_length_picks == 0
    assert state.fabric_matrix_hash is not None
    assert state.reed_position == 1
    assert state.next_operation == Operation.TAKE_UP
    assert session.committed_rows == ("1100",)

    event = session.step_phase()[0]
    assert event.operation == Operation.TAKE_UP
    state = session.state
    assert state.phase == LoomPhase.TAKE_UP
    assert state.fabric_length_picks == 1
    assert state.committed_row_count == 1
    assert state.next_operation == Operation.ADVANCE

    event = session.step_phase()[0]
    assert event.operation == Operation.ADVANCE
    state = session.state
    assert state.phase == LoomPhase.SHEDDING
    assert state.current_pick == 1
    assert state.next_operation is None
    assert state.selected_lift_set is None
    assert state.shaft_positions == (False, False, False, False)
    assert state.committed_row_count == 1
    assert state.fabric_length_picks == 1

    # Completing the remaining picks through step() reaches COMPLETED.
    while session.status == SimulationStatus.RUNNING:
        session.step_phase()
    state = session.state
    assert state.phase == LoomPhase.COMPLETED
    assert state.execution_status == ExecutionStatus.STOPPED
    assert session.status == SimulationStatus.COMPLETED
    assert state.current_pick == 4
    assert state.committed_row_count == 4
    assert state.fabric_length_picks == 4
    assert state.next_operation is None
    assert session.committed_rows == session.expected_matrix


def test_step_after_completion_faults_and_preserves_rows() -> None:
    draft = twill_draft()
    session = SimulationSession(draft)
    session.run()
    assert session.status == SimulationStatus.COMPLETED
    before_rows = session.committed_rows
    before_event_count = len(session.events)
    events = session.step()
    assert len(events) == 1
    fault = events[0]
    assert fault.event_type == EventType.FAULT
    assert fault.payload["phase_before"] == "completed"
    assert session.status == SimulationStatus.FAILED
    assert session.state.phase == LoomPhase.FAULTED
    assert session.state.execution_status == ExecutionStatus.ERROR
    assert session.state.fault_reason is not None
    assert session.committed_rows == before_rows
    assert session.state.committed_row_count == 4
    assert session.state.fabric_length_picks == 4
    assert len(session.events) == before_event_count + 1
    assert session.result().ok is False
    assert session.result().verification.status.value == "invalid"


def test_fault_injection_before_beat_up_never_commits_partial_row() -> None:
    draft = twill_draft()
    original_document = copy.deepcopy(draft.to_document())
    for injection in [
        FaultInjection(
            kind=FaultKind.INVALID_PHASE,
            at_pick=0,
            at_operation=Operation.INSERT_WEFT,
        ),
        FaultInjection(kind=FaultKind.ROW_MISMATCH),
        FaultInjection(kind=FaultKind.MISSING_SHAFT),
        FaultInjection(kind=FaultKind.MISSING_TREADLE),
        FaultInjection(kind=FaultKind.CORRUPT_REF),
    ]:
        session = SimulationSession(
            draft, SimulatorOptions(fault_injection=injection)
        )
        events = session.step()
        assert session.status == SimulationStatus.FAILED
        assert session.state.phase == LoomPhase.FAULTED
        assert session.state.execution_status == ExecutionStatus.ERROR
        assert session.state.fault_reason is not None
        assert session.committed_rows == ()
        assert session.state.committed_row_count == 0
        assert session.state.fabric_length_picks == 0
        assert session.state.fabric_matrix_hash is None
        assert any(event.event_type == EventType.FAULT for event in events)
        fault = next(event for event in events if event.event_type == EventType.FAULT)
        assert injection.kind.value in fault.payload["reason"]
        assert draft.to_document() == original_document


def test_fault_after_beat_up_preserves_whole_row_but_cycle_incomplete() -> None:
    draft = twill_draft()
    injection = FaultInjection(
        kind=FaultKind.INVALID_PHASE,
        at_pick=1,
        at_operation=Operation.TAKE_UP,
    )
    session = SimulationSession(draft, SimulatorOptions(fault_injection=injection))
    events = session.run()
    assert session.status == SimulationStatus.FAILED
    state = session.state
    assert state.phase == LoomPhase.FAULTED
    assert state.execution_status == ExecutionStatus.ERROR
    assert state.current_pick == 1
    assert state.committed_row_count == 2
    assert state.fabric_length_picks == 1
    assert len(session.committed_rows) == 2
    assert session.committed_rows == ("1100", "0110")
    assert state.fabric_matrix_hash is not None
    assert any(event.event_type == EventType.FAULT for event in events)
    assert any(
        event.event_type == EventType.PICK_COMMIT and event.pick_index == 1
        for event in events
    )
    result = session.result()
    assert result.ok is False
    assert result.status == SimulationStatus.FAILED
    assert result.final_matrix == ("1100", "0110")
    assert result.verification.status.value == "invalid"
    assert {"VAL-SIM-002", "VAL-SIM-003"} <= set(result.verification.rule_ids_fired)

    # Reset returns to the initial state; a fresh session (without the
    # configured test injection) completes normally on the same draft.
    session.reset()
    assert session.status == SimulationStatus.CREATED
    assert session.committed_rows == ()
    assert session.state.current_pick == 0
    fresh = SimulationSession(draft)
    fresh.run()
    assert fresh.status == SimulationStatus.COMPLETED
    assert fresh.committed_rows == ("1100", "0110", "0011", "1001")
    assert fresh.result().ok is True


def test_empty_lift_faults_before_any_commit() -> None:
    pattern = create_artifact(
        matrix=Matrix.from_rows(("00", "10")),
        declared_repeat=Repeat(warp=2, weft=2),
        generator=GeneratorInfo("manual", None),
        parameters={},
    )
    profile = LoomProfile(
        profile_id="empty-lift-profile",
        profile_version="1.0",
        min_shafts=2,
        max_shafts=4,
        min_treadles=0,
        max_treadles=4,
        supports_empty_lift_sets=True,
    )
    draft = generate_draft(pattern, profile).draft
    assert draft.lift_plan[0] == ()
    session = SimulationSession(draft)
    events = session.step()
    assert session.status == SimulationStatus.FAILED
    assert session.state.phase == LoomPhase.FAULTED
    assert session.state.execution_status == ExecutionStatus.ERROR
    assert session.committed_rows == ()
    assert session.state.committed_row_count == 0
    fault = next(event for event in events if event.event_type == EventType.FAULT)
    assert fault.payload["code"] == "SIM_INVALID_LIFT_SET"
    assert "empty lift set" in fault.payload["reason"]


def test_reed_beat_up_enabled_controls_reed_position() -> None:
    disabled = make_draft(
        reed=ReedMetadata(beat_up_enabled=False, reed_width_mm=None),
    )
    session = SimulationSession(disabled)
    session.run()
    assert session.result().ok is True
    assert session.state.committed_row_count == 4
    assert session.state.reed_position == 0

    enabled = make_draft(
        reed=ReedMetadata(beat_up_enabled=True, reed_width_mm=80),
    )
    session = SimulationSession(enabled)
    session.run()
    assert session.result().ok is True
    assert session.state.reed_position == 4


def test_direct_only_and_combined_drafts_simulate_equally() -> None:
    direct = make_draft(realization="direct_lift_plan")
    combined = make_draft(realization="treadle_tie_up")
    direct_result = simulate_draft(direct)
    combined_result = simulate_draft(combined)
    assert direct_result.ok and combined_result.ok
    assert direct_result.final_matrix == combined_result.final_matrix
    assert (
        direct_result.verification.status.value == "valid"
        and combined_result.verification.status.value == "valid"
    )
    assert direct_result.events[0].operation == Operation.SELECT_SHED


def test_completion_defense_detects_corrupted_committed_matrix() -> None:
    draft = twill_draft()
    session = SimulationSession(draft)
    for _ in range(3):
        session.step()
    # Pick 3: walk through SELECT/OPEN/INSERT/BEAT_UP/TAKE_UP.
    for _ in range(5):
        session.step_phase()
    assert session.state.next_operation == Operation.ADVANCE
    assert len(session.committed_rows) == 4
    # Simulate a corrupted committed row after beat-up/take-up but before
    # final advance; completion must fail rather than claim success.
    session._committed_rows[-1] = "0000"
    from dataclasses import replace

    from weave_simulator import fabric_hash

    session._state = replace(
        session._state,
        fabric_matrix_hash=fabric_hash(session._committed_rows),
    )
    event = session.step_phase()[0]
    assert event.event_type == EventType.FAULT
    assert event.payload["code"] == "SIM_COMPLETION_MISMATCH"
    assert event.payload["first_mismatch"] == {
        "pick": 3,
        "end": 0,
        "expected": 1,
        "actual": 0,
    }
    assert session.status == SimulationStatus.FAILED
    assert session.state.phase == LoomPhase.FAULTED
    assert session.state.execution_status == ExecutionStatus.ERROR
    result = session.result()
    assert result.ok is False
    assert result.matches is False
    assert result.verification.status.value == "invalid"


def test_corrupt_draft_provenance_is_rejected_at_session_creation() -> None:
    from dataclasses import replace

    draft = twill_draft()
    base_provenance = thaw_data(draft.provenance)  # type: ignore[arg-type]
    assert isinstance(base_provenance, dict)
    picks = base_provenance["picks"]
    assert isinstance(picks, list)
    picks[0]["source_row"] = [0, 0, 0, 0]
    corrupted = replace(
        draft,
        provenance=base_provenance,  # type: ignore[arg-type]
        draft_id="",
    )
    from weave_simulator import SimulationArtifactError

    with pytest.raises(SimulationArtifactError):
        SimulationSession(corrupted)
