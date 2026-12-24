# WEAVE — Validation and Draft Generation

Status: R1 design for SRS §9 and §10. Pattern validation (P3) and draft
generation/verification (P4) are implemented; simulation rule execution lands in
P5. Float definitions follow D-02; repeat semantics D-03; draft/treadle model
D-05. The decisions are confirmed; textile-specific expected values remain
provisional (DR-01..DR-10 domain review Deferred (future scope) per D-22, not a
current-phase blocker). Implementation evidence, measured performance
and golden hashes are recorded in
[`p3-validation-engine.md`](p3-validation-engine.md) and
[`p4-draft-generation.md`](p4-draft-generation.md).

## 1. Validation model

Validation is a deterministic pipeline over immutable artifacts. Each rule has a
stable ID, severity, scope, parameters, algorithm and diagnostic format. Rules are
composable and independently testable (SRS §9.1).

```text
artifact (IR/pattern/draft/simulation)
  → rule selection by scope + configuration
  → independent rule evaluation
  → findings (rule_id, severity, message, expected, actual, coordinates, evidence)
  → status aggregation: valid | invalid | inconclusive
  → ValidationReport (immutable, hashed, linked to artifact hash)
```

Status rules:

- **invalid** if any `error` finding exists.
- **valid** if no error and at least one applicable rule ran (or a documented
  no-op rule set) and no `inconclusive` finding.
- **inconclusive** if no error but a rule could not decide within bounds, or the
  configured rule set could not establish the property.
- Warnings/info do not make a report invalid.
- A failed validator must produce an error/inconclusive report, never a success
  (SRS §15.2).

Deterministic execution contract (P3):

- The registry selects rules for the context scope (`pattern`, `draft`,
  `simulation`) and sorts them by `rule_id`. Rules are immutable, stateless
  objects; each rule is evaluated independently against the immutable
  `ValidationContext`.
- Findings are ordered by `(rule_id, first coordinate pick, first coordinate
  end, message)`; findings without coordinates sort after coordinate findings
  of the same rule. `rules_evaluated` is a sorted, duplicate-free tuple.
- A rule exception returns a `VAL-*` error finding under that rule's ID
  (`evidence.failure = "rule-exception"` or `"rule-contract"`). A malformed or
  contradictory constraint document passed through the IR path returns an
  invalid report with the internal system rule `VAL-SYS-001`
  (`category = "system"`), never an exception-as-valid result.
- An empty applicable rule set yields `inconclusive` (`ok = false`).
- Findings are bounded: each finding keeps at most `max_coordinates`
  (default 64) coordinates while preserving the full `total_occurrences` and an
  omitted count; each rule emits at most `max_findings_per_rule` (default 256)
  findings plus a deterministic `finding-bound` summary finding carrying the
  severity/inconclusive status of the omitted findings.
- Rule IDs match `^VAL-[A-Z]{3,8}-[0-9]{3}$`; the rule-set snapshot
  (version/category/scope/severity/parameters of every rule) is hashed into
  `rule_set_hash`.

## 2. Validation rule catalog

IDs are stable for implementation/testing. Rule parameters are
stored in the report. P3 implements the 14 `pattern`-scope rules
(`VAL-MAT-*`, `VAL-REP-*`, `VAL-FLT-*`, `VAL-SYM-*`, `VAL-CON-001`); the
`draft` IDs are implemented in P4 in
`packages/validation/src/weave_validation/rules/draft_checks.py` as the separate
`default_draft_rules()` / `DEFAULT_DRAFT_REGISTRY`, while the frozen
`rules/draft.py` module stays a contract-only extension point. `simulation` IDs are implemented in P5 in
`rules/simulation_checks.py` as the separate `default_simulation_rules()` /
`DEFAULT_SIMULATION_REGISTRY`.

`DEFAULT_REGISTRY` deliberately remains pattern-only (its `rule_set_hash` and
the P3 golden report hashes are frozen), so validating a draft scope against
`DEFAULT_REGISTRY` still reports `inconclusive` rather than `valid`. Draft
verification uses `DEFAULT_DRAFT_REGISTRY` explicitly.

| Rule ID | Category | Scope | Check | Severity default |
|---|---|---|---|---|
| `VAL-MAT-001` | Matrix | pattern | Dimensions positive, within bounds, match declaration | error |
| `VAL-MAT-002` | Matrix | pattern | Values exactly `0`/`1`; no null/NaN/inf | error |
| `VAL-MAT-003` | Matrix | pattern | Encoding/orientation metadata present and supported | error |
| `VAL-REP-001` | Repeat | pattern | Expanded matrix is exact tiling of declared repeat | error |
| `VAL-REP-002` | Repeat | pattern | Fundamental period (if enabled) is consistent | info/warning |
| `VAL-REP-003` | Repeat | pattern | Declared repeat compatible with generator/metadata | error |
| `VAL-FLT-001` | Float | pattern | Warp float runs ≤ `max_float_warp` | error |
| `VAL-FLT-002` | Float | pattern | Weft float runs ≤ `max_float_weft` | error |
| `VAL-FLT-003` | Float | pattern | Cyclic boundary runs handled per mode | error |
| `VAL-SYM-001` | Symmetry | pattern | `mirror_warp` (reverse rows) | error/warning |
| `VAL-SYM-002` | Symmetry | pattern | `mirror_weft` (reverse columns) | error/warning |
| `VAL-SYM-003` | Symmetry | pattern | `rotate_180` | error/warning |
| `VAL-SYM-004` | Symmetry | pattern | Named combination | error/warning |
| `VAL-CON-001` | Conflict | pattern | Known constraint conflict classes | error/inconclusive |
| `VAL-DRF-001` | Draft | draft | Every shaft reference exists | error |
| `VAL-DRF-002` | Draft | draft | Every treadle reference exists | error |
| `VAL-DRF-003` | Draft | draft | Every warp end has exactly one threading | error |
| `VAL-DRF-004` | Draft | draft | Every pick resolves to a legal lift set | error |
| `VAL-DRF-005` | Draft | draft | Reconstructed matrix equals source | error |
| `VAL-LOOM-001` | Capability | draft | Shaft count within profile bounds | error |
| `VAL-LOOM-002` | Capability | draft | Treadle count within profile bounds (if used) | error |
| `VAL-LOOM-003` | Capability | draft | Profile supports required mechanism/operations and empty lifts | error |
| `VAL-LOOM-004` | Capability | draft | Configured heddle/reed/max-pick/repeat limits | error |
| `VAL-SIM-001` | Simulation | simulation | Legal phase transitions only; faults are errors | error |
| `VAL-SIM-002` | Simulation | simulation | Pick/event sequence and count consistent with draft | error |
| `VAL-SIM-003` | Simulation | simulation | Final simulated matrix equals expected matrix | error |

