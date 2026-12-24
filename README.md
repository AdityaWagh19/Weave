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

As of 2026-12-24:

| Phase | Status | Summary |
|---|---|---|
| P0–P5 deterministic core | **Done** | Domain contracts, DSL/parser/semantics, canonical IR, pattern engine, validation, draft generation/loom mapping and discrete-event simulator. Creative layer (D-18/D-19) implemented and tested (`weave-design`). |
| P6 — NL intelligence & SLM | **Done as a phase (2026-12-24)** | Deterministic language path (DesignSpec baseline extractor, deterministic DSL emitter, contained gateway, clarification/unsupported handling, creative layer/session) is authoritative for R1. The SLM/front-end experiment (Qwen 0.5B/1.5B/3B bake-off, Groq/Gemini normalizer, hybrid router) is closed as synthetic diagnostic only and **not selected** for product/default/authority. |
| P7 — Visualization | **In progress** (started 2026-12-24) | Implementation underway in `apps/web`; design direction is the light Geniestudio-style system in root `DESIGN.md`, `tokens.json`, `variables.css` and `theme.css`. Not complete until verified. |
| P8 — Integration/API/persistence/exports | **In progress** (started 2026-12-24) | Implementation underway in `apps/api` for FastAPI, persistence, artifact store, orchestration, WebSocket and exports. Targets PostgreSQL-compatible SQLAlchemy models/migrations with a SQLite dev/test fallback (local environment has no Docker/PostgreSQL). Not complete until verified. |
| P9 — Hardening/performance/acceptance | **Not started/pending** | Starts once P7/P8 are stable. |

P6 evidence and gate status:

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
- **Verification snapshot:** the last verified full Python suite was **893
  passed** (2026-12-24, before P7/P8 changes). No new test total or P7/P8 test or
  build pass is claimed yet.

Live status and evidence are maintained in [`docs/progress.md`](docs/progress.md);
decision history is in [`docs/decisions.md`](docs/decisions.md). Full P6
metrics, hashes and provenance are in
[`docs/p6-dataset-and-evaluation.md`](docs/p6-dataset-and-evaluation.md) and
[`docs/p6-model-card.md`](docs/p6-model-card.md); the language-layer contract is
in [`docs/p6-language-gateway.md`](docs/p6-language-gateway.md).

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
   `DesignPreview`/SVG and `DesignSession`; synchronized 2D/3D inspection and
   `.weave`, ZIP/JSON and PNG/SVG exports are P7/P8 work in progress.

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
repository root, the verified deterministic checks are:

```bash
uv sync --all-groups
.venv\Scripts\python.exe scripts/check_docs.py
uv run pytest -q
pnpm --dir apps/web build   # when web changes are ready to verify
```

The deterministic packages need no model, database or network. The last
verified full Python suite was 893 passed before P7/P8 changes; P7/P8 app tests
and builds are not yet claimed. For ML reproduction and synthetic-only training
or evaluation, see [`ml/README.md`](ml/README.md),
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
| [`docs/parser-spike.md`](docs/parser-spike.md), [`docs/model-spike.md`](docs/model-spike.md) | Historical parser and P0 model feasibility spike reports. |
| [`docs/domain-review-checklist.md`](docs/domain-review-checklist.md) | DR-01..DR-10 claims (Deferred future scope, D-22; provisional). |
| [`docs/future-plans.md`](docs/future-plans.md) | Deferred capabilities and post-R1 evolution. |
| [`docs/instructions.md`](docs/instructions.md) | Engineering conventions and definition of done. |
| [`ml/README.md`](ml/README.md) | ML workspace layout, data/evaluation workflow and runbooks. |
| [`ml/data_generation/HUMAN_DATA.md`](ml/data_generation/HUMAN_DATA.md) | Deferred human-data workflow (never upload/fabricate). |
| [`ml/training/COLAB_TRAINING.md`](ml/training/COLAB_TRAINING.md) | Synthetic-only Colab training/evaluation runbook; Kaggle template under `ml/training/kaggle_eval_kernel_template.py`. |
| [`ml/spike/README.md`](ml/spike/README.md) | Historical local-only model spike harness and reports. |
| [`packages/design/`](packages/design/) | `weave-design`: motifs, creative lowering, preview/SVG, `DesignSession`. |
| [`plans/IMPLEMENTATION_ROADMAP.md`](plans/IMPLEMENTATION_ROADMAP.md) | Ordering, milestones, decision gates, vertical slice. |

## Design and motion direction (P7)

Root design direction for P7 lives in [`DESIGN.md`](DESIGN.md), `tokens.json`,
`variables.css` and `theme.css` (light Geniestudio-style system). The P7 motion
stack being integrated includes GSAP/ScrollTrigger, Motion, Lenis smooth scroll,
Three.js/R3F/Drei as compatible, Lucide, Radix primitives and 21st.dev-inspired
bespoke components. This work is in progress and not complete until verified.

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
- **R1 is not** a physical loom controller, Jacquard compiler, cloth-physics
  simulator or production certification tool. Correction engine, multi-layer
  structures, interactive matrix/draft editing and other `Should`/`Future`
  items are deferred; see [`docs/future-plans.md`](docs/future-plans.md). The
  creative layer (D-18/D-19) is implemented in scope; interactive editing is not.
- **Repository hygiene:** do not commit secrets, OAuth tokens, model weights,
  adapters, raw datasets, checkpoints or generated artifacts. Keep the
  deterministic core independent of database, API, frontend and model SDKs; a
  model output is untrusted data until all deterministic gates pass. See
  [`docs/instructions.md`](docs/instructions.md).

## License

MIT — see [`LICENSE`](LICENSE).
