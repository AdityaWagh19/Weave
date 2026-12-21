# WEAVE — Project Context

## 1. Identity

| Field | Value |
|---|---|
| Project | WEAVE |
| Source | WEAVE-SRS-001, Version 1.0, 10 December 2026 |
| System type | Software-only AIML + computational weaving system |
| Primary execution target | Software-simulated shaft-based dobby loom |
| First release | R1 (bounded vertical workflow) |
| Status | P0–P5 deterministic core implemented; P6 NL layer/training diagnostic in progress; creative weaving layer implemented and tested; A1 blocked on human-authored held-out and human-reviewed data |

WEAVE is a deep, weaving-specific creative design system. It translates a
natural-language creative weaving request into a rich DesignSpec, emits a
weaving-specific WEAVE DSL program, compiles it to a canonical intermediate
representation (IR), generates and verifies an interlacement structure, maps it
to a dobby loom draft, and executes the draft in a discrete-event simulator.
Alongside the existing pipeline-driven loom simulation (pattern → draft → loom
simulation → 2D/3D), WEAVE now also has a higher-level creative design preview:
motif, colour and placement rendered on the design's fabric/panel/garment
context (implemented, D-18/D-19).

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
and that accepted artifacts can be reloaded and reproduced. The in-progress
creative weaving layer extends this same rule to creative intent: unrealizable
motifs, panels or loom limits are reported as structured capability limitations,
never silently simplified or hidden.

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
- Creative weaving layer (implemented, D-18/D-19): optional additive creative
  DesignSpec fields (application, physical dimensions, colourways, motifs,
  panels, construction), optional creative DSL declarations and IR `creative`
  section, deterministic motif masks and lowering with structured capability
  limitations, realization through the existing pipeline, higher-level
  deterministic DesignPreview + SVG, and a separate DesignSession state machine.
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

The creative weaving layer (in progress) wraps and extends this pipeline without
replacing it:

```text
creative request
  → DesignSession: interpretation → clarification → patch/update
  → rich DesignSpec (schema 1.0 + optional creative fields)
  → deterministic emitter → creative DSL declarations (optional)
  → WeaveIR (v1.0 + optional creative section)
  → base PatternArtifact → creative lowering (motif masks, panel placement/tiling,
      structured capability limitations) → lowered PatternArtifact
  → existing validation → draft → loom simulation
  → higher-level DesignPreview (motif/colourway/panel/application context) + SVG
```

The existing pipeline-driven loom simulation and the higher-level creative
design preview are two distinct layers; DesignSession is also distinct from the
P5 loom simulator state machine.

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
| A-09 | The measured 8 GB RAM / 4 GB GPU workstation is the reference development and training environment; training is local-only with no cloud/remote GPU. | Planning assumption; D-17/Q-19. D-20 cloud-assisted training assessment is Proposed and not active; it does not change D-17/Q-19 unless explicitly approved. |
| A-10 | Model weights, adapters, raw datasets and generated artifacts are stored outside Git; only manifests, configs, evaluation reports and generation code are committed. | Engineering policy; see `environment-and-training-profile.md`. |

## 9. Constraints

- Software-only; no hardware control or physical-loom claims.
- Python backend; WebGL2-capable browser frontend for 3D; no GPU required for
  deterministic compilation/validation/simulation.
- Model training is offline and local-only; request-time inference is local.
- Local training must fit the measured 4 GB VRAM / 8 GB RAM envelope (D-17).
  No cloud/remote training, no full fine-tuning, no 7B local training and no
  training from scratch in R1. D-20 records a **Proposed, not-active**
  assessment of optional cloud-assisted training for synthetic/curriculum data
  only; it does not change D-17/Q-19 unless explicitly approved, and never
  permits uploading human-authored held-out prompts.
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

### Resolved by the decision register

The SRS left several conventions and product choices open. All were confirmed by
the project owner on 2026-12-15; the normative record is `decisions.md`.

- Canonical coordinate convention (D-01): rows = picks, columns = ends,
  `1` = warp over.
- Float semantics (D-02), repeat semantics (D-03) and the draft/treadle model
  (D-05) are frozen in the decision register and domain model.
- DSL surface (D-06): grammar v1.0 is frozen with lowercase keywords, typed
  units, `WxH` dimensions and strict unknown-field errors.
- Structure registry (D-11): plain, 2/2 basket, twill 2/2, 2/1 and 3/1, 5-/8-end
  satin/sateen, diamond and herringbone. Rib, broken twill and multi-layer
  structures are deferred.
- Model role and selection (D-07/D-08): the deterministic emitter is the
  guaranteed path; the model is selected from a fixed candidate set by a
  held-out benchmark. Training is local-only (D-17).
- Acceptance thresholds (D-09): numeric and confirmed; local compute constrains
  the model, not the thresholds.
- Deployment/persistence (D-14): single-user local/trusted deployment without
  accounts; authentication is required before public exposure.
- 3D reference scene (D-12): 1280x720, 60 FPS target / 30 FPS floor, LOD and a
  2D fallback; the 2D workspace is inspect-only in R1.
- Exports (D-16): `.weave`, ZIP/JSON, PNG and SVG are required; CSV/PDF are
  `Should`.
