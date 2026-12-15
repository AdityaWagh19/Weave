# WEAVE — Project Context

## 1. Identity

| Field | Value |
|---|---|
| Project | WEAVE |
| Source | WEAVE-SRS-001, Version 1.0, 10 December 2026 |
| System type | Software-only AIML + computational weaving system |
| Primary execution target | Software-simulated shaft-based dobby loom |
| First release | R1 (bounded vertical workflow) |
| Status | Requirements baseline; no application code yet |

WEAVE translates a natural-language textile description into a formal WEAVE DSL
program, compiles it to a canonical intermediate representation (IR), generates
and verifies an interlacement structure, maps it to a dobby loom draft, executes
the draft in a discrete-event simulator, and renders the result in 2D and a
simplified 3D loom view.

The defining architectural claim is **model containment**: the language model
interprets language, but deterministic, independently testable modules own
correctness. The model never executes code and never mutates designs directly.

## 2. Problem and objective

Textile weave design sits between informal language ("a blue-and-white 2/2 twill
with a 4-pick float limit") and a precise loom program (threading, tie-up,
treadling/lift plan, shed sequence). The gap is error-prone: terminology is
ambiguous, a visually plausible matrix may be unrealizable on a given shaft
count, and float/symmetry constraints are easy to violate at repeat boundaries.

R1 must demonstrate an end-to-end, reproducible path:

- informal request → explicit, inspectable DesignSpec (with assumptions and
  clarification questions);
- DesignSpec → deterministic, parsed, semantically valid DSL;
- DSL → versioned canonical IR;
- IR → interlacement matrix with provenance;
- matrix → deterministic validation evidence with coordinates;
- matrix → executable dobby draft whose reconstructed topology equals the
  matrix;
- draft → simulated pick sequence whose final fabric state equals the draft;
- all artifacts → inspectable 2D/3D views and exports.

Success is not "the model produced something plausible". Success is that every
stage either produces a validated artifact or an explicit, structured failure,
and that accepted artifacts can be reloaded and reproduced.

## 3. Domain primer

These definitions are working summaries; the SRS glossary is authoritative for
terminology, and textile definitions still require domain review.

| Term | Working meaning |
|---|---|
| Warp | Lengthwise yarns held under tension. |
| Weft / pick | Crosswise yarn inserted through the shed; one insertion is a pick. |
| End | One warp yarn. |
| Interlacement | Over/under relation at a warp/weft crossing. |
| Float | Consecutive crossings where a yarn stays on the same face. |
| Repeat | Fundamental repeating unit of a structure. |
| Draft | Loom-control plan: threading, tie-up, treadling, or an equivalent lift plan. |
| Threading | Assignment of warp ends to shafts/heddles. |
| Tie-up | Mapping of treadles to the shafts they raise. |
| Treadling | Treadle activation sequence per pick. |
| Lift plan | Shafts raised for each pick; the direct execution form. |
| Dobby | Shaft-based loom controlling groups of ends, not individual ends (contrast Jacquard). |
| Reed / beat-up | Pushes the newly inserted pick to the fell of the cloth. |
| Shed | Opening between separated warp ends through which weft is inserted. |

R1 structure vocabulary (SRS §8.2): plain weave and derivatives, bounded
basket/rib variants, twill families and common variants, satin/sateen variants,
and diamond and herringbone produced by documented transformations. Broken twill
is a `Should`; multi-layer/double cloth is `Future`.

## 4. Scope boundary

### Inside R1

- Natural-language interpretation to a typed DesignSpec, including explicit
  assumptions and clarification requests.
- Model-generated or model-assisted candidate DSL, always parsed and validated.
- WEAVE DSL, lexer/parser, AST, semantic analyser, canonical versioned IR.
- Deterministic pattern generation for the R1 structure families.
- Deterministic validation: matrix invariants, float limits (including cyclic
  repeat boundaries), repeat/periodicity, symmetry modes, constraint conflicts,
  draft/loom capability, simulation invariants.
- Draft generation: threading, tie-up, treadling and lift plan for a configurable
  software dobby profile; reconstruction check against the source matrix.
- Discrete-event, legal-transition loom simulator with pause/resume/step/reset,
  ordered events, deterministic replay, and final-topology verification.
