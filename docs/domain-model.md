# WEAVE — Domain and Textile Model

Status: **Confirmed R1 technical model** (decisions approved 2026-12-15). The
SRS requires textile conventions to be verified against authoritative references
and domain review (SRS §1, §19.4). Structure formulas, float conventions and
draft mappings are frozen for implementation, but they remain provisional and
are not claimed as validated textile claims; DR-01..DR-10 domain review is
Deferred (future scope) per D-22 (owner, 2026-12-24) and is not a current-phase
blocker.

Read this document before implementing the DSL, generators, validator or draft
compiler. The model is not the authority for correctness; deterministic modules
are, and they must share exactly these conventions.

P2 implementation conventions (repeat compatibility, transform axis mapping and
the concrete artifact/hash contract) are recorded in
[`p2-pattern-engine.md`](p2-pattern-engine.md) and reflected in §2.2, §4 and §5
below. Structure formulas remain provisional textile claims until the domain
review in §11 is signed off.

## 1. Canonical conventions (D-01)

| Aspect | Convention |
|---|---|
| Matrix rows | Weft picks, index `j`, `0..P-1` |
| Matrix columns | Warp ends, index `i`, `0..E-1` |
| Cell value | `1` = warp end over weft pick; `0` = weft over warp end |
| Encoding string | `warp_over=1` |
| Origin | First pick, first end |
| Display | Renderer maps to screen; no core module infers orientation from layout |
| Repeat | Declared tile, plus fundamental period when computable |
| Expansion | Exact tiling of the repeat; never silently resized |

Reference plain weave 2×2:

```text
          i=0  i=1
j=0        1    0
j=1        0    1
```

Formula: `M[j,i] = 1` iff `(i + j) mod 2 == 0`.

All artifacts that carry a matrix must carry `rows`, `columns`, `encoding`,
`repeat_warp`, `repeat_weft` (the declared repeat unit) and, when known,
`fundamental_repeat` (the smallest period). A matrix without orientation metadata
is invalid.

## 2. Interlacement matrix

### 2.1 Definition

For height `P` (picks) and width `E` (ends):

```text
M ∈ {0,1}^(P×E)
M[j,i] = 1  ⇒ warp end i passes over weft pick j
M[j,i] = 0  ⇒ weft pick j passes over warp end i
```

The generated matrix may be larger than the declared repeat and larger than the
fundamental period. The declared repeat is the design's requested tile; the
fundamental repeat is the smallest period actually generated. An expansion is
valid only if the matrix is an exact tiling of the declared repeat:

```text
M[j,i] = R[j mod p, i mod e]
```

where `R` is the declared `p×e` repeat. The fundamental period must divide the
declared repeat. The implementation must not treat a render-time expansion as a
new design.

### 2.2 Canonical artifact form (D-04/D-10)

For R1 sizes (≤ 256×256), the canonical readable JSON form is the
`PatternArtifact.to_document()` shape. A complete golden example
(`tests/golden/dsl/plain-2x2.weave`):

```json
{
  "artifact_type": "pattern",
  "schema_version": "1.0",
  "ir_hash": "bd73fd653a39f31684592ad73372b4b566349b10f8d85ed9c6b668c22df76033",
  "rows": 2,
  "columns": 2,
  "dimensions": {"warp": 2, "weft": 2},
  "encoding": "warp_over=1",
  "repeat": {"warp": 2, "weft": 2},
  "fundamental_repeat": {"warp": 2, "weft": 2},
  "matrix": ["10", "01"],
  "generator": {"family": "plain", "variant": "plain", "version": "1.0"},
  "parameters": {},
  "transformations": [],
  "yarn_systems": {
    "warp": {
      "material": "cotton",
      "colours": ["blue", "white"],
      "colour_repeat": ["blue", "white"],
      "repeat_sequence": [],
      "density": {"amount": 24, "unit": "ends_per_cm"}
    },
    "weft": {
      "material": "cotton",
      "colours": ["white"],
      "colour_repeat": [],
      "repeat_sequence": [],
      "density": {"amount": 20, "unit": "picks_per_cm"}
    }
  },
  "warnings": [],
  "pattern_id": "pat_185e323dfb2e353670e30e3d",
  "artifact_hash": "185e323dfb2e353670e30e3d0d3ca396fbf03761904bcfe8bf53ae5b64c56d81"
}
```

