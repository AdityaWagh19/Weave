# Phase 8 — Integration, API, Persistence and Exports

**Status: Done (implementation commit `9c11555`; local release candidate `0.1.0` with documented limitations).** P7 visualization is Done (commits `8e8baeb`/`4aa04b9`) and P9 hardening/acceptance is Done for the local release candidate. FastAPI `/api/v1` REST/WebSocket, SQLAlchemy 2 + Alembic metadata, content-addressed filesystem artifact store, orchestration, simulation sessions/recovery, exports, backup/restore and security/observability baseline are implemented and tested locally (54 API tests; 951 Python suite; 7 Playwright E2E tests locally, 5 functional in CI, against live API/WebSocket). Local environment has no Docker/PostgreSQL, so SQLite fallback + filesystem store are tested and PostgreSQL-compatible DDL/Alembic migration verified; **Docker/PostgreSQL runtime was not executed** (documented G9 limitation). D-14 local/trusted boundary/no auth; no public deployment claim.

## 1. Objective

Integrate the deterministic core, language gateway, simulator and frontend into a
runnable R1 service: versioned HTTP/WebSocket API, PostgreSQL metadata, immutable
artifact storage, orchestration, simulation sessions and required exports.

Why: modules that work in isolation do not satisfy R1. The SRS requires a web
application with persisted, versioned artifacts, inspectable results, a simulation
event stream and exportable deliverables.

## 2. Prerequisites

- P1–P7 core/artifact schemas stable; P5 event/state contract stable.
- D-04/D-10 artifact/hash rules; D-13 session model; D-14 deployment/auth decision;
  D-16 export envelope.
- P3/P4/P5 validation reports and P6 DesignSpec schema.
- PostgreSQL available (Docker) for full R1 validation; the current local
  environment has no Docker/PostgreSQL, so implementation targets
  PostgreSQL-compatible SQLAlchemy models/migrations with a SQLite test/dev
  fallback (documented honestly as a local release-candidate limitation;
  Docker/PostgreSQL runtime remains unexecuted).
  Artifact store path and API skeleton from P0.
- OpenAPI/error/correlation-ID conventions agreed.

## 3. Implementation tasks

### T8.1 — Implement API contracts and schemas

**Modules:** `apps/api/routes`, `apps/api/schemas`.

1. Implement versioned routes under `/api/v1/` per `workflows.md` §7:
   designs, requests, NLP interpret, DSL generate, compile, pattern generate,
   validate, draft generate, simulations, commands, state/events, artifacts,
   export, health.
2. Pydantic request/response models; JSON Schema/OpenAPI generation; size/depth
   limits.
3. Stable error envelope with correlation ID, stage, code, details/findings; no
   stack traces.
4. Long-running operation envelope (202 + operation ID + status), at least for
   inference/accelerated simulation/large draft; small calls may be synchronous.
5. Idempotency handling for create/compile/simulate retries (optional key, no
   duplicate artifacts).
6. Add retrieval/version endpoints beyond the SRS illustrative list (DR-API-006).
7. Contract tests for every route/error shape.

### T8.2 — Implement persistence models and migrations

**Modules:** `apps/api/persistence`, `packages/*` artifacts.

1. Implement PostgreSQL tables from `architecture.md` §5.3 (projects, requests,
   programs, compilation/pattern/draft/validation, profiles, simulations/events,
   model runs, artifact registry).
2. Use SQLAlchemy 2 + Alembic; foreign keys, indexes on hashes/IDs/sequence,
   uniqueness constraints.
3. Store small metadata inline; large matrices/snapshots/event batches in the
   artifact store; DB stores URI/hash/media type/size.
4. Implement repository/unit-of-work boundaries; artifact write + DB commit atomic
   at the logical transaction boundary; incomplete artifacts are never marked
   complete.
5. Implement version/revision semantics: edits create new rows; accepted versions
   remain recoverable.
6. Implement load-time integrity checks: hashes, foreign keys, profile/draft
   versions for simulations.
7. Provide seed/migration/test fixtures; backup/restore notes.

