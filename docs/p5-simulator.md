# P5 — Digital loom simulator evidence

Status: **Done** (implementation and tests complete locally; textile formulas and
golden traces remain provisional; DR-01..DR-10 domain review is Deferred (future
scope) per D-22 (owner, 2026-12-24), not a current-phase blocker). This page records the P5 state/event schemas, phase state machine,
commands/session lifecycle, snapshots/replay/reconnect, simulation-scope
validation, golden execution traces and measured performance. The normative
simulation lifecycle is [`workflows.md`](workflows.md) §6; implementation lives
in `packages/simulator` (`weave_simulator`), simulation rules in
`packages/validation/src/weave_validation/rules/simulation_checks.py`, and
golden traces in `tests/golden/p5-simulations.json`.

Last updated: 2026-12-19.

## 1. What is implemented

| Task | Deliverable | Location |
|---|---|---|
| T5.1 | Versioned immutable `LoomState` (derived `current_shed`, `weft_inserted`, `reed_position`, `fabric_length_picks`, `execution_status`, `next_operation`/`selected_lift_set`), `SimulationEvent` (deterministic `evt_` ID, canonical hash, bounded payload, optional timestamp excluded from logical identity), `LoomSnapshot` references, schema/simulator versions | `packages/simulator/src/weave_simulator/{enums,state,events,snapshot}.py`, `tests/simulator/test_sim_models.py` |
| T5.2 | Six-operation phase state machine (`SELECT_SHED → OPEN_SHED → INSERT_WEFT → BEAT_UP → TAKE_UP → ADVANCE`), exact phase enum, legal-transition preconditions, deterministic faults/`FAULTED`/`ERROR`, no partial pick commit, completion postconditions | `session.py`, `tests/simulator/test_sim_state_machine.py` |
| T5.3 | Pick execution from canonical `lift_plan`; derived row from threading + shaft positions compared to the draft-expected row (and provenance source rows validated at session creation); atomic whole-row commit only at `BEAT_UP`; take-up/advance/fabric hashes | `session.py`, state-machine tests |
| T5.4 | Commands `start`, `run`, `pause`, `resume`, `step` (one complete pick = six operation events), test-only `step_phase`, `reset`, `fast_forward` (bounded by configurable `max_picks`, default 100), `stop`; session statuses created/running/paused/completed/failed/stopped; per-session lock serializes commands | `session.py`, `options.py`, `tests/simulator/test_sim_commands.py` |
| T5.5 | Strictly increasing consecutive per-simulation sequence numbers; snapshots every `snapshot_interval` picks (default 50) plus initial/final/fault/reset snapshots; snapshot events with valid `snapshot_ref`; full command-log replay; snapshot + suffix replay; reconnect payload with sequence duplicate suppression; timestamps excluded from logical hashes | `session.py`, `snapshot.py`, `tests/simulator/test_sim_replay.py` |
| T5.6 | Completion only after all picks committed/taken up and final matrix equality; mismatch/fault marks `FAILED`/`FAULTED`/`ERROR` with first mismatch/count evidence; wrong-phase commands fault while preserving committed rows; fault injection (`Should`) disabled by default, never mutates drafts | `session.py`, `options.py`, state-machine tests |
| T5.7 | Concrete `VAL-SIM-001..003` rules through the P3 framework; separate `default_simulation_rules()` / `DEFAULT_SIMULATION_REGISTRY`; immutable hash-linked simulation-scope `ValidationReport`; invalid/faulty traces never claim valid | `packages/validation/src/weave_validation/rules/simulation_checks.py`, `tests/simulator/test_sim_validation_rules.py` |
| T5.8 | Golden execution traces for plain/twill plus a fault-injection case; property/invariant, negative, replay, CLI and 100-pick performance tests; vertical-slice integration; docs/progress updates | `tests/simulator/`, `tests/golden/p5-simulations.json`, `cli.py`, this page, [`workflows.md`](workflows.md), [`progress.md`](progress.md) |

`DEFAULT_REGISTRY` remains pattern-only (`rule_set_hash
86cd20a9113e1d8cc226f148c02e546c9564cc6f68a2ad382f232188cda04896`) and
`DEFAULT_DRAFT_REGISTRY` is unchanged
(`6f15846a53d00b8e05a1e4d90b7bf8c13372f7323c1450cb823f2ba140e1281f`), so all
P3/P4 golden report hashes remain unchanged.

