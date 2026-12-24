# P2 — Pattern generation engine evidence

Status: **Done** (implementation and tests complete; textile formulas remain
provisional and DR-01..DR-10 domain review is Deferred (future scope) per D-22
(owner, 2026-12-24), not a current-phase blocker). This page records
the P2 generator/transform contract, artifact/hash rules, golden evidence and
measured performance. The normative textile model is
[`domain-model.md`](domain-model.md); the language/IR contract is
[`language-and-ir.md`](language-and-ir.md). Implementation lives in
`packages/patterns` and tests in `tests/patterns`.

Last updated: 2026-12-18.

## 1. What is implemented

| Task | Deliverable | Location |
|---|---|---|
| T2.1 | `PatternGenerator` interface, family/variant registry, immutable `PatternArtifact`, deterministic IDs/hashes | `packages/patterns/src/weave_patterns/generators.py`, `registry.py`, `artifact.py` |
| T2.2 | Plain generator, reference matrix, exact expansion, repeat/parameter rejection | `generators.py`, `tests/patterns/test_generators.py` |
| T2.3 | Fixed 2/2 basket generator; rib deliberately absent | `generators.py`, registry tests |
| T2.4 | Twill 2/2, 2/1, 3/1 with direction, whole-multiple repeats and 8×8-region evidence | `generators.py`, golden tests |
| T2.5 | 5-end move-2 and 8-end move-3 satin/sateen, warp/weft face and complement | `generators.py`, golden tests |
| T2.6 | Ordered `tile`, `mirror`, `rotate`, `reverse`, `offset`; diamond/herringbone compositions; yarn metadata mapping | `packages/patterns/src/weave_patterns/transforms.py`, `generators.py`, `tests/patterns/test_transforms.py` |
| T2.7 | Deterministic `describe()` metrics, resource hints, convention notes and review status | `packages/patterns/src/weave_patterns/metrics.py`, `types.py` |
| T2.8 | Golden/property/negative/performance tests; frozen definitions recorded here and in `domain-model.md` | `tests/patterns/`, `tests/golden/structures.json` |

Generators produce immutable, **unvalidated** artifacts. They never issue loom
commands or claim textile validity; P3 owns validation.

## 2. Frozen generator definitions

The R1 registry is bounded by D-11. Unknown family/variant names and unsupported
parameters produce `PATTERN_UNKNOWN_FAMILY`, `PATTERN_UNKNOWN_VARIANT` or
`PATTERN_INVALID_PARAMETER`; no name is guessed from the requested dimensions.

| Family | Variants | Formula / construction | Accepted declared repeat |
|---|---|---|---|
| `plain` | `plain` | `M[j,i] = 1` iff `(i+j) mod 2 == 0`; 2×2 block tiled exactly | Even warp and weft, ≥ 2×2 |
| `basket` | `2/2` | `M[j,i] = plain(floor(j/2), floor(i/2))`; fixed 2×2 block | Whole multiple of 4×4 |
| `twill` | `2/2`, `2/1`, `3/1` | `right`: `((i - s*j) mod n) < k`; `left`: `((i + s*j) mod n) < k`; structural `(n,k)` = `(4,2)`, `(3,2)`, `(4,3)`; `s = 1` | Whole multiple of `n×n` |
| `satin` | `5-end`, `8-end` | Warp face: `M[j,i] = 0` iff `(i - s*j) mod n == 0`, else 1; weft face is the complement; `(n,s)` = `(5,2)`, `(8,3)` | Exactly `n×n` |
| `diamond` | `2/2`, `2/1`, `3/1` | `[[T, mirror_cols(T)], [mirror_rows(T), mirror_rows(mirror_cols(T))]]`, `T` = base twill `n×n` block | Whole multiple of `2n×2n`; `block` must equal `n` |
| `herringbone` | `2/2`, `2/1`, `3/1` | `2b×n` block; column block `i//b`, local `i mod b`; even block uses `direction`, odd uses the opposite; `b` = `block`, default 4 | Whole multiple of `2b×n` |

Details and defaults:

- Twill `step` is fixed at `1`; `direction` defaults to `right`. The SRS
  `repeat: 8x8, step: 2` example is rejected, not reinterpreted. A larger
  declared repeat is accepted only as a whole multiple of the structural period
  and is tiled from that period.
- Satin accepts only the two named variants and their frozen moves. `face`
  defaults to `warp` at generation time; any other face/move/repeat combination
  is rejected. Long floats are intrinsic and reported by metrics.
- Diamond requires `base: twill`. Its optional DSL `block` field (D-11 calls it
  `block_width`) defaults to and must equal the base period `n`. The declared
  repeat must be a whole multiple of `2n×2n`.
- Herringbone requires `base: twill`; `block` is a positive integer `b` (default
  4). Even blocks start with the supplied `direction`; with the default `right`,
  odd blocks use `left`. The declared repeat must be a whole multiple of
  `2b×n`.
- Rib, broken twill, arbitrary satin moves, 1/3 and 3/3 twills and multi-layer
  structures are absent from the registry, per D-11. They are not silently
  treated as another family.
- Generated dimensions default to one declared repeat and must be whole
  multiples of it. The default repeat/dimension bound is 256×256.

The same repeat rules are enforced in `weave_dsl.semantics` (compile-time
diagnostics) and in the generators (defense in depth), so a request cannot pass
one layer and be silently resized by the other.

## 3. Transform semantics

Transforms operate on the matrix **and** axis metadata, append ordered
provenance, and return a new artifact. Repeated operations are legal because the
list is ordered; duplicate detection applies to named fields inside a
declaration, not operation list items.

| Operation | Value | Matrix effect | Metadata effect |
|---|---|---|---|
| `tile` | `{warp: W, weft: H}` or DSL `WxH`, factors ≥ 1 | Tile by `W` columns and `H` rows | Repeat and yarns unchanged; dimensions grow within limits |
| `mirror` | `vertical`, `horizontal`, `both`, `point` | Reverse columns (`vertical`), rows (`horizontal`), or both (`both`/`point`) | Affected sequence metadata follows the reversed axis index map; palette unchanged |
| `rotate` | `90`, `180`, `270` | Clockwise in matrix coordinates; 90/270 swap rows/columns | 90/270 swap declared-repeat axes and warp/weft yarn systems; density units convert; 180 reverses both yarn sequences |
| `reverse` | `warp`, `weft`, `both` | Reverse columns, rows, or both | Affected sequence metadata reversed; declared repeat unchanged |
| `offset` | `{warp: W, weft: H}` or bare integer; non-negative | Shift right by `W` ends and down by `H` picks with wrap-around | Sequence metadata follows the same index map; repeat/dimensions unchanged |

Rotation yarn mapping (clockwise in matrix coordinates):

- `90°`: new warp = reversed old weft; new weft = old warp.
- `180°`: new warp = reversed old warp; new weft = reversed old weft.
- `270°`: new warp = old weft; new weft = reversed old warp.

Whenever a yarn changes system, its density unit converts between
`ends_per_cm` and `picks_per_cm`; material, colours and palette keys are
preserved. The `colours` list is the available palette and does not move.
`colour_repeat` and `repeat_sequence` follow the index mapping: mirrored or
reversed axes reverse the sequence through the axis index map, and offsets
shift it after the generated-axis wrap, then index modulo the sequence length.
Non-empty sequences must compose with the declared repeat axis (one length
evenly divides the other) or artifact construction raises a contract error.

After every transform the engine calls `analyze_repeat` and requires exact
tiling of the declared repeat. Failure produces `PATTERN_INVALID_TRANSFORM`
(never clipping/resizing); dimension or transform-count overflow produces
`PATTERN_LIMIT_EXCEEDED`. The default limit is 16 transformations.

Block composition is deferred to v1.1 and is not registered. Unknown operations
and malformed values (`rotate: 45`, `mirror: diagonal`, negative offset, bad
pair keys) are rejected.

## 4. Artifact and identity contract

`PatternArtifact` is a frozen dataclass. Its canonical document keys are:

```text
artifact_type, schema_version, ir_hash, rows, columns, dimensions, encoding,
repeat, fundamental_repeat, matrix, generator, parameters, transformations,
yarn_systems, warnings, pattern_id, artifact_hash
```

