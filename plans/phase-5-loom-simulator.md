# Phase 5 — Digital Loom Simulator

## 1. Objective

Implement the discrete-event, shaft-based dobby simulator that executes a verified
draft as legal loom state transitions, commits picks atomically, emits an ordered
event stream, supports pause/resume/step/reset/replay, and proves the final matrix
matches the intended draft.

Why: this is the execution proof of the vertical slice. A visually plausible
animation is not enough; the logical state machine, event history and final
topology must be deterministic and verifiable.

## 2. Prerequisites

- P4 complete: verified `DraftArtifact`, loom profile, reconstruction report.
- D-13 simulation granularity/session model confirmed/bounded.
- P3 rule interfaces for simulation-scope checks.
- Canonical event/state schemas and hash rules.
- No dependency on the SLM or 3D; in-memory persistence is acceptable for the
  vertical slice, with P8 adding durable storage.

## 3. Implementation tasks

### T5.1 — Define state and event models

**Modules:** `packages/simulator/state_machine`, `events`.

1. Implement `LoomState` per SRS §11.2 with clarified fields:
   - `simulation_id`, `phase`, `current_pick`, `shaft_positions`;
   - derived `current_shed` (from threading + shaft positions), not an independent
     contradictory list;
   - `weft_inserted` phase guard, `reed_position`, `fabric_length_picks`;
   - `execution_status` (`RUNNING|PAUSED|STOPPED|ERROR`; a fault sets `ERROR`;
     do not add a non-SRS `FAULTED` status).
2. Implement `SimulationEvent` per SRS §11.5:
   `event_id`, `simulation_id`, monotonic `sequence_number`, timestamp, type,
   `pick_index`, optional `operation` label, optional snapshot ref, bounded payload.
3. Define event types for phase/operation transitions, pick commit,
   pause/resume/step/reset, completion, fault, snapshot.
4. Define immutable snapshot references and final-state/matrix hash fields.
5. Version the state/event schemas.

### T5.2 — Implement the phase state machine

**Modules:** `packages/simulator/state_machine`.

Per pick, six logical operations: `SELECT_SHED → OPEN_SHED → INSERT_WEFT →
BEAT_UP → TAKE_UP → ADVANCE`. The persisted `LoomState.phase` uses the SRS §11.2
enum (`IDLE`, `SHEDDING`, `WEFT_INSERTION`, `BEAT_UP`, `TAKE_UP`, `COMPLETED`,
`FAULTED`); select/open both occur during `SHEDDING`. Events may carry the finer
operation label.

| Operation | LoomState.phase | Precondition | Postcondition |
|---|---|---|---|
| Select lift set | `SHEDDING` | Draft has next pick; not paused/faulted | Lift set/shaft targets known |
| Open shed | `SHEDDING` | Lift set selected | Shaft positions match lift set; shed formed |
| Insert weft | `WEFT_INSERTION` | Shed open | Pending weft recorded |
| Beat up | `BEAT_UP` | Weft inserted, derived row matches draft | Whole pick row committed to fabric matrix |
| Take up | `TAKE_UP` | Pick committed | Fabric position / `fabric_length_picks` advanced |
| Advance | `SHEDDING`/`COMPLETED` | Take-up complete | Pick index increments or completion |

1. Enforce legal transitions; reject invalid commands with a deterministic fault
   event (`phase = FAULTED`, `execution_status = ERROR`).
2. **No partial pick commit**: a pick row is committed only as a whole, at
   `BEAT_UP`. If a fault occurs before beat-up, the fabric matrix and committed
   row count remain unchanged. A fault after beat-up preserves the whole
   committed row but leaves the cycle incomplete; recovery completes the cycle or
   marks it interrupted, never rolls back silently or claims completion.
3. `current_shed` derived from `shaft_positions` + threading; assert consistency.
4. Empty/invalid lift sets must have been blocked by draft verification; if
   encountered, fault deterministically before any commit.
