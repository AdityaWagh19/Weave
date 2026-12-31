# 01 — Project Overview

WEAVE is a local-first creative design system for shaft-based dobby weaving. It
turns an everyday brief — for example, "a navy 2/2 twill scarf with a four-pick
float limit and a small diamond border" — or a short WEAVE program into an
inspectable, deterministic pipeline:

```text
natural-language brief or manual DesignSpec
  → provenance-aware DesignSpec (+ clarifications / unsupported items)
  → deterministic WEAVE DSL
  → parser / AST / semantic model
  → canonical WeaveIR
  → optional creative lowering (motifs, panels, colourways)
  → interlacement matrix (PatternArtifact)
  → validation report
  → dobby draft (DraftArtifact)
  → discrete-event loom simulation
  → final matrix comparison, 2D/3D inspection, preview and exports
```

WEAVE is built for weaving-specific creative design. The hard part is not only
producing a valid draft, but preserving what the designer meant while connecting
fabric-level intent to precise loom mechanics. The system reports assumptions,
capability limits and clarifications instead of silently simplifying a design,
and keeps every intermediate artifact immutable, reproducible and hash-linked.

The defining architectural claim is **model containment**. A language model may
interpret natural language, but deterministic, independently testable modules
own correctness: the model cannot bypass schema, grammar, validator or
capability checks. The deterministic compiler, validator, draft generator,
simulator and creative lowering/preview modules are the product core. Local
inference is first-class, the deterministic core is fully offline, and optional
cloud compute is used only for approved synthetic-only training and evaluation
sweeps.

## 1. Identity and status

| Field | Value |
|---|---|
| Project | WEAVE |
| Source | WEAVE-SRS-001, Version 1.0, 10 December 2026 |
| System type | Software-only AIML + computational weaving system |
| Primary execution target | Software-simulated shaft-based dobby loom |
| First release | R1 (bounded vertical workflow) |
| Package / candidate version | `0.1.0`, local release candidate tagged `v0.1.0-rc1` (original P9 commit `3e0918c`) |
| License | MIT (`LICENSE`) |

**Status (2026-12-25).** P0–P9 are Done for the local R1 release candidate
`0.1.0`. The original P6–P9 baseline (commits `a53bf53`, `670d973`, `8e8baeb`,
`4aa04b9`, `9c11555`, `3e0918c`) was tagged `v0.1.0-rc1`. The frontend
revamp (landing, about, Samples gallery and walkthrough, saved designs and
simplified studio), clay character cast and documentation consolidation on
`main` are subsequent post-RC changes recorded in
[08-release-and-demo.md](08-release-and-demo.md).

- **P0–P5 deterministic core:** domain contracts, DSL/parser/semantics, canonical
  IR, pattern engine, validation, draft generation/loom mapping and
  discrete-event simulator. The creative layer (`weave-design`, D-18/D-19) is
  implemented and tested.
- **P6 language and SLM experiment:** Done as a phase. The deterministic language
  path (DesignSpec baseline extractor, deterministic DSL emitter, contained
  gateway, clarification/unsupported handling, creative layer/session) is
  authoritative for R1. The SLM/front-end experiment (Qwen2.5-Instruct
  0.5B/1.5B/3B bake-off, Groq/Gemini normalizer, deterministic hybrid router) is
  closed as synthetic diagnostic only and **not selected** for
  product/default/authority. Human evidence and A1 acceptance are **not claimed
  or passed** (D-22).
- **P7 visualization:** React 19 + TypeScript + Vite workspace in `apps/web`
  with 2D Canvas matrix, synchronized draft panels, validation/artifact
  inspectors, 3D clay loom, WebSocket simulation sync and non-WebGL fallback.
  The post-RC revamp simplifies the studio and adds dedicated landing, about,
  samples (gallery and walkthrough) and designs pages while preserving the API,
  DSL and state workflows.
- **P8 integration:** FastAPI `/api/v1` REST + WebSocket, SQLAlchemy 2 metadata
  persistence, Alembic migration `0001_initial`, content-addressed filesystem
  artifact store, orchestration, simulation session manager with restart
  recovery, exports and backup/restore. SQLite fallback + filesystem store are
  the executed local configuration; PostgreSQL-compatible DDL/Alembic are
  verified, but PostgreSQL and Docker Compose runtime were **not executed** here.
