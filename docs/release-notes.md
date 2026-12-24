# WEAVE Release Notes — 0.1.0-rc1 Local Release Candidate

Date: 2026-12-25. Baseline commits: P8 backend `9c11555`; P7 visualization
`8e8baeb` (full workspace + design/motion stack) and `4aa04b9` (large-matrix
optimization + performance tests); P9 hardening/acceptance changes are in the
working tree and will be tagged **`v0.1.0-rc1`** after the P9 commit.

**Status: P9 Done as a local release candidate 0.1.0.** All R1 phases P0–P9 are
complete locally, with evidence recorded in [`release-checklist.md`](release-checklist.md)
and [`acceptance-evidence.md`](acceptance-evidence.md). This is a **local**
release candidate: A1 language acceptance/human data/DR-01..DR-10 domain review
remain Deferred (future scope), PostgreSQL/Docker runtime and clean-machine
install were not executed, and no public deployment or accepted A1 claim is
made.

## What is in this candidate

- **Deterministic R1 core (P0–P6):** DesignSpec/BaselineAdapter/deterministic
  DSL emitter and contained gateway; versioned WEAVE DSL/parser/semantics;
  canonical IR/compiler; frozen-structure pattern engine (plain, 2/2 basket,
  twill 2/2, 2/1, 3/1, 5-end/8-end satin/sateen, diamond, herringbone);
  validation engine (14 pattern rules + draft/simulation scopes); signature-
  grouping draft compiler with reconstruction/capability checks; discrete-event
  dobby simulator with atomic beat-up, replay/snapshots/fault semantics;
  creative layer (`weave-design`: motifs, lowering/limitations, realization,
  DesignPreview/SVG, DesignSession).
- **P8 backend integration (commit `9c11555`):** FastAPI `/api/v1` REST +
  WebSocket, SQLAlchemy 2 metadata persistence + Alembic `0001_initial`,
  content-addressed filesystem artifact store, orchestrated pipeline,
  simulation session manager with restart recovery, exports (`.weave`, JSON/ZIP
  bundle with manifest, SVG, PNG, CSV; PDF deferred), backup/restore, structured
  errors/logging, limits and rate limits. Local SQLite fallback evidence;
  PostgreSQL/Docker not executed.
- **P7 visualization (commits `8e8baeb`, `4aa04b9`):** React 19 + TypeScript +
  Vite workspace in `apps/web`; Geniestudio light design system from root
  `DESIGN.md`, `tokens.json`, `variables.css`, `theme.css`, `inspo.mp4`; motion/UI
  stack GSAP/ScrollTrigger, Motion, Lenis (landing only), Three.js/React Three
  Fiber/Drei 3D clay loom, Radix primitives, Lucide; landing, gallery, live
  studio and designs routes; 2D Canvas matrix (fill container, repeat/expanded,
  zoom/pan/fit, validation highlights, selection/inspector, accessible table,
  viewport-culled cell cache/fast raster for 256×256); synchronized draft
  panels; validation and artifact inspectors; WebSocket simulation sync
  (snapshot + ordered events, duplicate/stale guards, `after_sequence`
  reconnect, REST controls); non-WebGL SVG/text fallback. Interactive editing
  and correction remain out of R1 scope.
- **P9 hardening additions (this pass):**
  - Release-scope checklist and version freeze: [`release-checklist.md`](release-checklist.md).
  - Reproducible benchmark suite + report: `scripts/benchmark.py`, [`benchmark-report.md`](benchmark-report.md) (NFR-PERF-01..07 measured/met; 08 not applicable).
  - Security audit + fix: [`security-audit.md`](security-audit.md); streamed/chunked request bodies now enforce `WEAVE_MAX_BODY_BYTES` with a structured 413; regression test added.
  - Reproducibility/recovery check + report: `scripts/reproducibility_check.py`, [`reproducibility-report.md`](reproducibility-report.md) (offline hash reproduction + backup → fresh restore → reload/re-simulate hashes match).
  - Acceptance evidence map: [`acceptance-evidence.md`](acceptance-evidence.md) (A1 deferred/not claimed; A2–A8 local evidence; G9/G10 complete for local release candidate with limitations).
  - Hardening tests: `tests/hardening` (4 tests: chunked body limit, SQL/path containment, DSL/prompt non-execution, model/language import containment).
  - Demo/demo guide/operator guide/release notes: `scripts/demo.py`, [`demo-guide.md`](demo-guide.md), [`operator-guide.md`](operator-guide.md), this file.

## Frozen versions

Candidate `0.1.0` (`v0.1.0-rc1` after commit): API `0.1.0`; artifact schema
`1.0`; DesignSpec schema `1.0`; grammar `1.0`; IR `1.0` / compiler `0.1.0`;
pattern generator/schema `1.0`/`1.0`; validator/validation schema/rule set
`0.1.0`/`1.0`/`1.0`; draft compiler/schema/algorithm `0.1.0`/`1.0`/`1.0`; loom
profile `1.0`; simulator `0.1.0`; state/event/snapshot/result schemas `1.0`;
creative motif/lowering/realization/preview/session schemas `1.0`; backup format
`weave-backup-v1`; Alembic revision `0001_initial`; web package `0.1.0`. Full
source table:
[`release-checklist.md`](release-checklist.md) §1. The same matrix is emitted by
`scripts/reproducibility_check.py`.

## Verification summary

