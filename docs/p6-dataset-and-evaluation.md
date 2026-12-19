# P6 — Dataset pipeline and evaluation evidence (T6.3/T6.4/T6.5/T6.8)

Status: **In progress — local implementation and first complete local training/evaluation
run done; D-09 diagnostic gate FAILED and the human-authored held-out set is
absent.** The deterministic language layer, grouped dataset pipeline, contained
local HF adapter, local-only 0.5B LoRA training, frozen evaluation harness and
operations controls are implemented and tested. The selected adapter does **not**
meet D-09 on the independent diagnostic set; it also cannot pass A1 because no
human-authored held-out prompts exist in the repository. Thresholds are **not**
lowered and synthetic/diagnostic evidence is never relabelled as human-authored.
See [`p6-language-gateway.md`](p6-language-gateway.md) for the DesignSpec/emitter/
gateway contract, [`p6-operations-privacy.md`](p6-operations-privacy.md) for
containment/privacy and [`p6-model-card.md`](p6-model-card.md) for the adapter
card.

Last updated: 2026-12-19.

## 1. Dataset pipeline (T6.3)

Implementation:

- `ml/data_generation/generate_dataset.py` — deterministic synthetic generator
  from frozen R1 structured specifications (not unconstrained paraphrasing),
  seed `20261219`, generator version `4.0.0`, prompt template version
  `p6-designspec-extract-1.4`.
- `ml/data_generation/validate_dataset.py` — record/provenance/leakage
  validation; synthetic records have `human_authored: false`,
  `human_reviewed: false` and cannot satisfy human flags without explicit
  author/reviewer metadata.
- `ml/data_generation/import_human.py` + `ml/data_generation/HUMAN_DATA.md` —
  import/validation path for owner/domain-supplied human-authored or
  human-reviewed JSONL; held-out prompts must not derive from synthetic
  templates.
- `ml/data_generation/export_review_packet.py` — exports a 300-prompt
  stratified human-review worksheet under ignored `datasets/raw/`; rows remain
  `pending_human_review` until a human reviewer signs decisions.
- `ml/data_generation/generate_independent_eval.py` — a 129-prompt independent
  diagnostic set with fresh phrasing, explicitly marked
  **assistant-authored, not human-authored**, for error analysis only.

Raw datasets live under ignored `datasets/raw/`; manifests are committed:

| Dataset | Version | Records | Split / groups | Coverage | Hash |
|---|---|---|---|---|---|
| Synthetic train/validation | `p6-synthetic-v4` | **3,479** (target 2,500–5,000; compact training stream 863 covering every train group) | train 3,006 / validation 473; 454 groups; zero shared groups; group-hash split | all 6 R1 families + all variants; 3,024 `ok`, 192 `clarify`, 263 `unsupported`; single/combo yarn material/colour/density, individual/combo constraints, dimensions, unsupported terms/variants/steps, conflicts, all classes; 8 prompt templates per case spread across groups | manifest `ml/data_generation/manifests/p6-synthetic-v4.manifest.json`; dataset hash `4fbea301f20efa507e55ccb4db1fe8361160e05a4328e87ec94a0a6b451e683d`; train split `bd4d5f76...6795`, validation split `e50de9d6...570b`; stream hash `a84c1b17...ada6` |
| Independent diagnostic eval | `p6-independent-eval-v1` | 129 (not human-authored) | single held-out diagnostic split | 80 `ok`, 24 `clarify`, 25 `unsupported` across all families + conflicts | manifest `ml/data_generation/manifests/p6-independent-eval-v1.manifest.json`; file hash `a53b82b7b489e26e4dcc7798a568ca1e6c271eafa5a28c44204c5b9c83891738` |
| Human-reviewed seeds (300–600) / human-authored held-out (150–300) | — | **0 supplied** | — | required by D-17; cannot be fabricated | pending owner/domain reviewer; 300-prompt review worksheet ready under ignored `datasets/raw/p6-review-packet-v1/` |

Synthetic protocol: every prompt is derived from a valid structured spec; all
prompts sharing an underlying normalized spec (and negative intent) share one
`group_id` and are assigned to one split (15% of groups validation, stratified
by category). The manifest records split hashes, group-leakage check and a
deterministic compact training stream (positive group 2 prompts, negative group
3 prompts at group-hash-selected template indices) under the local compute
budget. Raw records include prompt hash, expected normalized DesignSpec (with
provenance/defaults/inferences), explicit-field model target, canonical target
DSL for `ok` specs, grammar/vocabulary versions, template/provenance, split and
group metadata. The deterministic emitter compiles all 408 validation `ok`
targets (100%).

Human data gap (honest): D-17 requires 300–600 human-reviewed prompts and
150–300 genuinely human-authored held-out prompts. No human reviewer/author
input is present, so those counts are **0**, not fabricated or relabelled.
`HUMAN_DATA.md` defines the import and `--require-human-authored`/
`--require-human-reviewed` validation workflow. Any evaluation on synthetic
validation or assistant-authored diagnostic data is marked
`acceptance_eligible_human_heldout = false` and cannot pass A1.

