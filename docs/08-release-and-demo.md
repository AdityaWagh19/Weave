# 08 — Release and Demo

Status (2026-12-25): **P0–P9 Done for the local R1 release candidate `0.1.0`**,
tagged **`v0.1.0-rc1`** at the original P9 baseline commit `3e0918c`. This is a
**local** release candidate. The post-RC frontend revamp (landing, about, guided
demo, samples, designs, simplified studio, soft-clay character cast) and this
documentation consolidation follow on `main` after `v0.1.0-rc1`; the tag
preserves the pre-consolidation documentation and the original P9 baseline.

Not claimed or not executed locally:

- **A1 language acceptance:** Deferred (future scope) per D-22 and **not
  claimed/passed**. Human-reviewed seeds (0/300–600), human-authored held-out
  prompts (0/150–300) and DR-01..DR-10 domain review remain deferred; textile
  formulas/goldens are provisional; synthetic/assistant diagnostics are not
  acceptance-eligible. The deterministic language path is authoritative; the
  SLM/front-end diagnostic is closed/not selected; 3B training is paused at the
  synced step-200 checkpoint (resumable, no result, pending owner stop/go).
- **PostgreSQL runtime, Docker Compose, Linux/macOS and clean-machine
  installs** were not executed; SQLite fallback + filesystem store are the
  tested configuration (PostgreSQL-compatible DDL/Alembic verified).
- **Public deployment/authentication:** single-user local/trusted boundary
  (D-14), no accounts; default bind `127.0.0.1`; in-memory rate limits and
  in-process simulation sessions are single-worker (D-13).
- **Physical-GPU browser profile** and a full frontend dependency/license audit.
- **Deferred/`Should` features:** PDF report (`422
  EXPORT_FORMAT_UNSUPPORTED`), correction engine (D-15 waiver), broken twill,
  rib, multi-layer/Jacquard, interactive matrix/draft editing, loom machine
  files, fault injection as a product feature (internal simulator test hook
  only).

Related: [01-project-overview.md](01-project-overview.md),
[02-architecture.md](02-architecture.md),
[03-implementation-review.md](03-implementation-review.md),
[05-evaluation-and-testing.md](05-evaluation-and-testing.md),
[06-operations-and-reproducibility.md](06-operations-and-reproducibility.md),
[07-security-and-privacy.md](07-security-and-privacy.md).

## 1. What is in candidate 0.1.0

- **Deterministic R1 core (P0–P6):** DesignSpec/BaselineAdapter/deterministic
  DSL emitter and contained gateway; versioned WEAVE DSL/parser/semantics;
  canonical IR/compiler; frozen-structure pattern engine (plain, 2/2 basket,
  twill 2/2, 2/1, 3/1, 5-end/8-end satin/sateen, diamond, herringbone);
  validation engine (14 pattern rules + 9 draft/loom + 3 simulation scopes);
  signature-grouping draft compiler with reconstruction/capability checks;
  discrete-event dobby simulator with atomic beat-up, replay/snapshots/fault
  semantics; creative layer (`weave-design`: motifs, lowering/limitations,
  realization, DesignPreview/SVG, DesignSession).
- **P6 language and SLM phase (Done 2026-12-24):** deterministic language path
  authoritative; SLM/front-end experiment (Qwen2.5-Instruct 0.5B/1.5B/3B
  bake-off, Groq/Gemini normalizer, hybrid router) closed as synthetic
  diagnostic only and not selected; reports/provenance committed through
  `b9c80b1`; 3B paused at synced step-200; no active Kaggle runs.
  Details in [05-evaluation-and-testing.md](05-evaluation-and-testing.md) §7.
- **P7 visualization (commits `8e8baeb`, `4aa04b9`):** React 19 + TypeScript +
  Vite workspace in `apps/web`; 2D Canvas matrix, synchronized draft panels,
  validation/artifact inspectors, 3D clay loom, WebSocket simulation sync and
  non-WebGL SVG/text fallback; large-matrix optimization and perf tests.
- **P8 backend integration (commit `9c11555`):** FastAPI `/api/v1` REST +
  WebSocket, SQLAlchemy 2 metadata persistence + Alembic `0001_initial`,
  content-addressed filesystem artifact store, orchestration, simulation
  session manager with restart recovery, exports (`.weave`, JSON/ZIP bundle with
  manifest, SVG, PNG, CSV; PDF deferred), backup/restore, structured
  errors/logging, input limits and rate limits. Local SQLite fallback evidence;
  PostgreSQL/Docker not executed.
- **P9 hardening (commit `3e0918c`, tag `v0.1.0-rc1`):** release scope/version
  freeze, benchmark suite and report, security audit + medium body-limit fix,
  reproducibility/recovery check, hardening tests, acceptance evidence,
  demo/operator/release docs.
