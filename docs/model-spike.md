# P0 local model feasibility spike (T0.8)

Status: **Done** (2026-12-17) — all planned local measurements were collected on
the reference workstation. This page records what was run, measured numbers and
the resulting P6 recommendation. It is a bounded feasibility check, not the P6
dataset, training pipeline or a held-out quality claim.

> **Historical policy note (D-20, 2026-12-21; provider amendment 2026-12-24):** This spike ran under the
> D-17/Q-19 local-only envelope. D-20 subsequently approved optional
> cloud-assisted LoRA/QLoRA training and synthetic-only evaluation sweeps via
> Google Colab (and, per the 2026-12-24 amendment, Kaggle Notebooks T4 x2 for
> long synthetic-only runs) for synthetic/curriculum data only, with local training and
> inference remaining default/fallback, R1 guardrails and human-data rules
> unchanged, and D-09 thresholds unchanged. Statements below about "no cloud"
> describe the P0 spike baseline and are not the current policy for synthetic
> P6 runs; see [`decisions.md`](decisions.md) and
> [`../ml/training/COLAB_TRAINING.md`](../ml/training/COLAB_TRAINING.md).

Rules (historical P0 spike): local-only compute (D-17/Q-19), no cloud training
or upload at spike time (current synthetic-only P6 policy is D-20/D-21 as
amended 2026-12-24); hand-authored
31-case prompt/spec set in `ml/spike/benchmark.jsonl`; deterministic rule baseline
is the floor. Harness and result reports are committed; caches, weights and
adapters are gitignored.

## 1. Environment

| Item | Observed |
|---|---|
| GPU | NVIDIA GeForce GTX 1650, 4096 MiB VRAM |
| System RAM | 8 GB |
| Inference stack | system Python: torch 2.4.1+cu121, transformers 4.40.2 |
| Training stack | `ml/.venv` (venv with `--system-site-packages`): peft 0.10.0, accelerate 0.29.3, datasets 2.18.0, bitsandbytes 0.45.5, psutil |
| Benchmark | 31 cases across plain, twill, basket, satin/sateen, diamond, herringbone, ambiguous and unsupported requests |
| Decoding | greedy, `max_new_tokens=160`, 5-shot prompt in `run_benchmark.py` |

## 2. Deterministic rule baseline

`python ml/spike/baseline.py` on the hand-authored set:

- 31 cases, exact spec match **100%**, slot accuracy **100%**, 0 failures.

This set was authored alongside the rules, so the 100% baseline is a harness
sanity check, **not** evidence of generalization. The rule floor also shows that
a model must be evaluated on held-out paraphrases before P6 relies on it.

## 3. Candidate results

### 3.1 Qwen2.5-0.5B-Instruct — fp16 baseline

Source: `ml/spike/results/Qwen_Qwen2.5-0.5B-Instruct.json`.

| Metric | Value | D-09 target |
|---|---|---|
| Schema/JSON validity | **80.65%** | ≥ 95% |
| Status consistency | 93.55% | — |
| Exact spec match | **25.81%** | ≥ 85% |
| Slot accuracy | 64.98% | — |
| Unsupported hallucinations | **2 / 7** | 0 |
| Latency mean / p95 | 4.607 s / **5.176 s** | p95 ≤ 8 s (0.5B) |
| Load VRAM / peak VRAM / reserved | 1.198 / 1.835 / 2.338 GB | fits 4096 MiB |
| 31-case wall time | ~2.4 min | — |

Failure modes (from the per-case results):

- Invalid enum values: `direction` and `face` hallucinated values caused 2 schema
  failures (`twill-22-4x4`, `basket-33`).
- Invalid/missing `status`: 4 outputs failed schema validation on status values.
- Status inconsistent with fields: 2 cases returned `ok` with a null structure.
- Null/omitted structured fields: missing `repeat`, `step`, `direction` and
  invented variants such as `"4/4"`, `"cotton"` and `"8 by 8"`.
- Wrong classification: `sateen-5` classified unsupported; `herringbone-8x4`
  returned no structure; unsupported cases hallucinated twill variants
  (`broken twill`, `12/4`).

### 3.2 Qwen2.5-0.5B-Instruct + LoRA smoke adapter

The smoke harness runs a bounded LoRA adaptation (r=8, alpha=16, q/k/v/o
projections, 1,081,344 trainable parameters = 0.218% of 495M, gradient
checkpointing, 31 hand-authored examples cycling for 60 optimizer steps).

**First attempt — pure fp16 adapter params and optimizer (failed stability):**
60 steps at grad-accum 4, seq-len 640, lr 2e-4. Throughput:
0.0441 optimizer steps/s (112.85 tokens/s), 1361 s training, 8.28 s load,
peak VRAM 2.808 GB (reserved 3.039 GB), RSS 0.271 GB. Loss was finite at step 1
(0.0123) but became `NaN` by step 10; all 1,081,344 saved adapter parameters
were NaN. Cause: LoRA weights and AdamW moments lived in fp16 without loss
scaling, so gradients/updates overflowed. Evidence:
`ml/spike/results/smoke-0.5b-fp16-nan.json` / `.log`. The NaN adapter was not
evaluated.

