# 03 — Implementation Review, Decisions and Requirements

Status: R1 local release candidate `0.1.0` (tag `v0.1.0-rc1` on the original P9
baseline; frontend revamp and documentation consolidation follow on `main`).
This document consolidates the requirements baseline, P0–P9 implementation
history, the full confirmed decision register D-01..D-22, resolved questions
Q-01..Q-19, engineering conventions, and deferred/post-R1 scope. The old
pre-consolidation documents remain available in git tag `v0.1.0-rc1`.

Related: [01-project-overview.md](01-project-overview.md),
[02-architecture.md](02-architecture.md),
[04-language-and-compiler.md](04-language-and-compiler.md),
[05-evaluation-and-testing.md](05-evaluation-and-testing.md),
[06-operations-and-reproducibility.md](06-operations-and-reproducibility.md),
[07-security-and-privacy.md](07-security-and-privacy.md),
[08-release-and-demo.md](08-release-and-demo.md).

## 1. Requirements baseline

Requirements are normalized from WEAVE-SRS-001. `FR-*` identifiers come from
SRS Appendix A or are marked `DR-` (derived); `NFR-*` are normalized from SRS
§15–16; acceptance gates A1–A8 are from SRS §18.1, and G9/G10 are derived
integration/quality gates. Priority: **R1** mandatory; **Should** deferrable
with rationale; **Future** outside R1.

### 1.1 Product scope

R1 delivers one complete, inspectable, reproducible workflow:

```text
NL request → DesignSpec (+ assumptions/clarifications) → WEAVE DSL
→ AST → semantic model → canonical IR → interlacement matrix
→ validation report → dobby draft → simulated execution
→ final fabric comparison → 2D/3D inspection → export
```

The minimum vertical slice is a single twill design from a manually supplied
DesignSpec (no SLM) through compile, pattern, validation, draft, simulation and
matrix equality. The creative weaving layer extends the same path with optional
rich DesignSpec fields, additive DSL/IR declarations, deterministic motif
lowering and limitations, realization through the existing pipeline, a separate
`DesignPreview` + SVG and a separate `DesignSession` state machine.

In scope: R1 structures (D-11); configurable software dobby; DSL/AST/IR/matrix/
threading/tie-up/treadling/lift plan/validation reports/execution events/fabric
preview; Python backend + WebGL2-capable frontend + PostgreSQL target +
replaceable artifact storage + versioned API/WebSocket; 2D/3D views; creative
layer; exports `.weave`, ZIP/JSON bundle, PNG/SVG (required per D-16) and CSV
matrix (`Should`, implemented); PDF report (`Should`, deferred).

Explicitly out of scope: physical loom control/hardware protocols, Jacquard,
industrial certification, universal weave support, physical yarn mechanics/FEA,
full cloth physics, multi-layer/double cloth, production machine files,
interactive matrix/draft editing and the correction engine (D-15 waiver).

### 1.2 Functional requirements

| ID | Requirement | Priority / status |
|---|---|---|
| FR-NLP-001..006 | Accept NL weaving description; extract typed DesignSpec; distinguish explicit vs inferred; request clarification; generate candidate DSL from validated DesignSpec; reject model output failing schema/grammar. | R1; implemented/tested locally (deterministic path authoritative). |
| DR-NLP-001 | Deterministic DSL emitter from validated DesignSpec as guaranteed production path; model-authored DSL evaluated separately. | R1 (D-07); implemented. |
| DR-NLP-002 | Record model ID, adapter/version, prompt template, decoding config and output hash per model run. | R1; implemented (`ModelRunProvenance`, hashes only). |
| DR-NLP-003 | Bound repair attempts; never loop indefinitely on invalid model output. | R1; implemented (default 1, max 3). |
| DR-NLP-004 | Training follows local-first or approved D-20 synthetic-only cloud path; record config, dataset hash, adapter and model card. | R1; local smoke + synthetic-only Colab/Kaggle diagnostics delivered; SLM/front-end not selected. |
| DR-NLP-005 | Consistent D-21 Qwen2.5-Instruct 0.5B/1.5B/3B ladder, same tokenizer/prompt/target/splits/harness/seed/recipe; select smallest passing candidate. | Delivered as synthetic diagnostics; not selected; A1 not claimed. |
| FR-DSL-001..004, DR-DSL-001..005 | Deterministic parse; source spans; semantic parameter validation; no host execution; reject unsupported major versions; report unknown fields; report constraint conflicts; preserve multiple diagnostics; units required and unitless density rejected. | R1; implemented/tested locally. |
| FR-IR-001..003, DR-IR-001..004 | Versioned canonical IR; yarn/repeat/structure/constraints/provenance; explicit matrix orientation/encoding; declared repeat separate from expanded dimensions; reproducible provenance; stable canonical hash; immutable IR with separate pattern artifact (D-04). | R1; implemented/tested locally. |
| FR-PAT-001..005, DR-PAT-001..005 | Generate plain, twills, satin/sateen, derived transformations, bounded basket, diamond/herringbone; return matrix/dimensions/repeat/params/generator version/transform history/warnings/hash; never mark valid; reject incompatible repeats instead of resizing. | R1; implemented/tested locally. |
| FR-VAL-001..006, DR-VAL-001..005 | Matrix dimensions/domains; warp/weft float limits; periodic boundaries; symmetry; coordinate findings; valid/invalid/inconclusive; repeat/fundamental; constraint conflicts; stable rule metadata; separate directional reports; draft references/reconstruction before simulation. | R1; 14 pattern + 9 draft/loom + 3 simulation rules implemented/tested locally. |
| FR-COR-001..002, DR-COR-001..002 | Bounded correction candidates; preserve hard constraints and revalidate; original remains; explicit bounds/ranking. | **Deferred (D-15 owner waiver)**; no module/API/UI; not an A1–A8 gate. |
| FR-DRF-001..005, DR-DRF-001..005 | Threading; tie-up/treadling or unsupported mapping; lift plan per pick; reconstruction comparison; loom-profile compatibility; direct lift vs treadle distinction; all refs resolve/ends threaded/legal lifts; capability error with minimum requirement or "unknown within search bound"; per-pick provenance; one treadle per pick (D-05). | R1; implemented/tested locally. |
| FR-SIM-001..006, DR-SIM-001..003 | Legal phases; one pick per cycle; pause/resume/step/reset; reject invalid transitions without partial commit; ordered events; final matrix equality; deterministic replay; reconnect via snapshot+replay; bounded fast-forward. | R1; implemented/tested locally. |
| DR-SIM-004 | Fault injection for testing, disabled by default, never mutates canonical design. | Should; internal simulator test hook only, not API/UI. |
| FR-VIZ-001..004, DR-VIZ-001..005 | 2D matrix; draft components + validation highlights; simplified 3D loom; sync with simulation; zoom/pan/repeat/expanded/cell inspection; yarn colours/stable legend; text/symbol status + non-WebGL fallback; graceful degradation; animation timing never affects correctness. | R1; P7 Done; post-RC revamp preserves workflow. Interactive editing is post-R1 (Q-17). |
| FR-DAT-001..002, DR-DAT-001..005 | Persist source/IR/draft/validation/simulation refs; version artifacts and record versions; relational metadata + large artifacts in replaceable storage; content hashes verified on load; edits create new version; atomic writes; exact draft/profile refs. | R1; implemented/tested locally (SQLite + filesystem store; PostgreSQL-compatible schema/Alembic verified). |
| DR-API-001..006 | `/api/v1` versioned JSON; stable correlation ID; structured errors with findings; async operation ID/status; schema/size limits; WebSocket sequenced events with reconnect/snapshot/duplicate suppression; retrieval endpoints. | R1; implemented/tested locally. |
| FR-EXP-001, DR-EXP-001, DR-EXP-004 | `.weave` DSL export; JSON/ZIP bundle with DesignSpec/IR/pattern/draft/validation artifacts and versioned manifest; PNG/SVG renderings required (D-16/§14.4 governs). | R1; implemented/tested locally. |
| FR-EXP-002, DR-EXP-002 | CSV matrix/draft tables and PDF summary report. | Should; CSV implemented; **PDF deferred** (`422 EXPORT_FORMAT_UNSUPPORTED`). |
| DR-EXP-003 | No loom-specific machine file in R1. | Future / out of scope. |
| DR-SEC-001..005 | Input length limits and no code/template/path evaluation; model has no DB/file/shell/simulator tools and receives no secrets; secrets from env/secret store; rate limits for inference/simulation; single-user local/trusted baseline with auth required before public/multi-user exposure (D-14). | R1 local/trusted; implemented/audited locally. |
| DR-OBS-001/003 | Structured logs with correlation IDs and stage; backup/recovery of design artifacts with re-simulation check. | R1; implemented/tested locally. |
| DR-OBS-002 | Metrics for compile success, validation categories, model latency/errors, draft failures, simulation duration, renderer performance. | Should; basic `/metrics` counters implemented, not release-gating. |
| DR-CRT-001 | Add six optional creative DesignSpec fields; omit when absent so non-creative canonical bytes/hashes and P6 v9/v10 fixtures stay unchanged. | Implemented (D-18). |
| DR-CRT-002 | Add optional creative DSL declarations and IR `creative` section; omit when absent; keep grammar/IR 1.0 for existing output; DSL-safe IDs. | Implemented (D-18). |
| DR-CRT-003 | Model containment for creative fields; untrusted candidate DesignSpec; deterministic emitter authoritative. | Implemented (D-18). |
| DR-CRT-004 | Deterministic motif masks: kinds `grid`, `stripes`, `checker`, `diamond`, `border`; effects `invert`, `warp_over`, `weft_over`, `keep`; frozen palette/`#RRGGBB`. | Implemented (D-19). |
| DR-CRT-005 | Lower motifs/panels onto base matrix; report panel clipping, out-of-bounds panels, motif clipping, repeat expansion as structured limitations; never silently simplify. | Implemented (D-19). |
| DR-CRT-006 | Realize lowered patterns through existing validation → draft → simulation; report failures as limitations. | Implemented (D-19). |
| DR-CRT-007 | Deterministic hash-linked `DesignPreview` and deterministic SVG; separate from pipeline loom simulation and 2D/3D views. | Implemented (D-19). |
| DR-CRT-008 | Deterministic `DesignSession` state machine with clarify/patch/validate/realize/complete/unsupported/failed and ordered history; separate from P5 simulator. | Implemented (D-19). |
| DR-CRT-009 | Deliver `p6-creative-v2` (17,355 synthetic records) and `p6-creative-independent-v1` (680 assistant-authored diagnostic prompts, not acceptance-eligible); preserve historical datasets. | Delivered (D-21); synthetic diagnostics only. |

### 1.3 Non-functional requirements

| ID | Target / requirement | Evidence |
|---|---|---|
| NFR-PERF-01 | DSL parse + semantic validation ≤ 500 ms for programs < 10 KB, excluding model inference. | median 6.21 ms / p95 8.62 ms (9,800-byte DSL). |
| NFR-PERF-02 | Pattern generation for repeats ≤ 64×64 ≤ 1 s on reference CPU. | twill median 10.23 ms / p95 26.05 ms; diamond p95 24.12 ms. |
| NFR-PERF-03 | Deterministic validation ≤ 2 s for patterns up to 256×256 on reference CPU. | worst invalid median 1112.64 ms / p95 1275.68 ms; valid median 162.92 ms / p95 306.43 ms. |
| NFR-PERF-04 | Draft generation ≤ 5 s for supported patterns within configured shaft bound. | 256×256 twill, 4 shafts: median 231.11 ms / p95 239.92 ms. |
| NFR-PERF-05 | Simulation supports ≥ 100 picks step mode plus configurable accelerated mode. | step median 186.68 ms (605 events); accelerated median 188.28 ms (606 events); final matrix matches. |
| NFR-PERF-06 | 2D rendering responsive for 256×256 matrix on reference browser. | live request 15.12 s; zoom 160.8 ms; fit 228.8 ms; headless SwiftShader caveat. |
| NFR-PERF-07 | 3D target 60 FPS with 30 FPS degraded floor for documented reference scene; reduced detail acceptable. | P9 snapshot 60.16 FPS; post-RC on-screen SwiftShader software-LOD 34.59 FPS full suite / 39.51 FPS isolated (above 30 FPS floor; see [05](05-evaluation-and-testing.md) §9.4); no physical-GPU profile. |
| NFR-PERF-08 | Model inference latency measured/reported separately with model, quantization and hardware. | Not applicable to selected deterministic path; P6 diagnostics recorded separately. |

