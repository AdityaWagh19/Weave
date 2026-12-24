# WEAVE — Reference Environment and Training Capability Profile

Status: measured development environment plus the **local-first** training
envelope (D-17, 2026-12-15) as amended by **D-20** (project owner,
2026-12-21: optional cloud-assisted LoRA/QLoRA training and synthetic-only
evaluation sweeps for synthetic/curriculum data only, with local-only
default/fallback) and **D-21** (project owner, 2026-12-21: expanded creative
synthetic corpus `p6-creative-v2`, independent creative diagnostics and
consistent Qwen2.5-Instruct 0.5B/1.5B/3B strategy; data/tooling, local 100-step
pipeline smoke, real Colab T4 v1 smoke/v2 triage, and full 1.5B training (`fd3e838`)
and evaluation (`6adc4a0`) complete — validation passed quality checks except
latency p95 39.137 s; independent failed exact_match 0.3882 and latency p95
61.875 s; synthetic diagnostics only; 3B training paused at synced step-200
checkpoint, resumable, 2026-12-24. The dated **D-20 amendment (owner,
2026-12-24)** adds Kaggle Notebooks T4 x2 (approx. 30 GPU-h/week, 12h sessions)
for long synthetic-only runs alongside existing Colab tooling/fallback under
the same guardrails. Owner-directed Groq/Gemini front-end diagnostic full Kaggle
Gemini evaluation completed (synthetic diagnostic only, no
threshold/acceptance changes): two 60-case smokes recorded; full 1080-case
Gemini normalization artifact completed; Kaggle 2x T4 smoke passed; full Kaggle
Gemini kernel completed successfully (17168.3 s / ~4h46m; both jobs rc=0);
final validation schema 0.8919 / exact 0.8108 / E2E 0.8799 / creative 246/293 /
unsupported 0/27 / clarification 0.9070 / emitter 1.0 / p95 49.577 s; final
independent schema 0.9145 / exact 0.5411 / E2E 0.8487 / creative 427/680 /
unsupported 0/28 / clarification 0.4878 / emitter 1.0 / p95 58.48 s; both
`quality_thresholds_met=false`, `a1_acceptance_status=fail`, failing D-09 gates
and 85-90% target. **Official hybrid evaluation COMPLETED** (`adityawagh1904/weave-p6-hybrid-frontend-eval`, elapsed 16468.98 s / ~4h35m, 2x Tesla T4, both validation 400 and independent 680 jobs rc=0; reports/provenance recorded): final validation schema 0.9189 / exact 0.8468 / E2E 0.9129 / creative 248/293 / clarification 0.95 / p95 48.465 s; final independent schema 0.9145 / exact 0.5411 / E2E 0.8487 / creative 427/680 / clarification 0.4878 / p95 56.269 s; both `quality_thresholds_met=false`, `a1_acceptance_status=fail` (fails D-09 gates and 85-90% target; hybrid validation below baseline, independent accuracy identical to full Gemini; no active Kaggle runs remain); 3B paused
pending owner stop/go. Human
evidence/A1 acceptance and DR-01..DR-10 domain review Deferred (future scope)
per D-22, not current-phase blockers; full local suite passes (893 passed,
2026-12-24), Ruff, strict mypy (80 source files) and docs checks clean). This
document constrains *how* the SLM is
adapted and served. It does **not** remove or reduce any R1 functional
requirement. The deterministic compiler, validator, draft generator, simulator,
visualization, persistence, API and export scope remain unchanged; the
deterministic core stays fully offline and does not import ML libraries.

## 1. Measured development system

Checked on 2026-12-14 from the project working directory.

| Component | Observed | Planning implication |
|---|---|---|
| OS | Windows 11 (build 10.0.26300) | Native development is supported; some ML tooling is easier under WSL2 or a local Linux environment. Optional cloud-assisted training (D-20) uses Colab CLI on Linux/macOS, native Windows via the isolated CLI, or WSL2/Linux runner, plus Kaggle Notebooks T4 x2 under the 2026-12-24 D-20 amendment; Colab remains existing tooling/fallback. |
| CPU | Intel Core i5-11320H, 4 cores / 8 threads, 3.2 GHz | Adequate for the deterministic core, parser, tests and small-model inference. |
| System RAM | 8 GB installed (7.79 GiB usable), one 8 GB DDR4-3200 module | The main constraint. Model loading, browsers and PostgreSQL compete for memory. |
| GPU | NVIDIA GeForce GTX 1650, 4 GB VRAM (4096 MiB), compute capability 7.5 | Suitable for small-model inference and tightly bounded LoRA/QLoRA, not for large-model training. |
| GPU driver / CUDA | Driver 610.74; CUDA runtime 12.1 via PyTorch | Current PyTorch build works. |
| Disk | `D:` 200 GB, ~118 GB free | Enough for small models, datasets, artifacts and a local PostgreSQL volume. |
| Python | 3.12.1 at `C:\Program Files\Python312\python.exe` | Supported by the planned backend and current PyTorch. |
| PyTorch | 2.4.1+cu121; CUDA available | GPU path is operational. |
| Node / package tools | Node 22.7.0; pnpm 10.33.0; uv available | Frontend/tooling baseline is present. |
| Git / GitHub CLI | Git 2.52.0; `gh` 2.72.0 authenticated as `AdityaWagh19` | Repository setup and push are available. |
| ML packages present | `transformers` 4.40.2, `datasets` 4.1.1, `accelerate` 0.25.0, `safetensors`, `tokenizers`, `llama_cpp`, `onnxruntime` | Small-model inference and data preparation can start. |
| ML packages missing | `peft`, `trl`, `bitsandbytes`, `lark` | Add in an isolated P0/P6 environment; do not install into the global interpreter. |

At inspection time only ~0.56 GB RAM was free because of background processes.
All performance and training measurements must run in a clean session, and the
8 GB RAM limit is treated as a real constraint, not a temporary anomaly.

## 2. Capability boundary

These are planning estimates; the P0 model spike measured the actual runs and
records them in [`model-spike.md`](model-spike.md). Measured summary: 0.5B
fp16 LoRA fits comfortably (2.812 GB peak, 112.85 tokens/s); 1.5B NF4 inference
peaks at 2.408 GB; SmolLM2-1.7B NF4 peaks at 1.603 GB but first load took
271.8 s; 1.5B QLoRA 5-step smoke peaks at 4.275 GB with 4.767 GB reserved
(exceeds physical VRAM, shared-memory spill) at 23.85 tokens/s. No model yet
meets D-09 on the spike set; P6 must benchmark on the held-out corpus before
committing to a configuration.

