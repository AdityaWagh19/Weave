# WEAVE ML workspace (P6)

Local-only ML pipeline for the P6 natural-language instruction layer. The
deterministic core (`packages/*`) never imports ML libraries; training and local
inference run only on this workstation under the D-17 envelope (no cloud/remote
GPU, no full fine-tune, no training from scratch, no 7B model).

| Path | Purpose |
|---|---|
| `ml/data_generation/` | Versioned synthetic/grouped dataset generator, independent diagnostic eval generator, curriculum/selection builders, record/provenance validator and human-data import |
| `ml/training/` | Reproducible local LoRA/QLoRA trainer and configs |
| `ml/evaluation/` | Frozen D-09 evaluation harness and committed report summaries |
| `ml/inference/` | Contained local HF/PEFT adapter behind the `DesignSpecAdapter` contract |
| `ml/spike/` | Historical P0 feasibility spike (31-case hand-authored set) and measurements |
| `ml/out/` | Gitignored local adapters/checkpoints/logs |
| `datasets/raw/` | Gitignored raw datasets and human inputs |

## Reproduce P6

```bash
uv run python ml/data_generation/generate_dataset.py
uv run python ml/data_generation/validate_dataset.py \
  --dataset datasets/raw/p6-synthetic-v9/train.jsonl \
  --dataset datasets/raw/p6-synthetic-v9/validation.jsonl \
  --require-disjoint-groups
uv run python ml/data_generation/build_curriculum.py
uv run python ml/data_generation/build_selection_subset.py
uv run python ml/data_generation/generate_independent_eval.py

uv run python ml/evaluation/evaluate.py --adapter baseline \
  --dataset datasets/raw/p6-synthetic-v9/validation.jsonl \
  --output ml/evaluation/results/baseline-validation.json
uv run python ml/evaluation/evaluate.py --adapter baseline \
  --dataset datasets/raw/p6-independent-eval-v1.jsonl \
  --output ml/evaluation/results/baseline-independent-eval-v1.json

ml/.venv/Scripts/python.exe ml/training/train_lora.py \
  --config ml/training/configs/p6-qwen05b-lora-v10.json \
  --result ml/training/results/p6-qwen05b-lora-v10.json
ml/.venv/Scripts/python.exe ml/evaluation/evaluate.py \
  --adapter local-hf --model Qwen/Qwen2.5-0.5B-Instruct \
  --adapter-path ml/out/p6-qwen05b-lora-v10 \
  --dataset datasets/raw/p6-synthetic-v9/selection-subset.jsonl \
  --output ml/evaluation/results/checkpoint-v10-final-selection.json
ml/.venv/Scripts/python.exe ml/evaluation/evaluate.py \
  --adapter local-hf --model Qwen/Qwen2.5-0.5B-Instruct \
  --adapter-path ml/out/p6-qwen05b-lora-v10 \
  --dataset datasets/raw/p6-independent-eval-v1.jsonl \
  --output ml/evaluation/results/model-independent-eval-v1.json
```

See `ml/data_generation/HUMAN_DATA.md` for the required human-authored held-out
and human-reviewed seed workflow. Synthetic and assistant-authored diagnostic
sets are never relabeled as human evidence.
