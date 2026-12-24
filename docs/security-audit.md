# WEAVE P9 Security, Isolation and Privacy Audit

Status (2026-12-25): local/trusted R1 security audit complete for the **local
release candidate `0.1.0`** (P7 commits `8e8baeb`/`4aa04b9`, P8 commit
`9c11555`, P9 changes in the working tree pending commit/tag). **One
medium-severity input-limit bypass was found and fixed**; no open high-severity
findings were identified within the documented D-14 local/trusted boundary. No
authentication or public-exposure claim is made. The P7 browser workspace is
implemented and verified by build, Vitest, Playwright E2E and visual review; a
full frontend dependency/license and CSP/XSS audit remains a pre-public-
deployment follow-up rather than a completed P9 claim.

Evidence commands run on 2026-12-25:

```powershell
.venv\Scripts\python.exe -m pytest -q
.venv\Scripts\python.exe -m pytest tests/hardening tests/api -q
.venv\Scripts\python.exe -m ruff check .
.venv\Scripts\python.exe scripts/check_docs.py
```

## 1. Findings

| # | Finding | Severity | Status |
|---|---|---|---|
| S-1 | `WEAVE_MAX_BODY_BYTES` was enforced only from the `Content-Length` header. A `Transfer-Encoding: chunked` request with no `Content-Length` bypassed the guard (FastAPI surfaced a parse-error 400, not 413, after reading an unbounded body). | Medium (DoS/limit bypass) | **Fixed** in `apps/api/src/weave_api/middleware.py`: POST/PUT/PATCH bodies without a usable positive `Content-Length` are buffered up to `max_body_bytes` and rejected with a structured `413 REQUEST_TOO_LARGE` before the app handles them; the precheck remains for `Content-Length`. Regression test: `tests/hardening/test_security_hardening.py::test_chunked_request_without_content_length_is_size_bounded` |
| S-2 | Docker Compose/Dockerfile contain local development example credentials (`weave-local-dev-only`, `weave`) and map services on all interfaces for local demo use. | Low (dev-only config; not executed) | Accepted with documented local/trusted boundary (D-14). Do not reuse these credentials or expose the compose stack to an untrusted network; production requires auth/TLS/secret management. |
| S-3 | In-memory rate limits and in-process simulation sessions are per-process; multi-worker deployment would share neither. | Low (deployment limitation) | Accepted for R1 single-worker (D-13); documented in [`operator-guide.md`](operator-guide.md) and `apps/api/README.md`. |

No secrets were found in tracked files by a repository pattern scan
(`git grep` for private keys/token prefixes); `.env*`, local DBs and artifacts
are gitignored. Model weights/adapters are outside the repository.

## 2. Control verification

### DSL and model containment (FR-DSL-004, DR-SEC-001, DR-SEC-002)

- The DSL front end parses a bounded grammar into a typed AST; it never calls
  `eval`, `exec`, a shell, a template engine, the network or a path read. Parser
  bounds: `MAX_SOURCE_CHARS = 65,536`, value depth 8, list/map caps (`packages/dsl/src/weave_dsl/parser.py`).
- `tests/hardening/test_security_hardening.py::test_dsl_and_prompt_content_cannot_execute_code_or_read_paths`
  feeds shell, backtick, template and path-traversal content through
  `validate_source`/`compile_source` and the API request path: inputs are
  rejected or treated as inert string data, no marker file is created and no
  path content leaks. Existing malformed/version/unit/unknown-field negative
  tests are in `tests/dsl` (49 tests).
- `tests/hardening/test_security_hardening.py::test_language_and_model_adapter_import_containment`
  statically checks every `packages/language` source file: no imports of
  `subprocess`, `socket`, `sqlite3`, `psycopg`, `sqlalchemy`, FastAPI/Starlette,
  `weave_api`, `weave_simulator`, `weave_drafts`, `weave_patterns`,
  `weave_validation`, `weave_design`, network clients, ML frameworks or `os`.
- `tests/language/test_language_safety.py` covers prompt injection, malicious
  model JSON/extra fields, shell snippets, provider exceptions containing a
  secret token, oversized input, bounded concurrency/rate and provider retries,
  and degraded deterministic fallback. `tests/language` (81 tests) and
  `tests/design` (46 tests) pass.
- The API request path uses the deterministic `BaselineAdapter`; the
  SLM/front-end diagnostic is closed/not selected, so no request-time model
  weights, API keys or hosted inference calls are used. P6 synthetic-only cloud
  guardrails (never upload human/private data or secrets) remain unchanged.

### Input, body and payload limits (DR-API-004, DR-SEC-001)

Defaults enforced at API/core boundaries (`apps/api/src/weave_api/config.py`):
`WEAVE_MAX_BODY_BYTES=1000000`, `WEAVE_MAX_PROMPT_CHARS=4000`,
`WEAVE_MAX_DSL_CHARS=100000`, `WEAVE_MAX_STRING_CHARS=4096`,
`WEAVE_MAX_LIST_ITEMS=512`, `WEAVE_MAX_MATRIX_DIMENSION=256`,
`WEAVE_MAX_MATRIX_CELLS=65536`, `WEAVE_MAX_EVENTS_PER_QUERY=5000`,
`WEAVE_MAX_EVENTS_PER_SIMULATION=20000`, `WEAVE_MAX_FAST_FORWARD_PICKS=4096`.
Over-limit requests return structured 400/413/422 envelopes without silent
truncation. Evidence: `tests/api/test_api_contract.py::test_body_and_input_bounds`,
`test_chunked_request_without_content_length_is_size_bounded`, benchmark limit
probe (257-column matrix → 400 `REQUEST_TOO_LARGE`). A streamed body over the
limit is now rejected with 413 before persistence (no design version row).

