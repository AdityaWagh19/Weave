# WEAVE — Requirements Baseline

This document normalizes the requirements in WEAVE-SRS-001 into an actionable,
traceable register. It does not replace the SRS. `FR-*` identifiers are taken
from SRS Appendix A unless marked `DR-` (derived requirement). `NFR-*` identifiers
are normalized from SRS §15–16. Acceptance gates A1–A8 are from SRS §18.1;
gates `G9`/`G10` are derived integration/release gates.

Status: R1 baseline. All R1 decisions were confirmed on 2026-12-15; textile
formulas still require the domain-review evidence recorded in D-11. The
creative weaving layer (D-18/D-19, recorded 2026-12-21; implemented and
tested) adds optional creative fields and a higher-level
design preview/DesignSession on top of this baseline without changing
non-creative artifact bytes/hashes. D-20 (optional cloud-assisted training) is
Proposed and not active; it does not change D-17/Q-19 unless explicitly
approved.

## 1. Product scope (MVP = R1)

R1 must deliver one complete, inspectable, reproducible workflow:

```text
NL request → DesignSpec (+ assumptions/clarifications) → WEAVE DSL
→ AST → semantic model → canonical IR → interlacement matrix
→ validation report → dobby draft → simulated execution
→ final fabric state comparison → 2D/3D inspection → export
```

The minimum demonstrable vertical slice is a single twill design processed with a
manually supplied DesignSpec (no SLM required) through compile, pattern,
validation, draft, simulation and matrix equality. The SLM, full structure
registry, visualization and persistence broaden this slice into R1.

The creative weaving layer (implemented, D-18/D-19) extends the same path for
natural-language creative weaving requests: rich DesignSpec (application,
physical dimensions, colourways, motifs, panels, construction) → additive
creative DSL/IR → deterministic motif masks and lowering with structured
capability limitations → existing validation/draft/simulation → higher-level
DesignPreview. It coexists with the existing pipeline-driven loom simulation
(pattern → draft → loom simulation → 2D/3D) rather than replacing it.

### In scope

- R1 structure families (D-11): plain, 2/2 basket, twill 2/2, 2/1 and 3/1,
  5-end and 8-end satin/sateen, diamond and herringbone via documented
  transformations. Rib, broken twill and multi-layer are deferred.
- Configurable software dobby with shafts, heddles, treadles/tie-up and reed
  abstractions.
- DSL, AST, IR, interlacement matrix, threading, tie-up, treadling, lift plan,
  validation report, execution event log and fabric preview.
- Web application: Python backend, WebGL2-capable frontend, PostgreSQL,
  replaceable artifact storage, versioned APIs and WebSocket events.
- 2D matrix/draft views and simplified synchronized 3D loom view.
- Creative weaving layer (implemented, D-18/D-19): optional additive creative
  DesignSpec fields, creative DSL declarations and IR `creative` section,
  deterministic motif masks (grid/stripes/checker/diamond/border; effects
  invert/warp_over/weft_over/keep), creative lowering with capability
  limitations, realization through the existing pipeline, higher-level
  deterministic DesignPreview + SVG renderer, and separate DesignSession state
  machine.
- Exports: `.weave`, JSON, PNG and SVG required (D-16; §14.4 governs); CSV
  and a human-readable PDF report are `Should`.

### Out of scope

Physical loom control, hardware protocols, Jacquard, industrial certification,
universal weave support, physical yarn mechanics/FEA, full cloth physics,
multi-layer/double cloth, production machine files.

## 2. Actors and primary use cases

| Actor | Use case |
|---|---|
| Requester | Submit NL brief; review extracted spec, assumptions and clarifications; run the pipeline; inspect and export. |
| Domain reviewer | Approve structure definitions, float/draft conventions and golden matrices. |
| Engineer | Inspect DSL/IR/validation artifacts; configure loom profiles and limits. |
| ML engineer | Build datasets, fine-tune/evaluate the SLM, monitor inference quality. |
| QA | Run golden, property, integration, end-to-end and performance suites. |

Primary use cases: UC-1 interpret a request; UC-2 compile a DSL program; UC-3
generate and validate a structure; UC-4 generate and verify a draft; UC-5 execute
and replay a simulation; UC-6 inspect/compare artifacts; UC-7 export/reload;
UC-8 diagnose an unsupported or unrealizable design.

## 3. Functional requirements

