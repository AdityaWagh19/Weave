# P6 human-authored / human-reviewed data guide (T6.3)

**Status: Deferred (future scope)** (owner, 2026-12-24, D-22); not an active
current-phase blocker. A1 acceptance is not claimed or passed; human data remains
0/300–600 reviewed and 0/150–300 held-out. This guide and workflow are retained
for when the deferred work is resumed.

Synthetic generation alone cannot satisfy D-17: the D-17 budget is a human-reviewed
seed set (300–600 prompts) and a genuinely independent, human-authored held-out
set (150–300 prompts). This repository does **not** fabricate that evidence.
The synthetic generator and the independent diagnostic set both explicitly mark
`human_authored: false` / `human_reviewed: false`. Human data stays
local/controlled and must never be uploaded to cloud compute.

## Required provenance

Every human-authored row must carry:

```json
{
  "author_type": "human",
  "author": "<owner or domain reviewer name>",
  "human_authored": true,
  "human_reviewed": false,
  "source": "human_input"
}
```

Every human-reviewed seed row must carry:

```json
{
  "author_type": "human",
  "author": "<author name>",
  "reviewer": "<reviewer name>",
  "human_authored": false,
  "human_reviewed": true,
  "source": "human_input"
}
```

Held-out prompts must not be derived from synthetic templates and must not be
used for training, prompt-template design or threshold tuning. The owner/domain
reviewer is responsible for the truth of the author/reviewer metadata.

## Review worksheet

`uv run python ml/data_generation/export_review_packet.py` writes a 300-prompt
stratified worksheet to ignored `datasets/raw/p6-review-packet-v1/` with blank
`reviewer_decision`/`reviewer_name`/`reviewer_notes` fields. It is explicitly
marked `pending_human_review` and is not evidence until a human reviewer records
decisions and the reviewed rows are imported with reviewer metadata. Separate
human-authored held-out prompts (150–300) must be authored independently.

## Workflow

1. Write a raw JSONL with `prompt`, `candidate` (the raw DesignSpec candidate
   expected from the prompt), `author`, optional `reviewer`, `category`, and
   optional `intent`/`group_id`. Put it under `datasets/raw/` (gitignored).
2. Convert to versioned records:

   ```bash
   uv run python ml/data_generation/import_human.py \
     --input datasets/raw/human-heldout.raw.jsonl \
     --output datasets/raw/p6-human-v1/heldout_human.jsonl \
     --mode human-authored --split heldout_human \
     --dataset-version p6-human-v1
   ```

3. Validate provenance and grouping:

   ```bash
   uv run python ml/data_generation/validate_dataset.py \
     --dataset datasets/raw/p6-human-v1/heldout_human.jsonl \
     --require-human-authored --expected-split heldout_human
   ```

4. Evaluate the selected local adapter on the human-authored set:

   ```bash
   ml/.venv/Scripts/python.exe ml/evaluation/evaluate.py \
     --adapter local-hf \
     --model Qwen/Qwen2.5-0.5B-Instruct \
     --adapter-path ml/out/p6-qwen05b-lora-v10 \
     --dataset datasets/raw/p6-human-v1/heldout_human.jsonl \
     --output ml/evaluation/results/human-heldout.json
   ```

   Only when `acceptance_eligible_human_heldout` is `true` and the D-09 checks
   pass can the A1 model gate be recorded as passed. A diagnostic set result is
   explicitly marked `diagnostic_only_not_human_heldout`.

The generated human datasets, prompts and adapters stay local under ignored
`datasets/raw/` and `ml/out/`; only manifests, configs and evaluation reports
are committed.
