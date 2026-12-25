# 06 — Operations and Reproducibility

Status: R1 local release candidate `0.1.0` (tag `v0.1.0-rc1` on the original P9
baseline `3e0918c`; frontend revamp and documentation consolidation follow on
`main`). This document covers the reference environment, configuration,
service topology, backup/restore, troubleshooting, data retention,
reproducibility evidence, and the P6 synthetic-only training/evaluation
operations guardrails. R1 is a **single-user, local/trusted-network**
deployment with **no accounts/authentication** (D-14) and a single API worker
(D-13). PostgreSQL and Docker Compose runtime were **not executed** in the
reference environment; SQLite fallback + filesystem artifact store are the
tested configuration.

Related: [02-architecture.md](02-architecture.md),
[05-evaluation-and-testing.md](05-evaluation-and-testing.md),
[07-security-and-privacy.md](07-security-and-privacy.md),
[08-release-and-demo.md](08-release-and-demo.md). The API endpoint/config
reference is [`apps/api/README.md`](../apps/api/README.md).

## 1. Reference environment and capability profile

Measured 2026-12-14 and re-captured at benchmark time `2026-12-24T19:46:04Z`
(local 2026-12-25):

| Component | Observed | Implication |
|---|---|---|
| OS | Windows 11, build `10.0.26300`, AMD64 | Native development supported; Docker unavailable |
| CPU | 11th Gen Intel Core i5-11320H @ 3.20 GHz, 4 cores / 8 logical CPUs | Adequate for deterministic core, parser, tests, small-model inference |
| RAM | 8 GB installed (7.79 GiB usable), one 8 GB DDR4-3200 module | Main constraint; clean session required for training/benchmarks |
| GPU | NVIDIA GeForce GTX 1650, 4096 MiB VRAM, compute 7.5, driver `610.74` | Tight LoRA/QLoRA envelope; not used by deterministic workloads; frontend ran on SwiftShader |
| Disk | `D:` 200 GB, ~118 GB free | Enough for small models, datasets, artifacts |
| Python | CPython 3.12.1 (`.venv`) | Supported backend/test runtime; `>=3.12` |
| PyTorch / CUDA | torch 2.4.1+cu121 for local model work; CUDA available | GPU path operational for local small-model runs |
| Node / tools | Node v22.7.0; pnpm 10.33.0 (per profile); uv; Git 2.52.0; gh 2.72.0 | Frontend/tooling baseline |
| DB/storage | SQLite fallback (`sqlite:///...`) + filesystem content-addressed artifact store in temp dir | PostgreSQL/Docker not available locally |
| Frontend browser | Playwright headless Chromium 161 at 1280×900, DPR 1, Vite dev server, SwiftShader (ANGLE) | Software/headless perf caveat; no physical-GPU profile |

P9 benchmark package snapshot: Lark 1.3.1, Pydantic 2.14.4, FastAPI 0.168.4,
Starlette 1.11.2, Uvicorn 0.58.0, WebSockets 16.1.1, SQLAlchemy 2.1.10, Alembic
1.20.1, psycopg 3.3.11, HTTPX 0.29.0, Hypothesis 6.173.3, pytest 9.2.0, Ruff
0.17.7, mypy 2.4.1, `weave-api` 0.1.0. **NumPy is not installed** — the
deterministic core is pure Python.

### 1.1 Local-first training envelope (D-17, amended by D-20/D-21)

- Local training is the default/fallback: LoRA/QLoRA only for models up to
  1.5B, sequence length ≤ 768, batch size 1, gradient
  accumulation/checkpointing. `precision=auto` uses FP16 on Turing GPUs (GTX
  1650, Colab T4) and BF16 only on compute capability ≥8.
- Measured P0 spike: 0.5B fp16 LoRA fits (2.812 GB peak, 112.85 tokens/s);
  1.5B NF4 inference peaks 2.408 GB; SmolLM2-1.7B NF4 peaks 1.603 GB but first
  load took 271.8 s; 1.5B QLoRA 5-step smoke peaks 4.275 GB with 4.767 GB
  reserved (shared-memory spill) at 23.85 tokens/s; no model met D-09 on the
  31-case spike set. `SmolLM2-1.7B-Instruct` remains historical spike evidence
  only and is not part of the D-21 Qwen2.5-Instruct ladder.