- **P9 hardening/acceptance:** local release-candidate benchmarks, security
  audit, reproducibility/recovery check, release checklist and acceptance
  evidence. NFR-PERF-01..07 measured/met locally (06/07 on headless
  Chromium/SwiftShader; no physical-GPU profile); NFR-PERF-08 not applicable to
  the selected deterministic path.
- **Guardrails unchanged:** D-09 thresholds unchanged; human-reviewed seeds
  remain 0/300–600 and human-authored held-out prompts 0/150–300; DR-01..DR-10
  domain review is Deferred (future scope) per D-22; textile formulas and golden
  data remain provisional. 3B training is paused at the synced step-200
  checkpoint (preserved, resumable, no 3B result, pending owner stop/go).

## 2. Problem and objective

Textile weave design sits between informal language ("a blue-and-white 2/2 twill
with a 4-pick float limit") and a precise loom program (threading, tie-up,
treadling or lift plan, shed sequence). The gap is error-prone: terminology is
ambiguous, a visually plausible matrix may be unrealizable on a given shaft
count, and float or symmetry constraints are easy to violate at repeat
boundaries.

R1 must demonstrate an end-to-end, reproducible path:

- informal request → explicit, inspectable DesignSpec with assumptions and
  clarification questions;
- DesignSpec → deterministic, parsed, semantically valid DSL;
- DSL → versioned canonical IR;
- IR → interlacement matrix with provenance;
- matrix → deterministic validation evidence with coordinates;
- matrix → executable dobby draft whose reconstructed topology equals the
  matrix;
- draft → simulated pick sequence whose final fabric state equals the draft;
- all artifacts → inspectable 2D/3D views and exports.

Success is not "the model produced something plausible". Every stage either
produces a validated artifact or an explicit, structured failure, and accepted
artifacts can be reloaded and reproduced. The creative weaving layer applies the
same rule to creative intent: unrealizable motifs, panels or loom limits are
reported as structured capability limitations, never silently hidden or
simplified.

## 3. Domain primer

These are working summaries. Textile definitions remain provisional until
DR-01..DR-10 domain review resumes (Deferred per D-22).

| Term | Working meaning |
|---|---|
| Warp | Lengthwise yarns held under tension. |
| Weft / pick | Crosswise yarn inserted through the shed; one insertion is a pick. |
| End | One warp yarn. |
| Interlacement | Over/under relation at a warp/weft crossing. |
| Float | Consecutive crossings where a yarn stays on the same face. |
| Repeat | Repeating unit of a structure; declared separately from a generated region. |
| Draft | Loom-control plan: threading, tie-up, treadling and/or lift plan. |
| Threading | Assignment of warp ends to shafts/heddles. |
| Tie-up | Mapping of treadles to the shafts they raise. |
| Treadling | Treadle activation sequence per pick. |
| Lift plan | Shafts raised for each pick; the canonical direct execution form. |
| Dobby | Shaft-based loom controlling groups of ends, not individual ends (contrast Jacquard). |
| Reed / beat-up | Pushes the newly inserted pick to the fell of the cloth. |
| Shed | Opening between separated warp ends through which weft is inserted. |

Matrix convention (D-01): rows are weft picks (`j`), columns are warp ends
(`i`), `M[j,i] = 1` means warp end `i` is over weft pick `j`, and the canonical
encoding string is `warp_over=1`. The plain 2×2 reference is `10` / `01`.

R1 structure registry (D-11): plain, 2/2 basket, twill 2/2, 2/1 and 3/1, satin/
sateen 5-end move 2 and 8-end move 3, diamond and herringbone derived from twill.
Rib, broken twill, arbitrary satin moves, 1/3 and 3/3 twills and multi-layer
structures are deferred and never claimed.

## 4. Scope boundary

### Inside R1

- Natural-language interpretation to a typed DesignSpec with explicit,
  inferred and defaulted provenance, assumptions, clarifications and unsupported
  items.
- Model-assisted or deterministic candidate DSL, always parsed and validated;
  the deterministic emitter is the guaranteed production path (D-07).
- WEAVE DSL, lexer/parser, AST, semantic analyser and canonical versioned IR
  (grammar v1.0, IR v1.0, D-04/D-06).
- Deterministic pattern generation for the frozen R1 structure families,
  transformations and repeat/fundamental-period metadata.
- Deterministic validation: matrix invariants, float limits (linear and cyclic
  repeat boundaries), repeat/periodicity, symmetry modes, constraint conflicts,
  draft/loom capability and simulation invariants.
- Draft generation: signature-grouping threading, lift plan, optional
  tie-up/treadling for a configurable software dobby profile, and reconstruction
  verification against the source matrix (D-05).
