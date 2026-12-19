"""Immutable loom state schema with derived current shed (P5 T5.1/T5.2)."""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from weave_domain.canonical import canonical_json, sha256_hex

from weave_simulator.enums import (
    SIMULATOR_VERSION,
    STATE_SCHEMA_VERSION,
    ExecutionStatus,
    LoomPhase,
    Operation,
)
from weave_simulator.errors import SimulationStateError

_STABLE_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")
_HASH_RE = re.compile(r"^[0-9a-f]{64}$")
_STATE_FIELDS = frozenset(
    {
        "schema_version",
        "simulator_version",
        "simulation_id",
        "draft_id",
        "draft_hash",
        "profile_id",
        "profile_version",
        "phase",
        "execution_status",
        "current_pick",
        "total_picks",
        "threading",
        "shaft_positions",
        "current_shed",
        "selected_lift_set",
        "next_operation",
        "weft_inserted",
        "reed_position",
        "fabric_length_picks",
        "committed_row_count",
        "fabric_matrix_hash",
        "last_sequence_number",
        "fault_reason",
    }
)


def _as_int(value: object, name: str, *, minimum: int = 0) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < minimum:
        raise SimulationStateError(f"{name} must be an integer >= {minimum}")
    return value


def _parse_enum[T](value: object, enum_type: type[T], name: str) -> T:
    if isinstance(value, enum_type):
        return value
    if isinstance(value, str):
        try:
            return enum_type(value)  # type: ignore[call-arg]
        except ValueError as error:
            raise SimulationStateError(f"unsupported {name} {value!r}") from error
    raise SimulationStateError(f"{name} must be a {enum_type.__name__} or string")


