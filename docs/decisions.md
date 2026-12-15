# WEAVE — Decision Register

This register records how the project resolves ambiguities in WEAVE-SRS-001. It
prevents assumptions from being silently treated as requirements.

Status values: **Confirmed**, **Proposed**, **Open**, **Deferred**. A
**Proposed** decision is a working choice with a documented rationale; it may be
implemented behind an interface but must be re-reviewed before being called final.
An **Open** decision blocks any task that would hard-code the choice.

## 1. Decision summary

| ID | Topic | Status | Blocks | Impact if changed |
|---|---|---|---|---|
| D-01 | Matrix coordinate convention and encoding | Proposed | P1, P2, P3 | Every module, golden data, renderer |
| D-02 | Float definition and boundary semantics | Proposed | P3 | Validation correctness, DSL constraint schema |
| D-03 | Repeat and fundamental-period semantics | Proposed | P1, P2, P3 | Generator parameter checks, diagnostics |
| D-04 | IR vs generated-pattern artifact boundary | Proposed | P1, P2, P8 | IR schema, API, persistence |
| D-05 | Draft generation and treadle model | Proposed | P4 | Draft algorithm, loom profiles, capability errors |
| D-06 | DSL surface and grammar freeze | Open/Proposed | P1, P6 | Parser, dataset, examples |
| D-07 | SLM role: DesignSpec extraction plus validated DSL path | Proposed | P6 | Dataset scope, evaluation, reliability |
| D-08 | Model family, size and inference deployment | Open | P6 | Cost, latency, hardware, licensing |
| D-09 | Numeric acceptance thresholds (A1/A7/model) | Proposed | P6, P7, P9 | Release decision, test pass/fail |
| D-10 | Canonical units and serialization/hashing | Proposed | P1, P2, P8 | Determinism, cross-platform hashes |
| D-11 | R1 structure definitions (basket/rib, satin, diamond, herringbone) | Open | P2, P3 | Golden corpus, validator expectations |
| D-12 | 3D visualization abstraction and performance scene | Proposed | P7 | Schedule, acceptance, browser performance |
| D-13 | Simulation step granularity and session/concurrency model | Proposed | P5, P8 | API commands, WebSocket events, deployment |
| D-14 | Persistence/auth/deployment baseline (single-user R1) | Proposed | P8 | Auth, storage backend, operations |
| D-15 | Correction engine scope | Open/Proposed deferral | Not scheduled | R1 scope conflict; owner waiver or implementation |
| D-16 | Export formats and envelope | Proposed | P8 | API, file formats, compatibility |
| D-17 | Reference compute envelope and training adaptation | Proposed | P0, P6 | Model size, data budget, local/cloud training |

## 2. Decisions

### D-01 — Matrix coordinate convention and encoding

**Status:** Proposed; requires domain sign-off before P1 golden data is frozen.

**Decision:** Adopt the SRS-recommended convention for all modules:

- Matrix rows index weft picks (`j`, 0-based, top to bottom in display).
- Matrix columns index warp ends (`i`, 0-based, left to right in display).
- `M[j,i] = 1` means warp end `i` passes **over** weft pick `j`.
- `M[j,i] = 0` means the weft passes over the warp at that crossing.
- The canonical encoding string is `warp_over=1`.
- Origin is the first pick / first end; no module infers orientation from display
  layout. Renderers alone map matrix coordinates to screen coordinates.

Reference plain weave 2×2:

```text
        end0 end1
pick0     1    0
pick1     0    1
```

**Rationale:** The SRS recommends this convention (§4.3–4.4) and it is the only
one used consistently in its examples. Freezing it prevents transpose/inversion
bugs across compiler, pattern, validation, draft and renderer.

**Alternatives:** rows = ends (common in some drafting software); `1 = weft over`;
origin at bottom-left. Any alternative requires a single conversion boundary and
new golden data. Not recommended after P1 starts.

**Validation:** Unit tests must prove that transpose, vertical inversion and
colour rendering do not silently change topology; a plain-weave reference matrix
must be identical in all modules. The convention must be recorded in the IR and
pattern artifact, not inferred.

**Impact:** If changed after P1, all golden matrices, draft reconstruction and
renderer coordinate mappings must be regenerated.

---

### D-02 — Float definition and boundary semantics

**Status:** Proposed; requires textile-domain review before P3 acceptance.

**Decision:**

