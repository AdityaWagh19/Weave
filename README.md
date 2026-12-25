# WEAVE

![WEAVE banner: a cream loom and yarn ball beside the word WEAVE on a blue background](readme.png)

**A deterministic design and simulation system for shaft-based dobby weaving.**

WEAVE turns a short weaving brief — within a documented vocabulary — or a typed WEAVE program into a reproducible, inspectable pipeline: a design specification with provenance, a declarative WEAVE language program, a canonical intermediate representation (IR), an interlacement matrix, validation reports, a dobby draft, a simulated loom run, a preview, and exports.

> **Status:** local `0.1.0` release candidate; the original release baseline is tagged `v0.1.0-rc1`. The current `main` branch includes later workspace and documentation updates. This is not a public or production deployment.

## What is WEAVE?

Weaving design bridges informal intent and precise loom mechanics. A brief such as *"a navy 2/2 twill scarf with a four-pick float limit"* leaves choices implicit, while a dobby loom needs a threading, tie-up or lift plan, treadling, and a fabric that satisfies every float and symmetry constraint. A matrix can look plausible yet be unrealizable on the available shafts, or fail at a repeat boundary.

WEAVE makes each interpretation explicit. It records where each value came from, asks for clarification or flags unsupported requests instead of guessing, and uses deterministic stages to validate the design or return a structured failure. Every accepted artifact is immutable, linked by SHA-256 hashes, and reproducible.

The key idea is **model containment**. Language interpretation is separated from correctness: model output, if used, is untrusted data with no tools, filesystem, database, or simulator access. The current release uses a deterministic, bounded-vocabulary baseline extractor and DSL emitter; no model, GPU, or hosted inference is needed at request time.

### Weaving terms used here

| Term | Meaning |
|---|---|
| Warp / weft | Lengthwise yarns held under tension / the crosswise yarn inserted on each pick. |
| End / pick | One warp yarn / one weft insertion. |
| Shaft / dobby | A shaft raises a group of warp ends together; a dobby loom controls groups of shafts, not individual ends. |
| Draft | The loom-control plan: which ends go on which shafts, which shafts raise, and optional tie-up/treadling. |
| Float | Consecutive crossings where a yarn stays on the same face of the cloth. |
| Repeat | The repeating unit of a structure; a design may expand it to a larger region. |

## Quick start

Prerequisites: Python 3.12 with `uv`; Node 22 with `pnpm 10`; Chromium via Playwright for browser tests.

```bash
git clone https://github.com/AdityaWagh19/Weave.git
cd Weave

uv sync --all-groups
pnpm --dir apps/web install --frozen-lockfile
pnpm --dir apps/web exec playwright install chromium  # add --with-deps on Linux
```

### Try the deterministic demo

No server, API key, model, or network is required:

```bash
uv run python scripts/demo.py --work-dir artifacts/demo --output artifacts/demo/demo.json
```

The script exits `0` and writes a `weave-demo-v1` report with `"ok": true`. It runs six successful designs (including a creative scarf), rejects `Waffle weave.` as `unsupported`, and asks for clarification on `A twill.` without creating a draft.

### Run the workspace

Start the API in one terminal. Defaults use SQLite under `artifacts/weave.db` and an artifact store under `artifacts/store`:

```bash
uv run python -m uvicorn weave_api.main:app --host 127.0.0.1 --port 8000
```

Start the web app in a second terminal:

```bash
pnpm --dir apps/web dev
```

Open `http://127.0.0.1:5173`. Routes: `#/` (landing and demo walkthrough), `#/about`, `#/demo` (guided frozen demo), `#/demo/:key` (sample workspace), `#/samples`, `#/designs` (saved designs), and `#/studio` (live API-backed workspace). The guided demo uses bundled frozen sample data and is labeled as such; only the studio and saved designs use the running API. Keep the API on localhost: no authentication is implemented.

