# WEAVE ML workspace (P6)

Local-only ML pipeline for the P6 natural-language instruction layer. The
deterministic core (`packages/*`) never imports ML libraries; training and local
inference run only on this workstation under the D-17 envelope (no cloud/remote
GPU, no full fine-tune, no training from scratch, no 7B model).

| Path | Purpose |
|---|---|
| `ml/data_generation/` | Versioned synthetic/grouped dataset generator (structure + additive creative application/physical/colourway/motif/panel/construction/update cases), independent diagnostic eval generator, curriculum/selection builders, record/provenance/creative-pattern validator and human-data import |
| `ml/training/` | Reproducible local LoRA/QLoRA trainer and configs |
| `ml/evaluation/` | Frozen D-09 evaluation harness (plus creative-specific diagnostic breakdowns) and committed report summaries |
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

## Creative DesignSpec extension (schema 1.0 additive)

- `generate_dataset.py` (generator `9.1.0`) writes the additive creative dataset
  version `p6-creative-v1` (manifest `ml/data_generation/manifests/p6-creative-v1.manifest.json`,
  raw output `datasets/raw/p6-creative-v1/`) while leaving the historical
  `p6-synthetic-v9` manifest/evidence untouched. It keeps all existing structure
  and negative categories and adds `creative_application`, `creative_physical`,
  `creative_colourway`, `creative_construction`, `creative_motif_<kind>`
  (`grid`, `stripes`, `checker`, `diamond`, `border` with all effects),
  `creative_panel`, `creative_limitations`, `creative_update` (records carry
  `previous_prompt`/`update_patch` metadata), `creative_ambiguous`,
  `creative_conflict`, `creative_unsupported` and `creative_unseen` (novel
  palette+motif+application combinations held out in the validation split by
  group). Non-creative records still omit all creative documents/targets.
- `validate_dataset.py` enforces creative identifier/colour/grid/palette/panel
  regex and reference invariants in addition to DesignSpec roundtrip, canonical
  DSL compile and human-provenance checks.
- `evaluate.py` keeps the frozen D-09 thresholds/report keys and adds a
  `creative_diagnostics` section (creative field exact match, motif-kind
  accuracy, panel-reference accuracy, creative clarify/unsupported handling and
  multi-turn update refinement). Synthetic results remain diagnostic only
  (`acceptance_eligible_human_heldout=false`); no network/cloud calls.
