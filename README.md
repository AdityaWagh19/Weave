# WEAVE

WEAVE is a local-first creative design system for shaft-based dobby weaving.
Start with an everyday brief — for example, "a navy 2/2 twill scarf with a
four-pick float limit and a small diamond border" — or write a short WEAVE
program. WEAVE turns that into an inspectable, deterministic pipeline:

```
brief or manual DesignSpec
  → provenance-aware DesignSpec (+ assumptions, clarifications, unsupported items)
  → versioned WEAVE DSL → parser/AST/semantics → canonical immutable IR
  → interlacement matrix (+ optional creative motifs/panels/colourways)
  → validation report → dobby draft → discrete-event loom simulation
  → final fabric comparison, 2D/3D inspection, preview and exports
```

It is built for weaving-specific creative design, where the hard part is not
only producing a valid draft but preserving what the designer meant. WEAVE
reports assumptions, capability limits and clarifications instead of silently
simplifying a design, and keeps every intermediate artifact immutable,
reproducible and hash-linked.

The defining architectural claim is **model containment**. Deterministic,
independently testable modules own correctness: schema, grammar, semantics,
validator, draft capability and simulation checks. The deterministic compiler,
validator, draft generator, simulator and creative lowering/preview modules are
the product core. Local inference is first-class, the deterministic core is
fully offline, and optional cloud compute is used only for approved
synthetic-only training and evaluation sweeps.

## Status

As of 2026-12-25, **P0–P9 are Done for the local release candidate `0.1.0`**,
tagged **`v0.1.0-rc1`** at commit `3e0918c`. The frontend revamp and
documentation consolidation follow on `main` after that tag. This is a **local**
release candidate:

- **Deterministic core (P0–P6):** DesignSpec/baseline extractor/deterministic
  DSL emitter and contained gateway; WEAVE DSL parser/semantics; canonical IR;
  frozen pattern registry (plain, 2/2 basket, twill 2/2, 2/1, 3/1, 5-end/8-end
  satin/sateen, diamond, herringbone); validation engine; signature-grouping
  draft generator; discrete-event simulator; creative layer (`weave-design`:
  motifs, lowering/limitations, `DesignPreview`/SVG, `DesignSession`).
- **P6 language phase Done:** deterministic language path authoritative; the
  SLM/front-end experiment (Qwen2.5-Instruct 0.5B/1.5B/3B, Groq/Gemini
  normalizer, hybrid router) is closed as synthetic diagnostic only and **not
  selected**. **A1 acceptance is not claimed/passed**; human-reviewed seeds
  (0/300–600), human-authored held-out prompts (0/150–300) and DR-01..DR-10
  domain review are **Deferred (future scope)** per D-22. D-09 thresholds are
  unchanged; synthetic/assistant diagnostics are not acceptance-eligible. 3B
  training is paused at the synced step-200 checkpoint (resumable, no result).
- **P7 visualization:** React 19 + TypeScript + Vite workspace in `apps/web`
  with landing, About, guided demo, samples, saved designs and simplified
  studio; 2D Canvas matrix, draft panels, validation/artifact inspectors, 3D
  clay loom with non-WebGL fallback, WebSocket simulation sync, and a bespoke
  soft-clay WEAVE character cast.
- **P8 backend integration (`9c11555`):** FastAPI `/api/v1` REST + WebSocket,
  SQLAlchemy 2 + Alembic `0001_initial`, content-addressed filesystem artifact
  store, orchestration, simulation sessions/restart recovery, exports
  (`.weave`, ZIP/JSON bundle, SVG, PNG, CSV; PDF deferred), backup/restore,
  structured errors/logging, input limits and rate limits. SQLite fallback +
  filesystem store are the executed local configuration; PostgreSQL-compatible
  DDL/Alembic are verified, but **PostgreSQL/Docker runtime was not executed**
  locally.
- **P9 hardening (`3e0918c`, `v0.1.0-rc1`):** benchmarks/report, security audit
  + medium body-limit fix, reproducibility/recovery check, acceptance evidence,
  demo/operator/release docs.
- **Deployment boundary:** single-user, local/trusted network, no accounts/auth
  (D-14), single API worker (D-13); default bind `127.0.0.1:8000`. Do not expose
  to an untrusted network without authentication, per-project authorization,
  TLS and shared rate limiting.
- **Not delivered / deferred:** correction engine (D-15 waiver), PDF export
  (`Should`, returns `422`), broken twill/rib, multi-layer/Jacquard,
  interactive matrix/draft editing, loom machine files, clean-machine install,
  physical-GPU browser profiling, full frontend dependency/license audit.