Priority: **R1** = mandatory; **Should** = may be deferred with rationale;
**Future** = outside R1. "Phase" refers to `../plans/` phase numbers. Verification
methods are defined in `testing.md`.

### 3.1 Language intelligence (FR-NLP)

| ID | Requirement | Priority | Phase | Verification |
|---|---|---|---|---|
| FR-NLP-001 | Accept a natural-language weaving description. | R1 | P6 | API/E2E |
| FR-NLP-002 | Extract a normalized DesignSpec with typed fields. | R1 | P6 | Schema + slot tests |
| FR-NLP-003 | Distinguish explicit values from inferred assumptions. | R1 | P6 | Provenance tests |
| FR-NLP-004 | Request clarification for unresolved required fields or conflicts. | R1 | P6 | Clarification tests |
| FR-NLP-005 | Generate candidate DSL from a validated DesignSpec. | R1 | P6 | Compile-success tests |
| FR-NLP-006 | Reject model output failing schema or grammar validation. | R1 | P6 | Negative tests |
| DR-NLP-001 | Provide a deterministic DSL emitter from a validated DesignSpec as the guaranteed production path; evaluate model-authored DSL separately. | R1 (D-07) | P6 | Golden DSL tests |
| DR-NLP-002 | Record model ID, adapter/version, prompt template, decoding config and output hash per model run. | R1 (implied by §13.3) | P6 | Persistence tests |
| DR-NLP-003 | Bound repair attempts and never loop indefinitely on invalid model output. | R1 (implied by §6.8) | P6 | Timeout/repair tests |
| DR-NLP-004 | Training/adaptation must fit the documented local-only compute envelope; record config, dataset hash, adapter and model card. No cloud/remote training, full fine-tune, 7B local training or training from scratch (D-17). | R1 (D-17) | P6 | Model card/environment review |

D-20 (optional cloud-assisted training assessment) is **Proposed and not
active**; DR-NLP-004 remains in force unchanged unless the owner explicitly
approves a new decision amending D-17/Q-19. Any such approval would apply only
to synthetic/curriculum data, must never upload human-authored held-out prompts,
and keeps local inference first-class with deterministic core and human-data
requirements unchanged.

### 3.2 DSL, parser and semantic analysis (FR-DSL)

| ID | Requirement | Priority | Phase | Verification |
|---|---|---|---|---|
| FR-DSL-001 | Tokenize and parse WEAVE DSL deterministically. | R1 | P1 | Grammar/unit tests |
| FR-DSL-002 | Preserve source spans for diagnostics. | R1 | P1 | Span assertions |
| FR-DSL-003 | Semantic analyser validates structure-specific parameters. | R1 | P1 | Semantic tests |
| FR-DSL-004 | DSL does not support arbitrary host-language execution. | R1 | P1 | Security/negative tests |
| DR-DSL-001 | Reject unsupported major grammar versions with a clear diagnostic. | R1 (§5.7) | P1 | Version tests |
| DR-DSL-002 | Report unknown/unsupported fields explicitly; never silently ignore execution-affecting fields. | R1 (§5.5) | P1 | Negative tests |
| DR-DSL-003 | Report constraint conflicts as conflicts, not arbitrary precedence. | R1 (§5.5) | P1/P3 | Conflict tests |
| DR-DSL-004 | Preserve multiple diagnostics where recovery is safe; identify source span and expected token/type. | R1 (§5.6) | P1 | Diagnostic tests |
| DR-DSL-005 | Accept units on physical quantities and reject unitless density/invalid units. | R1 (§4.8) | P1 | Unit tests |

### 3.3 Canonical IR and compiler (FR-IR)

| ID | Requirement | Priority | Phase | Verification |
|---|---|---|---|---|
| FR-IR-001 | Generate a versioned canonical IR. | R1 | P1 | Schema/invariant tests |
| FR-IR-002 | IR encodes yarn systems, repeat, structure, constraints and provenance. | R1 | P1 | Golden IR tests |
| FR-IR-003 | IR defines matrix orientation and encoding explicitly. | R1 | P1 | Invariant tests |
| DR-IR-001 | Preserve declared repeat separately from expanded dimensions. | R1 (§7.5) | P1/P2 | IR/pattern tests |
| DR-IR-002 | Preserve enough provenance to reproduce the generated matrix. | R1 (§7.5) | P1/P2 | Reproduction tests |
| DR-IR-003 | Canonical serialization/hash is stable across runs and platforms; timestamps excluded or normalized. | R1 (§7.6) | P1 | Hash stability tests |
| DR-IR-004 | Resolve the IR/matrix reference ordering so compiled IR is immutable and pattern output is linked by hash. | R1 (D-04) | P1/P2 | Contract review |

