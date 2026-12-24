# P6 — Model card (local v10 Qwen2.5-0.5B-Instruct + LoRA; D-21 v2 1.5B full results, paused 3B and Groq/Gemini front-end diagnostic)

Status: **Historical local v10 adapter:** trained locally (v10); passes all
D-09 gates on the assistant-authored independent diagnostic v1 set. Human
evidence/A1 acceptance and DR-01..DR-10 domain review are **Deferred (future
scope)** per owner decision D-22 (2026-12-24), not active current-phase blockers;
A1 acceptance is not claimed or passed (human data remains 0/300–600 reviewed
and 0/150–300 held-out, never fabricated or uploaded). D-21 delivered creative
datasets (`p6-creative-v2` 17,355 records;
`p6-creative-independent-v1` 680 prompts), Colab tooling/runbook/configs, a
separate local 100-step creative pipeline smoke on `p6-creative-v1` (underfit;
not model-quality/A1 evidence), real Colab T4 v1 smokes and clean 0.5B/1.5B v2
triage diagnostics. 1.5B was selected as triage winner on quality; its full
`p6-creative-v2` training (`fd3e838`) and evaluation (`6adc4a0`) completed as
synthetic diagnostics only (`acceptance_eligible_human_heldout=false`,
`a1_acceptance_status=fail`): validation passed quality checks except
`latency_p95` (39.137 s > 15 s), while independent evaluation failed
`exact_match` (0.3882) and `latency_p95` (61.875 s). Both 0.5B and 1.5B fail the
quality gates, so 3B fallback training started on 2026-12-24 and was then
cleanly paused at the synced step-200 checkpoint
(`ml/out/colab/p6-creative-qwen3b-qlora-v2/synced/checkpoints/step-200`,
preserved; resumable; no 3B result yet; paused pending owner stop/go, no owner
decision made now) to free the T4 for the owner-directed
Groq/Gemini front-end diagnostic experiment (synthetic diagnostic only, not
acceptance evidence). Two 60-case Groq smokes are recorded; the full 1080-case
Gemini normalization artifact completed (`gemini-3.5-flash-lite`, prompt version
`weave-groq-query-normalizer-1.0`, 1080 records: 608 passthrough / 364 ok / 108
fallback / 0 errors, SHA-256
`fb7c5380af94aac3b16fc6b8753d15e93b8be36a7d170f50ff9f7616748bb5bd`); the Kaggle
2x T4 smoke kernel passed; the full Kaggle Gemini kernel
`adityawagh1904/weave-p6-gemini-eval-full` COMPLETED successfully (~4h46m, 2x
T4, both validation 400 and independent 680 jobs rc=0): final validation schema
0.8919 / exact 0.8108 / E2E 0.8799 / creative 246/293 / unsupported 0/27 /
clarification 0.9070 / emitter 1.0 / p95 49.577 s; final independent schema
0.9145 / exact 0.5411 / E2E 0.8487 / creative 427/680 / unsupported 0/28 /
clarification 0.4878 / emitter 1.0 / p95 58.48 s; both
`quality_thresholds_met=false`, `a1_acceptance_status=fail`, failing D-09 gates
and the owner's 85-90% target. The deterministic hybrid-router artifact is prepared (1080 records: 291
normalized / 789 baseline routes; 0 prompt differences on independent cases);
the official hybrid Kaggle kernel `adityawagh1904/weave-p6-hybrid-frontend-eval`
**COMPLETED successfully** (~4h35m, 2x Tesla T4, both jobs rc=0; reports and
provenance recorded): final validation schema 0.9189 / exact 0.8468 / E2E 0.9129
/ creative 248/293 / clarification 0.95 / p95 48.465 s; final independent schema
0.9145 / exact 0.5411 / E2E 0.8487 / creative 427/680 / clarification 0.4878 /
p95 56.269 s; both `quality_thresholds_met=false`, `a1_acceptance_status=fail`
(fails D-09 gates and below baseline on validation; independent accuracy equal to
full Gemini; see §8). Adapter weights stay local under ignored `ml/out/`;
only configs, metrics and this card are committed. The deterministic DesignSpec
baseline/emitter/compiler remains the guaranteed production path (D-07).

Last updated: 2026-12-24.

## 1. Base model and license

