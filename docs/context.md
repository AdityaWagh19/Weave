# WEAVE — Project Context

## 1. Identity

| Field | Value |
|---|---|
| Project | WEAVE |
| Source | WEAVE-SRS-001, Version 1.0, 10 December 2026 |
| System type | Software-only AIML + computational weaving system |
| Primary execution target | Software-simulated shaft-based dobby loom |
| First release | R1 (bounded vertical workflow) |
| Status | P0–P5 deterministic core implemented; P6 NL layer/training diagnostic in progress; creative weaving layer implemented and tested (commit `a53bf53`); optional cloud-assisted training approved under D-20 and amended 2026-12-24 (Kaggle Notebooks T4 x2 alongside existing Colab tooling/fallback under same guardrails), tooling/configs/runbook plus split train/eval, exact checkpoint resume/sync and resumable evaluation delivered and committed (`e2c6d84`, `0ba9069`, `d0896a3`, `e61ed18`); D-21 v2 dataset/independent diagnostics delivered; real Colab T4 0.5B/1.5B v1 smokes and 0.5B/1.5B v2 triage completed with explicit 180 s eval timeout (0.5B: 800 steps, best val loss 0.00571, clean 100-case schema 0.9529 / exact 0.8471 / E2E 0.9412, creative 55/67, latency p95 20.308 s; 1.5B: 800 steps, best val loss 0.003815, clean 100-case schema 0.9529 / exact 0.9176 / E2E 0.9529, creative 61/67, latency p95 33.48 s; both fail T4 latency gate and are synthetic diagnostics only; D-09/A1 not met); 1.5B selected as triage winner on quality; full 1.5B `p6-creative-v2` training completed (`fd3e838`: best step 900 val_loss 0.002287, stopped early at step 1200, resumed exactly from step 1000, train_seconds 6685.8, non_finite_steps 0) and full evaluation completed (`6adc4a0`: validation schema 0.991 / exact 0.9369 / E2E 0.991 / creative 276/293 / latency p95 39.137 s; independent schema 0.9605 / exact 0.3882 / E2E 0.9589 / creative 276/680 / latency p95 61.875 s; failed exact_match and latency_p95; synthetic diagnostics only, `acceptance_eligible_human_heldout=false`, `a1_acceptance_status=fail`); both 0.5B and 1.5B fail quality gates so 3B training started 2026-12-24 and was cleanly paused at the synced step-200 checkpoint (`ml/out/colab/p6-creative-qwen3b-qlora-v2/synced/checkpoints/step-200`, preserved; resumable; no 3B result yet) to free the T4 for the owner-directed Groq/Gemini front-end diagnostic experiment (optional host-side query normalizer before the 1.5B SLM, not UI; synthetic diagnostic only, not acceptance evidence: two 60-case Groq smokes recorded; full 1080-case Gemini normalization artifact completed with model `gemini-3.5-flash-lite`, prompt version `weave-groq-query-normalizer-1.0`, 1080 records: 608 passthrough / 364 ok / 108 fallback / 0 errors, SHA-256 `fb7c5380af94aac3b16fc6b8753d15e93b8be36a7d170f50ff9f7616748bb5bd`; Kaggle 2x T4 smoke passed; full Kaggle Gemini kernel `adityawagh1904/weave-p6-gemini-eval-full` completed
successfully (elapsed 17168.3 s / ~4h46m; both jobs rc=0): final validation
schema 0.8919 / exact 0.8108 / E2E 0.8799 / creative 246/293 / unsupported 0/27
/ clarification 0.9070 / emitter 1.0 / p95 49.577 s; final independent schema
0.9145 / exact 0.5411 / E2E 0.8487 / creative 427/680 / unsupported 0/28 /
clarification 0.4878 / emitter 1.0 / p95 58.48 s; both
`quality_thresholds_met=false`, `a1_acceptance_status=fail`, failing D-09 gates
and 85-90% target; **OFFLINE HEADLINE RECONSTRUCTION PREVIEW ? NOT AN OFFICIAL REPORT** (no slot P/R/F1; per-case slot counts absent) (schema 0.9189 / exact 0.8468 / E2E 0.9129 / creative 248/293 /
clarification 0.95 / p95 49.577 s); official hybrid kernel still RUNNING on
Kaggle T4 x2 (observed 2026-12-24 19:37 local; results not final); 3B paused
pending owner stop/go; synthetic diagnostic only, not acceptance evidence)); human data (0/300–600, 0/150–300), A1 acceptance evidence and DR-01..DR-10 domain review are Deferred (future scope) per D-22 (owner, 2026-12-24; not current-phase blockers; A1 acceptance not claimed/passed); full local suite passes (893 passed, 2026-12-24), Ruff, strict mypy (80 source files) and docs checks clean |

WEAVE is a deep, weaving-specific creative design system. It translates a
natural-language creative weaving request into a rich DesignSpec, emits a
weaving-specific WEAVE DSL program, compiles it to a canonical intermediate
representation (IR), generates and verifies an interlacement structure, maps it
to a dobby loom draft, and executes the draft in a discrete-event simulator.
Alongside the existing pipeline-driven loom simulation (pattern → draft → loom
simulation → 2D/3D), WEAVE now also has a higher-level creative design preview:
motif, colour and placement rendered on the design's fabric/panel/garment
context (implemented, D-18/D-19).

The defining architectural claim is **model containment**: the language model
interprets language, but deterministic, independently testable modules own
correctness. The model never executes code and never mutates designs directly.

## 2. Problem and objective