Reliability: failed model call does not corrupt an existing design; failed
compilation creates no draft; failed validation is never success; simulator
faults preserve the last committed whole row with no partial pick; restart marks
active runs `interrupted` rather than complete; backup/restore re-simulates to
matching hashes; concurrent commands to a simulation are serialized.

Maintainability/portability: registry-based modules; core independent of API,
DB, web and ML SDKs; Windows/Python 3.12 verified; SQLite fallback tested;
PostgreSQL/Docker not executed. Scalability: configurable body/prompt/DSL/
string/list/matrix/event/fast-forward bounds with structured 400/413/422
rejection and no silent truncation; viewport-culled fast raster for large
matrices. Usability/explainability: source spans, finding coordinates,
provenance, inspectable artifacts, phase/pick state, accessible/non-WebGL
fallback. Security/operations: see [07-security-and-privacy.md](07-security-and-privacy.md).

### 1.4 Acceptance gates

| Gate | Status |
|---|---|
| A1 Language | **Deferred (future scope); not claimed/passed** (D-22). Human-reviewed seeds 0/300–600; human-authored held-out prompts 0/150–300; DR-01..DR-10 Deferred. Synthetic diagnostics are not acceptance-eligible. |
| A2 Compiler | Evidence complete (local); textile/domain claims provisional. |
| A3 Pattern engine | Evidence complete (local); provisional. |
| A4 Validation | Evidence complete (local); provisional. |
| A5 Draft | Evidence complete (local); provisional. |
| A6 Simulator | Evidence complete (local); provisional. |
| A7 Visualization | Evidence complete (local); headless/SwiftShader perf caveat, no physical-GPU profile. |
| A8 Reproducibility | Evidence complete (local); offline hashes reproduced; backup → fresh restore → reload → re-simulate matched. |
| G9 Integration/data | Complete for local RC with limitations (SQLite/fs tested; PostgreSQL/Docker not executed; D-14 no-auth boundary). |
| G10 Quality/ops | Complete for local RC with limitations (clean-machine/public deployment out of local scope). |

## 2. Phase history (P0–P9)

Plan phases P0–P9 are implementation phases and differ from SRS §20.1
numbering. P0–P9 are Done for the local R1 release candidate `0.1.0`.

| Phase | Outcome | Primary evidence |
|---|---|---|
| P0 — Domain contract & foundation | Decision baseline D-01..D-17 confirmed, domain contracts, golden corpus seed, artifact/canonicalisation boundary, grammar/parser spike, repo/CI/frontend baseline, registries/diagnostics, local model spike. | `tests/domain` (33), `tests/golden`, `tests/dsl`, `packages/domain`, `ml/spike/`; decisions D-01..D-17. |
| P1 — DSL, compiler & IR | Lark 1.3.1 LALR(1) zero-conflict parser, typed AST with spans, semantic analysis, immutable `WeaveIR`, canonical hashing, compiler CLI, 5 golden IRs. | `tests/dsl` (49), `tests/compiler` (32); P1 snapshot 131 tests. |
| P2 — Pattern engine | Frozen generators/formulae, transforms, repeat/fundamental metadata, `PatternArtifact`, `describe()` metrics, 12 golden structure records, 5 golden DSL artifacts. | `tests/patterns` (215); P2 snapshot 346 tests. |
| P3 — Validation engine | 14 pattern rules, DFA/cyclic floats, symmetry modes, repeat validation, constraint conflict classes, immutable hash-linked reports, 15 golden reports, 64×64 benchmark. | `tests/validation` (238), `tests/golden/validations.json`; P3 snapshot 599 tests. |
| P4 — Draft & loom mapping | Signature-grouping threading, heddle splits, canonical lift plan, one-treadle-per-pick tie-up/treadling, seeded profiles (`r1-default`, `dobby-4`, `dobby-8`, `dobby-16`), reconstruction verification, capability errors, 5 golden drafts + capability failure. | `tests/drafts` (81), `tests/golden/p4-drafts.json`; P4 snapshot 680 tests. |
| P5 — Digital loom simulator | Six-operation pick cycle, atomic `BEAT_UP`, commands, events/snapshots/replay/reconnect primitives, fault semantics, simulation rules `VAL-SIM-001..003`, golden traces `plain-2x2-full-run`, `twill-2-2-4x4-full-run`, `twill-2-2-4x4-fault-after-beat-up`. | `tests/simulator` (47), `tests/golden/p5-simulations.json`; P5 snapshot 727 tests. |
| P6 — NL intelligence & SLM | DesignSpec schema, deterministic baseline/emitter, contained gateway, creative layer (`weave-design`), datasets, training/evaluation tooling, synthetic-only model diagnostics; phase Done 2026-12-24 with deterministic path authoritative and SLM/front-end diagnostic closed/not selected. | `tests/language` (81), `tests/design` (46), `tests/training` (39), `packages/language`, `packages/design`, `ml/`; creative commit `a53bf53` (838 tests then); final diagnostic provenance through `b9c80b1`. |
| P7 — Visualization | React 19/Vite workspace with landing/gallery/live studio/designs routes, 2D Canvas matrix, draft/validation/artifact inspectors, 3D clay loom, WebSocket sync, non-WebGL fallback, large-matrix optimization and perf tests. | Commits `8e8baeb` (full workspace/design/motion) and `4aa04b9` (large-matrix optimization + perf tests); 9 Vitest + 5 Playwright E2E at P9 snapshot; NFR-PERF-06/07. |
| P8 — Integration, API, persistence, exports | FastAPI `/api/v1` REST/WebSocket, SQLAlchemy 2 + Alembic `0001_initial`, content-addressed artifact store, orchestration, simulation sessions/recovery, exports, backup/restore, security/observability baseline. | Commit `9c11555`; `tests/api` (54); SQLite fallback + filesystem evidence; PostgreSQL-compatible DDL/Alembic verified, Docker/PostgreSQL runtime not executed. |
| P9 — Hardening, performance, acceptance | Scope reconciliation/version freeze, benchmark suite and report, security audit + medium body-limit fix, reproducibility/recovery check, hardening tests, acceptance evidence, demo/operator/release notes. | Commit `3e0918c`, tag `v0.1.0-rc1`; `tests/hardening` (4); Python 951 passed; frontend build + 9 Vitest + 5 Playwright at RC snapshot. |
| Post-RC — frontend revamp & docs | Landing/About/Guided Demo/Samples/Designs/NotFound pages, app shell, soft-clay character cast, simplified studio start/workspace, mobile fixes, documentation consolidation to this canonical set. Backend/API/DSL/state logic preserved. | See [08-release-and-demo.md](08-release-and-demo.md) and [05-evaluation-and-testing.md](05-evaluation-and-testing.md). |

Cross-phase invariants observed: pattern-only `DEFAULT_REGISTRY` hash
`86cd20a9113e1d8cc226f148c02e546c9564cc6f68a2ad382f232188cda04896`
remained unchanged through P4/P5; draft rule-set hash
`6f15846a53d00b8e05a1e4d90b7bf8c13372f7323c1450cb823f2ba140e1281f`
remained unchanged through P5; simulation rule-set hash
`49ca8b46a7beb4ac1d9c90f62d462a1d1a19b39b5d31b7be7c6742c45b2219c4`
is P5's; P3/P4/P5 golden report/draft/simulation hashes preserved; P9 verified
no changes under `tests/golden`. Test-count progression: P1 131, P2 346, P3
599, P4 680, P5 727, creative layer 838, final P9 snapshot 951 (frontend counts
separate).

## 3. Implementation review and deviations

### 3.1 Deterministic core

- **Canonicalisation/hashing (D-10):** lowercase 64-hex SHA-256 over sorted,
  compact UTF-8 JSON identity documents; no timestamps/volatile fields; IDs are
  prefix + first 24 hex chars (`pat_`, `drf_`, `val_`, `evt_`, `mr_`, `ds_`,
  `dsg_`, etc.). `from_document` recomputes identity and rejects unknown fields
  or tampering.
- **IR boundary (D-04):** SRS §7.4 placed `matrix_ref` in `WeaveIR`, but the
  compiler runs before pattern generation. WEAVE keeps `WeaveIR` immutable with
  declared repeat and `interlacement_spec`, then links `PatternArtifact` by
  `ir_hash`; downstream artifacts link by content hash. Golden IRs in
  `tests/golden/ir` and `tests/golden/ir.json`.
- **SRS illustrative example corrected by D-06/D-11:** standard 2/2 twill is
  `repeat: 4x4, step: 1, warp_over: 2, weft_over: 2`; an `8x8` generated region
  is `dimensions: 8x8`, and `balance: 2/2` is rejected as unknown. Herringbone's
  D-11 `block_width` is the DSL field `block`.
- **Pattern engine:** frozen registry and formulas in
  [02-architecture.md](02-architecture.md) §4.3/§4.5; transformations tile,
  mirror, rotate, reverse, offset (ordered provenance, max 16 steps); block
  composition deferred to v1.1. `describe()` reports topology metrics and
  `domain_review_pending`; it never claims textile validity.
- **Validation:** 14 pattern rules + 9 draft/loom rules + 3 simulation rules
  plus internal `VAL-SYS-001`; findings bounded (`max_coordinates=64`,
  `max_findings_per_rule=256`) with totals preserved; rule-set hashes in report
  identity; `DEFAULT_REGISTRY` remains pattern-only so old goldens stay stable.
- **Drafting:** signature grouping is exact under the single-shaft-per-end,
  one-shed-per-pick model; distinct column signatures = minimum shafts, heddle
  capacity splits groups; distinct lift sets = one treadle per pick; direct lift
  is canonical and always produced, treadle realization is additional. Auto
  selection chooses the smallest seeded profile; shortages are structured
  capability errors, never lossy drafts.
- **Simulator:** `LoomState.phase` uses the SRS enum; operations
  `SELECT_SHED` and `OPEN_SHED` both occur in `SHEDDING`; commit is atomic at
  `BEAT_UP`; `TAKE_UP` advances `fabric_length_picks`; fault sets
  `phase=FAULTED`, `execution_status=ERROR`, run `FAILED`, preserving committed
  whole rows and never claiming completion. `snapshot_interval` default 50;
  `SimulatorOptions.max_picks` default 100 in core while API fast-forward bound
  is `WEAVE_MAX_FAST_FORWARD_PICKS=4096`.

### 3.2 P6 language layer and model experiment

- Implemented T6.1–T6.9: DesignSpec schema/export/normalisation, baseline
  extractor, deterministic emitter, contained `LanguageGateway`, local HF/PEFT
  adapter, evaluation harness, safety/containment controls, creative layer.
- **Decision outcome:** deterministic language path is authoritative. Model and
  front-end diagnostics did not meet D-09 on synthetic diagnostics; the
  experiment is closed/not selected. No model weights, API keys or hosted
  inference are used at request time. 3B training is paused at the synced
  step-200 checkpoint (resumable, no result, pending owner stop/go).