| Workload | Local feasibility | Notes |
|---|---|---|
| Deterministic core (DSL, compiler, patterns, validation, draft, simulator) | **High** | CPU-only; no GPU or model required. This remains the product backbone. |
| 2D matrix/draft UI | **High** | Canvas 2D at 256×256 is not GPU-bound. |
| 3D simplified loom at 60 FPS target | **Medium** | Achievable with a simplified mechanism and textured fabric, not per-yarn tube meshes. 30 FPS is the degraded floor. |
| Local inference, ≤0.5B, 4-bit | **High** | Small weights and KV cache fit comfortably in 4 GB. |
| Local inference, 1.5B, 4-bit | **Medium** | Roughly 1 GB of weights plus KV/context overhead; must be measured with the actual runtime. |
| Local inference, 7B, 4-bit | **Not feasible** | Weights alone approach or exceed 4 GB; context and runtime overhead do not fit. |
| Local LoRA, 0.5B, FP16 | **Feasible** | Preferred first training target on this machine. |
| Local QLoRA, 1.5B, 4-bit | **Tight** | Possible only with sequence ≤768, batch 1, gradient checkpointing/accumulation and a clean session. Smoke-test before committing. |
| Local full fine-tune, 1.5B+ | **Not feasible** | Weights, gradients and optimizer state exceed 4 GB VRAM. |
| Local 7B training | **Not feasible** | Requires a different hardware class. |
| Cloud/remote LoRA/QLoRA, 0.5B–3B (synthetic/curriculum only) | **Optional; approved with guardrails (D-20, amended 2026-12-24)** | Optional training and synthetic-only evaluation sweeps via Google Colab CLI / cloud GPU (e.g. T4/L4/A100/H100, current account T4 only; Linux/macOS, native Windows via isolated CLI, or WSL2/Linux runner; existing tooling/fallback) and, per the dated 2026-12-24 amendment, Kaggle Notebooks T4 x2 (approx. 30 GPU-h/week, 12h sessions) for long synthetic-only runs, for synthetic/curriculum data only. Never upload human-authored held-out prompts, human-reviewed seeds, private/user data, secrets, API keys or Kaggle/OAuth tokens; Kaggle credentials/API keys stay outside the repo; datasets/kernels stay private with manifest/hash verification. Local-only remains the default/fallback; local inference remains first-class; LoRA/QLoRA only; 7B+ requires a separate explicit owner decision; D-09 thresholds unchanged. |

## 3. Training strategy: local-first with optional cloud assistance

[D-17](decisions.md) remains the local-only default and fallback; D-20 (approved
2026-12-21) adds an optional cloud-assisted path strictly for synthetic/curriculum
data under the guardrails in §4.

### 3.1 Model envelope

Benchmark the consistent `Qwen2.5-Instruct` ladder (D-21) so tokenizer, schema
behaviour, prompt/target format and training recipe are comparable:

- **Low-memory candidate:** `Qwen2.5-0.5B-Instruct` (Apache-2.0).
- **Quality candidates:** `Qwen2.5-1.5B-Instruct` and `Qwen2.5-3B-Instruct`
  (Apache-2.0).

The P0 spike's `SmolLM2-1.7B-Instruct` alternative remains historical spike
evidence; it is not part of the D-21 family-consistent bake-off. No model is
selected until the P0/P6 benchmark. Select the **smallest** candidate that meets
the D-09 thresholds plus creative diagnostics with acceptable local
serving/latency on the documented reference hardware. Datasets are delivered:
`p6-creative-v2` has 17,355 synthetic records (15,587 train / 1,768 validation;
2,890 groups, 0 shared groups, 2,632 unique specs) and
`p6-creative-independent-v1` has 680 assistant-authored diagnostic prompts
(170 disjoint groups, zero overlap with v2 train+validation). A local 100-step
pipeline smoke on `p6-creative-v1` (3,959 records) completed; it is underfit and
not quality/A1 evidence. Real Colab T4 v1 smokes and clean 0.5B/1.5B v2 triage
diagnostics have run (native Windows via the isolated Colab CLI; T4 only on the
current account). 1.5B was selected as triage winner on quality; both triage
candidates fail the T4 latency gate and are synthetic diagnostics only. The
full 1.5B training (`fd3e838`: best step 900 val_loss 0.002287, stopped early
at step 1200, resumed exactly from step 1000, train_seconds 6685.8,
non_finite_steps 0) and evaluation (`6adc4a0`: validation schema 0.991 / exact
0.9369 / E2E 0.991 / creative 276/293 / latency p95 39.137 s; independent schema
0.9605 / exact 0.3882 / E2E 0.9589 / creative 276/680 / latency p95 61.875 s;
failed exact_match and latency_p95; synthetic diagnostics only) completed; both
0.5B and 1.5B fail the quality gates, so 3B fallback training started 2026-12-24
and was cleanly paused at the synced step-200 checkpoint
(`ml/out/colab/p6-creative-qwen3b-qlora-v2/synced/checkpoints/step-200`,
preserved; resumable; pending owner stop/go; no 3B result; no owner decision
made now) to free the T4 for the owner-directed
Groq/Gemini front-end diagnostic experiment (optional host-side query normalizer
before the 1.5B SLM, not UI; synthetic diagnostic only, not acceptance
evidence; two 60-case smokes recorded; full 1080-case Gemini normalization
artifact completed; Kaggle 2x T4 smoke passed; full Kaggle Gemini evaluation
completed: final validation schema 0.8919 / exact 0.8108 / E2E 0.8799 / creative
246/293 / unsupported 0/27 / clarification 0.9070 / emitter 1.0 / p95 49.577 s;
final independent schema 0.9145 / exact 0.5411 / E2E 0.8487 / creative 427/680
/ unsupported 0/28 / clarification 0.4878 / emitter 1.0 / p95 58.48 s; both
`quality_thresholds_met=false`, `a1_acceptance_status=fail`, failing D-09 gates
and 85-90% target; **Official hybrid evaluation COMPLETED** (`adityawagh1904/weave-p6-hybrid-frontend-eval`, elapsed 16468.98 s / ~4h35m, 2x Tesla T4, both validation 400 and independent 680 jobs rc=0; reports/provenance recorded): final validation schema 0.9189 / exact 0.8468 / E2E 0.9129 / creative 248/293 / clarification 0.95 / p95 48.465 s; final independent schema 0.9145 / exact 0.5411 / E2E 0.8487 / creative 427/680 / clarification 0.4878 / p95 56.269 s; both `quality_thresholds_met=false`, `a1_acceptance_status=fail` (fails D-09 gates and 85-90% target; hybrid validation below baseline, independent accuracy identical to full Gemini; no active Kaggle runs remain)); synthetic
diagnostic only). LoRA/QLoRA only; do not full
fine-tune or train from scratch. 7B+ training/inference requires a separate explicit owner
decision. Never upload human-authored/private data, secrets, API keys or
Kaggle/OAuth tokens; Kaggle credentials/API keys stay outside the repo;
datasets/kernels private with manifest/hash verification; never lower
thresholds.