Textile weave design sits between informal language ("a blue-and-white 2/2 twill
with a 4-pick float limit") and a precise loom program (threading, tie-up,
treadling/lift plan, shed sequence). The gap is error-prone: terminology is
ambiguous, a visually plausible matrix may be unrealizable on a given shaft
count, and float/symmetry constraints are easy to violate at repeat boundaries.

R1 must demonstrate an end-to-end, reproducible path:

- informal request → explicit, inspectable DesignSpec (with assumptions and
  clarification questions);
- DesignSpec → deterministic, parsed, semantically valid DSL;
- DSL → versioned canonical IR;
- IR → interlacement matrix with provenance;
- matrix → deterministic validation evidence with coordinates;
- matrix → executable dobby draft whose reconstructed topology equals the
  matrix;
- draft → simulated pick sequence whose final fabric state equals the draft;
- all artifacts → inspectable 2D/3D views and exports.

Success is not "the model produced something plausible". Success is that every
stage either produces a validated artifact or an explicit, structured failure,
and that accepted artifacts can be reloaded and reproduced. The in-progress
creative weaving layer extends this same rule to creative intent: unrealizable
motifs, panels or loom limits are reported as structured capability limitations,
never silently simplified or hidden.

## 3. Domain primer

These definitions are working summaries; the SRS glossary is authoritative for
terminology, and textile definitions remain provisional (DR-01..DR-10 domain
review deferred to future scope per D-22).

| Term | Working meaning |
|---|---|
| Warp | Lengthwise yarns held under tension. |
| Weft / pick | Crosswise yarn inserted through the shed; one insertion is a pick. |
| End | One warp yarn. |
| Interlacement | Over/under relation at a warp/weft crossing. |
| Float | Consecutive crossings where a yarn stays on the same face. |
| Repeat | Fundamental repeating unit of a structure. |
| Draft | Loom-control plan: threading, tie-up, treadling, or an equivalent lift plan. |
| Threading | Assignment of warp ends to shafts/heddles. |
| Tie-up | Mapping of treadles to the shafts they raise. |
| Treadling | Treadle activation sequence per pick. |
| Lift plan | Shafts raised for each pick; the direct execution form. |
| Dobby | Shaft-based loom controlling groups of ends, not individual ends (contrast Jacquard). |
| Reed / beat-up | Pushes the newly inserted pick to the fell of the cloth. |
| Shed | Opening between separated warp ends through which weft is inserted. |

R1 structure vocabulary (SRS §8.2): plain weave and derivatives, bounded
basket/rib variants, twill families and common variants, satin/sateen variants,
and diamond and herringbone produced by documented transformations. Broken twill
is a `Should`; multi-layer/double cloth is `Future`.

## 4. Scope boundary

### Inside R1

- Natural-language interpretation to a typed DesignSpec, including explicit
  assumptions and clarification requests.
- Model-generated or model-assisted candidate DSL, always parsed and validated.
- WEAVE DSL, lexer/parser, AST, semantic analyser, canonical versioned IR.
- Deterministic pattern generation for the R1 structure families.
- Deterministic validation: matrix invariants, float limits (including cyclic
  repeat boundaries), repeat/periodicity, symmetry modes, constraint conflicts,
  draft/loom capability, simulation invariants.
- Draft generation: threading, tie-up, treadling and lift plan for a configurable
  software dobby profile; reconstruction check against the source matrix.
- Discrete-event, legal-transition loom simulator with pause/resume/step/reset,
  ordered events, deterministic replay, and final-topology verification.
- 2D matrix/draft visualization and a simplified, synchronized 3D loom view.
- Creative weaving layer (implemented, D-18/D-19): optional additive creative
  DesignSpec fields (application, physical dimensions, colourways, motifs,
  panels, construction), optional creative DSL declarations and IR `creative`
  section, deterministic motif masks and lowering with structured capability
  limitations, realization through the existing pipeline, higher-level
  deterministic DesignPreview + SVG, and a separate DesignSession state machine.
- PostgreSQL-backed projects/artifacts, versioning, exports (`.weave`, JSON;
  PNG/SVG required; CSV/PDF `Should`).
- Versioned HTTP JSON API and WebSocket simulation event stream.

### Outside R1

Physical loom actuation, hardware connectivity, industrial certification,
universal weave support, physically accurate yarn mechanics, finite-element
cloth simulation, full Jacquard control, and industrial machine protocols.
Guaranteed support for every textile construction is explicitly excluded.

## 5. Operating concept

```text
prompt
  → normalized request + clarification/assumptions
  → validated DesignSpec
  → candidate WEAVE DSL
  → lexer/parser → AST → semantic analysis
  → canonical Weave IR
  → pattern generator → interlacement matrix
  → structural validation
  → draft generator → threading/tie-up/treadling/lift plan
  → loom capability + draft reconstruction validation
  → discrete-event simulator → events + final fabric state
  → 2D/3D renderer + exports
```

The creative weaving layer (implemented, D-18/D-19) wraps and extends this pipeline without
replacing it:

```text
creative request
  → DesignSession: interpretation → clarification → patch/update
  → rich DesignSpec (schema 1.0 + optional creative fields)
  → deterministic emitter → creative DSL declarations (optional)
  → WeaveIR (v1.0 + optional creative section)
  → base PatternArtifact → creative lowering (motif masks, panel placement/tiling,
      structured capability limitations) → lowered PatternArtifact
  → existing validation → draft → loom simulation
  → higher-level DesignPreview (motif/colourway/panel/application context) + SVG
```

