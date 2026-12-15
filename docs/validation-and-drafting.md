# WEAVE — Validation and Draft Generation

Status: R1 design for SRS §9 and §10. Float definitions follow D-02; repeat
semantics D-03; draft/treadle model D-05. The decisions are confirmed;
textile-specific expected values remain subject to domain-review evidence.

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

## 2. Validation rule catalog

IDs are stable for implementation/testing. Rule parameters are
stored in the report.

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
| `VAL-LOOM-001` | Capability | draft | Shaft count ≤ profile shaft count | error |
| `VAL-LOOM-002` | Capability | draft | Treadle count ≤ profile treadle count (if used) | error |
| `VAL-LOOM-003` | Capability | draft | Profile supports required mechanism/operations | error |
| `VAL-LOOM-004` | Capability | draft | Heddle/reed/max-pick limits (if configured) | error |
| `VAL-SIM-001` | Simulation | simulation | Legal phase transitions only | error |
| `VAL-SIM-002` | Simulation | simulation | Pick count/sequence consistent | error |
| `VAL-SIM-003` | Simulation | simulation | Final matrix equals draft-expected matrix | error |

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

## 4. Float validation

### 4.1 Definitions

Use D-02 and `domain-model.md` §6:

- Warp: run of `1`s in a column.
- Weft: run of `0`s in a row.
- Length counted in crossings.
- `L > K` violates; `L == K` is legal.
- Report first violating coordinate and full span.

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

| Mode | Operation | Comparison |
|---|---|---|
| `mirror_warp` | Reverse row order (pick axis) | `M[j,i] == M[P-1-j,i]` |
| `mirror_weft` | Reverse column order (end axis) | `M[j,i] == M[j,E-1-i]` |
| `rotate_180` | Reverse both axes | `M[j,i] == M[P-1-j,E-1-i]` |
| combination | Compose named reflections/rotation | Each named transform must hold |

For asymmetric dimensions, a reflection about the matrix centre still uses the
full reversed index; there is no dropped centre row/column. A mode that is not
mathematically compatible with the dimensions must be reported as a conflict, not
silently skipped.

Findings include the first mismatch coordinate(s) and a bounded list/count of all
mismatches (avoid enormous payloads). The report states the exact transform used,
so "symmetry" is never a generic claim.

## 6. Constraint conflict detection

R1 detects documented conflict classes deterministically; it does not claim a
general SAT solver.

Known classes:

- `max_float_*` below the minimum float inherent in the selected structure/repeat
  (e.g., a 2/2 twill has minimum warp/weft runs of 2 in the standard form).
- Symmetry mode incompatible with the generated or required structure.
- Declared repeat not a valid tiling/multiple of the fundamental.
- Shaft/treadle cap below the known minimum for the pattern.
- Contradictory constraints (e.g., two different maxima for the same direction).
- Yarn/colour sequence length incompatible with the repeat/expansion.

Behavior:

- Proven conflict → `invalid` with implicated constraint IDs and an explanation.
- Not decidable within bounds → `inconclusive` with the search bound recorded;
  never report "conflict-free" as a proven result.
- Optional bounded search may attempt to find a satisfying pattern; it is not
  required for R1 unless FR-COR is implemented.

## 7. Draft/loom validation

### 7.1 Reference checks

- Every threading shaft ID exists in the profile.
- Every lift-plan/tie-up shaft ID exists.
- Every treadle ID exists and maps to a non-empty/valid shaft set as defined.
- Every end has exactly one threading entry; no missing/duplicate ends.
- Every pick has one lift set and (if treadle mode) one treadle activation.
- The draft's dimensions match the pattern's picks/ends.

### 7.2 Reconstruction

```text
R[j,i] = 1 if threading[i] ∈ lift_plan[j] else 0
```

Compare `R` with the source matrix cell-by-cell. Any mismatch blocks simulation
(SRS §10.6). The report includes the first mismatching coordinates and counts;
do not rely on a visual check.

If treadle realization is used, first derive `lift_plan[j] = tie_up[treadle[j]]`,
then reconstruct. A tie-up/treadling that cannot reproduce the lift plan is a
capability/draft error.

