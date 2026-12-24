# WEAVE — System Architecture

Status: R1 architecture derived from SRS §3 and §13–16, extended by the creative
weaving layer (D-18/D-19, recorded 2026-12-21; implemented and tested, commit
`a53bf53`) and by the owner-approved optional cloud-assisted training policy for
synthetic/curriculum data only (D-20, confirmed 2026-12-21 and amended
2026-12-24 to add Kaggle Notebooks T4 x2 for long synthetic-only runs alongside
existing Colab tooling/fallback under the same guardrails; D-21 expanded
creative synthetic dataset + consistent Qwen2.5-Instruct ladder: data/tooling,
local 100-step pipeline smoke, real Colab T4 v1 smoke/v2 triage, and full 1.5B
training (`fd3e838`) and evaluation (`6adc4a0`) complete — validation passed all
quality checks except latency p95 39.137 s; independent failed exact_match 0.3882
and latency p95 61.875 s; synthetic diagnostics only; 3B training paused at
synced step-200 checkpoint, resumable, since 2026-12-24 (pending owner stop/go);
owner-directed Groq/Gemini front-end diagnostic full Kaggle Gemini evaluation
completed (final validation schema 0.8919 / exact 0.8108 / E2E 0.8799 / creative
246/293 / unsupported 0/27 / clarification 0.9070 / emitter 1.0 / p95 49.577 s;
final independent schema 0.9145 / exact 0.5411 / E2E 0.8487 / creative 427/680
/ unsupported 0/28 / clarification 0.4878 / emitter 1.0 / p95 58.48 s; both
`quality_thresholds_met=false`, `a1_acceptance_status=fail`, failing D-09 gates
and 85-90% target), **Official hybrid evaluation COMPLETED** (`adityawagh1904/weave-p6-hybrid-frontend-eval`, elapsed 16468.98 s / ~4h35m, 2x Tesla T4, both validation 400 and independent 680 jobs rc=0; reports/provenance recorded): final validation schema 0.9189 / exact 0.8468 / E2E 0.9129 / creative 248/293 / clarification 0.95 / p95 48.465 s; final independent schema 0.9145 / exact 0.5411 / E2E 0.8487 / creative 427/680 / clarification 0.4878 / p95 56.269 s; both `quality_thresholds_met=false`, `a1_acceptance_status=fail` (fails D-09 gates and 85-90% target; hybrid validation below baseline, independent accuracy identical to full Gemini; no active Kaggle runs remain); synthetic
diagnostic only, not acceptance evidence; human evidence/A1 acceptance and
DR-01..DR-10 domain review Deferred (future scope) per D-22, not current-phase
blockers).
The R1 decisions that shape it were confirmed on 2026-12-15. Cloud compute is
training/evaluation-sweep only and does not enter the request-time topology.
Technology choices explicitly named by the SRS are marked **SRS**; additions
remain implementation choices unless the decision register says otherwise.

## 1. Architectural goals

- One deterministic, testable core from DSL to draft to simulation.
- A model front end that cannot bypass validation or mutate artifacts.
- A deep, weaving-specific creative layer on the same deterministic core:
  rich DesignSpec → optional creative DSL/IR → motif/panel lowering → existing
  validation/draft/simulation, with structured capability limitations and two
  distinct presentation layers (pipeline-driven loom simulation and
  higher-level creative DesignPreview).
- Creative extensions remain additive and optional so non-creative DesignSpec,
  DSL and IR bytes/hashes and P6 fixtures/evidence are preserved (D-18).
- Immutable, versioned, hash-linked artifacts; a single canonical IR.
- Modular monolith for R1: independently testable packages, one API service, one
  browser app, PostgreSQL, replaceable artifact storage.
- Clear seams for future loom backends, model providers, generators and
  validators without microservice complexity.

## 2. System context

```mermaid
flowchart LR
  U[User / browser] -->|HTTPS| W[Web app<br/>React + WebGL2]
  W -->|REST /api/v1| A[API service<br/>FastAPI]
  A -->|WebSocket events| W
  A -->|SQL| DB[(PostgreSQL)]
  A -->|artifact read/write| AS[(Artifact store<br/>filesystem / object storage)]
  A -->|inference request| INF[Inference adapter<br/>local model worker]
  INF -->|DesignSpec JSON| A
  DEV[Domain reviewer / QA] -->|golden corpus, decisions| A
```

Trust boundaries:

- Browser input and model output are untrusted.
- The DSL/IR/pattern/draft/simulator core is trusted only after schema and
  semantic validation.
- Creative fields/declarations in DesignSpec, DSL and IR are untrusted typed
  data like all other input; creative lowering and previews are deterministic and
  report limitations instead of silently simplifying intent (D-18/D-19).
- The inference component has no database, filesystem, shell or simulator tools.
- PostgreSQL and artifact storage are internal, least-privilege services.

## 3. Logical components

```mermaid
flowchart TB
  subgraph Web["apps/web"]
    UI[Design workspace]
    V2[2D matrix + draft panels]
    V3[3D loom view]
    CPREV[Creative design preview]
    SIMC[Simulation controls]
    INSP[Artifact inspector]
  end

  subgraph API["apps/api"]
    ROUTES[REST routes + validation]
    ORCH[Pipeline orchestrator]
    WSHUB[WebSocket hub]
    SESS[Simulation session manager]
    EXP[Export service]
    REPO[Repositories / unit of work]
  end

  subgraph Core["packages/* (pure Python)"]
    DOM[domain]
    DSL[dsl: grammar, parser, AST, semantic]
    COMP[compiler: IR, lowering]
    PAT[patterns: generators, transforms, metrics]
    VAL[validation: rules, automata, reports]
    DRF[drafts: threading, tie-up, treadling, mapping]
    SIM[simulator: state machine, events, replay]
    LANG[language: DesignSpec, gateway, emitter]
    DES[design: motifs, lowering, preview, session]
    VIS[visualization: render specs]
  end

  subgraph ML["ml/*"]
    DATA[data generation + datasets]
    TRAIN[training / adaptation]
    EVAL[evaluation]
    INFAD[inference adapter]
  end

  UI --> ROUTES
  V2 --> ROUTES
  V3 --> WSHUB
  CPREV --> ROUTES
  SIMC --> ROUTES
  INSP --> ROUTES
  ROUTES --> ORCH
  ORCH --> LANG
  ORCH --> DSL
  ORCH --> COMP
  ORCH --> PAT
  ORCH --> VAL
  ORCH --> DRF
  ORCH --> SIM
  ORCH --> DES
  ORCH --> REPO
  ORCH --> INFAD
  LANG --> DSL
  LANG --> COMP
  DES --> LANG
  DES --> PAT
  DES --> VAL
  DES --> DRF
  DES --> SIM
  SESS --> SIM
  WSHUB --> SESS
  REPO --> Core
  ROUTES --> EXP
  TRAIN --> DATA
  EVAL --> INFAD
```

### Component responsibilities

