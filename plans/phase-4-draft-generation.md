# Phase 4 — Draft Generation and Loom Mapping

## 1. Objective

Translate a validated interlacement matrix into a complete, executable dobby draft:
threading, lift plan, optional tie-up/treadling, reed metadata and loom-profile
provenance; then reconstruct the matrix from the draft and prove equality.

Why: a valid matrix is not automatically a valid loom draft (SRS §10.1). This
phase establishes realizability on a bounded shaft/treadle profile and creates the
exact input the simulator consumes.

## 2. Prerequisites

- P2 `PatternArtifact` stable; P3 pattern validation/report contract available.
- D-05 draft/treadle model confirmed/bounded; Q-01/Q-03/Q-09 answered or explicitly
  provisional.
- D-11 structures frozen, because expected shaft counts depend on the matrices.
- Loom profile schema (Appendix B.3 + proposed optional capacities) and validation
  rule interfaces from P3.
- Canonical draft artifact/hash rules from D-04/D-10.

## 3. Implementation tasks

### T4.1 — Implement the draft artifact and loom profiles

**Modules:** `packages/drafts`, `packages/domain`.

1. Implement `DraftArtifact`:
   - `draft_id`, `pattern_hash`, profile reference/version;
   - shaft/treadle counts;
   - threading (`end → shaft`), lift plan (`pick → shaft set`);
   - optional tie-up (`treadle → shaft set`) and treadling (`pick → treadle`);
   - optional reed metadata;
   - provenance (algorithm, group count/order, compiler version, warnings);
   - draft hash.
2. Implement versioned `LoomProfile` with required fields from SRS Appendix B.3 and
   optional heddle capacity/reed width/max picks only if enforced.
3. Seed bounded profiles (e.g., 4/8/16-shaft dobby with treadles) for tests/demo;
   document capacities. No hardware claims.
4. Implement explicit vs `auto` profile selection deterministically.

### T4.2 — Implement column-signature shaft grouping

**Modules:** `packages/drafts/threading`.

1. For each warp end, compute a canonical bit-packed column signature across all
   picks (rows=picks, columns=ends, `1=warp over`).
2. Group ends by identical signature; preserve deterministic order (e.g., first
   occurrence by end index).
3. Assign shaft IDs to groups deterministically; record group membership/provenance.
4. Compute `shaft_count_min = number of distinct signatures` (plus heddle-capacity
   splits).
5. If a configured heddle capacity is exceeded, split a group into multiple
   identical-signature shafts; recompute count; record why.
6. Detect/propagate capability shortage: if required shafts exceed profile, return
   the minimum known requirement and the signature counts; do not emit a lossy
   draft.
7. Test against the 2/2 twill example (4 distinct signatures → 4 shafts) and simple
   plain (2 shafts).

### T4.3 — Generate the lift plan

1. For each pick, `L[j] = { shaft(g) : signature(g)[j] == 1 }`.
2. Validate every shaft is in range and every pick has a legal (possibly empty?)
   lift set per the frozen model; empty lifts should be rejected/diagnosed unless a
   profile explicitly supports them.
3. Record pick provenance: source matrix row, shaft set, optional treadle.
4. Ensure deterministic ordering of shaft IDs in sets/serialization.

### T4.4 — Implement treadle realization

**Modules:** `packages/drafts/tie_up`, `treadling`.

1. Compute distinct lift sets (canonical set equality) and assign treadle IDs
   deterministically.
2. Build tie-up `U[t] = lift set`, treadling `treadle[j] = t`.
3. Enforce R1 one-treadle-per-pick model (D-05); multiple simultaneous treadles are
   out of scope unless Q-03 changes this.
4. If required treadles exceed profile, return a capability error with required vs
   available; do not merge distinct sets or drop shafts.
5. If the profile supports/requires direct lift plan instead, skip tie-up but keep
   the canonical lift plan; record which realization was produced.
6. Document the direct-lift vs treadle relationship (SRS §10.5).

### T4.5 — Verify reconstruction and capability

**Modules:** `packages/drafts`, `packages/validation`.

1. Reconstruct `R[j,i] = 1 iff threading[i] ∈ lift_plan[j]`.
2. Compare cell-by-cell with the source matrix; report first mismatches/counts.
3. If treadle realization exists, derive lift plan from tie-up/treadling first,
   then reconstruct.
4. Validate all shaft/treadle/end/pick references and profile limits.
5. Implement draft validation rules `VAL-DRF-*`/`VAL-LOOM-*` with P3's framework;
   any mismatch/capability error blocks simulation (SRS §10.6).
6. Include a machine-readable draft verification report.

### T4.6 — Reed/beat-up metadata (minimal)

