"""Simulation manager, commands, events, WebSocket and restart recovery tests."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect
from weave_api.config import Settings
from weave_api.main import create_app

from tests.api.conftest import (
    SMALL_DEMO_PROMPT,
    create_design_with_run,
    make_settings,
)


def create_manual_draft(
    client: TestClient, prompt: str = "A plain weave, 2 by 2."
) -> dict[str, Any]:
    interpret = client.post("/api/v1/nlp/interpret", json={"prompt": prompt})
    assert interpret.status_code == 200, interpret.text
    dsl = client.post(
        "/api/v1/dsl/generate", json={"design_spec": interpret.json()["design_spec"]}
    )
    assert dsl.status_code == 200, dsl.text
    compiled = client.post(
        "/api/v1/compiler/compile", json={"dsl_source": dsl.json()["dsl_source"]}
    )
    assert compiled.status_code == 200, compiled.text
    pattern = client.post(
        "/api/v1/patterns/generate", json={"ir": compiled.json()["ir"]}
    )
    assert pattern.status_code == 200, pattern.text
    draft = client.post(
        "/api/v1/drafts/generate", json={"pattern": pattern.json()["pattern"]}
    )
    assert draft.status_code == 200, draft.text
    return draft.json()["draft"]


def create_simulation(
    client: TestClient, draft: dict[str, Any], **extra: Any
) -> dict[str, Any]:
    response = client.post("/api/v1/simulations", json={"draft": draft, **extra})
    assert response.status_code == 201, response.text
    return response.json()


def test_command_lifecycle_and_state_conflicts(client: TestClient) -> None:
    draft = create_manual_draft(client, "A plain weave, 4 by 4.")
    simulation = create_simulation(client, draft)
    sim_id = simulation["simulation_id"]
    assert simulation["status"] == "created"

    state = client.get(f"/api/v1/simulations/{sim_id}/state").json()
    assert state["status"] == "created"
    assert state["state"]["phase"] == "idle"
    assert state["state"]["current_pick"] == 0
    assert state["latest_sequence"] == 0

    # Illegal pause from created: 409 and no event/state mutation.
    illegal = client.post(
        f"/api/v1/simulations/{sim_id}/commands", json={"command": "pause"}
    )
    assert illegal.status_code == 409
    error = illegal.json()["error"]
    assert error["code"] == "STATE_CONFLICT"
    assert error["stage"] == "simulation"
    assert error["correlation_id"] == illegal.headers["x-request-id"]
    events_after_illegal = client.get(f"/api/v1/simulations/{sim_id}/events").json()
    assert events_after_illegal["events"] == []

    step = client.post(
        f"/api/v1/simulations/{sim_id}/commands", json={"command": "step"}
    )
    assert step.status_code == 200, step.text
    step_body = step.json()
    assert step_body["status"] == "running"
    assert step_body["state"]["current_pick"] == 1
    assert step_body["state"]["committed_row_count"] == 1
    assert step_body["events"]
    sequences = [event["sequence_number"] for event in step_body["events"]]
    assert sequences == sorted(sequences)

    pause = client.post(
        f"/api/v1/simulations/{sim_id}/commands", json={"command": "pause"}
    )
    assert pause.status_code == 200, pause.text
    assert pause.json()["status"] == "paused"
    paused_state = client.get(f"/api/v1/simulations/{sim_id}/state").json()
    assert paused_state["status"] == "paused"
    assert paused_state["state"]["execution_status"] == "paused"
    assert paused_state["state"]["current_pick"] == 1

    # Illegal step/pause while paused, no partial commit.
    for command in ("step", "run", "pause"):
        response = client.post(
            f"/api/v1/simulations/{sim_id}/commands", json={"command": command}
        )
        assert response.status_code == 409
        assert response.json()["error"]["code"] == "STATE_CONFLICT"
    assert client.get(f"/api/v1/simulations/{sim_id}/state").json()["state"]["current_pick"] == 1

    resume = client.post(
        f"/api/v1/simulations/{sim_id}/commands", json={"command": "resume"}
    )
    assert resume.status_code == 200
    assert resume.json()["status"] == "running"

    bound_error = client.post(
        f"/api/v1/simulations/{sim_id}/commands",
        json={"command": "fast_forward", "max_picks": 9999},
    )
    assert bound_error.status_code == 422
    assert bound_error.json()["error"]["code"] == "SIMULATION_COMMAND_INVALID"

    fast = client.post(
        f"/api/v1/simulations/{sim_id}/commands",
        json={"command": "fast_forward", "count": 1},
    )
    assert fast.status_code == 200
    assert fast.json()["status"] in {"running", "completed"}
    assert "final_matrix" in fast.json()
    assert "matches" in fast.json()

    run = client.post(
        f"/api/v1/simulations/{sim_id}/commands", json={"command": "run"}
    )
    assert run.status_code == 200, run.text
    completed = run.json()
    assert completed["status"] == "completed"
    assert completed["ok"] is True
    assert completed["final_matrix_hash"]

    detail = client.get(f"/api/v1/simulations/{sim_id}").json()
    assert detail["status"] == "completed"
    assert detail["matches"] is True
    assert detail["final_matrix"] == detail["expected_matrix"]
    assert detail["verification"]["status"] == "valid"
    assert detail["event_count"] == completed["event_count"]

    # Illegal step after completion: 409, no new events.
    before = client.get(f"/api/v1/simulations/{sim_id}/events").json()["event_count"]
    after_complete = client.post(
        f"/api/v1/simulations/{sim_id}/commands", json={"command": "step"}
    )
    assert after_complete.status_code == 409
    assert client.get(f"/api/v1/simulations/{sim_id}/events").json()["event_count"] == before

    reset = client.post(
        f"/api/v1/simulations/{sim_id}/commands", json={"command": "reset"}
    )
    assert reset.status_code == 200
    reset_body = reset.json()
    assert reset_body["status"] == "created"
    assert reset_body["state"]["current_pick"] == 0
    assert reset_body["state"]["committed_row_count"] == 0
    assert reset_body["event_count"] > before  # append-only history grew
    events = client.get(f"/api/v1/simulations/{sim_id}/events").json()["events"]
    reset_events = [e for e in events if e["event_type"] == "reset"]
    assert reset_events
    assert reset_events[-1]["sequence_number"] == reset_body["latest_sequence"]

    stop = client.post(
        f"/api/v1/simulations/{sim_id}/commands", json={"command": "stop"}
    )
    assert stop.status_code == 200
    assert stop.json()["status"] == "stopped"

    unknown = client.post(
        f"/api/v1/simulations/{sim_id}/commands", json={"command": "explode"}
    )
    assert unknown.status_code == 422
    assert unknown.json()["error"]["code"] == "SIMULATION_COMMAND_INVALID"

    missing = client.post(
        "/api/v1/simulations/sim_missing/commands", json={"command": "run"}
    )
    assert missing.status_code == 404
    assert missing.json()["error"]["code"] == "NOT_FOUND"


def test_events_replay_pagination_and_validation(client: TestClient) -> None:
    draft = create_manual_draft(client)
    sim_id = create_simulation(client, draft)["simulation_id"]
    client.post(f"/api/v1/simulations/{sim_id}/commands", json={"command": "run"})
    all_events = client.get(f"/api/v1/simulations/{sim_id}/events?after=0").json()
    assert all_events["events"]
    sequences = [e["sequence_number"] for e in all_events["events"]]
    assert sequences == sorted(sequences)
    assert len(sequences) == len(set(sequences))
    for event in all_events["events"]:
        assert {"sequence_number", "event_type", "pick_index", "phase", "payload"} <= set(event)
        assert event["simulation_id"] == sim_id

    if len(sequences) >= 4:
        page1 = client.get(
            f"/api/v1/simulations/{sim_id}/events?after=0&limit=2"
        ).json()
        assert [e["sequence_number"] for e in page1["events"]] == sequences[:2]
        assert page1["has_more"] is True
        cursor = page1["events"][-1]["sequence_number"]
        page2 = client.get(
            f"/api/v1/simulations/{sim_id}/events?after={cursor}&limit=2"
        ).json()
        assert [e["sequence_number"] for e in page2["events"]] == sequences[2:4]

    tail = client.get(
        f"/api/v1/simulations/{sim_id}/events?after={sequences[-1]}"
    ).json()
    assert tail["events"] == []
    assert tail["latest_sequence"] == sequences[-1]

    invalid = client.get(f"/api/v1/simulations/{sim_id}/events?after=-1")
    assert invalid.status_code == 400
    assert invalid.json()["error"]["code"] == "REQUEST_INVALID"


def test_simulation_create_and_command_idempotency(client: TestClient) -> None:
    draft = create_manual_draft(client)
    first = client.post(
        "/api/v1/simulations",
        json={"draft": draft, "idempotency_key": "sim-key-1"},
    )
    second = client.post(
        "/api/v1/simulations",
        json={"draft": draft, "idempotency_key": "sim-key-1"},
    )
    assert first.status_code == second.status_code == 201
    assert first.json()["simulation_id"] == second.json()["simulation_id"]
    sim_id = first.json()["simulation_id"]
    conflict = client.post(
        "/api/v1/simulations",
        json={"draft": draft, "idempotency_key": "sim-key-1", "auto_run": True},
    )
    assert conflict.status_code == 409
    assert conflict.json()["error"]["code"] == "IDEMPOTENCY_CONFLICT"

    c1 = client.post(
        f"/api/v1/simulations/{sim_id}/commands",
        json={"command": "step", "idempotency_key": "cmd-key-1"},
    )
    assert c1.status_code == 200
    count1 = c1.json()["event_count"]
    pick1 = c1.json()["state"]["current_pick"]
    c2 = client.post(
        f"/api/v1/simulations/{sim_id}/commands",
        json={"command": "step", "idempotency_key": "cmd-key-1"},
    )
    assert c2.status_code == 200
    assert c2.json() == c1.json()
    state = client.get(f"/api/v1/simulations/{sim_id}/state").json()
    assert state["event_count"] == count1
    assert state["state"]["current_pick"] == pick1
    c3 = client.post(
        f"/api/v1/simulations/{sim_id}/commands",
        json={"command": "run", "idempotency_key": "cmd-key-1"},
    )
    assert c3.status_code == 409
    assert c3.json()["error"]["code"] == "IDEMPOTENCY_CONFLICT"


def test_websocket_replay_subscribe_and_duplicate_suppression(client: TestClient) -> None:
    draft = create_manual_draft(client)
    sim_id = create_simulation(client, draft)["simulation_id"]
    client.post(f"/api/v1/simulations/{sim_id}/commands", json={"command": "run"})
    events = client.get(f"/api/v1/simulations/{sim_id}/events").json()["events"]
    assert len(events) >= 2
    sequences = [e["sequence_number"] for e in events]

    # Query after_sequence=0 replays snapshot + all ordered events.
    with client.websocket_connect(
        f"/api/v1/simulations/{sim_id}/events?after_sequence=0"
    ) as ws:
        snapshot = ws.receive_json()
        assert snapshot["type"] == "snapshot"
        assert snapshot["simulation_id"] == sim_id
        assert snapshot["sequence_number"] == 0
        assert "state" in snapshot
        received: list[int] = []
        for _ in events:
            message = ws.receive_json()
            assert message["type"] == "event"
            received.append(message["sequence_number"])
            assert "event_type" in message and "payload" in message
        assert received == sequences

    # Subscribe message with after_sequence replays only events after it.
    midpoint = sequences[len(sequences) // 2]
    with client.websocket_connect(
        f"/api/v1/simulations/{sim_id}/events"
    ) as ws:
        ws.send_json({"type": "subscribe", "after_sequence": midpoint})
        snapshot = ws.receive_json()
        assert snapshot["type"] == "snapshot"
        expected = [s for s in sequences if s > midpoint]
        received = []
        for _ in expected:
            message = ws.receive_json()
            assert message["type"] == "event"
            received.append(message["sequence_number"])
        assert received == expected

        # Re-subscribing with an older sequence must not duplicate events.
        ws.send_json({"type": "subscribe", "after_sequence": 0})
        snapshot2 = ws.receive_json()
        assert snapshot2["type"] == "snapshot"
        ws.send_json({"type": "ping"})
        pong = ws.receive_json()
        assert pong["type"] == "pong"
        assert pong["sequence_number"] == sequences[-1]


def test_websocket_live_events_and_errors(client: TestClient) -> None:
    draft = create_manual_draft(client)
    sim_id = create_simulation(client, draft)["simulation_id"]

    with client.websocket_connect(
        f"/api/v1/simulations/{sim_id}/events?after_sequence=0"
    ) as ws:
        snapshot = ws.receive_json()
        assert snapshot["type"] == "snapshot"
        assert snapshot["sequence_number"] == 0
        # Trigger a command from another thread (the WS loop polls persisted events).
        manager = client.app.state.simulation_manager
        manager.command(sim_id, "step")
        message = ws.receive_json()
        assert message["type"] == "event"
        assert message["sequence_number"] >= 1
        assert message["simulation_id"] == sim_id

    # Unknown simulation closes with structured 4404.
    with pytest.raises(WebSocketDisconnect) as exc_info, client.websocket_connect(
        "/api/v1/simulations/sim_missing/events?after_sequence=0"
    ) as ws:
        ws.receive_json()
    assert exc_info.value.code == 4404

    # Malformed subscribe gets structured error and close 4400.
    with client.websocket_connect(f"/api/v1/simulations/{sim_id}/events") as ws:
        ws.send_json({"type": "subscribe", "after_sequence": -5})
        error = ws.receive_json()
        assert error["type"] == "error"
        assert error["code"] == "WEBSOCKET_MESSAGE_INVALID"
        with pytest.raises(WebSocketDisconnect) as close_exc:
            ws.receive_json()
        assert close_exc.value.code == 4400


def test_concurrent_commands_are_serialized(client: TestClient) -> None:
    _design_id, run = create_design_with_run(client, SMALL_DEMO_PROMPT)
    sim_id = create_simulation(client, run["draft"])["simulation_id"]
    manager = client.app.state.simulation_manager

    def do_step(_: int) -> str:
        response = manager.command(sim_id, "step")
        return str(response["status"])

    with ThreadPoolExecutor(max_workers=6) as pool:
        statuses = list(pool.map(do_step, range(6)))
    assert all(status in {"running", "completed"} for status in statuses)
    state = client.get(f"/api/v1/simulations/{sim_id}/state").json()
    assert state["state"]["current_pick"] == 6
    events = client.get(
        f"/api/v1/simulations/{sim_id}/events?limit=100000"
    ).json()["events"]
    sequences = [e["sequence_number"] for e in events]
    assert sequences == sorted(sequences)
    assert len(sequences) == len(set(sequences))
    assert sequences == list(range(1, len(sequences) + 1))


def test_restart_marks_interrupted_and_reloads_completed(tmp_path: Path) -> None:
    settings = make_settings(tmp_path)
    prompt = SMALL_DEMO_PROMPT

    # First process: create a completed design/draft, start a manual sim, step, pause.
    app1 = create_app(settings)
    with TestClient(app1) as client1:
        _design_id, run = create_design_with_run(client1, prompt)
        sim_id = create_simulation(client1, run["draft"])["simulation_id"]
        client1.post(f"/api/v1/simulations/{sim_id}/commands", json={"command": "step"})
        client1.post(f"/api/v1/simulations/{sim_id}/commands", json={"command": "pause"})
        before_state = client1.get(f"/api/v1/simulations/{sim_id}/state").json()
        assert before_state["status"] == "paused"
        before_events = client1.get(f"/api/v1/simulations/{sim_id}/events").json()

        # A second simulation runs to completion.
        completed_sim_id = create_simulation(client1, run["draft"])["simulation_id"]
        completed = client1.post(
            f"/api/v1/simulations/{completed_sim_id}/commands", json={"command": "run"}
        ).json()
        assert completed["status"] == "completed"
        completed_detail = client1.get(
            f"/api/v1/simulations/{completed_sim_id}"
        ).json()

    # New process/app against the same DB/store.
    app2 = create_app(settings)
    with TestClient(app2) as client2:
        state = client2.get(f"/api/v1/simulations/{sim_id}/state").json()
        assert state["status"] == "interrupted"
        assert state["state"]["current_pick"] == before_state["state"]["current_pick"]
        assert state["latest_sequence"] == before_state["latest_sequence"]
        events = client2.get(f"/api/v1/simulations/{sim_id}/events").json()
        assert events["event_count"] == before_events["event_count"]
        assert [e["sequence_number"] for e in events["events"]] == [
            e["sequence_number"] for e in before_events["events"]
        ]
        conflict = client2.post(
            f"/api/v1/simulations/{sim_id}/commands", json={"command": "step"}
        )
        assert conflict.status_code == 409
        assert conflict.json()["error"]["code"] == "STATE_CONFLICT"
        # Reset recovers an interrupted session.
        reset = client2.post(
            f"/api/v1/simulations/{sim_id}/commands", json={"command": "reset"}
        )
        assert reset.status_code == 200
        assert reset.json()["status"] == "created"
        run_again = client2.post(
            f"/api/v1/simulations/{sim_id}/commands", json={"command": "run"}
        )
        assert run_again.status_code == 200
        assert run_again.json()["status"] == "completed"

        # Completed simulation reloads/replays with identical hashes and events.
        reloaded = client2.get(f"/api/v1/simulations/{completed_sim_id}").json()
        assert reloaded["status"] == "completed"
        assert reloaded["simulation_hash"] == completed_detail["simulation_hash"]
        assert reloaded["final_matrix_hash"] == completed_detail["final_matrix_hash"]
        assert reloaded["event_count"] == completed_detail["event_count"]
        assert reloaded["events"] and len(reloaded["events"]) == reloaded["event_count"]
        # WebSocket replay after restart can replay from stored command log.
        with client2.websocket_connect(
            f"/api/v1/simulations/{completed_sim_id}/events?after_sequence=0"
        ) as ws:
            snapshot = ws.receive_json()
            assert snapshot["type"] == "snapshot"
            first_event = ws.receive_json()
            assert first_event["type"] == "event"
            assert first_event["sequence_number"] == 1


def test_pipeline_simulation_session_can_be_replayed_and_controlled(
    client: TestClient,
) -> None:
    _design_id, run = create_design_with_run(client, SMALL_DEMO_PROMPT)
    sim_id = run["simulation"]["simulation_id"]
    state = client.get(f"/api/v1/simulations/{sim_id}/state")
    assert state.status_code == 200
    body = state.json()
    assert body["status"] == "completed"
    assert body["state"]["phase"] == "completed"
    assert body["events"]
    # The persisted pipeline simulation is controllable starting from reset.
    illegal = client.post(
        f"/api/v1/simulations/{sim_id}/commands", json={"command": "step"}
    )
    assert illegal.status_code == 409
    reset = client.post(
        f"/api/v1/simulations/{sim_id}/commands", json={"command": "reset"}
    )
    assert reset.status_code == 200
    assert reset.json()["status"] == "created"
    step = client.post(
        f"/api/v1/simulations/{sim_id}/commands", json={"command": "step"}
    )
    assert step.status_code == 200
    assert step.json()["status"] == "running"
    assert step.json()["state"]["current_pick"] == 1
    events = client.get(f"/api/v1/simulations/{sim_id}/events?after=0&limit=1000").json()
    sequences = [event["sequence_number"] for event in events["events"]]
    assert sequences == list(range(1, len(sequences) + 1))
    assert events["events"][-1]["sequence_number"] == step.json()["latest_sequence"]
    assert any(event["event_type"] == "reset" for event in events["events"])


def test_simulation_tamper_detection(client: TestClient, settings: Settings) -> None:
    draft = create_manual_draft(client)
    sim_id = create_simulation(client, draft)["simulation_id"]
    client.post(f"/api/v1/simulations/{sim_id}/commands", json={"command": "run"})
    state = client.get(f"/api/v1/simulations/{sim_id}/state").json()
    snapshot_hash = state["snapshot_object_hash"]
    assert snapshot_hash
    from weave_api.artifacts import FilesystemArtifactStore

    store = FilesystemArtifactStore(settings.artifact_root)
    store._path(snapshot_hash).write_bytes(b'{"tampered": true}')
    response = client.get(f"/api/v1/simulations/{sim_id}/state")
    assert response.status_code == 500
    assert response.json()["error"]["code"] == "ARTIFACT_INTEGRITY_ERROR"
    command = client.post(
        f"/api/v1/simulations/{sim_id}/commands", json={"command": "reset"}
    )
    assert command.status_code == 500
    assert command.json()["error"]["code"] == "ARTIFACT_INTEGRITY_ERROR"
