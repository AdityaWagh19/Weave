# WEAVE — Decision Register

This register records how the project resolves ambiguities in WEAVE-SRS-001. It
prevents assumptions from being silently treated as requirements.

Status values: **Confirmed**, **Proposed**, **Open**, **Deferred**. A
**Proposed** decision is a working choice with a documented rationale; it may be
implemented behind an interface but must be re-reviewed before being called final.
An **Open** decision blocks any task that would hard-code the choice.

## Approval record

All 17 R1 decisions in this register were confirmed by the project owner,
**Aditya Wagh**, on **2026-12-15**. Questions Q-01..Q-19 were resolved in the
same review; the resolutions are recorded in §3. On 2026-12-21, D-18 and D-19
were recorded for the creative weaving layer (implemented and tested). D-20 is a **Proposed** assessment only: it is not
approved and does not change D-17 or Q-19. Textile-specific formulas and golden
matrices still require domain-review evidence before P2/P3 exit, but that is an
evidence obligation, not an open decision. Changes after 2026-12-15 follow the
procedure in §4.

## 1. Decision summary

| ID | Topic | Status | Blocks | Impact if changed |
|---|---|---|---|---|
| D-01 | Matrix coordinate convention and encoding | Confirmed | P1, P2, P3 | Every module, golden data, renderer |
| D-02 | Float definition and boundary semantics | Confirmed | P3 | Validation correctness, DSL constraint schema |
| D-03 | Repeat and fundamental-period semantics | Confirmed | P1, P2, P3 | Generator parameter checks, diagnostics |
| D-04 | IR vs generated-pattern artifact boundary | Confirmed | P1, P2, P8 | IR schema, API, persistence |
| D-05 | Draft generation and treadle model | Confirmed | P4 | Draft algorithm, loom profiles, capability errors |
| D-06 | DSL surface and grammar freeze | Confirmed (v1.0) | P1, P6 | Parser, dataset, examples |
| D-07 | SLM role: DesignSpec extraction plus validated DSL path | Confirmed | P6 | Dataset scope, evaluation, reliability |
| D-08 | Model family, size and inference deployment | Confirmed (benchmark plan) | P6 | Cost, latency, hardware, licensing |
| D-09 | Numeric acceptance thresholds (A1/A7/model) | Confirmed | P6, P7, P9 | Release decision, test pass/fail |
| D-10 | Canonical units and serialization/hashing | Confirmed | P1, P2, P8 | Determinism, cross-platform hashes |
| D-11 | R1 structure definitions | Confirmed | P2, P3 | Golden corpus, validator expectations |
| D-12 | 3D visualization abstraction and performance scene | Confirmed | P7 | Schedule, acceptance, browser performance |
| D-13 | Simulation step granularity and session/concurrency model | Confirmed | P5, P8 | API commands, WebSocket events, deployment |
| D-14 | Persistence/auth/deployment baseline (single-user R1) | Confirmed | P8 | Auth, storage backend, operations |
| D-15 | Correction engine scope | Confirmed (deferred) | Not scheduled | R1 scope conflict resolved by owner waiver |
| D-16 | Export formats and envelope | Confirmed | P8 | API, file formats, compatibility |
| D-17 | Reference compute envelope and training adaptation | Confirmed (local-only) | P0, P6 | Model size, data budget, local training |
| D-18 | Creative DesignSpec/DSL/IR additive extension | Confirmed (creative layer, 2026-12-21) | P6, creative layer | Creative artifact schemas, DSL/IR hashing, golden fixtures |
| D-19 | Creative lowering, capability limitations, DesignSession and two-layer preview | Confirmed (creative layer, 2026-12-21) | Creative layer, P7 | `weave-design` boundaries, limitation reporting, preview/session architecture |
| D-20 | Optional cloud-assisted training assessment (synthetic/curriculum only) | Proposed (not active) | None unless approved | P6 training policy only if explicitly approved; D-17/Q-19 otherwise unchanged |

## 2. Decisions

### D-01 — Matrix coordinate convention and encoding