## Quick start and checks

Prerequisites: Python 3.12 with `uv`; Node 22/pnpm for the web app.

```powershell
uv sync --all-groups
.venv\Scripts\python.exe scripts/check_docs.py
.venv\Scripts\python.exe -m pytest -q          # Python: 951 passed (P9 snapshot; 54 API + 4 hardening)
.venv\Scripts\python.exe -m ruff check .
.venv\Scripts\python.exe -m mypy                # 80 core source files
pnpm --dir apps/web install --frozen-lockfile
pnpm --dir apps/web build                       # tsc --noEmit && vite build
pnpm --dir apps/web test                        # Vitest: 17 passed (4 files)
pnpm --dir apps/web test:e2e                    # Playwright: 7 passed (starts/reuses API + Vite)
```

Python and frontend test counts are reported separately and are not summed.
The deterministic packages need no model, database, network or GPU.

### Run locally

```powershell
# API on http://127.0.0.1:8000 (SQLite fallback + filesystem artifact store)
$env:WEAVE_DATABASE_URL = "sqlite:///./artifacts/weave.db"
$env:WEAVE_ARTIFACT_ROOT = "./artifacts/store"
.venv\Scripts\python.exe -m uvicorn weave_api.main:app --host 127.0.0.1 --port 8000

# Web app on http://127.0.0.1:5173 (separate terminal)
pnpm --dir apps/web dev
```

Routes: `#/` (landing), `#/about`, `#/demo` (guided frozen demo), `#/demo/:key`
(sample workspace), `#/samples`, `#/designs`, `#/studio`.

One-command deterministic demo (no network/secrets required):

```powershell
.venv\Scripts\python.exe scripts/demo.py --work-dir .\artifacts\demo --output .\artifacts\demo\demo.json
```

Reproduction and benchmark scripts:

```powershell
.venv\Scripts\python.exe scripts/reproducibility_check.py --work-dir .\artifacts\repro
.venv\Scripts\python.exe scripts/benchmark.py --output .\artifacts\weave-benchmark.json
```

Demo guide and API walkthrough: [docs/08-release-and-demo.md](docs/08-release-and-demo.md)
§5. Operator/config/troubleshooting:
[docs/06-operations-and-reproducibility.md](docs/06-operations-and-reproducibility.md).

## Documentation

Canonical documentation is this `README.md` plus eight documents in `docs/`
(validated by `scripts/check_docs.py`). Pre-consolidation docs (architecture,
requirements, decisions, per-phase P0–P6 evidence, P6 dataset/model card,
operator/demo/release/security/benchmark/reproducibility reports, progress,
testing, domain-review checklist, future plans, instructions, environment
profile) are preserved in git tag `v0.1.0-rc1`.

| Document | Contents |
|---|---|
| [docs/01-project-overview.md](docs/01-project-overview.md) | Vision, domain primer, R1 scope, actors, design principles, assumptions/constraints, requirements and gate summary, glossary. |
| [docs/02-architecture.md](docs/02-architecture.md) | Components, domain model, artifacts and hashing, pattern engine, validation/drafting/simulation, creative layer, API/WebSocket, persistence/exports, deployment, workflows, frontend architecture, security summary. |
| [docs/03-implementation-review.md](docs/03-implementation-review.md) | Phase history P0–P9 with evidence, implementation review/deviations, requirements baseline, full decision register D-01..D-22, resolved questions Q-01..Q-19, change control, deferred/future scope. |
| [docs/04-language-and-compiler.md](docs/04-language-and-compiler.md) | DesignSpec, WEAVE DSL grammar/semantics, canonical IR and hashing, validation rules, draft/loom mapping, language gateway and containment, creative DSL/IR/lowering/preview/session, P6 summary. |
| [docs/05-evaluation-and-testing.md](docs/05-evaluation-and-testing.md) | Test strategy, golden corpus, property/metamorphic/negative/security/recovery evidence, P6 model evaluation tables and A1 status, DR-01..DR-10 domain-review checklist, NFR-PERF-01..08 benchmarks, frontend tests/visual verification, acceptance gate evidence. |
| [docs/06-operations-and-reproducibility.md](docs/06-operations-and-reproducibility.md) | Reference environment/training envelope, service topology, configuration, start/health, reproducibility and backup/restore evidence, retention, troubleshooting, P6 cloud training/evaluation guardrails. |
| [docs/07-security-and-privacy.md](docs/07-security-and-privacy.md) | P9 audit findings S-1..S-3, control verification, P6 containment/privacy, dependency/license inventory, residual risks, data classification. |
| [docs/08-release-and-demo.md](docs/08-release-and-demo.md) | Release notes/checklist, scope reconciliation, frozen versions, demo/API/browser guide, post-RC revamp verification, limitations, canonical evidence index, release history. |

