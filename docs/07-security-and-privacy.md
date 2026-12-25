# 07 — Security and Privacy

Status: local/trusted R1 security audit complete for the local release
candidate `0.1.0` (original P9 baseline commit `3e0918c`, tagged
`v0.1.0-rc1`; frontend revamp and documentation consolidation follow on
`main`). **One medium-severity input-limit bypass was found and fixed**; no
open high-severity findings were identified within the documented D-14
local/trusted boundary. No authentication or public-exposure claim is made.

R1 is a **single-user, local/trusted-network** tool with **no accounts, login,
OAuth or per-project authorization** (D-14). Default bind is `127.0.0.1:8000`;
CORS defaults allow only localhost dev origins. Public or multi-user exposure
requires authentication, per-project authorization, TLS and a shared
rate-limit/session store first; that work is deferred and is a release blocker
for any public deployment. A full frontend dependency/license and CSP/XSS audit
remains a pre-public-deployment follow-up rather than a completed P9 claim.

Related: [02-architecture.md](02-architecture.md),
[05-evaluation-and-testing.md](05-evaluation-and-testing.md),
[06-operations-and-reproducibility.md](06-operations-and-reproducibility.md),
[08-release-and-demo.md](08-release-and-demo.md).

## 1. Audit findings

| # | Finding | Severity | Status |
|---|---|---|---|
| S-1 | `WEAVE_MAX_BODY_BYTES` was enforced only from the `Content-Length` header. A `Transfer-Encoding: chunked` request with no `Content-Length` bypassed the guard (FastAPI surfaced a parse-error 400, not 413, after reading an unbounded body). | Medium (DoS/limit bypass) | **Fixed** in `apps/api/src/weave_api/middleware.py`: POST/PUT/PATCH bodies without a usable positive `Content-Length` are buffered up to `max_body_bytes` and rejected with a structured `413 REQUEST_TOO_LARGE` before the app handles them; the precheck remains for `Content-Length`. Regression test: `tests/hardening/test_security_hardening.py::test_chunked_request_without_content_length_is_size_bounded` |
| S-2 | `docker-compose.yml`/`Dockerfile` contain local development example credentials (`weave-local-dev-only`, `weave`) and map services on all interfaces for local demo use. | Low (dev-only config; not executed) | Accepted with documented local/trusted boundary (D-14). Do not reuse these credentials or expose the compose stack to an untrusted network; production requires auth/TLS/secret management. |
| S-3 | In-memory rate limits and in-process simulation sessions are per-process; multi-worker deployment would share neither. | Low (deployment limitation) | Accepted for R1 single-worker (D-13); documented in [06-operations-and-reproducibility.md](06-operations-and-reproducibility.md) and `apps/api/README.md`. |

No secrets were found in tracked files by a repository pattern scan (`git grep`
for private keys/token prefixes); `.env*`, local DBs and artifacts are
gitignored. Model weights/adapters and raw datasets are outside the repository.

## 2. Control verification

### 2.1 DSL and model containment (FR-DSL-004, DR-SEC-001/002)

- The DSL front end parses a bounded grammar into a typed AST; it never calls
  `eval`, `exec`, a shell, a template engine, the network or a path read. Parser
  bounds: `MAX_SOURCE_CHARS = 65,536`, value depth 8, list/map caps
  (`packages/dsl/src/weave_dsl/parser.py`).
- `tests/hardening/test_security_hardening.py::test_dsl_and_prompt_content_cannot_execute_code_or_read_paths`
  feeds shell, backtick, template and path-traversal content through
  `validate_source`/`compile_source` and the API request path: inputs are
  rejected or treated as inert string data, no marker file is created and no
  path content leaks. Malformed/version/unit/unknown-field negative tests live
  in `tests/dsl` (49 tests).
- `tests/hardening/test_security_hardening.py::test_language_and_model_adapter_import_containment`
  statically checks every `packages/language` source file: no imports of
  `subprocess`, `socket`, `sqlite3`, `psycopg`, `sqlalchemy`, FastAPI/Starlette,
  `weave_api`, `weave_simulator`, `weave_drafts`, `weave_patterns`,
  `weave_validation`, `weave_design`, network clients, ML frameworks or `os`.
  Core package boundaries are listed in
  [03-implementation-review.md](03-implementation-review.md) §6.2; in
  particular `weave-language` never depends on `weave-design`.