- Discrete-event legal-transition loom simulator with six operations per pick,
  atomic `BEAT_UP` commit, pause/resume/step/reset, ordered events, snapshots,
  deterministic replay and final-topology verification (D-13).
- 2D matrix/draft visualization and a simplified, synchronized 3D loom view
  (D-12); interactive matrix/draft editing is post-R1.
- Creative weaving layer (D-18/D-19): optional additive creative DesignSpec
  fields (`application`, `physical_dimensions`, `colourways`, `motifs`,
  `panels`, `construction`), optional creative DSL declarations and IR
  `creative` section, deterministic motif masks and lowering with structured
  capability limitations, realization through the existing pipeline, a separate
  deterministic `DesignPreview` + SVG renderer and a separate `DesignSession`
  state machine.
- Persistence of designs, versions, artifacts, validation reports, drafts,
  simulation runs/events, model runs and operations; content-addressed artifact
  storage behind an interface (D-14).
- Exports: `.weave`, ZIP/JSON bundle with manifest (D-16), SVG, PNG and CSV
  matrix. PDF report is a deferred `Should` item returning
  `422 EXPORT_FORMAT_UNSUPPORTED`. No loom-specific machine file in R1.
- Versioned HTTP JSON API (`/api/v1`) and WebSocket simulation event stream.

### Outside R1

Physical loom actuation, hardware connectivity, industrial certification,
universal weave support, physically accurate yarn mechanics, finite-element
cloth simulation, full Jacquard control, multi-layer/double cloth and
industrial machine protocols. Guaranteed support for every textile construction
is explicitly excluded. Interactive matrix/draft editing, the correction engine
(D-15 waiver), broken twill, rib and other post-R1 items are also outside R1.

## 5. Operating concept

```text
prompt
  → normalized request + clarification/assumptions
  → validated DesignSpec
  → candidate WEAVE DSL (deterministic emitter guaranteed)
  → lexer/parser → AST → semantic analysis
  → canonical Weave IR
  → pattern generator → base interlacement matrix
  → optional creative lowering → lowered matrix + limitations
  → structural validation
  → draft generator → threading / tie-up / treadling / lift plan
  → loom capability + draft reconstruction validation
  → discrete-event simulator → events + final fabric state
  → 2D/3D renderer, creative preview and exports
```

Creative layer (D-18/D-19), additive and optional:

```text
creative request
  → DesignSession: interpretation → clarification → patch/update
  → rich DesignSpec (schema 1.0 + optional creative fields)
  → deterministic emitter → optional creative DSL declarations
  → WeaveIR (v1.0 + optional creative section)
  → base PatternArtifact → creative lowering (motif masks, panels, limitations)
  → lowered PatternArtifact → existing validation → draft → simulation
  → DesignPreview (motif/colourway/panel/application context) + deterministic SVG
```

The pipeline-driven loom simulation and the higher-level creative preview are
distinct layers. `DesignSession` is distinct from the P5 simulator state machine.
The SRS allows a modular monolith for R1: one API service with independently
testable packages, a separate browser frontend, PostgreSQL-compatible metadata,
and replaceable artifact storage. Request-time inference remains local; the
deterministic core stays fully offline and never imports ML libraries.

## 6. Actors

The SRS is engineering-focused and does not define a user model. These are
derived planning roles, not confirmed product requirements:

| Actor | Interest |
|---|---|
| Design requester | Submits a natural-language brief, answers clarifications, reviews assumptions and inspects outputs. |
| Textile domain reviewer | Validates structure definitions, float conventions, draft semantics and golden examples (DR-01..DR-10; deferred). |
| Engineer / operator | Runs the API/frontend, inspects DSL/IR/validation artifacts, exports results and operates backups. |
| ML engineer | Curates datasets, adapts/evaluates the SLM and monitors diagnostic quality. |
| QA / acceptance reviewer | Executes golden, property, integration, end-to-end, performance and security checks. |

R1 authentication is conditional in the SRS ("if accounts are enabled"). D-14
chooses a single-user, local/trusted-network baseline with no accounts. Any
public or multi-user exposure requires authentication, per-project authorization,
TLS and shared rate limiting first; multi-user operation is deferred.

## 7. Design principles

1. **Deterministic core** — the same normalized specification, engine versions
   and configuration produce the same canonical IR, matrix, draft and logical
   simulation trace.
2. **Model containment** — model output is untrusted data until schema, grammar,
   semantic, structural and capability checks pass.