| Item | Value |
|---|---|
| Base model | `Qwen/Qwen2.5-0.5B-Instruct` |
| License | Apache-2.0 |
| Selection rule | D-08: benchmark candidates and select the smallest meeting D-09 on held-out data. P0 spike and D-17 memory evidence select 0.5B as the local candidate; 1.5B QLoRA had no 4 GB VRAM margin (4.275 GB peak / 4.767 GB reserved, ~26.8 s/step), and local 1.5B/SmolLM2-1.7B smoke loads crashed on the 8 GB RAM machine (`Windows fatal exception: access violation`). No candidate has been evaluated on human-authored held-out data yet; that evaluation/A1 acceptance evidence is Deferred (future scope) per D-22 (owner, 2026-12-24; not a current-phase blocker, A1 acceptance not claimed/passed). |
| Inference deployment | Local Hugging Face Transformers/PEFT behind `ml/inference/local_hf_adapter.py`; `local_files_only=true`, greedy decoding, no hosted API. |
| Model-authored DSL | Disabled by default (D-07 deterministic emitter authoritative); optional path stays gated by parser/semantic/compiler checks. |

## 2. Adapter and training configuration

| Item | Value |
|---|---|
| Run ID | `p6-qwen05b-lora-v10` (continuation from local `ml/out/p6-qwen05b-lora-v9`; v9 config/report retained for lineage) |
| Config | `ml/training/configs/p6-qwen05b-lora-v10.json` |
| Trainer | `ml/training/train_lora.py` |
| Method | LoRA only (no full fine-tune, no from-scratch, no cloud); FP16 base, FP32 adapter, `GradScaler`, gradient checkpointing disabled for the 256-token continuation runs |
| LoRA | r=16, alpha=32, dropout=0.05, target modules q/k/v/o/gate/up/down projections; 8,798,208 trainable parameters (1.75% of 502,830,976) |
| Optimization | AdamW, lr 5e-5, cosine schedule with 8 warmup steps, weight decay 0.01, grad clip 1.0, batch 1 x grad-accum 4, seq_len 256, seed 20261220 |
| Steps / curriculum | 309 optimizer steps = 1,236 example draws over the deterministic 1,234-record v10 curriculum (780 `ok` / 260 `unsupported` / 194 `clarify`; all 454 training negatives plus stratified positives; ~85 tokens/example average), drawn from `p6-synthetic-v9` train split only |
| Hardware | NVIDIA GeForce GTX 1650 4 GB VRAM, 8 GB RAM, Windows 11, Python 3.12.1, torch 2.4.1+cu121, transformers 4.40.2, PEFT 0.10.0, accelerate 0.29.3 |
| Measured training | 105,215 tokens / 1,147.05 s (91.73 tokens/s, 0.2694 steps/s); load 4.98 s; peak allocated VRAM 2.187 GB; reserved 3.670 GB via PyTorch/Windows allocator accounting (no OOM); process RSS 0.320 GB; 0 non-finite steps/parameters; final loss 0.0001 |
| Artifacts | Local adapter `ml/out/p6-qwen05b-lora-v10` (~35.2 MB adapter weights; gitignored); summary `ml/training/results/p6-qwen05b-lora-v10.json` committed; checkpoints at steps 40, 80, 120, 160, 200, 240 and 280 local-only (directory total 281.9 MB) |
| Cloud compute | None for this local v10 adapter (historical D-17/Q-19); D-20 now permits optional synthetic-only cloud-assisted runs for the D-21 ladder |

Checkpoint selection used validation metrics, not loss alone, from the frozen
harness on a 36-case selection subset (`datasets/raw/p6-synthetic-v9/
selection-subset.jsonl`, manifest
`ml/data_generation/manifests/p6-selection-subset-v9.manifest.json`):

- v9 final passed all D-09 gates on the selection subset (schema 0.9583, exact
  supported 0.9167, exact all 0.7222, E2E 0.9167, clarification precision/recall
  1.0/1.0, unsupported hallucinations 0, latency p95 7.397 s; report
  `ml/evaluation/results/checkpoint-v9-final-selection.json`).
- v10 final missed the exact-supported gate there (schema 0.9583, exact
  supported 0.7917, exact all 0.6111, E2E 0.9167, clarification 1.0/1.0,
  hallucinations 0, latency p95 7.527 s; report
  `ml/evaluation/results/checkpoint-v10-final-selection.json`) due to satin
  weft-face and twill regressions on that small subset, while improving the
  independent diagnostic exact-all/clarification/latency metrics. Both results
  are non-human diagnostic evidence; the trade-off is reported transparently and
  neither satisfies A1.

