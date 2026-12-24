# P6 — Dataset pipeline and evaluation evidence (T6.3/T6.4/T6.5/T6.8)

Status: **In progress — local implementation, grouped dataset pipeline, local-only
0.5B LoRA training and frozen evaluation harness complete; diagnostic D-09 gates
pass on the assistant-authored independent diagnostic v1 set. A1 acceptance is
not claimed or passed: the owner deferred human-authored held-out prompts
(0/150–300), human-reviewed seeds (0/300–600), A1 acceptance evidence and
DR-01..DR-10 domain review to future scope and out of current-phase gating on
2026-12-24 (D-22); they are not active current-phase blockers.** D-20 (2026-12-21) approves optional cloud-assisted
synthetic/curriculum training under guardrails (never human data/secrets; local
inference first-class); its Colab tooling/runbook/configs are delivered and
dry-run verified, and real Colab T4 v1 smoke/v2 triage runs have executed (T4
only on the current account). The dated **D-20 amendment (owner, 2026-12-24)**
adds Kaggle Notebooks T4 x2 (approx. 30 GPU-h/week, 12h sessions) for long
synthetic-only runs alongside existing Colab tooling/fallback under the same
guardrails (never upload human-authored held-out prompts, human-reviewed seeds,
private/user data, secrets, API keys or Kaggle/OAuth tokens; Kaggle
credentials/API keys stay outside the repo; datasets/kernels private with
manifest/hash verification; LoRA/QLoRA only; deterministic core offline; D-09
thresholds unchanged; 7B+ separate owner decision). D-21 delivered
`p6-creative-v2` (17,355 synthetic records),
`p6-creative-independent-v1` (680 assistant-authored diagnostic prompts), Colab
tooling/configs, a local 100-step pipeline smoke and clean 0.5B/1.5B v2 triage
diagnostics; 1.5B was selected as triage winner on quality. Its full
`p6-creative-v2` training (`fd3e838`) and evaluation (`6adc4a0`) completed as
synthetic diagnostics only (`acceptance_eligible_human_heldout=false`,
`a1_acceptance_status=fail`): validation passed all quality checks except
`latency_p95` (39.137 s > 15 s), while independent evaluation failed
`exact_match` (0.3882) and `latency_p95` (61.875 s). Both 0.5B and 1.5B fail the
quality gates, so 3B fallback training started on 2026-12-24, was cleanly paused
at the synced step-200 checkpoint
(`ml/out/colab/p6-creative-qwen3b-qlora-v2/synced/checkpoints/step-200`,
preserved; resumable; no 3B result yet) to free the T4 for the owner-directed
Groq/Gemini front-end diagnostic experiment (synthetic diagnostic only, not
acceptance evidence). Two 60-case Groq smokes are recorded; the full 1080-case
Gemini normalization artifact completed; the Kaggle 2x T4 smoke kernel passed;
the full Kaggle Gemini kernel `adityawagh1904/weave-p6-gemini-eval-full`
COMPLETED successfully (elapsed 17168.3 s / ~4h46m; 2x Tesla T4; both validation
400 and independent 680 jobs rc=0): final validation schema 0.8919 / exact
0.8108 / E2E 0.8799 / creative 246/293 / unsupported 0/27 / clarification 0.9070
/ emitter 1.0 / p95 49.577 s; final independent schema 0.9145 / exact 0.5411 /
E2E 0.8487 / creative 427/680 / unsupported 0/28 / clarification 0.4878 / emitter
1.0 / p95 58.48 s; both `quality_thresholds_met=false`,
`a1_acceptance_status=fail`, and full Gemini does not meet D-09 gates or the
owner's 85-90% target. The deterministic hybrid router artifact is prepared; the official
hybrid Kaggle kernel `adityawagh1904/weave-p6-hybrid-frontend-eval` COMPLETED
successfully (~4h35m, 2x T4, both validation 400 and independent 680 jobs rc=0):
official validation schema 0.9189 / exact 0.8468 / E2E 0.9129 / creative 248/293
/ clarification 0.95 / p95 48.465 s; official independent schema 0.9145 / exact
0.5411 / E2E 0.8487 / creative 427/680 / clarification 0.4878 / p95 56.269 s;
both `quality_thresholds_met=false`, `a1_acceptance_status=fail`, failing D-09
gates and 85-90% target (see §4.6). Both triage candidates also fail the T4 latency p95 gate;
synthetic/diagnostic evidence is never relabelled as human-authored and
thresholds are **not** lowered. See
[`p6-language-gateway.md`](p6-language-gateway.md) for the DesignSpec/emitter/
gateway contract, [`p6-operations-privacy.md`](p6-operations-privacy.md) for
containment/privacy and [`p6-model-card.md`](p6-model-card.md) for the adapter
card.

Last updated: 2026-12-24.

## 1. Dataset pipeline (T6.3)

Implementation:

- `ml/data_generation/generate_dataset.py` — deterministic synthetic generator
  from frozen R1 structured specifications (not unconstrained paraphrasing),
  seed `20261219`, generator version `9.0.0`, prompt template version
  `p6-designspec-extract-1.5`, up to 16 phrasing templates per case, balanced
  category quotas, explicit-face-only satin prompts, constraint-limit
  phrasings, twill step-1/weft-only extras and additional unsupported
  variant/basket prompts.
- `ml/data_generation/validate_dataset.py` — record/provenance/leakage
  validation; synthetic records have `human_authored: false`,
  `human_reviewed: false` and cannot satisfy human flags without explicit
  author/reviewer metadata.
- `ml/data_generation/import_human.py` + `ml/data_generation/HUMAN_DATA.md` —
  import/validation path for owner/domain-supplied human-authored or
  human-reviewed JSONL; held-out prompts must not derive from synthetic
  templates.
- `ml/data_generation/export_review_packet.py` — exports a 300-prompt
  stratified human-review worksheet from `p6-synthetic-v9` training prompts
  under ignored `datasets/raw/`; rows remain `pending_human_review` until a
  human reviewer signs decisions.
- `ml/data_generation/build_curriculum.py` — deterministic v10 training
  curriculum builder (all 454 training negatives plus stratified clean, yarn,
  constraint, dimension and mixed positives); manifest
  `ml/data_generation/manifests/p6-curriculum-v10.manifest.json` (1,234
  records; canonical file hash `a5bc011a...dd5`).
- `ml/data_generation/build_selection_subset.py` — deterministic 36-case
  validation selection subset (24 supported / 6 clarify / 6 unsupported; seed
  `43`); manifest
  `ml/data_generation/manifests/p6-selection-subset-v9.manifest.json` (canonical
  file hash `f5e46593...5d3`).
- `ml/data_generation/generate_independent_eval.py` — a 129-prompt independent
  diagnostic set with fresh phrasing, explicitly marked **assistant-authored,
  not human-authored**, for error analysis only. The manifest records both the
  pipeline canonical content hash (`file_hash`) and the raw UTF-8 file digest
  (`file_sha256`).
