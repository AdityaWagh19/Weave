# WEAVE R1 API (Phase 8)

FastAPI backend that integrates the deterministic WEAVE core (DesignSpec /
BaselineAdapter NLP, DSL compiler, pattern engine, validators, draft compiler,
loom simulator, creative lowerer/preview) with:

- versioned REST/WebSocket API under `/api/v1`
- immutable, content-addressed artifact store (`sha256/xx/yy/<digest>`)
- SQLAlchemy 2 + Alembic metadata persistence (PostgreSQL-compatible schema;
  local SQLite fallback)
- orchestrated deterministic pipeline with persisted `DesignRun` versions
- in-process simulation session manager with persisted events/snapshots,
  command serialization, restart recovery and WebSocket replay
- exports: `.weave`, ZIP/JSON bundle with manifest, vector SVG, raster PNG, CSV
- operational baseline: correlation IDs, structured JSON logs (no prompts),
  health/readiness, metrics, rate limits, input/body bounds, idempotency keys,
  backup/restore and integrity checks.

## Trust boundary (D-14)

R1 is a **single-user, local/trusted-network** deployment with **no user
accounts, login, OAuth or multi-tenant authorization**. The API binds to
`127.0.0.1` by default. Exposing this service to an untrusted network requires
authentication and per-project authorization first (a release blocker).
CORS defaults only allow localhost dev origins (`http://localhost:5173`,
`http://127.0.0.1:5173`, `:3000` variants). Rate limits are in-memory and
per-process; simulation sessions are owned by one API worker (D-13). Do not run
multiple workers without a DB-backed session/worker model.

Secrets/config come from environment variables only; nothing sensitive is
checked in. Logs record metadata/correlation IDs/artifact hashes only — never
request bodies, full prompts, headers or secrets. Exports omit full prompts by
default and exclude event logs unless `include_events=true`.

## Configuration (environment variables)

| Variable | Default | Notes |
|---|---|---|
| `WEAVE_DATABASE_URL` / `DATABASE_URL` | `sqlite:///./artifacts/weave.db` | `postgresql://...` is normalized to `postgresql+psycopg://`; SQLite fallback lives under ignored `artifacts/` |
| `WEAVE_ARTIFACT_ROOT` | `./artifacts/store` | Content-addressed filesystem root |
| `WEAVE_ENV` | `development` | Informational |
| `WEAVE_API_HOST` / `WEAVE_API_PORT` | `127.0.0.1` / `8000` | Uvicorn binding |
| `WEAVE_AUTO_CREATE_SCHEMA` | `1` | Local/dev convenience; use Alembic (`alembic upgrade head`) for Postgres |
| `WEAVE_CORS_ORIGINS` | localhost dev origins | Comma-separated allowlist |
| `WEAVE_MAX_BODY_BYTES` | `1000000` | ASGI body guard |
| `WEAVE_MAX_PROMPT_CHARS` | `4000` | Prompt bound |
| `WEAVE_MAX_DSL_CHARS` | `100000` | DSL bound |
| `WEAVE_MAX_STRING_CHARS` | `4096` | Generic string bound |
| `WEAVE_MAX_LIST_ITEMS` | `512` | Generic list bound |
| `WEAVE_MAX_MATRIX_DIMENSION` | `256` | Pattern/draft matrix bound |
| `WEAVE_MAX_MATRIX_CELLS` | `65536` | Matrix cell bound |
| `WEAVE_MAX_EVENTS_PER_QUERY` | `5000` | Event query page bound |
| `WEAVE_MAX_EVENTS_PER_SIMULATION` | `20000` | Append limit guard |
| `WEAVE_MAX_FAST_FORWARD_PICKS` | `4096` | Command bound |
| `WEAVE_RATE_LIMIT_ENABLED` | `1` | Toggle in-memory limiter |
| `WEAVE_RATE_LIMIT_REQUESTS` | `10000` | Per-client sliding window (60 s default) |
| `WEAVE_RATE_LIMIT_WINDOW_SECONDS` | `60` | Window |
| `WEAVE_RATE_LIMIT_NLP` / `WEAVE_RATE_LIMIT_SIMULATION` | unset | Per-bucket overrides |
| `WEAVE_WS_HEARTBEAT_SECONDS` | `15` | WebSocket heartbeat |
| `WEAVE_WS_IDLE_TIMEOUT_SECONDS` | unset | Optional idle close (4408) |
| `WEAVE_LOG_LEVEL` / `WEAVE_LOG_JSON` | `INFO` / `1` | Structured logs |