| Component | Responsibility | Key inputs | Key outputs |
|---|---|---|---|
| Web app | Design workspace, clarification/assumption review, artifact inspection, 2D/3D loom views, higher-level creative design preview, simulation controls. | User actions, API artifacts/events | Requests, approved assumptions, exports |
| API routes | Versioned HTTP contract, auth/rate limits (if enabled), schema/size validation, correlation IDs. | HTTP/JSON, WebSocket | JSON, errors, event stream |
| Orchestrator | Sequences deterministic NL → DSL → compile → pattern → validate → draft → simulate and creative lowering/preview/session workflows; enforces stage preconditions; persists artifacts. | Design request/commands | Artifact references, stage status |
| Language gateway | Normalizes prompt, calls inference, validates DesignSpec schema (including optional creative fields), manages clarification/assumption provenance; invokes the deterministic DSL emitter. Contained: model output is untrusted data. | Prompt, supported vocabulary | DesignSpec + clarifications |
| DSL emitter | Converts a validated DesignSpec into canonical DSL using the frozen grammar/registry (guaranteed path, D-07); emits optional creative declarations only when present (D-18). | Validated DesignSpec | DSL source |
| Inference adapter | Abstracts the request-time local model (local-first; no hosted inference dependency at request time); timeout/retry/repair bounds; no tools; ML libraries stay outside the deterministic core. | Prompt/messages, schema | Structured JSON candidate |
| DSL front end | Lex, parse, AST, source spans, syntax diagnostics; parses optional creative declarations (D-18). | DSL source | AST + diagnostics |
| Semantic analyser | Registry/parameter/type/unit/colour/loom/repeat and creative-declaration checks. | AST, registries | Semantic model/diagnostics |
| IR builder | Canonical immutable IR + hash/provenance; optional `creative` section omitted when absent (D-18). | Semantic model | WeaveIR |
| Pattern engine | Generate matrix, transforms, repeat/fundamental metadata. | IR structure parameters | PatternArtifact |
| Validation engine | Rule registry, float DFA, repeat/symmetry/conflict/draft/loom/simulation rules. | IR, pattern, draft, profile | ValidationReport |
| Draft compiler | Threading, lift plan, tie-up/treadling, reconstruction, capability checks. | PatternArtifact, LoomProfile | DraftArtifact |
| Simulator | Legal phase transitions, pick commits, events, snapshots, replay, final comparison. | DraftArtifact, profile, options | LoomState, events, final matrix |
| Simulation session manager | Owns active P5 simulation sessions, command serialization, event fan-out, persistence hooks. | Commands, simulator | State/events |
| Creative design layer (`weave-design`) | Deterministic motif masks (grid/stripes/checker/diamond/border; effects invert/warp_over/weft_over/keep); creative lowering onto a base structure matrix (panel placement/tiling, unreferenced motifs tiled on fabric); structured `CapabilityLimitation` reporting without silent simplification/rejection; realization through existing PatternArtifact → validation → draft → simulation; higher-level deterministic `DesignPreview` artifact + SVG renderer. | DesignSpec/WeaveIR creative fields, base PatternArtifact, loom profile/options | LoweringResult, RealizationResult, DesignPreview/SVG, limitations |
| Design session (`DesignSession`) | Deterministic creative workflow state machine separate from the P5 simulator: interpretation → clarification → patch/update → validation → realization → completion, with ordered history; wraps the contained `LanguageGateway`. | Prompt/answers/patch, DesignSpecAdapter, gateway, options | Session snapshots/events, spec/DSL/IR, realization, preview, limitations |
| Repositories | PostgreSQL metadata + artifact-store access, transactions, version queries. | Domain artifacts | Persisted records/URIs/hashes |
| Export service | `.weave`, JSON bundle, CSV, PNG/SVG, PDF (`Should`). | Artifacts | Files/download refs |
| Visualization package | Backend-provided render specifications (axis legends, colour maps, camera presets) to keep frontend/backend contracts aligned; distinct from the creative `DesignPreview`. | IR/pattern/draft/state | Render spec JSON |

### Two simulation/preview layers

| Layer | Purpose | Pipeline | State machine |
|---|---|---|---|
| Pipeline-driven loom simulation (existing) | Show how the drafted pattern executes on the dobby loom. | PatternArtifact → DraftArtifact → P5 discrete-event simulator → 2D matrix/draft + simplified 3D loom view (D-12). | P5 simulator phases/picks (`LoomState`), managed by the simulation session manager. |
| Higher-level creative design preview (new, D-19) | Show what the designed cloth looks like as a creative object: motif, colour, placement on fabric/panel/garment context. | DesignPreview built by `weave-design` from the lowered PatternArtifact + creative intent + limitations → deterministic SVG. | None at render time; generated from the DesignSession pipeline below. |
| Creative design workflow (`DesignSession`, D-19) | Interpret requests, clarify, patch, validate, realize and preview creative designs. | Contained LanguageGateway → DesignSpec → deterministic emitter/compiler → creative lowering → validation → draft → simulation → preview. | Separate deterministic DesignSession state machine (interpretation → clarification → patch/update → validation → realization → completion). |

The creative design preview does not replace the existing loom simulation or
2D/3D views, and `DesignSession` is not a second loom simulator; the two state
machines and their artifacts remain separate.

## 4. Module boundaries and dependency rules

```text
apps/web  ──HTTP/WS──>  apps/api  ──>  packages/*
                                  ──>  ml/inference (adapter only)
packages/domain      <- no dependency on other packages (base types/units/errors)
packages/dsl         -> domain
packages/compiler    -> domain, dsl
packages/patterns    -> domain, compiler
packages/validation  -> domain, compiler, patterns, drafts (read-only)
packages/drafts      -> domain, compiler, patterns
packages/language    -> domain, dsl, compiler (deterministic NL gateway; stays independent of weave-design)
packages/simulator   -> domain, patterns, validation, drafts (report/verification bridge)
packages/design      -> domain, dsl, compiler, patterns, validation, drafts, simulator, language
                        (motif masks, creative lowering, DesignPreview/SVG, DesignSession)
packages/visualization -> domain, compiler, patterns, drafts, simulator (specs only)
```

Rules (from SRS §15.3):

- Core packages do not import FastAPI, SQLAlchemy, HTTP, frontend code, or model
  SDKs. They operate on plain dataclasses/Pydantic models and arrays.
- The API layer owns orchestration and persistence; core modules never write to
  the database or artifact store directly.
- Generators, validators, transformations and loom backends are registered
  through explicit interfaces.
- The simulator consumes a compiled draft, never a raw prompt.
- Inter-module payloads are schema-validated and versioned.
- The frontend may give immediate visual feedback but never authoritative
  validation.
- `weave-language` must not depend on `weave-design`; creative orchestration
  lives in `weave-design`, which wraps the gateway (D-19).
- `weave-design` realizes creative intent through the existing
  `PatternArtifact` → validation → draft → simulator artifacts rather than
  duplicating the deterministic core, and reports unrealizable creative intent
  as structured limitations instead of silently simplifying or rejecting it.