3. **Single source of truth** — downstream modules consume versioned canonical
   artifacts, not ad-hoc request state; the IR is immutable and the generated
   matrix is a separate `PatternArtifact` (D-04).
4. **Explainability** — findings identify rule, expected/actual values and
   coordinates; inferred values are distinguishable from explicit ones.
5. **Extensibility** — generators, validators, transformations, creative
   lowering and loom backends sit behind explicit registries/interfaces.
6. **Reproducibility** — artifacts record source, grammar, generator, validator
   and simulator versions plus SHA-256 content hashes; timestamps are excluded
   from logical identity.
7. **No silent simplification** — ambiguities produce clarifications or approved
   assumptions; unsupported requests produce structured unsupported items;
   unrealizable creative placements produce `CapabilityLimitation` records.

## 8. Assumptions and constraints

### Assumptions

| ID | Assumption | Status |
|---|---|---|
| A-01 | Authoritative textile references and periodic weaving-expert review are available. | SRS assumption; domain review Deferred (D-22). |
| A-02 | A bounded dobby subset is sufficient for R1. | SRS assumption. |
| A-03 | A small pretrained instruction model can be adapted within project constraints. | SRS assumption; diagnostic runs did not meet D-09 on synthetic sets; deterministic path selected. |
| A-04 | Synthetic patterns provide scale while real references provide grounding. | SRS assumption; synthetic diagnostics are not acceptance evidence. |
| A-05 | A bounded shaft-mapping algorithm covers the R1 pattern set. | SRS assumption; resolved exactly by D-05 signature grouping. |
| A-06 | A single-user/local deployment is acceptable for R1 demos. | Planning assumption; confirmed by D-14. |
| A-07 | A single API worker can host in-process simulation sessions for R1. | Planning assumption; confirmed by D-13/D-14. |
| A-08 | The 16-week schedule in SRS §20.2 is indicative, not a contractual deadline. | Planning assumption. |
| A-09 | The measured 8 GB RAM / 4 GB GPU workstation is the reference development and local-first training environment; optional synthetic-only cloud training/evaluation is allowed under D-20. | Planning assumption; amended by D-20 (2026-12-21; provider amendment 2026-12-24). |
| A-10 | Model weights, adapters, raw datasets and generated artifacts are stored outside Git; only manifests, configs, evaluation reports and generation code are committed. | Engineering policy. |

### Constraints

- Software-only; no hardware control or physical-loom claims.
- Python 3.12 backend; WebGL2-capable browser for 3D with a non-WebGL fallback;
  no GPU required for deterministic compilation/validation/simulation.
- Model training and evaluation sweeps are offline from request-time inference.
  Request-time inference stays local; no hosted inference dependency at request
  time; deterministic core/stages stay offline and import no ML libraries.
- Local training fits the measured 4 GB VRAM / 8 GB RAM envelope (D-17) and
  remains the default/fallback. Optional cloud LoRA/QLoRA training and
  synthetic-only evaluation under D-20 is limited to synthetic/curriculum data
  via Google Colab tooling/fallback and Kaggle Notebooks T4 x2. Never upload
  human-authored held-out prompts, human-reviewed seeds, private/user data,
  secrets, API keys or Kaggle/OAuth tokens; datasets/kernels stay private with
  manifest/hash verification. No full fine-tuning or from-scratch training;
  7B+ requires a separate explicit owner decision; D-09 thresholds unchanged.
- Human-data budgets (300–600 reviewed seeds; 150–300 held-out prompts) remain
  unchanged and counts are 0; human data is never fabricated, relabelled or
  uploaded. Human evidence, A1 acceptance and DR-01..DR-10 are Deferred
  (future scope) per D-22; A1 acceptance is not claimed/passed.
- Model weights, adapters, raw datasets, checkpoints and generated artifacts
  stay out of Git; only configs, manifests, reports and generation code are
  committed. Secrets come from environment/secret stores only.
- All inter-module payloads are schema-validated and versioned.
- The frontend is never the authority for textile validation or simulation state.
- No arbitrary host-language execution in DSL or model output.
- PostgreSQL is the relational target; SQLite + filesystem store are the tested
  local fallback. Large artifacts use replaceable object storage/filesystem
  interfaces.
- Physical quantities require units; no unitless density; reject NaN, infinity,
  negative dimensions and unsupported units.
- Configurable bounds apply to body, prompt, DSL, matrix, repeat, string/list,
  transform, event and fast-forward sizes; over-limit work is rejected
  structurally, never silently truncated.

