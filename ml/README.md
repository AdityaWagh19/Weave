# WEAVE ML workspace (P6)

ML pipeline for the P6 natural-language instruction layer. The deterministic
core (`packages/*`) never imports ML libraries. Local training and local
inference are the default/fallback (D-17); optional cloud-assisted LoRA/QLoRA
training and synthetic-only evaluation sweeps are approved under D-20 for
synthetic/curriculum data only, with local inference first-class, no full
fine-tune, no training from scratch and no 7B model without a separate owner
decision. The dated **D-20 amendment (owner, 2026-12-24)** also approves Kaggle
Notebooks T4 x2 (approx. 30 GPU-h/week, 12h sessions) for long synthetic-only
runs, alongside existing Google Colab CLI/cloud GPU tooling/fallback, under the
same guardrails (never upload human-authored held-out prompts, human-reviewed
seeds, private/user data, secrets, API keys or Kaggle/OAuth tokens; Kaggle
credentials/API keys stay outside the repo; datasets/kernels private with
manifest/hash verification; LoRA/QLoRA only; deterministic core offline; D-09
thresholds unchanged; 7B+ separate owner decision). Real Colab T4 v1 smokes and
clean 0.5B/1.5B v2 triage completed; 1.5B selected triage winner, and its full
winner training/evaluation completed but failed quality gates (`exact_match` and
`latency_p95`; synthetic diagnostics only). 3B training started 2026-12-24 and
was cleanly paused at the synced step-200 checkpoint
(`ml/out/colab/p6-creative-qwen3b-qlora-v2/synced/checkpoints/step-200`,
preserved; resumable; no 3B result yet; paused pending owner stop/go, no owner
decision made now) to free the T4 for the owner-directed
Groq/Gemini front-end diagnostic experiment (optional host-side query normalizer
before the 1.5B SLM, not UI; synthetic diagnostic only, not acceptance
evidence; 5 Groq keys and 6 Gemini keys are stored outside the repo and never
committed, logged or uploaded). Two 60-case smokes are recorded; the full
1080-case Gemini normalization artifact completed (`gemini-3.5-flash-lite`,
prompt version `weave-groq-query-normalizer-1.0`, 1080 records: 608
passthrough / 364 ok / 108 fallback / 0 errors, SHA-256
`fb7c5380af94aac3b16fc6b8753d15e93b8be36a7d170f50ff9f7616748bb5bd`); the Kaggle
2x T4 smoke kernel passed; the full Kaggle Gemini kernel
`adityawagh1904/weave-p6-gemini-eval-full` COMPLETED successfully (elapsed
17168.3 s / ~4h46m; 2x Tesla T4; torch 2.6.0+cu124; `cuda_available=true`; both
validation 400 and independent 680 jobs rc=0): final validation schema 0.8919 /
exact supported 0.8108 / exact all 0.7575 / E2E 0.8799 / creative 246/293 /
unsupported 0/27 / clarification precision 0.9070 / recall 0.975 / emitter 1.0
/ latency mean 20.761 s / p95 49.577 s (model p95 39.886 s); final independent
schema 0.9145 / exact supported 0.5411 / exact all 0.5118 / E2E 0.8487 /
creative 427/680 / unsupported 0/28 / clarification precision 0.4878 / recall
0.9091 / emitter 1.0 / latency mean 25.505 s / p95 58.48 s (model p95
53.685 s); both `quality_thresholds_met=false`, `a1_acceptance_status=fail`
(fails D-09 gates and owner's 85-90% target). The deterministic hybrid-router
artifact is prepared (1080 records: 291 normalized / 789 baseline routes; 0
prompt differences on independent cases); the official hybrid Kaggle kernel
`adityawagh1904/weave-p6-hybrid-frontend-eval` **COMPLETED successfully**
(elapsed 16468.98 s / ~4h35m, 2026-12-24T12:32:00Z to 17:06:29Z, 2x Tesla T4,
both validation 400 and independent 680 jobs rc=0; reports/provenance recorded):
final validation schema 0.9189 / exact supported 0.8468 / exact all 0.8000 /
E2E 0.9129 / creative 248/293 / unsupported 0/27 / clarification precision
0.95 / recall 0.95 / emitter 1.0 / latency mean 19.480 s / p95 48.465 s (model
p95 38.850 s); final independent schema 0.9145 / exact supported 0.5411 / exact
all 0.5118 / E2E 0.8487 / creative 427/680 / unsupported 0/28 / clarification
precision 0.4878 / recall 0.9091 / emitter 1.0 / latency mean 24.520 s / p95
56.269 s (model p95 52.313 s); both `quality_thresholds_met=false`,
`a1_acceptance_status=fail` (fails D-09 gates and owner's 85-90% target; hybrid
independent accuracy identical to full Gemini; no active Kaggle runs remain;
last observed GPU quota 9.48 h used / 20.52 h remaining at 2026-12-24 ~22:40
local, refresh 2026-12-26T00:00:00Z); synthetic diagnostic only). Human
evidence/A1 acceptance and DR-01..DR-10 domain review
are Deferred (future scope) per D-22 (owner, 2026-12-24; not current-phase
blockers; A1 acceptance not claimed/passed; human data remains 0/300–600
reviewed and 0/150–300 held-out and is never fabricated or uploaded). The full
local suite passes (893 passed, 2026-12-24); Ruff, strict mypy (80 source files)
and docs checks are clean.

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