Rule selection is explicit per stage:

- **Pattern scope:** matrix, repeat, float, symmetry, constraint conflicts.
- **Draft scope:** references, threading/lift legality, reconstruction, profile
  capability.
- **Simulation scope:** state transitions, pick consistency, final comparison.

## 3. Matrix and repeat validation

- Verify array shape and declared dimensions. For a repeat `p×e` expanded to
  `P×E`, require exact tiling (`P` multiple of `p`, `E` multiple of `e` unless a
  documented partial-repeat mode exists; R1 has no partial-repeat mode).
- Check every cell against the canonical domain `{0,1}`.
- Recompute the fundamental period from the matrix when periodicity detection
  is enabled: find the smallest `p` dividing `P` and `e` dividing `E` that tiles
  exactly. This is a metadata check, not a generator resize.
- A fundamental period smaller than the declared repeat is an `info`/`warning`
  (D-03), not an error, unless a constraint requires the declared repeat to be
  fundamental.
- A declared repeat that cannot be tiled exactly is an error.

Implemented semantics (P3):

- `VAL-MAT-001` (error) checks positive dimensions, verifies the matrix can be
  read as rectangular row strings of the declared shape, and enforces the
  configured bounds `max_dimension_warp`/`max_dimension_weft` (default 256).
- `VAL-MAT-002` (error) checks both canonical cells and raw row strings so a
  corrupted/reserved matrix cannot hide invalid characters (`0`/`1` only; no
  null/NaN/inf). Findings report the bounded coordinate sample, first invalid
  coordinate and total count.
- `VAL-MAT-003` (error) requires the canonical encoding/orientation metadata
  `warp_over=1` on both the context and (when present) the matrix.
- `VAL-REP-001` (error) first rejects dimensions that are not whole multiples
  of the declared repeat. Otherwise it compares every cell against its tile
  source `matrix[pick % weft, end % warp]`, reporting the first mismatch tuple
  (`coordinate`, `expected`, `actual`, `source`), the bounded coordinates and
  `mismatch_count`/`omitted_coordinates`.
- `VAL-REP-002` (info/warning) is a metadata check over the recorded
  `fundamental_repeat`, controllable with `check_fundamental`. A smaller
  computed period that divides the recorded period is `info`; an inconsistent
  recorded period is `warning` (both keep status `valid`).
- `VAL-REP-003` (error/inconclusive) applies both the computed fundamental
  period check (`fundamental` must divide the declared repeat) and the frozen
  per-family structural repeat compatibility from P2. Generator metadata is
  interpreted in the pre-transform orientation: ordered 90°/270° rotations swap
  the repeat axes. Unknown families/variants are `inconclusive` with the reason,
  never guessed. Plain requires even ≥ 2×2, basket a multiple of 4×4, twill a
  multiple of its period `n×n`, satin exactly `n×n`, diamond a multiple of
  `2n×2n` with `block == n`, and herringbone a multiple of `2b×n` (default
  `b = 4`).

## 4. Float validation

### 4.1 Definitions

Use D-02 and `domain-model.md` §6:

- Warp: run of `1`s in a column.
- Weft: run of `0`s in a row.
- Length counted in crossings.
- `L > K` violates; `L == K` is legal.
- Report first violating coordinate and full span.

Implemented rule mapping (P3):

- `VAL-FLT-001` reports **linear** warp float violations using
  `max_float_warp`; it is inactive when `boundary = cyclic`.
- `VAL-FLT-002` reports **linear** weft float violations using `max_float_weft`;
  it is inactive when `boundary = cyclic`.
- `VAL-FLT-003` reports **cyclic** warp/weft float violations for any configured
  limit; it is inactive when `boundary = linear`.
- `boundary = both` (the default) runs both scopes and reports them separately.
- `require_periodic_repeat = true` upgrades `boundary = linear` to `both`
  before evaluation; the effective boundary is recorded in the report.

### 4.2 Algorithm

A deterministic scan/DFA per sequence is sufficient; NumPy vectorization is an
optimization, not a semantic change.

```text
for each warp end i:
    run = 0; start = 0
    for j in 0..P-1:
        if M[j,i] == 1:
            if run == 0: start = j
            run += 1
            if run > K_warp: report violation(start, j, run)
        else:
            run = 0
```

For weft rows, run on `0` instead of `1`. Cyclic mode:

```text
longest cyclic run ≤ n:
    process the sequence twice (or compute prefix/suffix runs)
    cap the reported length at n
    report whether the run crosses the boundary
```

