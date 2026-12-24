# WEAVE

WEAVE is a local-first creative design system for shaft-based dobby weaving.
Start with an everyday brief — for example, “a navy 2/2 twill scarf with a
four-pick float limit and a small diamond border” — or write a short WEAVE
program. WEAVE turns that into an inspectable, deterministic pipeline:
provenance-aware **DesignSpec** → versioned **WEAVE DSL** → canonical **IR** →
interlacement matrix → validation → dobby draft → discrete-event loom
simulation, with an additive creative layer for motifs, colourways, panels and
product context.

WEAVE is built for weaving-specific creative design, where the hard part is not
only producing a valid draft but preserving what the designer meant. It connects
fabric-level intent to precise loom mechanics, reports assumptions, capability
limits and clarifications instead of silently simplifying the design, and keeps
every intermediate artifact reproducible and hashable.

The defining architectural claim is **model containment**. A small language
model may interpret natural language, but deterministic, independently testable
modules own correctness: the model cannot bypass schema, grammar, validator or
capability checks. The deterministic compiler, validator, draft generator,
simulator and creative lowering/preview modules are the product core. Local
inference is first-class, the deterministic core is fully offline, and optional
cloud compute is used only for approved synthetic-only training and evaluation
sweeps.

## Current phase status

As of 2026-12-25, **P0–P9 are Done for the local release candidate `0.1.0`**
(to be tagged `v0.1.0-rc1` after the P9 commit). This is a **local** release
candidate: Docker/PostgreSQL runtime and clean-machine install were not
executed, deployment remains local/trusted with no auth (D-14), and A1
acceptance/human data/DR-01..DR-10 domain review remain Deferred (future scope)
per D-22 and are not claimed.

| Phase | Status | Summary |
|---|---|---|
| P0–P5 deterministic core | **Done** | Domain contracts, DSL/parser/semantics, canonical IR, pattern engine, validation, draft generation/loom mapping and discrete-event simulator. Creative layer (D-18/D-19) implemented and tested (`weave-design`). |
| P6 — NL intelligence & SLM | **Done as a phase (2026-12-24)** | Deterministic language path (DesignSpec baseline extractor, deterministic DSL emitter, contained gateway, clarification/unsupported handling, creative layer/session) is authoritative for R1. The SLM/front-end experiment (Qwen 0.5B/1.5B/3B bake-off, Groq/Gemini normalizer, hybrid router) is closed as synthetic diagnostic only and **not selected** for product/default/authority. |
| P7 — Visualization | **Done (2026-12-25; commits `8e8baeb`, `4aa04b9`)** | React 19/Vite workspace in `apps/web`; Geniestudio light design system (root `DESIGN.md`, `tokens.json`, `variables.css`, `theme.css`, `inspo.mp4`); GSAP/ScrollTrigger, Motion, Lenis (landing only), Three.js/R3F/Drei 3D clay loom, Radix, Lucide; landing/gallery/live studio/designs routes; 2D Canvas matrix (fill container, repeat/expanded, zoom/pan/fit, validation highlights, selection/inspector, accessible table, viewport-culled cell cache/fast raster for 256×256), synchronized draft panels, validation/artifact inspectors, WebSocket simulation sync (snapshot/ordered events, duplicate/stale guards, `after_sequence` reconnect, REST controls), non-WebGL SVG/text fallback. |
| P8 — Integration/API/persistence/exports | **Done (implementation commit `9c11555`; local SQLite evidence)** | FastAPI `/api/v1` REST/WebSocket, SQLAlchemy 2 + Alembic metadata, content-addressed filesystem artifact store, orchestration, simulation sessions/recovery, exports (`.weave`, ZIP/JSON bundle, SVG, PNG, CSV; PDF deferred), backup/restore, security/observability baseline. PostgreSQL-compatible DDL/Alembic verified; Docker/PostgreSQL runtime not executed in this environment; no auth (D-14 local/trusted). |
| P9 — Hardening/performance/acceptance | **Done as local release candidate `0.1.0`** (tag `v0.1.0-rc1` after P9 commit) | Python 951 passed (54 API + 4 hardening), Ruff/mypy/docs clean; frontend build passes + 9 Vitest + 5 Playwright E2E (separate counts); NFR-PERF-01..07 measured/met (08 not applicable); security audit closed one medium streamed-body-limit fix; reproducibility/backup/restore matched; release checklist/demo/operator/release notes/acceptance evidence complete. |

