# 05 — Evaluation and Testing

Status: R1 local release candidate `0.1.0` (tag `v0.1.0-rc1` on the original P9
baseline `3e0918c`; frontend revamp and documentation consolidation follow on
`main`). P0–P9 are Done locally. A1 language acceptance, human data and
DR-01..DR-10 domain review remain **Deferred (future scope)** and are not
claimed or passed (D-22). Textile formulas and golden data remain
**provisional** until that domain review resumes.

Related: [01-project-overview.md](01-project-overview.md),
[03-implementation-review.md](03-implementation-review.md),
[04-language-and-compiler.md](04-language-and-compiler.md),
[06-operations-and-reproducibility.md](06-operations-and-reproducibility.md),
[07-security-and-privacy.md](07-security-and-privacy.md),
[08-release-and-demo.md](08-release-and-demo.md).

## 1. Testing strategy

Tests are the evidence that WEAVE's deterministic claims hold; a passing happy
path is not sufficient. The strategy combines unit, component, integration,
end-to-end, regression (golden), property-based, metamorphic, negative,
performance, security, visual and model-evaluation layers.

| Level | Scope | Primary evidence |
|---|---|---|
| Unit | Parser rules, semantic checks, generators, float DFA, matrix ops, draft grouping, simulator state transitions, workspace utilities | `tests/domain`, `tests/dsl`, `tests/compiler`, `tests/patterns`, `tests/validation`, `tests/drafts`, `tests/simulator`, `tests/design`, `apps/web` Vitest |
| Component | Language schema/emitter/gateway, compiler, pattern engine, validator, draft generator, simulator, creative lowering/preview/session | Per-package suites under `tests/` |
| Integration | IR → pattern → validation → draft → simulator; API + SQLite + content-addressed artifact store; exports; backup/restore; restart recovery; P6 training/evaluation tooling | `tests/api`, `tests/hardening`, `tests/training`, `scripts/demo.py`, `scripts/reproducibility_check.py` |
| End-to-end | Prompt → DesignSpec → DSL → IR → matrix → validation → draft → simulation → preview/exports; browser workspace against live API/WebSocket | `tests/api`, `tests/language`, `tests/design`, `scripts/demo.py`, Playwright E2E |
| Regression | Golden DSL/IR/structures/validations/drafts/simulations | `tests/golden` + golden files under `tests/golden/` |
| Property-based | Invariants over generated matrices, parameters, drafts, simulator transitions | Hypothesis suites across `tests/domain`, `tests/dsl`, `tests/patterns`, `tests/validation`, `tests/drafts`, `tests/simulator`, `tests/design` |
| Metamorphic | Predictable relations under transforms, tiling, colour changes, replay | Pattern/transform/validation/simulator suites |
| Negative | Malformed DSL, invalid constraints, unsupported structures, illegal transitions, bad payloads, tampered artifacts | `tests/dsl`, `tests/compiler`, `tests/validation`, `tests/drafts`, `tests/simulator`, `tests/api`, `tests/language`, `tests/hardening` |
| Performance | NFR-PERF-01..08 workloads | `scripts/benchmark.py`, Playwright `perf.spec.ts` |
| Model evaluation | Synthetic dataset evaluation, triage/full runs, Gemini/hybrid diagnostics, gate checklist | `ml/evaluation/`, `ml/training/results/`, documented in §7 |
| Security/isolation | DSL/model containment, input/body limits, SQL/path traversal, tamper detection, redaction | `tests/hardening`, `tests/language/test_language_safety.py`, `tests/api`, documented in [07-security-and-privacy.md](07-security-and-privacy.md) |
| Visual / sync / accessibility | 2D/3D rendering, state synchronization, non-WebGL fallback, responsive layouts, keyboard-accessible controls | Playwright E2E, Vitest, visual screenshot review in §10 |

A phase is complete only when its required tests pass and evidence is linked.
Golden updates are explicit, reviewed changes; expected outputs are never
auto-regenerated to make a failing test pass.

## 2. Reference test environment

All performance and model diagnostics record their environment. The reference
workstation is the profile in
[06-operations-and-reproducibility.md](06-operations-and-reproducibility.md) §1:
Windows 11 (build `10.0.26300`), Intel Core i5-11320H (4C/8T), 7.79 GiB usable
RAM, NVIDIA GTX 1650 4 GiB (not used by deterministic workloads), Python
3.12.1, SQLite fallback + filesystem artifact store. P9 benchmark snapshot was
taken UTC `2026-12-24T19:46:04Z` with: Lark 1.3.1, Pydantic 2.14.4, FastAPI
0.168.4, Starlette 1.11.2, Uvicorn 0.58.0, WebSockets 16.1.1, SQLAlchemy 2.1.10,
Alembic 1.20.1, psycopg 3.3.11, HTTPX 0.29.0, Hypothesis 6.173.3, pytest 9.2.0,
Ruff 0.17.7, mypy 2.4.1, `weave-api` 0.1.0. NumPy is not installed: the
deterministic core is pure Python.

Frontend measurements and E2E ran in Playwright headless Chromium 161 at
1280×900, DPR 1, against the Vite dev server with software WebGL
(ANGLE/SwiftShader). Node v22.7.0 / pnpm 10.33.0 is the tooling baseline (the
benchmark script's non-shell subprocess lookup did not resolve pnpm; the
recorded benchmark snapshot notes this). No physical-GPU browser profile was
run.

Deterministic tests require no network, model, GPU or external service. Model
tests use a fake adapter or a pinned local adapter; synthetic datasets and
adapters stay under gitignored paths.

## 3. Golden corpus

The version-controlled golden corpus lives under `tests/golden/`:

```text
tests/golden/
  dsl/                  # valid and invalid programs, expected diagnostics
  ir/                   # canonical IR bytes/hash (5 golden IRs)
  test_golden.py        # golden record assertions
  ir.json               # IR hash index
  structures.json       # 12 golden structure records
  floats.json           # float-run reference cases
  validations.json      # 15 golden validation reports
  drafts.json           # draft reference cases
  p4-drafts.json        # 5 golden drafts + capability failure
  p5-simulations.json   # 2 full traces + fault-after-beat-up
```

Each golden record carries provenance, generator/compiler/validator/simulator
versions, expected hashes/canonical payload, expected float metrics/validation
status, and known limitations. Required structure coverage includes plain 2×2
and expanded repeat, bounded 2/2 basket, twill 2/1, 2/2, 3/1, 5-end move-2 and
8-end move-3 satin/sateen, diamond and herringbone derivations, plus negative
unknown-structure/incompatible-repeat/invalid-parameter cases. Because
DR-01..DR-10 domain review is Deferred, the tests verify internal consistency
and frozen conventions, not textile correctness.

Cross-phase hash invariants were preserved through P4/P5/P9:

- Pattern-only `DEFAULT_REGISTRY` hash:
  `86cd20a9113e1d8cc226f148c02e546c9564cc6f68a2ad382f232188cda04896`
