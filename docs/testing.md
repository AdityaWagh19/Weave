# WEAVE — Testing and Validation Strategy

Derived from SRS §17–18 and the acceptance gates in `requirements.md`. Tests are
the evidence that WEAVE's deterministic claims hold; a passing happy path is not
sufficient. Textile expected values require domain review before they are treated
as authoritative; DR-01..DR-10 domain review is Deferred (future scope) per D-22
(owner, 2026-12-24) and is not a current-phase blocker, so textile claims remain
provisional.

## 1. Test levels

| Level | Scope | Evidence |
|---|---|---|
| Unit | Parser rules, semantic checks, generators, DFA, matrix ops, draft grouping, state transitions | Automated test results |
| Component | NLP schema pipeline, compiler, draft generator, simulator | Component reports |
| Integration | IR → pattern → validation → draft → simulator; API + DB + artifact store | Artifact consistency checks |
| End-to-end | Prompt/manual spec → final simulated fabric | Reproducible scenario runs |
| Regression | Golden matrices, drafts, execution traces | Versioned golden comparison |
| Property-based | Invariants over generated inputs | Hypothesis reports/counterexamples |
| Metamorphic | Predictable relationships under transformations | Metamorphic assertions |
| Negative | Malformed/invalid/unsupported inputs | Structured diagnostics |
| Performance | Representative workloads | Benchmark report |
| Model evaluation | Held-out prompt/spec dataset | Metrics/error analysis |
| Security | Untrusted input/model isolation | Security test report |
| Visual | 2D/3D rendering and synchronization | Playwright/visual review |

## 2. Test environment

The reference development environment is documented in
`environment-and-training-profile.md` (Windows 11, i5-11320H, 8 GB RAM, GTX 1650
4 GB, Python 3.12, CUDA 12.1). Record the exact versions for every performance or
model run:

- OS/CPU/RAM/Python version; PostgreSQL version; artifact storage type.
- Browser/version/GPU/driver/display resolution for frontend tests.
- Model, quantization, adapter, inference mode, peak VRAM/RAM and latency for
  model tests.
- Fixed seeds for synthetic/property tests; deterministic fixtures for golden
  data.
- No network access for deterministic core tests; model tests use a fake adapter
  or a pinned local model.

Performance numbers without this record are not acceptance evidence (SRS §15.1).
Training is local-first (D-17 as amended by D-20/D-21); the training
hardware/config, dataset hash and (for optional synthetic/curriculum cloud runs)
pinned environment/provenance/cleanup record must be reported with every adapter.
Optional cloud-assisted LoRA/QLoRA training and synthetic-only evaluation sweeps
are allowed under D-20 for synthetic/curriculum data only; never upload
human-authored held-out prompts, human-reviewed seeds, private data or secrets.

## 3. Golden corpus

A version-controlled corpus under `tests/golden/` (implementation phase) contains
canonical examples for every frozen R1 structure and artifact:

```text
golden/
  dsl/            # valid and invalid programs, expected diagnostics
  ast/            # representative AST snapshots (or structural assertions)
  ir/             # canonical IR bytes/hash
  patterns/       # matrix, repeat, float metrics, generator metadata
  validations/    # positive/negative reports, cyclic boundary cases
  drafts/         # threading/tie-up/treadling/lift plan, reconstruction
  simulations/    # event traces (logical), final matrix/hash
  exports/        # DSL/JSON/CSV/PNG/SVG manifests
```

Each golden record includes:

- provenance note and textile convention/reference;
- generator/compiler/validator/simulator version;
- expected hash and, where practical, the canonical payload;
- expected float metrics and validation status;
- known limitations/assumptions.

Golden updates are explicit, reviewed changes. Do not auto-regenerate expected
outputs to make a failing test pass; investigate whether the behavior or the
expectation is wrong.

### Required structure coverage

- Plain 2×2 and an expanded repeat.
- Basket 2/2 (bounded definition).
- Twill 2/1, 2/2, 3/1 (and any additional frozen variants).
- Satin/sateen bounded variants (e.g., 5-end move 2, 8-end move 3) after domain
  review.
- Diamond and herringbone derivation examples.
- Broken twill only if implemented (`Should`).
- Negative: unknown structure, incompatible repeat, invalid parameter.

Each structure's golden matrix must be reviewed by someone with weaving knowledge.
Until then, tests verify internal consistency, not textile correctness.