**Fix applied to `ml/spike/run_smoke.py`:** keep the small trainable adapter in
float32 while the frozen base stays fp16, wrap forward/loss in fp16 autocast with
`GradScaler`, unscale before clipping, and record `non_finite_steps` /
`non_finite_parameters`.

**Stabilized run — 60 steps, grad-accum 1, seq-len 640, lr 2e-4:** loss remained
finite (0.0123 → 0.0026), 0 non-finite steps, 0 non-finite parameters;
0.1763 optimizer steps/s, 112.85 tokens/s, 340.26 s training, 3.72 s load,
peak VRAM 2.812 GB (reserved 3.047 GB), RSS 0.279 GB; 4.36 MB fp32 adapter.
Evidence: `ml/spike/results/smoke-Qwen_Qwen2.5-0.5B-Instruct.json` / `smoke-0.5b.log`.
The run cycles the same 31 examples, so convergence on those examples is
memorization, not generalization.

**Adapter evaluation on the same 31-case set** (clearly an in-sample check, not
held-out evidence), source:
`ml/spike/results/Qwen_Qwen2.5-0.5B-Instruct-lora.json`:

| Metric | Base fp16 | + 60-step LoRA | D-09 target |
|---|---|---|---|
| JSON/schema validity | 80.65% | **100%** | ≥ 95% |
| Status consistency | 93.55% | 96.77% | — |
| Exact spec match | 25.81% | **61.29%** | ≥ 85% |
| Slot accuracy | 64.98% | **88.94%** | — |
| Unsupported hallucinations | 2 / 7 | **1 / 7** | 0 |
| Latency mean / p95 | 4.607 s / 5.176 s | 5.057 s / **5.709 s** | p95 ≤ 8 s (0.5B) |
| Load / peak VRAM | 1.198 / 1.835 GB | 1.2 / 1.972 GB | fits 4096 MiB |

The adapter fixes JSON/enum syntax and most slot errors but still misses exact
variant/repeat fields, classifies several bare satin/diamond/herringbone prompts
as unsupported, calls all three ambiguous prompts unsupported instead of
`clarify`, and admits one unsupported request (`basket-33`, expected
unsupported, returned `basket` with a 6×6 repeat). All six explicit unsupported
prompts were rejected correctly. Even with in-sample adaptation it does not
reach D-09, confirming that P6 needs a larger, genuinely held-out corpus and
more training/evaluation rather than relying on the smoke run.

### 3.3 Qwen2.5-1.5B-Instruct — NF4 baseline

Source: `ml/spike/results/Qwen_Qwen2.5-1.5B-Instruct.json` (log:
`bench-1.5b-nf4.log`).

| Metric | Value | D-09 target |
|---|---|---|
| JSON/schema validity | **100%** | ≥ 95% |
| Status consistency | 90.32% | — |
| Exact spec match | **41.94%** | ≥ 85% |
| Slot accuracy | 82.95% | — |
| Unsupported hallucinations | **7 / 7** | 0 |
| Latency mean / p95 | 11.987 s / **11.985 s** | p95 ≤ 15 s (1.5B path) |
| Load time | 14.27 s | — |
| Load / peak / reserved VRAM | 1.622 / 2.408 / 3.148 GB | fits 4096 MiB |
| Process RSS | 0.423 GB | — |

Failure modes: JSON syntax is clean, but the model invents optional fields for
bare prompts (`repeat`, `face`), misses sateen face/direction and several
ambiguous prompts (`ambiguous-nice`, `ambiguous-colour` return `ok` with null
structure), and answers every unsupported request with `ok` — including
`broken`, `rib`, `double`, `waffle`, `jacquard` and the out-of-registry `12/4`
twill. It does well on the structured twill, diamond and herringbone prompts.

The latency number covers greedy generation only and excludes the bounded repair
and end-to-end compile path in D-09; it is not evidence that the full path meets
the ceiling.

### 3.4 SmolLM2-1.7B-Instruct — NF4 baseline

Source: `ml/spike/results/HuggingFaceTB_SmolLM2-1.7B-Instruct.json` (log:
`bench-1.7b-smollm2-nf4.log`).

| Metric | Value | D-09 target |
|---|---|---|
| JSON/schema validity | **100%** | ≥ 95% |
| Status consistency | 90.32% | — |
| Exact spec match | **48.39%** | ≥ 85% |
| Slot accuracy | 86.64% | — |
| Unsupported hallucinations | **2 / 7** | 0 |
| Latency mean / p95 | 12.673 s / **13.667 s** | p95 ≤ 15 s (1.5B/1.7B path) |
| Load time | 271.8 s (first local load) | — |
| Load / peak / reserved VRAM | 1.083 / 1.603 / 1.812 GB | fits 4096 MiB |
| Process RSS | 0.194 GB | — |

