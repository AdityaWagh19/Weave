# WEAVE — Future Plans (Post-R1)

This document records capabilities that are deliberately outside R1 or deferred.
It exists to prevent scope creep into the MVP and to preserve the SRS's
`Future`/`Should` intent. The capabilities listed below are not R1 acceptance
obligations. Owner-deferred future-scope items include human-reviewed seeds
(300–600), human-authored held-out prompts (150–300), A1 acceptance evidence and
DR-01..DR-10 textile domain review (D-22, 2026-12-24; not current-phase blockers;
A1 acceptance not claimed/passed; human data never fabricated/uploaded).

> **Scope update (2026-12-21):** the creative weaving layer (D-18/D-19) is now
> implemented and tested (commit `a53bf53`) in-scope work, not deferred post-R1
> work. **D-20** (confirmed 2026-12-21) approves optional cloud-assisted
> LoRA/QLoRA training and synthetic-only evaluation sweeps via Google Colab
> CLI / cloud GPU for synthetic/curriculum data only, with local-only
> default/fallback and guardrails against uploading human-authored held-out
> prompts, human-reviewed seeds, private/user data or secrets; Colab
> tooling/runbook/configs and dry-run verification are delivered, and real
> Colab T4 v1 smoke/v2 triage runs have been executed; the full 1.5B training
> (`fd3e838`) and evaluation (`6adc4a0`) completed but failed quality gates
> (`exact_match` 0.3882 and `latency_p95` 61.875 s on synthetic independent
> diagnostics; validation passed all quality checks except latency p95
> 39.137 s; synthetic diagnostics only), 3B fallback training started
> 2026-12-24 and was cleanly paused at the synced step-200 checkpoint
> (preserved; resumable; no 3B result yet; paused pending owner stop/go, no
> owner decision made now) to free the T4 for the owner-directed
> Groq/Gemini front-end diagnostic experiment (optional host-side query
> normalizer before the 1.5B SLM, not UI; synthetic diagnostic only, not
> acceptance evidence; two 60-case smokes done; full 1080-case Gemini
> normalization artifact completed; Kaggle 2x T4 smoke passed; full Kaggle
> Gemini evaluation completed: final validation schema 0.8919 / exact 0.8108 /
> E2E 0.8799 / creative 246/293 / unsupported 0/27 / clarification 0.9070 /
> emitter 1.0 / p95 49.577 s; final independent schema 0.9145 / exact 0.5411 /
> E2E 0.8487 / creative 427/680 / unsupported 0/28 / clarification 0.4878 /
> emitter 1.0 / p95 58.48 s; both `quality_thresholds_met=false`,
> `a1_acceptance_status=fail`, failing D-09 gates and 85-90% target;
> **Official hybrid evaluation COMPLETED** (`adityawagh1904/weave-p6-hybrid-frontend-eval`, elapsed 16468.98 s / ~4h35m, 2x Tesla T4, both validation 400 and independent 680 jobs rc=0; reports/provenance recorded): final validation schema 0.9189 / exact 0.8468 / E2E 0.9129 / creative 248/293 / clarification 0.95 / p95 48.465 s; final independent schema 0.9145 / exact 0.5411 / E2E 0.8487 / creative 427/680 / clarification 0.4878 / p95 56.269 s; both `quality_thresholds_met=false`, `a1_acceptance_status=fail` (fails D-09 gates and 85-90% target; hybrid validation below baseline, independent accuracy identical to full Gemini; no active Kaggle runs remain)). The dated **D-20 amendment (owner, 2026-12-24)**
> adds Kaggle Notebooks T4 x2 (approx. 30 GPU-h/week, 12h sessions) for long
> synthetic-only runs alongside existing Colab tooling/fallback under the same
> guardrails (never upload human-authored held-out prompts, human-reviewed
> seeds, private/user data, secrets, API keys or Kaggle/OAuth tokens; Kaggle
> credentials/API keys stay outside the repo; datasets/kernels private with
> manifest/hash verification; LoRA/QLoRA only; local inference first-class;
> deterministic core offline; D-09 thresholds unchanged; 7B+ separate owner
> decision). **D-21** (confirmed
> 2026-12-21; data/tooling/local smoke, real Colab v1 smoke/v2 triage and full
> 1.5B training/evaluation complete; 3B training paused at synced step-200
> checkpoint, resumable) delivered the creative synthetic dataset `p6-creative-v2` (17,355
> records), the independent assistant-authored creative diagnostic set
> `p6-creative-independent-v1` (680 prompts, not human acceptance-eligible),
> consistent Qwen2.5-Instruct 0.5B/1.5B/3B smoke/full configs, and a local
> 100-step pipeline smoke on `p6-creative-v1` (underfit, not quality evidence).
> Both 0.5B/1.5B triage runs fail the T4 latency gate and the full 1.5B run
> also failed exact_match; all are synthetic diagnostics only. Human data
> budgets (0/300–600, 0/150–300) remain unchanged and never fabricated or
> uploaded, but the owner deferred human data/A1 acceptance evidence and
> DR-01..DR-10 domain review to future scope out of current-phase gating
> (D-22, 2026-12-24; A1 acceptance not claimed/passed). D-09 thresholds, local
> inference first-class and the deterministic offline core remain unchanged.
> Full local suite passes (893 passed, 2026-12-24); Ruff, strict mypy (80 source
> files) and docs checks are clean. `apps/web` was not changed in this update
> and no new pnpm build is claimed.
> Everything below remains deferred or out of scope unless separately re-scoped.

