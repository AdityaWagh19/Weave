# WEAVE — Progress Dashboard

Living status tracker. Update after each task/phase with evidence links. Status
values: `Not started`, `In progress`, `Blocked`, `Done`, `Deferred`.

Last updated: 2026-12-21 (P0 foundation + local model spike complete; P1
DSL/compiler/IR complete; P2 pattern engine complete; P3 validation engine
complete; P4 draft generation/loom mapping complete; P5 digital loom simulator
complete; P6 deterministic NL layer, grouped `p6-synthetic-v9` dataset pipeline,
contained local HF adapter, local 0.5B LoRA training, frozen evaluation harness,
model card and containment controls implemented; diagnostic D-09 gates pass on
the assistant-authored independent diagnostic set; human-authored held-out data
and A1 gate pending, so P6 remains in progress; domain review outstanding;
creative weaving layer (`weave-design`, D-18/D-19), creative baseline
extraction and creative dataset `p6-creative-v1` implemented and tested; full
local suite (838 tests), ruff, mypy and docs checks clean).

## 1. Current state

| Item | Status | Notes |
|---|---|---|
| Source SRS analysis | Done | SRS fully read (29 pages); requirements/decisions extracted. |
| Documentation baseline | Done | `docs/` and `plans/` created; root README is the single entry point. |
| Implementation plans | Done | Ten phase plans and roadmap. |
| Decision register | Done | All 17 R1 decisions confirmed by the project owner on 2026-12-15; Q-01..Q-19 resolved. D-18/D-19 creative-layer decisions recorded 2026-12-21 (implemented and tested); D-20 cloud-assisted training assessment is Proposed/not active and does not change D-17/Q-19. |
| Environment capability profile | Done | `environment-and-training-profile.md`; measured 8 GB RAM / GTX 1650 4 GB; local-only training confirmed. |
| Application implementation | In progress | P0 domain contract, golden corpus, artifact contract, parser and semantic checks implemented; P1 immutable IR, compiler orchestration, CLI and golden IR vectors implemented; P2 deterministic generators, transforms, immutable artifacts, golden/performance tests and evidence implemented; P3 deterministic validation rules, report/hash contract, draft/loom/simulation rule interfaces, golden validation corpus and performance evidence implemented; P4 deterministic signature-grouping drafts, versioned loom profiles, `VAL-DRF-*`/`VAL-LOOM-*` rules, golden+capability corpus, CLI and performance evidence implemented; P5 deterministic discrete-event dobby simulator with atomic beat-up commits, commands, events/snapshots/replay/reconnect, `VAL-SIM-*` rules, golden traces, CLI and performance evidence implemented; P6 deterministic NL instruction layer (DesignSpec schema/provenance/clarifications/unsupported, baseline extractor, canonical DSL emitter, contained gateway/ModelRun provenance/bounded repair), grouped synthetic dataset pipeline (`p6-synthetic-v9`, 3,647 records/265 groups), local-only Qwen2.5-0.5B LoRA adapter, frozen evaluation harness, model card and containment/rate/retry controls implemented; human-reviewed seeds/human-authored held-out prompts (D-17) and A1 acceptance gate outstanding; creative weaving layer implemented and tested (see row below). |
| Creative weaving layer (`weave-design`) | Done | D-18/D-19 additive optional creative fields in DesignSpec schema 1.0 (`application`, `physical_dimensions`, `colourways`, `motifs`, `panels`, `construction`), creative DSL declarations and optional IR `creative` section, model contract creative projection/target; non-creative canonical documents/DSL/IR omit creative fields/sections to preserve old bytes/hashes and P6 v9/v10 fixtures/evidence. `packages/design` (`weave_design`) implements deterministic motif masks (grid/stripes/checker/diamond/border; effects invert/warp_over/weft_over/keep), creative lowering onto base structure matrix (panel placement/tiling, unreferenced motifs tiled on fabric) with structured `CapabilityLimitation` reporting (panel clipping/out-of-bounds, motif clipping, validation/draft/loom/simulation failures), realization through existing PatternArtifact → validation → draft → simulation, higher-level deterministic `DesignPreview` + SVG renderer, and `DesignSession` state machine separate from the P5 loom simulator. Implemented and tested in `packages/design` and `tests/design`, plus `tests/language/test_language_creative.py`, `tests/language/test_language_creative_baseline.py`, creative baseline extraction in `baseline.py`, and creative dataset `p6-creative-v1` (`ml/data_generation/manifests/p6-creative-v1.manifest.json`; historical `p6-synthetic-v9` manifest/evidence preserved). Full local suite (838 tests), ruff, mypy and docs checks clean. |
| Domain expert review | Not started | Required before textile formulas/golden data are claimed as validated; checklist `domain-review-checklist.md` DR-01..DR-10 pending; not an open decision. |
| Repository/CI scaffold | Done | Python workspace, `apps/web` shell, docs validator and GitHub Actions CI. |
| Local model feasibility spike | Done | P0 T0.8; 0.5B baseline/LoRA smoke+benchmark, 1.5B/SmolLM2 NF4 benchmarks and 1.5B QLoRA smoke measured locally; see [`model-spike.md`](model-spike.md). No candidate meets D-09 yet; deterministic emitter remains authoritative; local-only (D-17). |
| P6 local model adaptation | In progress | Local-only Qwen2.5-0.5B-Instruct + LoRA trained/evaluated on grouped `p6-synthetic-v9`/assistant-authored independent diagnostic corpus; model card [`p6-model-card.md`](p6-model-card.md), dataset/evaluation [`p6-dataset-and-evaluation.md`](p6-dataset-and-evaluation.md). All D-09 diagnostic gates pass on the independent assistant-authored set; human-authored held-out evaluation/A1 gate pending; deterministic emitter authoritative (D-07/D-17). |

