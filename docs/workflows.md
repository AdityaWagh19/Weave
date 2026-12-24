# WEAVE — Workflows and Runtime Behaviour

Status: R1 runtime design. Covers the end-to-end pipeline, stage contracts,
API/event flows, simulation lifecycle and error handling. Architecture details are
in `architecture.md`; algorithm details are in the domain/language/validation
documents. The simulator state machine follows D-13.

## 1. End-to-end pipeline

```mermaid
flowchart LR
  P[Prompt] --> N[Normalize + interpret]
  N --> C{Clarification /<br/>assumptions needed?}
  C -->|yes| Q[Return questions /<br/>review assumptions]
  Q --> C
  C -->|no| DS[Validated DesignSpec]
  DS --> G[Generate DSL]
  G --> PARSE[Parse + AST]
  PARSE --> SEM[Semantic analysis]
  SEM --> IR[Canonical WeaveIR]
  IR --> PAT[Pattern generation]
  PAT --> V1[Pattern validation]
  V1 -->|invalid| REP[Findings / optional correction]
  REP --> PAT
  V1 -->|valid| DRF[Draft generation]
  DRF --> V2[Draft + loom validation]
  V2 -->|invalid| REP2[Capability/draft findings]
  V2 -->|valid| SIM[Simulation]
  SIM --> V3[Final topology check]
  V3 --> OUT[2D/3D views + exports]
```

The pipeline is **stage-gated**. A stage consumes the previous validated artifact,
writes its own immutable artifact, and returns explicit success/failure/
inconclusive. No stage silently repairs an upstream artifact except a bounded,
explicit repair loop with provenance.

### Stage contracts

| Stage | Input | Output | Failure mode |
|---|---|---|---|
| Interpret | Prompt, supported vocabulary, schema | DesignSpec + assumptions + clarifications | `NLP_*` error or clarification request |
| Generate DSL | Validated DesignSpec | DSL source + generation metadata | `DSL_GENERATION_*`; repair bounded |
| Parse | DSL source | AST + syntax diagnostics | `DSL_SYNTAX_*` |
| Semantic | AST + registries | Semantic model + diagnostics | `DSL_SEMANTIC_*`, `DSL_CONFLICT_*` |
| Compile | Semantic model | `WeaveIR` + hash | `COMPILER_*` |
| Pattern | IR + registry | `PatternArtifact` | `PATTERN_*` (unsupported params/repeat) |
| Pattern validation | IR + pattern + constraints | `ValidationReport(scope=pattern)` | `invalid`/`inconclusive` |
| Draft | Pattern + LoomProfile | `DraftArtifact` | `DRAFT_*`, `CAPABILITY_*` |
| Draft validation | Pattern + draft + profile | `ValidationReport(scope=draft)` | `invalid`/`capability` |
| Simulate | Draft + profile + options | `SimulationRun`, events, final matrix | `SIM_*`, `FAULTED` |
| Final check | Simulated matrix + draft expected | `ValidationReport(scope=simulation)` | `SIM_MISMATCH` |
| Render/export | Accepted artifacts | Views/files | `RENDER_*`/`EXPORT_*` |

## 2. Natural-language interpretation workflow

1. Normalize prompt (whitespace, Unicode, length limit, no logging of sensitive
   content by default).
2. Extract textile terminology/intent/slots into a candidate DesignSpec.
3. Validate against the DesignSpec JSON Schema; reject invalid output.
4. Detect missing required fields, ambiguity and contradictions. Do not invent a
   repeat size without an explicit supported default.
5. Mark every value as `explicit`, `inferred` or `defaulted`; record rationale.
6. Return either a validated DesignSpec or clarification questions. A user-approved
   assumption is recorded in provenance.
7. Only then allow DSL generation/compilation. The validated DesignSpec is emitted
   by the deterministic DSL emitter (guaranteed path); model-authored DSL, when
   enabled, passes the same parser/semantic/capability gates.

Two-stage model contract (SRS §6.3): extraction and DSL generation may be separate
calls or one call returning both objects, but both must independently pass schema
and semantic validation. The normalized DesignSpec is the authoritative record of
interpreted intent. The deterministic emitter does not bypass validation; it is a
trusted producer of DSL from an already validated spec.