Rows are strings of `0`/`1` in column order. Hashes are lowercase 64-character
SHA-256 hex digests without an algorithm prefix. The identity document is the
canonical JSON of every field above except `pattern_id` and `artifact_hash`
(including `dimensions`, `parameters`, `yarn_systems` and `transformations`).
`artifact_hash = sha256(canonical_json(identity))` and
`pattern_id = "pat_" + artifact_hash[:24]`. `from_document` accepts
`declared_repeat` as a read alias for `repeat` (never both), validates the
recorded rows/columns/dimensions/encoding, recomputes the identity/hash and
rejects unknown fields or tampering. Raw numeric arrays may be used internally;
the canonical serialized form is what gets hashed. Large matrices may use a
documented binary container later, but the header and hash rules must remain
canonical.

### 2.3 Matrix invariants

- `rows` and `columns` are positive integers within configured bounds.
- Every value is exactly `0` or `1`; no nulls, floats, NaN or infinity.
- Generated dimensions equal the actual array shape and are integer multiples of
  the declared repeat.
- Repeat dimensions are positive; the fundamental period divides the declared
  repeat.
- Encoding and orientation metadata are present and supported.
- If a fundamental repeat is present, tiling it reproduces the matrix.
- A draft reconstructed from the matrix must reproduce it exactly.

## 3. Yarn-system model

| Field | Type | Rules |
|---|---|---|
| `system` | `warp` \| `weft` | Required |
| `material` | enum/string | Optional in R1; normalized vocabulary (`cotton`, `wool`, `silk`, `synthetic`, `unknown`) |
| `colours` | list of normalized colour refs | Required for rendering if specified |
| `colour_repeat` | ordered list of colour refs | Optional; must resolve against `colours` |
| `linear_density` | value + unit (`tex`, `denier`) | Optional; unit required |
| `diameter` | value + unit | Optional; not used for physical validation in R1 |
| `density` | value + unit (`ends_per_cm`, `picks_per_cm`) | Optional; no unitless density |
| `repeat_sequence` | ordered yarn/material identifiers | Optional |

Normalization rules:

- Colours normalize to a named palette entry or sRGB hex (`#RRGGBB`); the
  canonical form is lowercase hex or a palette key. Unknown colour names are
  errors, not silently passed to CSS.
- Physical quantities normalize to the canonical unit table (§9). Keep the
  original value/unit for provenance if useful.
- A colour/yarn sequence applies along its system's axis. If its length does not
  compose with the repeat, the semantic analyser must report a diagnostic rather
  than truncate or repeat arbitrarily.
- R1 uses one warp system and one weft system. Multi-layer/multi-system is
  deferred.

## 4. Structure model

### 4.1 Generator contract

Every structure generator implements the SRS interface (§8.1): `supports`,
`validate_parameters`, `generate`, `describe`. It returns a matrix plus metadata,
never loom commands. It must declare:

- family/variant names and aliases;
- required/optional parameters and types;
- supported repeat dimensions and compatibility rules;
- supported transformations;
- known limitations and convention notes;
- version and reproducibility hash.

A generator does not mark output valid. Validation is a separate stage.

### 4.2 R1 registry (frozen by D-11)

| Family | Variant(s) for R1 | Parameters | Notes |
|---|---|---|---|
| Plain | plain | repeat, colour sequences | 2×2 minimum; formula in §4.3 |
| Basket | 2/2 basket | repeat; block sizes fixed 2×2 | 4×4 minimum; formula in §4.4 |
| Twill | 2/2, 2/1, 3/1 | repeat `n`, step `s`, warp-over run `k`, weft-over run, direction | 2/2 = n4/s1/k2; 2/1 = n3/s1/k2; 3/1 = n4/s1/k3 |
| Satin/sateen | 5-end move 2; 8-end move 3 | repeat `n`, move `s`, face (warp/weft) | Explicit named variants only |
| Diamond | derived twill | base twill params, repeat `n` | 2n×2n block mirror; seam golden-tested |
| Herringbone | derived twill | base twill params, block width `b` (default 4) | repeat width 2b, height n; reversal seam golden-tested |

Rib, broken twill, arbitrary satin moves, 1/3 and 3/3 twills and multi-layer
structures are deferred and are not R1 acceptance claims. Do not implement a
structure name that is not in this registry; unknown names must produce a
semantic error.

**P2 repeat compatibility (frozen implementation rules).** Declared repeats must
be whole multiples of the structural unit on each axis, and requested generated
dimensions must be whole multiples of the declared repeat (defaults to one
repeat). The default repeat/dimension bound is 256×256.

