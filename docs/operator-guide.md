# WEAVE Operator Guide (R1, local/trusted)

Status (2026-12-25): **P9 Done — local release candidate `0.1.0`.** Backend P8
operational surface (commit `9c11555`), P7 browser workspace (commits
`8e8baeb`/`4aa04b9`) and P9 hardening evidence are complete for the local
release candidate. R1 is a **single-user, local/trusted-network** deployment
with **no accounts or authentication** (D-14) and a single API worker (D-13).
PostgreSQL/Docker were not available in the reference environment; SQLite
fallback + filesystem artifact store are the tested configuration. Do not
expose this service to an untrusted network until authentication, per-project
authorization, TLS, shared rate limiting and a seeded/managed database are
added.

Canonical endpoint/config reference: [`apps/api/README.md`](../apps/api/README.md).
Full environment table: `apps/api/src/weave_api/config.py`.

## 1. Process and storage topology

```text
browser / API client (localhost)
        -> FastAPI service (one worker; in-process simulation sessions + rate limits)
             -> SQLAlchemy metadata DB (SQLite fallback; PostgreSQL-compatible schema/Alembic)
             -> filesystem artifact store (content-addressed sha256/xx/yy/<digest>)
```

- SQLite default: `sqlite:///./artifacts/weave.db` (under gitignored
  `artifacts/`); artifact root default `./artifacts/store`.
- PostgreSQL: set `WEAVE_DATABASE_URL=postgresql://user:pass@host:5432/weave`
  (normalized to `postgresql+psycopg://`), run
  `.venv\Scripts\python.exe -m alembic -c alembic.ini upgrade head`, and set
  `WEAVE_AUTO_CREATE_SCHEMA=0` in production. The schema uses portable
  SQLAlchemy types and the migration `0001_initial`; it was DDL-tested for the
  PostgreSQL dialect and Alembic-tested on SQLite, **not run against a live
  PostgreSQL server** in this environment.
- Artifact store: content-addressed, temp file + fsync/replace atomic writes,
  SHA-256 verification on read. Back up the store together with the DB.
- Do not run multiple API workers: simulation ownership/WebSocket fan-out and
  rate limits are in-process (D-13). A multi-worker deployment requires a
  DB-backed session/worker model and shared limiter.

## 2. Configuration (environment variables, defaults)

Secrets/config come from environment variables only; nothing sensitive is
checked in. `.env*` is gitignored. Key settings:

| Variable | Default | Purpose / notes |
|---|---|---|
| `WEAVE_DATABASE_URL` / `DATABASE_URL` | `sqlite:///./artifacts/weave.db` | Metadata DB; Postgres supported via psycopg |
| `WEAVE_ARTIFACT_ROOT` | `./artifacts/store` | Content-addressed artifact files |
| `WEAVE_ENV` | `development` | Informational |
| `WEAVE_API_HOST` / `WEAVE_API_PORT` | `127.0.0.1` / `8000` | Bind localhost by default; do not expose without auth |
| `WEAVE_AUTO_CREATE_SCHEMA` | `1` | Local/dev convenience; use Alembic for Postgres |
| `WEAVE_CORS_ORIGINS` | localhost `:5173`/`:3000` dev origins | Comma-separated allowlist |
| `WEAVE_MAX_BODY_BYTES` | `1000000` | ASGI body guard (Content-Length and streamed/chunked bodies) |
| `WEAVE_MAX_PROMPT_CHARS` | `4000` | NL prompt bound |
| `WEAVE_MAX_DSL_CHARS` | `100000` | DSL source bound (core parser also caps at 65,536) |
| `WEAVE_MAX_STRING_CHARS` / `WEAVE_MAX_LIST_ITEMS` | `4096` / `512` | Generic payload bounds |
| `WEAVE_MAX_MATRIX_DIMENSION` / `WEAVE_MAX_MATRIX_CELLS` | `256` / `65536` | Pattern/draft matrix bounds |
| `WEAVE_MAX_EVENTS_PER_QUERY` / `..._PER_SIMULATION` | `5000` / `20000` | Event page / append bounds |
| `WEAVE_MAX_FAST_FORWARD_PICKS` | `4096` | Fast-forward command bound |
| `WEAVE_RATE_LIMIT_ENABLED` / `..._REQUESTS` / `..._WINDOW_SECONDS` | `1` / `10000` / `60` | Per-process sliding window |
| `WEAVE_RATE_LIMIT_NLP` / `WEAVE_RATE_LIMIT_SIMULATION` | unset | Per-bucket overrides (unset uses global limit) |
| `WEAVE_WS_HEARTBEAT_SECONDS` / `..._POLL_SECONDS` / `..._IDLE_TIMEOUT_SECONDS` | `15` / `0.05` / unset | WebSocket streaming behavior; idle close code `4408` |
| `WEAVE_LOG_LEVEL` / `WEAVE_LOG_JSON` | `INFO` / `1` | Structured metadata-only logs |

Limits are enforced before/alongside core validation; over-limit work is
rejected with a structured 400/413/422 error, never silently truncated. See
[`security-audit.md`](security-audit.md) §2 for the tested controls.

## 3. Start, health and shutdown

```powershell
uv sync --all-groups
$env:WEAVE_DATABASE_URL = "sqlite:///./artifacts/weave.db"
$env:WEAVE_ARTIFACT_ROOT = "./artifacts/store"
.venv\Scripts\python.exe -m uvicorn weave_api.main:app --host 127.0.0.1 --port 8000
```