## 9. Requirements map

Requirements are normalized from WEAVE-SRS-001 in [03-implementation-review.md](03-implementation-review.md)
and verified as summarized in [05-evaluation-and-testing.md](05-evaluation-and-testing.md)
and [08-release-and-demo.md](08-release-and-demo.md).

| Area | IDs | Primary implementation |
|---|---|---|
| Language intelligence | `FR-NLP-001..006`, `DR-NLP-001..004` | `weave-language` DesignSpec, baseline extractor, deterministic emitter, contained gateway; P6 SLM experiment diagnostic only (D-07/D-08/D-21/D-22) |
| DSL/parser/semantics | `FR-DSL-001..004`, `DR-DSL-001..005` | `weave-dsl` Lark LALR(1), spans, typed semantic diagnostics |
| Canonical IR/compiler | `FR-IR-001..003`, `DR-IR-001..004` | `weave-compiler` immutable `WeaveIR` + hash |
| Pattern engine | `FR-PAT-001..005`, `DR-PAT-001..005` | `weave-patterns` frozen registry, transforms, metrics |
| Validation | `FR-VAL-001..006`, `DR-VAL-001..005` | `weave-validation` 14 pattern + 9 draft/loom + 3 simulation rules |
| Correction | `FR-COR-001..002`, `DR-COR-001..002` | Deferred by D-15 owner waiver |
| Draft/loom mapping | `FR-DRF-001..005`, `DR-DRF-001..005` | `weave-drafts` signature grouping, profiles, reconstruction |
| Simulator | `FR-SIM-001..006`, `DR-SIM-001..003` | `weave-simulator` six-operation pick cycle, snapshots, replay |
| Visualization | `FR-VIZ-001..004`, `DR-VIZ-001..005` | `apps/web` workspace, 2D Canvas, 3D clay loom, fallback |
| Data/persistence | `FR-DAT-001..002`, `DR-DAT-001..005` | `apps/api` SQLAlchemy metadata, content-addressed artifact store |
| API/interfaces | `DR-API-001..006`, `FR-EXP-001`, `DR-EXP-001/004` | `/api/v1` REST + WebSocket, exports (`.weave`, ZIP/JSON, SVG, PNG, CSV) |
| Security/ops | `DR-SEC-001..005`, `DR-OBS-001/003` | Bounds, containment, rate limits, structured logs, backup/restore |
| Creative layer | `DR-CRT-001..009` | `weave-design`, additive DesignSpec/DSL/IR, motif masks, lowering, preview, session; synthetic creative datasets/tooling |
| Performance | `NFR-PERF-01..08` | Benchmarks in [05-evaluation-and-testing.md](05-evaluation-and-testing.md); 08 N/A on selected path |
| Derived gates | `G9` integration/data, `G10` quality/ops | Complete for local RC with documented limitations |

Priority vocabulary: **R1** = mandatory, **Should** = deferrable with rationale,
**Future** = outside R1. `Should` items such as PDF report and fault injection
as a product control are not claimed; CSV matrix export is implemented but not
release-gating.

## 10. Feasibility and design direction

- The P0 local model spike measured that 0.5B fp16 LoRA fits the GTX 1650
  (2.812 GB peak, 112.85 tokens/s); 1.5B NF4 inference peaks at 2.408 GB;
  SmolLM2-1.7B NF4 peaks at 1.603 GB but first load took 271.8 s; 1.5B QLoRA
  5-step smoke peaks at 4.275 GB with 4.767 GB reserved (shared-memory spill) at
  23.85 tokens/s. No spike model met D-09 on the 31-case hand-authored set.
- Server-side loaded CPU/NLP steps proceed entirely offline with no model
  weights. The deterministic baseline and manual DesignSpec path work without
  any ML dependency.
- The web app uses a light "soft daylight notebook" visual system: pale canvas,
  near-black CTAs, thin borders, restrained radii and a bespoke soft-clay
  character cast themed around yarn, warp/weft, bobbins, shuttles, swatches and
  stitches. The post-RC revamp adds dedicated landing, about, sample gallery and
  walkthrough, saved designs and a simplified studio start/workspace flow. All
  motion respects `prefers-reduced-motion`; the UI never drives authoritative
  validation or simulation state.