Optional settings include `WEAVE_DATABASE_URL`, `WEAVE_ARTIFACT_ROOT`, `WEAVE_API_HOST`, `WEAVE_API_PORT`, and `WEAVE_CORS_ORIGINS`. See the [operations guide](docs/06-operations-and-reproducibility.md) for the full configuration and troubleshooting details.

## Example workflow

Using the verified demo prompt *"A navy 2/2 twill scarf with a 4x4 repeat, 20 cm wide and 160 cm long, and a four-pick float limit."*:

1. The brief is interpreted into a typed design specification: 2/2 twill, a 4×4 repeat, 20×160 cm, and a four-pick float limit, with the source of each choice recorded.
2. The design is emitted as WEAVE DSL, compiled to canonical IR, generated as a 4×4 interlacement matrix, validated, drafted to four shafts and four treadles, simulated, and turned into a preview.
3. The run completes with status `ok` and 14 immutable artifacts. The simulated fabric matrix matches the draft expectation. Exports include `.weave`, a ZIP bundle with manifest, SVG, PNG, and CSV; PDF is not supported and returns `422`.

![Live WEAVE studio showing a 4x4 twill interlacement matrix, repeat controls, validation status, and a cloth preview](docs/assets/studio-workspace.png)

The workspace also exposes draft panels (threading, tie-up, treadling, lift plan), validation findings with matrix coordinates, artifact/export inspection, a 3D clay loom with a non-WebGL fallback, and animation that follows authoritative simulation events over WebSocket.

## Key capabilities

- **Explicit interpretation:** provenance, clarification questions, and structured unsupported items instead of silent assumptions.
- **Deterministic language and artifacts:** WEAVE DSL v1.0, typed parser/semantic checks, canonical IR, and SHA-256-linked immutable artifacts.
- **Pattern generation and validation:** plain, 2/2 basket, twill 2/2, 2/1 and 3/1, satin/sateen 5-end move 2 and 8-end move 3, diamond, and herringbone; checks for matrix shape, floats, repeat tiling, symmetry, conflicts, draft/loom capability, and simulation consistency.
- **Exact drafting and simulation:** identical warp columns are grouped into shafts exactly under the current model, with heddle splitting, direct lift plans or tie-up/treadling, and capability errors when a loom cannot realize the design. The simulator runs a six-operation pick cycle with atomic pick commit, snapshots, replay, and final matrix comparison.
- **Creative layer:** optional motifs, panels, colourways, and construction metadata; structured capability limitations instead of silent clipping; a deterministic preview and SVG; a separate design-session workflow.
- **API, persistence, and exports:** FastAPI REST and WebSocket service, SQLite fallback or PostgreSQL-compatible schema, content-addressed artifact storage, exports, backup/restore, and integrity checks.
- **Web workspace:** benchmarked 2D matrix rendering, draft and validation panels, frozen guided demo, 3D loom with fallback, and responsive layouts.
- **Reproducibility and evaluation:** golden, property, security, API, and browser tests; offline reproduction and backup/restore scripts; offline ML dataset and evaluation tooling.

## How it works

```mermaid
flowchart TD
    User["Designer / reviewer"] --> Web["Web app<br/>apps/web<br/>React, Canvas 2D, Three.js"]
    Web -->|"REST /api/v1 + WebSocket"| API["API service<br/>apps/api<br/>FastAPI"]
    API -->|"orchestrates"| Core["Deterministic pipeline<br/>packages/*<br/>specification, DSL/IR, patterns, validation, drafts, simulator, creative"]
    Core -->|"validated artifacts"| API
    API -->|"persists and verifies"| Store[("Metadata DB +<br/>content-addressed artifact store")]
    API -->|"serves"| Exports["Exports<br/>.weave, ZIP, SVG, PNG, CSV"]

    subgraph OFFLINE["Offline ML and evaluation - not part of the running app"]
        Offline["Dataset generation<br/>LoRA/QLoRA training<br/>Evaluation harness"]
    end
```

