"""In-process simulation session manager, command serialization and persistence.

R1 owns simulation sessions inside one API worker (D-13). Every command is
serialized per simulation, persisted atomically at the logical transaction
boundary (events + snapshot artifact + run metadata), and the state is always
authoritative. On restart, non-terminal runs reload from persisted state/command
log when reproducible, otherwise from the latest snapshot, and stale
running/paused runs are marked ``interrupted`` (never falsely completed).

WebSocket replay uses the authoritative snapshot/event sequence; duplicate or
out-of-order events are suppressed by sequence number.
"""

from __future__ import annotations

import contextlib
import copy
import threading
from collections.abc import Iterable, Mapping
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session
from weave_drafts import DraftArtifact
from weave_simulator import (
    LoomSnapshot,
    SimulationCommandError,
    SimulationError,
    SimulationEvent,
    SimulationResult,
    SimulationSession,
    SimulatorOptions,
    fabric_hash,
)

from weave_api.artifacts import (
    ArtifactCorruptError,
    ArtifactError,
    ArtifactService,
    artifact_uri,
)
from weave_api.config import Settings
from weave_api.db.models import (
    DesignVersion,
    SimulationEventRecord,
    SimulationRun,
    WeavingDraft,
)
from weave_api.db.session import Database
from weave_api.domain_io import (
    core_error_to_api_error,
    normalize_simulation_event,
    simulation_result_to_api_doc,
)
from weave_api.errors import ApiError
from weave_api.util import iso_utc, new_id, utcnow

_ALLOWED_COMMANDS = frozenset(
    {
        "run",
        "step",
        "step_phase",
        "pause",
        "resume",
        "reset",
        "fast_forward",
        "stop",
        "start",
    }
)
_TERMINAL_STATUSES = frozenset({"completed", "failed", "stopped"})


def _integrity_error(message: str = "Simulation artifact integrity check failed.") -> ApiError:
    return ApiError(
        500,
        "ARTIFACT_INTEGRITY_ERROR",
        message,
        stage="simulation",
        details={},
    )


def _event_doc(event: SimulationEvent | Mapping[str, Any]) -> dict[str, Any]:
    raw = event.to_document() if isinstance(event, SimulationEvent) else dict(event)
    return normalize_simulation_event(raw)


def _event_row_to_doc(row: SimulationEventRecord) -> dict[str, Any]:
    return {
        "simulation_id": row.simulation_id,
        "sequence_number": row.sequence_number,
        "event_type": row.event_type,
        "pick_index": row.pick_index,
        "phase": row.phase,
        "payload": dict(row.payload_json or {}),
        "operation": row.operation,
        "snapshot_ref": row.snapshot_ref,
        "event_id": row.event_id,
        "timestamp": iso_utc(row.created_at),
    }


