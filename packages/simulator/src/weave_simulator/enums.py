"""Enums, versions and canonical hashing helpers for the simulator (P5)."""

from __future__ import annotations

from collections.abc import Sequence
from enum import StrEnum

from weave_domain.canonical import sha256_hex

SIMULATOR_VERSION = "0.1.0"
STATE_SCHEMA_VERSION = "1.0"
EVENT_SCHEMA_VERSION = "1.0"
SNAPSHOT_SCHEMA_VERSION = "1.0"
RESULT_SCHEMA_VERSION = "1.0"
MAX_EVENT_PAYLOAD_BYTES = 8192


class LoomPhase(StrEnum):
    """SRS §11.2 persisted loom phase enum."""

    IDLE = "idle"
    SHEDDING = "shedding"
    WEFT_INSERTION = "weft_insertion"
    BEAT_UP = "beat_up"
    TAKE_UP = "take_up"
    COMPLETED = "completed"
    FAULTED = "faulted"


class ExecutionStatus(StrEnum):
    """Execution status enum (no non-SRS FAULTED status; faults use ERROR)."""

    RUNNING = "running"
    PAUSED = "paused"
    STOPPED = "stopped"
    ERROR = "error"


class SimulationStatus(StrEnum):
    """Session/run lifecycle status."""

    CREATED = "created"
    RUNNING = "running"
    PAUSED = "paused"
    COMPLETED = "completed"
    FAILED = "failed"
    STOPPED = "stopped"


class Operation(StrEnum):
    """Six ordered logical operations per pick (D-13)."""

    SELECT_SHED = "select_shed"
    OPEN_SHED = "open_shed"
    INSERT_WEFT = "insert_weft"
    BEAT_UP = "beat_up"
    TAKE_UP = "take_up"
    ADVANCE = "advance"


OPERATION_ORDER: tuple[Operation, ...] = (
    Operation.SELECT_SHED,
    Operation.OPEN_SHED,
    Operation.INSERT_WEFT,
    Operation.BEAT_UP,
    Operation.TAKE_UP,
    Operation.ADVANCE,
)


class EventType(StrEnum):
    """Simulation event types (T5.1)."""

    START = "start"
    PHASE_TRANSITION = "phase_transition"
    PICK_COMMIT = "pick_commit"
    PAUSE = "pause"
    RESUME = "resume"
    STEP = "step"
    RESET = "reset"
    FAST_FORWARD = "fast_forward"
    STOP = "stop"
    COMPLETION = "completion"
    FAULT = "fault"
    SNAPSHOT = "snapshot"


class FaultKind(StrEnum):
    """Test-only fault injection kinds (disabled by default, T5.6)."""

    INVALID_PHASE = "invalid_phase"
    MISSING_SHAFT = "missing_shaft"
    MISSING_TREADLE = "missing_treadle"
    CORRUPT_REF = "corrupt_ref"
    ROW_MISMATCH = "row_mismatch"


def fabric_hash(rows: Sequence[str]) -> str | None:
    """Canonical hash of committed fabric rows, or ``None`` when empty."""
    if not rows:
        return None
    return sha256_hex({"rows": list(rows)})