- **Post-RC frontend revamp (on `main` after `v0.1.0-rc1`):** dedicated
  landing, about, guided demo, samples gallery, saved designs and not-found
  routes; new navigation/shell with mobile menu; real end-to-end demo on the
  landing page (brief → interpretation → attributes → ambiguity → follow-up →
  DSL/schema → validation → validated spec, frozen fixture clearly labelled);
  bespoke soft-clay WEAVE character cast under
  `apps/web/src/components/clay/`; simplified studio start screen and
  consistent workspace primitives; mobile overflow fix; local Geist fonts; new
  Vitest/Playwright coverage. Protected logic (`lib/matrix.ts`,
  `lib/simulation.ts`, `lib/findings.ts`, `lib/pipeline.ts`,
  `state/useSimulation.ts`, `api.ts`, all backend) was not modified for
  visuals.

## 2. Frozen versions (candidate 0.1.0)

Versions are read from code/config, not invented; the same matrix is emitted
by `scripts/reproducibility_check.py`.

| Contract | Frozen version / value | Source |
|---|---|---|
| Python workspace / API package / web package | `0.1.0`; Python `>=3.12` (tested 3.12.1) | `pyproject.toml`, `apps/api/src/weave_api/__init__.py`, `apps/web/package.json` |
| Artifact schema | `1.0` | `packages/domain/src/weave_domain/artifacts.py` |
| DesignSpec schema | `1.0` | `packages/language/src/weave_language/design_spec.py` |
| Model prompt template / target schema | `p6-designspec-extract-1.5` / `1.0` | `packages/language/src/weave_language/model_contract.py` |
| DSL grammar | `1.0` (frozen D-06) | `packages/dsl/src/weave_dsl/grammar.lark`, `parser.py` |
| Canonical IR / compiler | `1.0` / `0.1.0` | `packages/compiler/src/weave_compiler/ir.py` |
| Pattern generator / schema | `1.0` / `1.0` | `packages/patterns/src/weave_patterns/artifact.py` |
| Validator / validation schema / rule set | `0.1.0` / `1.0` / `1.0` | `packages/validation/src/weave_validation/types.py` |
| Pattern rule-set hash | `86cd20a9113e1d8cc226f148c02e546c9564cc6f68a2ad382f232188cda04896` | [03-implementation-review.md](03-implementation-review.md) §2 |
| Draft rule-set hash | `6f15846a53d00b8e05a1e4d90b7bf8c13372f7323c1450cb823f2ba140e1281f` | [03-implementation-review.md](03-implementation-review.md) §2 |
| Draft compiler / schema / algorithm | `0.1.0` / `1.0` / `signature-grouping` `1.0` | `packages/drafts/src/weave_drafts/artifact.py` |
| Loom profile version | `1.0` (seeded `r1-default`, `dobby-4`, `dobby-8`, `dobby-16`) | `packages/drafts/src/weave_drafts/profiles.py` |
| Simulator / state / event / snapshot / result schemas | `0.1.0` / `1.0` / `1.0` / `1.0` / `1.0` | `packages/simulator/src/weave_simulator/enums.py` |
| Simulation rule-set hash | `49ca8b46a7beb4ac1d9c90f62d462a1d1a19b39b5d31b7be7c6742c45b2219c4` | P5 evidence in [03-implementation-review.md](03-implementation-review.md) §2 |
| Creative motif / lowering / realization / preview / session schemas | `1.0` each | `packages/design/src/weave_design/*.py` |
| API prefix / backup format / Alembic revision | `/api/v1` / `weave-backup-v1` / `0001_initial` | `apps/api/src/weave_api`, `backup.py`, `apps/api/alembic/versions` |
| Language authority | Deterministic DSL emitter/gateway path; SLM/front-end diagnostic **not selected**; 3B paused | D-07/D-21/D-22 |
| Release candidate tag | `v0.1.0-rc1` local RC at commit `3e0918c` | Git tag |

## 3. Release scope reconciliation (R1 requirements)

Statuses: **Implemented/tested locally** = evidence in the tree;
**Deferred/waived** = not claimed. Textile formulas/goldens remain provisional;
DR-01..DR-10 domain review is Deferred (future scope) under D-22.