- Ladder: `Qwen2.5-Instruct` 0.5B/1.5B/3B (Apache-2.0) with identical
  tokenizer, prompt template, target, splits, harness, seed and recipe; select
  the smallest passing candidate. No full fine-tuning or training from scratch;
  7B+ requires a separate explicit owner decision.
- Optional cloud-assisted LoRA/QLoRA training and synthetic-only evaluation
  sweeps (D-20, confirmed 2026-12-21; amended 2026-12-24 to add Kaggle
  Notebooks T4 x2 approx. 30 GPU-h/week / 12 h sessions alongside Colab
  tooling/fallback) are allowed **only for synthetic/curriculum data**.
- Never upload human-authored held-out prompts, human-reviewed seeds,
  private/user data, secrets, credentials, API keys or Kaggle/OAuth tokens.
  Human data counts remain 0/300–600 reviewed and 0/150–300 held-out and are
  never fabricated or relabelled. A1 acceptance and DR-01..DR-10 domain review
  are Deferred (future scope) per D-22.
- Request-time inference stays local; there is no hosted inference dependency
  at request time; the deterministic core/stages are fully offline and import
  no ML libraries. Hardware limits may change training method/model size, never
  R1 functional scope or validation strictness (D-09 unchanged).
- Weights, adapters, checkpoints, raw datasets and generated artifacts stay
  outside Git; only configs, manifests, reports and generation code are
  committed. The expanded data budget under D-21 is `p6-creative-v2` (17,355
  synthetic records), delivered and documented in
  [05-evaluation-and-testing.md](05-evaluation-and-testing.md) §7.2.

## 2. Service and storage topology

```text
browser / API client (localhost)
        -> FastAPI service (one worker; in-process simulation sessions + rate limits)
             -> SQLAlchemy metadata DB (SQLite fallback; PostgreSQL-compatible schema/Alembic)
             -> filesystem artifact store (content-addressed sha256/xx/yy/<digest>)
```

- SQLite default: `sqlite:///./artifacts/weave.db` under gitignored
  `artifacts/`; artifact root default `./artifacts/store`.
- PostgreSQL: set
  `WEAVE_DATABASE_URL=postgresql://user:pass@host:5432/weave` (normalized to
  `postgresql+psycopg://`), run
  `.venv\Scripts\python.exe -m alembic -c alembic.ini upgrade head`, and set
  `WEAVE_AUTO_CREATE_SCHEMA=0` in production. The schema uses portable
  SQLAlchemy types and migration `0001_initial`; it was DDL-tested for the
  PostgreSQL dialect and Alembic-tested on SQLite, **not run against a live
  PostgreSQL server** here.
- Artifact store: content-addressed, temp file + fsync/replace atomic writes,
  SHA-256 verification on read; back up the store together with the DB.
- Do not run multiple API workers: simulation ownership/WebSocket fan-out and
  rate limits are in-process (D-13). Multi-worker operation requires a
  DB-backed session/worker model and shared limiter.
- Optional `docker-compose.yml` / `apps/api/Dockerfile` are local demo
  configuration only, use dev-only example credentials, map services on all
  interfaces, and were **not executed** here. Not production hardened.
- The web app is a separate Vite/React static bundle or dev server
  (`apps/web`, default `http://127.0.0.1:5173`) calling `/api/v1` and the
  WebSocket stream. CORS defaults allow only localhost dev origins (`:5173`,
  `:3000`).

## 3. Configuration (environment variables)

Secrets/config come from environment variables only; nothing sensitive is
checked in; `.env*` is gitignored. Full table in
`apps/api/src/weave_api/config.py`.

| Variable | Default | Purpose |
|---|---|---|
| `WEAVE_DATABASE_URL` / `DATABASE_URL` | `sqlite:///./artifacts/weave.db` | Metadata DB; Postgres via psycopg |
| `WEAVE_ARTIFACT_ROOT` | `./artifacts/store` | Content-addressed artifact files |
| `WEAVE_ENV` | `development` | Informational |
| `WEAVE_API_HOST` / `WEAVE_API_PORT` | `127.0.0.1` / `8000` | Bind localhost by default; do not expose without auth |
| `WEAVE_AUTO_CREATE_SCHEMA` | `1` | Local/dev convenience; use Alembic for PostgreSQL |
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
rejected with a structured 400/413/422 error, never silently truncated. A
257-column matrix probe returned 400 `REQUEST_TOO_LARGE`.