**Status:** Confirmed (project owner, 2026-12-15). Domain review of the
textile convention remains required before P2/P3 acceptance evidence is final.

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

**Status:** Confirmed (project owner, 2026-12-15). Domain review of edge
conventions remains an acceptance-evidence requirement.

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

**Status:** Confirmed (project owner, 2026-12-15).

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

**Status:** Confirmed (project owner, 2026-12-15).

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

**Status:** Confirmed (project owner, 2026-12-15): R1 accepts any executable
draft that reconstructs the matrix, with one treadle per pick.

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

**LoomProfile defaults (Q-09):** 2–24 shafts, 0–24 treadles, optional heddle
capacity and reed width, at most 4096 picks and a 256x256 maximum repeat, with
`supports_direct_lift_plan` and `supports_treadle_tie_up` flags. A concrete profile
may narrow these bounds; values outside a configured profile are capability errors,
never silently clamped.

**Risks:** Signature grouping may produce unusual (but valid) threading compared
with conventional hand-weaving drafts. That is accepted: R1 requires executable
drafts, not conventional aesthetics. Heddle capacity and reed width are optional
capability fields because they are not in the SRS `LoomProfile`.

---

### D-06 — DSL surface and grammar freeze

**Status:** Confirmed (project owner, 2026-12-15). Grammar v1.0 is frozen before
dataset generation.

**Decision:** Adopt the following declarative v1 surface. It is intentionally
small: no loops, functions, imports, host-language expressions or free-form
metadata.

```weave
weave "Blue_White_Twill" version "1.0" {
  yarn warp {
    material: cotton
    colours: [blue, white]
    colour_repeat: [blue, white]
    density: 24 ends_per_cm
  }

  yarn weft {
    material: cotton
    colours: [blue]
    density: 20 picks_per_cm
  }

  structure twill {
    repeat: 4x4
    dimensions: 8x8
    step: 1
    warp_over: 2
    weft_over: 2
    direction: right
  }

  constraints {
    max_float_warp: 4 crossings
    max_float_weft: 4 crossings
    symmetry: none
    require_periodic_repeat: true
  }

  loom dobby {
    profile: auto
    shafts: auto
    treadles: auto
  }

  metadata {
    notes: "R1 reference example"
  }
}
```

Frozen lexical and structural rules:

- Lowercase keywords; identifiers `[A-Za-z_][A-Za-z0-9_]*`; double-quoted UTF-8
  strings with the escapes in `language-and-ir.md`; no interpolation.
- Comments: `//` to end of line and non-nesting `/* ... */`.
- `weave <design-id> version <grammar-version> { ... }`. `version` is the grammar
  version, not the design revision. The parser rejects unsupported major versions.
- `repeat` and `dimensions` use a single `WxH` token (e.g., `4x4`); `repeat` is
  the declared tile and `dimensions` is the requested generated region. No
  arithmetic is parsed.
- `warp_over`/`weft_over` replace the ambiguous `balance: 2/2`. A twill uses
  `step`, `warp_over`, `weft_over` and `direction: right|left`.
- Physical quantities are number + unit. Frozen units: `cm`, `ends_per_cm`,
  `picks_per_cm`, `tex`, `denier` (normalized to tex), `crossings`. No unitless
  density.
- Colours are palette keys or `#RRGGBB`; unknown names are errors.
- Constraints are typed fields. `symmetry` is the enum
  `none | vertical | horizontal | both | point`. `require_periodic_repeat` is a
  boolean. `max_shafts`/`max_treadles` are optional positive integers.
- `transform` is an ordered block of named operations. R1 operations: `tile`,
  `mirror`, `rotate`, `reverse`, `offset`; block composition is deferred to
  v1.1.
- `metadata` is a typed block of string fields. Unknown fields are errors
  everywhere in v1, including metadata. There is no "ignore unknown" mode.