| Family | Structural unit | Accepted declared repeat | Notes |
|---|---|---|---|
| Plain | 2×2 | even warp and weft, ≥ 2×2 | `M[j,i] = 1` iff `(i+j) mod 2 == 0`; expanded by exact tiling. |
| Basket 2/2 | 4×4 | whole multiple of 4×4 | Block size is fixed at 2×2; rib and other block sizes are unsupported. |
| Twill 2/2, 2/1, 3/1 | `n` = 4, 3, 4 | whole multiple of `n×n` | `step` must be 1; `direction` defaults to `right`; unknown variants/params rejected. |
| Satin 5-end move 2; 8-end move 3 | `n` = 5, 8 | exactly `n×n` | Only the two named move/end combinations; `face` is `warp` or `weft`. |
| Diamond | 2n×2n | whole multiple of 2n×2n | Derived from base twill; `base: twill`; `block` if stated must equal `n` (default `n`). |
| Herringbone | 2b×n | whole multiple of 2b×n | Derived from base twill; `base: twill`; `block` = `b` (default 4, positive integer). |

The compiler's semantic checks and the pattern engine enforce the same repeat
rules, so a program rejected by one is rejected by the other with a structured
`DSL_SEMANTIC_INVALID_*` or `PATTERN_INVALID_*` diagnostic (never silent
resizing). D-11 names the herringbone parameter `block_width`; the frozen DSL
field is `block`, and the artifact parameter echo uses `block`.

### 4.3 Plain weave

```text
M[j,i] = 1 if (i + j) mod 2 == 0 else 0
```

2×2 reference:

```text
10
01
```

Four-end/four-pick expansion tiles this. Plain weave requires at least 2 shafts
under the R1 draft model; the 2×2 matrix has two distinct column signatures.

### 4.4 Basket weave (bounded proposal)

A 2/2 basket treats blocks of 2 warp ends × 2 weft picks as a plain-weave cell:

```text
M[j,i] = plain(floor(j / weft_block), floor(i / warp_block))
plain(r,c) = 1 if (r + c) mod 2 == 0 else 0
```

For `warp_block = weft_block = 2`, the 4×4 reference is:

```text
1100
1100
0011
0011
```

This has 2 distinct column signatures and 2 distinct lift sets. R1 fixes the
basket block size at 2×2. Rib is not safely definable from the SRS text and is
deferred (D-11/Q-02); candidate warp/weft rib definitions must not be invented
during implementation.

### 4.5 Twill

The SRS gives an illustrative formula (§8.3):

```text
n = structural repeat width of the twill (not the generated dimensions)
s = diagonal step
k = number of consecutive warp-over positions
M[j,i] = 1 if ((i - s*j) mod n) < k else 0
```

The generated matrix is `n` tiled to the requested dimensions. A declared repeat
larger than `n` is a valid tiling only if it is an integer multiple of `n`; the
generator must not substitute the generated width for `n`.

The formula family and the meaning of `n`, `s`, `k` and direction are frozen by
D-11. Important consequences:

- Standard 2/2 twill is `n=4, s=1, k=2`, not the SRS example's `n=8, s=2`.
- With `n=8, s=2, k=2`, each column is over for only 1 of 8 picks and weft floats
  can be long; it is a skipped/interleaved variant, not a standard 2/2 twill.
- `n=8` plus `balance: 2/2` is internally inconsistent: for a simple twill
  `n = warp_over + weft_over = 4`, so 8 can only be the generated/declared region,
  not the structural repeat. The generator must not infer `n` from the requested
  dimensions.
- The SRS example's `balance: 2/2` is replaced by typed `warp_over`/`weft_over`
  fields; it is never parsed as arithmetic.
- `s` should be interpreted with modular arithmetic; if `gcd(n,s) > 1`, the
  pattern may have multiple diagonals and a smaller fundamental period. The
  generator must document this rather than silently normalize it.
- Direction (left/right) is a sign/orientation convention that must be defined
  relative to the matrix axes, not the screen.

2/2 twill 4×4 reference (`n=4, s=1, k=2`):

```text
1100
0110
0011
1001
```

Columns are all distinct rotations, so this requires 4 shafts under the R1 draft
model. The 4×4 matrix is the fundamental; a generated 8×8 region (with a 4×4
declared repeat) is a valid 2×2 tiling and must report
`fundamental_repeat = 4×4` (D-03).

2/1 twill 3×3 reference (`n=3, s=1, k=2`):

```text
110
011
101
```

3/1 twill 4×4 reference (`n=4, s=1, k=3`):