The existing pipeline-driven loom simulation and the higher-level creative
design preview are two distinct layers; DesignSession is also distinct from the
P5 loom simulator state machine.

The SRS allows a modular monolith for R1: one API service with independently
testable packages, a separate browser frontend, PostgreSQL, and replaceable
artifact storage. WEAVE keeps request-time model inference local/first-class with
no hosted inference dependency; deterministic stages stay fully offline and do
not import ML libraries. Optional cloud compute is for LoRA/QLoRA training and
synthetic-only evaluation sweeps under D-20, never request-time inference
(hosted runtime inference would be a separate owner decision).

## 6. Actors

The SRS is engineering-focused and does not define a user model. The following
are derived planning roles, not confirmed product requirements:

| Actor | Interest |
|---|---|
| Design requester | Submits a natural-language brief, answers clarifications, reviews assumptions. |
| Textile domain reviewer | Validates structure definitions, float conventions, draft semantics and golden examples. |
| Engineer/operator | Runs the API/frontend, inspects DSL/IR/validation artifacts, exports results. |
| ML engineer | Curates datasets, fine-tunes/evaluates the SLM, monitors inference quality. |
| QA/acceptance reviewer | Executes golden, property, integration and end-to-end scenarios. |

R1 authentication is not specified ("if accounts are enabled"). D-14 chooses a
single-user, local/trusted-network baseline with no accounts; any public or
multi-user exposure requires authentication and per-project authorization first.
Multi-user operation is deferred, not assumed.

## 7. Design principles

1. **Deterministic core** — same normalized specification, engine versions and
   configuration produce the same canonical IR, matrix, draft and logical
   simulation trace.
2. **Model containment** — model output is untrusted data until schema, grammar,
   semantic, structural and capability checks pass.
3. **Single source of truth** — downstream modules consume versioned canonical
   artifacts, not ad-hoc request state.
4. **Explainability** — findings identify rule, expected/actual values and
   coordinates; inferred values are distinguishable from explicit ones.
5. **Extensibility** — generators, validators, transformations and loom backends
   sit behind explicit registries/interfaces.
6. **Reproducibility** — artifacts record source, model, grammar, generator,
   validator and simulator versions plus content hashes.

## 8. Assumptions

From SRS §19.2, plus planning assumptions marked explicitly:

| ID | Assumption | Status |
|---|---|---|
| A-01 | Authoritative textile references and periodic weaving-expert review are available. | SRS assumption; critical dependency. |
| A-02 | A bounded dobby subset is sufficient for R1. | SRS assumption. |
| A-03 | A small pretrained instruction model can be fine-tuned/adapted on a curated dataset within project constraints. | SRS assumption; high risk, validate early. |
| A-04 | Synthetic patterns provide scale while real references provide grounding. | SRS assumption. |
| A-05 | A bounded shaft-mapping algorithm covers the R1 pattern set. | SRS assumption; see draft analysis. |
| A-06 | A single-user/local deployment is acceptable for R1 demos. | Planning assumption, not SRS-confirmed. |
| A-07 | A single API worker can host in-process simulation sessions for R1. | Planning assumption; affects concurrency design. |
| A-08 | The 16-week schedule in SRS §20.2 is indicative, not a contractual deadline. | Planning assumption. |
| A-09 | The measured 8 GB RAM / 4 GB GPU workstation is the reference development and local-first training environment; optional cloud-assisted LoRA/QLoRA training and synthetic-only evaluation sweeps for synthetic/curriculum data only are approved under D-20 with guardrails. | Planning assumption; D-17 as amended by D-20 (owner, 2026-12-21). Local-only remains default/fallback; human-authored held-out prompts, human-reviewed seeds, private/user data and secrets are never uploaded; local inference first-class; 7B+ requires separate owner decision. |
| A-10 | Model weights, adapters, raw datasets and generated artifacts are stored outside Git; only manifests, configs, evaluation reports and generation code are committed. | Engineering policy; see `environment-and-training-profile.md`. |

## 9. Constraints

- Software-only; no hardware control or physical-loom claims.
- Python backend; WebGL2-capable browser frontend for 3D; no GPU required for
  deterministic compilation/validation/simulation.
- Model training/evaluation sweeps are offline from request-time inference.
  Request-time inference remains local (local inference first-class; no hosted
  inference dependency); the deterministic core/stages remain fully offline and
  do not import ML libraries.