### 3.4 Pattern engine (FR-PAT)

| ID | Requirement | Priority | Phase | Verification |
|---|---|---|---|---|
| FR-PAT-001 | Generate plain weave matrices. | R1 | P2 | Golden/property |
| FR-PAT-002 | Generate supported twill variants. | R1 | P2 | Golden/property |
| FR-PAT-003 | Generate supported satin/sateen variants. | R1 | P2 | Golden/property |
| FR-PAT-004 | Support documented derived transformations. | R1 | P2 | Golden/property |
| FR-PAT-005 | Return reproducibility metadata. | R1 | P2 | Artifact tests |
| DR-PAT-001 | Support bounded basket/rib variants as defined by the frozen registry. | R1 (§8.2) | P2 | Golden tests |
| DR-PAT-002 | Generate diamond and herringbone through documented transformations. | R1 (§8.2) | P2 | Golden tests |
| DR-PAT-003 | Return matrix, dimensions, repeat metadata, parameter echo, generator version, transformation history, warnings and reproducibility hash. | R1 (§8.5) | P2 | Schema tests |
| DR-PAT-004 | Never mark generated output valid; validation is a separate stage. | R1 (§8.5) | P2 | Integration tests |
| DR-PAT-005 | Report incompatible repeat/parameter requests instead of silently resizing. | R1 (§4.4) | P2 | Negative tests |

### 3.5 Validation (FR-VAL)

| ID | Requirement | Priority | Phase | Verification |
|---|---|---|---|---|
| FR-VAL-001 | Check matrix dimensions and value domains. | R1 | P3 | Unit/property |
| FR-VAL-002 | Detect maximum float violations in both yarn directions. | R1 | P3 | Positive/negative |
| FR-VAL-003 | Handle periodic repeat boundaries in float validation. | R1 | P3 | Cyclic boundary tests |
| FR-VAL-004 | Check configured symmetry modes. | R1 | P3 | Symmetry tests |
| FR-VAL-005 | Produce coordinate-specific findings. | R1 | P3 | Finding assertions |
| FR-VAL-006 | Distinguish valid, invalid and inconclusive results. | R1 | P3 | Status tests |
| DR-VAL-001 | Validate repeat tiling and optional smaller fundamental period. | R1 (§9.6) | P3 | Repeat tests |
| DR-VAL-002 | Detect known constraint conflicts; report "not proven satisfiable" when undecided. | R1 (§9.7) | P3 | Conflict tests |
| DR-VAL-003 | Every rule has stable ID, severity, scope, parameters, algorithm and diagnostic format. | R1 (§9.1) | P3 | Registry tests |
| DR-VAL-004 | Report warp and weft float violations separately with full span and first violating coordinate. | R1 (§9.4) | P3 | Float tests |
| DR-VAL-005 | Validate draft references and reconstructed topology before simulation. | R1 (§10.6) | P3/P4 | Draft tests |

### 3.6 Correction engine (FR-COR; deferred by D-15)

| ID | Requirement | Priority | Phase | Verification |
|---|---|---|---|---|
| FR-COR-001 | Generate bounded candidate alternatives. | Deferred (D-15 owner waiver) | — | Re-open with a new decision |
| FR-COR-002 | Preserve hard constraints and revalidate candidates. | Deferred (D-15 owner waiver) | — | Re-open with a new decision |
| DR-COR-001 | Every accepted correction is recompiled and revalidated; original remains available. | Deferred (D-15 owner waiver) | — | Re-open with a new decision |
| DR-COR-002 | Candidate search has explicit iteration/time bounds and ranking objective. | Deferred (D-15 owner waiver) | — | Re-open with a new decision |

Correction is not an A1–A8 acceptance gate. The project owner waived the §19.1
inclusion for R1 on 2026-12-15. Appendix A marks FR-COR `Should` and §9.9 calls
the module optional; no correction UI or API is required for R1. Re-opening
requires a new decision and a phase plan.

### 3.7 Draft generation and loom mapping (FR-DRF)

