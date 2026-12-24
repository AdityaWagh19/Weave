# WEAVE P9 Benchmark Report

Status (2026-12-25): **local release-candidate evidence complete.**
NFR-PERF-01..07 are benchmarked/measured and met on the reference environment
below; NFR-PERF-08 is not applicable to the selected deterministic path
(SLM/front-end diagnostic not selected). No targets were weakened. Frontend
measurements use headless Chromium/SwiftShader (see §5/§7 caveats); a physical
GPU browser profile was not run.

Reproduce backend benchmarks with:

```powershell
.venv\Scripts\python.exe scripts/benchmark.py --output <temp>\weave-benchmark.json
```

The script prints PASS/FAIL per target and emits JSON (`schema:
weave-benchmark-v1`). Each workload is warmed up and timed repeatedly; p95 is
nearest-rank (so with 5 samples p95 equals the maximum). Frontend measurements
and E2E tests are reported by the P7 Playwright suite (commits `8e8baeb` and
`4aa04b9`).

## 1. Reference environment

Captured by `scripts/benchmark.py` at run time (UTC `2026-12-24T19:46:04Z`,
local 2026-12-25):

| Component | Observed |
|---|---|
| OS | Windows 11, build `10.0.26300`, AMD64 (`Windows-11-10.0.26300-SP0`) |
| CPU | 11th Gen Intel Core i5-11320H @ 3.20 GHz; 4 cores / 8 logical CPUs |
| RAM | 7.79 GiB usable |
| GPU | NVIDIA GeForce GTX 1650, 4096 MiB, nvidia-smi driver `610.74` (not used by deterministic workloads; frontend ran on SwiftShader) |
| Python | CPython 3.12.1 (`D:\weave\.venv\Scripts\python.exe`) |
| Node / package tools | Node v22.7.0; pnpm 10.33.0 per the environment profile (not found by the benchmark script's non-shell subprocess lookup) |
| Git baseline | P7 commits `8e8baeb` (workspace/design/motion) and `4aa04b9` (large-matrix optimization/perf tests); P8 commit `9c11555`; plus uncommitted P9 hardening changes on the benchmarked tree |
| DB/storage | SQLite fallback (`sqlite:///...`) + filesystem content-addressed artifact store in a temporary directory; PostgreSQL/Docker not available |
| Frontend browser | Playwright headless Chromium 161 at 1280×900, DPR 1, Vite dev server, SwiftShader (ANGLE) on the Windows 11 host above |

Installed package versions recorded by the benchmark script:

| Package | Version | Package | Version |
|---|---|---|---|
| lark | 1.3.1 | pydantic | 2.14.4 |
| fastapi | 0.168.4 | starlette | 1.11.2 |
| uvicorn | 0.58.0 | websockets | 16.1.1 |
| sqlalchemy | 2.1.10 | alembic | 1.20.1 |
| psycopg | 3.3.11 | httpx | 0.29.0 |
| hypothesis | 6.173.3 | pytest | 9.2.0 |
| ruff | 0.17.7 | mypy | 2.4.1 |
| weave-api | 0.1.0 | numpy | not installed (deterministic core is pure Python) |

The reference environment matches
[`environment-and-training-profile.md`](environment-and-training-profile.md)
§1 (same CPU/RAM/GPU/Python class). PostgreSQL runtime and physical-GPU browser
profiles are not claimed.

## 2. Core benchmark results (NFR-PERF-01..05)

| NFR | Workload | Samples | Median | p95 | Min / Max | Target | Result |
|---|---|---:|---:|---:|---|---:|---|
| PERF-01 | Parse + semantic, valid DSL program (9,800 bytes < 10 KB) | 25 | 6.21 ms | 8.62 ms | 5.69 / 12.55 ms | ≤ 500 ms | **PASS** |
| PERF-02 | Pattern 64×64, twill 2/2 via compiled IR (`generate_pattern`) | 10 | 10.23 ms | 26.05 ms | 10.07 / 26.05 ms | ≤ 1000 ms | **PASS** |
| PERF-02 | Pattern 64×64, diamond 2/2 via compiled IR (`generate_pattern`) | 10 | 15.72 ms | 24.12 ms | 11.64 / 24.12 ms | ≤ 1000 ms | **PASS** |
| PERF-03 | 256×256 validation, invalid worst case (twill 2/2, max float 4, horizontal symmetry, periodic/both boundary) | 7 | 1112.64 ms | 1275.68 ms | 959.59 / 1275.68 ms | ≤ 2000 ms | **PASS** |
| PERF-03 | 256×256 validation, valid default options | 7 | 162.92 ms | 306.43 ms | 148.41 / 306.43 ms | ≤ 2000 ms | **PASS** |
| PERF-04 | Draft 256×256 twill 2/2, 4 shafts, auto profile `dobby-4` (4 treadles) | 7 | 231.11 ms | 239.92 ms | 230.24 / 239.92 ms | ≤ 5000 ms | **PASS** |
| PERF-05 | 100-pick simulation, step mode, 605 events, final matrix matches | 5 | 186.68 ms | 226.50 ms | 186.06 / 226.50 ms | functional + timing | **PASS** |
| PERF-05 | 100-pick simulation, accelerated `fast_forward(100)`, 606 events, final matrix matches | 5 | 188.28 ms | 243.50 ms | 187.32 / 243.50 ms | functional + timing | **PASS** |

Notes:

- PERF-03's invalid worst case is the closest result to its target (~56% of
  the median budget, ~64% of p95); it still met the target, so no hot-spot
  optimization was required in this pass. The invalid report is bounded to
  5,012 canonical bytes (findings/coordinates capped).