- Draft rule-set hash:
  `6f15846a53d00b8e05a1e4d90b7bf8c13372f7323c1450cb823f2ba140e1281f`
- Simulation rule-set hash:
  `49ca8b46a7beb4ac1d9c90f62d462a1d1a19b39b5d31b7be7c6742c45b2219c4`
- P3/P4/P5 golden report/draft/simulation hashes unchanged; **no golden data
  changed or regenerated in P9** (`git status --short tests/golden` and
  `git diff --stat 9c11555 -- tests/golden` were empty).
- Non-creative canonical DesignSpec bytes/hashes, DSL output and IR hashes
  stayed byte-identical after the creative extension (D-18); P6 v9/v10 fixtures
  remained valid.

## 4. Property-based and metamorphic testing

Hypothesis property suites are bounded (small-size strategies plus targeted
large tests; they do not generate unbounded 256×256 matrices by default). The
invariants exercised include:

1. Generated matrix dimensions match declared dimensions.
2. Repeat tiling preserves the base pattern at every tile.
3. Mirror twice restores the original matrix.
4. Four quarter-turns restore the original where dimensions/convention permit.
5. Reconstructed draft equals the source pattern when mapping succeeds.
6. A completed simulation matrix equals the compiled draft's expected matrix.
7. Illegal transitions never commit a partial row: before `BEAT_UP` no row is
   added; after `BEAT_UP` only the whole already-committed row remains and the
   cycle is incomplete.
8. Canonical serialization/hash is stable for identical payloads.
9. Float validation: a run of `K` passes, `K+1` fails; cyclic/infinite edges do
   not produce false positives.
10. Symmetry validation agrees with a direct transformed-matrix comparison.
11. Draft shaft count equals distinct column signatures (plus heddle-capacity
    splits) under the R1 model.
12. Treadle count equals distinct lift sets under the one-treadle-per-pick
    model.

Metamorphic checks cover twill direction reversal (mirror/direction-reversed
expectation), mirroring symmetric structures to the same matrix, tiling and
seam float behavior under the selected boundary mode, yarn-colour changes that
do not alter topology, rotation/transposition with axis metadata, equivalence
of treadle/direct-lift reconstruction, and identical replay results for the
same versions/options. Creative tests additionally check motif-mask
determinism/effects, panel clipping/tiling limitations, lowering no-ops when
non-creative fields are absent, validation/draft/simulation failure propagation
as structured limitations, preview determinism/SVG, and `DesignSession`
transitions (clarify, patch/update, unsupported, failure, completion).

## 5. Negative and boundary coverage

- **DSL/compiler:** malformed tokens/missing braces/duplicate declarations;
  unsupported grammar major; unknown structure/parameter/field (unknown fields
  are errors in v1, including metadata); wrong types; invalid/unitless units;
  negative/zero/oversized repeat; NaN/infinity; unresolved colours/loom profile;
  conflicting constraints; no host-language execution.
- **Pattern/validation:** repeat not tileable or smaller than fundamental;
  float exactly at limit vs over limit; cyclic boundary runs; warp-only vs
  weft-only limits; every symmetry mode including odd/even dimensions; unknown
  structure/variant or incompatible transform; shaft/treadle/heddle/reed
  shortage; draft reference to nonexistent shaft/treadle or duplicate/unthreaded
  end; reconstruction mismatch blocking simulation; inconclusive conflicts never
  reported valid.
- **Simulation/API:** command in wrong phase, step after completion, pause/resume
  races; missing/corrupted draft or hash/profile-version mismatch; duplicate
  replay events, reconnect after retention, malformed sequence; oversized
  request/body/field/matrix/event; invalid model JSON/enum/invented DSL/timeout/
  repair exhaustion; tampered artifacts and backup archives; SQL/path traversal
  attempts.

## 6. P9 verification snapshot (Python, frontend, static)

Executed on the P9 release-candidate tree (2026-12-25):

| Check | Result |
|---|---|
| `.venv\Scripts\python.exe -m pytest -q` | **951 passed**, 1 warning (`StarletteDeprecationWarning` for `httpx` in `TestClient`); no failures/skips |
| Test counts by directory | api 54, compiler 32, design 46, domain 33, drafts 81, dsl 49, golden 32, hardening 4, language 81, patterns 215, simulator 47, training 39, validation 238 = **951** |
| Ruff `.venv\Scripts\python.exe -m ruff check .` | All checks passed |
| Strict mypy `.venv\Scripts\python.exe -m mypy` | Success, no issues in 80 core source files (API linted/tested) |
| Docs `scripts/check_docs.py` | Clean on the P9 docs set (links, fences, canonical docs, decision references); re-run after consolidation |
| Golden corpus | Unchanged in P9; golden tests pass |
| `tests/hardening` (4) | Chunked/streamed body limit regression (S-1 fix), SQL injection/path traversal containment, DSL/prompt non-execution/path containment, static `weave_language` import containment |

Post-RC frontend snapshot (landing/about/guided demo/samples/designs/studio
revamp, clay character cast, simplified studio):

| Check | Result |
|---|---|
| `pnpm --dir apps/web build` (`tsc --noEmit && vite build`) | Passes; existing warning about a >500 kB chunk remains |
| `pnpm --dir apps/web test` (Vitest) | **17 passed** across 4 files: `simulation.test.ts` (ordering/duplicate/stale/reconnect/demo-mode guards, 5), `workspaceUtils.test.ts` (prompt query parsing, state summaries, 8), `fixtures.test.ts` (frozen sample normalization, 3), `LoomView.test.tsx` (accessible non-WebGL fallback, 1) |
| `pnpm --dir apps/web test:e2e` (Playwright) | **7 tests** defined: 5 functional in `smoke.spec.ts` (landing/navigation/About, samples gallery, guided demo tabs/toggles, live studio full API pipeline, sample workspace non-WebGL fallback) + 2 performance in `perf.spec.ts` (NFR-PERF-06/07). Final full-suite rerun recorded in [08-release-and-demo.md](08-release-and-demo.md) |
| Visual verification (post-RC) | All routes (`/`, `/about`, `/demo`, `/demo/:key`, `/samples`, `/designs`, `/studio`, missing route) checked at 1440 desktop and 390 mobile: no horizontal overflow (`scrollWidth == clientWidth`), no console errors; studio start and loaded workspace verified desktop/mobile; refreshed screenshots archived under the session temp assets folder |

Python and frontend counts are reported separately and are never summed.

## 7. Language/model evaluation and A1 status

### 7.1 D-09 thresholds (confirmed, unchanged)

| Metric | Threshold |
|---|---|
| DesignSpec schema validity on supported held-out prompts | ≥ 95% |
| Exact normalized DesignSpec match on in-scope held-out prompts | ≥ 85% |
| Unsupported structure/parameter accepted as supported | 0 (hard fail) |
| DSL parse + semantic validity | 100% deterministic emitter, or ≥ 95% if model-authored DSL is required |
| Clarification precision (requests judged necessary) | ≥ 80%; recall tracked |
| End-to-end compile success on supported requests | ≥ 90% |
| p95 inference latency on documented reference hardware (one bounded repair) | ≤ 15 s for 1.5B 4-bit path; ≤ 8 s for 0.5B path |
| 3D sync | displayed phase/pick matches backend at every event boundary in 100% of asserted transitions |

