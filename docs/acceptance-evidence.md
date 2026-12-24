# WEAVE P9 Acceptance Gate Evidence

Status (2026-12-25): **P9 Done as local release candidate 0.1.0** (will be
tagged `v0.1.0-rc1` after the P9 commit). P7 visualization is Done (commits
`8e8baeb`, `4aa04b9`), P8 backend implementation is Done (commit `9c11555`,
local SQLite evidence; PostgreSQL/Docker not executed), and P9 hardening is
Done for the local release candidate (P9 changes in the working tree pending
commit/tag). **A1 is Deferred (future scope) and not claimed/passed (D-22).**
A2–A8, G9 and G10 have concrete local evidence; textile formulas/golden data
remain provisional because DR-01..DR-10 domain review is Deferred (future
scope) per D-22. No public deployment or A1 acceptance claim is made.

## 1. Gate summary

| Gate | Status | Primary evidence |
|---|---|---|
| A1 — Language | **Deferred (future scope); not claimed/passed** | D-22 (owner, 2026-12-24): human-reviewed seeds 0/300–600, human-authored held-out 0/150–300, A1 acceptance evidence and DR-01..DR-10 domain review deferred. Deterministic language path authoritative; SLM/front-end diagnostic closed as synthetic diagnostic only and not selected; 3B paused at synced step-200 (no result). Canonical P6 record: [`p6-dataset-and-evaluation.md`](p6-dataset-and-evaluation.md), [`p6-model-card.md`](p6-model-card.md), [`decisions.md`](decisions.md). Synthetic/assistant diagnostics are not acceptance-eligible. |
| A2 — Compiler | Evidence complete (local); domain review deferred/provisional | Golden DSL → canonical IR/bytes/hash (`tests/golden/ir`, 5 golden IRs; `tests/golden/ir.json`); negative diagnostics and spans/units/unknown-field/version tests in `tests/dsl` (49) + `tests/compiler` (32); [`p1-compiler-ir.md`](p1-compiler-ir.md). |
| A3 — Pattern engine | Evidence complete (local); domain review deferred/provisional | 12 golden structure records (`tests/golden/structures.json`), 5 golden DSL artifacts, 215 pattern tests (`tests/patterns`), transformations/repeat/float metadata, 64×64 benchmark passes ([`benchmark-report.md`](benchmark-report.md)); [`p2-pattern-engine.md`](p2-pattern-engine.md). |
| A4 — Validation | Evidence complete (local); domain review deferred/provisional | 14 pattern rules, 15 golden validation reports (`tests/golden/validations.json`), positive/negative/cyclic/symmetry/repeat/conflict tests in `tests/validation` (238), 256×256 benchmark passes (median 1112.64 ms / p95 1275.68 ms worst case); [`p3-validation-engine.md`](p3-validation-engine.md). |
| A5 — Draft | Evidence complete (local); domain review deferred/provisional | 81 draft tests (`tests/drafts`), golden drafts + capability failure (`tests/golden/p4-drafts.json`), reconstruction/verification/property tests, 256×256 draft benchmark passes (p95 239.92 ms, 4 shafts/4 treadles); [`p4-draft-generation.md`](p4-draft-generation.md). |
| A6 — Simulator | Evidence complete (local); domain review deferred/provisional | 47 simulator tests (`tests/simulator`), golden traces + fault (`tests/golden/p5-simulations.json`), atomic `BEAT_UP`/illegal-transition/no-partial-row tests, replay/snapshot/restart recovery, 100-pick step + accelerated benchmark passes (605/606 events, final matrix match); [`p5-simulator.md`](p5-simulator.md). |
| A7 — Visualization | **Evidence complete (local)** | P7 commits `8e8baeb` (full P7 workspace/design/motion stack) + `4aa04b9` (large-matrix optimization/perf tests). React 19/Vite workspace in `apps/web` with landing/gallery/live studio/designs routes; 2D Canvas matrix (fill container, repeat/expanded, zoom/pan/fit, validation highlights, selection/inspector, accessible table, viewport-culled cell cache/fast raster for 256×256); synchronized draft panels; validation/artifact inspectors; WebSocket simulation sync (snapshot + ordered events, duplicate/stale guards, `after_sequence` reconnect, REST controls); non-WebGL SVG/text fallback. Verification: production build passes; **9 Vitest tests** pass (3 files: simulation state/sync/duplicate/reconnect, demo fixture normalization, non-WebGL LoomView fallback); **5 Playwright E2E tests** pass against live API + Vite + WebSocket (landing/gallery, live studio full pipeline, sample workspace non-WebGL fallback, NFR-PERF-06, NFR-PERF-07); visual screenshots reviewed (landing, studio, gallery, matrix, 3D loom). NFR-PERF-06: live 256×256 request 15.12 s; zoom frame 160.8 ms; fit frame 228.8 ms; canvas 809×380 CSS px; no table-open on giant grid (toggle available). NFR-PERF-07: 3D loom reference scene 181 frames/3.01 s = **60.16 FPS** (≥60 target, ≥30 floor). Caveat: headless Chromium 161 + SwiftShader software renderer at 1280×900; no physical-GPU profile. Creative DesignPreview/SVG remains separate DR-CRT evidence. |
| A8 — Reproducibility | Evidence complete (local) | [`reproducibility-report.md`](reproducibility-report.md): executed `scripts/reproducibility_check.py`; offline DSL recompilation reproduces IR/pattern/validation/draft/simulation hashes; backup → fresh SQLite DB + artifact store restore → reload → verify 14 artifact hashes → re-simulate matches `55f79aad…4c16` / matrix `01e2b8c1…28c9`. Versions frozen in [`release-checklist.md`](release-checklist.md). |
| G9 — Integration/data (derived) | **Complete for local release candidate (documented limitation)** | P8 commit `9c11555`; 54 API tests pass covering REST/WebSocket, DB persistence/versioning, content-addressed artifacts, exports/tamper, backup/restore, restart recovery; `scripts/demo.py` and `scripts/reproducibility_check.py` pass; P7 frontend consumes the live API/WebSocket in 5 Playwright E2E tests. Documented limitation: SQLite fallback + filesystem artifact store tested, PostgreSQL-compatible DDL/Alembic verified, but Docker/PostgreSQL runtime was not executed in this environment; D-14 local/trusted boundary/no auth. Not a public-deployment guarantee. |
| G10 — Quality/ops (derived) | **Complete for local release candidate (documented limitations)** | Python regression 951 passed (distinct from 9 Vitest + 5 Playwright frontend tests); production web build passes; Ruff, strict mypy (80 core files), docs check clean; NFR-PERF-01..07 benchmarked/measured and met (08 not applicable); security audit closed one medium streamed-body-limit fix and re-tested; docs/checklist/demo/operator/release notes/acceptance evidence complete; visual screenshots reviewed. Limitations: clean-machine/Docker/PostgreSQL runtime execution and public-deployment auth remain out of local scope (D-14). |

