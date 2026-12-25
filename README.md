# WEAVE

![WEAVE](readme.png)

**A deterministic, inspectable design and simulation system for shaft-based dobby weaving.**

WEAVE turns an everyday weaving brief — or a short, typed WEAVE program — into a reproducible pipeline: typed DesignSpec → WEAVE DSL → canonical IR → interlacement matrix → validation → dobby draft → simulated loom run → preview and exports. It is a local-first research system; the current R1 release candidate is `0.1.0` (P9 baseline tagged `v0.1.0-rc1`), not a public or production deployment.

## Introduction

Weaving design bridges informal intent and precise loom mechanics. A brief such as *"a navy 2/2 twill scarf with a four-pick float limit"* leaves choices implicit, while a dobby loom needs a threading, tie-up or lift plan, treadling, and a fabric that satisfies every float and symmetry constraint. A matrix can look plausible yet be unrealizable on the available shafts, or fail at a repeat boundary.

WEAVE makes each interpretation explicit. It extracts a DesignSpec with field-level provenance, asks for clarification or records unsupported requests instead of guessing, then uses deterministic modules to validate the result or return a structured failure. Every accepted artifact is immutable, hash-linked, and reproducible.

The key idea is **model containment**. Language interpretation is separated from correctness: model output, if used, is untrusted data with no tools, filesystem, database, or simulator access. The current R1 path uses a deterministic baseline extractor and DSL emitter; no model, GPU, or hosted inference is needed at request time.

## Key Features

- **End-to-end deterministic pipeline:** brief → DesignSpec → DSL → canonical IR → matrix → validation → draft → simulation → preview and exports.
- **Provenance-aware language layer:** explicit/inferred/defaulted fields, clarifications, unsupported items, bounded gateway, and deterministic WEAVE DSL emission.
- **WEAVE DSL v1.0:** Lark LALR(1) grammar, typed AST with spans, semantic diagnostics, explicit units, palette keys, and no host-language execution.
- **Pattern and validation engines:** frozen R1 structure registry (plain, basket, twill, satin/sateen, diamond, herringbone); 14 pattern, 9 draft/loom, and 3 simulation rules with coordinate-level findings.
- **Exact draft generation and simulation:** signature-grouping threading, heddle splitting, lift plans/tie-ups/treadling, capability errors, and a six-operation pick simulator with atomic `BEAT_UP`, snapshots, replay, and WebSocket sync.
- **Creative layer:** optional motifs, colourways, panels, and construction; structured capability limitations; deterministic `DesignPreview`/SVG; separate `DesignSession`.
- **API and web workspace:** FastAPI REST/WebSocket service, SQLite + content-addressed artifact store, exports and backup; React 19 + TypeScript + Vite workspace with 2D canvas, draft/validation inspectors, 3D loom fallback, and frozen guided demo.
- **Reproducibility and evaluation:** canonical SHA-256 artifacts, golden/property/security tests, benchmarks, offline reproduction/backup scripts, and offline ML dataset/evaluation tooling.

## System Architecture

```mermaid
flowchart TD
    User["User / browser"]
    Web["Web app<br/>apps/web<br/>React, Canvas 2D, Three.js"]
    API["API service<br/>apps/api<br/>FastAPI REST and WebSocket"]
    Core["Deterministic core<br/>language, compiler, patterns, validation, drafts, simulator, creative"]
    Store[("Persistence<br/>SQLite metadata + content-addressed artifacts")]
    Exports["Exports<br/>.weave, ZIP bundle, SVG, PNG, CSV"]
    Offline["Offline ML and evaluation<br/>ml/* - diagnostic only, not request-time"]

    User --> Web
    Web -->|"REST /api/v1"| API
    API -->|"WebSocket snapshots and events"| Web
    API --> Core
    Core --> Store
    API --> Store
    API --> Exports
    Exports --> Store
```