Thresholds are never weakened to fit hardware or datasets. On synthetic or
assistant-authored diagnostic data, any threshold miss is reported as a
failure. Human-reviewed seeds (0/300–600) and human-authored held-out prompts
(0/150–300) remain at **0**; synthetic, curriculum and assistant-authored
diagnostic data are **not acceptance-eligible**. A1 acceptance is **not
claimed or passed**; human evidence and A1 were deferred to future scope by
D-22 (2026-12-24).

### 7.2 Datasets

| Dataset | Version | Records | Split / groups | Purpose |
|---|---|---|---|---|
| Synthetic baseline | `p6-synthetic-v9` | 3,647 | 3,196 train / 451 validation; 265 groups, 0 shared; 3,120 `ok` / 214 `clarify` / 313 `unsupported`; 1,060-record compact training stream | Structure/constraint language layer |
| Independent diagnostic | `p6-independent-eval-v1` | 129 (assistant-authored, not human) | 80 `ok` / 24 `clarify` / 25 `unsupported` | Historical v10 adapter error analysis |
| Creative synthetic corpus (D-21) | `p6-creative-v2` | **17,355** | 15,587 train / 1,768 validation; 2,890 groups (2,599/291), 0 shared, 2,632 unique specs; 12,099 creative (69.71%) + 5,256 legacy; 14,666 `ok` / 1,363 `clarify` / 1,326 `unsupported`; 17,355 unique prompts, 4–8 phrasings/group (mean 6.01), 8 styles, 224 template families; all 20 motif kind×effect combos; 2,781 multi-motif; 2,634 multi-panel; 1,074 `creative_update` records covering all 29 patch keys; 423-record `creative_unseen` all in validation; 4,868-record training stream covering all 2,599 train groups | Creative ladder training/evaluation |
| Independent creative diagnostic (D-21) | `p6-creative-independent-v1` | 680 (assistant-authored, not human) | 170 disjoint groups; 4 dedicated styles / 76 template families; disjoint spec universe; zero overlap with v2 train+validation; 608 `ok` / 44 `clarify` / 28 `unsupported`; all 19 creative categories, all creative fields, all 20 motif combos, multi-motif/multi-panel, all 4 panel region patterns, updates/conflicts/unsupported/unseen | Diagnostic only, never trained on or threshold-tuned |
| Human-reviewed seeds / human-authored held-out | — | **0 supplied** | Budgets 300–600 / 150–300 unchanged | Deferred future scope (D-22); never fabricated, relabelled or uploaded |

All synthetic/assistant records carry `synthetic=true`, `ai_authored=true`,
`human_authored=false`, `human_reviewed=false`,
`acceptance_eligible_human_heldout=false`. Raw datasets live under gitignored
`datasets/raw/`; committed manifests preserve hashes. Key hashes:

- `p6-synthetic-v9` dataset hash
  `7c3354eff4f2a029d7a5e6f0c70812ab50aefbb8d7b0b851322a8f472631b80d`.
- `p6-creative-v2` manifest file SHA-256
  `2114375ffbfb4a216b823a6c867ee72639440a08f9088e4f236869dca0f68b6f`;
  dataset hash
  `8d76df1a115a37bec33ca7992a22188aaa64a1f14032325a40c4894c18501567`;
  train split
  `cc873060f379410a99d58f281ad3c39c310f8a2fc3a4a3dc36db1c402d03ede90`;
  validation split
  `bb0cebe5a568b0f63a8287b208e9091cf653265b05f98aeec87f77cedf64ead5`.
- `p6-creative-independent-v1` manifest SHA-256
  `b006be586fe4b3454d9cab938ad817aae4f48373b7fbf47ffa78b0ba80e05177`;
  `file_hash` `b71c68a04f6c95dea3d0b3b2fd9e5a1b962878f090bb683cc328ca7d51504213`;
  `file_sha256` `730e5b159b315a6635b7ac4745027729380438201c91b8ba46acb286d18aa5bc`.
- `p6-creative-v1` (3,959 records) and `p6-synthetic-v9` are preserved
  historically; raw data is not committed.

Human data workflow (`ml/data_generation/HUMAN_DATA.md`, `import_human.py`,
`export_review_packet.py`) is ready for when D-22 work resumes. The 300-prompt
review worksheet remains `pending_human_review` under ignored
`datasets/raw/p6-review-packet-v1/`. Human-authored held-out evaluation stays
local/controlled and is never uploaded.

### 7.3 Local model spike and historical local adapter

- P0 spike (GTX 1650 4 GB / 8 GB RAM): 0.5B fp16 LoRA fits (2.812 GB peak,
  112.85 tokens/s); 1.5B NF4 inference peaks 2.408 GB; SmolLM2-1.7B NF4 peaks
  1.603 GB but first load took 271.8 s; 1.5B QLoRA 5-step smoke peaks 4.275 GB
  with 4.767 GB reserved (shared-memory spill) at 23.85 tokens/s. No spike
  model met D-09 on the 31-case hand-authored set.
- Historical local adapter `p6-qwen05b-lora-v10` (Qwen2.5-0.5B-Instruct, LoRA
  r=16/α=32/dropout 0.05, 8,798,208 trainable params [1.75%], FP16 base, 309
  optimizer steps, 105,215 tokens / 1,147.05 s, peak allocated VRAM 2.187 GB,
  seed 20261220) passed all D-09 gates on the 129-prompt assistant-authored
  diagnostic set: schema 0.975, exact supported 0.9375 (all 0.9147), slot
  P/R/F1 0.994/0.960/0.976, E2E compile 0.950, deterministic emitter 1.000,
  unsupported hallucinations 0/25, clarification P/R 0.923/1.000, latency mean
  2.944 s / p95 5.700 s, repairs 0:123 / 1:6. This is **diagnostic only, not
  human-held-out evidence**; `acceptance_eligible_human_heldout=false`.
  Residual error classes: twill constraint/colour schema invalidity, 8-end
  satin over-clarification, herringbone yarn placement, clarification slot and
  unsupported-wording differences.

### 7.4 D-21 Qwen2.5-Instruct ladder and synthetic diagnostics

Consistent ladder: `Qwen2.5-Instruct` 0.5B/1.5B/3B with identical tokenizer,
prompt template, target/schema contract, data splits/training stream, harness,
seed `20261221` and LoRA/QLoRA recipe. Staged triage-first protocol: 0.5B triage
then 1.5B triage on synthetic v2; run full recipe only for the triage winner;
train 3B only if both fail. Triage/full configs live in `ml/training/configs/`
(`max_steps` 800 triage / 2000 or one epoch full, grad_accum 8, seq_len 1536,
max_new_tokens 768, validation_limit 400, independent_eval_limit 680).
Precision is FP16 on Turing GPUs (GTX 1650/Colab T4) and BF16 only on compute
capability ≥8.