## 3. Dataset and reproducibility

- Dataset: `p6-synthetic-v9` (manifest
  `ml/data_generation/manifests/p6-synthetic-v9.manifest.json`), 3,647 prompts
  (train 3,196 / validation 451), 265 grouped specs, zero group leakage, 1,060
  training-stream records; dataset hash
  `7c3354eff4f2a029d7a5e6f0c70812ab50aefbb8d7b0b851322a8f472631b80d`.
- Curriculum: `ml/data_generation/build_curriculum.py` ->
  `ml/data_generation/manifests/p6-curriculum-v10.manifest.json` (1,234 records,
  canonical file hash `a5bc011a82de722b152fa8f1949f14835b462eab9f07b4abd3403351d9314dd5`).
- Grammar/DesignSpec versions: grammar `1.0`, DesignSpec schema `1.0`,
  vocabulary `d11-r1-1.0`, prompt template `p6-designspec-extract-1.5`.
- Provenance: synthetic generator `ml/data_generation/generate_dataset.py`
  v9.0.0, seed `20261219`; raw dataset under gitignored
  `datasets/raw/p6-synthetic-v9/`.
- Training never touches the validation split, the human data (none supplied),
  or the independent assistant-authored diagnostic set. `p6-qwen05b-lora-v10`
  is a local continuation adapter from the local gitignored v9 adapter; raw
  adapters/checkpoints stay local-only.

## 4. Evaluation results (diagnostic; not A1 acceptance)

Independent diagnostic set `p6-independent-eval-v1` (129 assistant-authored
prompts, 80 supported / 24 clarify / 25 unsupported), report
`ml/evaluation/results/model-independent-eval-v1.json`:

- Schema validity (supported): **0.975** (D-09 >= 0.95 PASS)
- Exact normalized spec match (supported): **0.9375** (>= 0.85 PASS); all cases
  0.9147
- Slot precision / recall / F1 (supported): 0.994 / 0.960 / 0.976
- End-to-end compile success (supported): **0.950** (>= 0.90 PASS);
  deterministic emitter compile rate 1.000 (PASS)
- Unsupported hallucinations accepted as supported: **0/25** (hard gate PASS)
- Clarification precision / recall: **0.923 / 1.000** (>= 0.80 PASS)
- End-to-end latency mean / p95: 2.944 s / **5.700 s** (p95 <= 8 s PASS,
  including bounded repair); model-call mean / p95: 2.791 s / 4.823 s;
  repairs 0/1: 123/6
- Gate: `quality_thresholds_met=true`,
  `a1_acceptance_status=diagnostic_only_not_human_heldout`,
  `acceptance_eligible_human_heldout=false`

Model error analysis: exact-all was 1.000 plain, 1.000 basket, 0.913 twill,
0.889 satin, 1.000 diamond, 0.875 herringbone, 0.947 ambiguous, 0.667 conflict,
0.880 unsupported; top mismatch fields: parameters 9, repeat 8, yarn_systems 6,
status 5, structure 3, variant 3, constraints 2. Residual failures include
twill constraint/colour schema invalidity, 8-end satin move-3 over-clarification,
herringbone yarn placement, clarification slot differences and unsupported-item
wording differences. The deterministic baseline is weaker on diagnostic exact
supported (0.675) and remains the deterministic fallback.

## 5. Known limitations and honest gate status

- **Human-authored held-out evidence is absent and Deferred (future scope).**
  Human-reviewed seeds (300–600) and human-authored held-out prompts (150–300)
  are **not present** (both 0 today); `acceptance_eligible_human_heldout=false`.
  The owner deferred these A1 acceptance-evidence items and DR-01..DR-10 domain
  review to future scope out of current-phase gating on 2026-12-24 (D-22); they
  are not current-phase blockers, A1 acceptance is not claimed/passed, and human
  data is never fabricated or uploaded. When resumed, use
  `ml/data_generation/HUMAN_DATA.md`; a 300-prompt review worksheet is ready
  locally under ignored `datasets/raw/p6-review-packet-v1/`.
- **Diagnostic vs acceptance:** the adapter passes all D-09 diagnostic gates on
  the assistant-authored set, but A1 cannot pass until the same frozen harness
  is run on a genuine human-authored held-out set without threshold changes;
  that work is owner-deferred to future scope.
