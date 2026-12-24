# WEAVE — Future Plans (Post-R1)

This document records capabilities that are deliberately outside R1 or deferred.
It exists to prevent scope creep into the MVP and to preserve the SRS's
`Future`/`Should` intent. The capabilities listed below are not R1 acceptance
obligations. Owner-deferred future-scope items include human-reviewed seeds
(300–600), human-authored held-out prompts (150–300), A1 acceptance evidence and
DR-01..DR-10 textile domain review (D-22, 2026-12-24; not current-phase blockers;
A1 acceptance not claimed/passed; human data never fabricated/uploaded).

**Phase status (2026-12-25):** P0–P9 Done for the local release candidate
`0.1.0` (will be tagged `v0.1.0-rc1` after the P9 commit). P6 is Done as a phase
(deterministic language path authoritative; SLM/front-end diagnostic closed as
synthetic diagnostic only and not selected for product/default/authority;
reports/provenance committed, latest `b9c80b1`; no active Kaggle runs remain; 3B
paused at the synced step-200 checkpoint, resumable, no 3B result, pending owner
stop/go). P7 visualization is Done (commits `8e8baeb`, `4aa04b9`); P8 integration
is Done (implementation commit `9c11555`, local SQLite evidence; PostgreSQL/
Docker runtime not executed); P9 hardening/acceptance is Done as local release
candidate (see [`progress.md`](progress.md), [`acceptance-evidence.md`](acceptance-evidence.md)).
A1 acceptance is not claimed/passed; human evidence/A1 acceptance and
DR-01..DR-10 domain review are Deferred (future scope) per D-22, not
current-phase blockers; D-09 thresholds unchanged; synthetic diagnostics are
not acceptance-eligible.

> **Scope update:** the creative weaving layer (D-18/D-19) is implemented and
> tested (commit `a53bf53`) in-scope work, not deferred post-R1 work. **D-20**
> (confirmed 2026-12-21; amended 2026-12-24 for Kaggle Notebooks T4 x2 alongside
> existing Colab tooling/fallback) approves optional cloud-assisted LoRA/QLoRA
> training and synthetic-only evaluation sweeps for synthetic/curriculum data
> only, with local-only default/fallback and guardrails against uploading
> human-authored held-out prompts, human-reviewed seeds, private/user data,
> secrets, API keys or Kaggle/OAuth tokens. **D-21** (confirmed 2026-12-21)
> delivered `p6-creative-v2` (17,355 synthetic records),
> `p6-creative-independent-v1` (680 assistant-authored diagnostic prompts, not
> acceptance-eligible), consistent Qwen2.5-Instruct 0.5B/1.5B/3B configs/
> tooling, a local 100-step pipeline smoke (underfit; not quality evidence),
> real Colab T4 v1 smoke/v2 triage diagnostics, full 1.5B training/evaluation
> (failed quality gates; synthetic diagnostics only), the paused 3B fallback
> (synced step-200 checkpoint, resumable; no 3B result; pending owner stop/go),
> and the synthetic-only Groq/Gemini front-end diagnostic and official hybrid
> evaluation (both failed D-09 gates and the 85–90% target; experiment not
> selected). Exact metrics, hashes and provenance are in
> [`p6-dataset-and-evaluation.md`](p6-dataset-and-evaluation.md),
> [`p6-model-card.md`](p6-model-card.md) and [`decisions.md`](decisions.md).
> Human data budgets (0/300–600 reviewed, 0/150–300 held-out) are unchanged and
> never fabricated or uploaded; A1 acceptance is not claimed/passed. D-09
> thresholds, local inference first-class and the deterministic offline core
> remain unchanged. Last verified snapshot (2026-12-25): Python 951 passed
> (54 API + 4 hardening); frontend separately build passes + 9 Vitest + 5
> Playwright E2E (not added to the Python total); Ruff, strict mypy (80 source
> files) and docs checks clean. P7/P8/P9 are Done for the local release
> candidate `0.1.0` (`v0.1.0-rc1` after commit; PostgreSQL/Docker runtime not
> executed; no public deployment claim). Everything below remains deferred or
> out of scope unless separately re-scoped.

