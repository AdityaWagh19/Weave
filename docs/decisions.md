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
were recorded for the creative weaving layer (implemented and tested, commit
`a53bf53`). On **2026-12-21**, the project owner also confirmed **D-20**
(optional cloud-assisted LoRA/QLoRA training and synthetic-only evaluation
sweeps via Google Colab CLI / cloud GPU, for synthetic/curriculum data only;
this amends D-17 and Q-19 with guardrails and keeps local-only training as the
default/fallback) and **D-21** (expanded creative synthetic dataset
`p6-creative-v2` and consistent Qwen2.5-Instruct 0.5B/1.5B/3B multi-candidate
strategy). Human-authored held-out prompts, human-reviewed seeds, private/user
data and secrets must never be uploaded to cloud compute; human-authored
held-out evaluation stays local/controlled. Local inference remains first-class
and deterministic stages remain fully offline. Textile-specific formulas and
golden matrices remain provisional; DR-01..DR-10 domain review is Deferred
(future scope) per D-22 (owner, 2026-12-24), and is not a current-phase blocker
or an open decision. On **2026-12-24**, the project owner confirmed **D-22**
(deferring human-reviewed seeds, human-authored held-out prompts, A1 acceptance
evidence and DR-01..DR-10 domain review to future scope out of current-phase
gating; 3B training paused at the synced step-200 checkpoint, resumable; and the
owner-directed Groq/Gemini front-end diagnostic experiment as synthetic diagnostic
only; budgets and never-upload/never-fabricate rules unchanged; A1 acceptance
not claimed/passed). Also on **2026-12-24**, the project owner amended **D-20** to
approve Kaggle Notebooks T4 x2 (approx. 30 GPU-h/week, 12h sessions) as an
additional cloud provider for long synthetic-only runs, alongside existing
Google Colab CLI/cloud GPU tooling and fallback, under the same guardrails
(see the dated amendment under D-20). Changes after 2026-12-15 follow
the procedure in §4.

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
| D-08 | Model family, size and inference deployment | Confirmed (benchmark plan; Qwen2.5-Instruct ladder per D-21) | P6 | Cost, latency, hardware, licensing |
| D-09 | Numeric acceptance thresholds (A1/A7/model) | Confirmed | P6, P7, P9 | Release decision, test pass/fail |
| D-10 | Canonical units and serialization/hashing | Confirmed | P1, P2, P8 | Determinism, cross-platform hashes |
| D-11 | R1 structure definitions | Confirmed | P2, P3 | Golden corpus, validator expectations |
| D-12 | 3D visualization abstraction and performance scene | Confirmed | P7 | Schedule, acceptance, browser performance |
| D-13 | Simulation step granularity and session/concurrency model | Confirmed | P5, P8 | API commands, WebSocket events, deployment |
| D-14 | Persistence/auth/deployment baseline (single-user R1) | Confirmed | P8 | Auth, storage backend, operations |
| D-15 | Correction engine scope | Confirmed (deferred) | Not scheduled | R1 scope conflict resolved by owner waiver |
| D-16 | Export formats and envelope | Confirmed | P8 | API, file formats, compatibility |
| D-17 | Reference compute envelope and training adaptation | Confirmed (local-first; amended by D-20 for optional cloud training with guardrails) | P0, P6 | Model size, data budget, local/optional cloud training |
| D-18 | Creative DesignSpec/DSL/IR additive extension | Confirmed (creative layer, 2026-12-21) | P6, creative layer | Creative artifact schemas, DSL/IR hashing, golden fixtures |
| D-19 | Creative lowering, capability limitations, DesignSession and two-layer preview | Confirmed (creative layer, 2026-12-21) | Creative layer, P7 | `weave-design` boundaries, limitation reporting, preview/session architecture |
| D-20 | Optional cloud-assisted training and synthetic-only evaluation sweeps | Confirmed (2026-12-21; synthetic/curriculum only; amends D-17/Q-19; amended 2026-12-24: Kaggle Notebooks T4 x2 added alongside Colab tooling/fallback) | P6 (optional path; no blocker) | P6 training/eval-sweep workflow; D-17/Q-19 amended with guardrails; local-only fallback, human-data rules and local inference unchanged |
| D-21 | Expanded creative synthetic dataset and consistent Qwen2.5-Instruct multi-candidate strategy | Confirmed (2026-12-21; data/tooling/local smoke delivered; 0.5B and 1.5B v2 triage diagnostics complete; 1.5B selected as triage winner; full 1.5B training/evaluation complete but failed exact_match and latency_p95; synthetic diagnostics only; 3B training paused at synced step-200 checkpoint, resumable, 2026-12-24) | P6 | Creative dataset budget, model ladder, smoke/full bake-off, dataset and selection evidence |
| D-22 | Owner deferral of human evidence (300–600 seeds, 150–300 held-out) and DR-01..DR-10 domain review to future scope; 3B paused at step-200; Groq/Gemini front-end diagnostic experiment | Confirmed (owner, 2026-12-24; deferred future scope, not current-phase blockers; A1 acceptance not claimed; synthetic diagnostic only; full 1080-case Gemini normalization artifact complete; full Kaggle Gemini evaluation completed with final metrics, both `quality_thresholds_met=false` / `a1_acceptance_status=fail` and fails D-09 gates and 85-90% target; **official hybrid evaluation COMPLETED** (`adityawagh1904/weave-p6-hybrid-frontend-eval`, ~4h35m, 2x Tesla T4, both jobs rc=0; reports/provenance recorded): final validation schema 0.9189 / exact 0.8468 / exact all 0.8000 / E2E 0.9129 / creative 248/293 / unsupported 0/27 / clarification 0.95 / emitter 1.0 / p95 48.465 s (mean 19.480 s; model p95 38.850 s); final independent schema 0.9145 / exact 0.5411 / exact all 0.5118 / E2E 0.8487 / creative 427/680 / unsupported 0/28 / clarification 0.4878 / emitter 1.0 / p95 56.269 s (mean 24.520 s; model p95 52.313 s); both `quality_thresholds_met=false`, `a1_acceptance_status=fail`, failing D-09 gates and 85-90% target (hybrid validation below baseline, independent accuracy identical to full Gemini; no active Kaggle runs remain); 3B remains paused pending owner stop/go) | P6/R1 current phase; future scope | Living status/blocker/acceptance records; no threshold/data-policy changes |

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

**Status:** Confirmed (project owner, 2026-12-15): benchmark the candidate
ladder and select on held-out quality/latency. This is a confirmed selection
process, not an open model choice. **Amended by D-20/D-21 (project owner,
2026-12-21):** the candidate ladder is kept within one family, `Qwen2.5-Instruct`
0.5B/1.5B/3B (same tokenizer/prompt/target/data split/eval/LoRA recipe), with
staged smoke then full bake-off and smallest-passing-model selection under
D-09 plus creative diagnostics and acceptable local serving/latency.

**Decision:** Benchmark the consistent `Qwen2.5-Instruct` ladder —
`Qwen2.5-0.5B-Instruct` (low-memory candidate), `Qwen2.5-1.5B-Instruct`
(quality candidate) and `Qwen2.5-3B-Instruct` (larger quality candidate) — using
the same tokenizer, prompt template, target format, data splits, evaluation
harness and LoRA/QLoRA recipe. The P0 spike's `SmolLM2-1.7B-Instruct`
alternative remains historical spike evidence; it is not part of the D-21
family-consistent bake-off. Select the smallest model that meets the D-09
thresholds plus creative diagnostics with acceptable local serving/latency on
the documented reference hardware. Use LoRA/QLoRA only. No full fine-tuning and
no training from scratch; 7B+ training/inference requires a separate explicit
owner decision. Optional cloud-assisted LoRA/QLoRA training and synthetic-only
evaluation sweeps are allowed only under D-20 for synthetic/curriculum data;
local-only training remains the default/fallback.

Local inference uses HF Transformers or a quantized GGUF runtime behind the
adapter. There is no hosted inference dependency at request time; local
inference remains first-class. If no candidate fits or meets the quality gate,
select the smallest passing candidate (or 0.5B with improved data/emitter); do
not weaken the thresholds, and do not treat cloud training as a runtime
inference path.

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
GPU or cloud hardware. The measured reference environment is documented in
`environment-and-training-profile.md`. If a model cannot meet a quality
threshold, improve the data/model within the approved envelope (local-first, or
optional cloud-assisted synthetic/curriculum training under D-20/D-21); never
reduce validation or claim unsupported behavior.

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

**Status:** Confirmed (project owner, 2026-12-15): local-only training is the
default and fallback. **Amended by D-20 (project owner, 2026-12-21):** optional
cloud-assisted LoRA/QLoRA training and synthetic-only evaluation sweeps via
Google Colab CLI / cloud GPU are approved for synthetic/curriculum data only,
under D-20 guardrails. **Amended by the D-20 provider update (project owner,
2026-12-24):** Kaggle Notebooks T4 x2 (approx. 30 GPU-h/week, 12h sessions) is
also approved for long synthetic-only runs alongside existing Colab
tooling/fallback, under the same guardrails. Human-authored held-out prompts,
human-reviewed seeds, private/user data, secrets, API keys or Kaggle/OAuth
tokens must never be uploaded.

**Problem:** The project must fit the measured development machine: Intel
i5-11320H, 8 GB RAM, NVIDIA GTX 1650 with 4 GB VRAM, ~118 GB free disk, Windows
11, Python 3.12 and CUDA 12.1. Larger synthetic/creative corpora and multi-model
bake-offs can exceed this local envelope; D-20 provides an optional synthetic-only
cloud path while keeping local-only usable.

**Decision:**

- Reference training envelope:
  - Local LoRA/QLoRA for models up to 1.5B parameters; sequence length <= 768,
    batch size 1, gradient accumulation/checkpointing. Local-only remains the
    default and fallback (D-17).
  - `Qwen2.5-0.5B-Instruct` is the first local target; the
    `Qwen2.5-Instruct` 1.5B/3B candidates form the family-consistent ladder
    under D-21 (same tokenizer/prompt/target/data split/eval/LoRA recipe).
  - **Optional cloud-assisted training (D-20, owner-approved 2026-12-21):**
    LoRA/QLoRA training and synthetic-only evaluation sweeps via Google Colab
    CLI / cloud GPU (e.g. T4/L4/A100/H100; Linux/macOS, Windows via WSL2 or a
    Linux runner) are allowed for synthetic/curriculum datasets only; the
    2026-12-24 D-20 amendment also approves Kaggle Notebooks T4 x2 for long
    synthetic-only runs, with Colab remaining existing tooling/fallback. Never
    upload human-authored held-out prompts, human-reviewed seeds, private/user
    data, secrets, API keys or Kaggle/OAuth tokens. Local inference remains
    first-class; no hosted inference dependency is introduced at request time;
    the deterministic core/stages remain fully offline and do not import ML
    libraries.
  - Prohibited: full fine-tuning, training from scratch, multi-GPU local
    training. 7B+ training/inference requires a separate explicit owner
    decision (not approved today).