- Local training must fit the measured 4 GB VRAM / 8 GB RAM envelope (D-17) and
  remains the default/fallback. Optional cloud-assisted LoRA/QLoRA training and
  synthetic-only evaluation sweeps via Google Colab CLI / cloud GPU (e.g.
  T4/L4/A100/H100, current account T4 only; Linux/macOS, native Windows via
  isolated CLI, or WSL2/Linux runner; existing tooling/fallback) are approved
  under D-20 (2026-12-21) for synthetic/curriculum data only, and the dated
  **D-20 amendment (owner, 2026-12-24)** adds Kaggle Notebooks T4 x2 (approx.
  30 GPU-h/week, 12h sessions) for long synthetic-only runs alongside existing
  Colab tooling/fallback. Human-authored
  held-out prompts, human-reviewed seeds, private/user data, secrets, API keys
  or Kaggle/OAuth tokens must never be uploaded; Kaggle credentials/API keys
  stay outside the repo and datasets/kernels stay private with manifest/hash
  verification; human-authored held-out evaluation stays local/controlled.
  No full fine-tuning, no training from scratch; 7B+ requires a separate explicit
  owner decision; D-09 thresholds unchanged. D-21 delivers the expanded
  creative synthetic corpus
  (`p6-creative-v2`, 17,355 records: 15,587 train / 1,768 validation, 2,890
  groups with 0 shared) and independent creative diagnostic set
  (`p6-creative-independent-v1`, 680 assistant-authored prompts from 170
  disjoint groups, not acceptance-eligible) plus consistent Qwen2.5-Instruct
  0.5B/1.5B/3B tooling/configs and a local 100-step pipeline smoke (underfit,
  not quality evidence); real Colab T4 v1 smokes and 0.5B/1.5B v2 triage are
  complete, 1.5B won triage on quality; its full 1.5B training (`fd3e838`) and
  evaluation (`6adc4a0`) completed but failed quality gates (validation passed
  all quality checks except latency p95 39.137 s; independent failed exact_match
  0.3882 and latency p95 61.875 s; synthetic diagnostics only), and 3B training
  started 2026-12-24, was cleanly paused at the synced step-200 checkpoint
  (preserved; resumable; no 3B result yet) to free the T4 for the Groq/Gemini
  front-end diagnostic experiment (synthetic diagnostic only, not acceptance
  evidence). Two 60-case Groq smokes are recorded; the full 1080-case Gemini
  normalization artifact completed (`gemini-3.5-flash-lite`, prompt version
  `weave-groq-query-normalizer-1.0`, 1080 records: 608 passthrough / 364 ok / 108
  fallback / 0 errors, SHA-256
  `fb7c5380af94aac3b16fc6b8753d15e93b8be36a7d170f50ff9f7616748bb5bd`, gitignored
  at
  `ml/out/p6-creative-qwen15b-qlora-v2-groq-frontend/frontend_prompts_full_gemini_v1.json`);
  the Kaggle 2x T4 smoke passed; full Kaggle Gemini evaluation completed (final
  validation schema 0.8919 / exact 0.8108 / E2E 0.8799 / creative 246/293 /
  unsupported 0/27 / clarification 0.9070 / emitter 1.0 / p95 49.577 s; final
  independent schema 0.9145 / exact 0.5411 / E2E 0.8487 / creative 427/680 /
  unsupported 0/28 / clarification 0.4878 / emitter 1.0 / p95 58.48 s; both
  `quality_thresholds_met=false`, `a1_acceptance_status=fail`, failing D-09
  gates and 85-90% target); **OFFLINE HEADLINE RECONSTRUCTION PREVIEW ? NOT AN OFFICIAL REPORT** (no slot P/R/F1; per-case slot counts absent) (schema 0.9189 / exact 0.8468 / E2E 0.9129 / creative 248/293
  / clarification 0.95 / p95 49.577 s); official hybrid kernel still RUNNING on
  Kaggle T4 x2 (observed 2026-12-24 19:37 local; results not final). Human-data budgets (300–600, 150–300) and D-09 thresholds
  are unchanged; human evidence/A1 acceptance and DR-01..DR-10 domain review are
  Deferred (future scope) per D-22 (not current-phase blockers; A1 acceptance
  not claimed/passed; never fabricated or uploaded).
- Model weights, adapters, raw datasets and generated artifacts stay out of Git;
  only reproducible configs, manifests, reports and generation code are committed.
- All inter-module payloads schema-validated and versioned.
- Frontend is never the authority for textile validation.
- No arbitrary host-language execution in DSL or model output.
- PostgreSQL required for relational metadata; large artifacts use replaceable
  object storage/filesystem abstraction.
- Physical quantities must carry units; no unitless density; reject NaN,
  infinity, negative dimensions and unsupported units.
- Configurable bounds on matrix size, repeat size, transformation depth,
  correction search and event retention.

## 10. Source analysis

### Explicit and confirmed (R1)

The SRS states mandatory requirements for the DSL/compiler, IR, pattern engine,
validation, draft generation, simulator, visualization, persistence, API and
non-functional behaviour. Appendix A provides the initial FR register; §18.1
defines acceptance gates A1–A8. These are treated as confirmed R1 obligations,
subject to the SRS's own caveat that textile conventions need domain validation.

### Resolved by the decision register

The SRS left several conventions and product choices open. All were confirmed by
the project owner on 2026-12-15; the normative record is `decisions.md`.

- Canonical coordinate convention (D-01): rows = picks, columns = ends,
  `1` = warp over.
- Float semantics (D-02), repeat semantics (D-03) and the draft/treadle model
  (D-05) are frozen in the decision register and domain model.
- DSL surface (D-06): grammar v1.0 is frozen with lowercase keywords, typed
  units, `WxH` dimensions and strict unknown-field errors.
- Structure registry (D-11): plain, 2/2 basket, twill 2/2, 2/1 and 3/1, 5-/8-end
  satin/sateen, diamond and herringbone. Rib, broken twill and multi-layer
  structures are deferred.