## 2. Local model benchmark and adaptation (T6.4/T6.5)

Rules preserved: local-only workstation (GTX 1650 4 GB VRAM, 8 GB RAM, Windows
11, PyTorch 2.4.1+cu121, transformers 4.40.2, PEFT 0.10.0), Qwen2.5-0.5B-Instruct
FP16 base + FP32 LoRA adapter (r=16, alpha=32, dropout 0.05, q/k/v/o/gate/up/down
projections, batch 1 x grad accumulation 4, seq len 512, lr 2e-4, cosine
schedule, 10 warmup steps, gradient checkpointing, GradScaler, seed 20261219).
No cloud/remote training, no full fine-tune, no from-scratch training, no 7B
model. P0 measured all three D-08 candidates; 1.5B QLoRA has no memory margin
(4.275 GB peak / 4.767 GB reserved on the 4 GB card, ~26.8 s/step), so the
documented fallback selects the 0.5B candidate (D-08/D-17).

Final recorded run: `p6-qwen05b-lora-v4`, config
`ml/training/configs/p6-qwen05b-lora-v4.json`, trainer
`ml/training/train_lora.py`, adapter path (gitignored)
`ml/out/p6-qwen05b-lora-v4`, training report
`ml/training/results/p6-qwen05b-lora-v4.json`.

- 230 steps x 4 = 920 example draws over 863 stream records (~1.07 epochs);
  examples are < 310 tokens (median 170, seq len 512).
- 163,264 tokens / 1,994.49 s (~81.9 tokens/s); peak allocated VRAM 2.120 GB,
  reserved 4.521 GB via PyTorch/Windows allocator accounting; process RSS
  0.131 GB; 0 non-finite steps/parameters; final loss 0.0013; load 2.77 s;
  ~35.2 MB adapter weights (directory total including checkpoints 105.7 MB).
- Checkpoint selection used the frozen harness on a 36-case validation selection
  subset, not loss alone: step 115 vs step 230. Step 115:
  schema 0.875 / exact supported 0.750 / unsupported hallucination 1 /
  end-to-end compile 0.875. Step 230: schema 1.000 / exact supported 0.833 /
  unsupported hallucination 0 / end-to-end compile 1.000 / latency p95 7.551 s.
  Step 230 was selected; it still missed the exact-match gate on that subset and
  produced no correct clarifications there (6/6 clarification cases predicted
  unsupported or error).
- Earlier local iterations (v3 and a negative-refinement variant) were
  evaluated and superseded by v4 because fresh-paraphrase accuracy was worse;
  only the final v4 run/evidence is committed.

## 3. Evaluation harness (T6.8)

`ml/evaluation/evaluate.py` is the frozen harness. It records overall and
by-category metrics for baseline and local adapters:

- DesignSpec schema validity on supported prompts, exact normalized semantic
  match (all typed fields, clarifications and unsupported items; derived IDs and
  provenance rationales excluded), slot precision/recall/F1, deterministic
  emitter compile rate, end-to-end compile success, unsupported hallucinations
  (hard zero), clarification precision/recall, status confusion matrix, repair
  distribution, end-to-end/model latency p95, and top mismatch fields.
- Reports include dataset version/hash, adapter/model/decoding/config, hardware,
  peak VRAM and explicit provenance eligibility. Raw prompt text is not stored
  in reports.
- `a1_acceptance_status` is `diagnostic_only_not_human_heldout` if quality
  checks pass on non-human data, `fail` if any threshold fails, and `pass` only
  when the set is human-authored held-out and all D-09 gates pass.

## 4. Results and gate decision

### 4.1 Independent diagnostic set (129 assistant-authored, not human)

| Metric | Deterministic baseline | Qwen2.5-0.5B + LoRA v4 | D-09 gate |
|---|---|---|---|
| DesignSpec schema validity (supported) | 1.000 | **0.725** | >= 0.95 FAIL |
| Exact normalized spec match (supported) | 0.675 | **0.350** | >= 0.85 FAIL |
| Exact match all cases | 0.566 | 0.341 | — |
| Slot precision / recall / F1 (supported) | 0.945 / 0.932 / 0.939 | 0.879 / 0.586 / 0.703 | report only |
| DSL syntax + semantic validity / E2E compile (supported) | 0.950 | **0.563** | >= 0.90 FAIL |
| Deterministic emitter compile rate | 1.000 (80/80) | 1.000 (80/80) | 1.00 PASS |
| Unsupported hallucinations (accepted as supported) | 0/25 | **0/25** | 0 PASS |
| Clarification precision / recall | 0.688 / 0.917 | **0.222 / 0.083** | >= 0.80 FAIL |
| End-to-end latency mean / p95 | 0.001 s / 0.002 s | 4.555 s / **12.181 s** | p95 <= 8 s FAIL |
| Model-call latency mean / p95 | n/a | 3.531 s / 6.163 s | report only |
| Repairs (0 / 1) | 129 / 0 | 97 / 32 | report only |
| Gate decision | fail | `fail`; `a1_acceptance_status=fail`; not human-held-out | **FAIL** |

