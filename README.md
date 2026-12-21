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
  additive creative dataset `p6-creative-v1` (motifs, panels, colourways,
  application/physical context, construction, multi-turn updates and unseen
  combinations) while keeping the historical `p6-synthetic-v9` manifest and
  evidence unchanged.
- **Human-reviewed seed examples** — grounded in textile references and reviewed
  for terminology and correctness.
- **Held-out human-authored test set** — never used for training, template design
  or threshold tuning.
- **Negative and edge cases** — omissions, conflicts, invalid values, unsupported
  structures and terminology variants.
- **Grouped splits** — split by underlying pattern specification to prevent
  paraphrase leakage.

The model is a small instruction model (for example Qwen2.5-0.5B/1.5B-Instruct or
SmolLM2-1.7B-Instruct) adapted with LoRA/QLoRA. It extracts the DesignSpec; the
deterministic emitter writes the guaranteed DSL. Model-authored DSL is evaluated
behind the same parser, semantic and capability gates, not trusted by default.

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
| Application implementation | In progress; P0 foundation, P1 compiler/IR, P2 pattern engine, P3 validation engine, P4 draft generation/loom mapping, P5 digital loom simulator implemented; P6 deterministic NL layer, grouped dataset pipeline, contained local HF adapter, local 0.5B LoRA training/evaluation harness, model card and containment controls implemented; diagnostic D-09 gates pass on the assistant-authored independent set, while human-reviewed seeds/human-authored held-out prompts (D-17) and the A1 acceptance gate remain pending; creative weaving layer (DesignSpec/DSL/IR extension, `weave-design` lowering/preview/DesignSession, creative baseline extraction and `p6-creative-v1` dataset) implemented and tested; human data/A1 and domain review remain pending |
| Local model feasibility spike (P0) | Done; all three candidates and the 0.5B/1.5B smoke tests measured locally; no candidate meets D-09 on human-held-out data yet, deterministic emitter remains authoritative ([report](docs/model-spike.md)) |
| Domain expert review | Not started; required before textile claims are final ([checklist](docs/domain-review-checklist.md)) |
| Repository/CI scaffold | Done; Python workspace, frontend shell, docs validation and CI |

All 17 original decisions and all 19 questions in the register were confirmed by
the project owner on 2026-12-15. D-18 and D-19 were recorded for the creative
weaving layer (implemented and tested); D-20 is a **Proposed** assessment of
optional cloud-assisted training and does not change the confirmed local-only
training policy (D-17/Q-19). Grammar v1.0 and the R1 structure registry are
frozen; model selection remains a benchmark process, and textile formulas still
need domain-review evidence. See [`docs/decisions.md`](docs/decisions.md).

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
| [`docs/decisions.md`](docs/decisions.md) | Decision register; all items confirmed, questions resolved. |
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

The SLM/training scope is right-sized to this machine without removing R1
requirements:

- local LoRA/QLoRA for 0.5B-1.5B models, batch 1 and gradient checkpointing;
- no cloud or remote GPU training under the current confirmed policy (D-17/Q-19;
  D-20 is a proposed assessment only); the 0.5B model is the first target and the
  1.5B/1.7B candidates are local smoke-tested stretch targets;
- no 7B local training/inference, no full fine-tuning and no training from scratch;
- a deterministic DSL emitter as the reliable production path, with model-authored
  DSL evaluated behind the same validation gates.

Quality thresholds are not lowered to fit the hardware. The P0 local spike
measured all three candidate models; results and the local-only recommendation
are in [`docs/model-spike.md`](docs/model-spike.md). Full details, data budget
and fallback ladder: [`docs/environment-and-training-profile.md`](docs/environment-and-training-profile.md).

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
