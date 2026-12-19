"""Immutable, hash-identified simulation events (P5 T5.1/T5.5)."""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from types import MappingProxyType
from typing import Any, cast

from weave_domain.canonical import canonical_json, sha256_hex
from weave_patterns.artifact import Frozen, freeze_data, thaw_data

from weave_simulator.enums import (
    EVENT_SCHEMA_VERSION,
    MAX_EVENT_PAYLOAD_BYTES,
    SIMULATOR_VERSION,
    EventType,
    Operation,
)
from weave_simulator.errors import SimulationEventError

_STABLE_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")
_EVENT_ID_RE = re.compile(r"^evt_[0-9a-f]{24}$")
_EVENT_FIELDS = frozenset(
    {
        "schema_version",
        "simulator_version",
        "event_id",
        "simulation_id",
        "sequence_number",
        "timestamp",
        "event_type",
        "pick_index",
        "operation",
        "payload",
        "snapshot_ref",
    }
)
_OPERATION_EVENT_TYPES = frozenset(
    {
        EventType.PHASE_TRANSITION,
        EventType.PICK_COMMIT,
        EventType.COMPLETION,
    }
)


def _require_int(value: object, name: str, *, minimum: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < minimum:
        raise SimulationEventError(f"{name} must be an integer >= {minimum}")
    return value


@dataclass(frozen=True, slots=True)
class SimulationEvent:
    """Append-only logical event with bounded JSON payload and canonical ID."""

    simulation_id: str
    sequence_number: int
    event_type: EventType
    pick_index: int
    operation: Operation | None = None
    payload: Mapping[str, Frozen] | Mapping[str, object] = field(
        default_factory=lambda: MappingProxyType({})
    )
    snapshot_ref: str | None = None
    timestamp: str | None = field(default=None, compare=False)
    schema_version: str = EVENT_SCHEMA_VERSION
    simulator_version: str = SIMULATOR_VERSION
    event_id: str = ""

    def __post_init__(self) -> None:
        if self.schema_version != EVENT_SCHEMA_VERSION:
            raise SimulationEventError(
                f"unsupported event schema version {self.schema_version!r}; "
                f"expected {EVENT_SCHEMA_VERSION!r}"
            )
        if not isinstance(self.simulator_version, str) or not self.simulator_version:
            raise SimulationEventError("simulator_version must be a non-empty string")
        if not isinstance(self.simulation_id, str) or not _STABLE_ID_RE.fullmatch(
            self.simulation_id
        ):
            raise SimulationEventError("simulation_id is not a valid stable identifier")
        object.__setattr__(
            self,
            "sequence_number",
            _require_int(self.sequence_number, "sequence_number", minimum=1),
        )

        if isinstance(self.event_type, str) and not isinstance(
            self.event_type, EventType
        ):
            try:
                object.__setattr__(self, "event_type", EventType(self.event_type))
            except ValueError as error:
                raise SimulationEventError(
                    f"unsupported event_type {self.event_type!r}"
                ) from error
        if not isinstance(self.event_type, EventType):
            raise SimulationEventError("event_type must be an EventType")
        object.__setattr__(
            self,
            "pick_index",
            _require_int(self.pick_index, "pick_index", minimum=0),
        )

        if isinstance(self.operation, str) and not isinstance(
            self.operation, Operation
        ):
            try:
                object.__setattr__(self, "operation", Operation(self.operation))
            except ValueError as error:
                raise SimulationEventError(
                    f"unsupported operation {self.operation!r}"
                ) from error
        if self.operation is not None and not isinstance(self.operation, Operation):
            raise SimulationEventError("operation must be an Operation or None")
        if (
            self.event_type in _OPERATION_EVENT_TYPES
            and self.operation is None
        ):
            raise SimulationEventError(
                f"event_type {self.event_type.value!r} requires an operation label"
            )

        raw_payload = self.payload
        if raw_payload is None:
            raw_payload = {}
        if not isinstance(raw_payload, Mapping):
            raise SimulationEventError("event payload must be a mapping")
        try:
            frozen = freeze_data(dict(raw_payload))
        except (TypeError, ValueError) as error:
            raise SimulationEventError(f"event payload is not canonical: {error}") from error
        if not isinstance(frozen, Mapping):
            raise SimulationEventError("event payload must be a mapping")
        payload_mapping = frozen
        try:
            encoded_size = len(
                canonical_json(thaw_data(payload_mapping)).encode("utf-8")
            )
        except (TypeError, ValueError) as error:
            raise SimulationEventError(f"event payload is not serializable: {error}") from error
        if encoded_size > MAX_EVENT_PAYLOAD_BYTES:
            raise SimulationEventError(
                f"event payload is {encoded_size} bytes; bound is "
                f"{MAX_EVENT_PAYLOAD_BYTES} bytes"
            )
        object.__setattr__(self, "payload", payload_mapping)

        if self.snapshot_ref is not None and (
            not isinstance(self.snapshot_ref, str)
            or not _STABLE_ID_RE.fullmatch(self.snapshot_ref)
        ):
            raise SimulationEventError(
                "snapshot_ref must be a stable snapshot identifier or None"
            )
        if self.timestamp is not None and not isinstance(self.timestamp, str):
            raise SimulationEventError("timestamp must be a string or None")

        identity = self.identity_document()
        expected_id = "evt_" + sha256_hex(identity)[:24]
        if not self.event_id:
            object.__setattr__(self, "event_id", expected_id)
        elif not isinstance(self.event_id, str) or not _EVENT_ID_RE.fullmatch(
            self.event_id
        ):
            raise SimulationEventError("event_id is not a valid stable identifier")
        elif self.event_id != expected_id:
            raise SimulationEventError(
                f"event_id {self.event_id!r} does not match event identity "
                f"({expected_id!r})"
            )

    def identity_document(self) -> dict[str, Any]:
        """Hashed logical identity; excludes event_id and volatile timestamp."""
        return {
            "schema_version": self.schema_version,
            "simulator_version": self.simulator_version,
            "simulation_id": self.simulation_id,
            "sequence_number": self.sequence_number,
            "event_type": self.event_type.value,
            "pick_index": self.pick_index,
            "operation": self.operation.value if self.operation is not None else None,
            "payload": thaw_data(cast("Mapping[str, Frozen]", self.payload)),
            "snapshot_ref": self.snapshot_ref,
        }

    def logical_document(self) -> dict[str, Any]:
        """Deterministic logical document excluding volatile timestamps."""
        document = self.identity_document()
        document["event_id"] = self.event_id
        return document

    def to_document(self) -> dict[str, Any]:
        document = self.logical_document()
        document["timestamp"] = self.timestamp
        return document

    def content_hash(self) -> str:
        return sha256_hex(self.identity_document())

    def canonical_json(self) -> str:
        return canonical_json(self.to_document())

    def verify(self) -> bool:
        try:
            SimulationEvent(
                simulation_id=self.simulation_id,
                sequence_number=self.sequence_number,
                event_type=self.event_type,
                pick_index=self.pick_index,
                operation=self.operation,
                payload=self.payload,
                snapshot_ref=self.snapshot_ref,
                timestamp=self.timestamp,
                schema_version=self.schema_version,
                simulator_version=self.simulator_version,
                event_id=self.event_id,
            )
        except (SimulationEventError, TypeError, ValueError):
            return False
        return True

    @classmethod
    def from_document(cls, document: Mapping[str, Any]) -> SimulationEvent:
        if not isinstance(document, Mapping):
            raise SimulationEventError("simulation event document must be an object")
        unknown = set(document) - _EVENT_FIELDS
        if unknown:
            raise SimulationEventError(
                "unknown simulation event field(s): "
                + ", ".join(sorted(str(key) for key in unknown))
            )
        try:
            schema_version = document.get("schema_version", EVENT_SCHEMA_VERSION)
            simulator_version = document.get("simulator_version", SIMULATOR_VERSION)
            if not isinstance(schema_version, str):
                raise SimulationEventError("schema_version must be a string")
            if not isinstance(simulator_version, str):
                raise SimulationEventError("simulator_version must be a string")
            raw_payload = document.get("payload", {})
            if not isinstance(raw_payload, Mapping):
                raise SimulationEventError("payload must be an object")
            raw_operation = document.get("operation")
            operation: Operation | None = None
            if raw_operation is not None:
                if not isinstance(raw_operation, str):
                    raise SimulationEventError("operation must be a string or null")
                operation = Operation(raw_operation)
            raw_event_type = document["event_type"]
            if not isinstance(raw_event_type, str):
                raise SimulationEventError("event_type must be a string")
            raw_snapshot_ref = document.get("snapshot_ref")
            if raw_snapshot_ref is not None and not isinstance(raw_snapshot_ref, str):
                raise SimulationEventError("snapshot_ref must be a string or null")
            raw_timestamp = document.get("timestamp")
            if raw_timestamp is not None and not isinstance(raw_timestamp, str):
                raise SimulationEventError("timestamp must be a string or null")
            recorded_id = document["event_id"]
            if not isinstance(recorded_id, str):
                raise SimulationEventError("event_id must be a string")
            simulation_id = document["simulation_id"]
            if not isinstance(simulation_id, str):
                raise SimulationEventError("simulation_id must be a string")
            sequence_number = document["sequence_number"]
            if isinstance(sequence_number, bool) or not isinstance(
                sequence_number, int
            ):
                raise SimulationEventError("sequence_number must be an integer")
            pick_index = document["pick_index"]
            if isinstance(pick_index, bool) or not isinstance(pick_index, int):
                raise SimulationEventError("pick_index must be an integer")
            return cls(
                simulation_id=simulation_id,
                sequence_number=sequence_number,
                event_type=EventType(raw_event_type),
                pick_index=pick_index,
                operation=operation,
                payload=cast("Mapping[str, object]", raw_payload),
                snapshot_ref=raw_snapshot_ref,
                timestamp=raw_timestamp,
                schema_version=schema_version,
                simulator_version=simulator_version,
                event_id=recorded_id,
            )
        except SimulationEventError:
            raise
        except (KeyError, TypeError, ValueError) as error:
            raise SimulationEventError(f"malformed simulation event: {error}") from error


__all__ = ["MAX_EVENT_PAYLOAD_BYTES", "SimulationEvent"]
