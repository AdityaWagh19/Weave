# WEAVE — Progress Dashboard

Living status tracker. Update after each task/phase with evidence links. Status
values: `Not started`, `In progress`, `Blocked`, `Done`, `Deferred`.

Last updated: 2026-12-23 (P0–P5 deterministic core complete; creative weaving
layer `weave-design` D-18/D-19 implemented and tested; P6 deterministic NL
layer, grouped `p6-synthetic-v9` pipeline, local HF adapter, evaluation harness
and containment controls implemented; D-20 optional cloud-assisted
synthetic/curriculum LoRA/QLoRA training approved; D-21 `p6-creative-v2`
(17,355 records) and `p6-creative-independent-v1` (680 prompts) delivered.
Real Colab T4 smoke runs succeeded for 0.5B FP16 LoRA and 1.5B NF4 QLoRA on
`p6-creative-v1` (underfit diagnostics only). **0.5B v2 triage** completed on
Colab T4 in 45m28s (800 steps, best val loss 0.00571; commits `945d199`,
`25b806c`); **1.5B v2 triage** completed on T4 (800/800 steps, 4285.34 s, best
val loss 0.003815; commits `c89970f`, `de1621e`). Clean 100-case validation
diagnostics with `max_new_tokens=384` and explicit 180 s gateway timeout
(`e61ed18`; D-09 latency gates unchanged): 0.5B schema 0.9529 / exact 0.8471 /
E2E 0.9412, creative exact 55/67, clarification precision 0.9231, latency p95
20.308 s (exact and latency gates not met); 1.5B schema 0.9529 / exact 0.9176 /
E2E 0.9529, creative exact 61/67, clarification precision 1.0, latency p95
33.48 s (latency gate not met; other quality gates met). Both are synthetic
diagnostics only, not A1 evidence. **1.5B selected as triage winner**; full
`p6-creative-v2` winner run in progress (2000 steps, 400 validation, 680
independent cases, `max_new_tokens=768`); 3B fallback not started. Exact
cross-session checkpoint resume/sync, split train/eval sessions and resumable
evaluation tooling are implemented/committed (`e2c6d84`, `0ba9069`, `d0896a3`,
`e61ed18`; sync path regression fixed in `c0b27bb`; full local suite 880 tests,
mypy 80 files, Ruff/docs and `pnpm build` clean; 36 Colab tooling tests and 38
targeted timeout tests pass). Human data 0/300–600 human-reviewed seeds and
0/150–300 human-authored held-out, so A1 remains blocked; domain review
pending; D-09 thresholds unchanged).

## 1. Current state