## 1. Deferred from R1

| Capability | SRS status | Why deferred | Prerequisites |
|---|---|---|---|
| Double cloth / multi-layer structures | Future | Requires a richer multi-layer representation, not a single binary interlacement matrix. | Layer model, yarn-system expansion, draft/simulator redesign. |
| General Jacquard compilation | Excluded | R1 targets shaft-based dobby only. | Per-end lift representation, hook/needle model, new draft/simulator backend. |
| Physical loom control / machine protocols | Excluded | R1 is software-only simulation. | Hardware abstraction, safety/interlock design, vendor protocol verification. |
| Industrial machine file export | Future | Exact loom formats/semantics are unverified. | Verified format specification and domain review. |
| High-fidelity cloth physics/FEA | Excluded | R1 uses logical topologies and simplified visualization. | Yarn mechanics, collision/friction, calibrated material data. |
| Universal weave support | Excluded | R1 is a bounded registry; correctness over breadth. | Extensible structure registry and domain validation. |
| Production/safety certification | Excluded | R1 is an engineering prototype. | Compliance/audit process. |
| Corrected-pattern search (correction engine) | Should; deferred | Deferred from R1 by explicit owner waiver (D-15/Q-18); not an A1–A8 gate. | Stable validator, hard/soft constraint model, search bounds. |
| CSV matrix/draft export | Should | Useful but not required for the core gates. | Stable export schema. |
| PDF summary report | Should | Presentation/reporting, not core correctness. | HTML/PDF renderer and accepted report schema. |
| Broken twill | Should | Transformation continuity needs verification. | Twill/transform golden corpus. |
| Interactive matrix/draft editing (beyond inspection + manual DSL/spec input) | Post-R1 | §20.1 says "editor" but §12.1/Appendix A specify inspection only; R1 is inspect/view (D-12/Q-17). The creative DesignPreview/SVG backend (D-19) is separate and in scope; editing is not. | Explicit editing requirements, commands, undo/revision model, API surface. |
| Higher-fidelity 3D garment/product visualization and integrated creative product rendering | Post-R1 | Current creative preview (`DesignPreview` + SVG, D-19) deterministically renders motif/colour/placement on fabric/panel/garment context; photorealistic/3D garment rendering is outside current scope. | Frontend design, 3D asset/rendering pipeline, garment geometry requirements. |
| Multi-user accounts/authorization | Deferred | R1 is single-user local/trusted-network (D-14). | Auth provider, project/artifact authorization, audit. |
| Semantic/DSL migration tooling | Future | R1 only needs version identification and rejection. | Versioned grammar/IR migration framework. |
| Multi-layer yarn systems/materials | Future | R1 has one warp and one weft system. | Domain model extension. |

## 2. Likely post-R1 sequence

1. **R1 stabilization** — close acceptance gaps, expand golden corpus, resolve
   domain conventions, performance/security hardening.
2. **Correction engine** — bounded, explainable candidate search using the stable
   validator; never relax hard constraints.
3. **More structures** — broken twill, additional satin/sateen moves, documented
   derivatives, once the registry/golden process is proven.
4. **Richer representation** — multi-layer/double cloth, multiple yarn systems.
5. **Loom backends** — additional dobby profiles/mechanisms, then verified machine
   export formats.
6. **Jacquard research** — per-end control, different draft/simulator semantics;
   not an incremental extension of the shaft model.
7. **Visualization** — optional closer-to-physical yarn geometry, better LOD,
   larger previews and 3D garment/product rendering; still clearly non-physical
   unless mechanics are added. The deterministic higher-level creative
   `DesignPreview` + SVG and motif/colour/placement context are part of the
   implemented creative weaving layer (D-19), not deferred work.
8. **Operational maturity** — auth/multi-user, self-hosted inference, observability,
   backup/retention policies, deployment automation.

## 3. Extension principles

- New structure families enter through the generator registry with parameter
  schema, golden matrix, float/draft expectations and domain review (DR-01..DR-10
  review is Deferred (future scope) per D-22; claims remain provisional).