- 2D matrix/draft visualization and a simplified, synchronized 3D loom view.
- PostgreSQL-backed projects/artifacts, versioning, exports (`.weave`, JSON;
  PNG/SVG required; CSV/PDF `Should`).
- Versioned HTTP JSON API and WebSocket simulation event stream.

### Outside R1

Physical loom actuation, hardware connectivity, industrial certification,
universal weave support, physically accurate yarn mechanics, finite-element
cloth simulation, full Jacquard control, and industrial machine protocols.
Guaranteed support for every textile construction is explicitly excluded.

## 5. Operating concept

```text
prompt
  → normalized request + clarification/assumptions
  → validated DesignSpec
  → candidate WEAVE DSL
  → lexer/parser → AST → semantic analysis
  → canonical Weave IR
  → pattern generator → interlacement matrix
  → structural validation
  → draft generator → threading/tie-up/treadling/lift plan
  → loom capability + draft reconstruction validation
  → discrete-event simulator → events + final fabric state
  → 2D/3D renderer + exports
```

The SRS allows a modular monolith for R1: one API service with independently
testable packages, a separate browser frontend, PostgreSQL, and replaceable
artifact storage. Model inference may be local or hosted and must be separable
from request-time deterministic execution.

## 6. Actors

The SRS is engineering-focused and does not define a user model. The following
are derived planning roles, not confirmed product requirements:

| Actor | Interest |
|---|---|
| Design requester | Submits a natural-language brief, answers clarifications, reviews assumptions. |
| Textile domain reviewer | Validates structure definitions, float conventions, draft semantics and golden examples. |
| Engineer/operator | Runs the API/frontend, inspects DSL/IR/validation artifacts, exports results. |
| ML engineer | Curates datasets, fine-tunes/evaluates the SLM, monitors inference quality. |
| QA/acceptance reviewer | Executes golden, property, integration and end-to-end scenarios. |

R1 authentication is not specified ("if accounts are enabled"). D-14 chooses a
single-user, local/trusted-network baseline with no accounts; any public or
multi-user exposure requires authentication and per-project authorization first.
Multi-user operation is deferred, not assumed.

## 7. Design principles

1. **Deterministic core** — same normalized specification, engine versions and
   configuration produce the same canonical IR, matrix, draft and logical
   simulation trace.
2. **Model containment** — model output is untrusted data until schema, grammar,
   semantic, structural and capability checks pass.
3. **Single source of truth** — downstream modules consume versioned canonical
   artifacts, not ad-hoc request state.
4. **Explainability** — findings identify rule, expected/actual values and
   coordinates; inferred values are distinguishable from explicit ones.
5. **Extensibility** — generators, validators, transformations and loom backends
   sit behind explicit registries/interfaces.
6. **Reproducibility** — artifacts record source, model, grammar, generator,
   validator and simulator versions plus content hashes.

## 8. Assumptions

From SRS §19.2, plus planning assumptions marked explicitly:

| ID | Assumption | Status |
|---|---|---|
| A-01 | Authoritative textile references and periodic weaving-expert review are available. | SRS assumption; critical dependency. |
| A-02 | A bounded dobby subset is sufficient for R1. | SRS assumption. |
| A-03 | A small pretrained instruction model can be fine-tuned/adapted on a curated dataset within project constraints. | SRS assumption; high risk, validate early. |
| A-04 | Synthetic patterns provide scale while real references provide grounding. | SRS assumption. |
| A-05 | A bounded shaft-mapping algorithm covers the R1 pattern set. | SRS assumption; see draft analysis. |
| A-06 | A single-user/local deployment is acceptable for R1 demos. | Planning assumption, not SRS-confirmed. |
| A-07 | A single API worker can host in-process simulation sessions for R1. | Planning assumption; affects concurrency design. |
| A-08 | The 16-week schedule in SRS §20.2 is indicative, not a contractual deadline. | Planning assumption. |
| A-09 | The measured 8 GB RAM / 4 GB GPU workstation is a development reference; cloud GPU training is allowed when local memory is insufficient. | Planning assumption; D-17/Q-19. |
| A-10 | Model weights, adapters, raw datasets and generated artifacts are stored outside Git; only manifests, configs, evaluation reports and generation code are committed. | Engineering policy; see `environment-and-training-profile.md`. |

## 9. Constraints

- Software-only; no hardware control or physical-loom claims.
- Python backend; WebGL2-capable browser frontend for 3D; no GPU required for
  deterministic compilation/validation/simulation.