| Item | Status | Notes |
|---|---|---|
| Source SRS analysis | Done | SRS fully read (29 pages); requirements/decisions extracted. |
| Documentation baseline | Done | `docs/` and `plans/` created; root README is the single entry point. |
| Implementation plans | Done | Ten phase plans and roadmap. |
| Decision register | Done | All 17 R1 decisions confirmed by the project owner on 2026-12-15; Q-01..Q-19 resolved (Q-19 amended by D-20). D-18/D-19 creative-layer decisions recorded 2026-12-21 (implemented and tested, commit `a53bf53`); D-20 optional cloud-assisted training (tooling/configs/runbook delivered, dry-run verified, real Colab T4 v1 smokes and v2 triage/training runs executed) and D-21 expanded creative synthetic dataset + Qwen2.5-Instruct ladder confirmed 2026-12-21 (datasets/tooling/local smoke delivered; 0.5B/1.5B v2 triage complete; 1.5B selected winner; full 1.5B run in progress; 3B not started). |
| Environment capability profile | Done | `environment-and-training-profile.md`; measured 8 GB RAM / GTX 1650 4 GB; local-first training default/fallback with approved optional cloud-assisted synthetic/curriculum training (D-20/D-21) and human-data/A1 requirements unchanged. |
| Application implementation | In progress | P0 domain contract, golden corpus, artifact contract, parser and semantic checks implemented; P1 immutable IR, compiler orchestration, CLI and golden IR vectors implemented; P2 deterministic generators, transforms, immutable artifacts, golden/performance tests and evidence implemented; P3 deterministic validation rules, report/hash contract, draft/loom/simulation rule interfaces, golden validation corpus and performance evidence implemented; P4 deterministic signature-grouping drafts, versioned loom profiles, `VAL-DRF-*`/`VAL-LOOM-*` rules, golden+capability corpus, CLI and performance evidence implemented; P5 deterministic discrete-event dobby simulator with atomic beat-up commits, commands, events/snapshots/replay/reconnect, `VAL-SIM-*` rules, golden traces, CLI and performance evidence implemented; P6 deterministic NL instruction layer (DesignSpec schema/provenance/clarifications/unsupported, baseline extractor, canonical DSL emitter, contained gateway/ModelRun provenance/bounded repair), grouped synthetic dataset pipeline (`p6-synthetic-v9`, 3,647 records/265 groups), local-only Qwen2.5-0.5B LoRA adapter, frozen evaluation harness, model card and containment/rate/retry controls implemented; human-reviewed seeds/human-authored held-out prompts (0/300–600 and 0/150–300; D-17) and A1 acceptance gate outstanding; creative weaving layer implemented and tested (see row below); D-20 optional cloud-assisted synthetic/curriculum training approved with Colab tooling/runbook/configs delivered and dry-run verified; D-21 datasets (`p6-creative-v2`, `p6-creative-independent-v1`), configs, Colab tooling and local 100-step smoke delivered; real Colab T4 v1 smokes and 0.5B/1.5B v2 triage complete; 1.5B selected triage winner and full winner run in progress; 3B not started. |
| Creative weaving layer (`weave-design`) | Done (creative layer); D-21 data/tooling/local smoke done, 0.5B/1.5B triage complete, full 1.5B winner run in progress | D-18/D-19 additive optional creative fields in DesignSpec schema 1.0 (`application`, `physical_dimensions`, `colourways`, `motifs`, `panels`, `construction`), creative DSL declarations and optional IR `creative` section, model contract creative projection/target; non-creative canonical documents/DSL/IR omit creative fields/sections to preserve old bytes/hashes and P6 v9/v10 fixtures/evidence. `packages/design` (`weave_design`) implements deterministic motif masks (grid/stripes/checker/diamond/border; effects invert/warp_over/weft_over/keep), creative lowering onto base structure matrix (panel placement/tiling, unreferenced motifs tiled on fabric) with structured `CapabilityLimitation` reporting (panel clipping/out-of-bounds, motif clipping, validation/draft/loom/simulation failures), realization through existing PatternArtifact → validation → draft → simulation, higher-level deterministic `DesignPreview` + SVG renderer, and `DesignSession` state machine separate from the P5 loom simulator. Implemented and tested in commit `a53bf53` (existing creative layer tests pass; 838 tests at that commit; new dataset/tests add more) in `packages/design` and `tests/design`, plus `tests/language/test_language_creative.py`, `tests/language/test_language_creative_baseline.py`, creative baseline extraction in `baseline.py`, and creative dataset `p6-creative-v1` (`ml/data_generation/manifests/p6-creative-v1.manifest.json`; 3,959 synthetic records; historical `p6-synthetic-v9` 3,647 manifest/evidence preserved). D-21 delivered: `p6-creative-v2` generated (17,355 records: 15,587 train / 1,768 validation; 2,890 groups 2,599/291, 0 shared; 2,632 unique specs; 12,099 creative/69.71% + 5,256 legacy; ok 14,666 / clarify 1,363 / unsupported 1,326; validation all categories min 27; `creative_unseen` 423 records/70 groups all validation; 17,355 unique prompts; 4–8 phrasings/group mean 6.01; 8 styles/224 template families; all 20 motif kind×effect combos; 2,781 multi-motif; 2,634 multi-panel; 1,074 update records covering all 29 patch keys; training_stream 4,868 records covering all 2,599 train groups; all provenance synthetic/ai-authored, not human; manifest file SHA-256 `2114375ffbfb4a216b823a6c867ee72639440a08f9088e4f236869dca0f68b6f`, dataset hash `8d76df1a115a37bec33ca7992a22188aaa64a1f14032325a40c4894c18501567`, split hashes train `cc873060f379410a99d58f281ad3c39c310f8a2fc3a4a3dc36db1c402d03ede90` / validation `bb0cebe5a568b0f63a8287b208e9091cf653265b05f98aeec87f77cedf64ead5`); independent creative diagnostic set `p6-creative-independent-v1` (680 assistant-authored prompts / 170 disjoint groups; 4 styles/76 families; disjoint spec universe; zero overlap with v2 train+val; all 19 creative categories, fields, 20 motif combos, multi-motif/panel, 4 panel region patterns, updates, clarify/conflict/unsupported, unseen; statuses 608 ok / 44 clarify / 28 unsupported; not human acceptance-eligible; manifest file SHA-256 `b006be586fe4b3454d9cab938ad817aae4f48373b7fbf47ffa78b0ba80e05177`, `file_hash` `b71c68a04f6c95dea3d0b3b2fd9e5a1b962878f090bb683cc328ca7d51504213`, `file_sha256` `730e5b159b315a6635b7ac4745027729380438201c91b8ba46acb286d18aa5bc`). Generator/validator (`generate_creative_v2.py`, validator extensions) and `tests/language/test_language_creative_v2_dataset.py` (5 tests) delivered. Colab tooling/runbook/configs delivered (`ml/training/colab_train.py`, `ml/training/colab_eval.py`, `ml/training/colab/`, `ml/training/COLAB_TRAINING.md`, smoke/full configs `ml/training/configs/p6-creative-*`, `tests/training/test_colab_training.py` 36 passed); dry-runs succeeded for v1 smoke configs and v2 0.5B config (15,587/1,768/680 safety counts; synthetic-only true; hashes verified); tests pass locally including v2 dataset, Colab tooling and creative layer. Local 100-step smoke on `p6-creative-v1` with Qwen2.5-0.5B-Instruct FP16 LoRA (GTX 1650): float16, peak VRAM 2.715 GB, 8.8M trainable, 667.8 s, val_loss 0.9148/0.5222/0.3920/0.3621 at steps 25/50/75/100, final train loss 0.0317, best step 100; 30-case slice eval schema 0.8571, exact supported 0.3929, E2E 0.6071, deterministic emitter 1.0, unsupported hallucinations 0/2, creative exact 0/7, field presence 0%, latency mean 4.29 s/p95 8.66 s — clearly underfit pipeline smoke, not model-quality/D-09/A1 evidence. Real Colab T4 v1 smoke and 0.5B/1.5B v2 triage runs completed (1.5B selected triage winner); full v2 1.5B winner run in progress; 3B not started; human data 0/300–600 and 0/150–300, A1 blocked; API/frontend integration and interactive editing not part of this task. |
| Domain expert review | Not started | Required before textile formulas/golden data are claimed as validated; pending. Checklist `domain-review-checklist.md` DR-01..DR-10 pending; not an open decision. |
| Repository/CI scaffold | Done | Python workspace, `apps/web` shell, docs validator and GitHub Actions CI. |
| Local model feasibility spike | Done | P0 T0.8 historical local spike under then-current D-17/Q-19: 0.5B baseline/LoRA smoke+benchmark, 1.5B/SmolLM2 NF4 benchmarks and 1.5B QLoRA smoke measured locally; see [`model-spike.md`](model-spike.md). No candidate meets D-09 yet; deterministic emitter remains authoritative. Optional cloud-assisted synthetic/curriculum training is now approved under D-20 (2026-12-21) with local-only default/fallback. |
| P6 local model adaptation | In progress (0.5B/1.5B v2 triage diagnostic complete; 1.5B selected winner; full 1.5B run in progress) | Local Qwen2.5-0.5B-Instruct + LoRA trained/evaluated on grouped `p6-synthetic-v9`/assistant-authored independent diagnostic corpus; model card [`p6-model-card.md`](p6-model-card.md), dataset/evaluation [`p6-dataset-and-evaluation.md`](p6-dataset-and-evaluation.md). Local v1 diagnostic gates pass on assistant-authored independent v1 set; human-authored held-out evaluation/A1 gate pending (0/300–600, 0/150–300); deterministic emitter authoritative (D-07). D-20 optional cloud-assisted LoRA/QLoRA training and synthetic-only eval sweeps approved (local-only fallback; never human data/secrets). D-21 datasets (`p6-creative-v2` 17,355 records; `p6-creative-independent-v1` 680 prompts), configs, Colab tooling and smoke runs complete; real Colab T4 0.5B/1.5B v2 triage completed with explicit 180 s eval timeout (clean 0.5B: schema 0.9529, exact 0.8471, E2E 0.9412, creative 55/67, latency p95 20.308 s; clean 1.5B: schema 0.9529, exact 0.9176, E2E 0.9529, creative 61/67, latency p95 33.48 s; both fail T4 latency gate, synthetic diagnostic only). 1.5B selected triage winner on quality; full 1.5B winner run in progress; 3B not started; exact checkpoint resume/sync, split train/eval and resumable evaluation delivered (full tests 879 passed; targeted timeout tests 38 passed; mypy/Ruff/docs clean). |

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
| P6 — NL intelligence & SLM | In progress | [`p6-language-gateway.md`](p6-language-gateway.md), [`p6-dataset-and-evaluation.md`](p6-dataset-and-evaluation.md), [`p6-model-card.md`](p6-model-card.md), [`p6-operations-privacy.md`](p6-operations-privacy.md), `tests/language`, `packages/language`, `ml/` | T6.1–T6.9 implementation, local 0.5B LoRA training and frozen diagnostic evaluation done; all D-09 diagnostic gates pass on the assistant-authored independent v1 set (schema 0.975, exact supported 0.9375, E2E compile 0.950, clarification precision 0.923, latency p95 5.700 s; unsupported hallucinations 0/25, deterministic emitter 100%; `acceptance_eligible_human_heldout=false`); human-authored held-out/human-reviewed data absent (0/150–300 and 0/300–600); P6/A1 not complete. D-20 optional cloud-assisted training/eval sweeps for synthetic/curriculum only approved 2026-12-21 (local-only fallback retained; never human data/secrets; local inference first-class); Colab tooling/runbook/configs delivered, dry-runs succeeded. D-21 datasets (`p6-creative-v2` 17,355 records; `p6-creative-independent-v1` 680 prompts), v2/smoke configs and local 100-step pipeline smoke complete (underfit, not quality evidence); real Colab T4 v1 smokes and fair 0.5B/1.5B v2 triage complete (1.5B selected winner on quality; both fail T4 latency gate; synthetic diagnostic only); full 1.5B v2 winner run in progress; 3B not started; tests pass locally including v2 dataset, Colab tooling and creative layer; no threshold weakening. |
| Creative weaving layer (D-18/D-19 extension; D-21 follow-on) | Done (creative layer); D-21 data/tooling/local smoke done, 0.5B/1.5B triage complete, full 1.5B winner run in progress | `packages/design` (`weave_design`), `tests/design`, `tests/language/test_language_creative*.py`, `tests/language/test_language_creative_v2_dataset.py`, `tests/training/test_colab_training.py`, `ml/data_generation/manifests/p6-creative-v1.manifest.json`, `p6-creative-v2.manifest.json`, `p6-creative-independent-v1.manifest.json`, `packages/language`, `packages/dsl`, `packages/compiler`, `pyproject.toml`; `docs/decisions.md` D-18/D-19/D-21 | Implemented and tested in commit `a53bf53` (existing creative layer tests pass; 838 at that commit; new tests added): schema/DSL/IR creative extension, model contract, baseline creative extraction, motif masks, lowering/limitations, realization, DesignPreview/SVG and DesignSession. P6 v9 manifest/evidence preserved (3,647 records); `p6-creative-v1` manifest preserved (3,959 synthetic records). D-21 delivered `p6-creative-v2` (17,355 records; 15,587/1,768; 2,890 groups, 0 shared; 12,099 creative/5,256 legacy; validation all 27 categories min 27; all 20 motif combos; 4,868-record training stream covering all 2,599 train groups; manifest hashes recorded) and `p6-creative-independent-v1` (680 prompts/170 disjoint groups; all 19 creative categories; zero overlap with v2; not human acceptance-eligible), generator/validator + 5 v2 dataset tests, Colab tooling/runbook/5 configs + 29 colab training tests, dry-runs (v1 smoke configs and v2 0.5B; 15,587/1,768/680 safety counts; synthetic-only true; hashes verified), and local 100-step Qwen2.5-0.5B FP16 smoke on `p6-creative-v1` (GTX 1650; underfit pipeline-only, not model-quality evidence; metrics recorded). Real Colab T4 v1 smoke and 0.5B/1.5B v2 triage completed; 1.5B selected triage winner and full 1.5B v2 run is in progress; 3B not started. Human data 0/300–600 and 0/150–300, A1 blocked; tests pass locally including v2 dataset, Colab tooling and creative layer; API/frontend integration and interactive editing not part of this task. |
| P7 — Visualization | Not started | — | P2/P3/P5; frontend shell exists. Higher-level creative `DesignPreview`+SVG backend exists in `weave-design` (D-19) and is separate from the P7 2D/3D loom workspace. |
| P8 — Integration, persistence, API & exports | Not started | — | P1–P7. |
| P9 — Hardening, performance & acceptance | Not started | — | P8. |

