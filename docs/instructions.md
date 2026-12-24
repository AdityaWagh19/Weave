# WEAVE — Engineering Instructions

This is the contributor/agent guide for implementing and maintaining WEAVE.
The repository contains the implemented P0–P6 deterministic core, language and
creative layers, P7 visualization (`apps/web`, commits `8e8baeb`/`4aa04b9`),
P8 backend (commit `9c11555`, local SQLite evidence; PostgreSQL/Docker not
executed) and P9 hardening/acceptance evidence for the **local release candidate
`0.1.0`** (to be tagged `v0.1.0-rc1` after the P9 commit; see
[`progress.md`](progress.md), [`release-checklist.md`](release-checklist.md) and
[`release-notes.md`](release-notes.md)). P0–P9 are Done locally; A1 acceptance/
human data/DR-01..DR-10 domain review remain Deferred (future scope) per D-22
and are not claimed. Use [`progress.md`](progress.md) and
[`decisions.md`](decisions.md) as the living status and decision sources.

## 1. Before writing code

1. Read the root `README.md`, then `context.md`, `requirements.md` and
   `decisions.md`.
2. Read `docs/domain-model.md` before touching the DSL, generators, validator,
   draft compiler or simulator. The coordinate/float/repeat conventions are
   cross-cutting.
3. Read the phase plan you are executing and its prerequisites. Do not start a
   phase whose decision gates are **Open** without isolating the choice behind an
   interface and recording the dependency.
4. Confirm the acceptance criteria and required tests for the task.

## 2. Non-negotiable rules

- Do not alter recorded requirements or decisions without following the change
  procedure in `decisions.md`.
- Keep code and documentation consistent; implement only in-scope work and
  record status/evidence in `progress.md`. Do not claim phase/gate completion
  before its tests/build are verified.
- Do not silently convert a **Proposed** decision or an SRS suggestion into a
  confirmed requirement. Update `docs/decisions.md` with rationale/approval.
- Do not invent textile conventions. If a structure/float/draft definition is
  unresolved, stop and raise it; a plausible-looking matrix is not validation.
- The SLM never executes code, writes to the database, accesses files/shell, or
  controls the simulator. Its output is untrusted data.
- The frontend never owns authoritative validation. Server-side deterministic
  checks are final.
- No module may mutate an accepted artifact. Create a new version/revision.
- Hard constraints are never silently relaxed.
- A failed stage must not produce a downstream executable artifact.

## 3. Module boundaries

```text
apps/web   → HTTP/WS only; no imports from backend core (P7 Done)
apps/api   → orchestration, persistence, auth/limits; depends on packages/* (P8 Done)
packages/domain      → base types, units, colours, matrix, errors; no dependencies
packages/dsl         → domain
packages/compiler    → domain, dsl
packages/patterns    → domain, compiler
packages/drafts      → domain, compiler, patterns
packages/validation  → domain, compiler, patterns, drafts (read-only)
packages/simulator   → domain, drafts
packages/language    → domain, dsl, compiler (DesignSpec, emitter, contained gateway)
packages/design      → domain, dsl, compiler, patterns, validation, drafts, simulator, language
                       (weave-design: motifs, creative lowering, preview/SVG, DesignSession)
ml/*                 → offline data/training/eval + inference adapter
```

Rules:

- Core packages do not import FastAPI, SQLAlchemy, HTTP clients, model SDKs or
  frontend code.
- Core functions are deterministic and operate on explicit inputs; no hidden
  global state, clocks or randomness (except explicitly seeded test data).
- Artifact hashing/canonicalization lives in one shared library and is used by
  every producer.
- Registries (generators, validators, transformations, loom profiles) are explicit
  and versioned; no import-time magic that makes behavior order-dependent.
- Interfaces are small and typed; avoid circular dependencies.

## 4. Reproducible environment

The SRS requires a documented Python environment and a WebGL2 browser frontend.
Freeze versions in lockfiles.

### Backend

- Python 3.12, `uv` + `pyproject.toml`, Pydantic v2, Lark, NumPy, pytest,
  Hypothesis, Ruff, mypy. P8 adds FastAPI, SQLAlchemy 2, Alembic and PostgreSQL
  driver; the local environment has no Docker/PostgreSQL, so P8 targets
  PostgreSQL-compatible models/migrations with a SQLite test/dev fallback.
- Current commands (verified 2026-12-25: docs, pytest 951 passed; Ruff and
  strict mypy 80 core files clean):