## 2. State, event, snapshot and result schemas

All simulation schemas are versioned (`schema_version = "1.0"`,
`simulator_version = "0.1.0"`) and canonical JSON/immutable.

- **Enums:** `LoomPhase` (`idle`, `shedding`, `weft_insertion`, `beat_up`,
  `take_up`, `completed`, `faulted`); `ExecutionStatus` (`running`, `paused`,
  `stopped`, `error` — a fault uses `error`, never a non-SRS `faulted` status);
  `SimulationStatus` (`created`, `running`, `paused`, `completed`, `failed`,
  `stopped`); `Operation` (`select_shed`, `open_shed`, `insert_weft`, `beat_up`,
  `take_up`, `advance`); `EventType` (`start`, `phase_transition`,
  `pick_commit`, `pause`, `resume`, `step`, `reset`, `fast_forward`, `stop`,
  `completion`, `fault`, `snapshot`).
- **`LoomState`:** `simulation_id`, `draft_id`/`draft_hash`,
  `profile_id`/`profile_version`, 1-based `threading` snapshot and
  `shaft_positions` (booleans, one per shaft), `total_picks`, `phase`,
  `execution_status`, `current_pick`, `selected_lift_set`, `next_operation`,
  `weft_inserted`, `reed_position`, `fabric_length_picks`,
  `committed_row_count`, `fabric_matrix_hash`, `last_sequence_number`,
  `fault_reason`, schema/simulator versions. `current_shed` is **derived**
  (one boolean per warp end from threading + shaft positions) and emitted in
  `to_document()`; `from_document()` rejects a recorded `current_shed` that
  contradicts the derived value. `content_hash()` hashes the canonical state.
- **`SimulationEvent`:** `event_id` (`evt_` + 24 hex derived from the identity),
  `simulation_id`, monotonic `sequence_number` (`>= 1`), `event_type`,
  `pick_index`, optional `operation` label, bounded canonical `payload`
  (maximum 8,192 canonical bytes), optional `snapshot_ref`, optional
  `timestamp` metadata (excluded from identity/hash; default `null`). Operation
  events carry `phase_transition`/`pick_commit`/`completion` types plus their
  operation label; `completion` is the final `advance` operation. `from_document`,
  `verify`, `logical_document` and `content_hash` enforce/define canonical
  identity.
- **`LoomSnapshot`:** `snapshot_id` (`snp_` + 24 hex), `simulation_id`,
  `sequence_number` (equals `state.last_sequence_number`), `pick_index`,
  `command_index`, full `state`, `committed_rows`, `fabric_matrix_hash`,
  optional `created_at` metadata excluded from hash, schema/simulator versions.
  Validation requires committed rows to match `state.committed_row_count` and
  the fabric hash.
- **`SimulationResult`:** immutable final/current result containing simulation
  and artifact identity, status, options, `state`, ordered logical `events`,
  `final_matrix`, `expected_matrix`, both matrix hashes, `matches`,
  `simulation_hash` and the simulation-scope `ValidationReport`.
  `to_document()`/`canonical_json()`/`verify()`/`from_document()` roundtrip;
  the report's `artifact_hash` equals `simulation_hash`, and `ok` is true only
  for `COMPLETED` + matching matrix + valid report.
- **`SimulatorOptions`:** `max_picks = 100` bounds a single `fast_forward` call
  (validation errors are structured, never partial commands);
  `snapshot_interval = 50`; `fault_injection = null` by default. Fault injection
  accepts a kind (`invalid_phase`, `missing_shaft`, `missing_treadle`,
  `corrupt_ref`, `row_mismatch`), optional `at_pick` and optional
  `at_operation`; it is a test hook that never mutates the canonical draft.

## 3. Phase state machine, commit and commands

Per pick, the six logical operations map to persisted phases:

| Operation | Event type | Pre-phase | Post-phase | Effect |
|---|---|---|---|---|
| `select_shed` | `phase_transition` | `idle`/`shedding` (pick boundary) | `shedding` | Next lift set selected; empty/invalid lift faults before commit |
| `open_shed` | `phase_transition` | `shedding` | `shedding` | `shaft_positions` set from lift set; `current_shed` derived |
| `insert_weft` | `phase_transition` | `shedding` | `weft_insertion` | `weft_inserted = true` |
| `beat_up` | `pick_commit` | `weft_insertion` | `beat_up` | Derived row checked against draft-expected row; whole row appended atomically; `fabric_matrix_hash` updated; `reed_position` incremented when `reed.beat_up_enabled` is true |
| `take_up` | `phase_transition` | `beat_up` | `take_up` | `fabric_length_picks += 1` (may lag committed rows between beat-up and take-up) |
| `advance` | `phase_transition` or `completion` (final pick) | `take_up` | `shedding` or `completed` | `current_pick += 1`; final pick verifies all postconditions and final matrix equality before `COMPLETED` |

- `step()` executes one complete pick from a pick boundary (six operation
  events); from a test-only mid-cycle `step_phase()` position it completes the
  remaining operations of that pick. `step_phase()` emits one operation event
  and is testing-only. Interval snapshots add a `snapshot` event after the
  relevant pick.
- Rows are committed only at `BEAT_UP`, after validation. Faults before beat-up
  leave the committed matrix unchanged; faults at/after beat-up keep the whole
  committed row(s) and leave the cycle incomplete (`committed_row_count` may be
  one ahead of `fabric_length_picks`), never rolling back silently. A fault sets
  `phase = faulted`, `execution_status = error`, run status `failed`, and emits a
  `fault` event; reset is required for a fresh run.
- **Commands:** `start` (created → running, `start` event; idempotent while
  running), `run` (complete all remaining picks), `step` (one pick), `pause`
  (running at pick boundary → paused), `resume` (paused → running), `stop`
  (created/running/paused at boundary → stopped), `reset` (returns to initial
  state for the same draft/profile/options while retaining event history and
  recording a `reset` event), `fast_forward(max_picks=None)` (bounded by
  `1..options.max_picks`; emits a `fast_forward` command event plus logical
  operation events). Invalid commands (wrong status/phase, step/run after
  completion, pause while paused, etc.) emit a deterministic `fault` event and
  never add a partial row. Each session serializes commands with a re-entrant
  lock (single-process R1, D-13).

## 4. Events, snapshots, replay and reconnect

- Events have consecutive per-simulation sequence numbers starting at 1.
  Operation events always occur in the six-operation order for each pick;
  command/snapshot/fault events are ordered in the same monotonic sequence.
- Interval snapshots are created every `snapshot_interval` completed picks
  (default 50); the snapshot event itself carries `snapshot_ref` and a payload
  `{snapshot_id, snapshot_hash, committed_row_count}`. Initial, reset, fault and
  final snapshots are also retained without extra state-changing rolls; every
  snapshot verifies `state.last_sequence_number == sequence_number`, committed
  rows/fabric hash and derived `current_shed`.
- **Deterministic replay:** `session.replay()` creates a fresh session with the
  same draft/options/simulation_id and re-executes the recorded logical
  `command_log`, reproducing identical logical event/`snapshot` documents, state,
  matrices, simulation hash and verification report. `SimulationSession.from_snapshot(draft, snapshot, options)`
  restores a snapshot and replays suffix commands (preserving sequence and
  snapshot command indices), reproducing identical final state/matrix/fabric
  hashes and suffix events.
- **Reconnect:** `events_after(after_sequence)` returns sorted unique events
  after the sequence; `get_snapshot(after_sequence)` returns the latest snapshot
  at or before the requested sequence; `reconnect(after_sequence)` returns a
  `ReconnectBundle` with that snapshot, retained events after the snapshot and
  `new_events` filtered/deduplicated after `after_sequence`. Timestamps are
  optional metadata excluded from logical identity/hash; versions and draft/
  profile hashes are included in the result identity.
- Event payloads are canonical and bounded; large fabric/snapshot data stays in
  state/snapshots rather than event payloads.

## 5. Simulation-scope validation (`VAL-SIM-001..003`)

