# WEAVE

**Deterministic design, validation, and loom simulation for shaft-based dobby weaving.**

WEAVE is a local-first research system that turns a natural-language weaving brief — or a short, typed WEAVE program — into an inspectable, reproducible chain of artifacts: a provenance-aware DesignSpec, WEAVE DSL, canonical IR, interlacement matrix, validation report, dobby draft, simulated loom run, preview, and exports.

> **Status:** local R1 release candidate `0.1.0`, with the original P9 baseline tagged `v0.1.0-rc1`. The current `main` branch includes the post-candidate frontend revamp, simplified studio, documentation consolidation, and CI fixes. This is not a public or production deployment; the trust boundary is single-user local/trusted-network use.

## Introduction

Weaving design sits between informal intent and precise loom machinery. A brief such as *"a navy 2/2 twill scarf with a four-pick float limit"* leaves many details implicit, while a dobby loom needs a repeatable structure, a threading, a tie-up or lift plan, a treadling sequence, and a fabric that satisfies every float and symmetry constraint. A matrix can look plausible on screen yet be impossible to realize on a given number of shafts, or fail at a repeat boundary that is easy to overlook.

WEAVE addresses that gap by making every interpretation and transformation explicit. A request produces a typed DesignSpec with field-level provenance, clarifications, and unsupported-capability records rather than silently guessing. A deterministic compiler, pattern engine, validator, draft compiler, and discrete-event simulator then either produce validated, hash-linked artifacts or a structured failure. Every accepted stage can be reloaded, inspected, exported, and reproduced from its recorded versions and parameters.

The central architectural idea is **model containment**. Language interpretation is separated from correctness: a language model, if used, returns untrusted candidate data and has no tools, filesystem, database, or simulator access. Deterministic modules own schema validation, grammar, semantics, pattern generation, validation, loom capability, drafting, and simulation. In the current R1 path, natural-language interpretation itself uses a deterministic baseline extractor and DSL emitter; no model weights, GPU, or hosted inference are needed at request time.

From a research perspective, WEAVE is a small testbed for questions about translating underspecified human intent into verifiable engineering artifacts: how to keep language interpretation contained, how to map a fabric-level specification exactly onto a bounded dobby model, how to report capability limits without silently simplifying intent, and how to make the entire chain reproducible and empirically evaluable.

## Key Features

- **End-to-end deterministic pipeline:** brief or DesignSpec → DSL → canonical IR → interlacement matrix → optional creative lowering → validation → dobby draft → loom simulation → preview and exports.
- **Provenance-aware language layer:** `BaselineAdapter` extracts a typed DesignSpec with explicit, inferred, and defaulted field provenance; ambiguities become clarifications, unsupported structures become structured unsupported items, and the deterministic emitter produces canonical WEAVE DSL. The gateway bounds input size, timeouts, repair attempts, concurrency, and provider retries.
- **WEAVE DSL v1.0:** a frozen Lark LALR(1) grammar with a typed AST, source spans, semantic diagnostics, explicit units and palette keys, optional creative declarations, and no host-language execution.
- **Immutable canonical artifacts:** versioned IR, pattern, validation report, draft, simulation, and preview documents with canonical JSON and SHA-256 content hashes; timestamps and volatile metadata are excluded from logical identity.
- **Pattern engine:** a frozen R1 structure registry covering plain weave, 2/2 basket, twill 2/2, 2/1, and 3/1, satin/sateen 5-end move 2 and 8-end move 3, diamond, and herringbone, with transforms, declared/fundamental repeat metadata, and explicit limitations.
- **Validation engine:** 14 pattern rules, 9 draft/loom rules, and 3 simulation rules covering matrix invariants, float runs (linear and cyclic), symmetry, repeat tiling, constraint conflicts, draft reconstruction, loom capability, and final fabric equality.
- **Draft compiler:** exact column-signature grouping for shaft assignment, heddle-capacity splitting, canonical lift plans, optional tie-up/treadling realization, seeded loom profiles (`r1-default`, `dobby-4`, `dobby-8`, `dobby-16`), and structured capability errors when a pattern is unrealizable.
- **Discrete-event loom simulator:** a six-operation pick cycle with an atomic `BEAT_UP` commit, legal phase transitions, fault preservation, snapshots, deterministic replay, and final-matrix verification.
- **Creative weaving layer (`weave-design`):** additive optional creative fields, motif masks (`grid`, `stripes`, `checker`, `diamond`, `border`; effects `invert`, `warp_over`, `weft_over`, `keep`), panel/colourway lowering with structured `CapabilityLimitation` records, a deterministic `DesignPreview` with SVG output, and a separate `DesignSession` state machine.
- **API and persistence:** FastAPI `/api/v1` REST and WebSocket service with SQLAlchemy 2 metadata persistence, Alembic migration `0001_initial`, a content-addressed filesystem artifact store, exports (`.weave`, JSON/ZIP bundle with manifest, SVG, PNG, CSV), backup/restore, integrity checks, correlation IDs, structured errors, rate limits, and bounded inputs.
- **Web workspace (`apps/web`):** React 19 + TypeScript + Vite application with a landing site, About page, guided frozen demo, sample gallery, saved designs, and studio; Canvas 2D matrix with accessible table alternative, synchronized draft panels, validation/artifact inspectors, a 3D clay loom with non-WebGL fallback, and WebSocket simulation synchronization.
- **Reproducibility and evaluation tooling:** golden corpus, property-based and metamorphic tests, benchmarks, backup/restore and offline-reproduction scripts, plus offline ML dataset generation, LoRA/QLoRA training configs, and an evaluation harness.
- **Verified CI and local checks:** Python tests, Ruff, strict mypy, documentation checks, frontend build, Vitest, and Playwright are run locally and in GitHub Actions. NFR performance tests run locally; CI excludes them.

## System Architecture