### T8.3 — Implement the artifact store

1. Implement the `ArtifactStore` interface with a filesystem adapter:
   content-addressed `sha256/xx/yy/<digest>`, temp write + atomic rename.
2. Store media type/size; support `get/exists/put`; deletion only via maintenance
   with reference checks.
3. Add an S3-compatible adapter seam (not required for R1) without changing core.
4. Test concurrent writes, hash verification, missing/corrupt objects and
   transactional failure cleanup.

### T8.4 — Implement pipeline orchestration

**Modules:** `apps/api/orchestration`.

1. Implement stage services: design/request → NLP → DSL → compile → pattern →
   validate → draft → validate → simulate → final compare.
2. Enforce preconditions and artifact linkage; no stage runs on an invalid/unknown
   parent.
3. Persist every successful artifact and its parent hashes; record stage status/
   errors.
4. Support manual DesignSpec/DSL entry for fallback/dev (SRS §20.4).
5. Ensure failed model/compile/validation stages do not create downstream
   executable artifacts.
6. Expose a design bundle/current version and artifact listing.
7. Add correlation/stage logging and operation status.

### T8.5 — Implement simulation session manager and WebSocket

1. Implement in-process session ownership (R1 single-worker; D-13), command
   serialization and lifecycle (create/run/pause/resume/step/reset/fast-forward/
   stop).
2. Persist run metadata/events/snapshots; support reload after restart or mark
   interrupted; replay from snapshot/event suffix.
3. Implement `/simulations/{id}/events` WebSocket:
   subscribe/after_sequence, snapshot, ordered events, duplicate suppression,
   heartbeat, close codes.
4. Enforce event retention/limits; batch/coalesce accelerated streams without
   changing logical order.
5. Test concurrent commands, reconnect, duplicate events, expired retention,
   process restart.

### T8.6 — Implement exports

1. `.weave`: exact stored DSL source (UTF-8).
2. JSON export bundle (D-16): ZIP with `manifest.json` + canonical DesignSpec, IR,
   pattern, draft, validation and simulation-summary JSON; manifest records path,
   media type, schema/artifact version, SHA-256 and source ID. Event logs only on
   request; no secrets/full prompts by default.
3. PNG/SVG 2D renderings: true vector SVG for draft/matrix, PNG for raster
   (`Required` per §14.4; confirmed by D-16/Q-16).
4. CSV matrix/draft tables (`Should`).
5. PDF summary (`Should`; defer if it risks core gates).
6. Export selected accepted version set, not "latest incompatible"; verify hashes;
   no secrets/full prompts by default.
7. Test export/import round-trip for DSL/JSON; manifest correctness; large bundle
   operation status.

### T8.7 — Security and operations

1. Input/body/matrix/repeat/event limits at API + core boundaries.
2. Model isolation adapter (no tools/secrets); prompt logging/redaction policy.
3. Auth baseline (D-14): R1 has no accounts; bind to localhost/trusted network,
   document the trust boundary, CORS/TLS/rate limits. Authentication and
   per-project authorization are mandatory before any public/multi-user exposure.
4. Parameterized DB queries, least-privilege user, secrets from env/secret store.
5. Structured logs with correlation IDs; metrics for stages/model/draft/simulation/
   renderer; health/readiness; no sensitive data.
6. Backup/recovery procedure + test reload/re-simulate using recorded versions.
7. Dependency/license/security audit; lockfiles.

### T8.8 — End-to-end integration tests

1. API + PostgreSQL + artifact store + fake/model adapter + frontend smoke.
2. Full manual twill path from DesignSpec to simulation/final matrix.
3. Model path with fake adapter (deterministic) and real adapter (if available).
4. Versioning/reload/reproduce: create design, compile/generate/draft/simulate,
   persist, restart, reload, replay/compare hashes.
5. Failure paths: model timeout/invalid JSON, compile error, invalid pattern,
   capability shortage, simulation fault, hash mismatch, export failure.
6. WebSocket reconnect/step/pause/reset.
7. Performance smoke: 256×256 validation, 100-pick simulation, artifact load.
8. Update docs/progress with evidence.