P6 evidence and release-candidate status:

- **P6 is Done as a phase.** The deterministic language path is implemented,
  tested and selected as the authoritative R1 path. The SLM/front-end
  diagnostic experiment is closed as synthetic diagnostic only and not selected.
- **Latest P6 diagnostic results:** both full Gemini and deterministic hybrid
  evaluations failed D-09 gates and the owner's 85–90% target. Reports and
  provenance are committed (latest commit `b9c80b1`); no active Kaggle runs
  remain. 3B training remains **paused** at the synced step-200 checkpoint
  (`ml/out/colab/p6-creative-qwen3b-qlora-v2/synced/checkpoints/step-200`,
  preserved, resumable; no 3B result; pending owner stop/go).
- **A1 acceptance is not claimed or passed.** Human-reviewed seeds
  (0/300–600), human-authored held-out prompts (0/150–300) and DR-01..DR-10
  domain review remain **Deferred (future scope)** per D-22 (owner, 2026-12-24),
  not current-phase blockers. D-09 thresholds are unchanged and synthetic
  diagnostics are never acceptance-eligible.
- **Verification snapshot (2026-12-25):** Python **951 passed** (54 API + 4
  hardening tests); **frontend separately** production build passes, **9 Vitest
  tests passed** (3 files), **5 Playwright E2E tests passed** against live API +
  Vite + WebSocket, visual screenshots reviewed. Frontend tests are not added
  to the Python total. Golden data unchanged in P9; see
  [`docs/acceptance-evidence.md`](docs/acceptance-evidence.md) and
  [`docs/benchmark-report.md`](docs/benchmark-report.md).

Live status and evidence are maintained in [`docs/progress.md`](docs/progress.md);
decision history is in [`docs/decisions.md`](docs/decisions.md). Full P6
metrics, hashes and provenance are in
[`docs/p6-dataset-and-evaluation.md`](docs/p6-dataset-and-evaluation.md) and
[`docs/p6-model-card.md`](docs/p6-model-card.md); the language-layer contract is
in [`docs/p6-language-gateway.md`](docs/p6-language-gateway.md). P9 release
evidence is in [`docs/release-notes.md`](docs/release-notes.md),
[`docs/release-checklist.md`](docs/release-checklist.md),
[`docs/benchmark-report.md`](docs/benchmark-report.md),
[`docs/security-audit.md`](docs/security-audit.md),
[`docs/reproducibility-report.md`](docs/reproducibility-report.md) and
[`docs/acceptance-evidence.md`](docs/acceptance-evidence.md).

## R1 workflow

1. **Interpret** — normalize the request, extract intent and slots, and build a
   candidate DesignSpec with field provenance (`explicit`, `inferred`,
   `defaulted`), clarifications and unsupported items.
2. **Clarify** — return questions when requirements are missing, ambiguous,
   contradictory or unsupported instead of inventing values.
3. **Emit DSL** — convert a validated DesignSpec into canonical WEAVE DSL with
   the deterministic emitter (model-authored DSL remains optional and gated).
4. **Compile** — parse, semantically validate and lower the program to the
   canonical immutable IR.
5. **Generate and lower** — resolve the structure generator, produce the base
   interlacement matrix, then deterministically lower creative motifs/panels and
   report structured capability limitations.
6. **Validate** — run matrix, float, repeat, symmetry, conflict and capability
   rules and return structured findings with coordinates.
7. **Draft** — derive threading, tie-up, treadling/lift plan and reconstruct the
   matrix from the draft.
8. **Simulate** — execute the discrete pick cycle, commit each pick atomically at
   beat-up, and compare the final fabric with the expected matrix.
9. **Preview, inspect and export** — use the deterministic creative
   `DesignPreview`/SVG and `DesignSession`, the P7 synchronized 2D/3D workspace,
   and P8 exports (`.weave`, ZIP/JSON bundle, SVG, PNG, CSV; PDF deferred as a
   `Should` item).

## Key P6 results (synthetic diagnostics only)

All runs below are synthetic/assistant-authored diagnostics. They are **not**
acceptance evidence and do not satisfy A1. D-09 gates remain unchanged.