- Creative DSL/IR/DesignSpec additions remain optional and additive; omission
  when absent preserves non-creative canonical bytes/hashes and P6 v9/v10
  fixtures/evidence (D-18).

### Core interfaces (conceptual)

```python
class PatternGenerator(Protocol):
    def supports(self, family: str, variant: str, params: Mapping) -> SupportResult: ...
    def validate_parameters(self, params: Mapping, repeat: Repeat,
                            dimensions: Dimensions | None = None) -> list[Diagnostic]: ...
    def generate(self, params: Mapping, repeat: Repeat,
                 dimensions: Dimensions | None = None) -> PatternArtifact: ...
    def describe(self, artifact: PatternArtifact) -> StructureMetadata: ...

class ValidationRule(Protocol):
    rule_id: str
    def applies(self, scope: ValidationScope) -> bool: ...
    def evaluate(self, ctx: ValidationContext) -> list[Finding]: ...

class LoomBackend(Protocol):  # future-facing
    def profile(self) -> LoomProfile: ...
    def realize(self, pattern: PatternArtifact, profile: LoomProfile) -> DraftArtifact: ...
    def verify(self, draft: DraftArtifact, pattern: PatternArtifact) -> DraftVerification: ...
```

These are design contracts, not application source code.

## 5. Data and artifact architecture

### 5.1 Artifact chain

```text
DesignRequest (prompt, normalized spec, assumptions)
  └─ WeaveProgram (DSL source, grammar version, source hash)
      └─ CompilationArtifact (AST ref, WeaveIR hash, compiler version)
          └─ PatternArtifact (matrix, dimensions, declared repeat, fundamental repeat, encoding, generator/transform provenance)
              ├─ ValidationReport (scope=pattern)
              └─ DraftArtifact (threading, tie-up, treadling, lift plan, profile)
                  ├─ ValidationReport (scope=draft)
                  └─ SimulationRun (config, events, final state)
                      └─ ValidationReport (scope=simulation/final comparison)
```

Creative weaving layer (D-18/D-19, additive and optional):

```text
DesignRequest / DesignSpec (schema 1.0 + optional application, physical_dimensions,
    colourways, motifs, panels, construction)
  └─ WeaveProgram (DSL source with optional design/physical/colourway/motif/panel/
      construction declarations; omitted when non-creative)
      └─ CompilationArtifact / WeaveIR (v1.0 + optional creative section)
          └─ base PatternArtifact
              └─ creative lowering → lowered PatternArtifact
                   (+ applied placements, repeat warnings, structured CapabilityLimitations)
                  ├─ ValidationReport → DraftArtifact → SimulationRun (existing pipeline)
                  └─ DesignPreview (cells, motif/colourway/panel/application context,
                      limitations) → deterministic SVG
```

`DesignBundle` is a manifest linking the accepted version set and artifact hashes.
Artifacts are immutable; edits create new versions. See D-04 for the IR/pattern
split, D-10 for canonical serialization, D-18 for creative contract compatibility
and D-19 for lowering/preview behavior. When creative fields are absent the
non-creative DesignSpec/DSL/IR/pattern bytes and hashes are unchanged.

### 5.2 Ownership

| Artifact | Owner | Mutability | Version fields |
|---|---|---|---|
| DesignRequest/DesignSpec | Language gateway | Immutable revision | schema (1.0; optional creative fields omitted when absent), model, prompt-template |
| WeaveProgram | DSL front end / user | Immutable revision | grammar version, source hash |
| AST | Compiler | Derived, cacheable | parser version, source hash |
| WeaveIR | Compiler | Immutable | ir_version, compiler_version (optional `creative` section) |
| PatternArtifact | Pattern engine | Immutable | generator_version, ir_hash, transform history |
| Creative lowering result | `weave-design` | Immutable/derived | lowering schema, base/lowered pattern hashes, limitations |
| Creative realization result | `weave-design` | Immutable/derived | realization schema, pattern/report/draft/simulation hashes, limitations |
| DesignPreview | `weave-design` | Immutable | preview schema, preview_id/content hash, base/lowered pattern hashes |
| DesignSession events | `weave-design` | Append-only | session schema, design_spec hash, gateway/model run refs |
| ValidationReport | Validation engine | Immutable | validator_version, artifact_hash, rule set |
| DraftArtifact | Draft compiler | Immutable | draft compiler version, pattern_hash, profile version |
| LoomProfile | Configuration | Versioned | profile_version |
| SimulationRun/Event | Simulator | Append-only | simulator_version, draft/profile versions |
| ModelRun | Language gateway | Append-only | model ID, adapter, decoding config, prompt template |

### 5.3 PostgreSQL schema (proposed)

Small relational metadata only; blobs go to the artifact store.

```text
projects(id, name, created_at, updated_at)
design_requests(id, project_id, prompt, normalized_spec_json, assumptions_json,
                clarifications_json, model_run_id, created_at)
weave_programs(id, project_id, design_request_id, dsl_source, grammar_version,
               source_hash, created_at)
compilation_artifacts(id, program_id, ast_uri, ir_uri, ir_hash,
                      compiler_version, created_at)
pattern_artifacts(id, compilation_id, matrix_uri, pattern_hash, rows, columns,
                  repeat_warp, repeat_weft, encoding, generator_version,
                  transformations_json, created_at)
validation_reports(id, artifact_hash, scope, status, report_uri, report_hash,
                   validator_version, created_at)
weaving_drafts(id, pattern_hash, draft_uri, draft_hash, loom_profile_id,
               shaft_count, treadle_count, draft_compiler_version, created_at)
loom_profiles(id, profile_id, version, profile_json, created_at)
simulation_runs(id, draft_id, status, config_json, final_state_uri,
                final_matrix_hash, simulator_version, created_at, completed_at)
simulation_events(id, simulation_id, sequence_number, event_type, pick_index,
                  payload_uri, created_at, UNIQUE(simulation_id, sequence_number))
model_runs(id, model_id, model_version, adapter_version, prompt_template_version,
           decoding_json, input_hash, output_hash, latency_ms, created_at)
artifact_objects(hash PRIMARY KEY, uri, media_type, size_bytes, created_at)
```

Notes:

- `artifact_objects` is a content-addressed registry; the same bytes are stored
  once.
- `simulation_events` may store small payloads inline; batches/large snapshots go
  to the artifact store.
- Foreign keys and hashes are checked when loading a simulation (SRS §13.4).
- A design edit creates new rows/revisions; accepted versions remain recoverable.

### 5.4 Artifact store interface

```python
class ArtifactStore(Protocol):
    def put(self, data: bytes, media_type: str) -> ArtifactRef: ...
    def get(self, ref: ArtifactRef) -> bytes: ...
    def exists(self, digest: str) -> bool: ...
    def delete_unreferenced(self, digest: str) -> None: ...  # maintenance only
```

R1 implementation: filesystem root with `sha256/xx/yy/<digest>` layout, temp file
+ atomic rename. Later: S3-compatible adapter. The DB stores URI/hash/metadata,
never assumes a local path.

## 6. API architecture

### 6.1 REST

