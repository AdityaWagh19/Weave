# WEAVE

WEAVE is a local-first creative design system for shaft-based dobby weaving.
Start with an everyday brief — for example, “a navy 2/2 twill scarf with a
four-pick float limit and a small diamond border” — or write a short WEAVE
program. WEAVE turns that into an inspectable, deterministic pipeline:
provenance-aware **DesignSpec** → versioned **WEAVE DSL** → canonical **IR** →
interlacement matrix → validation → dobby draft → pick-by-pick loom simulation,
with an additive creative design preview for motifs, colourways, panels and
product context.

WEAVE is built for weaving-specific creative design, where the hard part is not
only producing a valid draft but preserving what the designer meant. It connects
fabric-level intent to precise loom mechanics, reports assumptions, capability
limits and clarifications instead of silently simplifying the design, and keeps
every intermediate artifact reproducible and hashable.

The defining architectural claim is **model containment**. A small language model
can interpret natural language, but deterministic, independently testable modules
own correctness: the model cannot bypass schema, grammar, validator or capability
checks. The deterministic compiler, validator, draft generator, simulator and
creative lowering/preview modules are the product core. Local inference is
first-class, the deterministic core is fully offline, and optional cloud compute
is used only for approved synthetic-only training and evaluation sweeps.

## Why it matters

Hand-weaving software often forces a choice between a friendly description and a
precise, inspectable loom program. WEAVE connects the two while keeping every
intermediate step visible:

- the interpreted design and every assumption are inspectable;
- the DSL and canonical IR are versioned, deterministic and reproducible;
- creative intent (motifs, panels, colourways, application context) is preserved
  and lowered deterministically, with capability limitations reported explicitly;
- invalid or unweavable patterns are rejected with structured diagnostics;
- the same design can be validated, drafted, simulated and previewed;
- the model cannot silently invent textile rules or mutate designs directly.

R1 is **not** a physical loom controller, a Jacquard compiler, a cloth-physics
simulator or a production certification tool. See
[`docs/future-plans.md`](docs/future-plans.md) for deferred work.

## Current status

| Area | Status |
|---|---|
| P0–P5 deterministic core | Implemented: domain contracts, DSL/parser/semantics, canonical IR, pattern engine, validation, draft generation/loom mapping and discrete-event simulator |
| Creative weaving layer (D-18/D-19) | Implemented: additive creative DesignSpec/DSL/IR fields, motif/panel lowering, capability limitations, `DesignPreview`/SVG and `DesignSession` |
| P6 deterministic NL layer and containment | Implemented: DesignSpec schema/provenance, deterministic emitter, contained gateway, model-run provenance, local HF adapter, frozen evaluation harness and operations/privacy controls |
| P6 data and training | `p6-creative-v2` (17,355 synthetic records) and `p6-creative-independent-v1` (680 assistant-authored diagnostic prompts) delivered; local 100-step smoke and real Colab T4 v1 smokes completed; 0.5B and 1.5B v2 triage diagnostics completed; **1.5B selected as triage winner** and its full `p6-creative-v2` run is in progress; 3B not started |
| Human data and A1 acceptance | **Blocked**: human-reviewed seeds 0/300–600 and human-authored held-out prompts 0/150–300; synthetic/curriculum/assistant-authored diagnostics are not acceptance-eligible |
| Domain review | Pending: DR-01..DR-10 textile review has not been signed off ([checklist](docs/domain-review-checklist.md)) |
| P7 visualization, P8 integration/API/exports, P9 hardening | Not started; `apps/web` is a shell only. The higher-level creative `DesignPreview`/SVG backend exists in `weave-design` and is separate from the P7 workspace |

Live status and evidence links are maintained in [`docs/progress.md`](docs/progress.md);
decision history is in [`docs/decisions.md`](docs/decisions.md). D-09 thresholds are
unchanged; synthetic diagnostics are never relabelled as human evidence.

### v2 triage snapshot (synthetic diagnostics only)

Both candidates were trained on Colab T4 for 800 steps and evaluated on the same
100 validation cases with `max_new_tokens=384` and an explicit 180 s gateway
timeout. These are diagnostic comparisons, not D-09/A1 acceptance evidence.