### 7.3 Capability

- Required shafts vs profile shafts.
- Required treadles vs profile treadles.
- Heddle capacity per shaft (if configured).
- Reed width / max picks (if configured).
- Supported operations/mechanism (direct lift plan vs treadle tie-up).
- A failure reports the minimum known requirement or "unknown within search
  bound" (SRS §10.4), never a fabricated draft.

## 8. Draft generation (D-05)

### 8.1 Inputs/outputs

Inputs: `PatternArtifact` (matrix, repeat, encoding), `LoomProfile`, options
(require treadle realization, heddle capacity, deterministic ordering).

Output: immutable `DraftArtifact`:

```text
DraftArtifact {
  draft_id, pattern_hash, loom_profile_ref,
  shaft_count, treadle_count,
  threading: [shaft_id per end],
  lift_plan: [[shaft_id] per pick],
  tie_up: optional {treadle_id: [shaft_id]},
  treadling: optional [treadle_id per pick],
  reed: optional metadata,
  provenance: {compiler_version, algorithm, groups, warnings},
  draft_hash
}
```

### 8.2 Shaft grouping algorithm

```text
for each end i:
    signature[i] = bit-packed column M[:,i]
groups = group_by(signature)                 # preserve deterministic order
shafts = assign_ids(groups)                  # first occurrence or sorted signature
for each end: threading[i] = shaft(signature[i])
for each pick j:
    lift_plan[j] = { shaft(g) : signature(g)[j] == 1 }
```

Determinism: choose one canonical group ordering (e.g., first occurrence by end
index) and document it. Hash the result; the same input/profile/version must give
the same draft.

Heddle capacity: if a group has more ends than `heddle_capacity_per_shaft`, split
it into multiple identical-signature shafts. This increases shaft count but not
the lift pattern; recompute capability. If capacity is not configured, do not
enforce it.

### 8.3 Treadle realization

```text
distinct_lift_sets = unique(lift_plan, canonical set comparison)
for each distinct set: create treadle with tie_up = set
treadling[j] = treadle_id(lift_plan[j])
```

R1 assumes one treadle activation per pick. Required treadles = number of distinct
lift sets. If this exceeds the profile, return a capability error with the count.
Do not merge distinct lift sets, drop shafts, or silently switch to direct-only if
the profile requires treadles.

Direct lift plan is always the canonical execution form; treadle data is an
additional realization when supported/requested (SRS §10.5).

### 8.4 Why no constraint solver is needed (under R1 assumptions)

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

Signatures: `1001`, `1100`, `0110`, `0011` → 4 shafts, threading `[S0,S1,S2,S3]`.

Lift plan: `{S0,S1}`, `{S1,S2}`, `{S2,S3}`, `{S3,S0}`. Distinct sets = 4 →
4 treadles if the profile allows; otherwise direct lift plan only. Reconstruction
equals the source. An 8×8 generated region (4×4 declared repeat) uses the same
shafts/treadles and reports
a 4×4 fundamental repeat.

A 2-shaft profile fails with "4 distinct column signatures required"; it must not
emit a lossy draft.

## 10. Validation report schema

Follow SRS §9.8, with R1 additions:

```text
ValidationReport {
  report_id, artifact_hash, scope: "pattern"|"draft"|"simulation",
  status: "valid"|"invalid"|"inconclusive",
  summary: {errors, warnings, info},
  findings: [{
    rule_id, severity: "error"|"warning"|"info",
    message, expected?, actual?,
    coordinates?: [{pick_index, warp_end_index}],
    span?: {start, end},          # run/sequence span
    boundary_crossing?: boolean,  # cyclic float findings
    evidence?: object,
    suggested_action?: string
  }],
  validator_version, rule_set_version, created_at
}
```

`created_at` is metadata, not part of the artifact hash. Findings are deterministic
ordered (rule ID, then coordinate) for stable tests.

## 11. Correction engine (deferred by D-15)

If implemented after R1 core gates:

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