### 3.2 Adaptation method

- LoRA or QLoRA only; no full fine-tuning.
- Suggested starting configuration (to be tuned by the spike):
  - LoRA rank 8–16, alpha 16–32, dropout 0.05, target all linear projections.
  - Sequence length 512–768; batch size 1; gradient accumulation 8–16.
  - Learning rate 1e-4–2e-4; 2–3 epochs; early stopping on validation metrics.
  - FP16 on the GTX 1650. PyTorch reports BF16 support, but this GPU generation
    should use FP16 unless a smoke test proves otherwise. `precision=auto` uses
    FP16 on Turing GPUs (GTX 1650 and Colab T4) and BF16 only on compute
    capability >=8 (e.g. L4/A100/H100).
  - 4-bit NF4 with double quantization for the 1.5B variant; FP16 LoRA for the
    0.5B variant.
  - Gradient checkpointing enabled. Keep evaluation batch size small.
- The model is trained for **schema-constrained DesignSpec extraction** and
  **DSL target generation**. The production-critical path uses a deterministic
  DSL emitter from the validated DesignSpec; model-authored DSL is evaluated
  behind the same parser/semantic contract. This preserves FR-NLP-005 while
  preventing syntax failures from blocking the workflow.
- Store the reproducible config, seed, dataset hash, adapter and model card with
  every run. Cloud runs additionally use pinned dependencies/configs, hashed
  dataset bundles, manifest/hash verification, synthetic provenance enforcement,
  adapter/result download and retention/cost/session cleanup (D-20; §4).

### 3.3 Data budget

These are right-sized targets, not a claim that more data is harmful. D-21
expands the synthetic budget for the creative v2 corpus under owner approval to
reduce underfitting and improve coverage; human-reviewed and human-authored
held-out budgets are unchanged.

| Split | Target | Rules |
|---|---|---|
| Synthetic train/validation (original D-17 baseline) | 2,500–5,000 prompts | Generated from valid structured specifications and templates; includes paraphrases, omissions, conflicts, invalid values and unsupported requests. |
| Creative v2 synthetic corpus (`p6-creative-v2`, D-21; delivered) | 17,355 synthetic records (expanded from 2,500–5,000 baseline) | 15,587 train / 1,768 validation; 2,890 groups (2,599 / 291), 0 shared groups; 2,632 unique specs; 12,099 creative records (69.71%) + 5,256 legacy; ok 14,666 / clarify 1,363 / unsupported 1,326; validation all categories (min 27); `creative_unseen` 423 records / 70 groups all validation; 17,355 unique prompts; 4–8 phrasings/group (mean 6.01), 8 styles, 224 template families; all 20 motif kind×effect combos; 2,781 multi-motif; 2,634 multi-panel; 1,074 update records covering all 29 patch keys; training_stream 4,868 records covering all 2,599 train groups; all provenance `synthetic=true`, `ai_authored=true`, `human_authored=false`, `human_reviewed=false`, `acceptance_eligible_human_heldout=false`. Manifest `ml/data_generation/manifests/p6-creative-v2.manifest.json` (file SHA-256 `2114375ffbfb4a216b823a6c867ee72639440a08f9088e4f236869dca0f68b6f`; dataset hash `8d76df1a115a37bec33ca7992a22188aaa64a1f14032325a40c4894c18501567`); raw data under gitignored `datasets/raw/p6-creative-v2/`. |
| Independent creative diagnostic set (`p6-creative-independent-v1`, D-21; delivered) | 680 assistant-authored diagnostic prompts | 170 disjoint groups, 4 dedicated template styles / 76 template families, disjoint spec universe; all 19 creative categories, all creative fields, all 20 motif kind×effect combos, multi-motif/multi-panel, all 4 panel region patterns, updates, clarify/conflict/unsupported, unseen combos; zero overlap with v2 train+validation; statuses ok 608 / clarify 44 / unsupported 28. Assistant-authored synthetic diagnostic only; **not human acceptance-eligible**; never used for training or threshold tuning. Manifest `ml/data_generation/manifests/p6-creative-independent-v1.manifest.json` (file SHA-256 `b006be586fe4b3454d9cab938ad817aae4f48373b7fbf47ffa78b0ba80e05177`; `file_hash` `b71c68a04f6c95dea3d0b3b2fd9e5a1b962878f090bb683cc328ca7d51504213`; `file_sha256` `730e5b159b315a6635b7ac4745027729380438201c91b8ba46acb286d18aa5bc`); raw data under gitignored `datasets/raw/p6-creative-independent-v1.jsonl`. |
| Human-reviewed seed/training | 300–600 prompts | Budget unchanged; **Deferred (future scope)** per D-22 (owner, 2026-12-24), not a current-phase blocker; textile-literate review where possible; provenance recorded. Currently 0. |
| Held-out human-authored test | 150–300 prompts | Budget unchanged; **Deferred (future scope)** per D-22 (owner, 2026-12-24), not a current-phase blocker; A1 acceptance not claimed/passed. Never used for training, template design or threshold tuning; grouped by underlying pattern specification. Currently 0; human-authored held-out evaluation stays local/controlled and is never uploaded. |

If human-authored data is scarce, keep the held-out set small but genuinely
independent rather than reusing synthetic templates. Quality and leakage control
matter more than raw size. Never fabricate or relabel synthetic, curriculum or
assistant-authored diagnostic data as human data; the owner deferred human
evidence/A1 acceptance to future scope (D-22), so A1 is not claimed/passed and
the counts remain 0 until the work is resumed.

### 3.4 Compute plan and fallback ladder