## 1. Deferred from R1

| Capability | SRS status | Why deferred | Prerequisites |
|---|---|---|---|
| Double cloth / multi-layer structures | Future | Requires a richer multi-layer representation, not a single binary interlacement matrix. | Layer model, yarn-system expansion, draft/simulator redesign. |
| General Jacquard compilation | Excluded | R1 targets shaft-based dobby only. | Per-end lift representation, hook/needle model, new draft/simulator backend. |
| Physical loom control / machine protocols | Excluded | R1 is software-only simulation. | Hardware abstraction, safety/interlock design, vendor protocol verification. |
| Industrial machine file export | Future | Exact loom formats/semantics are unverified. | Verified format specification and domain review. |
| High-fidelity cloth physics/FEA | Excluded | R1 uses logical topologies and simplified visualization. | Yarn mechanics, collision/friction, calibrated material data. |
| Universal weave support | Excluded | R1 is a bounded registry; correctness over breadth. | Extensible structure registry and domain validation. |
| Production/safety certification | Excluded | R1 is an engineering prototype. | Compliance/audit process. |
| Corrected-pattern search (correction engine) | Should; deferred | Deferred from R1 by explicit owner waiver (D-15/Q-18); not an A1–A8 gate. | Stable validator, hard/soft constraint model, search bounds. |
| CSV matrix/draft export | Should | Useful but not required for the core gates. | Stable export schema. |
| PDF summary report | Should | Presentation/reporting, not core correctness. | HTML/PDF renderer and accepted report schema. |
| Broken twill | Should | Transformation continuity needs verification. | Twill/transform golden corpus. |
| Interactive matrix/draft editing (beyond inspection + manual DSL/spec input) | Post-R1 | §20.1 says "editor" but §12.1/Appendix A specify inspection only; R1 is inspect/view (D-12/Q-17). The creative DesignPreview/SVG backend (D-19) is separate and in scope; editing is not. | Explicit editing requirements, commands, undo/revision model, API surface. |
| Higher-fidelity 3D garment/product visualization and integrated creative product rendering | Post-R1 | Current creative preview (`DesignPreview` + SVG, D-19) deterministically renders motif/colour/placement on fabric/panel/garment context; photorealistic/3D garment rendering is outside current scope. | Frontend design, 3D asset/rendering pipeline, garment geometry requirements. |
| Multi-user accounts/authorization | Deferred | R1 is single-user local/trusted-network (D-14). | Auth provider, project/artifact authorization, audit. |
| Semantic/DSL migration tooling | Future | R1 only needs version identification and rejection. | Versioned grammar/IR migration framework. |
| Multi-layer yarn systems/materials | Future | R1 has one warp and one weft system. | Domain model extension. |