## 4. Start, health, shutdown and demo

From the repository root with Python 3.12 and `uv`:

```powershell
uv sync --all-groups

# API (SQLite fallback)
$env:WEAVE_DATABASE_URL = "sqlite:///./artifacts/weave.db"
$env:WEAVE_ARTIFACT_ROOT = "./artifacts/store"
$env:WEAVE_LOG_LEVEL = "INFO"
.venv\Scripts\python.exe -m uvicorn weave_api.main:app --host 127.0.0.1 --port 8000
```

- OpenAPI UI: `http://127.0.0.1:8000/docs`.
- Probes: `GET /api/v1/health` (liveness), `GET /api/v1/ready` (DB + artifact
  store checks; 503 with `DEPENDENCY_*` when unavailable),
  `GET /api/v1/metrics` (counters/status codes). Responses carry
  `X-Request-ID` and `X-Correlation-ID`.
- Startup marks persisted `running`/`paused` simulations `interrupted`; it
  never claims completion. Shutdown disposes DB connections.
- Web app: `pnpm --dir apps/web install --frozen-lockfile` then
  `pnpm --dir apps/web dev`; open `http://127.0.0.1:5173`. Production build:
  `pnpm --dir apps/web build` (static output in `apps/web/dist`).

One-command deterministic demo (uses FastAPI `TestClient` with temporary/local
SQLite DB and artifact store; no network, secrets or external services; asserts
expected statuses and exits 0):

```powershell
uv sync --all-groups
.venv\Scripts\python.exe scripts/demo.py --work-dir .\artifacts\demo --output .\artifacts\demo\demo.json
```

The script verifies the scarf/throw/apron/cushion/placemat/creative prompts
(`ok`), `Waffle weave.` (`unsupported`), `A twill.` (`clarify`), 14+ artifacts
with SHA-256 download checks, step/run simulation and events, exports (`.weave`,
ZIP, SVG, PNG, CSV; `pdf` → `422 EXPORT_FORMAT_UNSUPPORTED`), ZIP manifest
verification/offline reproduction, and reload hash consistency. Bundle defaults
omit the prompt and event log (`prompt_included=false`,
`secrets_included=false`). Full walkthrough in
[08-release-and-demo.md](08-release-and-demo.md) §5.

## 5. Reproducibility and recovery evidence (P9 / A8)

Script executed on the P9 tree (P8 `9c11555` + P7 `8e8baeb`/`4aa04b9` + P9
changes): `.venv\Scripts\python.exe scripts/reproducibility_check.py --work-dir <temp>\weave-p9-repro`
→ exit code `0`, `"ok": true`.

### 5.1 Scenario and source hashes

Prompt (verified deterministic baseline, non-creative 2/2 twill):

> A navy 2/2 twill scarf with a 4x4 repeat, 20 cm wide and 160 cm long, and a
> four-pick float limit.

Pipeline through the API (`POST /api/v1/designs` then
`POST /api/v1/designs/{id}/requests`): status `ok`, design
`dsg_3e09d589437d47d1bfbebac4`, version `ver_2612411e6c304ff0a096caa6`, 14
immutable artifacts.

| Logical artifact | Hash |
|---|---|
| IR (`ir_hash`) | `8eed7da73d7601855d5e8dff4d0cd69c107191bdf0478d2d68dbe84478d5c2d1` |
| Pattern (`pattern_hash`) | `f515c19043285c768f86ab8b14d96e43b55d5bd399ae58ee92ce958b4874acdc` |
| Pattern validation report | `b543f281902fbbdd5907056befc25a8ce3da90e2d9eadff03ae5973a5f1a0e7f` |
| Draft (`draft_hash`) | `e6446f9f53dae5354a7757e236b529ba8b8f98384c5f8af25e9ea4791a05435c` |
| Simulation (`simulation_hash`) | `55f79aad922043375732f3c481752f5ff2b6de3a9ccbc9d5001009c99d644c16` |
| Final matrix hash | `01e2b8c1b11656a8266da1872f4b318ed0aee90065215daeeaba1ca5297128c9` |
| Preview content hash | `102097514c9212f70bad94486830a73603f2fd30d762018be2ec565522fb9ebc` |