## 2. Phase status

Phase IDs below are **plan phases** from `../plans/` (P0–P9), not the SRS §20.1 IDs.
In particular, plan P5 is the simulator and plan P6 is the SLM; see
`../plans/IMPLEMENTATION_ROADMAP.md` §1.1 for the mapping.

| Phase | Status | Evidence | Blocker |
|---|---|---|---|
| P0 — Domain contract & foundation | Done | [`p0-foundation.md`](p0-foundation.md), [`model-spike.md`](model-spike.md), [`parser-spike.md`](parser-spike.md), [`domain-review-checklist.md`](domain-review-checklist.md), `tests/domain`, `tests/dsl`, `tests/golden`, `ml/spike` | — (textile domain review remains an evidence risk for P2/P3 exit) |
| P1 — DSL, compiler & IR | Done | [`p1-compiler-ir.md`](p1-compiler-ir.md), [`language-and-ir.md`](language-and-ir.md), `tests/compiler`, `tests/golden/ir` | — |
| P2 — Pattern engine | Done | [`p2-pattern-engine.md`](p2-pattern-engine.md), `tests/patterns`, `tests/golden/structures.json`, `packages/patterns` | — (textile domain-review evidence for the frozen D-11 formulas remains pending) |
| P3 — Validation engine | Done | [`p3-validation-engine.md`](p3-validation-engine.md), [`validation-and-drafting.md`](validation-and-drafting.md), `tests/validation` (238 tests), `tests/golden/validations.json` (15 report cases), `packages/validation` | — (textile domain-review evidence for the frozen claims remains pending) |
| P4 — Draft generation & loom mapping | Done | [`p4-draft-generation.md`](p4-draft-generation.md), [`validation-and-drafting.md`](validation-and-drafting.md), `tests/drafts` (81 tests), `tests/golden/p4-drafts.json` (5 golden drafts + capability failure), `packages/drafts`, `packages/validation/src/weave_validation/rules/draft_checks.py` | — (textile domain-review evidence for D-05/D-11 draft claims remains pending) |
| P5 — Digital loom simulator | Done | [`p5-simulator.md`](p5-simulator.md), [`workflows.md`](workflows.md) section 6, `tests/simulator` (47 tests), `tests/golden/p5-simulations.json` (2 full traces + fault), `packages/simulator`, `packages/validation/src/weave_validation/rules/simulation_checks.py` | — (textile domain-review evidence for D-05/D-11/D-13 claims remains pending) |
| P6 — NL intelligence & SLM | In progress | [`p6-language-gateway.md`](p6-language-gateway.md), [`p6-dataset-and-evaluation.md`](p6-dataset-and-evaluation.md), [`p6-model-card.md`](p6-model-card.md), [`p6-operations-privacy.md`](p6-operations-privacy.md), `tests/language`, `packages/language`, `ml/` | T6.1–T6.9 implementation, local 0.5B LoRA training and frozen diagnostic evaluation done; all D-09 diagnostic gates pass on the assistant-authored independent set (schema 0.975, exact supported 0.9375, E2E compile 0.950, clarification precision 0.923, latency p95 5.700 s; unsupported hallucinations 0/25, deterministic emitter 100%; `acceptance_eligible_human_heldout=false`); human-authored held-out/human-reviewed data absent (0/150–300 and 0/300–600); P6/A1 not complete. No cloud training, no threshold weakening. |
| Creative weaving layer (D-18/D-19 extension) | Done | `packages/design` (`weave_design`), `tests/design`, `tests/language/test_language_creative*.py`, `ml/data_generation/manifests/p6-creative-v1.manifest.json`, `packages/language`, `packages/dsl`, `packages/compiler`, `pyproject.toml`; `docs/decisions.md` D-18/D-19 | Implemented and tested for schema/DSL/IR creative extension, model contract, baseline creative extraction, motif masks, lowering/limitations, realization, DesignPreview/SVG and DesignSession; 838 tests plus ruff/mypy/docs checks pass; P6 v9 manifest/evidence preserved; new `p6-creative-v1` manifest added; API/frontend integration and interactive editing not part of this task. |
| P7 — Visualization | Not started | — | P2/P3/P5; frontend shell exists. Higher-level creative `DesignPreview`+SVG backend exists in `weave-design` (D-19) and is separate from the P7 2D/3D loom workspace. |
| P8 — Integration, persistence, API & exports | Not started | — | P1–P7. |
| P9 — Hardening, performance & acceptance | Not started | — | P8. |