Bounded repair: if generated DSL fails parse/semantic checks, at most `N` repair
attempts (default 1–2) with the diagnostics; then return a controlled failure.
Never loop indefinitely and never bypass the parser.


P6 language-layer implementation notes (T6.1-T6.9):
`packages/language` provides versioned `DesignSpec` (provenance
`explicit|inferred|defaulted`, clarification/unsupported/assumption records and
defaults derived only from frozen D-11 rules), `BaselineAdapter`, canonical
`emit_dsl`, the shared model prompt/target contract, and `LanguageGateway` with
bounded timeout/repair/provider-retry, concurrency/rate limits, strict candidate
validation, deterministic emitter default, optional gated model-authored DSL,
`ModelRunProvenance` and user-approved assumption provenance. Prompts/raw output
are not logged by default (hashes recorded); adapters have no tools/filesystem/
shell/database/simulator access and local HF/PEFT inference sits behind
`ml/inference/local_hf_adapter.py`. The grouped dataset pipeline, local-first
0.5B LoRA training, frozen evaluation harness and honest human-data/A1 gate
status (Deferred (future scope) per D-22, 2026-12-24; A1 acceptance not
claimed/passed) are recorded in
[`p6-dataset-and-evaluation.md`](p6-dataset-and-evaluation.md),
[`p6-model-card.md`](p6-model-card.md) and
[`p6-operations-privacy.md`](p6-operations-privacy.md). D-20 optional
cloud-assisted synthetic/curriculum training has delivered Colab
tooling/runbook/configs and dry-run verification (existing tooling/fallback);
the dated **D-20 amendment (owner, 2026-12-24)** adds Kaggle Notebooks T4 x2
(approx. 30 GPU-h/week, 12h sessions) for long synthetic-only runs alongside
Colab under the same guardrails (never human data/secrets/API keys/Kaggle or
OAuth tokens; Kaggle credentials/API keys outside repo; private datasets/kernels
with manifest/hash verification; LoRA/QLoRA only; local inference first-class;
deterministic core offline; D-09 thresholds unchanged; 7B+ separate owner
decision). Real Colab T4 v1 smokes and
clean 0.5B/1.5B v2 triage diagnostics completed via the isolated native-Windows
Colab CLI. D-21 delivered `p6-creative-v2` (17,355 records),
`p6-creative-independent-v1` (680 diagnostic prompts), smoke/full configs, a
local 100-step pipeline smoke (underfit, not quality/A1 evidence) and split
train/eval with resumable evaluation. 1.5B was selected triage winner on quality;
its full training (`fd3e838`) and evaluation (`6adc4a0`) completed as synthetic
diagnostics only (`acceptance_eligible_human_heldout=false`,
`a1_acceptance_status=fail`): validation passed all quality checks except
latency p95 39.137 s; independent failed exact_match 0.3882 and latency p95
61.875 s. Both 0.5B and 1.5B fail the quality gates, so 3B fallback training
started 2026-12-24 and was cleanly paused at the synced step-200 checkpoint
(`ml/out/colab/p6-creative-qwen3b-qlora-v2/synced/checkpoints/step-200`,
preserved; resumable; no 3B result yet; paused pending owner stop/go, no owner
decision made now) to free the T4 for the owner-directed
Groq/Gemini front-end diagnostic experiment (two 60-case Groq smokes recorded;
full 1080-case Gemini normalization artifact completed; Kaggle 2x T4 smoke
passed; full Kaggle Gemini evaluation completed: final validation schema 0.8919
/ exact 0.8108 / E2E 0.8799 / creative 246/293 / unsupported 0/27 /
clarification 0.9070 / emitter 1.0 / p95 49.577 s; final independent schema
0.9145 / exact 0.5411 / E2E 0.8487 / creative 427/680 / unsupported 0/28 /
clarification 0.4878 / emitter 1.0 / p95 58.48 s; both
`quality_thresholds_met=false`, `a1_acceptance_status=fail`, failing D-09 gates
and 85-90% target; **Official hybrid evaluation COMPLETED** (`adityawagh1904/weave-p6-hybrid-frontend-eval`, elapsed 16468.98 s / ~4h35m, 2x Tesla T4, both validation 400 and independent 680 jobs rc=0; reports/provenance recorded): final validation schema 0.9189 / exact 0.8468 / E2E 0.9129 / creative 248/293 / clarification 0.95 / p95 48.465 s; final independent schema 0.9145 / exact 0.5411 / E2E 0.8487 / creative 427/680 / clarification 0.4878 / p95 56.269 s; both `quality_thresholds_met=false`, `a1_acceptance_status=fail` (fails D-09 gates and 85-90% target; hybrid validation below baseline, independent accuracy identical to full Gemini; no active Kaggle runs remain)); synthetic diagnostic only, not acceptance
evidence; no threshold/acceptance changes).
Tooling milestones
`2d984eb` (chunked resume upload), `2039ddd` (chunked adapter upload for eval)
and `15128f9` (eval sync Windows lock resilience) are committed. The full local
suite passes (893 passed, 2026-12-24); Ruff, strict mypy (80 source files) and
docs checks are clean; `apps/web` was not changed in this update and no new
pnpm build is claimed.