All 14 artifacts downloaded through `/api/v1/artifacts/{hash}` matched their
SHA-256 and `size_bytes`.

### 5.2 Offline reproduction (same recorded versions)

Without the API, the script recompiled the exported DSL and re-ran each core
stage with the frozen versions:

| Step | Reproduced value | Match |
|---|---|---|
| `compile_source(dsl_source)` → IR hash | `8eed7da7…5c2d1` | equal to source IR |
| `ir_from_document(run["ir"])` → parsed IR hash | `8eed7da7…5c2d1` | equal |
| `generate_pattern(ir)` → pattern hash | `f515c190…acdc` | equal |
| `validate_pattern_from_ir(pattern, ir)` → report hash | `b543f281…a0e7f` | equal |
| `generate_draft(pattern)` → draft hash | `e6446f9f…435c` | equal |
| `parse_draft_document(run["draft"])` + `simulate_draft` | `55f79aad…4c16` / matrix `01e2b8c1…28c9` | equal |

ZIP bundle export SHA-256
`ecde21f7bccf5a4dd27678836cea025972d60e485990d359ae869a2fe14dbe7a`;
manifest verification passed (`verify_bundle_zip`), and
`reproduce_from_bundle` reproduced simulation hash `55f79aad…4c16`.

### 5.3 Backup, fresh restore and reload

`create_backup` produced `backup.zip` (19,314 bytes, SHA-256
`dff82fae993518023ef5a4afc275226fdafb99d8b71a2ed3d8a7975de26bcfcd`) with 14
artifacts and table counts including `designs: 1`, `design_versions: 1`,
`design_requests: 1`, `artifact_objects: 14`, `validation_reports: 3`,
`simulation_events: 24`, `simulation_runs: 1`, `weaving_drafts: 1`,
`loom_profiles: 1`, `compilation_artifacts: 1`, `pattern_artifacts: 1`,
`model_runs: 1`.

`restore_backup` into a **completely fresh SQLite DB + artifact store**:

- `ok: true`; `artifacts_restored: 14`; `artifacts_checked: 14`;
  `artifacts_ok: 14`; `missing: []`; `corrupt: []`;
  `missing_from_archive: []`.
- Restored API `/api/v1/ready` = 200; `GET /api/v1/designs/{id}` returned the
  same `version_id` and complete hash chain as the source.
- All 14 restored artifact downloads matched SHA-256; restored ZIP export
  verified and reproduced simulation hash `55f79aad…4c16`; restored final
  matrix equals source final matrix.
- Direct re-simulation from the restored DB draft artifact (`simulate_draft`)
  returned simulation hash `55f79aad…4c16` and final matrix hash
  `01e2b8c1…28c9`.

### 5.4 Frozen versions used

API `0.1.0`; artifact schema `1.0`; DesignSpec schema `1.0`; model prompt
template `p6-designspec-extract-1.5`; model target schema `1.0`; grammar `1.0`;
IR `1.0`; compiler `0.1.0`; pattern generator/schema `1.0`/`1.0`; validator/
validation schema/rule set `0.1.0`/`1.0`/`1.0`; draft compiler/schema/algorithm
`0.1.0`/`1.0`/`signature-grouping 1.0`; loom profile `1.0`; simulator `0.1.0`;
state/event/snapshot/simulation-result schemas `1.0`; creative motif/lowering/
realization/preview/session schemas `1.0`; backup format `weave-backup-v1`;
Alembic revision `0001_initial`; web package `0.1.0`. The full source-referenced
version table is in [08-release-and-demo.md](08-release-and-demo.md) §2.
Timestamps are excluded from logical artifact hashes; no version changed
between source, export, backup and restore.

### 5.5 Automated recovery evidence and limits

- `tests/api/test_backup_restore.py`: backup → fresh restore → reload → verify
  artifact hashes → re-simulate and compare; restore refuses non-empty targets
  without `replace`; tampered archive rejected; backup of corrupted store
  refused.
