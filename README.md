# WEAVE

WEAVE is a design compiler and simulator for woven cloth. You describe the fabric
you want in everyday language — for example, “a navy 2/2 twill with a four-pick
float limit” — or write a short WEAVE program. WEAVE turns that into a precise set
of loom instructions, checks whether the pattern is structurally valid, and shows
a 2D draft and a 3D loom simulation before any thread is touched.

For a technical reader: WEAVE is a software-only, shaft-based dobby design system
for weaving-specific creative design. It normalizes natural-language creative
intent - application/product context, physical dimensions, colourways, structured
motifs, panel placement, materials, structure and construction - into a
schema-validated **DesignSpec**, emits versioned **WEAVE DSL**, compiles it to a
canonical **IR**, generates and lowers the interlacement matrix, validates
float/repeat/symmetry/capability constraints, and executes a deterministic
pick-by-pick loom simulation. It also builds a higher-level creative design
preview (motif, colourway and panel placement on the fabric) alongside the
pipeline-driven 2D/3D loom simulation. The deterministic compiler, validator,
draft generator, simulator and creative lowering/preview modules are the product
core. The language model is a constrained front end, never an authority.

## Why it matters

Hand-weaving software often forces a choice between a friendly description and a
precise, inspectable loom program. WEAVE connects the two while keeping every
intermediate step visible:

- the interpreted design and every assumption are inspectable;
- the DSL and canonical IR are versioned and reproducible;
- creative intent (motifs, panels, colourways, application context) is represented
  faithfully and lowered deterministically, with capability limitations and
  alternatives reported instead of silently simplifying the design;
- invalid or unweavable patterns are rejected with structured diagnostics;
- the same design can be validated, drafted, simulated and previewed; and
- the model cannot bypass the compiler or silently invent textile rules.

R1 is **not** a physical loom controller, a Jacquard compiler, a cloth-physics
simulator or a production certification tool. See
[`docs/future-plans.md`](docs/future-plans.md) for deferred work.

## What R1 delivers

- Natural-language interpretation into a schema-validated DesignSpec with field
  provenance (explicit, inferred, defaulted), clarifications, unsupported items
  and additive creative fields (`application`, `physical_dimensions`,
  `colourways`, `motifs`, `panels`, `construction`).
- A versioned, declarative WEAVE DSL with a parser, semantic analyser and canonical
  immutable IR, including optional creative `design`, `physical`, `colourway`,
  `motif`, `panel` and `construction` declarations that preserve non-creative IR
  hashes when absent.
- Pattern generators for the frozen R1 structure set: plain, 2/2 basket, twill
  2/2, 2/1 and 3/1, 5-/8-end satin/sateen, diamond and herringbone, plus the
  frozen ordered transformations.
- Deterministic validation: float limits, repeat/fundamental-period semantics,
  symmetry, conflicts and loom capability checks.
- Draft generation: threading, tie-up, treadling/lift plan, matrix reconstruction
  and capability diagnostics.
- A discrete-event dobby simulator with atomic pick commit, replay and final
  topology comparison.
- Deterministic creative lowering (`weave-design`): motif masks, panel
  placement/tiling, structured capability limitations, realization through the
  existing validation/draft/simulation pipeline, a higher-level design preview
  artifact/SVG renderer and a deterministic `DesignSession` state machine for
  interpretation, clarification, patch/update, validation, realization and
  completion.
- A 2D matrix/draft inspector and a simplified, synchronized 3D loom view, plus
  the higher-level design preview view.
- FastAPI/PostgreSQL/artifact-store integration and `.weave`, ZIP/JSON, PNG/SVG
  exports. CSV and a human-readable report are optional.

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
   candidate DesignSpec.
2. **Clarify** — detect missing, ambiguous, contradictory or unsupported
   requirements instead of inventing values.
3. **Emit DSL** — convert the validated DesignSpec into canonical WEAVE DSL with
   the deterministic emitter.
4. **Compile** — parse, semantically validate and lower the program into the
   canonical immutable IR.