Do not report a false violation when the doubled sequence creates a run longer
than the cycle; a fully uniform cycle has length `n`, not `2n`.

### 4.3 DFA reporting

The DFA is parameterized by `K`; states `q0` (no run), `q1..qK` (run length),
`qReject` (violation). It must identify the first violating coordinate and the
full span. Warp and weft violations are reported separately. The DFA is not used
for symmetry/tiling/capability (global properties).

Every float finding records `coordinates` = the first violating coordinate (the
`(K+1)`-th crossing of the run, wrapping modulo the axis length in cyclic
scope), `span = {start, end}` for the full inclusive run (cyclic start/end follow
the wrapped run), `boundary_crossing = run.wraps`, and evidence
`{constraint, direction, boundary, length, limit, wraps,
first_violating_coordinate, span_start, span_end}`. `expected` is `<= K`,
`actual` is the run length. Runs are capped at the axis length so a uniform
column/row has cyclic length `n`, not `2n`.

### 4.4 Boundary examples to test

- Run of exactly `K` in a row/column: valid.
- Run of `K+1`: invalid at the `(K+1)`-th coordinate.
- Run starting at the last row/column and continuing at the first in cyclic mode:
  correct length and boundary flag.
- Uniform column/row: cyclic length = repeat size.
- Expanded tiling: a run that crosses an internal seam but not the fundamental
  boundary must be measured consistently with the selected mode.
- Warp and weft limits different: only the relevant direction is invalid.

## 5. Symmetry validation

The DSL must use explicit modes (SRS §9.5); a bare boolean is insufficient.
The frozen mapping between DSL/constraint mode, rule ID and transform is:

| Mode | Rule ID | Operation | Comparison |
|---|---|---|---|
| `horizontal` | `VAL-SYM-001` | `mirror_warp` (reverse rows) | `M[j,i] == M[P-1-j,i]` |
| `vertical` | `VAL-SYM-002` | `mirror_weft` (reverse columns) | `M[j,i] == M[j,E-1-i]` |
| `point` | `VAL-SYM-003` | `rotate_180` (reverse both axes) | `M[j,i] == M[P-1-j,E-1-i]` |
| `both` | `VAL-SYM-004` | `mirror_warp` and `mirror_weft` combined | both reflections must hold |
| `none` | — | no symmetry constraint | no symmetry rule fires |

All four modes are defined for odd and even dimensions: reversing the full index
maps the centre row/column of an odd dimension to itself (a fixed point that can
never mismatch); there is no dropped centre row/column and no dimension is
rejected as mathematically incompatible. A mode that the matrix does not
satisfy is reported by both the symmetry rule (error, category `symmetry`) and
`VAL-CON-001` as `symmetry-incompatibility`; it is never silently skipped.

Each symmetry rule fires only when its exact mode is requested (other symmetry
rules are no-ops for that context). Findings include the first mismatching
`{coordinate, counterpart}` pair, a bounded list of unique mismatching
coordinates sorted by `(pick, end)` and `mismatch_count`/`omitted_coordinates`.
In `both` mode coordinates are deduplicated across the two reflections. The
report states the exact transform string in `expected` and in `evidence`
(`mode`, `operation`, `transform`, `mismatch_count`, `first_mismatch`,
`omitted_coordinates`), so "symmetry" is never a generic claim.

## 6. Constraint conflict detection

R1 detects documented conflict classes deterministically; it does not claim a
general SAT solver. `VAL-CON-001` emits findings only for the classes below and
records the conflict class in `evidence.class`:

| Evidence `class` | Trigger | Outcome |
|---|---|---|
| `contradictory-constraints` | Contradictory constraint record passed into the context (e.g., two different maxima for one name) | error |
| `float-minimum` | `max_float_warp`/`max_float_weft` below the proven structural minimum: plain `(1,1)`, basket `(2,2)`, twill `2/2 (2,2)`, `2/1 (2,1)`, `3/1 (3,1)` (custom `warp_over`/`weft_over` fallback), satin `n-end` warp face `(n-1,1)` / weft face `(1,n-1)` (5-end/8-end) | error |
| `float-minimum-undecidable` | Generator metadata names a family/variant without a proven structural minimum (e.g., unknown satin/twill variant) while a float limit is set | info + `inconclusive=true`, with `reason` and `decision_bound` |
| `symmetry-incompatibility` | Requested symmetry mode does not hold for the matrix | error with bounded mismatch coordinates and `decision_bound` |
| `repeat-tiling` | `analyze_repeat` reports non-exact tiling or fundamental/declared incompatibility | error with diagnostics, declared/fundamental/dimensions and `decision_bound` |
| `shaft-cap` / `treadle-cap` | `max_shafts`/`max_treadles` below the required distinct column signatures / distinct lift sets | error with `required`, `limit` and `decision_bound`; `max_treadles = 0` means "not configured/disabled" and never conflicts |
| `yarn-sequence-length` | Non-empty `colour_repeat`/`repeat_sequence` length neither divides nor is a multiple of the declared repeat axis | error with `system`, `sequence`, `length`, `axis` and `decision_bound` |
| `colour-sequence-membership` | `colour_repeat` references a colour absent from the yarn's `colours` palette | error with missing/listed colours and `decision_bound` |

Behavior:

- Proven conflict → `invalid` with implicated constraint IDs (`evidence.constraint`)
  and an explanation; shaft/treadle caps are checked for all boundaries.
- Not decidable within bounds → `inconclusive` with the decision bound recorded
  (`max_coordinates`, `max_findings_per_rule`); never report "conflict-free" as
  a proven result.