- Stack: Python 3.12, FastAPI + Pydantic v2, Lark 1.3.1, pure-Python numeric
  core, SQLAlchemy 2 + Alembic (psycopg v3 for PostgreSQL), React 19 +
  TypeScript + Vite 6, Canvas 2D, Three.js + React Three Fiber/Drei, Radix,
  Lucide, GSAP/ScrollTrigger + Motion + Lenis (landing only), Vitest, Playwright,
  pytest, Hypothesis, Ruff, strict mypy.

## 11. Gate status summary

| Gate | Status |
|---|---|
| A1 Language | **Deferred (future scope); not claimed/passed** — deterministic language path authoritative; SLM/front-end diagnostic closed/not selected; human data 0; D-22. |
| A2 Compiler | Evidence complete (local); textile/domain claims provisional (D-22). |
| A3 Pattern engine | Evidence complete (local); provisional. |
| A4 Validation | Evidence complete (local); provisional. |
| A5 Draft | Evidence complete (local); provisional. |
| A6 Simulator | Evidence complete (local); provisional. |
| A7 Visualization | Evidence complete (local); headless/software-renderer perf caveat; post-RC revamp visually verified. |
| A8 Reproducibility | Evidence complete (local): offline hash reproduction and backup → fresh restore → re-simulate matched. |
| G9 Integration/data | Complete for local RC with limitations (SQLite/fs tested; PostgreSQL/Docker not executed; no auth). |
| G10 Quality/ops | Complete for local RC with documented limitations (no clean-machine/public-deployment claim). |

## 12. Glossary

| Term | Meaning |
|---|---|
| DesignSpec | Versioned typed language-layer artifact extracted/validated before DSL emission. |
| WEAVE DSL | Declarative, versioned weaving language (`weave`, `yarn`, `structure`, `constraints`, `transform`, `loom`, `metadata`; optional creative blocks). |
| WeaveIR | Immutable canonical compiled representation, linked by `ir_hash`; never contains a generated matrix. |
| PatternArtifact | Immutable generated matrix, dimensions, declared/fundamental repeat, provenance and hash. |
| DraftArtifact | Immutable threading/lift-plan/tie-up/treadling artifact linked to pattern and loom profile hashes. |
| ValidationReport | Immutable hash-linked report with `valid`/`invalid`/`inconclusive` status, findings and rule-set hash. |
| LoomProfile | Versioned capability profile (shafts, treadles, heddle capacity, reed, pick/repeat limits, supported realizations). |
| DesignRun / DesignBundle | Persisted API run output and manifest linking accepted artifact hashes/versions. |
| DesignPreview | Deterministic higher-level creative preview + SVG from `weave-design`; distinct from loom simulation. |
| DesignSession | Deterministic creative workflow state machine in `weave-design`; distinct from the P5 simulator. |
| D-xx | Confirmed decision in the decision register ([03-implementation-review.md](03-implementation-review.md)). |
| Q-xx | Resolved question in the decision register. |
| DR-01..DR-10 | Textile domain-review claims; Deferred (future scope) per D-22. |
| A1..A8 / G9..G10 | Acceptance/integration/quality gates. |
| D-22 | Owner deferral of human evidence, A1 acceptance and domain review to future scope. |

## 13. Canonical document map

| Document | Contents |
|---|---|
| [../README.md](../README.md) | Entry point, quick start, status, repository map. |
| [01-project-overview.md](01-project-overview.md) | This document: vision, domain, scope, actors, principles, requirements/gates summary. |
| [02-architecture.md](02-architecture.md) | Components, domain model, artifacts, API, deployment, workflows, frontend architecture, security summary. |
| [03-implementation-review.md](03-implementation-review.md) | Phase history P0–P9, decision register D-01..D-22, resolved questions, requirements baseline, deviations, deferred/future scope. |
| [04-language-and-compiler.md](04-language-and-compiler.md) | DSL grammar/semantics, IR, validation rules, drafting, language gateway, P6 evidence, creative extension. |
| [05-evaluation-and-testing.md](05-evaluation-and-testing.md) | Test strategy, golden corpus, property/metamorphic tests, model evaluation and all numeric diagnostics, performance, acceptance evidence. |
| [06-operations-and-reproducibility.md](06-operations-and-reproducibility.md) | Environment profile, configuration, run/backup/restore, troubleshooting, reproducibility report, P6 cloud/ops notes. |
| [07-security-and-privacy.md](07-security-and-privacy.md) | Security audit, containment, privacy, license inventory, residual risks. |
| [08-release-and-demo.md](08-release-and-demo.md) | Release notes/checklist, scope reconciliation, demo guide, frozen versions, limitations. |