- `encoding` is `warp_over=1`; rows are strings of `0`/`1` in column order.
- `dimensions` is `{warp: columns, weft: rows}`; `repeat` is the declared tile;
  `fundamental_repeat` is the computed smallest period and must divide the
  declared repeat.
- `generator` is `{family, variant, version}` (`version` is `1.0` in P2).
- `parameters` is the effective generator parameter echo, not the raw request:
  twill records `direction`, `step`, `warp_over`, `weft_over`; satin records
  `face`, `move`; diamond/herringbone also record `base` and `block`.
- `transformations` is the ordered `{operation, value}` history.
- `yarn_systems` is an object keyed `warp`/`weft` with material, colours,
  colour_repeat, repeat_sequence and density (`amount` positive integer + the
  system-appropriate unit).
- `warnings` is a string list; P2 generators currently emit none, while
  limitations and convention notes are exposed by `describe()`.
- `dimensions` is part of the identity document; this prevents a document from
  claiming a different generated size without changing its hash.

Hashing uses the shared canonical JSON/SHA-256 helpers:

```text
identity       = canonical document without pattern_id and artifact_hash
artifact_hash  = sha256(canonical_json(identity))
pattern_id     = "pat_" + artifact_hash[:24]
```

Hashes are lowercase 64-character hex digests without a `sha256:` prefix.
`PatternArtifact.from_document` accepts `declared_repeat` as a read alias for
`repeat` (never both), rejects unknown top-level/nested fields, validates
types, rows/columns/dimensions/encoding, recomputes `fundamental_repeat` and
the identity hash, and rejects tampering. `to_document()` and
`from_document()` round-trip exactly; `verify()` re-runs the artifact
invariants.

The artifact constructor also rejects duplicate yarn systems, non-composable
sequence metadata, invalid density, non-string warnings, unsupported
transformation names and inconsistent `pattern_id`/`fundamental_repeat` values.
Pattern data is deep-frozen (mappings become read-only); matrices are immutable
`weave_domain.Matrix` values.

## 5. Metrics and `describe()`

`describe(artifact)` returns a frozen `StructureMetadata` without asserting
validity. It records:

- family, variant, generator version and effective parameters;
- declared repeat, generated dimensions and fundamental repeat;
- `distinct_column_signatures` and `distinct_lift_sets`;
- `estimated_shafts = distinct column signatures` and
  `estimated_treadles = distinct lift sets` (R1 single-shaft-per-end model);
- `max_linear` and `max_cyclic` warp/weft float statistics from
  `weave_domain.floats.check_floats`;
- artifact warnings, generator limitations and convention notes;
- `domain_review_status = "domain-review-pending"`.

The metrics are deterministic and use the same matrix convention as validation
and drafting. They are resource hints for P4, not a capability or validity
claim.

## 6. Golden evidence

### 6.1 Frozen structure records

All 12 records in `tests/golden/structures.json` are generated by the engine and
checked for exact matrix, dimensions, declared/fundamental repeat and
`max_linear`/`max_cyclic` values:

`plain-2x2`, `plain-4x4-expansion`, `basket-2-2-4x4`, `twill-2-2-4x4`,
`twill-2-2-8x8-region`, `twill-2-1-3x3`, `twill-3-1-4x4`,
`satin-5-2-warp`, `sateen-5-2-weft`, `satin-8-3-warp`,
`diamond-8x8-from-twill`, `herringbone-8x4-from-twill`.

Every record carries `provisional: true` and
`review_status: "domain-review-pending"`. The matrices are frozen for
implementation and testing, not claimed as certified textile references.

### 6.2 Golden DSL → IR → artifact

`tests/patterns/test_dsl_integration.py` compiles each golden DSL fixture,
generates the artifact and checks the exact IR hash, `pattern_id`,
`artifact_hash`, matrix, repeats, parameter echo, transforms and yarn systems:

| Fixture | Family / variant | IR SHA-256 | `pattern_id` | Artifact SHA-256 |
|---|---|---|---|---|
| `plain-2x2.weave` | plain / plain | `bd73fd653a39f31684592ad73372b4b566349b10f8d85ed9c6b668c22df76033` | `pat_185e323dfb2e353670e30e3d` | `185e323dfb2e353670e30e3d0d3ca396fbf03761904bcfe8bf53ae5b64c56d81` |
| `twill-22.weave` | twill / 2/2 | `864fc71096ce55c5523a47f649dc61c566f6d318ee5d8fc421f945fb36fbdc98` | `pat_51058972f76564f65584d384` | `51058972f76564f65584d384ca79dce71ccfe7ec15a82a263c688da22930439c` |
| `satin-5.weave` | satin / 5-end | `171c62c24d12a1e8ee27be2f7a290d1137f47165c542709f0583a466318432e7` | `pat_05b4c192d02e59a3895e4e49` | `05b4c192d02e59a3895e4e49980f2106a136250ed2b9e635dc47a37bd93afa1b` |
| `diamond-8x8.weave` | diamond / 2/2 | `fc1e7ce590734fdf8f3a0ddc8d05f9343e5ac626eda08f298cdb6941f2a5c5e4` | `pat_e4a46b36120cbfd6aa38419e` | `e4a46b36120cbfd6aa38419e3bc3936c61e2dcb802e503c1e06f8ad107e39267` |
| `herringbone-8x4.weave` | herringbone / 2/2 | `a82673022e467a6d5c665f6a42dc03615efceeaa65ff419fca3122777d3d8736` | `pat_212603f707d52fc7fe80d5f1` | `212603f707d52fc7fe80d5f1ad2e1e7d5730c9647b58f887ba8eee6b9d010847` |

Observed metrics for those artifacts:

| Artifact | Dimensions | Distinct signatures | Distinct lift sets | Max linear/cyclic (warp, weft) |
|---|---|---|---|---|
| plain-2x2 | 2×2 | 2 | 2 | 1, 1 |
| twill-22 | 8×8 (4×4 repeat) | 4 | 4 | 2, 2 |
| satin-5 | 5×5 | 5 | 5 | 4, 1 |
| diamond-8x8 | 8×8 | 4 | 4 | 4, 4 |
| herringbone-8x4 | 8×4 | 4 | 4 | 2, 2 |

The twill fixture also verifies the 90° clockwise metadata mapping: the old weft
colour `#778899` and `22 picks_per_cm` become the new warp colour and
`22 ends_per_cm`, while the old warp colours and `24 ends_per_cm` become the new
weft metadata and `24 picks_per_cm`.

## 7. Test evidence

`tests/patterns/` contains 68 test functions (215 parametrized cases):

- `test_generators.py`: all golden structures, references/expansions/variants,
  direction and face behavior, parameter/repeat/limit rejection;
- `test_pattern_registry.py`: frozen family/variant set, inference, unknown
  names, duplicate registration, golden DSL determinism, limits, diagnostics;
- `test_transforms.py`: tile, all mirror/reverse axes, clockwise rotations and
  yarn swaps, rectangular repeat-axis swaps, offset wrap/sequence shift,
  ordered provenance, immutability and invalid/oversized transforms;
- `test_artifact.py`: exact document shape/hashes, deep freeze, validation of
  generator/step/yarn types, `create_artifact` consistency, sequence
  composability, round-trips and tampered-document rejection;
- `test_dsl_integration.py`: golden DSL end-to-end hashes, repeated transforms,
  derived/twill repeat validation and structured transform errors;
- `test_performance.py`: warmed 64×64 generator and end-to-end generation under
  one second.

Last full local run: **346 passed**; Ruff clean; strict mypy clean across the
four package source trees; docs validation passes.

## 8. Performance (NFR-PERF-02)

Measured on the reference workstation (Windows 11, Intel Core i5-11320H, CPU
execution, Python 3.12) with warmed generators, 64×64 generated region:

| Generator | Repeat | Min | Median | Max |
|---|---|---|---|---|
| plain | 64×64 | 7.1 ms | 7.5 ms | 7.6 ms |
| basket 2/2 | 64×64 | 7.8 ms | 7.9 ms | 8.6 ms |
| twill 2/2 | 64×64 | 7.7 ms | 7.8 ms | 9.5 ms |
| satin 8-end | 8×8 tiled to 64×64 | 8.1 ms | 8.3 ms | 9.2 ms |
| diamond 2/2 | 64×64 | 8.3 ms | 8.4 ms | 8.5 ms |
| herringbone 2/2 | 64×64 | 7.7 ms | 7.7 ms | 8.1 ms |
| golden twill IR + rotate + mirror | 4×4 repeat, 64×64 region | 31.6 ms | — | 34.5 ms |

Budget: **≤ 1 s** for a 64×64 repeat/region. The committed test asserts the
budget after warm-up; all measurements are far below it. Timings are indicative
for the reference machine, not a cross-platform guarantee.

## 9. Decisions, deviations and limitations

- **D-11 formulas are implemented as frozen.** Plain, basket, twill, satin,
  diamond and herringbone follow the decision table. Domain review of the
  textile claims (orientation, reference matrices, twill direction, satin
  face/binding, seams, float conventions) remain provisional; DR-01..DR-10
  review is Deferred (future scope) per D-22 and is not a current-phase blocker;
  see [`domain-review-checklist.md`](domain-review-checklist.md).
- **Twill repeat interpretation.** A declared repeat larger than structural `n`
  is accepted iff it is a whole multiple of `n×n`; the generated region is tiled
  from the `n×n` structural block. This follows D-03/domain-model §4.5 and Q-04.
- **Satin repeat is strict.** The declared repeat must be exactly `n×n`; a
  larger multiple is not accepted for the named variants. This is the frozen P2
  interpretation of the D-11 "repeat n" parameter.
- **Diamond `block`.** The DSL uses `block` for D-11's `block_width`; diamond's
  value must equal the base period (default period). Herringbone's value is the
  block width `b` (default 4). Renaming would require a grammar-version change.
- **Herringbone alternation.** "Even blocks right, odd blocks left" in D-11 is
  interpreted relative to the supplied base direction: the first block uses
  `direction` and the next block uses the opposite. The default is `right`.
- **Rib and unsupported structures.** No generator, no silent fallback and no
  guessed definition; unknown names fail with a structured pattern error.
- **No block composition.** It remains deferred to v1.1; the transform
  vocabulary is closed.
- **No pattern CLI yet.** P2 exposes the library API
  (`generate_pattern`, `resolve_generator`, `apply_transform(s)`,
  `PatternArtifact.from_document`). CLI/API surface belongs to later phases;
  the P1 compiler CLI is unchanged.
- **Generators do not validate.** `warnings` are empty in P2; `describe()`
  reports limitations, convention notes and `domain-review-pending`. P3 owns
  float/symmetry/constraint findings.
- **Sequence metadata.** The composability rule accepts either length dividing
  the other, matching the compiler. Offset shifts use the generated-axis wrap
  before sequence lookup so visible colours follow the shifted matrix.
- **Frontend and NL abstraction are out of scope here.** The NL-first abstraction was delivered in P6 (Done 2026-12-24; deterministic path authoritative; SLM/front-end diagnostic closed/not selected); P7 visualization (commit `8e8baeb`/`4aa04b9`), P8 integration (commit `9c11555`) and P9 hardening/acceptance are Done for the local release candidate `0.1.0` (`v0.1.0-rc1` after commit; PostgreSQL/Docker runtime not executed; D-14 local/trusted/no auth).

## 10. Minimal API examples

```python
from pathlib import Path

from weave_compiler import compile_file
from weave_patterns import (
    PatternArtifact,
    apply_transform,
    generate_pattern,
)

compiled = compile_file(Path("tests/golden/dsl/twill-22.weave"))
assert compiled.ok and compiled.ir is not None

artifact = generate_pattern(compiled.ir)
assert artifact.verify()
print(artifact.pattern_id, artifact.artifact_hash())

rotated = apply_transform(artifact, "rotate", 90)
assert rotated.matrix.columns == artifact.matrix.rows

restored = PatternArtifact.from_document(artifact.to_document())
assert restored == artifact
```

Errors are structured `PatternError` values carrying a `PATTERN_*` code,
expected/actual values and a diagnostic conversion; artifact contract failures
raise `PatternArtifactError`.