- Base path `/api/v1/`; JSON only; versioned route prefix (SRS §14.1).
- Every response carries `X-Request-ID`/`correlation_id`.
- Pydantic request/response models; max body/array/string sizes.
- Errors use a stable envelope:

```json
{
  "error": {
    "code": "CAPABILITY_SHORTAGE",
    "message": "Draft requires 12 shafts; profile allows 8.",
    "stage": "draft",
    "details": {"required": 12, "available": 8},
    "findings": [],
    "correlation_id": "..."
  }
}
```

- Validation/compile failures return structured findings, not stack traces.
- Long-running operations (model inference, large pattern/draft, accelerated
  simulation) return an operation ID and a status endpoint; small deterministic
  calls may complete synchronously.
- R1 endpoints are listed in `workflows.md` §7. They extend the SRS list with
  retrieval/version/event endpoints (DR-API-006).

### 6.2 WebSocket

- One channel per simulation run: `/api/v1/simulations/{id}/events`.
- Server sends a snapshot first (or on request after a known sequence), then
  ordered events.
- Message envelope includes `simulation_id`, `sequence_number`, `event_type`,
  `pick_index`, `payload`, `state` (optional snapshot).
- Client reconnects with `after_sequence`; server replays from event store or
  sends a fresh snapshot. Duplicate sequence numbers are ignored.
- Heartbeat/ping and bounded event retention; large event streams may be
  batched/coalesced but logical order is preserved.

## 7. Deployment topology

R1 modular monolith (SRS §3.3):

```text
[Browser]
   | HTTPS
[Reverse proxy / dev server]
   |-- static web app
   |-- /api, /ws --> [FastAPI service]
                        |-- PostgreSQL
                        |-- artifact volume (filesystem)
                        |-- inference adapter --> [local inference worker]
```

- Docker Compose for local/demo: `web`, `api`, `postgres`, optional `inference`.
- API can run with one worker for R1 because simulation sessions are in-process
  (D-13). If multiple workers are required, add a DB-backed session/worker model
  and sticky routing; do not silently share in-memory sessions.
- Inference runs as a separate local process/container behind the adapter;
  deterministic stages must run without it. R1 does not use a hosted inference
  API (D-17).
- No GPU required for compiler/pattern/validation/draft/simulation. Training is
  an offline workflow outside request-time execution.
- Reference development environment: Windows 11, i5-11320H, 8 GB RAM, GTX 1650
  4 GB, CUDA 12.1. The deterministic core runs on CPU; small-model inference uses
  the GPU when available and falls back to GGUF/CPU. Request-time inference is
  local/first-class and deterministic stages remain fully offline without ML
  imports; there is no hosted inference dependency at request time (hosted
  runtime inference would require a separate owner decision). Local training is
  the default/fallback and limited to 0.5B–1.5B LoRA/QLoRA on this machine.
- Optional cloud-assisted LoRA/QLoRA training and synthetic-only evaluation
  sweeps are approved under D-20 (2026-12-21) via Google Colab CLI / cloud GPU
  (Linux/macOS, native Windows via the isolated Colab CLI, or WSL2/Linux runner;
  GPUs such as T4/L4/A100/H100, though the current account permits only T4) and
  under the dated **D-20 amendment (owner, 2026-12-24)** via Kaggle Notebooks
  T4 x2 (approx. 30 GPU-h/week, 12h sessions) for long synthetic-only runs;
  existing Colab tooling remains tooling/fallback and prior Colab run
  provenance is unchanged. Both paths are
  for synthetic/curriculum data only. Never upload human-authored held-out
  prompts, human-reviewed seeds, private/user data, secrets, API keys or
  Kaggle/OAuth tokens; Kaggle credentials/API keys stay outside the repo and
  datasets/kernels stay private with manifest/hash verification; human-authored
  held-out evaluation stays local/controlled. Cloud tooling is offline training
  infrastructure and is absent from the request-time topology; Colab tooling
  (`ml/training/colab_train.py`, `ml/training/colab/`), configs
  `ml/training/configs/p6-creative-*` and runbook
  `ml/training/COLAB_TRAINING.md` are delivered with synthetic-only guard,
  deterministic bundle/hash verification, dry-run and session stop in `finally`.
  Dry-runs succeeded for the v1 smoke configs and v2 0.5B config (safety counts
  15,587/1,768/680; synthetic-only true; hashes verified); real Colab T4 v1
  smokes and clean 0.5B/1.5B v2 triage diagnostics have since run via the pinned
  CLI (native Windows via isolated Colab CLI; T4 only on the current account),
  with exact checkpoint resume/sync, split train/eval and resumable evaluation
  delivered; tooling milestones `2d984eb` (chunked resume upload), `2039ddd`
  (chunked adapter upload for eval) and `15128f9` (eval sync Windows lock
  resilience) are committed. Kaggle batch evaluation template
  `ml/training/kaggle_eval_kernel_template.py` is delivered; the Kaggle 2x T4
  smoke kernel passed (validation and independent jobs rc=0; torch 2.6.0+cu124;
  `cuda_available=true`; 2x Tesla T4; pinned requirements, model cache and
  frontend SHA verified; private assets dataset
  `adityawagh1904/weave-p6-15b-gemini-eval-assets`). The full local suite passes
  (893 passed, 2026-12-24); Ruff, strict mypy (80 source files) and docs checks
  are clean. LoRA/QLoRA
  only; no full fine-tune or training from scratch; 7B+
  requires a separate explicit owner decision; D-09 thresholds and human-data
  requirements are unchanged.