| Run / split | Schema | Exact supported | E2E compile | Creative exact | Clarification P / R | Latency mean / p95 | Failed gates |
|---|---:|---:|---:|---:|---:|---:|---|
| 0.5B triage, 100 val | 0.9529 | 0.8471 | 0.9412 | 55/67 | 0.9231 / 1.0 | 9.362 s / 20.308 s | exact_match, latency_p95 |
| 1.5B triage, 100 val | 0.9529 | 0.9176 | 0.9529 | 61/67 | 1.0 / 0.9167 | 18.377 s / 33.48 s | latency_p95 |
| 1.5B full, validation 400 (333 supported) | 0.991 | 0.9369 (all 0.885) | 0.991 | 276/293 | 1.0 / 0.975 | 19.196 s / 39.137 s | latency_p95 |
| 1.5B full, independent 680 (608 supported) | 0.9605 | 0.3882 (all 0.3691) | 0.9589 | 276/680 | 0.9318 / 0.9318 | 24.78 s / 61.875 s (model p95 57.822 s) | exact_match, latency_p95 |
| Gemini front-end, validation 400 | 0.8919 | 0.8108 (all 0.7575) | 0.8799 | 246/293 | 0.9070 / 0.975 | 20.761 s / 49.577 s (model p95 39.886 s) | schema, exact, E2E, latency |
| Gemini front-end, independent 680 | 0.9145 | 0.5411 (all 0.5118) | 0.8487 | 427/680 | 0.4878 / 0.9091 | 25.505 s / 58.48 s (model p95 53.685 s) | schema, exact, E2E, clarification precision, latency |
| Hybrid front-end, validation 400 | 0.9189 | 0.8468 (all 0.8000) | 0.9129 | 248/293 | 0.9500 / 0.9500 | 19.480 s / 48.465 s (model p95 38.850 s) | schema, exact, latency |
| Hybrid front-end, independent 680 | 0.9145 | 0.5411 (all 0.5118) | 0.8487 | 427/680 | 0.4878 / 0.9091 | 24.520 s / 56.269 s (model p95 52.313 s) | schema, exact, E2E, clarification precision, latency |

Every displayed run had deterministic emitter validity 1.0 and **zero
unsupported hallucinations accepted as supported**. All runs are synthetic /
assistant-authored diagnostics (`acceptance_eligible_human_heldout=false`,
`a1_acceptance_status=fail` where evaluated) and are **not acceptance evidence**.

Run-history facts:

- **0.5B/1.5B triage:** Colab T4, 800 steps. 1.5B triage selected as winner on
  quality (better exact/creative exact/clarification precision/E2E; equal
  schema), training 800/800 steps in 4,285.34 s (0.1867 steps/s, 485.17 tok/s;
  6,400/15,587 examples, 2,079,113 tokens, 41.06% epoch), best val loss
  0.003815 at step 800, peak VRAM 6.764 GB, 18,464,768 trainable params
  (2.0356%). Both failed latency_p95; 0.5B also failed exact_match.
- **Local 100-step smoke (Qwen2.5-0.5B FP16 LoRA on `p6-creative-v1`, GTX
  1650):** peak VRAM 2.715 GB, 8.8M trainable params, train 667.8 s; val loss
  0.9148 → 0.5222 → 0.3920 → 0.3621 over steps 25–100; 30-case slice schema
  0.8571, exact supported 0.3929, E2E 0.6071, emitter 1.0, unsupported 0/2,
  creative exact 0/7, latency mean 4.29 s / p95 8.66 s. Underfit pipeline smoke
  only (not quality/D-09/A1 evidence).
- **Full 1.5B (`p6-creative-qwen15b-qlora-v2`, commits `fd3e838` training,
  `6adc4a0` evaluation):** Qwen2.5-1.5B-Instruct 4-bit NF4 QLoRA on 15,587 train
  records; 1,949 steps/epoch; early stopped at step 1200 (patience 2, min_delta
  0.0), best step 900 val_loss 0.002287; resumed exactly from step 1000 after
  session loss; train_seconds 6685.8; non_finite_steps 0; selected adapter
  SHA-256 `4428c0620e8fc4ad76c9de43101a6d23635f663702d4e0aaf6db81b01007cbc2`.
  Validation passed all quality checks except `latency_p95`; independent failed
  `exact_match` and `latency_p95`; both `quality_thresholds_met=false`.
- **3B fallback:** started 2026-12-24 using
  `p6-creative-qwen3b-qlora-v2.json`, then cleanly paused at the synced
  step-200 checkpoint
  (`ml/out/colab/p6-creative-qwen3b-qlora-v2/synced/checkpoints/step-200`,
  preserved and resumable). No 3B result exists; pending owner stop/go; 3B
  training is not in progress.
- **Groq/Gemini front-end diagnostic (owner-directed, synthetic only; optional
  host-side query normalizer before the 1.5B SLM, not a UI layer):** API keys
  stored outside the repo (never logged/committed/uploaded). Two 60-case Groq
  smokes: first mixed (exact 30/60 vs baseline 27/60; schema/E2E 40/54 vs
  50/54); refined prompt with `gpt-oss-120b`: exact 39/60 vs 27/60, supported
  exact 37/54 vs 25/54, schema/E2E 50/54, 0 unsupported hallucinations,
  emitter 1.0 (its latency included transient 429 waits, later fixed). Full
  1080-case Gemini normalization artifact (`gemini-3.5-flash-lite`, prompt
  `weave-groq-query-normalizer-1.0`, 1080 records: 608 passthrough / 364 ok /
  108 fallback / 0 errors) SHA-256
  `fb7c5380af94aac3b16fc6b8753d15e93b8be36a7d170f50ff9f7616748bb5bd`.
  Kaggle 2×T4 smoke passed; full Kaggle kernel
  `adityawagh1904/weave-p6-gemini-eval-full` COMPLETED (elapsed 17168.3 s,
  ~4 h 46 m, 2× Tesla T4, torch 2.6.0+cu124, validation 400 + independent 680
  jobs rc=0). Report SHA-256: validation
  `3dc286c33610059523cccee5d4abaca5e1a7a6cc419f55e336030e3bdcf63aee`;
  independent `a5f7e4efcc952f6c99ff32ed9adb29aade634313105a4c9f312f0ae9316dcc1c`;
  asset hashes: frontend `fb7c5380…`, bundle
  `d5327ec5e61c816b6abbce59c6e89c53fc999cedace446f0917de60de504a39c`, adapter
  `4428c062…`; private assets dataset
  `adityawagh1904/weave-p6-15b-gemini-eval-assets`.