- **Selection trade-off:** v9 passes the 36-case selection subset while v10
  passes the independent diagnostic with stronger exact-all/clarification and
  lower latency; residual satin/twill errors remain.
- The model output is always untrusted data behind schema/registry/compiler
  gates; unsupported requests were never accepted as supported in the recorded
  diagnostic run.
- This adapter was trained locally under the then-current D-17/Q-19 policy and
  involved no cloud/remote GPU, no full fine-tune, no training from scratch and
  no 7B model. D-20 (owner, 2026-12-21) now permits optional cloud-assisted
  LoRA/QLoRA training and synthetic-only evaluation sweeps for synthetic/curriculum
  data only (never human-authored held-out prompts, human-reviewed seeds,
  private/user data or secrets); local-only remains default/fallback and local
  inference remains first-class. Raw adapters/datasets stay gitignored.

## 6. D-21 creative pipeline smoke (separate from the v10 adapter)

The D-21 local smoke is a 100-step pipeline check on synthetic `p6-creative-v1`
with `Qwen/Qwen2.5-0.5B-Instruct` FP16 LoRA (r=16/alpha=32/dropout=0.05, seed
`20261221`, GTX 1650), **not** the v10 structure adapter and **not**
model-quality, D-09 or A1 evidence:

- Training (adapter under ignored `ml/out/p6-creative-qwen05b-lora-smoke-local/`):
  dtype float16, peak VRAM 2.715 GB, 8,798,208 trainable parameters (8.8M),
  train 667.8 s; validation loss step 25 0.9148 -> 50 0.5222 ->
  75 0.3920 -> 100 0.3621; final train loss 0.0317; selected best step 100.
- Diagnostic eval on a 30-case slice of `p6-creative-v1` validation (7 creative
  cases, 1 update; report `ml/out/smoke-eval-creative-v1-validation.json`,
  gitignored): schema 0.8571, exact supported 0.3929, E2E compile 0.6071,
  deterministic emitter 1.0, unsupported hallucinations 0/2, creative exact
  0/7, creative field presence 0%, latency mean 4.29 s / p95 8.66 s.
- Clearly underfit/under-covered (100 steps, tiny slice): it validates the
  creative training/eval pipeline and provenance only. Real Colab T4 v1 smokes
  and clean 0.5B/1.5B v2 triage diagnostics completed (800 steps, 100 validation
  cases, `max_new_tokens=384`, 180 s timeout, synthetic diagnostics only):
  clean 0.5B schema 0.9529 / exact 0.8471 / E2E 0.9412 / creative 55/67 /
  latency p95 20.308 s (failed exact_match + latency_p95); clean 1.5B schema
  0.9529 / exact 0.9176 / E2E 0.9529 / creative 61/67 / latency p95 33.48 s
  (failed latency_p95). Both had 0/3 unsupported hallucinations and
  deterministic emitter 1.0. 1.5B was selected as triage winner on quality; its
  full `p6-creative-v2` training (commit `fd3e838`; 15,587 train records,
  max_steps 2000 / max_epochs 1 = 1,949 steps/epoch, early stopping patience 2
  / min_delta 0.0, stopped early at step 1200, best step 900 val_loss 0.002287,
  resumed exactly from step 1000 after session loss, train_seconds 6685.8,
  non_finite_steps 0, selected adapter best with SHA-256
  `4428c0620e8fc4ad76c9de43101a6d23635f663702d4e0aaf6db81b01007cbc2`) and full
  evaluation (commit `6adc4a0`; synthetic diagnostics only,
  `acceptance_eligible_human_heldout=false`, `a1_acceptance_status=fail`) are
  recorded in §7. Both 0.5B and 1.5B fail the quality gates, so 3B fallback
  training started on 2026-12-24 and was cleanly paused at the synced step-200
  checkpoint (preserved; resumable; no 3B result yet; paused pending owner
  stop/go, no owner decision made now) to free the T4 for the
  Groq/Gemini front-end diagnostic experiment (synthetic diagnostic only, not
  acceptance evidence). The full 1080-case Gemini normalization artifact is
  complete; the Kaggle 2x T4 smoke passed; the full Kaggle Gemini kernel
  completed successfully with final validation schema 0.8919 / exact 0.8108 /
  E2E 0.8799 / creative 246/293 / unsupported 0/27 / clarification 0.9070 /
  emitter 1.0 / p95 49.577 s and final independent schema 0.9145 / exact 0.5411
  / E2E 0.8487 / creative 427/680 / unsupported 0/28 / clarification 0.4878 /
  emitter 1.0 / p95 58.48 s (both `quality_thresholds_met=false`,
  `a1_acceptance_status=fail`, failing D-09 gates and 85-90% target). The deterministic hybrid router is prepared; the official hybrid Kaggle
  kernel `adityawagh1904/weave-p6-hybrid-frontend-eval` **COMPLETED
  successfully** (~4h35m, 2x Tesla T4, both jobs rc=0; reports/provenance
  recorded) with final validation schema 0.9189 / exact 0.8468 / E2E 0.9129 /
  creative 248/293 / clarification 0.95 / p95 48.465 s and final independent
  schema 0.9145 / exact 0.5411 / E2E 0.8487 / creative 427/680 / clarification
  0.4878 / p95 56.269 s (both `quality_thresholds_met=false`,
  `a1_acceptance_status=fail`, failing D-09 gates and 85-90% target; hybrid
  independent accuracy identical to full Gemini; see §8). Human data remains 0/300–600 reviewed and
  0/150–300 held-out, A1 acceptance is not claimed/passed, DR-01..DR-10 domain
  review is unvalidated, and all three are Deferred (future scope) per D-22
  (not current-phase blockers); D-09 thresholds unchanged.