- Model choice and role (D-07/D-08/D-21): the deterministic emitter is the
  guaranteed path; the candidate ladder is kept consistent as Qwen2.5-Instruct
  0.5B/1.5B/3B (same tokenizer/prompt/target/data split/eval/LoRA recipe).
  Datasets (`p6-creative-v2` 17,355 records; `p6-creative-independent-v1` 680
  prompts), smoke/full configs and Colab tooling/runbook are delivered; a local
  100-step smoke on `p6-creative-v1` completed (pipeline-only, underfit, not
  quality/A1 evidence); real Colab T4 v1 smokes and 0.5B/1.5B v2 triage are
  complete, 1.5B won triage on quality; its full 1.5B training (`fd3e838`) and
  evaluation (`6adc4a0`) completed but failed the quality gates (exact_match
  0.3882 and latency p95 61.875 s on independent diagnostics; synthetic
  diagnostics only), and 3B training started 2026-12-24 and was cleanly paused
  at the synced step-200 checkpoint (preserved; resumable) for the Groq/Gemini
  front-end diagnostic (two 60-case Groq smokes done; full 1080-case Gemini
  normalization artifact completed; Kaggle 2x T4 smoke passed; full Kaggle
  Gemini evaluation completed: final validation schema 0.8919 / exact 0.8108 /
  E2E 0.8799 / creative 246/293 / unsupported 0/27 / clarification 0.9070 /
  emitter 1.0 / p95 49.577 s; final independent schema 0.9145 / exact 0.5411 /
  E2E 0.8487 / creative 427/680 / unsupported 0/28 / clarification 0.4878 /
  emitter 1.0 / p95 58.48 s; both `quality_thresholds_met=false`,
  `a1_acceptance_status=fail`, failing D-09 gates and 85-90% target); offline
  hybrid validation headline preview NOT an official report (schema 0.9189 /
  exact 0.8468 / E2E 0.9129 / creative 248/293 / clarification 0.95 / p95
  49.577 s); official hybrid kernel still RUNNING on Kaggle T4 x2 (observed
  2026-12-24 19:37 local; results not final); synthetic
  diagnostic only, not acceptance evidence). Select the smallest passing D-09 + creative
  diagnostics with acceptable local serving/latency. Training is local-first
  with optional cloud-assisted synthetic/curriculum training under D-20
  (amended 2026-12-24 to add Kaggle Notebooks T4 x2 alongside existing Colab
  tooling/fallback under the same guardrails).
- Acceptance thresholds (D-09): numeric and confirmed; compute (local or
  approved optional cloud) constrains the model/training, not the thresholds.
- Deployment/persistence (D-14): single-user local/trusted deployment without
  accounts; authentication is required before public exposure.
- 3D reference scene (D-12): 1280x720, 60 FPS target / 30 FPS floor, LOD and a
  2D fallback; the 2D workspace is inspect-only in R1.
- Exports (D-16): `.weave`, ZIP/JSON, PNG and SVG are required; CSV/PDF are
  `Should`.
- Correction (D-15): deferred with an explicit owner waiver.
- Creative weaving layer (D-18/D-19, implemented and tested, commit `a53bf53`):
  additive optional creative DesignSpec/DSL/IR fields with omission-when-absent
  hash preservation; deterministic motif masks, lowering with structured
  capability limitations, DesignPreview + SVG and DesignSession separate from
  loom simulation. This layer is now in scope and is no longer deferred post-R1
  work.
- Optional cloud-assisted training (D-20, **confirmed 2026-12-21**, amends
  D-17/Q-19; **amended 2026-12-24** to add Kaggle Notebooks T4 x2 for long
  synthetic-only runs alongside existing Colab tooling/fallback): optional
  LoRA/QLoRA training and synthetic-only evaluation sweeps via Google Colab CLI
  / cloud GPU and Kaggle Notebooks T4 x2 for synthetic/curriculum data only;
  never upload human-authored held-out prompts, human-reviewed seeds,
  private/user data, secrets, API keys or Kaggle/OAuth tokens; Kaggle
  credentials/API keys stay outside the repo; datasets/kernels private with
  manifest/hash verification; human-authored held-out evaluation stays
  local/controlled; local
  inference remains first-class with no hosted inference dependency at request
  time; deterministic core stays offline; LoRA/QLoRA only; 7B+ requires a
  separate explicit owner decision; thresholds and human-data requirements
  unchanged; Modal/Azure remain not approved. Tooling
  (`ml/training/colab_train.py`, `ml/training/colab/`,
  `ml/training/COLAB_TRAINING.md`, Kaggle batch template
  `ml/training/kaggle_eval_kernel_template.py`), configs
  `ml/training/configs/p6-creative-*` and tests are delivered; dry-runs
  succeeded with synthetic-only guard and verified hashes. Real Colab T4 runs
  executed via the pinned CLI path on native Windows; 0.5B/1.5B v2 triage
  completed and the 1.5B full training (`fd3e838`) and evaluation (`6adc4a0`)
  completed but failed quality gates (synthetic diagnostics only); 3B training
  is paused at the synced step-200 checkpoint (preserved; resumable; pending
  owner stop/go; no 3B result; no owner decision made now) and the
  Groq/Gemini front-end diagnostic has completed the full Kaggle Gemini
  evaluation (synthetic diagnostic only, not acceptance evidence; full 1080-case
  Gemini normalization artifact completed; Kaggle 2x T4 smoke passed; final
  validation schema 0.8919 / exact 0.8108 / E2E 0.8799 / creative 246/293 /
  unsupported 0/27 / clarification 0.9070 / emitter 1.0 / p95 49.577 s; final
  independent schema 0.9145 / exact 0.5411 / E2E 0.8487 / creative 427/680 /
  unsupported 0/28 / clarification 0.4878 / emitter 1.0 / p95 58.48 s; both
  `quality_thresholds_met=false`, `a1_acceptance_status=fail`, failing D-09
  gates and 85-90% target; **OFFLINE HEADLINE RECONSTRUCTION PREVIEW ? NOT AN OFFICIAL REPORT** (no slot P/R/F1; per-case slot counts absent) schema 0.9189 / exact 0.8468 / E2E 0.9129 / creative 248/293 /
  clarification 0.95 / p95 49.577 s; official hybrid kernel still RUNNING on
  Kaggle T4 x2, observed 2026-12-24 19:37 local with results not final)).
