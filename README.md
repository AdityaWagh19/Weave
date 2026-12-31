# WEAVE

![WEAVE banner: a cream loom and yarn ball beside the word WEAVE on a blue background](docs/assets/weave-banner.png)

**A deterministic design and simulation research system for shaft-based dobby weaving.**

Research area: design automation, formal validation, and reproducible fabrication workflows for textile structures. Author: Aditya Wagh. Repository: [AdityaWagh19/Weave](https://github.com/AdityaWagh19/Weave). Current release: local research prototype `0.1.0`, not a public or production deployment.

## Abstract

Weaving links informal design intent to a mechanical loom program, but a plausible pattern can violate float limits, repeat continuity, or available shafts and treadles. WEAVE studies whether that translation can be explicit, deterministic, and reproducible. It turns a bounded-vocabulary brief or typed DSL program into a design specification with provenance, canonical intermediate representation, interlacement matrix, validation evidence, exact dobby draft, simulated run, and exports. Language interpretation is separated from correctness: optional model output is untrusted data, and deterministic checks gate every stage. Artifacts are immutable and linked by SHA-256 hashes. This release implements the deterministic path and a local workspace; offline language-model experiments are diagnostic only, and no model is used at request time.

## Key contributions

- **Deterministic pipeline:** brief or DSL to specification, IR, matrix, validation, draft, simulation, and exports.
- **Explicit uncertainty and provenance:** assumptions, clarifications, unsupported requests, and capability limits are recorded, not guessed or simplified.
- **Exact drafting with capability checks:** identical warp columns group into shafts; a draft must reconstruct the matrix exactly.
- **Reproducible artifacts and workspace:** SHA-256-linked immutable artifacts, content-addressed storage, verified reads, backup and restore, and a browser workspace.

Authoritative: the deterministic pipeline and workspace. Diagnostic only: offline model experiments. Deferred: human evaluation, domain review, interactive editing, automatic correction, and additional structures.

## System architecture

```mermaid
flowchart TD
    User["Designer or reviewer"] --> Web["Web workspace<br/>apps/web"]
    Web -->|"REST /api/v1 + WebSocket"| API["API and orchestration<br/>apps/api"]
    API --> Core["Deterministic core<br/>packages/*"]
    Core -->|"immutable artifacts"| API
    API --> Store[("SQLite metadata +<br/>SHA-256 artifact store")]
    API --> Exports["Exports<br/>.weave, ZIP, SVG, PNG, CSV"]
    subgraph Offline["Offline experiments, not imported at runtime"]
        ML["Synthetic datasets, LoRA and QLoRA training, evaluation reports"]
    end
```

**Diagram explanation:** the browser controls API-backed state but never owns authoritative validation or simulation results. The API orchestrates the pure-Python core and is the only persistence boundary. Artifacts are stored by hash and verified on read. Offline dataset, training, and evaluation tools are not imported by the running app.

| Component | Responsibility |
|---|---|
| `apps/web` | Matrix, draft and validation panels, artifact inspectors, 3D loom with fallback, simulation controls, exports, frozen samples. |
| `apps/api` | REST and WebSocket interface, orchestration, bounds, simulation sessions, persistence, exports, backup and restore. |
| `packages/*` | Pure-Python language gateway, DSL and compiler, patterns, validation, drafts, simulator, creative layer. |
| Storage and `ml/*` | Content-addressed filesystem store; offline synthetic data, LoRA and QLoRA configuration, evaluation harness, reports. |

## Methodology

### Problem and weaving terms

A dobby loom controls groups of warp ends with shafts, so a design must satisfy both cloth structure and mechanical loom limits. Working definitions are provisional until textile domain review resumes.

| Term | Meaning in WEAVE |
|---|---|
| Warp and weft | Lengthwise yarns and the crosswise yarn inserted on each pick. |
| End and pick | One warp yarn and one weft insertion. |
| Shaft and dobby | A shaft raises a group of ends; a dobby controls shaft groups, not individual ends. |
| Draft | Threading, tie-up, treadling, and lift plan for the loom. |
| Float | Consecutive crossings where a yarn stays on one face. |
| Repeat and matrix | Repeating tile; matrix rows are picks, columns ends, and `1` is warp over weft. |

### Pipeline, containment, and evaluation

1. **Interpret:** deterministic bounded-vocabulary extractor or typed DSL yields `DesignSpec` with provenance, assumptions, clarifications, or unsupported items.
2. **Compile:** deterministic DSL emission, frozen Lark grammar, semantic checks, and canonical immutable IR.
3. **Generate and validate:** plain, basket, selected twills, 5/8-end satin or sateen, diamond, herringbone; rules check shape, repeats, boundary floats, symmetry, conflicts, loom fit, simulation.
4. **Draft:** identical column signatures group into shafts with optional heddle splits; exact matrix reconstruction is required or a capability error returns no draft.
5. **Simulate:** six ordered operations per pick with atomic beat-up commit, snapshots, bounded fast-forward, replay, final matrix check.
6. **Persist:** immutable SHA-256-linked artifacts without timestamps in identity, stored by content hash and served through API and workspace.

Model output is untrusted input with no tools or data access and must pass schema, grammar, semantic, structural, and capability checks. The running release uses only the deterministic path, requiring no model, GPU, or hosted inference. Evaluation combines unit, integration, end-to-end, golden, property, metamorphic, negative, security, performance, browser, and diagnostic tests against golden hashes and fixed budgets; synthetic and assistant-authored prompts are never human acceptance evidence.

## Experimental setup

| Evidence | Workload or data | Baseline or threshold | Environment |
|---|---|---|---|
| Deterministic checks | Repository suites and static checks | All pass; goldens unchanged | Windows 11 reference laptop, Python 3.12.1; Ubuntu CI, Python 3.12 |
| Reproducibility | Fixed 2/2 twill scarf brief, 14 artifacts | Exact recorded hashes; 14/14 valid | Reference laptop, SQLite and filesystem store, frozen versions |
| Performance | Core workloads; browser 256×256 path; 3D scene | Median/p95 budgets; zoom/fit <250 ms; 3D at least 30 FPS floor, 60 target | Reference laptop (i5-11320H, 8 GB RAM, GTX 1650 unused, CPU only); headless Chromium 161, software WebGL |
| Offline language diagnostics | Synthetic creative corpus; assistant-authored independent set | Schema >=95%, supported exact >=85%, compile >=90%, zero unsupported accepted, p95 <=8 s (0.5B) or <=15 s (1.5B) | Qwen2.5-Instruct LoRA/QLoRA on GTX 1650 or Colab T4; no human data |

## Results and evaluation

All results are reproduced local or CI evidence or committed script output; none are peer-reviewed or published, and no published external baselines are used.

### Correctness and reproducibility

| Check | Workload, dataset, baseline | Result (metric) | Context |
|---|---|---|---|
| Python tests | Core, API, golden, security, training suites; all pass | 955 passed local (1 warning); CI skips 1 ignored raw-dataset test when unavailable | Windows 11, Python 3.12.1; Ubuntu CI, Python 3.12 |
| Static and frontend | Ruff, mypy, docs; build, Vitest, Playwright; all pass | Ruff, mypy (80 files), docs clean; build passes (chunk warning); 46 Vitest; 19 functional Playwright local (smoke + audit; 2 perf separately) | Local Windows and Ubuntu CI |
| Reproducibility | Fixed twill scarf brief, 14 artifacts; exact hashes and 14/14 valid | All stage hashes reproduced; restore verified 14/14 and same simulation and matrix hashes | Reference laptop, frozen versions |

### Selected performance measurements

Reference laptop: Windows 11, Intel Core i5-11320H, 8 GB RAM, GTX 1650 unused, Python 3.12.1, pure Python on CPU. Browser runs used headless Chromium 161 at 1280×900 with SwiftShader software WebGL; no physical-GPU profile was run.

| Workload | Metric | Budget or baseline | Result | Context |
|---|---|---|---|---|
| Parse and semantic validation, 9,800-byte DSL | Median/p95 | 500 ms | 6.21/8.62 ms | Reference laptop, 25 samples |
| 64×64 twill pattern generation | p95 | 1,000 ms | 26.05 ms | Reference laptop, 10 samples |
| 256×256 worst invalid validation and four-shaft draft | Median/p95 | 2,000 ms validation, 5,000 ms draft | 1,112.64/1,275.68 ms; 231.11/239.92 ms | Reference laptop, 7 samples each |
| 100-pick accelerated simulation | Median/p95, matrix | Matrix equality | 188.28/243.50 ms, matching | Reference laptop, 5 samples |
| Live 256×256 browser path and 3D loom | Time, zoom, fit, FPS | Zoom/fit <250 ms; 3D at least 30 FPS floor, 60 target | 18.735 s; 47.7/54.3 ms; 34.59/39.51 FPS full/isolated | Headless Chromium, SwiftShader; hardware-GPU target unprofiled |

### Offline language-model diagnostics

Offline model runs are diagnostic only. On a 129-prompt assistant-authored set with no human records, a historical 0.5B LoRA adapter met fixed thresholds with schema 0.975, exact 0.9375, compile 0.950, zero unsupported accepted, and p95 5.700 s; it was not selected. A full 1.5B QLoRA run on a 400-case synthetic creative validation sample had schema 0.991 and exact 0.9369, but p95 39.137 s exceeded the 15 s limit; on the 680-prompt assistant independent set, exact was 0.3882 and p95 61.875 s. Gemini and hybrid variants also missed gates. Human evidence remains 0 of target reviewed seeds (300 to 600) and held-out prompts (150 to 300); no model was selected. Full tables: [Evaluation and testing](docs/05-evaluation-and-testing.md).

## Installation and environment

Prerequisites: Python 3.12 with `uv`, Node 22 with `pnpm 10`, and Chromium for Playwright tests. Start the API and workspace in separate terminals. Defaults: SQLite `artifacts/weave.db`, artifact store `artifacts/store`. This local-only release binds to localhost with no authentication, authorization, or TLS.

```bash
git clone https://github.com/AdityaWagh19/Weave.git
cd Weave
uv sync --all-groups
pnpm --dir apps/web install --frozen-lockfile
pnpm --dir apps/web exec playwright install chromium
# terminal 1: API
uv run python -m uvicorn weave_api.main:app --host 127.0.0.1 --port 8000
# terminal 2: web workspace, then open http://127.0.0.1:5173
pnpm --dir apps/web dev
```

## Dataset preparation

Runtime and deterministic tests need no external dataset; golden fixtures live in `tests/golden/`. Raw ML data and outputs are gitignored. This generator creates a synthetic creative corpus and assistant-authored diagnostic set; manifests are committed under `ml/data_generation/manifests/`, and no human dataset is included. Validation and human-data rules: [ML notes](ml/README.md), [human data workflow](ml/data_generation/HUMAN_DATA.md).

```bash
uv run python ml/data_generation/generate_creative_v2.py
```

## Reproducing experiments

```bash
uv run python scripts/check_docs.py
uv run ruff check .
uv run mypy
uv run pytest -q
uv run python scripts/demo.py --work-dir artifacts/demo --output artifacts/demo/demo.json
uv run python scripts/reproducibility_check.py --work-dir artifacts/repro
uv run python scripts/benchmark.py --output artifacts/benchmark.json
pnpm --dir apps/web build
pnpm --dir apps/web test
pnpm --dir apps/web test:e2e
uv run python ml/evaluation/evaluate.py --adapter baseline \
  --dataset datasets/raw/p6-creative-v2/validation.jsonl \
  --output artifacts/baseline-creative-v2-validation.json
```

Outputs stay in gitignored `artifacts/`. Browser tests start or reuse ports 8000 and 5173; local model runs need the [ML environment](ml/README.md). See [Operations and reproducibility](docs/06-operations-and-reproducibility.md) for configuration and recovery.

## Repository structure

```text
WEAVE/
├── apps/       api (FastAPI, persistence, exports); web (React, 2D/3D, tests)
├── packages/   Pure-Python domain, DSL, compiler, patterns, validation, drafts, simulator, language, design
├── ml/         Offline synthetic data, training, evaluation, reports
├── scripts/    Demo, benchmark, reproducibility, documentation checks
├── tests/      Unit, golden, property, API, security, training tests
├── docs/       Architecture, language, evaluation, operations, security, release, assets
├── plans/      Implementation roadmap and archived phase notes
└── pyproject.toml and LICENSE
```

## Research artifacts, checkpoints, and further reading

No model weights, adapters, or checkpoints are distributed. Raw datasets, adapters, and training outputs are gitignored and local. Committed research records live under `ml/data_generation/manifests/`, `ml/training/configs/`, `ml/training/results/`, and `ml/evaluation/results/`. Runtime artifacts are stored by SHA-256 digest locally and linked from the metadata database; neither is committed.

See the [project overview](docs/01-project-overview.md), [architecture and domain model](docs/02-architecture.md), [implementation review](docs/03-implementation-review.md), [language and compiler](docs/04-language-and-compiler.md), [evaluation and testing](docs/05-evaluation-and-testing.md), [operations and reproducibility](docs/06-operations-and-reproducibility.md), [security and privacy](docs/07-security-and-privacy.md), [release and demo guide](docs/08-release-and-demo.md), [API notes](apps/api/README.md), [web workspace notes](apps/web/README.md), and [ML notes](ml/README.md).

## Limitations and future work

- **Deployment:** single-user local or trusted-network only; no authentication, authorization, or TLS; one API worker; in-memory sessions and rate limits.
- **Untested paths:** SQLite and filesystem storage are tested; PostgreSQL runtime, Docker Compose, macOS setup, multi-worker operation, and clean-machine installs were not executed.
- **Scope:** finite registry; rib, broken twill, arbitrary satin moves, other twill ratios, multi-layer/Jacquard structures, loom machine files, interactive editing, automatic correction, and PDF export are excluded or deferred.
- **Simulation:** dobby mechanics only, not physical yarn, tension, or loom behavior; fault injection is an internal test hook.
- **Evidence:** formulas and goldens are provisional; human acceptance, held-out human evaluation, and domain review are deferred; synthetic and assistant-authored diagnostics are not acceptance evidence.
- **Frontend:** chunk-size warning, no physical-GPU profile, and pending dependency, license, CSP, and XSS review.

Future work: human-reviewed data and domain review; PostgreSQL, Docker, and clean-machine verification; authentication and shared session storage; interactive editing and a separate correction engine; broader structures and exports; physical-GPU profiling.

## Citation and license

No paper, preprint, DOI, or formal BibTeX entry exists yet. Provisional citation: Wagh, Aditya. *WEAVE: A deterministic design and simulation research system for shaft-based dobby weaving*. Version 0.1.0, 2026. [https://github.com/AdityaWagh19/Weave](https://github.com/AdityaWagh19/Weave).

No external funding or institutional acknowledgements are recorded. The repository is licensed under the [MIT License](LICENSE), copyright (c) 2026 Aditya Wagh. Raw datasets, adapters, and checkpoints are not distributed.