- `ml/data_generation/generate_creative_v2.py` — additive deterministic generator
  version `10.0.0` (seed `20261221`) for the expanded creative dataset
  `p6-creative-v2` and independent assistant-authored creative diagnostic set
  `p6-creative-independent-v1`; historical `generate_dataset.py`,
  `p6-synthetic-v9` and `p6-creative-v1` manifests/outputs remain unchanged.
  `validate_dataset.py` retains legacy v1 behavior and adds v2 record,
  independent disjointness and manifest validation (`--v2`,
  `--independent-dataset`, `--manifest`, `--manifest-output-dir`,
  `--require-manifest-files`, `--expected-dataset-version`).
  `tests/language/test_language_creative_v2_dataset.py` covers generation,
  manifest hashes, leakage/disjointness and provenance (5 tests pass).

Raw datasets live under ignored `datasets/raw/`; manifests are committed:

| Dataset | Version | Records | Split / groups | Coverage | Hash |
|---|---|---|---|---|---|
| Synthetic train/validation | `p6-synthetic-v9` | **3,647** (target 2,500–5,000; compact training stream 1,060 covering every train group) | train 3,196 / validation 451; 265 groups (230 train / 35 validation); zero shared groups; group-hash split | all 6 R1 families + all variants; 3,120 `ok`, 214 `clarify`, 313 `unsupported`; single/combo yarn material/colour/density, individual/combo constraints, dimensions, unsupported terms/variants/steps, conflicts, all classes; up to 16 prompt templates per case | manifest `ml/data_generation/manifests/p6-synthetic-v9.manifest.json`; dataset hash `7c3354eff4f2a029d7a5e6f0c70812ab50aefbb8d7b0b851322a8f472631b80d`; split hashes train `4fdddc500e0efaa9df608ae04d69f21138b747981c6025470366f9b984baf71f` / validation `4cb274be139c6209bc87024bb9d276b565e3a94dbc8f7727c1029485a1954938`; compact stream hash `01ec1099fb770a8992097c5cd72f91b1a6da9caa2fec44cd32b2d07a85865d5e` |
| Independent diagnostic eval | `p6-independent-eval-v1` | 129 (not human-authored) | single held-out diagnostic split | 80 `ok`, 24 `clarify`, 25 `unsupported` across all families + conflicts | manifest `ml/data_generation/manifests/p6-independent-eval-v1.manifest.json`; canonical file hash `d0c7e68f54056e21405bdaf74df3433202f3888e9e74876ef9b9f60f15c015e6`; raw file SHA-256 `a0df8c644351b1bd62cf6deef39b14a6f3b6065198f1dc826255b97cb4ed4629`; prompt hashes `c22eb70b...10b3c` |
| Creative synthetic train/validation (D-21) | `p6-creative-v2` | **17,355** (15,587 train / 1,768 validation) | 2,890 groups (2,599 train / 291 validation), 0 shared groups, 2,632 unique semantic specs; 12,099 creative records (69.71%) + 5,256 legacy; statuses 14,666 `ok` / 1,363 `clarify` / 1,326 `unsupported`; 17,355 unique prompts; 4–8 phrasings/group (mean 6.01), 8 prompt styles, 224 template families; `training_stream` 4,868 records covering all 2,599 train groups; all provenance `synthetic=true`, `ai_authored=true`, `human_authored=false`, `human_reviewed=false`, `acceptance_eligible_human_heldout=false` | all 6 R1 families/variants + all creative fields; all 20 motif kind×effect combos; 2,781 multi-motif and 2,634 multi-panel records; 1,074 self-contained `creative_update` records with `previous_prompt`/`update_patch` covering all 29 patch keys; validation covers all categories (min 27); `creative_unseen` 423 records/70 groups all validation; grouped splits with zero shared groups | manifest `ml/data_generation/manifests/p6-creative-v2.manifest.json` (file SHA-256 `2114375ffbfb4a216b823a6c867ee72639440a08f9088e4f236869dca0f68b6f`); dataset hash `8d76df1a115a37bec33ca7992a22188aaa64a1f14032325a40c4894c18501567`; split hashes train `cc873060f379410a99d58f281ad3c39c310f8a2fc3a4a3dc36db1c402d03ede90` / validation `bb0cebe5a568b0f63a8287b208e9091cf653265b05f98aeec87f77cedf64ead5`; raw gitignored `datasets/raw/p6-creative-v2/` |
| Independent creative diagnostic (D-21; assistant-authored, not human) | `p6-creative-independent-v1` | 680 (170 disjoint groups) | 4 dedicated template styles / 76 template families; disjoint spec universe; zero overlap with v2 train+validation; statuses 608 `ok` / 44 `clarify` / 28 `unsupported`; diagnostic only, not acceptance-eligible | all 19 creative categories; all creative fields; all 20 motif kind×effect combos; multi-motif/multi-panel; all 4 panel region patterns; updates, clarify/conflict/unsupported and unseen combos | manifest `ml/data_generation/manifests/p6-creative-independent-v1.manifest.json` (file SHA-256 `b006be586fe4b3454d9cab938ad817aae4f48373b7fbf47ffa78b0ba80e05177`); `file_hash` `b71c68a04f6c95dea3d0b3b2fd9e5a1b962878f090bb683cc328ca7d51504213`; `file_sha256` `730e5b159b315a6635b7ac4745027729380438201c91b8ba46acb286d18aa5bc`; raw gitignored `datasets/raw/p6-creative-independent-v1.jsonl` |
| Human-reviewed seeds (300–600) / human-authored held-out (150–300) | — | **0 supplied** | — | D-17 budgets unchanged; **Deferred (future scope)** per D-22 (owner, 2026-12-24), not a current-phase blocker; cannot be fabricated or uploaded; 300-prompt review worksheet ready under ignored `datasets/raw/p6-review-packet-v1/` |

Synthetic protocol: every prompt is derived from a valid structured spec; all
prompts sharing an underlying normalized spec (and negative intent) share one
`group_id` and are assigned to one split (15% of groups validation). The
manifest records split hashes, group-leakage check and a deterministic compact
training stream (1,060 records with balanced category quotas) under the local
compute budget. Raw records include prompt hash, expected normalized DesignSpec
(with provenance/defaults/inferences), explicit-field model target, canonical
target DSL for `ok` specs, grammar/vocabulary versions, template/provenance,
split and group metadata. The deterministic emitter compiles all 378 validation
`ok` targets (100%).

Hash convention: the pipeline's `file_hash`/`file_hashes` values are SHA-256 of
canonical JSON `{"text": ...}` (deterministic content identity), not raw file
bytes. The independent diagnostic manifest additionally records the raw UTF-8
`file_sha256` so both identities can be verified.

Human data gap (honest): D-17 budgets are 300–600 human-reviewed prompts and
150–300 genuinely human-authored held-out prompts. No human reviewer/author
input is present, so those counts are **0**, not fabricated or relabelled. The
owner deferred these human-data/A1 acceptance-evidence items (and DR-01..DR-10
domain review) to **future scope** out of current-phase gating on 2026-12-24
(D-22); A1 acceptance is not claimed or passed. `HUMAN_DATA.md` defines the
import and `--require-human-authored`/`--require-human-reviewed` validation
workflow for when the work is resumed; never upload human data. Any evaluation
on synthetic validation or assistant-authored diagnostic data is marked
`acceptance_eligible_human_heldout = false` and cannot pass A1.