## 3. Compilation workflow

```text
source → tokens → AST → semantic model → IR
```

- Parse errors stop before semantic analysis; the first lexical/syntax error is reported with a source span (documented single-error v1.0 parser scope; see [`p1-compiler-ir.md`](p1-compiler-ir.md) §7).
- Semantic errors stop before IR creation.
- Warning-only programs may compile; warnings are attached to the IR/report.
- IR is immutable and content-addressed; the generated matrix is not part of it
  (D-04).
- A compile failure never creates a draft or simulation.

## 4. Pattern and validation workflow

1. Resolve the generator from the structure registry by family/variant.
2. Validate parameters/repeat against the generator schema; reject incompatible
   requests rather than resizing (D-03).
3. Generate base matrix, apply ordered transformations, compute
   declared/fundamental repeat metadata, warnings and provenance.
4. Persist `PatternArtifact` and hash.
5. Run pattern-scope validation rules (matrix, repeat, float, symmetry, known
   constraint conflicts).
6. If invalid, return findings with coordinates. Correction is deferred in R1
   (D-15); the API does not mutate the design. A caller may submit a revised
   design, which is compiled and validated as a new artifact.
7. If valid or warning-only, proceed to draft.

## 5. Draft workflow

1. Resolve the loom profile (explicit or deterministic auto-selection).
2. Validate pattern/profile compatibility.
3. Group warp ends by column signature; assign shafts deterministically.
4. Derive lift plan for every pick.
5. If required/supported, derive tie-up and treadling from distinct lift sets.
6. Build `DraftArtifact` with provenance/hash.
7. Reconstruct the matrix from threading + lift plan (and tie-up/treadling if
   used); compare cell-by-cell with the source.
8. Check shaft/treadle/heddle/reed/max-pick limits.
9. Any mismatch or capability failure blocks simulation.

## 6. Simulation lifecycle

### 6.1 Session creation

`POST /api/v1/simulations` with `draft_id`, `profile_id`, options:

```json
{
  "draft_id": "...",
  "loom_profile_id": "...",
  "mode": "step",
  "options": {"max_picks": 100, "snapshot_interval": 20, "fault_injection": false}
}
```

The server verifies the draft hash, profile version and prior validation reports;
returns `simulation_id`, initial `LoomState`, and the event stream endpoint.
A simulation is bound to the exact draft/profile versions (SRS §13.3).

### 6.2 Phases and transitions

Per pick, six ordered logical operations (D-13). The persisted `LoomState.phase`
uses the SRS §11.2 enum; the first two operations both occur during `SHEDDING`.

| # | Operation | LoomState.phase | Precondition | Postcondition |
|---|---|---|---|---|
| 1 | `SELECT_SHED` | `SHEDDING` | Draft has a next pick; not paused/faulted | Lift set selected; shaft targets known |
| 2 | `OPEN_SHED` | `SHEDDING` | Lift set selected | Shaft positions match lift set; shed formed |
| 3 | `INSERT_WEFT` | `WEFT_INSERTION` | Shed open | Pending weft for this pick recorded |
| 4 | `BEAT_UP` | `BEAT_UP` | Weft inserted | Whole pick row committed to the fabric matrix |
| 5 | `TAKE_UP` | `TAKE_UP` | Pick committed | Fabric position / `fabric_length_picks` advanced |
| 6 | `ADVANCE` | `SHEDDING` / `COMPLETED` | Take-up complete | Pick index incremented or run completed |