5. **Generate and lower** - resolve the structure generator, produce the base
   interlacement matrix, transformations and repeat metadata, then deterministically
   lower creative motifs/panels onto it and report capability limitations.
6. **Validate** - run matrix, float, repeat, symmetry, conflict and capability
   rules; return structured findings.
7. **Draft** - derive threading, tie-up, treadling/lift plan and reconstruct the
   matrix from the draft.
8. **Simulate** - execute the discrete pick cycle, commit each pick atomically at
   beat-up, and compare the final fabric with the expected matrix.
9. **Preview, inspect and export** - generate the higher-level design preview,
   view the 2D/3D simulation state, inspect evidence and export a reproducible
   artifact bundle.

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
- **Interoperability-aware.** WIF (Weave Interchange Format) is the de-facto
  interchange format for weaving drafts. It is a useful semantic/interop reference
  and a possible future import/export target, but it is not a training dataset and
  does not replace the WEAVE DSL.

### The dataset

There is **no standard public natural-language → weave-DSL dataset**. Building one
honestly is part of the project:

- **Synthetic prompts from valid structured specifications** - not unconstrained
  model paraphrasing. Templates vary phrasing across structure, repeat, colour,
  material, constraints and ambiguity classes. The generator also emits the
  additive creative dataset `p6-creative-v1` (3,959 synthetic records: motifs,
  panels, colourways, application/physical context, construction, multi-turn
  updates and unseen combinations); the historical `p6-synthetic-v9` manifest
  and evidence (3,647 records) are preserved unchanged. D-21 delivered the
  expanded creative synthetic corpus `p6-creative-v2`: **17,355 synthetic
  records** (15,587 train / 1,768 validation), 2,890 groups (2,599 train / 291
  validation), 0 shared groups, 2,632 unique specs, 12,099 creative records
  (69.71%) and 5,256 legacy records; statuses 14,666 `ok` / 1,363 `clarify` /
  1,326 `unsupported`; validation covers all categories (min 27);
  `creative_unseen` 423 records/70 groups all in validation; 17,355 unique
  prompts; 4–8 phrasings/group (mean 6.01), 8 styles and 224 template families;
  all 20 motif kind×effect combos; 2,781 multi-motif and 2,634 multi-panel
  records; 1,074 update records covering all 29 patch keys; a 4,868-record
  training stream covering all 2,599 train groups; and all provenance
  `synthetic=true`, `ai_authored=true`, `human_authored=false`,
  `human_reviewed=false`, `acceptance_eligible_human_heldout=false`. Manifest
  `ml/data_generation/manifests/p6-creative-v2.manifest.json` committed (raw data
  gitignored; manifest file SHA-256
  `2114375ffbfb4a216b823a6c867ee72639440a08f9088e4f236869dca0f68b6f`, dataset
  hash `8d76df1a115a37bec33ca7992a22188aaa64a1f14032325a40c4894c18501567`; split
  hashes train `cc873060f379410a99d58f281ad3c39c310f8a2fc3a4a3dc36db1c402d03ede90`,
  validation `bb0cebe5a568b0f63a8287b208e9091cf653265b05f98aeec87f77cedf64ead5`).
  The delivered independent assistant-authored creative diagnostic set
  `p6-creative-independent-v1` has 680 prompts from 170 disjoint groups (4
  dedicated template styles/76 template families, disjoint spec universe, zero
  overlap with v2 train+validation; all 19 creative categories, all creative
  fields, all 20 motif combos, multi-motif/multi-panel, 4 panel region patterns,
  updates, clarify/conflict/unsupported and unseen combos; statuses 608 `ok` /
  44 `clarify` / 28 `unsupported`; not human acceptance-eligible). Manifest
  `ml/data_generation/manifests/p6-creative-independent-v1.manifest.json`
  committed (raw data gitignored; manifest file SHA-256
  `b006be586fe4b3454d9cab938ad817aae4f48373b7fbf47ffa78b0ba80e05177`,
  `file_hash` `b71c68a04f6c95dea3d0b3b2fd9e5a1b962878f090bb683cc328ca7d51504213`,
  `file_sha256` `730e5b159b315a6635b7ac4745027729380438201c91b8ba46acb286d18aa5bc`).
  Generator/validator extensions and tests pass locally including v2 dataset,
  Colab tooling and creative layer.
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
creative independent eval) use `p6-creative-v1`; full configs
(`p6-creative-qwen05b-lora-v2.json`, `p6-creative-qwen15b-qlora-v2.json`,
`p6-creative-qwen3b-qlora-v2.json`: max_steps 2000/one epoch, grad_accum 8,
eval/save every 200, validation_limit 400, independent_eval_limit 400,
evaluation on `p6-creative-independent-v1`; use the full 680 for the final
winner) use `p6-creative-v2`. The smallest candidate passing D-09 thresholds
plus creative diagnostics with acceptable local serving/latency is selected.
Colab tooling/runbook/configs (`ml/training/colab_train.py`,
`ml/training/colab/`, `ml/training/COLAB_TRAINING.md`,
`ml/training/configs/p6-creative-*`) are delivered with synthetic-only guard,
bundle/hash verification and dry-run; dry-runs succeeded for the v1 smoke
configs and v2 0.5B config (safety counts 15,587/1,768/680; synthetic-only true;
hashes verified). A local 100-step pipeline smoke on `p6-creative-v1`
(Qwen2.5-0.5B FP16 LoRA, GTX 1650) completed but is underfit and pipeline-only
(not model-quality/D-09/A1 evidence). The real Colab CLI smoke and full v2
0.5B/1.5B/3B bake-off are pending (this Windows host has WSL disabled and
`colab` CLI absent). LoRA/QLoRA only; no full fine-tuning and no training from
scratch; 7B+ requires a separate explicit owner decision. The model extracts the
DesignSpec; the deterministic emitter writes the guaranteed DSL. Model-authored
DSL is evaluated behind the same parser, semantic and capability gates, not
trusted by default. Optional cloud-assisted LoRA/QLoRA training and synthetic-only
evaluation sweeps via Google Colab CLI / cloud GPU are approved under D-20
(2026-12-21) for synthetic/curriculum data only; never upload human-authored
held-out prompts, human-reviewed seeds, private/user data or secrets. Local
training remains the default/fallback, local inference remains first-class with
no hosted inference dependency at request time, and deterministic stages stay
fully offline.