1. Define only the metadata the simulator needs (pick progression/reed operation
   parameters); do not invent a physical reed model.
2. Validate units/bounds if present.
3. Document that R1 is not a physical beat-up/tension simulation.

### T4.7 — Determinism, hashing and versioning

1. Canonicalize draft JSON (sorted keys, deterministic set ordering, no volatile
   timestamps in hash).
2. Hash draft/pattern/profile/version fields; record parent hashes.
3. Same pattern/profile/options/version → identical draft/hash.
4. Version the draft algorithm; changing grouping/order is a versioned behavior
   change requiring golden updates.

### T4.8 — Integration surface and tests

1. Expose a core function/CLI: pattern + profile → draft + verification report.
2. Add golden drafts for plain, 2/2 twill, basket, satin; include a capability
   failure case.
3. Property tests: reconstruction equality for generated matrices that fit the
   profile; shaft count = distinct signatures (+ splits); treadle count = distinct
   lift sets.
4. Negative: missing/duplicate threading, invalid refs, shaft/treadle shortage,
   profile mismatch, malformed profile.
5. Performance: ≤ 5 s for supported patterns within configured bound
   (NFR-PERF-04).
6. Update `validation-and-drafting.md` §8–9 and `progress.md`.

## 4. Technical references

- SRS §10, §11.1, §18.1 A5, Appendix B.3, Appendix C.
- `../docs/requirements.md` FR-DRF-001..005, DR-DRF-001..005, NFR-PERF-04.
- `../docs/decisions.md` D-01, D-04, D-05, D-10, D-13, Q-01, Q-03, Q-09.
- `../docs/domain-model.md` §7–8.
- `../docs/validation-and-drafting.md` §7–9.
- `../docs/architecture.md` §4, §11.
- `../docs/testing.md` §3–6, §9.

## 5. Deliverables

- Immutable `DraftArtifact` + canonical hash/versioning.
- Versioned loom profiles with bounded capacities.
- Deterministic shaft grouping/lift plan/treadle realization.
- Reconstruction/capability verification integrated with validation.
- Golden draft corpus + capability failure example.
- Documented direct-lift vs treadle realization and R1 assumptions.
- Updated docs/progress.

## 6. Dependencies and parallelism

- T4.1/T4.2/T4.3 can start after P2 artifacts and D-05 are available; no need to
  wait for all P3 rules.
- T4.4 depends on T4.3 and the profile schema.
- T4.5 depends on P3's rule interface; coordinate rule IDs.
- T4.6/T4.7 run alongside; T4.8 continuously.
- P5 simulator depends on T4.1–T4.5; P7 3D can prototype with draft/state shapes;
  P8 persists drafts.

## 7. Testing and validation

- Golden: plain 2×2 → 2 shafts/2 treadles; 2/2 twill 4×4 → 4 shafts/4 treadles;
  basket/satin expected counts; reconstruction equality.
- Property: generated matrices that fit profile reconstruct exactly; count
  invariants hold; deterministic hash.
- Negative: shaft/treadle shortage diagnostics include required/available; missing
  threading/refs; profile mechanism unsupported; malformed profile.
- Capability: 2-shaft profile on 4-signature twill fails with 4 required, no draft.
- Performance: NFR-PERF-04.
- Determinism: repeat generation → identical bytes/hash.

## 8. Completion criteria

- Draft artifact/profile schemas versioned and documented.
- Threading/lift plan/tie-up/treadling generated for supported patterns/profile.
- Reconstruction equals source matrix for all golden cases.
- Capability failures are explicit and actionable; no lossy/silent draft.
- Direct-lift vs treadle distinction is represented and documented.
- Draft validation blocks simulation on mismatch.
- P5 can execute a validated draft without reinterpreting the matrix.
- Performance target met; `progress.md` updated.

## 9. Challenges and mitigation

| Challenge | Risk | Mitigation |
|---|---|---|
| "Valid draft" interpretation | High | Confirm Q-01: any executable draft vs conventional hand-weaving draft. R1 assumes executable/signature grouping. |
| Treadle model ambiguity | High | D-05 one-treadle-per-pick; capability error otherwise; defer multi-treadle. |
| Heddle/reed limits absent from SRS | Medium | Optional profile fields; enforce only when configured; document. |
| Conventional draft expectations | High | If required, add style/draw rules as a separate phase; do not silently claim conventional output. |
| Shaft-count mistakes | High | Property tests for distinct signatures/minimum; golden examples. |
| Tie-up/treadling capacity | Medium | Required = distinct lift sets; explicit diagnostic; no merging. |
| Deterministic set ordering | Medium | Canonical sort/order; hash test vectors. |
| Performance with many signatures | Low/medium | Bit-pack/hash columns; bound matrix sizes; benchmark. |