- Full metrics, hashes and provenance are in
  [05-evaluation-and-testing.md](05-evaluation-and-testing.md). Human evidence
  and A1 acceptance are Deferred per D-22 and not claimed. Textile conventions
  remain provisional until DR-01..DR-10 resume.

### 3.3 P7/P8/P9 and post-RC frontend

- P7/P8 work preserved the deterministic core and API contracts while adding
  the browser workspace, headers/limits, persistence/versions, exports,
  WebSocket simulation sync and operational baseline. No P7/P8 scope is invented
  beyond the evidence recorded in [05](05-evaluation-and-testing.md) and
  [08](08-release-and-demo.md).
- P8 deviations from the conceptual architecture: `projects` corresponds to
  as-built `designs`; `design_versions`, `operations`, `idempotency_keys` added;
  conceptual workflow list is narrower than the implemented endpoint superset;
  capability/export semantic errors use `422`, state/idempotency conflicts `409`;
  `pdf` returns `422 EXPORT_FORMAT_UNSUPPORTED`; CSV is implemented.
- P9 security audit found and fixed one medium input-limit bypass (S-1:
  streamed/chunked request bodies without `Content-Length` could bypass
  `WEAVE_MAX_BODY_BYTES`); now buffered and rejected with structured `413`.
  Other findings S-2 (dev-only Compose credentials) and S-3 (in-process
  sessions/rate limits) are accepted for the local/trusted D-14 boundary and
  documented. Full detail in [07-security-and-privacy.md](07-security-and-privacy.md).
- Post-RC frontend revamp: dedicated landing/about/demo/samples/designs/not-found
  routes, new soft-clay character cast, simplified studio start screen and
  workspace primitives, mobile horizontal-overflow fix, and refreshed E2E/
  visual verification. Protected logic files (`lib/matrix.ts`,
  `lib/simulation.ts`, `lib/findings.ts`, and `lib/runOutcome.ts`,
  `state/useSimulation.ts`, `api.ts`, backend) were left unchanged. See
  [08](08-release-and-demo.md).

## 4. Confirmed decision register (D-01..D-22)

All R1 decisions D-01..D-17 were confirmed by the project owner, Aditya Wagh, on
2026-12-15; Q-01..Q-19 were resolved in the same review. D-18/D-19 were
recorded 2026-12-21 for the creative layer (implemented at `a53bf53`). D-20 and
D-21 were confirmed 2026-12-21; D-20 was amended 2026-12-24 to add Kaggle
Notebooks T4 x2 alongside Colab tooling/fallback; D-22 was confirmed 2026-12-24.
Status values: Confirmed, Proposed, Open, Deferred.

### D-01 — Matrix coordinate convention and encoding

**Status:** Confirmed (owner, 2026-12-15). **Decision:** rows index weft picks
(`j`, 0-based, top-to-bottom in display); columns index warp ends (`i`,
0-based, left-to-right); `M[j,i] = 1` means warp end `i` passes over weft pick
`j`; `0` means weft over warp; canonical encoding is `warp_over=1`; origin is
first pick/first end; only renderers map matrix coordinates to screen. Plain
2×2 reference is `10` / `01` (`M[j,i]=1` iff `(i+j) mod 2 == 0`). Orientation
is recorded in IR/artifacts, never inferred from layout. Any alternative would
require a single conversion boundary and regenerated goldens.

### D-02 — Float definition and boundary semantics

**Status:** Confirmed (2026-12-15); domain review remains required for final
textile acceptance (deferred D-22). **Decision:** warp float = maximal run of
`L` consecutive `1`s in a column; weft float = maximal run of `L` consecutive
`0`s in a row; length is counted in crossings/intervals. A run violates limit
`K` iff `L > K`; exact `K` is legal. First violating coordinate is the
`(K+1)`-th crossing; full span is reported. Warp/weft limits are independent;
normalized IR always stores `max_float_warp` and `max_float_weft`. Periodic
validation checks the fundamental repeat cyclically with wrap-around and reports
whether the span crosses the repeat boundary; finite/expanded validation checks
the expanded matrix linearly; reports may include both scopes. Boundary modes:
`linear`, `cyclic`, `both` (default); `require_periodic_repeat=true` upgrades
`linear` to `both`. DFA states `q0`, `q1..qK`, `qReject`; cyclic runs cap
reported length at cycle size `n` (uniform cycle length `n`, never `2n`).

### D-03 — Repeat and fundamental-period semantics

**Status:** Confirmed (2026-12-15). **Decision:** a generator receives a
declared repeat unit (`p×e`) and optional generated dimensions (`P×E`), then
returns the matrix, declared repeat and computed fundamental repeat (smallest
period actually generated, when computable). A generated region is accepted if
it is an exact tiling of the declared repeat and the declared repeat is a whole
multiple of the fundamental period. An 8×8 generated region from a 4×4
fundamental 2/2 twill is valid and reports a 4×4 fundamental inside an 8×8
expansion. Incompatible dimensions produce a diagnostic; the generator never
silently resizes. IR stores declared repeat and dimensions separately; the
fundamental repeat lives only in `PatternArtifact`. A smaller fundamental than
declared produces an `info` finding, not an error, unless a constraint requires
the declared repeat to be fundamental.

### D-04 — IR vs generated-pattern artifact boundary

**Status:** Confirmed (2026-12-15). **Decision:** keep compiled IR immutable and
split artifacts: `WeaveIR` → `PatternArtifact` → `DraftArtifact` →
`ValidationReport`(s) → `SimulationRun` → `DesignBundle`. `WeaveIR` declares
structure repeat and `interlacement_spec` dimensions/encoding but no matrix
reference; `PatternArtifact` references `ir_hash` and adds fundamental repeat.
Downstream artifacts never mutate IR and link by content hash. Rejected
alternative: mutable IR filled after pattern generation (complicates hashing,
versioning and single source of truth).

### D-05 — Draft generation and treadle model

**Status:** Confirmed (2026-12-15): R1 accepts any executable draft that
reconstructs the matrix, with one treadle per pick. **Decision:** for a
single-shaft-per-end dobby with one shed per pick, a matrix is realizable iff
ends with identical column lift signatures share a shaft; different signatures
cannot share a shaft. Minimum shafts = number of distinct column signatures
(plus splits forced by heddle capacity). Deterministic construction: group ends
by identical column signature; assign one shaft per signature in deterministic
first-occurrence order; split groups exceeding `heddle_capacity` into multiple
shafts with the same signature; thread each end; for each pick, lift all shafts
whose signature has `1` (including all split shafts); produce canonical direct
lift plan; if treadle realization is required/supported, create one treadle per
distinct lift set with tie-up equal to that set and treadling = treadle ID per
pick; shortage of shafts/treadles is a capability error with exact
required/available counts; never drop lifts or merge distinct sets. Direct lift
plan is always produced; treadle realization is additional; `auto` falls back
to direct-only when treadle capacity is unavailable, recording a warning.
Conventional draft aesthetics (point/straight draw, style-based shaft
minimization) and multiple simultaneous treadles are not R1 requirements
(Q-03). **LoomProfile defaults (Q-09):** 2–24 shafts, 0–24 treadles, optional
heddle capacity and reed width, max 4096 picks, 256×256 max repeat,
`supports_direct_lift_plan` and `supports_treadle_tie_up`; narrower profiles
produce capability errors, never clamping.

### D-06 — DSL surface and grammar freeze

**Status:** Confirmed (2026-12-15); grammar v1.0 frozen before dataset
generation. **Decision:** declarative small surface with no loops, functions,
imports, host expressions or free-form metadata. Frozen rules:

- lowercase keywords; identifiers `[A-Za-z_][A-Za-z0-9_]*`; double-quoted UTF-8
  strings with defined escapes; no interpolation.
- comments `//` to EOL and non-nesting `/* ... */`.
- `weave <design-id> version <grammar-version> { ... }`; version is grammar
  version; unsupported major rejected.
- `repeat` and `dimensions` use a single `WxH` token (`4 x 4` is a syntax
  error); `repeat` is declared tile, `dimensions` is requested generated region;
  no arithmetic parsing.
- `warp_over`/`weft_over` replace ambiguous `balance: 2/2`; twill uses `step`,
  `warp_over`, `weft_over`, `direction: right|left`.
- physical quantities are number + unit. Frozen units: `cm`, `ends_per_cm`,
  `picks_per_cm`, `tex`, `denier` (normalized to tex), `crossings`. No unitless
  density. Palette keys frozen: `black`, `white`, `grey`, `red`, `orange`,
  `yellow`, `green`, `blue`, `navy`, `purple`, `brown`, `gold`, `beige`, `cream`;
  colours are palette keys or `#RRGGBB`, unknown names are errors.
- typed `constraints`: `max_float_warp`/`max_float_weft` (crossings),
  `symmetry` enum `none|vertical|horizontal|both|point` (Q-15),
  `require_periodic_repeat` boolean, optional positive `max_shafts`/`max_treadles`
  (0 valid for lift-plan-only targets).
- ordered `transform` block with `tile`, `mirror`, `rotate`, `reverse`, `offset`;
  block composition deferred to v1.1.
- typed `metadata` string fields; unknown fields are errors everywhere in v1,
  including metadata (Q-14). Semicolons optional; fields newline-terminated;
  lists comma-separated.
- SRS `repeat: 8x8, step: 2, balance: 2/2` example is illustrative only;
  standard 2/2 twill is `repeat: 4x4, step: 1, warp_over: 2, weft_over: 2`, with
  `dimensions: 8x8` for an expanded region.

### D-07 — SLM role: DesignSpec extraction plus validated DSL path

**Status:** Confirmed (owner, 2026-12-15); deterministic emitter is guaranteed
path; model-authored DSL optional and gated by D-08/D-09. **Decision:** SLM
performs schema-constrained DesignSpec extraction with provenance. A
deterministic DSL emitter converts validated DesignSpec into the frozen grammar
and is always available. The model is still trained/adapted on DSL targets;
model-authored DSL is evaluated behind the same parser/semantic/structural/
capability checks and may be enabled only on meeting the approved validity
threshold. No model path bypasses validation or becomes authority for textile
correctness. This satisfies the two-stage contract (FR-NLP-005, SRS §6.3/§6.6)
without letting syntax failures block the deterministic pipeline; model-DSL
syntax/semantic validity is reported separately from the deterministic emitter.

### D-08 — Model family, size and inference deployment

**Status:** Confirmed (2026-12-15) as benchmark candidate ladder and selection
process; amended by D-20/D-21 (owner, 2026-12-21) to one family
`Qwen2.5-Instruct` 0.5B/1.5B/3B. **Decision:** benchmark a consistent
`Qwen2.5-Instruct` ladder — `Qwen2.5-0.5B-Instruct` (low-memory candidate),
`Qwen2.5-1.5B-Instruct` (quality candidate), `Qwen2.5-3B-Instruct` (larger
quality candidate) — using the same tokenizer, prompt template, target format,
data splits, evaluation harness and LoRA/QLoRA recipe. P0 `SmolLM2-1.7B-Instruct`
alternative remains historical spike evidence only and is not part of the D-21
family-consistent bake-off. Select the smallest model meeting D-09 thresholds
plus creative diagnostics with acceptable local serving/latency on the
documented reference hardware. LoRA/QLoRA only; no full fine-tuning or
from-scratch training; 7B+ training/inference requires a separate explicit owner
decision. Optional cloud-assisted LoRA/QLoRA training and synthetic-only
evaluation sweeps are allowed only under D-20 for synthetic/curriculum data;
local-only training remains default/fallback. Local inference uses HF
Transformers or quantized GGUF behind the adapter; no hosted inference
dependency at request time; local inference remains first-class. If no candidate
meets quality gate, improve data/emitter or select smallest passing candidate;
never weaken thresholds; cloud training is not a runtime inference path.