| Component | Responsibility |
|---|---|
| `apps/web` | Browser workspace and pages. Displays backend artifacts and labeled frozen sample fixtures; never the authority for validation or simulation state. |
| `apps/api` | `/api/v1` routes, WebSocket stream, orchestration, bounds/rate limits, simulation session manager, exports, and backup/restore. |
| `packages/*` | Pure-Python deterministic core: DesignSpec/language gateway, DSL/compiler, pattern registry, validation, drafts, simulator, and creative layer. No API, database, frontend, or ML imports. |
| Persistence | SQLAlchemy metadata DB (SQLite local fallback; PostgreSQL-compatible schema/Alembic) and a SHA-256 content-addressed filesystem store. |
| `ml/*` | Offline synthetic dataset generation, LoRA/QLoRA training configs, and evaluation harness. Not part of the request-time topology. |

The loom simulator and the creative `DesignSession`/`DesignPreview` are separate layers: the simulator executes a draft and emits pick events/fabric state; the creative layer lowers motifs/panels and renders a non-loom preview.

## Technical Approach

- **DesignSpec and containment:** `BaselineAdapter` extracts a typed DesignSpec; ambiguities produce `Clarification` records and out-of-registry requests produce `UnsupportedItem` records. `LanguageGateway` bounds input size, timeouts, repair attempts, concurrency, and provider retries. Model-authored DSL is optional, disabled by default, and would still face the normal parser/semantic gates.
- **DSL, IR, and artifacts:** Grammar v1.0 compiles via Lark LALR(1); semantic checks cover types, units, registry names, colours, constraints, and version. `WeaveIR` is immutable and holds the requested interlacement specification; the generated matrix belongs to a separate `PatternArtifact`. Canonical JSON excludes timestamps/volatile fields, and SHA-256 hashes link each stage.
- **Validation and drafting:** Rules cover matrix invariants, float runs (linear/cyclic), repeat tiling, symmetry, conflicts, draft references/reconstruction, loom capability, and simulation consistency. Drafting groups identical column signatures into shafts exactly under R1 assumptions, applies heddle splits, and realises direct lift plans or tie-up/treadling for seeded profiles (`r1-default`, `dobby-4`, `dobby-8`, `dobby-16`). Unrealizable patterns return capability errors, never lossy drafts.
- **Simulation:** Six ordered operations per pick (`SELECT_SHED`, `OPEN_SHED`, `INSERT_WEFT`, `BEAT_UP`, `TAKE_UP`, `ADVANCE`), with `BEAT_UP` as the atomic commit point. Faults preserve committed rows and never produce partial picks. The simulator supports pause/resume/step/reset/fast-forward, snapshots, deterministic replay, and final matrix equality checks.
- **Creative extension:** Additive optional fields cover application, physical dimensions, colourways, motifs (`grid`, `stripes`, `checker`, `diamond`, `border`; effects `invert`, `warp_over`, `weft_over`, `keep`), panels, and construction. Lowering records clipping, out-of-bounds, repeat, and downstream failures as structured `CapabilityLimitation` records. `DesignPreview` produces a deterministic SVG; `DesignSession` handles interpretation, clarification, patch/update, and completion.
- **Containment and reproducibility:** DSL input is parsed, never executed. API inputs are bounded; errors use a structured envelope without stack traces; logs carry correlation IDs and omit prompts/bodies. The artifact store verifies SHA-256 on read. Reloaders reject tampered or inconsistent artifacts instead of upgrading them to valid.

## Technology Stack

| Area | Technologies |
|---|---|
| Core and API | Python 3.12, Lark 1.3.1, FastAPI, Pydantic v2, Uvicorn, WebSockets, SQLAlchemy 2, Alembic, psycopg v3; pure-Python deterministic core (no NumPy/ML dependency) |
| Storage | SQLite fallback + content-addressed filesystem store; PostgreSQL-compatible schema/migration (runtime not verified locally) |
| Frontend | React 19, TypeScript 5.7, Vite 6, Canvas 2D, Three.js 0.188, React Three Fiber/Drei, Radix UI, Lucide, GSAP/ScrollTrigger, Motion, Lenis, local Geist fonts |
| Testing and quality | pytest, Hypothesis, Vitest, Testing Library, Playwright, Ruff, strict mypy, `scripts/check_docs.py` |
| Offline ML | PyTorch 2.4.1, Transformers 4.40.2, PEFT 0.10.0, bitsandbytes 0.45.5, Datasets 2.18.0 (`ml/requirements-spike.txt`) |
| Tooling and CI | uv, pnpm 10, Node 22, GitHub Actions (`ubuntu-latest`) |