Rules:

- The commit point is `BEAT_UP`, per SRS §11.3. The committed row is written
  atomically (all ends for that pick); there is no partially written row.
- Illegal transitions before `BEAT_UP` produce a deterministic fault event and no
  new row (**no partial pick commit**, FR-SIM-004). The last fully committed
  fabric state is preserved.
- A fault after `BEAT_UP` (take-up/advance) preserves the already committed whole
  row but leaves the pick cycle incomplete. Recovery either completes the cycle
  from the persisted phase or marks the run interrupted; it never rolls back a
  committed row silently and never claims completion.
- `fabric_length_picks` advances at `TAKE_UP` (cloth movement), so it may lag the
  committed row count between beat-up and take-up. Completion requires both the
  full committed matrix and a completed take-up/advance cycle.
- `LoomState.phase = FAULTED` and `execution_status = ERROR` on a fault; the
  simulation run is `FAILED`. The SRS's `execution_status` enum does not gain a
  separate `FAULTED` value.
- `weft_inserted` is a phase guard; the committed fabric matrix is the authority.
- `current_shed` is derived from shaft positions + threading; do not store an
  independent contradictory list.
- `reset` returns to the initial state for the same draft/profile/options; it does
  not delete the run's event history (a new run or a reset event is recorded).
- `pause` takes effect at a safe phase boundary; `resume` continues. `step`
  advances one complete pick (six operation events). Phase-level stepping is
  optional and test-only.
- `fast-forward` advances up to a configured pick bound, emitting batched or
  coalesced events while preserving logical order.

### 6.3 Completion

A run is `COMPLETED` only when:

- all required picks are committed;
- all postconditions hold;
- the reconstructed final matrix equals the draft-expected matrix.

A mismatch marks the run `FAILED`, with `phase = FAULTED`/`execution_status =
ERROR`, not completed. The final state, matrix hash and comparison report are
persisted.

### 6.4 Deterministic replay

Given the same draft, profile, simulator version, options and initial state, the
ordered logical transitions and final matrix must be identical. Timestamps and
animation timing are excluded from logical determinism. Replay can use the event
log or a snapshot + subsequent commands/events.

### 6.5 Fault handling

| Fault | Response |
|---|---|
| Command in wrong phase | Reject command, emit `FAULT` event, state unchanged |
| Missing/invalid draft reference | Reject session creation or fault before first pick |
| Missing shaft/treadle in draft | Draft validation should have blocked; if reached, fault |
| Corrupted artifact/hash mismatch | Refuse to load/run; integrity error |
| Simulation mismatch at completion | `FAILED` with first mismatch coordinates/count |
| Process restart | Reload persisted state/events; if in-memory session lost, mark interrupted and allow replay from snapshot; do not claim completion |

Fault injection is `Should`, disabled by default, and must never mutate the
canonical design artifact (SRS §11.7).


### 6.6 P5 implementation notes

Implemented in `packages/simulator` (`weave_simulator`); evidence page
[`p5-simulator.md`](p5-simulator.md).

- Schema versions: state/event/snapshot/result `1.0`, simulator version
  `0.1.0`. `LoomState` adds internal `next_operation`/`selected_lift_set` for
  phase stepping and persists `current_shed` only as a validated derived value.
  `SimulationEvent` IDs are deterministic (`evt_` + hash prefix), payloads are
  bounded to 8,192 canonical bytes, and optional timestamps are excluded from
  logical identity/hashing.
- Per pick, `SELECT_SHED`/`OPEN_SHED`/`INSERT_WEFT`/`TAKE_UP`/`ADVANCE` emit
  `phase_transition` events; `BEAT_UP` emits a `pick_commit` event carrying the
  committed row/count/hash; the final `ADVANCE` emits a `completion` event.
  `step()` emits the six operation events from a pick boundary (plus a
  `snapshot` event when the interval is reached); `step_phase()` is
  testing-only. Commands `start`, `pause`, `resume`, `stop`, `reset`,
  `fast_forward` and faults emit their corresponding event types.
- `reset` records a `reset` event, retains prior event history, and resets
  logical state/rows for the same draft/profile/options. Commands are
  serialized by a per-session lock (single-process R1, D-13). Invalid commands
  in the wrong status/phase emit a deterministic `fault` event, set
  `phase = faulted`/`execution_status = error`/run status `failed`, preserve
  committed rows and never add a partial row.