| ID | Requirement | Priority | Phase | Verification |
|---|---|---|---|---|
| FR-DRF-001 | Generate threading assignments. | R1 | P4 | Draft tests |
| FR-DRF-002 | Generate tie-up and treadling or report unsupported mapping. | R1 | P4 | Draft/capability tests |
| FR-DRF-003 | Generate a lift plan for each pick. | R1 | P4 | Draft tests |
| FR-DRF-004 | Reconstruct draft topology and compare with source matrix. | R1 | P4 | Reconstruction tests |
| FR-DRF-005 | Check draft compatibility against loom profile. | R1 | P4 | Capability tests |
| DR-DRF-001 | Distinguish canonical direct lift plan from treadle realization. | R1 (§10.5) | P4 | Schema tests |
| DR-DRF-002 | Every shaft/treadle reference resolves; every end threaded; every pick has a legal lift set. | R1 (§10.6) | P4 | Draft validation |
| DR-DRF-003 | Return capability error with minimum known requirement or "unknown within search bound". | R1 (§10.4) | P4 | Failure tests |
| DR-DRF-004 | Preserve provenance linking each operation to source matrix pick/row. | R1 (§10.3) | P4 | Provenance tests |
| DR-DRF-005 | Decide and document whether R1 allows multiple treadles per pick (D-05). | R1 (D-05: one treadle per pick) | P4 | Decision record |

### 3.8 Loom simulator (FR-SIM)

| ID | Requirement | Priority | Phase | Verification |
|---|---|---|---|---|
| FR-SIM-001 | Implement legal loom operation phases. | R1 | P5 | State-machine tests |
| FR-SIM-002 | Execute one pick through shedding, insertion, beat-up and take-up. | R1 | P5 | Pick-cycle tests |
| FR-SIM-003 | Support pause, resume, step and reset. | R1 | P5 | Command tests |
| FR-SIM-004 | Reject invalid state transitions without partial pick commit. | R1 | P5 | Fault/property tests |
| FR-SIM-005 | Produce an ordered execution event stream. | R1 | P5 | Event tests |
| FR-SIM-006 | Final simulated matrix matches expected draft topology. | R1 | P5 | Completion tests |
| DR-SIM-001 | Deterministic replay given draft, profile, simulator version and options. | R1 (§11.6) | P5 | Replay tests |
| DR-SIM-002 | Support reconnect via snapshots + replay after last sequence. | R1 (§11.5) | P5/P8 | WebSocket tests |
| DR-SIM-003 | Bounded fast-forward, with configurable limit. | R1 (§11.4) | P5 | Bound tests |
| DR-SIM-004 | Fault injection available for testing, disabled by default, never mutates canonical design. | Should (§11.7) | P5 | Injection tests |

### 3.9 Visualization (FR-VIZ)

**Scope note:** §12.1 and Appendix A define rendering, inspection, selection and
validation highlighting. §20.1's phrase "2D draft editor" is not accompanied by
any editing, command, undo or persistence requirement; R1 is an inspect/view
workspace plus manual DSL/DesignSpec input. Interactive editing was resolved as
post-R1 (D-12/Q-17) and must not be claimed as delivered. The higher-level
creative design preview (D-19) is a distinct, in-scope deliverable tracked under
DR-CRT below; it is not interactive editing and does not replace the P7 2D/3D
loom workspace.

| ID | Requirement | Priority | Phase | Verification |
|---|---|---|---|---|
| FR-VIZ-001 | Render 2D interlacement matrix. | R1 | P7 | UI/visual tests |
| FR-VIZ-002 | Render draft components and validation highlights. | R1 | P7 | UI/visual tests |
| FR-VIZ-003 | Display simplified 3D dobby loom. | R1 | P7 | Visual/browser tests |
| FR-VIZ-004 | 3D visualization synchronizes with simulation state. | R1 | P7 | State-sync tests |
| DR-VIZ-001 | 2D view supports zoom, pan, repeat boundaries, expanded view and cell/row/column inspection. | R1 (§12.1) | P7 | UI tests |
| DR-VIZ-002 | Yarn colours follow declared colour sequences; axis legend is stable. | R1 (§12.1) | P7 | Visual tests |
| DR-VIZ-003 | Critical status conveyed by text/symbols as well as colour; matrix/draft inspectable without WebGL. | R1 (§12.5) | P7 | Accessibility tests |
| DR-VIZ-004 | Renderer degrades gracefully above configured preview size. | R1 (§12.4) | P7 | Performance tests |
| DR-VIZ-005 | 3D animation timing does not affect simulation correctness. | R1 (§11.6) | P5/P7 | Architecture/test review |

