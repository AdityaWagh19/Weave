from __future__ import annotations

import copy
from concurrent.futures import ThreadPoolExecutor

import pytest
from _sim_helpers import make_draft, twill_draft
from weave_simulator import (
    ExecutionStatus,
    SimulationCommandError,
    SimulationSession,
    SimulationStatus,
    SimulatorOptions,
)


def test_start_pause_resume_and_stop_commands() -> None:
    draft = twill_draft()
    session = SimulationSession(draft)
    events = session.start()
    assert len(events) == 1
    assert events[0].event_type.value == "start"
    assert events[0].payload == {"from_status": "created", "to_status": "running"}
    assert session.status == SimulationStatus.RUNNING
    assert session.state.execution_status == ExecutionStatus.RUNNING
    assert session.state.phase.value == "idle"
    assert session.start() == ()
    assert session.status == SimulationStatus.RUNNING

    assert len(session.step()) == 6
    assert session.state.current_pick == 1
    events = session.pause()
    assert len(events) == 1
    assert events[0].event_type.value == "pause"
    assert session.status == SimulationStatus.PAUSED
    assert session.state.execution_status == ExecutionStatus.PAUSED
    assert session.state.phase.value == "shedding"

    events = session.resume()
    assert len(events) == 1
    assert events[0].event_type.value == "resume"
    assert session.status == SimulationStatus.RUNNING
    assert session.state.execution_status == ExecutionStatus.RUNNING

    events = session.stop()
    assert len(events) == 1
    assert events[0].event_type.value == "stop"
    assert session.status == SimulationStatus.STOPPED
    assert session.state.execution_status == ExecutionStatus.STOPPED
    assert session.committed_rows == ("1100",)
    assert session.state.committed_row_count == 1

    # Any further step while stopped is an illegal command and faults.
    events = session.step()
    assert events[-1].event_type.value == "fault"
    assert session.status == SimulationStatus.FAILED
    assert session.state.phase.value == "faulted"
    assert session.state.execution_status == ExecutionStatus.ERROR
    assert session.committed_rows == ("1100",)


def test_invalid_pause_resume_start_commands_fault_deterministically() -> None:
    draft = twill_draft()
    session = SimulationSession(draft)
    events = session.pause()
    assert events[-1].event_type.value == "fault"
    assert session.status == SimulationStatus.FAILED
    assert session.state.phase.value == "faulted"
    assert session.state.execution_status == ExecutionStatus.ERROR
    assert session.committed_rows == ()

    # Resume without pause also faults when attempted from a fresh session.
    other = SimulationSession(draft)
    events = other.resume()
    assert events[-1].event_type.value == "fault"
    assert other.status == SimulationStatus.FAILED

    # Pausing twice: the second pause is invalid.
    third = SimulationSession(draft)
    third.step()
    third.pause()
    assert third.status == SimulationStatus.PAUSED
    events = third.pause()
    assert events[-1].event_type.value == "fault"
    assert third.status == SimulationStatus.FAILED
    assert third.committed_rows == ("1100",)


def test_reset_restores_initial_state_but_keeps_event_history() -> None:
    draft = twill_draft()
    session = SimulationSession(draft)
    session.step()
    session.step()
    assert session.state.current_pick == 2
    assert len(session.committed_rows) == 2
    before_events = len(session.events)
    reset_events = session.reset()
    assert len(reset_events) == 1
    reset_event = reset_events[0]
    assert reset_event.event_type.value == "reset"
    assert reset_event.payload["discarded_committed_rows"] == 2
    assert session.status == SimulationStatus.CREATED
    state = session.state
    assert state.phase.value == "idle"
    assert state.execution_status == ExecutionStatus.STOPPED
    assert state.current_pick == 0
    assert state.committed_row_count == 0
    assert state.fabric_length_picks == 0
    assert state.fabric_matrix_hash is None
    assert state.shaft_positions == (False, False, False, False)
    assert state.selected_lift_set is None
    assert state.next_operation is None
    assert state.weft_inserted is False
    assert state.reed_position == 0
    assert state.fault_reason is None
    assert session.committed_rows == ()
    assert len(session.events) == before_events + 1
    sequences = [event.sequence_number for event in session.events]
    assert sequences == list(range(1, len(sequences) + 1))

    session.run()
    assert session.status == SimulationStatus.COMPLETED
    assert session.committed_rows == ("1100", "0110", "0011", "1001")
    result = session.result()
    assert result.ok is True
    assert result.verification.status.value == "valid"

    # Reset from a completed run also returns to the initial state.
    session.reset()
    assert session.status == SimulationStatus.CREATED
    assert session.committed_rows == ()
    assert session.state.current_pick == 0