### D-09 — Numeric acceptance thresholds

**Status:** Confirmed (owner, 2026-12-15); R1 release gate; thresholds unchanged
and never lowered to fit hardware. **Confirmed R1 thresholds:**

| Metric | Threshold |
|---|---|
| DesignSpec schema validity on supported held-out prompts | ≥ 95% |
| Exact normalized DesignSpec match on in-scope held-out prompts | ≥ 85% |
| Unsupported structure/parameter accepted as supported | 0 (hard fail) |
| DSL parse + semantic validity | 100% deterministic emitter, or ≥ 95% if model-authored DSL is required |
| Clarification precision (requests judged necessary) | ≥ 80%; recall tracked |
| End-to-end compile success on supported requests | ≥ 90% |
| p95 inference latency on documented reference hardware (one bounded repair) | planning ceilings ≤ 15 s for 1.5B 4-bit path and ≤ 8 s for 0.5B path |
| 3D sync | displayed phase/pick match backend at every event boundary in 100% of asserted transitions; visual regression tolerance defined in testing strategy |

Any threshold change requires recorded rationale and must not be made by tuning
on held-out results. Reference environment is the documented Windows 11 /
i5-11320H / 8 GB RAM / GTX 1650 4 GB workstation (or approved cloud diagnostic
hardware for synthetic-only runs, reported separately). On synthetic diagnostic
runs, candidate failures remain failures (see [05](05-evaluation-and-testing.md));
A1 on human-authored held-out data is Deferred per D-22 and not claimed.

### D-10 — Canonical units and serialization/hashing

**Status:** Confirmed (owner, 2026-12-15). **Decision:** normalize physical
quantities to one internal system: length in `cm`; warp density in
`ends_per_cm`; weft density in `picks_per_cm`; linear density in `tex` (or
integer deci-tex); float counts in `crossings`; matrix indices 0-based; colours
palette key or lowercase `#RRGGBB`. No unitless density; reject NaN, infinity,
negative dimensions, unsupported units. Numeric values affecting hashes are
integers or canonical decimal strings, not binary floats (avoids cross-platform
formatting drift). Canonical JSON: UTF-8, lexicographically sorted keys, no
insignificant whitespace, explicit schema/version, no timestamps/volatile
fields (RFC 8785 acceptable if number rules fit; otherwise documented integer/
string subset). Hash is SHA-256 over canonical bytes; artifact IDs link to
hashes; matrices use versioned canonical form (metadata + row strings such as
`"0101..."`); future binary containers must keep canonical header/hash rules.
R1 supports exactly one warp and one weft system; multi-layer/multi-system is
deferred.

### D-11 — R1 structure definitions

**Status:** Confirmed (owner, 2026-12-15); formulas frozen in R1 registry.
**Frozen R1 set:**

| Family | Variant(s) | Parameters | Definition |
|---|---|---|---|
| Plain | `plain` | `repeat`, colours | `M[j,i] = 1` iff `(i+j) mod 2 == 0`; minimum 2×2; repeat even ≥ 2×2 |
| Basket | `2/2` | `repeat`, fixed 2×2 blocks | `M[j,i] = plain(floor(j/2), floor(i/2))`; minimum 4×4; whole multiple of 4×4 |
| Twill | `2/2`, `2/1`, `3/1` | `repeat` n, `step` s, `warp_over` k, `weft_over`, `direction` | right: `((i - s*j) mod n) < k`; left: `((i + s*j) mod n) < k`; 2/2 = n4/s1/k2; 2/1 = n3/s1/k2; 3/1 = n4/s1/k3; repeat multiple of n×n; `step` must be 1 |
| Satin/sateen | 5-end move 2; 8-end move 3 | `repeat` n, `move` s, `face` warp/weft | warp-faced: `M[j,i] = 0` iff `(i - s*j) mod n == 0`, else 1; weft-faced complement; repeat exactly n×n |
| Diamond | derived from twill base | base twill params, `repeat` n, `block` | 2n×2n block mirror: `D = [[T, mirror_cols(T)], [mirror_rows(T), mirror_rows(mirror_cols(T))]]`; repeat multiple of 2n×2n; `block` must equal n (default n) |
| Herringbone | derived from twill base | base twill, block width b (default 4; DSL field `block`) | repeat width 2b, height n; even column blocks base direction, odd blocks reversed (`i_local = i mod b`); repeat multiple of 2b×n; seam golden-tested |

Deferred and not R1 claims: rib (no authoritative definition in SRS), broken
twill (`Should`), arbitrary satin moves, 1/3 and 3/3 twills, multi-layer
structures. Standard 2/2 twill is n=4, s=1, k=2; SRS 8×8/step-2 example is
illustrative only (Q-04). Registry rejects unknown names/unsupported parameter
combinations rather than guessing. Domain review may correct a formula only
through recorded decision change and golden-matrix update (DR-01..DR-10
Deferred per D-22).

### D-12 — 3D visualization abstraction and performance scene

**Status:** Confirmed (owner, 2026-12-15). **Decision:** R1 3D view is a
simplified mechanism visualization, not physical cloth simulation: loom frame,
warp sheet, shafts/heddles, reed and fabric region as simplified geometry; shaft
movement, weft insertion path, beat-up and take-up animate from logical
simulation events; fabric preview primarily a generated weave texture/plane
driven by the matrix, with optional tube/ribbon geometry only for small previews
(e.g. ≤ 32×32 or ≤ 64×64); no yarn compression, friction, elasticity or tension
modeling and no physical-accuracy claim. Camera orbit/zoom/pan/reset/presets;
phase/pick/status conveyed by text and symbols. Performance degrades via
LOD/instancing/capped preview; 2D fallback if WebGL unavailable. Reference
scene: 1280×720, 60 FPS target with 30 FPS degraded floor on documented
reference browser. 2D matrix/draft workspace is inspection/view plus manual DSL/
DesignSpec input; interactive matrix/draft editing is post-R1 (Q-17).

### D-13 — Simulation step granularity and session/concurrency model

**Status:** Confirmed (owner, 2026-12-15). **Decision:** logical simulation
advances through six ordered operations per pick: select shed → open shed →
insert weft → beat up → take up → advance. Persisted `LoomState.phase` uses the
SRS §11.2 enum; `SELECT_SHED` and `OPEN_SHED` both occur during `SHEDDING`;
events may carry finer `operation` labels. Pick row commits atomically at
`BEAT_UP`; `TAKE_UP` advances fabric position/`fabric_length_picks`; `ADVANCE`
increments pick index or completes the run. Committed rows are whole and never
silently rolled back; a fault after beat-up leaves the cycle incomplete and
requires completion or explicit interrupted status, never false completion.
`step` advances one complete pick (six operation events; internal transitions
still emitted for animation/inspection); separate `step_phase` is optional/
testing-only. `pause` takes effect at the next safe phase boundary; `resume`
continues; `reset` returns to initial state for the same draft/profile/options
(retaining prior event history); `fast_forward` executes up to a configured pick
bound. Simulation session is owned by one API process for R1; state persisted
after each pick or configurable batch; events appended with monotonic sequence
numbers. Multi-worker deployment requires a DB-backed session/worker model and
is not assumed. `LoomState.current_shed` is derived from shaft positions +
threading, never an independent contradictory list; `weft_inserted` is a phase
guard, not a fabric record; committed matrix is authoritative. On fault
`LoomState.phase = FAULTED` and `execution_status = ERROR` (no separate
`FAULTED` execution status), run `FAILED`; completion compares reconstructed
final matrix with draft-expected matrix and mismatch fails the run. Defaults:
event retention configurable; R1 default keeps events for 100 runs or 30 days,
whichever is shorter; snapshots every 50 picks; multi-worker sessions post-R1.

### D-14 — Persistence, auth and deployment baseline

**Status:** Confirmed (owner, 2026-12-15): R1 single-user/local; authentication
deferred until public exposure. **Decision:** R1 is single-user,
local/trusted-network deployment: one API worker, one PostgreSQL database (target),
filesystem artifact store behind interface (S3-compatible adapter seam), Docker
Compose for local/demo. No user accounts, login, OAuth or multi-tenant project
authorization in R1 critical path. Deployment binds to localhost/trusted
interfaces by default and documents that untrusted-network exposure requires
authentication first. If publicly exposed, authentication + per-project
authorization become a **release blocker**, not an optional enhancement.
Artifact writes: temp file → hash → atomic rename → DB transaction; objects are
immutable and content-addressed. Alembic migrations; backup/restore documented.
Event/snapshot retention defaults configurable. Multi-user sessions, horizontal
workers and hosted object storage are post-R1. Local SQLite + filesystem store
are the executed configuration; PostgreSQL/Docker runtime was not executed in
the reference environment.

### D-15 — Correction engine scope

**Status:** Confirmed (owner, 2026-12-15): correction **deferred from R1**;
owner explicitly waives SRS §19.1 inclusion for R1. **Decision:** correction
engine is not in R1 critical path and not an A1–A8 acceptance gate. FR-COR
remains `Should`; no correction UI/API/module required for R1. If scheduled
later, it must be a bounded candidate generator changing only documented soft
parameters, re-running the full validator, ranking only hard-constraint-
satisfying candidates, preserving the original artifact, showing what changed,
recompiling/revalidating every accepted candidate, bounding iterations/time with
a documented objective, and never silently relaxing hard constraints. Re-opening
requires a new decision and phase plan.

### D-16 — Export formats and envelope

**Status:** Confirmed (owner, 2026-12-15). **Decision:**

- **`.weave`:** UTF-8 WEAVE DSL source, exact file extension, no hidden
  container.
- **JSON export bundle:** ZIP container `<design>-<version>.weave.zip` with
  `manifest.json` plus canonical JSON artifacts for DesignSpec, IR, pattern,
  draft, validation reports and simulation summary. Manifest lists each entry's
  path, media type, schema/artifact version, SHA-256 and source artifact ID.
  Canonical full export for small and large designs; individual artifacts may
  also be returned as JSON, not a substitute for the bundle contract.
- **Event logs:** excluded by default (size/privacy); included as `events.json`
  only with `include_events=true` and caller authorization.
- **CSV:** matrix rows and selected draft tables (`Should`; implemented).
- **PNG/SVG:** 2D matrix/draft renderings (`Required`; SVG must be true vector
  rendering, not embedded PNG).
- **PDF report:** design/validation/simulation summary (`Should`; deferred;
  API returns `422 EXPORT_FORMAT_UNSUPPORTED`).
- **No loom-specific machine file in R1.**
- No secrets, credentials or full user prompts in export by default; redact or
  omit restricted fields and record omission in manifest.

Resolution Q-16: owner confirmed 2026-12-15 that the more specific §14.4 export
table governs: PNG/SVG 2D renderings required R1 exports; CSV and PDF report
remain `Should`. ZIP chosen because 256×256 matrices + drafts + findings +
renders are too large/heterogeneous for one JSON; hash manifest keeps entries
independently addressable and reproducible. Exact manifest schema and entry
names frozen in P8.

### D-17 — Reference compute envelope and training adaptation

