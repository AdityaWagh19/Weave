"""Immutable snapshot references for replay and reconnect (P5 T5.5)."""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any, cast

from weave_domain.canonical import canonical_json, sha256_hex

from weave_simulator.enums import (
    SIMULATOR_VERSION,
    SNAPSHOT_SCHEMA_VERSION,
    fabric_hash,
)
from weave_simulator.errors import SimulationStateError
from weave_simulator.state import LoomState

_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")
_SNAPSHOT_ID_RE = re.compile(r"^snp_[0-9a-f]{24}$")
_SNAPSHOT_FIELDS = frozenset(
    {
        "schema_version",
        "simulator_version",
        "snapshot_id",
        "simulation_id",
        "sequence_number",
        "pick_index",
        "command_index",
        "state",
        "committed_rows",
        "fabric_matrix_hash",
        "created_at",
    }
)


def _require_int(value: object, name: str, *, minimum: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < minimum:
        raise SimulationStateError(f"{name} must be an integer >= {minimum}")
    return value


@dataclass(frozen=True, slots=True)
class LoomSnapshot:
    """Immutable snapshot of logical state plus committed fabric rows."""

    simulation_id: str
    sequence_number: int
    pick_index: int
    command_index: int
    state: LoomState
    committed_rows: Sequence[str]
    fabric_matrix_hash: str | None
    schema_version: str = SNAPSHOT_SCHEMA_VERSION
    simulator_version: str = SIMULATOR_VERSION
    created_at: str | None = field(default=None, compare=False)
    snapshot_id: str = ""

    def __post_init__(self) -> None:
        if self.schema_version != SNAPSHOT_SCHEMA_VERSION:
            raise SimulationStateError(
                f"unsupported snapshot schema version {self.schema_version!r}; "
                f"expected {SNAPSHOT_SCHEMA_VERSION!r}"
            )
        if not isinstance(self.simulator_version, str) or not self.simulator_version:
            raise SimulationStateError("simulator_version must be a non-empty string")
        if not isinstance(self.simulation_id, str) or not _ID_RE.fullmatch(
            self.simulation_id
        ):
            raise SimulationStateError("simulation_id is not a valid stable identifier")
        object.__setattr__(
            self,
            "sequence_number",
            _require_int(self.sequence_number, "sequence_number", minimum=0),
        )
        object.__setattr__(
            self, "pick_index", _require_int(self.pick_index, "pick_index", minimum=0)
        )
        object.__setattr__(
            self,
            "command_index",
            _require_int(self.command_index, "command_index", minimum=0),
        )
        if not isinstance(self.state, LoomState):
            raise SimulationStateError("snapshot state must be a LoomState")
        if self.state.simulation_id != self.simulation_id:
            raise SimulationStateError("snapshot simulation_id does not match state")
        if self.state.current_pick != self.pick_index:
            raise SimulationStateError("snapshot pick_index does not match state.current_pick")
        if self.state.last_sequence_number != self.sequence_number:
            raise SimulationStateError(
                "snapshot sequence_number does not match state.last_sequence_number"
            )

        if isinstance(self.committed_rows, (str, bytes)) or not isinstance(
            self.committed_rows, Sequence
        ):
            raise SimulationStateError("committed_rows must be a sequence of row strings")
        rows: list[str] = []
        width = self.state.columns
        for index, row in enumerate(self.committed_rows):
            if not isinstance(row, str) or len(row) != width:
                raise SimulationStateError(
                    f"committed_rows[{index}] must be a {width}-cell row string"
                )
            if any(char not in "01" for char in row):
                raise SimulationStateError(
                    f"committed_rows[{index}] must contain only '0'/'1'"
                )
            rows.append(row)
        row_tuple = tuple(rows)
        if len(row_tuple) != self.state.committed_row_count:
            raise SimulationStateError(
                "committed_rows length does not match state.committed_row_count"
            )
        object.__setattr__(self, "committed_rows", row_tuple)
        expected_hash = fabric_hash(row_tuple)
        if self.fabric_matrix_hash != expected_hash:
            raise SimulationStateError(
                "fabric_matrix_hash does not match committed_rows"
            )
        if self.state.fabric_matrix_hash != expected_hash:
            raise SimulationStateError(
                "state.fabric_matrix_hash does not match committed_rows"
            )
        if self.created_at is not None and not isinstance(self.created_at, str):
            raise SimulationStateError("created_at must be a string or None")

        identity = self.identity_document()
        expected_id = "snp_" + sha256_hex(identity)[:24]
        if not self.snapshot_id:
            object.__setattr__(self, "snapshot_id", expected_id)
        elif not isinstance(self.snapshot_id, str) or not _SNAPSHOT_ID_RE.fullmatch(
            self.snapshot_id
        ):
            raise SimulationStateError("snapshot_id is not a valid stable identifier")
        elif self.snapshot_id != expected_id:
            raise SimulationStateError(
                f"snapshot_id {self.snapshot_id!r} does not match snapshot identity "
                f"({expected_id!r})"
            )

    def identity_document(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "simulator_version": self.simulator_version,
            "simulation_id": self.simulation_id,
            "sequence_number": self.sequence_number,
            "pick_index": self.pick_index,
            "command_index": self.command_index,
            "state": self.state.to_document(),
            "committed_rows": list(self.committed_rows),
            "fabric_matrix_hash": self.fabric_matrix_hash,
        }

    def to_document(self) -> dict[str, Any]:
        document = self.identity_document()
        document["snapshot_id"] = self.snapshot_id
        document["created_at"] = self.created_at
        return document

    def content_hash(self) -> str:
        return sha256_hex(self.identity_document())

    def canonical_json(self) -> str:
        return canonical_json(self.to_document())

    def verify(self) -> bool:
        try:
            LoomSnapshot(
                simulation_id=self.simulation_id,
                sequence_number=self.sequence_number,
                pick_index=self.pick_index,
                command_index=self.command_index,
                state=self.state,
                committed_rows=self.committed_rows,
                fabric_matrix_hash=self.fabric_matrix_hash,
                schema_version=self.schema_version,
                simulator_version=self.simulator_version,
                created_at=self.created_at,
                snapshot_id=self.snapshot_id,
            )
        except (SimulationStateError, TypeError, ValueError):
            return False
        return True

    @classmethod
    def from_document(cls, document: Mapping[str, Any]) -> LoomSnapshot:
        if not isinstance(document, Mapping):
            raise SimulationStateError("snapshot document must be an object")
        unknown = set(document) - _SNAPSHOT_FIELDS
        if unknown:
            raise SimulationStateError(
                "unknown snapshot field(s): "
                + ", ".join(sorted(str(key) for key in unknown))
            )
        try:
            schema_version = document.get("schema_version", SNAPSHOT_SCHEMA_VERSION)
            simulator_version = document.get("simulator_version", SIMULATOR_VERSION)
            if not isinstance(schema_version, str) or not isinstance(
                simulator_version, str
            ):
                raise SimulationStateError("schema/version fields must be strings")
            raw_state = document["state"]
            if not isinstance(raw_state, Mapping):
                raise SimulationStateError("snapshot state must be an object")
            state = LoomState.from_document(cast("Mapping[str, Any]", raw_state))
            raw_rows = document["committed_rows"]
            if not isinstance(raw_rows, list) or any(
                not isinstance(item, str) for item in raw_rows
            ):
                raise SimulationStateError("committed_rows must be a list of strings")
            raw_hash = document.get("fabric_matrix_hash")
            if raw_hash is not None and not isinstance(raw_hash, str):
                raise SimulationStateError("fabric_matrix_hash must be a string or null")
            raw_created = document.get("created_at")
            if raw_created is not None and not isinstance(raw_created, str):
                raise SimulationStateError("created_at must be a string or null")
            return cls(
                simulation_id=document["simulation_id"],
                sequence_number=document["sequence_number"],
                pick_index=document["pick_index"],
                command_index=document["command_index"],
                state=state,
                committed_rows=raw_rows,
                fabric_matrix_hash=raw_hash,
                schema_version=schema_version,
                simulator_version=simulator_version,
                created_at=raw_created,
                snapshot_id=document["snapshot_id"],
            )
        except SimulationStateError:
            raise
        except (KeyError, TypeError, ValueError) as error:
            raise SimulationStateError(f"malformed snapshot: {error}") from error


__all__ = ["LoomSnapshot"]