Implemented in `packages/validation/src/weave_validation/rules/simulation_checks.py`
and exposed as `default_simulation_rules()` / `DEFAULT_SIMULATION_REGISTRY`
(rule-set hash
`49ca8b46a7beb4ac1d9c90f62d462a1d1a19b39b5d31b7be7c6742c45b2219c4`). The
frozen P3 `simulation` contracts remain the authority; `DEFAULT_REGISTRY` stays
pattern-only and validating simulation scope with it remains `inconclusive`.

- `VAL-SIM-001` (legal phase transitions): validates known event types/
  operations, exact operation ordering, legal from/to phase transitions and
  payload phase consistency, rejects operations after completion or fault
  without reset, and reports any `fault` event as an error. Handles `reset`
  restarts.
- `VAL-SIM-002` (pick count/sequence consistency): validates consecutive
  duplicate-free positive sequence numbers starting at 1, consistent
  `simulation_id`, operation/pick-index sequence, complete six-operation cycles
  and completed pick count versus `draft.lift_plan` (handles `reset` restarts).
- `VAL-SIM-003` (final matrix equality): parses `simulation.final_matrix`
  (binary row strings or 0/1 cell rows), checks shape and compares cell-by-cell
  with the expected source matrix; findings record bounded coordinates,
  `total_occurrences`/`mismatch_count`, `omitted_coordinates` and
  `first_mismatch`.

All rules are defensive: missing/malformed simulation payloads, events, draft
lift plans or final matrices return error findings, never rule exceptions.
`SimulationResult.verification` is an immutable `ValidationReport` with
`scope = "simulation"` and `artifact_hash = simulation_hash`; a valid report is
required for `result.ok`, and any fault/failure makes the report invalid.

## 6. Golden execution traces

`tests/golden/p5-simulations.json` contains `provisional: true`,
`domain-review-pending` provenance and expected full logical traces (event
documents, final state, matrices/hashes, simulation hash, verification report
summary/hashes/findings and snapshot references). `tests/simulator/test_sim_golden.py`
rebuilds patterns/drafts, runs the simulator and compares every expected field,
including reloading the verification report and simulation result.

| Case | Status | Events | `simulation_hash` | `report_hash` |
|---|---|---|---|---|
| `plain-2x2-full-run` | completed / valid | 12 | `4495374184faf4cf38e6230a2eeafc56db301a3fd7a81f59dd3eea6de0fe1c6f` | `84fd30f81cc2f4d8227c133b851aa6dbc41732d9f39a3e647a0dd04dc2bbf754` |
| `twill-2-2-4x4-full-run` | completed / valid | 24 | `5a3068c78639a3948f8f96881e0cfeb6c52434a0a3d7e6773ff651d5067cdcc9` | `44d395af4218ff4ff8d4b740befc5e1f47791c990d9b8283e1728ea8d67352ed` |
| `twill-2-2-4x4-fault-after-beat-up` | failed / invalid | 11 | `afa569d270b86e38c4797e2d75726471c99c6547ffd798296a103dfff3028fa5` | `2e4cf8e24cbf7ca5c27b8d51def9e9cba0085496925d2a96215a76804bfeeac0` |

The fault case injects `invalid_phase` at pick 1 `TAKE_UP` after beat-up:
committed rows = 2, `fabric_length_picks = 1`, phase `faulted`/status `error`,
run failed, and `VAL-SIM-001..003` fire; the whole committed row is preserved
and no false completion is claimed.

## 7. Test evidence and performance (NFR-PERF-05)

Last full local run: **727 passed** (47 in `tests/simulator`, including 4 P5
golden tests; the 680 existing P0–P4 tests are unchanged); Ruff clean; strict
mypy clean across all seven package source trees; docs validation passes.

- `test_sim_models.py`: event identity/payload bounds/timestamp exclusion/tamper,
  state derived `current_shed` and validation, snapshot roundtrip/tamper,
  options/fault injection parsing.
- `test_sim_state_machine.py`: initial state, per-phase pre/postconditions,
  six-operation step, commit only at beat-up, illegal commands/step after
  completion preserving rows, fault injection before/after beat-up (no partial
  rows), empty-lift fault, reed beat-up flag, completion defense against a
  corrupted committed matrix, corrupt provenance rejection, direct/treadle
  drafts simulating equally.