## 2. Likely post-R1 sequence

1. **R1 stabilization** — close acceptance gaps, expand golden corpus, resolve
   domain conventions, performance/security hardening.
2. **Correction engine** — bounded, explainable candidate search using the stable
   validator; never relax hard constraints.
3. **More structures** — broken twill, additional satin/sateen moves, documented
   derivatives, once the registry/golden process is proven.
4. **Richer representation** — multi-layer/double cloth, multiple yarn systems.
5. **Loom backends** — additional dobby profiles/mechanisms, then verified machine
   export formats.
6. **Jacquard research** — per-end control, different draft/simulator semantics;
   not an incremental extension of the shaft model.
7. **Visualization** — optional closer-to-physical yarn geometry, better LOD,
   larger previews and 3D garment/product rendering; still clearly non-physical
   unless mechanics are added. The deterministic higher-level creative
   `DesignPreview` + SVG and motif/colour/placement context are part of the
   implemented creative weaving layer (D-19), not deferred work.
8. **Operational maturity** — auth/multi-user, self-hosted inference, observability,
   backup/retention policies, deployment automation.

## 3. Extension principles

- New structure families enter through the generator registry with parameter
  schema, golden matrix, float/draft expectations and domain review (DR-01..DR-10
  review is Deferred (future scope) per D-22; claims remain provisional).
- New validators use stable rule IDs and remain independently testable.
- New loom backends implement the draft/simulator interface; they must not leak
  into the DSL or pattern engine.
- New model providers remain behind the inference adapter; the compiler stays
  model-independent.
- New artifact fields/schemas require versioning and canonical-hash impact review.
- Creative extensions enter through optional, additive, omission-when-absent
  DesignSpec fields, DSL declarations and IR `creative` sections so non-creative
  canonical bytes/hashes and P6 v9/v10 fixtures/evidence are preserved (D-18).
- Creative lowering, preview and workflow logic live in `weave-design` and reuse
  the existing `PatternArtifact` → validation → draft → simulation pipeline;
  unrealizable creative intent is reported as structured capability limitations,
  never silently simplified or hidden (D-19).
- Keep the two presentation layers distinct: pipeline-driven loom simulation
  (2D/3D loom views) and the higher-level creative design preview.
- Do not add a future capability to an R1 phase to "save time"; isolate it behind
  an interface and defer the behavior.

## 4. Explicit non-goals beyond R1 (unless re-scoped)

- Claiming physical accuracy or production certification.
- General-purpose CAD or image-to-weave conversion.
- Training a large language model from scratch.
- Real-time hardware control without a dedicated safety/verification program.
- Unbounded pattern synthesis or formal proof of all textile properties.
- Hosted inference at request time without a separate owner decision (local
  inference remains first-class); 7B+ training/inference without separate
  explicit owner approval.

## 5. Decision triggers

Revisit this list when:

- R1 acceptance gates A1–A8/G9/G10 are met. Human data/A1 acceptance evidence
  and DR-01..DR-10 domain review are Deferred (future scope) per D-22 and not
  current-phase blockers; A1 acceptance is not claimed/passed, and when resumed
  it requires genuine human-authored held-out and human-reviewed data, not
  synthetic/diagnostic data;
- the domain reviewer approves a broader structure registry;
- a concrete loom/machine format is verified;
- users require multi-user deployment;
- correction/export demand justifies the additional surface;
- the owner makes an explicit decision on any 7B+ training/inference (D-20
  requires a separate explicit owner decision) or on hosted inference at request
  time (local inference remains first-class; cloud compute is training and
  synthetic-only evaluation sweeps under D-20).

Until then, future work stays out of `plans/phase-*.md` implementation scope.

## 6. Cloud-assisted training policy (confirmed, D-20; amended 2026-12-24; not a post-R1 deferral)