## 2. Local model benchmark and adaptation (T6.4/T6.5)

Rules preserved: local-only workstation (GTX 1650 4 GB VRAM, 8 GB RAM, Windows
11, PyTorch 2.4.1+cu121, transformers 4.40.2, PEFT 0.10.0), Qwen2.5-0.5B-Instruct
FP16 base + FP32 LoRA adapter (r=16, alpha=32, dropout 0.05, q/k/v/o/gate/up/down
projections, batch 1 x grad accumulation 4, seq len 256 for the continuation
runs, lr 5e-5, cosine schedule, 8 warmup steps, weight decay 0.01, gradient
clipping 1.0, GradScaler). No cloud/remote training, no full fine-tune, no
from-scratch training, no 7B model. P0 measured all three D-08 candidates; 1.5B
QLoRA has no memory margin (4.275 GB peak / 4.767 GB reserved on the 4 GB card,
~26.8 s/step). Local 1.5B/SmolLM2-1.7B smoke loads also crashed on this machine
(`Windows fatal exception: access violation` in safetensors load) under the 8 GB
RAM limit, so the documented fallback selects the 0.5B candidate (D-08/D-17).

Final recorded run: `p6-qwen05b-lora-v10`, config
`ml/training/configs/p6-qwen05b-lora-v10.json`, trainer
`ml/training/train_lora.py`, adapter path (gitignored)
`ml/out/p6-qwen05b-lora-v10`, training report
`ml/training/results/p6-qwen05b-lora-v10.json`.

- Curriculum: deterministic 1,234-record `p6-synthetic-v9` train-only selection
  (780 `ok` / 260 `unsupported` / 194 `clarify`; all 454 negatives plus
  stratified positives); seed `20261220`; resumed from local adapter
  `ml/out/p6-qwen05b-lora-v9`.
- 309 steps x 4 = 1,236 example draws; 105,215 tokens / 1,147.05 s (~91.7
  tokens/s, 0.2694 steps/s); peak allocated VRAM 2.187 GB, reserved 3.670 GB
  via PyTorch/Windows allocator accounting; process RSS 0.320 GB; 0 non-finite
  steps/parameters; final loss 0.0001; load 4.98 s; ~35.2 MB adapter weights
  (directory total including checkpoints 281.9 MB).
- Lineage: earlier v4–v8 iterations were superseded. v9 was a targeted
  continuation (754 records: 300 `ok` / 260 `unsupported` / 194 `clarify`; 189
  steps; 59,504 tokens / 698.97 s; 85.13 tokens/s; peak VRAM 2.186 GB, reserved
  3.244 GB; final loss 0.0012; load 4.91 s; ~35.2 MB adapter weights, directory
  total 176.2 MB; config/report
  `ml/training/configs/p6-qwen05b-lora-v9.json` /
  `ml/training/results/p6-qwen05b-lora-v9.json`). v10 expanded the curriculum
  with a balanced yarn/constraint/dimension-positive mix and all negatives to
  reduce v9's yarn/constraint regressions.
- Checkpoint selection used the frozen harness on the 36-case validation
  selection subset (24 supported / 6 clarify / 6 unsupported), not loss alone.
  v9 final passed every D-09 gate there (schema 0.9583, exact supported 0.9167,
  exact all 0.7222, E2E compile 0.9167, clarification precision/recall 1.0/1.0,
  unsupported hallucinations 0, latency p95 7.397 s; report
  `ml/evaluation/results/checkpoint-v9-final-selection.json`). v10 final missed
  the exact-supported gate there (schema 0.9583, exact supported 0.7917, exact
  all 0.6111, E2E 0.9167, clarification 1.0/1.0, hallucinations 0, latency p95
  7.527 s; report
  `ml/evaluation/results/checkpoint-v10-final-selection.json`), with satin
  weft-face and twill regressions on that small selection subset. On the
  independent diagnostic set v10 final passed all D-09 gates with better
  exact-all, clarification and latency than v9; both are reported below so the
  selection trade-off is transparent.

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
- Local inference uses the shared raw-text prompt contract
  (`p6-designspec-extract-1.5`) and greedy decoding with a balanced-JSON
  stopping criterion that stops as soon as the first complete JSON object is
  emitted; this reduces latency without changing prompts, model weights or any
  D-09 threshold.
- Optional host-side frontend diagnostic runs can pass `--frontend-prompts` and
  frontend metadata (including optional `router_version`); `colab_eval.py` and
  `remote_eval_bootstrap_template.py` propagate the metadata. These diagnostics
  do not change D-09 thresholds or acceptance eligibility.

## 4. Results and gate decision

### 4.1 Independent diagnostic set (129 assistant-authored, not human)

| Metric | Deterministic baseline | Qwen2.5-0.5B + LoRA v10 | D-09 gate |
|---|---|---|---|
| DesignSpec schema validity (supported) | 1.000 | **0.975** | >= 0.95 PASS |
| Exact normalized spec match (supported) | 0.675 | **0.9375** | >= 0.85 PASS |
| Exact match all cases | 0.566 | 0.915 | — |
| Slot precision / recall / F1 (supported) | 0.945 / 0.932 / 0.939 | 0.994 / 0.960 / 0.976 | report only |
| DSL syntax + semantic validity / E2E compile (supported) | 0.950 | **0.950** | >= 0.90 PASS |
| Deterministic emitter compile rate | 1.000 (80/80) | 1.000 (80/80) | 1.00 PASS |
| Unsupported hallucinations (accepted as supported) | 0/25 | **0/25** | 0 PASS |
| Clarification precision / recall | 0.688 / 0.917 | **0.923 / 1.000** | >= 0.80 PASS |
| End-to-end latency mean / p95 | 0.001 s / 0.002 s | 2.944 s / **5.700 s** | p95 <= 8 s PASS |
| Model-call latency mean / p95 | n/a | 2.791 s / 4.823 s | report only |
| Repairs (0 / 1) | 129 / 0 | 123 / 6 | report only |
| Gate decision | fail | all D-09 checks pass; `a1_acceptance_status=diagnostic_only_not_human_heldout`; not human-held-out | diagnostic PASS, A1 pending |

Model error analysis by category for v10 (case count, schema supported, exact
supported, exact all, unsupported hallucinations):

| Category | Cases | Schema | Exact supported | Exact all | Hallucinations |
|---|---|---|---|---|---|
| plain | 15 | 1.000 | 1.000 | 1.000 | 0 |
| basket | 7 | 1.000 | 1.000 | 1.000 | 0 |
| twill | 23 | 0.913 | 0.913 | 0.913 | 0 |
| satin | 18 | 1.000 | 0.889 | 0.889 | 0 |
| diamond | 8 | 1.000 | 1.000 | 1.000 | 0 |
| herringbone | 8 | 1.000 | 0.875 | 0.875 | 0 |
| ambiguous | 19 | 1.000 | n/a | 0.947 | 0 |
| conflict | 6 | n/a | n/a | 0.667 | 0 |
| unsupported | 25 | n/a | n/a | 0.880 | 0 |