- New validators use stable rule IDs and remain independently testable.
- New loom backends implement the draft/simulator interface; they must not leak
  into the DSL or pattern engine.
- New model providers remain behind the inference adapter; the compiler stays
  model-independent.
- New artifact fields/schemas require versioning and canonical-hash impact review.
- Creative extensions enter through optional, additive, omission-when-absent
  DesignSpec fields, DSL declarations and IR `creative` sections so non-creative
  canonical bytes/hashes and P6 v9/v10 fixtures/evidence are preserved (D-18).
- Creative lowering, preview and workflow logic live in `weave-design` and reuse
  the existing `PatternArtifact` → validation → draft → simulation pipeline;
  unrealizable creative intent is reported as structured capability limitations,
  never silently simplified or hidden (D-19).
- Keep the two presentation layers distinct: pipeline-driven loom simulation
  (2D/3D loom views) and the higher-level creative design preview.
- Do not add a future capability to an R1 phase to "save time"; isolate it behind
  an interface and defer the behavior.

## 4. Explicit non-goals beyond R1 (unless re-scoped)

- Claiming physical accuracy or production certification.
- General-purpose CAD or image-to-weave conversion.
- Training a large language model from scratch.
- Real-time hardware control without a dedicated safety/verification program.
- Unbounded pattern synthesis or formal proof of all textile properties.
- Hosted inference at request time without a separate owner decision (local
  inference remains first-class); 7B+ training/inference without separate
  explicit owner approval.

## 5. Decision triggers

Revisit this list when:

- R1 locally evidenced acceptance gates A2–A8/G9/G10 are complete for the local
  release candidate; A1 acceptance/human data/DR-01..DR-10 domain review remain
  Deferred (future scope) per D-22 and not current-phase blockers; A1 acceptance
  is not claimed/passed, and when resumed it requires genuine human-authored
  held-out and human-reviewed data, not synthetic/diagnostic data;
- the domain reviewer approves a broader structure registry;
- a concrete loom/machine format is verified;
- users require multi-user deployment;
- correction/export demand justifies the additional surface;
- the owner makes an explicit decision on any 7B+ training/inference (D-20
  requires a separate explicit owner decision) or on hosted inference at request
  time (local inference remains first-class; cloud compute is training and
  synthetic-only evaluation sweeps under D-20).

Until then, future work stays out of `plans/phase-*.md` implementation scope.

## 6. Cloud-assisted training policy (confirmed, D-20; amended 2026-12-24; not a post-R1 deferral)

> **STATUS: CONFIRMED OPTIONAL POLICY (D-20, project owner, 2026-12-21;
> provider amendment 2026-12-24).**
> Local-only training remains the default/fallback. Optional cloud-assisted
> LoRA/QLoRA training and synthetic-only evaluation sweeps are approved for
> synthetic/curriculum data only, with the guardrails below. The 2026-12-24
> amendment adds Kaggle Notebooks T4 x2 (approx. 30 GPU-h/week, 12h sessions)
> for long synthetic-only runs alongside existing Google Colab tooling/fallback
> under the same guardrails (never upload human-authored held-out prompts,
> human-reviewed seeds, private/user data, secrets, API keys or Kaggle/OAuth
> tokens; Kaggle credentials/API keys stay outside the repo; datasets/kernels
> stay private with manifest/hash verification; LoRA/QLoRA only; local inference
> first-class; deterministic core offline; D-09 thresholds unchanged; 7B+
> separate owner decision). Modal and Azure remain not approved. This is active
> training policy, not deferred post-R1 work, and does not affect request-time
> architecture.