**Status:** Confirmed (owner, 2026-12-15): local-only training default/fallback.
**Amended by D-20 (2026-12-21; provider update 2026-12-24).** **Measured
machine:** Intel i5-11320H, 8 GB RAM, NVIDIA GTX 1650 4 GB VRAM, ~118 GB free
disk, Windows 11, Python 3.12, CUDA 12.1. **Decision — reference training
envelope:** local LoRA/QLoRA for models up to 1.5B parameters; sequence length
≤ 768, batch size 1, gradient accumulation/checkpointing; `Qwen2.5-0.5B-Instruct`
first local target; `Qwen2.5-Instruct` 1.5B/3B candidates form family-consistent
ladder under D-21. Optional cloud-assisted LoRA/QLoRA training and synthetic-only
evaluation sweeps via Google Colab CLI/cloud GPU (e.g. T4/L4/A100/H100;
Linux/macOS, Windows via WSL2/Linux runner) are approved under D-20 for
synthetic/curriculum data only; 2026-12-24 amendment adds Kaggle Notebooks T4 x2
(approx. 30 GPU-h/week, 12 h sessions) alongside Colab tooling/fallback. Never
upload human-authored held-out prompts, human-reviewed seeds, private/user data,
secrets, API keys or Kaggle/OAuth tokens. Local inference stays first-class; no
hosted inference dependency at request time; deterministic core/stages fully
offline and import no ML libraries. Prohibited: full fine-tuning, training from
scratch, multi-GPU local training; 7B+ requires separate explicit owner decision.
**Data budget:** originally 2,500–5,000 synthetic prompts; expanded by D-21 for
`p6-creative-v2` to ~12,000–20,000 synthetic prompts (delivered 17,355);
300–600 human-reviewed prompts and 150–300 held-out human-authored prompts
unchanged; split by underlying specification; human-authored count remains 0
and must never be fabricated. A1 acceptance blocked on human data at D-17 time;
D-22 (2026-12-24) deferred human evidence/A1 and domain review to future scope
(not claimed/passed; budgets and never-upload/never-fabricate rules unchanged).
**Adaptation method:** LoRA/QLoRA only, reproducible pinned config, dataset hash,
adapter and model card; cloud runs additionally require hashed dataset bundles,
manifest/hash verification, synthetic provenance enforcement, adapter/result
download, retention/cost/session cleanup (D-20). Deterministic DSL emitter
remains guaranteed path; model-authored DSL evaluated separately (D-07). If
training fails/misses gate: use smallest passing model, improve data/emitter, or
few-shot adaptation; local-only fallback; optional cloud only under D-20 for
synthetic/curriculum; never upload human/private data; report honestly and
require new owner decision before further scope, 7B+ or hardware change. Keep
weights/datasets/artifacts out of Git. Hardware recommendation: add second 8 GB
RAM module if free slot exists.

### D-18 — Creative DesignSpec/DSL/IR additive extension

**Status:** Confirmed for creative weaving layer (recorded 2026-12-21;
implemented and tested). **Problem:** creative requests carry product intent
(application, physical size, colourways, motifs, panels, finishing/construction)
not captured by the original structure-only DesignSpec/DSL/IR, while adding
fields must not break non-creative canonical hashes/bytes/fixtures. **Decision
— extend existing contracts additively and optionally:**

- **DesignSpec:** `schema_version` stays `"1.0"`; add six optional creative
  fields: `application`, `physical_dimensions`, `colourways`, `motifs`,
  `panels`, `construction`. When absent they are omitted from canonical
  documents and the model contract compact projection/target, leaving
  non-creative canonical bytes/hashes unchanged.
- **Creative identifiers:** motif, panel and colourway IDs are DSL-safe
  identifiers matching `^[A-Za-z_][A-Za-z0-9_]*`.
- **DSL:** additive optional declarations `design`, `physical`,
  `colourway <id>`, `motif <id>`, `panel <id>`, `construction`; deterministic
  emitter emits them only when corresponding creative fields exist, so
  non-creative DSL output and golden hashes remain byte-identical.
- **IR:** optional `creative` section on `WeaveIR`, populated from creative
  DSL/DesignSpec data and omitted entirely when absent. `ir_version` stays
  `"1.0"` for existing output; readers accept 1.x grammar/IR versions.
  Non-creative canonical IR bytes/hashes unchanged.
- **Model containment:** compact projection/target include creative fields when
  explicit; model still produces only untrusted candidate DesignSpec with
  provenance/clarifications/unsupported items; deterministic emitter remains
  authoritative; no model path bypasses schema, grammar, semantic or capability
  validation.
- **Motif vocabulary (schema level):** kinds `grid`, `stripes`, `checker`,
  `diamond`, `border`; effects `invert`, `warp_over`, `weft_over`, `keep`;
  structured bounded declarative data, never executable code.

Rationale: preserves R1/P6 evidence while allowing a deep weaving-specific
creative layer on the same deterministic contracts. Optional
omission-when-absent is the compatibility mechanism; no schema/grammar/IR
version bump for existing non-creative artifacts. Rejected alternatives: major
version bump/fork (breaks fixtures/hashes, migration cost); creative data only
in free-form metadata (untyped, unvalidated, not lowerable); required creative
fields with defaults (changes canonical hashes). Validation: golden regression
must prove non-creative DesignSpec canonical hashes, DSL bytes and IR hashes
unchanged and P6 v9/v10 fixtures valid; creative round-trip and negative tests
cover new fields. Any future change to canonical creative serialisation needs
its own compatibility review.

### D-19 — Creative lowering, capability limitations, DesignSession and two-layer preview

**Status:** Confirmed for creative weaving layer (recorded 2026-12-21;
implemented and tested). **Problem:** creative intent (motifs, colourways,
panels, application context) must be realized deterministically without a second
pattern/draft/simulation engine, without silently simplifying unrealizable
intent, and without overloading the P5 simulator state machine or conflating
loom view with higher-level design preview. **Decision:**

- **New package `weave-design` (`weave_design`):** depends on `weave-domain`,
  `weave-dsl`, `weave-compiler`, `weave-patterns`, `weave-validation`,
  `weave-drafts`, `weave-simulator`, `weave-language`. `weave-language` stays
  independent of `weave-design` (no reverse dependency).
- **Deterministic motif masks:** resolve `MotifSpec` definitions into explicit
  masks for kinds `grid`, `stripes`, `checker`, `diamond`, `border` with effects
  `invert`, `warp_over`, `weft_over`, `keep`; mask/colour resolution is
  deterministic and uses frozen palette/`#RRGGBB` rules.
- **Creative lowering:** compose placements onto base structure matrix from the
  P2 pipeline. Panels are placed/tiled and clipped to the fabric region; motifs
  not referenced by any panel are tiled over the whole fabric. Creative intent
  is never silently simplified or rejected: panel clipping, out-of-bounds
  panels, motif clipping (non-tiled motif larger than panel), and repeat
  expansion are reported through structured actionable `CapabilityLimitation`
  records (`code`, `scope`, `severity`, `alternative`, `details`) and warnings
  alongside the lowered pattern. Realization reuses existing pipeline: lowered
  `PatternArtifact` flows through validation → draft generation → loom
  simulation; validation/draft capability/loom/simulation failures become
  structured limitations, not crashes or silent passes.
- **Two-layer visualization:** keep existing pipeline-driven loom simulation view
  (pattern → draft → simulation → 2D/3D) separate from the higher-level
  deterministic creative design preview. `DesignPreview` is a hash-linked
  artifact built by `weave-design` from lowered interlacement, yarn/colourway/
  motif colours, panel placement, application/construction context and
  limitations, with deterministic SVG renderer. It does not replace or alter P5
  simulator or D-12 3D reference scene.
- **Separate design session:** `DesignSession` is a deterministic state machine
  in `weave-design` (interpretation → clarification → patch/update → validation
  → realization → completion, with unsupported/failed states and ordered history
  events/snapshots). It wraps the contained `LanguageGateway`, re-emits and
  recompiles patched specs deterministically, records append-only events and
  snapshots, and outputs spec/DSL/IR, realization, preview and limitations. It
  is separate from the P5 simulator state machine/session manager, not a second
  loom simulator.
- **Scope adjustment:** creative weaving layer (creative DesignSpec/DSL/IR,
  motif/colour/placement preview, DesignSession) is in scope as an in-progress
  extension, not deferred post-R1. Interactive matrix/draft editing (D-12/Q-17),
  physical/3D garment rendering and unrelated post-R1 items remain deferred.

Rationale: reuses proven deterministic core and artifact chain so creative
output stays validated, reproducible and hash-linked while capability limits
stay explicit and simulator/loom-view contracts are preserved. Rejected:
extending P5 simulator into a design editor/session; parallel pattern generator
for motifs (duplicates validation/draft/topology guarantees); rejecting any
design with unattainable placement/limit (hides partial intent, poor
diagnostics); mandating creative IR fields (breaks D-18 preservation).
Validation: creative unit/integration tests for motif masks,
placement/tiling/clipping limitations, no-op when non-creative,
validation/draft/simulation failure limitations, preview determinism/SVG,
DesignSession transitions (clarify, patch/update, unsupported, failure,
completion); non-creative golden hashes unchanged. Implemented/tests pass;
838 tests at commit `a53bf53`; P6 v9 manifest/evidence preserved and
`p6-creative-v1` manifest added.

### D-20 — Optional cloud-assisted training and synthetic-only evaluation sweeps

**Status:** Confirmed (owner Aditya Wagh, 2026-12-21), amending D-17 and Q-19;
**amended 2026-12-24** to add Kaggle Notebooks T4 x2. Local-only training
remains default/fallback; cloud compute is optional, training/evaluation-sweep
only, synthetic/curriculum data only. **Decision:**

- **Allowed:** optional cloud-assisted LoRA/QLoRA training and synthetic-only
  evaluation sweeps via Google Colab CLI/cloud GPU (Linux/macOS; Windows via
  WSL2 or Linux runner; T4, L4, A100, H100) and, per the 2026-12-24 amendment,
  Kaggle Notebooks T4 x2 (approx. 30 GPU-h/week, 12 h sessions) for long
  synthetic-only runs; Colab tooling/fallback remains available. Local
  inference remains first-class.
- **Never upload:** human-authored held-out prompts, human-reviewed seeds,
  private/user data, secrets, credentials, API keys or Kaggle/OAuth tokens.
  Human-authored held-out evaluation stays local/controlled. Synthetic
  provenance is enforced before upload (manifest/generator provenance checks).
  Assistant-authored independent diagnostic sets are synthetic diagnostic data,
  not human data.
- **Human-data requirements unchanged:** 300–600 human-reviewed seeds and
  150–300 human-authored held-out prompts remain budgets; both 0 today; never
  fabricate or relabel human data. At D-20 time A1 was blocked on human data;
  D-22 (2026-12-24) later deferred human evidence/A1 acceptance and
  DR-01..DR-10 domain review to future scope (not current-phase blockers; A1 not
  claimed/passed; budgets unchanged). Synthetic/curriculum/assistant-authored
  independent diagnostics are not acceptance-eligible. D-09 thresholds not
  weakened.
- **Local inference/containment unchanged:** no hosted inference dependency at
  request time; local inference first-class; deterministic core/stages fully
  offline, no ML library imports. Cloud compute is for training and synthetic-only
  evaluation sweeps; hosted runtime inference requires a separate owner decision.
- **Adaptation/model scope:** LoRA/QLoRA only; no full fine-tuning or
  from-scratch; 7B+ requires separate explicit owner decision (not approved).
  Candidate family remains `Qwen2.5-Instruct` 0.5B/1.5B/3B per D-21 with same
  tokenizer/prompt/target/split/harness/recipe; staged smoke then full bake-off
  and smallest-passing selection.
- **Provenance/safety/retention/cost:** pin dependencies/configs; hashed
  dataset bundles with manifest/hash verification; verify synthetic provenance;
  download/verify adapters/results locally; never commit weights/adapters/raw
  data; credentials/API keys outside repo; datasets/kernels private with
  manifest/hash verification; apply retention and cleanup so cloud temp
  data/caches/artifacts are deleted after verified download; record cost/session
  duration and clean up sessions. Delivered Colab tooling:
  `ml/training/colab_train.py`, `ml/training/colab/remote_train.py`,
  `ml/training/colab/remote_bootstrap_template.py`,
  `ml/training/colab/requirements-colab.txt`, runbook
  `ml/training/COLAB_TRAINING.md`, `tests/training/test_colab_training.py`
  (29 passed at that point), synthetic-only guard, deterministic bundle/hash
  verification, `--dry-run`, real lifecycle with session stop in `finally`.
  Dry-runs succeeded for real v1 smoke configs and v2 0.5B config (safety counts
  15,587 train / 1,768 validation / 680 independent; synthetic-only true;
  hashes verified). Real Colab T4 v1 smokes and v2 triage runs executed via
  pinned CLI path on native Windows; tooling also runs on WSL2/Linux/macOS.