> **STATUS: CONFIRMED OPTIONAL POLICY (D-20, project owner, 2026-12-21;
> provider amendment 2026-12-24).**
> Local-only training remains the default/fallback. Optional cloud-assisted
> LoRA/QLoRA training and synthetic-only evaluation sweeps are approved for
> synthetic/curriculum data only, with the guardrails below. The 2026-12-24
> amendment adds Kaggle Notebooks T4 x2 (approx. 30 GPU-h/week, 12h sessions)
> for long synthetic-only runs alongside existing Google Colab tooling/fallback
> under the same guardrails (never upload human-authored held-out prompts,
> human-reviewed seeds, private/user data, secrets, API keys or Kaggle/OAuth
> tokens; Kaggle credentials/API keys stay outside the repo; datasets/kernels
> stay private with manifest/hash verification; LoRA/QLoRA only; local inference
> first-class; deterministic core offline; D-09 thresholds unchanged; 7B+
> separate owner decision). Modal and Azure remain not approved. This is active
> training policy, not deferred post-R1 work, and does not affect request-time
> architecture.

- **Allowed:** optional cloud-assisted LoRA/QLoRA training and synthetic-only
  evaluation sweeps using Google Colab CLI (Linux/macOS, native Windows via the
  isolated CLI, or WSL2/Linux runner; existing tooling/fallback) on cloud GPUs
  such as T4/L4/A100/H100 (current Colab account permits T4 only) and, per the
  2026-12-24 amendment, Kaggle Notebooks T4 x2 (approx. 30 GPU-h/week, 12h
  sessions) for long synthetic-only runs, for synthetic/curriculum
  datasets only (including the delivered D-21 `p6-creative-v2`/independent
  creative diagnostics work; real Colab T4 v1 smokes, 0.5B/1.5B v2 triage and
  full 1.5B training/evaluation complete; full 1.5B failed exact_match and
  latency_p95 on synthetic diagnostics; 3B training paused at synced step-200
  checkpoint, resumable, 2026-12-24 (pending owner stop/go; no owner decision
  made now); Groq/Gemini front-end diagnostic full Kaggle Gemini evaluation
  completed (final validation schema 0.8919 / exact 0.8108 / E2E 0.8799 /
  creative 246/293 / unsupported 0/27 / clarification 0.9070 / emitter 1.0 /
  p95 49.577 s; final independent schema 0.9145 / exact 0.5411 / E2E 0.8487 /
  creative 427/680 / unsupported 0/28 / clarification 0.4878 / emitter 1.0 /
  p95 58.48 s; both `quality_thresholds_met=false` / `a1_acceptance_status=fail`,
  failing D-09 gates and 85-90% target), **Official hybrid evaluation COMPLETED** (`adityawagh1904/weave-p6-hybrid-frontend-eval`, elapsed 16468.98 s / ~4h35m, 2x Tesla T4, both validation 400 and independent 680 jobs rc=0; reports/provenance recorded): final validation schema 0.9189 / exact 0.8468 / E2E 0.9129 / creative 248/293 / clarification 0.95 / p95 48.465 s; final independent schema 0.9145 / exact 0.5411 / E2E 0.8487 / creative 427/680 / clarification 0.4878 / p95 56.269 s; both `quality_thresholds_met=false`, `a1_acceptance_status=fail` (fails D-09 gates and 85-90% target; hybrid validation below baseline, independent accuracy identical to full Gemini; no active Kaggle runs remain);
  synthetic diagnostic only).
- **Never upload:** human-authored held-out prompts, human-reviewed seeds,
  private/user data, secrets, credentials, API keys or Kaggle/OAuth tokens.
  Human-authored held-out evaluation
  stays local/controlled; human-reviewed seeds remain 0/300–600 and
  human-authored held-out prompts remain 0/150–300, and neither may ever be
  fabricated. The owner deferred those human-data/A1 acceptance-evidence items
  and DR-01..DR-10 domain review to future scope (D-22, 2026-12-24; not
  current-phase blockers; A1 acceptance not claimed/passed). Local-only remains
  the default/fallback.
- **Local inference and containment:** local inference remains first-class with
  no hosted inference dependency at request time; the deterministic core/stages
  remain fully offline and do not import ML libraries. Cloud compute is training
  and synthetic-only evaluation sweeps only; hosted runtime inference would
  require a separate owner decision.