Evaluation covers schema validity, slot precision/recall/F1, exact spec match, DSL
validity, unsupported hallucinations, clarification quality and latency on held-out
data. Working thresholds and the full data/compute plan are in
[`docs/decisions.md`](docs/decisions.md) and
[`docs/environment-and-training-profile.md`](docs/environment-and-training-profile.md).

## Project status

| Area | Status |
|---|---|
| SRS analysis and requirement extraction | Done |
| Documentation baseline | Done |
| Ten phase plans and roadmap | Done |
| Application implementation | In progress; P0 foundation, P1 compiler/IR, P2 pattern engine, P3 validation engine, P4 draft generation/loom mapping, P5 digital loom simulator implemented; P6 deterministic NL layer, grouped dataset pipeline, contained local HF adapter, local 0.5B LoRA training/evaluation harness, model card and containment controls implemented; diagnostic D-09 gates pass on the assistant-authored independent set (`acceptance_eligible_human_heldout=false`), while human-reviewed seeds (0/300–600) and human-authored held-out prompts (0/150–300) (D-17) and the A1 acceptance gate remain blocked/pending; creative weaving layer (DesignSpec/DSL/IR extension, `weave-design` lowering/preview/DesignSession, creative baseline extraction and `p6-creative-v1` dataset with 3,959 synthetic records; historical `p6-synthetic-v9` 3,647 records preserved) implemented and tested in commit `a53bf53` (existing creative layer tests pass); optional cloud-assisted training approved under D-20 (synthetic/curriculum only), Colab tooling/runbook/configs delivered and dry-run verified; D-21 datasets delivered (`p6-creative-v2` 17,355 synthetic records; `p6-creative-independent-v1` 680 assistant-authored diagnostic prompts/170 disjoint groups, not acceptance-eligible), configs/tooling delivered and dry-runs succeeded, local 100-step pipeline smoke on `p6-creative-v1` completed (underfit, pipeline-only, not quality/A1 evidence); real Colab smoke/full Qwen2.5-Instruct 0.5B/1.5B/3B bake-off pending WSL2/Linux/macOS runner (Windows host: WSL disabled, `colab` CLI absent); tests pass locally including v2 dataset, Colab tooling and creative layer; human data 0/300–600 reviewed and 0/150–300 held-out, A1 blocked, P6 remains in progress; domain review pending |
| Local model feasibility spike (P0) | Done; all three candidates and the 0.5B/1.5B smoke tests measured locally; no candidate meets D-09 on human-held-out data yet, deterministic emitter remains authoritative ([report](docs/model-spike.md)) |
| Domain expert review | Not started; required before textile claims are final ([checklist](docs/domain-review-checklist.md)) |
| Repository/CI scaffold | Done; Python workspace, frontend shell, docs validation and CI |

