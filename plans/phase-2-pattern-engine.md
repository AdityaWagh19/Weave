# Phase 2 — Pattern Generation Engine

## 1. Objective

Implement deterministic pattern generators and transformations for the frozen R1
structure registry, producing immutable `PatternArtifact`s with repeat/fundamental
metadata, parameter echo, provenance and reproducibility hashes.

Why: the pattern engine turns the compiled design intent into the interlacement
matrix. It must be structurally precise, explainable and independent of loom
commands and validation claims.

## 2. Prerequisites

- P1 complete: stable `WeaveIR`, parameter contracts and canonical hashing.
- P0 domain contract: D-11 R1 structure list and exact definitions are confirmed;
  domain-review evidence is tracked separately.
- D-01 matrix convention and D-03 repeat semantics confirmed.
- Generator registry/interface and error codes from P0/P1.
- Golden reference matrices reviewed or marked provisional.

## 3. Implementation tasks

### T2.1 — Implement the generator registry and common artifact

**Modules:** `packages/patterns`.

1. Implement the `PatternGenerator` interface: `supports`, `validate_parameters`,
   `generate`, `describe`. Pass both the declared repeat and optional generated
   dimensions; the generator must not infer its structural parameters from the
   requested dimensions.
2. Implement a registry keyed by family/variant; unknown names produce a semantic/
   pattern error.
3. Define the immutable `PatternArtifact`:
   - `pattern_id`, `ir_hash`, rows/columns, encoding;
   - matrix (canonical form), declared repeat, generated dimensions, fundamental
     repeat;
   - parameter echo, generator version;
   - ordered transformation history, warnings, artifact hash.
4. Implement deterministic ID/hash generation per D-10.
5. Ensure generators never mark output valid and never issue loom commands
   (SRS §8.5).

**Exit:** a test generator produces a valid artifact shape; registry lookup/
unknown-name tests pass.

### T2.2 — Implement plain weave

1. `M[j,i] = 1 iff (i+j) mod 2 == 0`; declared repeat ≥ 2×2; generated
   dimensions must be exact multiples of the declared repeat.
2. Return 2×2 reference, expansion behavior and metadata.
3. Golden test 2×2 and 4×4; orientation/inversion test (topology unchanged by
   display transforms).
4. Plain derivatives are not registry entries in v1; do not silently treat
   basket or rib as plain.

### T2.3 — Implement basket/rib per frozen D-11

1. Basket: use the block plain-weave formula from `domain-model.md` §4.4 with the
   block size fixed at 2×2; reject other block sizes as unsupported variants.
2. Rib is deferred by D-11: keep the registry entry absent and return a clear
   unsupported-variant diagnostic. Do not invent a definition.
3. Golden 2/2 basket 4×4; repeat compatibility/negative block tests.
4. Record float expectations and domain provenance.

### T2.4 — Implement twill variants

1. Implement the frozen twill formula/parameters: structural repeat `n`, step `s`,
   warp-over run `k`, weft-over run (or balance convention), direction. The
   structural `n` comes from the frozen twill definition, **not** from the
   requested generated dimensions.
2. Validate `k`/`n`/`s` and that generated dimensions are exact multiples of the
   declared repeat; document `gcd(n,s)` effects and fundamental periods.
3. Golden: 2/1 (3×3), 2/2 (4×4), 3/1 (4×4), plus an 8×8 generated region with a
   4×4 declared repeat that reports a 4×4 fundamental (D-03).
4. Explicitly reject/mark the SRS `8x8, step 2, balance 2/2` example as
   non-standard unless the domain owner defines it as a skipped variant (Q-04).
5. Test direction reversal (metamorphic) and repeat compatibility.

### T2.5 — Implement satin/sateen variants

1. Implement the frozen face/move/float construction from `domain-model.md` §4.6
   with a structural repeat `n` independent of the requested dimensions.
2. Validate `n`, `s` (coprime), face and bounded variant list; generated
   dimensions must be exact multiples of the declared repeat.
3. Golden: 5-end move 2 warp-faced; complement for sateen; 8-end move 3.
4. Check float metadata (long floats expected); ensure validation constraints can
   represent them.
5. Domain review required before claiming textile correctness.

### T2.6 — Implement transformations and derived structures

**Modules:** `packages/patterns/transforms`.

1. Implement the frozen R1 subset: tile, mirror (named axes), rotate, reverse,
   offset. Block composition is deferred to v1.1.
2. Each operation:
   - operates on matrix + axis/yarn metadata, not just raw array;
   - records ordered provenance/parameters;
   - validates repeat/dimension/sequence compatibility;
   - returns diagnostics rather than clipping/resizing.