| Run / split | Schema | Exact supported | E2E compile | Creative exact | Clarification P / R | Latency p95 | Failed gates |
|---|---:|---:|---:|---:|---:|---:|---|
| 0.5B triage, 100 val | 0.9529 | 0.8471 | 0.9412 | 55/67 | 0.9231 / 1.0 | 20.308 s | exact_match, latency_p95 |
| 1.5B triage, 100 val | 0.9529 | 0.9176 | 0.9529 | 61/67 | 1.0 / 0.9167 | 33.48 s | latency_p95 |
| 1.5B full, validation 400 | 0.991 | 0.9369 | 0.991 | 276/293 | 1.0 / 0.975 | 39.137 s | latency_p95 |
| 1.5B full, independent 680 | 0.9605 | 0.3882 | 0.9589 | 276/680 | 0.9318 / 0.9318 | 61.875 s | exact_match, latency_p95 |
| Gemini front-end, validation 400 | 0.8919 | 0.8108 | 0.8799 | 246/293 | 0.9070 / 0.975 | 49.577 s | schema, exact, E2E, latency |
| Gemini front-end, independent 680 | 0.9145 | 0.5411 | 0.8487 | 427/680 | 0.4878 / 0.9091 | 58.48 s | schema, exact, E2E, clarification precision, latency |
| Hybrid front-end, validation 400 | 0.9189 | 0.8468 | 0.9129 | 248/293 | 0.95 / 0.95 | 48.465 s | schema, exact, latency |
| Hybrid front-end, independent 680 | 0.9145 | 0.5411 | 0.8487 | 427/680 | 0.4878 / 0.9091 | 56.269 s | schema, exact, E2E, clarification precision, latency |

Notes: every displayed run had deterministic emitter 1.0 and zero unsupported
hallucinations accepted as supported. The 1.5B full run is commits `fd3e838`
(training) and `6adc4a0` (evaluation); Gemini/hybrid provenance, exact-all,
slot P/R/F1, repair and status-confusion breakdowns are recorded in
[`docs/p6-dataset-and-evaluation.md`](docs/p6-dataset-and-evaluation.md) §4.5–4.6
and [`docs/p6-model-card.md`](docs/p6-model-card.md) §7–8. The historical local
v10 adapter (`p6-qwen05b-lora-v10`) passed all D-09 diagnostic gates on the
129-prompt assistant-authored `p6-independent-eval-v1` set, but it is also
diagnostic only, not human-accepted ([`docs/p6-model-card.md`](docs/p6-model-card.md)
§4). Full Gemini and hybrid both fail D-09 gates and the 85–90% target (hybrid
independent accuracy equals full Gemini; hybrid validation remains below the
1.5B baseline). 3B remains paused with no result.

## Quick start and checks

Prerequisites: Python 3.12 with `uv`; Node 22/pnpm for the web app. From the
repository root, the verified local checks are:

```bash
uv sync --all-groups
.venv\Scripts\python.exe scripts/check_docs.py
.venv\Scripts\python.exe -m pytest -q          # Python: 951 passed
.venv\Scripts\python.exe -m ruff check .
.venv\Scripts\python.exe -m mypy
pnpm --dir apps/web build                       # frontend build passes
pnpm --dir apps/web test                        # Vitest: 9 passed
pnpm --dir apps/web test:e2e                    # Playwright: 5 passed (starts API + Vite)
```

The deterministic packages need no model, database or network. Python and
frontend test counts are reported separately (951 Python; 9 Vitest + 5
Playwright). Local demo/API guides: [`docs/demo-guide.md`](docs/demo-guide.md),
[`docs/operator-guide.md`](docs/operator-guide.md), and
[`apps/api/README.md`](apps/api/README.md); reproducible scripts:
`scripts/demo.py`, `scripts/benchmark.py`, `scripts/reproducibility_check.py`.
PostgreSQL/Docker runtime was not executed locally (SQLite fallback tested).
For ML reproduction and synthetic-only training or evaluation, see
[`ml/README.md`](ml/README.md),
[`docs/p6-dataset-and-evaluation.md`](docs/p6-dataset-and-evaluation.md) §5 and
[`ml/training/COLAB_TRAINING.md`](ml/training/COLAB_TRAINING.md). Human-data
work is Deferred (future scope); when resumed, start with
[`ml/data_generation/HUMAN_DATA.md`](ml/data_generation/HUMAN_DATA.md) — human
data stays local/controlled and must never be uploaded or fabricated.