- Model training is offline and separable; request-time inference may be local
  or hosted.
- Local training must fit the measured 4 GB VRAM / 8 GB RAM envelope (D-17) or
  use an approved cloud GPU run. No full fine-tuning, 7B local training or
  training from scratch in R1.
- Model weights, adapters, raw datasets and generated artifacts stay out of Git;
  only reproducible configs, manifests, reports and generation code are committed.
- All inter-module payloads schema-validated and versioned.
- Frontend is never the authority for textile validation.
- No arbitrary host-language execution in DSL or model output.
- PostgreSQL required for relational metadata; large artifacts use replaceable
  object storage/filesystem abstraction.
- Physical quantities must carry units; no unitless density; reject NaN,
  infinity, negative dimensions and unsupported units.
- Configurable bounds on matrix size, repeat size, transformation depth,
  correction search and event retention.

## 10. Source analysis

### Explicit and confirmed (R1)

The SRS states mandatory requirements for the DSL/compiler, IR, pattern engine,
validation, draft generation, simulator, visualization, persistence, API and
non-functional behaviour. Appendix A provides the initial FR register; §18.1
defines acceptance gates A1–A8. These are treated as confirmed R1 obligations,
subject to the SRS's own caveat that textile conventions need domain validation.

### Proposed, not yet frozen

- Canonical coordinate convention (rows = picks, columns = ends, `1` = warp over)
  is "recommended", not mandated; Appendix C requires it to be frozen.
- Float semantics (counting crossings, cyclic boundary handling, separate
  warp/weft limits) are described but explicitly left for definition.
- Repeat semantics (fundamental vs expanded, compatibility diagnostics) are
  described but not fully specified.
- Shaft assignment "may use deterministic heuristics or a constraint solver";
  the algorithm and search bounds are not fixed.
- Treadle realization and whether multiple treadles may be active per pick are
  not fixed.
- The DSL surface in §5.2 is explicitly illustrative; the grammar is not frozen.
- Model family, size, inference deployment and acceptance thresholds are
  explicitly implementation decisions.
- 3D abstraction level (tube meshes vs simplified curves) is optional/undefined.
- Authentication is conditional ("if accounts are enabled").
- Correction engine scope is contradictory: Appendix A marks it `Should` and
  §9.9 calls it optional, but §19.1 lists bounded constraint-aware correction as
  included (Q-18/D-15). It needs an explicit owner decision; it is not silently
  treated as deferred.
- PDF/CSV exports are `Should`, not hard R1 gates (Q-16/Q-10).

### Implied requirements (engineering necessity, not verbatim SRS)

These are needed to make the stated workflow operable and are recorded as derived
requirements in `requirements.md`:

- Artifact retrieval/version endpoints and a stable error envelope, beyond the
  proposed endpoint list.
- An explicit orchestration layer that sequences NLP → DSL → compile → pattern →
  validate → draft → simulate and persists intermediate artifacts.
- A simulation session manager and event replay/snapshot protocol consistent
  with the WebSocket reconnect requirement.
- A frontend workflow for clarification/assumption approval and artifact
  inspection, implied by the explainability and usability requirements.
- Deterministic canonical serialization rules (the SRS requires byte-equivalent
  IR but does not name a canonicalization algorithm).
- A concrete unit-normalization and colour-normalization scheme.

### Missing or contradictory specifications

The full register is in `decisions.md`. The highest-impact items:

1. **IR/matrix ordering**: the IR schema includes `interlacement.matrix_ref`, but
   the compiler is defined to run before the pattern engine. The IR cannot contain
   a generated matrix reference at compile time.
2. **DSL example vs twill formula**: `repeat: 8x8, step: 2, balance: 2/2` does not
   produce a standard 2/2 twill under the illustrative formula in §8.3. An 8-wide
   structural repeat is incompatible with a 2/2 balance (`n = k + l = 4`); 8×8 can
   only be a generated region/declared tiling. Parameter meanings and a corrected
   example are required.
3. **Float boundary semantics**: cyclic vs finite, crossing count vs yarn segment,
   separate warp/weft limits, and first-violation reporting need a frozen rule.
4. **Repeat compatibility**: an 8×8 generated region of a 4×4 declared/fundamental
   twill is a valid tiling, but §4.4 says incompatible repeats must diagnose rather
   than resize. The compatibility rule is undefined.