## 3. Acceptance gate status

| Gate | Status | Evidence |
|---|---|---|
| A1 Language | In progress (blocked on human data) | Thresholds confirmed (D-09, unchanged); deterministic instruction layer implemented ([`p6-language-gateway.md`](p6-language-gateway.md)); local 0.5B LoRA adapter trained/evaluated on grouped synthetic/assistant-authored diagnostic sets and passes all diagnostic D-09 gates on `p6-independent-eval-v1` ([`p6-dataset-and-evaluation.md`](p6-dataset-and-evaluation.md), [`p6-model-card.md`](p6-model-card.md)); human-authored held-out corpus (0/150–300) and human-reviewed seeds (0/300–600) required and absent; synthetic/curriculum/assistant-authored independent diagnostic data are not acceptance-eligible; optional cloud-assisted synthetic/curriculum training approved under D-20 (2026-12-21; amends D-17/Q-19; never human data/secrets; local-only fallback; local inference first-class); D-21 datasets (`p6-creative-v2`, `p6-creative-independent-v1`), Colab tooling/runbook/configs and local 100-step pipeline smoke delivered (smoke is underfit/pipeline-only, not quality/A1 evidence); real Colab T4 v1 smokes and 0.5B/1.5B v2 triage complete; full 1.5B winner run in progress; 3B not started. |
| A2 Compiler | Evidence complete (local) | Golden DSL → canonical IR bytes/hash, negative diagnostics, limits and CLI tests; see [`p1-compiler-ir.md`](p1-compiler-ir.md). Textile claims remain provisional pending domain review. |
| A3 Pattern engine | Evidence complete (local) | Definitions implemented (D-11); 12 golden structure records, 5 golden DSL artifacts, 215 pattern test cases and 64×64 performance evidence in [`p2-pattern-engine.md`](p2-pattern-engine.md). Textile claims remain provisional pending domain review. |
| A4 Validation | Evidence complete (local) | 14 pattern-scope rules (`VAL-MAT/REP/FLT/SYM/CON`) implemented with immutable hash-linked/versioned reports, bounded findings, inconclusive-not-valid behavior, 15 golden positive/negative/inconclusive reports, property/negative tests and 256×256 performance (median ≈ 0.63 s, p95 ≈ 0.64 s ≤ 2 s) in [`p3-validation-engine.md`](p3-validation-engine.md). Textile claims remain provisional pending domain review. |
| A5 Draft | Evidence complete (local) | D-05 signature grouping, heddle splitting, canonical 1-based lift plan and one-treadle-per-pick realization, immutable hash-linked `DraftArtifact`, versioned bounded profiles/auto selection, reconstruction + `VAL-DRF-*`/`VAL-LOOM-*` verification, actionable capability errors, golden/capability corpus and 256x256 performance (median ~0.19 s, p95 ~0.19 s <= 5 s) in [`p4-draft-generation.md`](p4-draft-generation.md). Textile claims remain provisional pending domain review. |
| A6 Simulator | Evidence complete (local) | Six-operation phase state machine with phase/fault transitions, atomic commit only at `BEAT_UP` (no partial row before beat-up; whole row preserved after beat-up), commands pause/resume/step/reset/fast-forward/stop/run, strictly ordered events, snapshots/reconnect/deterministic replay, fault injection (disabled default, draft immutable), concrete `VAL-SIM-001..003` + invalid-never-completes report, golden plain/twill/fault traces, vertical-slice integration and 100-pick performance (median ~0.067 s step / 0.066 s accelerated; 606 events) in [`p5-simulator.md`](p5-simulator.md). Textile claims remain provisional pending domain review. |
| A7 Visualization | Not started | Reference scene confirmed (D-12); thresholds D-09. Higher-level creative `DesignPreview` + SVG backend in `weave-design` (D-19) is a separate creative layer deliverable, not A7 evidence. |
| A8 Reproducibility | Not started | Canonicalization confirmed (D-10). |
| G9 Integration/data (derived) | Not started | — |
| G10 Quality/ops (derived) | Not started | — |