## 7. D-21 v2 full 1.5B run (synthetic diagnostics only; not A1 acceptance)

Training (`ml/training/results/p6-creative-qwen15b-qlora-v2.json` and
`.provenance.json`, commit `fd3e838`): `Qwen/Qwen2.5-1.5B-Instruct` 4-bit NF4
QLoRA on synthetic `p6-creative-v2` (15,587 train records); config max_steps
2000 / max_epochs 1 -> 1,949 steps/epoch; early stopping patience 2, min_delta
0.0; stopped early at step 1200; best step 900 with val_loss 0.002287; resumed
exactly from step 1000 after session loss; train_seconds 6685.8;
non_finite_steps 0; selected adapter = best (SHA-256
`4428c0620e8fc4ad76c9de43101a6d23635f663702d4e0aaf6db81b01007cbc2`).

Full evaluation (`ml/evaluation/results/p6-creative-qwen15b-qlora-v2-validation.json`,
`p6-creative-qwen15b-qlora-v2-independent-eval.json`; provenance
`ml/training/results/p6-creative-qwen15b-qlora-v2.eval.provenance.json`, commit
`6adc4a0`): synthetic diagnostics only,
`acceptance_eligible_human_heldout=false`, `a1_acceptance_status=fail`, D-09
thresholds unchanged.

| Evaluation | Cases (supported) | Schema | Exact supported (all) | E2E compile | Creative exact | Clarification P / R | Latency mean / p95 | Failed gates |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| Validation `p6-creative-v2` | 400 (333) | 0.991 | 0.9369 (0.885) | 0.991 | 276/293 | 1.0 / 0.975 | 19.196 s / 39.137 s | latency_p95 (> 15 s) |
| Independent `p6-creative-independent-v1` | 680 (608; 680 creative) | 0.9605 | 0.3882 (0.3691) | 0.9589 | 276/680 | 0.9318 / 0.9318 | 24.78 s / 61.875 s (model p95 57.822 s) | exact_match (< 0.85), latency_p95 (> 15 s) |

Both evaluations had 0 unsupported hallucinations and deterministic emitter 1.0
(333/333 validation; 608/608 independent). Validation passed all quality checks
(schema, exact, unsupported, clarification, E2E, deterministic emitter) except
`latency_p95`; `quality_thresholds_met=false` because the latency gate is
included. Independent evaluation failed `exact_match` and `latency_p95`;
`quality_thresholds_met=false`. Because both 0.5B and 1.5B fail the quality
gates, 3B fallback training was started on 2026-12-24 with
`ml/training/configs/p6-creative-qwen3b-qlora-v2.json` using the same shared
recipe and resumable Colab workflow; it was then cleanly paused at the synced
step-200 checkpoint
(`ml/out/colab/p6-creative-qwen3b-qlora-v2/synced/checkpoints/step-200`,
preserved) to free the T4 for the Groq/Gemini front-end diagnostic and is resumable (no
3B result yet). Tooling milestones `2d984eb` (chunked resume upload), `2039ddd`
(chunked adapter upload for eval) and `15128f9` (eval sync Windows lock
resilience) are committed; the full local suite passes (893 passed, 2026-12-24); Ruff, strict mypy (80 source files) and docs checks are clean.