- Expanded creative synthetic dataset and model ladder (D-21, **confirmed
  2026-12-21**; data/tooling/local smoke delivered, 0.5B/1.5B v2 triage
  complete, 1.5B full training/evaluation complete but failed exact_match and
  latency_p95, 3B training paused at synced step-200 checkpoint, resumable,
  Groq/Gemini front-end diagnostic full Kaggle Gemini evaluation completed
  (failed D-09 gates and 85-90% target) with **OFFLINE HEADLINE RECONSTRUCTION PREVIEW ? NOT AN OFFICIAL REPORT** (no slot P/R/F1; per-case slot counts absent) and official hybrid kernel still RUNNING,
  synthetic diagnostics only):
  `p6-creative-v2` generated with 17,355 synthetic records (15,587 train /
  1,768 validation; 2,890 groups, 0 shared; 2,632 unique specs; 12,099 creative
  records/69.71% + 5,256 legacy; ok 14,666 / clarify 1,363 / unsupported 1,326;
  validation all categories min 27; `creative_unseen` 423 records/70 groups;
  17,355 unique prompts; 4–8 phrasings/group; 8 styles, 224 template families;
  all 20 motif kind×effect combos; 2,781 multi-motif; 2,634 multi-panel; 1,074
  update records covering all 29 patch keys; training stream 4,868 records
  covering all 2,599 train groups; provenance all synthetic/ai-authored, not
  human). Manifest
  `ml/data_generation/manifests/p6-creative-v2.manifest.json` (file SHA-256
  `2114375ffbfb4a216b823a6c867ee72639440a08f9088e4f236869dca0f68b6f`; dataset
  hash `8d76df1a115a37bec33ca7992a22188aaa64a1f14032325a40c4894c18501567`; split
  hashes train `cc873060f379410a99d58f281ad3c39c310f8a2fc3a4a3dc36db1c402d03ede90`,
  validation `bb0cebe5a568b0f63a8287b208e9091cf653265b05f98aeec87f77cedf64ead5`).
  Independent set `p6-creative-independent-v1`: 680 assistant-authored diagnostic
  prompts from 170 disjoint groups (4 styles/76 template families, disjoint spec
  universe, zero overlap with v2 train+val, all 19 creative categories, all
  creative fields/20 motif combos/multi-motif/multi-panel/4 panel region
  patterns/updates/clarify/conflict/unsupported/unseen; statuses 608/44/28; not
  human acceptance-eligible). Manifest
  `ml/data_generation/manifests/p6-creative-independent-v1.manifest.json` (file
  SHA-256 `b006be586fe4b3454d9cab938ad817aae4f48373b7fbf47ffa78b0ba80e05177`;
  `file_hash` `b71c68a04f6c95dea3d0b3b2fd9e5a1b962878f090bb683cc328ca7d51504213`;
  `file_sha256` `730e5b159b315a6635b7ac4745027729380438201c91b8ba46acb286d18aa5bc`).
  Colab tooling/runbook/configs delivered; local 100-step smoke on
  `p6-creative-v1` with Qwen2.5-0.5B FP16 LoRA completed (GTX 1650;
  pipeline-only, underfit, not quality evidence); real Colab T4 smokes
  completed for 0.5B/1.5B v1, and 0.5B/1.5B v2 triage completed after the
  explicit 180 s evaluation gateway timeout fix (`e61ed18`; 0.5B training
  `945d199`/eval rerun `25b806c`; 1.5B training `c89970f`/eval `de1621e`):
  0.5B 800 steps, 45m28s, best val loss 0.00571, clean 100-case schema 0.9529 /
  exact 0.8471 / E2E 0.9412, creative exact 55/67, latency p95 20.308 s;
  1.5B 800 steps, 4285.34 s, best val loss 0.003815, clean 100-case schema
  0.9529 / exact 0.9176 / E2E 0.9529, creative exact 61/67, latency p95
  33.48 s. Both fail the T4 latency gate (and 0.5B exact match), both are
  synthetic diagnostics only; 1.5B selected as triage winner on quality; its
  full training completed (`fd3e838`: 15,587 train records, max_steps 2000 /
  max_epochs 1 -> 1,949 steps/epoch, early stopping patience 2 / min_delta 0.0,
  stopped early at step 1200, best step 900 val_loss 0.002287, resumed exactly
  from step 1000 after session loss, train_seconds 6685.8, non_finite_steps 0,
  selected adapter best SHA-256
  `4428c0620e8fc4ad76c9de43101a6d23635f663702d4e0aaf6db81b01007cbc2`) and full
  evaluation completed (`6adc4a0`: validation 400 cases / 333 supported schema
  0.991, exact 0.9369, E2E 0.991, creative 276/293, 0 hallucinations, emitter
  1.0, latency p95 39.137 s; independent 680 cases / 608 supported schema
  0.9605, exact 0.3882, E2E 0.9589, creative 276/680, 0 hallucinations, emitter
  1.0, latency p95 61.875 s; failed exact_match and latency_p95; synthetic
  diagnostics only, `acceptance_eligible_human_heldout=false`,
  `a1_acceptance_status=fail`); both 0.5B and 1.5B fail quality gates so 3B
  training started 2026-12-24 and was cleanly paused at the synced step-200
  checkpoint (preserved; resumable; no 3B result yet) to free the T4 for the
  Groq/Gemini front-end diagnostic experiment. Two 60-case Groq smokes are
  recorded; the full 1080-case Gemini normalization artifact completed
  (`gemini-3.5-flash-lite`, prompt version `weave-groq-query-normalizer-1.0`,
  1080 records: 608 passthrough / 364 ok / 108 fallback / 0 errors, SHA-256
  `fb7c5380af94aac3b16fc6b8753d15e93b8be36a7d170f50ff9f7616748bb5bd`); the
  Kaggle 2x T4 smoke passed; full Kaggle Gemini evaluation completed (elapsed
  17168.3 s / ~4h46m; both jobs rc=0): final validation schema 0.8919 / exact
  0.8108 / E2E 0.8799 / creative 246/293 / unsupported 0/27 / clarification
  0.9070 / emitter 1.0 / p95 49.577 s and final independent schema 0.9145 /
  exact 0.5411 / E2E 0.8487 / creative 427/680 / unsupported 0/28 /
  clarification 0.4878 / emitter 1.0 / p95 58.48 s; both
  `quality_thresholds_met=false`, `a1_acceptance_status=fail`, failing D-09
  gates and 85-90% target; **OFFLINE HEADLINE RECONSTRUCTION PREVIEW ? NOT AN OFFICIAL REPORT** (no slot P/R/F1; per-case slot counts absent) (schema 0.9189 / exact 0.8468 / E2E 0.9129 / creative 248/293
  / clarification 0.95 / p95 49.577 s); official hybrid kernel still RUNNING on
  Kaggle T4 x2 (observed 2026-12-24 19:37 local; results not final). All of
  this is synthetic diagnostic only, not acceptance evidence.
  Exact cross-session checkpoint resume/sync, split train/eval and resumable
  evaluation delivered; tooling milestones `2d984eb` (chunked resume upload),
  `2039ddd` (chunked adapter upload eval), `15128f9` (eval sync Windows lock
  resilience). Historical `p6-synthetic-v9` (3,647) and `p6-creative-v1`
  (3,959) preserved; human-reviewed 300–600 and human-authored held-out 150–300
  budgets unchanged (0 today) but those acceptance-evidence items, A1 acceptance
  and DR-01..DR-10 domain review are Deferred (future scope) per D-22 (not
  current-phase blockers; A1 acceptance not claimed/passed; never fabricated or
  uploaded). An earlier record (2026-12-23) noted a local suite of 880 tests
  passing (including the sync-path regression test in `c0b27bb`; 38 targeted
  timeout tests passed after `e61ed18`), with mypy 80 files/Ruff/docs clean and
  a historical `pnpm build` record for `apps/web`; the current full local suite
  passes (893 passed, 2026-12-24); Ruff, strict mypy (80 source files) and docs
  checks are clean. `apps/web` was not changed in this update and no new pnpm
  build is claimed here.