## Project Structure

```text
WEAVE/
├── apps/
│   ├── api/              FastAPI service, WebSocket, persistence, exports, Alembic migration
│   └── web/              React + TypeScript + Vite workspace, Playwright E2E
├── packages/
│   ├── domain/           Types, units, matrix/repeat helpers, canonical JSON/hashing
│   ├── dsl/              Grammar, parser/AST, semantic analysis
│   ├── compiler/         WeaveIR builder and compiler CLI
│   ├── patterns/         Structure registry, transforms, PatternArtifact
│   ├── validation/       Pattern, draft/loom, simulation rules
│   ├── drafts/           Signature grouping, profiles, reconstruction
│   ├── simulator/        Pick state machine, events, snapshots, replay
│   ├── language/         DesignSpec, BaselineAdapter, gateway, emitter
│   └── design/           Creative motifs, lowering, preview, DesignSession
├── ml/                   Data generation, training, evaluation, inference, spike
├── scripts/              demo.py, benchmark.py, reproducibility_check.py, check_docs.py
├── tests/                Unit, golden, property, API, security, training suites
├── docs/                 Canonical documentation 01-08
├── .github/workflows/    CI (Python + frontend)
├── pyproject.toml        Python workspace and tool configuration
├── docker-compose.yml    Optional local Postgres/API/web topology (not executed locally)
└── LICENSE               MIT
```

`artifacts/`, `datasets/raw/`, adapters, checkpoints, and local ML outputs are gitignored.

### Documentation

| Document | Focus |
|---|---|
| [`docs/01-project-overview.md`](docs/01-project-overview.md) | Scope, domain primer, actors, principles, requirements summary |
| [`docs/02-architecture.md`](docs/02-architecture.md) | Components, domain model, API, persistence, workflows, frontend |
| [`docs/03-implementation-review.md`](docs/03-implementation-review.md) | Phase history, deviations, decisions D-01–D-22, change control, future scope |
| [`docs/04-language-and-compiler.md`](docs/04-language-and-compiler.md) | DesignSpec, DSL/IR, validation rules, drafting, gateway, creative extension |
| [`docs/05-evaluation-and-testing.md`](docs/05-evaluation-and-testing.md) | Test strategy, golden corpus, model evaluation, benchmarks, gates |
| [`docs/06-operations-and-reproducibility.md`](docs/06-operations-and-reproducibility.md) | Environment, configuration, runbook, backup/restore, troubleshooting |
| [`docs/07-security-and-privacy.md`](docs/07-security-and-privacy.md) | Audit findings, containment, privacy, dependencies, residual risks |
| [`docs/08-release-and-demo.md`](docs/08-release-and-demo.md) | Release scope, frozen versions, demo guide, checklist, history |

Pre-consolidation docs are preserved in git tag `v0.1.0-rc1`. Component notes: [`apps/api/README.md`](apps/api/README.md), [`apps/web/README.md`](apps/web/README.md), [`ml/README.md`](ml/README.md).

## Installation and Setup

Prerequisites: Python 3.12 with `uv`, Node 22 with `pnpm 10`, and Chromium via Playwright for E2E tests. No model, GPU, API key, database server, or network service is required for the default path.

```bash
git clone https://github.com/AdityaWagh19/Weave.git
cd Weave

uv sync --all-groups
pnpm --dir apps/web install --frozen-lockfile
pnpm --dir apps/web exec playwright install chromium  # add --with-deps on Linux
```

No environment variables are required for local defaults. The API binds to `127.0.0.1:8000` and writes to `artifacts/weave.db` and `artifacts/store` (gitignored).

