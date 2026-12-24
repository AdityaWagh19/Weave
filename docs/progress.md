# WEAVE — Progress Dashboard

Living status tracker. Update after each task/phase with evidence links. Status
values: `Not started`, `In progress`, `Blocked`, `Done`, `Deferred`.

**Last updated: 2026-12-25.** **P0–P9 are Done for the local R1 release
candidate `0.1.0`**, which will be tagged `v0.1.0-rc1` after the P9 commit.
P7 visualization is Done (commits `8e8baeb`, `4aa04b9`); P8 backend
implementation is Done (commit `9c11555`, local SQLite evidence; PostgreSQL/
Docker not executed); P9 hardening/acceptance is Done for the local release
candidate (P9 changes are in the working tree pending commit/tag). P6 is Done
as a phase: the deterministic language path is authoritative and the SLM/
front-end diagnostic experiment is closed as synthetic diagnostic only and not
selected for product/default/authority. A1 acceptance/human data/DR-01..DR-10
domain review remain Deferred (future scope) per D-22 and are not claimed.
Full P6 evidence lives in [`p6-dataset-and-evaluation.md`](p6-dataset-and-evaluation.md),
[`p6-model-card.md`](p6-model-card.md) and [`p6-language-gateway.md`](p6-language-gateway.md).
P9 evidence lives in [`release-checklist.md`](release-checklist.md),
[`benchmark-report.md`](benchmark-report.md), [`security-audit.md`](security-audit.md),
[`reproducibility-report.md`](reproducibility-report.md),
[`acceptance-evidence.md`](acceptance-evidence.md) and
[`release-notes.md`](release-notes.md).

## 1. Current state