- A **warp float of length L** is a maximal run of `L` consecutive `1`s in a
  matrix column (one warp end over `L` consecutive picks).
- A **weft float of length L** is a maximal run of `L` consecutive `0`s in a
  matrix row (one weft pick over `L` consecutive ends).
- Length is counted in **crossings/intervals**, not physical yarn length.
- A run of length `L` violates `max_float = K` iff `L > K`; a run of exactly `K`
  is legal. The first violating coordinate is the `(K+1)`-th crossing; the full
  span start/end is reported.
- Warp and weft limits are independent. The DSL may offer a shorthand
  `max_float` meaning both, but the normalized IR always stores
  `max_float_warp` and `max_float_weft`.
- **Periodic validation:** when a pattern is declared periodic, validate the
  fundamental repeat cyclically: runs may wrap from the last row/column to the
  first. Report whether the violating span crosses the repeat boundary.
- **Finite/expanded validation:** validate the expanded matrix linearly (outer
  edges do not wrap). Internal repeat seams are checked by the periodic check;
  the report may include both rule scopes.
- If the pattern is a single repeat and `require_periodic_repeat = true`, cyclic
  semantics apply; otherwise linear semantics apply. The chosen mode is recorded
  in the validation report.

**Rationale:** The SRS requires both directional and cyclic handling but leaves
the definition open (§9.3). This choice is simple, testable and matches the
DFA description.

**Alternatives:** count physical yarn segments (requires geometry, out of R1);
count "over" crossings only and infer the other direction; wrap all expanded
edges as if the cloth were infinite. These change validity results and must not
be mixed.

**Risks:** Textile conventions may count a float differently at the fabric edge
or may define a float as "over two or more" (so length 1 is not a float). The
golden corpus must include explicit boundary examples and a domain reviewer must
approve them.

---

### D-03 — Repeat and fundamental-period semantics

**Status:** Proposed.

**Decision:**

- A generator receives a **declared repeat unit** (the design's repeating tile,
  `p×e`) and optional **generated dimensions** (`P×E`, the rendered region). It
  returns the matrix plus the declared repeat and the **fundamental repeat** (the
  smallest period it actually generated, when computable).
- A generated region is accepted if it is an exact tiling of the declared repeat
  and the declared repeat is a whole multiple of the fundamental period. An 8×8
  generated region of a 4×4 fundamental 2/2 twill is valid and yields a 4×4
  fundamental inside an 8×8 expansion; it is **not** an error.
- If the requested dimensions are incompatible with the generator's parameter
  rules (for example, a basket variant requiring even block dimensions), the
  generator returns a diagnostic; it never silently resizes.
- The IR stores the declared repeat and generated dimensions separately. The
  `PatternArtifact` adds the computed fundamental repeat; the IR does not invent
  a fundamental period before generation.
- A fundamental period smaller than the declared repeat produces an **info**
  finding, not an error, unless a constraint explicitly requires the declared
  repeat to be fundamental.

**Rationale:** Resolves the apparent conflict between §4.4 (reject incompatible
repeats) and the common case of a tiled twill. It preserves both user intent and
structural truth.

**Validation:** Tiling property tests; repeat-compatibility negative tests;
golden metadata for twill/satin/diamond.

---

### D-04 — IR vs generated-pattern artifact boundary

**Status:** Proposed; high priority because the SRS schema is internally
inconsistent.

**Problem:** SRS §7.4 puts `interlacement.matrix_ref` inside `WeaveIR`, but the
compiler runs before the pattern engine (§3.1, §3.4). A compiled IR cannot contain
a reference to a matrix that does not exist yet.

**Decision:** Keep compiled IR immutable and split artifacts:

```text
WeaveIR (compiled design; no generated matrix)
  → PatternArtifact (matrix + repeat + generator/transform provenance + hash)
  → DraftArtifact (threading/tie-up/treadling/lift plan + profile + hash)
  → ValidationReport(s) (scope: pattern | draft | simulation)
  → SimulationRun (references exact draft/profile versions)
  → DesignBundle (manifest linking artifact hashes + versions)
```

`WeaveIR` declares `structure.repeat` (the declared repeat unit) and
`interlacement_spec` dimensions/encoding, but not a matrix reference.
`PatternArtifact` references `ir_hash` and adds the computed fundamental repeat.
Downstream artifacts never mutate the IR; they link by content hash.

**Rationale:** Preserves "single source of truth", artifact immutability and
reproducibility. Avoids a mutable IR or a compiler that secretly runs the pattern
engine.