All 17 original decisions and all 19 questions in the register were confirmed by
the project owner on 2026-12-15. D-18 and D-19 were recorded for the creative
weaving layer (implemented and tested, commit `a53bf53`). On 2026-12-21 the
owner confirmed **D-20** (optional cloud-assisted LoRA/QLoRA training and
synthetic-only evaluation sweeps via Google Colab CLI / cloud GPU for
synthetic/curriculum data only; amends D-17/Q-19 with guardrails; local-only
default/fallback; local inference first-class; never upload human-authored
held-out prompts, human-reviewed seeds, private/user data or secrets) and
**D-21** (expanded creative synthetic dataset `p6-creative-v2` 17,355 records,
independent creative diagnostics `p6-creative-independent-v1` 680 prompts,
consistent Qwen2.5-Instruct 0.5B/1.5B/3B strategy, Colab tooling/runbook/configs
and local 100-step pipeline smoke delivered; real cloud bake-off pending).
D-09 thresholds and human-data budgets (300–600 human-reviewed seeds,
150–300 human-authored held-out; both 0 today) are unchanged, A1 remains blocked
on human data, and the deterministic core stays offline/no ML imports. Grammar
v1.0 and the R1 structure registry are frozen; model selection remains a
benchmark process, and textile formulas still need domain-review evidence. See
[`docs/decisions.md`](docs/decisions.md).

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
| [`docs/decisions.md`](docs/decisions.md) | Decision register; all items confirmed (D-20/D-21 confirmed 2026-12-21), questions resolved. |
| [`docs/domain-model.md`](docs/domain-model.md) | Matrix, structures, floats, drafts, loom model. |
| [`docs/language-and-ir.md`](docs/language-and-ir.md) | DSL grammar sketch, semantics, AST, IR, hashing. |
| [`docs/validation-and-drafting.md`](docs/validation-and-drafting.md) | Validation rules and draft algorithms. |
| [`docs/architecture.md`](docs/architecture.md) | Components, data, API, deployment, security. |
| [`docs/workflows.md`](docs/workflows.md) | End-to-end pipelines and simulation lifecycle. |
| [`docs/testing.md`](docs/testing.md) | Test strategy, golden data, model evaluation, acceptance. |
| [`docs/environment-and-training-profile.md`](docs/environment-and-training-profile.md) | Measured workstation, model/training envelope, fallback ladder. |
| [`docs/parser-spike.md`](docs/parser-spike.md) | Grammar v1.0 parser implementation report and limitations. |
| [`docs/p0-foundation.md`](docs/p0-foundation.md) | P0 evidence: domain contracts, golden corpus, artifacts, CI. |
| [`docs/model-spike.md`](docs/model-spike.md) | P0 local model feasibility spike: measurements, failure modes, P6 recommendation. |
| [`docs/domain-review-checklist.md`](docs/domain-review-checklist.md) | Textile-domain review claims DR-01..DR-10 pending expert sign-off. |
| [`docs/p1-compiler-ir.md`](docs/p1-compiler-ir.md) | P1 evidence: compiler, immutable canonical IR, golden hashes, CLI. |
| [`docs/p2-pattern-engine.md`](docs/p2-pattern-engine.md) | P2 evidence: generators, transforms, artifacts/hashes, golden matrices, performance. |
| [`docs/p3-validation-engine.md`](docs/p3-validation-engine.md) | P3 evidence: validation rules, hash-linked reports, golden validation corpus, performance. |
| [`docs/p4-draft-generation.md`](docs/p4-draft-generation.md) | P4 evidence: signature grouping, loom profiles, draft artifact hashes, reconstruction rules, golden drafts, performance. |
| [`docs/p5-simulator.md`](docs/p5-simulator.md) | P5 evidence: state machine, atomic pick commit, events/snapshots/replay, simulation rules, golden traces, performance. |
| [`docs/p6-language-gateway.md`](docs/p6-language-gateway.md) | P6 language layer: DesignSpec schema/provenance, baseline, deterministic emitter, contained gateway and containment controls. |
| [`docs/p6-dataset-and-evaluation.md`](docs/p6-dataset-and-evaluation.md) | P6 dataset pipeline, grouped splits, local training/evaluation harness results and honest A1/human-data gate status. |
| [`docs/p6-model-card.md`](docs/p6-model-card.md) | P6 local Qwen2.5-0.5B-Instruct LoRA adapter card: config, dataset hash, memory/time, metrics, limitations. |
| [`docs/p6-operations-privacy.md`](docs/p6-operations-privacy.md) | P6 trust boundary, input/timeout/rate/concurrency bounds, logging/redaction/retention and degraded manual path. |
| [`ml/spike/README.md`](ml/spike/README.md) | Local-only model spike harness, 31-case prompt/spec set, result reports. |
| [`docs/instructions.md`](docs/instructions.md) | Engineering conventions and definition of done. |
| [`docs/progress.md`](docs/progress.md) | Living phase/gate/decision dashboard. |
| [`docs/future-plans.md`](docs/future-plans.md) | Deferred capabilities and post-R1 evolution. |
| [`packages/design/`](packages/design/) | `weave-design`: deterministic motif masks, creative lowering/capability limitations, higher-level design preview/SVG and `DesignSession`. |
| [`plans/IMPLEMENTATION_ROADMAP.md`](plans/IMPLEMENTATION_ROADMAP.md) | Ordering, milestones, decision gates, vertical slice. |