| Requirement IDs | Status | Evidence / note |
|---|---|---|
| FR-NLP-001..006, DR-NLP-001..004 | Implemented/tested locally | Deterministic BaselineAdapter, DesignSpec schema, clarification/unsupported handling, deterministic emitter, contained gateway, provenance, bounded repair; `tests/language` (81), `tests/api` (54); [04-language-and-compiler.md](04-language-and-compiler.md) |
| DR-NLP-005 | Delivered as phase; not selected | D-21 dataset/tooling/synthetic diagnostics complete; full 1.5B and Gemini/hybrid failed D-09 gates/85–90% target; deterministic path authoritative; 3B paused; A1 not claimed |
| FR-DSL-001..004, DR-DSL-001..005 | Implemented/tested locally | Parser/semantics/spans/version/unknown fields/conflicts/units; no host execution; `tests/dsl` (49), `tests/compiler` (32) |
| FR-IR-001..003, DR-IR-001..004 | Implemented/tested locally | Versioned canonical IR, orientation/encoding, repeat/provenance, canonical hash; golden IRs `tests/golden/ir` (5) + `tests/golden/ir.json` |
| FR-PAT-001..005, DR-PAT-001..005 | Implemented/tested locally | Frozen D-11 registry; validation separate; `tests/patterns` (215), 12 golden structures |
| FR-VAL-001..006, DR-VAL-001..005 | Implemented/tested locally | 14 pattern rules, float directions/cyclic boundary, symmetry, repeat, conflicts, coordinate findings, valid/invalid/inconclusive, draft refs/reconstruction; `tests/validation` (238), 15 golden reports |
| FR-COR-001..002, DR-COR-001..002 | **Deferred (D-15 owner waiver)** | No correction module/API/UI; not an A1–A8 gate; re-open requires new decision |
| FR-DRF-001..005, DR-DRF-001..005 | Implemented/tested locally | Signature grouping, heddle split, tie-up/treadling/lift plan, reconstruction, capability errors, provenance, one treadle per pick (D-05); `tests/drafts` (81), golden drafts + capability failure |
| FR-SIM-001..006, DR-SIM-001..003 | Implemented/tested locally | Six-operation state machine, atomic `BEAT_UP`, commands, ordered events, final equality, deterministic replay, snapshot/reconnect, bounded fast-forward; `tests/simulator` (47), golden traces + fault |
| DR-SIM-004 (`Should`) | Internal test hook only | Fault injection exists behind disabled-by-default test options and golden tests; not exposed as a product/API control |
| FR-VIZ-001..004, DR-VIZ-001..005 | Implemented/tested locally | P7 workspace + post-RC pages/revamp; 2D/3D, sync, fallback, accessibility, large-matrix handling; build + 17 Vitest + 7 Playwright; visual verification |
| FR-DAT-001..002, DR-DAT-001..005 | Implemented/tested locally | Versioned DB rows, content-addressed artifact store, integrity checks, new versions per edit, atomic writes, exact draft/profile refs; `tests/api` (54) |
| FR-EXP-001, DR-EXP-001, DR-EXP-004 | Implemented/tested locally | `.weave`, JSON/ZIP bundle with manifest, SVG, PNG, CSV matrix, validation reports in bundle; manifest verification and round-trip; `tests/api/test_exports.py` |
| FR-EXP-002, DR-EXP-002 (`Should`) | CSV implemented; PDF **deferred** | CSV matrix export tested; PDF returns `422 EXPORT_FORMAT_UNSUPPORTED`; PNG/SVG are required by D-16 |
| DR-EXP-003 | Future / out of scope | No loom machine file in R1 |
| DR-API-001..006 | Implemented/tested locally | `/api/v1`, correlation IDs, structured errors, async operation envelope, schema/size limits, WebSocket replay/duplicate suppression, retrieval endpoints; `tests/api` (54) |
| DR-SEC-001..004 | Implemented/tested locally | Bounded inputs/no code execution, contained model, env-only secrets, rate limits; `tests/hardening` (4), `tests/api/test_security_observability.py`; [07-security-and-privacy.md](07-security-and-privacy.md) |
| DR-SEC-005 (D-14) | Documented local/trusted boundary | Single-user local/trusted network, no accounts/auth; default bind `127.0.0.1`; public exposure blocked until auth/authorization/TLS |
| DR-OBS-001, DR-OBS-003 | Implemented/tested locally | Structured JSON logs with correlation IDs/no prompts; backup/restore integrity and re-simulation evidenced |
| DR-OBS-002 (`Should`) | Basic metrics implemented, not gated | `/metrics` counters/status codes; not a release gate |
| DR-CRT-001..008 | Implemented/tested locally | Creative DesignSpec/DSL/IR additive fields, motif masks, lowering/limitations, realization, DesignPreview/SVG, DesignSession; `tests/design` (46), `tests/language`; non-creative hashes preserved |
| DR-CRT-009 | Delivered (D-21) | `p6-creative-v2` (17,355 synthetic records) and `p6-creative-independent-v1` (680 assistant-authored diagnostic prompts, not acceptance-eligible) |
| NFR-PERF-01..05 | **Benchmarked, pass locally** | 9800-byte DSL median 6.21 ms; 64×64 pattern p95 26.05 ms; 256×256 validation worst-case median 1112.64 ms / p95 1275.68 ms; 256×256 draft p95 239.92 ms; 100-pick step/accelerated complete |
| NFR-PERF-06 | **Measured/pass (local; software/headless caveat)** | P9 snapshot: live 256×256 request 15.12 s end-to-end, zoom 160.8 ms, fit 228.8 ms, canvas 809×380; no hardware-GPU profile |
| NFR-PERF-07 | **Measured/pass (local; software/headless caveat)** | P9 snapshot: 181 frames / 3.01 s = 60.16 FPS headless Chromium WebGL (SwiftShader) |
| NFR-PERF-08 | **Not applicable to selected path** | SLM/front-end not selected; P6 candidate latency diagnostics recorded separately, not R1 runtime acceptance |
| Reliability, maintainability, portability | Implemented/tested locally (with limits) | Atomic simulator commits, failure no-downstream-artifact rules, registry-based modules, core independent of API/DB/web, Windows/Python 3.12 verified; SQLite tested; PostgreSQL/Docker not executed |
| Scalability and limits | Implemented/tested locally | Configurable bounds, structured 400/413/422 rejection, no silent truncation; 256×256 culled rendering |
| Usability and explainability | Implemented/tested locally | Source spans, finding coordinates, provenance, inspectable artifacts, simulation phase/pick; browser workspace presents 2D/draft/validation/3D/artifact views with accessible/non-WebGL fallback and revamped landing/demo/samples/about/designs pages |
| Security and operations | Implemented/tested locally for local/trusted scope | One P9 middleware fix (streamed body limit); no open high-severity findings; full frontend dependency/license audit remains a pre-public follow-up |