### 3.10 Data and persistence (FR-DAT)

| ID | Requirement | Priority | Phase | Verification |
|---|---|---|---|---|
| FR-DAT-001 | Persist source, IR, draft, validation and simulation references. | R1 | P8 | DB/integration |
| FR-DAT-002 | Version artifacts and record generator/model versions. | R1 | P8 | Versioning tests |
| DR-DAT-001 | Store small relational metadata in PostgreSQL; large matrices/snapshots/events in replaceable object storage/filesystem. | R1 (§13.2) | P8 | Storage tests |
| DR-DAT-002 | Store content hashes and artifact metadata; verify on simulation load. | R1 (§13.2, §13.4) | P8 | Integrity tests |
| DR-DAT-003 | Revisions are recoverable; a design edit creates a new version. | R1 (§13.3) | P8 | Versioning tests |
| DR-DAT-004 | Artifact writes are atomic at the logical transaction boundary; incomplete artifacts are not marked complete. | R1 (§13.4) | P8 | Failure tests |
| DR-DAT-005 | Simulation references the exact draft and loom profile versions used. | R1 (§13.3) | P8 | Referential tests |

### 3.11 API, interfaces, exports (DR-API/FR-EXP)

| ID | Requirement | Priority | Phase | Verification |
|---|---|---|---|---|
| FR-EXP-001 | Export DSL and JSON artifacts. | R1 | P8 | Export tests |
| FR-EXP-002 | Export 2D images and validation report. | Should (Appendix A); PNG/SVG are separately required by DR-EXP-004/D-16 | P8 | Export tests |
| DR-EXP-004 | Export PNG/SVG 2D pattern/draft renderings as required R1 interface per §14.4; keep PDF report `Should`. Confirmed resolution of the FR-EXP-002 conflict (D-16/Q-16). | R1 (D-16) | P8 | Export/SVG tests |
| DR-API-001 | Versioned HTTP JSON routes under `/api/v1/`; stable correlation ID per response. | R1 (§14.1) | P8 | API contract tests |
| DR-API-002 | Structured error objects, not stack traces; validation failures carry findings. | R1 (§14.1) | P8 | Error tests |
| DR-API-003 | Long-running operations return operation ID + status endpoint. | R1 (§14.1) | P8 | Async tests |
| DR-API-004 | Payloads schema-validated and size-limited. | R1 (§14.1) | P8 | Negative tests |
| DR-API-005 | WebSocket streams simulation events with sequence numbers, reconnect/snapshot and duplicate suppression. | R1 (§14.3) | P8 | WS tests |
| DR-API-006 | Add retrieval endpoints for designs, artifacts, versions and simulation events, beyond the SRS's illustrative list. | Derived | P8 | API tests |
| DR-EXP-001 | `.weave` export contains DSL source; JSON export contains DesignSpec/IR/pattern/draft/validation artifacts with a versioned envelope. | R1 (§14.4) | P8 | Export schema |
| DR-EXP-002 | CSV matrix/draft tables and PDF summary report. | Should | P8/P9 | Export tests |
| DR-EXP-003 | No loom-specific machine file in R1. | Future | — | Scope check |

### 3.12 Security, observability, operations

| ID | Requirement | Priority | Phase | Verification |
|---|---|---|---|---|
| DR-SEC-001 | Configurable maximum NL/DSL input lengths; parser never evaluates code, shell, templates or file paths. | R1 (§16.1) | P1/P8 | Security tests |
| DR-SEC-002 | Model has no DB/file/shell/simulator tools and receives no secrets. | R1 (§16.2) | P6/P8 | Isolation review |
| DR-SEC-003 | Secrets from environment/secret management, not source control. | R1 (§16.3) | P8 | Config review |
| DR-SEC-004 | Rate limits protect inference/simulation endpoints when exposed. | R1 (§16.3) | P8 | Load tests |
| DR-SEC-005 | R1 is single-user/trusted-network with no accounts; authentication and per-project authorization are required before any public or multi-user exposure (D-14). | R1 (D-14) | P0/P8 | Decision record + deployment review |
| DR-OBS-001 | Structured logs with correlation IDs and stage identifiers. | R1 (§16.4) | P8 | Log tests |
| DR-OBS-002 | Metrics for compile success, validation categories, model latency/errors, draft failures, simulation duration, renderer performance. | Should (§16.4) | P8 | Metrics review |
| DR-OBS-003 | Backup/recovery of source, DesignSpec, IR, drafts, validation reports; recovery test re-simulates an accepted design. | R1 (§16.5) | P8/P9 | Recovery test |

