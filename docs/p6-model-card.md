# P6 — Model card (local v10 Qwen2.5-0.5B-Instruct + LoRA; D-21 v2 winner pending full eval)

Status: **Historical local v10 adapter:** trained locally (v10); passes all
D-09 gates on the assistant-authored independent diagnostic v1 set; no
human-authored held-out evaluation has been performed, so A1 remains pending.
D-21 delivered creative datasets (`p6-creative-v2` 17,355 records;
`p6-creative-independent-v1` 680 prompts), Colab tooling/runbook/configs, a
separate local 100-step creative pipeline smoke on `p6-creative-v1` (underfit;
not model-quality/A1 evidence), real Colab T4 v1 smokes and clean 0.5B/1.5B v2
triage diagnostics. 1.5B was selected as triage winner on quality and its full
`p6-creative-v2` run is in progress (3B not started); this card will be updated
with the full winner evaluation when available. Adapter weights stay local under
ignored `ml/out/`; only configs, metrics and this card are committed. The
deterministic DesignSpec baseline/emitter/compiler remains the guaranteed
production path (D-07).

Last updated: 2026-12-23.

## 1. Base model and license

| Item | Value |
|---|---|
| Base model | `Qwen/Qwen2.5-0.5B-Instruct` |
| License | Apache-2.0 |
| Selection rule | D-08: benchmark candidates and select the smallest meeting D-09 on held-out data. P0 spike and D-17 memory evidence select 0.5B as the local candidate; 1.5B QLoRA had no 4 GB VRAM margin (4.275 GB peak / 4.767 GB reserved, ~26.8 s/step), and local 1.5B/SmolLM2-1.7B smoke loads crashed on the 8 GB RAM machine (`Windows fatal exception: access violation`). No candidate has been evaluated on human-authored held-out data yet. |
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

- **Human-authored held-out evidence is absent.** Human-reviewed seeds
  (300–600) and human-authored held-out prompts (150–300) are **not present**;
  `acceptance_eligible_human_heldout=false`. The owner/domain reviewer must
  supply/author those sets using `ml/data_generation/HUMAN_DATA.md`; a
  300-prompt review worksheet is ready locally under ignored
  `datasets/raw/p6-review-packet-v1/`.
- **Diagnostic vs acceptance:** the adapter passes all D-09 diagnostic gates on
  the assistant-authored set, but A1 cannot pass until the same frozen harness
  is run on the human-authored held-out set without threshold changes.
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
  full `p6-creative-v2` run is in progress (up to 2,000 steps/one epoch, 400
  validation, full 680 independent, `max_new_tokens=768`), 3B not started.
  Human data remains 0/300–600 reviewed and 0/150–300 held-out, A1 blocked,
  D-09 thresholds unchanged.