**Diagram explanation:** the browser is a client of the API and never computes authoritative validation or simulation state. The API orchestrates the pure-Python pipeline packages and is the only layer that persists data: it stores metadata in the database and artifact bytes in a hash-verified store. Exports are served through the API. The offline ML and evaluation tools are separate from the running application and do not participate in requests.

| Component | Responsibility |
|---|---|
| `apps/web` | Browser workspace and pages. Displays API artifacts and labeled frozen sample fixtures; includes 2D matrix, draft/validation panels, simulation controls, 3D loom with fallback, and exports. |
| `apps/api` | `/api/v1` routes, WebSocket events, orchestration, input bounds, rate limits, simulation session manager, exports, and backup/restore. |
| `packages/*` | Pure-Python deterministic core: language extraction, DSL/compiler, pattern registry, validation, drafting, simulator, and creative layer. No API, database, frontend, or ML imports. |
| Persistence | SQLAlchemy metadata DB (SQLite local fallback; PostgreSQL-compatible schema and migration) plus a content-addressed filesystem artifact store. |
| `ml/*` | Offline synthetic dataset generation, LoRA/QLoRA training configuration, and evaluation harness. |

## Technical highlights

- **Language and containment:** the deterministic baseline extractor works over the documented vocabulary, records field provenance, emits clarifications/unsupported items, and is bounded in input size, timeout, repair attempts, concurrency, and provider retries. Model-authored DSL is disabled by default and would still pass through normal parser and semantic gates.
- **DSL, IR, and artifacts:** the WEAVE DSL uses a frozen Lark grammar that parses without conflicts, produces a typed AST with source spans, and reports lexical, syntax, and semantic diagnostics. The canonical IR holds the requested specification; the generated matrix is a separate immutable artifact. Canonical JSON excludes timestamps and volatile fields, and each stage links by SHA-256.
- **Validation and drafting:** deterministic rules report findings with expected/actual values and bounded coordinates. Drafting groups identical column signatures into shafts, applies heddle splits, builds canonical lift plans and optional tie-ups/treadlings, and requires exact reconstruction of the source matrix; unrealizable designs return capability errors rather than lossy drafts.
- **Simulation and synchronization:** each pick runs six ordered operations with `BEAT_UP` as the atomic commit point. Faults preserve committed rows and never leave partial picks. Snapshots, bounded fast-forward, deterministic replay, and final matrix comparison are implemented; the browser ignores duplicate/stale events and reconnects using event sequence numbers.
- **Creative handling:** optional motifs, panels, colourways, and construction metadata are lowered deterministically; clipping, out-of-bounds panels, repeat expansion, and downstream failures become structured capability limitations. The preview renderer and creative session state machine are separate from the loom simulator.
- **Security and reproducibility:** DSL input is parsed, never executed; API errors use a structured envelope without stack traces; logs use correlation IDs and omit prompts/bodies; the artifact store verifies SHA-256 on read; input and matrix/event sizes are bounded.

## Technology stack and layout

| Area | Technologies |
|---|---|
| Core and API | Python 3.12, Lark, FastAPI, Pydantic v2, Uvicorn, WebSockets, SQLAlchemy 2, Alembic, psycopg; pure-Python deterministic core with no NumPy or ML dependency |
| Storage | SQLite fallback and content-addressed filesystem store; PostgreSQL-compatible schema and migration (PostgreSQL/Docker runtime not verified locally) |
| Frontend | React 19, TypeScript 5.7, Vite 6, Canvas 2D, Three.js, React Three Fiber/Drei, Radix UI, Lucide, GSAP/ScrollTrigger, Motion, Lenis, local Geist fonts |
| Testing and quality | pytest, Hypothesis, Vitest, Testing Library, Playwright, Ruff, strict mypy, docs checker |
| Offline ML | PyTorch, Transformers, PEFT (LoRA/QLoRA), bitsandbytes, Datasets (`ml/requirements-spike.txt`) |
| CI | GitHub Actions on Ubuntu: docs check, Ruff, mypy, Python tests; frontend build, Vitest, and non-performance Playwright tests |