- Semicolons are optional; fields are newline-terminated. Lists use commas.
- The SRS's `repeat: 8x8, step: 2, balance: 2/2` example is illustrative only.
  Standard 2/2 twill is `repeat: 4x4`, `step: 1`, `warp_over: 2`, `weft_over: 2`;
  an 8x8 generated region is `dimensions: 8x8`.

**Rationale:** The SRS leaves the concrete syntax illustrative and requires a
freeze before dataset generation (§5.2, §5.4). The v1 surface has one spelling
for each concept, no arithmetic ambiguity and no silent field acceptance.

**Impact:** Parser, diagnostics, dataset prompts/targets, golden DSL and all
examples use this grammar. A later change requires a grammar version bump and
regenerates the affected dataset.


---

### D-07 — SLM role: DesignSpec extraction plus validated DSL path

**Status:** Confirmed (project owner, 2026-12-15). The deterministic emitter is
the guaranteed path; model-authored DSL is optional and gated by D-08/D-09.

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

**Status:** Confirmed (project owner, 2026-12-15): benchmark the candidate set
below and select on held-out quality/latency. This is a confirmed selection
process, not an open model choice.

**Decision:** Benchmark `Qwen2.5-0.5B-Instruct` (low-memory candidate),
`Qwen2.5-1.5B-Instruct` (quality candidate) and `SmolLM2-1.7B-Instruct`
(alternative), all under the local-only envelope in D-17. Select the smallest
model that meets the D-09 thresholds on the held-out set. Use LoRA/QLoRA only.
No 7B model, no full fine-tuning and no training from scratch.

Local inference uses HF Transformers or a quantized GGUF runtime behind the
adapter. If the 1.5B/1.7B candidate does not fit or misses the quality gate,
select the 0.5B candidate and improve the data/emitter; do not use cloud
training or weaken the thresholds.

**Rationale:** The SRS leaves the family and size to benchmark. The three
candidates span the feasible local memory range and share permissive licenses.

**Impact:** Dataset formatting, prompt templates, inference service, packaging,
evaluation thresholds.


---

### D-09 — Numeric acceptance thresholds

**Status:** Confirmed (project owner, 2026-12-15). The thresholds below are the
R1 release gate; domain review of the A7 visual tolerance remains an evidence task.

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
threshold, improve the data/model within the local envelope; never reduce
validation or claim unsupported behavior.

**Decision:** The thresholds above are the confirmed release gate (2026-12-15).
Any change requires a recorded rationale and must not be made by tuning on the
held-out results. Plans reference these numbers, not an undefined "TBD".

---

### D-10 — Canonical units and serialization/hashing

**Status:** Confirmed (project owner, 2026-12-15).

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

**Status:** Confirmed (project owner, 2026-12-15). The formulas below are the
frozen R1 registry; golden matrices and domain-review evidence are required
before P2/P3 exit.

**Frozen R1 set:**

| Family | Variant(s) | Parameters | Definition |
|---|---|---|---|
| Plain | plain | `repeat`, colours | `M[j,i] = 1` iff `(i+j) mod 2 == 0`; minimum 2x2 |
| Basket | 2/2 basket | `repeat`, block sizes fixed 2x2 | `M[j,i] = plain(floor(j/2), floor(i/2))`; minimum 4x4 |
| Twill | 2/2, 2/1, 3/1 | `repeat` n, `step` s, `warp_over` k, `weft_over`, `direction` | right: `((i - s*j) mod n) < k`; left: `((i + s*j) mod n) < k`; 2/2 = n4/s1/k2; 2/1 = n3/s1/k2; 3/1 = n4/s1/k3 |
| Satin/sateen | 5-end move 2; 8-end move 3 | `repeat` n, `move` s, `face` warp/weft | warp-faced: `M[j,i] = 0` iff `(i - s*j) mod n == 0`, else 1; weft-faced is the complement |
| Diamond | derived from a twill base | base twill, `repeat` n | 2n x 2n block mirror: `D = [[T, mirror_h(T)], [mirror_v(T), mirror_hv(T)]]`; document the seam and golden-test it |
| Herringbone | derived from a twill base | base twill, `block_width` b (default 4) | repeat width 2b, height n; even blocks right twill, odd blocks left twill using `i_local = i mod b`; golden-test the reversal seam |

