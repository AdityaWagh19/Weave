# WEAVE — Domain and Textile Model

Status: **Confirmed R1 technical model** (decisions approved 2026-12-15). The
SRS requires textile conventions to be verified against authoritative references
and domain review (SRS §1, §19.4). Structure formulas, float conventions and
draft mappings are frozen for implementation, but they are not validated textile
claims until the review in §11 is signed off.

Read this document before implementing the DSL, generators, validator or draft
compiler. The model is not the authority for correctness; deterministic modules
are, and they must share exactly these conventions.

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

For R1 sizes (≤ 256×256), a readable JSON form is sufficient:

```json
{
  "artifact_type": "pattern",
  "schema_version": "1.0",
  "pattern_id": "pat_...",
  "ir_hash": "sha256:...",
  "rows": 4,
  "columns": 4,
  "encoding": "warp_over=1",
  "repeat": {"warp": 4, "weft": 4},
  "fundamental_repeat": {"warp": 4, "weft": 4},
  "matrix": ["1100", "0110", "0011", "1001"],
  "generator": {"family": "twill", "variant": "2/2", "version": "1.0"},
  "transformations": [],
  "warnings": [],
  "artifact_hash": "sha256:..."
}
```

Rows are strings of `0`/`1` in column order. Raw numeric arrays may be used
internally (NumPy `uint8`); the canonical serialized form is what gets hashed.
Large matrices may use a documented binary container later, but the header and
hash rules must remain canonical.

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

| Operation | R1 semantics | Validation concerns |
|---|---|---|
| Tile | Repeat base `R` by integer factors along warp/weft. | Exact tiling; no seam discontinuity; declared vs fundamental repeat. |
| Mirror | Reflect across a named axis: reverse rows (`warp` axis) or reverse columns (`weft` axis). | Axis naming; odd/even centre; repeat preservation; yarn colour sequence reversal. |
| Rotate | Quarter-turn rotation(s); rows/columns and warp/weft dimensions swap. | Axis meaning; yarn systems swap; repeat compatibility; draft orientation. |
| Reverse | Reverse progression direction (twill direction or sequence order). | Direction metadata consistency; float boundaries. |
| Offset | Modular shift by `(dw, dp)`; wrap within the repeat. | Repeat/float boundaries; provenance. |
| Block composition | Compose sub-patterns into a larger design with declared block grid. | Block dimensions, join compatibility, seam validation. |

Rules:

- Transformations operate on the pattern plus its axis metadata, not just a raw
  array. Rotating a pattern swaps warp/weft yarn systems and colour sequences;
  mirroring reverses the affected sequence when the structure is directional.
- The transformation history is ordered and recorded in the artifact. The
  validator/renderer can explain how the final matrix was formed.
- A transformation that cannot preserve declared invariants must return a
  diagnostic, not silently clip or resize.
- R1 operations are `tile`, `mirror`, `rotate`, `reverse` and `offset`, with the
  semantics in this table. Block composition is deferred to v1.1. A transform
  with ambiguous axis/parameter semantics is rejected rather than guessed.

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

### 7.5 Loom profile (R1 extension of Appendix B.3)

```text
LoomProfile {
  profile_id: string,
  loom_type: "dobby",
  shaft_count: integer,
  treadle_count: integer,
  heddle_capacity_per_shaft: optional integer,
  reed_width: optional value+unit,
  max_picks: optional integer,
  supports_direct_lift_plan: boolean,
  supports_treadle_tie_up: boolean,
  supported_operations: [string],
  profile_version: string
}
```

The first four fields are from SRS Appendix B.3; heddle capacity, reed width and
max picks make the "heddle/reed abstractions" in SRS §1.2 meaningful. The R1
default bounds are 2–24 shafts, 0–24 treadles, at most 4096 picks and a 256x256
maximum repeat (D-05/Q-09). Do not enforce optional fields unless configured; do
not silently clamp values outside a configured profile.

## 8. Draft worked example — 2/2 twill

Source matrix (4×4):

```text
1100
0110
0011
1001
```

Column signatures:

```text
end0: 1001  → shaft S0
end1: 1100  → shaft S1
end2: 0110  → shaft S2
end3: 0011  → shaft S3
```

Threading: `[S0, S1, S2, S3]` (one end per shaft in this example).

Lift plan:

```text
pick0: {S0, S1}   because ends 0,1 are over
pick1: {S1, S2}
pick2: {S2, S3}
pick3: {S3, S0}
```

Distinct lift sets = 4; a 4-treadle profile can realize them with tie-up
`U0={S0,S1}`, `U1={S1,S2}`, `U2={S2,S3}`, `U3={S3,S0}` and treadling
`[0,1,2,3]`. Reconstruction yields the source matrix exactly.

For an 8×8 generated region, the same 4 shafts and 4 treadles suffice; the lift
plan repeats every 4 picks, and the artifact reports a 4×4 fundamental repeat
inside the 8×8 expansion of the 4×4 declared repeat.

If a profile has only 2 shafts, this matrix is not realizable; the draft compiler
must return a capability error stating that 4 distinct column signatures are
required, not attempt an invalid compression.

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
are confirmed, but the textile claims must not be presented as validated until a
reviewer signs them off.

## 12. Domain-review obligations

D-02 (float), D-03 (repeat), D-05 (draft/treadle) and D-11 (structure
definitions) are confirmed for implementation. Q-01/Q-02/Q-03/Q-04/Q-09/Q-13 are
resolved. The remaining obligation is evidence: reference matrices, seam examples
and convention notes must be reviewed and linked from `progress.md` before P2/P3
exit. The most dangerous shortcut is to implement a familiar-looking formula
without recording which textile convention it represents.
