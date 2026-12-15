# WEAVE — Future Plans (Post-R1)

This document records capabilities that are deliberately outside R1. It exists to
prevent scope creep into the MVP and to preserve the SRS's `Future`/`Should`
intent. Nothing here is an R1 acceptance obligation.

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
| Corrected-pattern search (correction engine) | Should; §19.1 conflict | Not an A1–A8 gate, but §19.1 lists bounded correction as included. Defer only with owner waiver (Q-18/D-15). | Stable validator, hard/soft constraint model, search bounds. |
| CSV matrix/draft export | Should | Useful but not required for the core gates. | Stable export schema. |
| PDF summary report | Should | Presentation/reporting, not core correctness. | HTML/PDF renderer and accepted report schema. |
| Broken twill | Should | Transformation continuity needs verification. | Twill/transform golden corpus. |
| Interactive matrix/draft editing (beyond inspection + manual DSL/spec input) | Ambiguous | §20.1 says "editor" but §12.1/Appendix A specify inspection only; no edit behavior is defined (Q-17). | Explicit editing requirements, commands, undo/revision model, API surface. |
| Multi-user accounts/authorization | Open | R1 can be local/trusted-network. | Auth provider, project/artifact authorization, audit. |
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
   larger previews; still clearly non-physical unless mechanics are added.
8. **Operational maturity** — auth/multi-user, hosted inference, observability,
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

- R1 acceptance gates A1–A8/G9/G10 are met;
- the domain reviewer approves a broader structure registry;
- a concrete loom/machine format is verified;
- users require multi-user deployment;
- correction/export demand justifies the additional surface.

Until then, future work stays out of `plans/phase-*.md` implementation scope.