Top mismatch fields on v10: `parameters` 9, `repeat` 8, `yarn_systems` 6,
`status` 5, `structure` 3, `variant` 3, `constraints` 2. Residual v10 failures
(11/129 non-exact): twill constraint/colour schema invalidity (`eval_0031`,
`eval_0098`), 8-end satin move-3 over-clarification (`eval_0039`, `eval_0102`),
herringbone yarn-system placement (`eval_0057`), clarification slot differences
(`eval_0069`, `eval_0074`, `eval_0075`), a 300x300 repeat schema error
(`eval_0092`), and unsupported-item wording differences (`eval_0122`,
`eval_0123`). The hard containment gate holds (zero unsupported requests
accepted as supported; no invalid DSL compiled), the deterministic emitter
remains 100% valid, and all D-09 thresholds pass on this diagnostic set.

v9 optimized-stopping diagnostic comparison: schema 0.9875, exact supported
0.9375, exact all 0.9070, slot F1 0.9732, E2E 0.950, unsupported hallucinations
0/25, clarification precision 0.885 / recall 0.958, latency mean 3.564 s / p95
8.115 s. Pre-optimization only latency failed; optimization improved mean
latency but p95 remains above the 8.0 s D-09 gate, so v9 fails the latency gate
on the independent diagnostic set. The optimized run is recorded in
`ml/evaluation/results/model-independent-eval-v1-v9.json`.

### 4.2 Validation split and checkpoint-selection subset

- Baseline on `p6-synthetic-v9` validation (451 cases; 378 supported): schema
  1.000, exact supported 0.347, exact all 0.317, slot F1 0.908, E2E compile
  0.960, unsupported hallucinations 0/53, clarification precision 0.426 / recall
  1.000, latency p95 0.003 s; deterministic emitter 378/378.
- Checkpoint selection on the 36-case validation selection subset is recorded
  in `ml/evaluation/results/checkpoint-v9-final-selection.json` (all gates pass)
  and `ml/evaluation/results/checkpoint-v10-final-selection.json` (exact-match
  gate fails on that subset). v9 is the adapter that passes the selection gate
  end-to-end; v10 passes every D-09 diagnostic gate on the independent set with
  stronger exact-all/clarification/latency. Neither result is human-held-out and
  neither can satisfy A1.
- Baseline on the independent diagnostic set (129 cases; 80 supported): schema
  1.000, exact supported 0.675, exact all 0.566, slot F1 0.939, E2E compile
  0.950, unsupported hallucinations 0/25, clarification precision 0.688 / recall
  0.917, latency p95 0.002 s; deterministic emitter 80/80.

### 4.3 Honest P6 / A1 decision

**P6 is In progress and A1 is not passed.** The local implementation, grouped
dataset, local-only training and frozen harness are complete, and the final
adapter passes all D-09 diagnostic gates on the assistant-authored independent
set. The owner deferred the external human-data/A1 acceptance-evidence and
domain-review items to **future scope** out of current-phase gating
(D-22, 2026-12-24); they are not active current-phase blockers, and A1
acceptance is not claimed or passed:

1. **Human-authored held-out data (Deferred future scope):** 0/150–300
   human-authored held-out prompts and 0/300–600 human-reviewed seeds exist.
   Diagnostic results are explicitly marked
   `acceptance_eligible_human_heldout=false` and cannot satisfy D-17/A1. Human
   data is never fabricated, relabelled or uploaded.
2. **Model quality status:** diagnostic thresholds pass without lowering them;
   residual errors remain on twill constraints/colour, 8-end satin move-3,
   herringbone yarn placement and clarification/unsupported wording, and the
   small selection subset still exposes satin/twill regressions for v10. The
   deterministic DesignSpec baseline/emitter/compiler path remains the guaranteed
   production route and model output stays strictly gated/untrusted.

Future-scope step for A1 (not on the current critical path): when the owner
resumes the deferred work, the owner/domain reviewer supplies the human data via
`ml/data_generation/HUMAN_DATA.md`; the frozen harness then evaluates the
selected adapter locally/controlled on the human-authored held-out set and
records the real A1 decision. Human-authored held-out prompts, human-reviewed
seeds, private/user data and secrets are never uploaded. Optional cloud-assisted
LoRA/QLoRA training and synthetic-only evaluation sweeps are approved under D-20
(2026-12-21) for synthetic/curriculum data only; local-only remains
default/fallback, D-21 datasets/tooling/runbook/configs, the local 100-step
pipeline smoke and real Colab T4 v1 smoke/v2 triage are complete (see §4.4 and
§4.5), the full 1.5B training/evaluation completed but failed quality gates
(validation passed all quality checks except latency p95 39.137 s; independent
failed exact_match 0.3882 and latency p95 61.875 s; synthetic diagnostics only),
3B training was started on 2026-12-24 and cleanly paused at the synced step-200
checkpoint (preserved; resumable; no result yet; paused pending owner stop/go),
and the owner-directed Groq/Gemini front-end diagnostic experiment is complete
for the full Gemini run (two 60-case Groq smokes done; full 1080-case Gemini
normalization artifact completed; Kaggle 2x T4 smoke passed; full Kaggle Gemini
evaluation completed with final validation schema 0.8919 / exact 0.8108 / E2E
0.8799 / creative 246/293 / unsupported 0/27 / clarification 0.9070 / emitter
1.0 / p95 49.577 s and final independent schema 0.9145 / exact 0.5411 / E2E
0.8487 / creative 427/680 / unsupported 0/28 / clarification 0.4878 / emitter
1.0 / p95 58.48 s; both `quality_thresholds_met=false`,
`a1_acceptance_status=fail`, failing D-09 gates and the owner's 85-90% target; **official hybrid evaluation completed** (reports/provenance recorded):
final validation schema 0.9189 / exact 0.8468 / E2E 0.9129 / creative 248/293 /
clarification 0.95 / p95 48.465 s; final independent schema 0.9145 / exact 0.5411
/ E2E 0.8487 / creative 427/680 / clarification 0.4878 / p95 56.269 s; both
`quality_thresholds_met=false`, `a1_acceptance_status=fail`, failing D-09 gates
and 85-90% target, still below baseline on validation and unchanged on
independent); synthetic diagnostic only, not acceptance evidence; see §4.6). The dated D-20 amendment (2026-12-24) adds Kaggle Notebooks T4 x2
alongside existing Colab tooling/fallback under the same synthetic-only
guardrails. No full fine-tune/from-scratch training is allowed and 7B+ requires a
separate explicit owner decision, and no threshold is weakened.

### 4.4 D-21 delivered: creative dataset v2, independent diagnostics, Colab tooling and local smoke