| Candidate | Best val loss | Schema | Exact supported | E2E compile | Creative exact | Clarification P/R | Latency mean / p95 | Failed gates |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| 0.5B FP16 LoRA | 0.00571 | 0.9529 | 0.8471 | 0.9412 | 55/67 | 0.9231 / 1.0 | 9.362 s / 20.308 s | exact_match, latency_p95 |
| 1.5B NF4 QLoRA | 0.003815 | 0.9529 | 0.9176 | 0.9529 | 61/67 | 1.0 / 0.9167 | 18.377 s / 33.48 s | latency_p95 |

Both had 0/3 unsupported hallucinations and deterministic emitter 1.0. Both fail
the T4 latency gate (8 s for 0.5B, 15 s for 1.5B). The full winner recipe runs up
to 2,000 steps/one epoch, 400 validation cases, the full 680 independent cases and
`max_new_tokens=768`; 3B is trained only if both smaller candidates fail the
quality gates.

## What R1 is specified to deliver

- Natural-language interpretation into a schema-validated DesignSpec with field
  provenance (explicit, inferred, defaulted), clarifications, unsupported items
  and additive creative fields (`application`, `physical_dimensions`,
  `colourways`, `motifs`, `panels`, `construction`).
- A versioned, declarative WEAVE DSL with a parser, semantic analyser and
  canonical immutable IR, including optional creative `design`, `physical`,
  `colourway`, `motif`, `panel` and `construction` declarations that preserve
  non-creative IR hashes when absent.
- Pattern generators for the frozen R1 structure set: plain, 2/2 basket, twill
  2/2, 2/1 and 3/1, 5-/8-end satin/sateen, diamond and herringbone, plus the
  frozen ordered transformations.
- Deterministic validation (float limits, repeat/fundamental-period semantics,
  symmetry, conflicts and loom capability checks), draft generation (threading,
  tie-up, treadling/lift plan, reconstruction), and a discrete-event dobby
  simulator with atomic pick commit, replay and final topology comparison.
- Deterministic creative lowering (`weave-design`): motif masks, panel
  placement/tiling, structured capability limitations, realization through the
  validation/draft/simulation pipeline, higher-level DesignPreview/SVG and a
  deterministic `DesignSession` state machine.
- The R1 target also includes the P7 2D/3D synchronized inspector and preview,
  the P8 FastAPI/PostgreSQL/artifact-store integration and `.weave`, ZIP/JSON and
  PNG/SVG exports (CSV and human-readable reports optional), followed by P9
  hardening. Those phases are not implemented yet.

## High-level architecture

```mermaid
flowchart LR
  U[Designer] -->|brief or WEAVE program| WEB[Web UI]
  WEB --> API[FastAPI service]
  API --> NL[NL front end<br/>DesignSpec + provenance]
  NL -.->|optional extraction| ML[Small language model<br/>LoRA/QLoRA adapter]
  NL --> EMIT[Deterministic DSL emitter]
  EMIT --> COMP[Compiler<br/>parser · semantics · IR]
  COMP --> PAT[Pattern engine]
  PAT --> LOW[Creative lowering<br/>motifs · panels · capabilities]
  LOW --> VAL[Validation engine]
  VAL --> DRF[Draft generator]
  DRF --> SIM[Loom simulator]
  SIM --> VIZ[2D matrix/draft<br/>3D loom view]
  LOW --> PREV[Design preview<br/>motif/colour/placement]
  NL --> SESS[DesignSession<br/>interpret · clarify · update · realize]
  SESS --> LOW
  SESS --> PREV
  API --> DB[(PostgreSQL)]
  API --> STORE[(Artifact store)]
  SIM --> STORE
  PREV --> STORE
  API --> EXP[Export service<br/>.weave · ZIP/JSON · PNG/SVG]

  subgraph CORE[Deterministic core - authoritative]
    EMIT
    COMP
    PAT
    LOW
    VAL
    DRF
    SIM
    PREV
  end
```

Solid arrows are the authoritative pipeline. The dotted arrow is optional model
assistance: the model may extract a DesignSpec, but it cannot bypass schema,
grammar, semantic or capability validation. The deterministic DSL emitter is the
guaranteed production path.

## How a design flows through the system

1. **Interpret** — normalize the request, extract intent and slots, and build a
   candidate DesignSpec with provenance.
2. **Clarify** — detect missing, ambiguous, contradictory or unsupported
   requirements instead of inventing values.