| Variable | Default | Purpose |
|---|---|---|
| `WEAVE_DATABASE_URL` | `sqlite:///./artifacts/weave.db` | Metadata DB; `postgresql://` is normalized for psycopg |
| `WEAVE_ARTIFACT_ROOT` | `./artifacts/store` | Content-addressed artifact root |
| `WEAVE_API_HOST` / `WEAVE_API_PORT` | `127.0.0.1` / `8000` | Bind address and port |
| `WEAVE_CORS_ORIGINS` | localhost `:5173` / `:3000` origins | Allowed browser origins |
| `WEAVE_MAX_BODY_BYTES`, `WEAVE_MAX_PROMPT_CHARS`, `WEAVE_MAX_MATRIX_DIMENSION` | `1000000`, `4000`, `256` | Request bounds; see [`docs/06-operations-and-reproducibility.md`](docs/06-operations-and-reproducibility.md) for the full list |

PostgreSQL-compatible SQLAlchemy/Alembic migration `0001_initial` and `docker-compose.yml` exist, but PostgreSQL/Docker runtime was not executed here. The API is single-user/local with no authentication; add auth, TLS, and shared rate limiting before any untrusted exposure.

## Usage

Start the API:

```bash
export WEAVE_DATABASE_URL="sqlite:///./artifacts/weave.db"
export WEAVE_ARTIFACT_ROOT="./artifacts/store"
uv run python -m uvicorn weave_api.main:app --host 127.0.0.1 --port 8000
```

On PowerShell use `$env:NAME = "value"`. OpenAPI is at `http://127.0.0.1:8000/docs`; probes are `/api/v1/health`, `/api/v1/ready`, and `/api/v1/metrics`.

Start the web app in another terminal:

```bash
pnpm --dir apps/web dev
```

Open `http://127.0.0.1:5173`. Routes: `#/` (landing/demo), `#/about`, `#/demo` (guided frozen demo), `#/demo/:key` (sample workspace), `#/samples`, `#/designs`, and `#/studio` (live API-backed workspace). The guided demo is labeled frozen sample data; only the studio and saved designs use the running API.

### Deterministic demo

No server or network required:

```bash
uv run python scripts/demo.py --work-dir artifacts/demo --output artifacts/demo/demo.json
```

It exits `0` and writes `demo.json` with `"ok": true`. Verified cases:

| Prompt | Status | Result |
|---|---|---|
| Navy 2/2 twill scarf, 4×4 repeat, 20×160 cm, four-pick float limit | `ok` | Full pipeline; 14 artifacts |
| Wool throw, twill 2/2, 8×8, 140×200 cm | `ok` | Full pipeline; 14 artifacts |
| Linen apron, plain weave, 8×8, 60×80 cm | `ok` | Full pipeline; 14 artifacts |
| Cotton cushion, 8-end satin, 8×8, 45×45 cm | `ok` | Full pipeline; 14 artifacts |
| Placemat, 2/2 basket, 4×4, 30×45 cm | `ok` | Full pipeline; 14 artifacts |
| 2/2 twill scarf with horizontal stripes motif and fringe finish | `ok` | Creative layer + preview; 15 artifacts |
| `Waffle weave.` | `unsupported` | Structured unsupported item; no fabricated draft |
| `A twill.` | `clarify` | Asks which twill variant; no DSL/draft created |

The demo also checks artifact SHA-256 downloads, simulation commands/events, exports (`.weave`, ZIP, SVG, PNG, CSV; PDF returns `422 EXPORT_FORMAT_UNSUPPORTED`), ZIP manifest reproduction, and reload hash consistency.

### CLI and checks

Installed CLI entry points: `weave` (`compile`, `validate`, `print-ir`), `weave-draft`, and `weave-simulate`. See [`apps/api/README.md`](apps/api/README.md) for the REST/WebSocket endpoint list.

```bash
uv run python scripts/check_docs.py
uv run ruff check .
uv run mypy
uv run pytest -q
pnpm --dir apps/web build
pnpm --dir apps/web test
pnpm --dir apps/web test:e2e
```

`test:e2e` reuses or starts API/Vite on ports `8000`/`5173`. CI runs Playwright with `--grep-invert "NFR-PERF"` (5 smoke tests); the 2 NFR performance tests run locally.