- Snapshots are created initially, every `snapshot_interval` completed picks
  (default 50), and at reset/fault/completion. Each snapshot validates state
  sequence, committed rows and fabric hash; interval snapshot events reference
  their snapshot ID/hash. `events_after` returns sorted unique events after a
  sequence; `get_snapshot(after_sequence)` returns the latest snapshot at or
  before it; `reconnect` returns snapshot + retained events + deduplicated
  `new_events`. `session.replay()` re-executes the command log from initial
  state; `SimulationSession.from_snapshot()` restores a snapshot and replays
  suffix commands to the same logical final state/matrix hashes.
- `SimulatorOptions(max_picks=100, snapshot_interval=50, fault_injection=None)`:
  `max_picks` bounds a single `fast_forward` call (larger/invalid bounds raise
  a structured config error without side effects); fault injection kinds are
  `invalid_phase`, `missing_shaft`, `missing_treadle`, `corrupt_ref`,
  `row_mismatch`, disabled by default and never mutating the draft. Empty lift
  sets fault at `SELECT_SHED` before any commit; corrupted draft provenance
  rows are rejected at session creation.
- Completion requires all picks committed and taken up, postconditions, and
  final matrix equality; a mismatch (including the defense-in-depth completion
  check) marks the run failed with first-mismatch/count evidence, never
  completed.
- `VAL-SIM-001..003` are implemented in
  `weave_validation.rules.simulation_checks` with a separate
  `DEFAULT_SIMULATION_REGISTRY` (rule-set hash
  `49ca8b46a7beb4ac1d9c90f62d462a1d1a19b39b5d31b7be7c6742c45b2219c4`);
  `DEFAULT_REGISTRY` remains pattern-only. `SimulationResult.verification` is
  an immutable `scope = "simulation"` report linked to `simulation_hash`; faults
  and mismatches are invalid, and only completed/matching/valid results report
  `ok = true`.

## 7. API workflow

The SRS's endpoint list (§14.2) is illustrative and incomplete. R1 endpoint
surface (prefix `/api/v1`):

| Method | Endpoint | Purpose |
|---|---|---|
| POST | `/designs` | Create design/project container |
| GET | `/designs/{id}` | Design metadata/current version |
| POST | `/designs/{id}/requests` | Submit NL prompt / create DesignRequest |
| POST | `/nlp/interpret` | Interpret prompt → DesignSpec + clarifications |
| POST | `/dsl/generate` | Generate DSL from validated DesignSpec |
| POST | `/compiler/compile` | Compile DSL → IR + diagnostics |
| POST | `/patterns/generate` | Generate pattern from IR |
| POST | `/validate` | Run configured validators on an artifact |
| POST | `/drafts/generate` | Generate draft from pattern + profile |
| POST | `/simulations` | Create simulation run |
| POST | `/simulations/{id}/commands` | pause/resume/step/reset/fast-forward |
| GET | `/simulations/{id}/state` | Current LoomState |
| GET | `/simulations/{id}/events?after={seq}` | Event history / replay |
| GET | `/designs/{id}/artifacts` | List artifacts/versions |
| GET | `/artifacts/{hash}` | Download artifact |
| GET | `/designs/{id}/export?format=...` | Export bundle/files |
| GET | `/health`, `/ready` | Liveness/readiness |

Conventions (SRS §14.1):

- Versioned routes; JSON; correlation ID in every response.
- Structured error envelope (see `architecture.md` §6.1); no stack traces.
- Schema/size validation; bounded arrays/matrices/strings.
- Long-running operations return `202` + operation ID + status endpoint. The
  operation object records stage, progress, result reference or error.
- Idempotency keys are optional but recommended for create/compile/simulate
  retries; do not duplicate artifacts on retry.

### Error mapping

| HTTP | Code family | Example |
|---|---|---|
| 400 | `REQUEST_*` | Malformed JSON, missing field |
| 404 | `NOT_FOUND` | Unknown design/artifact/simulation |
| 409 | `STATE_CONFLICT` | Command illegal for current phase |
| 422 | `DSL_*`, `VALIDATION_*`, `DRAFT_*` | Semantic error, invalid pattern, capability shortage |
| 429 | `RATE_LIMITED` | Inference/simulation limit |
| 500 | `INTERNAL_*` | Unexpected server error (no internals leaked) |
| 503 | `DEPENDENCY_*` | DB/artifact store/model unavailable |

