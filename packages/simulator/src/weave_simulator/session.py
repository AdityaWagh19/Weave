"""Deterministic dobby simulator session, commands, replay and results (P5)."""

from __future__ import annotations

import re
import threading
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field, replace
from types import MappingProxyType
from typing import Any, cast

from weave_domain.canonical import canonical_json, sha256_hex
from weave_domain.diagnostics import ValidationStatus
from weave_domain.matrix import Matrix
from weave_domain.repeat import Repeat
from weave_drafts.artifact import DraftArtifact
from weave_drafts.options import ReedMetadata
from weave_patterns.artifact import Frozen, freeze_data, thaw_data
from weave_validation import (
    DEFAULT_SIMULATION_REGISTRY,
    RuleScope,
    ValidationContext,
    ValidationOptions,
    ValidationReport,
    validate_context,
)

from weave_simulator.enums import (
    RESULT_SCHEMA_VERSION,
    SIMULATOR_VERSION,
    STATE_SCHEMA_VERSION,
    EventType,
    ExecutionStatus,
    FaultKind,
    LoomPhase,
    Operation,
    SimulationStatus,
    fabric_hash,
)
from weave_simulator.errors import (
    SimulationArtifactError,
    SimulationCommandError,
    SimulationConfigError,
    SimulationError,
)
from weave_simulator.events import SimulationEvent
from weave_simulator.options import FaultInjection, SimulatorOptions
from weave_simulator.snapshot import LoomSnapshot
from weave_simulator.state import LoomState

_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")
_HASH_RE = re.compile(r"^[0-9a-f]{64}$")
_VALID = ValidationStatus.VALID


def _stable_id(value: object, name: str) -> str:
    if not isinstance(value, str) or not _ID_RE.fullmatch(value):
        raise SimulationArtifactError(f"{name} is not a valid stable identifier")
    return value


def _parse_row_strings(value: object, *, name: str) -> tuple[str, ...]:
    if isinstance(value, (str, bytes)) or not isinstance(value, Sequence):
        raise SimulationArtifactError(f"{name} must be a sequence of row strings")
    rows: list[str] = []
    width: int | None = None
    for index, item in enumerate(value):
        if not isinstance(item, str) or not item or any(char not in "01" for char in item):
            raise SimulationArtifactError(
                f"{name}[{index}] must be a non-empty binary row string"
            )
        if width is None:
            width = len(item)
        elif len(item) != width:
            raise SimulationArtifactError(f"{name} rows must have equal width")
        rows.append(item)
    return tuple(rows)


@dataclass(frozen=True, slots=True)
class CommandRecord:
    """Deterministic logical command log entry used for replay."""

    name: str
    arguments: Mapping[str, Frozen] = field(
        default_factory=lambda: MappingProxyType({})
    )

    def __post_init__(self) -> None:
        if not isinstance(self.name, str) or not self.name:
            raise SimulationConfigError("command name must be a non-empty string")
        raw = self.arguments
        if not isinstance(raw, Mapping):
            raise SimulationConfigError("command arguments must be a mapping")
        try:
            frozen = freeze_data(dict(raw))
        except (TypeError, ValueError) as error:
            raise SimulationConfigError(
                f"command arguments are not canonical: {error}"
            ) from error
        if not isinstance(frozen, Mapping):
            raise SimulationConfigError("command arguments must be a mapping")
        object.__setattr__(self, "arguments", frozen)

    def to_document(self) -> dict[str, object]:
        return {"name": self.name, "arguments": thaw_data(self.arguments)}


@dataclass(frozen=True, slots=True)
class ReconnectBundle:
    """Snapshot plus retained ordered events for reconnect after a sequence."""

    snapshot: LoomSnapshot
    events: tuple[SimulationEvent, ...]
    after_sequence: int

    @property
    def new_events(self) -> tuple[SimulationEvent, ...]:
        """Events after both the snapshot and the client's last sequence."""
        seen: set[int] = set()
        result: list[SimulationEvent] = []
        for event in sorted(self.events, key=lambda item: item.sequence_number):
            if event.sequence_number <= self.after_sequence:
                continue
            if event.sequence_number in seen:
                continue
            seen.add(event.sequence_number)
            result.append(event)
        return tuple(result)

    def to_document(self) -> dict[str, object]:
        return {
            "after_sequence": self.after_sequence,
            "snapshot": self.snapshot.to_document(),
            "events": [event.to_document() for event in self.events],
            "new_events": [event.to_document() for event in self.new_events],
        }