Textile formulas and golden matrices remain provisional; DR-01..DR-10 domain-review
evidence is Deferred (future scope) per D-22 (owner, 2026-12-24) and is not a
current-phase blocker or unresolved decision.

### SRS gaps and their resolutions

The full register is in `decisions.md`. The highest-impact gaps and how R1 closes
them:

1. **IR/matrix ordering** — the IR is immutable and contains no generated matrix
   reference; the matrix is a hash-linked `PatternArtifact` (D-04).
2. **DSL example vs twill formula** — standard 2/2 twill is `n=4, s=1, k=2`; the
   SRS 8x8/step-2 example is illustrative, and 8x8 is a generated region
   (D-11/Q-04).
3. **Float and repeat boundaries** — periodic and linear scopes are both
   reported; float counting, boundary handling and repeat compatibility are
   frozen in D-02/D-03 and Q-13.
4. **Draft mapping** — minimum shafts equal the number of distinct column
   signatures; R1 accepts any executable draft with one treadle per pick (D-05).
5. **Structure definitions** — the bounded D-11 registry is frozen; unknown names
   and unsupported parameter combinations are errors, never invented.
6. **Acceptance thresholds** — A1/A7/model gates are numeric and confirmed in
   D-09; compute (local or approved optional cloud training under D-20)
   constrains training, not the thresholds (D-17/D-20).
7. **3D acceptance** — the reference scene and visual tolerance are defined in
   D-12 and `testing.md`.
8. **Canonical units/serialization** — centimetres, density units, tex and
   crossings are frozen, with canonical JSON and hashing in D-10.
9. **Export priority** — §14.4 governs: PNG/SVG are required R1 exports; CSV and
   PDF are `Should` (D-16/Q-16).
10. **2D editor vs inspector** — R1 is inspect/view plus manual DSL/DesignSpec
    input; the higher-level creative DesignPreview renderer is in scope
    (D-19), while interactive matrix/draft editing remains post-R1 (D-12/Q-17).
11. **Correction scope** — deferred from R1 with an explicit owner waiver
    (D-15/Q-18); it is not an A1–A8 gate.

### Implied requirements (engineering necessity, not verbatim SRS)

These are needed to make the stated workflow operable and are recorded as derived
requirements in `requirements.md`:

- Artifact retrieval/version endpoints and a stable error envelope, beyond the
  proposed endpoint list.
- An explicit orchestration layer that sequences NLP → DSL → compile → pattern →
  validate → draft → simulate and persists intermediate artifacts.
- A simulation session manager and event replay/snapshot protocol consistent
  with the WebSocket reconnect requirement.
- A frontend workflow for clarification/assumption approval and artifact
  inspection, implied by the explainability and usability requirements.
- Deterministic canonical serialization rules (the SRS requires byte-equivalent
  IR but does not name a canonicalization algorithm).
- A concrete unit-normalization and colour-normalization scheme.