## Development environment and model scope

Measured reference workstation: Windows 11, Intel Core i5-11320H (4C/8T), 8 GB
RAM, NVIDIA GTX 1650 with 4 GB VRAM, Python 3.12 and CUDA 12.1. The deterministic
core — DSL, compiler, patterns, validation, drafts and simulator — is CPU-only and
does not require a model.

The SLM/training scope is right-sized to this machine while preserving R1
requirements, and is local-first:

- local LoRA/QLoRA for 0.5B-1.5B models, batch 1 and gradient checkpointing is
  the default/fallback (D-17);
- optional cloud-assisted LoRA/QLoRA training and synthetic-only evaluation
  sweeps via Google Colab CLI / cloud GPU are approved under D-20 (2026-12-21)
  for **synthetic/curriculum data only** — e.g. T4/L4/A100/H100 on Linux/macOS
  (Windows via WSL2 or Linux runner). Never upload human-authored held-out
  prompts, human-reviewed seeds, private/user data or secrets; human-authored
  held-out evaluation stays local/controlled. Pinned deps/configs, hashed
  dataset bundles, manifest/hash verification, synthetic provenance
  enforcement, adapter/result download and retention/cost/session cleanup are
  required. Cloud compute is training/eval-sweep only: local inference remains
  first-class with no hosted inference dependency at request time, and
  deterministic stages stay fully offline and do not import ML libraries;