## 4. Property-based testing

Use Hypothesis (or equivalent) for invariants over generated matrices/parameters:

1. Generated matrix dimensions match declared dimensions.
2. Repeat tiling preserves the base pattern at every tile.
3. Mirror twice restores the original matrix.
4. Rotate four quarter-turns restores the original (where dimensions/convention
   permit).
5. A reconstructed draft equals the source pattern when mapping succeeds.
6. A completed simulation matrix equals the compiled draft's expected matrix.
7. Illegal state transitions never commit a partial row: before beat-up no row is
   added; after beat-up only the whole already-committed row remains.
8. Canonical serialization/hash is stable for identical payloads.
9. Float validator: a run of `K` passes, `K+1` fails; cyclic/infinite edge cases
   do not produce false positives.
10. Symmetry validator agrees with a direct transformed-matrix comparison.
11. Draft shaft count equals the number of distinct column signatures (plus
    heddle-capacity splits), for the R1 model.
12. Treadle count equals the number of distinct lift sets (R1 one-treadle model).

Keep generators bounded; property tests must not create unbounded 256×256 matrices
by default. Use a small-size strategy plus targeted large tests.

## 5. Metamorphic testing

Check predictable relationships:

- Reversing twill direction produces the mirrored/direction-reversed expected
  structure, not an unrelated matrix.
- Mirroring a symmetric structure returns the same matrix.
- Tiling a base unit repeats the pattern and preserves float metrics at seams
  according to the selected boundary mode.
- Changing only yarn colours does not change interlacement topology.
- Rotating and transposing with axis metadata updated preserves the reconstructed
  topology under the documented convention.
- A draft realization and its direct lift plan reconstruct the same matrix.
- A simulation replay with the same versions/options produces the same final
  matrix/hash.

## 6. Negative and boundary testing

### DSL/compiler

- Malformed tokens, missing braces, duplicate declarations.
- Unknown/unsupported grammar major version.
- Unknown structure/parameter/field; silently ignored fields are a bug.
- Wrong types (string where integer required), invalid units, unitless density.
- Negative/zero/oversized repeat; NaN/infinity if representable.
- Unresolved colour/loom profile; conflicting constraints.
- Unsupported optional metadata warning vs execution-affecting error.

### Pattern/validation

- Repeat not tileable; declared repeat smaller than fundamental.
- Float exactly at limit; float over limit; cyclic boundary run.
- Warp-only and weft-only violations; different limits.
- Symmetry mismatch for each mode; odd/even dimensions.
- Unknown structure/variant; incompatible transform.
- Shaft/treadle shortage; heddle/reed limit if configured.
- Draft reference to nonexistent shaft/treadle; missing threading; duplicate end.
- Reconstructed matrix mismatch blocks simulation.
- Inconclusive conflict detection is not reported as valid.

### Simulation/API

- Command in wrong phase; step after completion; pause/resume races.
- Missing/corrupted draft; hash mismatch; profile version mismatch.
- Event replay duplicates; reconnect after retention; malformed sequence.
- Oversized request/body; unauthorized access if auth enabled.
- Model invalid JSON, invalid enum, invented DSL, timeout, repair exhaustion.

## 7. Model evaluation

Use a held-out, human-authored set plus grouped synthetic splits (SRS §6.7–6.9).
Human evidence/A1 acceptance evidence and DR-01..DR-10 domain review are
**Deferred (future scope)** per D-22 (owner, 2026-12-24), not active current-phase
blockers; A1 acceptance is not claimed/passed. Group splits by underlying pattern specification/template to prevent paraphrase
leakage.

| Metric | Definition | Gate (D-09, confirmed) |
|---|---|---|
| DesignSpec schema validity | Output parses against the versioned schema | ≥ 95% on supported held-out prompts |
| Slot precision/recall/F1 | Structure, repeat, colour, material, constraints | Report overall/by class; no separate hard gate |
| Exact spec match | Normalized DesignSpec fields exact on held-out examples | ≥ 85% |
| DSL syntax validity | Generated programs accepted by parser | 100% deterministic emitter; ≥ 95% model-authored |
| Semantic validity | Pass semantic checks | Same as syntax |
| End-to-end compile success | Produces valid IR | ≥ 90% on supported requests |
| Unsupported hallucination rate | Unsupported structures/params introduced | 0 accepted as supported (hard fail) |
| Clarification precision | Requests judged necessary | ≥ 80%; recall reported |
| Latency | Prompt → validated DSL on defined hardware | p95 ≤ 15 s (1.5B 4-bit), ≤ 8 s (0.5B), one repair; report model/quantization/hardware |