5. Completion only after all picks committed, take-up completed for the final
   pick, and postconditions hold.

### T5.3 — Implement pick execution and fabric commit

1. Consume one lift set per pick from the draft's canonical `lift_plan`.
2. Derive the row to commit from threading + lift set; compare with the draft's
   expected row (defense in depth).
3. At `BEAT_UP` (SRS §11.3), commit exactly one whole row to the fabric matrix
   after validating the derived row; if it mismatches, fault before appending.
4. At `TAKE_UP`, advance `fabric_length_picks`/fabric position; at `ADVANCE`,
   increment `current_pick` or mark completion. The row count may legitimately be
   one ahead of `fabric_length_picks` between beat-up and take-up.
5. Do not commit if any prior phase faulted or the row mismatches. Once committed
   at beat-up, do not roll back silently; a later fault leaves the whole row
   committed and the cycle incomplete, to be completed/recovered or marked
   interrupted.
6. Store committed rows in an efficient structure; expose a final matrix for
   comparison.
7. Handle empty/finished draft, reset, and bounded fast-forward.

### T5.4 — Implement commands and session lifecycle

**Modules:** `packages/simulator`, API-facing session manager later in P8.

1. Commands: start/run, pause, resume, step, reset, fast-forward, stop.
2. `step` = one complete pick (six operation events), per D-13; internal events still
   emitted. Optional phase-step is test-only.
3. `pause` at a safe phase boundary; `resume` continues; `reset` returns to initial
   state for the same draft/profile/options (record a reset event/new run per
   frozen semantics).
4. `fast-forward` bounded by configurable picks; preserve logical order; batch/
   coalesce events only if the contract allows.
5. Serialize commands per simulation session; concurrent commands must not
   interleave commits.
6. Session states: created/running/paused/completed/failed/stopped; persist or
   expose state snapshots.

### T5.5 — Implement event ordering, snapshots and replay

1. Emit events with strictly increasing sequence numbers (per simulation).
2. Persist/retain events per configuration; snapshot every N picks/events.
3. Replay from initial state + ordered commands/events or snapshot + suffix;
   produce the same logical state/final matrix.
4. Reconnect support: get snapshot after a known sequence and replay subsequent
   events; duplicates ignored by sequence.
5. Exclude timestamps/wall-clock from logical determinism; include simulator/draft/
   profile versions.
6. Add bounded event payloads; large matrices/snapshots are references.

### T5.6 — Implement completion/fault handling

1. Completion: all picks committed + postconditions + final matrix equals draft-
   expected matrix (SRS §11.8).
2. On mismatch: mark the run `FAILED`, with `phase = FAULTED` and
   `execution_status = ERROR`; report first mismatch coordinates/count; never
   claim success.
3. Faults: wrong-phase command, missing/invalid draft ref, corrupted hash, invalid
   lift/row, interrupted session. Preserve the last fully committed state; after
   beat-up, preserve the whole committed row and mark the cycle incomplete rather
   than rolling it back.
4. Fault injection (`Should`): disabled by default; inject invalid phase/missing
   treadle/shaft/corrupt ref without mutating canonical design.
5. Define restart/interruption behavior: reload persisted state/events or mark
   interrupted; replay from snapshot; no false completion.

### T5.7 — Integrate simulation-scope validation

1. Implement `VAL-SIM-001..003` using P3's framework:
   legal transitions, pick count/sequence consistency, final matrix equality.
2. Ensure validation consumes the simulator's state/event/final artifacts, not an
   animation state.
3. Produce an immutable final `ValidationReport(scope=simulation)`.

### T5.8 — Determinism and tests

1. Unit tests for each transition/command and illegal transitions.
2. Property: illegal transitions never commit a partial row (before beat-up no
   row; after beat-up only the whole row); final matrix matches; replay produces
   identical logical traces/hashes (excluding timestamps).
3. Golden execution traces for plain/twill; include a fault-injection case.
4. Performance: ≥100 picks step mode + accelerated; bounded event volume;
   NFR-PERF-05.