- `test_sim_commands.py`: start/pause/resume/stop/run/reset semantics, reset
  history retention/recovery and valid subsequent simulation, bounded
  fast-forward, repeated run fault, concurrent command serialization.
- `test_sim_replay.py`: deterministic results/reports, full command-log replay
  equality, snapshot + suffix command replay, reconnect snapshot/event replay and
  duplicate suppression, snapshot interval/refs and snapshot shape validation.
- `test_sim_validation_rules.py`: rule metadata/separate registry, valid
  simulation report, all `VAL-SIM-001..003` positive/negative cases including
  bounded mismatches and malformed contexts without rule exceptions.
- `test_sim_integration.py`: all golden DSL files compile → pattern → validate →
  draft → simulate → final matrix equality; direct/treadle equivalence; fault
  never claims completion.
- `test_sim_cli.py`: `weave-simulate` `.weave` source, `--pattern-json`,
  `--draft-json`, `--out`, fault failure and structured/exit-code errors.
- `test_sim_performance.py`: 100-pick step mode and accelerated mode event
  count/latency bounds.

Performance environment: Windows 11 Home Single Language (version 10.0.26300,
build 26300), Intel Core i5-11320H @ 3.20 GHz (4 cores / 8 logical), 7.8 GB
RAM, CPU-only execution, Python 3.12.1. Workload: 2/2 twill generated region
100×100 (100 picks, 4 shafts), `snapshot_interval = 20`, 1 warm-up followed by
5 measured runs.

| Mode | Min | Median | p95 | Max | Events | Result |
|---|---|---|---|---|---|---|
| Step mode (100 × `step()`) | 0.0667 s | 0.0673 s | 0.0681 s | 0.0681 s | 605 (600 ops + 5 snapshots) | completed/valid; 6 snapshots; canonical result JSON 326,265 bytes |
| Accelerated (`fast_forward(100)`) | 0.0660 s | 0.0664 s | 0.0683 s | 0.0683 s | 606 (command + 600 ops + 5 snapshots) | completed/valid; canonical result JSON 326,566 bytes |

NFR-PERF-05 requires ≥100 picks in step mode plus configurable accelerated mode;
both complete in well under a second on the reference CPU with bounded event
payloads and ordered events.

## 8. Limitations and follow-ups

- **Textile domain review Deferred (future scope).** Simulation consumes the
  frozen D-11 structure matrices/drafts and executes the confirmed D-05 draft
  model; they remain provisional and are not claimed as domain-validated.
  Expert review of the textile conventions (`domain-review-checklist.md`
  DR-01..DR-10) is Deferred (future scope) per D-22 (owner, 2026-12-24) and is
  not a current-phase blocker.
- **Single-process in-memory sessions (D-13).** R1 owns simulation sessions in
  one API process; durable event/snapshot retention (100 runs/30 days) and
  multi-worker session coordination are P8 work. P5 provides deterministic
  logical command/event replay, snapshot restoration and reconnect primitives.
- **Pause/phase-step boundaries.** Public `step` is pick-level; `pause` applies
  at pick boundaries and `step_phase` is testing-only (D-13). External event
  streaming/UI synchronization is delivered in P7 (commits `8e8baeb`/`4aa04b9`);
  durable persistence is delivered in P8 (commit `9c11555`).
- **Fault injection** is a `Should` test-only hook, disabled by default, and
  never mutates canonical design artifacts.
- **Frontend.** P7 visualization (commits `8e8baeb`/`4aa04b9`), P8 integration (commit `9c11555`) and P9 hardening/acceptance are Done for the local release candidate `0.1.0` (`v0.1.0-rc1` after commit; P7 browser build/9 Vitest/5 Playwright E2E pass; PostgreSQL/Docker runtime not executed); P5 adds no web UI changes.

Reproduce the checks from the repository root:

```bash
uv run pytest tests/simulator -q
uv run pytest tests/simulator/test_sim_golden.py -q
uv run pytest -q
uv run ruff check .
uv run mypy packages/domain/src packages/dsl/src packages/compiler/src packages/patterns/src packages/validation/src packages/drafts/src packages/simulator/src
uv run python scripts/check_docs.py
```
