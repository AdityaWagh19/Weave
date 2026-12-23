# P6 — Natural-language instruction layer evidence

Status: **In progress — implementation complete locally; diagnostic D-09 gates
pass on the assistant-authored diagnostic v1 set; A1 human-authored held-out gate
pending.** The deterministic language layer (T6.1, T6.2, T6.6, T6.7), dataset
pipeline (T6.3), local-first model adaptation (T6.4/T6.5; optional
cloud-assisted synthetic/curriculum training approved under D-20, Colab
tooling/runbook/configs delivered and dry-run verified, real Colab T4 v1 smokes
and clean 0.5B/1.5B v2 triage complete, 1.5B selected triage winner and full
winner run in progress, 3B not started), frozen evaluation
harness (T6.8) and language-layer safety/privacy controls (T6.9) are implemented
and locally tested. Human-reviewed seeds (300–600) and human-authored held-out
prompts (150–300) are not present and cannot be fabricated; the P0/P6
diagnostic sets are explicitly non-human evidence. See
[`p6-dataset-and-evaluation.md`](p6-dataset-and-evaluation.md),
[`p6-model-card.md`](p6-model-card.md) and
[`p6-operations-privacy.md`](p6-operations-privacy.md). This page records the
DesignSpec contract, deterministic DSL emitter, baseline extractor, contained
gateway and current limitations. The normative language/IR contract is
[`language-and-ir.md`](language-and-ir.md); runtime flows are in
[`workflows.md`](workflows.md) §2; implementation lives in
`packages/language/src/weave_language`.

Last updated: 2026-12-23.

## 1. Scope and NL instruction rules

P6 treats natural language strictly as a **front-end instruction layer**: it
extracts a schema-validated, provenance-aware `DesignSpec` and never becomes an
authority for textile correctness or a bypass around the compiler/validator.

- Every value carries provenance: `explicit` (stated by the input),
  `inferred` (derived from frozen domain registries/rules, with rationale) or
  `defaulted` (documented structural defaults only; no invented repeat or
  feature without a documented default).
- Missing required fields, ambiguity and conflicts produce structured
  `Clarification` objects (`question`, `field`, `reason`, candidates); the
  gateway does not compile them.
- Out-of-registry structures/parameters produce an explicit `UnsupportedItem`
  list and `status = "unsupported"`; unsupported requests are never accepted as
  supported.
- The deterministic DSL emitter from a validated DesignSpec is the guaranteed
  production path (D-07); model-authored DSL remains optional, behind the same
  parser/semantic/compiler gates and bounded repair.
- Model/adapter output is untrusted data: schema/type/containment checks,
  timeouts, bounded repair attempts (default 1 additional attempt), no tools,
  database, filesystem, shell or secrets access, no raw prompt logging by
  default. The model cannot mutate canonical design artifacts or bypass
  validation.
- Training: D-17 local-only default/fallback, as amended by D-20 (2026-12-21)
  to allow optional cloud-assisted LoRA/QLoRA training and synthetic-only
  evaluation sweeps for synthetic/curriculum data only (never human-authored
  held-out prompts, human-reviewed seeds, private/user data or secrets; local
  inference first-class; 7B+ requires a separate explicit owner decision).
  No full fine-tune, no from-scratch training, and thresholds are never lowered.
  D-21 (datasets/tooling/local smoke and real Colab v1 smoke/v2 triage complete;
  1.5B selected triage winner; full winner run in progress; 3B not started)
  delivered `p6-creative-v2`/`p6-creative-independent-v1`, configs/runbook, a
  local 100-step pipeline smoke (underfit, not quality evidence) and clean
  0.5B/1.5B v2 triage diagnostics on the consistent Qwen2.5-Instruct ladder (both
  fail T4 latency p95 gate; synthetic diagnostics only).

## 2. Implemented (T6.1–T6.9)