- **Gemini detailed breakdown:** validation (400, 333 supported, 293 creative)
  schema 0.8919, exact supported 0.8108, exact all 0.7575, E2E 0.8799, creative
  246/293, unsupported 0/27, clarification P/R 0.9070/0.975, emitter 1.0,
  latency mean 20.761 s / p95 49.577 s (model p95 39.886 s), repairs 0:356 /
  1:44, status errors 36 supported, guardrails fallback 76 / ok 176 /
  passthrough 148, used_original_prompt_cases 224. Independent (680, 608
  supported, 680 creative) schema 0.9145, exact supported 0.5411, exact all
  0.5118, E2E 0.8487, creative 427/680, unsupported 0/28, clarification P/R
  0.4878/0.9091 (40 false clarifications on ok + 2 on unsupported; status
  confusion ok: clarify 40 / error 52 / ok 516; clarify: clarify 40 / error 4;
  unsupported: clarify 2 / error 8 / unsupported 18), emitter 1.0, latency
  mean 25.505 s / p95 58.48 s (model p95 53.685 s), repairs 0:595 / 1:85,
  guardrails fallback 32 / ok 188 / passthrough 460,
  used_original_prompt_cases 492. Versus full 1.5B baseline independent:
  exact supported 0.3882 → 0.5411 (+0.1529), creative 276/680 → 427/680
  (+151), but schema 0.9605 → 0.9145, E2E 0.9589 → 0.8487, clarification
  precision 0.9318 → 0.4878, latency p95 61.875 s → 58.48 s. Full Gemini does
  not meet D-09 gates or the 85–90% target.
- **Deterministic hybrid router:** `ml/inference/hybrid_frontend.py`
  (`ROUTER_VERSION = weave-hybrid-router-1.0`) routes only guardrail-ok +
  unstructured (not field list, <6 key=values, ≤2000 chars) + creative-cue
  prompts to normalized prompts; everything else keeps the original. Hybrid
  artifact: 1080 records (291 normalized / 789 baseline routes); validation 400:
  327 identical to Gemini + 73 `router_passthrough` reverted; independent 680:
  0 differences (accuracy identical to full Gemini). Official Kaggle kernel
  `adityawagh1904/weave-p6-hybrid-frontend-eval` COMPLETED (elapsed 16468.98 s,
  ~4 h 35 m, 2026-12-24T12:32:00Z → 17:06:29Z, 2× T4; validation 400 +
  independent 680 rc=0). Report SHA-256: validation
  `2be1a3f9283a6c64e3f4c85a814be57c4f2ec45a5e99d6ab8f6ea93f3271e5d3`;
  independent `52f0f469b800c51f7607c0c9f38c7bb01791d0f9280103be77f773c5b86f7acc`;
  asset hashes: frontend
  `53e1b80a2ef032856e9883ddeaa475d1cb06c02f4f473086a4a01e7d596a8156`,
  bundle `4204489283a557cec0ece8ee99dd2aacb18cfd60aff6b52cf0b435f80d1b0351`,
  adapter `4428c062…`; private assets dataset
  `adityawagh1904/weave-p6-15b-hybrid-eval-assets`. Official hybrid validation:
  schema 0.9189, exact supported 0.8468, exact all 0.8000, E2E 0.9129, creative
  248/293, slot P/R/F1 0.9933/0.9112/0.9505, unsupported 0/27, clarification
  0.9500/0.9500, emitter 1.0, latency mean 19.480 s / p95 48.465 s (model p95
  38.850 s), repairs 0:368 / 1:32, guardrails fallback 76 / ok 103 /
  passthrough 148 / router passthrough 73, used_original_prompt_cases 297;
  failed schema (0.9189 < 0.95), exact (0.8468 < 0.85) and latency. Official
  hybrid independent matches full Gemini accuracy (exact supported 0.5411,
  creative 427/680, clarification 0.4878/0.9091, schema 0.9145, E2E 0.8487,
  slot P/R/F1 0.9806/0.8666/0.9201, latency mean 24.520 s / p95 56.269 s,
  model p95 52.313 s, repairs 0:595 / 1:85, guardrails fallback 32 / ok 188 /
  passthrough 460, used_original_prompt_cases 492). The official reports replace
  the earlier offline reconstruction as authoritative. Both full Gemini and
  hybrid failed D-09 gates and the 85–90% target.

### 7.5 Outcome and selection

The deterministic language path (DesignSpec baseline extractor, deterministic
DSL emitter, contained gateway, clarification/unsupported handling, creative
layer/session) is **authoritative** for R1. The SLM/front-end diagnostic
experiment is **closed as synthetic diagnostic only and not selected** for
product, default or authority. P6 is Done as a phase (2026-12-24); reports and
provenance are committed through `b9c80b1`; no active Kaggle runs remain. No
model weights, GPU, API keys or hosted inference are used at request time, and
NFR-PERF-08 is therefore not applicable to the selected path. D-09 thresholds
are unchanged. 3B remains paused at the synced step-200 checkpoint pending
owner stop/go. Human evidence, A1 acceptance and DR-01..DR-10 remain Deferred
(D-22) and are not claimed or passed.

### 7.6 DR-01..DR-10 domain review checklist (Deferred, provisional)

Owner: project owner with a textile/weaving domain reviewer per SRS A-01.
Review is an evidence obligation for future scope (D-22), not a current-phase
blocker. Executable software conventions (orientation, `1=warp-over`, canonical
JSON/hash rules, diagnostic codes, artifact envelope) are signed off by
engineering; textile formulas/reference matrices and product decisions follow
the rules in [03-implementation-review.md](03-implementation-review.md).

| ID | Claim | Evidence | Status |
|---|---|---|---|
| DR-01 | Matrix rows are picks and columns are ends; `1` means warp over weft. | `tests/domain/test_matrix.py`; D-01 | Deferred (future scope) |
| DR-02 | Plain weave, 2/2 basket, 2/2, 2/1 and 3/1 twills are constructed by the documented formulas. | `tests/golden/structures.json` (`plain-2x2`, `plain-4x4`, `basket-2-2`, `twill-2-2`, `twill-2-1`, `twill-3-1`) | Deferred (future scope) |
| DR-03 | A generated 8×8 region of a 4×4 2/2 twill is a valid tiling with a 4×4 fundamental repeat. | `twill-2-2-tiled-8x8`; D-03 | Deferred (future scope) |
| DR-04 | 5-end move-2 warp satin and its sateen complement are correct, including the one-binding-point-per-end/column rule. | `satin-5-move-2`, `sateen-5-move-2`; D-11 | Deferred (future scope) |
| DR-05 | 8-end move-3 satin is a valid generated region with the documented float profile. | `satin-8-move-3`; D-11/Q-04 | Deferred (future scope) |
| DR-06 | The 8×8 diamond and 8×4 herringbone constructions and their seam/reversal points are correct. | `diamond-8x8`, `herringbone-8x4`; D-11 | Deferred (future scope) |
| DR-07 | Float runs are directional and crossing counts match D-02, including cyclic wrap and warp/weft runs. | `tests/golden/floats.json`; `tests/domain/test_floats.py` | Deferred (future scope) |
| DR-08 | Threading, tie-up, treadling, direct lift plan and one-treadle-per-pick reconstruction are equivalent for the reference draft. | `tests/golden/drafts.json`; D-05/Q-01/Q-03 | Deferred (future scope) |
| DR-09 | The symmetry enum (`none`, `vertical`, `horizontal`, `both`, `point`) has the stated textile meaning. | D-06/Q-15 | Deferred (future scope) |
| DR-10 | The correction of the SRS 8×8/step-2/`balance: 2/2` example to the frozen 2/2 twill form is valid. | D-06/D-11/Q-04; [04-language-and-compiler.md](04-language-and-compiler.md) | Deferred (future scope) |