- Without generator metadata (`generator_family is None`), float-minimum
  conflicts are not claimed; the actual float rules still evaluate the matrix.
- Optional bounded search may attempt to find a satisfying pattern; it is not
  required for R1, and correction search is out of R1 (D-15/Q-18).

## 7. Draft/loom validation

P3 froze the draft/loom rule IDs (`VAL-DRF-001..005`, `VAL-LOOM-001..004`),
their `draft`/`capability` categories, descriptions and input contracts. P4
implements their evaluation in
`packages/validation/src/weave_validation/rules/draft_checks.py` and exposes the
separate `default_draft_rules()` / `DEFAULT_DRAFT_REGISTRY`. The frozen P3
`rules/draft.py` contract module stays free of generation logic, and
`DEFAULT_REGISTRY` stays pattern-only so the P3 golden hashes do not change.

Draft-scope validation consumes a `ValidationContext` whose `matrix` is the
source pattern matrix, whose `artifact_hash` is the draft artifact hash, and
whose `draft` mapping is the canonical `DraftArtifact.to_document()` payload
(or an equivalent synthetic mapping in unit tests). The concrete rules are
defensive: a missing or malformed field produces an error finding, never a rule
exception or a false `valid`. A draft validated with `DEFAULT_REGISTRY` remains
`inconclusive` (empty draft rule set), matching the P3 contract.

`verify_draft(draft, pattern)` builds that context and runs
`DEFAULT_DRAFT_REGISTRY`; it returns an immutable P3 `ValidationReport` with
`scope = "draft"`, `artifact_hash = draft.artifact_hash()` and the draft
rule-set hash. `draft.pattern_hash` must equal `pattern.artifact_hash()`; a
parent-hash mismatch returns an invalid report under the internal system rule
`VAL-SYS-001` (`evidence.failure = "parent-hash-mismatch"`) rather than raising
or claiming validity. `ensure_draft_valid` and the generation pipeline raise
`DraftVerificationError` (carrying the report) whenever verification is not
`valid`; invalid/inconclusive results block simulation.

### 7.1 Reference checks (implemented)

- `VAL-DRF-001` — every shaft reference exists. Checks `threading`,
  `lift_plan` and `tie_up` shaft IDs against `1..shaft_count` (declared
  `draft.shaft_count`, or derived from the maximum positive shaft reference when
  omitted). Non-positive, out-of-range or malformed `shaft_count` values are
  findings with bounded samples and counts.
- `VAL-DRF-002` — every treadle reference exists. `tie_up` and `treadling` must
  be supplied together or both absent (direct-only). When used, `tie_up` must
  be a non-empty mapping with canonical contiguous 1-based treadle keys
  (`"1".."N"`), every `treadling` entry must reference a tie-up treadle, and
  every tie-up treadle must be referenced. Missing/incomplete/malformed pairs
  and unused treadles are findings.
- `VAL-DRF-003` — every warp end has exactly one threading. `threading` must be
  a sequence of integers with length exactly `pattern.columns`; missing or extra
  ends are reported with bounded end-index samples and counts, and malformed
  threading is an error. The R1 representation is a dense per-end list, so a
  missing or extra entry is an unthreaded or duplicated end slot.
- `VAL-DRF-004` — every pick resolves to a legal lift set. `lift_plan` must
  contain exactly `pattern.rows` lift sets, each with unique shaft IDs in
  ascending canonical order. An empty lift set is illegal unless the draft's
  `loom_profile.supports_empty_lift_sets` is `true`. When treadle realization is
  present, `treadling` must contain one treadle per pick, reference existing
  treadles, and `tie_up[treadling[pick]]` must equal `lift_plan[pick]`
  (one treadle per pick, D-05). Malformed or incomplete fields are findings.

### 7.2 Reconstruction (implemented)

```text
R[j,i] = 1 if threading[i] in lift_plan[j] else 0
```

`VAL-DRF-005` first derives the reconstruction lift plan: if `tie_up` and
`treadling` are present, it derives `lift_plan[j] = tie_up[treadling[j]]` and
reports `evidence.source = "treadle_tie_up"`; otherwise it uses the direct
`lift_plan` (`"direct_lift_plan"`). An unresolvable/malformed realization is an
error finding, not a skipped check. Threading and lift-plan dimensions must
match the source pattern before cells are compared; dimension mismatches are
reported as explicit findings.

Cell comparison is row-major over `(pick, end)`. A mismatch finding records up
to `max_coordinates` (default 64) coordinates, `total_occurrences =
mismatch_count`, `evidence.mismatch_count`, `evidence.omitted_coordinates`,
`evidence.source`, and `evidence.first_mismatch = {pick, end, expected,
actual}`. Any mismatch is an error and blocks simulation (SRS §10.6); no visual
check substitutes for the comparison.

### 7.3 Capability checks (implemented)

- `VAL-LOOM-001` — shaft count (declared or derived from references) must lie
  within `loom_profile.min_shafts..max_shafts`.
- `VAL-LOOM-002` — treadle count must lie within
  `min_treadles..max_treadles` when a treadle realization is used. A direct-only
  draft passes even when `max_treadles = 0`. Used treadle realization with zero
  capacity, declared count/tie-up size mismatch, or out-of-bounds counts is a
  finding.
- `VAL-LOOM-003` — required mechanism: a direct-only draft requires
  `supports_direct_lift_plan`; a draft with tie-up/treadling requires
  `supports_treadle_tie_up`; incomplete tie-up/treadling pairs are findings;
  empty lift sets require `supports_empty_lift_sets = true`.