- **Provenance/safety:** pin dependencies/configs, use hashed dataset bundles,
  verify manifests/hashes, enforce synthetic provenance, download and verify
  adapters/results locally, and apply retention/cost/session cleanup. No
  threshold weakening.
- **LoRA/QLoRA only:** full fine-tuning and training from scratch are
  prohibited. 7B+ training/inference requires a separate explicit owner
  decision. The deterministic DSL emitter remains the guaranteed path.
- **Model/data strategy (D-21; data/tooling/local smoke, real Colab v1
  smoke/v2 triage and full 1.5B training/evaluation complete; full 1.5B failed
  exact_match and latency_p95 on synthetic diagnostics; 3B training paused at
  synced step-200 checkpoint, resumable (pending owner stop/go; no owner
  decision made now); Groq/Gemini front-end diagnostic full Kaggle Gemini
  evaluation completed (final validation schema 0.8919 / exact 0.8108 / E2E
  0.8799 / creative 246/293 / unsupported 0/27 / clarification 0.9070 / emitter
  1.0 / p95 49.577 s; final independent schema 0.9145 / exact 0.5411 / E2E
  0.8487 / creative 427/680 / unsupported 0/28 / clarification 0.4878 / emitter
  1.0 / p95 58.48 s; both `quality_thresholds_met=false` /
  `a1_acceptance_status=fail`), **Official hybrid evaluation COMPLETED** (`adityawagh1904/weave-p6-hybrid-frontend-eval`, elapsed 16468.98 s / ~4h35m, 2x Tesla T4, both validation 400 and independent 680 jobs rc=0; reports/provenance recorded): final validation schema 0.9189 / exact 0.8468 / E2E 0.9129 / creative 248/293 / clarification 0.95 / p95 48.465 s; final independent schema 0.9145 / exact 0.5411 / E2E 0.8487 / creative 427/680 / clarification 0.4878 / p95 56.269 s; both `quality_thresholds_met=false`, `a1_acceptance_status=fail` (fails D-09 gates and 85-90% target; hybrid validation below baseline, independent accuracy identical to full Gemini; no active Kaggle runs remain); synthetic
  diagnostic only):** consistent `Qwen2.5-Instruct` 0.5B/1.5B/3B ladder with
  the same tokenizer/prompt/target/data split/eval/LoRA recipe. Delivered:
  `p6-creative-v2` (17,355 synthetic records: 15,587 train / 1,768 validation,
  2,890 groups, 0 shared; 12,099 creative/69.71% + 5,256 legacy; manifest
  `ml/data_generation/manifests/p6-creative-v2.manifest.json`, file SHA-256
  `2114375ffbfb4a216b823a6c867ee72639440a08f9088e4f236869dca0f68b6f`, dataset
  hash `8d76df1a115a37bec33ca7992a22188aaa64a1f14032325a40c4894c18501567`);
  independent creative diagnostics `p6-creative-independent-v1` (680
  assistant-authored prompts / 170 disjoint groups, zero overlap with v2,
  not human acceptance-eligible; manifest
  `ml/data_generation/manifests/p6-creative-independent-v1.manifest.json`, file
  SHA-256 `b006be586fe4b3454d9cab938ad817aae4f48373b7fbf47ffa78b0ba80e05177`);
  Colab runbook/tooling/configs (`ml/training/COLAB_TRAINING.md`,
  `ml/training/colab_train.py`, `ml/training/configs/p6-creative-*`) with
  synthetic-only guard, bundle/hash verification and dry-run verified safety
  counts 15,587/1,768/680, plus Kaggle batch evaluation template
  `ml/training/kaggle_eval_kernel_template.py`; and a local 100-step smoke on `p6-creative-v1`
  (3,959 records; Qwen2.5-0.5B FP16 LoRA, GTX 1650, peak VRAM 2.715 GB,
  667.8 s, val_loss 0.9148 -> 0.3621; 30-case slice schema 0.8571, exact
  supported 0.3929, E2E 0.6071, creative exact 0/7, latency mean 4.29 s/p95
  8.66 s — clearly underfit pipeline smoke, **not** quality/A1 evidence).
  Smoke/full configs share recipe (smoke: 100 steps, 20+20 eval on v1; full:
  max_steps 2000/one epoch, grad_accum 8, evaluation every 100 steps, save
  every 200, validation_limit 400, independent_eval_limit 680 for the winner on
  v2 with evaluation `p6-creative-independent-v1`; `precision=auto` FP16 on
  Turing/T4, BF16 only compute capability >=8). Local 100-step pipeline smoke,
  real Colab T4 v1 smokes and clean 0.5B/1.5B v2 triage diagnostics completed
  (1.5B selected winner on quality; both fail T4 latency p95 gate; synthetic
  diagnostics only); full 1.5B training (`fd3e838`: best step 900 val_loss
  0.002287, early stop at step 1200, exact resume from step 1000 after session
  loss, train_seconds 6685.8, non_finite_steps 0) and evaluation (`6adc4a0`:
  validation 400 cases schema 0.991 / exact 0.9369 / E2E 0.991 / creative
  276/293 / latency p95 39.137 s, all quality checks except latency PASS;
  independent 680 cases schema 0.9605 / exact 0.3882 / E2E 0.9589 / creative
  276/680 / latency p95 61.875 s, failed exact_match and latency_p95; 0
  unsupported hallucinations and deterministic emitter 1.0 in both; synthetic
  diagnostics only, `acceptance_eligible_human_heldout=false`,
  `a1_acceptance_status=fail`). Both 0.5B and 1.5B fail the quality gates, so 3B
  fallback training started 2026-12-24, was cleanly paused at the synced step-200
  checkpoint (preserved; resumable; no 3B result yet; pending owner stop/go, no
  owner decision made now) to free the T4 for the
  owner-directed Groq/Gemini front-end diagnostic experiment, which has
  completed the full Kaggle Gemini evaluation (final validation schema 0.8919 /
  exact 0.8108 / E2E 0.8799 / creative 246/293 / unsupported 0/27 /
  clarification 0.9070 / emitter 1.0 / p95 49.577 s; final independent schema
  0.9145 / exact 0.5411 / E2E 0.8487 / creative 427/680 / unsupported 0/28 /
  clarification 0.4878 / emitter 1.0 / p95 58.48 s; both
  `quality_thresholds_met=false`, `a1_acceptance_status=fail`, failing D-09
  gates and 85-90% target), with the **official hybrid evaluation COMPLETED** (`adityawagh1904/weave-p6-hybrid-frontend-eval`, elapsed 16468.98 s / ~4h35m, 2x Tesla T4, both validation 400 and independent 680 jobs rc=0; reports/provenance recorded): final validation schema 0.9189 / exact 0.8468 / E2E 0.9129 / creative 248/293 / clarification 0.95 / p95 48.465 s; final independent schema 0.9145 / exact 0.5411 / E2E 0.8487 / creative 427/680 / clarification 0.4878 / p95 56.269 s; both `quality_thresholds_met=false`, `a1_acceptance_status=fail` (fails D-09 gates and 85-90% target; hybrid validation below baseline, independent accuracy identical to full Gemini; no active Kaggle runs remain); synthetic diagnostic
  only, not acceptance evidence). Select the smallest passing D-09 + creative diagnostics with acceptable local
  serving/latency; D-09 thresholds and human-data budgets (0/300–600, 0/150–300) are unchanged, while
  human data/A1 acceptance evidence and DR-01..DR-10 domain review are Deferred
  (future scope) per D-22 (not current-phase blockers; A1 acceptance not
  claimed/passed; never fabricated or uploaded). Historical `p6-synthetic-v9` (3,647 records) and
  `p6-creative-v1` are preserved. Tooling milestones `2d984eb` (chunked resume
  upload), `2039ddd` (chunked adapter upload for eval), `15128f9` (eval sync
  Windows lock resilience) committed; full local suite passes (893 passed, 2026-12-24); Ruff, strict mypy (80 source files) and docs checks are clean.
  See `environment-and-training-profile.md` and
  D-20/D-21 for details.