1. **Local 0.5B LoRA** — first reproducible training run; establish the pipeline,
   metrics and model card (recorded v9/v10 baseline on `p6-synthetic-v9`).
2. **Local 1.5B QLoRA smoke test** — 50–100 steps; record peak VRAM/RAM. If it
   fits, run the full bounded training. If it OOMs, fall back to the 0.5B model
   and reduce sequence length/accumulation, or use the optional cloud-assisted
   synthetic/curriculum smoke path under D-20; do not shrink the evaluation or
   features.
3. **Local 100-step creative pipeline smoke (completed)** — Qwen2.5-0.5B-Instruct
   FP16 LoRA on existing `p6-creative-v1` (3,959 records), GTX 1650: dtype
   float16, peak VRAM 2.715 GB, 8.8M trainable, train 667.8 s; validation loss
   step 25 0.9148 -> 50 0.5222 -> 75 0.3920 -> 100 0.3621; final train loss
   0.0317; selected best step 100 (adapter under gitignored
   `ml/out/p6-creative-qwen05b-lora-smoke-local/`). Diagnostic eval on a 30-case
   slice of `p6-creative-v1` validation (7 creative cases, 1 update): schema
   0.8571, exact supported 0.3929, E2E 0.6071, deterministic emitter 1.0,
   unsupported hallucinations 0/2, creative exact 0/7, creative field presence
   0%, latency mean 4.29 s / p95 8.66 s. **Pipeline smoke only**: underfit and
   under-covered, not model-quality, D-09 or A1 evidence.
4. **Cloud-assisted staged bake-off (optional, D-20/D-21; in progress)** —
   tooling/configs/runbook are delivered and dry-runs verified
   (`ml/training/colab_train.py`, `ml/training/colab_eval.py`,
   `ml/training/COLAB_TRAINING.md`, `ml/training/configs/p6-creative-*`). Real
   Colab T4 v1 smokes (0.5B/1.5B on `p6-creative-v1`) and clean 0.5B/1.5B v2
   triage diagnostics (800 steps, 100 validation cases, `max_new_tokens=384`,
   180 s timeout) are complete. Both triage candidates fail the T4 latency p95
   gate and are synthetic diagnostics only; 1.5B was selected as triage winner
   on quality (clean exact 0.9176 vs 0.8471) and its full v2 run (up to 2,000
   steps/one epoch, 400 validation, full 680 independent cases,
   `max_new_tokens=768`) completed training (`fd3e838`: best step 900 val_loss
   0.002287, stopped early at step 1200, exact resume from step 1000 after
   session loss, train_seconds 6685.8, non_finite_steps 0) and evaluation
   (`6adc4a0`: validation 400 cases schema 0.991 / exact 0.9369 / E2E 0.991 /
   creative 276/293 / latency p95 39.137 s — all quality checks PASS except
   latency; independent 680 cases schema 0.9605 / exact 0.3882 / E2E 0.9589 /
   creative 276/680 / latency p95 61.875 s — failed exact_match and
   latency_p95; synthetic diagnostics only, `acceptance_eligible_human_heldout=false`,
   `a1_acceptance_status=fail`). Both 0.5B and 1.5B fail the quality gates, so
   3B fallback training was started on 2026-12-24 using
   `ml/training/configs/p6-creative-qwen3b-qlora-v2.json` with the same shared
   recipe and resumable Colab workflow, then cleanly paused at the synced
   step-200 checkpoint (preserved; resumable; pending owner stop/go; no 3B
   result; no owner decision made now) to free the T4
   for the owner-directed Groq/Gemini front-end diagnostic experiment
   (synthetic diagnostic only, not acceptance evidence; two 60-case smokes done;
   full 1080-case Gemini normalization artifact completed; Kaggle 2x T4 smoke
   passed; full Kaggle Gemini evaluation completed with final validation schema
   0.8919 / exact 0.8108 / E2E 0.8799 / creative 246/293 / unsupported 0/27 /
   clarification 0.9070 / emitter 1.0 / p95 49.577 s and final independent
   schema 0.9145 / exact 0.5411 / E2E 0.8487 / creative 427/680 / unsupported
   0/28 / clarification 0.4878 / emitter 1.0 / p95 58.48 s; both
   `quality_thresholds_met=false`, `a1_acceptance_status=fail`, failing D-09
   gates and 85-90% target; **Official hybrid evaluation COMPLETED** (`adityawagh1904/weave-p6-hybrid-frontend-eval`, elapsed 16468.98 s / ~4h35m, 2x Tesla T4, both validation 400 and independent 680 jobs rc=0; reports/provenance recorded): final validation schema 0.9189 / exact 0.8468 / E2E 0.9129 / creative 248/293 / clarification 0.95 / p95 48.465 s; final independent schema 0.9145 / exact 0.5411 / E2E 0.8487 / creative 427/680 / clarification 0.4878 / p95 56.269 s; both `quality_thresholds_met=false`, `a1_acceptance_status=fail` (fails D-09 gates and 85-90% target; hybrid validation below baseline, independent accuracy identical to full Gemini; no active Kaggle runs remain))). See §4.
5. **Few-shot + deterministic emitter** — operational fallback if adaptation
   cannot meet the approved quality gate. This keeps R1 usable but does **not**
   replace the SLM evaluation obligation; the model work continues locally or
   through the approved optional synthetic/curriculum cloud path.

**Local-only training remains the default/fallback (D-17). Optional
cloud-assisted training is approved under D-20 (2026-12-21) for LoRA/QLoRA
training and synthetic-only evaluation sweeps on synthetic/curriculum data
only.** Human-authored held-out prompts, human-reviewed seeds, private/user data
and secrets are never uploaded; human-authored held-out evaluation stays
local/controlled. Local inference remains first-class with no hosted inference
dependency at request time; deterministic stages remain fully offline and do not
import ML libraries. If A1 cannot be met, report that honestly and require a new
owner decision before any further scope or hardware change; do not silently lower
thresholds, upload human data, or train 7B+ without the separate explicit owner
decision.

## 4. Cloud-assisted training (optional; D-20/D-21, approved 2026-12-21; provider amendment 2026-12-24)

