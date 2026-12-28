# Phase 7 — Visualization (2D Draft and 3D Loom)

**Status: Done (2026-12-25; commits `8e8baeb` for the P7 workspace stack and `4aa04b9` for large-matrix optimization and performance tests) for local release candidate `0.1.0`; followed by the post-RC frontend revamp on `main`.** React 19/Vite workspace in `apps/web`; soft-daylight design system with the design references under `docs/assets/design-reference/` (`DESIGN.md`, `tokens.json`, `variables.css`, `theme.css`, `inspo.mp4`); GSAP/ScrollTrigger, Motion, Lenis (landing only), Three.js/R3F/Drei 3D clay loom, Radix, Lucide; landing, about, guided demo, samples, saved designs and studio routes; 2D Canvas matrix (fill container, repeat/expanded, zoom/pan/fit, validation highlights, selection/inspector, accessible table, viewport-culled cell cache/fast raster for 256×256); synchronized draft panels; validation/artifact inspectors; WebSocket simulation sync (snapshot + ordered events, duplicate/stale guards, `after_sequence` reconnect, REST controls); non-WebGL SVG/text fallback. Verified: production build passes; 17 Vitest tests pass (4 files); 7 Playwright E2E tests pass locally (5 functional in CI) against live API + Vite + WebSocket; visual screenshots reviewed. Browser performance was measured in headless Chromium 161/SwiftShader without a physical-GPU profile (see [Evaluation and testing](../../docs/05-evaluation-and-testing.md)). P8/P9 are also Done for the local release candidate with documented limitations (PostgreSQL/Docker not executed; human evaluation and domain review deferred). Earlier pre-consolidation documents referenced below are preserved in git tag `v0.1.0-rc1`.

## 1. Objective

Build the browser application that lets a user inspect the design, matrix, draft,
validation evidence and simulated execution: a responsive 2D matrix/draft view and
a simplified, synchronized 3D dobby loom view.

Why: R1 is not complete as a black-box compiler. The SRS requires explainable,
inspectable artifacts and a 3D execution view; the frontend must present
authoritative backend state without becoming a second validator.

## 2. Prerequisites

- P2/P3 artifacts stable (matrix, draft, validation report shapes).
- P5 state/event contract stable; P8 API/WebSocket Done (commit `9c11555`, local SQLite evidence).
- P0 frontend scaffold/CI; D-12 3D abstraction/reference scene defined or bounded.
- Colour/yarn normalization and coordinate convention (D-01).
- Design references for the 2D matrix/draft panels and loom view.

## 3. Implementation tasks

### T7.1 — Frontend application shell

**Modules:** `apps/web`.

1. Set up React/TypeScript/Vite (or the accepted equivalent), routing, layout and
   design tokens.
2. Implement API client with typed request/response models generated from the
   OpenAPI/schema where possible; correlation/error handling.
3. Implement server-state management (queries/mutations) and local view state
   separately; no authoritative business logic in the client.
4. Add loading/empty/error states for each artifact/stage.
5. Ensure the app works without WebGL for 2D/text views (SRS §12.5).

### T7.2 — Design workspace and pipeline status

1. Prompt/DesignSpec panel: show normalized spec, field provenance
   (explicit/inferred/defaulted), assumptions and clarifications.
2. Pipeline status: stage progress, artifact links, validation status, capability
   errors; no fake success states.
3. Artifact inspector: DSL source, AST/IR summary, pattern metadata, draft tables,
   validation findings, simulation log.
4. Allow manual DesignSpec/DSL entry for development and fallback (SRS §20.4);
   clearly label it as such.

### T7.3 — 2D interlacement matrix view

**Modules:** `apps/web` (Canvas 2D).

1. Render the matrix with stable warp/weft axis legends (rows=picks,
   columns=ends).
2. Colour cells from declared yarn colour sequences; preserve topology; do not
   silently transpose/invert for layout.
3. Zoom/pan, fit-to-view, repeat-unit boundaries and expanded-pattern view.
4. Highlight validation findings at exact coordinates; distinguish warp/weft
   violations and boundary-crossing runs.
5. Cell/row/column/repeat-block selection with metadata inspection.
6. Handle 256×256 responsively; use canvas viewport culling/offscreen rendering
   where needed (NFR-PERF-06).

### T7.4 — Draft panels

1. Synchronized panels for threading, tie-up, treadling and lift plan.
2. Highlight the selected pick/end and corresponding matrix row/column.
3. Show shaft/treadle counts, profile limits and capability status.
4. Support direct-lift vs treadle-realization display; do not imply they are
   different designs.
5. Keep panel data read-only; R1 is inspect/view plus manual DSL/DesignSpec input
   (D-12/Q-17). Interactive editing is post-R1 and must not be implied.

### T7.5 — Validation and artifact inspection

1. Render findings with rule ID, severity, expected/actual, coordinates/span and
   suggested action.
2. Filter by severity/direction/rule; summarize counts/status.
3. Link findings to matrix/draft coordinates and the artifact hash/version.
4. Show inconclusive status distinctly from valid; never style it as success.
5. Provide accessible text/table alternatives for colour-coded highlights.

### T7.6 — 3D dobby loom view

**Modules:** `apps/web` 3D scene (Three.js/R3F).

1. Build a simplified scene: loom frame, warp sheet, shafts/heddles, reed, fabric
   region and weft path. No physical-accuracy claim.
2. Map logical state to transforms: shaft positions/shed, weft insertion, beat-up,
   take-up, current pick/progress.
