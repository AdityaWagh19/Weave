# P6 — Local model card (Qwen2.5-0.5B-Instruct + LoRA)

Status: **Trained locally; diagnostic evaluation FAILED D-09; no
human-authored held-out evaluation has been performed.** Adapter weights stay
local under ignored `ml/out/`; only config, metrics and this card are committed.
The deterministic DesignSpec baseline/emitter/compiler remains the guaranteed
production path (D-07).

Last updated: 2026-12-19.

## 1. Base model and license

| Item | Value |
|---|---|
| Base model | `Qwen/Qwen2.5-0.5B-Instruct` |
| License | Apache-2.0 |
| Selection rule | D-08: benchmark candidates and select the smallest meeting D-09 on held-out data. P0 spike and D-17 memory evidence select 0.5B as the local candidate; 1.5B QLoRA smoke had no 4 GB VRAM margin (4.275 GB peak / 4.767 GB reserved, ~26.8 s/step). No candidate meets D-09 yet. |
| Inference deployment | Local Hugging Face Transformers/PEFT behind `ml/inference/local_hf_adapter.py`; `local_files_only=true`, greedy decoding, no hosted API. |
| Model-authored DSL | Disabled by default (D-07 deterministic emitter authoritative); optional path stays gated by parser/semantic/compiler checks. |

## 2. Adapter and training configuration

| Item | Value |
|---|---|
| Run ID | `p6-qwen05b-lora-v4` (selected checkpoint: step 230; step 115 compared on validation selection subset) |
| Config | `ml/training/configs/p6-qwen05b-lora-v4.json` |
| Trainer | `ml/training/train_lora.py` |
| Method | LoRA only (no full fine-tune, no from-scratch, no cloud); FP16 base, FP32 adapter, gradient checkpointing, `GradScaler` |
| LoRA | r=16, alpha=32, dropout=0.05, target modules q/k/v/o/gate/up/down projections; 8,798,208 trainable parameters (1.75% of 502,830,976) |
| Optimization | AdamW, lr 2e-4, cosine schedule with 10 warmup steps, weight decay 0.01, grad clip 1.0, batch 1 x grad-accum 4, seq_len 512, seed 20261219 |
| Steps / stream | 230 optimizer steps = 920 example draws over the 863-record compact training stream covering every `p6-synthetic-v4` train group (~1.07 epochs); median example length 170 tokens, max 309 < seq_len 512 |
| Hardware | NVIDIA GeForce GTX 1650 4 GB VRAM, 8 GB RAM, Windows 11, Python 3.12.1, torch 2.4.1+cu121, transformers 4.40.2, PEFT 0.10.0, accelerate 0.29.3 |
| Measured training | 163,264 tokens / 1,994.49 s (81.86 tokens/s, 0.1153 steps/s); load 2.77 s; peak allocated VRAM 2.120 GB; reserved 4.521 GB via PyTorch/Windows allocator accounting (no OOM); process RSS 0.131 GB; 0 non-finite steps/parameters; final loss 0.0013 |
| Artifacts | Local adapter `ml/out/p6-qwen05b-lora-v4` (~35.2 MB adapter weights; gitignored); summary `ml/training/results/p6-qwen05b-lora-v4.json` committed; checkpoints at steps 115 and 230 local-only |
| Cloud compute | None (D-17/Q-19) |

Checkpoint selection used validation metrics, not loss alone, from the frozen
harness on a 36-case selection subset (`checkpoint-v4-step115-selection.json`
vs `checkpoint-v4-final-selection.json`): step 230 was selected (schema 1.000 /
exact supported 0.833 / end-to-end compile 1.000 / latency p95 7.551 s) over
step 115 (schema 0.875 / exact supported 0.750 / unsupported hallucination 1).
Earlier v3/negative-refinement iterations were superseded by v4 because fresh
paraphrase accuracy was worse; only the final v4 evidence is committed.

## 3. Dataset and reproducibility

- Dataset: `p6-synthetic-v4` (manifest
  `ml/data_generation/manifests/p6-synthetic-v4.manifest.json`), 3,479 prompts
  (train 3,006 / validation 473), 454 grouped specs, zero group leakage, 863
  training-stream records; dataset hash
  `4fbea301f20efa507e55ccb4db1fe8361160e05a4328e87ec94a0a6b451e683d`.
- Grammar/DesignSpec versions: grammar `1.0`, DesignSpec schema `1.0`,
  vocabulary `d11-r1-1.0`, prompt template `p6-designspec-extract-1.4`.
- Provenance: synthetic generator `ml/data_generation/generate_dataset.py`
  v4.0.0, seed `20261219`; raw dataset under gitignored
  `datasets/raw/p6-synthetic-v4/`.
- Training never touches the validation split, the human data (none supplied),
  or the independent assistant-authored diagnostic set.

## 4. Evaluation results (diagnostic; not A1 acceptance)

Independent diagnostic set `p6-independent-eval-v1` (129 assistant-authored
prompts, 80 supported / 24 clarify / 25 unsupported), report
`ml/evaluation/results/model-independent-eval-v1.json`:

- Schema validity (supported): **0.725** (D-09 >= 0.95 FAIL)
- Exact normalized spec match (supported): **0.350** (>= 0.85 FAIL); all cases
  0.341
- Slot precision / recall / F1 (supported): 0.879 / 0.586 / 0.703
- End-to-end compile success (supported): **0.563** (>= 0.90 FAIL);
  deterministic emitter compile rate 1.000 (PASS)
- Unsupported hallucinations accepted as supported: **0/25** (hard gate PASS)
- Clarification precision / recall: **0.222 / 0.083** (>= 0.80 FAIL)
- End-to-end latency mean / p95: 4.555 s / **12.181 s** (p95 <= 8 s FAIL,
  including one bounded repair); model-call mean / p95: 3.531 s / 6.163 s;
  repairs 0/1: 97/32
- Gate: `quality_thresholds_met=false`, `a1_acceptance_status=fail`,
  `acceptance_eligible_human_heldout=false`

Model error analysis: exact-all was 0.400 plain, 0.571 basket, 0.348 twill,
0.111 satin, 0.500 diamond, 0.500 herringbone, 0.000 ambiguous, 0.000 conflict,
0.640 unsupported; top mismatch fields: repeat 101, parameters 94, status 60,
structure 47, variant 37, yarn_systems 16, dimensions 12, constraints 5. The
adapter does not generalise reliably to fresh phrasing (often emitting
unsupported/invalid JSON for clarify prompts or omitting/inventing fields).
The deterministic baseline is stronger on diagnostic exact match (0.675) and
remains the production fallback.

## 5. Known limitations and honest gate status

- **D-09 model gate failed on the diagnostic corpus.** The 0.5B LoRA adapter
  needs much more diverse paraphrase training/longer local adaptation before it
  can be a gate-passing candidate; thresholds are not lowered and the
  deterministic emitter/compiler path remains the guaranteed route.
- Human-reviewed seeds (300–600) and human-authored held-out prompts (150–300)
  are **not present**; `acceptance_eligible_human_heldout=false`. The
  owner/domain reviewer must supply/author those sets using
  `ml/data_generation/HUMAN_DATA.md`; a 300-prompt review worksheet is ready
  locally under ignored `datasets/raw/p6-review-packet-v1/`.
- The model output is always untrusted data behind schema/registry/compiler
  gates; unsupported requests were never accepted as supported in the recorded
  diagnostic run.
- Training is local-only under D-17/Q-19; no cloud/remote GPU, no full
  fine-tune, no training from scratch, no 7B model. Raw adapters/datasets stay
  gitignored.
