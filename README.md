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
| P6 data and training | `p6-creative-v2` (17,355 synthetic records) and `p6-creative-independent-v1` (680 assistant-authored diagnostic prompts) delivered; local 100-step smoke and real Colab T4 v1 smokes completed; 0.5B and 1.5B v2 triage diagnostics completed; **1.5B selected as triage winner**; full 1.5B `p6-creative-v2` training and evaluation completed (commit `fd3e838` training, best step 900 val_loss 0.002287, early stop at step 1200; commit `6adc4a0` evaluation: validation schema 0.991 / exact 0.9369 / E2E 0.991 / creative 276/293 / latency p95 39.137 s; independent schema 0.9605 / exact 0.3882 / E2E 0.9589 / creative 276/680 / latency p95 61.875 s; failed exact_match and latency_p95; synthetic diagnostics only); **3B training paused at synced step-200 checkpoint, resumable** (`ml/out/colab/p6-creative-qwen3b-qlora-v2/synced/checkpoints/step-200`, preserved); owner-directed **Groq/Gemini front-end diagnostic** (optional host-side query normalizer before the 1.5B SLM, not a UI layer; synthetic diagnostic only, not acceptance evidence): full 1080-case Gemini normalization artifact completed (`gemini-3.5-flash-lite`, prompt version `weave-groq-query-normalizer-1.0`, 1080 records: 608 passthrough / 364 ok / 108 fallback / 0 errors, SHA-256 `fb7c5380af94aac3b16fc6b8753d15e93b8be36a7d170f50ff9f7616748bb5bd`); Kaggle T4x2 smoke passed; full Kaggle kernel `adityawagh1904/weave-p6-gemini-eval-full` COMPLETED successfully (elapsed 17168.3 s / ~4h46m; 2x Tesla T4; both validation 400 and independent 680 jobs rc=0): final validation schema 0.8919 / exact 0.8108 / exact all 0.7575 / E2E 0.8799 / creative 246/293 / unsupported 0/27 / clarification 0.9070 / emitter 1.0 / latency p95 49.577 s; final independent schema 0.9145 / exact 0.5411 / exact all 0.5118 / E2E 0.8487 / creative 427/680 / unsupported 0/28 / clarification 0.4878 / emitter 1.0 / latency p95 58.48 s; both `quality_thresholds_met=false`, `a1_acceptance_status=fail` (fails D-09 gates and owner's 85-90% target); deterministic hybrid router prepared (1080 records: 291 normalized / 789 baseline routes; 0 prompt differences on independent cases); official hybrid Kaggle kernel `adityawagh1904/weave-p6-hybrid-frontend-eval` COMPLETED successfully (elapsed 16468.98 s / ~4h35m, 2026-12-24T12:32:00Z to 17:06:29Z, 2x Tesla T4, both validation 400 and independent 680 jobs rc=0; reports/provenance recorded): final validation schema 0.9189 / exact 0.8468 / exact all 0.8000 / E2E 0.9129 / creative 248/293 / unsupported 0/27 / clarification 0.95 / emitter 1.0 / latency p95 48.465 s (mean 19.480 s; model p95 38.850 s); final independent schema 0.9145 / exact 0.5411 / exact all 0.5118 / E2E 0.8487 / creative 427/680 / unsupported 0/28 / clarification 0.4878 / emitter 1.0 / latency p95 56.269 s (mean 24.520 s; model p95 52.313 s); both `quality_thresholds_met=false`, `a1_acceptance_status=fail` (fails D-09 gates and 85-90% target; hybrid independent accuracy identical to full Gemini); 3B remains paused pending owner stop/go |
| Human data and A1 acceptance | **Deferred (future scope)** (owner, 2026-12-24, D-22): human-reviewed seeds (300–600), human-authored held-out prompts (150–300) and A1 acceptance evidence are out of current-phase gating; A1 acceptance is not claimed/passed; human data remains 0/300–600 and 0/150–300; synthetic/curriculum/assistant-authored diagnostics are not acceptance-eligible and human data is never fabricated or uploaded |
| Domain review | **Deferred (future scope)** (owner, 2026-12-24, D-22): DR-01..DR-10 textile review is not an active current-phase blocker; textile formulas/golden data remain provisional and are not claimed as domain-validated ([checklist](docs/domain-review-checklist.md)) |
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
the T4 latency gate (8 s for 0.5B, 15 s for 1.5B). The full 1.5B winner recipe
completed training (commit `fd3e838`: config max_steps=2000 / max_epochs=1 =
1,949 steps/epoch; early stopping patience 2, min_delta 0.0; stopped early at step
1200; best step 900 with val_loss 0.002287; resumed exactly from step 1000 after
session loss; train_seconds 6685.8; non_finite_steps 0; selected adapter = best,
SHA-256 `4428c0620e8fc4ad76c9de43101a6d23635f663702d4e0aaf6db81b01007cbc2`) and
full evaluation (commit `6adc4a0`, synthetic diagnostics only,
`acceptance_eligible_human_heldout=false`, `a1_acceptance_status=fail`, D-09
thresholds unchanged) on 400 validation cases and the full 680 independent cases
with `max_new_tokens=768`.

| Full 1.5B evaluation | Schema | Exact supported | E2E compile | Creative exact | Clarification P/R | Latency mean / p95 | Failed gates |
|---|---:|---:|---:|---:|---:|---:|---|
| Validation (400 cases, 333 supported) | 0.991 | 0.9369 (exact all 0.885) | 0.991 | 276/293 | 1.0 / 0.975 | 19.196 s / 39.137 s | latency_p95 (> 15 s) |
| Independent (680 cases, 608 supported, 680 creative) | 0.9605 | 0.3882 (exact all 0.3691) | 0.9589 | 276/680 | 0.9318 / 0.9318 | 24.78 s / 61.875 s (model p95 57.822 s) | exact_match (< 0.85), latency_p95 (> 15 s) |

Both runs had 0 unsupported hallucinations and deterministic emitter 1.0.
Validation passed all quality checks except `latency_p95`, but
`quality_thresholds_met=false` because the latency gate is included; the
independent evaluation failed `exact_match` and `latency_p95`. Both 0.5B and 1.5B
therefore fail the quality gates (0.5B triage failed exact_match 0.8471 and
latency; 1.5B full independent failed exact_match 0.3882 and latency; 1.5B triage
had failed only latency and was selected as triage winner), so 3B fallback
training started on 2026-12-24 using
`ml/training/configs/p6-creative-qwen3b-qlora-v2.json` with the same shared recipe
and resumable Colab workflow; it was then cleanly paused at the synced step-200
checkpoint
(`ml/out/colab/p6-creative-qwen3b-qlora-v2/synced/checkpoints/step-200`,
preserved) to free the T4 for the Groq/Gemini front-end diagnostic and is resumable (no
3B result yet). Colab tooling milestones `2d984eb` (chunked resume upload),
`2039ddd` (chunked adapter upload for eval) and `15128f9` (eval sync Windows lock
resilience) are committed; the full local suite passes (893 passed, 2026-12-24); Ruff, strict mypy (80 source files) and docs checks are clean.

### Groq/Gemini front-end diagnostic experiment (synthetic diagnostic only; not acceptance evidence)

Owner-directed optional host-side query normalizer before the 1.5B SLM (not a UI
layer; owner-directed diagnostic, no threshold/acceptance changes) is implemented
in `ml/inference/groq_normalizer.py` as a provider-configurable OpenAI-compatible
normalizer with guardrails, fallback and key-pool rotation; 5 Groq keys and 6
Gemini keys are stored outside the repo and never committed, logged or uploaded.
Optional evaluation plumbing (`--frontend-prompts` and frontend metadata in
`ml/evaluation/evaluate.py`, `ml/training/colab_eval.py` and
`ml/training/colab/remote_eval_bootstrap_template.py`; optional `router_version`
recorded by `evaluate.py`), configs
`ml/training/configs/p6-creative-qwen15b-qlora-v2-groq-frontend.json` and
`p6-creative-qwen15b-qlora-v2-hybrid-frontend.json`, and tests
(`tests/language/test_groq_normalizer.py`,
`tests/language/test_hybrid_frontend.py`,
`tests/language/test_language_evaluation_harness.py`) are delivered.

Two 60-case independent Groq smokes remain recorded: the first with the older
prompt was mixed (exact 30/60 vs baseline 27/60; schema/E2E 40/54 vs baseline
50/54); the refined prompt + canonical guardrails rerun with `gpt-oss-120b` gave
exact 39/60 vs baseline 27/60, supported exact 37/54 vs 25/54, schema/E2E 50/54
(same as baseline), unsupported hallucinations 0 and deterministic emitter 1.0
(that smoke's latency included transient 429 waits, later fixed to measure API
time and pass through structured/long prompts). Reports are in
`ml/evaluation/results/`.

The full 1080-case Gemini normalization artifact completed: model
`gemini-3.5-flash-lite`, prompt version `weave-groq-query-normalizer-1.0`,
1080 records (608 passthrough / 364 ok / 108 fallback / 0 errors), SHA-256
`fb7c5380af94aac3b16fc6b8753d15e93b8be36a7d170f50ff9f7616748bb5bd`; the
artifact is gitignored at
`ml/out/p6-creative-qwen15b-qlora-v2-groq-frontend/frontend_prompts_full_gemini_v1.json`.

The Kaggle smoke kernel passed on 2x T4 (both validation and independent jobs
rc=0; torch 2.6.0+cu124; `cuda_available=true`; 2x Tesla T4; pinned
requirements, model cache and frontend SHA verified), using private assets
dataset `adityawagh1904/weave-p6-15b-gemini-eval-assets`. The full Kaggle kernel
`adityawagh1904/weave-p6-gemini-eval-full` **COMPLETED successfully**: elapsed
17168.3 s (~4h46m), 2x Tesla T4, torch 2.6.0+cu124, `cuda_available=true`, both
validation (400) and independent_eval (680) jobs returned rc=0. Report SHA-256:
validation `3dc286c33610059523cccee5d4abaca5e1a7a6cc419f55e336030e3bdcf63aee`;
independent `a5f7e4efcc952f6c99ff32ed9adb29aade634313105a4c9f312f0ae9316dcc1c`;
asset hashes: frontend `fb7c5380af94aac3b16fc6b8753d15e93b8be36a7d170f50ff9f7616748bb5bd`,
bundle `d5327ec5e61c816b6abbce59c6e89c53fc999cedace446f0917de60de504a39c`, adapter
`4428c0620e8fc4ad76c9de43101a6d23635f663702d4e0aaf6db81b01007cbc2`. Provenance
is at
`ml/training/results/p6-creative-qwen15b-qlora-v2-gemini-frontend.eval.provenance.json`;
reports are at
`ml/evaluation/results/p6-creative-qwen15b-qlora-v2-gemini-frontend-validation.json`
and `...-gemini-frontend-independent-eval.json`.

Final Gemini validation (400 cases, 333 supported, 293 creative): schema
validity supported 0.8919, exact match supported 0.8108, exact all 0.7575, E2E
compile 0.8799, creative exact 246/293, unsupported hallucinations 0/27,
clarification precision 0.9070 / recall 0.975, deterministic emitter 1.0,
latency mean 20.761 s / p95 49.577 s (model p95 39.886 s), repair attempts
0:356 / 1:44, status errors 36 supported; frontend guardrail counts fallback 76 /
ok 176 / passthrough 148; `used_original_prompt_cases` 224;
`quality_thresholds_met=false`, `a1_acceptance_status=fail` (PASS
unsupported/clarification/emitter; FAIL schema/exact/E2E/latency).

Final Gemini independent (680 cases, 608 supported, 680 creative): schema
validity supported 0.9145, exact match supported 0.5411, exact all 0.5118, E2E
compile 0.8487, creative exact 427/680, unsupported hallucinations 0/28,
clarification precision 0.4878 / recall 0.9091 (40 false clarifications on ok
cases + 2 on unsupported; status confusion ok: clarify 40 / error 52 / ok 516;
clarify: clarify 40 / error 4; unsupported: clarify 2 / error 8 / unsupported
18), deterministic emitter 1.0, latency mean 25.505 s / p95 58.48 s (model p95
53.685 s), repairs 0:595 / 1:85; frontend guardrail counts fallback 32 / ok 188
/ passthrough 460; `used_original_prompt_cases` 492;
`quality_thresholds_met=false`, `a1_acceptance_status=fail` (PASS
unsupported/emitter; FAIL schema/exact/E2E/clarification precision/latency).
Against the full 1.5B baseline independent report: exact supported 0.3882 ->
0.5411 (+0.1529) and creative 276/680 -> 427/680 (+151), but schema 0.9605 ->
0.9145, E2E 0.9589 -> 0.8487, clarification precision 0.9318 -> 0.4878 and
latency p95 61.875 s -> 58.48 s. Full Gemini does **not** meet D-09 gates or the
owner's 85-90% target (independent exact 54.11%, clarification precision 48.78%).

The deterministic hybrid router `ml/inference/hybrid_frontend.py`
(`ROUTER_VERSION = weave-hybrid-router-1.0`) routes only guardrail-ok +
unstructured (not field list, <6 key=values, <=2000 chars) + creative-cue
prompts to normalized prompts; everything else keeps the original. Hybrid
artifact `frontend_prompts_full_hybrid_v1.json` has 1080 records (291 normalized
routes / 789 baseline routes); validation 400: 327 prompts identical to the
Gemini artifact and 73 router passthroughs reverted to baseline; independent
680: 0 prompt differences (hybrid independent accuracy is identical to full
Gemini). Hybrid private Kaggle assets dataset
`adityawagh1904/weave-p6-15b-hybrid-eval-assets` was used.

The official hybrid Kaggle kernel `adityawagh1904/weave-p6-hybrid-frontend-eval`
**COMPLETED successfully**: elapsed 16468.98 s (~4h35m), started
2026-12-24T12:32:00Z, finished 2026-12-24T17:06:29Z, 2x Tesla T4, torch
2.6.0+cu124, `cuda_available=true`; both validation (400) and independent_eval
(680) jobs returned rc=0. Frontend model `gemini-3.5-flash-lite`, prompt version
`weave-groq-query-normalizer-1.0`, router version `weave-hybrid-router-1.0`.
Report SHA-256: validation
`2be1a3f9283a6c64e3f4c85a814be57c4f2ec45a5e99d6ab8f6ea93f3271e5d3`;
independent `52f0f469b800c51f7607c0c9f38c7bb01791d0f9280103be77f773c5b86f7acc`;
asset hashes: frontend
`53e1b80a2ef032856e9883ddeaa475d1cb06c02f4f473086a4a01e7d596a8156`,
bundle `4204489283a557cec0ece8ee99dd2aacb18cfd60aff6b52cf0b435f80d1b0351`, adapter
`4428c0620e8fc4ad76c9de43101a6d23635f663702d4e0aaf6db81b01007cbc2`. Provenance
is at
`ml/training/results/p6-creative-qwen15b-qlora-v2-hybrid-frontend.eval.provenance.json`;
reports are at
`ml/evaluation/results/p6-creative-qwen15b-qlora-v2-hybrid-frontend-validation.json`
and `ml/evaluation/results/p6-creative-qwen15b-qlora-v2-hybrid-frontend-independent-eval.json`. The official reports replace
the earlier offline reconstruction (whose validation accuracy matched official
hybrid exactly) as the authoritative hybrid result.

Final official hybrid validation (400 cases, 333 supported, 293 creative):
schema validity supported 0.9189, exact match supported 0.8468, exact all
0.8000, E2E compile 0.9129, creative exact 248/293, slot P/R/F1
8041/8095/8825 -> precision 0.9933 / recall 0.9112 / F1 0.9505, unsupported
hallucinations 0/27, clarification precision 0.9500 / recall 0.9500,
deterministic emitter 1.0, latency mean 19.480 s / p95 48.465 s (model p95
38.850 s), repair attempts 0:368 / 1:32, status confusion clarify: clarify 38 /
error 2; ok: clarify 2 / error 27 / ok 304; unsupported: unsupported 27;
frontend guardrail counts fallback 76 / ok 103 / passthrough 148 / router
passthrough 73; `used_original_prompt_cases` 297; `quality_thresholds_met=false`,
`a1_acceptance_status=fail` (PASS unsupported/clarification/E2E/emitter; FAIL
schema 0.9189 < 0.95, exact 0.8468 < 0.85, latency p95 48.465 > 15).

Final official hybrid independent (680 cases, 608 supported, 680 creative):
schema validity supported 0.9145, exact match supported 0.5411, exact all
0.5118, E2E compile 0.8487, creative exact 427/680, slot P/R/F1
16428/16753/18956 -> precision 0.9806 / recall 0.8666 / F1 0.9201, unsupported
hallucinations 0/28, clarification precision 0.4878 / recall 0.9091,
deterministic emitter 1.0, latency mean 24.520 s / p95 56.269 s (model p95
52.313 s), repair attempts 0:595 / 1:85, status confusion same as full Gemini
(ok: clarify 40 / error 52 / ok 516; clarify: clarify 40 / error 4;
unsupported: clarify 2 / error 8 / unsupported 18); frontend guardrail counts
fallback 32 / ok 188 / passthrough 460; `used_original_prompt_cases` 492;
`quality_thresholds_met=false`, `a1_acceptance_status=fail` (PASS
unsupported/emitter; FAIL schema/exact/E2E/clarification precision/latency).

Hybrid validation improves over full Gemini (schema 0.8919 -> 0.9189, exact
supported 0.8108 -> 0.8468, E2E 0.8799 -> 0.9129, creative 246/293 -> 248/293,
clarification precision 0.9070 -> 0.9500) but remains below the baseline
validation report (schema 0.991, exact 0.9369, E2E 0.991, creative 276/293,
clarification 1.0, p95 39.137 s). Hybrid independent equals full Gemini accuracy
(0 prompt differences; exact supported 0.5411 vs baseline 0.3882, creative
427/680 vs 276/680, but schema 0.9145 vs 0.9605, E2E 0.8487 vs 0.9589,
clarification precision 0.4878 vs 0.9318, latency p95 56.269 s vs 61.875 s).
Neither full Gemini nor hybrid meets D-09 gates or the owner's 85-90% target.
No active Kaggle runs remain; last observed GPU quota was 9.48 h used / 20.52 h
remaining (refresh 2026-12-26T00:00:00Z) at 2026-12-24 ~22:40 local. 3B remains
paused at the synced step-200 checkpoint pending owner stop/go (resumable; no
3B result). These are synthetic diagnostics only and must not be cited as
acceptance evidence.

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
  fabricated or uploaded to cloud compute. Owner-deferred to future scope and
  not an active current-phase blocker (D-22, 2026-12-24).
- **Held-out human-authored test set** — never used for training, template design
  or threshold tuning. Target remains **150–300** (0 today); stays local/controlled
  and is never uploaded to cloud compute. Owner-deferred to future scope; A1
  acceptance is not claimed/passed and remains pending future scope (D-22).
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
are approved under D-20 (2026-12-21) for synthetic/curriculum data only via
Google Colab CLI / cloud GPU, and by the dated **D-20 amendment (owner,
2026-12-24)** via Kaggle Notebooks T4 x2 (approx. 30 GPU-h/week, 12h sessions)
for long synthetic-only runs; Colab remains existing tooling/fallback. Never
upload human-authored held-out prompts, human-reviewed seeds, private/user data,
secrets, API keys or Kaggle/OAuth tokens; Kaggle credentials/API keys stay
outside the repo and datasets/kernels stay private with manifest/hash
verification. Local training remains the default/fallback, local inference
remains first-class with no hosted inference dependency at request time, and
deterministic stages stay fully offline. LoRA/QLoRA only: no full fine-tuning
and no training from scratch; 7B+ requires a separate explicit owner decision;
D-09 thresholds unchanged. See
[`ml/training/COLAB_TRAINING.md`](ml/training/COLAB_TRAINING.md) (existing Colab
tooling/fallback), `ml/training/kaggle_eval_kernel_template.py` (Kaggle batch
evaluation template) and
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
| [`docs/domain-review-checklist.md`](docs/domain-review-checklist.md) | Textile-domain review claims DR-01..DR-10 (owner-deferred to future scope, D-22; provisional). |
| [`docs/p1-compiler-ir.md`](docs/p1-compiler-ir.md) | P1 evidence: compiler, immutable canonical IR, golden hashes, CLI. |
| [`docs/p2-pattern-engine.md`](docs/p2-pattern-engine.md) | P2 evidence: generators, transforms, artifacts/hashes, golden matrices. |
| [`docs/p3-validation-engine.md`](docs/p3-validation-engine.md) | P3 evidence: validation rules, hash-linked reports, golden corpus. |
| [`docs/p4-draft-generation.md`](docs/p4-draft-generation.md) | P4 evidence: signature grouping, loom profiles, draft artifact hashes. |
| [`docs/p5-simulator.md`](docs/p5-simulator.md) | P5 evidence: state machine, atomic commits, events/replay, golden traces. |
| [`docs/p6-language-gateway.md`](docs/p6-language-gateway.md) | P6 language layer: DesignSpec, baseline, emitter, gateway and containment. |
| [`docs/p6-dataset-and-evaluation.md`](docs/p6-dataset-and-evaluation.md) | P6 dataset/evaluation evidence, triage/full results, Groq/Gemini front-end diagnostic and deferred A1/human-data status. |
| [`docs/p6-model-card.md`](docs/p6-model-card.md) | P6 model card: historical local Qwen2.5-0.5B-Instruct LoRA (v10), D-21 v2 1.5B full results and 3B fallback status. |
| [`docs/p6-operations-privacy.md`](docs/p6-operations-privacy.md) | P6 trust boundary, bounds, logging/redaction and degraded manual path. |
| [`docs/future-plans.md`](docs/future-plans.md) | Deferred capabilities and post-R1 evolution. |
| [`docs/instructions.md`](docs/instructions.md) | Engineering conventions and definition of done. |
| [`ml/README.md`](ml/README.md) | ML workspace layout, data/evaluation workflow and Colab/Kaggle entry points. |
| [`ml/data_generation/HUMAN_DATA.md`](ml/data_generation/HUMAN_DATA.md) | Human-authored held-out and human-reviewed seed workflow (owner-deferred to future scope, D-22; never upload/fabricate). |
| [`ml/training/COLAB_TRAINING.md`](ml/training/COLAB_TRAINING.md) | Synthetic-only Colab training/evaluation runbook (existing tooling/fallback), triage and resume workflow; Kaggle batch evaluation template under `ml/training/kaggle_eval_kernel_template.py` per the 2026-12-24 D-20 amendment. |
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
  sweeps are approved under D-20 (2026-12-21) for **synthetic/curriculum data
  only** via Google Colab CLI / cloud GPU, and under the dated **D-20 amendment
  (owner, 2026-12-24)** via Kaggle Notebooks T4 x2 (approx. 30 GPU-h/week, 12h
  sessions) for long synthetic-only runs; Colab remains existing
  tooling/fallback. Real Colab T4 v1 smokes and v2 triage diagnostics have run
  through the pinned CLI (including native Windows via the isolated Colab CLI;
  T4 is the only accelerator available on the current account); the Kaggle
  smoke kernel passed on 2x T4. Never upload human-authored held-out prompts,
  human-reviewed seeds, private/user data, secrets, API keys or Kaggle/OAuth
  tokens; Kaggle credentials/API keys stay outside the repo, datasets/kernels
  stay private with manifest/hash verification, and human-authored held-out
  evaluation stays local/controlled;
- the full 1.5B v2 winner run and evaluation completed using the same shared
  recipe and checkpoint resume/sync across Colab sessions (failed exact_match
  0.3882 and latency_p95 on the synthetic independent diagnostics); the 3B
  fallback run started on 2026-12-24 with the same recipe/resumable workflow and
  was then cleanly paused at the synced step-200 checkpoint (preserved;
  resumable; pending owner stop/go; no 3B result yet, and no owner decision has
  been made now) to free the T4 for the owner-directed Groq/Gemini front-end
  diagnostic experiment. That experiment is synthetic diagnostic only, not
  acceptance evidence: the full 1080-case Gemini normalization artifact is
  complete; the full Kaggle Gemini kernel completed successfully (~4h46m, 2x T4,
  both jobs rc=0) with final validation schema 0.8919 / exact 0.8108 / E2E
  0.8799 / creative 246/293 / unsupported 0/27 / clarification 0.9070 / emitter
  1.0 / p95 49.577 s and final independent schema 0.9145 / exact 0.5411 / E2E
  0.8487 / creative 427/680 / unsupported 0/28 / clarification 0.4878 / emitter
  1.0 / p95 58.48 s (both `quality_thresholds_met=false`,
  `a1_acceptance_status=fail`; fails D-09 gates and owner's 85-90% target); the deterministic hybrid router is prepared and the official hybrid Kaggle kernel COMPLETED successfully (reports/provenance recorded; validation schema 0.9189 / exact 0.8468 / E2E 0.9129 / creative 248/293 / clarification 0.95 / p95 48.465 s; independent schema 0.9145 / exact 0.5411 / E2E 0.8487 / creative 427/680 / clarification 0.4878 / p95 56.269 s; both `quality_thresholds_met=false`, `a1_acceptance_status=fail`, fails D-09 gates and 85-90% target; no active Kaggle runs remain). See the dedicated section above
  and [`docs/p6-dataset-and-evaluation.md`](docs/p6-dataset-and-evaluation.md)
  §4.6;
- LoRA/QLoRA only: no full fine-tuning and no training from scratch; 7B+
  training/inference requires a separate explicit owner decision;
- a deterministic DSL emitter remains the reliable production path, with
  model-authored DSL evaluated behind the same validation gates.

Quality thresholds are not lowered to fit local or cloud hardware. Historical P0
spike results and the local-only recommendation are in
[`docs/model-spike.md`](docs/model-spike.md). Current approved policy is
local-first plus optional cloud-assisted synthetic/curriculum training/eval
sweeps (D-20/D-21). P6 remains in progress; human data/A1 acceptance and
DR-01..DR-10 domain review are **Deferred (future scope)** per D-22 (owner,
2026-12-24) and are not current-phase blockers. A1 acceptance is not claimed or
passed; human data remains 0/300–600 reviewed and 0/150–300 held-out and is
never fabricated or uploaded; textile claims remain provisional.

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
