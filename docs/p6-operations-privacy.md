# P6 — Operations, privacy and containment (T6.9)

Status: **Implemented for the P6 language layer; API-level exposure remains P8**.
This page records the security/privacy contract, containment tests and the
degraded/manual path for natural-language interpretation. See
[`p6-language-gateway.md`](p6-language-gateway.md) for the DesignSpec/emitter/
gateway contract and [`language-and-ir.md`](language-and-ir.md) for the frozen
grammar.

Last updated: 2026-12-24.

## 1. Trust boundary

Natural language and model output are **untrusted data**. The model has no
database, filesystem, shell, network, tool or simulator access. It receives only
the user prompt (after input checks) and, during a bounded repair, the previous
validation error; it never receives secrets, stored designs or project data.
Model output is accepted only after DesignSpec schema/type/registry validation,
and candidate DSL only after the normal parser/semantic/compiler gates. The
deterministic DSL emitter from a validated DesignSpec is the guaranteed path
(D-07).

## 2. Input/output bounds and limits

`GatewayOptions` (all enforced and tested):

| Option | Default | Bound |
|---|---|---|
| `max_input_chars` | 4000 | non-empty string ≤ limit; otherwise `NLP_INVALID_INPUT` |
| `timeout_seconds` | 15.0 | adapter/model-DSL call timeout → `NLP_MODEL_TIMEOUT` |
| `max_repair_attempts` | 1 | 0..3 bounded schema/DSL repair attempts |
| `max_concurrent_calls` | 4 | 1..64; excess calls fail fast with `NLP_CONCURRENCY_EXCEEDED` |
| `max_calls_per_minute` | `None` (off in core) | positive integer; sliding-window limit → `NLP_RATE_LIMITED` |
| `rate_window_seconds` | 60.0 | positive sliding window |
| `max_provider_retries` | 0 | 0..3 bounded retries on transient provider exceptions (no retry on concurrency/rate-limit errors) |
| `retry_backoff_seconds` | 0.05 | 0..5 exponential backoff base between provider retries |

The local HF adapter also bounds `max_input_tokens` (default 2048),
`max_new_tokens` (default 192), decoding is greedy (`do_sample: false`) and
`local_files_only: true` by default. Model-authored DSL is disabled by default
and, when enabled, goes through bounded compile repair. The evaluation harness
passes an explicit `timeout_seconds` to the gateway (default 180 s, validated
1..900) and records it in `evaluation_controls` and resumable state so long
generations are not cancelled by the 15 s gateway default; D-09 latency
measurement is unchanged.

## 3. Prompt injection and malformed output

Adversarial prompts and malicious model outputs are rejected as ordinary
invalid candidates: unknown fields (including `__import__`/`command` keys),
shell/SQL/path-like text, invalid JSON/enums/types, unsupported structures and
contradictory `status = ok` claims all produce structured diagnostics. They
never execute, mutate canonical artifacts or bypass validation. Tests live in
`tests/language/test_language_safety.py` and
`tests/language/test_language_gateway.py`.

## 4. Logging, redaction and retention

- `ModelRunProvenance`, `GatewayResult` and evaluation reports record **hashes**
  of inputs/outputs and the model/adapter/template/decoding configuration, not
  raw prompt text or model output.
- The gateway does not log prompts or results. Applications wiring the gateway
  must avoid logging request bodies at default level; if debug logging is used,
  redact secrets/credentials and do not persist raw prompts or model output.