- `tests/api/test_simulations.py::test_restart_marks_interrupted_and_reloads_completed`:
  restart marks active runs `interrupted` (never completed), preserves
  events/state, blocks commands until `reset`, then recovers; completed runs
  reload with identical hashes/events and WebSocket replay.
- `tests/api/test_db_persistence.py`: Alembic `0001_initial` migration/schema;
  versions append-only new rows; integrity helpers and tamper refusal;
  PostgreSQL-compatible DDL compilation (not runtime execution).
- `tests/api/test_exports.py`: manifest hashes, tamper detection, round-trip;
  no prompt/events in bundles by default.
- **Not executed/verified:** PostgreSQL runtime, Docker Compose, Linux/macOS
  execution, multi-worker deployment, clean-machine install. SQLite fallback +
  local filesystem store are the only executed storage configuration; A8/G9
  claims are limited accordingly.

## 6. Backup, restore and maintenance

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

Maintenance helpers in `weave_api.db.maintenance`: `migrate_database`,
`repair_database`, `verify_artifact_integrity`, `verify_design_integrity`.
`ArtifactService.delete_unreferenced` refuses objects still referenced by
design versions or simulation runs. Back up DB and artifact store together;
test restores periodically; protect backups because they contain user prompts
and design data.

## 7. Data retention and housekeeping

- **Simulation events/snapshots (D-13 defaults):** configurable retention; R1
  default keeps events for 100 runs or 30 days, whichever is shorter;
  snapshots every 50 picks; event append bound 20,000 per simulation and
  5,000 per query.
- **Model-run provenance (DR-NLP-002):** stores hashes of inputs/outputs and
  model/adapter/template/decoding configuration, not raw prompt text or model
  output. The gateway does not log prompts/results; applications must avoid
  logging request bodies by default. Raw prompts are persisted in the local
  `design_requests` table for version history/UI and are not logged or included
  in default exports.
- **Exports:** ZIP/JSON bundles omit prompt text and event logs by default
  (`omitted` lists `prompt`/`events`); events are included only with
  `include_events=true` on an explicitly authorized local request. `.weave`
  and artifact downloads intentionally contain the user's DSL/design data;
  treat artifacts/backups as user data. No secrets or credentials are included.
- **Raw ML data and artifacts:** `datasets/raw/`, `ml/out/`, `models/`,
  `adapters/`, `artifacts/` are gitignored and project-machine local. Optional
  cloud runs must delete remote temp data/caches/artifacts after verified
  download, record cost/session duration and clean up sessions. Earlier local
  housekeeping removed ~535 MB of caches, `ml/out/kaggle` staging, duplicate
  Colab adapter chunks and scratch files while preserving committed reports/
  provenance, the 3B step-200 checkpoint, the 1.5B adapter and the smoke-eval
  file.
- **Cloud credentials:** Groq/Gemini API keys and Kaggle/OAuth tokens live
  outside the repository (local temp key files and user-profile credential
  paths), are never logged, committed or uploaded; private Kaggle
  datasets/kernels use manifest/hash-verified assets.

## 8. Troubleshooting