def test_fast_forward_is_bounded_and_executes_picks_atomically() -> None:
    draft = twill_draft()
    options = SimulatorOptions(max_picks=2)
    session = SimulationSession(draft, options)
    before_events = len(session.events)
    before_state = copy.deepcopy(session.state.to_document())
    with pytest.raises(SimulationCommandError) as excinfo:
        session.fast_forward(3)
    assert excinfo.value.code.value == "SIM_INVALID_CONFIG"
    assert len(session.events) == before_events
    assert session.state.to_document() == before_state
    with pytest.raises(SimulationCommandError):
        session.fast_forward(0)

    events = session.fast_forward()
    assert events[0].event_type.value == "fast_forward"
    assert events[0].payload == {"requested_picks": 2, "configured_limit": 2}
    assert len(events) == 13  # one command event + 2 picks x 6 operations
    assert session.status == SimulationStatus.RUNNING
    assert session.state.current_pick == 2
    assert len(session.committed_rows) == 2
    assert session.state.committed_row_count == 2
    assert session.state.fabric_length_picks == 2

    events = session.fast_forward(2)
    assert events[0].event_type.value == "fast_forward"
    assert session.status == SimulationStatus.COMPLETED
    assert session.state.current_pick == 4
    assert session.committed_rows == ("1100", "0110", "0011", "1001")
    result = session.result()
    assert result.ok is True
    assert len(session.events) == 1 + 12 + 1 + 12
    assert [event.sequence_number for event in session.events] == list(
        range(1, len(session.events) + 1)
    )


def test_run_completes_and_repeated_run_faults() -> None:
    draft = twill_draft()
    session = SimulationSession(draft)
    events = session.run()
    assert len(events) == 24
    assert session.status == SimulationStatus.COMPLETED
    assert session.state.phase.value == "completed"
    assert session.state.execution_status == ExecutionStatus.STOPPED
    assert session.state.current_pick == 4
    assert session.committed_rows == ("1100", "0110", "0011", "1001")
    assert session.result().ok is True

    before_events = len(session.events)
    before_rows = session.committed_rows
    events = session.run()
    assert len(events) == 1
    assert events[0].event_type.value == "fault"
    assert session.status == SimulationStatus.FAILED
    assert session.state.phase.value == "faulted"
    assert session.state.execution_status == ExecutionStatus.ERROR
    assert session.committed_rows == before_rows
    assert len(session.events) == before_events + 1


def test_concurrent_commands_are_serialized() -> None:
    draft = make_draft("twill", "2/2", repeat=(4, 4), dimensions=(8, 8))
    session = SimulationSession(draft)

    def do_step() -> tuple[int, int]:
        events = session.step()
        return len(events), events[-1].sequence_number

    with ThreadPoolExecutor(max_workers=4) as executor:
        results = list(executor.map(lambda _: do_step(), range(8)))
    assert all(count == 6 for count, _ in results)
    assert session.status == SimulationStatus.COMPLETED
    assert session.state.current_pick == 8
    assert len(session.committed_rows) == 8
    assert len(session.events) == 48
    assert [event.sequence_number for event in session.events] == list(
        range(1, 49)
    )
    assert all(event.event_type.value != "fault" for event in session.events)
    assert session.result().ok is True
