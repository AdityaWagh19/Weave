from __future__ import annotations

import copy

import pytest
from _sim_helpers import twill_draft
from weave_domain.canonical import sha256_hex
from weave_simulator import (
    EVENT_SCHEMA_VERSION,
    SIMULATOR_VERSION,
    SNAPSHOT_SCHEMA_VERSION,
    STATE_SCHEMA_VERSION,
    EventType,
    ExecutionStatus,
    FaultInjection,
    FaultKind,
    LoomPhase,
    LoomSnapshot,
    LoomState,
    Operation,
    SimulationConfigError,
    SimulationError,
    SimulationEvent,
    SimulationEventError,
    SimulationSession,
    SimulationStateError,
    SimulatorOptions,
)


def test_event_schema_identity_and_payload_bounds() -> None:
    event = SimulationEvent(
        simulation_id="sim-test",
        sequence_number=1,
        event_type=EventType.PHASE_TRANSITION,
        pick_index=0,
        operation=Operation.SELECT_SHED,
        payload={"from_phase": "idle", "to_phase": "shedding", "lift_set": [1, 2]},
    )
    assert event.schema_version == EVENT_SCHEMA_VERSION
    assert event.simulator_version == SIMULATOR_VERSION
    assert event.event_id == "evt_" + sha256_hex(event.identity_document())[:24]
    assert event.verify() is True
    document = event.to_document()
    assert document["event_type"] == "phase_transition"
    assert document["operation"] == "select_shed"
    assert document["timestamp"] is None
    assert "event_id" not in event.identity_document()
    assert "timestamp" not in event.identity_document()
    roundtripped = SimulationEvent.from_document(copy.deepcopy(document))
    assert roundtripped == event
    assert roundtripped.to_document() == document

    timestamped_a = SimulationEvent(
        simulation_id="sim-test",
        sequence_number=2,
        event_type=EventType.PAUSE,
        pick_index=0,
        timestamp="2026-12-19T00:00:00Z",
    )
    timestamped_b = SimulationEvent(
        simulation_id="sim-test",
        sequence_number=2,
        event_type=EventType.PAUSE,
        pick_index=0,
        timestamp="2030-01-01T00:00:00Z",
    )
    assert timestamped_a == timestamped_b
    assert timestamped_a.event_id == timestamped_b.event_id
    assert timestamped_a.content_hash() == timestamped_b.content_hash()
    assert timestamped_a.logical_document() == timestamped_b.logical_document()
    assert (
        timestamped_a.to_document()["timestamp"]
        != timestamped_b.to_document()["timestamp"]
    )
    restored_ts = SimulationEvent.from_document(timestamped_a.to_document())
    assert restored_ts.timestamp == "2026-12-19T00:00:00Z"
    assert restored_ts.verify() is True

    with pytest.raises(SimulationEventError):
        SimulationEvent(
            simulation_id="sim-test",
            sequence_number=1,
            event_type=EventType.PAUSE,
            pick_index=0,
            payload={"large": "x" * 9000},
        )
    # A phase-transition event requires its operation label.
    with pytest.raises(SimulationEventError):
        SimulationEvent(
            simulation_id="sim-test",
            sequence_number=1,
            event_type=EventType.PHASE_TRANSITION,
            pick_index=0,
        )
    with pytest.raises(SimulationEventError):
        SimulationEvent(
            simulation_id="sim-test",
            sequence_number=0,
            event_type=EventType.PAUSE,
            pick_index=0,
        )
    with pytest.raises(SimulationEventError):
        SimulationEvent.from_document({**document, "unknown": 1})
    tampered = copy.deepcopy(document)
    tampered["event_id"] = "evt_" + "0" * 24
    with pytest.raises(SimulationEventError):
        SimulationEvent.from_document(tampered)
    tampered = copy.deepcopy(document)
    tampered["payload"]["lift_set"] = [9]
    with pytest.raises(SimulationEventError):
        SimulationEvent.from_document(tampered)


def test_state_current_shed_is_derived_and_validated() -> None:
    draft = twill_draft()
    session = SimulationSession(draft)
    initial = session.state
    assert initial.schema_version == STATE_SCHEMA_VERSION
    assert initial.phase == LoomPhase.IDLE
    assert initial.execution_status == ExecutionStatus.STOPPED
    assert initial.current_shed == (False, False, False, False)
    document = initial.to_document()
    assert document["current_shed"] == [False, False, False, False]
    assert initial.verify() is True
    restored = LoomState.from_document(copy.deepcopy(document))
    assert restored == initial
    assert restored.content_hash() == initial.content_hash()

    raised = LoomState(
        simulation_id=initial.simulation_id,
        draft_id=initial.draft_id,
        draft_hash=initial.draft_hash,
        profile_id=initial.profile_id,
        profile_version=initial.profile_version,
        threading=(1, 2, 3, 4),
        shaft_positions=(True, False, True, False),
        total_picks=4,
    )
    assert raised.current_shed == (True, False, True, False)
    raised_doc = raised.to_document()
    assert raised_doc["current_shed"] == [True, False, True, False]

    tampered = copy.deepcopy(raised_doc)
    tampered["current_shed"] = [False, False, False, False]
    with pytest.raises(SimulationStateError):
        LoomState.from_document(tampered)
    with pytest.raises(SimulationStateError):
        LoomState.from_document({**raised_doc, "unknown": 1})

    with pytest.raises(SimulationStateError):
        LoomState(
            simulation_id="sim-test",
            draft_hash="0" * 64,
            profile_id="p",
            profile_version="1.0",
            threading=(5,),
            shaft_positions=(False,),
            total_picks=1,
        )
    with pytest.raises(SimulationStateError):
        LoomState(
            simulation_id="sim-test",
            draft_hash="0" * 64,
            profile_id="p",
            profile_version="1.0",
            threading=(1,),
            shaft_positions=(False,),
            total_picks=1,
            current_pick=2,
        )
    with pytest.raises(SimulationStateError):
        LoomState(
            simulation_id="sim-test",
            draft_hash="0" * 64,
            profile_id="p",
            profile_version="1.0",
            threading=(1,),
            shaft_positions=(False,),
            total_picks=1,
            selected_lift_set=(1, 1),
        )
    with pytest.raises(SimulationStateError):
        LoomState(
            simulation_id="sim-test",
            draft_hash="0" * 64,
            profile_id="p",
            profile_version="1.0",
            threading=(1,),
            shaft_positions=(False,),
            total_picks=1,
            committed_row_count=1,
            fabric_length_picks=2,
        )

    # Expose current_shed derivation after OPEN_SHED through the state machine.
    state_machine = SimulationSession(twill_draft())
    state_machine.step_phase()  # select
    state_machine.step_phase()  # open
    state = state_machine.state
    assert state.next_operation == Operation.INSERT_WEFT
    assert state.current_shed == (True, True, False, False)
    assert state.to_document()["current_shed"] == [True, True, False, False]