### 3.13 Creative weaving layer (DR-CRT; implemented, D-18/D-19)

| ID | Requirement | Priority | Phase | Verification |
|---|---|---|---|---|
| DR-CRT-001 | Extend DesignSpec schema 1.0 with optional additive creative fields (`application`, `physical_dimensions`, `colourways`, `motifs`, `panels`, `construction`); omit them from canonical documents and model compact projection/target when absent so non-creative DesignSpec hashes and P6 v9/v10 fixtures/evidence remain unchanged. | Implemented (D-18) | Creative layer | Schema/round-trip/hash-regression tests |
| DR-CRT-002 | Add optional creative DSL declarations (`design`, `physical`, `colourway`, `motif`, `panel`, `construction`) and optional IR `creative` section, emitted/parsed only when present; retain grammar/IR 1.0 for existing output while readers accept 1.x; keep non-creative DSL/IR bytes and golden hashes unchanged. Creative IDs match `^[A-Za-z_][A-Za-z0-9_]*`. | Implemented (D-18) | Creative layer | Golden bytes/hash regression, parser/semantic tests |
| DR-CRT-003 | Keep model containment: model contract compact projection/target include creative fields when explicit; model candidate remains untrusted schema-validated DesignSpec with provenance/clarifications/unsupported; deterministic emitter stays authoritative. | Implemented (D-18) | Creative layer/P6 | Containment/schema/emitter tests |
| DR-CRT-004 | Resolve deterministic motif masks for kinds grid, stripes, checker, diamond and border with effects invert, warp_over, weft_over and keep using frozen palette/`#RRGGBB` rules. | Implemented (D-19) | Creative layer | Unit/determinism tests |
| DR-CRT-005 | Lower creative motifs/panels onto a base structure matrix (panel placement/tiling; unreferenced motifs tiled on fabric); report panel clipping, out-of-bounds panels, motif clipping and repeat expansion as structured capability limitations without silently simplifying or rejecting creative intent. | Implemented (D-19) | Creative layer | Unit/integration/negative limitation tests |
| DR-CRT-006 | Realize lowered patterns through the existing PatternArtifact → validation → draft → simulation pipeline; report validation, draft/loom capability and simulation failures as structured limitations. | Implemented (D-19) | Creative layer | Integration/limitation tests |
| DR-CRT-007 | Provide a deterministic hash-linked higher-level DesignPreview artifact (motif/colourway/panel/application/construction context) and deterministic SVG renderer, separate from pipeline-driven loom simulation and 2D/3D loom views. | Implemented (D-19) | Creative layer/P7 | Preview/SVG determinism tests |
| DR-CRT-008 | Provide a deterministic DesignSession state machine (interpretation → clarification → patch/update → validation → realization → completion, with unsupported/failed states and ordered history) separate from the P5 loom simulator state machine, wrapping the contained LanguageGateway and deterministically re-emitting/recompiling patched specs. | Implemented (D-19) | Creative layer | State-transition/integration tests |

## 4. Non-functional requirements

### Performance (provisional targets; benchmark after vertical slice)

| ID | Target |
|---|---|
| NFR-PERF-01 | DSL parse + semantic validation ≤ 500 ms for programs < 10 KB, excluding model inference. |
| NFR-PERF-02 | Pattern generation for repeats ≤ 64×64 ≤ 1 s on reference CPU. |
| NFR-PERF-03 | Deterministic validation ≤ 2 s for patterns up to 256×256 on reference CPU. |
| NFR-PERF-04 | Draft generation ≤ 5 s for supported patterns within configured shaft bound. |
| NFR-PERF-05 | Simulation supports ≥ 100 picks in step mode plus configurable accelerated mode. |
| NFR-PERF-06 | 2D rendering responsive for 256×256 matrix on reference browser. |
| NFR-PERF-07 | 3D target 60 FPS with a 30 FPS degraded floor for the documented reference scene; reduced detail acceptable. |
| NFR-PERF-08 | Model inference latency measured/reported separately with model, quantization and hardware on the documented reference environment. |