**Deferred:** rib (no authoritative definition in the SRS), broken twill
(`Should`), arbitrary satin moves, 1/3 and 3/3 twills, multi-layer structures.
These are not R1 acceptance claims.

**Important:** Standard 2/2 twill is n=4, s=1, k=2. The SRS's 8x8/step-2 example
is illustrative only; 8x8 is a generated region, not the structural repeat
(Q-04). The registry rejects unknown names and unsupported parameter
combinations rather than guessing.

**Impact:** P2 generators, P3 expected floats, P6 supported vocabulary and the
golden corpus all use this table. Domain review may correct a formula only
through a recorded decision change and a golden-matrix update.


---

### D-12 — 3D visualization abstraction and performance scene

**Status:** Confirmed (project owner, 2026-12-15).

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
- The 2D matrix/draft workspace is inspect/view plus manual DSL/DesignSpec input.
  Interactive matrix/draft editing is post-R1 (Q-17); it is not an R1 deliverable.

**Rationale:** Per-yarn tube geometry for 256×256 (512 yarns, ~65k crossings) is a
schedule and performance risk with little R1 value. A textured fabric surface
still preserves visual over/under topology if generated correctly from the matrix.

**Reference scene:** 1280x720, 60 FPS target with a 30 FPS degraded floor on the
documented reference browser; simplified loom geometry and a matrix-driven fabric
plane; LOD/instancing/capped preview; 2D fallback when WebGL is unavailable. The
visual tolerance for A7 is defined in `testing.md`. Individual yarn geometry is
limited to optional close-ups at 64x64 or smaller.

---

### D-13 — Simulation step granularity and session/concurrency model

**Status:** Confirmed (project owner, 2026-12-15).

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

**Defaults:** Event retention is configurable; the R1 default keeps events for
100 runs or 30 days, whichever is shorter, and snapshots every 50 picks.
Phase-level stepping is optional/testing-only. Multi-worker sessions are post-R1.

---

### D-14 — Persistence, auth and deployment baseline

**Status:** Confirmed (project owner, 2026-12-15): R1 is single-user/local;
authentication is deferred until public exposure.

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

**Status:** Confirmed (project owner, 2026-12-15): correction is deferred from
R1. The owner explicitly waives the §19.1 inclusion for R1.

**Decision:** The correction engine is not in the R1 critical path and is not an
A1–A8 acceptance gate. FR-COR remains `Should`; no correction UI or API is
required for R1. If scheduled later, implement a bounded candidate generator
that only changes documented soft parameters, re-runs the full validator, ranks
hard-constraint-satisfying candidates and preserves the original. Hard
constraints are never silently relaxed.

**Rationale:** Appendix A marks FR-COR `Should` and §9.9 calls the module
optional; §19.1's inclusion is waived explicitly rather than silently omitted.
The core release must not wait for a half-implemented correction engine.

**Impact:** P3/P8 do not schedule correction; requirements mark FR-COR as
deferred. Re-opening requires a new decision and a phase plan.


---

### D-16 — Export formats and envelope

**Status:** Confirmed (project owner, 2026-12-15).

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

**Resolution:** The project owner confirmed on 2026-12-15 that the more specific
§14.4 export table governs: PNG/SVG 2D renderings are required R1 exports, while
CSV and the human-readable PDF report remain `Should`. This closes Q-16.

**Why ZIP:** A design with a 256×256 matrix, drafts, validation findings and
renders is too large and heterogeneous for one comfortable JSON document. A ZIP
with a hash manifest keeps artifacts independently addressable, supports binary
renders and CSV, and remains reproducible.

**Manifest:** The exact manifest JSON Schema and bundle entry names are
implementation details frozen in P8; the envelope decision above is final. Event
logs are excluded by default.

---

### D-17 — Reference compute envelope and training adaptation