## 4. Release-candidate checklist

- [x] Full Python regression suite passes locally (`951 passed`; 54 API + 4
  hardening tests; 1 warning).
- [x] Frontend production build passes (`pnpm --dir apps/web build`).
- [x] Frontend Vitest passes (**17 passed**, 4 files) and Playwright E2E passes
  (**7 passed**: 5 functional + 2 performance, against live API + Vite +
  WebSocket). Reported separately from the Python count.
- [x] Golden corpus unchanged in P9 (no auto-regeneration); golden tests pass.
- [x] Ruff, strict mypy (80 core source files), `scripts/check_docs.py` pass.
- [x] Performance benchmark recorded for NFR-PERF-01..07 with environment and
  medians/p95 or frame measurements ([05-evaluation-and-testing.md](05-evaluation-and-testing.md)
  §9); NFR-PERF-08 not applicable.
- [x] Security/isolation/privacy audit recorded; streamed body-limit bypass
  fixed and regression-tested ([07-security-and-privacy.md](07-security-and-privacy.md)).
- [x] Reproducibility/backup/restore/re-simulation check executed with matching
  hashes ([06-operations-and-reproducibility.md](06-operations-and-reproducibility.md) §5).
- [x] Acceptance evidence mapped for A1–A8/G9/G10; A1 not claimed, A7/A8
  complete locally, G9/G10 complete for local RC with stated limitations
  ([05-evaluation-and-testing.md](05-evaluation-and-testing.md) §13).
- [x] P7 visualization complete and A7/NFR-PERF-06/07 verified locally;
  post-RC revamp visually verified at desktop 1440 and mobile 390 for all
  routes, studio start/loaded states and clay cast; no console errors or
  horizontal overflow.
- [x] Demo script, demo guide, operator guide and release notes available
  (`scripts/demo.py`, this document, [06-operations-and-reproducibility.md](06-operations-and-reproducibility.md));
  `scripts/demo.py` runs clean.
- [x] P9 local release candidate `0.1.0` tagged `v0.1.0-rc1` at `3e0918c`;
  post-RC frontend revamp and docs consolidation follow on `main`.
- [x] Documentation consolidated to `README.md` + canonical docs `01`–`08`;
  pre-consolidation docs preserved in tag `v0.1.0-rc1`; docs checker clean.
- [ ] PostgreSQL/Docker Compose runtime executed in a Docker-enabled environment
  (out of local scope; documented limitation).
- [ ] Clean-machine install + public-deployment auth/security review (out of
  local release-candidate scope; no public deployment claim).

## 5. Demo and user guide

### 5.1 One-command reproducible demo

From the repository root with the Python 3.12 virtualenv synced:

```powershell
uv sync --all-groups
.venv\Scripts\python.exe scripts/demo.py --work-dir .\artifacts\demo --output .\artifacts\demo\demo.json
```