## Run locally (Windows/PowerShell)

```powershell
uv sync --all-groups
$env:WEAVE_DATABASE_URL = "sqlite:///./artifacts/weave.db"
$env:WEAVE_ARTIFACT_ROOT = "./artifacts/store"
.venv\Scripts\python.exe -m uvicorn weave_api.main:app --host 127.0.0.1 --port 8000
# or from apps/api:
# .venv\Scripts\python.exe -m uvicorn main:app --app-dir apps/api --host 127.0.0.1 --port 8000
```

OpenAPI: `http://127.0.0.1:8000/openapi.json` / `/docs`.

## PostgreSQL / Docker Compose

The schema uses portable SQLAlchemy types (`JSON`, `DateTime(timezone=True)`,
`String`/`Text`, `Integer`, `Boolean`, FKs, unique/index constraints) and the
psycopg v3 driver is installed. Run migrations with:

```powershell
$env:WEAVE_DATABASE_URL = "postgresql://weave:weave@localhost:5432/weave"
.venv\Scripts\python.exe -m alembic -c alembic.ini upgrade head
```

`docker-compose.yml` (optional, **not executed in this environment** — Docker is
not available here) defines `postgres`, `api` and `web` services for local demo.
Verify Postgres/Compose on a machine with Docker before claiming production
readiness.

## Endpoints (`/api/v1`)

Health/ops:
- `GET /health`, `GET /ready`, `GET /metrics` (also unversioned aliases)
- `GET /operations/{operation_id}`, `GET /operations`

Designs / versions / exports:
- `POST /designs` (`{name, idempotency_key?}`) -> `201`
- `GET /designs` -> `{designs, count, total}`
- `GET /designs/{id}` -> design + `latest_run` (`DesignRun`); `?version_id=` selects
- `GET /designs/{id}/versions`
- `GET /designs/{id}/versions/{version_id}` and `/runs/{version_id}` -> `DesignRun`
- `POST /designs/{id}/requests` (`{prompt, idempotency_key?, async?}`) ->
  synchronous `DesignRun`; `async=true` -> `202` operation envelope
- `GET /designs/{id}/artifacts`
- `GET /designs/{id}/export?format=weave|json|zip|bundle|svg|png|csv|pdf`
  (`version_id?`, `include_events?`) — `json`/`zip`/`bundle` are the ZIP JSON
  bundle; `pdf` is deferred (`422 EXPORT_FORMAT_UNSUPPORTED`)
- `GET /artifacts/{hash}` — verified immutable bytes

Manual/fallback pipeline stages (all persist artifacts):
- `POST /nlp/interpret`, `/dsl/generate`, `/compiler/compile`,
  `/patterns/generate`, `/validate`, `/drafts/generate`

Simulations:
- `POST /simulations` (`{draft|draft_hash|draft_id|artifact_hash, options?, auto_run?, simulation_id?, idempotency_key?}`) -> `201`
- `GET /simulations`, `GET /simulations/{id}`
- `POST /simulations/{id}/commands` (`{command|action, max_picks?, idempotency_key?}`)
  commands: `run`, `step`, `step_phase`, `pause`, `resume`, `reset`,
  `fast_forward`, `stop`, `start`
- `GET /simulations/{id}/state`
- `GET /simulations/{id}/events?after=N&limit=M`
- `WS /simulations/{id}/events` (`?after_sequence=N` or send
  `{"type":"subscribe","after_sequence":N}`): server sends `snapshot` then
  ordered `event` messages; supports `ping`/`pong`, `heartbeat`, duplicate
  suppression by sequence; close codes 4400 (bad message/subscribe), 4404 (not
  found), 4408 (idle), 1011 (internal).