**Status:** Confirmed (project owner, 2026-12-15): local-only training; cloud or
remote GPU training is not approved for R1.

**Problem:** The project must fit the measured development machine: Intel
i5-11320H, 8 GB RAM, NVIDIA GTX 1650 with 4 GB VRAM, ~118 GB free disk, Windows
11, Python 3.12 and CUDA 12.1.

**Decision:**

- Reference training envelope:
  - Local LoRA/QLoRA for models up to 1.5B parameters; sequence length <= 768,
    batch size 1, gradient accumulation/checkpointing.
  - `Qwen2.5-0.5B-Instruct` is the first local target; `Qwen2.5-1.5B-Instruct`
    and `SmolLM2-1.7B-Instruct` are smoke-tested stretch candidates.
  - **No cloud/remote GPU training** for R1 (owner decision 2026-12-15). The
    project does not upload training data or adapters to a third-party compute
    service.
  - Prohibited: 7B local training/inference, full fine-tuning of 1.5B+, training
    from scratch, multi-GPU local training.
- Data budget: 2,500–5,000 synthetic prompts, 300–600 human-reviewed prompts and
  150–300 held-out human-authored prompts, split by underlying specification.
- Adaptation method: LoRA/QLoRA only, with a reproducible config, dataset hash,
  adapter and model card.
- The deterministic DSL emitter remains the guaranteed path; model-authored DSL
  is evaluated separately (D-07).
- If local training fails or misses the quality gate: use the 0.5B model, improve
  the data/emitter, or use few-shot adaptation. Do not remove the SLM from R1,
  weaken the acceptance gates, or silently switch to cloud training. If A1 still
  cannot be met within the local envelope, report that honestly and require a
  new owner decision before any scope or hardware change.
- Hardware recommendation: add a second 8 GB RAM module if a free slot exists;
  keep model weights, datasets and generated artifacts out of Git.

**Rationale:** This is a compute-scope adjustment, not a product-scope
reduction. It preserves every R1 functional requirement while making the model
work achievable on the available hardware. Local-only is a hard owner constraint;
the deterministic core and emitter keep the product usable even if the model
quality gate is not met.

**Risks:** 8 GB RAM can cause paging during model load; native Windows 4-bit
training may be unstable. Mitigate with a 0.5B first run, a 50–100-step smoke
test, WSL2/local Linux, GGUF inference and the fallback ladder in
`environment-and-training-profile.md`. The main residual risk is that the 1.5B
candidate cannot meet A1 locally; the mitigation is the 0.5B model plus data
improvement, not cloud training.

**Impact:** D-08 model choice, P6 dataset/training tasks, P9 reference-environment
report, packaging and `.gitignore` policy.

---

### D-18 — Creative DesignSpec/DSL/IR additive extension

**Status:** Confirmed for the creative weaving layer (recorded 2026-12-21;
implemented and tested).

**Problem:** Creative weaving requests carry product intent (application,
physical size, colourways, motifs, panels, finishing/construction) that the
original structure-only DesignSpec, DSL and IR do not capture. Adding these
fields must not break existing non-creative DesignSpec canonical hashes, DSL
golden bytes, IR hashes or the P6 v9/v10 fixtures and evidence.

**Decision:** Extend the existing contracts additively and optionally:

- **DesignSpec:** `schema_version` stays `"1.0"`. Add six optional creative
  fields: `application`, `physical_dimensions`, `colourways`, `motifs`,
  `panels`, `construction`. When absent they are omitted from canonical
  documents (and from the model contract's compact projection/target), so
  non-creative DesignSpec canonical bytes and hashes are unchanged.
- **Creative identifiers:** motif, panel and colourway IDs are DSL-safe
  identifiers matching `^[A-Za-z_][A-Za-z0-9_]*`.
- **DSL:** add additive, optional declarations `design`, `physical`,
  `colourway <id>`, `motif <id>`, `panel <id>` and `construction`. The
  deterministic emitter emits these blocks only when the corresponding creative
  fields are present, so non-creative DSL output and golden hashes are
  byte-identical.
- **IR:** add an optional `creative` section on `WeaveIR`, populated from
  creative DSL/DesignSpec data and omitted entirely when absent. The IR version
  stays `"1.0"` for existing output; readers remain compatible with 1.x
  grammar/IR versions. Non-creative canonical IR bytes and hashes are
  unchanged.
- **Model containment:** the model contract's compact projection and target
  include creative fields when explicit. The model still produces only an
  untrusted candidate DesignSpec (with provenance, clarifications and
  unsupported items); the deterministic emitter remains authoritative and no
  model path bypasses schema, grammar, semantic or capability validation.
- **Motif vocabulary (schema-level):** motifs are structured, bounded
  definitions with kinds `grid`, `stripes`, `checker`, `diamond`, `border` and
  effects `invert`, `warp_over`, `weft_over`, `keep`; they are declarative data,
  never executable code.

**Rationale:** Preserves R1 and P6 evidence while allowing a deep
weaving-specific creative layer on the same deterministic contracts. Optional
omission-when-absent is the compatibility mechanism: no schema/grammar/IR
version bump is needed for existing non-creative artifacts.

**Alternatives:** Bump DesignSpec schema/grammar/IR major versions and fork
non-creative artifacts (rejected: breaks existing fixtures/hashes and adds
migration cost); store creative data only in free-form metadata (rejected:
untyped, unvalidated, not lowerable); encode creative fields as required with
defaults (rejected: changes canonical hashes of old non-creative documents).

**Validation:** Golden regression tests must prove non-creative DesignSpec
canonical hashes, DSL bytes and IR hashes are unchanged and P6 v9/v10 fixtures
remain valid; creative round-trip and negative tests cover the new fields.

**Impact:** `weave-language` (DesignSpec, emitter, model contract),
`weave-dsl` (grammar/parser/semantics/AST), `weave-compiler` (IR/builder),
creative dataset/model-evaluation targets, and `weave-design`. Any future
change to canonical creative serialization requires its own compatibility
review.

---

### D-19 — Creative lowering, capability limitations, DesignSession and two-layer preview

**Status:** Confirmed for the creative weaving layer (recorded 2026-12-21;
implemented and tested).

**Problem:** Creative intent (motifs, colourways, panels, application context)
must be realized deterministically without creating a second pattern/draft/
simulation engine, without silently simplifying unrealizable creative intent,
and without overloading the P5 loom simulator state machine or conflating the
loom view with a higher-level design preview.

**Decision:**

- **New package `weave-design` (module `weave_design`):** depends on
  `weave-domain`, `weave-dsl`, `weave-compiler`, `weave-patterns`,
  `weave-validation`, `weave-drafts`, `weave-simulator` and `weave-language`.
  `weave-language` stays independent of `weave-design` (no reverse dependency).
- **Deterministic motif masks:** resolve `MotifSpec` definitions into explicit
  masks for kinds `grid`, `stripes`, `checker`, `diamond`, `border` with effects
  `invert`, `warp_over`, `weft_over`, `keep`; mask/colour resolution is
  deterministic and uses the frozen palette/`#RRGGBB` rules.
- **Creative lowering:** compose creative placements onto a base structure
  matrix generated by the existing P2 pipeline. Panels are placed/tiled into
  clipped-to-fabric regions; motifs not referenced by any panel are tiled over
  the whole fabric. Creative intent is never silently simplified or rejected:
  panel clipping, out-of-bounds panels, motif clipping (non-tiled motif larger
  than its panel), and repeat expansion are reported through structured,
  actionable `CapabilityLimitation` records (code, scope, severity, alternative,
  details) and warnings alongside the lowered pattern.
- **Realization reuses the existing pipeline:** lowering yields a
  `PatternArtifact` that flows through the existing deterministic validation →
  draft generation → loom simulation path. Validation, draft capability/loom,
  and simulation failures are returned as structured limitations rather than
  crashes or silent passes.
- **Two-layer visualization:** keep the existing pipeline-driven loom
  simulation view (pattern → draft → loom simulation → 2D/3D) separate from a
  new higher-level deterministic creative design preview. `DesignPreview` is a
  hash-linked artifact built by `weave-design` from the lowered interlacement,
  yarn/colourway/motif colours, panel placement and application/construction
  context, with a deterministic SVG renderer. It does not replace or alter the
  P5 simulator or D-12 3D reference scene.
- **Separate design session:** `DesignSession` is a deterministic state machine
  in `weave-design` (interpretation → clarification → patch/update →
  validation → realization → completion, with unsupported/failed states and
  ordered history events). It wraps the contained `LanguageGateway`, re-emits
  and recompiles patched specs deterministically, and is separate from the P5
  loom simulator state machine and its session manager.
- **Scope adjustment:** the creative weaving layer (creative DesignSpec/DSL/IR,
  motif/colour/placement preview, DesignSession) is now in scope as an
  in-progress extension, not deferred post-R1 work. Interactive matrix/draft
  editing (D-12/Q-17), physical/3D garment rendering and unrelated post-R1
  items remain deferred as recorded in `future-plans.md`.

**Rationale:** Reuses the proven deterministic core and artifact chain so
creative output remains validated, reproducible and hash-linked, while keeping
capability limits explicit and preserving the simulator state machine and
loom-view contracts. Separating the design preview from loom simulation avoids
mixing "what the cloth looks like as a designed object" with "how the loom
executes picks".

**Alternatives:** Extend the P5 simulator into a design editor/session
(rejected: conflates execution with interpretation); add a parallel pattern
generator for motifs (rejected: duplicates validation/draft logic and topology
guarantees); reject any design with an unattainable placement/limit (rejected:
hides partial intent and gives poor diagnostics); add the creative fields as
mandatory IR fields (rejected: breaks D-18 hash preservation).

**Validation:** Creative unit/integration tests cover motif masks, placement/
tiling/clipping limitations, lowering no-op when non-creative, validation/draft/
simulation failure limitation paths, preview determinism/SVG, and DesignSession
transitions (clarify, patch/update, unsupported, failure, completion). Non-
creative golden DSL/IR/DesignSpec hashes must remain unchanged.

**Impact:** New `packages/design` boundary and dependency rules; model contract
and DSL/IR creative support in D-18; P7 frontend may consume `DesignPreview`;
P6 creative training/evaluation targets. Implementation is tested (838-test
suite, ruff, mypy and docs checks clean; P6 v9 manifest/evidence preserved and
creative dataset `p6-creative-v1` manifest added).

---

### D-20 — Optional cloud-assisted training assessment (PROPOSED, not active)

**Status:** **Proposed** (assessment only; not approved, not active). This entry
records an option under consideration and does not change D-17 or Q-19.

**Problem:** P6/A1 acceptance remains blocked on real human-authored held-out
prompts (150–300) and human-reviewed seeds (300–600). Local-only training on the
reference GTX 1650 (4 GB VRAM) / 8 GB RAM envelope limits larger local-scale
QLoRA runs. The project owner may wish to decide whether optional
cloud-assisted training via Google Colab CLI / cloud GPU is worth permitting
for larger local-scale QLoRA experiments.

**Proposed assessment (not policy):** Evaluate optional cloud-assisted training
for larger local-scale QLoRA runs under an explicit owner policy decision, with
at minimum:

- Only synthetic/curriculum data may be uploaded; **human-authored held-out
  prompts must never be uploaded** (and human-authored held-out evaluation data
  stays local).
- Local inference remains first-class; no hosted inference dependency is
  introduced and deterministic stages still run without any model service.
- Local-only training remains the default (D-17). Nothing changes unless the
  owner explicitly approves a new decision superseding/amending D-17 and Q-19.
- Large-model/full fine-tuning, 7B local training and training from scratch
  remain prohibited; only LoRA/QLoRA remains eligible.
- Deterministic core and human-data requirements are unchanged: A1 still needs
  real human-authored held-out (150–300) and human-reviewed seeds (300–600);
  D-09 thresholds are not weakened; synthetic, curriculum and independent
  diagnostic data are not acceptance-eligible.
- Any approval must record provider/platform, data classification and
  exfiltration review, reproducible configs/logs, adapter provenance, cost and
  artifact-retention rules, and update `environment-and-training-profile.md`.

**Rationale:** Acknowledges the local hardware bottleneck and gives the owner a
concrete, auditable decision point without silently changing the confirmed
local-only policy.

**Alternatives:** Keep local-only indefinitely (status quo; fallback ladder in
D-17/environment profile); allow unrestricted cloud training (rejected as
incompatible with data/privacy and containment goals).

**Impact:** No change today. If later approved, it would affect P6 training
plans, `environment-and-training-profile.md`, P6 operations/privacy docs and
possibly the training runbook; it would not change validation, DesignSpec/DSL/IR
contracts or acceptance thresholds.

---

## 3. Resolved questions

All questions below were resolved by the project owner on 2026-12-15. They are
kept for traceability; the resolution column is authoritative.

| ID | Question | Resolution |
|---|---|---|
| Q-01 | Any valid executable draft or conventional hand-weaving drafts? | D-05: any executable draft that reconstructs the matrix. |
| Q-02 | Which basket/rib, satin/sateen, diamond and herringbone definitions? | D-11: frozen R1 registry; rib and broken twill deferred. |
| Q-03 | Multiple treadles per pick? | D-05: one treadle per pick in R1. |
| Q-04 | 8x8/step-2 twill meaning? | D-11: illustrative only; 2/2 = n4/s1/k2; 8x8 is a generated region. |
| Q-05 | Must the SLM generate DSL? | D-07: deterministic emitter is acceptable and guaranteed; model-authored DSL is optional and gated. |
| Q-06 | Numeric A1/A7/model thresholds? | D-09: thresholds confirmed. |
| Q-07 | Single-user or multi-user? | D-14: single-user local/trusted; auth before public exposure. |
| Q-08 | Canonical units and colour vocabulary? | D-06/D-10: frozen unit table and palette/hex rules. |
| Q-09 | Exact LoomProfile capability set? | D-05: 2–24 shafts, 0–24 treadles, optional heddle capacity, reed width, max 4096 picks, max 256x256 repeat; direct-lift and treadle flags. |
| Q-10 | PDF/CSV required? | D-16: CSV/PDF optional; PNG/SVG required. |
| Q-11 | 3D reference scene and visual tolerance? | D-12: 1280x720, 60 FPS target/30 FPS floor, LOD, 2D fallback; visual tolerance in testing. |
| Q-12 | Event retention and snapshot defaults? | D-13: 100 runs/30 days, snapshot every 50 picks, configurable. |
| Q-13 | Validate fundamental, expanded, or both? | D-02/D-03: both scopes; periodic and linear reports. |
| Q-14 | Unknown optional DSL fields: warning or error? | D-06: error in v1, including metadata. |
| Q-15 | Symmetry typed mode or boolean? | D-06: typed enum none/vertical/horizontal/both/point. |
| Q-16 | §14.4 PNG/SVG vs Appendix A Should? | D-16: §14.4 governs; PNG/SVG required; CSV/PDF optional. |
| Q-17 | 2D draft editor or inspector? | D-12: inspect/view only in R1; editing post-R1. |
| Q-18 | Is correction mandatory? | D-15: deferred with explicit owner waiver. |
| Q-19 | Cloud/remote GPU training approved? | D-17: no; local-only for R1. D-20 is a Proposed assessment only and does not change this resolution. |

## 4. Change procedure

1. Add/update a decision with status, rationale, alternatives and affected
   requirements/phases.
2. If a decision changes a requirement interpretation, update `requirements.md`
   and note the source.
3. Update affected docs and plans in the same change.
4. For a **Confirmed** decision, record approver and date.
5. Never delete a superseded decision; mark it `Superseded by D-xx` and keep the
   history.
