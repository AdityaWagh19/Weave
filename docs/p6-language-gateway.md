# P6 — Natural-language instruction layer evidence (in progress)

Status: **In progress** — the deterministic language layer (T6.1, T6.2,
T6.6, T6.7) is implemented and tested locally; the dataset pipeline,
local-only model adaptation, held-out evaluation and D-09 model gate remain
outstanding. This page records the DesignSpec contract, deterministic DSL
emitter, baseline extractor, contained gateway and current limitations.
The normative language/IR contract is
[`language-and-ir.md`](language-and-ir.md); runtime flows are in
[`workflows.md`](workflows.md) §2; implementation lives in
`packages/language/src/weave_language`.

Last updated: 2026-12-19.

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
- Training is local-only (D-17): no cloud/remote runs, no full fine-tune, no
  from-scratch training, no 7B model, and thresholds are never lowered.

## 2. Implemented (T6.1 / T6.2 / T6.6 / T6.7)

| Task | Deliverable | Location |
|---|---|---|
| T6.1 | Versioned `DesignSpec` schema (`1.0`) with structure/variant/repeat/dimensions/parameters, yarn systems, constraints, loom target, transformations, assumptions, clarifications, unsupported items, notes and per-field provenance; JSON Schema export; strict `from_document`/`to_document`/hash/id/verify; normalization applying documented defaults and inferred D-11 derivations | `packages/language/src/weave_language/design_spec.py`, `tests/language/test_language_design_spec.py` |
| T6.2 | Deterministic bounded-vocabulary rule baseline and canonical `DesignSpec -> WEAVE DSL` emitter using frozen grammar/registry values; all emitted DSL compiles through the existing compiler; unsupported/ambiguous prompts returned as structured clarification/unsupported results | `baseline.py`, `emitter.py`, `tests/language/test_language_emitter.py` |
| T6.6 | `DesignSpecAdapter` protocol + `AdapterInfo`; contained timeout-safe `LanguageGateway`; bounded schema/DSL repair; deterministic vs optional model-authored DSL origin; `ModelRunProvenance` (`mr_` ID, model/adapter/prompt-template/decoding config, input/output hashes, latency, attempt); test `FakeAdapter`; no tools/authority | `adapter.py`, `tests/language/test_language_gateway.py` |
| T6.7 | DesignSpec -> deterministic DSL or gated model DSL -> parser/semantic/IR compile path; structured error/clarification/unsupported results; user-approved assumption recording in provenance before compile; fake adapter end-to-end tests and full P1–P5 vertical slice from NL prompt | `adapter.py`, `tests/language/test_language_integration.py` |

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
  `NLP_PROVIDER_UNAVAILABLE`.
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

## 3. Test evidence (current increment)

Last full local run: **746 passed** (19 in `tests/language`; the 727 existing
P0–P5 tests are unchanged); Ruff clean; strict mypy clean across 72 source files
in all eight package source trees; docs validation passes (35 Markdown files).

- `test_language_design_spec.py`: schema properties/immutability, normalization
  defaults/inferences/provenance, clarification/conflict/unsupported handling,
  yarn/constraint/loom/transformation validation, provenance requirement,
  document/hash/id roundtrip and negative tamper/type/schema tests.
- `test_language_emitter.py`: compilable DSL for all R1 families/variants,
  canonical determinism, yarn/constraint/loom/transform/metadata emission,
  escaping, all transform forms and malformed/non-emittable rejection.
- `test_language_gateway.py`: baseline supported/clarify/unsupported coverage,
  deterministic end-to-end gateway + ModelRun provenance/tamper, invalid
  candidate repair/exhaustion, timeout/input/adapter failure containment,
  model-DSL gating/repair/exhaustion and assumption approval.
- `test_language_integration.py`: NL prompt -> DesignSpec -> canonical DSL ->
  IR -> pattern validation -> draft/verification -> simulation final equality
  for all frozen R1 structures; unsupported/ambiguous prompts never compile or
  simulate.

## 4. Outstanding P6 work (not yet complete)

- **T6.3 dataset pipeline:** versioned synthetic generation per D-17 target
  (2,500–5,000 prompts), grouped splits/split hashes, negative/ambiguous/
  unsupported coverage, coverage report; 300–600 human-reviewed seeds and
  150–300 genuinely independent human-authored held-out prompts (cannot be
  fabricated as human-authored evidence).
- **T6.4/T6.5 local model benchmark/training:** benchmark/adapt the 0.5B first
  local-only (D-08/D-17); the P0 spike did not meet D-09 and remains
  inconclusive. No cloud/remote runs, full fine-tune, from-scratch training or
  7B model. Record config/seed/dataset hash/adapter/model card/peak memory.
- **T6.8 evaluation gate:** run the frozen harness on grouped held-out data,
  report schema validity, slot precision/recall/F1, exact match, compile
  success, unsupported hallucinations (0 accepted), clarification
  precision/recall, latency p95 (NFR-PERF-08) vs baseline, and record the
  threshold decision honestly.
- **T6.9 operations:** durable redaction/retention/logging policy and API
  rate/concurrency bounds land with P8; core containment already forbids tool
  access and does not log raw prompts by default.
- **Model-authored DSL** remains optional/disabled by default; only evaluated
  behind the same parser/semantic gates after model training/evaluation.

## 5. Reproduce

```bash
uv run pytest tests/language -q
uv run pytest -q
uv run ruff check .
uv run mypy packages/domain/src packages/dsl/src packages/compiler/src packages/patterns/src packages/validation/src packages/drafts/src packages/simulator/src packages/language/src
uv run python scripts/check_docs.py
```
