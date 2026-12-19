from __future__ import annotations

import pytest
from _sim_helpers import plain_draft, twill_draft
from weave_simulator import (
    EventType,
    SimulationArtifactError,
    SimulationCommandError,
    SimulationSession,
    SimulationStatus,
    SimulatorOptions,
    simulate_draft,
)


def test_simulation_is_deterministic_and_replayable() -> None:
    draft = twill_draft()
    first = simulate_draft(draft)
    second = simulate_draft(draft)
    assert first.to_document() == second.to_document()
    assert first.simulation_hash == second.simulation_hash
    assert first.verification.report_hash() == second.verification.report_hash()
    assert first.status == SimulationStatus.COMPLETED
    assert first.ok is True

    options = SimulatorOptions(max_picks=2, snapshot_interval=2)
    session = SimulationSession(draft, options)
    session.start()
    session.step()
    session.pause()
    session.resume()
    session.fast_forward(2)
    session.reset()
    session.fast_forward(2)
    session.step()
    session.run()
    assert session.status == SimulationStatus.COMPLETED
    assert session.result().ok is True
    assert session.result().verification.status.value == "valid"

    replayed = session.replay()
    assert replayed.status == SimulationStatus.COMPLETED
    assert [event.logical_document() for event in replayed.events] == [
        event.logical_document() for event in session.events
    ]
    assert [snapshot.to_document() for snapshot in replayed.snapshots] == [
        snapshot.to_document() for snapshot in session.snapshots
    ]
    assert replayed.state == session.state
    assert replayed.result().to_document() == session.result().to_document()
    assert replayed.result().simulation_hash == session.result().simulation_hash


def test_snapshot_plus_suffix_commands_reproduce_final_state_and_matrix() -> None:
    draft = twill_draft()
    options = SimulatorOptions(snapshot_interval=1)
    session = SimulationSession(draft, options)
    session.step()
    snapshot = session.get_snapshot()
    assert snapshot.verify()
    assert snapshot.state == session.state
    assert snapshot.pick_index == 1
    assert snapshot.committed_rows == ("1100",)
    suffix_commands = session.command_log[snapshot.command_index :]
    session.run()
    assert session.status == SimulationStatus.COMPLETED

    restored = SimulationSession.from_snapshot(draft, snapshot, options)
    assert restored.simulation_id == snapshot.simulation_id
    assert restored.state == snapshot.state
    assert restored.committed_rows == snapshot.committed_rows
    assert restored.status == SimulationStatus.RUNNING
    suffix_commands = session.command_log[snapshot.command_index :]
    assert [command.name for command in suffix_commands] == ["run"]
    restored.run()
    assert restored.state == session.state
    assert restored.committed_rows == session.committed_rows
    assert restored.status == session.status
    assert restored.result().final_matrix_hash == session.result().final_matrix_hash
    assert restored.result().final_matrix == session.result().final_matrix
    assert restored.events == session.events[len(session.events) - len(restored.events) :]


def test_reconnect_snapshot_and_event_replay_with_duplicate_suppression() -> None:
    draft = twill_draft()
    options = SimulatorOptions(snapshot_interval=1)
    session = SimulationSession(draft, options)
    session.step()
    session.step()
    session.step()
    events = session.events
    snapshot_events = [
        event for event in events if event.event_type == EventType.SNAPSHOT
    ]
    assert len(snapshot_events) == 3
    snapshot_ids = {snapshot.snapshot_id: snapshot for snapshot in session.snapshots}
    for event in snapshot_events:
        assert event.snapshot_ref in snapshot_ids
        assert event.payload["snapshot_id"] == event.snapshot_ref
        snapshot = snapshot_ids[event.snapshot_ref]
        assert event.payload["snapshot_hash"] == snapshot.content_hash()
        assert snapshot.verify()
        assert snapshot.sequence_number == event.sequence_number

    all_sequences = [event.sequence_number for event in events]
    assert all_sequences == list(range(1, len(events) + 1))
    after = events[8].sequence_number
    filtered = session.events_after(after)
    assert all(event.sequence_number > after for event in filtered)
    assert [event.sequence_number for event in filtered] == sorted(
        event.sequence_number for event in filtered
    )
    assert len({event.sequence_number for event in filtered}) == len(filtered)
    with pytest.raises(SimulationCommandError):
        session.events_after(-1)

    bundle = session.reconnect(after)
    assert bundle.after_sequence == after
    assert bundle.snapshot.sequence_number <= after
    assert bundle.snapshot.verify()
    assert all(
        event.sequence_number > bundle.snapshot.sequence_number
        for event in bundle.events
    )
    assert all(event.sequence_number > after for event in bundle.new_events)
    assert [event.sequence_number for event in bundle.new_events] == sorted(
        event.sequence_number for event in bundle.new_events
    )
    assert len({event.sequence_number for event in bundle.new_events}) == len(
        bundle.new_events
    )
    assert bundle.new_events == tuple(
        event for event in events if event.sequence_number > after
    )
    latest = session.reconnect(len(events) + 10)
    assert latest.snapshot.sequence_number <= len(events) + 10
    assert latest.new_events == ()

    # Full snapshot bundle at sequence 0 reconstructs all events in order.
    full = session.reconnect(0)
    assert full.snapshot.sequence_number == 0
    assert full.events == events
    assert full.new_events == events


def test_snapshot_interval_and_final_snapshot_shapes() -> None:
    draft = twill_draft()
    options = SimulatorOptions(snapshot_interval=2)
    session = SimulationSession(draft, options)
    session.run()
    assert session.status == SimulationStatus.COMPLETED
    snapshots = session.snapshots
    assert [snapshot.sequence_number for snapshot in snapshots] == [
        0,
        snapshots[1].sequence_number,
        snapshots[2].sequence_number,
    ]
    assert snapshots[-1].state == session.state
    assert snapshots[-1].committed_rows == session.committed_rows
    assert snapshots[-1].pick_index == 4
    assert snapshots[-1].command_index == 1
    snapshot_events = [
        event for event in session.events if event.event_type == EventType.SNAPSHOT
    ]
    assert len(snapshot_events) == 2
    assert [event.pick_index for event in snapshot_events] == [2, 4]
    for snapshot, event in zip(snapshots[1:], snapshot_events, strict=True):
        assert snapshot.sequence_number == event.sequence_number
        assert snapshot.snapshot_id == event.snapshot_ref

    with pytest.raises(SimulationArtifactError):
        SimulationSession.from_snapshot(
            "not-a-draft",  # type: ignore[arg-type]
            snapshots[-1],
            options,
        )
    with pytest.raises(SimulationArtifactError):
        SimulationSession.from_snapshot(
            draft,
            "not-a-snapshot",  # type: ignore[arg-type]
            options,
        )
    with pytest.raises(SimulationArtifactError):
        SimulationSession.from_snapshot(
            plain_draft(),
            snapshots[-1],
            options,
        )
    assert session.get_snapshot(0).sequence_number == 0
    assert (
        session.get_snapshot(snapshot_events[0].sequence_number).sequence_number
        == snapshot_events[0].sequence_number
    )
    assert session.get_snapshot(None).snapshot_id == snapshots[-1].snapshot_id