```text
WEAVE/
├── apps/
│   ├── api/              FastAPI service, WebSocket, persistence, exports, Alembic migration
│   └── web/              React + TypeScript + Vite workspace, Playwright E2E
├── packages/
│   ├── domain/           Types, units, matrix/repeat helpers, canonical JSON/hashing
│   ├── dsl/              Grammar, parser/AST, semantic analysis
│   ├── compiler/         Canonical IR builder and compiler CLI
│   ├── patterns/         Structure registry, transforms, matrix artifacts
│   ├── validation/       Pattern, draft/loom, and simulation rules
│   ├── drafts/           Threading, profiles, lift plans, reconstruction
│   ├── simulator/        Pick state machine, events, snapshots, replay
│   ├── language/         Design specification, baseline extractor, gateway, emitter
│   └── design/           Creative lowering, preview, design session
├── ml/                   Data generation, training, evaluation, inference, spike
├── scripts/              demo.py, benchmark.py, reproducibility_check.py, check_docs.py
├── tests/                Unit, golden, property, API, security, training suites
├── docs/                 Canonical documentation 01-08 and assets
├── .github/workflows/    CI for Python and frontend
├── pyproject.toml        Python workspace and tool configuration
├── docker-compose.yml    Optional local Postgres/API/web topology (not executed locally)
└── LICENSE               MIT
```

`artifacts/`, `datasets/raw/`, adapters, checkpoints, and local ML outputs are gitignored.

## Evaluation and verification

Snapshot from 25 December 2026; Python and frontend counts are reported separately.

| Check | Result |
|---|---|
| Python suite | **951 passed** locally, 1 warning; CI on Ubuntu: **950 passed, 1 skipped** because a gitignored raw ML dataset is absent |
| Static checks | Ruff clean; strict mypy clean across 80 core source files; documentation check clean |
| Frontend | Build passes (existing warning about chunks >500 kB); **17 Vitest** tests pass; **7 Playwright** tests pass locally, **5** functional tests in CI |
| CI | Python and frontend jobs pass on `main` at this snapshot |
| Reproducibility | Offline recompilation reproduces the recorded IR, pattern, validation, draft, simulation, and final-matrix hashes; backup restore verified 14/14 artifacts and reproduced the same simulation and matrix hashes |

**Selected measurements** on the reference Windows laptop (Python 3.12.1, 8 GB RAM, GTX 1650; deterministic workloads use CPU only):

- Parse + semantic validation of a 9,800-byte DSL program: 6.21 ms median / 8.62 ms p95.
- Pattern generation at 64×64: up to 26.05 ms p95; 256×256 validation: 1.28 s p95 in the worst invalid case; 256×256 draft: 0.24 s p95; 100-pick simulation: under 0.25 s with matching final matrices.
- Browser checks used headless Chromium with software WebGL, not a physical GPU: a live 256×256 run took 18.7 s; 2D zoom/fit frames took 48/54 ms; the on-screen 3D loom sustained 34.6 FPS with reduced-detail software rendering (above the 30 FPS floor, below the unprofiled 60 FPS hardware-GPU target).

**Offline language-model diagnostics:** language-model experiments are diagnostic only and are not part of the running app. On synthetic and assistant-authored datasets, a historical 0.5B adapter passed all fixed acceptance gates only on a 129-prompt assistant-authored diagnostic set — not human evidence. Later full 1.5B, Gemini front-end, and hybrid runs missed one or more gates (for example, full 1.5B validation had schema 0.991, exact 0.9369, E2E 0.991, but p95 latency 39.1 s; its independent exact match was 0.3882). No model was selected. All such results are diagnostic; human-reviewed data remains at 0, human acceptance and textile domain review are deferred, and 3B training was paused at step 200. Full tables are in [Evaluation and testing](docs/05-evaluation-and-testing.md).

Run the reproducibility check with:

```bash
uv run python scripts/reproducibility_check.py --work-dir artifacts/repro
```

## Research context and scope

