# Phase 3 — Validation Engine

## 1. Objective

Build a deterministic, explainable validation pipeline for interlacement patterns
and design constraints, including matrix/repeat checks, directional float
validation with cyclic boundaries, symmetry modes, known constraint conflicts and
structured reports.

Why: validation is the product's authority claim. It must produce reproducible
evidence with coordinates, distinguish valid/invalid/inconclusive, and never let a
structurally invalid pattern reach drafting or simulation.

## 2. Prerequisites

- P1 IR and P2 `PatternArtifact` contracts stable.
- D-02 float semantics and D-03 repeat semantics confirmed/bounded; D-11
  structure definitions available for expected minima.
- P0 validation report/error/rule contracts.
- Golden positive/negative cases from P0, expanded in P2.

## 3. Implementation tasks

### T3.1 — Implement the rule framework

**Modules:** `packages/validation`.

1. Define a `ValidationRule` interface with stable `rule_id`, category, scope,
   severity, parameters and `evaluate(context) -> findings`.
2. Implement a registry and explicit rule-set selection by scope:
   `pattern`, `draft`, `simulation` (draft/simulation rules can be stubs until
   P4/P5, but the framework must support them).
3. Implement deterministic execution order (rule ID) and finding ordering.
4. Implement status aggregation: invalid on error; inconclusive on undecided;
   valid otherwise; warnings/info do not invalidate.
5. Enforce that a validator failure yields an error/inconclusive report, never a
   success.
6. Make rules independently unit-testable (no shared mutable state).

**Exit:** synthetic rules/findings demonstrate status/ordering; registry selection
tests pass.

### T3.2 — Implement matrix and repeat validation

**Rules:** `VAL-MAT-001..003`, `VAL-REP-001..003`.

1. Check dimensions positive/within bounds and equal to the actual matrix shape.
2. Check values exactly `0`/`1`; reject null/NaN/inf/other.
3. Check encoding/orientation metadata present/supported.
4. Verify exact tiling of declared repeat; no partial-repeat mode in R1.
5. Detect smaller fundamental period when enabled; report info/warning, not error
   (D-03).
6. Report first mismatch/coordinate and bounded counts, not just a boolean.

### T3.3 — Implement float validation

**Rules:** `VAL-FLT-001..003`.

1. Implement directional scans/DFA for warp runs of `1` and weft runs of `0` per
   D-02.
2. Parameterize by `max_float_warp`/`max_float_weft`; `L == K` legal, `L > K`
   invalid.
3. Report first violating coordinate, full span, direction, length, expected max.
4. Implement linear and cyclic modes; cyclic runs wrap at the repeat boundary and
   are capped at the cycle length.
5. Run both modes where configured (`both` recommended); label scope/mode in
   findings.
6. Handle expanded matrices consistently: internal repeat seams vs outer edges.
7. Add boundary tests: K/K+1, uniform row/column, wrap-around, different limits.

### T3.4 — Implement symmetry validation

**Rules:** `VAL-SYM-001..004`.

1. Implement explicit modes: `mirror_warp` (reverse rows), `mirror_weft` (reverse
   columns), `rotate_180`, named combinations. Do not use a bare boolean.
2. Compare against the transformed matrix; report first mismatches and a bounded
   count/list.
3. Handle odd/even dimensions; reject modes not compatible with dimensions as a
   conflict.
4. Record the exact transform in the report so "symmetry" is unambiguous.

### T3.5 — Implement repeat/periodicity and constraint conflicts

**Rules:** `VAL-REP-*`, `VAL-CON-001`.

1. Implement known conflict classes from `validation-and-drafting.md` §6:
   float minimum vs constraint, symmetry incompatibility, repeat tiling, known
   shaft/treadle minima (when available), contradictory maxima, yarn/colour
   sequence mismatch.
2. Proven conflict → invalid with implicated constraints; undecidable within bounds
   → inconclusive with bound/evidence.
3. Do not implement a general SAT solver or claim conflict-free when undecided.
4. Optional bounded search is deferred unless Q-18/D-15 places FR-COR in R1.

### T3.6 — Implement the validation report

**Modules:** `packages/validation/reports`.

1. Implement the SRS §9.8 schema plus scope/rule-set/boundary/span fields.
2. Hash/link the report to the validated artifact; include validator/rule-set
   versions.
3. Keep `created_at` out of the hashed payload.
4. Ensure findings are deterministic and bounded (avoid 65k-coordinate payloads;
   include counts and a capped sample plus full artifact evidence if needed).
5. Provide machine-readable and human-readable summary.

### T3.7 — Add draft/loom rule interfaces (stubs for P4)

1. Define rule IDs/contracts for draft references, reconstruction, capability
   (`VAL-DRF-*`, `VAL-LOOM-*`).
2. Implement what is available in P3 (e.g., metadata checks) and leave clear
   extension points for P4.