- `tests/language/test_language_safety.py` covers prompt injection, malicious
  model JSON/extra fields, shell snippets, provider exceptions containing a
  secret token, oversized input, bounded concurrency/rate and provider retries,
  and degraded deterministic fallback.
- The API request path uses the deterministic `BaselineAdapter`. The
  SLM/front-end diagnostic experiment is closed and not selected, so no
  request-time model weights, API keys or hosted inference calls are used.

### 2.2 P6 trust boundary, gateway bounds and privacy

Natural language and model output are **untrusted data**. The model has no
database, filesystem, shell, network, tool or simulator access. It receives only
the user prompt (after input checks) and, during a bounded repair, the previous
validation error; it never receives secrets, stored designs or project data.
Model output is accepted only after DesignSpec schema/type/registry validation;
candidate DSL only after the normal parser/semantic/compiler gates. The
deterministic DSL emitter from a validated DesignSpec is the guaranteed path
(D-07).

`GatewayOptions` (all enforced and tested):

| Option | Default | Bound / behavior |
|---|---|---|
| `max_input_chars` | 4000 | Non-empty string ≤ limit, else `NLP_INVALID_INPUT` |
| `timeout_seconds` | 15.0 | Adapter/model-DSL call timeout → `NLP_MODEL_TIMEOUT` |
| `max_repair_attempts` | 1 | 0..3 bounded schema/DSL repair attempts |
| `max_concurrent_calls` | 4 | 1..64; excess fails fast with `NLP_CONCURRENCY_EXCEEDED` |
| `max_calls_per_minute` | `None` (off in core) | Positive integer; sliding-window limit → `NLP_RATE_LIMITED` |
| `rate_window_seconds` | 60.0 | Positive sliding window |
| `max_provider_retries` | 0 | 0..3 bounded retries on transient provider exceptions (not on concurrency/rate-limit errors) |
| `retry_backoff_seconds` | 0.05 | 0..5 exponential backoff base between provider retries |

The local HF adapter also bounds `max_input_tokens` (default 2048) and
`max_new_tokens` (default 192), uses greedy decoding (`do_sample: false`) and
`local_files_only: true` by default. Model-authored DSL is disabled by default
and, when enabled, goes through bounded compile repair. The evaluation harness
passes an explicit `timeout_seconds` (default 180, validated 1..900) and records
it in `evaluation_controls` and resumable state; D-09 latency measurement is
unchanged. Adversarial prompts and malicious model outputs (unknown fields such
as `__import__`/`command`, shell/SQL/path text, invalid JSON/enums/types,
unsupported structures, contradictory `status = ok` claims) are rejected as
ordinary invalid candidates with structured diagnostics; they never execute,
mutate canonical artifacts or bypass validation.

**Logging, redaction and retention:**

- `ModelRunProvenance`, `GatewayResult` and evaluation reports record **hashes**
  of inputs/outputs and model/adapter/template/decoding configuration, not raw
  prompt text or model output.
- The gateway does not log prompts or results. Applications wiring the gateway
  must avoid logging request bodies at default level; debug logging must redact
  secrets/credentials and must not persist raw prompts or model output.
- Raw datasets, adapters, checkpoints and local caches stay under ignored paths
  (`datasets/raw/`, `ml/out/`, `models/`, `adapters/`). P8 durable storage
  retains only the provenance records, diagnostics and hashes needed for audit;
  raw prompts/model runs retention is opt-in and local.
- Human-authored held-out prompts remain 0/150–300, are never uploaded and are
  never fabricated/relabelled. Human-reviewed seeds remain 0/300–600. D-22
  deferred human evidence/A1 acceptance and domain review to future scope.

**Degraded/manual path:** if inference is unavailable, timed out, rate-limited
or produces invalid output after bounded repair, the gateway returns structured
errors with no partial DSL/IR. The deterministic `BaselineAdapter` and manual
DesignSpec mapping (`normalize_design_spec` → `emit_dsl` → `compile_source`)
remain available without any ML dependency; the P1 compiler CLI remains the
manual file-based path. Failed model calls never corrupt an existing design.