5. **Draft mapping complexity**: under a single-shaft-per-end, one-shed-per-pick
   dobby model, the minimum shaft count is exactly the number of distinct column
   lift signatures. That is a deterministic grouping problem, not a search
   problem. The SRS's "constraint solver" framing may be unnecessary unless
   conventional drafts, heddle capacity, or multi-treadle activation are required.
6. **Treadle semantics**: "treadle activation(s) per pick" permits multiple
   treadles, changing the mapping problem; R1 needs an explicit restriction.
7. **Structure definitions**: basket/rib, satin/sateen variants, diamond and
   herringbone lack precise parameterizations and reference matrices.
8. **Acceptance threshold A1**: "measured, documented rate" and "project
   threshold" have no numeric target.
9. **3D acceptance**: "synchronized" and "30 FPS reference scene" are not
   measurable without a defined scene and tolerance.
10. **Canonical units/serialization**: no canonical unit system or JSON
    canonicalization algorithm is named.
11. **Export priority**: Appendix A marks 2D image export `Should`, while §14.4's
    export table marks PNG/SVG `Required`. The plans follow §14.4 and record the
    conflict (Q-16); the owner must confirm.
12. **2D editor vs view**: §20.1 calls P7 a "2D draft editor", but §12.1 and
    Appendix A require rendering/inspection/selection, not an editing model. No
    editing behavior, edit commands or persistence workflow are specified. The
    plans scope R1 as inspect/view plus manual DSL/DesignSpec input (Q-17); a
    real editor is not silently promised.
13. **Correction engine scope**: §19.1 lists "bounded constraint-aware correction"
    as included in R1, while FR-COR is `Should` and §9.9 calls the module
    optional. The plans propose deferral only with explicit owner approval
    (D-15/Q-18); a gate omission is not treated as authorization to drop it.

## 11. Feasibility summary

| Area | Assessment | Rationale |
|---|---|---|
| DSL, compiler, IR | High feasibility | Conventional parsing/typing; Lark and Pydantic are adequate. Freeze grammar and canonicalization early. |
| Pattern generators | High feasibility for a narrow registry | Matrix formulas are simple; textile naming/conventions are the risk, not computation. |
| Validation | High feasibility | Float/run checks, tiling, symmetry and capability checks are deterministic and testable. Boundary semantics must be frozen. |
| Draft generation | High feasibility, but scope must be clarified | Signature grouping yields an exact, deterministic draft for the stated model; conventional drafting expectations could require more. |
| Simulator | High feasibility | Small explicit state machine; event sourcing and replay are well understood. Main risks are step granularity and multi-worker sessions. |
| SLM | Medium feasibility with a bounded training plan | The measured GTX 1650 (4 GB) and 8 GB RAM support 0.5B–1.5B LoRA/QLoRA or cloud adaptation, not 7B/full fine-tuning. The deterministic DSL emitter removes syntax risk. See `environment-and-training-profile.md` and D-17. |
| 3D visualization | Medium feasibility | A simplified mechanism + textured fabric is achievable; per-yarn tube geometry at 256×256 is not a sensible default. |
| Integration/persistence | Medium feasibility | Broad API/persistence/export surface; modular monolith and single-worker simulation keep it tractable. |
| Overall schedule | Aggressive | The SRS itself recommends a vertical slice before SLM/3D. Plans follow that order and treat the 16-week table as indicative. |

The deterministic core should be built and proven before the SLM and 3D work. If
schedule pressure occurs, reduce the structure set or defer `Should` features
before weakening verification.

## 12. Glossary

See SRS §1.4 for the authoritative glossary. Additional project terms:

| Term | Meaning |
|---|---|
| DesignSpec | Normalized, typed interpretation of a request, with assumptions/clarifications. |
| Weave IR | Versioned canonical compiled design; independent of model and, where practical, loom profile. |
| PatternArtifact | Generated matrix plus repeat, encoding, generator/transformation provenance and hash. |
| Draft | Loom realization: threading, tie-up, treadling/lift plan, profile. |
| Capability error | A structurally valid design that cannot be realized on the selected loom profile. |
| Inconclusive | Validation could neither prove nor disprove a constraint within configured bounds. |
| Vertical slice | One end-to-end twill path through DSL → IR → matrix → draft → simulation → comparison, before broadening scope. |