Optional, not required: local-only remains the default and fallback. On
2026-12-21 the project owner approved D-20, permitting optional cloud-assisted
LoRA/QLoRA training and synthetic-only evaluation sweeps via Google Colab CLI /
cloud GPU on synthetic/curriculum data only, under the guardrails below. On
**2026-12-24 the project owner amended D-20** to add Kaggle Notebooks T4 x2
(approx. 30 GPU-h/week, 12h sessions) as a cloud provider for long
synthetic-only runs alongside existing Colab tooling/fallback; the same
guardrails apply (including credentials/API keys outside the repo and private
datasets/kernels with manifest/hash verification).

### 4.1 Platform and tooling

- Google Colab CLI on Linux/macOS, native Windows via the isolated CLI, or
  WSL2/Linux runner/VM (existing tooling/fallback), plus Kaggle Notebooks T4 x2
  (approx. 30 GPU-h/week, 12h sessions) under the 2026-12-24 D-20 amendment.
  Kaggle credentials/API keys stay outside the repository; datasets/kernels stay
  private with manifest/hash verification.
- Pin Python/PyTorch/CUDA/transformers/peft/trl/bitsandbytes versions and the
  training config; record environment versions, seeds and dataset/config
  hashes. Run from pinned configs and verify dataset manifests/hashes before
  training.
- Tooling is delivered: configs under `ml/training/configs/p6-creative-*`
  (smoke v1: Qwen2.5-0.5B FP16 LoRA and Qwen2.5-1.5B NF4 QLoRA; full v2:
  Qwen2.5-0.5B FP16 LoRA and Qwen2.5-1.5B/3B NF4 QLoRA), runbook
  `ml/training/COLAB_TRAINING.md`, host orchestrator
  `ml/training/colab_train.py`, remote runner
  `ml/training/colab/remote_train.py`, bootstrap template
  `ml/training/colab/remote_bootstrap_template.py`, pinned
  `ml/training/colab/requirements-colab.txt`, Kaggle batch evaluation template
  `ml/training/kaggle_eval_kernel_template.py`, and
  `tests/training/test_colab_training.py` (36 passed). The orchestrator enforces
  a synthetic-only guard, deterministic bundle/SHA-256 manifest, `--dry-run`,
  and real Colab lifecycle with session stop in `finally`.
- Dry-runs succeeded for the real v1 smoke configs and the v2 0.5B config
  (safety counts 15,587 train / 1,768 validation / 680 independent;
  synthetic-only true; hashes verified). Real Colab T4 v1 smoke and v2 triage
  runs have been executed via the isolated native-Windows Colab CLI
  (`D:\WSL\tmp\colab-win-venv\Scripts\colab.exe --allow-unsupported-platform`
  is the current local install; generic WSL2/Linux/macOS commands remain
  supported). T4 is the only accelerator available on the current Colab account.
  Exact checkpoint resume/sync, split train/eval and resumable evaluation are
  delivered; later tooling milestones `2d984eb` (chunked resume upload),
  `2039ddd` (chunked adapter upload for eval) and `15128f9` (eval sync Windows
  lock resilience) are committed. Kaggle smoke kernel passed on 2x T4 (both
  validation and independent jobs rc=0; torch 2.6.0+cu124; `cuda_available=true`;
  2x Tesla T4; pinned requirements, model cache and frontend SHA verified);
  private assets dataset `adityawagh1904/weave-p6-15b-gemini-eval-assets`. The
  full local suite passes (893 passed, 2026-12-24); Ruff, strict mypy (80 source
  files) and docs checks are clean.

### 4.2 GPU options, entitlements, preemption and checkpointing

- Cloud GPUs such as T4, L4, A100 and H100 are eligible, subject to account/plan
  entitlements, runtime limits and availability; on Kaggle Notebooks under the
  2026-12-24 amendment the provider gives T4 x2 with approx. 30 GPU-h/week and
  12h sessions. Confirm session/unit entitlements and cost budget before
  starting; record cost/session duration.
- Cloud sessions are preemptible and can disconnect. Checkpoint regularly to
  durable storage (mounted/Drive or verified local download), resume from the
  latest verified checkpoint, and verify adapter/checkpoint hashes. Keep smoke
  runs short and bounded; do not rely on ephemeral runtime storage. Delete remote
  temp data, caches and session artifacts after verified local download
  (retention/session cleanup).

### 4.3 Data safety rules (synthetic/curriculum only)

- **Allowed upload:** approved synthetic/curriculum dataset bundles only,
  including the delivered `p6-creative-v2` and `p6-creative-independent-v1`
  (assistant-authored synthetic diagnostic data).
- **Never upload:** human-authored held-out prompts, human-reviewed seeds,
  private/user data, secrets, credentials, API keys or Kaggle/OAuth tokens.
  Human-authored held-out evaluation stays local/controlled. Kaggle
  credentials/API keys stay outside the repo; datasets/kernels stay private with
  manifest/hash verification. No raw prompt collections or unapproved
  datasets may be uploaded.
- Enforce synthetic provenance before upload (generator metadata, manifest
  provenance and split flags); hash dataset bundles and verify
  manifest/dataset/file hashes and group-disjoint splits. Synthetic/assistant
  diagnostic data are never acceptance-eligible.
- Human-data budgets and never-upload rules are unchanged: 300–600
  human-reviewed seeds and 150–300 human-authored held-out prompts (both 0
  today); never fabricate or relabel human data. The owner deferred these
  human-data/A1 acceptance-evidence items and DR-01..DR-10 domain review to
  future scope out of current-phase gating (D-22, 2026-12-24); they are not
  current-phase blockers, A1 acceptance is not claimed/passed and remains pending
  future scope. D-09 thresholds are not weakened. Evaluation sweeps on cloud are
  synthetic-only.

### 4.4 Candidate ladder and staged smoke/full runs

- Consistent family: `Qwen2.5-Instruct` 0.5B/1.5B/3B with the same tokenizer,
  prompt template, target format, data splits/training stream, evaluation
  harness, seed (`20261221`) and LoRA/QLoRA recipe. No cross-family comparison.
  `precision=auto` uses FP16 on Turing GPUs (GTX 1650 and Colab T4) and BF16
  only on compute capability >=8. LoRA/QLoRA only; no full fine-tune and no
  training from scratch. 7B+ requires a separate explicit owner decision.
- **Smoke configs (`p6-creative-v1`, 3,959 synthetic records):**
  `p6-creative-qwen05b-lora-smoke-v1.json` and
  `p6-creative-qwen15b-qlora-smoke-v1.json` (100 steps, 20 validation + 20
  creative independent eval cases). The local 0.5B FP16 LoRA 100-step pipeline
  smoke on GTX 1650 is recorded in §3.4 step 3 (underfit, pipeline-only); real
  Colab T4 v1 smoke runs for 0.5B/1.5B completed and are archived under
  `ml/training/results/` and `ml/evaluation/results/`.