**Cloud/synthetic-only training policy (D-20, amended 2026-12-24):** optional
cloud-assisted LoRA/QLoRA training and synthetic-only evaluation sweeps via
Google Colab CLI/cloud GPU and Kaggle Notebooks T4 x2 are allowed for
synthetic/curriculum data only. Never upload human-authored held-out prompts,
human-reviewed seeds, private/user data, secrets, credentials, API keys or
Kaggle/OAuth tokens. Credentials stay outside the repo; datasets/kernels stay
private with manifest/hash verification; synthetic provenance is enforced; local
inference remains first-class; hosted runtime inference requires a separate owner
decision; Modal and Azure remain not approved; full fine-tuning/from-scratch
are prohibited and 7B+ requires a separate explicit owner decision. D-09
thresholds and human-data budgets are unchanged. The Groq/Gemini normalizer
diagnostic is host-side synthetic-only experiment tooling, not a UI layer or a
request-time hosted inference dependency.

### 2.3 Input, body and payload limits (DR-API-004, DR-SEC-001)

Defaults enforced at API/core boundaries (`apps/api/src/weave_api/config.py`):
`WEAVE_MAX_BODY_BYTES=1000000`, `WEAVE_MAX_PROMPT_CHARS=4000`,
`WEAVE_MAX_DSL_CHARS=100000`, `WEAVE_MAX_STRING_CHARS=4096`,
`WEAVE_MAX_LIST_ITEMS=512`, `WEAVE_MAX_MATRIX_DIMENSION=256`,
`WEAVE_MAX_MATRIX_CELLS=65536`, `WEAVE_MAX_EVENTS_PER_QUERY=5000`,
`WEAVE_MAX_EVENTS_PER_SIMULATION=20000`, `WEAVE_MAX_FAST_FORWARD_PICKS=4096`.
Over-limit requests return structured 400/413/422 envelopes without silent
truncation. Evidence: `tests/api/test_api_contract.py::test_body_and_input_bounds`,
`test_chunked_request_without_content_length_is_size_bounded`, and the benchmark
limit probe (257-column matrix → 400 `REQUEST_TOO_LARGE`). A streamed body over
the limit is rejected with 413 before persistence (no design version row).

### 2.4 SQL injection and path traversal (DR-SEC-005, DR-API-006)

- API persistence uses SQLAlchemy ORM/bound parameters; the only raw statements
  are static SQLite `PRAGMA` statements and `SELECT 1` health checks. No
  user-controlled SQL string is concatenated. Backup uses table metadata for
  inserts and bound row batches.
- `tests/hardening/test_security_hardening.py::test_sql_injection_attempts_are_parameterized_and_not_echoed`
  stores an injection-style design name, verifies the row/table survive, and
  checks injection/traversal strings in design and artifact path parameters
  return structured 404/400 errors without SQLite/artifact-root/traceback
  leakage.
- Artifact store rejects non-hash/traversal digests and verifies SHA-256 on
  read; API artifact downloads never resolve filesystem paths from user input
  (`tests/api/test_artifacts.py`).

### 2.5 Artifact integrity and tamper rejection (DR-DAT-002)

- Content-addressed store layout `sha256/<xx>/<yy>/<digest>` with temp-file +
  atomic replace; reads verify SHA-256 and reject missing/corrupt objects.
- Tests: `tests/api/test_artifacts.py` (layout, atomic failure cleanup,
  corruption/missing rejection, concurrent dedupe, referenced deletion refusal),
  `tests/api/test_db_persistence.py::test_load_time_integrity_check_refuses_tampered_artifact`,
  `tests/api/test_simulations.py::test_simulation_tamper_detection`,
  `tests/api/test_backup_restore.py::test_restore_detects_tampered_backup_archive`.
  Tampered artifacts return `500 ARTIFACT_INTEGRITY_ERROR` without stack traces
  or filesystem paths.

### 2.6 Structured errors, logs and export privacy (DR-API-002, DR-OBS-001)