3. Do not duplicate draft logic in validation; consume the draft artifact.

### T3.8 — Optional correction engine (Should; Q-18/D-15)

**Gate:** Do not start unless Q-18 resolves that R1 includes correction or the
owner explicitly schedules it beyond the gates. If explicitly included:

1. Separate module; no mutation of original.
2. Bounded candidate transformations/parameter changes.
3. Re-run full validation; rank only hard-constraint-satisfying candidates.
4. Preserve declared invariants; show changed properties; recompile/revalidate
   accepted corrections; keep original for comparison.
5. Explicit iteration/time bounds and soft-constraint objective.

Do not let this block A1–A8. See D-15/Q-18. If §19.1 is interpreted as mandatory,
schedule a minimal bounded module before P9 acceptance instead of silently
dropping it.

### T3.9 — Testing, performance and documentation

1. Unit tests per rule, including status/ordering and report fields.
2. Golden positive/negative reports for plain/twill/satin/basket and derived
   structures.
3. Property: float K/K+1, cyclic wrap, tiling, symmetry vs direct transform.
4. Negative: invalid values/dimensions, incompatible symmetry, conflict classes,
   inconclusive behavior, oversized findings.
5. Performance: 256×256 validation ≤ 2 s (NFR-PERF-03).
6. Update `validation-and-drafting.md` with frozen rule IDs/semantics and
   `progress.md` with evidence.

## 4. Technical references

- SRS §9, §10.6, §15.2, §17.3–17.5, §18.1 A4, Appendix A.
- `../docs/requirements.md` FR-VAL-001..006, DR-VAL-001..005, FR-COR (Should),
  NFR-PERF-03, reliability.
- `../docs/decisions.md` D-02, D-03, D-11, D-15, Q-13, Q-18.
- `../docs/domain-model.md` §2, §6, §10.
- `../docs/validation-and-drafting.md` §1–7, §10–12.
- `../docs/testing.md` §3–6, §9.
- `../docs/workflows.md` §4 (pattern/validation flow).

## 5. Deliverables

- Validation rule framework/registry with stable IDs and scopes.
- Matrix/repeat/float/symmetry/conflict rules with coordinate evidence.
- Validation report schema/hash/versioning.
- Draft/loom rule interfaces ready for P4.
- Golden positive/negative report corpus, including cyclic float cases.
- Optional correction engine only if Q-18 resolves it into scope.
- Updated docs/progress.

## 6. Dependencies and parallelism

- T3.1/T3.2/T3.6 can start immediately after P2 artifacts exist.
- T3.3 depends on D-02; T3.5 on D-03/D-11; T3.4 on the frozen symmetry names.
- T3.7 contracts can be written before P4; implementations land in P4.
- P4 can start once draft-relevant rules/contracts are stable; P5 uses simulation
  rule IDs; P7 renders findings from reports.

## 7. Testing and validation

- Positive: legal plain/twill/satin/basket cases → valid, no error findings.
- Negative: float at K+1 (warp/weft), cyclic wrap violation, tiling mismatch,
  symmetry mismatch, known conflicts → invalid with correct coordinates.
- Inconclusive: undecidable constraint/search bound → status `inconclusive`, not
  valid.
- Reports: hash stable, findings ordered, coordinates/spans correct, bounded size.
- Performance: 256×256 ≤ 2 s.
- Property tests as in `testing.md` §4.

## 8. Completion criteria

- Rule framework/registry/scopes/statuses implemented and tested.
- Float validation handles both directions and cyclic boundaries exactly; K/K+1
  tests pass.
- Symmetry uses explicit modes and reports mismatch coordinates.
- Known conflicts detected; undecidable cases are inconclusive.
- Validation reports immutable/hash-linked/versioned; no invalid report is treated
  as success.
- Draft/loom rule interfaces are ready; P4 can implement without reworking the
  framework.
- Performance target met; `progress.md` updated.

## 9. Challenges and mitigation

| Challenge | Risk | Mitigation |
|---|---|---|
| Float boundary semantics disagreement | High | Freeze D-02 with golden cases; separate linear/cyclic scopes; domain review. |
| Expanded vs fundamental validation ambiguity | High | Explicit modes and report scope; Q-13 decision; test both. |
| Findings payload explosion | Medium | Counts + capped sample; artifact reference for full evidence. |
| Conflict detection overreach | High | Only documented classes; otherwise inconclusive; no false proof. |
| Symmetry naming confusion | Medium | Axis-explicit modes; record transform; odd/even tests. |
| Rule coupling | Medium | Independent rules/context; no shared mutable state; deterministic ordering. |
| Correction scope creep | High | Do not start before Q-18; if in scope, keep it a separate bounded module and do not block A4. |
| Performance on large matrices | Low/medium | Vectorized/bit-packed scans; benchmark 256×256; bounded findings. |