- `VAL-LOOM-004` — configured limits: pick count (`max_picks`, taking the
  larger of pattern rows and lift-plan length), repeat dimensions
  (`max_repeat_warp`/`max_repeat_weft`), heddle load per shaft when
  `heddle_capacity` is configured, and draft `reed.reed_width_mm` against
  `loom_profile.reed_width_mm` when the profile configures a reed width and the
  draft supplies one. Malformed threading/reed metadata produces findings;
  unconfigured optional limits (`heddle_capacity = null`, `reed_width_mm =
  null`) are not enforced.

If the draft has no `loom_profile` or it is malformed, each `VAL-LOOM-*` rule
returns an error finding with `evidence.failure = "profile-unavailable"` (or a
related reason) rather than raising. Capability/validation counts are bounded
by the P3 report bounds.


### 7.4 Simulation validation (implemented)

P5 implements `VAL-SIM-001..003` in
`packages/validation/src/weave_validation/rules/simulation_checks.py` and exposes
them through `default_simulation_rules()` / `DEFAULT_SIMULATION_REGISTRY`
(rule-set hash
`49ca8b46a7beb4ac1d9c90f62d462a1d1a19b39b5d31b7be7c6742c45b2219c4`). The P3
pattern-only `DEFAULT_REGISTRY` and P4 `DEFAULT_DRAFT_REGISTRY` are unchanged;
simulation payloads contain ordered logical event documents, final matrix/hash
and result identity, while context `draft` is the canonical draft payload and
context `matrix` is the expected pattern matrix. Missing/malformed fields yield
error findings, never rule exceptions.

- `VAL-SIM-001` validates event types/operations, exact six-operation ordering,
  legal `from_phase`/`to_phase` transitions and phase payload consistency;
  operation events after completion or fault (without reset) and any `fault`
  event are errors; `reset` restarts validation.
- `VAL-SIM-002` validates positive consecutive duplicate-free sequence numbers
  starting at 1, consistent simulation IDs, operation/pick-index sequence,
  complete pick cycles and completed pick count against `draft.lift_plan`
  (handling reset restarts).
- `VAL-SIM-003` compares `simulation.final_matrix` cell-by-cell with the
  expected matrix, reports shape errors or bounded mismatch coordinates/
  `first_mismatch`/`mismatch_count`/`omitted_coordinates`.

`SimulationResult.verification` is an immutable `ValidationReport` with
`scope = "simulation"`, `artifact_hash = simulation_hash` and the simulation
rule-set hash. Any fault or mismatch makes the report invalid; only a completed,
matching result with a valid report has `ok = true`. See
[`p5-simulator.md`](p5-simulator.md).

## 8. Draft generation (D-05)

Implemented in `packages/drafts` (`weave_drafts`):

| Module | Responsibility |
|---|---|
| `threading.py` | Deterministic column-signature shaft grouping and heddle splits |
| `lift_plan.py` | Canonical per-pick lift plan and empty-lift detection |
| `treadles.py` | Distinct lift sets, one-treadle-per-pick tie-up/treadling |
| `profiles.py` | Versioned seeded profiles, explicit/auto selection |
| `artifact.py` | Immutable canonical `DraftArtifact` and hash/version contract |
| `options.py` | `DraftOptions` and minimal `ReedMetadata` |
| `generation.py` | `generate_draft` / `build_draft` orchestration and capability preflight |
| `verification.py` | Draft-scope `ValidationReport` verification via P3 rules |
| `errors.py` | Draft error hierarchy and machine-readable capability errors |
| `cli.py` | `weave-draft` CLI: source/pattern + profile → draft + verification report |

### 8.1 Inputs, outputs and options

Inputs: `PatternArtifact` (matrix, declared repeat, encoding, hashes), a
`LoomProfile` object/ID/document or `"auto"`/`None`, and `DraftOptions`:

- `realization`: `"auto"` (default), `"direct_lift_plan"`, or
  `"treadle_tie_up"`.
- `reed`: optional `ReedMetadata` or JSON object with `beat_up_enabled`
  (boolean, default `true`), `pick_progression` (only `"sequential"` in R1),
  and `reed_width_mm` (positive integer millimetres or `null`). Generated
  drafts default to `ReedMetadata()` so the simulator has explicit pick
  progression/beat-up control metadata; R1 does **not** model physical reed
  width mechanics or tension. Bounds are validated by `ReedMetadata` and
  enforced against a configured `LoomProfile.reed_width_mm` only when both
  widths are present.

Output: immutable `DraftArtifact` whose canonical document is:

```text
DraftArtifact {
  artifact_type: "draft",
  schema_version: "1.0",
  draft_id: "drf_<24 hex>",
  draft_hash: "<sha256>",
  pattern_id: "pat_...",
  pattern_hash: "<sha256>",
  loom_profile: LoomProfile document,
  loom_profile_ref: {profile_id, profile_version, profile_hash},
  profile_selection: "auto" | "explicit",
  realization: "direct_lift_plan" | "direct_lift_plan+treadle_tie_up",
  rows, columns, shaft_count, treadle_count,
  threading: [shaft_id per end],              # 1-based, dense
  lift_plan: [[shaft_id, ...] per pick],      # 1-based, ascending unique
  tie_up: {"1": [shaft_id, ...], ...} | null, # one treadle per distinct lift set
  treadling: [treadle_id per pick] | null,
  reed: {beat_up_enabled, pick_progression, reed_width_mm} | null,
  compiler_version: "0.1.0",
  algorithm: "signature-grouping",
  algorithm_version: "1.0",
  warnings: [string, ...],
  provenance: {...}
}
```