- All HTTP errors use
  `{"error": {code, message, stage, details, findings, correlation_id}}`;
  Pydantic validation details redact raw input values; 500 responses include no
  exception type/message/path/traceback (`tests/api/test_security_observability.py`).
- Logs are structured JSON with correlation IDs, method/route/status/duration,
  stage and artifact hashes/error codes; logs do not include request bodies,
  full prompts, headers or secrets (`JsonLogFormatter`, request middleware).
  Tests: `test_logs_have_correlation_id_and_do_not_log_prompt`,
  `test_validation_error_redacts_inputs_and_keeps_correlation`,
  `test_no_stack_trace_or_internal_path_in_errors`.
- Exports: ZIP/JSON bundles omit full prompts and raw event logs by default
  (`prompt_included=false`, `secrets_included=false`, `omitted` lists
  `prompt`/`events`); events are included only with `include_events=true`,
  which is explicit and local-request scoped. Manifest entries are SHA-256
  verified and tampering is rejected (`tests/api/test_exports.py`).
  `.weave`/artifact downloads intentionally contain the user's DSL/design data;
  treat artifacts and backups as user data in local storage. Full prompt text is
  persisted in the local `design_requests` table (needed for version history/UI)
  and returned by design-run APIs inside the trusted boundary; it is not logged
  or included in default exports.

### 2.7 Rate limits, CORS and deployment boundary (DR-SEC-004/005, D-14)

- Per-process sliding-window limiter with separate `nlp` and `simulation`
  buckets and configurable `WEAVE_RATE_LIMIT_*` overrides; returns `429
  RATE_LIMITED` with `Retry-After` and correlation ID
  (`tests/api/test_api_contract.py::test_rate_limit_on_nlp_and_simulation`).
- Default bind `127.0.0.1:8000`; CORS defaults allow only localhost dev origins
  (`test_cors_localhost_defaults`).
- R1 has no accounts/login/OAuth/per-project authorization. Public or
  multi-user exposure requires authentication, per-project authorization, TLS
  and shared rate limiting first; this audit makes no public-deployment claim.
- Docker Compose/Dockerfile are optional local demo config not executed here
  and not production hardened.

### 2.8 Backup/recovery and persistence

`weave_api.backup` writes a ZIP with manifest hashes, logical DB dump (no DB
credentials) and all artifact bytes; restore verifies every SHA-256 before
inserting rows, supports `--replace`, and refuses non-empty targets otherwise.
Executed end-to-end evidence is in
[06-operations-and-reproducibility.md](06-operations-and-reproducibility.md) §5;
interrupted simulations are marked `interrupted` (never falsely completed) and
replay/recovery is tested in
`tests/api/test_simulations.py::test_restart_marks_interrupted_and_reloads_completed`.

## 3. Dependency and license inventory

Project license: **MIT** (`LICENSE`). No Python dependencies were added in P9.
The post-RC frontend revamp added one Radix package
(`@radix-ui/react-accordion`) and local Geist font packages
(`@fontsource-variable/geist`, `@fontsource-variable/geist-mono`) to `apps/web`
and updated `pnpm-lock.yaml`; no backend dependency changed.

Direct Python packages and installed metadata licenses:

| Package | Version | License |
|---|---|---|
| lark | 1.3.1 | MIT |
| pydantic | 2.14.4 | MIT |
| fastapi | 0.168.4 | MIT |
| starlette | 1.11.2 | BSD-3-Clause |
| uvicorn | 0.58.0 | BSD-3-Clause |
| websockets | 16.1.1 | BSD-3-Clause |
| sqlalchemy | 2.1.10 | MIT |
| alembic | 1.20.1 | MIT |
| psycopg / psycopg-binary | 3.3.11 | LGPL-3.0-only (library dependency; not modified) |
| httpx | 0.29.0 | BSD-3-Clause (dev/test) |
| hypothesis | 6.173.3 | MPL-2.0 (dev/test) |
| pytest | 9.2.0 | MIT (dev/test) |
| ruff | 0.17.7 | MIT (dev) |
| mypy | 2.4.1 | MIT (dev) |

Model bases (not bundled in Git): the `Qwen/Qwen2.5-Instruct` 0.5B/1.5B/3B
family is Apache-2.0. Model weights/adapters/datasets are not bundled; only
configs, manifests, reports and generation code are committed.