Error envelope (all HTTP errors):

```json
{"error":{"code":"CAPABILITY_SHORTAGE","message":"...","stage":"draft",
 "details":{"required_shafts":5,"available_shafts":4},
 "findings":[{"rule_id":"DRAFT_CAPABILITY_SHAFTS","severity":"error",
  "message":"...","coordinates":null,"direction":null,"expected":["2..4 shafts"],
  "actual":"5 shaft(s) required","span":null,"suggestion":"..."}],
 "correlation_id":"req_..."}}
```

HTTP mapping: `400` request validation/bounds, `404` not found, `409` state or
idempotency conflict, `413` oversized body, `422` DSL/design/validation/draft/
capability/export semantic errors, `429` rate limited, `500` integrity/internal
(no stack traces/paths), `503` dependency (DB/artifact store) unavailable. Every
response carries `X-Request-ID` and `X-Correlation-ID`.

## Persistence & artifacts

Tables (`apps/api/src/weave_api/db/models.py`): `designs`, `design_requests`,
`design_versions`, `weave_programs`, `compilation_artifacts`,
`pattern_artifacts`, `validation_reports`, `weaving_drafts`, `loom_profiles`,
`simulation_runs`, `simulation_events`, `model_runs`, `artifact_objects`,
`operations`, `idempotency_keys`. Large docs/matrices/events/snapshots live in
the artifact store; tables keep hashes, URIs, sizes, media types, small JSON and
linkage constraints. New requests/runs append rows; previous versions remain
recoverable and hash-verifiable.

Alembic:
- Config: root `alembic.ini`, env `apps/api/alembic/env.py`
- Initial revision: `apps/api/alembic/versions/0001_initial_schema.py`
- Helpers: `weave_api.db.maintenance` (`migrate_database`, `ensure_schema`,
  `repair_database`, `verify_artifact_integrity`, `verify_design_integrity`)

Artifact store: content-addressed layout `sha256/<digest[:2]>/<digest[2:4]>/<digest>`,
unique temp file + fsync + atomic `os.replace`, digest verification on reads
(missing/corrupt rejected). `ArtifactService.delete_unreferenced(session, digest)`
is maintenance-only and refuses leaves referenced by design versions or
simulation runs. `S3CompatibleArtifactStore` is an adapter seam (inject a
boto3-compatible client); R1 uses the filesystem adapter.

## Backup / restore

Functions in `weave_api.backup` plus CLI:

```powershell
.venv\Scripts\python.exe -m weave_api.backup create .\artifacts\backup.zip
.venv\Scripts\python.exe -m weave_api.backup restore .\artifacts\backup.zip --replace
```

The ZIP contains `manifest.json` (table counts, artifact hashes),
`database.json` (logical dump of all tables; no DB credentials) and every
artifact object under `artifacts/<digest>`. Restore verifies every artifact
SHA-256 before inserting rows, restores via the atomic store, runs integrity
verification, and refuses non-empty targets unless `replace=True`. Tests cover
backup -> restore -> reload design -> verify hashes -> re-simulate and compare
simulation hash.

## Known limitations (R1)

- PostgreSQL and Docker Compose were not run in this environment (no Docker or
  psql); SQLite is the tested local fallback and schema/types are
  Postgres-compatible. `psycopg` is installed for Postgres.
- Single-worker in-process simulation sessions and in-memory rate limits (D-13).
  Multi-worker deployment needs a DB-backed session/worker model and shared rate
  limits.
- No authentication/authorization (D-14 local/trusted boundary).
- PDF export is deferred (`Should`) and returns `422 EXPORT_FORMAT_UNSUPPORTED`;
  CSV matrix is implemented (`Should`).
- Deterministic BaselineAdapter only; no SLM/ML request-time path is used.
- SQLite stores timezone-naive datetimes internally; API serialization treats
  them as UTC ISO-8601 strings.