## 8. Groq/Gemini front-end diagnostic (synthetic diagnostic only; not acceptance evidence)

Owner-directed optional host-side query normalizer before the 1.5B SLM (not a
UI layer; no threshold/acceptance changes). `ml/inference/groq_normalizer.py` is
a provider-configurable OpenAI-compatible normalizer with guardrails, fallback
and key-pool rotation; 5 Groq keys and 6 Gemini keys are stored outside the repo
(never committed, logged or uploaded). Optional evaluation plumbing:
`--frontend-prompts` and frontend metadata in `ml/evaluation/evaluate.py`,
`ml/training/colab_eval.py` and
`ml/training/colab/remote_eval_bootstrap_template.py`; optional `router_version`
recorded by `evaluate.py`; configs
`ml/training/configs/p6-creative-qwen15b-qlora-v2-groq-frontend.json` and
`p6-creative-qwen15b-qlora-v2-hybrid-frontend.json`; tests
`tests/language/test_groq_normalizer.py`,
`tests/language/test_hybrid_frontend.py` and
`tests/language/test_language_evaluation_harness.py`. Kaggle batch evaluation
template `ml/training/kaggle_eval_kernel_template.py` is delivered under the
dated D-20 amendment (Kaggle Notebooks T4 x2, owner, 2026-12-24); Colab
tooling/runbook remains existing tooling/fallback.

Recorded 60-case independent Groq smokes:

- First smoke (older prompt) was mixed: exact 30/60 vs baseline 27/60; schema/E2E
  40/54 vs baseline 50/54.
- Refined prompt + canonical guardrails reran the 60-case smoke with
  `gpt-oss-120b`: exact 39/60 vs baseline 27/60; supported exact 37/54 vs
  baseline 25/54; schema/E2E 50/54 (same as baseline); unsupported
  hallucinations 0; deterministic emitter 1.0. Its latency measurement included
  transient 429 waits (later fixed to measure API time and pass through
  structured/long prompts).
- Reports are committed under `ml/evaluation/results/`
  (`p6-creative-qwen15b-qlora-v2-groq-ind60-smoke-independent-eval.json` and
  `...-smoke-v2-independent-eval.json`), with provenance copies under
  `ml/training/results/`.

**Full 1080-case Gemini normalization artifact completed:** model
`gemini-3.5-flash-lite`, prompt version `weave-groq-query-normalizer-1.0`,
1080 records (608 passthrough / 364 ok / 108 fallback / 0 errors), SHA-256
`fb7c5380af94aac3b16fc6b8753d15e93b8be36a7d170f50ff9f7616748bb5bd`. Artifact
location (gitignored):
`ml/out/p6-creative-qwen15b-qlora-v2-groq-frontend/frontend_prompts_full_gemini_v1.json`.

**Kaggle smoke and completed full Gemini evaluation:** the Kaggle smoke kernel
passed on 2x T4 (both validation and independent jobs returned rc=0; torch
2.6.0+cu124; `cuda_available=true`; 2x Tesla T4; pinned requirements, model
cache and frontend SHA verified). Private assets dataset:
`adityawagh1904/weave-p6-15b-gemini-eval-assets`. The full Kaggle kernel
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

**Final Gemini validation (400 cases, 333 supported, 293 creative):** schema
validity supported 0.8919, exact match supported 0.8108, exact all 0.7575, E2E
compile 0.8799, creative exact 246/293, unsupported hallucinations 0/27,
clarification precision 0.9070 / recall 0.975, deterministic emitter 1.0,
latency mean 20.761 s / p95 49.577 s (model p95 39.886 s), repair attempts
0:356 / 1:44, status errors 36 supported; frontend guardrail counts fallback 76 /
ok 176 / passthrough 148; `used_original_prompt_cases` 224;
`quality_thresholds_met=false`, `a1_acceptance_status=fail` (PASS
unsupported/clarification/emitter; FAIL schema/exact/E2E/latency).

**Final Gemini independent (680 cases, 608 supported, 680 creative):** schema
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
Versus the full 1.5B baseline independent report: exact supported 0.3882 ->
0.5411 (+0.1529), creative 276/680 -> 427/680 (+151), but schema 0.9605 ->
0.9145, E2E 0.9589 -> 0.8487, clarification precision 0.9318 -> 0.4878 and
latency p95 61.875 s -> 58.48 s. Full Gemini does **not** meet D-09 gates or the
owner's 85-90% target (independent exact 54.11%, clarification precision 48.78%).