## Repository and documentation map

| Path | Contents |
|---|---|
| [`docs/context.md`](docs/context.md) | Vision, domain primer, scope, assumptions, feasibility. |
| [`docs/requirements.md`](docs/requirements.md) | FR/DR/NFR register, acceptance gates, traceability. |
| [`docs/decisions.md`](docs/decisions.md) | Confirmed decision register (D-01..D-22, D-20 amendment, D-22 deferral). |
| [`docs/progress.md`](docs/progress.md) | Living phase, gate and work status dashboard. |
| [`docs/domain-model.md`](docs/domain-model.md) | Matrix, structures, floats, drafts, loom model. |
| [`docs/language-and-ir.md`](docs/language-and-ir.md) | DSL grammar, semantics, AST, IR, hashing. |
| [`docs/validation-and-drafting.md`](docs/validation-and-drafting.md) | Validation rules and draft algorithms. |
| [`docs/architecture.md`](docs/architecture.md) | Components, data, API, deployment, security. |
| [`docs/workflows.md`](docs/workflows.md) | End-to-end pipelines and simulation lifecycle. |
| [`docs/testing.md`](docs/testing.md) | Test strategy, golden data, model evaluation, acceptance. |
| [`docs/environment-and-training-profile.md`](docs/environment-and-training-profile.md) | Measured workstation, training envelope, fallback ladder. |
| [`docs/p0-foundation.md`](docs/p0-foundation.md) | P0 evidence: contracts, golden corpus, artifacts, CI. |
| [`docs/p1-compiler-ir.md`](docs/p1-compiler-ir.md) | P1 evidence: compiler, immutable IR, golden hashes, CLI. |
| [`docs/p2-pattern-engine.md`](docs/p2-pattern-engine.md) | P2 evidence: generators, transforms, golden matrices. |
| [`docs/p3-validation-engine.md`](docs/p3-validation-engine.md) | P3 evidence: validation rules, hash-linked reports. |
| [`docs/p4-draft-generation.md`](docs/p4-draft-generation.md) | P4 evidence: signature grouping, loom profiles, draft hashes. |
| [`docs/p5-simulator.md`](docs/p5-simulator.md) | P5 evidence: state machine, atomic commits, replay traces. |
| [`docs/p6-language-gateway.md`](docs/p6-language-gateway.md) | P6 language layer: DesignSpec, baseline, emitter, gateway. |
| [`docs/p6-dataset-and-evaluation.md`](docs/p6-dataset-and-evaluation.md) | Canonical P6 dataset/evaluation evidence, metrics and provenance. |
| [`docs/p6-model-card.md`](docs/p6-model-card.md) | Canonical P6 model card: local v10, D-21 1.5B, paused 3B, Gemini/hybrid. |
| [`docs/p6-operations-privacy.md`](docs/p6-operations-privacy.md) | P6 trust boundary, bounds, logging/redaction, degraded path. |
| [`docs/release-checklist.md`](docs/release-checklist.md), [`docs/benchmark-report.md`](docs/benchmark-report.md) | P9 release scope/version freeze/checklist; reference environment, NFR-PERF-01..07 results, API smoke, caveats. |
| [`docs/security-audit.md`](docs/security-audit.md), [`docs/reproducibility-report.md`](docs/reproducibility-report.md) | P9 security/isolation/privacy audit, findings, license note; reload/reproduce/backup/restore/re-simulate hashes and commands. |
| [`docs/acceptance-evidence.md`](docs/acceptance-evidence.md) | P9 A1–A8/G9/G10 evidence map and gate status. |
| [`docs/demo-guide.md`](docs/demo-guide.md), [`docs/operator-guide.md`](docs/operator-guide.md), [`docs/release-notes.md`](docs/release-notes.md) | P9 user/demo guide, operator guide, 0.1.0-rc1 release candidate notes and evidence index. |
| [`docs/parser-spike.md`](docs/parser-spike.md), [`docs/model-spike.md`](docs/model-spike.md) | Historical parser and P0 model feasibility spike reports. |
| [`docs/domain-review-checklist.md`](docs/domain-review-checklist.md), [`docs/future-plans.md`](docs/future-plans.md) | DR-01..DR-10 claims (Deferred future scope, D-22; provisional); deferred/post-R1 capabilities. |
| [`docs/instructions.md`](docs/instructions.md) | Engineering conventions and definition of done. |
| [`apps/api/README.md`](apps/api/README.md) | P8 API endpoints, configuration, trust boundary, backup/restore. |
| [`apps/web/README.md`](apps/web/README.md) | P7 web workspace design direction, commands, routes, 2D/3D notes. |
| [`ml/README.md`](ml/README.md) | ML workspace layout, data/evaluation workflow and runbooks. |
| [`plans/IMPLEMENTATION_ROADMAP.md`](plans/IMPLEMENTATION_ROADMAP.md) | Ordering, milestones, decision gates, vertical slice. |