| Item | Status | Notes |
|---|---|---|
| Source SRS analysis and documentation baseline | Done | SRS reviewed; requirements, decisions, architecture, plans and living docs in `docs/`/`plans/`; root README is the entry point. |
| Decision register | Done | All R1 decisions D-01..D-17 confirmed 2026-12-15; Q-01..Q-19 resolved (Q-19 amended by D-20). D-18/D-19 creative layer (2026-12-21, implemented and tested, commit `a53bf53`); D-20 optional cloud-assisted synthetic-only training (2026-12-21; amended 2026-12-24 for Kaggle Notebooks T4 x2); D-21 expanded creative dataset + consistent Qwen2.5-Instruct 0.5B/1.5B/3B strategy (2026-12-21); D-22 deferral of human evidence/domain review, 3B pause and Groq/Gemini front-end diagnostic (2026-12-24). See [`decisions.md`](decisions.md). |
| Environment and training profile | Done | [`environment-and-training-profile.md`](environment-and-training-profile.md): measured 8 GB RAM / GTX 1650 4 GB; local-first training default/fallback; D-20/D-21 synthetic-only cloud policy; D-22 deferrals. |
| P0–P5 deterministic core | Done | P0 domain contract/golden corpus/CI; P1 DSL/compiler/IR/CLI; P2 pattern engine; P3 validation engine; P4 drafts/loom mapping; P5 discrete-event simulator. Evidence pages [`p0-foundation.md`](p0-foundation.md)–[`p5-simulator.md`](p5-simulator.md). |
| Creative weaving layer (`weave-design`) | Done | D-18/D-19 additive creative DesignSpec/DSL/IR fields, motif masks, lowering/capability limitations, realization, `DesignPreview`/SVG and `DesignSession`; implemented and tested in commit `a53bf53`. See [`decisions.md`](decisions.md) D-18/D-19 and [`p6-language-gateway.md`](p6-language-gateway.md). |
| P6 deterministic language path | Done | DesignSpec baseline extraction, deterministic DSL emitter, contained gateway, clarification/unsupported handling, creative layer/session; authoritative R1 path. |
| P6 SLM/front-end diagnostics | Done as synthetic diagnostic only; not selected | Local v10 adapter diagnostic on assistant-authored v1 set; D-21 datasets `p6-creative-v2` (17,355 synthetic records) and `p6-creative-independent-v1` (680 prompts), Colab/Kaggle tooling; 0.5B/1.5B triage, full 1.5B run (validation passed all quality checks except latency; independent failed exact_match and latency_p95), paused 3B at synced step-200 checkpoint, Groq/Gemini front-end diagnostic and official hybrid evaluation (both Gemini and hybrid failed D-09 gates and 85–90% target). Reports/provenance committed (latest `b9c80b1`); no active Kaggle runs. See canonical [`p6-dataset-and-evaluation.md`](p6-dataset-and-evaluation.md) and [`p6-model-card.md`](p6-model-card.md). |
| Human evidence, A1 acceptance, DR-01..DR-10 domain review | Deferred (future scope) | D-22 (owner, 2026-12-24): human-reviewed seeds (0/300–600), human-authored held-out prompts (0/150–300), A1 acceptance evidence and DR-01..DR-10 domain review are not current-phase blockers; A1 acceptance is not claimed/passed; human data is never fabricated or uploaded; textile claims remain provisional. |
| P7 visualization | Done (2026-12-25; commits `8e8baeb`, `4aa04b9`) | React 19/Vite workspace in `apps/web`; Geniestudio light design system from root `DESIGN.md`, `tokens.json`, `variables.css`, `theme.css`, `inspo.mp4`; GSAP/ScrollTrigger, Motion, Lenis (landing only), Three.js/R3F/Drei 3D clay loom, Radix, Lucide; landing/gallery/live studio/designs routes; 2D Canvas matrix (fill container, repeat/expanded, zoom/pan/fit, validation highlights, selection/inspector, accessible table, viewport-culled cell cache/fast raster for 256×256); synchronized draft panels; validation/artifact inspectors; WebSocket simulation sync (snapshot+ordered events, duplicate/stale guards, `after_sequence` reconnect, REST controls); non-WebGL SVG/text fallback. Build passes; 9 Vitest + 5 Playwright E2E pass; visual screenshots reviewed; A7 local evidence complete. |
| P8 integration/API/persistence/exports | Done (implementation commit `9c11555`; local SQLite evidence) | FastAPI, persistence, artifact store, orchestration, WebSocket, exports, backup/restore, integrity tests; 54 API tests pass locally on SQLite fallback + filesystem store; PostgreSQL-compatible DDL/Alembic verified. Documented limitation: Docker/PostgreSQL runtime not executed; D-14 local/trusted boundary/no auth. See [`reproducibility-report.md`](reproducibility-report.md) and [`acceptance-evidence.md`](acceptance-evidence.md). |
| P9 hardening/performance/acceptance | Done (local release candidate 0.1.0; P9 changes pending commit/tag `v0.1.0-rc1`) | Python 951 passed; frontend build passes + 9 Vitest + 5 Playwright E2E (separate counts); NFR-PERF-01..07 pass/measured (08 N/A); security audit + medium streamed-body-limit fix; reproducibility/backup/restore executed with matching hashes; release checklist/demo/operator/release notes/acceptance evidence complete. A1 Deferred/not claimed; G9/G10 complete for local RC with documented limitations. See linked P9 docs above. |

## 2. Phase status

Plan phases P0–P9 are from `../plans/` and differ from SRS §20.1 numbering; see
[`../plans/IMPLEMENTATION_ROADMAP.md`](../plans/IMPLEMENTATION_ROADMAP.md) §1.1.