- **Datasets delivered:** `p6-creative-v2` (17,355 synthetic records; 15,587
  train / 1,768 validation; 2,890 groups, 0 shared; 2,632 unique specs; 12,099
  creative/69.71% + 5,256 legacy; all 20 motif kind×effect combos; 2,781
  multi-motif; 2,634 multi-panel; 1,074 update records covering all 29 patch
  keys; validation all categories min 27; `creative_unseen` 423 records/70
  groups all validation; training_stream 4,868 covering all 2,599 train groups;
  provenance synthetic/ai-authored/not human) and `p6-creative-independent-v1`
  (680 prompts from 170 disjoint groups; 4 styles/76 template families;
  disjoint spec universe; zero overlap with v2 train+val; all 19 creative
  categories; statuses 608/44/28; diagnostic only, not acceptance-eligible).
  Manifests/hashes are recorded in §1; historical `p6-synthetic-v9` and
  `p6-creative-v1` are preserved.
- **Colab tooling/configs/runbook delivered:** `ml/training/colab_train.py`
  (host orchestrator, pure stdlib), `ml/training/colab/remote_train.py`,
  `ml/training/colab/remote_bootstrap_template.py`,
  `ml/training/colab/requirements-colab.txt`, runbook
  `ml/training/COLAB_TRAINING.md`, and `tests/training/test_colab_training.py`
  (36 passed). Hard synthetic-only guard, forbidden human/held-out/private name
  rejection, manifest file/count/hash verification, deterministic bundle
  SHA-256, `--validate-config`/`--dry-run`, and real Colab lifecycle with
  `colab stop` in `finally` (debug `--keep-session` only). Configs:
  smoke `p6-creative-qwen05b-lora-smoke-v1.json` /
  `p6-creative-qwen15b-qlora-smoke-v1.json` (100 steps, 20 validation + 20
  creative independent eval, on `p6-creative-v1`); full
  `p6-creative-qwen05b-lora-v2.json`,
  `p6-creative-qwen15b-qlora-v2.json`,
  `p6-creative-qwen3b-qlora-v2.json` (shared Qwen2.5-Instruct recipe, seed
  `20261221`, prompt template `p6-designspec-extract-1.5`, LoRA
  r=16/alpha=32/dropout=0.05 on seven projections, max_steps 2000/one epoch,
  grad_accum 8, evaluation every 100 steps, save every 200, validation_limit
  400, independent_eval_limit 680 for the winner, evaluation on
  `p6-creative-independent-v1`; `precision=auto` uses FP16 on Turing GPUs
  (GTX 1650 and Colab T4) and BF16 only on compute capability >=8). Dry-runs
  succeeded for the v1 smoke configs and v2 0.5B config (safety counts 15,587
  train / 1,768 validation / 680 independent; synthetic-only true; hashes
  verified). Real Colab T4 v1 smokes and clean v2 triage diagnostics executed
  via the isolated native-Windows Colab CLI
  (`D:\WSL\tmp\colab-win-venv\Scripts\colab.exe`); exact checkpoint resume/sync,
  split train/eval and resumable evaluation were delivered for session loss.
- **Local 100-step pipeline smoke completed (not quality evidence):**
  Qwen2.5-0.5B-Instruct FP16 LoRA on existing `p6-creative-v1`, GTX 1650
  (adapter under ignored `ml/out/p6-creative-qwen05b-lora-smoke-local/`; eval
  slice `ml/out/smoke-eval-creative-v1-validation.json`): dtype float16, peak
  VRAM 2.715 GB, 8.8M trainable, train 667.8 s; validation loss step 25 0.9148
  -> 50 0.5222 -> 75 0.3920 -> 100 0.3621; final train loss 0.0317; selected
  best step 100. Diagnostic eval on a 30-case slice of `p6-creative-v1`
  validation (7 creative cases, 1 update): schema 0.8571, exact supported
  0.3929, E2E 0.6071, deterministic emitter 1.0, unsupported hallucinations
  0/2, creative exact 0/7, creative field presence 0%, latency mean 4.29 s /
  p95 8.66 s. This is clearly underfit/under-covered pipeline smoke, **not**
  model-quality, D-09 or A1 evidence. Real Colab T4 v1 smokes and clean
  0.5B/1.5B v2 triage are complete (§4.5); the full 1.5B training/evaluation
  completed but failed quality gates (`exact_match` and `latency_p95`;
  synthetic diagnostics only), and 3B fallback training started 2026-12-24 and
  was then cleanly paused at the synced step-200 checkpoint (preserved;
  resumable; no 3B result yet; paused pending owner stop/go, no owner decision
  made now); the Groq/Gemini front-end diagnostic experiment has completed the
  full Kaggle Gemini evaluation (final validation schema 0.8919 / exact 0.8108 /
  E2E 0.8799 / creative 246/293 / unsupported 0/27 / clarification 0.9070 /
  emitter 1.0 / p95 49.577 s; final independent schema 0.9145 / exact 0.5411 /
  E2E 0.8487 / creative 427/680 / unsupported 0/28 / clarification 0.4878 /
  emitter 1.0 / p95 58.48 s; both `quality_thresholds_met=false`,
  `a1_acceptance_status=fail`, failing D-09 gates and 85-90% target), with the official hybrid evaluation completed (official validation schema
0.9189 / exact 0.8468 / E2E 0.9129 / creative 248/293 / clarification 0.95 / p95
48.465 s; official independent schema 0.9145 / exact 0.5411 / E2E 0.8487 /
creative 427/680 / clarification 0.4878 / p95 56.269 s; both
`quality_thresholds_met=false`, `a1_acceptance_status=fail`); synthetic diagnostic
only, not acceptance evidence; §4.6). Human data
  remains 0/300–600 reviewed and 0/150–300 held-out, A1 acceptance is not
  claimed/passed, DR-01..DR-10 domain review is unvalidated, and all three are
  Deferred (future scope) per D-22 (not current-phase blockers); D-09 thresholds
  unchanged.

### 4.5 D-21 v2 Colab triage, full 1.5B run and 3B fallback (synthetic diagnostics only)

Both candidates were trained on Colab T4 for 800 steps on `p6-creative-v2`
(shared recipe, effective batch 8) and evaluated on the same 100 validation
cases with `max_new_tokens=384`, no independent eval, and the explicit 180 s
gateway timeout (documented in evaluation controls and resumable state). The
earlier timeout-polluted 1.5B report was rejected and is not used as evidence.
These are diagnostic comparisons and **not** D-09/A1 acceptance evidence:

| Candidate | Best val loss | Schema | Exact supported | E2E compile | Creative exact | Clarification P/R | Latency mean / p95 | Failed gates |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| 0.5B FP16 LoRA | 0.00571 | 0.9529 | 0.8471 | 0.9412 | 55/67 | 0.9231 / 1.0 | 9.362 s / 20.308 s | exact_match, latency_p95 |
| 1.5B NF4 QLoRA | 0.003815 | 0.9529 | 0.9176 | 0.9529 | 61/67 | 1.0 / 0.9167 | 18.377 s / 33.48 s | latency_p95 |