Frontend runtime dependencies declared in `apps/web/package.json` include
React 19, `react-dom`, Vite 6 (dev), TypeScript 5.7 (dev), Three.js 0.188 /
`@react-three/fiber` / `@react-three/drei`, `gsap` + `@gsap/react`, `motion`,
`lenis`, `clsx`, `lucide-react`, Radix (`accordion`, `dialog`, `tabs`,
`tooltip`), `@fontsource-variable/geist`, `@fontsource-variable/geist-mono`,
and dev/test tooling (`@playwright/test`, `vitest`, Testing Library, jsdom).
Lockfiles are `uv.lock` and `apps/web/pnpm-lock.yaml`. **A full frontend
dependency/license audit was not performed in the backend-focused P9 audit and
remains a pre-public follow-up**; the list above is not a legal clearance.
No GPL/AGPL package is used by the backend. This is an inventory note, not legal
advice; the LGPL psycopg dependency should be confirmed as compatible library
use before distribution.

## 4. Residual risks and requirements before exposure

1. **Do not expose the API beyond localhost/trusted network** without adding
   authentication, per-project authorization, TLS, a shared rate-limit/session
   store and secrets management (D-14/D-13).
2. **Re-run body/limit and header checks behind the actual production ASGI
   server/reverse proxy** and test PostgreSQL runtime (not executed locally).
3. **Complete the frontend security review before any public/browser-facing
   deployment:** CSP/XSS, dependency/license audit, file download handling and
   accessibility audit. The P7 workspace and post-RC revamp are built/tested in
   headless Chromium with visual review, but public deployment is not claimed.
4. **Keep local backups/artifacts/DB access-restricted:** they contain user
   prompts and design data even though default exports redact prompts.
5. **Cloud training credentials and data:** keep provider API keys and
   Kaggle/OAuth tokens outside the repo and out of logs; never upload human-made
   held-out prompts, human-reviewed seeds, private/user data or secrets; keep
   datasets/kernels private with manifest/hash verification; clean up remote
   temp artifacts/sessions after verified download (D-20). 3B remains paused at
   the synced step-200 checkpoint pending owner decision; no active cloud runs.
6. **Deferred domain/human evidence:** A1 acceptance, human data and
   DR-01..DR-10 domain review remain Deferred (D-22); do not claim A1 passed or
   fabricate/upload human data.

## 5. Data classification and secret hygiene

| Data | Location | Handling |
|---|---|---|
| Design prompts, versions, artifacts, events, backups | Local DB (`artifacts/weave.db`), artifact store (`artifacts/store`), backup ZIP | User data; access-restrict local files; backups contain prompts/designs; default exports omit prompt/event logs |
| Secrets/API keys/tokens (Groq, Gemini, Kaggle, OAuth) | Outside the repository (local temp key files and user-profile credential paths) | Never committed, logged, uploaded or included in exports; key rotation handled by normalizer key-pool config |
| Model weights, adapters, checkpoints, raw datasets, local eval caches | Gitignored `ml/out/`, `models/`, `adapters/`, `datasets/raw/` | Project-machine local; never committed; cloud runs synthetic-only with cleanup |
| Logs | Process stdout/stderr (optionally JSON) | Correlation IDs, route/method/status/duration, stages, hashes, error codes; no bodies/prompts/headers/secrets |
| Synthetic diagnostic artifacts/reports | `ml/evaluation/results/`, `ml/training/results/` (committed reports/manifests only) | Provenance/hashes and metrics; marked not acceptance-eligible; no raw data |

## 6. Evidence commands

```powershell
.venv\Scripts\python.exe -m pytest -q
.venv\Scripts\python.exe -m pytest tests/hardening tests/api -q
.venv\Scripts\python.exe -m ruff check .
.venv\Scripts\python.exe scripts/check_docs.py
```

Current results: Python 951 passed (54 API + 4 hardening); the four hardening
tests cover the streamed-body-limit regression (S-1), SQL/path containment,
DSL/prompt non-execution/path containment and static language-package import
containment. Full security audit evidence: findings above, §2 control
verification, §3 dependency/license note, §4 residual risks.