```mermaid
flowchart TD
    User["User / browser"]
    Web["Web app<br/>apps/web<br/>React 19, Canvas 2D, Three.js"]

    subgraph APISVC["FastAPI service - apps/api"]
        Routes["REST routes and WebSocket<br/>validation, correlation IDs, limits"]
        Orchestrator["Pipeline orchestrator"]
        Sessions["Simulation session manager"]
        Exports["Export and backup services"]
    end

    subgraph CORE["Deterministic core - packages/* (pure Python)"]
        Lang["weave-language<br/>DesignSpec, BaselineAdapter, gateway, emitter"]
        DSL["weave-dsl<br/>Lark parser, AST, semantic checks"]
        Compiler["weave-compiler<br/>canonical WeaveIR"]
        Patterns["weave-patterns<br/>structure registry, matrices, transforms"]
        Design["weave-design<br/>motifs, lowering, preview, session"]
        Preview["DesignPreview<br/>deterministic SVG"]
        Validation["weave-validation<br/>pattern, draft, simulation rules"]
        Drafts["weave-drafts<br/>signature grouping, loom profiles"]
        Simulator["weave-simulator<br/>six-operation pick state machine"]
    end

    subgraph PERSIST["Persistence"]
        DB[("Metadata DB<br/>SQLAlchemy 2, SQLite local fallback")]
        Store[("Artifact store<br/>SHA-256 content-addressed filesystem")]
    end

    subgraph OFFLINE["Offline ML and evaluation - ml/* (not request-time)"]
        DataGen["Synthetic dataset generation"]
        Train["LoRA / QLoRA training"]
        Eval["Frozen evaluation harness"]
    end

    User --> Web
    Web -->|"REST /api/v1"| Routes
    Routes -->|"WebSocket snapshots and events"| Web

    Routes --> Orchestrator
    Routes --> Sessions
    Routes --> Exports

    Orchestrator --> Lang
    Lang --> DSL --> Compiler --> Patterns
    Patterns --> Validation
    Patterns --> Design
    Design -->|"lowered PatternArtifact and limitations"| Validation
    Design --> Preview
    Validation --> Drafts --> Simulator
    Drafts -.-> Validation
    Simulator -.-> Validation
    Sessions --> Simulator

    Orchestrator --> DB
    Orchestrator --> Store
    Sessions --> DB
    Sessions --> Store
    Exports --> DB
    Exports --> Store

    DataGen --> Train --> Eval
```

### Major components

| Component | Responsibility |
|---|---|
| `apps/web` | Browser workspace and static landing/demo pages. Displays backend artifacts and frozen sample fixtures; never authoritative for validation or simulation state. Vite proxies `/api` and WebSocket traffic to `127.0.0.1:8000`. |
| `apps/api` | Versioned `/api/v1` REST routes, WebSocket event stream, request/body bounds, correlation IDs, rate limits, orchestration, simulation session manager, exports, backup/restore, and persistence wiring. |
| `packages/language` (`weave-language`) | DesignSpec schema, deterministic `BaselineAdapter`, `LanguageGateway`, deterministic DSL emitter, `ModelRunProvenance`, and optional adapter contract. Does not depend on `weave-design` or ML SDKs. |
| `packages/dsl` (`weave-dsl`) | Frozen grammar v1.0, parser/AST with source spans, and semantic checks for types, units, registry names, colours, constraints, and version. |
| `packages/compiler` (`weave-compiler`) | Produces the immutable canonical `WeaveIR` and hash from a semantically valid program; does not generate the matrix. |
| `packages/patterns` (`weave-patterns`) | Registry-based deterministic matrix generation, transforms, repeat/fundamental-period metadata, and `PatternArtifact`. |
| `packages/design` (`weave-design`) | Creative lowering, motif masks, structured limitations, `DesignPreview`/SVG, and `DesignSession`; reuses the existing pattern → validation → draft → simulator chain. |
| `packages/validation` (`weave-validation`) | Stateless, scoped rule registries and immutable `ValidationReport` documents for pattern, draft/loom, and simulation checks. |
| `packages/drafts` (`weave-drafts`) | Exact signature-grouping draft compiler, lift plans, tie-up/treadling realization, seeded loom profiles, reconstruction verification, and capability errors. |
| `packages/simulator` (`weave-simulator`) | Six-operation dobby pick state machine, commands, ordered events, snapshots, replay, fault handling, and final matrix comparison. |
| Persistence | SQLite metadata database and content-addressed filesystem artifact store are the executed local configuration. The schema and Alembic migration are PostgreSQL-compatible, but PostgreSQL/Docker runtime was not executed in the reference environment. |
| `ml/*` | Offline synthetic dataset generation, LoRA/QLoRA training and evaluation tooling. It is not imported by the deterministic runtime packages and is not in the request-time topology. |

Two layers are intentionally distinct: the **P5 loom simulator** executes a compiled draft and produces pick-level events and fabric state; the **creative layer** (`DesignSession` and `DesignPreview`) handles design interpretation, motif/panel lowering, limitations, and non-loom preview rendering. Neither replaces the other.

Core packages are pure Python and do not import FastAPI, SQLAlchemy, HTTP clients, frontend code, or ML SDKs. The API owns orchestration and persistence; module payloads are typed and versioned; the deterministic core is fully offline.

## Technical Approach

### Language interpretation and DesignSpec

Natural language is treated as a front-end instruction layer. A prompt is normalized and interpreted into a `DesignSpec` (`schema_version = "1.0"`) containing structure/variant, repeat, dimensions, typed parameters, yarn systems, constraints, loom target, transformations, assumptions, clarifications, unsupported items, notes, and field-level provenance.

- **Provenance:** each set field records whether it was `explicit` (stated by the user), `inferred` (derived from frozen registry rules), or `defaulted` (documented structural default).
- **No silent simplification:** missing or ambiguous fields produce `Clarification` records with a question and candidates; out-of-registry requests produce `UnsupportedItem` records. Clarify/unsupported results do not compile to DSL, IR, or drafts.
- **Deterministic reference path:** `BaselineAdapter` is a transparent, bounded-vocabulary extractor over the documented R1 structures, parameters, yarn, colours, constraints, and creative fields. It is not a general-purpose NLU model. Its output is validated against the DesignSpec schema and then passed to the deterministic DSL emitter.
- **Containment:** the `LanguageGateway` supports an adapter protocol and bounds input size, timeout, repair attempts, concurrency, and provider retries. Adapter output is untrusted data; a model has no database, filesystem, shell, tool, or simulator access. Optional model-authored DSL is disabled by default and would still pass through the normal parser and semantic gates.
- **Creative sessions:** `weave-design` wraps the gateway in `DesignSession`, a deterministic state machine for interpretation, clarification, patch/update, validation, realization, completion, unsupported, and failure states.

The P6 experiment with small instruction-tuned models is documented below; it is closed as a synthetic diagnostic and **not selected** for the product path.

### WEAVE DSL and canonical IR

The WEAVE DSL is a declarative, versioned surface language. Grammar v1.0 compiles as Lark LALR(1) with zero conflicts, produces an AST with spans, and reports structured lexical/syntax/semantic diagnostics. Unknown fields, unknown palette keys, unsupported units, invalid version majors, conflicting declarations, and incompatible repeats are errors in v1.

A valid reference program from [`tests/golden/dsl/plain-2x2.weave`](tests/golden/dsl/plain-2x2.weave):