## 3. Acceptance gate status

| Gate | Status | Evidence |
|---|---|---|
| A1 Language | In progress (blocked on human data) | Thresholds confirmed (D-09); deterministic instruction layer implemented ([`p6-language-gateway.md`](p6-language-gateway.md)); local 0.5B LoRA adapter trained/evaluated on grouped synthetic/assistant-authored diagnostic sets and passes all diagnostic D-09 gates on `p6-independent-eval-v1` ([`p6-dataset-and-evaluation.md`](p6-dataset-and-evaluation.md), [`p6-model-card.md`](p6-model-card.md)); human-authored held-out corpus (150–300) and human-reviewed seeds (300–600) required and absent (0/150–300 and 0/300–600); synthetic/curriculum/independent diagnostic data are not acceptance-eligible; local-only (D-17/Q-19), with D-20 cloud-assisted training only a Proposed, not-active assessment. |
| A2 Compiler | Evidence complete (local) | Golden DSL → canonical IR bytes/hash, negative diagnostics, limits and CLI tests; see [`p1-compiler-ir.md`](p1-compiler-ir.md). Textile claims remain provisional pending domain review. |
| A3 Pattern engine | Evidence complete (local) | Definitions implemented (D-11); 12 golden structure records, 5 golden DSL artifacts, 215 pattern test cases and 64×64 performance evidence in [`p2-pattern-engine.md`](p2-pattern-engine.md). Textile claims remain provisional pending domain review. |
| A4 Validation | Evidence complete (local) | 14 pattern-scope rules (`VAL-MAT/REP/FLT/SYM/CON`) implemented with immutable hash-linked/versioned reports, bounded findings, inconclusive-not-valid behavior, 15 golden positive/negative/inconclusive reports, property/negative tests and 256×256 performance (median ≈ 0.63 s, p95 ≈ 0.64 s ≤ 2 s) in [`p3-validation-engine.md`](p3-validation-engine.md). Textile claims remain provisional pending domain review. |
| A5 Draft | Evidence complete (local) | D-05 signature grouping, heddle splitting, canonical 1-based lift plan and one-treadle-per-pick realization, immutable hash-linked `DraftArtifact`, versioned bounded profiles/auto selection, reconstruction + `VAL-DRF-*`/`VAL-LOOM-*` verification, actionable capability errors, golden/capability corpus and 256x256 performance (median ~0.19 s, p95 ~0.19 s <= 5 s) in [`p4-draft-generation.md`](p4-draft-generation.md). Textile claims remain provisional pending domain review. |
| A6 Simulator | Evidence complete (local) | Six-operation phase state machine with phase/fault transitions, atomic commit only at `BEAT_UP` (no partial row before beat-up; whole row preserved after beat-up), commands pause/resume/step/reset/fast-forward/stop/run, strictly ordered events, snapshots/reconnect/deterministic replay, fault injection (disabled default, draft immutable), concrete `VAL-SIM-001..003` + invalid-never-completes report, golden plain/twill/fault traces, vertical-slice integration and 100-pick performance (median ~0.067 s step / 0.066 s accelerated; 606 events) in [`p5-simulator.md`](p5-simulator.md). Textile claims remain provisional pending domain review. |
| A7 Visualization | Not started | Reference scene confirmed (D-12); thresholds D-09. Higher-level creative `DesignPreview` + SVG backend in `weave-design` (D-19) is a separate creative layer deliverable, not A7 evidence. |
| A8 Reproducibility | Not started | Canonicalization confirmed (D-10). |
| G9 Integration/data (derived) | Not started | — |
| G10 Quality/ops (derived) | Not started | — |

Creative weaving layer (D-18/D-19) is an in-scope extension tracked in §1/§2,
not an A1–A8 gate; its tests and golden-hash regression checks pass locally. P6/A1 remains in progress, not passed: synthetic,
curriculum and assistant-authored independent diagnostic data are not
acceptance-eligible; real human-authored held-out (150–300) and human-reviewed
seeds (300–600) are required. D-20 (optional cloud-assisted training
assessment) is Proposed/not active and does not change D-17/Q-19.

