"""Simulation REST routes and the WebSocket event stream."""

from __future__ import annotations

import asyncio
import contextlib
import time
from typing import Annotated, Any

from fastapi import (
    APIRouter,
    Depends,
    Query,
    Request,
    WebSocket,
    WebSocketDisconnect,
)

from weave_api.context import get_correlation_id
from weave_api.errors import ApiError
from weave_api.idempotency import hash_request, validate_idempotency_key
from weave_api.metrics import Metrics
from weave_api.routes.deps import (
    get_manager,
    get_metrics,
    get_settings,
    simulation_rate_limit,
)
from weave_api.schemas import SimulationCommandRequest, check_payload_bounds
from weave_api.util import iso_utc, utcnow

router = APIRouter(tags=["simulations"])


@router.get("/simulations/{simulation_id}")
def get_simulation(simulation_id: str, request: Request) -> dict[str, Any]:
    return get_manager(request).get_simulation(simulation_id)


@router.get("/simulations/{simulation_id}/state")
def get_simulation_state(simulation_id: str, request: Request) -> dict[str, Any]:
    return get_manager(request).get_state(simulation_id)


@router.get("/simulations/{simulation_id}/events")
def get_simulation_events(
    simulation_id: str,
    request: Request,
    after: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int | None, Query(ge=1, le=100_000)] = None,
) -> dict[str, Any]:
    return get_manager(request).get_events(simulation_id, after=after, limit=limit)


@router.post(
    "/simulations/{simulation_id}/commands",
    dependencies=[Depends(simulation_rate_limit)],
)
def post_simulation_command(
    simulation_id: str,
    body: SimulationCommandRequest,
    request: Request,
) -> dict[str, Any]:
    settings = get_settings(request)
    check_payload_bounds(body.model_dump(), settings)
    key = validate_idempotency_key(body.idempotency_key)
    command = body.resolved_command
    max_picks = body.resolved_max_picks
    request_hash = hash_request({"command": command, "max_picks": max_picks})
    response = get_manager(request).command(
        simulation_id,
        command,
        max_picks=max_picks,
        idempotency_key=key,
        request_hash=request_hash if key else None,
    )
    get_metrics(request).inc("simulation_commands")
    return response


def _parse_after_sequence(raw: Any) -> int:
    if raw is None or raw == "":
        return 0
    if isinstance(raw, bool):
        raise ValueError("after_sequence must be a non-negative integer")
    try:
        value = int(raw)
    except (TypeError, ValueError) as error:
        raise ValueError("after_sequence must be a non-negative integer") from error
    if value < 0:
        raise ValueError("after_sequence must be a non-negative integer")
    return value


def _snapshot_message(
    simulation_id: str, replay: dict[str, Any]
) -> dict[str, Any]:
    snapshot = replay["snapshot"]
    committed_rows = snapshot.get("committed_rows") or []
    final_matrix = _event_rows_to_matrix(committed_rows)
    return {
        "type": "snapshot",
        "simulation_id": simulation_id,
        "status": replay.get("status"),
        "sequence_number": snapshot.get("sequence_number"),
        "snapshot_id": snapshot.get("snapshot_id"),
        "snapshot": snapshot,
        "state": snapshot.get("state"),
        "committed_rows": committed_rows,
        "final_matrix": final_matrix if committed_rows else None,
        "fabric_matrix_hash": snapshot.get("fabric_matrix_hash"),
        "final_matrix_hash": snapshot.get("fabric_matrix_hash"),
        "latest_sequence": replay.get("latest_sequence"),
        "after_sequence": replay.get("after_sequence"),
        "full_history": replay.get("full_history", True),
        "snapshot_fallback": not replay.get("full_history", True),
        "correlation_id": get_correlation_id(),
    }


def _event_rows_to_matrix(rows: Any) -> list[list[int]]:
    if not isinstance(rows, list):
        return []
    return [[1 if ch == "1" else 0 for ch in str(row)] for row in rows]