```weave
weave "plain-2x2" version "1.0" {
  yarn warp {
    material: cotton
    colours: [blue, white]
    colour_repeat: [blue, white]
    density: 24 ends_per_cm
  }

  yarn weft {
    material: cotton
    colours: [white]
    density: 20 picks_per_cm
  }

  structure plain {
    repeat: 2x2
  }

  constraints {
    max_float_warp: 1 crossings
    max_float_weft: 1 crossings
    symmetry: none
    require_periodic_repeat: true
  }

  loom dobby {
    profile: auto
    shafts: auto
    treadles: auto
  }

  metadata {
    notes: "plain weave reference"
  }
}
```

The compiler pipeline is deterministic: source → lexer → parser/AST → semantic analysis → normalized semantic model → IR builder. `WeaveIR` is immutable and describes the requested interlacement specification (yarns, structure, repeat, dimensions, constraints, loom target, provenance); it intentionally does **not** embed the generated matrix. The generated matrix lives in a separate `PatternArtifact` linked by `ir_hash`.

Matrix convention: rows are weft picks (`j`), columns are warp ends (`i`), `M[j,i] = 1` means warp end `i` is over weft pick `j`, and the canonical encoding is `warp_over=1`. All artifacts use canonical UTF-8 JSON with sorted keys, no insignificant whitespace, no timestamps in hashed identity, and lowercase SHA-256 hex digests.

### Pattern generation and validation

`weave-patterns` uses an explicit registry of structure generators. R1 supports plain weave, 2/2 basket, twill 2/2, 2/1, and 3/1, satin/sateen 5-end move 2 and 8-end move 3, diamond, and herringbone. The pattern artifact records dimensions, declared repeat, fundamental repeat, matrix, generator provenance, transformations, yarn metadata, warnings, and `ir_hash`.

`weave-validation` evaluates ordered rules and emits an immutable `ValidationReport` with status `valid`, `invalid`, or `inconclusive`. Findings carry a stable rule ID, severity, expected/actual values, bounded coordinates, span/evidence where applicable, and a suggested action. The implemented rule sets are:

- **Pattern scope (14 rules):** matrix shape/values/encoding, repeat tiling and compatibility, fundamental period consistency, linear and cyclic warp/weft floats, symmetry modes (`horizontal`, `vertical`, `point`, `both`), and deterministic constraint-conflict checks.
- **Draft/loom scope (9 rules):** shaft/treadle references, threading completeness, lift-set legality, reconstruction equality, profile bounds, supported mechanisms, and configured heddle/reed/pick/repeat limits.
- **Simulation scope (3 rules):** legal phase transitions and six-operation ordering, sequence/count consistency, and final simulated matrix equality.

An empty applicable rule set, an undecidable check, or a rule unable to establish its property yields `inconclusive`, never a false pass. Failed validation blocks downstream draft/simulation creation. Constraint conflict checks cover documented classes (for example contradictory caps, structural float minima, symmetry/repeat mismatches, shaft/treadle caps, and yarn-sequence conflicts) rather than a general SAT search; the correction engine is deferred.

### Draft generation

`weave-drafts` computes a threading that exactly reproduces the matrix under the R1 single-shaft-per-end, one-shed-per-pick model:

1. For each warp end, build its canonical column signature (which picks have warp over weft).
2. Group ends by identical signature, ordered by first end occurrence, and assign contiguous 1-based shaft IDs.
3. If a heddle capacity is configured, split each signature group into chunks; splits add shafts without changing the signature.
4. Build a canonical lift plan: for each pick, the sorted set of shafts whose signature is `1` at that pick.
5. For treadle realization, create one treadle per distinct lift set and a one-treadle-per-pick treadling sequence; otherwise emit a direct lift plan.
6. Verify the draft through the draft-scope rules, including exact reconstruction of the source matrix.

Seeded profiles are version `1.0`: `r1-default` (2–24 shafts, 0–24 treadles), `dobby-4`, `dobby-8`, and `dobby-16` (with max 4,096 picks and 256×256 repeat by default). Auto-selection chooses the first exact fit in deterministic capability order. If a profile cannot satisfy the required shafts/treadles or other limits, the compiler returns a structured capability error with required/available counts and produces no lossy draft.

### Loom simulation

`weave-simulator` implements a discrete-event pick cycle with six operations:

| # | Operation | Function |
|---|---|---|
| 1–2 | `SELECT_SHED`, `OPEN_SHED` | Select the pick's lift set and form the shed (persisted phase `SHEDDING`). |
| 3 | `INSERT_WEFT` | Record the pending weft pick (`WEFT_INSERTION`). |
| 4 | `BEAT_UP` | Commit the entire pick row atomically (`BEAT_UP`). |
| 5 | `TAKE_UP` | Advance fabric position/length (`TAKE_UP`). |
| 6 | `ADVANCE` | Advance the pick index or complete the run. |

`BEAT_UP` is the commit point: no partial row is ever written. Illegal transitions or injected faults preserve the last committed rows; faults after beat-up leave the pick cycle incomplete rather than rolling back committed fabric or claiming completion. The simulator supports start, pause, resume, step, reset, and bounded fast-forward, emits ordered events and periodic snapshots, replays deterministically, and requires final simulated matrix equality with the draft-expected matrix to complete successfully. Fault injection is a disabled-by-default internal test hook, not a product control.

The API's simulation session manager serializes commands per run and streams snapshots and ordered events over WebSocket. The frontend applies them in order, suppresses duplicates/stale snapshots, reconnects with `after_sequence`, and never optimistically advances authoritative state. WebGL absence falls back to an SVG/text view without losing inspection.

### Creative extension

The creative layer is additive and optional. `DesignSpec` optionally includes `application`, `physical_dimensions`, `colourways`, `motifs`, `panels`, and `construction`; when absent, canonical documents and non-creative hashes are unchanged. The DSL gains matching optional declarations and `WeaveIR` gains an optional `creative` section.

- **Motif masks:** `grid`, `stripes`, `checker`, `diamond`, and `border`, with effects `invert`, `warp_over`, `weft_over`, and `keep`.
- **Lowering:** placements are composed onto the base pattern; panels are tiled/clipped to the fabric region; limitations report clipping, out-of-bounds panels, repeat expansion, and validation/draft/simulation failures as structured `CapabilityLimitation` records instead of silently discarding intent.
- **Preview:** `DesignPreview` combines the lowered interlacement, yarn/colourway/motif colours, panel placement, application/construction context, and limitations into an immutable artifact with a deterministic SVG renderer.
- **Session:** `DesignSession` records append-only events/snapshots for interactive creative requests and re-emits/recompiles patches deterministically. It is separate from the loom simulator.

### Reproducibility and containment