## Research Context

The project is based on requirements source `WEAVE-SRS-001` (Version 1.0, 10 December 2026). No formal numbered hypotheses are defined; the work is organized around four questions:

- Can an informal brief become a typed, provenance-aware specification that records ambiguity and unsupported requests instead of silently guessing?
- Can a fabric-level specification be mapped exactly to a bounded dobby model and verified by reconstruction?
- Can a small language model be contained and evaluated under fixed gates, and does it improve on a deterministic baseline?
- Can every stage be hashed, reloaded, exported, and re-simulated to the same logical artifacts?

The current scope is the deterministic R1 pipeline. The P6 SLM/front-end experiment is closed as synthetic diagnostic only and **not selected**. Human-reviewed seeds (0 supplied; budget 300–600), human-authored held-out prompts (0 supplied; budget 150–300), A1 language acceptance, and DR-01–DR-10 domain review remain deferred; synthetic/assistant-authored diagnostics are not acceptance-eligible. The 3B fallback is paused at a synced step-200 checkpoint with no result.

## Evaluation and Results

### Verification snapshot (2026-12-25)

| Check | Result |
|---|---|
| Python (`uv run pytest -q`) | **951 passed** locally, 1 warning; CI: **950 passed, 1 skipped** (gitignored raw P6 dataset absent) |
| Static checks | Ruff clean; strict mypy clean (80 core files); docs checker clean |
| Frontend | Build passes (existing >500 kB chunk warning); **17 Vitest** passed; **7 Playwright** passed locally (**5** non-performance tests in CI) |
| CI | Python and frontend jobs pass on `main` |

### Deterministic performance

Reference environment: Windows 11, i5-11320H, 8 GB RAM, GTX 1650, Python 3.12.1; browser measurements in headless Chromium 161 with software WebGL (SwiftShader), not a physical GPU. Command: `uv run python scripts/benchmark.py --output <path>`.

| NFR | Workload | Target | Measured (median / p95 unless noted) |
|---|---|---|---|
| PERF-01 | Parse + semantic, 9,800-byte DSL | ≤ 500 ms | **6.21 ms / 8.62 ms** |
| PERF-02 | Pattern 64×64, twill / diamond | ≤ 1,000 ms | **10.23 / 26.05 ms**; **15.72 / 24.12 ms** |
| PERF-03 | Validation 256×256, worst invalid / valid | ≤ 2,000 ms | **1112.64 / 1275.68 ms**; **162.92 / 306.43 ms** |
| PERF-04 | Draft 256×256, auto `dobby-4` | ≤ 5,000 ms | **231.11 / 239.92 ms** |
| PERF-05 | 100-pick simulation, step / accelerated | functional + timing | **186.68 / 226.50 ms**; **188.28 / 243.50 ms**; matrices match |
| PERF-06 | Live 256×256 end-to-end; zoom / fit frames | responsive 2D | **18.735 s**; **47.7 ms / 54.3 ms** (post-revamp full suite, headless SwiftShader) |
| PERF-07 | 3D loom on-screen, headless SwiftShader | 30 FPS floor; 60 FPS target | **34.59 FPS** full suite (**39.51 FPS** isolated; software LOD); hardware-GPU 60 FPS target unprofiled |
| PERF-08 | Model inference latency | reported separately | **Not applicable** to selected deterministic path |

API smoke (in-process, SQLite): full synchronous design request 99.79 ms median / 121.61 ms p95; ZIP export + verification 58.95 / 65.65 ms.

### Language-model diagnostics

D-09 gates were unchanged: schema ≥ 95%, exact supported ≥ 85%, zero unsupported hallucinations, deterministic emitter validity 100%, clarification precision ≥ 80%, E2E ≥ 90%, and p95 latency ≤ 8 s (0.5B) / ≤ 15 s (1.5B). Datasets were synthetic or assistant-authored: `p6-synthetic-v9` (3,647), `p6-creative-v2` (17,355), and `p6-creative-independent-v1` (680).