@dataclass(frozen=True, slots=True)
class LoomState:
    """Immutable LoomState; ``current_shed`` is always derived, never stored."""

    simulation_id: str
    draft_hash: str
    profile_id: str
    profile_version: str
    threading: Sequence[int]
    shaft_positions: Sequence[bool]
    total_picks: int
    draft_id: str | None = None
    phase: LoomPhase = LoomPhase.IDLE
    execution_status: ExecutionStatus = ExecutionStatus.STOPPED
    current_pick: int = 0
    selected_lift_set: Sequence[int] | None = None
    next_operation: Operation | None = None
    weft_inserted: bool = False
    reed_position: int = 0
    fabric_length_picks: int = 0
    committed_row_count: int = 0
    fabric_matrix_hash: str | None = None
    last_sequence_number: int = 0
    fault_reason: str | None = None
    schema_version: str = STATE_SCHEMA_VERSION
    simulator_version: str = SIMULATOR_VERSION

    def __post_init__(self) -> None:
        if self.schema_version != STATE_SCHEMA_VERSION:
            raise SimulationStateError(
                f"unsupported state schema version {self.schema_version!r}; "
                f"expected {STATE_SCHEMA_VERSION!r}"
            )
        if not isinstance(self.simulator_version, str) or not self.simulator_version:
            raise SimulationStateError("simulator_version must be a non-empty string")
        if not isinstance(self.simulation_id, str) or not _STABLE_ID_RE.fullmatch(
            self.simulation_id
        ):
            raise SimulationStateError("simulation_id is not a valid stable identifier")
        if self.draft_id is not None and (
            not isinstance(self.draft_id, str)
            or not _STABLE_ID_RE.fullmatch(self.draft_id)
        ):
            raise SimulationStateError("draft_id is not a valid stable identifier")
        if not isinstance(self.draft_hash, str) or not _HASH_RE.fullmatch(
            self.draft_hash
        ):
            raise SimulationStateError("draft_hash must be a lowercase SHA-256 digest")
        for name in ("profile_id", "profile_version"):
            value = getattr(self, name)
            if not isinstance(value, str) or not value:
                raise SimulationStateError(f"{name} must be a non-empty string")

        object.__setattr__(
            self, "phase", _parse_enum(self.phase, LoomPhase, "phase")
        )
        object.__setattr__(
            self,
            "execution_status",
            _parse_enum(self.execution_status, ExecutionStatus, "execution_status"),
        )
        object.__setattr__(
            self,
            "total_picks",
            _as_int(self.total_picks, "total_picks", minimum=1),
        )
        object.__setattr__(
            self,
            "current_pick",
            _as_int(self.current_pick, "current_pick", minimum=0),
        )
        if self.current_pick > self.total_picks:
            raise SimulationStateError("current_pick cannot exceed total_picks")

        if isinstance(self.threading, (str, bytes)) or not isinstance(
            self.threading, Sequence
        ):
            raise SimulationStateError("threading must be a sequence of shaft IDs")
        threading_items: list[int] = []
        for index, shaft in enumerate(self.threading):
            if isinstance(shaft, bool) or not isinstance(shaft, int) or shaft < 1:
                raise SimulationStateError(
                    f"threading[{index}] must be a positive integer shaft ID"
                )
            threading_items.append(shaft)
        if not threading_items:
            raise SimulationStateError("threading must contain at least one warp end")
        threading = tuple(threading_items)
        object.__setattr__(self, "threading", threading)

        if isinstance(self.shaft_positions, (str, bytes)) or not isinstance(
            self.shaft_positions, Sequence
        ):
            raise SimulationStateError("shaft_positions must be a sequence of booleans")
        positions: list[bool] = []
        for index, value in enumerate(self.shaft_positions):
            if not isinstance(value, bool):
                raise SimulationStateError(
                    f"shaft_positions[{index}] must be a boolean"
                )
            positions.append(value)
        if not positions:
            raise SimulationStateError("shaft_positions must contain at least one shaft")
        shaft_positions = tuple(positions)
        if max(threading) > len(shaft_positions):
            raise SimulationStateError(
                "threading references a shaft beyond shaft_positions"
            )
        object.__setattr__(self, "shaft_positions", shaft_positions)

        selected = self.selected_lift_set
        normalized_selected: tuple[int, ...] | None = None
        if selected is not None:
            if isinstance(selected, (str, bytes)) or not isinstance(selected, Sequence):
                raise SimulationStateError(
                    "selected_lift_set must be a sequence of shaft IDs or None"
                )
            selected_items: list[int] = []
            for index, shaft in enumerate(selected):
                if isinstance(shaft, bool) or not isinstance(shaft, int) or shaft < 1:
                    raise SimulationStateError(
                        f"selected_lift_set[{index}] must be a positive shaft ID"
                    )
                if shaft > len(shaft_positions):
                    raise SimulationStateError(
                        "selected_lift_set references a shaft beyond shaft_positions"
                    )
                selected_items.append(shaft)
            if len(set(selected_items)) != len(selected_items):
                raise SimulationStateError("selected_lift_set must not contain duplicates")
            if selected_items != sorted(selected_items):
                raise SimulationStateError(
                    "selected_lift_set must be in ascending canonical order"
                )
            normalized_selected = tuple(selected_items)
        object.__setattr__(self, "selected_lift_set", normalized_selected)

        if self.next_operation is not None:
            object.__setattr__(
                self,
                "next_operation",
                _parse_enum(self.next_operation, Operation, "next_operation"),
            )
        if not isinstance(self.weft_inserted, bool):
            raise SimulationStateError("weft_inserted must be a boolean")
        for name in ("reed_position", "fabric_length_picks", "committed_row_count"):
            object.__setattr__(self, name, _as_int(getattr(self, name), name, minimum=0))
        if self.fabric_length_picks > self.committed_row_count:
            raise SimulationStateError(
                "fabric_length_picks cannot exceed committed_row_count"
            )
        if self.committed_row_count > self.total_picks:
            raise SimulationStateError("committed_row_count cannot exceed total_picks")
        if self.fabric_matrix_hash is not None and (
            not isinstance(self.fabric_matrix_hash, str)
            or not _HASH_RE.fullmatch(self.fabric_matrix_hash)
        ):
            raise SimulationStateError(
                "fabric_matrix_hash must be a lowercase SHA-256 digest or None"
            )
        if self.committed_row_count == 0 and self.fabric_matrix_hash is not None:
            raise SimulationStateError(
                "fabric_matrix_hash must be None when no rows are committed"
            )
        object.__setattr__(
            self,
            "last_sequence_number",
            _as_int(self.last_sequence_number, "last_sequence_number", minimum=0),
        )
        if self.fault_reason is not None and not isinstance(self.fault_reason, str):
            raise SimulationStateError("fault_reason must be a string or None")

    @property
    def current_shed(self) -> tuple[bool, ...]:
        """Derived per-end shed state (raised iff the end's shaft is raised)."""
        threading = self.threading
        positions = self.shaft_positions
        assert isinstance(threading, tuple)
        assert isinstance(positions, tuple)
        return tuple(positions[shaft - 1] for shaft in threading)

    @property
    def columns(self) -> int:
        threading = self.threading
        assert isinstance(threading, tuple)
        return len(threading)

    @property
    def shaft_count(self) -> int:
        positions = self.shaft_positions
        assert isinstance(positions, tuple)
        return len(positions)

    def to_document(self) -> dict[str, Any]:
        selected = self.selected_lift_set
        document: dict[str, Any] = {
            "schema_version": self.schema_version,
            "simulator_version": self.simulator_version,
            "simulation_id": self.simulation_id,
            "draft_id": self.draft_id,
            "draft_hash": self.draft_hash,
            "profile_id": self.profile_id,
            "profile_version": self.profile_version,
            "phase": self.phase.value,
            "execution_status": self.execution_status.value,
            "current_pick": self.current_pick,
            "total_picks": self.total_picks,
            "threading": list(self.threading),
            "shaft_positions": list(self.shaft_positions),
            "current_shed": list(self.current_shed),
            "selected_lift_set": list(selected) if selected is not None else None,
            "next_operation": (
                self.next_operation.value if self.next_operation is not None else None
            ),
            "weft_inserted": self.weft_inserted,
            "reed_position": self.reed_position,
            "fabric_length_picks": self.fabric_length_picks,
            "committed_row_count": self.committed_row_count,
            "fabric_matrix_hash": self.fabric_matrix_hash,
            "last_sequence_number": self.last_sequence_number,
            "fault_reason": self.fault_reason,
        }
        return document

    def canonical_json(self) -> str:
        return canonical_json(self.to_document())

    def content_hash(self) -> str:
        return sha256_hex(self.to_document())

    def verify(self) -> bool:
        try:
            LoomState(
                simulation_id=self.simulation_id,
                draft_hash=self.draft_hash,
                profile_id=self.profile_id,
                profile_version=self.profile_version,
                threading=tuple(self.threading),
                shaft_positions=tuple(self.shaft_positions),
                total_picks=self.total_picks,
                draft_id=self.draft_id,
                phase=self.phase,
                execution_status=self.execution_status,
                current_pick=self.current_pick,
                selected_lift_set=self.selected_lift_set,
                next_operation=self.next_operation,
                weft_inserted=self.weft_inserted,
                reed_position=self.reed_position,
                fabric_length_picks=self.fabric_length_picks,
                committed_row_count=self.committed_row_count,
                fabric_matrix_hash=self.fabric_matrix_hash,
                last_sequence_number=self.last_sequence_number,
                fault_reason=self.fault_reason,
                schema_version=self.schema_version,
                simulator_version=self.simulator_version,
            )
        except (SimulationStateError, TypeError, ValueError):
            return False
        return True

    @classmethod
    def from_document(cls, document: Mapping[str, Any]) -> LoomState:
        if not isinstance(document, Mapping):
            raise SimulationStateError("loom state document must be an object")
        unknown = set(document) - _STATE_FIELDS
        if unknown:
            raise SimulationStateError(
                "unknown loom state field(s): "
                + ", ".join(sorted(str(key) for key in unknown))
            )
        try:
            schema_version = document.get("schema_version", STATE_SCHEMA_VERSION)
            simulator_version = document.get("simulator_version", SIMULATOR_VERSION)
            if not isinstance(schema_version, str):
                raise SimulationStateError("schema_version must be a string")
            if not isinstance(simulator_version, str):
                raise SimulationStateError("simulator_version must be a string")
            raw_threading = document["threading"]
            if not isinstance(raw_threading, list):
                raise SimulationStateError("threading must be a list")
            raw_positions = document["shaft_positions"]
            if not isinstance(raw_positions, list):
                raise SimulationStateError("shaft_positions must be a list")
            raw_selected = document.get("selected_lift_set")
            if raw_selected is not None and not isinstance(raw_selected, list):
                raise SimulationStateError("selected_lift_set must be a list or null")
            raw_next = document.get("next_operation")
            operation: Operation | None = None
            if raw_next is not None:
                if not isinstance(raw_next, str):
                    raise SimulationStateError("next_operation must be a string or null")
                operation = Operation(raw_next)
            raw_phase = document.get("phase", LoomPhase.IDLE)
            if not isinstance(raw_phase, str):
                raise SimulationStateError("phase must be a string")
            raw_status = document.get("execution_status", ExecutionStatus.STOPPED)
            if not isinstance(raw_status, str):
                raise SimulationStateError("execution_status must be a string")
            raw_draft_id = document.get("draft_id")
            if raw_draft_id is not None and not isinstance(raw_draft_id, str):
                raise SimulationStateError("draft_id must be a string or null")
            raw_fault = document.get("fault_reason")
            if raw_fault is not None and not isinstance(raw_fault, str):
                raise SimulationStateError("fault_reason must be a string or null")
            raw_hash = document.get("fabric_matrix_hash")
            if raw_hash is not None and not isinstance(raw_hash, str):
                raise SimulationStateError("fabric_matrix_hash must be a string or null")
            state = cls(
                simulation_id=document["simulation_id"],
                draft_hash=document["draft_hash"],
                profile_id=document["profile_id"],
                profile_version=document["profile_version"],
                threading=raw_threading,
                shaft_positions=raw_positions,
                total_picks=document["total_picks"],
                draft_id=raw_draft_id,
                phase=LoomPhase(raw_phase),
                execution_status=ExecutionStatus(raw_status),
                current_pick=document.get("current_pick", 0),
                selected_lift_set=raw_selected,
                next_operation=operation,
                weft_inserted=document.get("weft_inserted", False),
                reed_position=document.get("reed_position", 0),
                fabric_length_picks=document.get("fabric_length_picks", 0),
                committed_row_count=document.get("committed_row_count", 0),
                fabric_matrix_hash=raw_hash,
                last_sequence_number=document.get("last_sequence_number", 0),
                fault_reason=raw_fault,
                schema_version=schema_version,
                simulator_version=simulator_version,
            )
        except SimulationStateError:
            raise
        except (KeyError, TypeError, ValueError) as error:
            raise SimulationStateError(f"malformed loom state: {error}") from error
        if "current_shed" in document:
            recorded = document["current_shed"]
            if not isinstance(recorded, list) or any(
                not isinstance(item, bool) for item in recorded
            ):
                raise SimulationStateError("current_shed must be a list of booleans")
            if tuple(recorded) != state.current_shed:
                raise SimulationStateError(
                    "recorded current_shed contradicts derived shaft positions + threading"
                )
        return state


__all__ = ["LoomState"]