- Data budget: originally 2,500–5,000 synthetic prompts, expanded by D-21 for
  the creative v2 corpus to ~12,000–20,000 synthetic prompts (to reduce
  underfitting and improve coverage); 300–600 human-reviewed prompts and
  150–300 held-out human-authored prompts are unchanged. Split by underlying
  specification. Human-authored data remains 0 today and must never be
  fabricated. At the time of D-17, A1 acceptance was blocked on it; D-22 (owner,
  2026-12-24) subsequently deferred human evidence/A1 acceptance and domain
  review to future scope (not current-phase blockers; A1 acceptance not
  claimed/passed; budgets and never-upload/never-fabricate rules unchanged).
- Adaptation method: LoRA/QLoRA only, with a reproducible pinned config,
  dataset hash, adapter and model card. Cloud runs additionally require hashed
  dataset bundles, manifest/hash verification, synthetic provenance enforcement,
  adapter/result download, and retention/cost/session cleanup (D-20).
- The deterministic DSL emitter remains the guaranteed path; model-authored DSL
  is evaluated separately (D-07).
- If training fails or misses the quality gate: use the smallest passing model,
  improve the data/emitter, or use few-shot adaptation; local-only remains the
  fallback. Optional cloud training is permitted only under D-20 for
  synthetic/curriculum data, never for human data. Do not remove the SLM from
  R1, weaken the acceptance gates, or upload human-authored/private data. If A1
  still cannot be met, report that honestly and require a new owner decision
  before any further scope, 7B+, or hardware change.
- Hardware recommendation: add a second 8 GB RAM module if a free slot exists;
  keep model weights, datasets and generated artifacts out of Git.

**Rationale:** This is a compute-scope adjustment, not a product-scope
reduction. It preserves every R1 functional requirement while making the model
work achievable on the available hardware and, under D-20, optional
synthetic-only cloud compute for larger LoRA/QLoRA runs. Local-first training,
local inference, containment and human-data obligations remain intact; the
deterministic core and emitter keep the product usable even if the model quality
gate is not met.

**Risks:** 8 GB RAM can cause paging during model load; native Windows 4-bit
training may be unstable. Mitigate with a 0.5B first run, a 50–100-step smoke
test, WSL2/local Linux, GGUF inference and the fallback ladder in
`environment-and-training-profile.md`. The main residual risk is that no
candidate meets A1 on real human-authored held-out data; the mitigation is the
smallest-passing model plus data improvement, not threshold weakening or
uploading human data. Cloud runs add data-safety, preemption and provenance
risks governed by D-20.

**Impact:** D-08/D-21 model choice, P6 dataset/training/evaluation tasks, P9
reference-environment report, packaging and `.gitignore` policy; D-20 amends
Q-19 and training policy while leaving local inference, validation, human-data
requirements and thresholds unchanged.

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
P6 creative training/evaluation targets. Implementation is tested (existing
creative layer tests pass; 838 tests at commit `a53bf53`; new dataset/smoke tests
will add more; ruff, mypy and docs checks clean at that commit; P6 v9
manifest/evidence preserved and creative dataset `p6-creative-v1` manifest
added).

---

### D-20 — Optional cloud-assisted training and synthetic-only evaluation sweeps

**Status:** **Confirmed** (project owner **Aditya Wagh**, **2026-12-21**).
Activates and finalizes D-20 (no longer merely Proposed). This decision amends
D-17 and Q-19 with the guardrails below. Local-only training remains the default
and fallback; cloud compute is optional, training/evaluation-sweep only, and
restricted to synthetic/curriculum data. **Amended (project owner,
2026-12-24):** Kaggle Notebooks T4 x2 (approx. 30 GPU-h/week, 12h sessions) is
approved as an additional cloud provider for long synthetic-only runs; existing
Google Colab CLI/cloud GPU tooling and runbook remain available/fallback. The
guardrails below are unchanged.

**Problem:** P6/A1 acceptance remains blocked on real human-authored held-out
prompts (150–300) and human-reviewed seeds (300–600). Local-only training on the
reference GTX 1650 (4 GB VRAM) / 8 GB RAM envelope limits larger QLoRA runs,
including the expanded creative synthetic corpus (`p6-creative-v2`, ~12,000–20,000
records) and a consistent multi-candidate Qwen2.5-Instruct bake-off. The project
owner approved optional cloud-assisted training via Google Colab CLI / cloud GPU
for synthetic/curriculum data only, without changing local inference, human-data
obligations or acceptance thresholds.

**Decision:**

- **Allowed:** optional cloud-assisted **LoRA/QLoRA training** and
  **synthetic-only evaluation sweeps** using Google Colab CLI (Linux/macOS;
  Windows via WSL2 or a Linux runner) on cloud GPUs such as T4, L4, A100 or
  H100, for **synthetic/curriculum datasets only**; see the dated amendment
  below for the added Kaggle Notebooks T4 x2 provider. Local-only training
  remains the default/fallback and local inference remains first-class.
- **Never upload:** human-authored held-out prompts, human-reviewed seeds,
  private/user data, secrets, credentials, API keys or Kaggle/OAuth tokens.
  Human-authored held-out evaluation stays local/controlled. Synthetic
  provenance must be enforced before upload (manifest/generator provenance
  checks); assistant-authored independent diagnostic sets are synthetic
  diagnostic data, not human data.
- **Human-data requirements unchanged:** 300–600 human-reviewed seeds and
  150–300 human-authored held-out prompts remain the budgets; both are 0 today.
  Never fabricate or relabel human data. At the time of D-20, A1 acceptance was
  blocked on it; D-22 (owner, 2026-12-24) subsequently deferred human evidence/A1
  acceptance and DR-01..DR-10 domain review to future scope (not current-phase
  blockers; A1 acceptance not claimed/passed; budgets unchanged). Synthetic,
  curriculum and assistant-authored independent diagnostic data are not
  acceptance-eligible. D-09 thresholds are not weakened.
- **Local inference and containment unchanged:** no hosted inference dependency
  at request time; local inference remains first-class. The deterministic
  core/stages remain fully offline and do not import ML libraries. Cloud compute
  is for training and synthetic-only evaluation sweeps only; hosted inference at
  runtime would require a separate owner decision.
- **Adaptation and model scope:** LoRA/QLoRA only; no full fine-tuning and no
  training from scratch. 7B+ training/inference requires a separate explicit
  owner decision (not approved by this decision). The candidate family stays
  consistent per D-21: `Qwen2.5-Instruct` 0.5B/1.5B/3B using the same
  tokenizer, prompt template, target format, data split, evaluation harness and
  LoRA/QLoRA recipe, with staged smoke then full bake-off and smallest-passing
  selection.
- **Provenance, safety, retention and cost:** pin dependencies and configs; use
  hashed dataset bundles with manifest/hash verification; verify synthetic
  provenance; download and verify adapters/results locally; never commit
  weights/adapters/raw data; Kaggle credentials/API keys stay outside the repo;
  datasets/kernels stay private with manifest/hash verification; apply
  retention and session cleanup so cloud temp data/caches/artifacts are deleted
  after verified download; record cost/session duration and clean up sessions.
  Colab tooling is delivered:
  `ml/training/colab_train.py`, `ml/training/colab/remote_train.py`,
  `ml/training/colab/remote_bootstrap_template.py`,
  `ml/training/colab/requirements-colab.txt`, runbook
  `ml/training/COLAB_TRAINING.md` and `tests/training/test_colab_training.py`
  (29 passed), with synthetic-only guard, deterministic bundle/hash
  verification, `--dry-run` and real Colab lifecycle with session stop in
  `finally`. Dry-runs succeeded for the real v1 smoke configs and the v2 0.5B
  config (safety counts 15,587 train / 1,768 validation / 680 independent;
  synthetic-only true; hashes verified). Real Colab T4 v1 smokes and v2 triage
  runs were subsequently executed via the pinned CLI path on native Windows
  (see D-21 entries below); the tooling also runs on WSL2/Linux/macOS.