`draft_id` and `draft_hash` are derived top-level fields. The hashed identity
document excludes `draft_id` and `draft_hash`; `draft_hash = sha256(canonical
JSON(identity))` and `draft_id = "drf_" + draft_hash[:24]`. Canonical JSON is
sorted/compact with no timestamps. The identity includes parent
`pattern_hash`, the full profile document and `profile_hash`, selection mode,
realization, counts, threading, lift plan, tie-up/treadling, reed metadata,
versions, warnings and provenance, so the same pattern/profile/options/version
always yields identical bytes and hash. `DraftArtifact` is frozen, normalizes
nested data, recomputes/verifies its identity in `from_document()`, rejects
unknown/tampered fields, and provides `to_document()` / `canonical_json()` /
`verify()`.

Provenance records algorithm/version, profile selection and reference, pattern
reference, distinct signatures/count, shaft/treadle counts, heddle capacity and
split count, deterministic `groups` (`shaft_id`, `signature`, `signature_index`,
`ends`, `split_index`, `split_count`), and `picks` linking each operation to its
source matrix row: `{pick, source_pick, source_row, lift_set, treadle}`. It also
records `warnings`, version block and `domain_review_status =
"domain-review-pending"`. `provenance.warnings` must equal artifact `warnings`.

### 8.2 Shaft grouping algorithm (implemented)

```text
for each end i:
    signature[i] = canonical bit-packed column M[:,i]   # 1 = warp over
groups = group_by_column_signature(signature)           # first occurrence by end
shafts = assign_ids(groups, 1..N)                       # contiguous 1-based
for each end: threading[i] = shaft(signature[i])
for each pick j:
    lift_plan[j] = sorted({shaft(g) : signature(g)[j] == 1})
```

Canonical ordering is **first occurrence by end index**: distinct signatures are
ordered by their first end, and shaft IDs are assigned `1..N` in that order.
If `heddle_capacity` is configured, each signature group is split into chunks of
at most that capacity in end order; every chunk becomes an additional shaft
with the same signature, and every lifted group raises **all** its split shafts.
Without a configured capacity no split occurs. Shaft count is therefore
`distinct_signatures + heddle_splits`; this is exact under the single-shaft-per-
end, one-shed-per-pick model. A configured capacity that forces more shafts
than the profile allows is a capability error, never a lossy draft.

`group_by_column_signature`, `build_lift_plan`, `distinct_lift_sets` and
`realize_treadles` are independently testable deterministic functions.

### 8.3 Lift plan, treadle realization and direct-lift distinction

The direct lift plan is the canonical execution form and is always produced:
for pick `j`, it is the sorted ascending set of all shafts whose column
signature has a `1` at `j`. Picks with an empty lift set are rejected unless the
profile sets `supports_empty_lift_sets = true` (`DRAFT_CAPABILITY_EMPTY_LIFT`).

Treadle realization is an additional realization (D-05: one treadle per pick):

```text
distinct_lift_sets = unique(lift_plan, canonical sorted set comparison,
                            first-occurrence pick order)
for each distinct set: create treadle t with tie_up["t"] = set
treadling[j] = treadle_id(lift_plan[j])
```

Distinct lift sets are never merged, shafts are never dropped, and a tie-up
treadle is never unused. Required treadles = number of distinct lift sets; a
shortage is a capability error with required/available counts
(`DRAFT_CAPABILITY_TREADLES`) and no draft is emitted.

Realization selection:

- `direct_lift_plan`: emit no tie-up/treadling; requires
  `supports_direct_lift_plan`; `realization = "direct_lift_plan"`.
- `treadle_tie_up`: emit tie-up/treadling with one treadle per distinct lift
  set; requires `supports_treadle_tie_up`, positive `max_treadles` and treadle
  count within profile bounds; otherwise `DRAFT_CAPABILITY_MECHANISM` or
  `DRAFT_CAPABILITY_TREADLES`; `realization = "direct_lift_plan+treadle_tie_up"`.
- `auto` (default): produce tie-up/treadling when the profile supports treadles,
  has positive treadle capacity and accepts the required distinct lift-set count;
  otherwise fall back to the canonical direct lift plan when the profile supports
  direct lift, recording a warning explaining the fallback. If neither
  realization is possible, return an actionable capability error.

The draft document always states which realization was produced; a direct-only
draft has `tie_up = null`, `treadling = null`, `treadle_count = 0`, while a
treadle-capable profile may carry both forms. `VAL-LOOM-003` enforces the exact
mechanism used.

### 8.4 Seeded profiles, selection and capability errors

`LoomProfile` (D-05/Q-09) has `profile_id`, `profile_version`,
`loom_type = "dobby"`, `min_shafts`/`max_shafts` (1..24; defaults 2..24),
`min_treadles`/`max_treadles` (0..24), optional `heddle_capacity`,
optional `reed_width_mm` (positive integers), `max_picks` (1..4096; default
4096), `max_repeat_warp`/`max_repeat_weft` (1..256 each), booleans
`supports_direct_lift_plan`, `supports_treadle_tie_up`,
`supports_empty_lift_sets`, and derived `supported_operations` (subset of
`["direct_lift_plan", "treadle_tie_up"]`). `to_document()` includes all fields;
`content_hash()` hashes the canonical document; `from_document()` requires the
core fields, rejects unknown fields, and checks `supported_operations`
consistency. Optional limits are enforced only when configured; values outside
a configured profile are capability errors, never clamped. Seeded profiles are
software bounds for tests/demo, not hardware claims:

| Profile ID | Version | Shafts | Treadles | Realizations | Other limits |
|---|---|---|---|---|---|
| `r1-default` | `1.0` | 2..24 | 0..24 | direct + treadle | max 4096 picks, 256×256 repeat |
| `dobby-4` | `1.0` | 2..4 | 0..4 | direct + treadle | same |
| `dobby-8` | `1.0` | 2..8 | 0..8 | direct + treadle | same |
| `dobby-16` | `1.0` | 2..16 | 0..16 | direct + treadle | same |