Both had 0/3 unsupported hallucinations and deterministic emitter 1.0. Both fail
the T4 latency p95 gate (8 s for 0.5B, 15 s for 1.5B). Clean reports and
provenance are committed under `ml/evaluation/results/` and
`ml/training/results/` for both triage runs. **1.5B was selected as triage
winner on quality**; its full winner recipe runs up to 2,000 steps/one epoch,
400 validation cases, the full 680 independent cases and `max_new_tokens=768`
with exact checkpoint resume/sync, split train/eval and fresh-session resumable
evaluation.

**Full 1.5B training completed (`fd3e838`):**
`ml/training/results/p6-creative-qwen15b-qlora-v2.json` and
`p6-creative-qwen15b-qlora-v2.provenance.json`. `Qwen/Qwen2.5-1.5B-Instruct`
4-bit NF4 QLoRA on synthetic `p6-creative-v2` (15,587 train records); config
max_steps 2000 / max_epochs 1 -> 1,949 steps/epoch; early stopping patience 2,
min_delta 0.0; stopped early at step 1200; best step 900 with val_loss 0.002287;
resumed exactly from step 1000 after session loss; train_seconds 6685.8;
non_finite_steps 0; selected adapter = best (SHA-256
`4428c0620e8fc4ad76c9de43101a6d23635f663702d4e0aaf6db81b01007cbc2`).

**Full 1.5B evaluation completed (`6adc4a0`):**
`ml/evaluation/results/p6-creative-qwen15b-qlora-v2-validation.json` and
`p6-creative-qwen15b-qlora-v2-independent-eval.json`; provenance
`ml/training/results/p6-creative-qwen15b-qlora-v2.eval.provenance.json`.
Synthetic diagnostics only: `acceptance_eligible_human_heldout=false`,
`a1_acceptance_status=fail`; D-09 thresholds unchanged.

| Evaluation | Cases (supported) | Schema | Exact supported (all) | E2E compile | Creative exact | Clarification P / R | Latency mean / p95 | Failed gates |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| Validation `p6-creative-v2` | 400 (333) | 0.991 | 0.9369 (0.885) | 0.991 | 276/293 | 1.0 / 0.975 | 19.196 s / 39.137 s | latency_p95 (> 15 s) |
| Independent `p6-creative-independent-v1` | 680 (608; 680 creative) | 0.9605 | 0.3882 (0.3691) | 0.9589 | 276/680 | 0.9318 / 0.9318 | 24.78 s / 61.875 s (model p95 57.822 s) | exact_match (< 0.85), latency_p95 (> 15 s) |

Both evaluations had 0 unsupported hallucinations and deterministic emitter 1.0
(333/333 validation; 608/608 independent). Validation quality checks (schema,
exact, unsupported, clarification, E2E, deterministic emitter) PASS;
`latency_p95` FAIL (limit 15 s), so `quality_thresholds_met=false`. Independent
evaluation failed `exact_match` (< 0.85) and `latency_p95` (> 15 s), so
`quality_thresholds_met=false`.

**3B trigger and pause (2026-12-24):** both 0.5B and 1.5B fail the quality gates
(0.5B triage failed `exact_match` 0.8471 and latency; 1.5B full independent
failed `exact_match` 0.3882 and latency; 1.5B triage had failed only latency and
was selected as triage winner). Therefore 3B fallback training was started on
2026-12-24 using `ml/training/configs/p6-creative-qwen3b-qlora-v2.json` with the
same shared recipe and resumable Colab workflow; it was then **cleanly paused at
the synced step-200 checkpoint**
(`ml/out/colab/p6-creative-qwen3b-qlora-v2/synced/checkpoints/step-200`,
preserved) to free the T4 for the Groq/Gemini front-end diagnostic experiment. 3B
training remains paused at that checkpoint pending owner stop/go (resumable;
no 3B result yet; no owner decision made now). Tooling milestones
`2d984eb` (chunked resume upload), `2039ddd`
(chunked adapter upload for eval) and `15128f9` (eval sync Windows lock
resilience) are committed; the full local suite passes (893 passed, 2026-12-24); Ruff, strict mypy (80 source files) and docs checks are clean.

### 4.6 Owner-directed Groq/Gemini front-end diagnostic (synthetic diagnostic only; not acceptance evidence)

Optional host-side query normalizer before the 1.5B SLM (not a UI layer; owner-
directed diagnostic, no threshold/acceptance changes). `ml/inference/groq_normalizer.py`
is a provider-configurable OpenAI-compatible normalizer with guardrails,
fallback and key-pool rotation; 5 Groq keys and 6 Gemini keys are stored outside
the repo (keys/secrets are never committed, logged or uploaded). Optional
evaluation plumbing: `--frontend-prompts` and frontend metadata in
`ml/evaluation/evaluate.py`, `ml/training/colab_eval.py` and
`ml/training/colab/remote_eval_bootstrap_template.py`, optional `router_version`
recorded by `evaluate.py`, configs
`ml/training/configs/p6-creative-qwen15b-qlora-v2-groq-frontend.json` and
`p6-creative-qwen15b-qlora-v2-hybrid-frontend.json`, and tests
`tests/language/test_groq_normalizer.py`,
`tests/language/test_hybrid_frontend.py` and
`tests/language/test_language_evaluation_harness.py`. Kaggle batch evaluation
template `ml/training/kaggle_eval_kernel_template.py` is delivered under the
dated D-20 amendment (Kaggle Notebooks T4 x2, owner, 2026-12-24); Colab
tooling/runbook remains existing tooling/fallback.

Recorded 60-case independent Groq smokes (`p6-creative-independent-v1`):

- First smoke (older prompt) was mixed: exact 30/60 vs baseline 27/60;
  schema/E2E 40/54 vs baseline 50/54.
- Refined prompt + canonical guardrails reran the 60-case smoke with
  `gpt-oss-120b`: exact 39/60 vs baseline 27/60; supported exact 37/54 vs
  baseline 25/54; schema/E2E 50/54 (same as baseline); unsupported
  hallucinations 0; deterministic emitter 1.0. Its front-end latency
  measurement included transient 429 waits (later fixed to measure API time and
  pass through structured/long prompts).
- Reports: `ml/evaluation/results/p6-creative-qwen15b-qlora-v2-groq-ind60-smoke-independent-eval.json`
  and `...-smoke-v2-independent-eval.json`, with eval provenance copies in
  `ml/training/results/p6-creative-qwen15b-qlora-v2-groq-ind60-smoke*.eval.provenance.json`.

**Full 1080-case Gemini normalization artifact completed:** model
`gemini-3.5-flash-lite`, prompt version `weave-groq-query-normalizer-1.0`,
1080 records (608 passthrough / 364 ok / 108 fallback / 0 errors), SHA-256
`fb7c5380af94aac3b16fc6b8753d15e93b8be36a7d170f50ff9f7616748bb5bd`. Artifact
location (gitignored):
`ml/out/p6-creative-qwen15b-qlora-v2-groq-frontend/frontend_prompts_full_gemini_v1.json`.