| Task | Deliverable | Location |
|---|---|---|
| T6.1 | Versioned `DesignSpec` schema (`1.0`) with structure/variant/repeat/dimensions/parameters, yarn systems, constraints, loom target, transformations, assumptions, clarifications, unsupported items, notes and per-field provenance; JSON Schema export; strict `from_document`/`to_document`/hash/id/verify; normalization applying documented defaults and inferred D-11 derivations | `packages/language/src/weave_language/design_spec.py`, `tests/language/test_language_design_spec.py` |
| T6.2 | Deterministic bounded-vocabulary rule baseline and canonical `DesignSpec -> WEAVE DSL` emitter using frozen grammar/registry values; all emitted DSL compiles through the existing compiler; unsupported/ambiguous prompts returned as structured clarification/unsupported results | `baseline.py`, `emitter.py`, `tests/language/test_language_emitter.py` |
| T6.6 | `DesignSpecAdapter` protocol + `AdapterInfo`; contained timeout-safe `LanguageGateway`; bounded schema/DSL repair; deterministic vs optional model-authored DSL origin; `ModelRunProvenance` (`mr_` ID, model/adapter/prompt-template/decoding config, input/output hashes, latency, attempt); test `FakeAdapter`; no tools/authority | `adapter.py`, `tests/language/test_language_gateway.py` |
| T6.7 | DesignSpec -> deterministic DSL or gated model DSL -> parser/semantic/IR compile path; structured error/clarification/unsupported results; user-approved assumption recording in provenance before compile; fake adapter end-to-end tests and full P1–P5 vertical slice from NL prompt | `adapter.py`, `tests/language/test_language_integration.py` |
| T6.3 | Versioned grouped synthetic dataset generator (`p6-synthetic-v9`: 3,647 records / 265 groups; 1,060-record compact stream), record/provenance/leakage validator, human-authored/reviewed import contract, review worksheet, curriculum/selection builders and independent diagnostic set (non-human) | `ml/data_generation/`, `ml/data_generation/manifests/`, [`p6-dataset-and-evaluation.md`](p6-dataset-and-evaluation.md) |
| T6.4/T6.5 | Historical local v10: Qwen2.5-0.5B-Instruct LoRA adapter training (FP16 base, FP32 LoRA r16; final v10 run 309 steps from v9, peak memory/time recorded; 1.5B/SmolLM2 smoke crashes on 4 GB VRAM/8 GB RAM documented) and model card; diagnostic D-09 gates pass on the independent assistant-authored v1 set | `ml/training/`, [`p6-model-card.md`](p6-model-card.md) |
| D-21 (follow-on) | Creative dataset v2 `p6-creative-v2` (17,355 records), independent creative diagnostics `p6-creative-independent-v1` (680 prompts/170 disjoint groups, not acceptance-eligible), Colab tooling/runbook and smoke/full configs for consistent Qwen2.5-Instruct 0.5B/1.5B/3B, dry-run safety/hash verification, local 100-step pipeline smoke on `p6-creative-v1` (underfit, not quality evidence), and real Colab T4 v1 smokes/clean 0.5B/1.5B v2 triage (1.5B selected triage winner; full winner run in progress; both triage runs fail T4 latency; synthetic diagnostics only) | `ml/data_generation/generate_creative_v2.py`, `ml/data_generation/manifests/`, `ml/training/COLAB_TRAINING.md`, `ml/training/colab_train.py`, `ml/training/colab_eval.py`, `ml/training/configs/p6-creative-*`, `tests/language/test_language_creative_v2_dataset.py`, `tests/training/test_colab_training.py` |
| T6.6 (local) | `ml/inference/local_hf_adapter.py` contained local HF/PEFT adapter implementing the same contract, lazy ML imports, greedy decoding, local-only model cache, optional model-DSL flag disabled by default | `ml/inference/local_hf_adapter.py`, `tests/language/test_language_local_adapter.py` |
| T6.8 | Frozen evaluation harness with D-09 threshold checks, by-category metrics/error mismatch analysis, provenance eligibility (`acceptance_eligible_human_heldout`) and committed baseline/model reports | `ml/evaluation/evaluate.py`, `ml/evaluation/results/`, [`p6-dataset-and-evaluation.md`](p6-dataset-and-evaluation.md) |
| T6.9 | Input/timeout/concurrency/rate-limit bounds, bounded provider retries/backoff, prompt-injection/malformed-output containment tests, no raw prompt logging/hashes only, secret-safe error messages, degraded baseline/manual path; API middleware remains P8 | `adapter.py`, `ml/inference/local_hf_adapter.py`, [`p6-operations-privacy.md`](p6-operations-privacy.md), `tests/language/test_language_safety.py` |

### DesignSpec schema summary

`DesignSpec` document (`schema_version = "1.0"`) fields:

```text
design_spec_id (derived "ds_" + 24 hex; omitted from identity),
schema_version, design_id, status ("ok"|"clarify"|"unsupported"),
structure (plain|basket|twill|satin|diamond|herringbone|null),
variant, repeat {warp,weft}|null, dimensions {warp,weft}|null,
parameters {structure parameters}, yarn_systems {warp,weft},
constraints {max_float_warp, max_float_weft, symmetry,
             require_periodic_repeat, max_shafts, max_treadles},
loom_target {profile, shafts, treadles, heddle_capacity,
             reed_width_cm, max_picks, max_repeat,
             supports_direct_lift_plan, supports_treadle_tie_up},
transformations [{operation,value}], assumptions
[{field,rationale,approved}], clarifications
[{question,field,reason,candidates}], unsupported
[{item,reason,supported}], provenance {field_path: {source,rationale}},
notes
```