- **Allowed:** optional cloud-assisted LoRA/QLoRA training and synthetic-only
  evaluation sweeps using Google Colab CLI (Linux/macOS, native Windows via the
  isolated CLI, or WSL2/Linux runner; existing tooling/fallback) on cloud GPUs
  such as T4/L4/A100/H100 (current Colab account permits T4 only) and, per the
  2026-12-24 amendment, Kaggle Notebooks T4 x2 (approx. 30 GPU-h/week, 12h
  sessions) for long synthetic-only runs, for synthetic/curriculum datasets
  only. D-21 datasets/tooling/local smoke, real Colab T4 v1 smokes, 0.5B/1.5B
  v2 triage, full 1.5B training/evaluation (failed `exact_match` and
  `latency_p95`; synthetic diagnostics only), the paused 3B fallback (synced
  step-200 checkpoint, resumable, no 3B result, pending owner stop/go), and the
  owner-directed Groq/Gemini front-end diagnostic and official hybrid evaluation
  (both failed D-09 gates and 85–90% target; not selected) are complete.
  Canonical metrics/provenance: [`p6-dataset-and-evaluation.md`](p6-dataset-and-evaluation.md)
  and [`p6-model-card.md`](p6-model-card.md).
- **Never upload:** human-authored held-out prompts, human-reviewed seeds,
  private/user data, secrets, credentials, API keys or Kaggle/OAuth tokens.
  Human-authored held-out evaluation
  stays local/controlled; human-reviewed seeds remain 0/300–600 and
  human-authored held-out prompts remain 0/150–300, and neither may ever be
  fabricated. The owner deferred those human-data/A1 acceptance-evidence items
  and DR-01..DR-10 domain review to future scope (D-22, 2026-12-24; not
  current-phase blockers; A1 acceptance not claimed/passed). Local-only remains
  the default/fallback.
- **Local inference and containment:** local inference remains first-class with
  no hosted inference dependency at request time; the deterministic core/stages
  remain fully offline and do not import ML libraries. Cloud compute is training
  and synthetic-only evaluation sweeps only; hosted runtime inference would
  require a separate owner decision.
- **Provenance/safety:** pin dependencies/configs, use hashed dataset bundles,
  verify manifests/hashes, enforce synthetic provenance, download and verify
  adapters/results locally, and apply retention/cost/session cleanup. No
  threshold weakening.
- **LoRA/QLoRA only:** full fine-tuning and training from scratch are
  prohibited. 7B+ training/inference requires a separate explicit owner
  decision. The deterministic DSL emitter remains the guaranteed path.
- **Model/data strategy (D-21):** consistent `Qwen2.5-Instruct` 0.5B/1.5B/3B
  ladder with the same tokenizer/prompt/target/data split/eval/LoRA recipe.
  Delivered: `p6-creative-v2` (17,355 synthetic records, 15,587 train / 1,768
  validation; manifest `ml/data_generation/manifests/p6-creative-v2.manifest.json`)
  and `p6-creative-independent-v1` (680 assistant-authored prompts / 170
  disjoint groups, not acceptance-eligible; manifest
  `ml/data_generation/manifests/p6-creative-independent-v1.manifest.json`),
  Colab runbook/tooling/configs (`ml/training/COLAB_TRAINING.md`,
  `ml/training/colab_train.py`, `ml/training/configs/p6-creative-*`) and Kaggle
  batch evaluation template `ml/training/kaggle_eval_kernel_template.py`, plus
  local 100-step pipeline smoke on `p6-creative-v1` (underfit; not quality/A1
  evidence). Synthetic-only diagnostics: real Colab T4 v1 smokes and 0.5B/1.5B
  v2 triage; full 1.5B training/evaluation failed quality gates; 3B paused at
  synced step-200 checkpoint (resumable; pending owner stop/go; no 3B result);
  Groq/Gemini front-end diagnostic and official hybrid evaluation failed D-09
  gates and the 85–90% target; deterministic language path authoritative and
  this experiment closed/not selected. Exact metrics, hashes and provenance are
  in [`p6-dataset-and-evaluation.md`](p6-dataset-and-evaluation.md),
  [`p6-model-card.md`](p6-model-card.md) and D-20/D-21. Select the smallest
  passing D-09 + creative diagnostics with acceptable local serving/latency;
  D-09 thresholds and human-data budgets (0/300–600, 0/150–300) are unchanged,
  human data/A1 acceptance and DR-01..DR-10 domain review are Deferred (future
  scope) per D-22 (not current-phase blockers; A1 acceptance not claimed/passed;
  never fabricated or uploaded), and historical `p6-synthetic-v9`/`p6-creative-v1`
  are preserved. See `environment-and-training-profile.md`.