### SQL injection and path traversal (DR-SEC-005, DR-API-006)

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

### Artifact integrity and tamper rejection (DR-DAT-002)

- Content-addressed store layout `sha256/<xx>/<yy>/<digest>` with temp-file +
  atomic replace; reads verify SHA-256 and reject missing/corrupt objects.
- Tests: `tests/api/test_artifacts.py` (layout, atomic failure cleanup,
  corruption/missing rejection, concurrent dedupe, referenced deletion refusal),
  `tests/api/test_db_persistence.py::test_load_time_integrity_check_refuses_tampered_artifact`,
  `tests/api/test_simulations.py::test_simulation_tamper_detection`,
  `tests/api/test_backup_restore.py::test_restore_detects_tampered_backup_archive`.
  Tampered artifacts return `500 ARTIFACT_INTEGRITY_ERROR` without stack traces
  or filesystem paths.

### Structured errors, logs and export privacy (DR-API-002, DR-OBS-001)

- All HTTP errors use `{"error": {code, message, stage, details, findings,
  correlation_id}}`; Pydantic validation details redact raw input values; 500
  responses include no exception type/message/path/traceback
  (`tests/api/test_security_observability.py`).
- Logs are structured JSON with correlation IDs, method/route/status/duration,
  stage, artifact hashes/error codes; logs do not include request bodies, full
  prompts, headers or secrets (`JsonLogFormatter`, request middleware). Tests:
  `test_logs_have_correlation_id_and_do_not_log_prompt`,
  `test_validation_error_redacts_inputs_and_keeps_correlation`,
  `test_no_stack_trace_or_internal_path_in_errors`.
- Exports: ZIP/JSON bundles omit full prompts and raw event logs by default
  (`prompt_included=false`, `secrets_included=false`, `omitted` lists
  `prompt`/`events`); events are included only with `include_events=true`, which
  is explicit and local-request scoped. Manifest entries are SHA-256 verified
  and tampering is rejected (`tests/api/test_exports.py`). `.weave`/artifact
  downloads intentionally contain the user's DSL/design data; treat artifacts
  and backups as user data in local storage. Full prompt text is persisted in
  the local `design_requests` table (needed for version history/UI) and is
  returned by design-run APIs inside the trusted boundary; it is not logged or
  included in default exports.

### Rate limits and deployment boundary (DR-SEC-004, DR-SEC-005, D-14)

- Per-process sliding-window limiter with separate `nlp` and `simulation`
  buckets and configurable `WEAVE_RATE_LIMIT_*` overrides; returns `429
  RATE_LIMITED` with `Retry-After` and correlation ID
  (`tests/api/test_api_contract.py::test_rate_limit_on_nlp_and_simulation`).
- R1 has **no accounts, login, OAuth or per-project authorization**. Default
  bind is `127.0.0.1:8000`; CORS defaults allow only localhost dev origins
  (`test_cors_localhost_defaults`). Public or multi-user exposure requires
  authentication, per-project authorization, TLS and shared rate limiting
  first; this audit makes no public-deployment claim.
- `docker-compose.yml` / `apps/api/Dockerfile` are optional local demo config
  and were **not executed** here (Docker unavailable). They are not production
  hardened.

### Backup/recovery and persistence

`weave_api.backup` writes a ZIP with manifest hashes, logical DB dump (no DB
credentials) and all artifact bytes; restore verifies every SHA-256 before
inserting rows, supports `--replace`, and refuses non-empty targets otherwise.
Executed end-to-end evidence is in [`reproducibility-report.md`](reproducibility-report.md);
interrupted simulations are marked `interrupted` (never falsely completed)
and replay/recovery is tested in `tests/api/test_simulations.py::test_restart_marks_interrupted_and_reloads_completed`.

## 3. Dependency and license note

Project license: MIT (`LICENSE`). No new dependencies were added in P9.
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

Lockfiles are `uv.lock` (Python) and `apps/web/pnpm-lock.yaml` (frontend, P7
Done; a full frontend dependency/license audit remains a pre-public follow-up
not completed in this backend-focused audit). No
GPL/AGPL package is used by the backend. This is an inventory note, not legal
advice; the LGPL psycopg dependency should be confirmed as a compatible
dynamic/library use before distribution. Model weights/adapters/datasets are
not bundled in Git; only configs, manifests and reports are committed.

## 4. Residual risks and requirements before exposure

1. Do not expose the API beyond localhost/trusted network without adding
   authentication, per-project authorization, TLS, a shared rate-limit/session
   store and secrets management (D-14/D-13).
2. Re-run the body/limit and header checks behind the actual production ASGI
   server/reverse proxy and test PostgreSQL (not executed locally).
3. Before any public/browser-facing deployment, complete the full frontend
   security review (CSP/XSS, dependency/license audit, file download handling);
   the P7 workspace is built/tested in headless Chromium and visual review, but
   public deployment is not claimed.
4. Keep local backups/artifacts/DB access-restricted; they contain user prompts
   and design data even though default exports redact prompts.