"Reference environment", "responsive" and "reference scene" are defined in
`environment-and-training-profile.md` and `testing.md` before performance
acceptance. Targets are provisional (SRS §15.1).

### Reliability

- Failed model call must not corrupt an existing design.
- Failed compilation must not create an executable draft.
- Failed validation must not be represented as success.
- Simulator fault preserves last committed valid state; no partial pick commit.
- Restart/recovery of persisted artifacts must work.
- Every critical stage returns explicit success, failure or inconclusive.

### Maintainability

- Documented module interfaces and independent unit tests.
- Registry-based generators/validators.
- Core algorithms independent of DB, API and rendering frameworks.
- No frontend-specific imports in backend core.
- Externalized configuration; no hard-coded secrets.

### Portability

- Deterministic backend on Windows/Linux/macOS via documented Python environment.
- Frontend targets current Chromium-based and other WebGL2-capable browsers.
- Model inference may require hardware-specific configuration.

### Scalability and limits

Configurable bounds for matrix dimensions, repeat size, transformation depth,
correction search, event retention and simulation length. Reject oversized work
with clear diagnostics; never silently truncate.

### Usability and explainability

- Compiler errors identify source locations.
- Validation findings identify rule, expected/actual, coordinates.
- Inferred/defaulted fields distinguishable from explicit fields.
- DSL and intermediate artifacts inspectable.
- Simulation exposes phase and pick index.

### Security and operations

- Input length limits; no code execution from DSL/model output.
- Model isolation and no privileged tools.
- If accounts enabled: project/artifact authorization; otherwise deployment must
  be explicitly single-user/trusted-network.
- Parameterized queries, least-privilege DB credentials, secret management.
- Structured logs, metrics, health checks, backup/recovery.
- Logs avoid credentials/unnecessary prompt content.

## 5. Acceptance gates

| Gate | Condition | Measurable evidence | Status |
|---|---|---|---|
| A1 — Language | Held-out supported requests → schema-valid DesignSpec and parseable DSL at a measured, documented rate on the reference environment. | Evaluation report with slot P/R/F1, exact match, schema/DSL validity, hallucination rate, latency. Confirmed thresholds in **D-09**; hardware/model in `environment-and-training-profile.md`. | In progress — blocked on human data; deterministic NL layer and diagnostic gates implemented, but human-authored held-out (150–300) and human-reviewed seeds (300–600) are absent; synthetic/curriculum/independent diagnostic data are not acceptance-eligible. |
| A2 — Compiler | All golden DSL programs compile to expected canonical IR; invalid programs produce structured diagnostics. | Golden IR diffs; negative diagnostic suite. | Evidence complete (local); domain review pending |
| A3 — Pattern engine | Every R1 structure has reference tests and reproducible output. | Golden matrices + hash stability. | Evidence complete (local); domain review pending |
| A4 — Validation | Known positive/negative constraint cases correctly classified, including cyclic float boundaries. | Validation corpus report. | Evidence complete (local); domain review pending |
| A5 — Draft | Supported patterns map to valid draft; reconstructed topology matches intended matrix. | Reconstruction equality tests; capability failures. | Evidence complete (local); domain review pending |
| A6 — Simulator | Valid drafts complete; final topology matches draft; illegal transitions are rejected without partial pick commit. | Execution traces + final matrix comparison; a fault after beat-up preserves only the whole committed row and leaves the pick cycle incomplete. | Evidence complete (local); domain review pending |
| A7 — Visualization | 2D draft/matrix inspectable; 3D loom shows synchronized execution phases. | Playwright/state-sync tests; phase/pick match at 100% of asserted transitions (D-09); visual review against the D-12 reference scene. | Not started (higher-level creative DesignPreview is tracked under DR-CRT/D-19, not A7) |
| A8 — Reproducibility | Artifacts record versions; reload and reproduce under same configuration. | Reload/re-simulate test with hashes. | Not started |
| G9 — Integration/data (derived) | API + PostgreSQL + artifact store + exports work end-to-end; reload/re-simulate; recovery. | E2E suite. | Derived gate (not started) |
| G10 — Quality/ops (derived) | Performance targets benchmarked; security/input limits verified; docs and known limitations complete. | Benchmark + security + release checklist. | Derived gate (not started) |