- **D-21 delivery status recorded in D-20:** `p6-creative-v2` (17,355 synthetic
  records), `p6-creative-independent-v1` (680 assistant-authored diagnostic
  prompts), smoke/full Qwen2.5-Instruct configs, runbook/tooling, local 100-step
  pipeline smoke on `p6-creative-v1` (3,959 records) delivered; historical
  `p6-synthetic-v9` (3,647 records) and `p6-creative-v1` preserved. Real Colab
  T4 v1 smokes and fair 0.5B/1.5B v2 triage diagnostics completed; 1.5B triage
  winner; full v2 training/evaluation completed but failed quality gates
  (synthetic diagnostics only). 3B fallback started 2026-12-24 and paused at
  synced step-200 checkpoint (resumable; no 3B result; pending owner stop/go).
  P6 Done 2026-12-24: deterministic language path authoritative; SLM/front-end
  diagnostic closed synthetic only/not selected; reports/provenance committed
  through `b9c80b1`; no active Kaggle runs. Owner-directed Groq/Gemini
  front-end diagnostic and official hybrid evaluation completed as synthetic
  diagnostics only; both failed D-09 gates and 85–90% target. Human evidence/A1
  and DR-01..DR-10 deferred by D-22.
- **Kaggle amendment (owner, 2026-12-24):** T4 x2, approx. 30 GPU-h/week, 12 h
  sessions, long synthetic-only runs alongside Colab existing tooling/fallback;
  prior Colab run provenance unchanged, no Colab run relabelled as Kaggle.
  Same guardrails: synthetic/curriculum/assistant-authored diagnostic data only;
  never upload human data/secrets/tokens; LoRA/QLoRA only; local inference
  first-class; deterministic core offline; D-09 unchanged; 7B+ separate
  decision; Kaggle credentials/API keys outside repo; private datasets/kernels
  with manifest/hash verification. Hosted runtime inference excluded; retention/
  cost/session cleanup and local verification still apply. **Modal and Azure
  remain not approved**; any further provider switch requires D-20 update with
  these guardrails. Delivered tooling:
  `ml/training/kaggle_eval_kernel_template.py`, `--frontend-prompts` and
  frontend metadata in `ml/evaluation/evaluate.py`,
  `ml/training/colab_eval.py`,
  `ml/training/colab/remote_eval_bootstrap_template.py`; tests in
  `tests/language/test_language_evaluation_harness.py`. Private Kaggle assets
  use manifest/hash verification (e.g. `frontend_prompts_full_gemini_v1.json`
  SHA-256 `fb7c5380af94aac3b16fc6b8753d15e93b8be36a7d170f50ff9f7616748bb5bd`;
  private dataset `adityawagh1904/weave-p6-15b-gemini-eval-assets`).

Rationale: allows larger synthetic LoRA/QLoRA runs and fair multi-candidate
comparisons on cloud GPUs when 4 GB VRAM is the bottleneck while keeping
privacy/containment, human-data requirements, local inference and thresholds
intact. Rejected: local-only indefinitely (still fallback but insufficient for
expanded corpus/bake-off); unrestricted cloud training or hosted runtime
inference (incompatible with privacy/containment; separate decision needed);
cloud training including human/private data (never permitted); full fine-tune/
from-scratch or 7B+ without separate owner decision.

### D-21 — Expanded creative synthetic dataset and consistent Qwen2.5-Instruct multi-candidate strategy

**Status:** Confirmed (owner Aditya Wagh, 2026-12-21). Delivery status:
data/tooling/local-smoke complete; real Colab T4 v1 smokes and fair 0.5B/1.5B
v2 triage diagnostics complete; 1.5B triage winner; full v2 training/evaluation
failed `exact_match` and `latency_p95` on synthetic diagnostics only (not A1
evidence); 3B fallback paused at synced step-200; Groq/Gemini front-end
diagnostic and official hybrid evaluation completed synthetic-only, failed D-09
gates and 85–90% target, closed/not selected; P6 Done as phase (2026-12-24);
P7/P8/P9 Done for local RC `0.1.0`; human evidence/A1 and DR-01..DR-10
Deferred per D-22. **Decision — expanded corpus `p6-creative-v2`:**

- **17,355 synthetic records**; manifest
  `ml/data_generation/manifests/p6-creative-v2.manifest.json`; raw data under
  gitignored `datasets/raw/p6-creative-v2/`.
- Split **15,587 train / 1,768 validation**; **2,890 groups** (2,599 train /
  291 validation); **0 shared groups**; **2,632 unique semantic specs**;
  **12,099 creative records (69.71%)** and **5,256 legacy records**; statuses
  **14,666 `ok` / 1,363 `clarify` / 1,326 `unsupported`**; validation covers all
  categories (minimum 27); `creative_unseen` **423 records / 70 groups**, all
  in validation; **17,355 unique prompts**; 4–8 phrasings/group (mean 6.01), 8
  prompt styles, 224 template families; all 20 motif kind×effect combinations;
  2,781 multi-motif records; 2,634 multi-panel records; 1,074 self-contained
  `creative_update` records with `previous_prompt`/`update_patch` covering all
  29 patch keys; deterministic `training_stream` of 4,868 records covering all
  2,599 train groups; every record provenance `synthetic=True`,
  `ai_authored=True`, `human_authored=False`, `human_reviewed=False`,
  `acceptance_eligible_human_heldout=False`.
- Hashes: manifest file SHA-256
  `2114375ffbfb4a216b823a6c867ee72639440a08f9088e4f236869dca0f68b6f`; dataset
  hash `8d76df1a115a37bec33ca7992a22188aaa64a1f14032325a40c4894c18501567`;
  train split `cc873060f379410a99d58f281ad3c39c310f8a2fc3a4a3dc36db1c402d03ede90`;
  validation split `bb0cebe5a568b0f63a8287b208e9091cf653265b05f98aeec87f77cedf64ead5`.
- Historical `p6-synthetic-v9` (3,647 records) and `p6-creative-v1` (3,959
  synthetic records) preserved, not overwritten.
- **Independent creative diagnostic set `p6-creative-independent-v1`:** 680
  assistant-authored diagnostic prompts, 170 disjoint groups, 4 dedicated
  template styles / 76 template families, disjoint spec universe; raw under
  gitignored `datasets/raw/p6-creative-independent-v1.jsonl`; manifest
  `ml/data_generation/manifests/p6-creative-independent-v1.manifest.json`. All
  19 creative categories, all creative fields, all 20 motif kind×effect combos,
  multi-motif/multi-panel, all 4 panel region patterns, updates, clarify/
  conflict/unsupported, unseen combos; zero overlap with v2 train+validation;
  statuses 608 `ok` / 44 `clarify` / 28 `unsupported`. **Diagnostic only, not
  human acceptance-eligible**; never used for training or threshold tuning.
  Manifest SHA-256
  `b006be586fe4b3454d9cab938ad817aae4f48373b7fbf47ffa78b0ba80e05177`;
  `file_hash` `b71c68a04f6c95dea3d0b3b2fd9e5a1b962878f090bb683cc328ca7d51504213`;
  `file_sha256` `730e5b159b315a6635b7ac4745027729380438201c91b8ba46acb286d18aa5bc`.
- **Consistent ladder/configs:** `Qwen2.5-Instruct` 0.5B/1.5B/3B with same
  tokenizer, prompt template, target/schema contract, data splits/training
  stream, evaluation harness, seed (`20261221`) and LoRA/QLoRA recipe. Smoke
  configs `p6-creative-qwen05b-lora-smoke-v1.json`,
  `p6-creative-qwen15b-qlora-smoke-v1.json` (100 steps, 20 validation + 20
  creative independent eval cases, synthetic `p6-creative-v1`, seq_len 512/
  max_new_tokens 192). Triage configs
  `p6-creative-qwen05b-lora-triage-v2.json`,
  `p6-creative-qwen15b-qlora-triage-v2.json` (triage-diagnostic only: 800
  steps, 100 validation cases, max_new_tokens 384, no independent eval,
  synthetic v2). Full configs `p6-creative-qwen05b-lora-v2.json`,
  `p6-creative-qwen15b-qlora-v2.json`, `p6-creative-qwen3b-qlora-v2.json`
  (max_steps 2000 / one epoch, grad_accum 8, seq_len 1536, max_new_tokens 768
  to cover v2 targets up to 631 tokens, eval/save every ~200, validation_limit
  400, independent_eval_limit 680, independent dataset
  `p6-creative-independent-v1`). `precision=auto` uses FP16 on Turing GPUs
  (GTX 1650/Colab T4) and BF16 only on compute capability ≥8. LoRA/QLoRA only;
  no full fine-tuning/from-scratch; 7B+ separate owner decision.
- **Triage-first v2 bake-off (owner direction, 2026-12-22):** run 0.5B triage
  then 1.5B triage on synthetic v2; triage is diagnostic only, never D-09/A1
  acceptance evidence; run full v2 recipe only for triage winner; train 3B only
  if both 0.5B and 1.5B fail quality gates. Current Colab account allowed one
  active T4 assignment; L4/A100 allocation rejected for quota/entitlement;
  Kaggle T4 x2 later approved via 2026-12-24 D-20 amendment; Modal and Azure
  remain not approved; further switch needs D-20 update with same guardrails.
- **Run-history essentials:** Colab websocket disconnect recovery, remote log/
  artifact snapshot download and `recover_remote` step; split train/eval
  sessions (`colab_train.py --skip-eval`, `colab_eval.py` with bootstrap
  template); exact cross-session resume via `checkpoint_state.pt` (optimizer,
  scheduler, GradScaler, RNG, shuffled order/position, counters, history,
  early-stop state, elapsed time) with monitor sync; resumable evaluation via
  `evaluate.py --save-state/--resume-state` atomic per-case state with partial
  context/jobs validation; evaluation gateway timeout fix (`--timeout-seconds`
  default 180, validated 1..900, recorded in controls/resume state, propagated
  by Colab tooling; D-09 latency thresholds/measurement unchanged; earlier
  polluted reports superseded by clean reruns). T4 outage temporarily blocked
  1.5B triage; no reports/checkpoints fabricated; tooling committed/pushed
  (`e2c6d84`, `0ba9069`, `d0896a3`, `e61ed18`, `25b806c`, etc.). 0.5B triage
  clean diagnostic: schema 0.9529, exact supported 0.8471, exact all 0.79, E2E
  compile 0.9412, creative exact 55/67, clarification P/R 0.9231/1.0, unsupported
  hallucinations 0/3, emitter 1.0, latency mean 9.362 s / p95 20.308 s; gates
  before failure: exact_match false, latency false. 1.5B triage clean
  diagnostic: schema 0.9529, exact supported 0.9176, exact all 0.82, E2E 0.9529,
  creative exact 61/67, clarification 1.0/0.9167, unsupported 0/3, emitter 1.0,
  latency mean 18.377 s / p95 33.48 s; only latency failed. **1.5B NF4 QLoRA
  selected triage winner on quality** (better exact, creative exact,
  clarification precision, E2E; equal schema); same prereq gate failures on
  latency and synthetic-only status. 1.5B triage training: Colab T4, 800/800
  steps, 4,285.34 s, 0.1867 steps/s, 485.17 tok/s, 6,400/15,587 examples
  (2,079,113 tokens, 41.06% epoch), best val loss 0.003815 at step 800, no
  early stop, peak VRAM 6.764 GB, 18,464,768 trainable params (2.0356%).
  Local 100-step smoke (Qwen2.5-0.5B FP16 LoRA on `p6-creative-v1`, GTX 1650):
  peak VRAM 2.715 GB, 8.8M trainable params, train 667.8 s; val loss 0.9148
  (step 25) → 0.5222 → 0.3920 → 0.3621 (step 100); diagnostic eval on 30-case
  slice: schema 0.8571, exact supported 0.3929, E2E 0.6071, emitter 1.0,
  unsupported 0/2, creative exact 0/7, creative field presence 0%, latency mean
  4.29 s / p95 8.66 s — underfit pipeline smoke, not quality/D-09/A1 evidence.
