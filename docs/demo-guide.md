# WEAVE Demo and User Guide

Status (2026-12-25): **P9 local release candidate `0.1.0`**. The backend/
deterministic demo and the P7 browser workspace are verified on the local
reference environment (SQLite fallback + filesystem artifact store; P7 Done,
commits `8e8baeb`/`4aa04b9`). R1 is a local/trusted single-user tool with no
accounts (D-14) — do not expose it to an untrusted network. A1 acceptance/
human data/DR-01..DR-10 domain review remain Deferred (future scope) per D-22.

## 1. One-command reproducible demo

From the repository root with the Python 3.12 virtualenv synced:

```powershell
uv sync --all-groups
.venv\Scripts\python.exe scripts/demo.py --work-dir .\artifacts\demo --output .\artifacts\demo\demo.json
```

The script uses FastAPI's `TestClient`, a temporary/local SQLite DB and
artifact store; no network, secrets or external services are needed. It asserts
expected statuses (exit 0 on success). A typical run produced:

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

Example deterministic hashes for the first scarf prompt (reproduced by
`scripts/demo.py` and `scripts/reproducibility_check.py`): IR
`8eed7da73d7601855d5e8dff4d0cd69c107191bdf0478d2d68dbe84478d5c2d1`,
pattern `f515c19043285c768f86ab8b14d96e43b55d5bd399ae58ee92ce958b4874acdc`,
draft `e6446f9f53dae5354a7757e236b529ba8b8f98384c5f8af25e9ea4791a05435c`,
simulation `55f79aad922043375732f3c481752f5ff2b6de3a9ccbc9d5001009c99d644c16`,
final matrix `01e2b8c1b11656a8266da1872f4b318ed0aee90065215daeeaba1ca5297128c9`.
`simulation_hash` includes command/event history: a manually stepped session
has a different hash from the single auto-run session, but the same final
matrix; replay with the same options/commands is deterministic.

The demo also verifies:

- every artifact downloads via `/api/v1/artifacts/{hash}` with matching SHA-256;
- a persisted simulation session can be stepped, run to completion and its
  events listed;
- exports work for `weave`, `zip` (JSON/ZIP bundle), `svg`, `png`, `csv`; `pdf`
  returns `422 EXPORT_FORMAT_UNSUPPORTED` (deferred `Should` item);
- ZIP bundle manifest verification and offline reproduction match the
  simulation hash; reloading the design returns the same hashes;
- bundle defaults omit the full prompt and event log (`prompt_included=false`,
  `secrets_included=false`).

## 2. Start the API locally

```powershell
$env:WEAVE_DATABASE_URL = "sqlite:///./artifacts/weave.db"
$env:WEAVE_ARTIFACT_ROOT = "./artifacts/store"
$env:WEAVE_LOG_LEVEL = "INFO"
.venv\Scripts\python.exe -m uvicorn weave_api.main:app --host 127.0.0.1 --port 8000
```

OpenAPI UI: `http://127.0.0.1:8000/docs`; probes:
`GET /api/v1/health`, `/api/v1/ready`, `/api/v1/metrics`. For PostgreSQL,
Alembic migrations and configuration see [`operator-guide.md`](operator-guide.md)
and [`apps/api/README.md`](../apps/api/README.md).

### Walk through a twill request over HTTP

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
reproduce verified hashes/backup/restore with
[`reproducibility-report.md`](reproducibility-report.md) or:

```powershell
.venv\Scripts\python.exe scripts/reproducibility_check.py --work-dir .\artifacts\repro
```

## 3. Browser flow (P7 Done — verified locally)

P7 visualization in `apps/web` is implemented (React 19/Vite; Geniestudio light
design system; GSAP/ScrollTrigger, Motion, Lenis on landing only; Three.js/R3F/
Drei 3D clay loom; Radix/Lucide) and verified by production build, 9 Vitest
tests and 5 Playwright E2E tests against live API + Vite + WebSocket, plus
visual screenshot review. Interactive editing/correction remain out of R1.

1. Run the API on `127.0.0.1:8000` (above; default CORS allows localhost dev
   origins `:5173`/`:3000`).
2. Start the web app with `pnpm --dir apps/web install --frozen-lockfile` then
   `pnpm --dir apps/web dev` and open `http://127.0.0.1:5173`. Routes:
   landing (`#/`), live studio (`#/studio`), saved designs (`#/designs`) and
   sample gallery (`#/demo` + `#/demo/<key>`).
3. Enter one of the verified prompts above (e.g. the navy twill scarf). Review
   assumptions/clarifications; unsupported requests show structured feedback
   rather than a fabricated design.
4. Run the deterministic pipeline and inspect the 2D Canvas matrix (repeat/
   expanded view, zoom/pan/fit, validation highlights, selection/inspector,
   accessible table), synchronized draft panels (threading/tie-up/treadling/
   lift plan), validation findings and artifact/DSL/IR inspectors.
5. Open the 3D loom view, then step/pause/resume the simulation and confirm the
   displayed phase/pick follows authoritative WebSocket snapshot + ordered
   events (duplicate/stale guards, `after_sequence` reconnect, REST commands).
   The non-WebGL SVG/text fallback still allows inspection; Playwright covers
   the sample workspace non-WebGL fallback.
6. Export `.weave`/ZIP/SVG/PNG/CSV and reload the design version; hashes must
   match the backend. Frontend build/tests/E2E are separate from the Python
   suite (Python 951 passed; frontend build + 9 Vitest + 5 Playwright E2E).

Frontend performance notes (headless Chromium 161, 1280×900, SwiftShader):
256×256 live request 15.12 s end-to-end, zoom frame 160.8 ms, fit frame
228.8 ms, 3D reference scene 60.16 FPS; see
[`benchmark-report.md`](benchmark-report.md) §5 for software/headless caveats.

## 4. Scope reminders

- Deterministic baseline/path is authoritative; the SLM/front-end diagnostic is
  closed/not selected and no model/GPU is required for the demo.
- A1 acceptance is not claimed/passed; human data/domain review is Deferred
  (D-22). Golden/textile definitions remain provisional.
- Correction (`D-15` waiver), PDF, broken twill/rib and other `Should`/`Future`
  items are not delivered; see [`future-plans.md`](future-plans.md).
