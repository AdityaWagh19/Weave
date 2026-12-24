# WEAVE Web (P7 Visualization)

React 19 + TypeScript + Vite workspace for inspecting the deterministic WEAVE
pipeline: prompt submission, DesignSpec summary, 2D interlacement matrix, draft
panels, validation findings, artifact/DSL/IR inspectors, simplified 3D dobby
loom, simulation controls and exports.

## Design direction

Light "soft daylight notebook" system derived from the root design references
(`DESIGN.md`, `tokens.json`, `variables.css`, `theme.css`):

- sky-blue canvas `#ebf5ff`, bone-white cards `#fafdff`, charcoal pill CTAs
  `#181d27`, iris-blue accent `#0069e0` (borders/highlights only), pastel washes
- Aeonik/Inter display at weight 500 with tight tracking; Geist/Inter UI/body
- 32px cards, 16px inputs, 24px images, pill tags; content cards have no shadows
- motion: GSAP + ScrollTrigger for landing reveals, Motion for layout/status
  transitions, Lenis smooth scroll on the landing page only, Three.js + React
  Three Fiber/Drei for the clay-like 3D loom. All motion respects
  `prefers-reduced-motion` and never advances simulation state.

The frontend never owns validation or simulation state. Every displayed stage
comes from backend artifacts/responses or the clearly-labelled sample fixtures
in `src/demo/data/`.

## Commands

```powershell
pnpm --dir apps/web install --frozen-lockfile
pnpm --dir apps/web dev                 # http://127.0.0.1:5173
pnpm --dir apps/web build               # tsc --noEmit + vite build
pnpm --dir apps/web test                # Vitest unit/state/fallback tests
pnpm --dir apps/web test:e2e            # Playwright smoke against live API + Vite
```

The Vite dev/preview server proxies `/api` and WebSocket upgrades to
`http://127.0.0.1:8000`, matching the P8 FastAPI default. Start the API with:

```powershell
.venv\Scripts\python.exe -m uvicorn weave_api.main:app --host 127.0.0.1 --port 8000
```

Playwright's config starts both the API and Vite dev server automatically (using
an isolated `artifacts/playwright.db`/store under the repo root, both ignored).

## Routes

- `#/` — landing/overview
- `#/studio` — live deterministic workspace backed by `/api/v1`
- `#/designs` — saved design list
- `#/demo` — sample gallery (frozen deterministic fixtures, clearly labelled)
- `#/demo/<key>` — sample workspace with recorded trace scrubber and browser-side
  export previews; no backend required

## 2D / 3D / accessibility / performance notes

- **2D matrix**: Canvas 2D, rows = picks (weft), columns = ends (warp), 1 = warp
  over; zoom/pan/fit, repeat-unit view, repeat boundaries, coordinate selection,
  validation highlights and a keyboard/table alternative. Large matrices are
  viewport-culled; the table remains inspectable without canvas/WebGL.
- **Draft panels**: threading, tie-up, treadling and lift plan are read-only and
  synchronized with matrix selection/state; direct-lift vs treadle realization
  is displayed as information, never as a separate design.
- **3D loom**: lazy-loaded React Three Fiber scene with soft clay/pastel frame,
  warp sheet, shafts/heddles, reed, fabric plane, weft and shuttle; camera
  orbit/zoom/pan/reset; state/event-driven shaft shed, pick progress and fabric
  rows. Scene timing never drives the simulation. Reference target is 60 FPS
  (30 FPS degraded floor on the documented workstation); large meshes are
  capped/LOD and the scene is render-on-demand where possible. The heavy 3D
  chunk is loaded only when the loom is visible.
- **Fallback**: when WebGL is unavailable or the scene fails, an accessible SVG
  schematic + text/symbol phase, pick, shaft and fabric status renders instead.
- **Simulation sync**: WebSocket `/api/v1/simulations/{id}/events` with snapshot
  + ordered events, duplicate/out-of-order suppression, stale-snapshot guard and
  reconnect with `after_sequence`; commands are issued via REST and the UI
  updates only from authoritative responses/events.
- **Known limits**: R1 is inspect/view plus manual prompt submission; interactive
  matrix/draft editing and correction remain deferred. Browser FPS numbers depend
  on the host GPU and are recorded in the P9 benchmark/acceptance evidence.