- **Full 1.5B training/eval (2026-12-24):** selected 1.5B winner trained on full
  `p6-creative-v2` (Qwen/Qwen2.5-1.5B-Instruct, 4-bit NF4 QLoRA, 15,587 train
  records; 1,949 steps/epoch; early stopping patience 2, min_delta 0.0; stopped
  early at step 1200; best step 900 val_loss 0.002287; resumed exactly from
  step 1000 after session loss; train_seconds 6685.8; non_finite_steps 0;
  selected adapter = best, SHA-256
  `4428c0620e8fc4ad76c9de43101a6d23635f663702d4e0aaf6db81b01007cbc2`;
  result/provenance commits `fd3e838`, `ml/training/results/p6-creative-qwen15b-qlora-v2.json`
  + `.provenance.json`; eval commit `6adc4a0`). Synthetic diagnostics only,
  `acceptance_eligible_human_heldout=false`, `a1_acceptance_status=fail`.
  Validation 400 cases / 333 supported: schema 0.991, exact supported 0.9369
  (exact all 0.885), E2E compile 0.991, creative exact 276/293, unsupported
  hallucinations 0, clarification P/R 1.0/0.975, emitter 1.0 (333/333), latency
  mean 19.196 s / p95 39.137 s. Quality checks except latency PASS; latency_p95
  FAIL (limit 15 s); `quality_thresholds_met=false`. Independent 680 cases /
  608 supported / 680 creative: schema 0.9605, exact supported 0.3882 (exact all
  0.3691), E2E 0.9589, creative exact 276/680, unsupported hallucinations 0,
  clarification P/R 0.9318/0.9318, emitter 1.0 (608/608), latency mean 24.78 s
  / p95 61.875 s (model p95 57.822 s). Failed exact_match (<0.85) and
  latency_p95 (>15 s); `quality_thresholds_met=false`. Both 0.5B and 1.5B fail
  quality gates, so 3B fallback started 2026-12-24 using
  `p6-creative-qwen3b-qlora-v2.json` with shared recipe/resumable workflow; later
  cleanly paused at synced step-200 checkpoint to free T4 for front-end
  diagnostic (3B not in progress; resumable; no 3B result; pending owner
  stop/go). Tooling milestones: `2d984eb` chunked resume upload, `2039ddd`
  chunked adapter upload for eval, `15128f9` eval sync Windows lock resilience.
- **Owner-directed Groq/Gemini front-end diagnostic (synthetic only; optional
  host-side query normalizer before 1.5B SLM, not a UI layer; no threshold/
  acceptance changes):** Groq/Gemini API keys outside repo; provider-configurable
  `ml/inference/groq_normalizer.py` with guardrails/fallback/key-pool rotation.
  Two 60-case Groq smokes: first mixed (exact 30/60 vs baseline 27/60, schema/E2E
  40/54 vs 50/54); refined prompt/guardrails with `gpt-oss-120b`: exact 39/60 vs
  27/60, supported exact 37/54 vs 25/54, schema/E2E 50/54, 0 unsupported
  hallucinations, emitter 1.0; latency included transient 429 waits, later fixed;
  reports committed. Full 1080-case Gemini normalization artifact completed
  (`gemini-3.5-flash-lite`, prompt version `weave-groq-query-normalizer-1.0`,
  1080 records: 608 passthrough / 364 ok / 108 fallback / 0 errors, SHA-256
  `fb7c5380af94aac3b16fc6b8753d15e93b8be36a7d170f50ff9f7616748bb5bd`;
  gitignored at `ml/out/p6-creative-qwen15b-qlora-v2-groq-frontend/frontend_prompts_full_gemini_v1.json`).
  Kaggle 2×T4 smoke passed; full Kaggle kernel
  `adityawagh1904/weave-p6-gemini-eval-full` COMPLETED (elapsed 17168.3 s /
  ~4 h 46 m, 2× Tesla T4, torch 2.6.0+cu124, validation 400 + independent 680
  jobs rc=0). Report SHA-256: validation
  `3dc286c33610059523cccee5d4abaca5e1a7a6cc419f55e336030e3bdcf63aee`,
  independent `a5f7e4efcc952f6c99ff32ed9adb29aade634313105a4c9f312f0ae9316dcc1c`;
  asset hashes: frontend `fb7c5380...`, bundle
  `d5327ec5e61c816b6abbce59c6e89c53fc999cedace446f0917de60de504a39c`, adapter
  `4428c062...`; provenance
  `ml/training/results/p6-creative-qwen15b-qlora-v2-gemini-frontend.eval.provenance.json`;
  reports `ml/evaluation/results/p6-creative-qwen15b-qlora-v2-gemini-frontend-validation.json`
  and `...-gemini-frontend-independent-eval.json`. Final Gemini validation:
  schema 0.8919, exact supported 0.8108, exact all 0.7575, E2E 0.8799, creative
  exact 246/293, unsupported 0/27, clarification P/R 0.9070/0.975, emitter 1.0,
  latency mean 20.761 s / p95 49.577 s (model p95 39.886 s);
  `quality_thresholds_met=false`, `a1_acceptance_status=fail` (PASS
  unsupported/clarification/emitter; FAIL schema/exact/E2E/latency). Final
  Gemini independent: schema 0.9145, exact supported 0.5411, exact all 0.5118,
  E2E 0.8487, creative exact 427/680, unsupported 0/28, clarification P/R
  0.4878/0.9091, emitter 1.0, latency mean 25.505 s / p95 58.48 s (model p95
  53.685 s); `quality_thresholds_met=false`, `a1_acceptance_status=fail` (PASS
  unsupported/emitter; FAIL schema/exact/E2E/clarification precision/latency).
  Full Gemini does not meet D-09 gates or 85–90% target.
- **Deterministic hybrid router:** `ml/inference/hybrid_frontend.py`
  (`ROUTER_VERSION = weave-hybrid-router-1.0`) routes only guardrail-ok +
  unstructured (not field list, <6 key=values, ≤2000 chars) + creative-cue
  prompts to normalized prompts; artifact
  `frontend_prompts_full_hybrid_v1.json`: 1080 records (291 normalized / 789
  baseline routes); validation 400: 327 identical to Gemini + 73
  `router_passthrough` reverted; independent 680: 0 differences (hybrid
  independent accuracy identical to full Gemini). Private assets dataset
  `adityawagh1904/weave-p6-15b-hybrid-eval-assets`; official kernel
  `adityawagh1904/weave-p6-hybrid-frontend-eval` COMPLETED (elapsed 16468.98 s /
  ~4 h 35 m, started 2026-12-24T12:32:00Z, finished 2026-12-24T17:06:29Z,
  2× Tesla T4, validation 400 + independent 680 jobs rc=0). Report SHA-256:
  validation `2be1a3f9283a6c64e3f4c85a814be57c4f2ec45a5e99d6ab8f6ea93f3271e5d3`,
  independent `52f0f469b800c51f7607c0c9f38c7bb01791d0f9280103be77f773c5b86f7acc`;
  asset hashes frontend
  `53e1b80a2ef032856e9883ddeaa475d1cb06c02f4f473086a4a01e7d596a8156`, bundle
  `4204489283a557cec0ece8ee99dd2aacb18cfd60aff6b52cf0b435f80d1b0351`,
  adapter `4428c062...`; provenance
  `ml/training/results/p6-creative-qwen15b-qlora-v2-hybrid-frontend.eval.provenance.json`;
  reports `...-hybrid-frontend-validation.json` and
  `...-hybrid-frontend-independent-eval.json`. Official hybrid validation:
  schema 0.9189, exact supported 0.8468, exact all 0.8000, E2E 0.9129, creative
  248/293, clarification P/R 0.9500/0.9500, emitter 1.0, latency mean 19.480 s
  / p95 48.465 s (model p95 38.850 s); official hybrid independent: schema
  0.9145, exact supported 0.5411, exact all 0.5118, E2E 0.8487, creative
  427/680, clarification 0.4878, emitter 1.0, latency mean 24.520 s / p95
  56.269 s (model p95 52.313 s); both `quality_thresholds_met=false`,
  `a1_acceptance_status=fail`. Official reports replace earlier offline
  reconstruction as authoritative. Synthetic diagnostic only, not acceptance
  evidence; experiment closed/not selected; 3B remains paused pending owner
  stop/go; no active Kaggle runs.
- **Selection rule:** choose smallest `Qwen2.5-Instruct` candidate passing D-09
  plus creative diagnostics with acceptable local serving/latency on documented
  hardware. Do not weaken D-09, choose larger model merely for leaderboard
  margin, or introduce request-time hosted inference. If none passes, improve
  data/recipe or report honestly; human data/A1 evidence deferred per D-22,
  budgets and never-fabricate rules unchanged. Human-reviewed 300–600 and
  human-authored held-out 150–300 remain 0; never fabricate/relabel/upload
  synthetic data as human; human-authored held-out evaluation stays
  local/controlled. Synthetic/curriculum/assistant diagnostics never
  acceptance-eligible. Rationale: creative layer implemented/tested at
  `a53bf53` (838 tests); expanded balanced corpus and independent diagnostic set
  address underfitting/coverage and confounded cross-family comparisons without
  weakening gates. Rejected: retaining only `p6-creative-v1` (coverage/
  underfitting risk); mixing model families (confounded comparison); jumping to
  7B/full fine-tune (separate owner decision required; prohibited); substituting
  fabricated/human prompts (A1 requires genuine human data; owner deferred rather
  than substituted).

### D-22 — Owner deferral of human evidence and domain review; current diagnostic direction (2026-12-24)

