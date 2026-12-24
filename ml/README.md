# WEAVE ML workspace (P6 — Done as a phase; diagnostics only)

Status (2026-12-24): P6 is **Done as a phase** — the deterministic language path
is authoritative and the SLM/front-end diagnostic is closed as synthetic
diagnostic only and not selected for product/default/authority. Reports and
provenance are committed (latest `b9c80b1`); no active Kaggle runs remain; 3B
remains paused at the synced step-200 checkpoint
(`ml/out/colab/p6-creative-qwen3b-qlora-v2/synced/checkpoints/step-200`,
resumable; no 3B result; pending owner stop/go). A1 acceptance is not
claimed/passed; human-reviewed seeds (0/300–600), human-authored held-out
prompts (0/150–300), A1 acceptance evidence and DR-01..DR-10 domain review are
Deferred (future scope) per D-22, not current-phase blockers; D-09 thresholds
unchanged; synthetic diagnostics are not acceptance-eligible. P7 visualization
(commits `8e8baeb`/`4aa04b9`), P8 integration (commit `9c11555`, local SQLite
evidence; PostgreSQL/Docker not executed) and P9 hardening/acceptance are Done
for the local release candidate `0.1.0` (`v0.1.0-rc1` after commit). Last
verified snapshot: Python suite **951 passed** (2026-12-25; 54 API + 4 hardening
tests); frontend separately build passes + 9 Vitest + 5 Playwright E2E; Ruff,
strict mypy (80 source files) and docs checks clean. Frontend tests are not
added to the 951 Python total; PostgreSQL/Docker/clean-machine execution and
public deployment are out of local scope.

ML pipeline for the P6 natural-language instruction layer. The deterministic
core (`packages/*`) never imports ML libraries. Local training and local
inference are the default/fallback (D-17); optional cloud-assisted LoRA/QLoRA
training and synthetic-only evaluation sweeps are approved under D-20
(2026-12-21; amended 2026-12-24 for Kaggle Notebooks T4 x2 alongside existing
Google Colab CLI/cloud GPU tooling/fallback) for synthetic/curriculum data only,
with local inference first-class, no full fine-tune, no training from scratch and
no 7B model without a separate owner decision. Never upload human-authored
held-out prompts, human-reviewed seeds, private/user data, secrets, API keys or
Kaggle/OAuth tokens; Kaggle credentials/API keys stay outside the repo;
datasets/kernels stay private with manifest/hash verification; D-09 thresholds
unchanged. D-21 datasets (`p6-creative-v2`, 17,355 records;
`p6-creative-independent-v1`, 680 assistant-authored diagnostic prompts, not
acceptance-eligible), configs/tooling/runbook, local 100-step smoke (underfit,
not quality evidence), real Colab T4 v1 smokes/v2 triage, full 1.5B training/
evaluation (failed `exact_match` and `latency_p95`; synthetic diagnostics only),
paused 3B fallback, and the owner-directed Groq/Gemini front-end diagnostic and
official hybrid evaluation (both failed D-09 gates and the 85–90% target; not
selected) are recorded with exact metrics, hashes and provenance in
[`../docs/p6-dataset-and-evaluation.md`](../docs/p6-dataset-and-evaluation.md),
[`../docs/p6-model-card.md`](../docs/p6-model-card.md) and
[`../docs/decisions.md`](../docs/decisions.md).

| Path | Purpose |
|---|---|
| `ml/data_generation/` | Versioned synthetic/grouped dataset generator (structure + additive creative application/physical/colourway/motif/panel/construction/update cases), independent diagnostic eval generator, curriculum/selection builders, record/provenance/creative-pattern validator and human-data import |
| `ml/training/` | Reproducible local LoRA/QLoRA trainer, configs and Colab/Kaggle evaluation template (`kaggle_eval_kernel_template.py`) |
| `ml/evaluation/` | Frozen D-09 evaluation harness (plus creative-specific diagnostic breakdowns and optional `--frontend-prompts`/`router_version` metadata) and committed report summaries |
| `ml/inference/` | Contained local HF/PEFT adapter behind the `DesignSpecAdapter` contract, plus optional diagnostic host-side normalizer (`groq_normalizer.py`) and deterministic hybrid router (`hybrid_frontend.py`) |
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

See [`data_generation/HUMAN_DATA.md`](data_generation/HUMAN_DATA.md) for the
human-authored held-out and human-reviewed seed workflow (owner-deferred to
future scope, D-22; never upload/fabricate human data; A1 acceptance not
claimed/passed), and
[`training/COLAB_TRAINING.md`](training/COLAB_TRAINING.md) for the synthetic-only
Colab training/evaluation runbook (existing tooling/fallback); Kaggle batch
evaluation kernels use `training/kaggle_eval_kernel_template.py` under the
2026-12-24 D-20 amendment (private datasets/kernels; manifest/hash verification;
Kaggle credentials outside the repo). Synthetic and assistant-authored diagnostic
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