## 4. Decision status

All 17 R1 decisions and the D-18/D-19 creative-layer decisions are recorded as
Confirmed; all questions Q-01..Q-19 are resolved (Q-19 remains: cloud/remote
training not approved). D-20 is **Proposed** and not active. See `decisions.md`
for the approval record and rationale.

| Decision | Status | Needed by |
|---|---|---|
| D-01 coordinate convention | Confirmed | P0/P1 |
| D-02 float semantics | Confirmed | P0/P3 |
| D-03 repeat semantics | Confirmed | P0/P1/P2 |
| D-04 IR/pattern split | Confirmed | P1/P2 |
| D-05 draft/treadle model | Confirmed | P0/P4 |
| D-06 DSL grammar | Confirmed (v1.0) | P1/P6 |
| D-07 SLM role | Confirmed | P6 |
| D-08 model/deployment | Confirmed (benchmark plan) | P6 |
| D-09 thresholds | Confirmed | P6/P7/P9 |
| D-10 units/canonicalization | Confirmed | P1/P8 |
| D-11 structure definitions | Confirmed | P0/P2 |
| D-12 3D abstraction | Confirmed | P7 |
| D-13 simulation model | Confirmed | P5/P8 |
| D-14 persistence/auth | Confirmed (single-user R1) | P8 |
| D-15 correction engine | Confirmed (deferred, owner waiver) | — |
| D-16 export envelope | Confirmed | P8 |
| D-17 compute/training envelope | Confirmed (local-only) | P0/P6 |
| D-18 creative DesignSpec/DSL/IR extension | Confirmed (creative layer, 2026-12-21; implemented and tested) | P6/creative layer |
| D-19 creative lowering, limitations, DesignSession, two-layer preview | Confirmed (creative layer, 2026-12-21; implemented and tested) | Creative layer/P7 |
| D-20 cloud-assisted training assessment | Proposed (not active; does not change D-17/Q-19) | None unless explicitly approved |
| Q-16 export priority conflict | Resolved (D-16) | P8 |
| Q-17 2D editor vs inspector scope | Resolved (D-12) | P7 |
| Q-18 correction scope conflict | Resolved (D-15) | — |
| Q-19 cloud GPU budget/provider | Resolved (D-17: not approved; D-20 proposes only an assessment) | P6 |

## 5. Next actions

1. Complete P6 acceptance evidence: have the owner/domain reviewer sign 300–600
   human-reviewed seeds (worksheet at `datasets/raw/p6-review-packet-v1/`) and
   author 150–300 independent human-authored held-out prompts using
   `ml/data_generation/HUMAN_DATA.md`; run the frozen evaluator on that set and
   record the real A1 decision. No cloud/7B/full fine-tune and no threshold
   weakening. See [`p6-language-gateway.md`](p6-language-gateway.md),
   [`p6-dataset-and-evaluation.md`](p6-dataset-and-evaluation.md) and
   [`model-spike.md`](model-spike.md) section 4.
2. Finish the creative-layer task: validate and commit `packages/design`
   (`weave_design`), the additive creative DesignSpec/DSL/IR/model-contract
   changes and `tests/language/test_language_creative.py`; prove non-creative
   DesignSpec/DSL/IR bytes/hashes and P6 v9/v10 fixtures/evidence are unchanged;
   run Ruff, mypy, pytest and docs validation. Full tests/commit evidence is
   still pending.
3. Keep domain review on the critical path for textile formulas; decisions are
   confirmed, but claims are not validated until the reviewer signs off on
   [`domain-review-checklist.md`](domain-review-checklist.md).
4. Frontend implementation remains paused pending the user-provided design MD;
   the creative `DesignPreview`/SVG backend is available for P7 integration.
5. Run the CI suite on a clean checkout: docs validation, Ruff, mypy, pytest and
   `pnpm build` (including the new creative-layer tests and hash regressions).
6. Keep training local-only (D-17/Q-19). Treat D-20 only as a Proposed
   assessment; do not implement or claim cloud-assisted training unless the
   owner explicitly approves a new decision.

## 6. Update rules

- Link evidence (test report, benchmark, PR, artifact hash) rather than writing
  "done" without proof.
- Mark a phase `Done` only when its completion criteria and required tests pass.
- If a decision changes, update `decisions.md`, requirements, design docs and the
  affected plans in the same change.
- Never mark an acceptance gate passed while its evidence is missing (P6/A1
  remains in progress until real human-authored held-out and human-reviewed data
  are evaluated; synthetic/curriculum/independent diagnostic data are not
  acceptance-eligible).
- Hardware limits may change the training method/model size, never the R1
  functional scope or validation strictness. Cloud/remote training is not
  approved (D-17/Q-19); D-20 is a Proposed assessment only and is not active
  unless explicitly approved by the owner.