Documented normalization defaults/inferences (frozen D-11 semantics):

- `plain`: variant `plain` defaulted, repeat `2x2` defaulted; repeat must be
  even >= `2x2`.
- `basket`: variant `2/2` defaulted, repeat `4x4` defaulted; repeat multiple of
  `4x4`.
- `twill`: variant required unless derivable from `warp_over`/`weft_over`;
  float counts inferred from variant (`2/2`, `2/1`, `3/1`), `step = 1`
  defaulted, `direction = right` defaulted, repeat defaulted to the structural
  period and must be a whole multiple; unsupported step/variant -> unsupported.
- `satin`: variant required or derived from `move`; `move` inferred from variant
  (`5-end -> 2`, `8-end -> 3`), `face = warp` defaulted, repeat exactly
  `5x5`/`8x8`; conflicts/invalid repeats -> clarification.
- `diamond`: base `twill` defaulted, variant required, repeat defaulted to
  `2n x 2n`; `herringbone`: block `4` defaulted, repeat defaulted to `2b x n`;
  explicit repeats must be whole multiples of their structural unit.
- `status = ok` requires no clarifications/unsupported items and provenance for
  all set structure/parameter fields; `clarify` requires clarification objects;
  `unsupported` requires unsupported items.

### Baseline extraction and emitter

`BaselineAdapter` is a transparent deterministic floor over the documented R1
vocabulary (structures, twill ratios, satin ends/move/face, repeats,
dimensions, step/direction/block, simple materials/colours/density,
constraints) and returns structured clarification/unsupported results for
missing/conflicting/out-of-registry requests. It is not a general NLU model; it
provides a reference path and fallback independent of model quality.

`emit_dsl(spec)` requires an `ok`, emittable DesignSpec and produces canonical,
deterministic DSL using the frozen grammar: yarn blocks (density units,
palette/hex colours), structure declaration with typed fields, constraints,
ordered transformations, loom dobby block and metadata notes, with JSON-style
escaping. Emitted DSL is compiled in tests for every R1 structure and all
supported transforms; emitter never performs semantic bypasses.

### Gateway containment and provenance

`LanguageGateway(options)`:

- Normalizes prompt whitespace and rejects non-string/empty/oversized input
  (default max 4000 chars) with structured `NLP_INVALID_INPUT` diagnostics.
- Calls the adapter through a bounded timeout (default 15 s) in a worker thread;
  timeouts produce `NLP_MODEL_TIMEOUT` errors. Adapter exceptions produce
  `NLP_PROVIDER_UNAVAILABLE` with secret-safe messages; optional bounded
  provider retries/backoff (`max_provider_retries` 0..3, `retry_backoff_seconds`)
  and configurable concurrency/rate limits (`max_concurrent_calls`,
  `max_calls_per_minute`) return structured `NLP_CONCURRENCY_EXCEEDED` /
  `NLP_RATE_LIMITED` errors.
- Validates candidate documents strictly (allowed fields, types, registry
  membership, `status = ok` consistency); malformed candidates produce
  `NLP_SCHEMA_INVALID` and are retried at most `max_repair_attempts` (default 1,
  max 3) with previous diagnostics in context. Repair loops are bounded and
  never indefinite.
- Interprets clarification/unsupported results without emitting DSL/IR.
- `interpret_and_compile` uses the deterministic emitter by default; optional
  `model_dsl=True` requires `adapter.generate_dsl`, compiles the model-authored
  DSL through the normal parser/semantic checks and retries invalid output at
  most the bounded repair count before returning a structured error. It never
  bypasses validation.
- `ModelRunProvenance` records model ID/version, adapter version, prompt template
  version, decoding config, provider, input/output SHA-256 hashes, integer
  latency ms, attempt and deterministic `mr_` run ID. Prompt text is not stored
  in results; only its hash and hashes of model output are recorded.
- `approve_assumption(spec, field, rationale)` marks an assumption approved and
  updates field provenance before compilation.

## 3. Test evidence

Last full local suite: **766 passed** (all P0–P5 tests unchanged; P6 language/dataset/evaluation/local-adapter/safety tests added); Ruff clean; strict mypy clean
across all package source trees; docs validation passes.

- `tests/language/test_language_design_spec.py`: schema properties/immutability,
  normalization defaults/inferences/provenance, clarification/conflict/
  unsupported handling, yarn/constraint/loom/transformation validation,
  provenance requirement, document/hash/id roundtrip and negative tamper/type/
  schema tests.