- **Full bake-off configs (`p6-creative-v2`, delivered 17,355 records):**
  `p6-creative-qwen05b-lora-v2.json`, `p6-creative-qwen15b-qlora-v2.json` and
  `p6-creative-qwen3b-qlora-v2.json` share the recipe, max_steps 2000 / one
  epoch, grad_accum 8, evaluation every 100 steps, save every 200,
  validation_limit 400, independent_eval_limit 680 for the winner, with
  evaluation dataset `p6-creative-independent-v1` (680 prompts). 3B config
  requires `cloud_compute: true` and is run only if both 0.5B and 1.5B fail the
  quality gates. Dry-run of the v2 0.5B config verified safety counts
  15,587 / 1,768 / 680, synthetic-only true and hashes; v2 triage diagnostics
  are complete for 0.5B/1.5B; the full 1.5B winner run and evaluation completed
  (`fd3e838`, `6adc4a0`) but failed the quality gates (`exact_match` 0.3882 and
  `latency_p95` 61.875 s on synthetic independent diagnostics; validation passed
  all quality checks except latency p95 39.137 s). Both 0.5B and 1.5B fail the
  quality gates, so 3B fallback training started 2026-12-24 and was cleanly
  paused at the synced step-200 checkpoint (preserved; resumable; pending owner
  stop/go; no 3B result; no owner decision made now) to free the T4 for the
  Groq/Gemini front-end diagnostic; the
  owner-directed Groq/Gemini front-end diagnostic has completed the full Kaggle
  Gemini evaluation (synthetic diagnostic only, not acceptance evidence; two
  60-case Groq smokes done; full 1080-case Gemini normalization artifact
  completed; Kaggle 2x T4 smoke passed; final validation schema 0.8919 / exact
  0.8108 / E2E 0.8799 / creative 246/293 / unsupported 0/27 / clarification
  0.9070 / emitter 1.0 / p95 49.577 s; final independent schema 0.9145 / exact
  0.5411 / E2E 0.8487 / creative 427/680 / unsupported 0/28 / clarification
  0.4878 / emitter 1.0 / p95 58.48 s; both `quality_thresholds_met=false`,
  `a1_acceptance_status=fail`, failing D-09 gates and 85-90% target; **Official hybrid evaluation COMPLETED** (`adityawagh1904/weave-p6-hybrid-frontend-eval`, elapsed 16468.98 s / ~4h35m, 2x Tesla T4, both validation 400 and independent 680 jobs rc=0; reports/provenance recorded): final validation schema 0.9189 / exact 0.8468 / E2E 0.9129 / creative 248/293 / clarification 0.95 / p95 48.465 s; final independent schema 0.9145 / exact 0.5411 / E2E 0.8487 / creative 427/680 / clarification 0.4878 / p95 56.269 s; both `quality_thresholds_met=false`, `a1_acceptance_status=fail` (fails D-09 gates and 85-90% target; hybrid validation below baseline, independent accuracy identical to full Gemini; no active Kaggle runs remain)).
- Existing `p6-synthetic-v9` (3,647 records), `p6-creative-v1` (3,959 records)
  and `p6-creative-independent-v1` (680 prompts) are preserved. Select the
  smallest candidate passing D-09 thresholds plus creative diagnostics with
  acceptable local serving/latency. Do not weaken thresholds or select a larger
  model solely for leaderboard margin.

### 4.5 Provenance, retention and artifacts

- Every cloud run records pinned dependencies/config, model/revision,
  tokenizer, prompt template, seed, dataset bundle hash and manifest
  verification, synthetic provenance enforcement, metrics and cost/session
  duration.
- Download and verify adapters/results (hashes) to local ignored storage
  (`ml/out/` or equivalent); never commit weights, adapters, raw datasets or
  secrets. Delete cloud temp data/caches/session artifacts after verified local
  download; retain only manifests/configs/results/model cards needed for audit.
- Dry-run provenance/bundles/manifests are under ignored `ml/out/colab/`
  (deterministic bundle hashes verified; no network/OAuth call). The recorded
  local 100-step creative smoke is under ignored
  `ml/out/p6-creative-qwen05b-lora-smoke-local/` and its evaluation slice under
  `ml/out/smoke-eval-creative-v1-validation.json`; both remain diagnostic and
  gitignored.

### 4.6 Local serving and latency

- Cloud compute is training and synthetic-only evaluation sweeps only; it is
  **not** a request-time inference service. Local inference remains first-class
  (HF Transformers or quantized GGUF behind the adapter); no hosted inference
  dependency at request time; the deterministic core/stages remain fully offline
  and do not import ML libraries. Hosted runtime inference would require a
  separate owner decision. The owner-directed host-side Groq/Gemini query
  normalizer diagnostic is synthetic-only, optional and not acceptance evidence;
  it does not make hosted inference a request-time dependency.
- Measure local serving/latency on the documented reference hardware per
  NFR-PERF-08 against the D-09 planning ceilings (≤ 8 s for the 0.5B path,
  ≤ 15 s for the 1.5B 4-bit path). A 3B candidate must also be measured for
  acceptable local serving/latency (4-bit memory is tight on 4 GB VRAM); do not
  assume cloud performance transfers to local serving. Choose the smallest
  passing candidate. The local 100-step smoke evaluation measured latency mean
  4.29 s / p95 8.66 s on a 30-case slice, but that is underfit pipeline-smoke
  data, not model-quality or A1 evidence; D-09 ceilings remain unchanged.

## 5. Memory budget (order-of-magnitude)

| Configuration | Weights | Training overhead | Fit on 4 GB |
|---|---|---|---|
| 0.5B, FP16 LoRA | ~1 GB | ~1.5–2.5 GB | Likely, with batch 1 and checkpointing |
| 1.5B, 4-bit QLoRA | ~1 GB | ~2–3 GB | Tight; smoke-test required |
| 1.5B, FP16 LoRA | ~3 GB | >3 GB | No |
| 3B, 4-bit inference | ~2 GB | KV/context overhead | Tight on 4 GB; measure local serving/latency before selection |
| 7B, 4-bit inference | ~4 GB | KV/context overhead | No |