## Repository map

| Path | Contents |
|---|---|
| `packages/domain` | Base types, units, matrix helpers, artifacts, canonical serialization/hashing, errors. |
| `packages/dsl` | Lark LALR(1) grammar, lexer/parser, typed AST with spans, semantic analyzer. |
| `packages/compiler` | DesignSpec/DSL → immutable canonical `WeaveIR`, compiler CLI. |
| `packages/patterns` | Frozen D-11 structure registry, transforms, repeat/fundamental-period metadata, `PatternArtifact`. |
| `packages/validation` | Pattern validation rules, draft/loom and simulation rules, immutable hash-linked reports. |
| `packages/drafts` | Loom profiles, signature-grouping threading, tie-up/treadling/lift plan, reconstruction/capability checks. |
| `packages/simulator` | Six-operation pick cycle, commands, events/snapshots/replay, fault semantics, final comparison. |
| `packages/language` | DesignSpec schema, deterministic baseline extractor/emitter, contained gateway, P6 dataset/eval helpers. |
| `packages/design` | Creative extension (`weave_design`): motif masks, lowering/limitations, realization, `DesignPreview`, `DesignSession`. |
| `packages/visualization` | Shared visualization helpers. |
| `apps/api` | FastAPI `/api/v1` REST + WebSocket, persistence, artifact store, orchestration, exports, backup, hardening middleware; see `apps/api/README.md`. |
| `apps/web` | React 19 + TypeScript + Vite frontend (landing, about, guided demo, samples, designs, studio), clay character cast, 3D loom, tests; see `apps/web/README.md`. |
| `ml/` | Dataset generation, training configs/scripts, evaluation harness, Colab/Kaggle tooling, committed reports/manifests; see `ml/README.md` and `ml/training/COLAB_TRAINING.md`. |
| `tests/` | Python suites for domain/dsl/compiler/patterns/validation/drafts/simulator/golden/language/design/training/api/hardening. |
| `scripts/` | `demo.py`, `benchmark.py`, `reproducibility_check.py`, `check_docs.py`. |
| `plans/`, `DESIGN.md` | Planning roadmap and frontend design/motion reference (`plans/IMPLEMENTATION_ROADMAP.md`, `DESIGN.md`). |
| `artifacts/` | Gitignored local SQLite DBs, artifact store, demo/benchmark/backup scratch. |

## Guardrails

- **Model containment:** prompts, DSL, model output and uploaded artifacts are
  untrusted; deterministic schema, parser, semantic, validator and capability
  checks are final. The deterministic DSL emitter is the guaranteed production
  path.
- **No silent simplification:** ambiguities produce clarifications or explicit
  assumptions; unsupported requests and unrealizable creative placements
  produce structured items/limitations, never fabricated outputs.
- **D-09 thresholds are unchanged.** Hardware or cloud compute never lowers
  validation or acceptance thresholds; synthetic, curriculum and
  assistant-authored diagnostics are never acceptance-eligible.
- **Human data:** never fabricated, relabelled or uploaded. Human evidence/A1
  acceptance and DR-01..DR-10 domain review are Deferred (future scope) per
  D-22; textile formulas/goldens remain provisional.
- **Cloud policy (D-20, amended 2026-12-24):** optional synthetic-only
  LoRA/QLoRA training and evaluation sweeps via Colab and Kaggle T4 x2 under
  strict guardrails; no human/private data, secrets, tokens or hosted runtime
  inference; no full fine-tuning/from-scratch; 7B+ needs a separate owner
  decision; Modal/Azure not approved.
- **Repository hygiene:** never commit secrets, API keys, tokens, model
  weights/adapters, checkpoints, raw datasets or generated artifacts. Keep the
  deterministic core independent of database, API, frontend and model SDKs.
- **Deterministic invariants:** artifact immutability, canonical JSON/SHA-256
  identity without timestamps, content-addressed verified storage, append-only
  versions, atomic simulator commits and no partial picks.
- **Frontend authority:** the browser gives immediate feedback only;
  authoritative validation/simulation state comes from the backend. WebGL
  absence never blocks inspection (SVG/text fallback).

## License

MIT — see [LICENSE](LICENSE).