- Correction (D-15): deferred with an explicit owner waiver.
- Creative weaving layer (D-18/D-19, implemented): additive optional creative
  DesignSpec/DSL/IR fields with omission-when-absent hash preservation;
  deterministic motif masks, lowering with structured capability limitations,
  DesignPreview + SVG and DesignSession separate from loom simulation. This
  layer is now in scope and is no longer deferred post-R1 work.
- Optional cloud-assisted training (D-20): **Proposed assessment only, not
  active**; optional cloud GPU (e.g. Google Colab CLI) for larger local-scale
  QLoRA runs on synthetic/curriculum data only, never human-authored held-out
  prompts; local inference remains first-class; does not change D-17/Q-19
  unless explicitly approved.

Textile formulas and golden matrices still require domain-review evidence. That
is an evidence obligation, not an unresolved decision.

### SRS gaps and their resolutions

The full register is in `decisions.md`. The highest-impact gaps and how R1 closes
them:

1. **IR/matrix ordering** — the IR is immutable and contains no generated matrix
   reference; the matrix is a hash-linked `PatternArtifact` (D-04).
2. **DSL example vs twill formula** — standard 2/2 twill is `n=4, s=1, k=2`; the
   SRS 8x8/step-2 example is illustrative, and 8x8 is a generated region
   (D-11/Q-04).
3. **Float and repeat boundaries** — periodic and linear scopes are both
   reported; float counting, boundary handling and repeat compatibility are
   frozen in D-02/D-03 and Q-13.
4. **Draft mapping** — minimum shafts equal the number of distinct column
   signatures; R1 accepts any executable draft with one treadle per pick (D-05).
5. **Structure definitions** — the bounded D-11 registry is frozen; unknown names
   and unsupported parameter combinations are errors, never invented.
6. **Acceptance thresholds** — A1/A7/model gates are numeric and confirmed in
   D-09; local-only compute constrains the model, not the thresholds (D-17).
7. **3D acceptance** — the reference scene and visual tolerance are defined in
   D-12 and `testing.md`.
8. **Canonical units/serialization** — centimetres, density units, tex and
   crossings are frozen, with canonical JSON and hashing in D-10.
9. **Export priority** — §14.4 governs: PNG/SVG are required R1 exports; CSV and
   PDF are `Should` (D-16/Q-16).
10. **2D editor vs inspector** — R1 is inspect/view plus manual DSL/DesignSpec
    input; the higher-level creative DesignPreview renderer is in scope
    (D-19), while interactive matrix/draft editing remains post-R1 (D-12/Q-17).
11. **Correction scope** — deferred from R1 with an explicit owner waiver
    (D-15/Q-18); it is not an A1–A8 gate.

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

## 11. Feasibility summary

| Area | Assessment | Rationale |
|---|---|---|
| DSL, compiler, IR | High feasibility | Conventional parsing/typing; Lark and Pydantic are adequate. Grammar v1.0 and canonicalization rules are frozen. |
| Pattern generators | High feasibility for a narrow registry | Matrix formulas are simple; textile naming/conventions are the risk, not computation. |
| Validation | High feasibility | Float/run checks, tiling, symmetry and capability checks are deterministic and testable. Boundary semantics are frozen in D-02/D-03. |
| Draft generation | High feasibility | Signature grouping yields an exact, deterministic draft for the confirmed D-05 model; conventional drafting aesthetics are not required in R1. |
| Simulator | High feasibility | Small explicit state machine; event sourcing and replay are well understood. Main risks are step granularity and multi-worker sessions. |
| SLM | Medium feasibility with a bounded local training plan | The measured GTX 1650 (4 GB) and 8 GB RAM support 0.5B–1.5B LoRA/QLoRA locally, not 7B/full fine-tuning. Training is local-only (D-17). The deterministic DSL emitter removes syntax risk. See `environment-and-training-profile.md`. |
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
| DesignSpec | Normalized, typed interpretation of a request, with assumptions/clarifications; schema 1.0 with optional additive creative fields. |
| Weave IR | Versioned canonical compiled design; independent of model and, where practical, loom profile; optional `creative` section emitted only when present. |
| Motif / panel / colourway | Declarative creative definitions (deterministic mask, placed/tiled region, named warp/weft colour sequence) with DSL-safe IDs. |
| Capability limitation | Structured record that part of creative intent is not realized (e.g. panel clipping, out-of-bounds, motif clipping, draft/loom/simulation failure), with no silent simplification. |
| DesignPreview | Higher-level hash-linked deterministic preview of motif/colour/placement on fabric/panel/garment context, separate from loom simulation views. |
| DesignSession | Deterministic creative workflow state machine (interpretation → clarification → patch/update → validation → realization → completion), separate from the loom simulator state machine. |
| PatternArtifact | Generated matrix plus repeat, encoding, generator/transformation provenance and hash. |
| Draft | Loom realization: threading, tie-up, treadling/lift plan, profile. |
| Capability error | A structurally valid design that cannot be realized on the selected loom profile. |
| Inconclusive | Validation could neither prove nor disprove a constraint within configured bounds. |
| Vertical slice | One end-to-end twill path through DSL → IR → matrix → draft → simulation → comparison, before broadening scope. |