```text
uv sync --all-groups
.venv\Scripts\python.exe scripts/check_docs.py
.venv\Scripts\python.exe -m pytest -q
.venv\Scripts\python.exe -m ruff check .
.venv\Scripts\python.exe -m mypy
```

P9 hardening helpers: `scripts/benchmark.py`, `scripts/demo.py`,
`scripts/reproducibility_check.py` (see [`demo-guide.md`](demo-guide.md),
[`operator-guide.md`](operator-guide.md), [`benchmark-report.md`](benchmark-report.md)).
P8 API local run/backup commands are documented there and in
[`../apps/api/README.md`](../apps/api/README.md); PostgreSQL/Docker were not
executed locally (SQLite fallback tested).

### Frontend

- Node.js LTS, `pnpm`, TypeScript, React 19, Vite, Three.js, React Three Fiber/
  Drei, Canvas 2D, GSAP/ScrollTrigger, Motion, Lenis (landing only), Radix
  primitives, Lucide; Vitest/Playwright tests implemented. P7 is **Done
  (2026-12-25; commits `8e8baeb`, `4aa04b9`)**; root `DESIGN.md`, `tokens.json`,
  `variables.css`, `theme.css` and `inspo.mp4` define the light Geniestudio-style
  design system.
- Verified frontend commands (2026-12-25; separate from the Python suite):

```powershell
pnpm --dir apps/web install --frozen-lockfile
pnpm --dir apps/web build       # tsc --noEmit + vite build (passes)
pnpm --dir apps/web test        # Vitest: 9 passed (3 files)
pnpm --dir apps/web test:e2e    # Playwright: 5 passed against live API + Vite + WebSocket
```

### Services

- PostgreSQL 16 (proposed) via Docker Compose; local dev/test fallback SQLite
  for P8 persistence tests while Docker/PostgreSQL is unavailable.
- Artifact store root (filesystem) with a documented backup path.
- Optional inference worker; no GPU requirement for deterministic stages.
- Training/adaptation is offline and not part of request-time serving. The measured
  workstation envelope, model sizes and fallback ladder are in
  `environment-and-training-profile.md`; training artifacts stay out of Git.
  D-20 (amended 2026-12-24) permits optional synthetic-only cloud runs; never
  upload human data, private data, secrets or API keys.

Exact versions and commands are pinned in the repository lockfiles; do not
scatter environment assumptions across modules.

## 5. Coding conventions

- Type hints on public interfaces; no untyped `dict` payloads crossing module
  boundaries without a schema model.
- Pydantic models for API/artifact boundaries; plain dataclasses for internal
  value objects where appropriate.
- Pure functions for matrix/generator/validator/draft logic; I/O in adapters.
- Explicit error types/codes; no bare exceptions reaching the API.
- No mutable default arguments; no hidden time/random dependencies in core.
- Prefer small, composable rules/generators over monoliths.
- Comments explain *why* and convention choices, not restate code.
- Do not add a dependency for a trivial helper; justify new libraries against
  maintenance/security.
- Keep algorithms independent of rendering/DB so they are unit-testable.

### Naming

- Requirement IDs: `FR-*`, `DR-*`, `NFR-*`.
- Decision IDs: `D-*`; open questions: `Q-*`; assumptions: `A-*`.
- Validation rules: `VAL-<CAT>-NNN`.
- Artifact versions: schema/grammar/IR/generator/compiler/validator/simulator
  versions are separate fields; do not collapse them into one "version".

## 6. Testing expectations

Every change must include the appropriate evidence:

- Unit tests for new logic and edge cases.
- Golden/property tests for generators, validator rules, draft/simulation
  behavior that changes output.
- Negative tests for new diagnostics.
- Integration test when a module boundary/artifact changes.
- Performance test when a hot path or size limit changes.
- Documentation update when a contract, convention or decision changes.

Do not update a golden expectation merely to make a test pass. Determine whether
the implementation or the expectation is wrong; record the reason for intentional
changes. See `docs/testing.md`.

## 7. Definition of done (per task)

A task is done only when:

- [ ] Behavior matches the requirement/decision and the phase plan.
- [ ] Interfaces/artifact schemas are versioned and documented.
- [ ] Unit + relevant integration/negative tests pass.
- [ ] Determinism/hash impact is understood and tested.
- [ ] Errors are structured, actionable and do not leak internals/secrets.
- [ ] No unresolved **Open** decision is hard-coded without an isolation note.
- [ ] Docs/plans are updated; `scripts/check_docs.py` passes and links are valid.
- [ ] `progress.md` is updated with status/evidence.
- [ ] No claim exceeds verified evidence; synthetic diagnostics are never
  presented as human/A1 acceptance evidence.