When resumed, each ID records decision (`accepted`, `accepted-with-note`, or
`rejected`), reviewer name/date, reference, note/correction, affected record
IDs and commit/tag. A rejection creates a documented correction and new
revision; confirmed decisions are never silently changed. Exit criteria:
DR-01..DR-10 resolved or explicitly waived with owner/date; every golden record
either signed off or retained as `provisional: true` with a documented
limitation; no textile certification claimed from unit tests alone.

## 8. End-to-end acceptance scenarios

| Scenario | Expected result | Evidence |
|---|---|---|
| Valid plain weave request | DSL, IR, matrix, draft, simulation succeed; final matrix matches | Golden + demo + API tests |
| Valid twill request | Correct progression/repeat; draft maps to dobby profile | Golden + demo + reproducibility check |
| Excessive float request | Validator identifies exact run/coordinates, status invalid | `tests/validation`, invalid-sample fixtures |
| Ambiguous request | Clarification or explicit approved assumption | `tests/language`, demo `A twill.` → `clarify` |
| Unsupported weave | Structured unsupported capability; no fabricated valid program | Demo `Waffle weave.` → `unsupported`; `tests/language` |
| Incompatible loom profile | Draft fails with exact shaft/treadle diagnostic | Golden P4 capability failure |
| Illegal simulation transition / fault | Fault; no partial row (before beat-up none; after beat-up whole committed row remains, cycle incomplete) | Golden P5 fault trace; simulator tests |
| Correction (`Should`, D-15 waiver) | Candidate passes hard constraints and is recompiled/revalidated | **Not implemented** (deferred) |
| Reload/re-simulate accepted design | Hashes match recorded versions | `scripts/reproducibility_check.py`, backup/restore tests |
| Export `.weave`/ZIP; re-import DSL | IR/pattern/simulation reproduced | `tests/api/test_exports.py`, reproduction check |
| 2D/3D views vs backend | Displayed phase/pick matches authoritative snapshot/ordered events; reconnect works | Playwright E2E, Vitest simulation tests |
| Browser without WebGL | Matrix/draft/validation still inspectable | LoomView fallback Vitest + Playwright test |

## 9. Performance benchmarks and evidence

### 9.1 NFR-PERF-01..08 (P9 snapshot, reference CPU)

Command: `.venv\Scripts\python.exe scripts/benchmark.py --output <temp>\weave-benchmark.json`
(prints PASS/FAIL per target and emits JSON schema `weave-benchmark-v1`; each
workload is warmed up and timed repeatedly; p95 is nearest-rank, so with 5
samples p95 equals the maximum).

| NFR | Workload | Samples | Median | p95 | Min / Max | Target | Result |
|---|---|---:|---:|---:|---|---:|---|
| PERF-01 | Parse + semantic, valid DSL (9,800 bytes < 10 KB) | 25 | 6.21 ms | 8.62 ms | 5.69 / 12.55 ms | ≤ 500 ms | PASS |
| PERF-02 | Pattern 64×64, twill 2/2 via compiled IR | 10 | 10.23 ms | 26.05 ms | 10.07 / 26.05 ms | ≤ 1000 ms | PASS |
| PERF-02 | Pattern 64×64, diamond 2/2 via compiled IR | 10 | 15.72 ms | 24.12 ms | 11.64 / 24.12 ms | ≤ 1000 ms | PASS |
| PERF-03 | 256×256 validation, invalid worst case (twill 2/2, max float 4, horizontal symmetry, periodic/both boundary) | 7 | 1112.64 ms | 1275.68 ms | 959.59 / 1275.68 ms | ≤ 2000 ms | PASS |
| PERF-03 | 256×256 validation, valid default options | 7 | 162.92 ms | 306.43 ms | 148.41 / 306.43 ms | ≤ 2000 ms | PASS |
| PERF-04 | Draft 256×256 twill 2/2, 4 shafts, auto profile `dobby-4` (4 treadles) | 7 | 231.11 ms | 239.92 ms | 230.24 / 239.92 ms | ≤ 5000 ms | PASS |
| PERF-05 | 100-pick simulation, step mode, 605 events, final matrix matches | 5 | 186.68 ms | 226.50 ms | 186.06 / 226.50 ms | functional + timing | PASS |
| PERF-05 | 100-pick simulation, accelerated `fast_forward(100)`, 606 events, final matrix matches | 5 | 188.28 ms | 243.50 ms | 187.32 / 243.50 ms | functional + timing | PASS |

Notes: PERF-03 invalid worst case is the closest to target (~56% of median
budget, ~64% of p95 budget); the report is bounded to 5,012 canonical bytes
(findings/coordinates capped). PERF-05 final matrix hash
`32f3fd1237a7f5b0be4e3bbe2bfd8bad87b7c3162558858fef19b87617f97210`;
step simulation hash
`14037bb909266777780b3f9e340c03d0181158cf13700e16fbe00fe6fee8a464`;
accelerated simulation hash
`d859afe0c3c631b3e4aed53f7f3adc7b8d6f2c4aea2c09ba8ebc491e339509bb`
(command/event history differs; both match the expected matrix). Largest
canonical event 950 bytes (limit 8,192).

### 9.2 API/DB pipeline smoke