@dataclass(frozen=True, slots=True)
class SimulationResult:
    """Immutable final/current simulation result + simulation-scope report."""

    simulation_id: str
    draft_id: str | None
    draft_hash: str
    profile_id: str
    profile_version: str
    status: SimulationStatus
    state: LoomState
    events: Sequence[SimulationEvent]
    options: SimulatorOptions
    final_matrix: Sequence[str]
    expected_matrix: Sequence[str]
    final_matrix_hash: str | None
    expected_matrix_hash: str
    matches: bool
    verification: ValidationReport
    simulation_hash: str = ""
    schema_version: str = RESULT_SCHEMA_VERSION
    simulator_version: str = SIMULATOR_VERSION

    def __post_init__(self) -> None:
        if self.schema_version != RESULT_SCHEMA_VERSION:
            raise SimulationConfigError(
                f"unsupported simulation result schema version {self.schema_version!r}; "
                f"expected {RESULT_SCHEMA_VERSION!r}"
            )
        if not isinstance(self.simulator_version, str) or not self.simulator_version:
            raise SimulationConfigError("simulator_version must be a non-empty string")
        if not isinstance(self.simulation_id, str) or not _ID_RE.fullmatch(
            self.simulation_id
        ):
            raise SimulationConfigError("simulation_id is not a valid stable identifier")
        if not isinstance(self.draft_hash, str) or not _HASH_RE.fullmatch(
            self.draft_hash
        ):
            raise SimulationConfigError("draft_hash must be a lowercase SHA-256 digest")
        if not isinstance(self.status, SimulationStatus):
            if isinstance(self.status, str):
                try:
                    object.__setattr__(self, "status", SimulationStatus(self.status))
                except ValueError as error:
                    raise SimulationConfigError(
                        f"unsupported status {self.status!r}"
                    ) from error
            else:
                raise SimulationConfigError("status must be a SimulationStatus")
        if not isinstance(self.state, LoomState):
            raise SimulationConfigError("state must be a LoomState")
        if not isinstance(self.options, SimulatorOptions):
            raise SimulationConfigError("options must be SimulatorOptions")
        if not isinstance(self.verification, ValidationReport):
            raise SimulationConfigError("verification must be a ValidationReport")
        events = tuple(self.events)
        if any(not isinstance(event, SimulationEvent) for event in events):
            raise SimulationConfigError("events must contain SimulationEvent values")
        object.__setattr__(self, "events", events)
        final_matrix = _parse_row_strings(self.final_matrix, name="final_matrix")
        expected_matrix = _parse_row_strings(
            self.expected_matrix, name="expected_matrix"
        )
        object.__setattr__(self, "final_matrix", final_matrix)
        object.__setattr__(self, "expected_matrix", expected_matrix)
        if self.final_matrix_hash != fabric_hash(final_matrix):
            raise SimulationConfigError(
                "final_matrix_hash does not match final_matrix"
            )
        if self.expected_matrix_hash != fabric_hash(expected_matrix):
            raise SimulationConfigError(
                "expected_matrix_hash does not match expected_matrix"
            )
        if not isinstance(self.matches, bool):
            raise SimulationConfigError("matches must be a boolean")
        identity = self.identity_document()
        expected_hash = sha256_hex(identity)
        if not self.simulation_hash:
            object.__setattr__(self, "simulation_hash", expected_hash)
        elif not isinstance(self.simulation_hash, str) or not _HASH_RE.fullmatch(
            self.simulation_hash
        ):
            raise SimulationConfigError("simulation_hash is not a valid SHA-256 digest")
        elif self.simulation_hash != expected_hash:
            raise SimulationConfigError(
                "simulation_hash does not match simulation identity"
            )
        if self.verification.scope != RuleScope.SIMULATION:
            raise SimulationConfigError(
                "verification report must be in simulation scope"
            )
        if self.verification.artifact_hash != self.simulation_hash:
            raise SimulationConfigError(
                "verification report artifact_hash does not match simulation_hash"
            )

    @property
    def ok(self) -> bool:
        return (
            self.status == SimulationStatus.COMPLETED
            and self.matches
            and self.state.phase == LoomPhase.COMPLETED
            and self.verification.status == _VALID
        )

    def identity_document(self) -> dict[str, Any]:
        return {
            "artifact_type": "simulation_result",
            "schema_version": self.schema_version,
            "simulator_version": self.simulator_version,
            "simulation_id": self.simulation_id,
            "draft_id": self.draft_id,
            "draft_hash": self.draft_hash,
            "profile_id": self.profile_id,
            "profile_version": self.profile_version,
            "status": self.status.value,
            "options": self.options.to_document(),
            "state": self.state.to_document(),
            "events": [event.logical_document() for event in self.events],
            "final_matrix": list(self.final_matrix),
            "expected_matrix": list(self.expected_matrix),
            "final_matrix_hash": self.final_matrix_hash,
            "expected_matrix_hash": self.expected_matrix_hash,
            "matches": self.matches,
        }

    def to_document(self) -> dict[str, Any]:
        document = self.identity_document()
        document["simulation_hash"] = self.simulation_hash
        document["verification"] = self.verification.to_document()
        return document

    def canonical_json(self) -> str:
        return canonical_json(self.to_document())

    def content_hash(self) -> str:
        return self.simulation_hash

    def artifact_hash(self) -> str:
        return self.simulation_hash

    def verify(self) -> bool:
        try:
            SimulationResult(
                simulation_id=self.simulation_id,
                draft_id=self.draft_id,
                draft_hash=self.draft_hash,
                profile_id=self.profile_id,
                profile_version=self.profile_version,
                status=self.status,
                state=self.state,
                events=self.events,
                options=self.options,
                final_matrix=self.final_matrix,
                expected_matrix=self.expected_matrix,
                final_matrix_hash=self.final_matrix_hash,
                expected_matrix_hash=self.expected_matrix_hash,
                matches=self.matches,
                verification=self.verification,
                simulation_hash=self.simulation_hash,
                schema_version=self.schema_version,
                simulator_version=self.simulator_version,
            )
        except (SimulationError, TypeError, ValueError):
            return False
        return self.verification.verify() and self.state.verify()

    @classmethod
    def from_document(cls, document: Mapping[str, Any]) -> SimulationResult:
        if not isinstance(document, Mapping):
            raise SimulationConfigError("simulation result document must be an object")
        unknown = set(document) - _RESULT_FIELDS
        if unknown:
            raise SimulationConfigError(
                "unknown simulation result field(s): "
                + ", ".join(sorted(str(key) for key in unknown))
            )
        try:
            if document.get("artifact_type", "simulation_result") != "simulation_result":
                raise SimulationConfigError("unsupported artifact_type")
            schema_version = document.get("schema_version", RESULT_SCHEMA_VERSION)
            simulator_version = document.get(
                "simulator_version", SIMULATOR_VERSION
            )
            if not isinstance(schema_version, str) or not isinstance(
                simulator_version, str
            ):
                raise SimulationConfigError("schema/version fields must be strings")
            simulation_id = document["simulation_id"]
            if not isinstance(simulation_id, str):
                raise SimulationConfigError("simulation_id must be a string")
            draft_id = document.get("draft_id")
            if draft_id is not None and not isinstance(draft_id, str):
                raise SimulationConfigError("draft_id must be a string or null")
            draft_hash = document["draft_hash"]
            profile_id = document["profile_id"]
            profile_version = document["profile_version"]
            if not all(
                isinstance(value, str)
                for value in (draft_hash, profile_id, profile_version)
            ):
                raise SimulationConfigError("draft/profile fields must be strings")
            raw_status = document["status"]
            if not isinstance(raw_status, str):
                raise SimulationConfigError("status must be a string")
            raw_options = document["options"]
            if not isinstance(raw_options, Mapping):
                raise SimulationConfigError("options must be an object")
            options = SimulatorOptions.from_document(
                cast("Mapping[str, object]", raw_options)
            )
            raw_state = document["state"]
            if not isinstance(raw_state, Mapping):
                raise SimulationConfigError("state must be an object")
            state = LoomState.from_document(cast("Mapping[str, Any]", raw_state))
            raw_events = document["events"]
            if not isinstance(raw_events, list):
                raise SimulationConfigError("events must be a list")
            events = tuple(
                SimulationEvent.from_document(cast("Mapping[str, Any]", item))
                for item in raw_events
                if isinstance(item, Mapping)
            )
            if len(events) != len(raw_events):
                raise SimulationConfigError("events must contain only objects")
            raw_final = document["final_matrix"]
            raw_expected = document["expected_matrix"]
            if not isinstance(raw_final, list) or not isinstance(raw_expected, list):
                raise SimulationConfigError("matrices must be lists of row strings")
            final_rows = _parse_row_strings(raw_final, name="final_matrix")
            expected_rows = _parse_row_strings(raw_expected, name="expected_matrix")
            raw_report = document["verification"]
            if not isinstance(raw_report, Mapping):
                raise SimulationConfigError("verification must be an object")
            verification = ValidationReport.from_document(
                cast("Mapping[str, Any]", raw_report)
            )
            matches = document["matches"]
            if not isinstance(matches, bool):
                raise SimulationConfigError("matches must be a boolean")
            return cls(
                simulation_id=simulation_id,
                draft_id=draft_id,
                draft_hash=draft_hash,
                profile_id=profile_id,
                profile_version=profile_version,
                status=SimulationStatus(raw_status),
                state=state,
                events=events,
                options=options,
                final_matrix=final_rows,
                expected_matrix=expected_rows,
                final_matrix_hash=document.get("final_matrix_hash"),
                expected_matrix_hash=document["expected_matrix_hash"],
                matches=matches,
                verification=verification,
                simulation_hash=document["simulation_hash"],
                schema_version=schema_version,
                simulator_version=simulator_version,
            )
        except (SimulationError, KeyError, TypeError, ValueError) as error:
            if isinstance(error, SimulationError):
                raise
            raise SimulationConfigError(
                f"malformed simulation result: {error}"
            ) from error


_RESULT_FIELDS = frozenset(
    {
        "artifact_type",
        "schema_version",
        "simulator_version",
        "simulation_id",
        "draft_id",
        "draft_hash",
        "profile_id",
        "profile_version",
        "status",
        "options",
        "state",
        "events",
        "final_matrix",
        "expected_matrix",
        "final_matrix_hash",
        "expected_matrix_hash",
        "matches",
        "simulation_hash",
        "verification",
    }
)