3. **Emit DSL** — convert the validated DesignSpec into canonical WEAVE DSL with
   the deterministic emitter (model-authored DSL stays optional and gated).
4. **Compile** — parse, semantically validate and lower the program into the
   canonical immutable IR.
5. **Generate and lower** — resolve the structure generator, produce the base
   interlacement matrix, transformations and repeat metadata, then deterministically
   lower creative motifs/panels and report capability limitations.
6. **Validate** — run matrix, float, repeat, symmetry, conflict and capability
   rules and return structured findings.
7. **Draft** — derive threading, tie-up, treadling/lift plan and reconstruct the
   matrix from the draft.
8. **Simulate** — execute the discrete pick cycle, commit each pick atomically at
   beat-up, and compare the final fabric with the expected matrix.
9. **Preview, inspect and export** — generate the higher-level creative preview
   and (in the planned P7/P8 work) inspect the synchronized 2D/3D simulation state
   and export a reproducible artifact bundle.

## DSL and data strategy

This is deliberately not “made-up rules wrapped in a prompt”.

### The DSL

- **Declarative and typed.** The language describes structures, repeats, yarns,
  constraints, transformations, loom targets and optional creative design context
  (application, physical dimensions, colourways, motifs, panels and construction).
  It has no loops, functions or host-language code.
- **Grounded in textile semantics.** Every construct maps to a documented domain
  concept, generator formula or validator rule. The v1 grammar and structure
  registry were frozen before dataset work; textile formulas still require the
  domain-review evidence recorded in the decision register.
- **Versioned and frozen before training data.** The grammar is implemented with
  Lark, with explicit units, source spans, stable diagnostics and a compatibility
  policy. A parser/semantic layer is the authority.
- **Canonical IR.** The compiler produces deterministic, hashable IR; the generated
  matrix remains a separate hash-linked artifact.
- **Interoperability-aware.** WIF is a useful semantic/interop reference and a
  possible future import/export target, but it is not a training dataset and does
  not replace the WEAVE DSL.

### The dataset

There is **no standard public natural-language → weave-DSL dataset**. Building one
honestly is part of the project:

- **Synthetic prompts from valid structured specifications** — not unconstrained
  model paraphrasing. D-21 delivered `p6-creative-v2`: **17,355 synthetic records**
  (15,587 train / 1,768 validation; 2,890 groups; 12,099 creative records and
  5,256 legacy records), covering motifs, panels, colourways, product/physical
  context, construction, updates and unseen combinations. Historical
  `p6-synthetic-v9` (3,647 records) and `p6-creative-v1` (3,959 records) are
  preserved. Raw data is gitignored; manifests and hashes are committed under
  `ml/data_generation/manifests/`.
- **Independent assistant-authored diagnostics** — `p6-creative-independent-v1`
  has 680 prompts from 170 disjoint groups with zero overlap with v2
  train+validation. It is diagnostic only and **not human acceptance-eligible**.
- **Human-reviewed seed examples** — grounded in textile references and reviewed
  for terminology and correctness. Target remains **300–600** (0 today); never
  fabricated or uploaded to cloud compute.
- **Held-out human-authored test set** — never used for training, template design
  or threshold tuning. Target remains **150–300** (0 today); stays local/controlled
  and is never uploaded to cloud compute; A1 remains blocked on it.
- **Negative and edge cases** — omissions, conflicts, invalid values, unsupported
  structures and terminology variants.
- **Grouped splits** — split by underlying pattern specification to prevent
  paraphrase leakage.

The model strategy is a consistent `Qwen2.5-Instruct` candidate ladder
(0.5B/1.5B/3B) with the same tokenizer, prompt template, target format, seed,
data splits, evaluation harness and LoRA/QLoRA recipe. `precision=auto` uses
FP16 on Turing GPUs (GTX 1650 and Colab T4) and BF16 only on compute capability
>=8. Smoke configs (`p6-creative-qwen05b-lora-smoke-v1.json`,
`p6-creative-qwen15b-qlora-smoke-v1.json`: 100 steps, 20 validation + 20
independent eval) use `p6-creative-v1`; triage configs
(`p6-creative-qwen05b-lora-triage-v2.json`,
`p6-creative-qwen15b-qlora-triage-v2.json`: 800 steps, 100 validation,
`max_new_tokens=384`, no independent eval) are diagnostics only; full configs
(`p6-creative-qwen05b-lora-v2.json`, `p6-creative-qwen15b-qlora-v2.json`,
`p6-creative-qwen3b-qlora-v2.json`: up to 2,000 steps/one epoch, grad_accum 8,
evaluation every 100 steps, save every 200, validation_limit 400, full 680
independent cases for the final winner, `max_new_tokens=768`, 180 s evaluation
timeout) use `p6-creative-v2`. The smallest candidate passing D-09 thresholds
plus creative diagnostics with acceptable local serving/latency is selected.

