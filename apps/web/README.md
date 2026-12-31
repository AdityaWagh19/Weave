# WEAVE web app

React 19 + TypeScript + Vite frontend for exploring the WEAVE pipeline: prompt submission, design specification summary, 2D interlacement matrix, draft panels, validation findings, artifact and DSL/IR inspectors, a 3D dobby loom, simulation controls, and exports.

The frontend never owns validation or simulation state. Every displayed stage comes from API responses and artifacts, or from clearly labelled frozen sample fixtures in `src/demo/data/`.

## Design direction

Soft daylight studio: pale sky canvas, ink typography, charcoal actions, restrained geometry, pastel washes, and soft clay illustration assets. Runtime tokens live in `src/design/tokens.css`; visual references live under `docs/assets/design-reference/` (`DESIGN.md`, `tokens.json`, `variables.css`, `theme.css`, `inspo.mp4`).

- Self-hosted Geist and Geist Mono fonts.
- Landing reveals use GSAP and ScrollTrigger; layout and status transitions use Motion; Lenis smooth scroll runs on the landing page only.
- The 3D loom uses Three.js with React Three Fiber and Drei. Motion respects `prefers-reduced-motion` and never advances simulation state.

## Commands

```bash
pnpm --dir apps/web install --frozen-lockfile
pnpm --dir apps/web dev                 # http://127.0.0.1:5173
pnpm --dir apps/web build               # tsc --noEmit + vite build
pnpm --dir apps/web test                # Vitest unit/state/fallback tests
pnpm --dir apps/web test:e2e            # Playwright E2E against live API + Vite
```

The Vite dev and preview servers proxy `/api` and WebSocket upgrades to `http://127.0.0.1:8000`, matching the FastAPI default. Start the API from the repository root with:

```bash
uv run python -m uvicorn weave_api.main:app --host 127.0.0.1 --port 8000
```

Playwright starts the API and Vite dev server automatically when they are not already running, using an isolated `artifacts/playwright.db` and store under the repository root.

## Routes

- `#/` - landing page and overview
- `#/about` - project background and scope
- `#/studio` - live workspace backed by `/api/v1`
- `#/studio/<id>` - saved live design workspace
- `#/designs` - saved designs
- `#/samples` - sample gallery and walkthrough
- `#/demo` - alias for `#/samples`
- `#/demo/<key>` - sample workspace with recorded trace scrubber and browser-side export previews; no backend required

## 2D, 3D, accessibility and performance notes

- **2D matrix**: Canvas 2D with rows as picks (weft), columns as ends (warp), and 1 meaning warp over weft. Supports zoom, pan, fit, repeat-unit view, repeat boundaries, coordinate selection, validation highlights, and a keyboard and table alternative. Large matrices are viewport-culled; the table stays inspectable without canvas or WebGL.
- **Draft panels**: Threading, tie-up, treadling, and lift plan are read-only and synchronized with matrix selection and state. Direct-lift and treadle realization are shown as information, not as separate designs.
- **3D loom**: Lazy-loaded React Three Fiber scene with camera orbit, zoom, pan, and reset; state and event driven shaft shed, pick progress, and fabric rows. Scene timing never drives the simulation. Large meshes are capped and level-of-detail is reduced; the heavy 3D chunk loads only when the loom is visible.
- **Fallback**: When WebGL is unavailable or the scene fails, an accessible SVG schematic and text status show phase, pick, shaft, and fabric state.
- **Simulation sync**: WebSocket `/api/v1/simulations/{id}/events` sends a snapshot plus ordered events. The client suppresses duplicate and out-of-order events, guards against stale snapshots, and reconnects with `after_sequence`. Commands go through REST, and the UI updates only from authoritative responses and events.
- **Known limits**: This release supports inspection/viewing and manual prompt submission. Interactive matrix and draft editing and automatic correction remain deferred. Browser performance depends on the host GPU; current measurements are in [Evaluation and testing](../../docs/05-evaluation-and-testing.md).