Creative weaving layer (D-18/D-19) is an in-scope extension implemented and
tested in commit `a53bf53` (existing tests pass; 838 tests at that commit), not
an A1–A8 gate; its tests and golden-hash regression checks pass locally. D-21
delivered `p6-creative-v2` (17,355 synthetic records), `p6-creative-independent-v1`
(680 assistant-authored diagnostic prompts, not acceptance-eligible), Colab
tooling/runbook/configs, dry-run verification and a local 100-step pipeline
smoke (underfit, not quality evidence); real Colab T4 v1 smokes and 0.5B/1.5B
v2 triage diagnostics are complete; 1.5B won triage on quality and its full v2
run is in progress; 3B has not been started.
P6/A1 remains in progress, not passed: synthetic, curriculum and
assistant-authored independent diagnostic data are not acceptance-eligible; real
human-authored held-out (0/150–300) and human-reviewed seeds (0/300–600) are
required and must never be fabricated. D-20 (confirmed 2026-12-21) permits
optional cloud-assisted LoRA/QLoRA training and synthetic-only evaluation sweeps
for synthetic/curriculum data only (never human data/secrets; local-only
fallback; human-authored held-out evaluation local/controlled; local inference
first-class; 7B+ separate explicit owner decision). D-09 thresholds unchanged.