- **Artifact chain:** DesignSpec → DSL/IR → PatternArtifact → ValidationReport → DraftArtifact → SimulationRun → preview/export. Each stage records relevant generator/compiler/validator/simulator/profile versions and parent hashes.
- **Canonical hashing:** `artifact_hash = sha256(canonical_json(identity))`; IDs use a prefix plus a 24-hex hash prefix. Reloaders verify shape, version, hash, and status so a tampered or invalid artifact cannot be upgraded to valid.
- **Storage:** the filesystem artifact store writes via a temporary file plus atomic replace and verifies SHA-256 on read; a content-addressed digest is rejected if missing or corrupt.
- **Containment and bounds:** the DSL parser never executes host code; model output is data; API inputs are bounded by body/prompt/DSL/string/list/matrix/event limits; errors use a structured envelope without stack traces or internal paths; logs use correlation IDs and omit request bodies and full prompts.

## Technology Stack

| Area | Technologies | Role / status |
|---|---|---|
| Deterministic core | Python 3.12, Lark 1.3.1, pure Python standard library/dataclasses | Parser, compiler, pattern, validation, draft, simulator, language, and creative packages. No NumPy or ML dependency in the deterministic core. |
| API | FastAPI, Pydantic v2, Uvicorn, WebSockets | `/api/v1` REST and WebSocket service. |
| Persistence | SQLAlchemy 2, Alembic (`0001_initial`), SQLite fallback, psycopg v3 for PostgreSQL-compatible deployment | Metadata persistence; SQLite + filesystem artifact store executed locally; PostgreSQL/Docker config present but runtime not executed. |
| Artifact storage | Local filesystem, `sha256/<digest[:2]>/<digest[2:4]>/<digest>` layout | Content-addressed, hash-verified artifacts; an S3-compatible adapter seam exists in the store module. |
| Frontend | React 19, TypeScript 5.7, Vite 6, Canvas 2D | Web workspace, matrix/draft/validation/artifact inspection, simulation controls, exports. |
| 3D and motion | Three.js 0.188, React Three Fiber, Drei, GSAP/ScrollTrigger, Motion, Lenis | 3D clay loom with lazy loading and fallback; landing-page motion respects `prefers-reduced-motion`. |
| UI foundation | Radix UI primitives, Lucide icons, local Geist variable fonts, CSS custom properties | Accessible controls, layout, and design tokens. |
| Testing and quality | pytest, Hypothesis, Vitest, Testing Library, Playwright, Ruff, strict mypy | Unit/property/golden/API/security tests, component tests, browser E2E and performance checks, lint/type checks. |
| Offline ML | PyTorch 2.4.1, Transformers 4.40.2, PEFT 0.10.0, bitsandbytes 0.45.5, Datasets 2.18.0 (see `ml/requirements-spike.txt`) | Synthetic dataset generation, LoRA/QLoRA training and evaluation only; separate from runtime packages. |
| Tooling and CI | uv, pnpm 10, Node 22, GitHub Actions (`ubuntu-latest`) | Reproducible environments, lockfiles, local checks, and CI for Python and frontend jobs. |

## Project Structure

```text
WEAVE/
├── apps/
│   ├── api/                     FastAPI service, WebSocket, persistence, exports, backup
│   │   ├── alembic/versions/    Migration 0001_initial_schema.py
│   │   └── src/weave_api/       Routes, orchestration, artifact store, session manager
│   └── web/                     React 19 + TypeScript + Vite workspace
│       ├── src/                 Pages, workspace, loom, demo fixtures, clay components
│       └── e2e/                 Playwright smoke and performance specs
├── packages/
│   ├── domain/                  Base types, units, matrix/floats/repeat helpers, canonical JSON/hashing
│   ├── dsl/                     Grammar v1.0, parser/AST, semantic analysis
│   ├── compiler/                WeaveIR builder and compiler CLI
│   ├── patterns/                Structure registry, generators, transforms, PatternArtifact
│   ├── validation/              Pattern, draft/loom, and simulation rules and reports
│   ├── drafts/                  Signature grouping, lift plan, tie-up/treadling, profiles, reconstruction
│   ├── simulator/               Pick state machine, events, snapshots, replay, final comparison
│   ├── language/                DesignSpec, BaselineAdapter, gateway, emitter, model contract
│   └── design/                  Creative motifs, lowering, realization, preview, DesignSession
├── ml/
│   ├── data_generation/         Synthetic/creative dataset generators, validators, manifests
│   ├── training/                LoRA/QLoRA trainer, configs, results, Colab/Kaggle tooling
│   ├── evaluation/              Frozen D-09 evaluation harness and committed reports
│   ├── inference/               Local HF adapter, optional diagnostic normalizer/hybrid router
│   ├── spike/                   Historical P0 feasibility spike
│   └── out/                     Gitignored local adapters/checkpoints/logs
├── scripts/                     demo.py, benchmark.py, reproducibility_check.py, check_docs.py
├── tests/                       Python suites for domain, dsl, compiler, patterns, validation,
│                                drafts, simulator, golden, language, design, training, api, hardening
├── docs/                        Canonical documentation 01 through 08
├── plans/                       Implementation roadmap
├── .github/workflows/ci.yml     Python and frontend CI jobs
├── pyproject.toml / uv.lock     Python workspace, dependencies, pytest/mypy/ruff configuration
├── alembic.ini                  Alembic configuration
├── docker-compose.yml           Optional local Postgres/API/web topology (not executed locally)
├── apps/web/pnpm-lock.yaml      Frontend dependency lockfile
└── LICENSE                      MIT
```

Generated or private material — including `artifacts/`, `datasets/raw/`, raw models/adapters/checkpoints, local databases, and ML run outputs — is intentionally gitignored. Only configs, manifests, reports, generation code, and source are committed.

### Canonical documentation

| Document | Contents |
|---|---|
| [`docs/01-project-overview.md`](docs/01-project-overview.md) | Vision, domain primer, R1 scope, actors, principles, assumptions, requirements and gate summary, glossary. |
| [`docs/02-architecture.md`](docs/02-architecture.md) | Components, domain model, artifacts and hashing, pattern/validation/draft/simulation, API, deployment, workflows, frontend architecture, security summary. |
| [`docs/03-implementation-review.md`](docs/03-implementation-review.md) | Phase history P0–P9, requirements baseline, implementation review, decision register D-01–D-22, resolved questions, change control, deferred/future scope. |
| [`docs/04-language-and-compiler.md`](docs/04-language-and-compiler.md) | DesignSpec, DSL grammar/semantics, canonical IR, validation rules, drafting, language gateway, creative extension. |
| [`docs/05-evaluation-and-testing.md`](docs/05-evaluation-and-testing.md) | Test strategy, golden corpus, property/metamorphic/negative/security tests, P6 model evaluation, DR-01–DR-10 checklist, benchmarks, frontend verification, gate evidence. |
| [`docs/06-operations-and-reproducibility.md`](docs/06-operations-and-reproducibility.md) | Reference environment, topology, configuration, start/health, reproducibility and backup/restore evidence, retention, troubleshooting, P6 operations guardrails. |
| [`docs/07-security-and-privacy.md`](docs/07-security-and-privacy.md) | Security audit findings, control verification, containment/privacy, dependency/license inventory, residual risks, data classification. |
| [`docs/08-release-and-demo.md`](docs/08-release-and-demo.md) | Release notes, frozen versions, scope reconciliation, demo/API/browser guide, verification summary, limitations, release history. |