## 2. Regression, golden, frontend and static verification (executed 2026-12-25)

| Check | Result |
|---|---|
| Python: `.venv\Scripts\python.exe -m pytest -q` | **951 passed**, 1 warning (`StarletteDeprecationWarning` for `httpx` in TestClient); no failures/skips |
| Python test counts (`pytest --collect-only -q`) | api 54, compiler 32, design 46, domain 33, drafts 81, dsl 49, golden 32, hardening 4, language 81, patterns 215, simulator 47, training 39, validation 238 = **951** |
| Frontend build: `pnpm --dir apps/web build` | **Passes** (`tsc --noEmit && vite build`) |
| Frontend unit/state: `pnpm --dir apps/web test` | **9 passed** (3 files: simulation state/sync/duplicate/reconnect, demo fixture normalization, non-WebGL LoomView fallback) — separate from the 951 Python total |
| Frontend E2E: `pnpm --dir apps/web test:e2e` | **5 Playwright tests passed** against live API + Vite + WebSocket (landing/gallery, live studio full pipeline, sample workspace non-WebGL fallback, NFR-PERF-06, NFR-PERF-07) — separate from the 951 Python total |
| Visual review | Screenshots reviewed for landing, studio, gallery, matrix and 3D loom |
| Ruff: `.venv\Scripts\python.exe -m ruff check .` | All checks passed |
| mypy: `.venv\Scripts\python.exe -m mypy` | Success: no issues found in 80 source files (strict core packages; API linted/tested) |
| Docs: `.venv\Scripts\python.exe scripts/check_docs.py` | Checked 47 Markdown files; links, fences and decision references consistent |
| Golden corpus: `git status --short tests/golden` / `git diff --stat 9c11555 -- tests/golden` | Empty — no golden data changed or regenerated in P9; golden tests pass |

P9 added `tests/hardening` (4 tests) covering: streamed/chunked body-limit
enforcement (regression for the S-1 fix), SQL injection/path traversal
containment, DSL/prompt non-execution/path containment, and static
`weave_language` import containment. Existing property/metamorphic/negative
suites remain green: `tests/dsl/test_properties.py`, `tests/validation`
(238 incl. properties/cyclic/conflicts), `tests/drafts` (incl. property/
verification), `tests/simulator` (state machine/replay/fault), `tests/patterns`
(artifact/transforms/registry), `tests/design` (46), `tests/language` (81).
No golden test was auto-regenerated; golden corpus remains provisional per D-22.
Python and frontend test counts are reported separately and are not summed.

## 3. Performance evidence (NFR-PERF-01..08)

See [`benchmark-report.md`](benchmark-report.md) for the exact environment,
workload definitions and full tables. Summary:

| NFR | Result | Status |
|---|---|---|
| NFR-PERF-01 (DSL parse+semantic <10 KB ≤500 ms) | 9,800-byte DSL: median 6.21 ms, p95 8.62 ms | **PASS** |
| NFR-PERF-02 (64×64 pattern ≤1 s) | twill median 10.23 ms / p95 26.05 ms; diamond p95 24.12 ms | **PASS** |
| NFR-PERF-03 (256×256 validation ≤2 s) | worst-case invalid median 1112.64 ms / p95 1275.68 ms; valid median 162.92 ms / p95 306.43 ms | **PASS** |
| NFR-PERF-04 (draft ≤5 s within shaft bound) | 256×256 twill 4 shafts: median 231.11 ms / p95 239.92 ms | **PASS** |
| NFR-PERF-05 (≥100 picks step + accelerated) | step median 186.68 ms (605 events); accelerated median 188.28 ms (606 events); final matrix matches | **PASS** |
| NFR-PERF-06 (2D 256×256 responsiveness) | live 256×256 request 15.12 s end-to-end; zoom frame 160.8 ms; fit frame 228.8 ms; canvas 809×380 CSS px; headless Chromium 161/1280×900/SwiftShader | **Measured/pass (software/headless caveat; no hardware-GPU profile)** |
| NFR-PERF-07 (3D reference scene FPS; 60 target / 30 floor) | 181 frames / 3.01 s = 60.16 FPS in headless Chromium WebGL (ANGLE/SwiftShader, 1280×900) | **Measured/pass (software renderer/headless caveat; no physical-GPU profile)** |
| NFR-PERF-08 (model inference latency) | deterministic path selected; SLM/front-end diagnostic not selected; P6 candidate metrics are separate | **Not applicable** |

API/DB smoke (in-process TestClient on temporary SQLite + filesystem store):
pipeline median 99.79 ms / p95 121.61 ms; ZIP export + verify + reproduce
median 58.95 ms / p95 65.65 ms; reload detail median 27.16 ms / p95 29.34 ms.
Worst-case/limit probe: 257-column matrix → 400 `REQUEST_TOO_LARGE` (no silent
truncation).

## 4. Security, reproducibility and docs evidence

- Security: [`security-audit.md`](security-audit.md). One medium finding S-1
  (streamed/chunked body bypass of `WEAVE_MAX_BODY_BYTES`) fixed in
  `apps/api/src/weave_api/middleware.py` with regression test
  `test_chunked_request_without_content_length_is_size_bounded`. DSL/model
  containment, input limits, SQL/path traversal, artifact tamper detection,
  error/log/export redaction, rate limits, local/trusted D-14 boundary and
  dependency/license inventory verified. No open high-severity issue recorded;
  public exposure is not claimed.
- Reproducibility: [`reproducibility-report.md`](reproducibility-report.md)
  with exact prompt, design/version IDs, hashes, backup SHA-256
  (`dff82fae…bcfcd`), restore report (`14/14` artifacts verified) and
  re-simulation hashes. Related automated tests are listed in §5 there.
- Docs/demo: `scripts/demo.py` ran with exit 0 across verified prompts
  (scarf/throw/apron/cushion/placemat/creative scarf `ok`; `Waffle weave.`
  `unsupported`; `A twill.` `clarify`), simulated step/run, exports (`.weave`,
  ZIP, SVG, PNG, CSV; PDF 422 deferred) and reload hash check. Guides:
  [`demo-guide.md`](demo-guide.md), [`operator-guide.md`](operator-guide.md),
  [`release-notes.md`](release-notes.md), [`release-checklist.md`](release-checklist.md).

## 5. Gate conditions and known non-claims

- **A1**: Deferred future scope per D-22; not claimed/passed; no human data
  exists or was fabricated/uploaded; synthetic/curriculum/assistant diagnostics
  are not acceptance-eligible; D-09 thresholds unchanged; 3B paused/no result.
- **DR-01..DR-10**: Deferred (future scope) per D-22; every textile/golden claim
  remains provisional until domain review resumes.
- **A7**: Complete for the local release candidate (browser/visual/accessibility/
  non-WebGL/state-sync/2D-3D performance evidence above); frontend performance
  was measured in headless Chromium/SwiftShader, not on a physical GPU browser.
- **G9**: Complete for the local release candidate with the documented
  limitation that PostgreSQL/Docker runtime was not executed (SQLite fallback,
  Postgres-compatible DDL/Alembic verified) and deployment remains local/trusted
  with no auth (D-14).
- **G10**: Complete for the local release candidate with documented limitations:
  NFR-PERF-01..07 pass/measured, 08 N/A; one medium security fix closed;
  docs/demo/operator/release notes complete; clean-machine install, Docker/
  PostgreSQL execution and public-deployment auth remain out of local scope.
- **Release packaging:** P9 local release candidate `0.1.0` will be tagged
  `v0.1.0-rc1` after the P9 commit; no public deployment or accepted A1 claim.