## 4. Technical references

- SRS §3.3, §13, §14, §15.2–15.3, §16, §18.1 A8, §20.3.
- `../docs/requirements.md` FR-DAT-001/002, DR-DAT-001..005, FR-EXP-001/002,
  DR-API-001..006, DR-EXP-001..003, DR-SEC-*, DR-OBS-*, NFR reliability.
- `../docs/decisions.md` D-04, D-10, D-13, D-14, D-16, Q-07, Q-10, Q-12, Q-16.
- `../docs/architecture.md` §5–10, §13.
- `../docs/workflows.md` §7–11.
- `../docs/testing.md` §6, §9–12.
- `../docs/instructions.md` security/module rules.

## 5. Deliverables

- Versioned REST/WebSocket API with OpenAPI, error envelope, operation status.
- PostgreSQL schema/migrations/repositories, immutable artifact store.
- Orchestrated end-to-end pipeline with persisted/versioned artifacts.
- Simulation session manager with reconnect/replay.
- `.weave` source, ZIP JSON bundle with manifest, PNG/SVG exports; optional
  CSV/PDF.
- Security/observability/backup baseline.
- Integration/E2E/recovery test evidence.
- Updated docs/progress.

## 6. Dependencies and parallelism

- T8.1/T8.2 can start once artifact schemas are stable (even if P6/P7 still
  finishing); use fakes for missing stages.
- T8.3 is independent of domain; start early.
- T8.4 depends on P1–P6 stage contracts; can integrate incrementally.
- T8.5 depends on P5 and T8.2/T8.3.
- T8.6 depends on accepted artifacts/renderers; T8.7/T8.8 continuously.
- P9 runs after integration checkpoint CP6.

## 7. Testing and validation

- API contract: success/error/correlation/limits/idempotency/operation status.
- DB: migrations, transactions, hash integrity, version/revision, FK/constraint.
- Artifact store: atomic write, dedupe, corrupt/missing handling, concurrency.
- Orchestration: stage gating, no downstream artifact after failure, manual path.
- Simulation: sessions, commands, events, reconnect, restart/replay.
- Exports: exact DSL, JSON manifest/hashes, SVG vector, reload/reproduce.
- Security: oversized/invalid input, model containment, auth boundary (if enabled),
  secrets/log redaction, rate limits.
- Recovery: backup/restore, reload/re-simulate, version match.
- E2E: full vertical slice through API/DB/frontend.

## 8. Completion criteria

- All required R1 routes/exports work against persisted artifacts.
- Artifacts are immutable, versioned, hash-verified; reload/reproduce passes.
- Simulation stream/reconnect/replay works; failure states never report success.
- Security/observability/backup baseline documented and tested.
- End-to-end manual twill path passes through the API/DB/frontend (SLM optional).
- No duplicated pipeline logic in routes/frontend; core remains authoritative.
- G9 evidence recorded; P9 can run acceptance without architectural rework.
- `progress.md` updated.

## 9. Challenges and mitigation

| Challenge | Risk | Mitigation |
|---|---|---|
| Simulation state across workers | High | R1 single-worker/in-process; document; DB-backed queue only if required. |
| Artifact/DB atomicity | High | Temp write → hash → atomic rename → DB transaction; cleanup/verification tests. |
| API scope creep | Medium | Freeze R1 routes; retrieval/version endpoints only; defer future APIs. |
| Auth ambiguity | High | D-14 single-user baseline before exposure; default local/trusted; auth is a release blocker for public access. |
| Export envelope ambiguity | Medium | D-16 decision (single JSON vs ZIP); manifest/hash tests. |
| Long-running operations | Medium | Operation envelope, timeouts, status; don't block request workers. |
| WebSocket reconnect/retention | High | Sequence/snapshot protocol; duplicate suppression; reconnect tests. |
| Recovery claims | High | Actual backup/restore/re-simulate test with recorded versions. |
| Integration test cost | Medium | Containerized DB/artifact store; fixtures/fakes; staged CI. |