## Design and motion direction (P7 — implemented)

The P7 light Geniestudio-style design system lives in root [`DESIGN.md`](DESIGN.md),
`tokens.json`, `variables.css` and `theme.css` (with `inspo.mp4` as motion/
composition reference). The implemented stack in `apps/web` includes React 19,
TypeScript, Vite, GSAP/ScrollTrigger, Motion, Lenis (landing only), Three.js/
React Three Fiber/Drei 3D clay loom, Radix primitives and Lucide. Routes cover
landing/overview, sample gallery, live deterministic studio and saved designs;
the 2D Canvas matrix supports repeat/expanded views, zoom/pan/fit, validation
highlights, selection/inspector, accessible table and viewport-culled fast
raster for 256×256. WebSocket sync follows authoritative snapshots/events and a
non-WebGL SVG/text fallback keeps matrix/draft/validation inspectable. P7 is
Done with 9 Vitest + 5 Playwright E2E passing; performance measurements are in
[`docs/benchmark-report.md`](docs/benchmark-report.md) §5 (headless Chromium/
SwiftShader caveat).

## Guardrails and deferred scope

- **Model containment:** prompts, DSL, model output and uploaded artifacts are
  untrusted; deterministic schema, parser, semantic and capability checks are
  final. The deterministic DSL emitter is the guaranteed production path.
- **D-09 thresholds are unchanged.** Speed, local hardware or cloud compute
  never lowers validation or acceptance thresholds; synthetic, curriculum and
  assistant-authored diagnostics are never acceptance-eligible.
- **A1 acceptance is not claimed/passed.** Human-reviewed seeds (0/300–600),
  human-authored held-out prompts (0/150–300) and DR-01..DR-10 domain review are
  **Deferred (future scope)** per D-22 (2026-12-24), not active current-phase
  blockers. Human data is never fabricated, relabelled or uploaded; textile
  formulas and golden data remain provisional.
- **D-20 cloud policy (confirmed 2026-12-21; amended 2026-12-24):** optional
  synthetic-only LoRA/QLoRA training and evaluation sweeps via Google Colab
  CLI/cloud GPU (existing tooling/fallback) and Kaggle Notebooks T4 x2
  (approx. 30 GPU-h/week, 12h sessions) are allowed for synthetic/curriculum
  data only. Never upload human-authored held-out prompts, human-reviewed seeds,
  private/user data, secrets, API keys or Kaggle/OAuth tokens; credentials stay
  outside the repo and datasets/kernels stay private with manifest/hash
  verification. Local training is the default/fallback, local inference is
  first-class with no hosted inference dependency at request time, and the
  deterministic core stays fully offline. No full fine-tuning or from-scratch
  training; 7B+ requires a separate explicit owner decision.
- **Local release-candidate limitation:** Docker/PostgreSQL runtime, clean-
  machine install, physical-GPU browser profiling and a full frontend
  dependency/license audit were not executed. R1 is local/trusted single-user
  with no auth (D-14); public deployment requires auth/TLS/per-project
  authorization/shared limits first. PDF export is a deferred `Should` item
  (`422`); CSV is implemented. Correction engine (D-15 waiver), broken twill/rib,
  multi-layer/Jacquard, interactive matrix/draft editing and other `Should`/
  `Future` items are deferred; see [`docs/future-plans.md`](docs/future-plans.md).
- **Repository hygiene:** do not commit secrets, OAuth tokens, model weights,
  adapters, raw datasets, checkpoints or generated artifacts. Keep the
  deterministic core independent of database, API, frontend and model SDKs; a
  model output is untrusted data until all deterministic gates pass. See
  [`docs/instructions.md`](docs/instructions.md).

## License

MIT — see [`LICENSE`](LICENSE).