- D-21 (confirmed 2026-12-21; data/tooling/local smoke and real Colab v1
  smoke/v2 triage complete; 1.5B selected triage winner; full 1.5B
  training/evaluation complete but failed exact_match and latency_p95; synthetic
  diagnostics only; 3B training paused at synced step-200 checkpoint, resumable,
  2026-12-24 (pending owner stop/go); Groq/Gemini front-end diagnostic full
  Kaggle Gemini evaluation completed (final validation schema 0.8919 / exact
  0.8108 / E2E 0.8799 / creative 246/293 / clarification 0.9070 / emitter 1.0 /
  p95 49.577 s; final independent schema 0.9145 / exact 0.5411 / E2E 0.8487 /
  creative 427/680 / clarification 0.4878 / emitter 1.0 / p95 58.48 s; both
  `quality_thresholds_met=false`, `a1_acceptance_status=fail`, failing D-09
  gates and 85-90% target), **Official hybrid evaluation COMPLETED** (`adityawagh1904/weave-p6-hybrid-frontend-eval`, elapsed 16468.98 s / ~4h35m, 2x Tesla T4, both validation 400 and independent 680 jobs rc=0; reports/provenance recorded): final validation schema 0.9189 / exact 0.8468 / E2E 0.9129 / creative 248/293 / clarification 0.95 / p95 48.465 s; final independent schema 0.9145 / exact 0.5411 / E2E 0.8487 / creative 427/680 / clarification 0.4878 / p95 56.269 s; both `quality_thresholds_met=false`, `a1_acceptance_status=fail` (fails D-09 gates and 85-90% target; hybrid validation below baseline, independent accuracy identical to full Gemini; no active Kaggle runs remain); synthetic diagnostic only) delivered `p6-creative-v2` (17,355 synthetic records:
  15,587 train / 1,768 validation, 2,890 groups, 0 shared, 2,632 unique specs;
  12,099 creative / 5,256 legacy; manifest
  `ml/data_generation/manifests/p6-creative-v2.manifest.json`) and independent
  creative diagnostic set `p6-creative-independent-v1` (680 assistant-authored
  prompts from 170 disjoint groups, zero overlap with v2 train+val, not
  acceptance-eligible; manifest
  `ml/data_generation/manifests/p6-creative-independent-v1.manifest.json`), plus
  a family-consistent Qwen2.5-Instruct 0.5B/1.5B/3B ladder with smoke configs on
  `p6-creative-v1` (3,959 records) and full v2 configs (max_steps 2000/one
  epoch, grad_accum 8, evaluation every 100 steps, save every 200,
  validation_limit 400, independent_eval_limit 680 for the winner, evaluation
  on `p6-creative-independent-v1`; `precision=auto` uses FP16 on Turing/T4 and
  BF16 only on compute capability >=8). Local 100-step pipeline smoke completed
  (underfit, pipeline-only, not quality evidence); real Colab T4 v1 smokes and
  0.5B/1.5B v2 triage diagnostics complete (1.5B selected winner on quality;
  both fail T4 latency p95 gate; synthetic diagnostics only). Full 1.5B training
  (`fd3e838`: max_steps 2000 / max_epochs 1 = 1,949 steps/epoch, early stop at
  step 1200, best step 900 val_loss 0.002287, exact resume from step 1000 after
  session loss, train_seconds 6685.8, non_finite_steps 0, selected adapter best
  SHA-256 `4428c0620e8fc4ad76c9de43101a6d23635f663702d4e0aaf6db81b01007cbc2`) and
  evaluation (`6adc4a0`): validation 400 cases / 333 supported schema 0.991,
  exact 0.9369 (exact all 0.885), E2E 0.991, creative 276/293, 0 unsupported
  hallucinations, clarification 1.0/0.975, deterministic emitter 1.0, latency
  mean 19.196 s / p95 39.137 s (all quality checks except latency_p95 PASS);
  independent 680 cases / 608 supported schema 0.9605, exact 0.3882 (exact all
  0.3691), E2E 0.9589, creative 276/680, 0 unsupported hallucinations,
  clarification 0.9318/0.9318, deterministic emitter 1.0, latency mean 24.78 s /
  p95 61.875 s (model p95 57.822 s; failed exact_match and latency_p95);
  synthetic diagnostics only, `acceptance_eligible_human_heldout=false`,
  `a1_acceptance_status=fail`. Both 0.5B and 1.5B fail the quality gates, so 3B
  training started 2026-12-24, was cleanly paused at the synced step-200
  checkpoint (preserved; resumable; no 3B result yet) to free the T4 for the
  owner-directed Groq/Gemini front-end diagnostic experiment (optional host-side query
  normalizer before the 1.5B SLM, not UI; synthetic diagnostic only, not
  acceptance evidence; two 60-case smokes done; full 1080-case Gemini
  normalization artifact completed (`gemini-3.5-flash-lite`, prompt version
  `weave-groq-query-normalizer-1.0`, 1080 records: 608 passthrough / 364 ok /
  108 fallback / 0 errors, SHA-256
  `fb7c5380af94aac3b16fc6b8753d15e93b8be36a7d170f50ff9f7616748bb5bd`); Kaggle 2x
  T4 smoke passed; full Kaggle Gemini evaluation completed (elapsed 17168.3 s /
  ~4h46m; both jobs rc=0): final validation schema 0.8919, exact supported
  0.8108, exact all 0.7575, E2E 0.8799, creative 246/293, unsupported 0/27,
  clarification 0.9070 / recall 0.975, emitter 1.0, latency mean 20.761 s / p95
  49.577 s (model p95 39.886 s), repairs 0:356 / 1:44, status errors 36
  supported; final independent schema 0.9145, exact supported 0.5411, exact all
  0.5118, E2E 0.8487, creative 427/680, unsupported 0/28, clarification 0.4878 /
  recall 0.9091, emitter 1.0, latency mean 25.505 s / p95 58.48 s (model p95
  53.685 s), repairs 0:595 / 1:85; both `quality_thresholds_met=false`,
  `a1_acceptance_status=fail`, failing D-09 gates and 85-90% target. **Official hybrid evaluation COMPLETED** (`adityawagh1904/weave-p6-hybrid-frontend-eval`, elapsed 16468.98 s / ~4h35m, 2x Tesla T4, both validation 400 and independent 680 jobs rc=0; reports/provenance recorded): final validation schema 0.9189 / exact 0.8468 / E2E 0.9129 / creative 248/293 / clarification 0.95 / p95 48.465 s; final independent schema 0.9145 / exact 0.5411 / E2E 0.8487 / creative 427/680 / clarification 0.4878 / p95 56.269 s; both `quality_thresholds_met=false`, `a1_acceptance_status=fail` (fails D-09 gates and 85-90% target; hybrid validation below baseline, independent accuracy identical to full Gemini; no active Kaggle runs remain). No threshold/acceptance
  changes; human evidence/A1 acceptance and DR-01..DR-10 domain review are
  Deferred (future scope) per D-22 (not current-phase blockers; A1 not
  claimed/passed).
  Smallest passing D-09 + creative diagnostics with acceptable local
  serving/latency remains the selection rule.
- Model weights, adapters, datasets and generated artifacts are mounted/stored
  outside the repository; only configs, manifests and reports are committed.
- Environment configuration via env vars/secret store; no secrets in images or
  source; cloud runs use pinned dependencies/configs, hashed dataset bundles,
  manifest/hash verification and retention/session cleanup.

## 8. Technology stack

| Layer | Choice | Status | Rationale / notes |
|---|---|---|---|
| Backend language | Python 3.12 | Proposed (SRS Python) | SRS specifies Python backend. |
| API framework | FastAPI | SRS (§20.3, Appendix D) | Async HTTP/WebSocket, Pydantic integration. |
| Data validation | Pydantic v2 | Proposed | Schema-validated inter-module payloads; JSON Schema export. |
| Parser | Lark (LALR preferred; Earley for spike) | SRS acceptable (§5.4) | Deterministic grammar, source spans; error quality must be evaluated. |
| Matrix/numeric | NumPy | Proposed | 256×256 workloads are small; vectorized run checks. |
| ORM/migrations | SQLAlchemy 2 + Alembic | Proposed | PostgreSQL metadata, transactions. |
| Database | PostgreSQL | SRS (§13.2) | Relational metadata; artifact store separate. |
| Artifact storage | Filesystem adapter (S3 later) | Proposed (SRS allows) | Replaceable, content-addressed. |
| Frontend | TypeScript + React + Vite | Proposed (SRS web app; R3F implies React) | Component ecosystem, WebGL integration. |
| 2D rendering | Canvas 2D | Proposed | 256×256 responsive; simple zoom/pan/highlights. |
| 3D rendering | Three.js + React Three Fiber | SRS (Appendix D) | Simplified loom/fabric scene. |
| Client state/data | TanStack Query + Zustand (or equivalent) | Proposed | Server artifacts vs local view state; avoid overengineering. |
| Testing | pytest, Hypothesis, Playwright, Vitest | Proposed | Unit/property/E2E/visual. |
| ML | PyTorch, HF Transformers, PEFT/LoRA, Datasets | SRS (Appendix D) | Fine-tuning/adaptation; training offline. |
| Training efficiency | QLoRA 4-bit (bitsandbytes), gradient checkpointing, `trl` | Proposed (D-17/D-20/D-21) | Fits the 4 GB local GPU for small models; local-only remains default/fallback. Optional cloud-assisted LoRA/QLoRA training and synthetic-only eval sweeps via Google Colab CLI/cloud GPU (existing tooling/fallback) and, per the dated 2026-12-24 D-20 amendment, Kaggle Notebooks T4 x2 (long synthetic-only runs) are approved for synthetic/curriculum data only; never upload human data/private/secrets/API keys/Kaggle-OAuth tokens; credentials outside repo; private datasets/kernels with manifest/hash verification. Colab tooling/runbook/configs delivered and dry-run verified; real Colab T4 v1 smokes and 0.5B/1.5B v2 triage diagnostics completed (1.5B selected winner; full 1.5B training/evaluation completed but failed exact_match 0.3882 and latency_p95 61.875 s on synthetic independent diagnostics; synthetic diagnostics only; 3B training paused at synced step-200 checkpoint, resumable (2026-12-24; pending owner stop/go); Groq/Gemini front-end diagnostic full Kaggle Gemini evaluation completed (final validation schema 0.8919 / exact 0.8108 / E2E 0.8799 / creative 246/293 / clarification 0.9070 / emitter 1.0 / p95 49.577 s; final independent schema 0.9145 / exact 0.5411 / E2E 0.8487 / creative 427/680 / clarification 0.4878 / emitter 1.0 / p95 58.48 s; both `quality_thresholds_met=false`, `a1_acceptance_status=fail`, failing D-09 gates and 85-90% target); **Official hybrid evaluation COMPLETED** (`adityawagh1904/weave-p6-hybrid-frontend-eval`, elapsed 16468.98 s / ~4h35m, 2x Tesla T4, both validation 400 and independent 680 jobs rc=0; reports/provenance recorded): final validation schema 0.9189 / exact 0.8468 / E2E 0.9129 / creative 248/293 / clarification 0.95 / p95 48.465 s; final independent schema 0.9145 / exact 0.5411 / E2E 0.8487 / creative 427/680 / clarification 0.4878 / p95 56.269 s; both `quality_thresholds_met=false`, `a1_acceptance_status=fail` (fails D-09 gates and 85-90% target; hybrid validation below baseline, independent accuracy identical to full Gemini; no active Kaggle runs remain); synthetic diagnostic only). |
| Inference | HF Transformers or llama.cpp/GGUF behind adapter | Proposed | Candidate set benchmarked per D-08; 0.5B local, 1.5B 4-bit/GGUF, CPU fallback. |
| Creative design layer | `packages/design` (`weave-design`) | Implemented and tested (D-18/D-19) | Deterministic motif masks, creative lowering/capability limitations, DesignPreview + SVG, DesignSession; reuses pattern/validation/draft/simulator. |
| Packaging | uv/pyproject, pnpm, Docker Compose | Proposed | Reproducible environments; SRS only requires documented Python env. |
| CI | GitHub Actions or equivalent | Proposed | Lint, typecheck, unit, integration, frontend build. |

Parser choice note: LALR(1) is preferred for deterministic, fast parsing; if the
frozen grammar cannot be factored without conflicts, use Earley during P1 and
revisit. Do not make the grammar depend on parser-specific ambiguity resolution.

## 9. Security architecture

| Threat | Control |
|---|---|
| Malicious DSL / model output | No host-language execution; parser only builds AST; schema/semantic/capability checks; bounded sizes. |
| Prompt injection / model misuse | Model has no tools, DB, filesystem, shell or simulator control; output is data; no secrets in system prompts. |
| Cloud training data exfiltration / leakage | D-20 (and its 2026-12-24 Kaggle T4 x2 amendment): synthetic/curriculum data only; never upload human-authored held-out prompts, human-reviewed seeds, private/user data, secrets, API keys or Kaggle/OAuth tokens; enforce synthetic provenance; hashed dataset bundles + manifest/hash verification; private datasets/kernels; credentials/keys outside the repo; human-authored held-out evaluation stays local/controlled; retention/session cleanup after verified adapter/result download. |
| Oversized payloads/DoS | Request/body/matrix/repeat/event limits; timeouts; rate limits on inference/simulation. |
| Artifact tampering | Content hashes verified on load; immutable store; DB/foreign-key checks. |
| Secret leakage | Env/secret manager; redact credentials and unnecessary prompt content from logs. |
| Unauthorized access | Default local/trusted deployment; if accounts enabled, project/artifact authorization (D-14). |
| SQL injection | Parameterized queries/ORM; least-privilege DB user. |
| Dependency risk | Lockfiles, dependency audit, pinned model artifacts/checksums. |

No authentication is assumed for the default R1 demo. That is an explicit
deployment assumption, not a security claim. Public deployment requires auth,
TLS, rate limiting and a privacy review.

## 10. Observability and operations

- Structured JSON logs with `correlation_id`, `design_id`, `stage`, `artifact_hash`
  and error code; no raw secrets or full prompts by default.
- Metrics: stage success/failure, validation category counts, model latency/error
  rate, draft capability failures, simulation duration/picks, renderer FPS where
  measurable.
- Health endpoints: liveness/readiness; DB/artifact-store checks.
- Backup: PostgreSQL dump + artifact store snapshot; recovery test reloads an
  accepted design and re-simulates using recorded versions.
- Event retention configurable; snapshots allow replay beyond retention.

## 11. Performance and scalability

- Bound matrix/repeat/transform/event sizes; reject oversize work with diagnostics.
- Pattern/validation use NumPy vectorization; 256×256 is small.
- Draft grouping uses hashing of column signatures (bit-packed bytes) rather than
  pairwise comparisons.
- Simulation is CPU-light; event volume is the main cost. Batch/coalesce events
  for accelerated mode, keep logical sequence.
- 2D: Canvas with viewport culling for large matrices.
- 3D: instancing/LOD, capped visible yarns, textured fabric, render-on-demand;
  target 60 FPS with a 30 FPS degraded floor for the documented reference scene (D-12).
- Cache compiled/pattern/validation artifacts by hash; never cache across
  incompatible versions.

## 12. Key risks owned by architecture

| Risk | Architectural response |
|---|---|
| IR/matrix ordering | Immutable IR + pattern artifact split (D-04). |
| Draft unrealizability | Exact signature grouping + capability diagnostics (D-05); reconstruction gate. |
| Model hallucination | Adapter + schema validation + deterministic DSL emitter option (D-07); no tools. |
| Creative intent silently lost | Structured `CapabilityLimitation` records + warnings for clipping/out-of-bounds/motif clipping and validation/draft/loom/simulation failures; no silent simplification or rejection (D-19). |
| Creative extension breaks existing hashes | Optional creative fields/declarations/section omitted when absent; golden regression for non-creative DesignSpec/DSL/IR and P6 v9/v10 fixtures (D-18). |
| Creative underfitting/coverage gaps and confounded model comparison | Delivered balanced synthetic corpus `p6-creative-v2` (17,355 records) + independent assistant-authored creative diagnostic set `p6-creative-independent-v1` (680 prompts, not acceptance-eligible) + shared-recipe configs/tooling/runbook and family-consistent Qwen2.5-Instruct 0.5B/1.5B/3B smoke/full ladder; local 100-step smoke complete (underfit pipeline-only), real Colab T4 v1 smokes and clean 0.5B/1.5B v2 triage diagnostics complete (1.5B selected winner; both triage runs fail T4 latency); full 1.5B training/evaluation completed but failed exact_match 0.3882 and latency_p95 61.875 s on synthetic independent diagnostics (validation passed all quality checks except latency p95 39.137 s; `acceptance_eligible_human_heldout=false`, `a1_acceptance_status=fail`); 3B training paused at synced step-200 checkpoint (resumable; no result yet); owner-directed Groq/Gemini front-end diagnostic full Kaggle Gemini evaluation completed (final validation schema 0.8919 / exact 0.8108 / E2E 0.8799 / creative 246/293 / clarification 0.9070 / emitter 1.0 / p95 49.577 s; final independent schema 0.9145 / exact 0.5411 / E2E 0.8487 / creative 427/680 / clarification 0.4878 / emitter 1.0 / p95 58.48 s; both `quality_thresholds_met=false`, `a1_acceptance_status=fail`, failing D-09 gates and 85-90% target); **Official hybrid evaluation COMPLETED** (`adityawagh1904/weave-p6-hybrid-frontend-eval`, elapsed 16468.98 s / ~4h35m, 2x Tesla T4, both validation 400 and independent 680 jobs rc=0; reports/provenance recorded): final validation schema 0.9189 / exact 0.8468 / E2E 0.9129 / creative 248/293 / clarification 0.95 / p95 48.465 s; final independent schema 0.9145 / exact 0.5411 / E2E 0.8487 / creative 427/680 / clarification 0.4878 / p95 56.269 s; both `quality_thresholds_met=false`, `a1_acceptance_status=fail` (fails D-09 gates and 85-90% target; hybrid validation below baseline, independent accuracy identical to full Gemini; no active Kaggle runs remain); synthetic diagnostic only, not acceptance evidence); synthetic only, never human data (D-20/D-21; D-20 amendment 2026-12-24 adds Kaggle T4 x2 alongside Colab tooling/fallback); human data/A1 acceptance and DR-01..DR-10 domain review Deferred (future scope) per D-22 (not current-phase blockers). |
| Design vs simulator state confusion | Separate DesignSession state machine and P5 simulator state machine; DesignPreview separate from loom 2D/3D views (D-19). |
| Simulation state loss | Event-sourced run + snapshots + last-committed-state rule; single-worker R1. |
| 3D schedule/perf | Simplified geometry/textured fabric + LOD + 2D fallback (D-12). |
| Domain convention errors | Frozen decision register + golden corpus + expert review before P2/P3. |
| Scope creep | R1 boundary in requirements; `Should`/`Future` excluded from gates. |