The script uses FastAPI's `TestClient`, a temporary/local SQLite DB and
artifact store; no network, secrets or external services are needed. It asserts
expected statuses (exit 0 on success). Typical run:

| Demo prompt | Expected status | Notes |
|---|---|---|
| `A navy 2/2 twill scarf with a 4x4 repeat, 20 cm wide and 160 cm long, and a four-pick float limit.` | `ok` | Full pipeline + validation + draft + simulation + preview; 14 artifacts |
| `A wool throw in 2/2 twill, 8x8 repeat, 140 cm wide and 200 cm long.` | `ok` | Full pipeline |
| `A linen apron in plain weave, 8x8 repeat, 60 cm wide and 80 cm long.` | `ok` | Full pipeline |
| `A cotton cushion in 8-end satin, 8x8 repeat, 45 cm wide and 45 cm long.` | `ok` | Full pipeline |
| `A placemat in 2/2 basket weave, 4x4 repeat, 30 cm wide and 45 cm long.` | `ok` | Full pipeline |
| `A 2/2 twill scarf, 4x4 repeat, 20 cm wide and 160 cm long, with a horizontal stripes motif and fringe finish.` | `ok` | Creative layer: motif/construction + preview (15 artifacts) |
| `Waffle weave.` | `unsupported` | Structured unsupported item (`waffle`); no fabricated design |
| `A twill.` | `clarify` | Clarification asks which twill variant (2/2, 2/1 or 3/1); no DSL/draft created |

Deterministic hashes for the first scarf prompt:

- IR `8eed7da73d7601855d5e8dff4d0cd69c107191bdf0478d2d68dbe84478d5c2d1`
- pattern `f515c19043285c768f86ab8b14d96e43b55d5bd399ae58ee92ce958b4874acdc`
- draft `e6446f9f53dae5354a7757e236b529ba8b8f98384c5f8af25e9ea4791a05435c`
- simulation `55f79aad922043375732f3c481752f5ff2b6de3a9ccbc9d5001009c99d644c16`
- final matrix `01e2b8c1b11656a8266da1872f4b318ed0aee90065215daeeaba1ca5297128c9`

`simulation_hash` includes command/event history: a manually stepped session has
a different hash from a single auto-run session, but the same final matrix;
replay with the same options/commands is deterministic.

The demo also verifies: every artifact downloads via
`/api/v1/artifacts/{hash}` with matching SHA-256; a persisted simulation
session can be stepped, run to completion and have its events listed; exports
work for `weave`, `zip` (JSON/ZIP bundle), `svg`, `png`, `csv` and `pdf`
returns `422 EXPORT_FORMAT_UNSUPPORTED`; ZIP manifest verification and offline
reproduction match the simulation hash; reloading the design returns the same
hashes; bundles omit the full prompt and event log by default
(`prompt_included=false`, `secrets_included=false`).

### 5.2 Start the API and walk through a request over HTTP

```powershell
$env:WEAVE_DATABASE_URL = "sqlite:///./artifacts/weave.db"
$env:WEAVE_ARTIFACT_ROOT = "./artifacts/store"
$env:WEAVE_LOG_LEVEL = "INFO"
.venv\Scripts\python.exe -m uvicorn weave_api.main:app --host 127.0.0.1 --port 8000
```

OpenAPI UI: `http://127.0.0.1:8000/docs`; probes:
`GET /api/v1/health`, `/api/v1/ready`, `/api/v1/metrics`. For PostgreSQL,
Alembic migrations and configuration see
[06-operations-and-reproducibility.md](06-operations-and-reproducibility.md) and
`apps/api/README.md`.

```powershell
$base = "http://127.0.0.1:8000/api/v1"
$design = Invoke-RestMethod -Method Post -Uri "$base/designs" `
  -ContentType "application/json" -Body (@{name = "Demo Twill"} | ConvertTo-Json)
$prompt = "A navy 2/2 twill scarf with a 4x4 repeat, 20 cm wide and 160 cm long, and a four-pick float limit."
$run = Invoke-RestMethod -Method Post -Uri "$base/designs/$($design.design_id)/requests" `
  -ContentType "application/json" -Body (@{prompt = $prompt} | ConvertTo-Json)
$run.status; $run.ir_hash; $run.pattern.artifact_hash; $run.draft.draft_hash
$run.simulation.simulation_hash; $run.simulation.final_matrix_hash
$run.artifacts | Select-Object artifact_type, hash, size_bytes
```

Inspect/export:

```powershell
$run.artifacts[0].hash                       # download via GET $base/artifacts/<hash>
Invoke-WebRequest -Uri "$base/designs/$($design.design_id)/export?format=zip" -OutFile .\artifacts\demo.zip
Invoke-WebRequest -Uri "$base/designs/$($design.design_id)/export?format=weave" -OutFile .\artifacts\design.weave
Invoke-WebRequest -Uri "$base/designs/$($design.design_id)/export?format=svg" -OutFile .\artifacts\design.svg
Invoke-WebRequest -Uri "$base/designs/$($design.design_id)/export?format=png" -OutFile .\artifacts\design.png
Invoke-WebRequest -Uri "$base/designs/$($design.design_id)/export?format=csv" -OutFile .\artifacts\pattern.csv
```

PDF is not implemented (`Should`, deferred) and returns `422`. Reload and
reproduce verified hashes/backup/restore with:

```powershell
.venv\Scripts\python.exe scripts/reproducibility_check.py --work-dir .\artifacts\repro
```

### 5.3 Browser flow (post-RC revamp)

1. Run the API on `127.0.0.1:8000` (above; default CORS allows localhost dev
   origins `:5173`/`:3000`).
2. Start the web app with `pnpm --dir apps/web install --frozen-lockfile` then
   `pnpm --dir apps/web dev`; open `http://127.0.0.1:5173`.
3. Routes:
   - `#/` — landing with hero, real end-to-end demo walkthrough (brief,
     interpretation, attributes/provenance, ambiguity clarification, follow-up,
     DSL/schema, validation pass/fail, validated spec), How it works anchor,
     sample gallery preview, clay cast and studio CTA. About is a top-level
     navigation item; mobile menu provides the same links.
   - `#/about` — product/architecture/constraints narrative.
   - `#/demo` — guided demo ("One brief, followed all the way through") with
     frozen, precomputed deterministic sample panels, ambiguity and validation
     fail toggles, and links into a sample workspace or the studio.
   - `#/demo/:key` — sample workspace opened in the studio (including frozen
     fixtures such as the scarf sample and invalid-symmetry example; works
     without WebGL fallback).
   - `#/samples` — sample gallery cards.
   - `#/designs` — saved designs.
   - `#/studio` — simplified start screen ("What shall we weave?") with prompt
     entry, verified example prompts and brief guidance; submitting a prompt or
     opening a sample renders the full workspace.
4. Enter a verified prompt (e.g. the navy twill scarf). Review
   assumptions/clarifications; unsupported requests show structured feedback
   rather than a fabricated design.
5. Inspect the 2D Canvas matrix (repeat/expanded view, zoom/pan/fit, validation
   highlights, selection/inspector, accessible table), synchronized draft panels
   (threading/tie-up/treadling/lift plan), validation findings and
   artifact/DSL/IR inspectors.
6. Open the 3D loom view, then step/pause/resume the simulation and confirm the
   displayed phase/pick follows authoritative WebSocket snapshot + ordered
   events (duplicate/stale guards, `after_sequence` reconnect, REST commands).
   The non-WebGL SVG/text fallback still allows inspection.
7. Export `.weave`/ZIP/SVG/PNG/CSV and reload the design version; hashes must
   match the backend.

The guided demo is explicitly labelled as a frozen fixture, not live backend
state; the live studio is the authoritative end-to-end path. Frontend tests are
separate from the Python suite: Python 951 passed; frontend build + 17 Vitest +
7 Playwright E2E passed.

## 6. Release notes and verification summary

### 6.1 P9 baseline verification (pre-revamp snapshot, 2026-12-25)

- Python: `.venv\Scripts\python.exe -m pytest -q` → **951 passed** (1 warning),
  covering core packages, 54 API tests and 4 hardening tests; golden data
  unchanged in P9.
- Frontend (separate counts): `pnpm --dir apps/web build` passes; 9 Vitest
  tests (3 files) and 5 Playwright E2E tests passed at the P9 snapshot.
- Static/docs: Ruff clean; strict mypy clean (80 core source files);
  `scripts/check_docs.py` clean on the 47-file pre-consolidation set.
- Benchmarks: PERF-01 median 6.21 ms / p95 8.62 ms; PERF-02 p95 26.05 ms;
  PERF-03 worst-case median 1112.64 ms / p95 1275.68 ms; PERF-04 p95 239.92 ms;
  PERF-05 100 picks step/accelerated complete with matching final matrix; API
  smoke pipeline median 99.79 ms / p95 121.61 ms. Frontend P9 snapshot:
  NFR-PERF-06 live request 15.12 s, zoom 160.8 ms, fit 228.8 ms, canvas
  809×380; NFR-PERF-07 60.16 FPS.
- Reproducibility: offline recompile reproduces IR/pattern/draft/simulation
  hashes; backup ZIP (19,314 bytes, SHA-256 `dff82fae…bcfcd`) restored into a
  fresh DB/store verified 14/14 artifacts and reproduced the same hashes.
