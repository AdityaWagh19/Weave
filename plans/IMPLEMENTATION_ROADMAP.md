# WEAVE — Implementation Roadmap

Status: R1 execution plan. The decision register was confirmed on 2026-12-15. The
SRS's 16-week table (§20.2) is indicative, not a contractual schedule. This roadmap prioritizes the deterministic
vertical slice before the SLM and 3D work, consistent with SRS §20.4.

**Phase execution status (2026-12-25):** P0–P6 Done (P6 Done as a phase: deterministic language path implemented/tested and authoritative; SLM/front-end diagnostic closed as synthetic diagnostic only and not selected for product/default/authority; reports/provenance committed, latest `b9c80b1`; no active Kaggle runs remain; 3B paused pending owner stop/go; A1 acceptance/human data/DR-01..DR-10 domain review Deferred future scope per D-22); **P7 visualization Done (commits `8e8baeb`/`4aa04b9`); P8 integration/API/persistence Done (commit `9c11555`, local SQLite evidence; PostgreSQL/Docker not executed); P9 hardening/acceptance Done as local release candidate `0.1.0`** (will be tagged `v0.1.0-rc1` after the P9 commit). Local evidence: Python 951 passed (54 API, 4 hardening), frontend build passes + 9 Vitest + 5 Playwright E2E (separate), NFR-PERF-01..07 pass/measured, security audit closed medium fix, reproducibility matched; see [`../docs/progress.md`](../docs/progress.md), [`../docs/release-checklist.md`](../docs/release-checklist.md), [`../docs/acceptance-evidence.md`](../docs/acceptance-evidence.md). Limitations: PostgreSQL/Docker/clean-machine execution and public-deployment auth out of local scope; A1/DR deferred per D-22.

## 1. Guiding sequence

```text
P0  Domain contract + engineering foundation
P1  DSL → AST → semantic → canonical IR
P2  Pattern engine (structures + transformations)
P3  Validation engine (matrix/repeat/float/symmetry/conflicts)
P4  Draft generation + loom mapping + reconstruction
P5  Discrete-event loom simulator + replay
      ── deterministic vertical slice complete ──
P6  NL front end + SLM dataset/training/evaluation (DONE as a phase 2026-12-24; deterministic path authoritative; SLM/front-end diagnostic closed/not selected)
P7  Visualization (DONE 2026-12-25; commits 8e8baeb/4aa04b9; local RC evidence)
P8  Integration: API, PostgreSQL, artifact store, exports, orchestration (DONE implementation 9c11555; local SQLite evidence; Postgres/Docker not executed)
P9  Hardening: regression, performance, security, acceptance, release candidate (DONE as local release candidate 0.1.0 / v0.1.0-rc1 after commit)
```

Reordering notes:

- P6 is shown after P5 for clarity, but its dataset/schema/benchmark work can start
  after P1's DesignSpec/IR contracts are stable. It must not block P2–P5.
- P7's 2D matrix/draft panels can prototype after P2/P3, but synchronization needs
  P5 and the API/event contract (part of P8). Build the component library early,
  integrate late.
- P8 is not "just wiring": it owns persistence, API contracts, session management
  and exports, which are R1 requirements. Start its schema/contract work in P1/P5
  and finish here.
- P9 is a real phase, not a buffer: acceptance evidence, performance and security
  cannot be reliably done as an afterthought.