- **D-21 delivery status:** `p6-creative-v2` (17,355 synthetic records),
  `p6-creative-independent-v1` (680 assistant-authored diagnostic prompts),
  smoke/full Qwen2.5-Instruct configs, runbook/tooling, and a local 100-step
  pipeline smoke on existing `p6-creative-v1` (3,959 records) are complete;
  historical `p6-synthetic-v9` (3,647 records) and `p6-creative-v1` are
  preserved. Real Colab T4 v1 smokes and fair 0.5B/1.5B v2 triage diagnostics
  are complete; 1.5B selected as triage winner, and its full v2 training and
  evaluation completed but failed the quality gates (exact_match and latency_p95;
  synthetic diagnostics only). The 3B fallback training started on 2026-12-24 and
  was subsequently paused at the synced step-200 checkpoint; it is resumable and
  no 3B result exists yet. Human evidence/A1 acceptance and DR-01..DR-10 domain
  review are deferred to future scope by D-22 (2026-12-24); the budgets and
  never-fabricate/never-upload rules are unchanged. The local 100-step smoke is
  pipeline/diagnostic only (underfit, not model-quality or A1 evidence). The
  owner-directed Groq/Gemini front-end diagnostic (synthetic diagnostic only, not
  acceptance evidence) has the full 1080-case Gemini 3.5 Flash-Lite
  normalization artifact completed and the full Kaggle Gemini evaluation
  completed (`adityawagh1904/weave-p6-gemini-eval-full`, ~4h46m, both jobs
  rc=0): final validation schema 0.8919 / exact 0.8108 / E2E 0.8799 / creative
  246/293 / unsupported 0/27 / clarification 0.9070 / emitter 1.0 / p95
  49.577 s and final independent schema 0.9145 / exact 0.5411 / E2E 0.8487 /
  creative 427/680 / unsupported 0/28 / clarification 0.4878 / emitter 1.0 /
  p95 58.48 s, both `quality_thresholds_met=false`, `a1_acceptance_status=fail`
  (does not meet D-09 gates or the owner's 85-90% target). The deterministic
  hybrid-router artifact is prepared; the official hybrid Kaggle kernel
  `adityawagh1904/weave-p6-hybrid-frontend-eval` **COMPLETED successfully**
  (~4h35m, 2x Tesla T4, both jobs rc=0; reports/provenance recorded): final
  validation schema 0.9189 / exact 0.8468 / exact all 0.8000 / E2E 0.9129 /
  creative 248/293 / unsupported 0/27 / clarification 0.95 / emitter 1.0 / p95
  48.465 s (mean 19.480 s; model p95 38.850 s); final independent schema 0.9145 /
  exact 0.5411 / exact all 0.5118 / E2E 0.8487 / creative 427/680 / unsupported
  0/28 / clarification 0.4878 / emitter 1.0 / p95 56.269 s (mean 24.520 s; model
  p95 52.313 s); both `quality_thresholds_met=false`, `a1_acceptance_status=fail`,
  failing D-09 gates and 85-90% target (hybrid validation below baseline,
  independent accuracy identical to full Gemini; no active Kaggle runs remain;
  see D-22 current run status). 3B remains paused
  pending owner stop/go (no owner decision made now).

**Amendment — Kaggle Notebooks T4 x2 provider (project owner, 2026-12-24):**

- The project owner directed **Kaggle Notebooks with T4 x2** (approx. 30
  GPU-h/week, 12h sessions) as an additional cloud provider for long
  synthetic-only runs, alongside existing Google Colab CLI/cloud GPU tooling
  and fallback (Colab remains the existing tooling/fallback; provenance of past
  Colab runs is unchanged).
- **Same guardrails:** synthetic/curriculum/assistant-authored diagnostic data
  only; never upload human-authored held-out prompts, human-reviewed seeds,
  private/user data, secrets, API keys or Kaggle/OAuth tokens; LoRA/QLoRA only;
  local inference remains first-class; the deterministic core stays offline;
  D-09 thresholds are unchanged; 7B+ requires a separate explicit owner
  decision; Kaggle credentials/API keys stay outside the repo; datasets/kernels
  stay private with manifest/hash verification. Hosted runtime inference remains
  excluded; retention/cost/session cleanup and local verification of adapters/
  results still apply. Modal and Azure remain not approved; any further provider
  switch requires a D-20 update with these guardrails.
- Delivered tooling: Kaggle batch evaluation template
  `ml/training/kaggle_eval_kernel_template.py`, `--frontend-prompts` and
  frontend metadata in `ml/evaluation/evaluate.py`, `ml/training/colab_eval.py`
  and `ml/training/colab/remote_eval_bootstrap_template.py`; tests in
  `tests/language/test_language_evaluation_harness.py`. Private Kaggle assets
  datasets/kernels use manifest/hash verification (e.g.,
  `frontend_prompts_full_gemini_v1.json` SHA-256
  `fb7c5380af94aac3b16fc6b8753d15e93b8be36a7d170f50ff9f7616748bb5bd`;
  private dataset `adityawagh1904/weave-p6-15b-gemini-eval-assets`).
- Colab tooling remains the existing tooling/fallback; prior Colab run
  provenance is unchanged and no Colab run is relabelled as a Kaggle run.

**Rationale:** Allows larger synthetic LoRA/QLoRA runs and fair multi-candidate
comparisons on cloud GPUs when the local 4 GB VRAM envelope is the bottleneck,
while keeping privacy/containment guarantees, human-data requirements, local
inference and thresholds intact. Local-only remains a complete fallback.

**Alternatives:**
- Keep local-only indefinitely: remains the fallback, but insufficient for the
  expanded creative corpus and consistent 0.5B/1.5B/3B bake-off.
- Unrestricted cloud training or hosted inference at request time (rejected:
  incompatible with data/privacy and containment goals; hosted runtime inference
  is a separate decision).
- Cloud training including human-authored/human-reviewed/private data (rejected:
  never permitted; human evaluation stays local/controlled).
- Full fine-tuning or training from scratch (rejected: LoRA/QLoRA only), or
  7B+ runs without a separate explicit owner decision (rejected: outside the
  confirmed envelope).

**Impact:** Amends D-17 and Q-19; updates
`environment-and-training-profile.md`, requirements, architecture, progress,
future-plans and README; adds an optional cloud training/evaluation-sweep path
for P6 with Colab tooling/runbook/configs delivered and dry-run verified. The
2026-12-24 amendment adds Kaggle Notebooks T4 x2 (long synthetic-only runs)
alongside Colab tooling/fallback under the same guardrails. It does not change
validation, DesignSpec/DSL/IR contracts, local inference, human-data budgets,
A1/D-09 gates or the deterministic core.

---

### D-21 — Expanded creative synthetic dataset and consistent Qwen2.5-Instruct multi-candidate strategy

**Status:** **Confirmed** (project owner **Aditya Wagh**, **2026-12-21**).
Data/tooling/local-smoke delivery is complete: `p6-creative-v2`,
`p6-creative-independent-v1`, Colab runbook/configs/tooling and a local
100-step pipeline smoke on `p6-creative-v1` are delivered. Real Colab T4 v1
smokes and fair 0.5B/1.5B v2 triage diagnostics are complete; 1.5B was the
triage quality winner and its full `p6-creative-v2` training and evaluation
subsequently completed (see the 2026-12-24 entry below) but failed the
`exact_match` and `latency_p95` gates (synthetic diagnostics only, not A1
evidence). Because both 0.5B and 1.5B failed the quality gates, 3B fallback
training started on 2026-12-24 and was then cleanly paused at the synced step-200
checkpoint (resumable; no 3B result yet; paused pending owner stop/go, no owner
decision made now). The owner-directed Groq/Gemini front-end diagnostic completed
the full Kaggle Gemini evaluation (final validation/independent metrics recorded
in the current run status below; both failed quality gates, and the experiment
does not meet D-09 gates or the owner's 85-90% target); the official hybrid
kernel COMPLETED successfully (validation schema 0.9189 / exact 0.8468 / E2E
0.9129 / creative 248/293 / clarification 0.95 / p95 48.465 s; independent
schema 0.9145 / exact 0.5411 / E2E 0.8487 / creative 427/680 / clarification
0.4878 / p95 56.269 s; both `quality_thresholds_met=false`,
`a1_acceptance_status=fail`, failing D-09 gates and 85-90% target; no active
Kaggle runs remain). P6 remains in progress; human
evidence/A1 acceptance and DR-01..DR-10 domain review are deferred to future
scope by D-22 (2026-12-24), not current-phase blockers.

**Problem:** The creative weaving layer was implemented and tested in commit
`a53bf53` (existing creative layer tests pass; 838 tests at that time, with new
dataset/tests expected to add more). Its synthetic dataset `p6-creative-v1`
contains 3,959 synthetic records. That is small for broad creative coverage and
risks underfitting or uneven category/held-out coverage, while mixing model
families would confound size/quality comparisons. The original D-17 synthetic
budget (2,500–5,000 prompts) was expanded under owner approval for the creative
v2 corpus to reduce underfitting and improve coverage; human-reviewed (300–600)
and human-authored held-out (150–300) budgets are unchanged.

**Decision:**

- **Expanded creative synthetic corpus (`p6-creative-v2`, delivered):** 17,355
  synthetic records (expanded from the original D-17 synthetic budget of
  2,500–5,000 under owner approval) generated and committed via manifest
  `ml/data_generation/manifests/p6-creative-v2.manifest.json` (raw data under
  gitignored `datasets/raw/p6-creative-v2/`). Counts: 15,587 train / 1,768
  validation; 2,890 groups (2,599 train / 291 validation); 0 shared groups;
  2,632 unique semantic specs; 12,099 creative records (69.71%) and 5,256 legacy
  records; statuses 14,666 `ok` / 1,363 `clarify` / 1,326 `unsupported`;
  validation covers all categories (minimum 27); `creative_unseen` 423 records
  / 70 groups all in validation; 17,355 unique prompts; 4–8 phrasings per group
  (mean 6.01), 8 prompt styles, 224 template families; all 20 motif
  kind×effect combinations; 2,781 multi-motif records; 2,634 multi-panel
  records; 1,074 self-contained `creative_update` records with
  `previous_prompt`/`update_patch` covering all 29 patch keys; deterministic
  `training_stream` of 4,868 records covering all 2,599 train groups; every
  record has provenance `synthetic=True`, `ai_authored=True`,
  `human_authored=False`, `human_reviewed=False`,
  `acceptance_eligible_human_heldout=False`. Manifest file SHA-256
  `2114375ffbfb4a216b823a6c867ee72639440a08f9088e4f236869dca0f68b6f`;
  dataset hash `8d76df1a115a37bec33ca7992a22188aaa64a1f14032325a40c4894c18501567`;
  split hashes train
  `cc873060f379410a99d58f281ad3c39c310f8a2fc3a4a3dc36db1c402d03ede90`,
  validation
  `bb0cebe5a568b0f63a8287b208e9091cf653265b05f98aeec87f77cedf64ead5`.
  Historical `p6-synthetic-v9` (3,647 records) and `p6-creative-v1` (3,959
  synthetic records) are preserved and not overwritten.
- **Independent creative diagnostic set (`p6-creative-independent-v1`,
  delivered):** 680 assistant-authored diagnostic prompts from 170 disjoint
  groups (4 dedicated template styles/76 template families, disjoint spec
  universe; raw data under gitignored
  `datasets/raw/p6-creative-independent-v1.jsonl`; committed manifest
  `ml/data_generation/manifests/p6-creative-independent-v1.manifest.json`). All
  19 creative categories are covered; all creative fields, all 20 motif
  kind×effect combos, multi-motif/multi-panel, all 4 panel region patterns,
  updates, clarify/conflict/unsupported and unseen combos; zero overlap with
  v2 train+validation; statuses 608 `ok` / 44 `clarify` / 28 `unsupported`.
  Diagnostic only, **not human acceptance-eligible**; never used for training
  or threshold tuning. Manifest file SHA-256
  `b006be586fe4b3454d9cab938ad817aae4f48373b7fbf47ffa78b0ba80e05177`;
  `file_hash` `b71c68a04f6c95dea3d0b3b2fd9e5a1b962878f090bb683cc328ca7d51504213`;
  `file_sha256` `730e5b159b315a6635b7ac4745027729380438201c91b8ba46acb286d18aa5bc`.
- **Coverage, anti-hallucination, anti-overfit and underfitting requirements:**
  broad/balanced category and field coverage with explicit held-out
  combinations is delivered/documented in the manifests (all categories in
  validation, `creative_unseen` held out entirely in validation, unique
  prompts/group-disjoint splits, synthetic provenance flags); unsupported,
  negative, conflict, ambiguous and creative limitation cases remain included
  so unsupported acceptance stays a hard fail (D-09: unsupported
  structure/parameter accepted as supported = 0); no tuning on the independent
  diagnostic set; track train/validation/diagnostic curves and ablations to
  detect overfitting and underfitting; expanded synthetic volume/coverage under
  D-21 addresses underfitting rather than weakening gates.
- **Consistent model ladder and configs (delivered):** `Qwen2.5-Instruct`
  candidates **0.5B, 1.5B and 3B** with the same tokenizer, prompt template,
  target/schema contract, data splits/training stream, evaluation harness,
  seed (`20261221`) and LoRA/QLoRA recipe. Configs:
  `ml/training/configs/p6-creative-qwen05b-lora-smoke-v1.json` and
  `ml/training/configs/p6-creative-qwen15b-qlora-smoke-v1.json` (100 steps,
  20 validation + 20 creative independent eval cases, synthetic
  `p6-creative-v1`); `ml/training/configs/p6-creative-qwen05b-lora-triage-v2.json`
  and `ml/training/configs/p6-creative-qwen15b-qlora-triage-v2.json`
  (triage-diagnostic only: 800 steps, 100 validation cases,
  `max_new_tokens=384`, no independent eval, synthetic `p6-creative-v2`);
  `ml/training/configs/p6-creative-qwen05b-lora-v2.json`,
  `ml/training/configs/p6-creative-qwen15b-qlora-v2.json` and
  `ml/training/configs/p6-creative-qwen3b-qlora-v2.json` (max_steps 2000 / one
  epoch, grad_accum 8, `seq_len=1536`, `max_new_tokens=768` to cover v2
  targets up to 631 tokens, eval/save every 200, validation_limit 400,
  independent_eval_limit 680, evaluation dataset
  `p6-creative-independent-v1`). Smoke configs keep
  `seq_len=512`/`max_new_tokens=192` for short v1 outputs.
  `precision=auto` uses FP16 on Turing GPUs (GTX 1650 and Colab T4) and BF16
  only on compute capability >=8. LoRA/QLoRA only; no full fine-tuning and no
  training from scratch; 7B+ requires a separate explicit owner decision.
  Local inference remains first-class; optional cloud-assisted training/eval
  sweeps are allowed only as defined in D-20 for synthetic/curriculum data.
- **Triage-first v2 bake-off (owner direction, 2026-12-22):** the 3B full run
  was stopped to avoid paying the longest candidate's cost up front. Run 0.5B
  triage (`p6-creative-qwen05b-lora-triage-v2.json`), then 1.5B triage
  (`p6-creative-qwen15b-qlora-triage-v2.json`): 800 optimizer steps, 100
  validation cases, `max_new_tokens=384`, no independent eval, synthetic
  `p6-creative-v2` only. Triage results are diagnostic and must never be cited
  as D-09/A1 acceptance evidence. Run the full v2 recipe (up to 2000 steps,
  400 validation cases, full 680 independent diagnostic cases,
  `max_new_tokens=768`) only for the triage winner; train 3B only if both 0.5B
  and 1.5B fail the quality gates. The current Colab account was probed: only
  one active T4 assignment is allowed (L4/A100 allocation rejected for no
  quota/entitlement; a second concurrent T4 allocation refused), so runs are
  sequential on this account. Other free/credit providers evaluated on
  2026-12-22 (Kaggle T4 x2 ~30 GPU-h/week with 12h sessions; Modal Starter
  $30/month credits and Modal Academics grants; Azure for Students $100) were
  not approved under D-20 at that time. Kaggle Notebooks T4 x2 was subsequently
  approved by the dated D-20 amendment on 2026-12-24 (Colab remains existing
  tooling/fallback); Modal and Azure remain not approved, and any further
  provider switch requires a D-20 update with the same synthetic-only/
  local-inference guardrails.
- **Transient `colab exec` disconnect recovery (2026-12-22):** the first 0.5B
  triage attempt reached step 160 (`~1012 tok/s`, loss ~0.005–0.13) before the
  local `colab exec --timeout 0` websocket dropped (`Connection was lost.`);
  the orchestrator treated it as failure and stopped the still-live session.
  Verified on a CPU session that the remote process continues after the local
  CLI websocket is killed and files remain downloadable via the contents API.
  The host orchestrator now detects `Connection was lost.` on `exec_remote`,
  polls remote `ls` for `remote_summary.json` (30s intervals, 48h cap, latest
  remote log line surfaced) and records a `recover_remote` step before
  downloading artifacts. The recovery poller also downloads any
  `training_artifacts.tar.gz` snapshot as soon as it appears. Session
  disappearance still fails cleanly, but a saved snapshot preserves the trained
  adapter/result. Unit test added (`tests/training/test_colab_training.py`,
  32 passed).
- **Second 0.5B triage attempt and optimization pass (2026-12-22):** the
  recovery-enabled retry trained all 800 steps (`~950 tok/s`, best val loss
  0.006145 at step 800) and reached 25/100 on the final 100-case validation
  generation evaluation before the Colab session disappeared (~55 min after
  creation; the host had no local adapter because evaluation ran before
  artifact download). Changes made: `remote_train.py` now writes
  `out/training_artifacts.tar.gz` (selected/root adapter + training_result,
  excluding checkpoints/evaluation) immediately after training and the host
  recovery poller saves it as soon as it appears; `train_lora.py` adds
  epoch/ETA/overall-progress logging (`epoch_start`, per-step epoch/run
  progress/`eta_s`, `epoch_complete`, `train_complete`), supports
  `train_batch_size` micro-batching while preserving effective batch,
  respects `gradient_checkpointing` for 4-bit models, and uses
  `torch.inference_mode()` for validation loss; `evaluate.py` logs
  start/ready/elapsed/ETA/complete progress. Configs now evaluate validation
  loss every 100 steps (early stopping patience 2; checkpoints every 200) and
  keep effective batch 8; 0.5B FP16 uses `gradient_checkpointing=false`
  (resource knob, no quality-recipe change), 1.5B/3B QLoRA keep checkpointing.
  Shared quality recipe test still passes; unit tests 32 passed. Triage
  relaunched after these changes.
- **0.5B v2 triage result (diagnostic only, 2026-12-22; evaluation superseded by timeout fix 2026-12-23):** completed end-to-end
  on Colab T4 in 45m28s (training 1515.35s = 26.2min, 800/800 steps,
  0.5279 steps/s, 1372 tok/s, 6,400/15,587 examples = 41.1% of the epoch,
  best val loss 0.00571 at step 800, no early stop, peak allocated VRAM
  6.932GB, non-finite steps/params 0; gradient checkpointing off). Validation
  diagnostic on the first 100 synthetic `p6-creative-v2` validation cases
  (`p6-creative-qwen05b-lora-triage-v2-validation.json`, `max_new_tokens=384`):
  schema validity supported 0.7412, exact supported 0.6941, E2E compile 0.7412,
  clarification precision 1.0, unsupported hallucinations 0/3, deterministic
  emitter 1.0, latency mean 9.4s / p95 15.003s; status errors 22/85 supported
  likely reflect the 384-token triage cap and creative extraction gaps.
  Creative exact 42/67; field exact application 0.675, physical_dimensions
  0.6552, colourways 0.50, motifs 0.58, panels 0.3793, construction 0.50;
  motif kind 0.5217; panel reference 0.2857; updates 2/7. D-09 quality gates
  are **not met** on this triage subset (synthetic diagnostic only, not
  acceptance/A1 evidence). Training result, provenance and validation report
  committed under `ml/training/results/` and `ml/evaluation/results/`; proceed
  to 1.5B triage.
- **Split train/eval sessions and 1.5B micro-batching (2026-12-22):** added
  `colab_train.py --skip-eval` and `colab_eval.py` (with
  `remote_eval_bootstrap_template.py`) so training and generation evaluation can
  run in separate fresh Colab sessions with identical config/bundle hashes,
  synthetic-only guard, bundle/adapter hash verification, report copy to
  `ml/evaluation/results/`, and `ml/training/results/<run_id>.eval.provenance.json`.
  Shared `shared_recipe` now records `effective_batch_examples=8` rather than
  the individual micro-batch split; all v2 configs use `train_batch_size=1`,
  `grad_accum=8` (the 2×4 trial showed no speed gain and was reverted).
  `tests/training/test_colab_training.py` now 35 passed.
- **Exact cross-session resume (2026-12-22):** `train_lora.py` now supports
  `--resume-checkpoint` with `checkpoint_state.pt` (optimizer, LambdaLR
  scheduler, GradScaler, Python/torch/CUDA RNG, shuffled order/position,
  examples/tokens, history, validation history, best/early-stop state, epoch
  and elapsed time) and a `resume_start` log event. `colab_train.py` packs a
  synced checkpoint + best adapter into a verified resume archive, uploads it
  before `exec_remote`, and the bootstrap verifies/extracts it inside the
  bundle output dir; `remote_train.py` forwards `--resume-checkpoint` and
  excludes `checkpoint_state.pt` from final artifact tar. A monitor thread
  downloads remote run.log checkpoints/best/snapshot every 15s while training
  runs (requires `--colab-config`), writing to `<work_dir>/synced/` with
  `sync.log`. Recovered-session detection also stops polling when `colab
  sessions` reports no active session. `write_bundle` verification ignores
  generated `ml/out/` extras. 1.5B configs reverted to `1x8` (`2x4` gave
  ~485 tok/s, no gain over 1x8), triage save_steps every 100. Tests 35 passed.
- **Resumable evaluation (2026-12-22):** `evaluate.py` now supports
  `--save-state`/`--resume-state` atomic per-case partial state keyed by
  dataset identity, row count and `max_new_tokens`, restoring cases and
  `Counter`-based creative accumulators; `logs evaluation_resumed`.
  `colab_eval.py` uploads any matching local partial state, continues remote
  `evaluate.py` with `--resume-state`, syncs remote partial state every 15s
  when `--colab-config` is set, binds partial files via
  `partial_context.json` (adapter/bundle SHA, max tokens, jobs), and clears
  partials after report success. Added
  `test_evaluation_harness_resumes_from_saved_partial_state`; evaluation
  harness 3 tests passed and Colab tests 35 passed.
- **Overnight 1.5B triage blocked by Colab T4 allocation outage (2026-12-23):**
  the pre-resume 1.5B training attempt was lost when its session disappeared
  at ~step 300 (val loss 0.010076 at step 300; best adapter partly backed up;
  no local optimizer state, so exact resume impossible). After exact
  cross-session resume/sync was implemented and tested, Colab `new --gpu T4`
  returned HTTP 503 ("capacity for this runtime may be temporarily
  unavailable") for repeated allocation attempts across >8h (12-attempt and
  two 24-attempt backoff windows, ~01:50 and ~03:59 local, plus spot checks
  through 08:39 local after a server restart);
  `colab sessions` reports no active sessions, `colab usage` balance 0.00 /
  active assignments 0, and L4/H100 allocation probes were rejected for
  entitlement. T4 is the only approved accelerator available on this account,
  so 1.5B triage training/evaluation could not restart; the full winner run
  and 3B fallback were therefore not started. No checkpoints or eval reports
  were fabricated. All tooling is committed/pushed (`e2c6d84`, `0ba9069`,
  `d0896a3`; full suite 879 tests, mypy 80 files, Ruff/docs clean). To
  continue once T4 allocation recovers: run 1.5B training with
  `ml/training/colab_train.py --config ml/training/configs/p6-creative-qwen15b-qlora-triage-v2.json --skip-eval`
  (auto-syncs checkpoints to `ml/out/colab/<run_id>/synced/`; resume with
  `--resume-checkpoint .../synced/checkpoints/step-N`), then `ml/training/colab_eval.py`
  (resumes partial eval automatically). 0.5B triage remains the only completed
  v2 candidate and did not meet D-09 gates.
- **Evaluation gateway timeout fix and clean triage reruns (2026-12-23):**
  the evaluation harness used the gateway's 15 s default hard timeout, which
  cancelled long 1.5B generations: 92/100 cases returned `NLP_MODEL_TIMEOUT`
  and timed-out threads cascaded into later cases; the earlier 0.5B report was
  also affected (21/100 timeouts). Fixed in `e61ed18`: `evaluate.py` now takes
  `--timeout-seconds` (default 180 s, positive), records it in the report
  `evaluation_controls` and resumable state (resume rejects a mismatch), and
  `colab_train.py`/`colab_eval.py` propagate `evaluation.timeout_seconds`
  (default 180, validated 1..900). D-09 latency thresholds (8 s 0.5B / 15 s
  1.5B) and end-to-end latency measurement are unchanged. The polluted 1.5B
  report was not committed; the timeout-polluted 0.5B report was superseded by
  a clean rerun (`25b806c`).
- **1.5B v2 triage training result (2026-12-23):** after Colab T4 allocation
  recovered with the new CLI auth, training completed on T4: 800/800 steps,
  4,285.34 s (0.1867 steps/s, 485.17 tok/s), 6,400/15,587 examples
  (2,079,113 tokens, 41.06% epoch), best validation loss 0.003815 at step 800,
  no early stop, non-finite steps/parameters 0, peak allocated VRAM 6.764 GB,
  18,464,768 trainable params (2.0356%). Checkpoints step-100..700 and best
  adapter synced; result/provenance committed in `c89970f`.
- **Fair triage comparison and winner selection (2026-12-23):** both triage
  candidates evaluated on the same first 100 synthetic `p6-creative-v2`
  validation cases with `max_new_tokens=384`, `timeout_seconds=180`:
  - 0.5B FP16 LoRA: schema 0.9529, exact supported 0.8471, exact all 0.79,
    E2E compile 0.9412, creative exact 55/67, clarification precision 0.9231 /
    recall 1.0, unsupported hallucinations 0/3, deterministic emitter 1.0,
    latency mean 9.362 s / p95 20.308 s. Gates: exact match false (< 0.85) and
    latency false (> 8 s), others true; quality thresholds not met. Clean
    report/provenance committed in `25b806c`.
  - 1.5B NF4 QLoRA: schema 0.9529, exact supported 0.9176, exact all 0.82,
    E2E compile 0.9529, creative exact 61/67, clarification precision 1.0 /
    recall 0.9167, unsupported hallucinations 0/3, deterministic emitter 1.0,
    latency mean 18.377 s / p95 33.48 s. Gates: all true except latency false
    (> 15 s); quality thresholds not met. Report/provenance committed in
    `de1621e`.
  - **Winner: 1.5B NF4 QLoRA** on quality (better exact, creative exact,
    clarification precision, and E2E compile; equal schema validity). Both
    candidates fail only the T4 latency gate (reference-hardware target) and
    both are synthetic diagnostics only, not A1 acceptance evidence. Per the
    triage-first rule, the full `p6-creative-v2` recipe was launched only for
    the 1.5B winner (up to 2,000 steps, 400 validation cases, 680 independent
    cases, `max_new_tokens=768`, split training/evaluation); 3B remains not
    started pending the full winner result.
- **Staged smoke then full bake-off (smokes and v2 triage complete; full 1.5B winner training/evaluation complete; 3B paused at synced step-200 checkpoint):**
  local smoke on existing `p6-creative-v1` completed with
  Qwen2.5-0.5B-Instruct FP16 LoRA (100 steps, GTX 1650): dtype float16, peak
  VRAM 2.715 GB, 8.8M trainable params, train 667.8 s; validation loss step 25
  0.9148 -> 50 0.5222 -> 75 0.3920 -> 100 0.3621; final train loss 0.0317;
  selected best step 100. Diagnostic eval on a 30-case slice of
  `p6-creative-v1` validation (7 creative, 1 update): schema 0.8571, exact
  supported 0.3929, E2E 0.6071, deterministic emitter 1.0, unsupported
  hallucinations 0/2, creative exact 0/7, creative field presence 0%, latency
  mean 4.29 s / p95 8.66 s. This is clearly a 100-step pipeline smoke,
  underfit/under-covered and **not** model-quality, D-09 or A1 evidence.
  Dry-runs succeeded for the real v1 smoke configs and v2 configs (safety
  counts 15,587 / 1,768 / 680; synthetic-only true; hashes verified). Real
  Colab CLI smoke runs were then executed from native Windows via the verified
  CLI path (`--colab-bin ... --allow-unsupported-platform`) and recorded in
  Commits `01277f1`/`cc34cbf`: Qwen2.5-0.5B FP16 LoRA and Qwen2.5-1.5B 4-bit
  NF4 QLoRA on `p6-creative-v1` (100 steps each) completed training and
  validation/independent diagnostics, confirming the pipeline and QLoRA path;
  they remain underfit diagnostic smokes, not D-09/A1 evidence. The first v2
  0.5B attempt failed before training because `seq_len=512` rejected a longer
  v2 record; v2 configs were corrected to `seq_len=1536`/`max_new_tokens=768`.
  Full v2 bake-off runs can run sequentially or in parallel with isolated
  per-run `--colab-config` CLI state files (subject to Colab account GPU
  concurrency/compute-unit limits; stop in `finally`). On this account only
  one T4 assignment is permitted, so triage and full runs are sequential.
  Every smoke/triage/full run
  uses pinned dependencies/configs, hashed dataset bundles, manifest/hash
  verification, synthetic provenance enforcement, adapter/result download and
  retention/cost/session cleanup (D-20); small result/provenance/evaluation
  JSON records are committed for audit while weights/datasets/tokens stay out
  of git. Local-only remains the default/fallback.
- **Tooling, generator and tests (delivered):**
  `ml/data_generation/generate_creative_v2.py` plus validator extensions
  (`validate_dataset.py`) and `tests/language/test_language_creative_v2_dataset.py`
  (5 tests); Colab tooling `ml/training/colab_train.py`,
  `ml/training/colab/remote_train.py`,
  `ml/training/colab/remote_bootstrap_template.py`,
  `ml/training/colab/requirements-colab.txt`, runbook
  `ml/training/COLAB_TRAINING.md`, and `tests/training/test_colab_training.py`
  (35 passed); tests pass locally including v2 dataset, Colab tooling and the
  creative layer. Historical `p6-synthetic-v9`/`p6-creative-v1` manifests and
  evidence are preserved.
- **1.5B full training/evaluation completed; 3B fallback started (2026-12-24):**
  The selected 1.5B winner completed full `p6-creative-v2` training
  (`Qwen/Qwen2.5-1.5B-Instruct`, 4-bit NF4 QLoRA, 15,587 train records;
  config max_steps 2000 / max_epochs 1 -> 1,949 steps/epoch; early stopping
  patience 2, min_delta 0.0; stopped early at step 1200; best step 900 with
  val_loss 0.002287; resumed exactly from step 1000 after session loss;
  train_seconds 6685.8; non_finite_steps 0; selected adapter = best, SHA-256
  `4428c0620e8fc4ad76c9de43101a6d23635f663702d4e0aaf6db81b01007cbc2`; result
  and provenance committed in `fd3e838`,
  `ml/training/results/p6-creative-qwen15b-qlora-v2.json` and `.provenance.json`).
  Full evaluation completed in `6adc4a0`
  (`ml/evaluation/results/p6-creative-qwen15b-qlora-v2-validation.json`,
  `p6-creative-qwen15b-qlora-v2-independent-eval.json`, provenance
  `ml/training/results/p6-creative-qwen15b-qlora-v2.eval.provenance.json`):
  synthetic diagnostics only, `acceptance_eligible_human_heldout=false`,
  `a1_acceptance_status=fail`; D-09 thresholds unchanged.
  - Validation (400 cases, 333 supported): schema validity supported 0.991,
    exact match supported 0.9369 (exact all 0.885), E2E compile 0.991, creative
    exact 276/293, unsupported hallucinations 0, clarification precision 1.0 /
    recall 0.975, deterministic emitter 1.0 (333/333), latency mean 19.196 s /
    p95 39.137 s. Quality checks (schema, exact, unsupported, clarification, E2E,
    deterministic emitter) PASS; `latency_p95` FAIL (limit 15 s);
    `quality_thresholds_met=false` because the latency gate is included.
  - Independent evaluation (680 cases, 608 supported, 680 creative): schema
    validity supported 0.9605, exact match supported 0.3882 (exact all 0.3691),
    E2E compile 0.9589, creative exact 276/680, unsupported hallucinations 0,
    clarification precision 0.9318 / recall 0.9318, deterministic emitter 1.0
    (608/608), latency mean 24.78 s / p95 61.875 s (model p95 57.822 s). Failed
    gates: `exact_match` (< 0.85) and `latency_p95` (> 15 s);
    `quality_thresholds_met=false`.
  - Both 0.5B and 1.5B fail the quality gates (0.5B triage failed exact_match
    0.8471 and latency; 1.5B full independent failed exact_match 0.3882 and
    latency; 1.5B triage had failed only latency and was selected as triage
    winner). Therefore 3B fallback training started on 2026-12-24 using
    `ml/training/configs/p6-creative-qwen3b-qlora-v2.json` with the same shared
    recipe and resumable Colab workflow; it was IN PROGRESS at the time of this
    entry, then subsequently cleanly paused at the synced step-200 checkpoint
    (resumable; no 3B result yet; see the run update below). Tooling milestones committed: `2d984eb` (chunked
    resume upload), `2039ddd` (chunked adapter upload for eval), `15128f9`
    (eval sync Windows lock resilience). The full local suite passes (893 passed, 2026-12-24); Ruff, strict mypy (80 source files) and docs checks are clean.
- **Run update (later 2026-12-24): 3B paused pending owner stop/go; Groq/Gemini front-end diagnostic with full Kaggle Gemini and official hybrid evaluations COMPLETED (both failed D-09 gates and 85-90% target):**
  3B fallback training is **not in progress**; it was cleanly paused at the
  synced step-200 checkpoint
  (`ml/out/colab/p6-creative-qwen3b-qlora-v2/synced/checkpoints/step-200`) to
  free the T4 for an owner-directed Groq/Gemini front-end diagnostic experiment.
  The 3B checkpoint is preserved and training is resumable (still no 3B result);
  3B remains paused pending owner stop/go, and no owner decision was made now.
  The experiment is an optional host-side query normalizer before the 1.5B SLM
  (not a UI layer), a synthetic diagnostic experiment with no threshold or
  acceptance changes. `ml/inference/groq_normalizer.py` is a
  provider-configurable OpenAI-compatible normalizer with guardrails/fallback
  and key-pool rotation; 5 Groq keys and 6 Gemini keys are stored outside the
  repo (never committed, logged or uploaded). Optional evaluation plumbing:
  `--frontend-prompts` and frontend metadata in `ml/evaluation/evaluate.py`,
  `ml/training/colab_eval.py` and
  `ml/training/colab/remote_eval_bootstrap_template.py` (plus optional
  `router_version` recorded by `evaluate.py`), configs
  `ml/training/configs/p6-creative-qwen15b-qlora-v2-groq-frontend.json` and
  `p6-creative-qwen15b-qlora-v2-hybrid-frontend.json`, and tests
  `tests/language/test_groq_normalizer.py`,
  `tests/language/test_hybrid_frontend.py` and
  `tests/language/test_language_evaluation_harness.py`. The first 60-case
  independent smoke with the older prompt was mixed: exact 30/60 vs baseline
  27/60, schema/E2E 40/54 vs baseline 50/54. After prompt refinement and
  canonical guardrails, the 60-case smoke with `gpt-oss-120b` gave exact 39/60
  vs baseline 27/60, supported exact 37/54 vs 25/54, schema/E2E 50/54 (same as
  baseline), unsupported hallucinations 0, deterministic emitter 1.0; its
  latency measurement included transient 429 waits (later fixed to measure API
  time and pass through structured/long prompts). Reports are committed for the
  two 60-case smokes
  (`ml/evaluation/results/p6-creative-qwen15b-qlora-v2-groq-ind60-smoke*-independent-eval.json`).
  The full 1080-case Gemini normalization artifact completed with model
  `gemini-3.5-flash-lite`, prompt version
  `weave-groq-query-normalizer-1.0`, 1080 records (608 passthrough / 364 ok /
  108 fallback / 0 errors), SHA-256
  `fb7c5380af94aac3b16fc6b8753d15e93b8be36a7d170f50ff9f7616748bb5bd`, at
  gitignored
  `ml/out/p6-creative-qwen15b-qlora-v2-groq-frontend/frontend_prompts_full_gemini_v1.json`.
  The Kaggle smoke kernel passed on 2x T4 (both validation and independent jobs
  rc=0; torch 2.6.0+cu124; `cuda_available=true`; 2x Tesla T4; pinned
  requirements, model cache and frontend SHA verified); private assets dataset
  `adityawagh1904/weave-p6-15b-gemini-eval-assets`. Kaggle batch template
  `ml/training/kaggle_eval_kernel_template.py` is delivered. The full Kaggle
  kernel `adityawagh1904/weave-p6-gemini-eval-full` **COMPLETED successfully**:
  elapsed 17168.3 s (~4h46m), 2x Tesla T4, torch 2.6.0+cu124,
  `cuda_available=true`, both validation (400) and independent_eval (680) jobs
  returned rc=0. Report SHA-256: validation
  `3dc286c33610059523cccee5d4abaca5e1a7a6cc419f55e336030e3bdcf63aee`,
  independent `a5f7e4efcc952f6c99ff32ed9adb29aade634313105a4c9f312f0ae9316dcc1c`;
  asset hashes: frontend
  `fb7c5380af94aac3b16fc6b8753d15e93b8be36a7d170f50ff9f7616748bb5bd`,
  bundle `d5327ec5e61c816b6abbce59c6e89c53fc999cedace446f0917de60de504a39c`,
  adapter `4428c0620e8fc4ad76c9de43101a6d23635f663702d4e0aaf6db81b01007cbc2`.
  Provenance:
  `ml/training/results/p6-creative-qwen15b-qlora-v2-gemini-frontend.eval.provenance.json`;
  reports:
  `ml/evaluation/results/p6-creative-qwen15b-qlora-v2-gemini-frontend-validation.json`
  and `...-gemini-frontend-independent-eval.json`. **Final Gemini validation
  (400 cases, 333 supported, 293 creative):** schema validity supported 0.8919,
  exact match supported 0.8108, exact all 0.7575, E2E compile 0.8799, creative
  exact 246/293, unsupported hallucinations 0/27, clarification precision
  0.9070 / recall 0.975, deterministic emitter 1.0, latency mean 20.761 s / p95
  49.577 s (model p95 39.886 s), repair attempts 0:356 / 1:44, status errors 36
  supported; frontend guardrail counts fallback 76 / ok 176 / passthrough 148;
  `used_original_prompt_cases` 224; `quality_thresholds_met=false`,
  `a1_acceptance_status=fail` (PASS unsupported/clarification/emitter; FAIL
  schema/exact/E2E/latency). **Final Gemini independent (680 cases, 608
  supported, 680 creative):** schema validity supported 0.9145, exact match
  supported 0.5411, exact all 0.5118, E2E compile 0.8487, creative exact
  427/680, unsupported hallucinations 0/28, clarification precision 0.4878 /
  recall 0.9091 (40 false clarifications on ok cases + 2 on unsupported; status
  confusion ok: clarify 40 / error 52 / ok 516; clarify: clarify 40 / error 4;
  unsupported: clarify 2 / error 8 / unsupported 18), deterministic emitter 1.0,
  latency mean 25.505 s / p95 58.48 s (model p95 53.685 s), repairs 0:595 /
  1:85; frontend guardrail counts fallback 32 / ok 188 / passthrough 460;
  `used_original_prompt_cases` 492; `quality_thresholds_met=false`,
  `a1_acceptance_status=fail` (PASS unsupported/emitter; FAIL
  schema/exact/E2E/clarification precision/latency). Versus baseline independent:
  exact supported 0.3882 -> 0.5411 (+0.1529), creative 276/680 -> 427/680 (+151),
  but schema 0.9605 -> 0.9145, E2E 0.9589 -> 0.8487, clarification precision
  0.9318 -> 0.4878, latency p95 61.875 s -> 58.48 s. Full Gemini does **not**
  meet D-09 gates or the owner's 85-90% target (independent exact 54.11%,
  clarification precision 48.78%). The deterministic hybrid router
  `ml/inference/hybrid_frontend.py`
  (`ROUTER_VERSION = weave-hybrid-router-1.0`) is prepared: it routes only
  guardrail-ok + unstructured (not field list, <6 key=values, <=2000 chars) +
  creative-cue prompts to normalized prompts, keeping originals otherwise.
  Hybrid artifact `frontend_prompts_full_hybrid_v1.json` has 1080 records (291
  normalized routes / 789 baseline routes); validation 400: 327 prompts
  identical to the Gemini artifact and 73 `router_passthrough` cases revert to
  baseline; independent 680: 0 prompt differences (identical to full Gemini).
  Hybrid private Kaggle assets dataset
  `adityawagh1904/weave-p6-15b-hybrid-eval-assets` was used. The official hybrid
  kernel `adityawagh1904/weave-p6-hybrid-frontend-eval` **COMPLETED successfully**:
  elapsed 16468.98 s (~4h35m), started 2026-12-24T12:32:00Z, finished
  2026-12-24T17:06:29Z, 2x Tesla T4, torch 2.6.0+cu124, `cuda_available=true`;
  both validation (400) and independent_eval (680) jobs returned rc=0. Frontend
  model `gemini-3.5-flash-lite`, prompt version
  `weave-groq-query-normalizer-1.0`, router version `weave-hybrid-router-1.0`.
  Report SHA-256: validation
  `2be1a3f9283a6c64e3f4c85a814be57c4f2ec45a5e99d6ab8f6ea93f3271e5d3`;
  independent `52f0f469b800c51f7607c0c9f38c7bb01791d0f9280103be77f773c5b86f7acc`;
  asset hashes: frontend
  `53e1b80a2ef032856e9883ddeaa475d1cb06c02f4f473086a4a01e7d596a8156`,
  bundle `4204489283a557cec0ece8ee99dd2aacb18cfd60aff6b52cf0b435f80d1b0351`,
  adapter `4428c0620e8fc4ad76c9de43101a6d23635f663702d4e0aaf6db81b01007cbc2`.
  Provenance:
  `ml/training/results/p6-creative-qwen15b-qlora-v2-hybrid-frontend.eval.provenance.json`;
  reports:
  `ml/evaluation/results/p6-creative-qwen15b-qlora-v2-hybrid-frontend-validation.json`
  and `ml/evaluation/results/p6-creative-qwen15b-qlora-v2-hybrid-frontend-independent-eval.json`. The official reports replace
  the earlier offline reconstruction (whose validation accuracy matched official
  hybrid exactly) as the authoritative hybrid result.
  - **Final official hybrid validation (400 cases, 333 supported, 293
    creative):** schema validity supported 0.9189, exact match supported 0.8468,
    exact all 0.8000, E2E compile 0.9129, creative exact 248/293, slot P/R/F1
    8041/8095/8825 -> precision 0.9933 / recall 0.9112 / F1 0.9505, unsupported
    hallucinations 0/27, clarification precision 0.9500 / recall 0.9500,
    deterministic emitter 1.0, latency mean 19.480 s / p95 48.465 s (model p95
    38.850 s), repair attempts 0:368 / 1:32, status confusion clarify: clarify
    38 / error 2; ok: clarify 2 / error 27 / ok 304; unsupported: unsupported
    27; frontend guardrail counts fallback 76 / ok 103 / passthrough 148 /
    router passthrough 73; `used_original_prompt_cases` 297;
    `quality_thresholds_met=false`, `a1_acceptance_status=fail` (PASS
    unsupported/clarification/E2E/emitter; FAIL schema 0.9189 < 0.95, exact
    0.8468 < 0.85, latency p95 48.465 > 15).
  - **Final official hybrid independent (680 cases, 608 supported, 680
    creative):** schema validity supported 0.9145, exact match supported 0.5411,
    exact all 0.5118, E2E compile 0.8487, creative exact 427/680, slot P/R/F1
    16428/16753/18956 -> precision 0.9806 / recall 0.8666 / F1 0.9201,
    unsupported hallucinations 0/28, clarification precision 0.4878 / recall
    0.9091, deterministic emitter 1.0, latency mean 24.520 s / p95 56.269 s
    (model p95 52.313 s), repair attempts 0:595 / 1:85, status confusion same as
    full Gemini (ok: clarify 40 / error 52 / ok 516; clarify: clarify 40 / error
    4; unsupported: clarify 2 / error 8 / unsupported 18); frontend guardrail
    counts fallback 32 / ok 188 / passthrough 460; `used_original_prompt_cases`
    492; `quality_thresholds_met=false`, `a1_acceptance_status=fail` (PASS
    unsupported/emitter; FAIL schema/exact/E2E/clarification precision/latency).
  - Hybrid validation improves over full Gemini (schema 0.8919 -> 0.9189, exact
    supported 0.8108 -> 0.8468, E2E 0.8799 -> 0.9129, creative 246/293 ->
    248/293, clarification precision 0.9070 -> 0.9500) but remains below the
    baseline validation report (schema 0.991, exact 0.9369, E2E 0.991, creative
    276/293, clarification 1.0, p95 39.137 s). Hybrid independent equals full
    Gemini accuracy (0 prompt differences; exact supported 0.5411 vs baseline
    0.3882, creative 427/680 vs 276/680, but schema 0.9145 vs 0.9605, E2E
    0.8487 vs 0.9589, clarification precision 0.4878 vs 0.9318, latency p95
    56.269 s vs 61.875 s). Neither full Gemini nor hybrid meets D-09 gates or the
    owner's 85-90% target. No active Kaggle runs remain; last observed GPU quota
    was 9.48 h used / 20.52 h remaining (refresh 2026-12-26T00:00:00Z) at
    2026-12-24 ~22:40 local. These are synthetic
  diagnostic experiments only, not acceptance evidence; the front-end experiment
  does not meet gates/target and 3B remains paused pending owner stop/go (no
  owner decision made now). Owner also deferred human data and DR-01..DR-10
  domain review to future scope in D-22 (2026-12-24).
- **Selection rule:** choose the **smallest** `Qwen2.5-Instruct` candidate that
  passes the D-09 thresholds plus creative diagnostics with acceptable local
  serving/latency on the documented reference hardware. Do not weaken D-09,
  choose a larger model merely for leaderboard margin, or introduce
  request-time hosted inference. If no candidate passes, improve data/recipe or
  report the result honestly; human-data/A1 evidence is deferred to future
  scope per D-22, with budgets and never-fabricate rules unchanged.
- **Human data unchanged (deferred future scope per D-22, 2026-12-24):**
  300–600 human-reviewed seeds and 150–300 human-authored held-out prompts
  remain the D-17/D-20/D-21 budgets; both are 0 today. Never fabricate or relabel
  synthetic/curriculum/assistant-authored diagnostic data as human data;
  human-authored held-out evaluation stays local/controlled and is never
  uploaded. The owner deferred these acceptance-evidence items (and the
  DR-01..DR-10 domain review) out of current-phase gating; A1 acceptance is not
  claimed or passed and remains pending future scope.

**Rationale:** The creative layer is implemented and tested, and the D-21
delivery now provides a balanced 17,355-record synthetic creative corpus, a
680-prompt independent assistant-authored diagnostic set, shared-recipe configs,
Colab tooling/runbook and verified local pipeline smoke. Real Colab T4 v1
smokes and fair 0.5B/1.5B v2 triage diagnostics are complete; 1.5B won triage
on quality, but its full v2 run failed the exact-match and latency quality gates
on synthetic diagnostics. The 3B fallback was started and then paused at the
synced step-200 checkpoint (resumable) for the Groq front-end diagnostic. Human
evidence/domain review are deferred to future scope per D-22, while local
inference, containment and D-09 thresholds remain unchanged.

**Alternatives:**
- Keep only `p6-creative-v1` (rejected: limited coverage/underfitting risk for
  creative diagnostics and bake-off).
- Reuse `p6-synthetic-v9` or mix model families (rejected: p6-synthetic-v9 lacks
  creative coverage; mixing families confounds comparison).
- Jump directly to a 7B model or full fine-tune (rejected: separate owner
  decision required for 7B+, full fine-tune/from-scratch prohibited).
- Substitute human-authored or fabricated prompts for the human budgets
  (rejected: A1 requires genuine human-authored held-out and human-reviewed
  data; synthetic/assistant data are not acceptance-eligible, and the owner
  deferred rather than substituted those obligations).

**Impact:** Updates D-08, D-17 and D-20 implementation details; affects P6
creative dataset generation/manifests, training configs/runbook, evaluation
reports and model card. Delivered artifacts: `p6-creative-v2` and
`p6-creative-independent-v1` manifests (raw data gitignored), generator/validator
extensions and tests, smoke/full configs under `ml/training/configs/p6-creative-*`,
Colab tooling under `ml/training/colab/` plus `ml/training/colab_train.py`, and
`ml/training/COLAB_TRAINING.md`; dry-runs succeeded and local 100-step smoke on
`p6-creative-v1` completed (pipeline/diagnostic only, underfit, not quality
evidence). Real Colab T4 v1 smoke and v2 triage runs completed; 1.5B was
selected as triage winner, and its full v2 training/evaluation completed but
failed the quality gates (exact_match and latency_p95; synthetic diagnostics
only). The 3B fallback was started on 2026-12-24 and then cleanly paused at the
synced step-200 checkpoint (resumable; no 3B result yet) to free the T4 for the
Groq front-end diagnostic. Validation of the delivered artifacts covered manifest counts/hashes,
leakage/group disjointness, synthetic provenance enforcement, dry-run
bundle/hash verification and preservation of `p6-creative-v1`/`p6-synthetic-v9`.
Tests pass locally including v2 dataset, Colab tooling, creative layer and the
new normalizer/hybrid/evaluation-harness tests; the full local suite passes
(893 passed, 2026-12-24); Ruff, strict mypy (80 source files) and docs checks
are clean. D-09 thresholds, validation
contracts and deterministic core remain unchanged; human-data budgets and
domain-review obligations remain recorded (0/300–600 reviewed, 0/150–300
held-out) but are deferred to future scope by D-22, with A1 acceptance not
claimed.

---

### D-22 — Owner deferral of human evidence and domain review; current diagnostic direction (2026-12-24)

**Status:** **Confirmed** (project owner, **2026-12-24**).

**Decision:** the human-reviewed seed set (300–600 prompts), the human-authored
held-out prompt set (150–300 prompts), and the DR-01..DR-10 textile domain review
are deferred to **future scope** and are **not active blockers for the current
phase**. Living status, blocker, next-action and acceptance sections record
these items as `Deferred (future scope)`; A1 acceptance is **not claimed or
passed** and remains pending future scope. This does not change the
D-17/D-20/D-21 data budgets, does not change D-09 thresholds, does not claim
human data exists (still 0/300–600 reviewed and 0/150–300 held-out; never
fabricated or relabelled), and does not relax the never-upload rules for
human-authored held-out prompts, human-reviewed seeds, private/user data,
secrets or credentials. Textile formulas/golden data remain provisional and must
not be claimed as domain-validated. When resumed, the existing
`ml/data_generation/HUMAN_DATA.md` workflow and
`docs/domain-review-checklist.md` apply unchanged.

**Current run status (2026-12-24):**

- 3B fallback training is **not in progress**; it was cleanly paused at the
  synced step-200 checkpoint
  (`ml/out/colab/p6-creative-qwen3b-qlora-v2/synced/checkpoints/step-200`) to
  free the T4 for the Groq/Gemini front-end diagnostic experiment. The 3B
  checkpoint is preserved and training is resumable (no 3B result yet); 3B
  remains paused pending owner stop/go, and no owner decision was made now.
- The owner-directed Groq front-end diagnostic (optional host-side query
  normalizer before the 1.5B SLM; not a UI layer) is a synthetic diagnostic
  experiment only, with no threshold or acceptance changes.
  `ml/inference/groq_normalizer.py` is a provider-configurable
  OpenAI-compatible normalizer with guardrails/fallback and key-pool rotation;
  5 Groq keys and 6 Gemini keys are stored outside the repo (never committed,
  logged or uploaded). It has optional evaluation plumbing (`--frontend-prompts`
  and frontend metadata in `ml/evaluation/evaluate.py`,
  `ml/training/colab_eval.py` and
  `ml/training/colab/remote_eval_bootstrap_template.py`; optional
  `router_version` recorded by `evaluate.py`), configs
  `ml/training/configs/p6-creative-qwen15b-qlora-v2-groq-frontend.json` and
  `p6-creative-qwen15b-qlora-v2-hybrid-frontend.json`, and tests
  `tests/language/test_groq_normalizer.py`,
  `tests/language/test_hybrid_frontend.py` and
  `tests/language/test_language_evaluation_harness.py`. The first 60-case
  independent smoke with the older prompt was mixed (exact 30/60 vs baseline
  27/60; schema/E2E 40/54 vs baseline 50/54). After refining the prompt and
  adding canonical guardrails, the 60-case smoke with `gpt-oss-120b` improved
  to exact 39/60 vs baseline 27/60, supported exact 37/54 vs 25/54, schema/E2E
  50/54 (same as baseline), unsupported hallucinations 0 and deterministic
  emitter 1.0; its latency measurement included transient 429 waits (later
  fixed to measure API time and pass through structured/long prompts).
- The full 1080-case Gemini normalization artifact completed: model
  `gemini-3.5-flash-lite`, prompt version
  `weave-groq-query-normalizer-1.0`, 1080 records (608 passthrough / 364 ok /
  108 fallback / 0 errors), SHA-256
  `fb7c5380af94aac3b16fc6b8753d15e93b8be36a7d170f50ff9f7616748bb5bd`, at
  gitignored
  `ml/out/p6-creative-qwen15b-qlora-v2-groq-frontend/frontend_prompts_full_gemini_v1.json`.
  The Kaggle smoke kernel passed on 2x T4 (both validation and independent jobs
  rc=0; torch 2.6.0+cu124; `cuda_available=true`; 2x Tesla T4; pinned
  requirements, model cache and frontend SHA verified); private assets dataset
  `adityawagh1904/weave-p6-15b-gemini-eval-assets`. Kaggle batch template
  `ml/training/kaggle_eval_kernel_template.py` is delivered.
- The full Kaggle kernel `adityawagh1904/weave-p6-gemini-eval-full` **COMPLETED
  successfully**: elapsed 17168.3 s (~4h46m), 2x Tesla T4, torch 2.6.0+cu124,
  `cuda_available=true`, both validation (400) and independent_eval (680) jobs
  returned rc=0. Report SHA-256: validation
  `3dc286c33610059523cccee5d4abaca5e1a7a6cc419f55e336030e3bdcf63aee`,
  independent `a5f7e4efcc952f6c99ff32ed9adb29aade634313105a4c9f312f0ae9316dcc1c`;
  asset hashes: frontend
  `fb7c5380af94aac3b16fc6b8753d15e93b8be36a7d170f50ff9f7616748bb5bd`,
  bundle `d5327ec5e61c816b6abbce59c6e89c53fc999cedace446f0917de60de504a39c`,
  adapter `4428c0620e8fc4ad76c9de43101a6d23635f663702d4e0aaf6db81b01007cbc2`.
  Provenance:
  `ml/training/results/p6-creative-qwen15b-qlora-v2-gemini-frontend.eval.provenance.json`;
  reports:
  `ml/evaluation/results/p6-creative-qwen15b-qlora-v2-gemini-frontend-validation.json`
  and `...-gemini-frontend-independent-eval.json`.
  - **Final validation (400 cases, 333 supported, 293 creative):** schema
    validity supported 0.8919, exact match supported 0.8108, exact all 0.7575,
    E2E compile 0.8799, creative exact 246/293, unsupported hallucinations 0/27,
    clarification precision 0.9070 / recall 0.975, deterministic emitter 1.0,
    latency mean 20.761 s / p95 49.577 s (model p95 39.886 s), repair attempts
    0:356 / 1:44, status errors 36 supported; frontend guardrail counts fallback
    76 / ok 176 / passthrough 148; `used_original_prompt_cases` 224;
    `quality_thresholds_met=false`, `a1_acceptance_status=fail` (PASS
    unsupported/clarification/emitter; FAIL schema/exact/E2E/latency).
  - **Final independent (680 cases, 608 supported, 680 creative):** schema
    validity supported 0.9145, exact match supported 0.5411, exact all 0.5118,
    E2E compile 0.8487, creative exact 427/680, unsupported hallucinations 0/28,
    clarification precision 0.4878 / recall 0.9091 (40 false clarifications on
    ok cases + 2 on unsupported; status confusion ok: clarify 40 / error 52 / ok
    516; clarify: clarify 40 / error 4; unsupported: clarify 2 / error 8 /
    unsupported 18), deterministic emitter 1.0, latency mean 25.505 s / p95
    58.48 s (model p95 53.685 s), repairs 0:595 / 1:85; frontend guardrail
    counts fallback 32 / ok 188 / passthrough 460; `used_original_prompt_cases`
    492; `quality_thresholds_met=false`, `a1_acceptance_status=fail` (PASS
    unsupported/emitter; FAIL schema/exact/E2E/clarification precision/latency).
  - Baseline independent comparison: exact supported 0.3882 -> 0.5411 (+0.1529),
    creative 276/680 -> 427/680 (+151), but schema 0.9605 -> 0.9145, E2E 0.9589
    -> 0.8487, clarification precision 0.9318 -> 0.4878, latency p95 61.875 s ->
    58.48 s. Full Gemini does **not** meet D-09 gates or the owner's 85-90%
    target (independent exact 54.11%, clarification precision 48.78%).
- The deterministic hybrid router `ml/inference/hybrid_frontend.py`
  (`ROUTER_VERSION = weave-hybrid-router-1.0`) is prepared: it routes only
  guardrail-ok + unstructured (not field list, <6 key=values, <=2000 chars) +
  creative-cue prompts to normalized prompts, keeping originals otherwise.
  Hybrid artifact `frontend_prompts_full_hybrid_v1.json` has 1080 records (291
  normalized routes / 789 baseline routes); validation 400: 327 prompts
  identical to the Gemini artifact and 73 `router_passthrough` cases revert to
  baseline; independent 680: 0 prompt differences (so hybrid independent equals
  full Gemini). Hybrid private Kaggle assets dataset
  `adityawagh1904/weave-p6-15b-hybrid-eval-assets` was used.
  - **Official hybrid evaluation COMPLETED:**
    `adityawagh1904/weave-p6-hybrid-frontend-eval` completed successfully
    (elapsed 16468.98 s / ~4h35m, started 2026-12-24T12:32:00Z, finished
    2026-12-24T17:06:29Z, 2x Tesla T4, torch 2.6.0+cu124, `cuda_available=true`,
    both validation 400 and independent_eval 680 jobs rc=0; frontend
    `gemini-3.5-flash-lite`, prompt `weave-groq-query-normalizer-1.0`, router
    `weave-hybrid-router-1.0`; reports/provenance recorded at
    `ml/evaluation/results/p6-creative-qwen15b-qlora-v2-hybrid-frontend-validation.json`,
    `ml/evaluation/results/p6-creative-qwen15b-qlora-v2-hybrid-frontend-independent-eval.json` and
    `ml/training/results/p6-creative-qwen15b-qlora-v2-hybrid-frontend.eval.provenance.json`;
    validation report SHA-256
    `2be1a3f9283a6c64e3f4c85a814be57c4f2ec45a5e99d6ab8f6ea93f3271e5d3`,
    independent `52f0f469b800c51f7607c0c9f38c7bb01791d0f9280103be77f773c5b86f7acc`;
    frontend/bundle/adapter hashes
    `53e1b80a2ef032856e9883ddeaa475d1cb06c02f4f473086a4a01e7d596a8156` /
    `4204489283a557cec0ece8ee99dd2aacb18cfd60aff6b52cf0b435f80d1b0351` /
    `4428c0620e8fc4ad76c9de43101a6d23635f663702d4e0aaf6db81b01007cbc2`). Final
    validation: schema 0.9189, exact supported 0.8468, exact all 0.8000, E2E
    0.9129, creative 248/293, slot P/R/F1 8041/8095/8825 -> precision 0.9933 /
    recall 0.9112 / F1 0.9505, unsupported hallucinations 0/27, clarification
    precision 0.9500 / recall 0.9500, emitter 1.0, latency mean 19.480 s / p95
    48.465 s (model p95 38.850 s), repairs 0:368 / 1:32, status confusion
    clarify: clarify 38 / error 2, ok: clarify 2 / error 27 / ok 304,
    unsupported 27; frontend guardrails fallback 76 / ok 103 / passthrough 148 /
    router passthrough 73; `used_original_prompt_cases` 297;
    `quality_thresholds_met=false`, `a1_acceptance_status=fail` (PASS
    unsupported/clarification/E2E/emitter; FAIL schema/exact/latency). Final
    independent: schema 0.9145, exact supported 0.5411, exact all 0.5118, E2E
    0.8487, creative 427/680, slot P/R/F1 16428/16753/18956 -> precision 0.9806
    / recall 0.8666 / F1 0.9201, unsupported hallucinations 0/28, clarification
    precision 0.4878 / recall 0.9091, emitter 1.0, latency mean 24.520 s / p95
    56.269 s (model p95 52.313 s), repairs 0:595 / 1:85, status confusion same as
    Gemini, frontend guardrails fallback 32 / ok 188 / passthrough 460,
    `used_original_prompt_cases` 492; `quality_thresholds_met=false`,
    `a1_acceptance_status=fail` (PASS unsupported/emitter; FAIL
    schema/exact/E2E/clarification precision/latency). Accuracy on independent is
    identical to full Gemini (0 prompt differences); latency differs slightly by
    run conditions. Hybrid validation improves over full Gemini but remains below
    baseline validation; hybrid independent equals full Gemini accuracy and is
    below baseline on schema/E2E/clarification; neither full Gemini nor hybrid
    meets D-09 gates or the owner's 85-90% target. The official reports replace
    the earlier offline reconstruction (whose validation accuracy matched official
    hybrid exactly) as the authoritative hybrid result. No active Kaggle runs
    remain; last observed GPU quota was 9.48 h used / 20.52 h remaining (refresh
    2026-12-26T00:00:00Z) at 2026-12-24 ~22:40 local.
- These are synthetic diagnostic results/experiments only, not acceptance
  evidence; the front-end experiment does not meet gates or the 85-90% target,
  and 3B remains paused pending owner stop/go (no owner decision made now).
  The full local suite passes (893 passed, 2026-12-24); Ruff, strict mypy (80
  source files) and docs checks are clean.

**Rationale:** the owner wants the current phase to focus on the active synthetic
training/diagnostic work while keeping the deferred data/domain-review obligations
explicit and honest. **Guardrails unchanged:** D-09 thresholds, local inference
first-class, deterministic offline core, never upload/fabricate human data, no
full fine-tune/from-scratch/7B+ without separate decision.

---

## 3. Resolved questions

All questions below were resolved by the project owner on 2026-12-15 (Q-19 was
amended by D-20 on 2026-12-21 and by its Kaggle Notebooks T4 x2 provider
amendment on 2026-12-24). They are kept for traceability; the resolution
column is authoritative.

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
| Q-19 | Cloud/remote GPU training approved? | D-17 as amended by D-20 (owner, 2026-12-21; provider amendment 2026-12-24): optional cloud-assisted LoRA/QLoRA training and synthetic-only evaluation sweeps via Google Colab CLI/cloud GPU (Linux/macOS; Windows via WSL2 or Linux runner; T4/L4/A100/H100) and, per the 2026-12-24 amendment, Kaggle Notebooks T4 x2 (approx. 30 GPU-h/week, 12h sessions; Colab remains existing tooling/fallback) are approved for synthetic/curriculum data only; never upload human-authored held-out prompts, human-reviewed seeds, private/user data, secrets, API keys or Kaggle/OAuth tokens; Kaggle credentials/API keys stay outside the repo; datasets/kernels private with manifest/hash verification. Local-only training remains the default/fallback; local inference remains first-class with no request-time hosted inference dependency; deterministic core stays offline; LoRA/QLoRA only; 7B+ requires a separate explicit owner decision; Modal/Azure remain not approved; human data requirements/A1 and D-09 thresholds unchanged. |

## 4. Change procedure

1. Add/update a decision with status, rationale, alternatives and affected
   requirements/phases.
2. If a decision changes a requirement interpretation, update `requirements.md`
   and note the source.
3. Update affected docs and plans in the same change.
4. For a **Confirmed** decision, record approver and date.
5. Never delete a superseded decision; mark it `Superseded by D-xx` and keep the
   history.