def test_snapshot_roundtrip_identity_and_tamper_rejection() -> None:
    draft = twill_draft()
    session = SimulationSession(draft, SimulatorOptions(snapshot_interval=1))
    session.step()
    snapshot = session.get_snapshot()
    assert isinstance(snapshot, LoomSnapshot)
    assert snapshot.schema_version == SNAPSHOT_SCHEMA_VERSION
    assert snapshot.sequence_number == snapshot.state.last_sequence_number
    assert snapshot.snapshot_id.startswith("snp_")
    assert snapshot.verify() is True
    document = snapshot.to_document()
    assert document["committed_rows"] == [session.committed_rows[0]]
    assert document["fabric_matrix_hash"] == snapshot.fabric_matrix_hash
    restored = LoomSnapshot.from_document(copy.deepcopy(document))
    assert restored == snapshot
    assert restored.content_hash() == snapshot.content_hash()

    tampered = copy.deepcopy(document)
    tampered["committed_rows"] = ["1111"]
    with pytest.raises(SimulationStateError):
        LoomSnapshot.from_document(tampered)
    tampered = copy.deepcopy(document)
    tampered["state"]["shaft_positions"] = [True, True, True, True]
    with pytest.raises(SimulationStateError):
        LoomSnapshot.from_document(tampered)
    tampered = copy.deepcopy(document)
    tampered["snapshot_id"] = "snp_" + "0" * 24
    with pytest.raises(SimulationStateError):
        LoomSnapshot.from_document(tampered)
    with pytest.raises(SimulationStateError):
        LoomSnapshot.from_document({**document, "unknown": 1})


def test_options_and_fault_injection_schema() -> None:
    default = SimulatorOptions()
    assert default.max_picks == 100
    assert default.max_fast_forward_picks == 100
    assert default.snapshot_interval == 50
    assert default.fault_injection_config is None
    assert default.to_document() == {
        "max_picks": 100,
        "snapshot_interval": 50,
        "fault_injection": None,
    }
    restored = SimulatorOptions.from_document(default.to_document())
    assert restored == default
    assert restored.to_document() == default.to_document()

    fault = FaultInjection(
        kind=FaultKind.INVALID_PHASE,
        at_pick=1,
        at_operation=Operation.TAKE_UP,
    )
    assert fault.matches(1, Operation.TAKE_UP)
    assert not fault.matches(0, Operation.TAKE_UP)
    assert not fault.matches(1, Operation.BEAT_UP)
    options = SimulatorOptions(
        max_picks=250,
        snapshot_interval=20,
        fault_injection=fault,
    )
    assert options.fault_injection_config == fault
    document = options.to_document()
    assert document["fault_injection"] == {
        "kind": "invalid_phase",
        "at_pick": 1,
        "at_operation": "take_up",
    }
    assert SimulatorOptions.from_document(document) == options
    assert SimulatorOptions(fault_injection=True).fault_injection_config == FaultInjection(
        kind=FaultKind.INVALID_PHASE
    )
    assert (
        SimulatorOptions(fault_injection="row_mismatch").fault_injection_config
        == FaultInjection(kind=FaultKind.ROW_MISMATCH)
    )
    assert (
        SimulatorOptions(
            fault_injection={"kind": "missing_shaft", "at_pick": 2}
        ).fault_injection_config
        == FaultInjection(kind=FaultKind.MISSING_SHAFT, at_pick=2)
    )
    assert SimulatorOptions(fault_injection=False).fault_injection_config is None

    with pytest.raises(SimulationConfigError):
        SimulatorOptions(max_picks=0)
    with pytest.raises(SimulationConfigError):
        SimulatorOptions(snapshot_interval=0)
    with pytest.raises(SimulationConfigError):
        SimulatorOptions(fault_injection="unknown")
    with pytest.raises(SimulationConfigError):
        SimulatorOptions(fault_injection=123)
    with pytest.raises(SimulationConfigError):
        SimulatorOptions.from_document({"unknown": 1})
    with pytest.raises(SimulationConfigError):
        FaultInjection(kind="bad")
    with pytest.raises(SimulationConfigError):
        FaultInjection(kind=FaultKind.INVALID_PHASE, at_pick=-1)
    with pytest.raises(SimulationConfigError):
        FaultInjection(kind=FaultKind.INVALID_PHASE, at_operation="bad")
    assert issubclass(SimulationEventError, SimulationError)
    assert issubclass(SimulationStateError, SimulationError)