| Symptom / code | Meaning and action |
|---|---|
| `413 REQUEST_TOO_LARGE` | Body exceeds `WEAVE_MAX_BODY_BYTES` (enforced for Content-Length and streamed/chunked bodies). Reduce payload or raise limit deliberately. |
| `400 REQUEST_INVALID` | Malformed JSON/schema/field type/bounds; details redact raw input. Fix request payload. |
| `400 REQUEST_TOO_LARGE` | Prompt/DSL/string/list/matrix field bound exceeded; see config table. |
| `422` `CAPABILITY_SHORTAGE` / `DSL_*` / `VALIDATION_*` | Deterministic compile/validation/draft capability failure with structured findings. Adjust design or loom profile; no draft/simulation is created for failed stages. |
| `422 EXPORT_FORMAT_UNSUPPORTED` for `pdf` | PDF is a deferred `Should` item; use `.weave`, ZIP/JSON bundle, SVG, PNG or CSV. |
| `429 RATE_LIMITED` | Rate limit exceeded; honour `Retry-After`. Limits are per-process/in-memory. |
| `500 ARTIFACT_INTEGRITY_ERROR` | Missing/corrupt artifact or hash mismatch; refuse to run. Restore from verified backup or repair store; inspect logs with correlation ID. Errors omit paths/stack traces. |
| `500 INTERNAL_DATABASE_ERROR` / `503 DEPENDENCY_DATABASE` / `503 DEPENDENCY_ARTIFACT_STORE` | DB/artifact dependency failure; check paths, permissions, disk, DB service and `/api/v1/ready`. |
| Simulation status `interrupted` after restart | Expected for runs active when the process stopped; events/state preserved; commands return `409 STATE_CONFLICT` until `reset` recovers; completed runs reload with identical hashes. |
| `409 STATE_CONFLICT` / `IDEMPOTENCY_CONFLICT` | Illegal phase command or reused idempotency key with a different payload; no partial pick is committed. |
| WebSocket closes `4400` / `4404` / `4408` / `1011` | Bad subscribe message / simulation not found / idle timeout / internal; reconnect with `after_sequence` to replay from stored events/snapshot. |
| SQLite `database is locked` under load | Single-writer SQLite fallback has `busy_timeout=30000`; avoid concurrent writers/heavy background load or use PostgreSQL for larger use. |
| High validation latency on 256×256 | Worst-case invalid validation measured ~1.1 s median / 1.28 s p95 on the 8 GB reference machine (within 2 s target). |
| Missing Playwright `webServer`/E2E issues | Ensure `pnpm --dir apps/web install --frozen-lockfile` is complete and `.venv` exists; E2E reuses servers on 8000/5173 or starts them with `artifacts/playwright.db` and `artifacts/playwright-store`. |
| `vite`/`tsc` cannot resolve modules | Re-run `pnpm --dir apps/web install --frozen-lockfile --offline` (avoid stale junctions/worktrees inside `node_modules`). |

Logs are structured JSON with `correlation_id`, method, route, status,
duration, stage and artifact hashes/error codes; request bodies, full prompts,
headers and secrets are not logged. Audit details:
[07-security-and-privacy.md](07-security-and-privacy.md).

## 9. P6 cloud training/evaluation operations and guardrails

This section records how the optional synthetic-only D-20/D-21 runs were
operated. It does not make cloud inference part of R1 runtime; the API uses
only the deterministic baseline adapter.

### 9.1 Guardrails (D-20 as amended 2026-12-24)

- **Allowed:** optional cloud-assisted LoRA/QLoRA training and synthetic-only
  evaluation sweeps via Google Colab CLI/cloud GPU and Kaggle Notebooks T4 x2
  (approx. 30 GPU-h/week, 12 h sessions). Colab remains existing tooling and
  fallback. Modal and Azure remain **not approved**; any provider switch
  requires a D-20 update with the same guardrails.
- **Never upload:** human-authored held-out prompts, human-reviewed seeds,
  private/user data, secrets, credentials, API keys or Kaggle/OAuth tokens.
  Synthetic provenance is enforced before upload; datasets/kernels stay
  private with manifest/hash verification.
- **Runtime containment unchanged:** local inference first-class; no hosted
  inference dependency at request time; deterministic core offline; LoRA/QLoRA
  only; no full fine-tuning/from-scratch; 7B+ requires a separate explicit owner
  decision; D-09 thresholds unchanged.
- **Provenance/safety/retention/cost:** pin dependencies/configs; hashed
  dataset bundles with manifest/hash verification; verify synthetic provenance;
  download/verify adapters/results locally; never commit weights/adapters/raw
  data; apply retention and cleanup so remote temp data/caches/artifacts are
  deleted after verified download; record cost/session duration; clean up
  sessions (stop in `finally`).

### 9.2 Delivered tooling

- Colab: `ml/training/colab_train.py`, `ml/training/colab_eval.py`,
  `ml/training/colab/remote_train.py`,
  `ml/training/colab/remote_eval_bootstrap_template.py`,
  `ml/training/colab/requirements-colab.txt`, runbook
  `ml/training/COLAB_TRAINING.md`; tests in
  `tests/training/test_colab_training.py` and
  `tests/language/test_language_evaluation_harness.py`.
- Kaggle: `ml/training/kaggle_eval_kernel_template.py` for batch evaluation
  with manifest/hash-verified private assets.