Also required:

- Error analysis by structure/parameter/ambiguity class.
- Held-out prompts not used in training or template generation.
- Dataset version, generation script, model/adapter version and decoding config
  recorded for reproducibility.
- Training config, seed, dataset hash, peak VRAM/RAM, hardware and training time
  recorded; a short smoke run precedes the full run.
- Dataset target: 2,500–5,000 synthetic baseline; D-21 delivered the expanded
  creative v2 corpus `p6-creative-v2` (17,355 synthetic records) and independent
  creative diagnostic set `p6-creative-independent-v1` (680 assistant-authored
  prompts, not acceptance-eligible). Human-reviewed (300–600) and held-out
  human-authored (150–300) budgets remain unchanged and 0 today; report actual
  counts. The owner deferred those acceptance-evidence items and A1 acceptance
  to future scope (D-22, 2026-12-24; not current-phase blockers; A1 acceptance
  not claimed/passed; never fabricated or uploaded). Synthetic, curriculum and
  assistant-authored diagnostic data are not acceptance-eligible.
- A no-model baseline (deterministic/few-shot) for comparison.
- No quality threshold is lowered to fit the local or cloud GPU. If a candidate
  misses the gate, improve the data/recipe, select the smallest passing model, or
  keep the deterministic emitter fallback without claiming the model gate passed.
  Local-only remains default/fallback; optional cloud-assisted LoRA/QLoRA training
  and synthetic-only eval sweeps are approved under D-20 for synthetic/curriculum
  data only (never human data/secrets) via Google Colab CLI/cloud GPU (existing
  tooling/fallback), and under the dated **D-20 amendment (owner, 2026-12-24)**
  via Kaggle Notebooks T4 x2 (approx. 30 GPU-h/week, 12h sessions) for long
  synthetic-only runs; Kaggle credentials/API keys stay outside the repo and
  datasets/kernels stay private with manifest/hash verification;
  never upload human-authored held-out prompts, human-reviewed seeds,
  private/user data, secrets, API keys or Kaggle/OAuth tokens; local inference is
  first-class, LoRA/QLoRA only, the deterministic core stays offline and
  7B+ requires a separate explicit owner decision; D-09 thresholds unchanged.
  Colab tooling/runbook/configs
  and dry-runs are delivered; real Colab T4 v1 smokes and clean 0.5B/1.5B v2
  triage diagnostics completed (1.5B selected winner on quality; both triage
  runs fail T4 latency p95 gate; synthetic diagnostics only). Full 1.5B
  training (`fd3e838`) and evaluation (`6adc4a0`) completed on synthetic
  diagnostics (`acceptance_eligible_human_heldout=false`,
  `a1_acceptance_status=fail`, D-09 thresholds unchanged): validation (400
  cases, 333 supported) schema 0.991, exact 0.9369 (exact all 0.885), E2E 0.991,
  creative 276/293, 0 unsupported hallucinations, clarification 1.0/0.975,
  deterministic emitter 1.0, latency mean 19.196 s / p95 39.137 s — quality
  checks PASS except `latency_p95` (> 15 s), `quality_thresholds_met=false`;
  independent (680 cases, 608 supported, 680 creative) schema 0.9605, exact
  0.3882 (exact all 0.3691), E2E 0.9589, creative 276/680, 0 unsupported
  hallucinations, clarification 0.9318/0.9318, deterministic emitter 1.0,
  latency mean 24.78 s / p95 61.875 s (model p95 57.822 s) — failed
  `exact_match` (< 0.85) and `latency_p95` (> 15 s),
  `quality_thresholds_met=false`. Both 0.5B and 1.5B fail quality gates, so 3B
  fallback training started 2026-12-24 and was cleanly paused at the synced
  step-200 checkpoint (preserved; resumable; no 3B result yet) to free the T4 for
  the owner-directed Groq/Gemini front-end diagnostic experiment (optional
  host-side query normalizer before the 1.5B SLM, not UI; synthetic diagnostic
  only, not acceptance evidence; no threshold/acceptance changes). Two 60-case
  Groq smokes are recorded; the full 1080-case Gemini normalization artifact
  completed (`gemini-3.5-flash-lite`, prompt version
  `weave-groq-query-normalizer-1.0`, 1080 records: 608 passthrough / 364 ok /
  108 fallback / 0 errors, SHA-256
  `fb7c5380af94aac3b16fc6b8753d15e93b8be36a7d170f50ff9f7616748bb5bd`); the
  Kaggle 2x T4 smoke passed; the full Kaggle Gemini kernel completed
  successfully (elapsed 17168.3 s / ~4h46m; both jobs rc=0) with final
  validation schema 0.8919 / exact supported 0.8108 / exact all 0.7575 / E2E
  0.8799 / creative 246/293 / unsupported 0/27 / clarification precision 0.9070 /
  recall 0.975 / emitter 1.0 / latency mean 20.761 s / p95 49.577 s (model p95
  39.886 s) and final independent schema 0.9145 / exact supported 0.5411 / exact
  all 0.5118 / E2E 0.8487 / creative 427/680 / unsupported 0/28 /
  clarification precision 0.4878 / recall 0.9091 / emitter 1.0 / latency mean
  25.505 s / p95 58.48 s (model p95 53.685 s); both
  `quality_thresholds_met=false`, `a1_acceptance_status=fail`, failing D-09
  gates and 85-90% target. The deterministic hybrid router is prepared (1080
  records: 291 normalized / 789 baseline routes); **Official hybrid evaluation COMPLETED** (`adityawagh1904/weave-p6-hybrid-frontend-eval`, elapsed 16468.98 s / ~4h35m, 2x Tesla T4, both validation 400 and independent 680 jobs rc=0; reports/provenance recorded): final validation schema 0.9189 / exact 0.8468 / E2E 0.9129 / creative 248/293 / clarification 0.95 / p95 48.465 s; final independent schema 0.9145 / exact 0.5411 / E2E 0.8487 / creative 427/680 / clarification 0.4878 / p95 56.269 s; both `quality_thresholds_met=false`, `a1_acceptance_status=fail` (fails D-09 gates and 85-90% target; hybrid validation below baseline, independent accuracy identical to full Gemini; no active Kaggle runs remain).
  Human
  data/A1 acceptance evidence and DR-01..DR-10 domain review are
  Deferred (future scope) per D-22 (not current-phase blockers; A1 acceptance
  not claimed/passed).
  Tests pass locally including v2 dataset, Colab tooling, creative layer and
  normalizer/hybrid/eval-harness tests;
  tooling milestones `2d984eb` (chunked resume upload), `2039ddd` (chunked
  adapter upload for eval) and `15128f9` (eval sync Windows lock resilience) are
  committed; the full local suite passes (893 passed, 2026-12-24); Ruff, strict mypy (80 source files) and docs checks are clean. Evaluation tests explicitly cover the 180 s
  timeout control, resumable evaluation state, optional `--frontend-prompts`/
  `router_version` metadata and Kaggle eval plumbing (`ml/training/kaggle_eval_kernel_template.py`).

