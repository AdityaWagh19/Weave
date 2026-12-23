# WEAVE — Future Plans (Post-R1)

This document records capabilities that are deliberately outside R1 or deferred.
It exists to prevent scope creep into the MVP and to preserve the SRS's
`Future`/`Should` intent. The capabilities listed below are not R1 acceptance
obligations.

> **Scope update (2026-12-21):** the creative weaving layer (D-18/D-19) is now
> implemented and tested (commit `a53bf53`) in-scope work, not deferred post-R1
> work. **D-20** (confirmed 2026-12-21) approves optional cloud-assisted
> LoRA/QLoRA training and synthetic-only evaluation sweeps via Google Colab
> CLI / cloud GPU for synthetic/curriculum data only, with local-only
> default/fallback and guardrails against uploading human-authored held-out
> prompts, human-reviewed seeds, private/user data or secrets; Colab
> tooling/runbook/configs and dry-run verification are delivered, and real
> Colab T4 v1 smoke/v2 triage runs have been executed. **D-21** (confirmed
> 2026-12-21; data/tooling/local smoke and real Colab v1 smoke/v2 triage
> complete; 1.5B selected triage winner; full winner run in progress; 3B not
> started) delivered the creative synthetic dataset `p6-creative-v2` (17,355
> records), the independent assistant-authored creative diagnostic set
> `p6-creative-independent-v1` (680 prompts, not human acceptance-eligible),
> consistent Qwen2.5-Instruct 0.5B/1.5B/3B smoke/full configs, and a local
> 100-step pipeline smoke on `p6-creative-v1` (underfit, not quality evidence).
> Both 0.5B/1.5B triage runs fail the T4 latency gate and are synthetic
> diagnostics only. Human data (0/300–600, 0/150–300), A1, D-09 thresholds,
> local inference first-class and the deterministic offline core remain
> unchanged. Everything below remains deferred or out of scope unless
> separately re-scoped.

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
  schema, golden matrix, float/draft expectations and domain review.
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

- R1 acceptance gates A1–A8/G9/G10 are met (A1 remains gated on real
  human-authored held-out and human-reviewed data, not synthetic/diagnostic
  data);
- the domain reviewer approves a broader structure registry;
- a concrete loom/machine format is verified;
- users require multi-user deployment;
- correction/export demand justifies the additional surface;
- the owner makes an explicit decision on any 7B+ training/inference (D-20
  requires a separate explicit owner decision) or on hosted inference at request
  time (local inference remains first-class; cloud compute is training and
  synthetic-only evaluation sweeps under D-20).

Until then, future work stays out of `plans/phase-*.md` implementation scope.

## 6. Cloud-assisted training policy (confirmed, D-20; not a post-R1 deferral)

> **STATUS: CONFIRMED OPTIONAL POLICY (D-20, project owner, 2026-12-21).**
> Local-only training remains the default/fallback. Optional cloud-assisted
> LoRA/QLoRA training and synthetic-only evaluation sweeps are approved for
> synthetic/curriculum data only, with the guardrails below. This is active
> training policy, not deferred post-R1 work, and does not affect request-time
> architecture.

- **Allowed:** optional cloud-assisted LoRA/QLoRA training and synthetic-only
  evaluation sweeps using Google Colab CLI (Linux/macOS, native Windows via the
  isolated CLI, or WSL2/Linux runner) on cloud GPUs such as T4/L4/A100/H100
  (current account permits T4 only), for synthetic/curriculum
  datasets only (including the delivered D-21 `p6-creative-v2`/independent
  creative diagnostics work; real Colab T4 v1 smokes and 0.5B/1.5B v2 triage
  complete; full 1.5B winner run in progress; 3B not started).
- **Never upload:** human-authored held-out prompts, human-reviewed seeds,
  private/user data, secrets or credentials. Human-authored held-out evaluation
  stays local/controlled; human-reviewed seeds remain 0/300–600 and
  human-authored held-out prompts remain 0/150–300, and neither may ever be
  fabricated. Local-only remains the default/fallback.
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
- **Model/data strategy (D-21; data/tooling/local smoke and real Colab v1
  smoke/v2 triage complete; 1.5B selected triage winner; full winner run in
  progress; 3B not started):** consistent `Qwen2.5-Instruct` 0.5B/1.5B/3B ladder with
  the same tokenizer/prompt/target/data split/eval/LoRA recipe. Delivered:
  `p6-creative-v2` (17,355 synthetic records: 15,587 train / 1,768 validation,
  2,890 groups, 0 shared; 12,099 creative/69.71% + 5,256 legacy; manifest
  `ml/data_generation/manifests/p6-creative-v2.manifest.json`, file SHA-256
  `2114375ffbfb4a216b823a6c867ee72639440a08f9088e4f236869dca0f68b6f`, dataset
  hash `8d76df1a115a37bec33ca7992a22188aaa64a1f14032325a40c4894c18501567`);
  independent creative diagnostics `p6-creative-independent-v1` (680
  assistant-authored prompts / 170 disjoint groups, zero overlap with v2,
  not human acceptance-eligible; manifest
  `ml/data_generation/manifests/p6-creative-independent-v1.manifest.json`, file
  SHA-256 `b006be586fe4b3454d9cab938ad817aae4f48373b7fbf47ffa78b0ba80e05177`);
  Colab runbook/tooling/configs (`ml/training/COLAB_TRAINING.md`,
  `ml/training/colab_train.py`, `ml/training/configs/p6-creative-*`) with
  synthetic-only guard, bundle/hash verification and dry-run verified safety
  counts 15,587/1,768/680; and a local 100-step smoke on `p6-creative-v1`
  (3,959 records; Qwen2.5-0.5B FP16 LoRA, GTX 1650, peak VRAM 2.715 GB,
  667.8 s, val_loss 0.9148 -> 0.3621; 30-case slice schema 0.8571, exact
  supported 0.3929, E2E 0.6071, creative exact 0/7, latency mean 4.29 s/p95
  8.66 s — clearly underfit pipeline smoke, **not** quality/A1 evidence).
  Smoke/full configs share recipe (smoke: 100 steps, 20+20 eval on v1; full:
  max_steps 2000/one epoch, grad_accum 8, evaluation every 100 steps, save
  every 200, validation_limit 400, independent_eval_limit 680 for the winner on
  v2 with evaluation `p6-creative-independent-v1`; `precision=auto` FP16 on
  Turing/T4, BF16 only compute capability >=8). Local 100-step pipeline smoke,
  real Colab T4 v1 smokes and clean 0.5B/1.5B v2 triage diagnostics completed
  (1.5B selected winner on quality; both fail T4 latency p95 gate; synthetic
  diagnostics only); full 1.5B winner run in progress; 3B trained only if both
  smaller candidates fail quality gates. Select the smallest passing D-09 +
  creative diagnostics with acceptable local serving/latency; D-09 thresholds,
  human data (0/300–600, 0/150–300) and A1 status unchanged. Historical `p6-synthetic-v9` (3,647 records) and
  `p6-creative-v1` are preserved. See `environment-and-training-profile.md` and
  D-20/D-21 for details.