In-process FastAPI `TestClient` against fresh temporary SQLite DB + filesystem
artifact store, verified apron prompt ("A linen apron in plain weave, 8x8
repeat, 60 cm wide and 80 cm long."), 5 measured samples plus one warm-up:

| Workload | Median | p95 | Min / Max | Status |
|---|---:|---:|---|---|
| Create design + synchronous request (interpret → compile → pattern → validate → draft → simulate → preview/SVG → persist) | 99.79 ms | 121.61 ms | 64.99 / 121.61 ms | `status=ok`; 14 artifacts verified |
| ZIP bundle export + manifest verification + offline reproduction | 58.95 ms | 65.65 ms | 44.51 / 65.65 ms | verified; reproduction simulation hash matches |
| Reload design detail (`GET /api/v1/designs/{id}`) | 27.16 ms | 29.34 ms | 25.19 / 29.34 ms | version/simulation hash stable |

Example smoke hashes: IR
`f958d2a44ef3e0af4426bbd169c8e00fec99df1403ad6f937ef242f5531967fe`,
pattern
`fe9656df17d9a81d794cd94611d030e56fa1dcab652188604fcf6758762b1b9c`,
draft `250d5e60dfad61102764348af335be29a349fc35b51ddd856343d3baef1f1a00`,
simulation `16d747da9fd110afef6015f64f41623f59b022ea38586124c074b167df991c40`.
These are in-process timings (no network, reverse proxy or PostgreSQL) and are
smoke evidence, not a service-level commitment.

### 9.3 Limits and degradation behavior

Defaults: body 1,000,000 bytes; prompt 4,000 chars; DSL 100,000 chars; string
4,096 chars; list 512 items; matrix dimension 256; matrix cells 65,536; events
per query 5,000; events per simulation 20,000; fast-forward picks 4,096. A
257-column matrix sent to `POST /api/v1/validate` returned HTTP 400
`REQUEST_TOO_LARGE` (structured error envelope), not silent truncation.
Over-limit prompt/DSL/matrix/body tests live in `tests/api/test_api_contract.py`
and `tests/hardening/test_security_hardening.py`. Reports/event payloads stay
bounded. Simulation sessions are single-worker in-process (D-13); no
multi-worker scaling claim.

### 9.4 Frontend performance NFR-PERF-06/07

P9 measurements (Playwright headless Chromium 161, 1280×900, DPR 1, Vite dev
server, SwiftShader; documented scene):

| NFR | Measurement | Result |
|---|---|---|
| PERF-06 | Live 256×256 plain-weave request end-to-end (backend pipeline + WebSocket snapshot + frontend) | **15.12 s** |
| PERF-06 | 2D interaction zoom frame | **160.8 ms** |
| PERF-06 | 2D interaction fit frame | **228.8 ms** |
| PERF-06 | Canvas size in viewport | **809×380 CSS px** |
| PERF-06 | Giant-grid table handling | No table-open on the giant matrix (accessible table toggle remains available) |
| PERF-07 | 3D loom reference scene in headless Chromium WebGL (ANGLE/SwiftShader) | **181 frames / 3.01 s = 60.16 FPS** (P9 rAF sample; on-screen sampling correction below) |

Caveats: PERF-06 is measured/pass for 2D responsiveness with the
software/headless caveat (large matrices use viewport-culled cell cache + fast
raster path); PERF-07 is measured/pass in a software renderer/headless browser;
no physical-GPU profile was run. PERF-08 is not applicable to the selected
deterministic path; P6 candidate latency diagnostics remain diagnostic and are
not R1 runtime acceptance. The current Playwright `perf.spec.ts` checks zoom
and fit frames against `< 250 ms` and the 3D scene against ≥ 30 FPS; a full-suite
run can exhibit timing variance on the shared host, so isolated reruns are used
only to confirm the measurement, never to hide a regression.

Post-RC sampling correction and software LOD: the revamped workspace places the
3D loom below the matrix/draft sections, and the scene pauses rendering while
offscreen. The P9 PERF-07 script did not scroll the loom into view before
sampling; in the revamped layout the canvas is below the fold and
visibility-gated, so sampling at the workspace top counted browser
`requestAnimationFrame` callbacks rather than on-screen scene rendering. The
Playwright test now scrolls `#loom` into view and asserts the loom is inside the
viewport before sampling. Software WebGL
(SwiftShader/llvmpipe) uses reduced detail allowed by D-12 — 0.75 internal DPR
and antialiasing off, while hardware GPUs keep `dpr` 1–1.75 with antialiasing.
Post-RC on-screen headless SwiftShader measurements: **104 frames / 3006.9 ms =
34.59 FPS** in the full suite (isolated perf run: 119 frames / 3011.7 ms =
39.51 FPS) at canvas 580×290 and viewport 1280×900 (above the 30 FPS degraded
floor, below the 60 FPS target). An on-screen probe before the LOD ran at
~12.5 FPS under SwiftShader; the 60 FPS target on a physical GPU remains
unprofiled.

## 10. Frontend testing, visual verification and post-RC revamp

The post-RC frontend revamp kept the API, DSL and state logic intact (protected
files `lib/matrix.ts`, `lib/simulation.ts`, `lib/findings.ts`, `lib/pipeline.ts`,
`state/useSimulation.ts`, `api.ts` and all backend code were not modified for
visuals) and expanded the verification surface:

- **Routes:** `#/` (landing with real end-to-end demo, How it works, samples,
  studio CTA and About in navigation), `#/about`, `#/demo`, `#/demo/:key`,
  `#/samples`, `#/designs`, `#/studio` (start screen + loaded workspace),
  missing-route page. The guided demo is explicitly labelled as a frozen,
  precomputed deterministic sample run (not live backend state), with brief,
  interpretation, attribute provenance, ambiguity/clarification, follow-up,
  DSL/schema, validation (pass and fail examples), and validated spec panels.
  Navigation and mobile menu work from every route; "How it works" navigates
  home and scrolls to the section.
- **Live studio:** simplified start screen (prompt entry, verified example
  chips, brief explanation) and a consistent workspace with matrix panel, draft
  panels, validation/artifact inspectors, simulation controls, loom view and
  export bar. 2D matrix retains repeat/expanded, zoom/pan/fit, highlights,
  cell inspector and accessible table; 3D view retains the non-WebGL fallback;
  WebSocket sync uses snapshot + ordered events with duplicate/stale guards.
- **Clay character cast:** soft-clay woven characters specific to WEAVE (yarn
  wrap, warp/weft, bobbins, shuttles, heddle/loom creatures, swatch, stitch
  marks, knot buddy, flying shuttle) live in
  `apps/web/src/components/clay/` with unchanged re-exported public API and
  legacy aliases in `Brand.tsx`. They use smooth sculpted gradients, asymmetric
  organic silhouettes, expressive faces, chunky limbs, soft highlights/shadows
  and no fine textures or flat geometric stand-ins.
- **Accessibility and responsiveness:** keyboard-operable tabs/accordion/
  dialogs, text/symbol status, colour-independent validation cues, reduced-
  motion support, and mobile layout fixes (no horizontal overflow at 390 px;
  `.sample-tabs` and `.pipeline__track` constrained with `position: relative`).
- **Visual verification:** desktop 1440 and mobile 390 screenshots were
  reviewed for every route, the studio start/loaded states, the clay cast and
  the guided demo; the browser console showed no errors and
  `scrollWidth == clientWidth` held. Screenshots are kept in the session temp
  output folder, not committed.
- **Automated frontend tests:** 17 Vitest tests in 4 files (workspace utilities,
  frozen fixtures, simulation state guards, non-WebGL fallback) and 7 Playwright
  tests (landing/nav/About, samples gallery, guided demo interactions, live
  studio full API pipeline, sample workspace non-WebGL fallback, NFR-PERF-06,
  NFR-PERF-07). These are separate from the Python suite.

E2E runs require the API on `127.0.0.1:8000` and Vite on `127.0.0.1:5173`; the
Playwright config reuses existing servers when present or starts them with a
local SQLite DB (`artifacts/playwright.db`) and artifact store
(`artifacts/playwright-store`). Use `pnpm --dir apps/web test:e2e` from the
repository root and point `--output` at a temp folder to avoid committing
reports.

## 11. Security, isolation and privacy testing

Full details are in [07-security-and-privacy.md](07-security-and-privacy.md).
Summary of executed evidence:

- `tests/hardening/test_security_hardening.py` (4 tests): chunked/streamed body
  limit regression for S-1; SQL injection/path traversal containment; DSL/prompt
  content cannot execute code or read paths; static import containment for
  `packages/language` (no subprocess/socket/sqlite/DB/API/simulator/pattern/
  validation/design/network/ML/`os` imports).
- `tests/language/test_language_safety.py`: prompt injection, malicious model
  JSON/extra fields, shell snippets, secret-bearing provider exceptions,
  oversized input, bounded concurrency/rate, provider retries, degraded
  deterministic fallback.
- `tests/api`: error envelope/redaction, no stack traces/internal paths in 500s,
  logs with correlation ID and no prompts, SQLite/ORM parameterization, artifact
  content-hash verification/tamper rejection, backup tamper detection, CORS
  localhost defaults, rate limits on nlp/simulation, body/field bounds.
- Environment/secret hygiene: no secrets in tracked files; `.env*`, local DBs,
  artifacts, datasets, adapters and checkpoints are gitignored; provider keys
  and Kaggle tokens stay outside the repository.

## 12. Reliability and recovery testing

- Failed model call leaves existing designs/artifacts unchanged; failed compile
  creates no draft; failed validation is never success; failed stages create no
  downstream artifacts.
- Simulator fault preserves the last committed whole row; no partial pick;
  illegal transitions return structured `409 STATE_CONFLICT` and never mutate
  state.
- Restart marks active runs `interrupted` (never completed), preserves
  events/state, blocks commands until `reset`, then recovers; completed runs
  reload with identical hashes/events and WebSocket replay.
- Backup → fresh SQLite DB + artifact store restore verifies every artifact
  hash, refuses non-empty targets unless `--replace`, rejects tampered archives
  and refuses backups of corrupted stores; restored design re-simulates to the
  same simulation/matrix hashes (see
  [06-operations-and-reproducibility.md](06-operations-and-reproducibility.md) §5).
- Concurrent commands to one simulation are serialized/deterministic (in-process
  session lock); integration tests cover command sequencing and reconnect.

## 13. Acceptance gate evidence

| Gate | Status | Primary evidence |
|---|---|---|
| A1 — Language | **Deferred (future scope); not claimed/passed** | D-22; human data 0/300–600 and 0/150–300; deterministic language path authoritative; SLM/front-end diagnostic closed/not selected; 3B paused at step 200; synthetic diagnostics not acceptance-eligible |
| A2 — Compiler | Evidence complete (local); domain review deferred/provisional | Golden DSL → canonical IR/bytes/hash (`tests/golden/ir`, 5 golden IRs, `tests/golden/ir.json`); `tests/dsl` (49) + `tests/compiler` (32); spans/units/unknown-field/version negatives |
| A3 — Pattern engine | Evidence complete (local); provisional | 12 golden structure records, 5 golden DSL artifacts, `tests/patterns` (215), transforms/repeat/float metadata, 64×64 benchmark pass |
| A4 — Validation | Evidence complete (local); provisional | 14 pattern rules, 15 golden validation reports, `tests/validation` (238), 256×256 worst-case benchmark pass |
| A5 — Draft | Evidence complete (local); provisional | `tests/drafts` (81), golden drafts + capability failure (`tests/golden/p4-drafts.json`), reconstruction/property tests, 256×256 benchmark pass |
| A6 — Simulator | Evidence complete (local); provisional | `tests/simulator` (47), golden traces + fault (`tests/golden/p5-simulations.json`), atomic beat-up/illegal transition/no-partial-row, replay/snapshot/restart recovery, 100-pick step/accelerated benchmark pass |
| A7 — Visualization | Evidence complete (local); post-RC revamp verified | P7 commits `8e8baeb`/`4aa04b9`; post-RC landing/about/demo/samples/designs/studio revamp and clay cast visually verified desktop/mobile; build + 17 Vitest + 7 Playwright tests; NFR-PERF-06/07 measured with headless/SwiftShader caveat |
| A8 — Reproducibility | Evidence complete (local) | `scripts/reproducibility_check.py`: offline recompile reproduces IR/pattern/validation/draft/simulation hashes; backup → fresh restore → reload → 14/14 artifacts verified → re-simulate matches; frozen versions in [08-release-and-demo.md](08-release-and-demo.md) §2 |
| G9 — Integration/data (derived) | Complete for local RC with documented limitation | P8 commit `9c11555`; 54 API tests; `scripts/demo.py` and reproducibility check pass; browser consumes live API/WebSocket. Limitation: SQLite fallback + filesystem store tested; PostgreSQL-compatible DDL/Alembic verified, Docker/PostgreSQL not executed; D-14 no-auth local boundary |
| G10 — Quality/ops (derived) | Complete for local RC with documented limitations | Python 951 passed; frontend build + 17 Vitest + 7 Playwright; Ruff, strict mypy (80 files), docs check; NFR-PERF-01..07 met/measured (08 N/A); S-1 fix closed and re-tested; docs/demo/operator/release notes/acceptance evidence complete. Limitations: clean-machine/Docker/PostgreSQL execution and public-deployment auth remain out of local scope |

## 14. Traceability and definition of test completion

| Gate | Primary test families |
|---|---|
| A1 | Language schema/negative/E2E, gateway safety, model diagnostic harness, dataset validation |
| A2 | Grammar/golden IR/negative diagnostics, compiler CLI |
| A3 | Golden matrices, property/metamorphic transform tests, reproducibility |
| A4 | Positive/negative corpus, cyclic floats, symmetry/repeat/conflict rules |
| A5 | Reconstruction, capability/shortage, heddle split, shaft/treadle bounds |
| A6 | State machine, illegal transitions, completion/final matrix, replay/snapshot/fault |
| A7 | Vitest/Playwright, visual review, state-sync/non-WebGL/accessibility, performance |
| A8 | Hash stability, reload/re-simulate, version recording, backup/restore |
| G9 | API/DB/artifact/export E2E, restart recovery, demo, reproducibility script |
| G10 | Performance, security, static checks, docs/release checklist |

Release cannot claim a gate until measured evidence meets the documented
threshold on the documented reference environment. CI stages are: lint/format/
typecheck; unit + property tests (fast, no external services); golden
regression; integration tests with PostgreSQL/artifact store (containerized,
when available); frontend build + Vitest + Playwright; optional pinned model
evaluation (not every commit); scheduled/branch performance and security jobs.
Local execution covered the SQLite path and headless browser; containerized
PostgreSQL/CI execution remains a follow-up limitation.