5. Integration: pattern → draft → simulation → final equality for the vertical
   slice.
6. Update `workflows.md`/`progress.md` with the frozen state tables/semantics.

## 4. Technical references

- SRS §3.2, §11, §12.2, §15.2, §17.3–17.5, §18.1 A6, Appendix A.
- `../docs/requirements.md` FR-SIM-001..006, DR-SIM-001..004, NFR-PERF-05,
  reliability.
- `../docs/decisions.md` D-13, Q-12.
- `../docs/workflows.md` §6 (simulation lifecycle).
- `../docs/validation-and-drafting.md` §7, §10.
- `../docs/testing.md` §3–6, §9, §12.
- `../docs/architecture.md` §6–7 (API/session boundary).

## 5. Deliverables

- Versioned `LoomState`/`SimulationEvent` schemas.
- Legal phase state machine with atomic pick commits.
- Commands: pause/resume/step/reset/fast-forward/stop.
- Ordered event stream, snapshots, deterministic replay, reconnect primitives.
- Completion/fault handling + final matrix comparison report.
- Simulation-scope validation rules/report.
- Golden execution traces and vertical-slice E2E proof.
- Updated docs/progress.

## 6. Dependencies and parallelism

- T5.1/T5.2 can start once P4 draft/state shapes are stable.
- T5.3 depends on T5.1/T5.2; T5.4 on T5.2/T5.3.
- T5.5/T5.6 depend on T5.3; T5.7 on P3 interfaces.
- T5.8 continuously; P7 sync and P8 persistence/WebSocket depend on T5.4–T5.6.
- The 3D animation can prototype independently but must not drive simulation state.

## 7. Testing and validation

- Legal cycle: each phase/precondition/postcondition; one pick commits one row.
- Illegal: command in wrong phase, step after completion, pause/resume races,
  missing/corrupt draft, invalid lift; no new row before beat-up; after beat-up
  only the whole committed row remains and the run is faulted.
- Completion: final matrix equals draft-expected; mismatch → FAILED.
- Replay: same versions/options → same logical sequence/final matrix/hash;
  snapshot+replay and full replay agree.
- Events: monotonic sequence, ordered, duplicate suppression, snapshot reference
  validity.
- Performance: ≥100 picks step mode; accelerated mode within configured bound.
- Integration: vertical slice from P2/P4 through final equality.

## 8. Completion criteria

- State machine enforces all legal transitions and rejects invalid ones without
  partial commits.
- Pick execution commits exactly the draft row; final matrix equality is proven.
- Pause/resume/step/reset/fast-forward work per frozen semantics.
- Events are ordered, bounded, replayable; snapshot/reconnect primitives exist.
- Deterministic replay test passes (excluding timestamps).
- Simulation validation report is produced; mismatch never completes successfully.
- P7 can synchronize to the event/state contract; P8 can persist/replay it.
- Performance target met; `progress.md` updated.

## 9. Challenges and mitigation

| Challenge | Risk | Mitigation |
|---|---|---|
| Step semantics ambiguity | Medium | D-13 pick-level step; internal phase events; test-only phase step. |
| Partial commit on fault | High | Commit whole rows only at beat-up; validate the derived row first; preserve the committed row after beat-up and mark the cycle incomplete; property test. |
| Event volume/latency | Medium | Snapshot interval, batching/coalescing, bounded payloads, retention config. |
| Multi-worker sessions | High | R1 single-worker/in-process; P8 documents constraint; DB-backed worker if needed. |
| Reconnect/replay correctness | High | Monotonic sequence, snapshots, duplicate suppression, replay tests. |
| Animation/state divergence | High | Backend authoritative; animations interpolate, never advance; state-sync tests. |
| Restart mid-run | Medium | Persisted state/events or explicit interrupted status; no false completion. |
| Fault injection mutating design | High | Separate test hook; immutable canonical artifacts; disabled by default. |
