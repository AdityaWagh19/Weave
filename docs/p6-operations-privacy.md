# P6 — Operations, privacy and containment (T6.9)

Status: **Implemented for the P6 language layer; API-level exposure remains P8**.
This page records the security/privacy contract, containment tests and the
degraded/manual path for natural-language interpretation. See
[`p6-language-gateway.md`](p6-language-gateway.md) for the DesignSpec/emitter/
gateway contract and [`language-and-ir.md`](language-and-ir.md) for the frozen
grammar.

Last updated: 2026-12-23.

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
  D-20 (2026-12-21) for synthetic/curriculum data only: never upload
  human-authored held-out prompts, human-reviewed seeds, private/user data or
  secrets; enforce synthetic provenance, hashed dataset bundles and
  manifest/hash verification; download/verify adapters/results locally and clean
  up remote temp data/caches/sessions. Human-authored held-out evaluation stays
  local/controlled. Colab tooling/runbook/configs are delivered with a hard
  synthetic-only guard, deterministic bundle/hash verification, dry-run and
  session stop in `finally`; dry-runs succeeded for the v1 smoke configs and v2
  0.5B config. Real Colab T4 v1 smokes and clean 0.5B/1.5B v2 triage diagnostics
  have run via the isolated native-Windows Colab CLI (T4 only on the current
  account); 1.5B selected triage winner and its full winner run is in progress.
  Synthetic-only training/evaluation reports, provenance and run logs are
  archived locally and in committed metrics; adapters and checkpoints remain
  gitignored. Human-authored held-out prompts remain 0/150–300 and are never
  uploaded.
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
hosted inference API is used in R1 or at request time (D-17/D-20: local
inference remains first-class; no hosted inference dependency; cloud compute is
training/synthetic-only evaluation sweeps only; hosted runtime inference would
require a separate owner decision).