WEAVE explores whether a deterministic, contained pipeline can turn underspecified weaving briefs into verifiable loom programs while keeping language models out of the correctness path. It also tests how far small instruction-tuned models can go under fixed acceptance gates, without letting model output bypass validation or capability checks.

The current release implements the deterministic path. Offline language-model experiments are closed as diagnostics and were not selected for the application. Human evaluation and textile domain review remain future work; structure formulas and golden data are provisional until that review resumes.

## Limitations and future work

**Current limitations**

- Single-user local/trusted deployment: no authentication, authorization, or TLS; one API worker with in-memory sessions and rate limits. Do not expose it to an untrusted network.
- SQLite and the filesystem artifact store are the tested configuration. Automated checks run on Ubuntu CI and manual verification used Windows 11; PostgreSQL/Docker runtime, macOS manual setup, and clean-machine installs were not verified.
- Human language acceptance, human-authored held-out evaluation, and textile domain review are deferred; formulas and golden data remain provisional.
- The supported scope excludes rib, broken twill, arbitrary satin moves, multi-layer/Jacquard, loom machine files, interactive matrix/draft editing, automatic correction, and PDF export (`422`).
- The simulator models dobby mechanics, not physically accurate yarn or loom behavior; fault injection is an internal test hook.
- The frontend build has a chunk-size warning; browser performance has no physical-GPU profile; full frontend dependency/license and security review remains a follow-up.

**Planned or deferred**

- Resume human-reviewed seeds (target 300–600), human-authored held-out prompts (target 150–300), and textile domain review; update provisional formulas/goldens through recorded decisions.
- If model work reopens, continue under the existing containment, dataset, and acceptance-gate rules; larger-model training requires an explicit decision.
- Verify PostgreSQL/Docker and clean-machine installs; add shared session/rate-limit storage and authentication/TLS before public exposure.
- Add interactive editing, a separately designed correction engine, additional structures/exports, and physical-GPU profiling.

## Contributing and further reading

There is no separate `CONTRIBUTING.md`. Contributions should follow the documented engineering rules:

- Run the checks below before proposing a change.
- Changes to documented decisions, acceptance thresholds, canonical serialization/grammar/IR major versions, or golden outputs require documented review; never regenerate goldens to hide failures.
- Distinguish implemented behavior from deferred or experimental work; synthetic/assistant-authored diagnostics are not human acceptance evidence.
- Never commit secrets, keys, raw or human data, model weights/adapters, checkpoints, or generated artifacts.

```bash
uv run python scripts/check_docs.py
uv run ruff check .
uv run mypy
uv run pytest -q
pnpm --dir apps/web build
pnpm --dir apps/web test
pnpm --dir apps/web test:e2e
```

`test:e2e` reuses or starts API and Vite on ports `8000` and `5173`. CI excludes the two performance browser tests; they run locally.

**Documentation and component notes**

- [Project overview and scope](docs/01-project-overview.md)
- [Architecture and domain model](docs/02-architecture.md)
- [Implementation review and decision register](docs/03-implementation-review.md)
- [Language, compiler, validation, and drafting](docs/04-language-and-compiler.md)
- [Evaluation, testing, and benchmarks](docs/05-evaluation-and-testing.md)
- [Operations and reproducibility](docs/06-operations-and-reproducibility.md)
- [Security and privacy](docs/07-security-and-privacy.md)
- [Release and demo guide](docs/08-release-and-demo.md)
- [API notes](apps/api/README.md), [web workspace notes](apps/web/README.md), and [ML notes](ml/README.md)

Pre-consolidation documents are preserved in git tag `v0.1.0-rc1`. CI runs on pushes and pull requests.

## License and citation

MIT License — see [the license file](LICENSE). Copyright (c) 2026 Aditya Wagh.

No formal publication or BibTeX citation exists yet. Reference the repository directly: `https://github.com/AdityaWagh19/Weave` (version `0.1.0`; original release baseline tag `v0.1.0-rc1`).