class SimulationManager:
    """Single-writer simulation session manager backed by DB + artifact store."""

    def __init__(self, settings: Settings, db: Database, artifacts: ArtifactService) -> None:
        self.settings = settings
        self.db = db
        self.artifacts = artifacts
        self._global_lock = threading.RLock()
        self._sessions: dict[str, SimulationSession] = {}
        self._status_overrides: dict[str, str] = {}
        self._session_locks: dict[str, threading.RLock] = {}
        self._cached_rows: dict[str, dict[str, Any]] = {}

    # ------------------------------------------------------------------
    # Recovery / loading
    # ------------------------------------------------------------------
    def recover_interrupted_runs(self) -> int:
        """Mark runs left running/paused by a previous process as interrupted."""
        count = 0
        with self.db.session() as session:
            rows = session.scalars(
                select(SimulationRun).where(
                    SimulationRun.status.in_(["running", "paused"])
                )
            ).all()
            now = utcnow()
            for row in rows:
                row.status = "interrupted"
                row.updated_at = now
                count += 1
        self.invalidate()
        return count

    def invalidate(self, simulation_id: str | None = None) -> None:
        with self._global_lock:
            if simulation_id is None:
                self._sessions.clear()
                self._status_overrides.clear()
                self._cached_rows.clear()
            else:
                self._sessions.pop(simulation_id, None)
                self._status_overrides.pop(simulation_id, None)
                self._cached_rows.pop(simulation_id, None)

    def _session_lock(self, simulation_id: str) -> threading.RLock:
        with self._global_lock:
            lock = self._session_locks.get(simulation_id)
            if lock is None:
                lock = threading.RLock()
                self._session_locks[simulation_id] = lock
            return lock

    def _load_draft(self, session: Session, row: SimulationRun) -> DraftArtifact:
        draft_row: WeavingDraft | None = None
        if row.draft_id:
            draft_row = session.get(WeavingDraft, row.draft_id)
        if draft_row is None:
            draft_row = session.scalar(
                select(WeavingDraft).where(WeavingDraft.draft_hash == row.draft_hash)
            )
        if draft_row is None or not draft_row.object_hash:
            raise _integrity_error("Simulation draft is missing from the registry.")
        try:
            document, _ = self.artifacts.get_json(session, draft_row.object_hash)
            draft = DraftArtifact.from_document(document)
        except ArtifactCorruptError as error:
            raise _integrity_error() from error
        except ArtifactError as error:
            raise _integrity_error() from error
        except Exception as error:
            raise _integrity_error("Simulation draft failed integrity verification.") from error
        if not draft.verify() or draft.artifact_hash() != row.draft_hash:
            raise _integrity_error("Simulation draft hash does not match the run record.")
        if draft_row.draft_hash != row.draft_hash and draft_row.draft_hash != draft.artifact_hash():
            raise _integrity_error()
        if (
            draft.loom_profile.profile_id != row.profile_id
            or draft.loom_profile.profile_version != row.profile_version
        ):
            raise _integrity_error("Simulation draft profile linkage mismatch.")
        from weave_api.db.models import LoomProfileRecord

        profile_row = session.scalar(
            select(LoomProfileRecord).where(
                LoomProfileRecord.profile_id == draft.loom_profile.profile_id,
                LoomProfileRecord.version == draft.loom_profile.profile_version,
            )
        )
        if profile_row is not None and profile_row.profile_hash not in (
            None,
            draft.loom_profile.content_hash(),
        ):
            raise _integrity_error("Simulation loom profile version hash mismatch.")
        return draft

    def _load_snapshot(
        self, session: Session, row: SimulationRun, draft: DraftArtifact
    ) -> LoomSnapshot:
        if not row.snapshot_object_hash:
            raise _integrity_error("Simulation snapshot reference is missing.")
        try:
            document, _ = self.artifacts.get_json(session, row.snapshot_object_hash)
            snapshot = LoomSnapshot.from_document(document)
        except ArtifactCorruptError as error:
            raise _integrity_error() from error
        except ArtifactError as error:
            raise _integrity_error() from error
        except Exception as error:
            raise _integrity_error("Simulation snapshot failed integrity verification.") from error
        if not snapshot.verify():
            raise _integrity_error("Simulation snapshot failed verification.")
        if snapshot.simulation_id != row.id:
            raise _integrity_error("Simulation snapshot belongs to another run.")
        if (
            snapshot.state.draft_hash != draft.artifact_hash()
            or snapshot.state.draft_hash != row.draft_hash
        ):
            raise _integrity_error("Simulation snapshot draft linkage mismatch.")
        if snapshot.sequence_number != row.latest_sequence:
            raise _integrity_error("Simulation snapshot sequence does not match run metadata.")
        return snapshot

    def _replay_commands(
        self,
        draft: DraftArtifact,
        options: SimulatorOptions,
        simulation_id: str,
        command_log: Iterable[Mapping[str, Any]],
    ) -> SimulationSession:
        session = SimulationSession(draft, options, simulation_id=simulation_id)
        for entry in command_log:
            name = entry.get("name") if isinstance(entry, Mapping) else None
            arguments = entry.get("arguments") if isinstance(entry, Mapping) else None
            args = arguments if isinstance(arguments, Mapping) else {}
            if name == "run":
                session.run()
            elif name == "step":
                session.step()
            elif name == "step_phase":
                session.step_phase()
            elif name == "start":
                session.start()
            elif name == "pause":
                session.pause()
            elif name == "resume":
                session.resume()
            elif name == "reset":
                session.reset()
            elif name == "stop":
                session.stop()
            elif name == "fast_forward":
                raw = args.get("max_picks")
                bound = raw if isinstance(raw, int) and not isinstance(raw, bool) else None
                session.fast_forward(bound)
            else:
                raise ValueError("unknown recorded simulation command")
        return session

    def _load_into(
        self, session_db: Session, simulation_id: str
    ) -> tuple[SimulationSession, SimulationRun, str]:
        with self._global_lock:
            cached = self._sessions.get(simulation_id)
        row = session_db.get(SimulationRun, simulation_id)
        if row is None:
            raise ApiError(
                404,
                "NOT_FOUND",
                "Simulation not found.",
                stage="simulation",
                details={"simulation_id": simulation_id},
            )
        if cached is not None:
            # Even with an in-memory session, refuse to serve if the persisted
            # snapshot object was tampered/missing on disk.
            if row.snapshot_object_hash and not self.artifacts.store.verify(
                row.snapshot_object_hash
            ):
                raise _integrity_error(
                    "Simulation snapshot failed integrity verification."
                )
            effective = self._status_overrides.get(simulation_id, row.status)
            return cached, row, effective

        try:
            options = SimulatorOptions.from_document(row.config_json or {})
        except Exception as error:
            raise ApiError(
                500,
                "ARTIFACT_INTEGRITY_ERROR",
                "Simulation configuration is invalid.",
                stage="simulation",
            ) from error
        draft = self._load_draft(session_db, row)
        snapshot = self._load_snapshot(session_db, row, draft)
        sim_session: SimulationSession | None = None
        command_log = row.command_log_json
        if isinstance(command_log, list):
            try:
                replayed = self._replay_commands(draft, options, simulation_id, command_log)
                state_matches = (
                    replayed.state.last_sequence_number == row.latest_sequence
                    and replayed.state == snapshot.state
                    and tuple(replayed.committed_rows) == tuple(snapshot.committed_rows)
                )
                if state_matches and row.simulation_hash and row.status in _TERMINAL_STATUSES:
                    state_matches = replayed.result().simulation_hash == row.simulation_hash
                if state_matches:
                    sim_session = replayed
            except Exception:
                sim_session = None
        if sim_session is None:
            # Snapshot fallback: authoritative latest persisted state; full event
            # history remains available via REST from simulation_events.
            try:
                sim_session = SimulationSession.from_snapshot(draft, snapshot, options)
            except Exception as error:
                raise _integrity_error(
                    "Simulation could not be reloaded from its persisted snapshot."
                ) from error
        effective = row.status
        if effective in ("running", "paused"):
            row.status = "interrupted"
            row.updated_at = utcnow()
            effective = "interrupted"
            session_db.flush()
        with self._global_lock:
            self._sessions[simulation_id] = sim_session
            self._status_overrides[simulation_id] = effective
        return sim_session, row, effective

    # ------------------------------------------------------------------
    # Creation / completed run registration
    # ------------------------------------------------------------------
    def _current_snapshot(self, sim_session: SimulationSession) -> LoomSnapshot:
        """Build an authoritative snapshot from the live session state.

        Some simulator commands (pause/resume/stop) do not append an internal
        snapshot to ``SimulationSession.snapshots``; constructing the snapshot
        from state + committed rows guarantees the persisted snapshot sequence
        always matches run metadata and reload integrity checks.
        """
        state = sim_session.state
        rows = tuple(sim_session.committed_rows)
        return LoomSnapshot(
            simulation_id=sim_session.simulation_id,
            sequence_number=state.last_sequence_number,
            pick_index=state.current_pick,
            command_index=len(sim_session.command_log),
            state=state,
            committed_rows=rows,
            fabric_matrix_hash=fabric_hash(rows),
        )

    def _snapshot_artifact(self, session_db: Session, snapshot: LoomSnapshot) -> Any:
        return self.artifacts.put_json(
            session_db,
            snapshot.to_document(),
            artifact_type="simulation_snapshot",
            schema_version=snapshot.schema_version,
            source_id=snapshot.snapshot_id,
        )

    def _add_event_rows(
        self,
        session_db: Session,
        simulation_id: str,
        events: Iterable[SimulationEvent | Mapping[str, Any]],
        existing_sequences: set[int],
    ) -> list[dict[str, Any]]:
        added_docs: list[dict[str, Any]] = []
        now = utcnow()
        for event in events:
            doc = _event_doc(event)
            seq = doc.get("sequence_number")
            if not isinstance(seq, int) or isinstance(seq, bool) or seq < 1:
                continue
            if seq in existing_sequences:
                continue
            existing_sequences.add(seq)
            session_db.add(
                SimulationEventRecord(
                    simulation_id=simulation_id,
                    sequence_number=seq,
                    event_type=str(doc.get("event_type") or "unknown"),
                    pick_index=doc.get("pick_index")
                    if isinstance(doc.get("pick_index"), int)
                    else None,
                    phase=doc.get("phase") if isinstance(doc.get("phase"), str) else None,
                    operation=doc.get("operation")
                    if isinstance(doc.get("operation"), str)
                    else None,
                    event_id=doc.get("event_id")
                    if isinstance(doc.get("event_id"), str)
                    else None,
                    snapshot_ref=doc.get("snapshot_ref")
                    if isinstance(doc.get("snapshot_ref"), str)
                    else None,
                    payload_json=dict(doc.get("payload") or {}),
                    created_at=now,
                )
            )
            added_docs.append(doc)
        if added_docs:
            session_db.flush()
        return added_docs

    def register_completed_run(
        self,
        session_db: Session,
        *,
        draft: DraftArtifact,
        draft_record: WeavingDraft,
        result: SimulationResult,
        options: SimulatorOptions,
        design_version_id: str | None = None,
        result_object_hash: str | None = None,
        result_object_uri: str | None = None,
    ) -> SimulationRun:
        """Persist a completed deterministic simulation result as a run."""
        existing = session_db.get(SimulationRun, result.simulation_id)
        if existing is not None:
            if existing.draft_hash != result.draft_hash:
                raise ValueError("simulation_id collision with a different draft")
            if existing.design_version_id is None and design_version_id is not None:
                existing.design_version_id = design_version_id
            if existing.result_object_hash is None and result_object_hash:
                existing.result_object_hash = result_object_hash
                existing.result_uri = result_object_uri or artifact_uri(result_object_hash)
            return existing
        snapshot = LoomSnapshot(
            simulation_id=result.simulation_id,
            sequence_number=result.state.last_sequence_number,
            pick_index=result.state.current_pick,
            command_index=1,
            state=result.state,
            committed_rows=result.final_matrix,
            fabric_matrix_hash=result.final_matrix_hash,
        )
        if not snapshot.verify():
            raise ValueError("simulation snapshot failed verification")
        snapshot_obj = self._snapshot_artifact(session_db, snapshot)
        now = utcnow()
        status = result.status.value
        row = SimulationRun(
            id=result.simulation_id,
            design_version_id=design_version_id,
            draft_id=draft_record.id,
            draft_hash=draft.artifact_hash(),
            profile_id=draft.loom_profile.profile_id,
            profile_version=draft.loom_profile.profile_version,
            status=status,
            config_json=options.to_document(),
            command_log_json=[{"name": "run", "arguments": {}}],
            final_state_uri=snapshot_obj.uri,
            snapshot_object_hash=snapshot_obj.hash,
            result_uri=(
                result_object_uri
                or (artifact_uri(result_object_hash) if result_object_hash else None)
            ),
            result_object_hash=result_object_hash,
            latest_sequence=result.state.last_sequence_number,
            event_count=0,
            final_matrix_hash=result.final_matrix_hash,
            simulation_hash=result.simulation_hash,
            created_at=now,
            updated_at=now,
            completed_at=now if status in _TERMINAL_STATUSES else None,
        )
        session_db.add(row)
        session_db.flush()
        events_docs = self._add_event_rows(
            session_db, result.simulation_id, result.events, set()
        )
        row.event_count = len(events_docs)
        session_db.flush()
        return row

    def create_simulation(
        self,
        *,
        draft: DraftArtifact,
        draft_record_id: str,
        options: SimulatorOptions | None = None,
        auto_run: bool = False,
        simulation_id: str | None = None,
    ) -> dict[str, Any]:
        effective_options = options or SimulatorOptions()
        sim_id = simulation_id or new_id("sim")
        with self._session_lock(sim_id):
            try:
                sim_session = SimulationSession(draft, effective_options, simulation_id=sim_id)
            except SimulationError as error:
                raise core_error_to_api_error(error, stage="simulation") from error
            with self.db.session() as session_db:
                draft_row = session_db.get(WeavingDraft, draft_record_id)
                if draft_row is None:
                    # Draft record may have been persisted in the same caller
                    # transaction; attempt to locate by draft id/hash.
                    draft_row = session_db.scalar(
                        select(WeavingDraft).where(WeavingDraft.draft_hash == draft.artifact_hash())
                    )
                if draft_row is None:
                    raise ApiError(
                        422,
                        "SIMULATION_DRAFT_NOT_FOUND",
                        "Draft must be persisted before creating a simulation.",
                        stage="simulation",
                    )
                if draft_row.draft_hash != draft.artifact_hash():
                    raise ApiError(
                        409,
                        "STATE_CONFLICT",
                        "Draft record does not match the supplied draft.",
                        stage="simulation",
                    )
                existing = session_db.get(SimulationRun, sim_id)
                if existing is not None:
                    raise ApiError(
                        409,
                        "STATE_CONFLICT",
                        "Simulation identifier already exists.",
                        stage="simulation",
                    )
                snapshot = sim_session.get_snapshot()
                snapshot_obj = self._snapshot_artifact(session_db, snapshot)
                now = utcnow()
                row = SimulationRun(
                    id=sim_id,
                    design_version_id=draft_row.design_version_id,
                    draft_id=draft_row.id,
                    draft_hash=draft.artifact_hash(),
                    profile_id=draft.loom_profile.profile_id,
                    profile_version=draft.loom_profile.profile_version,
                    status="created",
                    config_json=effective_options.to_document(),
                    command_log_json=[],
                    final_state_uri=snapshot_obj.uri,
                    snapshot_object_hash=snapshot_obj.hash,
                    latest_sequence=0,
                    event_count=0,
                    created_at=now,
                    updated_at=now,
                )
                session_db.add(row)
                session_db.flush()
                with self._global_lock:
                    self._sessions[sim_id] = sim_session
                    self._status_overrides[sim_id] = "created"
            if auto_run:
                self.command(sim_id, "run")
            return self.get_simulation(sim_id)

    # ------------------------------------------------------------------
    # Reads
    # ------------------------------------------------------------------
    def _row_meta(self, row: SimulationRun) -> dict[str, Any]:
        return {
            "simulation_id": row.id,
            "draft_id": row.draft_id,
            "draft_hash": row.draft_hash,
            "profile_id": row.profile_id,
            "profile_version": row.profile_version,
            "design_version_id": row.design_version_id,
            "latest_sequence": row.latest_sequence,
            "event_count": row.event_count,
            "final_matrix_hash": row.final_matrix_hash,
            "simulation_hash": row.simulation_hash,
            "snapshot_object_hash": row.snapshot_object_hash,
            "result_object_hash": row.result_object_hash,
            "created_at": iso_utc(row.created_at),
            "updated_at": iso_utc(row.updated_at),
            "completed_at": iso_utc(row.completed_at),
            "options": row.config_json,
        }

    def get_state(self, simulation_id: str) -> dict[str, Any]:
        with self.db.session() as session_db:
            sim_session, row, effective = self._load_into(session_db, simulation_id)
            snapshot = sim_session.get_snapshot()
            state_doc = sim_session.state.to_document()
            result = sim_session.result()
            meta = self._row_meta(row)
            meta.pop("options", None)
            final_matrix = _event_rows_to_matrix(snapshot.committed_rows)
            events = self._query_events(
                session_db, simulation_id, 0, self.settings.max_events_per_query
            )
            return {
                "simulation_id": simulation_id,
                "status": effective,
                "state": state_doc,
                "sequence_number": snapshot.sequence_number,
                "latest_sequence": snapshot.sequence_number,
                "snapshot": snapshot.to_document(),
                "committed_rows": list(snapshot.committed_rows),
                "final_matrix": final_matrix,
                "expected_matrix": _event_rows_to_matrix(result.expected_matrix),
                "final_matrix_hash": snapshot.fabric_matrix_hash,
                "matches": bool(result.matches),
                "ok": bool(result.ok) if effective != "interrupted" else False,
                "simulation_hash": result.simulation_hash,
                "event_count": row.event_count,
                "events": events,
                "phase": state_doc.get("phase"),
                "current_pick": state_doc.get("current_pick"),
                "execution_status": state_doc.get("execution_status"),
                "last_sequence_number": state_doc.get("last_sequence_number"),
                **meta,
            }

    def get_simulation(self, simulation_id: str) -> dict[str, Any]:
        with self.db.session() as session_db:
            sim_session, row, effective = self._load_into(session_db, simulation_id)
            result = sim_session.result()
            document = simulation_result_to_api_doc(result, include_events=True)
            events = self._query_events(
                session_db, simulation_id, 0, self.settings.max_events_per_query
            )
            document["events"] = events
            document["status"] = effective
            document["ok"] = bool(result.ok) if effective != "interrupted" else False
            document["latest_sequence"] = row.latest_sequence
            document["event_count"] = row.event_count
            document["snapshot"] = sim_session.get_snapshot().to_document()
            document["design_version_id"] = row.design_version_id
            document["created_at"] = iso_utc(row.created_at)
            document["updated_at"] = iso_utc(row.updated_at)
            document["completed_at"] = iso_utc(row.completed_at)
            document["options"] = row.config_json
            return document

    def _query_events(
        self, session_db: Session, simulation_id: str, after: int, limit: int
    ) -> list[dict[str, Any]]:
        rows = session_db.scalars(
            select(SimulationEventRecord)
            .where(
                SimulationEventRecord.simulation_id == simulation_id,
                SimulationEventRecord.sequence_number > after,
            )
            .order_by(SimulationEventRecord.sequence_number)
            .limit(max(1, limit))
        ).all()
        return [_event_row_to_doc(row) for row in rows]

    def get_events(
        self, simulation_id: str, *, after: int = 0, limit: int | None = None
    ) -> dict[str, Any]:
        if isinstance(after, bool) or not isinstance(after, int) or after < 0:
            raise ApiError(
                400,
                "REQUEST_INVALID",
                "after_sequence must be a non-negative integer.",
                stage="simulation",
            )
        effective_limit = min(
            limit if isinstance(limit, int) and limit > 0 else self.settings.max_events_per_query,
            self.settings.max_events_per_query,
        )
        with self.db.session() as session_db:
            row = session_db.get(SimulationRun, simulation_id)
            if row is None:
                raise ApiError(
                    404,
                    "NOT_FOUND",
                    "Simulation not found.",
                    stage="simulation",
                    details={"simulation_id": simulation_id},
                )
            events = self._query_events(session_db, simulation_id, after, effective_limit + 1)
            has_more = len(events) > effective_limit
            events = events[:effective_limit]
            return {
                "simulation_id": simulation_id,
                "after_sequence": after,
                "latest_sequence": row.latest_sequence,
                "event_count": row.event_count,
                "status": row.status,
                "events": events,
                "has_more": has_more,
                "retention": {"all_events_retained": True},
            }

    def list_simulations(
        self, *, limit: int = 100, design_id: str | None = None
    ) -> list[dict[str, Any]]:
        capped = max(1, min(limit, 500))
        with self.db.session() as session_db:
            query = select(SimulationRun).order_by(SimulationRun.created_at.desc())
            if design_id:
                query = query.join(
                    DesignVersion, SimulationRun.design_version_id == DesignVersion.id
                ).where(DesignVersion.design_id == design_id)
            rows = session_db.scalars(query.limit(capped)).all()
            items: list[dict[str, Any]] = []
            for row in rows:
                item = self._row_meta(row)
                item["status"] = row.status
                item["ok"] = row.status == "completed"
                items.append(item)
            return items

    def get_reconnect(self, simulation_id: str, after_sequence: int = 0) -> dict[str, Any]:
        if (
            isinstance(after_sequence, bool)
            or not isinstance(after_sequence, int)
            or after_sequence < 0
        ):
            raise ApiError(
                400,
                "REQUEST_INVALID",
                "after_sequence must be a non-negative integer.",
                stage="websocket",
            )
        with self.db.session() as session_db:
            sim_session, row, effective = self._load_into(session_db, simulation_id)
            full_history = len(sim_session.events) >= row.event_count
            if full_history:
                snapshot = sim_session.get_snapshot(after_sequence)
                events = [
                    _event_doc(event)
                    for event in sim_session.events_after(after_sequence)
                ]
            else:
                snapshot = sim_session.get_snapshot(None)
                threshold = max(after_sequence, snapshot.sequence_number)
                events = self._query_events(
                    session_db,
                    simulation_id,
                    threshold,
                    self.settings.max_events_per_query,
                )
            return {
                "simulation_id": simulation_id,
                "status": effective,
                "latest_sequence": row.latest_sequence,
                "after_sequence": after_sequence,
                "snapshot": snapshot.to_document(),
                "sequence_number": snapshot.sequence_number,
                "events": events,
                "full_history": full_history,
            }

    # ------------------------------------------------------------------
    # Commands
    # ------------------------------------------------------------------
    def _validate_command(
        self,
        command: str,
        sim_session: SimulationSession,
        effective_status: str,
        max_picks: int | None,
    ) -> None:
        if command not in _ALLOWED_COMMANDS:
            raise ApiError(
                422,
                "SIMULATION_COMMAND_INVALID",
                f"Unsupported simulation command {command!r}.",
                stage="simulation",
                details={"allowed": sorted(_ALLOWED_COMMANDS)},
            )
        if effective_status == "interrupted":
            if command != "reset":
                raise ApiError(
                    409,
                    "STATE_CONFLICT",
                    "Simulation was interrupted by a restart; reset before continuing.",
                    stage="simulation",
                    details={"status": effective_status, "command": command},
                )
            return
        status = effective_status
        allowed: dict[str, frozenset[str]] = {
            "created": frozenset(
                {"run", "step", "step_phase", "fast_forward", "stop", "reset", "start"}
            ),
            "running": frozenset(
                {
                    "run",
                    "step",
                    "step_phase",
                    "pause",
                    "fast_forward",
                    "stop",
                    "reset",
                    "start",
                }
            ),
            "paused": frozenset({"resume", "stop", "reset"}),
            "completed": frozenset({"reset"}),
            "failed": frozenset({"reset"}),
            "stopped": frozenset({"reset"}),
        }
        permitted = allowed.get(status, frozenset({"reset"}))
        if command not in permitted:
            raise ApiError(
                409,
                "STATE_CONFLICT",
                f"Command {command!r} is not allowed while simulation status is {status!r}.",
                stage="simulation",
                details={"status": status, "command": command},
            )
        state = sim_session.state
        if (
            command == "pause"
            and (
                state.next_operation is not None
                or state.phase.value in ("completed", "faulted")
            )
        ):
            raise ApiError(
                409,
                "STATE_CONFLICT",
                "Pause is only allowed at a safe phase boundary.",
                stage="simulation",
                details={"status": status, "next_operation": state.next_operation},
            )
        if command == "stop" and state.next_operation is not None:
            raise ApiError(
                409,
                "STATE_CONFLICT",
                "Stop is only allowed at a safe phase boundary.",
                stage="simulation",
                details={"status": status, "next_operation": state.next_operation},
            )
        if command == "step" and (
            state.current_pick >= state.total_picks or state.phase.value in ("completed", "faulted")
        ):
            raise ApiError(
                409,
                "STATE_CONFLICT",
                "Cannot step after completion or fault.",
                stage="simulation",
            )
        if command in ("run", "fast_forward") and state.phase.value in ("completed", "faulted"):
            raise ApiError(
                409,
                "STATE_CONFLICT",
                "Cannot advance a completed or faulted simulation.",
                stage="simulation",
            )
        if command == "resume" and status != "paused":
            raise ApiError(
                409,
                "STATE_CONFLICT",
                "Resume requires a paused simulation.",
                stage="simulation",
            )
        if command == "fast_forward":
            bound_cap = min(
                sim_session.options.max_picks, self.settings.max_fast_forward_picks
            )
            if max_picks is not None and (
                isinstance(max_picks, bool)
                or not isinstance(max_picks, int)
                or max_picks < 1
                or max_picks > bound_cap
            ):
                raise ApiError(
                    422,
                    "SIMULATION_COMMAND_INVALID",
                    f"fast_forward max_picks must be in 1..{bound_cap}.",
                    stage="simulation",
                    details={"expected": f"1..{bound_cap}", "actual": max_picks},
                )

    def command(
        self,
        simulation_id: str,
        command: str,
        *,
        max_picks: int | None = None,
        idempotency_key: str | None = None,
        request_hash: str | None = None,
    ) -> dict[str, Any]:
        normalized = command.strip().lower() if isinstance(command, str) else command
        if not isinstance(normalized, str) or not normalized:
            raise ApiError(
                422,
                "SIMULATION_COMMAND_INVALID",
                "command is required.",
                stage="simulation",
            )
        # Optional command idempotency (same key+request returns same result).
        scope = f"simulation_command:{simulation_id}"
        if idempotency_key and request_hash:
            from weave_api.idempotency import lookup_idempotency

            with self.db.session() as check_session:
                hit = lookup_idempotency(check_session, scope, idempotency_key, request_hash)
                if hit is not None:
                    return copy.deepcopy(hit.response_json)

        lock = self._session_lock(simulation_id)
        with lock, self.db.session() as session_db:
            sim_session, row, effective = self._load_into(session_db, simulation_id)
            self._validate_command(normalized, sim_session, effective, max_picks)
            before_count = row.event_count
            existing_sequences = set(
                session_db.scalars(
                    select(SimulationEventRecord.sequence_number).where(
                        SimulationEventRecord.simulation_id == simulation_id
                    )
                ).all()
            )
            try:
                if normalized == "run":
                    emitted = sim_session.run()
                elif normalized == "step":
                    emitted = sim_session.step()
                elif normalized == "step_phase":
                    emitted = sim_session.step_phase()
                elif normalized == "start":
                    emitted = sim_session.start()
                elif normalized == "pause":
                    emitted = sim_session.pause()
                elif normalized == "resume":
                    emitted = sim_session.resume()
                elif normalized == "reset":
                    emitted = sim_session.reset()
                elif normalized == "stop":
                    emitted = sim_session.stop()
                elif normalized == "fast_forward":
                    emitted = sim_session.fast_forward(max_picks)
                else:  # pragma: no cover - validated above
                    raise ApiError(
                        422,
                        "SIMULATION_COMMAND_INVALID",
                        "Unsupported simulation command.",
                        stage="simulation",
                    )
            except SimulationCommandError as error:
                raise core_error_to_api_error(error, stage="simulation") from error
            except SimulationError as error:
                raise core_error_to_api_error(error, stage="simulation") from error
            except ApiError:
                raise
            except Exception as error:
                self.invalidate(simulation_id)
                raise ApiError(
                    500,
                    "SIMULATION_FAULT",
                    "Simulation command failed unexpectedly.",
                    stage="simulation",
                    details={"error_type": type(error).__name__},
                ) from error

            fault_emitted = any(
                getattr(event.event_type, "value", event.event_type) == "fault"
                for event in emitted
            )
            status = sim_session.status.value
            if fault_emitted:
                status = "failed"
            if normalized == "reset" and effective == "interrupted":
                self._status_overrides.pop(simulation_id, None)

            emitted_sequences = {
                event.sequence_number
                for event in emitted
                if isinstance(event.sequence_number, int)
            }
            if (
                self.settings.max_events_per_simulation > 0
                and len(existing_sequences) + len(emitted_sequences)
                > self.settings.max_events_per_simulation
            ):
                self.invalidate(simulation_id)
                raise ApiError(
                    409,
                    "EVENT_LIMIT_EXCEEDED",
                    "Simulation event retention limit exceeded.",
                    stage="simulation",
                    details={
                        "max_events_per_simulation": self.settings.max_events_per_simulation
                    },
                )
            added = self._add_event_rows(
                session_db, simulation_id, emitted, existing_sequences
            )
            snapshot = self._current_snapshot(sim_session)
            snapshot_obj = self._snapshot_artifact(session_db, snapshot)
            result = sim_session.result()
            if status == "completed" and not result.ok:
                status = "failed"
            terminal = status in _TERMINAL_STATUSES
            result_obj = None
            if terminal:
                result_doc = simulation_result_to_api_doc(result, include_events=False)
                result_obj = self.artifacts.put_json(
                    session_db,
                    result_doc,
                    artifact_type="simulation",
                    schema_version=result.schema_version,
                    source_id=simulation_id,
                )
            now = utcnow()
            row.status = status
            row.snapshot_object_hash = snapshot_obj.hash
            row.final_state_uri = snapshot_obj.uri
            row.latest_sequence = sim_session.state.last_sequence_number
            row.event_count = len(existing_sequences)
            row.final_matrix_hash = snapshot.fabric_matrix_hash
            row.command_log_json = [
                record.to_document() for record in sim_session.command_log
            ]
            row.updated_at = now
            if terminal:
                row.completed_at = row.completed_at or now
                row.simulation_hash = result.simulation_hash
                if result_obj is not None:
                    row.result_object_hash = result_obj.hash
                    row.result_uri = result_obj.uri
            if status == "failed":
                last_fault = next(
                    (
                        doc
                        for doc in added
                        if doc.get("event_type") == "fault"
                    ),
                    None,
                )
                row.error_json = {
                    "code": "SIMULATION_FAULT",
                    "message": (
                        last_fault.get("payload", {}).get("reason")
                        if isinstance(last_fault, Mapping)
                        and isinstance(last_fault.get("payload"), Mapping)
                        else "Simulation failed."
                    ),
                }
            else:
                row.error_json = None
            session_db.flush()
            event_docs = [_event_doc(event) for event in emitted]
            response = {
                "simulation_id": simulation_id,
                "command": normalized,
                "status": status,
                "ok": status == "completed" and result.ok,
                "matches": bool(result.matches),
                "events": event_docs,
                "state": sim_session.state.to_document(),
                "final_matrix": _event_rows_to_matrix(result.final_matrix),
                "expected_matrix": _event_rows_to_matrix(result.expected_matrix),
                "latest_sequence": row.latest_sequence,
                "sequence_number": row.latest_sequence,
                "event_count": row.event_count,
                "snapshot": snapshot.to_document(),
                "final_matrix_hash": row.final_matrix_hash,
                "simulation_hash": row.simulation_hash,
                "completed_at": iso_utc(row.completed_at),
                "added_events": len(added),
                "before_event_count": before_count,
            }
            if idempotency_key and request_hash:
                from weave_api.idempotency import save_idempotency

                save_idempotency(
                    session_db,
                    scope,
                    idempotency_key,
                    request_hash,
                    200,
                    response,
                    resource_id=simulation_id,
                )
            self._status_overrides[simulation_id] = status
            with contextlib.suppress(Exception):
                self._cached_rows[simulation_id] = self._row_meta(row)
            return response


def _event_rows_to_matrix(rows: Iterable[str]) -> list[list[int]]:
    return [[1 if ch == "1" else 0 for ch in row] for row in rows]


__all__ = ["SimulationManager"]