## 8. End-to-end acceptance scenarios

From SRS §17.6, with concrete evidence:

| Scenario | Expected result | Evidence |
|---|---|---|
| Valid plain weave request | DSL, IR, matrix, draft, simulation succeed; final matrix matches | E2E run + hashes |
| Valid twill request | Correct progression/repeat; draft maps to dobby profile | Golden + E2E |
| Excessive float request | Validator identifies exact run, status invalid | Validation report |
| Ambiguous request | Clarification or explicit approved assumption | DesignSpec provenance |
| Unsupported weave | Unsupported capability; no fabricated valid program | API error |
| Incompatible loom profile | Draft fails with shaft/treadle diagnostic | Capability report |
| Illegal simulation transition | Fault; no partial row (before beat-up: no new row; after beat-up: whole committed row remains, cycle incomplete) | Event/state diff |
| Corrected pattern (`Should`) | Candidate passes hard constraints and is recompiled/revalidated | Correction report |

Add R1 integration scenarios:

- Reload an accepted design and re-simulate with recorded versions; hashes match.
- Export `.weave`/JSON; re-import DSL and reproduce the IR/pattern.
- 2D/3D views show the same phase/pick as the backend; reconnect mid-run.
- Browser without WebGL still inspects matrix/draft/validation.

## 9. Performance testing