- P6 is bounded by the measured compute envelope in
  `../docs/environment-and-training-profile.md` and D-17; local-only remains the
  default/fallback. D-20 (2026-12-21) approved optional cloud-assisted LoRA/QLoRA
  training and synthetic-only evaluation sweeps via Google Colab
  (existing tooling/fallback) for synthetic/curriculum data only, and its dated
  2026-12-24 amendment adds Kaggle Notebooks T4 x2 (approx. 30 GPU-h/week, 12h
  sessions) for long synthetic-only runs under the same guardrails; local
  training/inference remain default/fallback, human data/secrets/API keys/
  Kaggle-OAuth tokens are never uploaded, D-09 thresholds are unchanged, and
  7B+ still requires a separate owner decision. D-22 (owner, 2026-12-24) deferred
  human-reviewed seeds, human-authored held-out prompts, A1 acceptance evidence
  and DR-01..DR-10 domain review to future scope (not current-phase blockers; A1
  acceptance not claimed/passed). P6 is Done as a phase (2026-12-24): the
  deterministic language path (DesignSpec baseline extraction, deterministic DSL
  emitter, contained gateway, clarification/unsupported handling, creative
  layer/session) is authoritative; the SLM/front-end diagnostic experiment is
  closed as synthetic diagnostic only and not selected for product/default/
  authority (full 1.5B failed quality gates; Gemini/hybrid failed D-09 gates and
  the 85–90% target; reports/provenance committed through `b9c80b1`; no active
  Kaggle runs; 3B paused at the synced step-200 checkpoint, resumable, no 3B
  result, pending owner stop/go). Synthetic diagnostics are not acceptance
  evidence; canonical metrics/provenance are in
  `../docs/p6-dataset-and-evaluation.md` and `../docs/p6-model-card.md`. Do not
  remove R1 features.

### 1.1 Phase numbering

Plan phases P0–P9 are **not identical** to the SRS §20.1 phase IDs. The mapping is:

| SRS §20.1 phase | Plan phase | Difference |
|---|---|---|
| P0 Domain specification | P0 | Same |
| P1 DSL and compiler | P1 | Same |
| P2 Pattern engine | P2 | Same |
| P3 Validation | P3 | Same |
| P4 Draft generation | P4 | Same |
| P5 SLM | **P6** | Moved after the deterministic slice |
| P6 Loom simulator | **P5** | Moved before SLM/visualization |
| P7 Visualization | P7 | Same |
| P8 Integration | P8 | Same |
| — (final regression/performance/documentation) | **P9** | Split from SRS P8 into a dedicated hardening phase |

Whenever a document cites a phase, it uses plan numbering unless it explicitly says
"SRS Pn". This avoids reading "P5" as the SRS SLM phase when the plan means the
simulator.

## 2. Phase dependency graph

```mermaid
flowchart LR
  P0[P0 Domain/foundation] --> P1[P1 DSL/compiler/IR]
  P1 --> P2[P2 Patterns]
  P2 --> P3[P3 Validation]
  P3 --> P4[P4 Drafts]
  P4 --> P5[P5 Simulator]
  P1 -.-> P6[P6 NL/SLM]
  P2 -.-> P6
  P3 -.-> P7[P7 Visualization]
  P5 --> P7
  P5 --> P8[P8 Integration/API/persistence]
  P6 --> P8
  P7 --> P8
  P2 -.-> P8
  P8 --> P9[P9 Hardening/acceptance]
  P9 --> R1[R1 release candidate]
```

Solid arrows are hard dependencies; dotted arrows are early-start/parallel
information dependencies.

## 3. Milestones

| Milestone | Exit condition | Phases |
|---|---|---|
| M0 — Domain contract | Coordinate/float/repeat/draft/DSL decisions recorded; golden examples reviewed; repo/CI builds | P0 |
| M1 — Compiler | Valid golden DSL compiles to canonical IR; invalid programs diagnose with spans; hash stable | P1 |
| M2 — Pattern engine | Every frozen R1 structure has golden matrix/repeat/float metadata | P2 |
| M3 — Validation | Positive/negative corpus passes, including cyclic float and symmetry | P3 |
| M4 — Executable draft | Draft reconstructs source matrix; capability failures diagnosed | P4 |
| M5 — Simulation backend | Valid draft executes to completion; final matrix matches; illegal transitions fault safely | P5 |
| M5.5 — Deterministic vertical slice | Manual twill DesignSpec → DSL → IR → matrix → draft → simulation → equality, no SLM/3D | P1–P5 |
| M6 — NL-to-DSL | Held-out evaluation meets approved thresholds; containment verified | P6 |
| M7 — Interactive demo | 2D/3D synchronized visualization; pause/step/reconnect | P7 |
| M8 — Integrated R1 | API/DB/artifact/exports end-to-end; reload/reproduce; recovery | P8 |
| M9 — R1 release candidate | A1–A8 + G9/G10 evidence; benchmarks/security/docs complete | P9 |