```text
1110
0111
1011
1101
```

These are illustrative; the registry must include direction/axis notes and
golden tests reviewed against a textile reference.

**P2 implementation notes.** The three frozen variants are `2/2 = (n4, s1, k2)`,
`2/1 = (n3, s1, k2)` and `3/1 = (n4, s1, k3)`; `step` is fixed at 1 in R1, so
`gcd(n, s) = 1` for every supported variant (the gcd discussion above documents
the general formula family, not an accepted R1 variant). `direction: right`
uses `((i - s*j) mod n) < k`; `direction: left` uses `((i + s*j) mod n) < k`;
the default direction is `right`. A declared repeat that is a whole multiple of
`n×n` is accepted and tiled from the structural `n×n` block; an 8×8 region with
a 4×4 declared repeat reports `fundamental_repeat = 4×4`. The SRS
`repeat: 8x8, step: 2` form is rejected (`step` must be 1; `n` is 4 for 2/2).

### 4.6 Satin / sateen (frozen variants)

A warp-faced satin with `n` ends/picks and move `s` (coprime to `n`) has one
binding point per end per repeat and long warp floats. One workable construction:

```text
M[j,i] = 0 if (i - s*j) mod n == 0 else 1     # warp-faced satin
M[j,i] = 1 if (i - s*j) mod n == 0 else 0     # weft-faced sateen (complement)
```

For `n=5, s=2`, the warp-faced matrix is:

```text
01111
11011
11110
10111
11101
```

Each column has four consecutive `1`s cyclically and one `0`; each row has one
`0` and four `1`s. This is a 5-shaft structure under the R1 draft model. The
binding-point placement, face convention and float length must be reviewed by a
domain expert; some references use the complementary convention or different
move sets. R1 bounds the registry to the named 5-end move 2 and 8-end move 3
variants rather than accepting arbitrary `n/s`.

**P2 implementation notes.** The warp-faced formula above (`M[j,i] = 0` iff
`(i - s*j) mod n == 0`, else 1) is the frozen convention; weft-faced sateen is
its bitwise complement. `face` defaults to `warp` when omitted at generation
time; the DSL records it when stated and rejects values other than `warp` or
`weft`. The declared repeat must be exactly `n×n` (5×5 with move 2, or 8×8 with
move 3); larger repeats or other moves are rejected rather than approximated.
Long floats (up to `n-1`) are intrinsic and must be reported by metrics; this
does not assert they satisfy any particular validation constraint.

### 4.7 Diamond and herringbone (transformation-based)

The SRS requires these as derived structures but does not define the
transformation. The D-11 construction is frozen for implementation and remains
subject to domain-review evidence:

- **Diamond:** start from a twill repeat `T`; build the 2n×2n block
  `[[T, mirror_h(T)], [mirror_v(T), mirror_hv(T)]]`. The seam is golden-tested.
- **Herringbone:** repeat width 2b and height n; use even blocks as right twill
  and odd blocks as left twill with `i_local = i mod b`. The reversal seam is
  golden-tested.

Both must preserve transformation provenance and be validated for seam
discontinuities. A mirrored pattern is not automatically a valid diamond or
herringbone; naming and construction require domain sign-off.

**P2 implementation notes.** Diamond uses the explicit `2n×2n` block
`[[T, mirror_cols(T)], [mirror_rows(T), mirror_rows(mirror_cols(T))]]` where
`T` is the base twill's `n×n` right/left block; the declared repeat must be a
whole multiple of `2n×2n`, `base` must be `twill`, and `block` (D-11
`block_width`) defaults to and must equal `n` when stated. Herringbone builds a
`2b×n` block: column `i` belongs to block `i // b` with local column `i mod b`;
even blocks use the base direction and odd blocks the opposite direction, with
the same right/left twill formulas applied to `(local, j)` modulo `n`. The
declared repeat must be a whole multiple of `2b×n`; `block` is `b` and defaults
to 4. `base` must be `twill`, and the optional base twill parameters
(`warp_over`, `weft_over`, `step`, `direction`) follow the twill rules. Both
generators echo their effective parameters (`base`, `block`, `direction`,
`step`, `warp_over`, `weft_over`) and keep explicit repeat-derived provenance.
Golden matrices are in `tests/golden/structures.json` and remain
`domain-review-pending`.

### 4.8 Symmetry semantics (D-06/Q-15)

The typed symmetry modes have fixed matrix meanings over the declared repeat
`p×e`; they are not screen-layout conventions:

| Mode | Matrix identity | Meaning |
|---|---|---|
| `none` | — | No symmetry is asserted or required. |
| `vertical` | `M[j,i] = M[j, e-1-i]` | Mirror across the vertical axis (columns reverse). |
| `horizontal` | `M[j,i] = M[p-1-j, i]` | Mirror across the horizontal axis (rows reverse). |
| `both` | both identities | Symmetric across both axes. |
| `point` | `M[j,i] = M[p-1-j, e-1-i]` | 180-degree point reflection through the centre. |

`point` here is a matrix property, not a "point draw" threading convention. The
validator reports the axis/mode and the first mismatching cell. Odd/even repeat
dimensions are handled without inventing a centre row or column: the identity above
is authoritative.

## 5. Transformations

P2 freezes the following axis and metadata meanings. All operations return a
new immutable artifact, record their ordered provenance in `transformations`,
and leave the prior artifact unchanged. Matrix coordinates are always rows =
weft picks (`j`), columns = warp ends (`i`).

| Operation | Value | R1 semantics | Metadata/repeat effects |
|---|---|---|---|
| Tile | `{warp: W, weft: H}`, each ≥ 1 | Tile the current matrix by `W` columns and `H` rows. | Declared repeat unchanged; yarn metadata unchanged; dimensions grow and must stay within limits. |
| Mirror | `vertical`, `horizontal`, `both`, `point` | Reverse columns (`vertical`), reverse rows (`horizontal`), or reverse both (`both`/`point`). This matches the symmetry table §4.8. | Declared repeat unchanged; affected `colour_repeat`/`repeat_sequence` entries are reversed; palette `colours` unchanged. |
| Rotate | `90`, `180`, `270` | Clockwise rotation in matrix coordinates. `90`/`270` swap rows and columns; `180` keeps shape. | `90`/`270` swap declared-repeat warp/weft axes and swap warp/weft yarn systems (materials/colours/density); density units convert `ends_per_cm`↔`picks_per_cm`. Yarn mapping: `90°` new warp = reversed old weft, new weft = old warp; `180°` both systems reversed; `270°` new warp = old weft, new weft = reversed old warp. |
| Reverse | `warp`, `weft`, `both` | Reverse column order for `warp`, row order for `weft`, or both. | Declared repeat unchanged; sequence metadata for the reversed system(s) is reversed. Matrix effect equals mirror on the same axis, but the operation is recorded separately. |
| Offset | `{warp: W, weft: H}` (non-negative ints) or a bare non-negative int applied to both axes | Shift content right by `W` ends and down by `H` picks with wrap-around modulo generated dimensions. | Declared repeat/dimensions unchanged; sequence metadata shifts by the same index mapping (axis wrap applied before sequence lookup modulo its length). |
| Block composition | — | Deferred to v1.1; rejected as an unsupported transform. | — |

Mirroring axis names follow §4.8 (`vertical` reverses columns, `horizontal`
reverses rows), resolving the earlier wording that described mirror axes using
warp/weft labels. `reverse` uses yarn-system names (`warp`/`weft`) for the same
column/row reversal. Sequence metadata follows the matrix index map: `colours`
is the available palette and does not move, while `colour_repeat` and
`repeat_sequence` are reversed or shifted for the affected yarn system.

Rules:

- Transformations operate on the pattern plus its axis metadata, not just a raw
  array; rotating swaps and converts warp/weft yarn metadata as above.
- The transformation history is ordered and recorded in the artifact, and
  repeated operations are allowed (for example `mirror: vertical` twice or four
  `rotate: 90` steps) because the list order is meaningful. Duplicate detection
  applies to named fields inside declarations, not operation list items.
- A transformation must preserve the declared repeat exact-tiling contract
  (`M[j,i] = R[j mod p, i mod e]`) after applying its matrix change. Otherwise
  it returns a structured `PATTERN_INVALID_TRANSFORM` diagnostic and no
  artifact; it never silently clips or resizes.
- `tile` factors and `offset` values must be non-negative integers (tile factors
  ≥ 1); `rotate` accepts only `90`/`180`/`270`; mirror/reverse axes must be in
  their frozen vocabularies. Unknown operations or malformed values produce
  `PATTERN_INVALID_TRANSFORM`.
- Non-empty `colour_repeat`/`repeat_sequence` must compose with the declared
  repeat axis: the sequence length divides the axis length or the axis length
  divides the sequence length. The artifact constructor enforces this on every
  transformation result.
