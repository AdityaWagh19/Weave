# WEAVE — Future Plans (Post-R1)

This document records capabilities that are deliberately outside R1 or deferred.
It exists to prevent scope creep into the MVP and to preserve the SRS's
`Future`/`Should` intent. The capabilities listed below are not R1 acceptance
obligations.

> **Scope update (2026-12-21):** the creative weaving layer (D-18/D-19) is now
> implemented and tested in-scope work, not deferred post-R1 work. It adds optional
> creative DesignSpec fields, optional creative DSL declarations and IR
> `creative` section, deterministic motif masks/lowering with structured
> capability limitations, realization through the existing pipeline, the
> higher-level `DesignPreview` + SVG backend, and `DesignSession`. Everything
> below remains deferred or out of scope unless separately re-scoped.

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

## 5. Decision triggers

Revisit this list when:

- R1 acceptance gates A1–A8/G9/G10 are met (A1 remains gated on real
  human-authored held-out and human-reviewed data, not synthetic/diagnostic
  data);
- the domain reviewer approves a broader structure registry;
- a concrete loom/machine format is verified;
- users require multi-user deployment;
- correction/export demand justifies the additional surface;
- the owner makes an explicit decision on the D-20 cloud-assisted training
  assessment.

Until then, future work stays out of `plans/phase-*.md` implementation scope.

## 6. Proposed assessment — optional cloud-assisted training (NOT ACTIVE)

> **STATUS: PROPOSED / NOT YET ACTIVE.** This is an owner policy assessment
> recorded in D-20. It is **not approved**, does not change D-17/Q-19, and must
> not be implemented or described as policy unless the project owner explicitly
> approves a new decision amending D-17/Q-19.

- **What is being considered:** optional cloud-assisted training (Google Colab
  CLI / cloud GPU) for larger local-scale QLoRA runs that do not fit comfortably
  within the measured 4 GB VRAM / 8 GB RAM local envelope.
- **Hard conditions if ever approved:** applies only to synthetic/curriculum
  data; **must never upload human-authored held-out prompts** (or other
  human-authored held-out evaluation data); local inference remains first-class
  with no hosted inference dependency; deterministic core and human-data
  requirements are unchanged (real human-authored held-out 150–300 and
  human-reviewed seeds 300–600 remain required; D-09 thresholds are not
  weakened; synthetic/curriculum/independent diagnostic data are not
  acceptance-eligible).
- **Still prohibited regardless:** 7B local training, full fine-tuning of
  1.5B+, training from scratch, multi-GPU local training; the deterministic DSL
  emitter remains the guaranteed path.
- **Until explicitly approved:** local-only training stands (D-17/Q-19); see
  `environment-and-training-profile.md` and D-20 for the assessment details.