- Demo: `scripts/demo.py` exits 0 with verified prompts, `unsupported`,
  `clarify`, step/run simulation, exports and reload.

### 6.2 Post-RC revamp verification (current `main`)

- Build: `pnpm --dir apps/web build` passes (`tsc --noEmit && vite build`;
  existing >500 kB chunk warning).
- Vitest: **17 passed** across 4 files.
- Playwright: full suite **7 passed** (34.3 s) against live API + Vite +
  WebSocket: landing/About/How-it-works navigation, samples gallery, guided
  demo interactions, live studio full pipeline, sample workspace non-WebGL
  fallback, NFR-PERF-06, NFR-PERF-07. Final measured PERF-06:
  end-to-end 18.735 s, zoom frame 47.7 ms, fit frame 54.3 ms, canvas 783×380
  CSS px, DPR 1; PERF-07 (loom scrolled on-screen, `inViewport=true`):
  104 frames / 3006.9 ms = 34.59 FPS in the full suite (isolated perf run:
  119 frames / 3011.7 ms = 39.51 FPS), renderer ANGLE (Google, Vulkan 1.3.0
  SwiftShader), canvas 580×290, viewport 1280×900. The on-screen software-LOD
  path is above the 30 FPS floor and below the unprofiled 60 FPS hardware-GPU
  target; see [05-evaluation-and-testing.md](05-evaluation-and-testing.md) §9.4.
- Visual verification at 1440 desktop and 390 mobile for all routes, studio
  start/loaded states, on-screen 3D loom and the clay cast: no horizontal
  overflow (`scrollWidth == clientWidth`), console errors `[]`; refreshed
  screenshots stored only in the temp session folder.
- Studio revamp preserves all working workflows (prompt run, sample load,
  matrix/draft/validation/artifact inspection, simulation controls, loom/fallback,
  exports) and leaves backend/API/DSL/state logic unchanged. No console or page
  errors were observed in clean post-revamp runs across all sample routes,
  prompt-hash updates and forced WebGL fallback; the earlier mid-edit R3F
  error was not reproducible from the final source state. Mobile overflow was
  fixed via `position: relative` on `.sample-tabs` and `.pipeline__track`;
  `AppShell` hides the "Open the studio" CTA on `/studio`.
- Docs: canonical `README.md` + `docs/01`–`08`; pre-consolidation docs preserved
  in tag `v0.1.0-rc1`; `scripts/check_docs.py` validates links, fences,
  canonical filenames, D-01..D-22 definitions and Q-reference definitions.

Earlier full-suite Playwright runs exhibited one timing-sensitive NFR-PERF-06
zoom/fit threshold flake on the shared host (`zoomFrameMs ~250 ms` vs `<250`
limit); isolated perf reruns and the final full run above passed. No code or
threshold was changed for visuals.

### 6.3 Known limitations and deferrals (not claimed/passed)

- **A1 language acceptance:** Deferred (future scope) per D-22 and not
  claimed/passed; human-reviewed seeds 0/300–600, human-authored held-out
  0/150–300, DR-01..DR-10 domain review Deferred; textile formulas/goldens
  provisional; synthetic/assistant diagnostics never acceptance-eligible.
  Deterministic language path authoritative; SLM/front-end diagnostic
  closed/not selected; 3B paused at synced step-200 (resumable, no result,
  pending owner stop/go).
- **Frontend performance caveat:** NFR-PERF-06/07 measurements from headless
  Chromium 161 with SwiftShader at 1280×900; no physical-GPU profile; full
  frontend dependency/license audit and deeper CSP/XSS review remain follow-ups
  before public distribution.
- **Storage/platform:** PostgreSQL runtime, Docker Compose, Linux/macOS and
  clean-machine installs not executed; SQLite fallback + filesystem store
  tested. G9/G10 complete for the local RC with these documented limitations.
- **Deployment/security:** single-user local/trusted boundary (D-14); no
  authentication/authorization; default bind `127.0.0.1`; in-memory rate limits
  and simulation sessions are single-worker (D-13); public exposure requires
  auth/TLS/authorization/shared limits first.
- **`Should`/deferred features:** PDF report deferred (`422`); CSV matrix
  implemented but not release-gating; correction engine deferred by D-15 owner
  waiver; broken twill, rib, multi-layer/Jacquard, interactive matrix/draft
  editing, machine files and physical-loom control out of R1; fault injection
  internal-only.
- **Post-R1 roadmap and extension principles:** see
  [03-implementation-review.md](03-implementation-review.md) §8. Human evidence
  work when resumed uses `ml/data_generation/HUMAN_DATA.md`; human data stays
  local/controlled and is never uploaded or fabricated.