Optional cloud-assisted LoRA/QLoRA training and synthetic-only evaluation sweeps
via Google Colab CLI / cloud GPU are approved under D-20 (2026-12-21) for
synthetic/curriculum data only. Never upload human-authored held-out prompts,
human-reviewed seeds, private/user data, secrets or OAuth tokens. Local training
remains the default/fallback, local inference remains first-class with no hosted
inference dependency at request time, and deterministic stages stay fully
offline. LoRA/QLoRA only: no full fine-tuning and no training from scratch; 7B+
requires a separate explicit owner decision. See
[`ml/training/COLAB_TRAINING.md`](ml/training/COLAB_TRAINING.md) and
[`docs/environment-and-training-profile.md`](docs/environment-and-training-profile.md).

Evaluation covers schema validity, slot precision/recall/F1, exact spec match, DSL
validity, unsupported hallucinations, clarification quality, creative diagnostics
and latency. Working thresholds and the full data/compute plan are in
[`docs/decisions.md`](docs/decisions.md) and
[`docs/environment-and-training-profile.md`](docs/environment-and-training-profile.md).

## Implementation phases

| Phase | Primary outcome | Plan |
|---|---|---|
| P0 | Domain/decision baseline, golden examples, repository/CI foundation | [phase-0](plans/phase-0-domain-and-foundation.md) |
| P1 | DSL → AST → semantic model → canonical IR | [phase-1](plans/phase-1-dsl-compiler-ir.md) |
| P2 | R1 structure generators, transformations, golden matrices | [phase-2](plans/phase-2-pattern-engine.md) |
| P3 | Validation rules and reports | [phase-3](plans/phase-3-validation-engine.md) |
| P4 | Draft generation, loom mapping, reconstruction | [phase-4](plans/phase-4-draft-generation.md) |
| P5 | Deterministic loom simulator and replay | [phase-5](plans/phase-5-loom-simulator.md) |
| P6 | NL dataset/model pipeline, evaluation, containment | [phase-6](plans/phase-6-nl-slm.md) |
| P7 | 2D matrix/draft UI and 3D loom view | [phase-7](plans/phase-7-visualization.md) |
| P8 | API, PostgreSQL, artifact store, exports, orchestration | [phase-8](plans/phase-8-integration-api-persistence.md) |
| P9 | Hardening, performance, security, acceptance | [phase-9](plans/phase-9-hardening-acceptance.md) |

Plan P5 is the simulator and plan P6 is the SLM; this differs from the SRS's phase
numbering. The mapping and dependency graph are in
[`plans/IMPLEMENTATION_ROADMAP.md`](plans/IMPLEMENTATION_ROADMAP.md).

## Repository map