All seeded profiles leave `heddle_capacity`/`reed_width_mm` unconfigured and
`supports_empty_lift_sets = false`.

Explicit profile resolution accepts a `LoomProfile`, a seeded profile ID, or a
profile document; unknown IDs raise `DRAFT_UNKNOWN_PROFILE` with the known IDs,
and malformed documents raise `DRAFT_INVALID_PROFILE`. `auto`/`None` evaluates
all seeded candidates in deterministic ascending
`(max_shafts, max_treadles, profile_id)` order and selects the first that fits
the pattern/options exactly. If none fits, the capability error reports the
minimum known requirement (required shafts/signatures, distinct lift sets,
dimensions/limits) with machine-readable fields; if the requirement is not
known within the searched bounds it explicitly says `unknown within search
bound` (`DRAFT_CAPABILITY_UNKNOWN`). Capability errors expose `resource`,
`required`, `available`, `required_shafts`, `required_treadles`,
`available_shafts`, `available_treadles`, `distinct_signatures`,
`signature_count`, `profile_id`, frozen `details`, `expected`, `actual`, plus
`to_diagnostic()` (stage `capability`) and `to_document()` with `status =
"capability_error"`. No draft artifact is produced on capability or verification
failure.

### 8.5 Why no constraint solver is needed (under R1 assumptions)

A shaft is raised or not as a unit. Two ends can share a shaft only if their
column signatures are identical over every pick. Therefore the distinct-signature
count is an exact lower bound and is achievable by grouping. Heddle capacity can
only split groups into more shafts. Treadle count is determined by distinct lift
sets. There is no combinatorial shaft-assignment search in this model. A solver
would only be needed for additional constraints such as conventional draw styles,
multi-layer structures or multiple treadles per pick. D-05/Q-01 resolves the R1
acceptance interpretation: any executable draft that reconstructs the matrix, so
no solver is required.

## 9. Worked example

Source 2/2 twill 4×4:

```text
1100
0110
0011
1001
```

Signatures (first occurrence by end): `1001`, `1100`, `0110`, `0011`; shafts
`1..4`; threading `[1, 2, 3, 4]`.

Canonical lift plan (ascending shaft sets): `[[1,2], [2,3], [3,4], [1,4]]`.
Distinct lift sets = 4, so a treadle-capable profile realizes tie-up
`{"1": [1,2], "2": [2,3], "3": [3,4], "4": [1,4]}` and treadling
`[1, 2, 3, 4]` (one treadle per pick). Reconstruction equals the source. For an
8×8 generated region (4×4 declared repeat), the same 4 shafts/treadles suffice;
the lift plan/treadling repeat every 4 picks and the pattern reports a 4×4
fundamental repeat. With `auto`, the smallest fitting seeded profile is
`dobby-4`; without a treadle realization the direct lift plan is the canonical
execution form. The P3 reference record `tests/golden/drafts.json` lists the same
twill draft using set-order `[4, 1]` for the last lift/tie-up entry; it is the
same shaft set as the canonical ascending `[1, 4]`, and P4 artifacts always
serialize sets in ascending order.

