from __future__ import annotations

import statistics
import time

from _sim_helpers import long_twill_draft
from weave_simulator import (
    EventType,
    SimulationSession,
    SimulationStatus,
    SimulatorOptions,
)


def _percentile(values: list[float], fraction: float) -> float:
    ordered = sorted(values)
    index = min(len(ordered) - 1, max(0, round((len(ordered) - 1) * fraction)))
    return ordered[index]


def test_100_pick_step_mode_performance_and_event_volume() -> None:
    draft = long_twill_draft(100)
    assert draft.rows == 100
    timings: list[float] = []
    session = None
    for _ in range(3):
        session = SimulationSession(draft, SimulatorOptions(snapshot_interval=20))
        started = time.perf_counter()
        for _ in range(100):
            session.step()
        timings.append(time.perf_counter() - started)
    assert session is not None
    assert session.status == SimulationStatus.COMPLETED
    result = session.result()
    assert result.ok is True
    assert len(result.events) == 100 * 6 + 5  # snapshot every 20 picks
    assert len(result.events) <= 620
    assert len(session.snapshots) == 6
    assert len(result.final_matrix) == 100
    assert result.verification.status.value == "valid"
    assert all(
        len(event.canonical_json().encode("utf-8")) <= 8192 + 512
        for event in result.events
    )
    median = statistics.median(timings)
    assert median <= 5.0
    assert max(timings) <= 5.0


def test_100_pick_accelerated_mode_performance_and_bounded_events() -> None:
    draft = long_twill_draft(100)
    timings: list[float] = []
    session = None
    for _ in range(3):
        session = SimulationSession(
            draft,
            SimulatorOptions(max_picks=100, snapshot_interval=20),
        )
        started = time.perf_counter()
        events = session.fast_forward(100)
        timings.append(time.perf_counter() - started)
    assert session is not None
    assert session.status == SimulationStatus.COMPLETED
    assert events[0].event_type == EventType.FAST_FORWARD
    assert len(session.events) == 1 + 100 * 6 + 5
    assert len(session.events) <= 620
    result = session.result()
    assert result.ok is True
    assert result.verification.status.value == "valid"
    assert result.final_matrix == result.expected_matrix
    assert len(result.final_matrix) == 100
    median = statistics.median(timings)
    assert median <= 5.0
    assert max(timings) <= 5.0