- Raw datasets, adapters, checkpoints and local caches stay under ignored paths
  (`datasets/raw/`, `ml/out/`, `models/`, `adapters/`) on the project-controlled
  machine (D-17 local-first default/fallback). Optional cloud-assisted
  LoRA/QLoRA training and synthetic-only evaluation sweeps are allowed under
  D-20 (2026-12-21) for synthetic/curriculum data only via Google Colab CLI /
  cloud GPU (existing tooling/fallback), and under the dated **D-20 amendment
  (owner, 2026-12-24)** via Kaggle Notebooks T4 x2 (approx. 30 GPU-h/week, 12h
  sessions) for long synthetic-only runs; never upload
  human-authored held-out prompts, human-reviewed seeds, private/user data,
  secrets, credentials, API keys or Kaggle/OAuth tokens; enforce synthetic
  provenance, hashed dataset bundles and
  manifest/hash verification; keep Kaggle credentials/API keys outside the repo
  and datasets/kernels private; download/verify adapters/results locally and
  clean up remote temp data/caches/sessions. Human-authored held-out evaluation
  stays local/controlled. Colab tooling/runbook/configs are delivered with a
  hard synthetic-only guard, deterministic bundle/hash verification, dry-run and
  session stop in `finally`; dry-runs succeeded for the v1 smoke configs and v2
  0.5B config. Real Colab T4 v1 smokes and clean 0.5B/1.5B v2 triage diagnostics
  have run via the isolated native-Windows Colab CLI (T4 only on the current
  Colab account); 1.5B was selected triage winner and its full training
  (`fd3e838`) and evaluation (`6adc4a0`) completed as synthetic diagnostics only
  (`acceptance_eligible_human_heldout=false`, `a1_acceptance_status=fail`):
  validation passed all quality checks except latency p95 39.137 s; independent
  failed exact_match 0.3882 and latency p95 61.875 s. Both 0.5B and 1.5B fail
  the quality gates, so 3B fallback training started 2026-12-24 and was then
  cleanly paused at the synced step-200 checkpoint
  (`ml/out/colab/p6-creative-qwen3b-qlora-v2/synced/checkpoints/step-200`,
  preserved; resumable; pending owner stop/go; no 3B result; no owner decision
  made now) to free the T4 for the owner-directed
  Groq/Gemini front-end diagnostic experiment (synthetic diagnostic only, not
  acceptance evidence; no threshold/acceptance changes). The host-side
  provider-configurable OpenAI-compatible normalizer
  (`ml/inference/groq_normalizer.py`) has guardrails/fallback/key-pool rotation;
  5 Groq keys and 6 Gemini keys are stored outside the repo (never committed,
  logged or uploaded). Two 60-case Groq smokes are recorded; the full 1080-case
  Gemini normalization artifact completed (`gemini-3.5-flash-lite`, prompt
  version `weave-groq-query-normalizer-1.0`, 1080 records: 608 passthrough / 364
  ok / 108 fallback / 0 errors, SHA-256
  `fb7c5380af94aac3b16fc6b8753d15e93b8be36a7d170f50ff9f7616748bb5bd`); the Kaggle
  2x T4 smoke passed (validation and independent jobs rc=0; torch 2.6.0+cu124;
  `cuda_available=true`; 2x Tesla T4; pinned requirements, model cache and
  frontend SHA verified; private assets dataset
  `adityawagh1904/weave-p6-15b-gemini-eval-assets`); the full Kaggle kernel
  `adityawagh1904/weave-p6-gemini-eval-full` **COMPLETED successfully** (elapsed
  17168.3 s / ~4h46m; 2x Tesla T4; torch 2.6.0+cu124; `cuda_available=true`;
  both validation 400 and independent 680 jobs rc=0): final validation schema
  0.8919, exact supported 0.8108, exact all 0.7575, E2E 0.8799, creative
  246/293, unsupported 0/27, clarification precision 0.9070 / recall 0.975,
  emitter 1.0, latency mean 20.761 s / p95 49.577 s (model p95 39.886 s),
  repairs 0:356 / 1:44, status errors 36 supported; final independent schema
  0.9145, exact supported 0.5411, exact all 0.5118, E2E 0.8487, creative
  427/680, unsupported 0/28, clarification precision 0.4878 / recall 0.9091,
  emitter 1.0, latency mean 25.505 s / p95 58.48 s (model p95 53.685 s), repairs
  0:595 / 1:85; both `quality_thresholds_met=false`,
  `a1_acceptance_status=fail`, failing D-09 gates and owner's 85-90% target.
  The deterministic hybrid router
  (`ml/inference/hybrid_frontend.py`, `ROUTER_VERSION =
  weave-hybrid-router-1.0`) is prepared (hybrid artifact 1080 records: 291
  normalized / 789 baseline routes; validation 327 identical to Gemini + 73
  passthroughs reverted; independent 0 differences); official hybrid evaluation completed (`adityawagh1904/weave-p6-hybrid-frontend-eval`,
  elapsed 16468.98 s / ~4h35m, 2x Tesla T4, both validation 400 and independent
  680 jobs rc=0; reports/provenance recorded): final validation schema 0.9189 /
  exact 0.8468 / E2E 0.9129 / creative 248/293 / clarification 0.95 / p95
  48.465 s; final independent schema 0.9145 / exact 0.5411 / E2E 0.8487 /
  creative 427/680 / clarification 0.4878 / p95 56.269 s; both
  `quality_thresholds_met=false`, `a1_acceptance_status=fail`, failing D-09 gates
  and 85-90% target; no active Kaggle runs remain; last observed GPU quota
  9.48 h used / 20.52 h remaining at 2026-12-24 ~22:40 local, refresh
  2026-12-26T00:00:00Z). Tooling milestones `2d984eb` (chunked resume
  upload), `2039ddd` (chunked adapter upload for eval) and `15128f9` (eval sync
  Windows lock resilience) are committed; the full local suite passes (893
  passed, 2026-12-24); Ruff, strict mypy (80 source files) and docs checks are
  clean.
  Synthetic-only training/evaluation reports, provenance and run logs are
  archived locally and in committed metrics; adapters and checkpoints remain
  gitignored. Kaggle/Groq/Gemini credentials and API keys stay outside the repo
  and are never logged, committed or uploaded; private Kaggle datasets/kernels
  are accessed only through manifest/hash-verified assets. Human-authored
  held-out prompts remain 0/150–300 and are never
  uploaded; human data, A1 acceptance evidence and DR-01..DR-10 domain review are
  owner-deferred to future scope (D-22, 2026-12-24) and are not current-phase
  blockers (A1 acceptance not claimed/passed).
- P8 durable storage should retain only the provenance records, diagnostics and
  hashes needed for audit; raw prompts/model runs retention is opt-in and local.

## 5. Degraded/manual path

If inference is unavailable, timed out, rate-limited or produces invalid output
after bounded repair, the gateway returns structured errors with no partial DSL/
IR. The deterministic baseline (`BaselineAdapter`) and a manually authored
DesignSpec mapping (`normalize_design_spec` → `emit_dsl` → `compile_source`)
remain available without any ML dependency; the P1 compiler CLI remains the
manual file-based path. Failed model calls never corrupt an existing design.

## 6. API exposure (P8)

The synchronous `LanguageGateway` limiter/concurrency options are ready to wrap
the P8 API endpoints. P8 owns request-body limits, auth/single-user baseline,
durable model-run persistence and endpoint-level rate-limit middleware; no
hosted inference API is used in R1 or at request time (D-17/D-20 as amended
2026-12-24: local
inference remains first-class; no hosted inference dependency; cloud compute is
training/synthetic-only evaluation sweeps only via Colab tooling/fallback and
Kaggle T4 x2 under the same guardrails; hosted runtime inference would
require a separate owner decision). The optional Groq/Gemini normalizer diagnostic
is host-side synthetic-only experiment tooling, not a UI layer or request-time
hosted inference dependency.