These are rough estimates; use the measured P0 spike numbers in
[`model-spike.md`](model-spike.md) for actual peak VRAM/RAM, tokens/s and failure
modes. Do not use these planning numbers as benchmark evidence. Cloud GPU
training memory does not relax local serving limits: the selected adapter must
still serve locally on the documented reference environment or be reported
honestly.

## 6. Environment actions

1. Add a second 8 GB RAM module (16 GB total) if the laptop has a free SODIMM
   slot. This is the highest-return hardware upgrade for local development.
2. Create an isolated `uv` environment for the backend and a separate ML
   environment; pin versions in lockfiles when implementation begins.
3. Install `peft`, `trl` and `bitsandbytes` only in the ML environment with
   pinned versions. If 4-bit training is unstable on native Windows, use WSL2 or
   a local Linux environment, or the optional cloud-assisted
   synthetic/curriculum path under D-20/D-21.
4. Use `llama.cpp`/GGUF or HF Transformers behind the inference adapter; do not
   make the deterministic core import ML libraries.
5. Keep model weights, adapters, raw datasets and generated artifacts out of Git;
   commit only manifests, configs, evaluation reports and dataset-generation code.
6. Run training and evaluation offline from request-time serving. Optional cloud
   training/eval sweeps must follow D-20 data-safety, provenance, retention and
   cleanup rules and never upload human-authored held-out prompts,
   human-reviewed seeds, private/user data or secrets. Local inference remains
   first-class; no hosted inference at request time. No secrets, API keys or
   private prompts in the repository.
7. D-21 datasets (`p6-creative-v2`, `p6-creative-independent-v1`), Colab
   tooling/runbook/configs, local 100-step smoke, real Colab T4 v1 smokes/v2
   triage diagnostics, and full 1.5B training (`fd3e838`) and evaluation
   (`6adc4a0`) are complete; dry-runs succeeded. The full 1.5B evaluation passed
   all quality checks except latency p95 39.137 s on validation and failed
   `exact_match` 0.3882 and latency p95 61.875 s on synthetic independent cases
   (`acceptance_eligible_human_heldout=false`, `a1_acceptance_status=fail`).
   Both 0.5B and 1.5B fail the quality gates, so 3B fallback training was
   started on 2026-12-24 using
   `ml/training/configs/p6-creative-qwen3b-qlora-v2.json` with the same shared
   recipe and resumable Colab workflow; it was then cleanly paused at the synced
   step-200 checkpoint (preserved; resumable; pending owner stop/go; no 3B
   result; no owner decision made now) to free the T4
   for the Groq/Gemini front-end diagnostic. That synthetic-only diagnostic has
   completed the full Kaggle Gemini evaluation (two 60-case Groq smokes
   recorded; full 1080-case Gemini normalization artifact completed; Kaggle 2x
   T4 smoke passed; final validation schema 0.8919 / exact 0.8108 / E2E 0.8799 /
   creative 246/293 / unsupported 0/27 / clarification 0.9070 / emitter 1.0 /
   p95 49.577 s; final independent schema 0.9145 / exact 0.5411 / E2E 0.8487 /
   creative 427/680 / unsupported 0/28 / clarification 0.4878 / emitter 1.0 /
   p95 58.48 s; both `quality_thresholds_met=false`,
   `a1_acceptance_status=fail`, failing D-09 gates and 85-90% target; **Official hybrid evaluation COMPLETED** (`adityawagh1904/weave-p6-hybrid-frontend-eval`, elapsed 16468.98 s / ~4h35m, 2x Tesla T4, both validation 400 and independent 680 jobs rc=0; reports/provenance recorded): final validation schema 0.9189 / exact 0.8468 / E2E 0.9129 / creative 248/293 / clarification 0.95 / p95 48.465 s; final independent schema 0.9145 / exact 0.5411 / E2E 0.8487 / creative 427/680 / clarification 0.4878 / p95 56.269 s; both `quality_thresholds_met=false`, `a1_acceptance_status=fail` (fails D-09 gates and 85-90% target; hybrid validation below baseline, independent accuracy identical to full Gemini; no active Kaggle runs remain); no threshold/acceptance
   changes). The D-20 provider amendment (owner,
   2026-12-24) approves Kaggle Notebooks T4 x2 for long synthetic-only runs
   alongside existing Colab tooling/fallback; credentials/API keys stay outside
   the repo and datasets/kernels private with manifest/hash verification. Verify manifests/hashes and adapter/result downloads and
   clean up cloud sessions in `finally`.

## 7. Scope guard and acceptance

- **No functional scope is removed.** All R1 requirements, gates A1–A8, the
  deterministic core, 3D view, persistence, API and required exports remain.
- Hardware changes the **adaptation method, model size and data budget**, not the
  product's correctness requirements.
- Quality thresholds are not lowered to fit the local or cloud GPU. If the model
  misses the approved threshold, improve the data/recipe/model within the
  approved envelope (local-first or D-20 synthetic/curriculum cloud training) or
  select the smallest passing candidate; never weaken validation or claim
  unsupported behavior.
- Local-only remains the default and fallback; optional cloud-assisted training
  is allowed only under D-20 for synthetic/curriculum data (never human-authored
  held-out prompts, human-reviewed seeds, private/user data or secrets). Local
  inference remains first-class; no hosted inference dependency at request time;
  the deterministic core stays fully offline. 7B+ requires a separate explicit
  owner decision. The residual A1-quality risk remains recorded; the owner
  deferred human-authored held-out/data review and A1 acceptance evidence to
  future scope (D-22, 2026-12-24), so they are not current-phase blockers and A1
  acceptance is not claimed or passed. The deterministic emitter keeps the
  product usable and A1 must still be reported honestly if resumed. Human data
  remains 0/300–600 human-reviewed seeds and 0/150–300 human-authored held-out
  prompts; never fabricate, relabel or upload synthetic/assistant diagnostic
  data as human data. DR-01..DR-10 textile domain review is Deferred (future
  scope) and claims remain provisional.
- Latency is reported on the documented reference environment per NFR-PERF-08.
  A faster machine may report better numbers; a slower one must be labelled.
  Cloud training performance is not a substitute for local serving/latency
  measurements.
- The SLM remains an R1 component and must be evaluated on held-out data. The
  deterministic fallback is a reliability path, not an excuse to skip model work.
  Synthetic/curriculum/assistant-authored diagnostic data are not
  acceptance-eligible for A1.

## 8. Resolved items