A 2-shaft profile fails with `DRAFT_CAPABILITY_SHAFTS` ("Draft requires 4
shaft(s) ... supports at most 2 shafts"), `required = 4`, `available = 2`,
`required_shafts = 4`, `available_shafts = 2`, `distinct_signatures = 4`, and
must not emit a lossy draft.

## 10. Validation report schema

Follow SRS §9.8, with R1 additions; the P3 implementation emits this exact
schema (schema version `1.0`, validator version `0.1.0`, rule-set version `1.0`):

```text
ValidationReport {
  artifact_type: "validation_report",
  schema_version: "1.0",
  report_id: "val_<24 hex>",       # deterministic identity
  report_hash: "<sha256>",         # sha256 of canonical identity payload
  artifact_hash: "<sha256>",       # hash of validated artifact/context
  scope: "pattern"|"draft"|"simulation",
  status: "valid"|"invalid"|"inconclusive",
  summary: {errors, warnings, info, inconclusive, total},
  findings: [{
    rule_id, category, severity: "error"|"warning"|"info",
    message, expected: [string], actual: string|null,
    coordinates: [{pick, end}],    # zero-based, bounded sample
    span: {start: {pick,end}, end: {pick,end}} | null,
    boundary_crossing: boolean,    # cyclic float findings
    evidence: object,              # deterministic JSON-compatible payload
    suggested_action: string|null,
    inconclusive: boolean,
    total_occurrences: int         # full count when coordinates are capped
  }],
  validator_version, rule_set_version, rule_set_hash,
  boundary: "linear"|"cyclic"|"both",
  constraints: {max_float_warp, max_float_weft, symmetry,
    require_periodic_repeat, max_shafts, max_treadles,
    max_dimension_warp, max_dimension_weft},
  options: {boundary, check_fundamental, max_findings_per_rule, max_coordinates},
  rules_evaluated: [rule_id, ...],
  created_at: string|null
}
```

Hash and immutability rules:

- `ValidationReport` is an immutable value object. Findings are canonical-sorted
  by rule ID, then coordinate, with no-coordinate findings last.
- The hashed identity payload contains all report fields except `report_id`,
  `report_hash` and `created_at`. `report_hash` is the SHA-256 of its canonical
  JSON and `report_id` is `val_` followed by the first 24 hex characters of the
  same digest, so identical findings/configuration produce the same identity
  regardless of timestamp.
- `from_document` rejects unknown/missing fields, wrong types/versions,
  tampered summaries/hashes/status and non-canonical rule IDs; `verify()`
  recomputes the identity and status. Reloading a report therefore cannot turn
  `invalid`/`inconclusive` into success.
- `created_at` is optional metadata, stored as supplied, and excluded from the
  hashed payload. The report links to its artifact via `artifact_hash`; it never
  embeds the 256×256 cell payload.
- `to_document()`/`canonical_json()` provide the machine-readable form;
  `human_summary()`/`render_human_summary()` provide a deterministic
  human-readable explanation with status, summary, rules, bounded coordinates,
  spans, evidence and suggested actions.
- Finding coordinates and findings per rule are bounded as described in §1;
  full counts and `decision_bound` evidence are preserved for reproducibility.
- Draft-scope reports use the same schema and hash contract with
  `scope = "draft"`, `artifact_hash = draft.artifact_hash()`, and
  `rule_set_hash = DEFAULT_DRAFT_REGISTRY.rule_set_hash()` (the nine draft/loom
  rules). Simulation-scope reports use `scope = "simulation"`,
  `artifact_hash = simulation_hash`, and
  `rule_set_hash = DEFAULT_SIMULATION_REGISTRY.rule_set_hash()` (the three
  simulation rules). `DEFAULT_REGISTRY.rule_set_hash()` remains pattern-only and
  unchanged from P3 so existing golden validation report hashes still match.

## 11. Correction engine (deferred by D-15)

Not implemented in R1: there is no correction module, API, UI placeholder or
route (D-15/Q-18). If re-opened after R1 core gates:

- Separate module; never mutates the original artifact.
- Generates candidates by bounded transformations/parameter changes.
- Re-runs the full validator; only hard-constraint-satisfying candidates are
  ranked.
- Preserves declared invariants (repeat, symmetry, yarns) unless the user permits
  relaxation.
- Shows which properties changed; every accepted correction is recompiled and
  revalidated.
- Search has explicit iteration/time bounds and a documented objective for soft
  preferences.
- Hard constraints are never silently relaxed.

Not part of A1–A8 acceptance. The project owner waived the §19.1 inclusion for
R1 on 2026-12-15 (D-15/Q-18); no correction UI or API is required.

## 12. Test obligations

Detailed strategy is in `testing.md`. Minimum for this document:

- Golden matrices and drafts for every frozen structure.
- Float cases at `K`, `K+1`, linear/cyclic, both directions, boundary-crossing.
- Symmetry pass/fail for each mode, odd/even dimensions.
- Repeat tiling and smaller-fundamental detection.
- Draft reconstruction equality; shaft/treadle shortage diagnostics.
- Deterministic draft hash for identical inputs.
- Performance: validation 256×256 ≤ 2 s; draft ≤ 5 s under configured bounds.

P3 evidence (complete locally; textile claims remain provisional pending domain
review):

- `tests/validation/`: rule unit tests, framework/registry/report tests,
  conflict classes, contracts, Hypothesis properties and 256×256 performance.
- `tests/golden/validations.json`: 15 positive/negative/inconclusive golden
  reports with expected status, summary, findings, hashes and
  `domain-review-pending` provenance.
- Measured performance and environment: [`p3-validation-engine.md`](p3-validation-engine.md)
  (warmed median ≈ 0.63 s, p95 ≈ 0.64 s for the 256×256 worst case; bounded
  report payload).

P4 draft evidence (complete locally; textile claims remain provisional; DR-01..DR-10
domain review Deferred (future scope) per D-22, not a current-phase blocker):

- `tests/drafts/`: profile/selection tests, grouping/lift-plan/treadle unit
  tests, artifact/hash/roundtrip/tamper tests, generation and capability
  failures, draft validation rule tests (including malformed contexts and
  bounded reconstruction evidence), CLI tests, Hypothesis property tests and
  256×256 performance (NFR-PERF-04 ≤ 5 s).
- `tests/golden/p4-drafts.json`: plain, 2/2 twill, basket, 5-end satin and 8×8
  twill expansion drafts with expected topology, counts, `draft_id`/`draft_hash`
  and verification report hashes, plus the 2-shaft twill capability failure;
  `tests/drafts/test_draft_golden.py` rebuilds and verifies them. Provenance is
  `domain-review-pending`, `provisional: true`.
- Measured performance and environment: [`p4-draft-generation.md`](p4-draft-generation.md)
  (warmed median ≈ 0.19 s, p95 ≈ 0.19 s for 256×256 twill; report payload
  1,010 bytes; draft canonical JSON 157,947 bytes).

P5 simulation evidence (complete locally; textile claims remain provisional;
DR-01..DR-10 domain review Deferred (future scope) per D-22, not a current-phase
blocker):

- `tests/simulator/`: state/event/snapshot/options models, phase state machine
  and fault/no-partial-commit tests, commands/pause/resume/reset/fast-forward/
  concurrency, deterministic replay/snapshot+suffix/reconnect, `VAL-SIM-001..003`
  rule tests, CLI, vertical-slice integration and 100-pick performance.
- `tests/golden/p5-simulations.json`: full plain and 2/2 twill traces plus a
  fault-after-beat-up trace with expected events, final state, matrices/hashes,
  simulation hashes and verification report hashes; provenance
  `domain-review-pending`, `provisional: true`.
- Measured performance and environment: [`p5-simulator.md`](p5-simulator.md)
  (100 picks step mode median ~0.067 s; accelerated `fast_forward(100)` median
  ~0.066 s; 605/606 ordered events; bounded payloads).