## 4. Decision status

All 17 R1 decisions and the D-18/D-19/D-20/D-21 decisions are recorded as
Confirmed; all questions Q-01..Q-19 are resolved (Q-19 amended by D-20:
optional cloud-assisted synthetic/curriculum training approved with guardrails;
local-only default/fallback). D-20 and D-21 were confirmed on 2026-12-21; D-21
datasets/tooling/runbook/configs, local smoke and real Colab T4 v1 smoke/v2
triage are complete; 1.5B selected triage winner and its full winner run is in
progress; 3B not started. See `decisions.md` for the approval record and
rationale.

| Decision | Status | Needed by |
|---|---|---|
| D-01 coordinate convention | Confirmed | P0/P1 |
| D-02 float semantics | Confirmed | P0/P3 |
| D-03 repeat semantics | Confirmed | P0/P1/P2 |
| D-04 IR/pattern split | Confirmed | P1/P2 |
| D-05 draft/treadle model | Confirmed | P0/P4 |
| D-06 DSL grammar | Confirmed (v1.0) | P1/P6 |
| D-07 SLM role | Confirmed | P6 |
| D-08 model/deployment | Confirmed (benchmark plan; Qwen2.5-Instruct 0.5B/1.5B/3B ladder per D-21) | P6 |
| D-09 thresholds | Confirmed (unchanged) | P6/P7/P9 |
| D-10 units/canonicalization | Confirmed | P1/P8 |
| D-11 structure definitions | Confirmed | P0/P2 |
| D-12 3D abstraction | Confirmed | P7 |
| D-13 simulation model | Confirmed | P5/P8 |
| D-14 persistence/auth | Confirmed (single-user R1) | P8 |
| D-15 correction engine | Confirmed (deferred, owner waiver) | — |
| D-16 export envelope | Confirmed | P8 |
| D-17 compute/training envelope | Confirmed (local-first; amended by D-20 for optional cloud training with guardrails) | P0/P6 |
| D-18 creative DesignSpec/DSL/IR extension | Confirmed (creative layer, 2026-12-21; implemented and tested) | P6/creative layer |
| D-19 creative lowering, limitations, DesignSession, two-layer preview | Confirmed (creative layer, 2026-12-21; implemented and tested) | Creative layer/P7 |
| D-20 optional cloud-assisted training and synthetic-only evaluation sweeps | Confirmed (2026-12-21; synthetic/curriculum only; amends D-17/Q-19; local-only fallback retained) | P6 (optional) |
| D-21 expanded creative synthetic dataset and consistent Qwen2.5-Instruct strategy | Confirmed (2026-12-21; datasets/tooling/local smoke delivered; 0.5B/1.5B v2 triage complete; 1.5B winner full run in progress; 3B not started) | P6/creative layer |
| Q-16 export priority conflict | Resolved (D-16) | P8 |
| Q-17 2D editor vs inspector scope | Resolved (D-12) | P7 |
| Q-18 correction scope conflict | Resolved (D-15) | — |
| Q-19 cloud GPU budget/provider | Resolved (D-17 amended by D-20: optional cloud-assisted synthetic/curriculum training with guardrails; local-only default/fallback; never human data/secrets; 7B+ separate owner decision) | P6 |