## 7. Documentation and evidence index

Canonical set (this consolidation):

| Document | Contents |
|---|---|
| [`../README.md`](../README.md) | Entry point, status, quick start/checks, repository map, guardrails. |
| [01-project-overview.md](01-project-overview.md) | Vision, domain primer, scope, actors, principles, assumptions, requirements/gates summary, glossary. |
| [02-architecture.md](02-architecture.md) | Components, domain model, artifacts, API, deployment, workflows, frontend architecture, security summary. |
| [03-implementation-review.md](03-implementation-review.md) | Phase history P0–P9, requirements baseline, deviations, full D-01..D-22 register, Q-01..Q-19 table, change control, deferred/future scope. |
| [04-language-and-compiler.md](04-language-and-compiler.md) | DSL grammar/semantics, IR, validation rules, drafting, language gateway, P6 evidence summary, creative extension. |
| [05-evaluation-and-testing.md](05-evaluation-and-testing.md) | Test strategy, golden corpus, property/metamorphic/negative/security evidence, P6 model evaluation tables, DR-01..DR-10 checklist, NFR benchmarks, frontend tests/visual verification, gates. |
| [06-operations-and-reproducibility.md](06-operations-and-reproducibility.md) | Environment, topology, configuration, start/health, reproducibility hashes, backup/restore, retention, troubleshooting, P6 cloud operations/guardrails. |
| [07-security-and-privacy.md](07-security-and-privacy.md) | P9 audit findings S-1..S-3, control verification, P6 containment/privacy, dependency/license inventory, residual risks, data classification. |
| [08-release-and-demo.md](08-release-and-demo.md) | This document: release notes/checklist, scope reconciliation, frozen versions, demo/API/browser guide, limitations, evidence index. |

Pre-consolidation documents (architecture, requirements, decisions, context,
per-phase evidence P0–P6, P6 dataset/model card, operator/demo/guide, security,
benchmark, reproducibility, acceptance, release, progress, testing, domain
review checklist, future plans, instructions, environment profile) remain
available in git tag **`v0.1.0-rc1`** (`3e0918c`).

Supporting repository references:

- `apps/api/README.md` — API endpoints, config, trust boundary, backup/restore.
- `apps/web/README.md` — web workspace commands, routes, 2D/3D notes.
- `ml/README.md`, `ml/training/COLAB_TRAINING.md`,
  `ml/data_generation/HUMAN_DATA.md` — ML layout/runbooks.
- `scripts/demo.py`, `scripts/benchmark.py`,
  `scripts/reproducibility_check.py`, `scripts/check_docs.py`.
- `tests/golden/`, `tests/api/`, `tests/hardening/`, `tests/language/`,
  `tests/design/`, `tests/training/`, `apps/web/e2e/`.
- `plans/IMPLEMENTATION_ROADMAP.md`, `plans/archive/`, `docs/assets/design-reference/DESIGN.md`, `LICENSE` (MIT).

## 8. Release-candidate history

| Date / commit | Milestone |
|---|---|
| 2026-12-15 | D-01..D-17 and Q-01..Q-19 confirmed; P0 foundation, parser/model spikes. |
| P1–P5 commits | Deterministic DSL/compiler/IR, patterns, validation, drafts/loom mapping, discrete-event simulator; 131 → 727 tests progression. |
| 2026-12-21 | D-18/D-19 creative layer; D-20 cloud synthetic-only policy; D-21 expanded corpus and Qwen ladder. |
| `a53bf53` | Creative layer (`weave-design`) implemented/tested; 838 tests. |
| `8e8baeb`, `4aa04b9` | P7 visualization workspace + large-matrix optimization/perf tests. |
| 2026-12-24 | P6 Done as phase: deterministic language path authoritative, SLM/front-end diagnostic closed/not selected; D-20 Kaggle amendment; D-22 deferrals/3B pause; P6 provenance latest `b9c80b1`. |
| `9c11555` | P8 backend integration (API, persistence, artifacts, WebSocket, exports, backup). |
| `670d973` | P9 documentation dedupe/provenance updates. |
| `3e0918c` / `v0.1.0-rc1` | P9 hardening/acceptance: local release candidate `0.1.0`; Python 951 passed, P9 evidence docs. |
| Post-RC on `main` | Frontend revamp (landing/about/demo/samples/designs/studio), clay character cast, mobile fixes, expanded frontend tests; documentation consolidation to `README.md` + canonical docs `01`–`08`. Tag `v0.1.0-rc1` unchanged. |

No public deployment or accepted A1 claim is made. License: MIT (`LICENSE`).