**Kaggle smoke and completed full Gemini evaluation:** the Kaggle smoke kernel
passed on 2x T4 (both validation and independent jobs returned rc=0; torch
2.6.0+cu124; `cuda_available=true`; 2x Tesla T4; pinned requirements, model
cache and frontend SHA verified). Private assets dataset:
`adityawagh1904/weave-p6-15b-gemini-eval-assets`. The full Kaggle kernel
`adityawagh1904/weave-p6-gemini-eval-full` **COMPLETED successfully**: elapsed
17168.3 s (~4h46m), 2x Tesla T4, torch 2.6.0+cu124, `cuda_available=true`; both
validation (400) and independent_eval (680) jobs returned rc=0. Report SHA-256:
validation `3dc286c33610059523cccee5d4abaca5e1a7a6cc419f55e336030e3bdcf63aee`;
independent `a5f7e4efcc952f6c99ff32ed9adb29aade634313105a4c9f312f0ae9316dcc1c`;
asset hashes: frontend `fb7c5380af94aac3b16fc6b8753d15e93b8be36a7d170f50ff9f7616748bb5bd`,
bundle `d5327ec5e61c816b6abbce59c6e89c53fc999cedace446f0917de60de504a39c`, adapter
`4428c0620e8fc4ad76c9de43101a6d23635f663702d4e0aaf6db81b01007cbc2`. Provenance:
`ml/training/results/p6-creative-qwen15b-qlora-v2-gemini-frontend.eval.provenance.json`;
reports:
`ml/evaluation/results/p6-creative-qwen15b-qlora-v2-gemini-frontend-validation.json`
and `...-gemini-frontend-independent-eval.json`.

**Final Gemini validation (400 cases, 333 supported, 293 creative):** schema
validity supported 0.8919, exact match supported 0.8108, exact all 0.7575, E2E
compile 0.8799, creative exact 246/293, unsupported hallucinations 0/27,
clarification precision 0.9070 / recall 0.975, deterministic emitter 1.0,
latency mean 20.761 s / p95 49.577 s (model p95 39.886 s), repair attempts
0:356 / 1:44, status errors 36 supported; frontend guardrail counts fallback 76 /
ok 176 / passthrough 148; `used_original_prompt_cases` 224;
`quality_thresholds_met=false`, `a1_acceptance_status=fail` (PASS
unsupported/clarification/emitter; FAIL schema/exact/E2E/latency).

**Final Gemini independent (680 cases, 608 supported, 680 creative):** schema
validity supported 0.9145, exact match supported 0.5411, exact all 0.5118, E2E
compile 0.8487, creative exact 427/680, unsupported hallucinations 0/28,
clarification precision 0.4878 / recall 0.9091 (40 false clarifications on ok
cases + 2 on unsupported; status confusion ok: clarify 40 / error 52 / ok 516;
clarify: clarify 40 / error 4; unsupported: clarify 2 / error 8 / unsupported
18), deterministic emitter 1.0, latency mean 25.505 s / p95 58.48 s (model p95
53.685 s), repairs 0:595 / 1:85; frontend guardrail counts fallback 32 / ok 188
/ passthrough 460; `used_original_prompt_cases` 492;
`quality_thresholds_met=false`, `a1_acceptance_status=fail` (PASS
unsupported/emitter; FAIL schema/exact/E2E/clarification precision/latency).
Baseline independent comparison: exact supported 0.3882 -> 0.5411 (+0.1529),
creative 276/680 -> 427/680 (+151), but schema 0.9605 -> 0.9145, E2E 0.9589 ->
0.8487, clarification precision 0.9318 -> 0.4878, latency p95 61.875 s -> 58.48
s. Full Gemini does **not** meet D-09 gates or the owner's 85-90% target
(independent exact 54.11%, clarification precision 48.78%).

**Deterministic hybrid router and official hybrid evaluation:**
`ml/inference/hybrid_frontend.py`
(`ROUTER_VERSION = weave-hybrid-router-1.0`) routes only guardrail-ok +
unstructured (not field list, <6 key=values, <=2000 chars) + creative-cue
prompts to normalized prompts; everything else keeps the original. Hybrid
artifact `frontend_prompts_full_hybrid_v1.json` has 1080 records (291 normalized
routes / 789 baseline routes); validation 400: 327 prompts identical to the
Gemini artifact and 73 `router_passthrough` cases revert to baseline; independent
680: 0 prompt differences (hybrid independent accuracy is identical to full
Gemini). Config
`ml/training/configs/p6-creative-qwen15b-qlora-v2-hybrid-frontend.json`; tests
`tests/language/test_hybrid_frontend.py`; `evaluate.py` records optional
`router_version`. Hybrid private Kaggle assets dataset
`adityawagh1904/weave-p6-15b-hybrid-eval-assets` was used.

The official hybrid kernel `adityawagh1904/weave-p6-hybrid-frontend-eval`
**COMPLETED successfully**: elapsed 16468.98 s (~4h35m), started
2026-12-24T12:32:00Z, finished 2026-12-24T17:06:29Z, 2x Tesla T4, torch
2.6.0+cu124, `cuda_available=true`; both validation (400) and independent_eval
(680) jobs returned rc=0. Frontend model `gemini-3.5-flash-lite`, prompt version
`weave-groq-query-normalizer-1.0`, router version `weave-hybrid-router-1.0`.
Report SHA-256: validation
`2be1a3f9283a6c64e3f4c85a814be57c4f2ec45a5e99d6ab8f6ea93f3271e5d3`;
independent `52f0f469b800c51f7607c0c9f38c7bb01791d0f9280103be77f773c5b86f7acc`;
asset hashes: frontend
`53e1b80a2ef032856e9883ddeaa475d1cb06c02f4f473086a4a01e7d596a8156`,
bundle `4204489283a557cec0ece8ee99dd2aacb18cfd60aff6b52cf0b435f80d1b0351`, adapter
`4428c0620e8fc4ad76c9de43101a6d23635f663702d4e0aaf6db81b01007cbc2`. Provenance:
`ml/training/results/p6-creative-qwen15b-qlora-v2-hybrid-frontend.eval.provenance.json`;
reports:
`ml/evaluation/results/p6-creative-qwen15b-qlora-v2-hybrid-frontend-validation.json`
and `ml/evaluation/results/p6-creative-qwen15b-qlora-v2-hybrid-frontend-independent-eval.json`. The official reports replace the
earlier offline reconstruction (whose validation accuracy matched official hybrid
exactly) as the authoritative hybrid result.