## 5. Next actions

1. Complete P6 acceptance evidence: have the owner/domain reviewer sign 300–600
   human-reviewed seeds (worksheet at `datasets/raw/p6-review-packet-v1/`) and
   author 150–300 independent human-authored held-out prompts using
   `ml/data_generation/HUMAN_DATA.md`; run the frozen evaluator locally/controlled
   on that set and record the real A1 decision. Human data is 0/300–600 and
   0/150–300 today and must never be fabricated or uploaded to cloud compute
   (D-20). No 7B+ without separate owner approval, no full fine-tune, no training
   from scratch and no threshold weakening. See
   [`p6-language-gateway.md`](p6-language-gateway.md),
   [`p6-dataset-and-evaluation.md`](p6-dataset-and-evaluation.md) and
   [`model-spike.md`](model-spike.md) section 4.
2. Finish the D-21 v2 bake-off on the verified Colab T4 path: real v1 smokes
   and fair 0.5B/1.5B v2 triage diagnostics are complete; 1.5B is the triage
   winner (quality gates except T4 latency; synthetic diagnostic only) and the
   full `p6-creative-v2` 1.5B winner run (2000 steps, validation_limit 400,
   independent_eval_limit 680, `max_new_tokens=768`) is in progress. Train 3B
   only if both 0.5B and 1.5B fail the quality gates. Report results honestly
   (the local 100-step smoke is underfit pipeline-only, not model-quality/A1
   evidence). Keep `tests/language/test_language_creative_v2_dataset.py` and
   `tests/training/test_colab_training.py` passing; preserve `p6-creative-v1`,
   `p6-synthetic-v9` (3,647 records), manifests and commit `a53bf53` tests/hashes.