## 13. Repository structure (proposed, adapted from SRS §20.3)

```text
weave/
  apps/
    api/                 # FastAPI app, routes, orchestration, persistence
    web/                 # React/TS frontend
  packages/
    domain/              # units, colours, matrix, yarn, errors, IDs
    dsl/                 # grammar, lexer_parser, ast, semantic
    compiler/            # IR, lowering, canonicalization
    patterns/            # generators, transforms, metrics, registry
    validation/          # rules, automata, reports (correction deferred, D-15)
    drafts/              # threading, tie_up, treadling, loom_mapping
    simulator/           # state_machine, events, dobby, replay
    language/            # DesignSpec, deterministic emitter, contained gateway
    design/              # weave-design: motifs, lowering, preview, DesignSession
    visualization/       # render specs shared with frontend
  ml/
    data_generation/
    datasets/
    training/
    evaluation/
    inference/
  tests/
    unit/ golden/ integration/ end_to_end/ performance/ security/
  docs/
  plans/
  deploy/
    docker-compose.yml
    migrations/
```

The repository now contains the P0–P5 deterministic core: `packages/domain`
(matrix, floats, repeat, canonical artifacts, registries), `packages/dsl`
(grammar v1.0, parser, semantics, plus optional creative declarations),
`packages/compiler` (immutable canonical `WeaveIR` with optional `creative`
section, compiler orchestration, `weave` CLI), `packages/patterns`,
`packages/validation`, `packages/drafts`, `packages/simulator`, and
`packages/language` (P6 DesignSpec, contained gateway, deterministic emitter;
P6 NL layer/training diagnostic in progress; human data/A1 acceptance evidence
and DR-01..DR-10 domain review Deferred (future scope) per D-22, not current-phase
blockers; human data still 0/300–600 reviewed and 0/150–300 held-out; A1
acceptance not claimed/passed; diagnostic results only; front-end diagnostic and
Kaggle evaluation details in §7/§14 and
[`p6-dataset-and-evaluation.md`](p6-dataset-and-evaluation.md)). The creative weaving layer `packages/design` (`weave_design`) is
implemented and tested (commit `a53bf53`; existing tests pass): motif masks,
creative lowering and capability limitations, realization, DesignPreview + SVG
and DesignSession. Delivered synthetic datasets: `p6-creative-v2` (17,355
records; manifest `ml/data_generation/manifests/p6-creative-v2.manifest.json`),
`p6-creative-independent-v1` (680 assistant-authored prompts; manifest
`ml/data_generation/manifests/p6-creative-independent-v1.manifest.json`),
existing `p6-creative-v1` (3,959 records) and historical `p6-synthetic-v9`
(3,647 records, preserved). D-20 optional cloud-assisted training is approved
for synthetic/curriculum data only (local-first fallback retained; amended
2026-12-24 to add Kaggle Notebooks T4 x2 for long synthetic-only runs alongside
existing Colab tooling/fallback under the same guardrails); Colab
tooling/runbook/configs and Kaggle batch template
`ml/training/kaggle_eval_kernel_template.py` are delivered and dry-run verified.
D-21 delivered
datasets, independent diagnostics, Qwen2.5-Instruct 0.5B/1.5B/3B smoke/full
configs, a local 100-step pipeline smoke (underfit, not quality evidence) and
real Colab T4 v1 smokes/clean 0.5B/1.5B v2 triage diagnostics (1.5B selected
triage winner; both fail T4 latency; synthetic diagnostics only); the full 1.5B
training/evaluation completed but failed quality gates (`exact_match` 0.3882 and
`latency_p95` 61.875 s on synthetic independent diagnostics; validation passed
all quality checks except latency p95 39.137 s; `acceptance_eligible_human_heldout=false`,
`a1_acceptance_status=fail`), 3B training is paused at the synced step-200
checkpoint (preserved; resumable; no 3B result yet) and the owner-directed
Groq/Gemini front-end diagnostic full Kaggle Gemini evaluation completed; final
validation schema 0.8919 / exact 0.8108 / E2E 0.8799 / creative 246/293 /
clarification 0.9070 / emitter 1.0 / p95 49.577 s and final independent schema
0.9145 / exact 0.5411 / E2E 0.8487 / creative 427/680 / clarification 0.4878 /
emitter 1.0 / p95 58.48 s; both `quality_thresholds_met=false`,
`a1_acceptance_status=fail`, failing D-09 gates and 85-90% target; **Official hybrid evaluation COMPLETED** (`adityawagh1904/weave-p6-hybrid-frontend-eval`, elapsed 16468.98 s / ~4h35m, 2x Tesla T4, both validation 400 and independent 680 jobs rc=0; reports/provenance recorded): final validation schema 0.9189 / exact 0.8468 / E2E 0.9129 / creative 248/293 / clarification 0.95 / p95 48.465 s; final independent schema 0.9145 / exact 0.5411 / E2E 0.8487 / creative 427/680 / clarification 0.4878 / p95 56.269 s; both `quality_thresholds_met=false`, `a1_acceptance_status=fail` (fails D-09 gates and 85-90% target; hybrid validation below baseline, independent accuracy identical to full Gemini; no active Kaggle runs remain); synthetic
diagnostic only, not acceptance evidence).
Generator/validator extensions (`generate_creative_v2.py`, `validate_dataset.py`)
and tests pass locally including v2 dataset, Colab tooling, creative layer and
normalizer/hybrid/eval-harness tests; the full local suite passes (893 passed,
2026-12-24); Ruff, strict mypy (80 source files) and docs checks are clean.
The `apps/web` shell, golden tests and CI exist; the `visualization` package and
P7–P9 directories are added as their phases begin; the tree remains the intended
target layout.