- Default limits: declared repeat and generated dimensions ≤ 256×256;
  transformation history ≤ 16 steps. Oversized requests produce
  `PATTERN_LIMIT_EXCEEDED`.
- R1 operations are `tile`, `mirror`, `rotate`, `reverse` and `offset`. Block
  composition is deferred to v1.1; an ambiguous transform is rejected rather
  than guessed.

## 6. Float definition (D-02)

### 6.1 Counting

- **Warp float:** maximal run of consecutive `1`s in a column. Length = number
  of crossings the warp stays over.
- **Weft float:** maximal run of consecutive `0`s in a row. Length = number of
  crossings the weft stays over.
- A run of `K` is legal for `max_float = K`; `K+1` is the first violation.
- Warp and weft limits are independent in the normalized model.

### 6.2 Boundary modes

```text
linear:    validate the finite matrix left-to-right / top-to-bottom
cyclic:    validate the fundamental repeat with wrap-around at the repeat boundary
both:      run both scopes and report separately (recommended default)
```

For cyclic validation, a run may start near the end and continue at the
beginning. The report includes the start coordinate, full span, length, direction
and whether it crosses the boundary. A run that covers the entire cycle has
length `n` (not `2n`).

### 6.3 DFA

For a parameterized maximum `K` and a symbol sequence:

```text
q0        = no current run
q1..qK    = current run length 1..K
qReject   = run length K+1 (violation)
```

On a run symbol: increment; transition to `qReject` if `> K`. On the other
symbol: reset to `q0`. Keep the run start coordinate to report the full span.
Run separate automata for warp columns (symbol `1`) and weft rows (symbol `0`).
The DFA is not suitable for global properties (symmetry, tiling, capability);
those use matrix transforms/graph checks.

## 7. Draft and loom model

### 7.1 Components

| Component | Representation | Meaning |
|---|---|---|
| Threading `T` | `T[i] = shaft_id` | Warp end `i` is controlled by one shaft |
| Lift plan `L` | `L[j] = {shaft_id,...}` | Shafts raised for pick `j` |
| Tie-up `U` | `U[t] = {shaft_id,...}` | Shafts raised by treadle `t` |
| Treadling `treadle[j]` | treadle id per pick | Treadle selected for pick `j` (R1: one per pick) |
| Reed metadata | pick progression/beat-up parameters | Simulation control only; not a physical reed model |
| Loom profile | capacities and supported operations | Compatibility boundary |

Reconstruction under the R1 model:

```text
M[j,i] = 1  iff  T[i] ∈ L[j]
L[j]   = U[treadle[j]]   (when treadle realization is used)
```

### 7.2 Draft validity

- Every shaft/treadle reference exists in the profile.
- Every warp end has exactly one threading assignment.
- Every pick resolves to a legal lift set.
- The draft's reconstructed matrix equals the source matrix exactly.
- Shaft count/treadle count are within profile limits.
- If direct lift plans are unsupported and no treadle realization exists, the
  draft is a capability failure.
- Any mismatch blocks simulation.

### 7.3 Shaft assignment (D-05)

For the R1 single-shaft-per-end, one-shed-per-pick model:

```text
signature(i) = column M[:,i] as a bit vector
group ends by identical signature
shaft_count_min = number of distinct signatures
```

Ends with different signatures cannot share a shaft, because a shaft is raised or
not as a unit. Ends with identical signatures can share. This is an exact minimum,
not a search heuristic. Heddle capacity can force splitting a group into multiple
identical shafts; the draft compiler must account for it if the profile exposes
that capacity.

### 7.4 Treadle realization

For each distinct lift set `L[j]`, a treadle with tie-up `U[t] = L[j]` can realize
it. R1 assumes one treadle per pick (D-05). Treadle count required = number of
distinct lift sets. If the profile has fewer treadles, report a capability error;
do not silently drop lifts or merge distinct sets. Multiple simultaneous treadles
and conventional tie-up minimization are deferred post-R1 (D-05/Q-03).

The direct lift plan is the canonical execution form and is always produced.
Treadle tie-up/treadling is an additional realization produced when the profile
supports it (or when requested); a direct-only draft is valid when the profile
supports direct lift. The draft records the realization actually produced
(`direct_lift_plan` or `direct_lift_plan+treadle_tie_up`).

### 7.5 Loom profile (R1 extension of Appendix B.3)

The P4 schema extends Appendix B.3 with the Q-09 bounds. `to_document()` emits
all fields; seeded profile documents also include derived `supported_operations`
(`["direct_lift_plan"]`, `["treadle_tie_up"]`, or both).