- `tests/language/test_language_emitter.py`: compilable DSL for all R1
  families/variants, canonical determinism, yarn/constraint/loom/transform/
  metadata emission, escaping, all transform forms and malformed/non-emittable
  rejection.
- `tests/language/test_language_gateway.py`: baseline supported/clarify/
  unsupported coverage, deterministic end-to-end gateway + ModelRun provenance/
  tamper, invalid candidate repair/exhaustion, timeout/input/adapter failure
  containment, model-DSL gating/repair/exhaustion and assumption approval.
- `tests/language/test_language_integration.py`: NL prompt -> DesignSpec ->
  canonical DSL -> IR -> pattern validation -> draft/verification -> simulation
  final equality for all frozen R1 structures; unsupported/ambiguous prompts
  never compile or simulate.
- `tests/language/test_language_model_contract.py`,
  `test_language_local_adapter.py`: shared prompt/target contract, explicit-only
  target round-trip, JSON extraction, local adapter contract with injectable
  backend and gateway repair/disable-default behavior without ML imports.
- `tests/language/test_language_dataset_pipeline.py`,
  `test_language_evaluation_harness.py`: generated dataset size/grouping/
  reproducibility/negative balance, provenance enforcement, human import
  rejection of missing author/reviewer, synthetic-report diagnostic-only gate.
- `tests/language/test_language_safety.py`: rate limit, non-blocking
  concurrency bound, prompt-injection/malicious output rejection, oversized
  input, secret redaction in error messages, bounded provider retry/backoff,
  rate-window expiry and degraded baseline path.

## 4. Outstanding P6 work and honest gate status

- **Human-authored held-out corpus (150–300) and human-reviewed seeds
  (300–600):** required by D-17; counts are **0** in this repository. Raw
  synthetic and independent diagnostic sets explicitly set `human_authored:
  false`; `ml/data_generation/validate_dataset.py --require-human-authored`
  rejects relabeling. A 300-prompt review worksheet is exported locally by
  `ml/data_generation/export_review_packet.py`; a human reviewer must sign
  decisions, and a human author must author the independent held-out set.
- **A1 acceptance gate:** the local adapter passes every D-09 quality gate on
  the assistant-authored independent diagnostic set (`p6-independent-eval-v1`,
  129 prompts: schema 0.975, exact supported 0.9375, E2E compile 0.950,
  clarification precision 0.923, latency p95 5.700 s, unsupported
  hallucinations 0/25, deterministic emitter 100%; see
  [`p6-dataset-and-evaluation.md`](p6-dataset-and-evaluation.md) and
  [`p6-model-card.md`](p6-model-card.md)). That report is marked
  `acceptance_eligible_human_heldout = false` because the set is
  assistant-authored, not human-authored. P6 remains **In progress** until the
  selected adapter is evaluated on the human-authored held-out set without
  threshold changes.
- **Models not selected as final:** Qwen2.5-1.5B-Instruct / SmolLM2-1.7B remain
  P0 benchmarked alternatives; 1.5B QLoRA has no 4 GB VRAM margin and local
  1.5B/SmolLM2 smoke loads crashed under the 8 GB RAM limit, so the documented
  fallback selects 0.5B (D-08/D-17).
- **Model-authored DSL:** optional and disabled by default (D-07); the
  deterministic emitter is the guaranteed path.
- **API exposure (P8):** endpoint-level rate-limit middleware, durable
  retention/redaction policy enforcement and auth remain P8; core bounds are
  ready in the gateway options.

## 5. Reproduce

```bash
uv run pytest tests/language -q
uv run pytest -q
uv run ruff check .
uv run mypy packages/domain/src packages/dsl/src packages/compiler/src packages/patterns/src packages/validation/src packages/drafts/src packages/simulator/src packages/language/src
uv run python scripts/check_docs.py

# local P6 dataset + evaluation (adapter remains gitignored)
uv run python ml/data_generation/generate_dataset.py
uv run python ml/data_generation/build_curriculum.py
uv run python ml/data_generation/build_selection_subset.py
uv run python ml/data_generation/generate_independent_eval.py
uv run python ml/data_generation/validate_dataset.py \
  --dataset datasets/raw/p6-synthetic-v9/train.jsonl \
  --dataset datasets/raw/p6-synthetic-v9/validation.jsonl \
  --require-disjoint-groups
uv run python ml/evaluation/evaluate.py --adapter baseline \
  --dataset datasets/raw/p6-independent-eval-v1.jsonl \
  --output ml/evaluation/results/baseline-independent-eval-v1.json
```

Full training and local-inference commands are in
[`p6-dataset-and-evaluation.md`](p6-dataset-and-evaluation.md) §5 and
`ml/README.md`.