**Deterministic hybrid router and official hybrid evaluation:**
`ml/inference/hybrid_frontend.py`
(`ROUTER_VERSION = weave-hybrid-router-1.0`) routes only guardrail-ok +
unstructured (not field list, <6 key=values, <=2000 chars) + creative-cue
prompts to normalized prompts; everything else keeps the original. Hybrid
artifact `frontend_prompts_full_hybrid_v1.json` has 1080 records (291 normalized
routes / 789 baseline routes); validation 400: 327 prompts identical to the
Gemini artifact and 73 `router_passthrough` cases revert to baseline; independent
680: 0 prompt differences (hybrid independent accuracy is identical to full
Gemini). Config
`ml/training/configs/p6-creative-qwen15b-qlora-v2-hybrid-frontend.json`; tests
`tests/language/test_hybrid_frontend.py`; `evaluate.py` records optional
`router_version`. Hybrid private Kaggle assets dataset
`adityawagh1904/weave-p6-15b-hybrid-eval-assets` was used.

The official hybrid kernel `adityawagh1904/weave-p6-hybrid-frontend-eval`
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
`4428c0620e8fc4ad76c9de43101a6d23635f663702d4e0aaf6db81b01007cbc2`. Provenance:
`ml/training/results/p6-creative-qwen15b-qlora-v2-hybrid-frontend.eval.provenance.json`;
reports:
`ml/evaluation/results/p6-creative-qwen15b-qlora-v2-hybrid-frontend-validation.json`
and `ml/evaluation/results/p6-creative-qwen15b-qlora-v2-hybrid-frontend-independent-eval.json`. The official reports replace the
earlier offline reconstruction (whose validation accuracy matched official hybrid
exactly) as the authoritative hybrid result.

**Final official hybrid validation (400 cases, 333 supported, 293 creative):**
schema validity supported 0.9189, exact match supported 0.8468, exact all
0.8000, E2E compile 0.9129, creative exact 248/293, slot P/R/F1
8041/8095/8825 -> precision 0.9933 / recall 0.9112 / F1 0.9505, unsupported
hallucinations 0/27, clarification precision 0.9500 / recall 0.9500,
deterministic emitter 1.0, latency mean 19.480 s / p95 48.465 s (model p95
38.850 s), repair attempts 0:368 / 1:32, status confusion clarify: clarify 38 /
error 2; ok: clarify 2 / error 27 / ok 304; unsupported: unsupported 27;
frontend guardrail counts fallback 76 / ok 103 / passthrough 148 / router
passthrough 73; `used_original_prompt_cases` 297;
`quality_thresholds_met=false`, `a1_acceptance_status=fail` (PASS
unsupported/clarification/E2E/emitter; FAIL schema 0.9189 < 0.95, exact 0.8468 <
0.85, latency p95 48.465 > 15).

**Final official hybrid independent (680 cases, 608 supported, 680 creative):**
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

**Comparison:** Hybrid validation improves over full Gemini (schema 0.8919 ->
0.9189, exact supported 0.8108 -> 0.8468, E2E 0.8799 -> 0.9129, creative
246/293 -> 248/293, clarification precision 0.9070 -> 0.9500) but remains below
the baseline validation report (schema 0.991, exact 0.9369, E2E 0.991, creative
276/293, clarification 1.0, p95 39.137 s). Hybrid independent equals full Gemini
accuracy (0 prompt differences; exact supported 0.5411 vs baseline 0.3882,
creative 427/680 vs 276/680, but schema 0.9145 vs 0.9605, E2E 0.8487 vs 0.9589,
clarification precision 0.4878 vs 0.9318, latency p95 56.269 s vs 61.875 s).
Neither full Gemini nor hybrid meets D-09 gates or the owner's 85-90% target.
No active Kaggle runs remain. Last observed GPU quota was 9.48 h used / 20.52 h
remaining (refresh 2026-12-26T00:00:00Z) at 2026-12-24 ~22:40 local.

This experiment is synthetic diagnostic only, does not meet D-09 gates or the
owner's 85-90% target, and must not be cited as acceptance evidence or used to
change D-09 thresholds. 3B remains paused at the synced step-200 checkpoint
pending owner stop/go (preserved; resumable; no owner decision made now; no 3B
result).