## 11. Feasibility summary

| Area | Assessment | Rationale |
|---|---|---|
| DSL, compiler, IR | High feasibility | Conventional parsing/typing; Lark and Pydantic are adequate. Grammar v1.0 and canonicalization rules are frozen. |
| Pattern generators | High feasibility for a narrow registry | Matrix formulas are simple; textile naming/conventions are the risk, not computation. |
| Validation | High feasibility | Float/run checks, tiling, symmetry and capability checks are deterministic and testable. Boundary semantics are frozen in D-02/D-03. |
| Draft generation | High feasibility | Signature grouping yields an exact, deterministic draft for the confirmed D-05 model; conventional drafting aesthetics are not required in R1. |
| Simulator | High feasibility | Small explicit state machine; event sourcing and replay are well understood. Main risks are step granularity and multi-worker sessions. |
| SLM | Medium feasibility with a bounded local-first/optional cloud synthetic training plan | The measured GTX 1650 (4 GB) and 8 GB RAM support 0.5B–1.5B LoRA/QLoRA locally, not 7B/full fine-tuning. Optional cloud-assisted LoRA/QLoRA training and synthetic-only eval sweeps are approved under D-20 for synthetic/curriculum data only (never human data/private/secrets; local-only remains default/fallback and local inference remains first-class) and amended 2026-12-24 to add Kaggle Notebooks T4 x2 for long synthetic-only runs alongside existing Colab tooling/fallback under the same guardrails. D-21 delivered `p6-creative-v2` (17,355 records), `p6-creative-independent-v1` (680 assistant-authored diagnostic prompts), Colab tooling/runbook/configs, dry-runs and a local 100-step pipeline smoke (underfit, not quality evidence); real Colab T4 v1 smokes and 0.5B/1.5B v2 triage are complete; 1.5B won triage on quality, its full training (`fd3e838`) and evaluation (`6adc4a0`) completed but failed quality gates (exact_match 0.3882 and latency p95 61.875 s on independent synthetic diagnostics; synthetic diagnostics only), 3B training was paused at the synced step-200 checkpoint (preserved; resumable; pending owner stop/go), and the Groq/Gemini front-end diagnostic has completed the full Kaggle Gemini evaluation (final validation schema 0.8919 / exact 0.8108 / E2E 0.8799 / creative 246/293 / unsupported 0/27 / clarification 0.9070 / emitter 1.0 / p95 49.577 s; final independent schema 0.9145 / exact 0.5411 / E2E 0.8487 / creative 427/680 / unsupported 0/28 / clarification 0.4878 / emitter 1.0 / p95 58.48 s; both `quality_thresholds_met=false`, `a1_acceptance_status=fail`, failing D-09 gates and 85-90% target), with an **OFFLINE HEADLINE RECONSTRUCTION PREVIEW ? NOT AN OFFICIAL REPORT** (no slot P/R/F1; per-case slot counts absent) (schema 0.9189 / exact 0.8468 / E2E 0.9129 / creative 248/293 / clarification 0.95 / p95 49.577 s) and the official hybrid kernel still RUNNING on Kaggle T4 x2 (observed 2026-12-24 19:37 local; results not final). Human data/A1 acceptance and DR-01..DR-10 domain review are Deferred (future scope) per D-22 (not current-phase blockers; A1 acceptance not claimed/passed; human data remains 0/300–600 reviewed and 0/150–300 held-out and is never fabricated or uploaded). The deterministic DSL emitter removes syntax risk. See `environment-and-training-profile.md`. |
| 3D visualization | Medium feasibility | A simplified mechanism + textured fabric is achievable; per-yarn tube geometry at 256×256 is not a sensible default. |
| Integration/persistence | Medium feasibility | Broad API/persistence/export surface; modular monolith and single-worker simulation keep it tractable. |
| Overall schedule | Aggressive | The SRS itself recommends a vertical slice before SLM/3D. Plans follow that order and treat the 16-week table as indicative. |

The deterministic core should be built and proven before the SLM and 3D work. If
schedule pressure occurs, reduce the structure set or defer `Should` features
before weakening verification.

## 12. Glossary

See SRS §1.4 for the authoritative glossary. Additional project terms:

| Term | Meaning |
|---|---|
| DesignSpec | Normalized, typed interpretation of a request, with assumptions/clarifications; schema 1.0 with optional additive creative fields. |
| Weave IR | Versioned canonical compiled design; independent of model and, where practical, loom profile; optional `creative` section emitted only when present. |
| Motif / panel / colourway | Declarative creative definitions (deterministic mask, placed/tiled region, named warp/weft colour sequence) with DSL-safe IDs. |
| Capability limitation | Structured record that part of creative intent is not realized (e.g. panel clipping, out-of-bounds, motif clipping, draft/loom/simulation failure), with no silent simplification. |
| DesignPreview | Higher-level hash-linked deterministic preview of motif/colour/placement on fabric/panel/garment context, separate from loom simulation views. |
| DesignSession | Deterministic creative workflow state machine (interpretation → clarification → patch/update → validation → realization → completion), separate from the loom simulator state machine. |
| PatternArtifact | Generated matrix plus repeat, encoding, generator/transformation provenance and hash. |
| Draft | Loom realization: threading, tie-up, treadling/lift plan, profile. |
| Capability error | A structurally valid design that cannot be realized on the selected loom profile. |
| Inconclusive | Validation could neither prove nor disprove a constraint within configured bounds. |
| Vertical slice | One end-to-end twill path through DSL → IR → matrix → draft → simulation → comparison, before broadening scope. |