Pre-consolidation documents are preserved in git tag `v0.1.0-rc1`; the current canonical set is validated by `scripts/check_docs.py`. API-specific notes are in [`apps/api/README.md`](apps/api/README.md), frontend notes in [`apps/web/README.md`](apps/web/README.md), and ML notes in [`ml/README.md`](ml/README.md).

## Installation and Setup

### Prerequisites

- **Python 3.12** and [uv](https://docs.astral.sh/uv/) for the workspace and tests.
- **Node 22** and **pnpm 10** for the frontend.
- A Chromium browser installed through Playwright for E2E tests.
- No model, GPU, API key, database server, or network service is required for the default deterministic pipeline. PostgreSQL and Docker Compose are optional deployment targets whose runtime was not verified in the reference environment.

### Clone and install

```bash
git clone https://github.com/AdityaWagh19/Weave.git
cd Weave

# Python workspace and development tools (pytest, Hypothesis, ruff, mypy)
uv sync --all-groups

# Frontend dependencies
pnpm --dir apps/web install --frozen-lockfile

# Browser and OS dependencies for E2E tests (optional until running Playwright)
pnpm --dir apps/web exec playwright install chromium
# On Linux CI, use: pnpm --dir apps/web exec playwright install --with-deps chromium
```

### Configuration

No environment variables are required for the default local setup. Defaults create a SQLite database under `artifacts/weave.db` and a content-addressed artifact store under `artifacts/store`; both paths are gitignored. The API binds to `127.0.0.1:8000` and allows localhost development origins by default.

| Variable | Default | Purpose |
|---|---|---|
| `WEAVE_DATABASE_URL` (or `DATABASE_URL`) | `sqlite:///./artifacts/weave.db` | Metadata database; `postgresql://...` is normalized to `postgresql+psycopg://`. |
| `WEAVE_ARTIFACT_ROOT` | `./artifacts/store` | Content-addressed filesystem artifact root. |
| `WEAVE_API_HOST` / `WEAVE_API_PORT` | `127.0.0.1` / `8000` | API bind address and port. |
| `WEAVE_ENV` | `development` | Informational environment label. |
| `WEAVE_AUTO_CREATE_SCHEMA` | `1` | Local schema creation convenience; use Alembic for PostgreSQL. |
| `WEAVE_CORS_ORIGINS` | localhost `:5173` and `:3000` origins | Comma-separated browser origin allowlist. |
| `WEAVE_MAX_BODY_BYTES` | `1000000` | ASGI body-size guard, including streamed/chunked bodies. |
| `WEAVE_MAX_PROMPT_CHARS` / `WEAVE_MAX_DSL_CHARS` | `4000` / `100000` | Prompt and DSL input bounds. |
| `WEAVE_MAX_MATRIX_DIMENSION` / `WEAVE_MAX_MATRIX_CELLS` | `256` / `65536` | Matrix dimension and cell bounds. |
| `WEAVE_RATE_LIMIT_ENABLED` / `WEAVE_RATE_LIMIT_REQUESTS` | `1` / `10000` | Per-process sliding-window rate limiter (60-second default window); per-bucket overrides exist for NLP and simulation. |
| `WEAVE_LOG_LEVEL` / `WEAVE_LOG_JSON` | `INFO` / `1` | Structured, metadata-only logging. |

Additional bounds for strings, lists, events, fast-forward picks, WebSocket heartbeat/idle behavior, and rate-limit buckets are documented in [`docs/06-operations-and-reproducibility.md`](docs/06-operations-and-reproducibility.md). PostgreSQL-compatible schema/Alembic migration `0001_initial` exists; the optional `docker-compose.yml` topology uses development-only credentials and was not executed here. Do not expose the API to an untrusted network without adding authentication, per-project authorization, TLS, and shared rate limiting first.

## Usage

### Run the API and web app

Start the API in one terminal:

```bash
# PowerShell: use $env:WEAVE_DATABASE_URL = "sqlite:///./artifacts/weave.db" etc.
export WEAVE_DATABASE_URL="sqlite:///./artifacts/weave.db"
export WEAVE_ARTIFACT_ROOT="./artifacts/store"
uv run python -m uvicorn weave_api.main:app --host 127.0.0.1 --port 8000
```

OpenAPI is available at `http://127.0.0.1:8000/docs`; probes are `GET /api/v1/health`, `GET /api/v1/ready`, and `GET /api/v1/metrics`. Startup marks previously active `running` or `paused` simulations as `interrupted` rather than completed.

Start the web app in a second terminal:

```bash
pnpm --dir apps/web dev
```

Open `http://127.0.0.1:5173`. The hash-based routes are:

- `#/` — landing page and end-to-end demo walkthrough
- `#/about` — project rationale, architecture, and limits
- `#/demo` — guided demo using frozen, precomputed deterministic sample fixtures
- `#/demo/:key` — sample workspace (frozen fixtures)
- `#/samples` — sample gallery
- `#/designs` — saved designs from the local API store
- `#/studio` — live workspace backed by `/api/v1` and WebSocket events

The guided demo is explicitly labeled as frozen sample data; only the studio and saved designs are backed by the running API. `#/studio?prompt=...` supports deep-linked prompts. Interactive matrix/draft editing and the correction engine are not implemented in R1.

### Run the deterministic demo

The demo uses FastAPI's `TestClient` with a temporary SQLite database and artifact store, so it needs no server, network, key, or GPU:

```bash
uv run python scripts/demo.py --work-dir artifacts/demo --output artifacts/demo/demo.json
```

It exits `0` and writes a `weave-demo-v1` report with `"ok": true`. Verified example cases:

| Prompt | Expected status | Result |
|---|---|---|
| `A navy 2/2 twill scarf with a 4x4 repeat, 20 cm wide and 160 cm long, and a four-pick float limit.` | `ok` | Full pipeline, validation, draft, simulation, preview; 14 artifacts |
| `A wool throw in 2/2 twill, 8x8 repeat, 140 cm wide and 200 cm long.` | `ok` | Full pipeline; 14 artifacts |
| `A linen apron in plain weave, 8x8 repeat, 60 cm wide and 80 cm long.` | `ok` | Full pipeline; 14 artifacts |
| `A cotton cushion in 8-end satin, 8x8 repeat, 45 cm wide and 45 cm long.` | `ok` | Full pipeline; 14 artifacts |
| `A placemat in 2/2 basket weave, 4x4 repeat, 30 cm wide and 45 cm long.` | `ok` | Full pipeline; 14 artifacts |
| `A 2/2 twill scarf, 4x4 repeat, 20 cm wide and 160 cm long, with a horizontal stripes motif and fringe finish.` | `ok` | Creative motif/construction plus preview; 15 artifacts |
| `Waffle weave.` | `unsupported` | Structured unsupported item (`waffle`); no fabricated DSL/draft |
| `A twill.` | `clarify` | Asks which twill variant; no DSL/draft created |

The demo also checks artifact SHA-256 downloads, step/run simulation and event listing, `.weave`/ZIP/SVG/PNG/CSV exports, ZIP manifest verification and offline reproduction, PDF rejection (`422 EXPORT_FORMAT_UNSUPPORTED`), and reload hash consistency. Example deterministic hashes for the scarf run:

- IR: `8eed7da73d7601855d5e8dff4d0cd69c107191bdf0478d2d68dbe84478d5c2d1`
- Pattern: `f515c19043285c768f86ab8b14d96e43b55d5bd399ae58ee92ce958b4874acdc`

### CLI entry points

`uv sync --all-groups` installs three command-line entry points, and the repository includes a documentation check script:

| Command | Purpose |
|---|---|
| `uv run weave` | `compile` (`.weave` → canonical IR + hash), `validate`, and `print-ir` |
| `uv run weave-draft` | Generate and verify a draft from `.weave` source or pattern JSON and a seeded/custom loom profile |
| `uv run weave-simulate` | Run the deterministic dobby simulator from source, pattern JSON, or a verified draft JSON |
| `uv run python scripts/check_docs.py` | Validate Markdown links, code fences, canonical docs, and decision references |

The API exposes equivalent endpoints under `/api/v1`: designs and versioned requests, manual stage endpoints (`/nlp/interpret`, `/dsl/generate`, `/compiler/compile`, `/patterns/generate`, `/validate`, `/drafts/generate`), simulation creation/commands/events, WebSocket event streams, artifact downloads, and exports. See [`apps/api/README.md`](apps/api/README.md) for the endpoint list and examples.

### Run checks locally

```bash
uv run python scripts/check_docs.py
uv run ruff check .
uv run mypy
uv run pytest -q

pnpm --dir apps/web build
pnpm --dir apps/web test
pnpm --dir apps/web test:e2e
```

`pnpm --dir apps/web test:e2e` reuses an existing API/Vite server or starts them through Playwright's `webServer` configuration on ports `8000` and `5173`. CI runs the frontend build, Vitest, and Playwright with `--grep-invert "NFR-PERF"` (the five functional smoke tests); the two NFR performance tests run locally. Point Playwright `--output` at a temporary directory to avoid leaving report files in the repository.

## Research Context

WEAVE is based on the project requirements source `WEAVE-SRS-001` (Version 1.0, 10 December 2026) and a bounded R1 vertical workflow for software-simulated shaft-based dobby weaving. The project does not define formal numbered hypotheses; its work is organized around the following documented questions:

- **Intent preservation:** can an informal brief be converted into a typed specification that makes assumptions, missing fields, and unsupported requests explicit instead of silently inventing details?
- **Exact bounded realization:** under the R1 dobby assumptions, can a generated interlacement matrix be mapped to shafts/treadles exactly and verified by reconstruction rather than heuristic fitting?
- **Contained language modeling:** can a small instruction-tuned model be evaluated under fixed gates and containment constraints, and does it improve over a deterministic baseline? The P6 experiment evaluated this on synthetic and assistant-authored diagnostics; no candidate met all D-09 gates, so the deterministic path was selected.
- **Reproducibility:** can every stage be hashed, reloaded, exported, and re-simulated to the same logical artifacts across offline and restored-storage runs?

The current experimental scope is the deterministic R1 pipeline. The SLM/front-end experiment is closed as synthetic diagnostic only and is not selected for product, default, or authority. Human-reviewed seeds (target budget 300–600; currently 0 supplied), human-authored held-out prompts (target 150–300; currently 0), A1 language acceptance, and the DR-01–DR-10 textile domain review are deferred future scope; synthetic and assistant-authored diagnostics are not acceptance-eligible. The 3B training fallback is paused at a synced step-200 checkpoint and has no result.

## Evaluation and Results

Results below are from the documented reference snapshot (2026-12-25) and the repository's current verification setup. Python and frontend counts are reported separately and never summed.

### Automated verification

| Check | Result |
|---|---|
| Python (`uv run pytest -q`) | **951 passed** locally, 1 warning (`StarletteDeprecationWarning`); CI Ubuntu: **950 passed, 1 skipped** because the gitignored raw P6 dataset is absent |
| Static checks | Ruff clean; strict mypy clean across 80 core source files; `scripts/check_docs.py` clean |
| Frontend build | `pnpm --dir apps/web build` passes (`tsc --noEmit && vite build`); an existing warning about chunks >500 kB remains |
| Frontend unit tests | **17 passed** across 4 Vitest files (workspace utilities, frozen fixtures, simulation state guards, non-WebGL fallback) |
| Frontend browser tests | **7 passed** locally (5 functional smoke tests + 2 NFR performance tests); CI runs the 5 non-performance tests |
| GitHub Actions CI | Python job (docs, ruff, mypy, pytest) and frontend job (pnpm install, build, Vitest, Playwright non-performance tests) pass on `main` |

Test coverage includes golden DSL/IR/structures/floats/validations/drafts/simulations, Hypothesis property and metamorphic suites, negative and boundary cases, security/isolation hardening (`tests/hardening`), API/persistence/export/backup/restart tests, and offline training/evaluation tooling tests. Textile definitions and golden data remain provisional pending domain review.

### Performance benchmarks

Reference environment: Windows 11, Intel Core i5-11320H (4C/8T), 8 GB RAM, NVIDIA GTX 1650 4 GB, Python 3.12.1. Deterministic workloads run on CPU in pure Python; browser measurements use headless Chromium 161 at 1280×900 with software WebGL (ANGLE/SwiftShader), not a physical-GPU profile. Command: `uv run python scripts/benchmark.py --output <path>`.

| NFR | Workload | Target | Measured (median / p95 unless noted) |
|---|---|---|---|
| PERF-01 | Parse + semantic validation, 9,800-byte DSL | ≤ 500 ms | **6.21 ms / 8.62 ms** |
| PERF-02 | Pattern 64×64, twill 2/2 / diamond 2/2 | ≤ 1,000 ms | **10.23 ms / 26.05 ms**; **15.72 ms / 24.12 ms** |
| PERF-03 | Validation 256×256, worst invalid / valid default | ≤ 2,000 ms | **1112.64 ms / 1275.68 ms**; **162.92 ms / 306.43 ms** |
| PERF-04 | Draft 256×256 twill 2/2, auto `dobby-4` | ≤ 5,000 ms | **231.11 ms / 239.92 ms** |
| PERF-05 | 100-pick simulation, step / accelerated | functional + timing | **186.68 ms / 226.50 ms** (605 events); **188.28 ms / 243.50 ms** (606 events); both final matrices match |
| PERF-06 | Live 256×256 request end-to-end; 2D zoom / fit frames | responsive 2D | P9 snapshot: **15.12 s**, 160.8 ms, 228.8 ms; post-revamp full suite: **18.735 s**, 47.7 ms, 54.3 ms; canvas 783×380 CSS px |
| PERF-07 | 3D loom reference scene, headless SwiftShader | 30 FPS floor; 60 FPS target | On-screen post-revamp full suite: **34.59 FPS** (isolated 39.51 FPS; canvas 580×290 with software LOD); P9 snapshot rAF sample 60.16 FPS; 60 FPS hardware-GPU target unprofiled |
| PERF-08 | Model inference latency | reported separately with model/hardware | **Not applicable** to selected deterministic path; P6 diagnostics are offline only |

Notes: the on-screen PERF-07 test scrolls the loom into the viewport and asserts visibility before sampling; software WebGL uses reduced detail (0.75 internal DPR, no antialiasing) while hardware GPUs keep full quality. The P9 60.16 FPS figure was a browser rAF sample; the corrected on-screen measurement is recorded in [`docs/05-evaluation-and-testing.md`](docs/05-evaluation-and-testing.md). In-process API smoke (fresh SQLite/artifact store, verified apron prompt) measured 99.79 ms median / 121.61 ms p95 for a full synchronous design request and 58.95 ms / 65.65 ms for ZIP export + manifest verification; these are smoke measurements, not service-level guarantees.

### Language-model diagnostics

Fixed D-09 gates (unchanged): schema validity ≥ 95%; exact normalized supported DesignSpecs ≥ 85%; zero unsupported structures accepted as supported; deterministic emitter DSL validity 100% (or model-authored DSL ≥ 95%); clarification precision ≥ 80%; E2E compile success ≥ 90%; p95 latency ≤ 8 s (0.5B) or ≤ 15 s (1.5B) with one bounded repair; 3D phase/pick synchronization at every event boundary.

Datasets used for diagnostics are synthetic or assistant-authored: `p6-synthetic-v9` (3,647 records), `p6-creative-v2` (17,355 records: 15,587 train / 1,768 validation), and `p6-creative-independent-v1` (680 prompts). Raw datasets are gitignored; manifests and hashes are committed. Human evidence counts remain **0**.

| Run / split | Schema | Exact supported | E2E compile | Creative exact | Clarification P / R | Latency p95 | Gate outcome |
|---|---:|---:|---:|---:|---:|---:|---|
| Historical local 0.5B LoRA v10, independent 129 (assistant-authored) | 0.975 | 0.9375 | 0.950 | — | 0.923 / 1.0 | 5.700 s | Passed D-09 gates on this diagnostic set; **not human/A1 evidence** |
| 1.5B full, validation 400 | 0.991 | 0.9369 | 0.991 | 276/293 | 1.0 / 0.975 | 39.137 s | Failed `latency_p95` |
| 1.5B full, independent 680 | 0.9605 | 0.3882 | 0.9589 | 276/680 | 0.9318 / 0.9318 | 61.875 s | Failed exact + latency |
| Gemini front-end, validation 400 | 0.8919 | 0.8108 | 0.8799 | 246/293 | 0.9070 / 0.975 | 49.577 s | Failed schema + exact + E2E + latency |
| Gemini front-end, independent 680 | 0.9145 | 0.5411 | 0.8487 | 427/680 | 0.4878 / 0.9091 | 58.48 s | Failed schema + exact + E2E + clarification + latency |
| Hybrid front-end, validation 400 | 0.9189 | 0.8468 | 0.9129 | 248/293 | 0.9500 / 0.9500 | 48.465 s | Failed schema + exact + latency |
| Hybrid front-end, independent 680 | 0.9145 | 0.5411 | 0.8487 | 427/680 | 0.4878 / 0.9091 | 56.269 s | Identical accuracy to Gemini independent; failed gates |

All displayed runs had deterministic emitter validity 1.0 and zero unsupported structures accepted as supported. Triage runs on 100 validation prompts also missed gates (0.5B: exact 0.8471, p95 20.308 s; 1.5B: exact 0.9176, p95 33.48 s). Full 1.5B training used QLoRA, early-stopped at step 1200, and recorded its best validation loss at step 900; the 3B fallback was paused at step 200. The hybrid router produced no accuracy improvement on the independent set over the full Gemini front-end. Full run history, hashes, and dataset manifests are in [`docs/05-evaluation-and-testing.md`](docs/05-evaluation-and-testing.md); no synthetic/assistant-authored result is acceptance evidence.

### Reproducibility evidence

`uv run python scripts/reproducibility_check.py --work-dir artifacts/repro` currently exits `0` with `"ok": true`. For the prompt *"A navy 2/2 twill scarf with a 4x4 repeat, 20 cm wide and 160 cm long, and a four-pick float limit."*, offline recompilation reproduced the recorded IR, pattern, draft, simulation, and final-matrix hashes:

| Artifact | Hash |
|---|---|
| IR (`ir_hash`) | `8eed7da73d7601855d5e8dff4d0cd69c107191bdf0478d2d68dbe84478d5c2d1` |
| Pattern (`pattern_hash`) | `f515c19043285c768f86ab8b14d96e43b55d5bd399ae58ee92ce958b4874acdc` |
| Validation report | `b543f281902fbbdd5907056befc25a8ce3da90e2d9eadff03ae5973a5f1a0e7f` |
| Draft (`draft_hash`) | `e6446f9f53dae5354a7757e236b529ba8b8f98384c5f8af25e9ea4791a05435c` |
| Simulation (`simulation_hash`) | `55f79aad922043375732f3c481752f5ff2b6de3a9ccbc9d5001009c99d644c16` |
| Final matrix (`final_matrix_hash`) | `01e2b8c1b11656a8266da1872f4b318ed0aee90065215daeeaba1ca5297128c9` |

Backup → fresh SQLite DB + artifact store restore verified 14/14 artifacts with matching SHA-256 and reproduced the same simulation and matrix hashes; the demo bundle manifest verified and reproduced the simulation hash offline. The golden corpus remained unchanged through P9, and non-creative canonical output is byte-identical in the additive creative extension. Frozen versions are listed in [`docs/08-release-and-demo.md`](docs/08-release-and-demo.md).

### Acceptance gate summary

| Gate | Status |
|---|---|
| A1 — Language | **Deferred / not claimed**: human evidence and A1 acceptance deferred; SLM/front-end diagnostic closed and not selected; deterministic baseline path authoritative |
| A2–A6 — Compiler, pattern, validation, draft, simulator | Local evidence complete; textile formulas/golden data remain provisional pending domain review |
| A7 — Visualization | Local evidence complete for R1 workspace and post-revamp frontend; browser performance measured under headless SwiftShader; no physical-GPU profile |
| A8 — Reproducibility | Local evidence complete: offline hash reproduction, backup/restore, re-simulation |
| G9 — Integration/data | Complete for local R1 candidate with documented limits: SQLite + filesystem store tested; PostgreSQL/Docker not executed; no auth |
| G10 — Quality/ops | Complete for local R1 candidate with documented limits: tests, benchmarks, security audit, docs; no clean-machine or public-deployment claim |

## Limitations and Future Work

### Current limitations

- **Local/trusted deployment only:** no accounts, authentication, OAuth, multi-tenancy, or TLS; default bind is `127.0.0.1`. In-memory rate limits and simulation sessions are single-worker; do not run multiple API workers without a shared session/rate-limit design.
- **Unverified deployment paths:** SQLite fallback + filesystem store were executed locally; PostgreSQL-compatible DDL/Alembic and Docker Compose configuration exist, but PostgreSQL runtime, Docker Compose, Linux/macOS workstation installs, and clean-machine installs were not verified in the reference environment.
- **Provisional textile domain review:** DR-01–DR-10 domain review is deferred; structure formulas and golden data are internally consistent and tested but not certified by a textile domain reviewer. A1 language acceptance is not claimed.
- **Bounded structure and feature set:** R1 supports the frozen registry listed above; rib, broken twill, arbitrary satin moves, 1/3 and 3/3 twills, multi-layer/double cloth, Jacquard, machine files, interactive matrix/draft editing, and the correction engine (D-15 waiver) are not implemented. PDF report export is deferred and returns `422`; CSV matrix export is implemented.
- **Simulator scope:** the simulator is a software dobby model, not a physically accurate yarn/loom simulator; fault injection is an internal test hook only; no physical loom connection or industrial control is implemented.
- **ML results are diagnostic only:** P6 SLM/front-end runs are synthetic/assistant-authored diagnostics, not human acceptance evidence; no candidate met all D-09 gates and the experiment is not selected. 3B training is paused at step 200 with no result. Human-reviewed seeds and held-out prompts remain at 0.
- **Frontend and browser limits:** the production build emits a >500 kB chunk warning; browser performance was measured only in headless software WebGL (no physical-GPU profile); the full frontend dependency/license and CSP/XSS audit for public distribution remains a follow-up. The 3D scene uses reduced detail on software WebGL to meet the 30 FPS floor.
- **Correction and editing:** a failed/evaluated design can be inspected and its artifacts exported, but there is no automatic correction search or interactive matrix/draft editing in R1.

### Planned or deferred work

The repository documents the following future work rather than presenting it as implemented:

- Resume human-reviewed seed collection (300–600) and human-authored held-out evaluation (150–300) locally/controlled, complete DR-01–DR-10 textile review, and update provisional formulas/goldens through recorded decisions. A1 acceptance and human data remain deferred.
- If model work is reopened, continue under the existing containment, dataset, and D-09 threshold guardrails; the smallest passing model is preferred, synthetic-only cloud sweeps remain restricted, and hosted request-time inference requires a separate decision.
- Verify PostgreSQL + migrations and Docker Compose in a Docker-enabled environment; add clean-machine installs, shared session/rate-limit storage for multi-worker operation, and authentication/per-project authorization/TLS before any public exposure.
- Add interactive matrix/draft editing, a separately designed correction engine, additional structures and exports, and physical-GPU visual/performance profiling through versioned contracts and review.
- Complete frontend dependency/license and security hardening before public browser-facing distribution.

## Contributing

There is no separate formal `CONTRIBUTING.md` process in this repository, but external issues and pull requests should follow the documented engineering rules:

1. **Run the checks:** `scripts/check_docs.py`, `ruff`, `mypy`, `pytest`, frontend build/Vitest, and relevant Playwright tests must pass before a change is proposed.
2. **Preserve decision and evidence discipline:** changes to confirmed decisions D-01–D-22, D-09 thresholds, canonical serialization/grammar/IR major versions, or golden expected values require a documented decision and review; see [`docs/03-implementation-review.md`](docs/03-implementation-review.md) and [`docs/07-security-and-privacy.md`](docs/07-security-and-privacy.md). Never auto-regenerate golden outputs to make a failing test pass.
3. **Do not invent features or results:** distinguish implemented behavior from deferred/experimental work; report measured results with environment and caveats; synthetic or assistant-authored diagnostics are not human acceptance evidence.
4. **Keep repository hygiene:** never commit secrets, API keys, tokens, raw human data, model weights/adapters, checkpoints, or generated artifacts. Keep the deterministic packages independent of API, database, frontend, and ML SDKs.
5. **Keep changes reviewable:** preserve existing workflows and protected logic when changing presentation code; add focused tests and update canonical documentation for behavior changes.

GitHub Actions runs the documented Python and frontend checks on pushes and pull requests. Security reports and deployment assumptions should follow [`docs/07-security-and-privacy.md`](docs/07-security-and-privacy.md); never include credentials or private data in an issue or pull request.

## License and Citation

WEAVE is released under the **MIT License**; see [`LICENSE`](LICENSE). Copyright (c) 2026 Aditya Wagh.

No formal publication or BibTeX citation record exists yet. Until one is available, reference the repository directly:

- **Project:** WEAVE — deterministic design, validation, and loom simulation for shaft-based dobby weaving
- **Repository:** `https://github.com/AdityaWagh19/Weave`
- **Version:** `0.1.0` (local release candidate; P9 baseline tag `v0.1.0-rc1`)