**Final official hybrid validation (400 cases, 333 supported, 293 creative):**
schema validity supported 0.9189, exact match supported 0.8468, exact all
0.8000, E2E compile 0.9129, creative exact 248/293, slot P/R/F1
8041/8095/8825 -> precision 0.9933 / recall 0.9112 / F1 0.9505, unsupported
hallucinations 0/27, clarification precision 0.9500 / recall 0.9500,
deterministic emitter 1.0, latency mean 19.480 s / p95 48.465 s (model p95
38.850 s), repair attempts 0:368 / 1:32, status confusion clarify: clarify 38 /
error 2; ok: clarify 2 / error 27 / ok 304; unsupported: unsupported 27;
frontend guardrail counts fallback 76 / ok 103 / passthrough 148 / router
passthrough 73; `used_original_prompt_cases` 297;
`quality_thresholds_met=false`, `a1_acceptance_status=fail` (PASS
unsupported/clarification/E2E/emitter; FAIL schema 0.9189 < 0.95, exact 0.8468 <
0.85, latency p95 48.465 > 15).

**Final official hybrid independent (680 cases, 608 supported, 680 creative):**
schema validity supported 0.9145, exact match supported 0.5411, exact all
0.5118, E2E compile 0.8487, creative exact 427/680, slot P/R/F1
16428/16753/18956 -> precision 0.9806 / recall 0.8666 / F1 0.9201, unsupported
hallucinations 0/28, clarification precision 0.4878 / recall 0.9091,
deterministic emitter 1.0, latency mean 24.520 s / p95 56.269 s (model p95
52.313 s), repair attempts 0:595 / 1:85, status confusion same as full Gemini
(ok: clarify 40 / error 52 / ok 516; clarify: clarify 40 / error 4;
unsupported: clarify 2 / error 8 / unsupported 18); frontend guardrail counts
fallback 32 / ok 188 / passthrough 460; `used_original_prompt_cases` 492;
`quality_thresholds_met=false`, `a1_acceptance_status=fail` (PASS
unsupported/emitter; FAIL schema/exact/E2E/clarification precision/latency).

**Comparison:** Hybrid validation improves over full Gemini (schema 0.8919 ->
0.9189, exact supported 0.8108 -> 0.8468, E2E 0.8799 -> 0.9129, creative
246/293 -> 248/293, clarification precision 0.9070 -> 0.9500) but remains below
the baseline validation report (schema 0.991, exact 0.9369, E2E 0.991, creative
276/293, clarification 1.0, p95 39.137 s). Hybrid independent equals full Gemini
accuracy (0 prompt differences; exact supported 0.5411 vs baseline 0.3882,
creative 427/680 vs 276/680, but schema 0.9145 vs 0.9605, E2E 0.8487 vs 0.9589,
clarification precision 0.4878 vs 0.9318, latency p95 56.269 s vs 61.875 s).
Neither full Gemini nor hybrid meets D-09 gates or the owner's 85-90% target.
No active Kaggle runs remain. Last observed GPU quota was 9.48 h used / 20.52 h
remaining (refresh 2026-12-26T00:00:00Z) at 2026-12-24 ~22:40 local.

The experiment is synthetic diagnostic only, does not meet D-09 gates or the
owner's 85-90% target, and must not be cited as acceptance evidence. 3B remains
paused at the synced step-200 checkpoint pending owner stop/go (preserved;
resumable; no owner decision made now; no 3B result).

## 5. Reproduce

```bash
uv run python ml/data_generation/generate_dataset.py
uv run python ml/data_generation/generate_independent_eval.py
uv run python ml/data_generation/validate_dataset.py \
  --dataset datasets/raw/p6-synthetic-v9/train.jsonl \
  --dataset datasets/raw/p6-synthetic-v9/validation.jsonl \
  --require-disjoint-groups
uv run python ml/data_generation/validate_dataset.py \
  --dataset datasets/raw/p6-synthetic-v9/train-stream.jsonl \
  --expected-split train
uv run python ml/data_generation/build_curriculum.py
uv run python ml/data_generation/build_selection_subset.py
uv run python ml/data_generation/export_review_packet.py

# D-21 creative v2 + independent creative diagnostic set (deterministic, ~10s)
uv run python ml/data_generation/generate_creative_v2.py
uv run python ml/data_generation/validate_dataset.py \
  --dataset datasets/raw/p6-creative-v2/train.jsonl \
  --dataset datasets/raw/p6-creative-v2/validation.jsonl \
  --require-disjoint-groups \
  --independent-dataset datasets/raw/p6-creative-independent-v1.jsonl \
  --manifest ml/data_generation/manifests/p6-creative-v2.manifest.json \
  --manifest ml/data_generation/manifests/p6-creative-independent-v1.manifest.json \
  --require-manifest-files

# Colab dry-run (native Windows-friendly; no network/colab CLI call)
.venv\Scripts\python.exe ml\training\colab_train.py \
  --config ml\training\configs\p6-creative-qwen05b-lora-smoke-v1.json \
  --dry-run
.venv\Scripts\python.exe ml\training\colab_train.py \
  --config ml\training\configs\p6-creative-qwen15b-qlora-smoke-v1.json \
  --dry-run
.venv\Scripts\python.exe ml\training\colab_train.py \
  --config ml\training\configs\p6-creative-qwen05b-lora-v2.json \
  --dry-run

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

Note: `p6-qwen05b-lora-v10` is a local continuation adapter that resumes from
the local (gitignored) `ml/out/p6-qwen05b-lora-v9` adapter; the v9 run's
config/report are retained for lineage. Raw datasets and adapters remain
gitignored under `datasets/raw/` and `ml/out/`. The D-21 local 100-step creative
smoke is diagnostic/pipeline-only evidence (underfit, not D-09/A1 evidence).
Real Colab T4 triage/full v2 workflow commands, including exact checkpoint
resume, split train/eval and resumable evaluation, are documented in
`ml/training/COLAB_TRAINING.md`; the completed full 1.5B run and evaluation are
tracked in `ml/training/results/` and `ml/evaluation/results/` (`fd3e838`,
`6adc4a0`), and the 3B fallback training started 2026-12-24 was cleanly paused at
the synced step-200 checkpoint (preserved; resumable; no 3B result yet; paused
pending owner stop/go, no owner decision made now); the Groq/Gemini front-end
diagnostic experiment has completed the full Gemini Kaggle evaluation (final
validation schema 0.8919 / exact 0.8108 / E2E 0.8799 / creative 246/293 /
unsupported 0/27 / clarification 0.9070 / emitter 1.0 / p95 49.577 s; final
independent schema 0.9145 / exact 0.5411 / E2E 0.8487 / creative 427/680 /
unsupported 0/28 / clarification 0.4878 / emitter 1.0 / p95 58.48 s; both
`quality_thresholds_met=false`, `a1_acceptance_status=fail`, fails D-09 gates
and 85-90% target), with the official hybrid evaluation completed (official validation
schema 0.9189 / exact 0.8468 / E2E 0.9129 / creative 248/293 / clarification 0.95
/ p95 48.465 s; official independent schema 0.9145 / exact 0.5411 / E2E 0.8487 /
creative 427/680 / clarification 0.4878 / p95 56.269 s; both
`quality_thresholds_met=false`, `a1_acceptance_status=fail`, fails D-09 gates
and 85-90% target); synthetic diagnostic only, not acceptance evidence; see
§4.6).