The SRS's M4 (NL-to-DSL) is deliberately later than the deterministic slice; this
reduces the risk of building a model pipeline on unstable contracts.

## 4. Horizontal workstreams

| Workstream | Phases | Notes |
|---|---|---|
| Domain/golden data | P0, P2, P3, P9 | Domain reviewer required; golden data grows with each structure/rule. |
| Deterministic core | P1–P5 | Critical path; keep pure/testable. |
| ML/data | P6 (spike in P0) | Offline training; no request-time dependency for deterministic stages. |
| Frontend | P7 (prototype earlier) | 2D first, 3D simplified; sync after P5. |
| Persistence/API | P1/P5 contracts, P8 implementation | Artifact schemas/hashes must be stable before tables/endpoints freeze. |
| Testing/quality | Every phase, P9 consolidation | Golden/property/negative tests accumulate; do not defer. |
| Docs/decisions | Every phase | Update decision register and progress. |

## 5. Requirement coverage map

| Requirement group | Phases |
|---|---|
| FR-NLP, DR-NLP | P6 |
| FR-DSL, DR-DSL | P1 |
| FR-IR, DR-IR | P1 (pattern linkage in P2) |
| FR-PAT, DR-PAT | P2 |
| FR-VAL, DR-VAL | P3 |
| FR-COR, DR-COR | Deferred by D-15/Q-18 owner waiver; no P3/P8 implementation |
| FR-DRF, DR-DRF | P4 |
| FR-SIM, DR-SIM | P5 |
| FR-VIZ, DR-VIZ | P7 |
| FR-DAT, DR-DAT | P8 |
| FR-EXP, DR-EXP | P8/P9 |
| DR-API, DR-SEC, DR-OBS | P8/P9 |
| NFR-PERF | P9 (benchmarks throughout) |
| NFR-RELIABILITY/MAINTAINABILITY/PORTABILITY | Every phase, P9 verification |
| A1–A8 | P1–P7 exit + P9 evidence |
| G9/G10 | P8/P9 |

## 6. Decision baseline

All decisions D-01..D-17 and questions Q-01..Q-19 were confirmed by the project
owner on 2026-12-15. There are no decision gates blocking P0–P9. The table records
where each group is applied; the remaining obligations are evidence (domain
review, golden matrices, benchmark results), not open choices.

| Group | Decisions | Used by |
|---|---|---|
| Domain conventions | D-01, D-02, D-03, D-05, D-11; Q-01..Q-04, Q-09, Q-13, Q-18 | P1 golden data/P2 structures/P3 rules/P4 drafting |
| Grammar | D-06, D-10; Q-08, Q-14, Q-15 | P1 parser freeze/P6 dataset |
| IR boundary | D-04 | P1 IR schema/P8 persistence/API |
| Model | D-07, D-08, D-09, D-17; Q-05, Q-06, Q-19 | P6 training/evaluation gate |
| Runtime/deployment | D-09 (A7), D-12, D-13, D-14, D-16; Q-07, Q-11, Q-12, Q-16, Q-17 | P7 2D/3D acceptance/P8 API/deployment/export freeze |
| Release thresholds | D-09, D-17 | P9 acceptance |

If implementation reveals a contradiction or a missing convention, stop and record
a decision change; do not silently pick a new convention.

## 7. Indicative schedule

This is a planning aid, not a commitment. It assumes a small team and a narrow R1
structure set.