| Phase | Status | Evidence | Blocker |
|---|---|---|---|
| P0 — Domain contract & foundation | Done | [`p0-foundation.md`](p0-foundation.md), [`model-spike.md`](model-spike.md), [`parser-spike.md`](parser-spike.md), [`domain-review-checklist.md`](domain-review-checklist.md), `tests/domain`, `tests/dsl`, `tests/golden`, `ml/spike` | — (DR-01..DR-10 domain review Deferred (future scope), D-22; claims provisional) |
| P1 — DSL, compiler & IR | Done | [`p1-compiler-ir.md`](p1-compiler-ir.md), [`language-and-ir.md`](language-and-ir.md), `tests/compiler`, `tests/golden/ir` | — |
| P2 — Pattern engine | Done | [`p2-pattern-engine.md`](p2-pattern-engine.md), `tests/patterns`, `tests/golden/structures.json`, `packages/patterns` | — (DR-01..DR-10 Deferred (future scope), D-22; claims provisional) |
| P3 — Validation engine | Done | [`p3-validation-engine.md`](p3-validation-engine.md), [`validation-and-drafting.md`](validation-and-drafting.md), `tests/validation` (238 tests), `tests/golden/validations.json` (15 report cases), `packages/validation` | — (DR-01..DR-10 Deferred (future scope), D-22; claims provisional) |
| P4 — Draft generation & loom mapping | Done | [`p4-draft-generation.md`](p4-draft-generation.md), [`validation-and-drafting.md`](validation-and-drafting.md), `tests/drafts` (81 tests), `tests/golden/p4-drafts.json` (5 golden drafts + capability failure), `packages/drafts` | — (DR-01..DR-10 Deferred (future scope), D-22; claims provisional) |
| P5 — Digital loom simulator | Done | [`p5-simulator.md`](p5-simulator.md), [`workflows.md`](workflows.md) §6, `tests/simulator` (47 tests), `tests/golden/p5-simulations.json` (2 full traces + fault), `packages/simulator` | — (DR-01..DR-10 Deferred (future scope), D-22; claims provisional) |
| P6 — NL intelligence & SLM | Done (2026-12-24) | [`p6-language-gateway.md`](p6-language-gateway.md), [`p6-dataset-and-evaluation.md`](p6-dataset-and-evaluation.md), [`p6-model-card.md`](p6-model-card.md), [`p6-operations-privacy.md`](p6-operations-privacy.md), `packages/language`, `ml/`; deterministic path authoritative (D-07); SLM/front-end diagnostic closed as synthetic only, not selected (D-21/D-22) | None for phase completion; A1 acceptance/human data/DR-01..DR-10 domain review Deferred (future scope) per D-22; 3B paused pending owner stop/go |
| P7 — Visualization | Done (2026-12-25; commits `8e8baeb`, `4aa04b9`) | `apps/web` workspace (design/motion stack, routes, 2D matrix/draft/validation/artifact views, 3D clay loom, WebSocket sync, non-WebGL fallback); `pnpm --dir apps/web build` passes; 9 Vitest + 5 Playwright E2E pass; visual screenshots reviewed; NFR-PERF-06/07 measured in [`benchmark-report.md`](benchmark-report.md) and [`acceptance-evidence.md`](acceptance-evidence.md) | None (headless/SwiftShader perf caveat and no physical-GPU profile documented) |
| P8 — Integration, persistence, API & exports | Done (implementation commit `9c11555`; local SQLite evidence) | `apps/api` FastAPI/persistence/artifact store/orchestration/WebSocket/exports/backup/restore; 54 API tests + P9 repro/demo executed locally; PostgreSQL-compatible DDL/Alembic verified | Documented limitation: Docker/PostgreSQL runtime not executed; D-14 local/trusted boundary/no auth (G9 complete for local RC) |
| P9 — Hardening, performance & acceptance | Done as local release candidate 0.1.0 (2026-12-25; pending P9 commit/tag `v0.1.0-rc1`) | [`release-checklist.md`](release-checklist.md), [`benchmark-report.md`](benchmark-report.md), [`security-audit.md`](security-audit.md), [`reproducibility-report.md`](reproducibility-report.md), [`acceptance-evidence.md`](acceptance-evidence.md), [`demo-guide.md`](demo-guide.md), [`operator-guide.md`](operator-guide.md), [`release-notes.md`](release-notes.md) | Local scope closed; out-of-local-scope follow-ups: PostgreSQL/Docker/clean-machine execution, public-deployment auth/security review, physical-GPU browser profile, full frontend dependency-license audit, deferred A1/human data per D-22 |

## 3. Acceptance gate status