## 14. Decision and deferral status

All R1 decisions are **Confirmed** (project owner, 2026-12-15) and recorded in
`decisions.md`; Q-01..Q-19 are resolved (Q-19 amended by D-20 on 2026-12-21).
D-18/D-19 record the creative weaving layer decisions (2026-12-21; implemented
and tested, commit `a53bf53`). D-22 (owner, 2026-12-24) defers human-reviewed
seeds, human-authored held-out prompts, A1 acceptance evidence and DR-01..DR-10
domain review to future scope (not current-phase blockers; A1 acceptance not
claimed/passed; budgets and never-upload/never-fabricate rules unchanged), and
records the 3B pause (pending owner stop/go) and synthetic-only Groq/Gemini front-end diagnostic
experiment (full Gemini normalization artifact complete; full Kaggle Gemini
evaluation completed with final validation schema 0.8919 / exact 0.8108 / E2E
0.8799 / creative 246/293 / clarification 0.9070 / emitter 1.0 / p95 49.577 s
and final independent schema 0.9145 / exact 0.5411 / E2E 0.8487 / creative
427/680 / clarification 0.4878 / emitter 1.0 / p95 58.48 s; both
`quality_thresholds_met=false`, `a1_acceptance_status=fail`, failing D-09 gates
and 85-90% target; **Official hybrid evaluation COMPLETED** (`adityawagh1904/weave-p6-hybrid-frontend-eval`, elapsed 16468.98 s / ~4h35m, 2x Tesla T4, both validation 400 and independent 680 jobs rc=0; reports/provenance recorded): final validation schema 0.9189 / exact 0.8468 / E2E 0.9129 / creative 248/293 / clarification 0.95 / p95 48.465 s; final independent schema 0.9145 / exact 0.5411 / E2E 0.8487 / creative 427/680 / clarification 0.4878 / p95 56.269 s; both `quality_thresholds_met=false`, `a1_acceptance_status=fail` (fails D-09 gates and 85-90% target; hybrid validation below baseline, independent accuracy identical to full Gemini; no active Kaggle runs remain)).
D-20 confirms optional cloud-assisted LoRA/QLoRA
training and synthetic-only evaluation sweeps for synthetic/curriculum data only
(amending D-17/Q-19 with guardrails; local-first fallback, local inference,
human-data rules and thresholds unchanged), and its dated **2026-12-24
amendment** adds Kaggle Notebooks T4 x2 for long synthetic-only runs alongside
existing Colab tooling/fallback under the same guardrails. D-21 confirms the expanded creative
synthetic dataset and consistent Qwen2.5-Instruct 0.5B/1.5B/3B strategy
(2026-12-21; dataset v2, independent creative diagnostics, Colab tooling/configs,
local pipeline smoke and real Colab T4 v1 smoke/v2 triage complete; full 1.5B
training/evaluation complete but failed exact_match and latency_p95 (synthetic
diagnostics only); 3B training paused at synced step-200 checkpoint, resumable,
2026-12-24 (pending owner stop/go); Groq/Gemini front-end diagnostic full Kaggle
Gemini evaluation completed (failed D-09 gates and 85-90% target), **Official hybrid evaluation COMPLETED** (`adityawagh1904/weave-p6-hybrid-frontend-eval`, elapsed 16468.98 s / ~4h35m, 2x Tesla T4, both validation 400 and independent 680 jobs rc=0; reports/provenance recorded): final validation schema 0.9189 / exact 0.8468 / E2E 0.9129 / creative 248/293 / clarification 0.95 / p95 48.465 s; final independent schema 0.9145 / exact 0.5411 / E2E 0.8487 / creative 427/680 / clarification 0.4878 / p95 56.269 s; both `quality_thresholds_met=false`, `a1_acceptance_status=fail` (fails D-09 gates and 85-90% target; hybrid validation below baseline, independent accuracy identical to full Gemini; no active Kaggle runs remain); synthetic
diagnostic only;
P6 in progress; human data/A1 acceptance and DR-01..DR-10 domain review
Deferred (future scope) per D-22 (not current-phase blockers; A1 acceptance not
claimed/passed; human data 0/300–600 reviewed and 0/150–300 held-out and never
fabricated or uploaded)). No architecture-blocking decision is open. The correction engine is
deferred under an explicit owner waiver (D-15), and multi-layer/Jacquard
structures and migration tooling are outside R1. The creative weaving layer is
in scope; interactive editing and unrelated post-R1 items remain deferred.
Implement against the frozen grammar, IR, artifact and threshold contracts,
keeping the creative extension additive/optional (D-18), reusing the existing
deterministic pipeline (D-19), and keeping cloud compute out of request-time
execution (D-20).