```text
LoomProfile {
  profile_id: stable string,
  profile_version: non-empty string,
  loom_type: "dobby",
  min_shafts: integer (>= 1),            # defaults 2
  max_shafts: integer (<= 24),           # defaults 24
  min_treadles: integer (>= 0),          # defaults 0
  max_treadles: integer (<= 24),         # defaults 24
  heddle_capacity: optional positive integer per shaft,
  reed_width_mm: optional positive integer (canonical mm),
  max_picks: integer 1..4096,            # default 4096
  max_repeat_warp: integer 1..256,       # default 256
  max_repeat_weft: integer 1..256,       # default 256
  supports_direct_lift_plan: boolean,
  supports_treadle_tie_up: boolean,
  supports_empty_lift_sets: boolean,     # default false
  supported_operations: derived subset of the two realization names
}
```

At least one realization must be supported. Seeded R1 profiles (version `1.0`)
are `r1-default` (2..24 shafts, 0..24 treadles), `dobby-4` (2..4, 0..4),
`dobby-8` (2..8, 0..8) and `dobby-16` (2..16, 0..16); all have up to 4096 picks,
256×256 repeat, both realization flags true, no heddle/reed limit and no empty
lift support. These are software capability bounds for tests/demo, not claims
about specific hardware.

Optional limits are enforced only when configured; values outside a configured
profile are capability errors, never silently clamped. `from_document()` requires
the core fields, rejects unknown fields, and checks `supported_operations`
consistency; `content_hash()` is `sha256(canonical_json(to_document()))`.

### 7.6 Draft artifact and minimal reed metadata

P4 `DraftArtifact` is immutable and hash-linked to its source pattern and
profile. Its canonical document records `draft_id` (`drf_<24 hex>`),
`pattern_id`/`pattern_hash`, full `loom_profile` plus `loom_profile_ref`
(`profile_id`, `profile_version`, `profile_hash`), `profile_selection`
(`auto`/`explicit`), `realization`, dimensions/shaft and treadle counts,
1-based `threading`, canonical ascending `lift_plan`, optional `tie_up`
(1-based string treadle keys to ascending shaft sets) and `treadling`, optional
`reed`, `compiler_version`/`algorithm`/`algorithm_version`, `warnings`, and
provenance. Shaft/treadle IDs are 1-based (matching `tests/golden/drafts.json`);
columns/ends and picks remain zero-based when referenced as coordinates.

Provenance records the signature-grouping algorithm/version, profile selection
and reference, pattern reference, distinct signatures, group memberships with
heddle split indices, and per-pick records `{pick, source_pick, source_row,
lift_set, treadle}` linking each lift operation to the source matrix row, plus
warnings/version block and `domain_review_status = "domain-review-pending"`.
`draft_hash = sha256(canonical_json(identity))` excludes `draft_id`/`draft_hash`
and contains no volatile timestamps; `draft_id = "drf_" + draft_hash[:24]`.
Tie-up/treadling when present must agree with `lift_plan` and every treadle must
be used (one treadle per distinct lift set, D-05).

Minimal reed metadata (`ReedMetadata`) contains only simulator control fields:
`beat_up_enabled` (boolean, default true), `pick_progression` (`"sequential"`
only in R1), and optional positive integer `reed_width_mm`. Generated drafts
default to `ReedMetadata()`; R1 does not model physical beat-up mechanics, reed
width geometry or warp tension.

## 8. Draft worked example — 2/2 twill

Source matrix (4×4):

```text
1100
0110
0011
1001
```

Column signatures (first occurrence order):

```text
end0: 1001  → shaft 1
end1: 1100  → shaft 2
end2: 0110  → shaft 3
end3: 0011  → shaft 4
```

Threading: `[1, 2, 3, 4]` (one end per shaft in this example).

Lift plan (canonical ascending shaft sets):

```text
pick0: [1, 2]   because ends 0,1 are over
pick1: [2, 3]
pick2: [3, 4]
pick3: [1, 4]
```

Distinct lift sets = 4; a 4-treadle profile can realize them with tie-up
`{"1": [1,2], "2": [2,3], "3": [3,4], "4": [1,4]}` and treadling
`[1, 2, 3, 4]`. Reconstruction yields the source matrix exactly. The P3
reference record `tests/golden/drafts.json` writes the same fourth set as
`[4, 1]`; P4 serializes all sets in ascending order.