| Path | Contents |
|---|---|
| [`docs/context.md`](docs/context.md) | Vision, domain primer, scope, assumptions, feasibility. |
| [`docs/requirements.md`](docs/requirements.md) | FR/DR/NFR register, acceptance gates, traceability. |
| [`docs/decisions.md`](docs/decisions.md) | Decision register and approval history. |
| [`docs/progress.md`](docs/progress.md) | Living phase/gate/decision status dashboard. |
| [`docs/domain-model.md`](docs/domain-model.md) | Matrix, structures, floats, drafts, loom model. |
| [`docs/language-and-ir.md`](docs/language-and-ir.md) | DSL grammar, semantics, AST, IR, hashing. |
| [`docs/validation-and-drafting.md`](docs/validation-and-drafting.md) | Validation rules and draft algorithms. |
| [`docs/architecture.md`](docs/architecture.md) | Components, data, API, deployment, security. |
| [`docs/workflows.md`](docs/workflows.md) | End-to-end pipelines and simulation lifecycle. |
| [`docs/testing.md`](docs/testing.md) | Test strategy, golden data, model evaluation, acceptance. |
| [`docs/environment-and-training-profile.md`](docs/environment-and-training-profile.md) | Measured workstation, model/training envelope, fallback ladder. |
| [`docs/parser-spike.md`](docs/parser-spike.md) | Grammar v1.0 parser implementation report and limitations. |
| [`docs/model-spike.md`](docs/model-spike.md) | Historical P0 local model feasibility spike (D-17-era). |
| [`docs/p0-foundation.md`](docs/p0-foundation.md) | P0 evidence: domain contracts, golden corpus, artifacts, CI. |
| [`docs/domain-review-checklist.md`](docs/domain-review-checklist.md) | Textile-domain review claims DR-01..DR-10 pending expert sign-off. |
| [`docs/p1-compiler-ir.md`](docs/p1-compiler-ir.md) | P1 evidence: compiler, immutable canonical IR, golden hashes, CLI. |
| [`docs/p2-pattern-engine.md`](docs/p2-pattern-engine.md) | P2 evidence: generators, transforms, artifacts/hashes, golden matrices. |
| [`docs/p3-validation-engine.md`](docs/p3-validation-engine.md) | P3 evidence: validation rules, hash-linked reports, golden corpus. |
| [`docs/p4-draft-generation.md`](docs/p4-draft-generation.md) | P4 evidence: signature grouping, loom profiles, draft artifact hashes. |
| [`docs/p5-simulator.md`](docs/p5-simulator.md) | P5 evidence: state machine, atomic commits, events/replay, golden traces. |
| [`docs/p6-language-gateway.md`](docs/p6-language-gateway.md) | P6 language layer: DesignSpec, baseline, emitter, gateway and containment. |
| [`docs/p6-dataset-and-evaluation.md`](docs/p6-dataset-and-evaluation.md) | P6 dataset/evaluation evidence, triage/full results and A1/human-data status. |
| [`docs/p6-model-card.md`](docs/p6-model-card.md) | Local Qwen2.5-0.5B-Instruct LoRA adapter card and limitations. |
| [`docs/p6-operations-privacy.md`](docs/p6-operations-privacy.md) | P6 trust boundary, bounds, logging/redaction and degraded manual path. |
| [`docs/future-plans.md`](docs/future-plans.md) | Deferred capabilities and post-R1 evolution. |
| [`docs/instructions.md`](docs/instructions.md) | Engineering conventions and definition of done. |
| [`ml/README.md`](ml/README.md) | ML workspace layout, data/evaluation workflow and Colab entry points. |
| [`ml/data_generation/HUMAN_DATA.md`](ml/data_generation/HUMAN_DATA.md) | Required human-authored held-out and human-reviewed seed workflow. |
| [`ml/training/COLAB_TRAINING.md`](ml/training/COLAB_TRAINING.md) | Synthetic-only Colab training/evaluation runbook, triage and resume workflow. |
| [`ml/spike/README.md`](ml/spike/README.md) | Historical local-only model spike harness and result reports. |
| [`packages/design/`](packages/design/) | `weave-design`: motifs, creative lowering, preview/SVG and `DesignSession`. |
| [`plans/IMPLEMENTATION_ROADMAP.md`](plans/IMPLEMENTATION_ROADMAP.md) | Ordering, milestones, decision gates, vertical slice. |

## Getting started