3. Implement diamond/herringbone as documented compositions over a base twill.
   Do not accept a name without the construction; golden-test seams.
4. Test mirror-twice/rotate-four/tile properties; seam/float boundary tests.
5. Ensure colour/yarn sequences are transformed consistently when axes swap or
   reverse.

### T2.7 — Add structure metadata and metrics

1. `describe(artifact)` returns family/variant/parameters, repeat/fundamental,
   resource hints (distinct column signatures, distinct lift sets, estimated
   shafts/treadles), warnings/limitations.
2. Compute matrix/float summary metrics needed by validation/tests without
   claiming validity.
3. Include convention notes (axis/direction/face) and domain review status.
4. Ensure metrics are deterministic and documented (no hidden smoothing).

### T2.8 — Golden/property/performance tests

1. Golden matrices/repeats/metrics for every frozen structure.
2. Property: dimensions, tiling, mirror twice, rotate four, repeat/fundamental
   detection, no mutation of inputs.
3. Negative: unknown family/variant/parameter, invalid repeat, non-coprime
   satin move, incompatible transform, oversized matrix.
4. Performance: ≤ 64×64 repeat ≤ 1 s (NFR-PERF-02).
5. Update `domain-model.md`/`progress.md` with any frozen definitions/deviations.

## 4. Technical references

- SRS §4, §7.5–7.6, §8, §17.2–17.4, §18.1 A3, Appendix C.
- `../docs/requirements.md` FR-PAT-001..005, DR-PAT-001..005, NFR-PERF-02.
- `../docs/decisions.md` D-01, D-03, D-11, Q-02, Q-04.
- `../docs/domain-model.md` §1–5, §10–12.
- `../docs/language-and-ir.md` §10 (IR parameter echo).
- `../docs/testing.md` §3–5, §9.
- `../docs/architecture.md` §4 (interfaces).

## 5. Deliverables

- Generator registry + immutable `PatternArtifact`.
- Plain, basket (and rib if defined), twill and satin/sateen generators.
- Transformation module with provenance and derived diamond/herringbone.
- Golden corpus for every frozen R1 structure, with provenance/review labels.
- Metrics/resource hints for draft planning.
- Reproducibility hash and version metadata.
- Updated docs/progress with frozen definitions and known limitations.

## 6. Dependencies and parallelism

- T2.2/T2.4 can start once the IR structure schema is stable; T2.3/T2.5 depend on
  D-11.
- T2.6 depends on base generators; derived structures depend on twill.
- T2.7 can run alongside generators; T2.8 continuously.
- P3 validation depends on artifacts/metrics; P4 draft can start once matrices are
  stable (signature grouping); P6 vocabulary must match the registry.

## 7. Testing and validation

- Golden matrices/repeats/fundamental periods match reviewed references or carry
  an explicit domain-review-pending marker.
- Property tests for tiling/mirror/rotate/transformation composition.
- Negative parameter/repeat/transform tests return structured diagnostics and no
  artifact.
- Reproducibility: same IR/version/params → identical canonical artifact/hash.
- Performance target met on the reference environment.
- Domain reviewer signs off structure definitions or records the remaining
  evidence issues.

## 8. Completion criteria

- Every R1-mandated structure in D-11 has a generator, parameter schema, golden
  matrix and provenance note.
- Unsupported structure/variant/parameter produces a clear error, never a guess.
- Transformations preserve metadata and provenance; derived structures are
  documented and golden-tested.
- Pattern artifacts are immutable, versioned and hash-stable.
- P3/P4 can consume artifacts without reinterpreting structure names.
- Performance target met; `progress.md` updated.

## 9. Challenges and mitigation

| Challenge | Risk | Mitigation |
|---|---|---|
| Textile definitions unverified | High | Formulas are frozen by D-11; require domain-review evidence before claiming certified correctness. |
| SRS twill example inconsistent | High | Use the corrected standard examples (Q-04); document the illustrative example. |
| Rib definition missing | Medium | Omit/unsupported until defined; do not invent; keep basket as bounded required variant. |
| Satin face/move confusion | High | Freeze face/binding convention with reference matrices; domain review. |
| Transformation metadata bugs | High | Transform matrix + axis/yarn metadata together; property tests; explicit provenance. |
| Diamond/herringbone ambiguity | High | Define construction/seams; golden-test; defer if unresolved rather than fake. |
| Scope creep (more structures) | High | Registry bounded by D-11; new structures require golden/review. |
| Performance at large repeats | Low/medium | Vectorize/bit-pack; 64×64 target is modest; test worst-case bounds. |