## Creative DesignSpec dataset v2 (`p6-creative-v2`)

`generate_creative_v2.py` (generator `10.0.0`) is additive and leaves the
historical `generate_dataset.py` (v1), `p6-synthetic-v9` and `p6-creative-v1`
manifests/outputs unchanged in behavior and hashes. It generates a large,
deterministic, group-split synthetic dataset plus a separate independent
creative diagnostic set:

| Artifact | Path |
|---|---|
| Raw v2 dataset (gitignored) | `datasets/raw/p6-creative-v2/{all,train,validation,train-stream}.jsonl` |
| Committed v2 manifest | `ml/data_generation/manifests/p6-creative-v2.manifest.json` |
| Independent diagnostic JSONL (gitignored) | `datasets/raw/p6-creative-independent-v1.jsonl` |
| Committed independent manifest | `ml/data_generation/manifests/p6-creative-independent-v1.manifest.json` |

V2 summary (seed `20261221`): 17,355 records from 2,890 groups / 2,632 unique
semantic specs, 15,587 train + 1,768 validation (~90/10, zero shared groups),
12,099 creative records (69.7%) and 5,256 legacy records. Every group has 4-8
distinct prompt styles/phrasings (all 17,355 prompts unique). Coverage includes
all legacy structures/variants, yarn fields (material/colours/colour_repeat/
repeat_sequence/density), constraints (float/symmetry/periodic/shafts/treadles),
dimensions, transformations, loom targets, ambiguities/conflicts/unsupported
terms/variants/steps; all creative fields; all 5 motif kinds x 4 effects with
palette on/off; single/multi/overlapping/limiting panels; construction fields;
rich combined records (application + physical dimensions + multiple colourways
+ multiple motifs + multiple panels + construction + legacy extras); 1,074
self-contained `creative_update` records with `previous_prompt`/`update_patch`;
creative clarify/conflict/unsupported guards; and 70 entirely held-out
`creative_unseen` validation groups. Every category appears in validation with
at least 27 records. Non-creative records omit all creative fields/targets.
The committed manifest reports split/category/status/family-variant counts,
creative-field and motif/panel/construction/update coverage, update patch-field
distribution, prompt template diversity and length stats, unique specs/groups,
prompt deduplication, leakage check, split/dataset/file hashes and a
deterministic category-balanced `training_stream` covering every train group.

The independent creative diagnostic set has 680 prompts from 170 disjoint
groups using dedicated independent template families and a disjoint
specification universe (independent products/colourways/motif IDs); it covers
all creative fields, motif kinds/effects, panels/limitations, multi-motif/
multi-panel, updates, clarify/conflict/unsupported and unseen combinations. All
records and manifests explicitly mark `synthetic=true`, `ai_authored=true`,
`human_authored=false`, `human_reviewed=false` and
`acceptance_eligible_human_heldout=false`: they are assistant-authored
diagnostic data only, never human-authored or human-reviewed evidence.

```bash
# Generate full v2 + independent diagnostic set (deterministic, ~10s)
uv run python ml/data_generation/generate_creative_v2.py

# Fast deterministic subset for tests/development
uv run python ml/data_generation/generate_creative_v2.py \
  --max-groups 200 --output datasets/raw/p6-creative-v2-subset \
  --manifest datasets/raw/p6-creative-v2-subset.manifest.json --skip-independent

# Strict validation of outputs, manifests and independent-set disjointness
uv run python ml/data_generation/validate_dataset.py \
  --dataset datasets/raw/p6-creative-v2/train.jsonl \
  --dataset datasets/raw/p6-creative-v2/validation.jsonl \
  --require-disjoint-groups \
  --independent-dataset datasets/raw/p6-creative-independent-v1.jsonl \
  --manifest ml/data_generation/manifests/p6-creative-v2.manifest.json \
  --manifest ml/data_generation/manifests/p6-creative-independent-v1.manifest.json \
  --require-manifest-files
```

`generate_creative_v2(seed=..., max_groups=.../limit=...)` and
`generate_creative_independent_v1(seed=..., max_groups=.../limit=...)` are also
available as importable deterministic Python APIs. `validate_dataset.py` keeps
legacy v1 validation behavior and adds `validate_v2_records`,
`check_independent_disjoint`, `validate_manifest` and the CLI flags
`--v2`, `--independent-dataset`, `--manifest`, `--manifest-output-dir`,
`--require-manifest-files` and `--expected-dataset-version`.