- **Python regression:** `.venv\Scripts\python.exe -m pytest -q` → **951
  passed** (1 warning), covering core packages, 54 API tests and 4 hardening
  tests; golden data unchanged in P9.
- **Frontend (reported separately, not added to the 951 total):**
  `pnpm --dir apps/web build` passes; **9 Vitest tests passed** (3 files:
  simulation state/sync/duplicate/reconnect, demo fixture normalization,
  non-WebGL LoomView fallback); **5 Playwright E2E tests passed** against live
  API + Vite + WebSocket (landing/gallery, live studio full pipeline, sample
  workspace non-WebGL fallback, NFR-PERF-06, NFR-PERF-07); visual screenshots
  reviewed for landing, studio, gallery, matrix and 3D loom.
- **Static/docs:** Ruff all checks passed; strict mypy clean (80 core source
  files); `scripts/check_docs.py` clean (links/fences/decisions consistent).
- **Backend benchmarks (Windows 11, i5-11320H, 7.79 GiB RAM, Python 3.12.1,
  SQLite fallback):** NFR-PERF-01 median 6.21 ms (p95 8.62 ms) vs ≤500 ms;
  NFR-PERF-02 p95 26.05 ms vs ≤1 s; NFR-PERF-03 worst-case median 1112.64 ms /
  p95 1275.68 ms vs ≤2 s; NFR-PERF-04 p95 239.92 ms vs ≤5 s; NFR-PERF-05 100
  picks step/accelerated complete with matching final matrix. API smoke:
  pipeline median 99.79 ms / p95 121.61 ms (in-process TestClient, SQLite).
- **Frontend performance (Playwright headless Chromium 161, 1280×900 DPR1, Vite
  dev server, SwiftShader):** NFR-PERF-06 — live 256×256 plain-weave request
  15.12 s end-to-end (includes backend pipeline + WebSocket snapshot + frontend),
  2D interaction zoom frame 160.8 ms, fit frame 228.8 ms, canvas 809×380 CSS px,
  no table-open on giant grid (accessible table toggle remains available),
  measured/pass with software/headless caveat. NFR-PERF-07 — 3D loom reference
  scene 181 frames/3.01 s = **60.16 FPS** (≥60 target, ≥30 FPS floor), measured/
  pass with software-renderer/headless caveat. No physical-GPU profile; NFR-
  PERF-08 not applicable (deterministic path selected).
- **Reproducibility:** offline DSL recompile reproduces IR
  `8eed7da7…5c2d1`, pattern `f515c190…acdc`, draft `e6446f9f…435c`, simulation
  `55f79aad…4c16`; backup ZIP restored into fresh DB/store verified 14/14
  artifacts and reproduced the same hashes.
- **Demo:** `scripts/demo.py` exits 0 with verified scarf/throw/apron/cushion/
  placemat/creative prompts, `Waffle weave.` unsupported, `A twill.` clarify,
  step/run simulation, exports and reload.

## Known limitations and deferrals (not claimed/passed)

- **A1 language acceptance:** Deferred (future scope) per D-22 and **not
  claimed/passed**; human-reviewed seeds (0/300–600), human-authored held-out
  (0/150–300) and DR-01..DR-10 domain review remain deferred; textile formulas/
  goldens are provisional; synthetic/assistant diagnostics are not
  acceptance-eligible. Deterministic language path is authoritative; SLM/
  front-end diagnostic closed/not selected; 3B paused at synced step-200
  (resumable, no result, pending owner stop/go).
- **Frontend performance caveat:** NFR-PERF-06/07 measurements are from
  headless Chromium 161 with SwiftShader software rendering at 1280×900; no
  physical-GPU reference-scene profile was run. Full frontend dependency/license
  audit and deeper CSP/XSS review remain follow-ups before public distribution.
- **Storage/platform:** PostgreSQL runtime, Docker Compose, Linux/macOS and
  clean-machine installs were not executed; SQLite fallback + filesystem store
  are tested. G9/G10 are complete for the **local** release candidate with these
  documented limitations.
- **Deployment/security:** single-user local/trusted boundary (D-14); no
  authentication/authorization; default bind `127.0.0.1`; in-memory rate limits
  and simulation sessions are single-worker (D-13). Public exposure requires
  auth/TLS/authorization/shared limits first.
- **`Should`/deferred features:** PDF report deferred (`422`, not passed); CSV
  matrix implemented but not R1 release-gating; correction engine deferred by
  D-15 owner waiver; broken twill, rib, multi-layer/Jacquard, interactive
  editing and loom machine files out of R1; fault injection exists only as an
  internal simulator test hook (disabled by default, not API/UI).

## Documentation and evidence index

[`release-checklist.md`](release-checklist.md) ·
[`benchmark-report.md`](benchmark-report.md) ·
[`security-audit.md`](security-audit.md) ·
[`reproducibility-report.md`](reproducibility-report.md) ·
[`acceptance-evidence.md`](acceptance-evidence.md) ·
[`demo-guide.md`](demo-guide.md) · [`operator-guide.md`](operator-guide.md) ·
[`progress.md`](progress.md) · [`requirements.md`](requirements.md) ·
[`decisions.md`](decisions.md) · [`testing.md`](testing.md) ·
[`p6-dataset-and-evaluation.md`](p6-dataset-and-evaluation.md) ·
[`p6-model-card.md`](p6-model-card.md). License: MIT (`LICENSE`).