**Alternative:** Make `interlacement` optional in `WeaveIR` and fill it after
pattern generation. Rejected as default because it makes the "canonical compiled
IR" mutable and complicates hashing/versioning. If the SRS owner insists on the
literal schema, use an optional field and a distinct `ResolvedDesign` artifact;
document the deviation.

**Impact:** IR schema, API response shapes, persistence tables and golden IR
tests must follow the split. The SRS's field names can be preserved in the
pattern artifact for familiarity.

---

### D-05 — Draft generation and treadle model

**Status:** Proposed; requires confirmation of what "valid draft" means for R1.

**Key finding:** For a single-shaft-per-end dobby with one shed per pick, a matrix
is realizable iff each warp end's **column lift signature** across all picks is
assigned to a shaft; ends with different signatures cannot share a shaft. The
minimum shaft count is exactly the number of distinct column signatures (plus
splits forced by heddle capacity). The draft is constructed deterministically:

1. Group ends by identical column signature.
2. Assign one shaft per signature (deterministic first-occurrence or sorted order).
   If heddle capacity is configured and a group exceeds it, split that group into
   multiple shafts with the same signature.
3. Thread each end to its assigned shaft (one of the group's split shafts).
4. For each pick, the lift set is the set of **all shafts** whose group signature
   has `1`; include every split shaft of a group.
5. The direct lift plan is canonical.
6. Treadle realization (if required): one treadle per distinct lift set, tie-up =
   that set, treadling = treadle ID per pick. If distinct lift sets exceed the
   profile's treadle count, report a capability error.

**Decision:** R1 uses this deterministic grouping algorithm. R1 assumes **one
treadle activation per pick**; multiple simultaneous treadles are not part of R1.
The direct lift plan is always produced; treadle realization is produced when the
profile supports it or when requested, otherwise a clear capability diagnostic is
returned. Conventional/industrial draft aesthetics (point draw, straight draw,
shaft minimization for style) are not required; any executable draft that
reconstructs the matrix satisfies R1.

**Rationale:** Removes an unnecessary constraint-solver/search risk, gives exact
minimum shafts, and is fully testable. The SRS allows deterministic heuristics
(§10.4) and only requires a valid mapping or a capability error.

**Alternatives:**
- Constraint solver over shaft assignments: unnecessary under the stated model;
  may be useful later for heddle capacity, multi-layer, or conventional drafts.
- Multiple treadles per pick: changes the problem to a union/set-cover problem;
  defer unless the domain requires it.
- Conventional draft generation: requires additional style rules; out of R1
  unless a domain reviewer makes it an acceptance condition.

**Risks:** If R1 is judged against conventional hand-weaving drafts rather than
executable drafts, signature grouping may produce unusual (but valid) threading.
Confirm this interpretation in P0. Heddle capacity and reed width are not in the
SRS `LoomProfile`; add them as optional capability fields if used.

---

### D-06 — DSL surface and grammar freeze

**Status:** Open for syntax details; Proposed for structure.

**Decision (proposed):**

- Declarative, no host-language expressions or function calls.
- Grammar version declared in the program; the parser rejects unsupported major
  versions.
- Lowercase keywords; identifiers `[A-Za-z_][A-Za-z0-9_]*`; double-quoted strings;
  `//` line comments and `/* ... */` block comments (to be frozen).
- Dimensions use an explicit `WxH` token (e.g., `8x8`) or separate warp/weft
  fields; the final grammar must not be ambiguous with arithmetic.
- `repeat` declares the design's repeat unit; optional `dimensions` requests a
  larger generated region. Do not infer the twill's structural repeat from the
  generated dimensions.
- Physical quantities use number + unit tokens (`24 ends_per_cm`,
  `4 crossings`); no unitless density.
- Colours are named identifiers resolved against a normalized palette or
  `#RRGGBB` literals; unknown names are errors.
- Constraints are typed declarations, not free-form key/value pairs.
- `transform` is an ordered list of named operations, not arbitrary code.
- The SRS example's `balance: 2/2` is not a valid numeric literal. Replace it
  with an explicit typed form (for example `warp_over: 2` + `weft_over: 2`, or a
  quoted ratio token `balance: "2/2"`) once the twill parameter semantics are
  frozen.
- The SRS example's `repeat: 8x8, step: 2, balance: 2/2` is inconsistent with the
  illustrative twill formula; do not use it as a golden example until corrected.

**Rationale:** The SRS explicitly says the syntax is illustrative and must be
fixed before dataset generation (§5.2, §5.4). A frozen grammar is a prerequisite
for P1 and P6.

**Open sub-questions:** exact unit vocabulary, colour palette, comment syntax,
transform syntax, whether `repeat`/`dimensions` use one dimension token or two
fields, whether `version` means grammar version or design version, and whether
metadata is a block or free-form labels.

**Impact:** Parser, error messages, dataset prompts/targets, golden DSL, and
documentation examples. A late grammar change invalidates training data.

---

### D-07 — SLM role: DesignSpec extraction plus validated DSL path

**Status:** Proposed (recommended architecture); implementation may proceed behind
the inference adapter. Final enablement of model-authored DSL remains gated by the
D-08/D-09 benchmark. Q-05 is the owner sign-off if model-authored DSL is mandatory.

**SRS requirement:** The system shall generate candidate DSL from a validated
DesignSpec (FR-NLP-005); §6.3 recommends a two-stage contract (extract spec, then
generate DSL). §6.6 says the pretrained small instruction model is fine-tuned for
structured extraction and DSL generation.

**Decision:**

- The SLM performs **schema-constrained DesignSpec extraction** with provenance.
- A deterministic **DSL emitter** converts the validated DesignSpec into the
  frozen grammar. This is the guaranteed production path and is always available.
- The model is still trained/adapted on DSL targets. A model-authored DSL path is
  evaluated behind the same parser, semantic, structural and capability checks and
  may be enabled when it meets the approved validity threshold.
- No model path can bypass validation or become the authority for textile
  correctness.

**Why:** This satisfies the two-stage contract while preventing syntax/semantic
failures from blocking the deterministic pipeline. It is not a scope reduction:
the model-capability target and its evaluation remain, but the product does not
depend on free-form generation for correctness. The SRS's own principle is that
deterministic modules are the authority.

**Trade-off:** The SRS's model-evaluation metric "DSL syntax validity of generated
programs" is reported for the model-authored path; the deterministic emitter is
reported separately. If the owner requires model-authored DSL as the only path,
the dataset must weight DSL targets more heavily and the evaluation gate must
cover them.

---

### D-08 — Model family, size and inference deployment

**Status:** Open (benchmark gate); the compute envelope is proposed in D-17.

**SRS position:** Pretrained small instruction model, fine-tuned/adapted; family
and size selected by benchmark, not fixed (§6.6). Candidate families may include
compact Qwen, Llama or SmolLM variants, subject to license/hardware/quality.

**Planning proposal:** Benchmark two sizes from the same family:
`Qwen2.5-1.5B-Instruct` (quality candidate) and `Qwen2.5-0.5B-Instruct`
(low-memory candidate); include `SmolLM2-1.7B-Instruct` as an alternative if its
JSON/schema behaviour is stronger. Use LoRA/QLoRA only. The measured 4 GB GPU and
8 GB RAM make 7B training and full fine-tuning out of scope (D-17). Local inference
uses HF Transformers or a quantized GGUF runtime behind the adapter; training may
use a cloud GPU when the local smoke test does not fit.

**Open factors:** license, tokenizer behavior on textile terms, JSON reliability,
quantization quality, hardware availability, latency, cost, privacy.

**Impact:** Dataset formatting, prompt templates, inference service, packaging,
evaluation thresholds.

---

### D-09 — Numeric acceptance thresholds

**Status:** Proposed (working R1 gate). Project owner + domain reviewer approval is
required before P6 exit and P9 release; the numbers below are not tuned on the
held-out test set.

**Problem:** A1 says "measured, documented rate" and the SRS's P5 (SLM) says
"meets project threshold"; neither provides a number. A7's "synchronized" is also
unquantified.

**Working R1 thresholds:**

- DesignSpec schema validity on supported held-out prompts: ≥ 95%.
- Exact normalized DesignSpec match on in-scope held-out prompts: ≥ 85%.
- Unsupported structure/parameter accepted as supported: 0 (hard fail).
- DSL parse + semantic validity for the end-to-end path: 100% (deterministic
  emitter), or ≥ 95% if model-authored DSL is required.
- Clarification precision (request judged necessary): ≥ 80%, with recall tracked.
- End-to-end compile success on supported requests: ≥ 90%.
- p95 inference latency on the documented reference hardware: planning ceilings of
  ≤ 15 s for the 1.5B 4-bit path and ≤ 8 s for the 0.5B path, including one bounded
  repair. Confirm or revise after the P0/P6 spike.
- 3D sync: displayed phase and pick index match backend state at every event
  boundary (100% of asserted transitions); visual regression tolerance defined in
  `testing.md`.

**Hardware note:** These quality thresholds are **not** lowered to fit the local
GPU. The measured reference environment is documented in
`environment-and-training-profile.md`. If the local model cannot meet a quality
threshold, improve the data/model or run a larger cloud adaptation; never reduce
validation or claim unsupported behavior.

**Decision:** Adopt the working thresholds above as the release gate, subject to
written owner/domain approval before P6 exit. Any change requires a recorded
rationale and must not be made by tuning on the held-out results. Plans reference
these numbers, not an undefined "TBD".

---

### D-10 — Canonical units and serialization/hashing

**Status:** Proposed.

**Decision:**

- Lengths/densities normalized to a single internal system. Proposal: centimetres
  for length, ends/cm and picks/cm for density, tex (or integer deci-tex) for
  linear density, crossings for float counts. The exact canonical unit table must
  be frozen with the grammar.
- No unitless density. Reject NaN, infinity, negative dimensions, unsupported
  units.
- Numeric values that affect hashes are stored as integers or canonical decimal
  strings, not binary floats. This avoids cross-platform float formatting drift.
- Canonical JSON: UTF-8, lexicographically sorted keys, no insignificant
  whitespace, explicit schema/version, no timestamps or volatile fields.
  RFC 8785 (JCS) is acceptable if its number rules fit the data model; otherwise
  a documented subset with integer/string numbers.
- Hash: SHA-256 over the canonical bytes. Artifact IDs may be hashes or UUIDs
  linked to hashes; the hash is the integrity key.
- Matrices are serialized in a versioned canonical form (e.g., metadata + rows as
  `"0101..."` strings for R1 sizes) and hashed; large artifacts may use a
  documented binary container with a canonical header.

**Rationale:** The SRS requires byte-equivalent canonical IR and reproducible
hashes but does not specify how. Without this, A8 is untestable.

---

### D-11 — R1 structure definitions

**Status:** Open; highest domain risk.

**Problem:** The SRS names families but does not provide exact parameterizations,
naming conventions or reference matrices for basket/rib, satin/sateen variants,
diamond and herringbone. The twill example is illustrative and internally
inconsistent with its formula.

**Decision needed:** A domain-reviewed registry specifying, per structure:

- canonical name and aliases;
- required/optional parameters and types;
- allowed repeat dimensions and compatibility rules;
- generation formula or transformation sequence;
- expected float behavior;
- reference matrix and draft (if applicable);
- known limitations and convention notes.

**Proposed bounded set (for review, not confirmed):**

- Plain: `M[j,i] = 1 iff (i+j) mod 2 == 0`; 2×2 minimum.
- 2/2 basket: block plain weave with 2×2 blocks; 4×4 minimum.
- Twill: `M[j,i] = 1 iff ((i - s*j) mod n) < k`, with explicit `n` (structural
  repeat, not generated dimensions), `s` (diagonal step, coprime considerations),
  `k` (warp-over run), direction; standard 2/2 uses n=4, s=1, k=2; 2/1 uses n=3,
  s=1, k=2; 3/1 uses n=4, s=1, k=3. The SRS's 8×8/step 2 example combines an
  8-wide structural repeat with a 2/2 balance; that is not a standard 2/2 twill,
  and 8 must be treated as a generated region if the balance is truly 2/2.
- Satin/sateen: parameterize face (warp/weft), repeat n, move s coprime to n,
  float length; derive matrix by placing one binding point per end per repeat.
  Candidate bounded set: 5-end move 2, 8-end move 3 (domain review required).
- Diamond: mirror a twill repeat across one or both axes with a defined seam;
  exact construction must be documented and golden-tested.
- Herringbone: mirrored twill blocks with a defined block width and direction
  reversal; exact construction must be documented and golden-tested.
- Broken twill: `Should`; only after the above are stable.

**Impact:** P2 cannot claim "every R1 structure" without this registry. P3's
expected float results depend on it. P6's supported vocabulary must match it.

---

### D-12 — 3D visualization abstraction and performance scene

**Status:** Proposed.

**Decision:** R1's 3D view is a **simplified mechanism visualization**, not a
physical cloth simulation:

- Loom frame, warp sheet, shafts/heddles, reed and fabric region as simplified
  geometry.
- Shaft movement, weft insertion path, beat-up and take-up animated from logical
  simulation events.
- Fabric preview primarily a generated weave texture/plane driven by the matrix,
  with optional close-up tube/ribbon geometry only for small previews (e.g.,
  ≤ 32×32 or ≤ 64×64).
- No yarn compression, friction, elasticity or tension modeling; no claim of
  physical accuracy.
- Camera orbit/zoom/pan/reset/presets; text and symbols for phase/pick/status.
- Performance degrades via LOD/instancing/capped preview; 2D fallback if WebGL is
  unavailable.

**Rationale:** Per-yarn tube geometry for 256×256 (512 yarns, ~65k crossings) is a
schedule and performance risk with little R1 value. A textured fabric surface
still preserves visual over/under topology if generated correctly from the matrix.

**Open:** Define the "reference scene" (camera, geometry counts, device/browser,
resolution) and the visual tolerance for A7. If the domain/acceptance owner
requires individual yarn geometry, restrict the maximum preview size and add a
close-up mode.

---

### D-13 — Simulation step granularity and session/concurrency model

**Status:** Proposed.

**Decision:**

- Logical simulation advances through six ordered **operations** per pick: select
  shed → open shed → insert weft → beat up → take up → advance. The persisted
  `LoomState.phase` uses the SRS §11.2 enum; the first two operations both occur
  during `SHEDDING`. Events may carry a finer `operation` label.
- The pick row is committed at `BEAT_UP` (SRS §11.3); `TAKE_UP` advances fabric
  position/`fabric_length_picks`, and `ADVANCE` increments the pick index or
  completes the run. A committed row is whole and is never rolled back silently;
  a fault after beat-up leaves the cycle incomplete and requires completion or an
  explicit interrupted status, never a false completion.
- `step` command advances **one complete pick** (six operation events); internal
  transitions are still emitted for animation/inspection. A separate `step_phase`
  is optional/testing-only, not required by R1.
- `pause` takes effect at the next safe phase boundary; `resume` continues;
  `reset` returns to the initial state for the same draft/profile (not a new
  design); `fast-forward` executes up to a configured pick bound.
- A simulation session is owned by one API process for R1. State is persisted
  after each pick or configurable batch; events are appended with monotonic
  sequence numbers. Multi-worker deployment requires a DB-backed session/worker
  model and is not assumed.
- `LoomState.current_shed` is derived from shaft positions + threading, not an
  independent source of truth. `weft_inserted` is a phase guard, not a fabric
  record; committed picks form the fabric matrix.
- `LoomState.phase = FAULTED` and `execution_status = ERROR` on a fault; the
  SRS's `execution_status` enum does not gain a separate `FAULTED` value.
- Completion compares the reconstructed final matrix with the draft-expected
  matrix; mismatch marks the simulation run `FAILED` with phase `FAULTED`/status
  `ERROR`, never `COMPLETED`.

**Rationale:** Removes ambiguity in FR-SIM-003 and supports deterministic replay
and frontend synchronization. Single-worker sessions match the modular-monolith
R1 assumption.

**Open:** Whether phase-level stepping is needed for demos; event retention
defaults; snapshot interval. These can be configured without changing the core.

---

### D-14 — Persistence, auth and deployment baseline

**Status:** Proposed (R1 deployment baseline). Multi-user/auth is **Deferred** until
the product is exposed beyond a trusted local/demo environment.

**SRS constraints:** PostgreSQL for relational metadata; large artifacts in
object storage or filesystem abstraction; deployment may be a modular monolith;
auth only "if accounts are enabled."

**Decision:**

- R1 is a **single-user, local/trusted-network** deployment: one API worker, one
  PostgreSQL database, filesystem artifact store behind an interface
  (S3-compatible adapter later), Docker Compose for local/demo.
- No user accounts, login, OAuth or multi-tenant project authorization in the R1
  critical path. The deployment must bind to localhost/trusted interfaces and
  document that exposure to an untrusted network requires authentication first.
- If the service is exposed publicly, authentication and per-project authorization
  become a **release blocker**, not an optional enhancement. They are not silently
  assumed.
- Artifact writes: temp file → hash → atomic rename → DB transaction; immutable
  content-addressed objects.
- Alembic migrations; backup/restore documented. Event/snapshot retention defaults
  are configurable and recorded (Q-12).
- Multi-user sessions, horizontal workers and hosted object storage are post-R1
  (see `future-plans.md`).

**Rationale:** The SRS makes auth conditional on accounts being enabled; R1
acceptance does not require multi-user operation. Choosing the single-user baseline
makes persistence, rate limits, session ownership and deployment testable. It is
not a security waiver: public exposure still requires auth.

**Impact:** P8 schema/routes/deployment, P9 security tests, operations docs. A
later move to multi-user requires a DB-backed session/worker model (D-13) and
authorization boundaries; it must not reuse in-memory single-worker assumptions.

---

### D-15 — Correction engine scope

**Status:** Open/Proposed deferral; requires project-owner approval because SRS
§19.1 lists "bounded constraint-aware correction" as included in R1, while
FR-COR is `Should` and §9.9 calls the module optional.

**SRS conflict:** §19.1 includes bounded correction; Appendix A marks FR-COR
`Should`; §9.9 says "separate optional module"; no acceptance gate A1–A8 covers
it. A gate omission does not by itself remove a scope obligation.

**Proposed decision:** Do not include correction in the R1 critical path or
acceptance gates **only if the owner explicitly accepts the deferral**. If time
permits and it is scheduled as separate work, implement a bounded candidate
generator that only changes documented soft parameters, re-runs the full
validator, ranks hard-constraint-satisfying candidates, and preserves the
original. Hard constraints are never silently relaxed.

**Rationale:** The SRS's FR-COR priority is `Should`; plan phases P3–P7 are higher
risk. A half-implemented correction engine could undermine explainability.
However, §19.1's inclusion means "Should" is not sufficient justification to
defer without sign-off (Q-18).

---

### D-16 — Export formats and envelope

**Status:** Proposed.

**Decision:**

- `.weave`: UTF-8 WEAVE DSL source, exact file extension, no hidden container.
- **JSON export bundle:** a ZIP container (`<design>-<version>.weave.zip`)
  containing `manifest.json` plus canonical JSON artifacts for the DesignSpec, IR,
  pattern, draft, validation reports and simulation summary. The manifest lists
  each entry's path, media type, schema/artifact version, SHA-256 and source
  artifact ID. This is the canonical full export for small and large designs.
  Individual artifacts may also be returned as JSON by the API; that is not a
  substitute for the bundle contract.
- **Event logs:** excluded by default because of size/privacy; included as
  `events.json` only when `include_events=true` and the caller is authorized.
- CSV: matrix rows and selected draft tables (`Should`).
- PNG/SVG: 2D matrix/draft renderings (`Required`; SVG must be a true vector
  rendering, not an embedded PNG).
- PDF report: design/validation/simulation summary (`Should`).
- No loom-specific machine file in R1.
- No secrets, credentials or full user prompts in an export by default; redact or
  omit restricted fields and record the omission in the manifest.

**SRS conflict:** Appendix A's FR-EXP-002 marks "2D images and a validation
report" as `Should`, while §14.4's export table marks PNG/SVG as `Required` and
places validation artifacts in the required JSON export. This plan follows the
more specific §14.4 table for PNG/SVG and keeps a human-readable PDF report
optional. If the project owner resolves the conflict in favor of Appendix A,
PNG/SVG export becomes optional and must not gate R1 acceptance (Q-16).

**Why ZIP:** A design with a 256×256 matrix, drafts, validation findings and
renders is too large and heterogeneous for one comfortable JSON document. A ZIP
with a hash manifest keeps artifacts independently addressable, supports binary
renders and CSV, and remains reproducible.

**Open:** exact manifest JSON Schema and bundle entry names are frozen in P8;
whether exports include event logs by default is decided above (no). Resolution of
the FR-EXP-002/§14.4 priority conflict remains Q-16.

---

### D-17 — Reference compute envelope and training adaptation

**Status:** Proposed (engineering decision, effective for planning). The measured
facts are confirmed; the training envelope is subject to the P0/P6 benchmark.

**Problem:** The project must fit a real development machine: Intel i5-11320H,
8 GB RAM, NVIDIA GTX 1650 with 4 GB VRAM, ~118 GB free disk, Windows 11, Python
3.12 and CUDA 12.1. Heavy training on this machine is not realistic, but dropping
the SLM or reducing R1 features would fail the SRS.

**Decision:**

- Reference training envelope:
  - Local: LoRA/QLoRA for models up to 1.5B parameters; sequence length ≤ 768,
    batch size 1, gradient accumulation/checkpointing. 0.5B is the first local
    target; 1.5B is a smoke-tested stretch target.
  - Cloud/remote: a single 16–24 GB GPU run for 1.5B–3B QLoRA is allowed when the
    local run does not fit. Provider/budget requires Q-19 approval.
  - Prohibited for R1: 7B local training/inference, full fine-tuning of 1.5B+,
    training from scratch, multi-GPU local training.
- Data budget: 2,500–5,000 synthetic prompts, 300–600 human-reviewed prompts and
  150–300 held-out human-authored prompts, split by underlying specification.
- Adaptation method: LoRA/QLoRA only, with a reproducible config, dataset hash,
  adapter and model card.
- The deterministic DSL emitter remains the guaranteed path; model-authored DSL
  is evaluated separately (D-07).
- If local training fails, use cloud compute or few-shot adaptation. Do not remove
  the SLM from R1 or weaken the acceptance gates.
- Hardware recommendation: add a second 8 GB RAM module if a free slot exists;
  keep model weights, datasets and generated artifacts out of Git.

**Rationale:** This is a compute-scope adjustment, not a product-scope reduction.
It preserves every R1 functional requirement while making the model work
achievable on the available hardware or a bounded cloud run.

**Risks:** 8 GB RAM can cause paging during model load; native Windows 4-bit
training may be unstable; cloud costs/privacy need approval. Mitigate with a
0.5B first run, a 50–100-step smoke test, GGUF inference and the fallback ladder
in `environment-and-training-profile.md`.

**Impact:** D-08 model choice, P6 dataset/training tasks, P9 reference-environment
report, packaging and `.gitignore` policy.

---

## 3. Open questions (non-decision)

| ID | Question | Needed by |
|---|---|---|
| Q-01 | Is R1 judged on any valid executable draft or on conventional hand-weaving drafts? | P0/P4 |
| Q-02 | Which exact basket/rib, satin/sateen, diamond and herringbone definitions are authoritative? | P0/P2 |
| Q-03 | Does R1 allow multiple treadles per pick? | P0/P4 |
| Q-04 | Is the 8×8/step-2 twill example intended as 2/2, a skipped twill, or illustrative only? | P0/P1 |
| Q-05 | Must the SLM generate DSL, or is deterministic DSL emission from DesignSpec acceptable? | P0/P6 |
| Q-06 | What are the numeric A1/A7/model thresholds and the held-out set composition? | P6/P7/P9 |
| Q-07 | Single-user local deployment or multi-user authenticated service? | P0/P8 |
| Q-08 | What is the canonical unit table and colour vocabulary? | P0/P1 |
| Q-09 | What is the exact `LoomProfile` capability set (heddles/shaft, reed width, max picks)? | P0/P4 |
| Q-10 | Is a PDF report/CSV export required for the demo or deferrable? | P8 |
| Q-11 | What 3D reference scene and visual tolerance define A7? | P0/P7 |
| Q-12 | What are the event retention and snapshot defaults? | P5/P8 |
| Q-13 | Should validation run on the fundamental repeat, the expanded matrix, or both by default? | P0/P3 |
| Q-14 | How are unknown optional DSL fields treated: warning or error? | P0/P1 |
| Q-15 | Is the `symmetry` constraint a typed mode or a boolean plus mode? | P0/P1 |
| Q-16 | Does §14.4 (`PNG/SVG Required`) or Appendix A FR-EXP-002 (`2D images Should`) govern 2D export priority? | P8 |
| Q-17 | Does §20.1's "2D draft editor" require interactive editing, or is the §12.1 inspect/view interaction sufficient for R1? | P0/P7 |
| Q-18 | Is bounded constraint-aware correction mandatory in R1 (§19.1), or deferrable as a `Should`/optional module (FR-COR/§9.9)? | P0/P3 |
| Q-19 | Is cloud/remote GPU training approved, with what budget/provider and data-handling constraints? | P6 |

## 4. Change procedure

1. Add/update a decision with status, rationale, alternatives and affected
   requirements/phases.
2. If a decision changes a requirement interpretation, update `requirements.md`
   and note the source.
3. Update affected docs and plans in the same change.
4. For a **Confirmed** decision, record approver and date.
5. Never delete a superseded decision; mark it `Superseded by D-xx` and keep the
   history.