Benchmark against NFR-PERF-01..08 on the recorded reference environment:

| ID | Workload | Target |
|---|---|---|
| PERF-01 | Parse/semantic ≤ 10 KB DSL | ≤ 500 ms |
| PERF-02 | Pattern ≤ 64×64 repeat | ≤ 1 s |
| PERF-03 | Validation ≤ 256×256 | ≤ 2 s |
| PERF-04 | Draft within configured bound | ≤ 5 s |
| PERF-05 | Simulation ≥ 100 picks step mode + accelerated | functional + timing |
| PERF-06 | 2D 256×256 responsiveness | defined interaction threshold |
| PERF-07 | 3D reference scene | 30 FPS target, documented scene |
| PERF-08 | Model inference | reported separately |

Also test worst-case configured limits, event volume, reconnect replay, and
artifact load/save. Record medians/p95 and hardware; a single fast run is not a
benchmark.

## 10. Security and isolation testing

- DSL parser receives shell/code/template/path-like content; no execution/I/O.
- Model output contains invalid JSON, extra fields, giant payloads, prompt
  injection; rejected/contained, no tool access.
- Request/body/matrix/repeat/event limits enforced.
- SQL injection attempts via IDs/names; ORM/parameterization holds.
- Artifact hash mismatch/tampering detected; corrupted artifacts refused.
- Rate limits on inference/simulation (if exposed).
- Secrets absent from logs/errors/exports.
- If auth enabled: project/artifact authorization boundaries tested.

## 11. Visual and synchronization testing

- 2D matrix/draft: deterministic screenshots for fixed data/viewport; pixel
  tolerance documented; validation highlights at correct coordinates.
- 3D: deterministic camera/scene fixture; screenshot comparison tolerant to GPU
  variation, plus state assertions (phase, pick, shaft positions).
- Sync: compare UI-displayed phase/pick to backend state after each event; pause/
  step/resume; reconnect.
- Accessibility: keyboard operation, text/symbol status, non-WebGL fallback,
  colour-independent validation cues.
- Performance: frame-rate sampling on the reference scene; document degradation.

WebGL screenshot tests can be flaky. Prefer state/DOM assertions for correctness
and screenshots for regression evidence, not as the sole acceptance criterion.

## 12. Reliability/recovery testing

- Failed model call leaves existing design/artifacts unchanged.
- Failed compile creates no draft.
- Failed validation is never reported as success.
- Simulator fault preserves last committed state; no partial pick.
- Process restart: reload persisted run/events or mark interrupted; replay from
  snapshot; do not claim completion.
- Backup/restore: restore DB + artifact store; reload accepted design; re-simulate
  with recorded versions; compare hashes.
- Concurrent commands to one simulation are serialized and deterministic.

## 13. CI and definition of test completion

CI stages:

1. Lint/format/typecheck (backend + frontend).
2. Unit + property tests (fast, no external services).
3. Golden/regression tests.
4. Integration tests with PostgreSQL/artifact store (containerized).
5. Frontend build + unit + Playwright smoke/visual (where available).
6. Optional model evaluation job (pinned model/adapter, not on every commit by
   default).
7. Performance/security jobs on a schedule or release branch.

A phase is not complete until its required tests pass and the results are linked
from `progress.md`/the phase plan. A test that cannot run in CI must have a
documented manual procedure and evidence.

## 14. Traceability to acceptance gates

| Gate | Tests |
|---|---|
| A1 Language | Model evaluation, schema/negative, E2E prompts |
| A2 Compiler | Grammar/golden IR/negative diagnostics |
| A3 Pattern | Golden matrices, property/metamorphic, reproducibility |
| A4 Validation | Positive/negative corpus, cyclic float, symmetry/repeat/conflict |
| A5 Draft | Reconstruction, capability, shaft/treadle limits |
| A6 Simulator | State machine, illegal transitions, completion/final matrix, replay |
| A7 Visualization | UI/visual, state sync, accessibility, performance |
| A8 Reproducibility | Hash stability, reload/re-simulate, version recording |
| G9 Integration/data | API/DB/artifact/export E2E, recovery |
| G10 Quality/ops | Performance, security, docs/release checklist |

All numeric criteria in D-09 are confirmed. The test reports the measured value;
release cannot claim a gate until the measured evidence meets the threshold on the
documented reference environment.