- consistent `Qwen2.5-Instruct` candidate ladder (0.5B/1.5B/3B; same tokenizer,
  prompt, target, data split/eval and LoRA recipe) with delivered datasets:
  `p6-creative-v2` (17,355 synthetic records; 15,587 train / 1,768 validation;
  2,890 groups, 0 shared; 2,632 unique specs; 12,099 creative/69.71% + 5,256
  legacy) and independent creative diagnostics `p6-creative-independent-v1`
  (680 assistant-authored prompts / 170 disjoint groups, not
  acceptance-eligible). Smoke/full configs, Colab tooling/runbook and dry-runs
  are delivered; local 100-step pipeline smoke on `p6-creative-v1` (3,959
  records) completed with Qwen2.5-0.5B FP16 LoRA on GTX 1650 (peak VRAM
  2.715 GB, 667.8 s, val_loss 0.9148 -> 0.3621; 30-case slice schema 0.8571,
  exact supported 0.3929, E2E 0.6071, creative exact 0/7, latency mean 4.29 s /
  p95 8.66 s) — underfit pipeline-only, not model-quality or A1 evidence. Real
  Colab smoke and full v2 0.5B/1.5B/3B bake-off remain pending (Windows host:
  WSL disabled, `colab` CLI absent; use WSL2/Linux/macOS runner), selecting the
  smallest candidate passing D-09 plus creative diagnostics with acceptable
  local serving/latency. The original D-17 synthetic budget (2,500–5,000) is
  expanded for creative v2 under D-21; human-reviewed (300–600) and held-out
  (150–300) budgets are unchanged (0 today);
- LoRA/QLoRA only: no full fine-tuning and no training from scratch; 7B+
  training/inference requires a separate explicit owner decision;
- a deterministic DSL emitter as the reliable production path, with
  model-authored DSL evaluated behind the same validation gates.

Quality thresholds are not lowered to fit the local or cloud hardware. The P0
local spike measured all three candidate models; its historical results and
local-only recommendation are in [`docs/model-spike.md`](docs/model-spike.md).
Current approved policy is local-first plus optional cloud-assisted
synthetic/curriculum training/eval sweeps (D-20/D-21). P6 remains in progress,
human data/A1 remains blocked (0/300–600 reviewed, 0/150–300 held-out),
domain review remains pending, and the real cloud smoke/full bake-off is not yet
run. Full details, data budget, cloud guardrails and fallback ladder:
[`docs/environment-and-training-profile.md`](docs/environment-and-training-profile.md).

## Getting started

1. Read [`docs/context.md`](docs/context.md) — what WEAVE is and what R1 must prove.
2. Read [`docs/requirements.md`](docs/requirements.md) and
   [`docs/decisions.md`](docs/decisions.md).
3. Read [`docs/domain-model.md`](docs/domain-model.md) before touching the DSL,
   generators, validator, draft compiler or simulator.
4. Read [`docs/language-and-ir.md`](docs/language-and-ir.md) and
   [`docs/validation-and-drafting.md`](docs/validation-and-drafting.md).
5. Read [`docs/architecture.md`](docs/architecture.md) and
   [`docs/workflows.md`](docs/workflows.md).
6. Read [`docs/environment-and-training-profile.md`](docs/environment-and-training-profile.md)
   and [`docs/testing.md`](docs/testing.md).
7. Read [`plans/IMPLEMENTATION_ROADMAP.md`](plans/IMPLEMENTATION_ROADMAP.md) and
   start with [`plans/phase-0-domain-and-foundation.md`](plans/phase-0-domain-and-foundation.md).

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

Do not commit secrets, model weights, adapters, raw datasets or generated
artifacts. Keep the deterministic core independent of the database, API, frontend
and model SDKs. A model output is untrusted data until schema, grammar, semantic
and capability checks pass. See [`docs/instructions.md`](docs/instructions.md).

## License

MIT — see [`LICENSE`](LICENSE).