| Item | Status | Where resolved |
|---|---|---|
| Final model family/size | Confirmed benchmark plan; D-21 data/tooling/local smoke, real Colab v1 smoke/v2 triage and full 1.5B training/evaluation complete (failed exact_match and latency_p95; synthetic diagnostics only); 3B training paused at synced step-200 checkpoint, resumable (2026-12-24; pending owner stop/go); Groq/Gemini front-end diagnostic full Kaggle Gemini evaluation completed (final validation schema 0.8919 / exact 0.8108 / E2E 0.8799 / creative 246/293 / clarification 0.9070 / emitter 1.0 / p95 49.577 s; final independent schema 0.9145 / exact 0.5411 / E2E 0.8487 / creative 427/680 / clarification 0.4878 / emitter 1.0 / p95 58.48 s; both `quality_thresholds_met=false`, `a1_acceptance_status=fail`, failing D-09 gates and 85-90% target), **Official hybrid evaluation COMPLETED** (`adityawagh1904/weave-p6-hybrid-frontend-eval`, elapsed 16468.98 s / ~4h35m, 2x Tesla T4, both validation 400 and independent 680 jobs rc=0; reports/provenance recorded): final validation schema 0.9189 / exact 0.8468 / E2E 0.9129 / creative 248/293 / clarification 0.95 / p95 48.465 s; final independent schema 0.9145 / exact 0.5411 / E2E 0.8487 / creative 427/680 / clarification 0.4878 / p95 56.269 s; both `quality_thresholds_met=false`, `a1_acceptance_status=fail` (fails D-09 gates and 85-90% target; hybrid validation below baseline, independent accuracy identical to full Gemini; no active Kaggle runs remain); synthetic diagnostic only) | D-08/D-21: consistent Qwen2.5-Instruct 0.5B/1.5B/3B; smallest passing D-09 + creative diagnostics with acceptable local serving/latency |
| Numeric quality thresholds | Confirmed (unchanged) | D-09/Q-06 |
| Cloud provider and budget | Approved optional with guardrails (2026-12-21; amended 2026-12-24) | D-20: Google Colab CLI/cloud GPU (T4/L4/A100/H100; existing tooling/fallback) and, per the 2026-12-24 amendment, Kaggle Notebooks T4 x2 (~30 GPU-h/week, 12h sessions) for long synthetic-only runs; synthetic/curriculum data only; never human/private data/secrets/API keys/Kaggle-OAuth tokens; Kaggle credentials/API keys outside repo; private datasets/kernels with manifest/hash verification; local-only default/fallback; retention/cost/session cleanup; LoRA/QLoRA only; D-09 thresholds unchanged; 7B+ separate owner decision. Tooling/configs/runbook delivered and dry-run verified; real Colab T4 v1 smokes and 0.5B/1.5B v2 triage completed; full 1.5B training/evaluation completed (failed exact_match and latency_p95); 3B training paused at synced step-200 checkpoint, resumable (pending owner stop/go); Groq/Gemini front-end diagnostic full Kaggle Gemini evaluation completed (final validation/independent results recorded above; both `quality_thresholds_met=false`, `a1_acceptance_status=fail`, failing D-09 gates and 85-90% target), **Official hybrid evaluation COMPLETED** (`adityawagh1904/weave-p6-hybrid-frontend-eval`, elapsed 16468.98 s / ~4h35m, 2x Tesla T4, both validation 400 and independent 680 jobs rc=0; reports/provenance recorded): final validation schema 0.9189 / exact 0.8468 / E2E 0.9129 / creative 248/293 / clarification 0.95 / p95 48.465 s; final independent schema 0.9145 / exact 0.5411 / E2E 0.8487 / creative 427/680 / clarification 0.4878 / p95 56.269 s; both `quality_thresholds_met=false`, `a1_acceptance_status=fail` (fails D-09 gates and 85-90% target; hybrid validation below baseline, independent accuracy identical to full Gemini; no active Kaggle runs remain)); T4 only on current Colab account. |
| Creative synthetic dataset v2 and independent creative diagnostics | Delivered (D-21) | `p6-creative-v2` 17,355 records (15,587/1,768; 2,890 groups, 0 shared; 2,632 specs; 12,099 creative/5,256 legacy) and `p6-creative-independent-v1` 680 prompts / 170 disjoint groups (statuses 608/44/28; not acceptance-eligible); manifests committed, hashes verified, raw data gitignored, historical `p6-creative-v1`/`p6-synthetic-v9` preserved. Local 100-step smoke complete (underfit pipeline-only, not quality evidence); real Colab T4 v1 smokes and 0.5B/1.5B v2 triage complete (1.5B selected winner; both fail T4 latency; synthetic only); full 1.5B training/evaluation complete but failed exact_match and latency_p95 (synthetic diagnostics only); 3B training paused at synced step-200 checkpoint, resumable (2026-12-24; pending owner stop/go); Groq/Gemini front-end diagnostic full Kaggle Gemini evaluation completed (final validation schema 0.8919 / exact 0.8108 / E2E 0.8799 / creative 246/293 / clarification 0.9070 / emitter 1.0 / p95 49.577 s; final independent schema 0.9145 / exact 0.5411 / E2E 0.8487 / creative 427/680 / clarification 0.4878 / emitter 1.0 / p95 58.48 s; both `quality_thresholds_met=false`, `a1_acceptance_status=fail`, failing D-09 gates and 85-90% target), **Official hybrid evaluation COMPLETED** (`adityawagh1904/weave-p6-hybrid-frontend-eval`, elapsed 16468.98 s / ~4h35m, 2x Tesla T4, both validation 400 and independent 680 jobs rc=0; reports/provenance recorded): final validation schema 0.9189 / exact 0.8468 / E2E 0.9129 / creative 248/293 / clarification 0.95 / p95 48.465 s; final independent schema 0.9145 / exact 0.5411 / E2E 0.8487 / creative 427/680 / clarification 0.4878 / p95 56.269 s; both `quality_thresholds_met=false`, `a1_acceptance_status=fail` (fails D-09 gates and 85-90% target; hybrid validation below baseline, independent accuracy identical to full Gemini; no active Kaggle runs remain); synthetic diagnostic only). Human evidence/A1 acceptance and DR-01..DR-10 domain review Deferred (future scope) per D-22. |
| 16 GB RAM upgrade | Recommended, not required | P0 environment setup |
| 3D reference scene/performance | Confirmed | D-12: 1280×720, 60 FPS target/30 FPS floor |