| Gate | Status | Evidence |
|---|---|---|
| A1 Language | Deferred (future scope); A1 acceptance not claimed/passed | P6 Done as a phase; deterministic language path authoritative; SLM/front-end diagnostic closed/not selected. Thresholds confirmed (D-09, unchanged). Human-authored held-out (0/150–300), human-reviewed seeds (0/300–600), A1 acceptance evidence and DR-01..DR-10 domain review deferred to future scope out of current-phase gating (D-22, 2026-12-24); synthetic/curriculum/assistant-authored diagnostics are not acceptance-eligible and human data is never fabricated/uploaded. Canonical evidence: [`p6-dataset-and-evaluation.md`](p6-dataset-and-evaluation.md), [`p6-model-card.md`](p6-model-card.md). |
| A2 Compiler | Evidence complete (local) | Golden DSL → canonical IR bytes/hash, negative diagnostics, limits and CLI tests; [`p1-compiler-ir.md`](p1-compiler-ir.md). Textile claims provisional; DR-01..DR-10 Deferred (future scope), D-22. |
| A3 Pattern engine | Evidence complete (local) | 12 golden structure records, 5 golden DSL artifacts, 215 pattern test cases and 64×64 benchmark evidence in [`p2-pattern-engine.md`](p2-pattern-engine.md) and [`benchmark-report.md`](benchmark-report.md). Textile claims provisional; DR-01..DR-10 Deferred, D-22. |
| A4 Validation | Evidence complete (local) | 14 pattern-scope rules, immutable hash-linked/versioned reports, 15 golden reports and 256×256 benchmark in [`p3-validation-engine.md`](p3-validation-engine.md) and [`benchmark-report.md`](benchmark-report.md). Textile claims provisional; DR-01..DR-10 Deferred, D-22. |
| A5 Draft | Evidence complete (local) | D-05 signature grouping, heddle splitting, canonical lift plan, immutable `DraftArtifact`, reconstruction and capability rules, golden corpus and 256×256 benchmark in [`p4-draft-generation.md`](p4-draft-generation.md) and [`benchmark-report.md`](benchmark-report.md). Textile claims provisional; DR-01..DR-10 Deferred, D-22. |
| A6 Simulator | Evidence complete (local) | Six-operation state machine, atomic `BEAT_UP` commit, commands, ordered events, snapshots/replay, faults, `VAL-SIM-001..003`, golden traces and 100-pick benchmark in [`p5-simulator.md`](p5-simulator.md) and [`benchmark-report.md`](benchmark-report.md). Textile claims provisional; DR-01..DR-10 Deferred, D-22. |
| A7 Visualization | Evidence complete (local) | P7 commits `8e8baeb`/`4aa04b9`; 2D/draft/validation/artifact inspectors, 3D clay loom, WebSocket state sync, non-WebGL fallback, accessibility table; build passes; 9 Vitest + 5 Playwright E2E pass; visual screenshots reviewed; NFR-PERF-06 15.12 s request / 160.8 ms zoom / 228.8 ms fit; NFR-PERF-07 60.16 FPS (headless Chromium/SwiftShader caveat; no physical-GPU profile). See [`acceptance-evidence.md`](acceptance-evidence.md), [`benchmark-report.md`](benchmark-report.md). |
| A8 Reproducibility | Evidence complete (local) | [`reproducibility-report.md`](reproducibility-report.md): offline hash reproduction and backup → fresh restore → re-simulate matched (`55f79aad…4c16` / matrix `01e2b8c1…28c9`); versions frozen in [`release-checklist.md`](release-checklist.md); automated backup/restart tests in `tests/api`. |
| G9 Integration/data (derived) | Complete for local release candidate (documented limitations) | P8 commit `9c11555`, 54 API tests, 951 Python suite, demo/repro/backup-restore executed; P7 live API/WebSocket E2E in 5 Playwright tests. Limitations: SQLite fallback + filesystem store tested; PostgreSQL-compatible DDL/Alembic verified but Docker/PostgreSQL runtime not executed; D-14 local/trusted boundary/no auth; no public deployment claim. See [`acceptance-evidence.md`](acceptance-evidence.md). |
| G10 Quality/ops (derived) | Complete for local release candidate (documented limitations) | [`benchmark-report.md`](benchmark-report.md): NFR-PERF-01..07 pass/measured, 08 N/A; [`security-audit.md`](security-audit.md): one medium streamed-body-limit fix + tests, no open high-severity findings; Python 951 passed + frontend build/9 Vitest/5 Playwright; Ruff/mypy/docs clean; docs/demo/operator/release notes added. Limitations: clean-machine/Docker/PostgreSQL execution, public-deployment auth and physical-GPU/full frontend license audit remain out of local scope. |

## 4. Decision and verification snapshot

All R1 decisions and D-18/D-19/D-20/D-21/D-22 are **Confirmed** and recorded in
[`decisions.md`](decisions.md); Q-01..Q-19 are resolved. D-20 (2026-12-21,
amended 2026-12-24 for Kaggle Notebooks T4 x2 alongside Colab tooling/fallback)
approves optional cloud-assisted LoRA/QLoRA training and synthetic-only
evaluation sweeps for synthetic/curriculum data only; local-only remains
default/fallback, local inference is first-class and D-09 thresholds are
unchanged. D-22 (owner, 2026-12-24) defers human evidence/A1 acceptance and
DR-01..DR-10 domain review to future scope, records the 3B pause at the synced
step-200 checkpoint (resumable; no 3B result; pending owner stop/go), and
records the Groq/Gemini front-end diagnostic as synthetic diagnostic only.