Model error analysis by category (case count, schema supported, exact supported,
exact all, unsupported hallucinations):

| Category | Cases | Schema | Exact supported | Exact all | Hallucinations |
|---|---|---|---|---|---|
| plain | 15 | 0.933 | 0.400 | 0.400 | 0 |
| basket | 7 | 1.000 | 0.571 | 0.571 | 0 |
| twill | 23 | 0.652 | 0.348 | 0.348 | 0 |
| satin | 18 | 0.556 | 0.111 | 0.111 | 0 |
| diamond | 8 | 0.625 | 0.500 | 0.500 | 0 |
| herringbone | 8 | 0.750 | 0.500 | 0.500 | 0 |
| ambiguous | 19 | 1.000 | n/a | 0.000 | 0 |
| conflict | 6 | n/a | n/a | 0.000 | 0 |
| unsupported | 25 | n/a | n/a | 0.640 | 0 |

Top mismatch fields on the model run: `repeat` 101, `parameters` 94, `status`
60, `structure` 47, `variant` 37, `yarn_systems` 16, `dimensions` 12,
`constraints` 5. The model fails generalisation to fresh phrasing: it often
returns unsupported or invalid JSON for clarify prompts, omits or invents
explicit fields, and hallucinates optional fields not stated in the request.
The hard containment gate holds (zero unsupported requests accepted as
supported; no invalid DSL compiled), and the deterministic emitter remains
100% valid, but the model quality gate clearly fails.

### 4.2 Validation split and checkpoint-selection subset

- Baseline on `p6-synthetic-v4` validation (473 cases; 408 supported): schema
  1.000, exact supported 0.414, slot F1 0.896, E2E compile 0.919, unsupported
  hallucinations 0/45, clarification precision 0.308 / recall 1.000, latency
  p95 0.002 s; deterministic emitter 408/408.
- Checkpoint selection on the 36-case validation selection subset is recorded in
  `ml/evaluation/results/checkpoint-v4-step115-selection.json` and
  `checkpoint-v4-final-selection.json`; final step 230 was selected by metrics.

### 4.3 Honest P6 / A1 decision

**P6 is not complete and A1 is not passed.** Two independent blockers remain:

1. **Model quality:** the local 0.5B LoRA adapter misses D-09 on the independent
   diagnostic set (schema 0.725, exact supported 0.350, E2E compile 0.563,
   clarification precision 0.222, latency p95 12.181 s; only the 0-unsupported
   hallucination hard gate and deterministic-emitter gate pass). The
   deterministic baseline is stronger than the adapter on diagnostic exact
   match (0.675) and remains the production/fallback path.
2. **Human-authored held-out data:** 0/150–300 human-authored held-out prompts
   and 0/300–600 human-reviewed seeds exist. Diagnostic results are explicitly
   marked `acceptance_eligible_human_heldout=false` and cannot satisfy D-17/A1.

D-17 rules require local-only improvement of data/model or reporting the local
blocker honestly; thresholds are not lowered and no cloud/7B/full fine-tune is
used. Recommended next local work: much more diverse paraphrase coverage and
longer local LoRA training/epochs (or a justified larger local candidate if
hardware allows), plus the human-authored held-out corpus and review seeds.
Until then the deterministic DesignSpec baseline/emitter/compiler path remains
the guaranteed route and model output stays strictly gated/untrusted.

## 5. Reproduce

```bash
uv run python ml/data_generation/generate_dataset.py
uv run python ml/data_generation/generate_independent_eval.py
uv run python ml/data_generation/validate_dataset.py \
  --dataset datasets/raw/p6-synthetic-v4/train.jsonl \
  --dataset datasets/raw/p6-synthetic-v4/validation.jsonl \
  --require-disjoint-groups
uv run python ml/data_generation/validate_dataset.py \
  --dataset datasets/raw/p6-synthetic-v4/train-stream.jsonl \
  --expected-split train
uv run python ml/evaluation/evaluate.py --adapter baseline \
  --dataset datasets/raw/p6-synthetic-v4/validation.jsonl \
  --output ml/evaluation/results/baseline-validation.json
ml/.venv/Scripts/python.exe ml/training/train_lora.py \
  --config ml/training/configs/p6-qwen05b-lora-v4.json \
  --result ml/training/results/p6-qwen05b-lora-v4.json
ml/.venv/Scripts/python.exe ml/evaluation/evaluate.py \
  --adapter local-hf --model Qwen/Qwen2.5-0.5B-Instruct \
  --adapter-path ml/out/p6-qwen05b-lora-v4 \
  --dataset datasets/raw/p6-independent-eval-v1.jsonl \
  --output ml/evaluation/results/model-independent-eval-v1.json
```