Prerequisites: Python 3.12 and [uv](https://docs.astral.sh/uv/); Node 22 and pnpm
for the web shell. From the repository root:

```bash
uv sync --all-groups
uv run python scripts/check_docs.py
uv run ruff check .
uv run mypy packages/domain/src packages/dsl/src packages/compiler/src packages/patterns/src packages/validation/src packages/drafts/src packages/simulator/src packages/language/src packages/design/src
uv run pytest -q

cd apps/web
pnpm install --frozen-lockfile
pnpm build
```

The deterministic packages need no model, database or network. For local/cloud
ML training and evaluation, read [`ml/README.md`](ml/README.md) and
[`ml/training/COLAB_TRAINING.md`](ml/training/COLAB_TRAINING.md). To contribute
human data, read [`ml/data_generation/HUMAN_DATA.md`](ml/data_generation/HUMAN_DATA.md)
first; human data stays local/controlled and must never be uploaded.

Recommended reading order: [`docs/context.md`](docs/context.md) →
[`docs/requirements.md`](docs/requirements.md) →
[`docs/decisions.md`](docs/decisions.md) →
[`docs/domain-model.md`](docs/domain-model.md) →
[`docs/language-and-ir.md`](docs/language-and-ir.md) →
[`docs/validation-and-drafting.md`](docs/validation-and-drafting.md) →
[`docs/architecture.md`](docs/architecture.md) →
[`docs/workflows.md`](docs/workflows.md) →
[`docs/testing.md`](docs/testing.md) →
[`plans/IMPLEMENTATION_ROADMAP.md`](plans/IMPLEMENTATION_ROADMAP.md).

## Development environment and model scope

Measured reference workstation: Windows 11, Intel Core i5-11320H (4C/8T), 8 GB
RAM, NVIDIA GTX 1650 with 4 GB VRAM, Python 3.12 and CUDA 12.1. The deterministic
core — DSL, compiler, patterns, validation, drafts and simulator — is CPU-only and
does not require a model.

The SLM/training scope is right-sized to this machine while preserving R1
requirements and remaining local-first:

- local LoRA/QLoRA for 0.5B–1.5B models, batch 1 and gradient checkpointing is the
  default/fallback (D-17);
- optional cloud-assisted LoRA/QLoRA training and synthetic-only evaluation
  sweeps via Google Colab CLI / cloud GPU are approved under D-20 (2026-12-21)
  for **synthetic/curriculum data only**. Real Colab T4 v1 smokes and v2 triage
  diagnostics have run through the pinned CLI (including native Windows via the
  isolated Colab CLI); T4 is the only accelerator available on the current
  account. Never upload human-authored held-out prompts, human-reviewed seeds,
  private/user data, secrets or OAuth tokens; human-authored held-out evaluation
  stays local/controlled;
- the full 1.5B v2 winner run in progress uses the same shared recipe and
  checkpoint resume/sync across Colab sessions; 3B is trained only if needed;
- LoRA/QLoRA only: no full fine-tuning and no training from scratch; 7B+
  training/inference requires a separate explicit owner decision;
- a deterministic DSL emitter remains the reliable production path, with
  model-authored DSL evaluated behind the same validation gates.

Quality thresholds are not lowered to fit local or cloud hardware. Historical P0
spike results and the local-only recommendation are in
[`docs/model-spike.md`](docs/model-spike.md). Current approved policy is
local-first plus optional cloud-assisted synthetic/curriculum training/eval
sweeps (D-20/D-21). P6 remains in progress, human data/A1 remains blocked
(0/300–600 reviewed, 0/150–300 held-out), and domain review remains pending.

## Documentation conventions

| Label | Meaning |
|---|---|
| **Confirmed** | Explicit R1 requirement or a decision signed off by the project owner. |
| **Proposed** | A recommended interpretation or technical choice that still needs validation/approval. Safe to implement behind an interface, not safe to claim as final. |
| **Assumption** | Believed true for planning; must be validated. Does not create an obligation. |
| **Open** | Unresolved decision. Dependent tasks are blocked or must isolate the choice. |
| **Deferred** | Explicitly outside R1, or a `Should`/`Future` item consciously deferred. |

Requirement IDs (`FR-`, `DR-`, `NFR-`), decision IDs (`D-`) and open questions
(`Q-`) are stable. Do not silently promote a **Proposed** choice to **Confirmed**;
record the approver and date in [`docs/decisions.md`](docs/decisions.md). SRS section
numbers are retained as traceability references. Every phase plan contains the
same nine sections: objective, prerequisites, tasks, references, deliverables,
dependencies, testing, completion criteria and risks.

## Contributing

Do not commit secrets, OAuth tokens, model weights, adapters, raw datasets,
checkpoints or generated artifacts. Keep the deterministic core independent of the
database, API, frontend and model SDKs. A model output is untrusted data until
schema, grammar, semantic and capability checks pass. Preserve run logs,
provenance and local evidence outside Git; only manifests, configs, metrics and
approved reports are committed. See [`docs/instructions.md`](docs/instructions.md).

## License

MIT — see [`LICENSE`](LICENSE).