- PERF-05 event volume is bounded: 605 events for step mode, 606 for
  accelerated mode; the largest canonical event is 950 bytes (limit 8,192).
  Final matrix hash: `32f3fd1237a7f5b0be4e3bbe2bfd8bad87b7c3162558858fef19b87617f97210`;
  step simulation hash
  `14037bb909266777780b3f9e340c03d0181158cf13700e16fbe00fe6fee8a464`;
  accelerated simulation hash
  `d859afe0c3c631b3e4aed53f7f3adc7b8d6f2c4aea2c09ba8ebc491e339509bb`
  (command/event history differs; both match the expected matrix).

## 3. API/DB pipeline smoke

In-process FastAPI `TestClient` against a fresh temporary SQLite DB and
filesystem artifact store, using the verified apron prompt ("A linen apron in
plain weave, 8x8 repeat, 60 cm wide and 80 cm long."), 5 measured samples plus
one warm-up:

| Workload | Samples | Median | p95 | Min / Max | Status |
|---|---:|---:|---:|---|---|
| Create design + synchronous request (interpret → compile → pattern → validate → draft → simulate → preview/SVG → persist) | 5 | 99.79 ms | 121.61 ms | 64.99 / 121.61 ms | `status=ok`; 14 artifacts verified |
| ZIP bundle export + manifest verification + offline bundle reproduction | 5 | 58.95 ms | 65.65 ms | 44.51 / 65.65 ms | verified; reproduction simulation hash matches |
| Reload design detail (`GET /api/v1/designs/{id}`) | 5 | 27.16 ms | 29.34 ms | 25.19 / 29.34 ms | version/simulation hash stable |

Example pipeline hashes from the smoke run: IR
`f958d2a44ef3e0af4426bbd169c8e00fec99df1403ad6f937ef242f5531967fe`,
pattern `fe9656df17d9a81d794cd94611d030e56fa1dcab652188604fcf6758762b1b9c`,
draft `250d5e60dfad61102764348af335be29a349fc35b51ddd856343d3baef1f1a00`,
simulation `16d747da9fd110afef6015f64f41623f59b022ea38586124c074b167df991c40`.
These are in-process timings (no network) and do not include a production
reverse proxy or PostgreSQL; they are smoke evidence, not a service-level
commitment.

## 4. Configured limits, worst-case volume and degradation behavior

- Configured limits (defaults, see [`operator-guide.md`](operator-guide.md)):
  body 1,000,000 bytes; prompt 4,000 chars; DSL 100,000 chars; string 4,096
  chars; list 512 items; matrix dimension 256; matrix cells 65,536; events per
  query 5,000; events per simulation 20,000; fast-forward picks 4,096.
- Probe: a 257-column matrix sent to `POST /api/v1/validate` was rejected with
  HTTP 400 `REQUEST_TOO_LARGE` (structured error envelope), not silently
  truncated. Over-limit prompt/DSL/matrix/body tests are in
  `tests/api/test_api_contract.py` and `tests/hardening/test_security_hardening.py`.
- Worst-case 256×256 validation/draft workloads meet their targets; reports and
  event payloads stay bounded (`max_coordinates`/`max_findings_per_rule`,
  event payload cap), and accelerated simulation emits the same logical event
  sequence plus a `fast_forward` event. Simulation sessions are single-worker
  in-process (D-13); there is no multi-worker scaling claim.

## 5. Frontend performance results (NFR-PERF-06/07)

Environment: Playwright headless Chromium 161, 1280×900 viewport, DPR 1, Vite
dev server, software WebGL (ANGLE/SwiftShader), Windows 11 host (i5-11320H,
7.79 GiB RAM). P7 commits `8e8baeb` + `4aa04b9`; frontend verification: build
passes, 9 Vitest tests pass (3 files), 5 Playwright E2E tests pass against live
API + Vite + WebSocket, and visual screenshots were reviewed for landing,
studio, gallery, matrix and 3D loom. These frontend tests are separate from the
Python suite (951 passed; not added to that count).

| NFR | Measurement | Result |
|---|---|---|
| PERF-06 | Live 256×256 plain-weave request end-to-end (deterministic backend pipeline + WebSocket snapshot + frontend) | **15.12 s** |
| PERF-06 | 2D interaction zoom frame | **160.8 ms** |
| PERF-06 | 2D interaction fit frame | **228.8 ms** |
| PERF-06 | Canvas size in viewport | **809×380 CSS px** |
| PERF-06 | Giant-grid table handling | No table-open on the giant matrix (accessible table toggle remains available) |
| PERF-07 | 3D loom reference scene in headless Chromium WebGL (ANGLE/SwiftShader, 1280×900) | **181 frames / 3.01 s = 60.16 FPS** (above 60 FPS target and 30 FPS floor) |

Interpretation and caveats:

- **NFR-PERF-06: measured/pass for 2D responsiveness** with the software/headless
  caveat — large-matrix rendering uses a viewport-culled cell cache and fast
  raster path; the 256×256 canvas fills its container and updates within the
  measured interaction frames. A hardware-GPU browser was not profiled.
- **NFR-PERF-07: measured/pass** for the documented 3D loom reference scene in
  headless Chromium WebGL (60.16 FPS ≥ 60 target, well above the 30 FPS
  degraded floor). Caveat: this is a software renderer (ANGLE/SwiftShader) in a
  headless browser; no physical-GPU reference-scene profile was run.
- **NFR-PERF-08: not applicable** — the deterministic language path is selected
  and the SLM/front-end diagnostic is closed/not selected. P6 candidate latency
  diagnostics remain recorded in P6 docs and are not R1 runtime acceptance.
- No physical-GPU browser performance claim is made beyond the measured
  headless/software-renderer results above.