Capability failures are `422` (or `409` if interpreted as a state/feasibility
conflict); choose one and keep it stable. Validation reports may accompany the
error so the client can render findings.

## 8. WebSocket workflow

1. Client connects to `/api/v1/simulations/{id}/events`.
2. Client sends `{"type":"subscribe","after_sequence":N}` (or query param).
3. Server sends:
   - `snapshot` with `LoomState`, `sequence_number`, `final_matrix_hash?`;
   - `event` messages with monotonic `sequence_number`.
4. Client applies events in order; duplicates (≤ last seen) are ignored.
5. On reconnect, request after the last acknowledged sequence; server replays or
   sends a fresh snapshot if retention has passed.
6. Heartbeat; close with a structured code/reason on expiry/unauthorized/not found.

Event envelope (SRS §11.5):

```json
{
  "simulation_id": "...",
  "sequence_number": 42,
  "timestamp": "2026-...",
  "event_type": "PICK_COMMITTED",
  "pick_index": 3,
  "phase": "BEAT_UP",
  "state_snapshot_ref": null,
  "payload": {"shafts": ["S0", "S1"], "matrix_row": "1100"}
}
```

Timestamps are informational; logical replay uses sequence/commands. Event
payloads must be bounded; large snapshots are artifact references.

## 9. Visualization synchronization

- Backend is authoritative for phase, pick, shaft positions and committed fabric.
- Frontend applies events to a local state store; animations interpolate between
  logical states but never advance the simulation themselves.
- 2D matrix view highlights committed rows/picks and validation coordinates.
- 3D view maps logical state to shaft/heddle/reed/fabric transforms; frame timing
  cannot affect correctness (SRS §11.6).
- Pause/step controls issue commands and wait for the resulting state/event; do
  not optimistically mutate authoritative state.
- When WebGL is unavailable, the 2D/text views remain functional; status is
  conveyed by text/symbols as well as colour (SRS §12.5).

## 10. Export workflow

1. Resolve the accepted `DesignBundle`/version set.
2. Verify artifact hashes and schema versions.
3. Export `.weave` DSL source exactly as stored; JSON bundle with manifest and
   artifact payloads; PNG/SVG 2D renderings; optional CSV/PDF.
4. Include provenance/version metadata but no secrets or unnecessary prompt
   content.
5. Return a download reference or stream; large bundles use an operation ID.
6. Export does not re-run the pipeline or silently use the latest incompatible
   versions; it exports the selected accepted set.

## 11. Exceptional scenarios

| Scenario | Expected behavior |
|---|---|
| Ambiguous request | Clarification request or explicit approved assumption recorded; no silent invention. |
| Unsupported weave | Explicit unsupported-capability error; no fabricated valid program. |
| Excessive float | Validation invalid with exact run/coordinates; no draft/simulation. |
| Repeat incompatible | Generator diagnostic; no silent resize. |
| Matrix unrealizable on profile | Draft capability error with minimum required shafts/treadles. |
| Draft mismatch | Block simulation; report mismatch coordinates. |
| Illegal simulation command | Fault event; state unchanged; no partial pick. |
| Model timeout/invalid JSON | Controlled error/repair; existing design untouched. |
| Artifact hash mismatch | Integrity error; refuse load/replay. |
| WebSocket disconnect | Reconnect with `after_sequence`; snapshot fallback; no duplicate application. |
| Browser without WebGL | 2D/text fallback; validation/status still inspectable. |
| Restart mid-simulation | Reload last persisted state/events or mark interrupted; never claim completion. |

## 12. Workflow acceptance mapping

| Workflow | Acceptance evidence |
|---|---|
| NL → DesignSpec | A1 evaluation report |
| DSL → IR | A2 golden compile + diagnostics |
| IR → pattern | A3 golden matrices |
| Pattern validation | A4 positive/negative corpus |
| Draft | A5 reconstruction equality |
| Simulation | A6 completion/fault tests |
| Visualization | A7 sync/visual tests |
| Reload/export/reproduce | A8 + G9 |
| Performance/security | G10 |