3. Keep domain review on the critical path for textile formulas; decisions are
   confirmed, but claims are not validated until the reviewer signs off on
   [`domain-review-checklist.md`](domain-review-checklist.md).
4. Frontend implementation remains paused pending the user-provided design MD;
   the creative `DesignPreview`/SVG backend is available for P7 integration.
5. Run the CI suite on a clean checkout: docs validation, Ruff, mypy, pytest and
   `pnpm build` (including creative-layer tests/hash regressions, v2 dataset
   tests and Colab tooling tests; these pass locally including v2 dataset,
   Colab tooling and creative layer).
6. Operate training under confirmed policy: local-only remains the default/
   fallback (D-17); optional cloud-assisted LoRA/QLoRA training and synthetic-only
   evaluation sweeps are allowed under D-20 for synthetic/curriculum data only
   (Google Colab CLI/cloud GPU; Linux/macOS, native Windows via the isolated CLI,
   or WSL2/Linux runner; T4 only on the current account), with pinned deps/configs, hashed dataset bundles,
   manifest/hash verification, synthetic provenance enforcement, adapter/result
   download, retention/cost/session cleanup. Tooling/runbook/configs are delivered
   and dry-run verified; execute real Colab runs only with the pinned/verified
   CLI, synthetic-only bundle guard and isolated per-run config. Never upload
   human-authored held-out prompts, human-reviewed
   seeds, private/user data or secrets; local inference stays first-class/no
   request-time hosted inference; deterministic core stays offline; 7B+ requires
   a separate explicit owner decision; thresholds unchanged.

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
  functional scope or validation strictness. Local-only remains the
  default/fallback; optional cloud-assisted training is approved under D-20 only
  for synthetic/curriculum data with guardrails (never human data/secrets; local
  inference first-class; thresholds unchanged; 7B+ separate explicit owner
  decision).