Verification snapshot (2026-12-25, P9 local release candidate): **Python 951
passed** (54 API tests, 4 new `tests/hardening` tests; core packages/golden/
language/design/training); **frontend separately: production build passes,
9 Vitest tests pass (3 files), 5 Playwright E2E tests pass** against live API +
Vite + WebSocket; visual screenshots reviewed (landing, studio, gallery,
matrix, 3D loom). Frontend tests are not added to the Python 951 count. Ruff,
strict mypy (80 core source files) and `scripts/check_docs.py` (47 Markdown
files) are clean. Golden data was not changed/regenerated. NFR-PERF-01..07
pass/measured on the reference environment (01–05 benchmark medians/p95,
06–07 headless Chromium/SwiftShader); NFR-PERF-08 not applicable. A1 remains
Deferred/not claimed; A7/A8 evidence complete local; G9/G10 complete for the
local release candidate with documented limitations. See
[`acceptance-evidence.md`](acceptance-evidence.md),
[`benchmark-report.md`](benchmark-report.md),
[`security-audit.md`](security-audit.md),
[`reproducibility-report.md`](reproducibility-report.md) and
[`release-notes.md`](release-notes.md). Local housekeeping (not tracked
evidence) earlier removed ~535 MB of caches, `ml/out/kaggle` staging, duplicate
Colab adapter chunks and scratch files; committed reports/provenance, the 3B
step-200 checkpoint, the 1.5B adapter and
`ml/out/smoke-eval-creative-v1-validation.json` were preserved.

## 5. Next actions

1. **Tag the local release candidate:** commit the pending P9 changes and apply
   the local tag `v0.1.0-rc1`; verify `scripts/check_docs.py`, Ruff, mypy,
   Python tests and `pnpm --dir apps/web build`/`test`/`test:e2e` on the tagged
   tree. This is the only remaining release-candidate action.
2. **Post-RC / out-of-local-scope follow-ups:** run PostgreSQL + Docker Compose
   in a Docker-enabled environment; clean-machine install; public-deployment
   auth/TLS/per-project authorization/shared limits review (D-14); physical-GPU
   browser performance profile and full frontend dependency/license review.
3. **Closed P6 record:** keep the deterministic language path authoritative and
   the SLM/front-end diagnostic closed as synthetic diagnostic only/not selected;
   no active Kaggle runs remain. 3B stays paused at
   `ml/out/colab/p6-creative-qwen3b-qlora-v2/synced/checkpoints/step-200`
   (preserved; resumable; pending owner stop/go; no 3B result). Do not resume or
   stop 3B permanently without owner direction.
4. **Deferred future scope (not current-phase blockers):** human-reviewed seeds
   (0/300–600), human-authored held-out prompts (0/150–300), A1 acceptance
   evidence and DR-01..DR-10 domain review (D-22). When resumed, use
   [`../ml/data_generation/HUMAN_DATA.md`](../ml/data_generation/HUMAN_DATA.md)
   and [`domain-review-checklist.md`](domain-review-checklist.md); never upload,
   fabricate or relabel human data, and keep textile claims provisional.
5. **Training/evaluation policy:** local-only remains default/fallback (D-17);
   optional cloud synthetic-only runs follow D-20 as amended (Colab tooling
   fallback plus Kaggle Notebooks T4 x2; never human data/private data/secrets/
   API keys/Kaggle or OAuth tokens; credentials outside repo; private
   datasets/kernels with manifest/hash verification; retention/cleanup; no full
   fine-tune or from-scratch; 7B+ separate owner decision).

## 6. Update rules

- Link evidence (test report, benchmark, commit, artifact hash) rather than
  writing "done" without proof.
- Mark a phase `Done` only when its completion criteria and required tests pass.
- If a decision changes, update `decisions.md`, requirements, design docs and the
  affected plans in the same change.
- Never mark an acceptance gate passed while its evidence is missing.
  Synthetic/curriculum/assistant-authored diagnostic data are not
  acceptance-eligible; human data and DR-01..DR-10 domain review are Deferred
  (future scope) per D-22 and A1 acceptance is not claimed/passed.
- Hardware limits may change the training method/model size, never the R1
  functional scope or validation strictness. D-09 thresholds are unchanged.