| Weeks | Focus | Milestone |
|---|---|---|
| 1–2 | P0 domain/decisions, golden examples, repo/CI; model feasibility spike starts | M0 |
| 3–4 | P1 parser/semantic/IR + canonicalization | M1 |
| 3–5 | P6 dataset schema/generation design in parallel (not training yet) | — |
| 5–6 | P2 plain/twill/basket/satin + transforms + golden | M2 |
| 7–8 | P3 validation | M3 |
| 9–10 | P4 draft/mapping | M4 |
| 11–12 | P5 simulator | M5/M5.5 |
| 7–13 | P6 model training/eval/integration (parallel) | M6 |
| 13–14 | P7 2D/3D + sync | M7 |
| 15 | P8 API/DB/artifacts/exports | M8 |
| 16 | P9 regression/performance/security/acceptance | M9 |

Risk: the SLM and 3D can consume more than their windows. Protect the
deterministic slice; reduce structure breadth or defer `Should` features before
weakening validation. P6 starts with a 0.5B local LoRA run; a 1.5B QLoRA smoke test
decides whether the larger local candidate is viable. Training is local-first
(D-17/Q-19 as amended by D-20, which allows optional synthetic-only cloud-assisted
LoRA/QLoRA runs with guardrails). The deterministic DSL emitter is the reliability
path, not a reason to skip model evaluation (D-07).

## 8. Vertical slice definition (M5.5)

The first demonstrable end-to-end result must be a single manually supplied twill
DesignSpec:

1. Compile a twill DSL to IR.
2. Generate a known matrix (e.g., 2/2 twill 4×4/8×8).
3. Validate float/repeat (no violations for a valid case).
4. Generate threading/tie-up/treadling/lift plan for a small dobby profile.
5. Reconstruct the matrix from the draft and assert equality.
6. Simulate all picks; assert final matrix equality and ordered events.
7. Re-run with the same versions/options; assert identical hashes (excluding
   timestamps).

No SLM, no 3D, no PostgreSQL requirement for this slice (in-memory artifacts are
acceptable for the spike, but the artifact contracts must match the planned
schemas). This proves the core before integration.

## 9. Work that can run in parallel

- P6 dataset/schema/eval harness can start after P1's DesignSpec and IR contracts
  are stable; model training can run while P3–P5 are being implemented.
- P7 2D component development can start after P2/P3 artifact shapes are stable;
  3D geometry can be prototyped independently, but synchronization waits for P5.
- P8 database schema/migrations can be drafted once artifact schemas are stable;
  final routes wait for P5/P6/P7 outputs.
- Documentation/golden corpus grow continuously; do not leave them to P9.

## 10. Integration checkpoints

| Checkpoint | Checks |
|---|---|
| CP1 (after P1) | DSL→IR hash stable; invalid diagnostics; schema versions agreed. |
| CP2 (after P3) | IR→pattern→validation artifact chain consistent; golden corpus green. |
| CP3 (after P5) | Draft→simulation reconstruction/final equality; deterministic replay. |
| CP4 (after P6) | DesignSpec→DSL→IR path; model containment/negative tests; thresholds. |
| CP5 (after P7) | UI state sync, reconnect, 2D/3D fallback; no frontend authority. |
| CP6 (after P8) | API/DB/artifact/export/reload E2E; recovery. |
| CP7 (P9) | A1–A8/G9/G10 evidence; performance/security; release checklist. |

## 11. Release criteria summary

R1 is releasable only when:

- A1–A8 are evidenced; G9/G10 derived gates pass.
- The deterministic vertical slice and integrated E2E scenarios pass.
- Artifacts reload/reproduce under recorded versions.
- No confirmed decision is contradicted by a shipped claim, and no evidence
  obligation is silently omitted.
- Known limitations (textile conventions, non-physical 3D, supported structures)
  are documented.
- `docs/progress.md` reflects the actual state and evidence.