Failure modes: classifies bare `satin`/`diamond`/`herringbone`/`basket` prompts
and all four ambiguous prompts as `unsupported` instead of `clarify`/ok;
accepts two unsupported requests (`basket-33` and `12/4` twill) as `ok`; puts a
`step` on the satin prompt and marks one structured satin answer
`unsupported` while keeping its structure. It has the best exact match of the
three untuned models but still misses the exact-match and hallucination gates,
and its first load was very slow on this machine.

### 3.5 Qwen2.5-1.5B-Instruct — QLoRA fit/throughput smoke

Source: `ml/spike/results/smoke-Qwen_Qwen2.5-1.5B-Instruct-qlora.json` (log:
`smoke-1.5b-qlora.log`). This is a 5-optimizer-step fit check, not a trained
adapter and not an evaluated quality result.

| Item | Measured |
|---|---|
| Quantization / adapters | NF4 base, fp16 compute; LoRA r=8, alpha=16, dropout 0.05 on q/k/v/o |
| Trainable / total parameters | 2,179,072 / 890,795,520 (0.2446%) |
| Setup | gradient checkpointing, seq 640, batch 1, grad-accum 1, lr 2e-4, fp32 adapter, `GradScaler`, 5 steps |
| Tokens / training time | 3,200 tokens / 134.16 s (0.0373 steps/s, 23.85 tokens/s, ~26.8 s/step) |
| Stability | final loss 0.0003; 0 non-finite steps; 0 non-finite parameters |
| Memory | load 11.73 s; peak VRAM 4.275 GB (~3.98 GiB, ~99.5% of 4096 MiB); reserved 4.767 GB (exceeds physical VRAM, Windows shared-memory spill); RSS 1.483 GB |
| Adapter output | 8,751,513 bytes (fp32), 8.75 MB |

The loss is genuinely tiny for this synthetic harness because the 5-shot prompt
is a fixed JSON template and the 5 training examples repeat that exact
template; a separate CPU row-0 check on Qwen2.5-0.5B confirmed the reported
loss matches manual cross-entropy (0.0123408), so the value reflects template
imitation rather than a calculation bug. It is not evidence of textile
extraction quality.

The 5-step run completed without an OOM, but peak allocation leaves no headroom
on a 4 GiB card, reserved memory spills into shared system RAM, and per-step
time is ~4.7× the 0.5B smoke (26.8 s vs 5.7 s per step). A 50–100-step full
bounded run is therefore not justified on this workstation under the "fits
with margin" rule in the fallback ladder. The shell wrapper reported exit code 1
because PowerShell treated stderr warnings as errors; the JSON result and log
were written and the recorded metrics are complete.

## 4. Recommendation

1. **Keep the deterministic path authoritative (D-07).** No untuned candidate
   meets D-09, and the 0.5B adapter was evaluated in-sample only. The
   deterministic DSL emitter + compiler + validator remains the production
   route; the model extracts a candidate DesignSpec behind schema/grammar/
   capability gates, and model-authored DSL stays disabled on the production
   path (any experiment remains behind the same gates).
2. **Continue work locally (D-17/Q-19); do not move to cloud or 7B.** The D-08
   candidate benchmark is complete for this spike, but it is a small
   hand-authored set. P6 must build the larger grouped/held-out corpus and
   re-run the gate before claiming A1; quality thresholds in D-09 are not
   lowered or revised by this spike.
3. **Primary local adaptation target: Qwen2.5-0.5B-Instruct.** It fits
   comfortably (2.812 GB peak for 60-step LoRA), trains at ~113 tokens/s and
   its in-sample adapter already reaches 100% schema validity and 96.77% status
   consistency. Its remaining gaps (exact match 61.29%, 1/7 unsupported
   hallucination, clarify/unsupported behavior) are the P6 data/decoding work.
4. **1.5B QLoRA fallback is not currently justified.** 1.5B NF4 inference is
   feasible (2.408 GB peak) and schema-valid, but its untuned quality
   (41.94% exact, 7/7 unsupported hallucinations) is weaker than the adapted
   0.5B, and the 5-step QLoRA smoke has no memory margin. Revisit only if P6
   improves memory/throughput or the held-out evaluation shows the 0.5B cannot
   meet A1 after proper training.
5. **SmolLM2-1.7B-Instruct is an alternative, not the default.** Its best
   untuned exact match (48.39%) does not offset the 2/7 unsupported
   hallucinations, 4/4 missed clarifications and 271.8 s first load.
6. **Clarification and unsupported handling need explicit training/eval
   focus.** All three candidates confuse `clarify`/`unsupported` with `ok` or
   mislabel in-registry structures; P6 must include negative/clarify cases and
   report clarification precision/recall alongside schema/slot metrics.