**Status:** Confirmed (owner, 2026-12-24). **Decision:** human-reviewed seed set
(300–600 prompts), human-authored held-out prompt set (150–300 prompts) and
DR-01..DR-10 textile domain review are deferred to **future scope** and are
**not active blockers for the current phase**. Living status/blocker/
next-action/acceptance sections record these as `Deferred (future scope)`; **A1
acceptance is not claimed or passed**, remains pending future scope. This does
not change D-17/D-20/D-21 data budgets or D-09 thresholds, does not claim human
data exists (still 0/300–600 reviewed and 0/150–300 held-out; never fabricated
or relabelled), and does not relax never-upload rules for human-authored
held-out prompts, human-reviewed seeds, private/user data, secrets or
credentials. Textile formulas/golden data remain provisional and must not be
claimed domain-validated. When resumed, existing
`ml/data_generation/HUMAN_DATA.md` workflow and the domain review checklist
(DR-01..DR-10; preserved in tag `v0.1.0-rc1` and summarized in
[05](05-evaluation-and-testing.md)) apply unchanged. **Current run status
(2026-12-25):** P6 Done as a phase (2026-12-24), deterministic language path
authoritative, SLM/front-end diagnostic experiment closed as synthetic
diagnostic only and not selected, reports/provenance through `b9c80b1`, no
active Kaggle runs, A1 not claimed/passed, human data/A1 and DR-01..DR-10
Deferred, D-09 unchanged, synthetic diagnostics not acceptance-eligible. 3B
fallback training not in progress; cleanly paused at synced step-200 checkpoint
(`ml/out/colab/p6-creative-qwen3b-qlora-v2/synced/checkpoints/step-200`,
preserved; resumable; no 3B result; pending owner stop/go). P7 commits
`8e8baeb`/`4aa04b9`, P8 commit `9c11555`, P9 local release candidate `0.1.0`
tagged `v0.1.0-rc1` at `3e0918c` (PostgreSQL/Docker runtime not executed).
Owner-directed Groq/Gemini front-end diagnostic is summarized in D-21: optional
host-side query normalizer before 1.5B SLM, not a UI layer; synthetic diagnostic
only; no threshold/acceptance changes; keys/credentials outside repo; Kaggle
Gemini and hybrid kernels COMPLETED, both failed D-09 gates and 85–90% target;
hybrid validation below baseline, independent identical to Gemini; official
reports authoritative; no active Kaggle runs. These are synthetic diagnostic
results/experiments only, not acceptance evidence; front-end experiment not
selected; 3B paused pending owner stop/go. Rationale: deferrals keep deferred
data/domain-review obligations explicit and honest; P6 closed as phase;
P7/P8/P9 Done for local RC (no public deployment claim). Guardrails unchanged:
D-09 thresholds, local inference first-class, deterministic offline core, never
upload/fabricate human data, no full fine-tune/from-scratch/7B+ without separate
decision.

## 5. Resolved questions (Q-01..Q-19)

| ID | Question | Resolution |
|---|---|---|
| Q-01 | Any valid executable draft or conventional hand-weaving drafts? | D-05: any executable draft that reconstructs the matrix. |
| Q-02 | Which basket/rib, satin/sateen, diamond and herringbone definitions? | D-11: frozen R1 registry; rib and broken twill deferred. |
| Q-03 | Multiple treadles per pick? | D-05: one treadle per pick in R1. |
| Q-04 | 8x8/step-2 twill meaning? | D-11: illustrative only; 2/2 = n4/s1/k2; 8x8 is a generated region. |
| Q-05 | Must the SLM generate DSL? | D-07: deterministic emitter is acceptable and guaranteed; model-authored DSL is optional and gated. |
| Q-06 | Numeric A1/A7/model thresholds? | D-09: thresholds confirmed. |
| Q-07 | Single-user or multi-user? | D-14: single-user local/trusted; auth before public exposure. |
| Q-08 | Canonical units and colour vocabulary? | D-06/D-10: frozen unit table and palette/hex rules. |
| Q-09 | Exact LoomProfile capability set? | D-05: 2–24 shafts, 0–24 treadles, optional heddle capacity, reed width, max 4096 picks, max 256x256 repeat; direct-lift and treadle flags. |
| Q-10 | PDF/CSV required? | D-16: CSV/PDF optional; PNG/SVG required. |
| Q-11 | 3D reference scene and visual tolerance? | D-12: 1280x720, 60 FPS target/30 FPS floor, LOD, 2D fallback; visual tolerance in testing. |
| Q-12 | Event retention and snapshot defaults? | D-13: 100 runs/30 days, snapshot every 50 picks, configurable. |
| Q-13 | Validate fundamental, expanded, or both? | D-02/D-03: both scopes; periodic and linear reports. |
| Q-14 | Unknown optional DSL fields: warning or error? | D-06: error in v1, including metadata. |
| Q-15 | Symmetry typed mode or boolean? | D-06: typed enum none/vertical/horizontal/both/point. |
| Q-16 | §14.4 PNG/SVG vs Appendix A Should? | D-16: §14.4 governs; PNG/SVG required; CSV/PDF optional. |
| Q-17 | 2D draft editor or inspector? | D-12: inspect/view only in R1; editing post-R1. |
| Q-18 | Is correction mandatory? | D-15: deferred with explicit owner waiver. |
| Q-19 | Cloud/remote GPU training approved? | D-17 as amended by D-20 (owner, 2026-12-21; provider amendment 2026-12-24): optional cloud-assisted LoRA/QLoRA training and synthetic-only evaluation sweeps via Google Colab CLI/cloud GPU (Linux/macOS; Windows via WSL2 or Linux runner; T4/L4/A100/H100) and, per the 2026-12-24 amendment, Kaggle Notebooks T4 x2 (approx. 30 GPU-h/week, 12h sessions; Colab remains existing tooling/fallback) are approved for synthetic/curriculum data only; never upload human-authored held-out prompts, human-reviewed seeds, private/user data, secrets, API keys or Kaggle/OAuth tokens; Kaggle credentials/API keys stay outside the repo; datasets/kernels private with manifest/hash verification. Local-only training remains the default/fallback; local inference remains first-class with no request-time hosted inference dependency; deterministic core stays offline; LoRA/QLoRA only; 7B+ requires a separate explicit owner decision; Modal/Azure remain not approved; human data requirements/A1 and D-09 thresholds unchanged. |

## 6. Engineering instructions and change control

### 6.1 Non-negotiable rules

- Deterministic modules own correctness; model output, prompts, DSL, creative
  declarations and uploaded artifacts are untrusted data until schema, grammar,
  semantic and capability checks pass.
- Do not silently simplify intent: clarifications, unsupported items, structured
  findings and capability limitations must be surfaced.
- Preserve artifact immutability, version fields and hash-linked provenance;
  timestamps and volatile metadata never enter logical identity.
- No arbitrary host-language execution, I/O, shell, templates, imports or
  reflection in DSL or model outputs.
- Core packages never import FastAPI, SQLAlchemy, HTTP clients, frontend code or
  model SDKs. `weave-language` never depends on `weave-design`. Creative extras
  remain optional/additive with byte/hash compatibility when absent.
- Do not weaken D-09 thresholds, fabricate/relabel/upload human data, or claim
  A1/domain review passed. Never commit secrets, tokens, credentials, model
  weights/adapters/checkpoints, raw datasets or generated artifacts.
- Frontend gives immediate visual feedback only; authoritative validation and
  simulation state come from the backend. WebGL absence must not block
  inspection.
- Golden updates are explicit, reviewed changes; never auto-regenerate expected
  outputs to make a failing test pass.

### 6.2 Module boundaries

```text
apps/web  ──HTTP/WS──>  apps/api  ──>  packages/*
                                  ──>  ml/inference (adapter only)

packages/domain        <- base types/units/errors (no package deps)
packages/dsl           -> domain
packages/compiler      -> domain, dsl
packages/patterns      -> domain, compiler
packages/drafts        -> domain, compiler, patterns
packages/validation    -> domain, compiler, patterns, drafts (read-only)
packages/language      -> domain, dsl, compiler (independent of design)
packages/simulator     -> domain, patterns, validation, drafts
packages/design        -> domain, dsl, compiler, patterns, validation, drafts,
                          simulator, language
packages/visualization -> domain, compiler, patterns, drafts, simulator
```

Generators, validators, transformations and loom backends register through
explicit interfaces. The simulator consumes a compiled draft, never a raw
prompt. Inter-module payloads are schema-validated/versioned.

### 6.3 Definition of done

A task/phase is done only when its required tests pass and evidence is linked
(test report, benchmark, commit, artifact hash); status dashboards record only
verified claims; acceptance gates remain unpassed while evidence is missing;
hardware limits may change training method/model size but never functional scope
or validation strictness. Documentation links evidence rather than asserting
"done". A change to a decision updates the register, requirements, architecture,
affected plans and goldens in the same change (see §7).

## 7. Decision change procedure

1. Propose a change with the specific ambiguity/evidence, exact wording,
   rationale, alternatives, risks and affected requirements/phases/artifacts.
2. Record owner confirmation and date; do not silently edit confirmed decisions.
3. If hashes, goldens, corpus or public contracts change, state the
   compatibility/migration rule and regenerate affected evidence explicitly.
4. Update requirements/architecture/instructions/plans and check docs links,
   fences and decision references (`scripts/check_docs.py`).
5. Never claim a gate or acceptance result that the measured evidence does not
   support; deferred items remain visibly deferred.

## 8. Deferred and future scope

### Deferred from R1 (not claimed)

- **A1 language acceptance, human evidence and DR-01..DR-10 domain review** —
  Deferred (future scope) per D-22; human data counts remain 0; synthetic
  diagnostics are not acceptance-eligible; textile formulas/goldens provisional.
- **Correction engine** — D-15 owner waiver (`Should`); not an A1–A8 gate.
  Reopening requires a new decision and phase plan.
- **PDF summary report** — `Should`, deferred (`422`); CSV matrix implemented.
- **Fault injection as product feature** — internal disabled-by-default test
  hook only.
- **Broken twill, rib, arbitrary satin moves, 1/3 and 3/3 twills, multi-layer/
  double cloth, Jacquard, machine files** — outside frozen R1 registry.
- **Interactive matrix/draft editing, correction UI** — post-R1 (Q-17).
- **PostgreSQL/Docker runtime and clean-machine install** — schema/DDL/Alembic
  verified, but not executed in the reference environment.
- **Authentication/TLS/public deployment** — D-14 local/trusted baseline only.
- **Physical-GPU browser profiling and full frontend dependency/license audit**
  — follow-ups before public distribution.
- **3B training / SLM/front-end experiment** — paused/closed; 3B checkpoint
  preserved at step 200; no result; pending owner stop/go. Deterministic
  language path is authoritative.

### Likely post-R1 sequence and extension principles

1. Resume human-reviewed seed collection (300–600) and human-authored held-out
   evaluation (150–300) locally/controlled; complete DR-01..DR-10 domain review
   and correct any provisional textile formulas through recorded decisions and
   golden updates. Never upload/fabricate human data.
2. If model work is reopened: continue under D-08/D-09/D-17/D-20/D-21
   guardrails, smallest passing model, synthetic-only cloud for training/eval
   sweeps, no request-time hosted inference without separate owner decision.
3. Storage/deployment hardening: run PostgreSQL + Docker Compose, clean-machine
   install, shared session/rate-limit store for multi-worker operation (D-13/
   D-14), authentication/per-project authorization/TLS before public exposure.
4. Capability expansion behind versioned contracts: interactive editing and
   correction engine (new decision), broken twill/rib/multi-layer structures
   through recorded registry/golden changes, additional export formats,
   physical-GPU visual regression profile and full frontend security/license
   review.
5. Extension principles: additive/optional schema evolution with hash
   compatibility, explicit capability limitations, deterministic core re-use
   (no parallel pattern/draft/simulation engine), bounded inputs, evidence
   before claims.

### Decision triggers

- A proposed threshold change with rationale not derived from tuning on held-out
  results.
- Any change to confirmed decisions D-01..D-22.
- Any change to canonical creative serialisation or artifact/grammar/IR major
  versions.
- Any public/multi-user deployment or hosted inference dependency.
- Any training provider beyond Colab/Kaggle T4 x2 (Modal/Azure not approved) or
  model size 7B+.
- Any golden/expected-value regeneration or resolution of a deferred domain
  claim.
- Any reopening of correction, interactive editing, multi-layer structures or
  A1 acceptance work.

## 9. Documentation workflow

The canonical documentation set is `README.md` plus the eight numbered files
in `docs/`. Old pre-consolidation files (architecture, requirements, decisions,
per-phase evidence, P6 reports, operator/demo/security/benchmark/reproducibility
reports, release notes/checklist, testing, domain review checklist, future
plans, instructions, etc.) are preserved in git tag `v0.1.0-rc1`; their
technical content was consolidated here and in the companion documents rather
than deleted without a trace. `scripts/check_docs.py` validates local Markdown
links, code-fence balance, presence of all canonical documents, definitions
`### D-01`..`### D-22`, and that every referenced `D-nn`/`Q-nn` is defined.