For an 8×8 generated region, the same 4 shafts and 4 treadles suffice; the lift
plan and treadling repeat every 4 picks, and the artifact reports a 4×4
fundamental repeat inside the 8×8 expansion of the 4×4 declared repeat.

If a profile has only 2 shafts, this matrix is not realizable; the draft compiler
must return a capability error stating that 4 shafts are required (4 distinct
column signatures), with `required = 4` and `available = 2`, not attempt an
invalid compression. With `auto`, the smallest fitting seeded profile for this
example is `dobby-4`.

## 9. Units and normalization (D-10)

Canonical table (D-10):

| Quantity | Canonical unit | Notes |
|---|---|---|
| Length | centimetre (cm) | Internal normalized value; original unit retained in provenance |
| Warp density | ends_per_cm | Positive; no unitless values |
| Weft density | picks_per_cm | Positive; no unitless values |
| Linear density | tex (or integer deci-tex) | Optional R1; explicit unit required |
| Float length | crossings | Integer; not physical length |
| Matrix indices | integer | 0-based, non-negative |
| Colour | normalized sRGB hex / palette key | Lowercase canonical form |

Reject NaN, infinity, negative dimensions, zero/negative repeat sizes and
unsupported units. Numeric values that feed hashes should be integers or
canonical decimal strings to avoid floating-point drift.

## 10. Determinism and provenance

A pattern artifact is reproducible when the following are recorded:

- IR hash, generator family/variant/version, parameter echo;
- declared repeat and fundamental repeat;
- ordered transformation history with parameters;
- encoding and axis convention;
- canonical matrix bytes/hash;
- warnings and domain-convention notes.

Given identical inputs and versions, the canonical serialized artifact and hash
must be identical across runs and supported platforms. Rendering, timestamps,
cache paths and event timing are not part of the matrix hash.

P2 implements this with `PatternArtifact.hashed_document()` (the identity
document: artifact type, schema version, `ir_hash`, dimensions/rows/columns,
encoding, declared and fundamental repeat, matrix, generator, effective
parameter echo, ordered transforms, yarn systems and warnings),
`artifact_hash = sha256(canonical_json(identity))`, and
`pattern_id = "pat_" + artifact_hash[:24]`. Structure metadata/metrics
(`distinct_column_signatures`, `distinct_lift_sets`, estimated shafts/treadles,
linear and cyclic max floats, limitations, convention notes and
`domain-review-pending` status) are derived deterministically by `describe()`
and do not claim textile validity.

P4 applies the same canonical rule to drafts: `DraftArtifact.hashed_document()`
is the identity document (type/schema, pattern id/hash, profile document and
ref/hash, selection, realization, dimensions, counts, threading, lift plan,
tie-up/treadling, reed, versions, warnings, provenance),
`draft_hash = sha256(canonical_json(identity))`, and
`draft_id = "drf_" + draft_hash[:24]`. Identical pattern/profile/options/version
inputs produce identical draft bytes and hashes.

## 11. Domain review checklist

Before P2/P3 exit, a reviewer with weaving knowledge must confirm:

- [ ] Matrix orientation and `1 = warp over` match the chosen references.
- [ ] Plain, basket, twill, satin/sateen reference matrices are correct.
- [ ] Twill direction/step/balance semantics and the corrected 2/2 example.
- [ ] Satin face (warp vs weft) and binding-point convention.
- [ ] Diamond/herringbone construction and seam behavior.
- [ ] Float counting, cyclic boundary, and edge treatment.
- [ ] Draft threading/tie-up/treadling terminology and reconstruction.
- [ ] Shaft/treadle minimum claims for the reference examples.
- [ ] Which structures are actually required for R1 versus `Should`/deferred.

Unchecked items are unvalidated domain-review evidence. The underlying decisions
are confirmed, but the textile claims are not claimed as validated; DR-01..DR-10
review is Deferred (future scope) per D-22 (owner, 2026-12-24) and is not a
current-phase blocker. When resumed, claims must not be presented as validated
until a reviewer signs them off.

## 12. Domain-review obligations

D-02 (float), D-03 (repeat), D-05 (draft/treadle) and D-11 (structure
definitions) are confirmed for implementation. Q-01/Q-02/Q-03/Q-04/Q-09/Q-13 are
resolved. The remaining obligation is evidence: reference matrices, seam examples
and convention notes must be reviewed and linked from `progress.md` before P2/P3
exit. The most dangerous shortcut is to implement a familiar-looking formula
without recording which textile convention it represents.