Probes: `GET /api/v1/health` (liveness), `GET /api/v1/ready` (DB + artifact
store checks; 503 with `DEPENDENCY_*` when unavailable), `GET /api/v1/metrics`
(counters/status codes). During startup the app marks any persisted
`running`/`paused` simulations as `interrupted`; it never claims completion.
Shutdown disposes DB connections. For an optional local Docker/Postgres demo,
see `docker-compose.yml` — it is configuration only here (not executed) and
uses dev-only example credentials; do not use it as production config.

## 4. Backup, restore and integrity checks

The backup ZIP contains `manifest.json` (table counts, artifact hashes),
`database.json` (logical dump of all tables; no DB credentials) and every
artifact under `artifacts/<digest>`. Restore verifies every SHA-256 before
inserting rows, restores via the atomic store, runs integrity verification and
refuses non-empty targets unless `--replace` is given.

```powershell
# create (uses WEAVE_DATABASE_URL / WEAVE_ARTIFACT_ROOT or explicit flags)
.venv\Scripts\python.exe -m weave_api.backup create .\artifacts\backup.zip
# restore into a fresh DB + artifact store (or --replace to overwrite existing rows)
.venv\Scripts\python.exe -m weave_api.backup restore .\artifacts\backup.zip --replace
```

Run `scripts/reproducibility_check.py` to exercise create → backup → fresh
restore → reload → verify all artifact hashes → re-simulate and compare hashes
(see [`reproducibility-report.md`](reproducibility-report.md)). Maintenance
helpers: `weave_api.db.maintenance` (`migrate_database`, `repair_database`,
`verify_artifact_integrity`, `verify_design_integrity`). Artifact deletion via
`ArtifactService.delete_unreferenced` refuses objects still referenced by design
versions or simulation runs. Back up DB and artifact store together; test
restores periodically; protect backups because they contain user prompts/designs.

## 5. Operations and troubleshooting

| Symptom / code | Meaning and action |
|---|---|
| `413 REQUEST_TOO_LARGE` | Body exceeds `WEAVE_MAX_BODY_BYTES` (works for Content-Length and streamed/chunked bodies). Reduce payload or raise limit deliberately. |
| `400 REQUEST_INVALID` | Malformed JSON/schema/field type/bounds; details redact input values. Fix request payload. |
| `400 REQUEST_TOO_LARGE` | Prompt/DSL/string/list/matrix field bound exceeded; see config table. |
| `422` `CAPABILITY_SHORTAGE` / `DSL_*` / `VALIDATION_*` | Deterministic compile/validation/draft capability failure with structured findings. Adjust design or loom profile; no draft/simulation is created for failed stages. |
| `422 EXPORT_FORMAT_UNSUPPORTED` for `pdf` | PDF is a deferred `Should` item; use `.weave`, ZIP/JSON bundle, SVG, PNG or CSV. |
| `429 RATE_LIMITED` | Rate limit exceeded; honour `Retry-After`. Limits are per-process/in-memory. |
| `500 ARTIFACT_INTEGRITY_ERROR` | Missing/corrupt artifact or hash mismatch; refuse to run. Restore from a verified backup or repair store; inspect logs with correlation ID. Errors do not include paths/stack traces. |
| `500 INTERNAL_DATABASE_ERROR` / `503 DEPENDENCY_DATABASE` / `503 DEPENDENCY_ARTIFACT_STORE` | DB/artifact dependency failure; check paths, permissions, disk, DB service, and `/api/v1/ready`. |
| Simulation status `interrupted` after restart | Expected for runs active when the process stopped; events/state are preserved, commands return `409 STATE_CONFLICT` until `reset` recovers, then replay/run again. Completed runs reload with identical hashes. |
| `409 STATE_CONFLICT` / `IDEMPOTENCY_CONFLICT` | Illegal phase command or reused idempotency key with different payload; no partial pick is committed. |
| WebSocket closes `4400` / `4404` / `4408` / `1011` | Bad subscribe message / simulation not found / idle timeout / internal; reconnect with `after_sequence` to replay from stored events/snapshot. |
| SQLite `database is locked` under load | Single-writer SQLite fallback has `busy_timeout=30000`; avoid concurrent writers/heavy background load or use PostgreSQL for larger use. |
| High validation latency on 256×256 | Worst-case invalid validation measured ~1.1 s median / 1.28 s p95 on the 8 GB reference machine (within 2 s target); see [`benchmark-report.md`](benchmark-report.md). |

Logs are structured JSON with `correlation_id`, `method`, route, status,
duration, stage and artifact hashes/error codes; request bodies, full prompts,
headers and secrets are not logged. Every response carries `X-Request-ID` and
`X-Correlation-ID` for support correlation. Audit/metrics details:
[`security-audit.md`](security-audit.md).

## 6. Model/adapter and data-handling notes

- Request-time API uses the deterministic `BaselineAdapter`; the SLM/front-end
  diagnostic is closed/not selected, so no inference worker, GPU or model
  weights are required for R1 serving. P6 model artifacts/configs stay outside
  the repo and are not loaded by the API.
- Never commit secrets, API keys, tokens, model weights/adapters, checkpoints,
  datasets or generated artifacts; keep `.env*`, credentials and cloud tokens
  outside the repository. Cloud training/evaluation (D-20) is synthetic-only
  and must never upload human-authored held-out prompts, human-reviewed seeds,
  private data, secrets or API keys.
- Human evidence/A1 acceptance and DR-01..DR-10 domain review are Deferred
  (future scope) per D-22; do not fabricate/relabel/upload human data or claim
  A1 acceptance. Keep backups/artifacts access-controlled.
- Before any public/multi-user exposure: add authentication and per-project
  authorization (D-14), TLS, shared rate limits/session persistence, Postgres
  runtime validation, and complete the frontend security/dependency/TLS review
  (the P7 workspace is implemented and tested locally, but public deployment is
  not claimed). Until then, bind to localhost/trusted network only.