3. Fabric preview: generated weave texture/plane from committed matrix; optional
   close-up ribbon/tube geometry for small previews (D-12).
4. Camera orbit/zoom/pan/reset/view presets; responsive resize.
5. Instancing/LOD/capped visible yarns; render-on-demand where possible; degrade
   gracefully for large matrices (SRS §12.4).
6. Expose phase/pick/shaft/progress in text; status must not rely on colour alone.

### T7.7 — Simulation synchronization and controls

1. Connect to the WebSocket event stream; apply snapshot + ordered events.
2. Drive animations from logical state; frame timing must never advance the
   simulation (SRS §11.6).
3. Pause/resume/step/reset/fast-forward controls issue commands and reflect the
   authoritative response; no optimistic authoritative mutation.
4. Reconnect with `after_sequence`; handle duplicate/out-of-order/expired events via
   snapshot fallback.
5. Show completed/failed/faulted states accurately; on final mismatch, display the
   failure, not a successful fabric.

### T7.8 — Performance, accessibility and visual testing

1. Define the reference scene (camera, geometry counts, resolution, browser/device)
   and measure 30 FPS target (NFR-PERF-07).
2. 2D responsiveness for 256×256; document degradation thresholds.
3. Accessibility: keyboard operation, focus, ARIA labels, text/symbol status,
   colour-independent cues, non-WebGL fallback.
4. Playwright tests: matrix/draft rendering, validation highlight coordinates,
   phase/pick sync, pause/step, reconnect, no-WebGL fallback.
5. Visual regression: deterministic fixtures/camera, documented pixel tolerance;
   avoid relying on flaky WebGL pixels for correctness.
6. Update `architecture.md`/`workflows.md`/`progress.md` with the frozen render
   contract and limitations.

## 4. Technical references

- SRS §11.6, §12, §15.1 NFR-PERF-06/07, §17.1, §18.1 A7, §19.3.
- `../docs/requirements.md` FR-VIZ-001..004, DR-VIZ-001..005, NFR-PERF-06/07,
  usability/accessibility.
- `../docs/decisions.md` D-01, D-12, D-13, Q-17.
- `../docs/architecture.md` §3–4, §11.
- `../docs/workflows.md` §8–9.
- `../docs/domain-model.md` §1–2, §8.
- `../docs/testing.md` §11.
- `../docs/instructions.md` frontend conventions.

## 5. Deliverables

- React/TS web app shell with typed API client and pipeline status.
- 2D matrix view with colours, zoom/pan, repeat boundaries, validation highlights
  and inspection.
- Synchronized threading/tie-up/treadling/lift-plan panels.
- Validation/artifact inspector with accessible findings.
- Simplified 3D loom/fabric view with camera controls and state-driven animation.
- WebSocket simulation sync with pause/step/reset/reconnect.
- Visual/accessibility/performance tests and reference scene documentation.
- Updated docs/progress.

## 6. Dependencies and parallelism

- T7.1/T7.2 can start once API/artifact shapes are stable; use fixtures/mocks
  before P8 endpoints exist.
- T7.3/T7.4 depend on P2/P4 artifacts; T7.5 on P3 reports.
- T7.6 depends on D-12 and P5 state; can prototype geometry independently.
- T7.7 depends on P5 events and the P8 WebSocket contract; use a mock stream early.
- T7.8 continuously; final evidence with P9.

## 7. Testing and validation

- 2D: correct orientation/colours, repeat boundaries, validation coordinates,
  selection/inspection; 256×256 responsiveness.
- Draft panels: threading/tie-up/treadling/lift plan match backend artifacts;
  selected pick/end synchronization.
- 3D: scene renders; shaft/shed/weft/reed/take-up phases visible; camera controls;
  fabric preview matches committed matrix logically.
- Sync: displayed phase/pick equals backend after each event; pause/step/resume;
  reconnect/duplicate handling; no animation-driven commit.
- Accessibility: text/symbol status, keyboard, non-WebGL fallback, colour-independent
  validation cues.
- Performance: reference scene target; documented degradation; no blocking main
  thread.
- Visual regression with deterministic fixtures/tolerance.

## 8. Completion criteria

- 2D matrix/draft/validation views are inspectable and coordinate-accurate.
- 3D loom view shows synchronized phases/pick/progress and a fabric preview; no
  physical-accuracy claim.
- Simulation controls reflect authoritative state; reconnect works.
- Non-WebGL fallback and accessible status are available.
- Reference scene/performance targets measured/documented.
- Frontend has no authoritative validation/business logic.
- A7 evidence recorded; `progress.md` updated.

## 9. Challenges and mitigation

| Challenge | Risk | Mitigation |
|---|---|---|
| 3D scope/performance | High | D-12 simplified geometry/textured fabric, LOD/instancing, capped preview, 2D fallback. |
| Animation vs correctness | High | Backend authoritative; animations interpolate; state-sync tests. |
| WebGL test flakiness | Medium | State/DOM assertions primary; deterministic screenshots/tolerance; manual review. |
| Large matrix rendering | Medium | Canvas culling/offscreen; cap preview; 2D fallback. |
| API not ready | Medium | Typed fixtures/mock client; contract-first development with P8. |
| Colour/topology confusion | High | D-01 axis legend; tests for transpose/inversion; renderer-only conversion. |
| Accessibility neglected | Medium | Text/table views, keyboard, symbols; include in acceptance tests. |
| Scope creep (editor/CAD) | High | R1 is inspection + manual input, not a full editor; defer features. |