## 8. Documentation workflow

- Source hierarchy: SRS (section references) > requirements > decisions > technical
  design > plans.
- When a decision changes: update `decisions.md`, then affected requirements,
  design docs and plans in the same change.
- Keep examples small and correct. If an example is illustrative and not verified,
  label it.
- Do not duplicate long specifications across files; link to the authoritative
  section.
- Mermaid diagrams should remain readable and consistent with component names.
- Relative links must resolve from the file's directory.

## 9. Change control

- New feature: check whether it is R1, `Should`, or `Future`. Do not smuggle
  future scope into an R1 phase.
- New structure/generator: add registry entry, parameter schema, golden matrix,
  float expectations, draft reconstruction test and documentation.
- New validation rule: stable ID, severity, scope, algorithm, parameters,
  positive/negative/cyclic tests.
- New artifact field: version bump, migration/compatibility note, canonical
  hashing impact.
- New external dependency: license/security review and a fallback/containment
  note.
- Breaking API/schema change: version the route/schema; do not silently change
  existing clients.

## 10. Security and data handling

- Treat prompts, DSL, model output, uploaded artifacts and artifact IDs as
  untrusted.
- Enforce length/size/depth limits at the API and core boundaries.
- Never evaluate DSL/model content as Python, shell, templates or paths.
- Do not log secrets, credentials or full prompt content by default.
- Store secrets in environment/secret management; never commit them.
- If the app is exposed beyond localhost, enable authentication/TLS/rate limits
  and per-project authorization (D-14).
- Verify artifact hashes when loading/replaying; refuse mismatches.

## 11. When blocked

If a task depends on an open decision:

1. Stop hard-coding the unresolved behavior.
2. Implement the stable interface and a provisional adapter if useful.
3. Add a failing/skipped test that encodes the open question where appropriate.
4. Record the blocker in the phase plan/`progress.md` and ask for a decision.
5. Do not mark the phase complete while the decision affects acceptance.

## 12. Current phase

- **P0–P9 Done for the local release candidate `0.1.0`** (to be tagged
  `v0.1.0-rc1` after the P9 commit; P9 changes currently in working tree).
  Deterministic core, creative layer (D-18/D-19), P6 deterministic language path,
  P7 visualization (Done 2026-12-25; commits `8e8baeb`, `4aa04b9`), P8 backend
  (Done implementation commit `9c11555`, local SQLite evidence; PostgreSQL/
  Docker not executed) and P9 hardening/acceptance (Done local RC) are complete.
  P6 deterministic language path is authoritative; the SLM/front-end diagnostic
  experiment is closed as synthetic diagnostic only and not selected for
  product/default/authority; reports/provenance committed (latest `b9c80b1`);
  no active Kaggle runs remain; 3B is paused at the synced step-200 checkpoint
  (resumable; pending owner stop/go; no 3B result). P9 evidence:
  [`release-checklist.md`](release-checklist.md),
  [`benchmark-report.md`](benchmark-report.md),
  [`security-audit.md`](security-audit.md),
  [`reproducibility-report.md`](reproducibility-report.md),
  [`acceptance-evidence.md`](acceptance-evidence.md),
  [`release-notes.md`](release-notes.md). A7 and A8 evidence are complete
  (local); G9/G10 are complete for the local release candidate with documented
  limitations (PostgreSQL/Docker/clean-machine execution and public-deployment
  auth out of local scope; D-14 local/trusted boundary).
- **Deferred future scope (D-22):** human-reviewed seeds (0/300–600),
  human-authored held-out prompts (0/150–300), A1 acceptance evidence and
  DR-01..DR-10 domain review are not current-phase blockers; A1 acceptance is
  not claimed/passed; human data is never fabricated or uploaded; D-09
  thresholds are unchanged and synthetic diagnostics are not acceptance-eligible.
- **Verification context:** verified snapshot 2026-12-25 is Python **951 passed**
  (54 API tests, 4 hardening tests), **plus separately** frontend production
  build passing, **9 Vitest** tests passing (3 files) and **5 Playwright E2E**
  tests passing (live API + Vite + WebSocket); frontend tests are not added to
  the Python total. Ruff, strict mypy (80 core files) and `scripts/check_docs.py`
  are clean. Run `scripts/check_docs.py`, Ruff, mypy, pytest and the frontend
  build/test/E2E commands on a clean checkout; update evidence links before
  claiming new progress. Do not invent totals or reuse the 951 Python number
  for frontend tests.