Acceptance thresholds are unchanged (D-09). P6/A1 remains gated on real
human-authored held-out (150–300) and human-reviewed seeds (300–600); synthetic,
curriculum and assistant-authored independent diagnostic data are not
acceptance-eligible. D-20 (optional cloud-assisted training assessment) is
Proposed and not active; it does not change D-17/Q-19 unless explicitly
approved and never makes human-authored held-out prompts upload-eligible.

## 6. Requirement → architecture → phase → test traceability

Each functional requirement inherits the module(s) and verification approach of
its group below; the named phase plan contains the corresponding implementation
tasks and task-level tests. `FR-COR` is deferred by D-15 (owner waiver 2026-12-15).
The local-only model/training envelope is defined in
`environment-and-training-profile.md` and D-17; D-20 cloud-assisted training is
a Proposed assessment only and does not change D-17/Q-19 unless explicitly
approved.

| Requirement group | Architecture components | Phase | Primary verification |
|---|---|---|---|
| FR-NLP | Language gateway, ML inference adapter, DesignSpec service | P6 | Model evaluation, schema/negative tests, E2E |
| FR-DSL | `packages/dsl` (grammar, lexer/parser, AST, semantic) | P1 | Grammar, span, negative tests |
| FR-IR | `packages/compiler` (IR, lowering) | P1 | Golden IR, invariants, hash stability |
| FR-PAT | `packages/patterns` | P2 | Golden matrices, property/metamorphic |
| FR-VAL | `packages/validation` | P3 | Positive/negative corpus, cyclic boundaries |
| FR-COR | `packages/validation/correction` | Deferred (D-15 owner waiver) | Re-open with a new decision |
| FR-DRF | `packages/drafts` | P4 | Reconstruction, capability tests |
| FR-SIM | `packages/simulator` | P5 | State-machine, replay, completion |
| FR-VIZ | `apps/web` + `packages/visualization` | P7 | UI, visual regression, sync, accessibility |
| DR-CRT | `packages/design` (`weave-design`) + additive `language`/`dsl`/`compiler` creative support | Creative layer (in progress) | Unit/integration/negative tests and non-creative golden-hash regression (pending) |
| FR-DAT | API persistence + PostgreSQL + artifact store | P8 | Integration, versioning, integrity |
| FR-EXP/DR-API | `apps/api` + export service | P8 | API contract, export schema |
| NFR-PERF | All modules | P9 | Benchmarks vs reference environment |
| NFR-SEC/OBS | API, inference adapter, ops | P8/P9 | Security review, logs/metrics |
| DR-REP | Compiler/pattern/draft/simulator | P1–P5, P9 | Determinism/reload tests |

## 7. Requirement risks

- A1/A7 thresholds are confirmed in D-09. A1 remains the main quality risk under
  the local-only training constraint (D-17), especially if the 1.5B candidate
  cannot meet the gate; the 0.5B model and data improvements are the fallback.
  P6/A1 is gated on real human-authored held-out (150–300) and human-reviewed
  seeds (300–600); synthetic, curriculum and assistant-authored independent
  diagnostic data are not acceptance-eligible. D-20 optional cloud-assisted
  training is only a Proposed assessment; it is not active and does not change
  D-17/Q-19 unless explicitly approved.
- Creative layer (D-18/D-19) is additive and in progress: non-creative
  DesignSpec/DSL/IR bytes and hashes, and P6 v9/v10 fixtures/evidence, must stay
  unchanged; creative lowering must surface limitations rather than silently
  simplify; tests/commit and full CI evidence for `packages/design` are pending.
- FR-PAT-002/003 and DR-PAT-001/002 use the frozen D-11 registry. Rib and broken
  twill are deferred; textile formulas still require domain-review evidence.
- FR-DRF-002/DR-DRF-003 are resolved by D-05: executable drafts, one treadle per
  pick; conventional draft aesthetics are not required.
- FR-NLP-005 is satisfied by the deterministic DSL emitter from a validated
  DesignSpec (D-07); the model-authored DSL path is optional and evaluated behind
  the same parser/semantic gates.
- FR-COR is deferred by the explicit owner waiver in D-15 (2026-12-15). PNG/SVG
  exports are required (D-16); CSV/PDF are `Should` and must not gate R1.