- **Historical local 0.5B LoRA v10:** passed all D-09 gates on the 129-prompt assistant-authored independent set (schema 0.975, exact 0.9375, E2E 0.950, p95 5.700 s), but is diagnostic only.
- **Full 1.5B QLoRA:** validation 400 passed quality checks (schema 0.991, exact 0.9369, E2E 0.991) but failed `latency_p95` (39.137 s); independent 680 failed exact match (0.3882) and latency (61.875 s).
- **Gemini front-end and deterministic hybrid:** both failed D-09 gates on validation and independent sets (independent exact 0.5411, E2E 0.8487, clarification precision 0.4878, p95 58.48 / 56.269 s); hybrid accuracy matched Gemini on the independent set.
- **Outcome:** all runs had deterministic emitter validity 1.0 and zero unsupported structures accepted as supported. All results are synthetic/assistant-authored and **not acceptance evidence**; A1 is not claimed. Full tables and hashes are in [`docs/05-evaluation-and-testing.md`](docs/05-evaluation-and-testing.md).

### Reproducibility

`uv run python scripts/reproducibility_check.py --work-dir artifacts/repro` exits `0` with `"ok": true`. Offline recompilation reproduces the recorded IR, pattern, validation, draft, simulation, and final-matrix hashes; backup → fresh SQLite/artifact-store restore verified 14/14 artifacts and reproduced the same simulation and matrix hashes. Golden data is unchanged through P9; frozen versions are listed in [`docs/08-release-and-demo.md`](docs/08-release-and-demo.md).

## Limitations and Future Work

**Current limitations**

- Single-user local/trusted deployment: no authentication, authorization, or TLS; single API worker with in-memory sessions and rate limits.
- SQLite + filesystem store are the executed configuration; PostgreSQL/Docker runtime, Linux/macOS workstation installs, and clean-machine installs are unverified.
- A1 language acceptance, human data, and DR-01–DR-10 textile domain review are deferred; formulas and golden data remain provisional.
- Frozen R1 scope excludes rib, broken twill, arbitrary satin moves, multi-layer/Jacquard, machine files, interactive matrix/draft editing, the correction engine, and PDF export (`422`).
- The simulator is a software dobby model, not a physical-loom or yarn-mechanics simulation; fault injection is an internal test hook.
- Frontend build has a >500 kB chunk warning; browser performance has no physical-GPU profile; full frontend dependency/license and CSP/XSS review remains a follow-up.

**Planned or deferred**

- Resume human-reviewed seeds (300–600), held-out prompts (150–300), and DR-01–DR-10 review; update provisional formulas/goldens through recorded decisions.
- If model work reopens, keep the containment, dataset, and D-09 guardrails; 3B training requires an owner decision.
- Verify PostgreSQL/Docker and clean-machine installs; add shared session/rate-limit storage and authentication/TLS before public exposure.
- Add interactive editing, a separately designed correction engine, more structures/exports, and hardware-GPU profiling.

## Contributing

No separate `CONTRIBUTING.md` exists. Contributions should follow the documented engineering rules:

- Run docs, Ruff, mypy, pytest, frontend build/Vitest, and relevant Playwright checks before opening a pull request.
- Changes to D-01–D-22, D-09 thresholds, canonical serialization/grammar/IR major versions, or golden outputs require a documented decision and review; never regenerate goldens to hide failures.
- Distinguish implemented behavior from deferred/experimental work; synthetic diagnostics are never acceptance evidence.
- Never commit secrets, keys, raw/human data, model weights/adapters, checkpoints, or generated artifacts.

CI runs on pushes and pull requests. See [`docs/03-implementation-review.md`](docs/03-implementation-review.md) and [`docs/07-security-and-privacy.md`](docs/07-security-and-privacy.md) for change control and security rules.

## License and Citation

MIT License — see [`LICENSE`](LICENSE). Copyright (c) 2026 Aditya Wagh.

No formal publication or BibTeX citation exists yet. Reference the repository directly: `https://github.com/AdityaWagh19/Weave` (version `0.1.0`; P9 baseline tag `v0.1.0-rc1`).