- Data/eval: `ml/data_generation/generate_dataset.py` (seed 20261219,
  generator 9.0.0), `generate_creative_v2.py` (generator 10.0.0, seed
  20261221), `validate_dataset.py` (v1 + `--v2`, `--independent-dataset`,
  manifest options), `build_curriculum.py`, `build_selection_subset.py`,
  `generate_independent_eval.py`, `import_human.py`, `export_review_packet.py`,
  `HUMAN_DATA.md`; evaluation harness `ml/evaluation/evaluate.py` with
  `--frontend-prompts`, optional `router_version`, `--save-state`/
  `--resume-state`, `--timeout-seconds` (default 180, validated 1..900).
- Normalizer: `ml/inference/groq_normalizer.py` (provider-configurable
  OpenAI-compatible, guardrails/fallback/key-pool rotation) and
  `ml/inference/hybrid_frontend.py` (`ROUTER_VERSION =
  weave-hybrid-router-1.0`). Tests: `test_groq_normalizer.py`,
  `test_hybrid_frontend.py`.
- Configs: `ml/training/configs/p6-creative-qwen05b-lora-*`,
  `p6-creative-qwen15b-qlora-*`, `p6-creative-qwen3b-qlora-v2.json`,
  `p6-creative-qwen15b-qlora-v2-groq-frontend.json`,
  `p6-creative-qwen15b-qlora-v2-hybrid-frontend.json`, plus historical
  `p6-qwen05b-lora-v10.json`.
- Dry-runs succeeded for real v1 smoke configs and the v2 0.5B config (safety
  counts 15,587 train / 1,768 validation / 680 independent; synthetic-only
  true; hashes verified). Real Colab T4 v1 smokes and v2 triage ran via the
  pinned CLI path; tooling also runs on WSL2/Linux/macOS.

### 9.3 Run reliability and resume mechanics

- **Colab session resilience:** websocket disconnect recovery, remote log/
  artifact snapshot download and `recover_remote`; split train/eval sessions
  (`colab_train.py --skip-eval`, `colab_eval.py` with bootstrap template).
- **Exact cross-session resume:** `checkpoint_state.pt` stores optimizer,
  scheduler, GradScaler, RNG, shuffled order/position, counters, history,
  early-stop state and elapsed time; monitor sync verifies step alignment.
  Chunked resume upload (commit `2d984eb`) and chunked adapter upload for eval
  (`2039ddd`, `15128f9` Windows lock resilience).
- **Resumable evaluation:** `evaluate.py --save-state/--resume-state` writes
  atomic per-case state with partial context/jobs validation. Evaluation
  gateway timeout fix: `--timeout-seconds` default 180, validated 1..900,
  recorded in controls/resume state and propagated by Colab tooling; D-09
  latency thresholds/measurement unchanged; earlier polluted reports were
  superseded by clean reruns.
- **Outage handling:** no reports/checkpoints were fabricated; a T4 outage
  temporarily blocked 1.5B triage and was resolved by clean reruns. 3B was
  cleanly paused at the synced step-200 checkpoint (preserved; resumable; no
  3B result; pending owner stop/go). No active Kaggle runs remain.

## 10. Repository and environment hygiene

- Do not commit secrets, API keys, tokens, model weights/adapters,
  checkpoints, raw datasets or generated artifacts; keep `.env*`, local DBs,
  artifacts and credentials outside Git.
- Keep the deterministic core independent of database, API, frontend and model
  SDKs; a model output is untrusted data until all deterministic gates pass.
- Keep Playwright output under a temp `--output` directory; `artifacts/` holds
  local SQLite DBs/artifact stores and is gitignored.
- Python tests, static checks and docs checks:

```powershell
.venv\Scripts\python.exe -m pytest -q          # 951 passed (P9 snapshot)
.venv\Scripts\python.exe -m ruff check .
.venv\Scripts\python.exe -m mypy                # 80 core source files
.venv\Scripts\python.exe scripts/check_docs.py
```

- Frontend checks: `pnpm --dir apps/web build`, `test` (Vitest), `test:e2e`
  (Playwright). See [05-evaluation-and-testing.md](05-evaluation-and-testing.md)
  §6/§10 and [08-release-and-demo.md](08-release-and-demo.md).