class SimulationSession:
    """Single-writer deterministic simulation session (D-13 in-process R1)."""

    def __init__(
        self,
        draft: DraftArtifact,
        options: SimulatorOptions | None = None,
        *,
        simulation_id: str | None = None,
    ) -> None:
        if not isinstance(draft, DraftArtifact):
            raise SimulationArtifactError("draft must be a DraftArtifact")
        if not draft.verify():
            raise SimulationArtifactError("draft artifact failed its own verify()")
        if options is not None and not isinstance(options, SimulatorOptions):
            raise SimulationConfigError("options must be SimulatorOptions or None")
        self._draft = draft
        self._options = options or SimulatorOptions()
        self._lock = threading.RLock()
        self._draft_document = draft.to_document()

        threading_values = tuple(int(item) for item in draft.threading)
        lift_plan = tuple(tuple(int(shaft) for shaft in row) for row in draft.lift_plan)
        columns = len(threading_values)
        rows = len(lift_plan)
        if rows < 1 or columns < 1:
            raise SimulationArtifactError("draft must contain at least one pick and end")
        shaft_count = draft.shaft_count
        if shaft_count is None or shaft_count != max(threading_values):
            raise SimulationArtifactError("draft shaft_count is inconsistent with threading")
        for pick, lift_set in enumerate(lift_plan):
            if len(set(lift_set)) != len(lift_set) or list(lift_set) != sorted(lift_set):
                raise SimulationArtifactError(
                    f"draft lift_plan[{pick}] is not a canonical ascending shaft set"
                )
            if any(shaft < 1 or shaft > shaft_count for shaft in lift_set):
                raise SimulationArtifactError(
                    f"draft lift_plan[{pick}] references an unknown shaft"
                )

        expected_rows: list[str] = []
        for lift_set in lift_plan:
            raised = set(lift_set)
            expected_rows.append(
                "".join("1" if shaft in raised else "0" for shaft in threading_values)
            )
        self._expected_matrix: tuple[str, ...] = tuple(expected_rows)
        expected_hash = fabric_hash(self._expected_matrix)
        assert expected_hash is not None
        self._expected_matrix_hash: str = expected_hash
        self._verify_provenance_rows(expected_rows, columns)

        reed = draft.reed
        self._beat_up_enabled = (
            reed.beat_up_enabled if isinstance(reed, ReedMetadata) else True
        )
        self._threading = threading_values
        self._lift_plan = lift_plan
        self._shaft_count = shaft_count
        self._rows = rows
        self._columns = columns

        if simulation_id is None:
            identity = {
                "draft_hash": draft.artifact_hash(),
                "options": self._options.to_document(),
                "simulator_version": SIMULATOR_VERSION,
                "state_schema_version": STATE_SCHEMA_VERSION,
            }
            simulation_id = "sim_" + sha256_hex(identity)[:24]
        simulation_id = _stable_id(simulation_id, "simulation_id")
        self._simulation_id = simulation_id

        initial_state = LoomState(
            simulation_id=simulation_id,
            draft_id=draft.draft_id,
            draft_hash=draft.artifact_hash(),
            profile_id=draft.loom_profile.profile_id,
            profile_version=draft.loom_profile.profile_version,
            threading=threading_values,
            shaft_positions=tuple(False for _ in range(shaft_count)),
            total_picks=rows,
            phase=LoomPhase.IDLE,
            execution_status=ExecutionStatus.STOPPED,
            current_pick=0,
            weft_inserted=False,
            reed_position=0,
            fabric_length_picks=0,
            committed_row_count=0,
            fabric_matrix_hash=None,
            selected_lift_set=None,
            next_operation=None,
            last_sequence_number=0,
            fault_reason=None,
        )
        self._state = initial_state
        self._status = SimulationStatus.CREATED
        self._events: list[SimulationEvent] = []
        self._snapshots: list[LoomSnapshot] = []
        self._committed_rows: list[str] = []
        self._command_log: list[CommandRecord] = []
        self._command_index_offset = 0
        self._next_sequence = 1
        self._snapshots.append(self._make_snapshot(command_index=0))

    def _verify_provenance_rows(
        self, expected_rows: list[str], columns: int
    ) -> None:
        provenance = self._draft.provenance or {}
        picks = provenance.get("picks")
        if not isinstance(picks, Sequence) or isinstance(picks, (str, bytes)):
            return
        if len(picks) != len(expected_rows):
            raise SimulationArtifactError(
                "draft provenance picks length does not match lift_plan"
            )
        for index, record in enumerate(picks):
            if not isinstance(record, Mapping):
                raise SimulationArtifactError("draft provenance pick record is malformed")
            source_row = record.get("source_row")
            if source_row is None:
                continue
            if not isinstance(source_row, Sequence) or isinstance(
                source_row, (str, bytes)
            ):
                raise SimulationArtifactError(
                    "draft provenance source_row must be a sequence of 0/1 cells"
                )
            cells: list[str] = []
            for cell in source_row:
                if isinstance(cell, bool) or not isinstance(cell, int) or cell not in (0, 1):
                    raise SimulationArtifactError(
                        "draft provenance source_row must contain only 0/1"
                    )
                cells.append("1" if cell else "0")
            if len(cells) != columns or "".join(cells) != expected_rows[index]:
                raise SimulationArtifactError(
                    "draft provenance source_row does not match reconstructed "
                    f"draft row {index}"
                )

    @property
    def draft(self) -> DraftArtifact:
        return self._draft

    @property
    def options(self) -> SimulatorOptions:
        return self._options

    @property
    def simulation_id(self) -> str:
        return self._simulation_id

    @property
    def state(self) -> LoomState:
        with self._lock:
            return self._state

    @property
    def status(self) -> SimulationStatus:
        with self._lock:
            return self._status

    @property
    def events(self) -> tuple[SimulationEvent, ...]:
        with self._lock:
            return tuple(self._events)

    @property
    def snapshots(self) -> tuple[LoomSnapshot, ...]:
        with self._lock:
            return tuple(self._snapshots)

    @property
    def committed_rows(self) -> tuple[str, ...]:
        with self._lock:
            return tuple(self._committed_rows)

    @property
    def final_matrix(self) -> tuple[str, ...]:
        return self.committed_rows

    @property
    def expected_matrix(self) -> tuple[str, ...]:
        return self._expected_matrix

    @property
    def command_log(self) -> tuple[CommandRecord, ...]:
        with self._lock:
            return tuple(self._command_log)

    @property
    def fault_injection(self) -> FaultInjection | None:
        return self._options.fault_injection_config

    def _record_command(self, name: str, **arguments: object) -> None:
        frozen = freeze_data(dict(arguments))
        if not isinstance(frozen, Mapping):
            raise SimulationConfigError("command arguments must be a mapping")
        self._command_log.append(CommandRecord(name=name, arguments=frozen))

    def _make_snapshot(self, *, command_index: int) -> LoomSnapshot:
        rows = tuple(self._committed_rows)
        return LoomSnapshot(
            simulation_id=self._simulation_id,
            sequence_number=self._state.last_sequence_number,
            pick_index=self._state.current_pick,
            command_index=command_index,
            state=self._state,
            committed_rows=rows,
            fabric_matrix_hash=fabric_hash(rows),
        )

    def _store_snapshot_if_changed(self) -> LoomSnapshot:
        last = self._snapshots[-1] if self._snapshots else None
        if (
            last is not None
            and last.sequence_number == self._state.last_sequence_number
            and last.state == self._state
            and last.committed_rows == tuple(self._committed_rows)
        ):
            return last
        snapshot = self._make_snapshot(
            command_index=self._command_index_offset + len(self._command_log)
        )
        self._snapshots.append(snapshot)
        return snapshot

    def _append_event(
        self,
        *,
        event_type: EventType,
        pick_index: int,
        operation: Operation | None,
        payload: Mapping[str, object] | None,
        snapshot_ref: str | None = None,
        new_state: LoomState | None = None,
        update_state_sequence: bool = True,
    ) -> SimulationEvent:
        seq = self._next_sequence
        event = SimulationEvent(
            simulation_id=self._simulation_id,
            sequence_number=seq,
            event_type=event_type,
            pick_index=pick_index,
            operation=operation,
            payload=payload or {},
            snapshot_ref=snapshot_ref,
        )
        self._events.append(event)
        self._next_sequence = seq + 1
        if new_state is not None:
            if update_state_sequence:
                new_state = replace(new_state, last_sequence_number=seq)
            self._state = new_state
        elif update_state_sequence:
            self._state = replace(self._state, last_sequence_number=seq)
        return event

    def _fault(
        self,
        reason: str,
        *,
        pick_index: int,
        operation: Operation | None = None,
        code: str = "SIM_FAULT",
        details: Mapping[str, object] | None = None,
    ) -> SimulationEvent:
        state = self._state
        payload: dict[str, object] = {
            "reason": reason,
            "code": code,
            "phase_before": state.phase.value,
            "current_pick": state.current_pick,
            "committed_row_count": state.committed_row_count,
            "fabric_length_picks": state.fabric_length_picks,
        }
        if details:
            payload.update(details)
        new_state = replace(
            state,
            phase=LoomPhase.FAULTED,
            execution_status=ExecutionStatus.ERROR,
            fault_reason=reason,
        )
        event = self._append_event(
            event_type=EventType.FAULT,
            pick_index=pick_index,
            operation=operation,
            payload=payload,
            new_state=new_state,
            update_state_sequence=True,
        )
        self._status = SimulationStatus.FAILED
        self._store_snapshot_if_changed()
        return event

    def _auto_start(self) -> None:
        if self._status == SimulationStatus.CREATED:
            self._status = SimulationStatus.RUNNING
            self._state = replace(
                self._state, execution_status=ExecutionStatus.RUNNING
            )

    def _append_command_event(
        self,
        event_type: EventType,
        *,
        pick_index: int,
        payload: Mapping[str, object] | None = None,
        new_state: LoomState | None = None,
        snapshot_ref: str | None = None,
        update_state_sequence: bool = True,
    ) -> SimulationEvent:
        return self._append_event(
            event_type=event_type,
            pick_index=pick_index,
            operation=None,
            payload=payload,
            new_state=new_state,
            snapshot_ref=snapshot_ref,
            update_state_sequence=update_state_sequence,
        )

    def _injection_applies(
        self, operation: Operation, pick_index: int
    ) -> FaultInjection | None:
        config = self._options.fault_injection_config
        if config is None:
            return None
        if config.at_pick is not None and config.at_pick != pick_index:
            return None
        if config.at_operation is not None:
            if config.at_operation != operation:
                return None
            return config
        if config.kind == FaultKind.ROW_MISMATCH:
            return config if operation == Operation.BEAT_UP else None
        return config if operation == Operation.SELECT_SHED else None

    def _maybe_interval_snapshot(self) -> list[SimulationEvent]:
        emitted: list[SimulationEvent] = []
        interval = self._options.snapshot_interval
        completed = self._state.committed_row_count
        if completed > 0 and completed % interval == 0:
            seq = self._next_sequence
            snapshot_state = replace(self._state, last_sequence_number=seq)
            rows = tuple(self._committed_rows)
            snapshot = LoomSnapshot(
                simulation_id=self._simulation_id,
                sequence_number=seq,
                pick_index=snapshot_state.current_pick,
                command_index=self._command_index_offset + len(self._command_log),
                state=snapshot_state,
                committed_rows=rows,
                fabric_matrix_hash=fabric_hash(rows),
            )
            event = self._append_event(
                event_type=EventType.SNAPSHOT,
                pick_index=snapshot_state.current_pick,
                operation=None,
                payload={
                    "snapshot_id": snapshot.snapshot_id,
                    "snapshot_hash": snapshot.content_hash(),
                    "committed_row_count": completed,
                },
                snapshot_ref=snapshot.snapshot_id,
                new_state=snapshot_state,
                update_state_sequence=False,
            )
            self._snapshots.append(snapshot)
            emitted.append(event)
        return emitted

    def _perform_operation(
        self, operation: Operation, emitted: list[SimulationEvent]
    ) -> bool:
        """Perform one operation; return False when the session faulted."""
        state = self._state
        pick = state.current_pick

        if operation == Operation.SELECT_SHED:
            if (
                state.phase not in (LoomPhase.IDLE, LoomPhase.SHEDDING)
                or state.next_operation is not None
                or pick >= state.total_picks
            ):
                emitted.append(
                    self._fault(
                        f"SELECT_SHED precondition failed in phase {state.phase.value} "
                        f"with next_operation="
                        f"{state.next_operation.value if state.next_operation else None}",
                        pick_index=pick,
                        operation=operation,
                    )
                )
                return False
            injection = self._injection_applies(operation, pick)
            if injection is not None:
                emitted.append(
                    self._fault(
                        f"injected {injection.kind.value} fault before SELECT_SHED",
                        pick_index=pick,
                        operation=operation,
                        code="SIM_FAULT_INJECTION",
                    )
                )
                return False
            lift_set = self._lift_plan[pick]
            if not lift_set:
                emitted.append(
                    self._fault(
                        f"empty lift set at pick {pick}; blocked before any commit",
                        pick_index=pick,
                        operation=operation,
                        code="SIM_INVALID_LIFT_SET",
                    )
                )
                return False
            if any(shaft < 1 or shaft > self._shaft_count for shaft in lift_set):
                emitted.append(
                    self._fault(
                        f"invalid shaft reference in lift set at pick {pick}",
                        pick_index=pick,
                        operation=operation,
                        code="SIM_INVALID_LIFT_SET",
                    )
                )
                return False
            new_state = replace(
                state,
                phase=LoomPhase.SHEDDING,
                execution_status=ExecutionStatus.RUNNING,
                selected_lift_set=tuple(lift_set),
                next_operation=Operation.OPEN_SHED,
                weft_inserted=False,
            )
            event = self._append_event(
                event_type=EventType.PHASE_TRANSITION,
                pick_index=pick,
                operation=operation,
                payload={
                    "from_phase": state.phase.value,
                    "to_phase": LoomPhase.SHEDDING.value,
                    "next_operation": Operation.OPEN_SHED.value,
                    "lift_set": list(lift_set),
                    "shaft_count": self._shaft_count,
                },
                new_state=new_state,
            )
            emitted.append(event)
            return True

        if operation == Operation.OPEN_SHED:
            if (
                state.phase != LoomPhase.SHEDDING
                or state.next_operation != Operation.OPEN_SHED
                or state.selected_lift_set is None
            ):
                emitted.append(
                    self._fault(
                        "OPEN_SHED precondition failed: no selected lift set",
                        pick_index=pick,
                        operation=operation,
                    )
                )
                return False
            injection = self._injection_applies(operation, pick)
            if injection is not None:
                emitted.append(
                    self._fault(
                        f"injected {injection.kind.value} fault before OPEN_SHED",
                        pick_index=pick,
                        operation=operation,
                        code="SIM_FAULT_INJECTION",
                    )
                )
                return False
            selected = state.selected_lift_set
            if any(shaft < 1 or shaft > self._shaft_count for shaft in selected):
                emitted.append(
                    self._fault(
                        "OPEN_SHED failed: selected lift set references an unknown shaft",
                        pick_index=pick,
                        operation=operation,
                        code="SIM_INVALID_LIFT_SET",
                    )
                )
                return False
            selected_set = set(selected)
            positions = tuple(
                shaft in selected_set
                for shaft in range(1, self._shaft_count + 1)
            )
            new_state = replace(
                state,
                shaft_positions=positions,
                phase=LoomPhase.SHEDDING,
                next_operation=Operation.INSERT_WEFT,
                weft_inserted=False,
            )
            event = self._append_event(
                event_type=EventType.PHASE_TRANSITION,
                pick_index=pick,
                operation=operation,
                payload={
                    "from_phase": state.phase.value,
                    "to_phase": LoomPhase.SHEDDING.value,
                    "next_operation": Operation.INSERT_WEFT.value,
                    "raised_shafts": list(selected),
                    "current_shed": list(new_state.current_shed),
                },
                new_state=new_state,
            )
            emitted.append(event)
            return True

        if operation == Operation.INSERT_WEFT:
            if (
                state.phase != LoomPhase.SHEDDING
                or state.next_operation != Operation.INSERT_WEFT
                or state.selected_lift_set is None
            ):
                emitted.append(
                    self._fault(
                        "INSERT_WEFT precondition failed: shed is not open",
                        pick_index=pick,
                        operation=operation,
                    )
                )
                return False
            expected_positions = tuple(
                shaft in set(state.selected_lift_set)
                for shaft in range(1, self._shaft_count + 1)
            )
            if tuple(state.shaft_positions) != expected_positions:
                emitted.append(
                    self._fault(
                        "INSERT_WEFT precondition failed: shaft positions do not match "
                        "selected lift set",
                        pick_index=pick,
                        operation=operation,
                        code="SIM_STATE_INCONSISTENT",
                    )
                )
                return False
            injection = self._injection_applies(operation, pick)
            if injection is not None:
                emitted.append(
                    self._fault(
                        f"injected {injection.kind.value} fault before INSERT_WEFT",
                        pick_index=pick,
                        operation=operation,
                        code="SIM_FAULT_INJECTION",
                    )
                )
                return False
            new_state = replace(
                state,
                phase=LoomPhase.WEFT_INSERTION,
                next_operation=Operation.BEAT_UP,
                weft_inserted=True,
            )
            event = self._append_event(
                event_type=EventType.PHASE_TRANSITION,
                pick_index=pick,
                operation=operation,
                payload={
                    "from_phase": state.phase.value,
                    "to_phase": LoomPhase.WEFT_INSERTION.value,
                    "next_operation": Operation.BEAT_UP.value,
                    "weft_inserted": True,
                },
                new_state=new_state,
            )
            emitted.append(event)
            return True

        if operation == Operation.BEAT_UP:
            if (
                state.phase != LoomPhase.WEFT_INSERTION
                or state.next_operation != Operation.BEAT_UP
                or not state.weft_inserted
            ):
                emitted.append(
                    self._fault(
                        "BEAT_UP precondition failed: weft is not inserted",
                        pick_index=pick,
                        operation=operation,
                    )
                )
                return False
            injection = self._injection_applies(operation, pick)
            if injection is not None:
                reason = (
                    f"injected {injection.kind.value} fault: derived row does not "
                    f"match expected row at pick {pick}"
                    if injection.kind == FaultKind.ROW_MISMATCH
                    else f"injected {injection.kind.value} fault before BEAT_UP"
                )
                emitted.append(
                    self._fault(
                        reason,
                        pick_index=pick,
                        operation=operation,
                        code="SIM_FAULT_INJECTION",
                    )
                )
                return False
            positions = tuple(state.shaft_positions)
            derived_row = "".join(
                "1" if positions[shaft - 1] else "0" for shaft in self._threading
            )
            expected_row = self._expected_matrix[pick]
            if derived_row != expected_row:
                first_mismatch = next(
                    (
                        end
                        for end, (derived, expected) in enumerate(
                            zip(derived_row, expected_row, strict=True)
                        )
                        if derived != expected
                    ),
                    0,
                )
                emitted.append(
                    self._fault(
                        f"BEAT_UP row mismatch at pick {pick}, end {first_mismatch}; "
                        "row was not committed",
                        pick_index=pick,
                        operation=operation,
                        code="SIM_ROW_MISMATCH",
                        details={
                            "first_mismatch_end": first_mismatch,
                            "expected_row": expected_row,
                            "derived_row": derived_row,
                        },
                    )
                )
                return False
            # Atomic whole-row commit point: append only after validation.
            self._committed_rows.append(derived_row)
            new_count = state.committed_row_count + 1
            new_hash = fabric_hash(self._committed_rows)
            reed_position = state.reed_position + (1 if self._beat_up_enabled else 0)
            new_state = replace(
                state,
                phase=LoomPhase.BEAT_UP,
                next_operation=Operation.TAKE_UP,
                weft_inserted=False,
                committed_row_count=new_count,
                fabric_matrix_hash=new_hash,
                reed_position=reed_position,
            )
            event = self._append_event(
                event_type=EventType.PICK_COMMIT,
                pick_index=pick,
                operation=operation,
                payload={
                    "from_phase": state.phase.value,
                    "to_phase": LoomPhase.BEAT_UP.value,
                    "next_operation": Operation.TAKE_UP.value,
                    "row": derived_row,
                    "committed_row_count": new_count,
                    "fabric_matrix_hash": new_hash,
                },
                new_state=new_state,
            )
            emitted.append(event)
            return True

        if operation == Operation.TAKE_UP:
            if (
                state.phase != LoomPhase.BEAT_UP
                or state.next_operation != Operation.TAKE_UP
                or state.committed_row_count != pick + 1
            ):
                emitted.append(
                    self._fault(
                        "TAKE_UP precondition failed: pick row is not committed",
                        pick_index=pick,
                        operation=operation,
                    )
                )
                return False
            injection = self._injection_applies(operation, pick)
            if injection is not None:
                emitted.append(
                    self._fault(
                        f"injected {injection.kind.value} fault after BEAT_UP commit; "
                        "whole row preserved but cycle incomplete",
                        pick_index=pick,
                        operation=operation,
                        code="SIM_FAULT_INJECTION",
                    )
                )
                return False
            new_state = replace(
                state,
                phase=LoomPhase.TAKE_UP,
                next_operation=Operation.ADVANCE,
                fabric_length_picks=state.fabric_length_picks + 1,
            )
            event = self._append_event(
                event_type=EventType.PHASE_TRANSITION,
                pick_index=pick,
                operation=operation,
                payload={
                    "from_phase": state.phase.value,
                    "to_phase": LoomPhase.TAKE_UP.value,
                    "next_operation": Operation.ADVANCE.value,
                    "fabric_length_picks": new_state.fabric_length_picks,
                    "committed_row_count": new_state.committed_row_count,
                },
                new_state=new_state,
            )
            emitted.append(event)
            return True

        if operation == Operation.ADVANCE:
            if (
                state.phase != LoomPhase.TAKE_UP
                or state.next_operation != Operation.ADVANCE
                or state.committed_row_count != pick + 1
                or state.fabric_length_picks != pick + 1
            ):
                emitted.append(
                    self._fault(
                        "ADVANCE precondition failed: take-up is not complete",
                        pick_index=pick,
                        operation=operation,
                    )
                )
                return False
            injection = self._injection_applies(operation, pick)
            if injection is not None:
                emitted.append(
                    self._fault(
                        f"injected {injection.kind.value} fault after take-up; "
                        "whole row preserved but cycle incomplete",
                        pick_index=pick,
                        operation=operation,
                        code="SIM_FAULT_INJECTION",
                    )
                )
                return False
            finishing = pick + 1 >= state.total_picks
            closed_positions = tuple(False for _ in range(self._shaft_count))
            if finishing:
                final_rows = tuple(self._committed_rows)
                if (
                    state.committed_row_count != state.total_picks
                    or state.fabric_length_picks != state.total_picks
                    or final_rows != self._expected_matrix
                ):
                    mismatch_count = 0
                    first: dict[str, int] | None = None
                    if len(final_rows) == len(self._expected_matrix):
                        for p_index, (actual_row, expected_row) in enumerate(
                            zip(final_rows, self._expected_matrix, strict=True)
                        ):
                            for e_index, (actual_cell, expected_cell) in enumerate(
                                zip(actual_row, expected_row, strict=True)
                            ):
                                if actual_cell != expected_cell:
                                    mismatch_count += 1
                                    if first is None:
                                        first = {
                                            "pick": p_index,
                                            "end": e_index,
                                            "expected": int(expected_cell),
                                            "actual": int(actual_cell),
                                        }
                    emitted.append(
                        self._fault(
                            "completion mismatch: final simulated matrix does not equal "
                            "the draft-expected matrix",
                            pick_index=pick,
                            operation=operation,
                            code="SIM_COMPLETION_MISMATCH",
                            details={
                                "mismatch_count": mismatch_count,
                                "first_mismatch": first,
                                "completed_picks": len(final_rows),
                            },
                        )
                    )
                    return False
                new_state = replace(
                    state,
                    phase=LoomPhase.COMPLETED,
                    execution_status=ExecutionStatus.STOPPED,
                    current_pick=state.total_picks,
                    next_operation=None,
                    selected_lift_set=None,
                    shaft_positions=closed_positions,
                    weft_inserted=False,
                )
                event = self._append_event(
                    event_type=EventType.COMPLETION,
                    pick_index=pick,
                    operation=operation,
                    payload={
                        "from_phase": state.phase.value,
                        "to_phase": LoomPhase.COMPLETED.value,
                        "completed_picks": state.total_picks,
                        "final_matrix_hash": fabric_hash(final_rows),
                        "expected_matrix_hash": self._expected_matrix_hash,
                        "matches": True,
                    },
                    new_state=new_state,
                )
                emitted.append(event)
                self._status = SimulationStatus.COMPLETED
                emitted.extend(self._maybe_interval_snapshot())
                self._store_snapshot_if_changed()
                return True
            new_state = replace(
                state,
                phase=LoomPhase.SHEDDING,
                execution_status=ExecutionStatus.RUNNING,
                current_pick=pick + 1,
                next_operation=None,
                selected_lift_set=None,
                shaft_positions=closed_positions,
                weft_inserted=False,
            )
            event = self._append_event(
                event_type=EventType.PHASE_TRANSITION,
                pick_index=pick,
                operation=operation,
                payload={
                    "from_phase": state.phase.value,
                    "to_phase": LoomPhase.SHEDDING.value,
                    "completed_pick": pick,
                    "current_pick": pick + 1,
                    "committed_row_count": state.committed_row_count,
                },
                new_state=new_state,
            )
            emitted.append(event)
            emitted.extend(self._maybe_interval_snapshot())
            return True

        raise SimulationConfigError(f"unsupported operation {operation!r}")

    def _finish_fault(self, emitted: list[SimulationEvent]) -> None:
        # Snapshot is already stored by _fault; no extra event.
        return None

    def step(self) -> tuple[SimulationEvent, ...]:
        with self._lock:
            self._record_command("step")
            start = len(self._events)
            self._auto_start()
            if self._status != SimulationStatus.RUNNING:
                emitted: list[SimulationEvent] = []
                emitted.append(
                    self._fault(
                        f"command step is not allowed in status {self._status.value}",
                        pick_index=self._state.current_pick,
                    )
                )
                return tuple(self._events[start:])
            emitted = []
            if self._state.next_operation is None:
                if self._state.current_pick >= self._state.total_picks:
                    self._fault(
                        "command step is not allowed after completion",
                        pick_index=self._state.current_pick,
                    )
                    return tuple(self._events[start:])
                if not self._perform_operation(Operation.SELECT_SHED, emitted):
                    return tuple(self._events[start:])
            guard = 0
            while self._state.next_operation is not None:
                operation = self._state.next_operation
                if not self._perform_operation(operation, emitted):
                    return tuple(self._events[start:])
                guard += 1
                if guard > 12:
                    self._fault(
                        "step guard exceeded; aborting inconsistent cycle",
                        pick_index=self._state.current_pick,
                    )
                    return tuple(self._events[start:])
            return tuple(self._events[start:])

    def step_phase(self) -> tuple[SimulationEvent, ...]:
        """Testing-only single-operation step; not required by R1 UI."""
        with self._lock:
            self._record_command("step_phase")
            start = len(self._events)
            self._auto_start()
            if self._status != SimulationStatus.RUNNING:
                self._fault(
                    f"command step_phase is not allowed in status {self._status.value}",
                    pick_index=self._state.current_pick,
                )
                return tuple(self._events[start:])
            operation = self._state.next_operation
            if operation is None:
                if self._state.current_pick >= self._state.total_picks:
                    self._fault(
                        "command step_phase is not allowed after completion",
                        pick_index=self._state.current_pick,
                    )
                    return tuple(self._events[start:])
                operation = Operation.SELECT_SHED
            emitted: list[SimulationEvent] = []
            self._perform_operation(operation, emitted)
            return tuple(self._events[start:])

    def start(self) -> tuple[SimulationEvent, ...]:
        with self._lock:
            self._record_command("start")
            start = len(self._events)
            if self._status == SimulationStatus.CREATED:
                self._auto_start()
                self._append_command_event(
                    EventType.START,
                    pick_index=self._state.current_pick,
                    payload={"from_status": "created", "to_status": "running"},
                )
                return tuple(self._events[start:])
            if self._status == SimulationStatus.RUNNING:
                return ()
            self._fault(
                f"command start is not allowed in status {self._status.value}",
                pick_index=self._state.current_pick,
            )
            return tuple(self._events[start:])

    def pause(self) -> tuple[SimulationEvent, ...]:
        with self._lock:
            self._record_command("pause")
            start = len(self._events)
            if (
                self._status == SimulationStatus.RUNNING
                and self._state.next_operation is None
                and self._state.phase not in (LoomPhase.COMPLETED, LoomPhase.FAULTED)
            ):
                new_state = replace(
                    self._state, execution_status=ExecutionStatus.PAUSED
                )
                self._status = SimulationStatus.PAUSED
                self._append_command_event(
                    EventType.PAUSE,
                    pick_index=self._state.current_pick,
                    payload={"from_status": "running", "to_status": "paused"},
                    new_state=new_state,
                )
                return tuple(self._events[start:])
            self._fault(
                f"command pause is not allowed in status {self._status.value}",
                pick_index=self._state.current_pick,
            )
            return tuple(self._events[start:])

    def resume(self) -> tuple[SimulationEvent, ...]:
        with self._lock:
            self._record_command("resume")
            start = len(self._events)
            if self._status == SimulationStatus.PAUSED:
                new_state = replace(
                    self._state, execution_status=ExecutionStatus.RUNNING
                )
                self._status = SimulationStatus.RUNNING
                self._append_command_event(
                    EventType.RESUME,
                    pick_index=self._state.current_pick,
                    payload={"from_status": "paused", "to_status": "running"},
                    new_state=new_state,
                )
                return tuple(self._events[start:])
            self._fault(
                f"command resume is not allowed in status {self._status.value}",
                pick_index=self._state.current_pick,
            )
            return tuple(self._events[start:])

    def stop(self) -> tuple[SimulationEvent, ...]:
        with self._lock:
            self._record_command("stop")
            start = len(self._events)
            if (
                self._status in (
                    SimulationStatus.CREATED,
                    SimulationStatus.RUNNING,
                    SimulationStatus.PAUSED,
                )
                and self._state.next_operation is None
            ):
                new_state = replace(
                    self._state,
                    execution_status=ExecutionStatus.STOPPED,
                    selected_lift_set=None,
                    next_operation=None,
                )
                from_status = self._status.value
                self._status = SimulationStatus.STOPPED
                self._append_command_event(
                    EventType.STOP,
                    pick_index=self._state.current_pick,
                    payload={"from_status": from_status, "to_status": "stopped"},
                    new_state=new_state,
                )
                return tuple(self._events[start:])
            self._fault(
                f"command stop is not allowed in status {self._status.value}",
                pick_index=self._state.current_pick,
            )
            return tuple(self._events[start:])

    def reset(self) -> tuple[SimulationEvent, ...]:
        with self._lock:
            self._record_command("reset")
            start = len(self._events)
            from_status = self._status.value
            from_phase = self._state.phase.value
            discarded = self._state.committed_row_count
            seq = self._next_sequence
            new_state = replace(
                self._state,
                phase=LoomPhase.IDLE,
                execution_status=ExecutionStatus.STOPPED,
                current_pick=0,
                selected_lift_set=None,
                next_operation=None,
                weft_inserted=False,
                reed_position=0,
                fabric_length_picks=0,
                committed_row_count=0,
                fabric_matrix_hash=None,
                shaft_positions=tuple(False for _ in range(self._shaft_count)),
                fault_reason=None,
                last_sequence_number=seq,
            )
            self._committed_rows.clear()
            self._state = new_state
            self._status = SimulationStatus.CREATED
            event = SimulationEvent(
                simulation_id=self._simulation_id,
                sequence_number=seq,
                event_type=EventType.RESET,
                pick_index=0,
                payload={
                    "from_status": from_status,
                    "from_phase": from_phase,
                    "to_status": "created",
                    "discarded_committed_rows": discarded,
                },
            )
            self._events.append(event)
            self._next_sequence = seq + 1
            self._snapshots.append(
                self._make_snapshot(
                    command_index=self._command_index_offset + len(self._command_log)
                )
            )
            return tuple(self._events[start:])

    def fast_forward(self, max_picks: int | None = None) -> tuple[SimulationEvent, ...]:
        requested = self._options.max_picks if max_picks is None else max_picks
        if (
            isinstance(requested, bool)
            or not isinstance(requested, int)
            or requested < 1
            or requested > self._options.max_picks
        ):
            raise SimulationCommandError(
                f"fast_forward bound must be in 1..{self._options.max_picks}",
                expected=(f"1..{self._options.max_picks}",),
                actual=str(max_picks),
            )
        with self._lock:
            self._record_command("fast_forward", max_picks=requested)
            start = len(self._events)
            self._auto_start()
            if self._status != SimulationStatus.RUNNING:
                self._fault(
                    f"command fast_forward is not allowed in status {self._status.value}",
                    pick_index=self._state.current_pick,
                )
                return tuple(self._events[start:])
            self._append_command_event(
                EventType.FAST_FORWARD,
                pick_index=self._state.current_pick,
                payload={
                    "requested_picks": requested,
                    "configured_limit": self._options.max_picks,
                },
            )
            completed_picks = 0
            emitted: list[SimulationEvent] = []
            guard = 0
            while (
                self._status == SimulationStatus.RUNNING
                and completed_picks < requested
                and guard < self._rows * 8 + 16
            ):
                guard += 1
                operation = self._state.next_operation
                if operation is None:
                    if self._state.current_pick >= self._state.total_picks:
                        break
                    operation = Operation.SELECT_SHED
                if not self._perform_operation(operation, emitted):
                    break
                if operation == Operation.ADVANCE:
                    completed_picks += 1
            return tuple(self._events[start:])

    def run(self) -> tuple[SimulationEvent, ...]:
        with self._lock:
            self._record_command("run")
            start = len(self._events)
            self._auto_start()
            if self._status != SimulationStatus.RUNNING:
                self._fault(
                    f"command run is not allowed in status {self._status.value}",
                    pick_index=self._state.current_pick,
                )
                return tuple(self._events[start:])
            emitted: list[SimulationEvent] = []
            guard = 0
            max_guard = self._rows * 8 + 16
            while self._status == SimulationStatus.RUNNING and guard < max_guard:
                guard += 1
                operation = self._state.next_operation
                if operation is None:
                    if self._state.current_pick >= self._state.total_picks:
                        break
                    operation = Operation.SELECT_SHED
                if not self._perform_operation(operation, emitted):
                    break
            if self._status == SimulationStatus.RUNNING and guard >= max_guard:
                self._fault(
                    "run guard exceeded; aborting inconsistent cycle",
                    pick_index=self._state.current_pick,
                )
            return tuple(self._events[start:])

    def events_after(self, after_sequence: int = 0) -> tuple[SimulationEvent, ...]:
        if (
            isinstance(after_sequence, bool)
            or not isinstance(after_sequence, int)
            or after_sequence < 0
        ):
            raise SimulationCommandError("after_sequence must be a non-negative integer")
        with self._lock:
            seen: set[int] = set()
            result: list[SimulationEvent] = []
            for event in sorted(self._events, key=lambda item: item.sequence_number):
                if event.sequence_number <= after_sequence:
                    continue
                if event.sequence_number in seen:
                    continue
                seen.add(event.sequence_number)
                result.append(event)
            return tuple(result)

    def get_snapshot(self, after_sequence: int | None = None) -> LoomSnapshot:
        if after_sequence is not None and (
            isinstance(after_sequence, bool)
            or not isinstance(after_sequence, int)
            or after_sequence < 0
        ):
            raise SimulationCommandError("after_sequence must be a non-negative integer")
        with self._lock:
            snapshots = sorted(
                self._snapshots, key=lambda item: item.sequence_number
            )
            if after_sequence is None:
                return snapshots[-1]
            candidates = [
                snapshot
                for snapshot in snapshots
                if snapshot.sequence_number <= after_sequence
            ]
            if candidates:
                return candidates[-1]
            return snapshots[0]

    def reconnect(self, after_sequence: int = 0) -> ReconnectBundle:
        if (
            isinstance(after_sequence, bool)
            or not isinstance(after_sequence, int)
            or after_sequence < 0
        ):
            raise SimulationCommandError("after_sequence must be a non-negative integer")
        with self._lock:
            snapshot = self.get_snapshot(after_sequence)
            events = tuple(
                event
                for event in sorted(self._events, key=lambda item: item.sequence_number)
                if event.sequence_number > snapshot.sequence_number
            )
            return ReconnectBundle(
                snapshot=snapshot,
                events=events,
                after_sequence=after_sequence,
            )

    def result(self) -> SimulationResult:
        with self._lock:
            final_matrix = tuple(self._committed_rows)
            state = self._state
            events = tuple(self._events)
            status = self._status
            matches = final_matrix == self._expected_matrix
            final_hash = fabric_hash(final_matrix)
            identity = {
                "artifact_type": "simulation_result",
                "schema_version": RESULT_SCHEMA_VERSION,
                "simulator_version": SIMULATOR_VERSION,
                "simulation_id": self._simulation_id,
                "draft_id": self._draft.draft_id,
                "draft_hash": self._draft.artifact_hash(),
                "profile_id": self._draft.loom_profile.profile_id,
                "profile_version": self._draft.loom_profile.profile_version,
                "status": status.value,
                "options": self._options.to_document(),
                "state": state.to_document(),
                "events": [event.logical_document() for event in events],
                "final_matrix": list(final_matrix),
                "expected_matrix": list(self._expected_matrix),
                "final_matrix_hash": final_hash,
                "expected_matrix_hash": self._expected_matrix_hash,
                "matches": matches,
            }
            simulation_hash = sha256_hex(identity)
            expected_matrix = Matrix.from_rows(self._expected_matrix)
            repeat = Repeat(
                warp=self._columns,
                weft=self._rows,
            )
            context = ValidationContext.from_raw(
                expected_matrix,
                repeat,
                fundamental_repeat_value=repeat,
                artifact_hash=simulation_hash,
                scope=RuleScope.SIMULATION,
                draft=cast("Mapping[str, Any]", self._draft_document),
                simulation=cast("Mapping[str, Any]", identity),
                options=ValidationOptions(),
            )
            report = validate_context(
                context, registry=DEFAULT_SIMULATION_REGISTRY
            )
            return SimulationResult(
                simulation_id=self._simulation_id,
                draft_id=self._draft.draft_id,
                draft_hash=self._draft.artifact_hash(),
                profile_id=self._draft.loom_profile.profile_id,
                profile_version=self._draft.loom_profile.profile_version,
                status=status,
                state=state,
                events=events,
                options=self._options,
                final_matrix=final_matrix,
                expected_matrix=self._expected_matrix,
                final_matrix_hash=final_hash,
                expected_matrix_hash=self._expected_matrix_hash,
                matches=matches,
                verification=report,
                simulation_hash=simulation_hash,
            )

    def verify(self) -> ValidationReport:
        return self.result().verification

    def replay(self) -> SimulationSession:
        """Deterministically re-execute the recorded command log in a new session."""
        with self._lock:
            commands = tuple(self._command_log)
        replayed = SimulationSession(
            self._draft, self._options, simulation_id=self._simulation_id
        )
        for command in commands:
            name = command.name
            if name == "step":
                replayed.step()
            elif name == "step_phase":
                replayed.step_phase()
            elif name == "start":
                replayed.start()
            elif name == "pause":
                replayed.pause()
            elif name == "resume":
                replayed.resume()
            elif name == "reset":
                replayed.reset()
            elif name == "stop":
                replayed.stop()
            elif name == "run":
                replayed.run()
            elif name == "fast_forward":
                raw = command.arguments.get("max_picks")
                bound = raw if isinstance(raw, int) and not isinstance(raw, bool) else None
                replayed.fast_forward(bound)
            else:  # pragma: no cover - command log only stores known commands
                raise SimulationConfigError(f"unknown recorded command {name!r}")
        return replayed

    @classmethod
    def from_snapshot(
        cls,
        draft: DraftArtifact,
        snapshot: LoomSnapshot,
        options: SimulatorOptions | None = None,
    ) -> SimulationSession:
        if not isinstance(draft, DraftArtifact):
            raise SimulationArtifactError("draft must be a DraftArtifact")
        if not isinstance(snapshot, LoomSnapshot):
            raise SimulationArtifactError("snapshot must be a LoomSnapshot")
        if not snapshot.verify():
            raise SimulationArtifactError("snapshot failed verify()")
        if snapshot.state.draft_hash != draft.artifact_hash():
            raise SimulationArtifactError(
                "snapshot state.draft_hash does not match draft artifact hash"
            )
        if snapshot.state.simulation_id != snapshot.simulation_id:
            raise SimulationArtifactError(
                "snapshot simulation_id does not match snapshot state"
            )
        session = cls(
            draft,
            options,
            simulation_id=snapshot.simulation_id,
        )
        session._state = snapshot.state
        session._committed_rows = list(snapshot.committed_rows)
        session._events = []
        session._snapshots = [snapshot]
        session._command_log = []
        session._command_index_offset = snapshot.command_index
        session._next_sequence = snapshot.sequence_number + 1
        state = snapshot.state
        if state.phase == LoomPhase.FAULTED:
            session._status = SimulationStatus.FAILED
        elif state.phase == LoomPhase.COMPLETED:
            session._status = SimulationStatus.COMPLETED
        elif state.execution_status == ExecutionStatus.PAUSED:
            session._status = SimulationStatus.PAUSED
        elif state.execution_status == ExecutionStatus.RUNNING:
            session._status = SimulationStatus.RUNNING
        elif (
            state.phase == LoomPhase.IDLE
            and state.current_pick == 0
            and state.committed_row_count == 0
            and state.execution_status == ExecutionStatus.STOPPED
        ):
            session._status = SimulationStatus.CREATED
        else:
            session._status = SimulationStatus.STOPPED
        return session

    def __repr__(self) -> str:
        return (
            f"SimulationSession(simulation_id={self._simulation_id!r}, "
            f"status={self._status.value!r}, phase={self._state.phase.value!r}, "
            f"pick={self._state.current_pick}/{self._state.total_picks})"
        )


def create_session(
    draft: DraftArtifact,
    options: SimulatorOptions | None = None,
    *,
    simulation_id: str | None = None,
) -> SimulationSession:
    return SimulationSession(draft, options, simulation_id=simulation_id)


def simulate_draft(
    draft: DraftArtifact,
    options: SimulatorOptions | None = None,
    *,
    simulation_id: str | None = None,
) -> SimulationResult:
    """Run a full deterministic simulation (step-level operations) to final result."""
    session = SimulationSession(draft, options, simulation_id=simulation_id)
    session.run()
    return session.result()


def simulate(
    draft: DraftArtifact,
    options: SimulatorOptions | None = None,
    *,
    simulation_id: str | None = None,
) -> SimulationResult:
    """Alias for :func:`simulate_draft`."""
    return simulate_draft(draft, options, simulation_id=simulation_id)


__all__ = [
    "CommandRecord",
    "ReconnectBundle",
    "SimulationResult",
    "SimulationSession",
    "create_session",
    "simulate",
    "simulate_draft",
]