@router.websocket("/simulations/{simulation_id}/events")
async def simulation_events_ws(websocket: WebSocket, simulation_id: str) -> None:
    settings = websocket.app.state.settings
    manager = websocket.app.state.simulation_manager
    metrics: Metrics = websocket.app.state.metrics
    query_params = websocket.query_params
    raw_after = query_params.get("after_sequence", query_params.get("after"))
    initial_after: int | None
    try:
        initial_after = _parse_after_sequence(raw_after) if raw_after is not None else None
    except ValueError:
        initial_after = -1

    await websocket.accept()
    if initial_after == -1:
        await websocket.close(code=4400, reason="invalid_after_sequence")
        return

    metrics.inc("ws_connections")
    last_sent = 0
    initialized = False
    last_client_activity = time.monotonic()
    last_heartbeat = time.monotonic()
    poll_interval = max(0.02, min(settings.ws_poll_seconds, 0.25))
    initial_wait = max(0.1, min(0.5, settings.ws_poll_seconds * 4))

    async def send_replay(after_sequence: int) -> bool:
        nonlocal last_sent
        try:
            replay = manager.get_reconnect(simulation_id, after_sequence)
        except ApiError as error:
            if error.status_code == 404:
                await websocket.close(code=4404, reason="simulation_not_found")
            else:
                await websocket.close(code=4400, reason="invalid_subscribe")
            return False
        snapshot_message = _snapshot_message(simulation_id, replay)
        await websocket.send_json(snapshot_message)
        metrics.inc("ws_snapshots_sent")
        for event in replay.get("events", []):
            sequence = event.get("sequence_number")
            if not isinstance(sequence, int) or sequence <= last_sent:
                continue  # duplicate suppression / out-of-order safety
            message = {"type": "event", **event}
            await websocket.send_json(message)
            last_sent = sequence
            metrics.inc("ws_events_sent")
        return True

    try:
        if initial_after is not None:
            if not await send_replay(initial_after):
                return
            last_sent = max(last_sent, initial_after)
            initialized = True
        while True:
            if not initialized:
                try:
                    message = await asyncio.wait_for(
                        websocket.receive_json(), timeout=initial_wait
                    )
                except TimeoutError:
                    if not await send_replay(0):
                        return
                    initialized = True
                    continue
                except WebSocketDisconnect:
                    return
                except Exception:
                    await websocket.close(code=4400, reason="invalid_message")
                    return
                last_client_activity = time.monotonic()
                if isinstance(message, dict):
                    msg_type = str(message.get("type", "")).lower()
                    if msg_type == "subscribe":
                        try:
                            after = _parse_after_sequence(message.get("after_sequence", 0))
                        except ValueError:
                            await websocket.send_json(
                                {
                                    "type": "error",
                                    "code": "WEBSOCKET_MESSAGE_INVALID",
                                    "message": "after_sequence must be a non-negative integer.",
                                    "correlation_id": get_correlation_id(),
                                }
                            )
                            await websocket.close(code=4400, reason="invalid_subscribe")
                            return
                        last_sent = 0
                        if not await send_replay(after):
                            return
                        last_sent = max(last_sent, after)
                        initialized = True
                        continue
                    if msg_type == "ping":
                        await websocket.send_json(
                            {
                                "type": "pong",
                                "simulation_id": simulation_id,
                                "sequence_number": last_sent,
                                "correlation_id": get_correlation_id(),
                            }
                        )
                        continue
                await websocket.send_json(
                    {
                        "type": "error",
                        "code": "WEBSOCKET_MESSAGE_INVALID",
                        "message": "Expected subscribe message with after_sequence.",
                        "correlation_id": get_correlation_id(),
                    }
                )
                await websocket.close(code=4400, reason="invalid_message")
                return

            # Initialized loop: poll new events, handle client messages, heartbeat.
            try:
                message = await asyncio.wait_for(
                    websocket.receive_json(), timeout=poll_interval
                )
            except TimeoutError:
                message = None
            except WebSocketDisconnect:
                return
            except Exception:
                await websocket.close(code=4400, reason="invalid_message")
                return

            if message is not None:
                last_client_activity = time.monotonic()
                if not isinstance(message, dict):
                    await websocket.send_json(
                        {
                            "type": "error",
                            "code": "WEBSOCKET_MESSAGE_INVALID",
                            "message": "Messages must be JSON objects.",
                            "correlation_id": get_correlation_id(),
                        }
                    )
                    await websocket.close(code=4400, reason="invalid_message")
                    return
                msg_type = str(message.get("type", "")).lower()
                if msg_type == "subscribe":
                    try:
                        after = _parse_after_sequence(message.get("after_sequence", last_sent))
                    except ValueError:
                        await websocket.send_json(
                            {
                                "type": "error",
                                "code": "WEBSOCKET_MESSAGE_INVALID",
                                "message": "after_sequence must be a non-negative integer.",
                                "correlation_id": get_correlation_id(),
                            }
                        )
                        await websocket.close(code=4400, reason="invalid_subscribe")
                        return
                    if after > last_sent:
                        # Client claims a sequence we have not sent; send fresh
                        # snapshot at/before after then continue from after.
                        last_sent = after
                    if not await send_replay(after):
                        return
                elif msg_type == "ping":
                    await websocket.send_json(
                        {
                            "type": "pong",
                            "simulation_id": simulation_id,
                            "sequence_number": last_sent,
                            "correlation_id": get_correlation_id(),
                        }
                    )
                elif msg_type in {"unsubscribe", "close"}:
                    await websocket.close(code=1000, reason="client_closed")
                    return
                else:
                    await websocket.send_json(
                        {
                            "type": "error",
                            "code": "WEBSOCKET_MESSAGE_INVALID",
                            "message": "Unknown WebSocket message type.",
                            "correlation_id": get_correlation_id(),
                        }
                    )

            # Poll persisted events after last sent sequence (ordered, deduped).
            try:
                batch = manager.get_events(simulation_id, after=last_sent, limit=500)
            except ApiError as error:
                if error.status_code == 404:
                    await websocket.close(code=4404, reason="simulation_not_found")
                    return
                raise
            for event in batch.get("events", []):
                sequence = event.get("sequence_number")
                if not isinstance(sequence, int) or sequence <= last_sent:
                    continue
                await websocket.send_json({"type": "event", **event})
                last_sent = sequence
                metrics.inc("ws_events_sent")

            now = time.monotonic()
            if settings.ws_heartbeat_seconds > 0 and (
                now - last_heartbeat >= settings.ws_heartbeat_seconds
            ):
                await websocket.send_json(
                    {
                        "type": "heartbeat",
                        "simulation_id": simulation_id,
                        "sequence_number": last_sent,
                        "status": batch.get("status") if "batch" in locals() else None,
                        "timestamp": iso_utc(utcnow()),
                        "correlation_id": get_correlation_id(),
                    }
                )
                last_heartbeat = now
            if (
                settings.ws_idle_timeout_seconds is not None
                and now - last_client_activity >= settings.ws_idle_timeout_seconds
            ):
                await websocket.close(code=4408, reason="idle_timeout")
                return
    except WebSocketDisconnect:
        return
    except Exception:
        with contextlib.suppress(Exception):
            await websocket.close(code=1011, reason="internal_error")
        return


__all__ = ["router"]
