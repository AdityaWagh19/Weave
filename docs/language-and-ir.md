# WEAVE — Language and Intermediate Representation

Status: R1 language and IR contract. Grammar v1.0 and the IR boundary were
confirmed on 2026-12-15 (D-06/D-04). This document is the implementation reference
for the parser, semantic analyser, diagnostics and canonical IR; textile expected
values remain provisional (DR-01..DR-10 domain review Deferred (future scope) per
D-22, not a current-phase blocker).

## 1. Language goals and non-goals

### Goals

- Declarative and readable by a textile-literate user.
- Deterministic to parse; no ambiguity that depends on parser preference.
- Typed declarations for yarns, structures, repeats, constraints, transforms and
  loom targets.
- Source spans for every token and AST node, so diagnostics identify exact text.
- Versioned grammar; unsupported major versions rejected explicitly.
- Expressive enough for the R1 structure registry, not a general programming
  language.

### Non-goals

- Arbitrary host-language expressions, loops, functions, imports, file I/O,
  shell, templates or reflection.
- Defining textile structures by unstructured prose or free-form metadata.
- Encoding generated matrices or draft instructions in the DSL. The DSL is a
  design source; matrices/drafts are compiled artifacts.
- A stable syntax for all future structures. New structures extend the registry
  and grammar in a versioned way.

## 2. Frozen surface syntax (v1.0)

The SRS example (§5.2) is illustrative. A corrected, typed example:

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
    notes: "R1 reference example; domain review required"
  }
}
```

Notes:

- `repeat: 4x4` is the declared repeating tile; `dimensions: 8x8` requests an
  expanded generated region. This is the corrected form of the SRS's
  `repeat: 8x8, step: 2, balance: 2/2` example: a standard 2/2 twill has a 4×4
  fundamental repeat, and 8×8 is a valid rendered expansion (D-03). The SRS's
  `step: 2` is not standard 2/2 twill under the illustrative formula (Q-04).
- `warp_over: 2` replaces the ambiguous `balance: 2/2`; `weft_over: 2` makes the
  float balance explicit. Both are required for twill in v1 and are not inferred
  from the generated dimensions.
- Derived structures declare `base: twill`. Herringbone uses the DSL field
  `block` for the D-11 `block_width` parameter (default 4 at generation time;
  unstated optional parameters are not invented by the compiler).
- Field names, comment syntax and the `WxH` token are frozen in D-06. Unknown
  fields are errors in v1.

## 3. Lexical structure (frozen)

| Element | Rule |
|---|---|
| Whitespace | Space, tab, CR/LF; insignificant outside strings. |
| Comments | `//` to end of line; `/* ... */` block comments non-nesting. Frozen in D-06. |
| Identifiers | `[A-Za-z_][A-Za-z0-9_]*`; keywords are lowercase and reserved. |
| Strings | Double-quoted UTF-8 with `\"`, `\\`, `\n`, `\t`, `\uXXXX`; no interpolation. |
| Integers | Decimal digits; no leading `+`; negative numbers rejected where dimensions are required. |
| Decimals | `digits '.' digits`; no exponent unless explicitly supported; preserve source lexeme. |
| Dimensions | `WxH` token, e.g. `8x8`; both components positive integers. |
| Units | Identifier suffix on a numeric literal, e.g. `24 ends_per_cm`, `4 crossings`; unit is part of the literal token or a typed suffix in the grammar. |
| Colours | Bare identifier (palette key) or `#RRGGBB` literal. |
| Punctuation | `{ } [ ] ( ) : , ;` as required by the frozen grammar. |

Ambiguity rules:

- `2/2` is not a numeric literal. Ratios must be quoted (`"2/2"`) or expressed as
  typed fields (`warp_over: 2` + `weft_over: 2`). The SRS example must not be
  parsed by ad-hoc arithmetic.
- `8x8` must not tokenize as an identifier or as `8` followed by `x8`. The lexer
  must own the dimension token or the grammar must use explicit separate fields.
- A number followed immediately by an identifier is a unit-qualified quantity
  only if the identifier is in the supported unit vocabulary; otherwise it is a
  syntax error, not two tokens.

Frozen unit vocabulary (D-06): `cm`, `ends_per_cm`, `picks_per_cm`, `tex`,
`denier` (normalized to tex when a linear-density field uses it), `crossings`.
Imperial units (`in`, `ends_per_inch`, ...) and other suffixes are syntax errors,
and a bare integer is a type error where a quantity is required.

Frozen palette keys (Q-08) live in `weave_domain.registry.COLOUR_PALETTE`:
`black`, `white`, `grey`, `red`, `orange`, `yellow`, `green`, `blue`, `navy`,
`purple`, `brown`, `gold`, `beige`, `cream`. `#RRGGBB` literals normalize to
lowercase. Unknown palette keys are semantic errors.

## 4. Grammar sketch

This is the implementation-oriented form of frozen grammar v1.0. The normative
Lark grammar is `packages/dsl/src/weave_dsl/grammar.lark`; any change requires a
grammar-version bump. It uses **LALR(1)** with zero conflicts (contextual lexer).
`field: value` is parsed generically so that an unknown field can name itself in
a `DSL_SEMANTIC_UNKNOWN_FIELD` diagnostic with a span and expected list; the
semantic layer is the typed boundary, not the parser productions below.

```ebnf
program          = "weave", string, "version", string, "{", declaration*, "}" ;
declaration      = yarn_decl | structure_decl | constraints_decl
                 | transform_decl | loom_decl | metadata_decl ;

yarn_decl        = "yarn", ("warp" | "weft"), "{", yarn_field*, "}" ;
yarn_field       = identifier, ":", value, [";"] ;

structure_decl   = "structure", identifier, "{", structure_field*, "}" ;
structure_field  = identifier, ":", value, [";"] ;

constraints_decl = "constraints", "{", constraint_field*, "}" ;
constraint_field = identifier, ":", value, [";"] ;

transform_decl   = "transform", "{", transform_op*, "}" ;
transform_op     = identifier, [ ":", value ], [";"] ;

loom_decl        = "loom", "dobby", "{", loom_field*, "}" ;
loom_field       = identifier, ":", value, [";"] ;

metadata_decl    = "metadata", "{", metadata_field*, "}" ;

value            = string | number | quantity | dimension | colour
                 | identifier | list | map | boolean ;
list             = "[", [ value, {",", value} ], "]" ;
map              = "{", [ identifier, ":", value,
                     {",", identifier, ":", value} ], "}" ;
```

A typed-field grammar would reject wrong types during parsing, but it would also
turn unknown fields into generic syntax errors. Grammar v1.0 deliberately keeps
`field: value` generic and rejects wrong types and unknown names in semantic
analysis, where the diagnostic can carry `expected`, `actual` and exact spans.

Lark guidance (SRS §5.4): LALR(1) is used for deterministic, fast parsing; no
Earley fallback is needed. Parser error recovery stops at the first syntax error
(P1 records the limitation); multiple semantic diagnostics are collected and
sorted deterministically by source span then code. Parser ambiguity is never used
as a language feature.

## 5. Declarations and semantics

### 5.1 `weave`

- Unique design identifier (string) and grammar version (string).
- The design identifier is not a filesystem path and is not trusted as one.
- The version is the **grammar/language version**, not the design revision.
  Design versioning is handled by persistence.
- The parser rejects unsupported major versions; minor versions may add optional
  constructs (SRS §5.7).

### 5.2 `yarn warp` / `yarn weft`

- One each in R1. At least one colour/colour-repeat must resolve if rendering is
  requested; material/density are optional but typed.
- Density requires a unit (`ends_per_cm` for warp, `picks_per_cm` for weft).
  Unitless density, wrong-system units and non-frozen units are errors.
- Colour references resolve to the frozen palette or valid `#RRGGBB` literals;
  hex values normalize to lowercase.
- `colour_repeat` and `repeat_sequence` entries must reference colours listed in
  `colours` (when `colours` is present). Their lengths must compose with the
  declared repeat on that yarn's axis (one evenly divides the other); empty
  sequences and mismatches are semantic errors, not silent truncation.
- Unknown fields are errors in v1, including optional-looking metadata
  (D-06/Q-14). There is no "ignore unknown" mode.

### 5.3 `structure`

- Family name resolves through the generator registry; unknown names are errors.
- Required parameters for that family/variant must be present and typed.
- `repeat` dimensions are positive integers within configured bounds.
- `repeat` is the declared repeat unit; optional `dimensions` requests the
  generated region (defaults to one repeat). Generated dimensions must be whole
  multiples of the repeat; the generator rejects incompatible requests (D-03).
- `variant` may be implicit in the family (e.g., `twill` with parameters) or
  explicit (e.g., `satin` + `face: warp`). The frozen registry decides.
- Parameter names must not be silently ignored. Unknown fields are errors in v1
  (D-06); unsupported parameter combinations are semantic errors.
- The generator may reject a parameter/repeat combination with a diagnostic; it
  must not silently resize (D-03).

Implemented v1 structure rules:

| Family | Required fields | Validation |
|---|---|---|
| `plain` | `repeat` | Optional `variant: plain`; optional `colour_sequence`/`colour_repeat`; repeat must be even on both axes and at least `2x2`. |
| `basket` | `repeat` | Variant `2/2`; optional `colour_sequence`; repeat must be a whole multiple of `4x4` (block size fixed at 2×2). |
| `twill` | `repeat`, `warp_over`, `weft_over` | Float counts must be one of `2/2`, `2/1`, `3/1`; optional `variant` must agree; `step`, when stated, must be `1`; `direction` is `left`/`right`; declared repeat must be a whole multiple of the structural period `n×n` (`4x4` for `2/2` and `3/1`, `3x3` for `2/1`). |
| `satin` | `repeat`, `move` | Declared repeat must be exactly `5x5` with move `2`, or `8x8` with move `3`; `face` is `warp`/`weft`; optional `variant` must agree. |
| `diamond` | `repeat`, `base` | `base: twill`; twill float/variant/step checks apply; declared repeat must be a whole multiple of `2n×2n` (`8x8` for base `2/2`/`3/1`, `6x6` for `2/1`); optional `block` must equal the base twill period `n` (default `n`). |
| `herringbone` | `repeat`, `base` | Same twill base checks; `block` is the D-11 `block_width` parameter `b` (positive integer, default 4); declared repeat must be a whole multiple of `2b×n` on warp/weft axes (e.g. `8x4` for base `2/2` with `block: 4`). |

Optional fields are never inferred or invented by the compiler: the IR records
only what the program states, plus the derived family/variant names. Generated
dimensions default to the declared repeat and must be whole multiples of it.
The pattern engine enforces the same repeat rules as the semantic analyser and
reports `DSL_SEMANTIC_INVALID_REPEAT` / `PATTERN_INVALID_REPEAT` instead of
silently resizing. The P2 implementation conventions and golden evidence are in
[`p2-pattern-engine.md`](p2-pattern-engine.md).

### 5.4 `constraints`

Typed constraints, each with a rule ID in the normalized IR. Frozen fields:

| Field | Type | Semantics |
|---|---|---|
| `max_float_warp` | quantity in crossings | Maximum warp-over run. |
| `max_float_weft` | quantity in crossings | Maximum weft-over run. |
| `symmetry` | enum | `none`, `vertical`, `horizontal`, `both`, `point` (D-06/Q-15); matrix meaning in `domain-model.md` §4.8. |
| `require_periodic_repeat` | boolean | Periodic/cyclic validation semantics. |
| `max_shafts` | integer `2..24` | Optional cap independent of profile; conflicts with a larger explicit loom target. |
| `max_treadles` | integer `0..24` | Optional cap independent of profile; `0` is valid for a lift-plan-only target. |

The DSL does not accept a bare `symmetry: false`; the typed enum is the
authoritative model (D-06/Q-15).

Conflicting constraints (e.g., `max_float_warp: 2` with a structure whose minimum
warp float is 3, or incompatible symmetry and repeat) are reported as conflicts by
semantic analysis/validation; they are not resolved by declaration order.

### 5.5 `transform`

- Ordered list of named operations with typed parameters. Repeated operations
  are valid and ordered (for example two `mirror: vertical` steps or four
  `rotate: 90` steps); duplicate-name rejection applies to fields inside a
  declaration, not to ordered transform operations.
- R1 operations: `tile`, `mirror`, `rotate`, `reverse`, `offset` with typed
  parameters. Block composition is deferred to v1.1 (D-06).
- Frozen P2 semantics (normative details in `domain-model.md` §5):
  - `tile: WxH` (or `{warp, weft}`) repeats the matrix by integer factors ≥ 1;
  - `mirror: vertical|horizontal|both|point` follows the symmetry table:
    `vertical` reverses columns, `horizontal` reverses rows, `both`/`point`
    reverse both;
  - `rotate: 90|180|270` rotates clockwise in matrix coordinates; 90°/270°
    swap declared-repeat axes and warp/weft yarn systems, and density units
    convert between `ends_per_cm` and `picks_per_cm`;
  - `reverse: warp|weft|both` reverses columns/rows and the affected yarn
    sequence metadata;
  - `offset: WxH` or a bare integer shifts content right/down with wrap-around
    and shifts sequence metadata by the same index mapping.
- Each operation records its axis/value in ordered provenance.
- A transform that cannot preserve declared repeat/symmetry/yarn-sequence
  invariants produces a structured diagnostic (`PATTERN_INVALID_TRANSFORM` or
  `DSL_SEMANTIC_INVALID_*`), never silent clipping or resizing.
- Rotations/mirrors that swap or reverse yarn systems update the artifact's yarn
  metadata (`colours` palette is unchanged; `colour_repeat`/`repeat_sequence`
  follow the index mapping), not just the matrix.
- Post-transform sequence metadata must compose with the declared repeat axis:
  non-empty `colour_repeat`/`repeat_sequence` length divides the axis length or
  the axis length divides the sequence length; otherwise artifact creation
  raises a pattern contract error.

### 5.6 `loom dobby`

- `profile: auto` selects the smallest supported profile that can realize the
  draft, or returns a capability error if none can.
- An explicit profile ID must resolve to a versioned `LoomProfile`.
- `shafts: auto` / `treadles: auto` request automatic sizing; explicit numbers
  impose caps. Auto-selection policy must be deterministic and documented.
- `supports_direct_lift_plan` / `supports_treadle_tie_up` determine whether a
  direct lift plan or treadle realization is required.
- A requested capability the profile lacks is a capability diagnostic, not a
  compile crash.

### 5.7 `metadata`

- Optional labels, notes and provenance labels.
- Must not contain executable content or affect structural validity unless a
  documented rule says so.
- Unknown metadata fields are errors in v1 (D-06/Q-14); metadata never affects
  structural validity. Metadata is validated but excluded from the canonical IR
  document and its hash.

## 6. Type system and semantic rules

- Dimensions: positive integers; repeat dimensions within configured bounds.
- Quantities: number + supported unit; normalized to canonical units; no NaN,
  infinity, negative or unsupported units.
- Strings: length-limited; no interpolation; no path semantics.
- Enums: normalized aliases; unknown values error with valid choices.
- Lists: homogeneous where the schema requires it; bounded length.
- Colour refs: resolve to palette/hex; unknown names error.
- Boundary limits (DR-SEC-001): source ≤ 65,536 characters; value nesting depth
  ≤ 8; list length ≤ 256; map entries ≤ 64. Violations emit
  `DSL_LIMIT_EXCEEDED` and are never partially executed.
- Structure params: validated against the generator registry's schema.
- Loom refs: resolve to a supported profile or explicit auto policy.
- Constraints: typed, unit-valid, conflict-checked.
- Transform compatibility: repeat/dimension/axis checks.
- Unknown fields: error with source span, everywhere in v1 including metadata
  (D-06/Q-14).

## 7. Diagnostics

| Class | Example | Required response |
|---|---|---|
| Lexical | Invalid character, malformed number/dimension | Span, expected token class |
| Syntax | Missing brace, malformed declaration | Span, parser expectation, recovery point |
| Type | String where integer required | Expected/actual types, span |
| Semantic | Unknown structure parameter | Valid parameter names, span |
| Constraint conflict | Repeat cannot satisfy max float/symmetry | Conflicting constraints, explanation |
| Capability | Draft needs more shafts/treadles than profile | Required vs available, stage |
| Version | Unsupported grammar major version | Declared vs supported versions |

Diagnostic envelope (canonical):

```json
{
  "code": "DSL_SEMANTIC_UNKNOWN_PARAMETER",
  "severity": "error",
  "message": "Unknown twill parameter 'balance'.",
  "span": {"start": {"line": 12, "column": 5}, "end": {"line": 12, "column": 19}},
  "expected": ["step", "warp_over", "weft_over", "direction", "repeat", "dimensions"],
  "actual": "balance",
  "stage": "semantic",
  "artifact_hash": null
}
```

Rules:

- Errors block compilation; warnings do not.
- Constraint conflicts are a distinct code/class, not a generic type error.
- Capability errors occur after a valid design/pattern and are reported at the
  draft stage.
- Multiple diagnostics are allowed; deterministic ordering by source span then
  code.
- No stack traces in API responses.

## 8. AST

The AST represents declarations and typed values. It contains no executable
expressions.

```text
Program
  design_id, grammar_version, declarations[]
Declaration
  YarnDecl(system, fields, span)
  StructureDecl(family, variant?, fields, span)
  ConstraintsDecl(fields, span)
  TransformDecl(operations[], span)
  LoomDecl(family, fields, span)
  MetadataDecl(fields, span)
Field
  name, value, span
Value
  String | Integer | Decimal | Quantity | Dimension | Colour | Identifier
  | List | Map | Boolean
```

Every node preserves `span` (start/end line/column/offset), `kind` and normalized
value. The AST is derived from source and may be cached by source hash; it is not
the canonical design artifact. The IR is.

## 9. Compiler pipeline

```text
DSL source
  → lexer (tokens + spans)
  → parser (AST + syntax diagnostics)
  → semantic analysis (registry/type/unit/colour/constraint/loom checks)
  → normalized semantic model
  → IR builder (immutable WeaveIR + canonical hash)
  → diagnostics/report
```

- The compiler is deterministic and model-provider independent.
- It accepts only a parsed, semantically valid program.
- It never executes user/model code or performs I/O beyond its inputs.
- It produces source locations for every diagnostic.
- It does not run the pattern engine. Pattern generation is a separate stage
  consuming the IR (D-04).
- A failed compilation must not create an executable draft (SRS §15.2).

## 10. Canonical IR (D-04)

The SRS §7.4 schema places `interlacement.matrix_ref` in `WeaveIR`, but the
compiler runs before the pattern engine. This design keeps the compiled IR
immutable and moves the generated matrix to a `PatternArtifact`.

Canonical `WeaveIR`:

```text
WeaveIR {
  ir_version: string,
  design_id: string,
  source: {
    grammar_version: string,
    source_hash: string,
    prompt_reference: optional string
  },
  yarn_systems: {
    warp: YarnSystem,
    weft: YarnSystem
  },
  structure: {
    family: string,
    variant: optional string,
    parameters: object,           # typed, canonicalized, parameter echo
    repeat: { warp: int, weft: int },   # declared repeat unit
    transformations: [Transformation]
  },
  interlacement_spec: {           # requested generated region, not generated data
    rows: int,
    columns: int,
    encoding: "warp_over=1"
  },
  constraints: [Constraint],      # sorted by name; duplicate names rejected
  loom_target: {                  # omit the declaration => {auto: true}
    profile: string | null,       # null when auto
    auto: bool,
    ...declared overrides         # e.g. shafts, treadles, reed_width
  },
  provenance: {
    compiler_version: string,
    grammar_version: string,
    assumptions: [string],
    domain_convention: string
  }
}
```

`PatternArtifact` (separate, immutable) carries the generated matrix, declared
repeat, generated dimensions, fundamental repeat, effective parameter echo,
ordered transformation provenance, transformed yarn metadata, warnings,
generator/version and `ir_hash`, plus deterministic `pattern_id` and
`artifact_hash`. The exact canonical document and hash contract is recorded in
[`p2-pattern-engine.md`](p2-pattern-engine.md) and `domain-model.md` §2.2.
`DraftArtifact` and `ValidationReport` link by artifact hash. A `DesignBundle`
manifest links the accepted version set.

### IR invariants

- `ir_version` present and supported.
- Yarn systems/structures/constraints/provenance present.
- Orientation/encoding explicit.
- `structure.repeat` is the declared repeat unit; `interlacement_spec.rows` and
  `.columns` are the requested generated region. `rows`/`columns` must be positive
  integer multiples of the declared repeat; a mismatch is a compile error.
- The declared repeat and generated dimensions are consistent with the structure
  parameters. The fundamental period is not known until the pattern is generated;
  it belongs to `PatternArtifact`, not the IR.
- No generated matrix is required at compile time; if present, it is a separate
  artifact, not part of the IR hash.
- Every draft reference in downstream artifacts resolves to a declared shaft,
  treadle or yarn system.
- IR carries enough provenance to reproduce the generated matrix given the
  generator version and parameters.

### Canonical serialization and hashing (D-10)

- UTF-8 JSON with sorted keys and no insignificant whitespace.
- No timestamps/volatile metadata in the hashed payload.
- Numbers are integers or canonical decimal strings where they affect hashes.
- Artifact hash = SHA-256 over canonical bytes.
- `source_hash`, `ir_hash`, `pattern_hash`, `draft_hash` are recorded and verified
  when loading/reproducing.
- Canonicalization is a library function with golden tests, not ad-hoc `json.dumps`
  calls scattered across modules.

## 11. Versioning

| Version | Meaning | Compatibility rule |
|---|---|---|
| Grammar/language version | Syntax/semantics accepted by parser | Major: reject unsupported; minor: backward-compatible additions |
| IR version | Shape/semantics of `WeaveIR` | Reader supports declared version or rejects clearly |
| Artifact schema version | Pattern/draft/report/event envelopes | Same rule |
| Generator version | Structure formula/implementation | Recorded; output changes require golden update |
| Compiler/validator/simulator version | Deterministic engine behavior | Recorded; replay uses exact versions |
| Loom profile version | Capability set | Recorded with simulation |

R1 must at minimum identify a version and emit a clear unsupported-version
diagnostic. Migration tooling is deferred.

## 12. Compiler CLI (R1 contract)

```text
weave compile <file.weave> --out <dir>     # writes <design_id>.ir.json + hash
weave validate <file.weave>                # prints the diagnostic report JSON
weave print-ir <file.weave>                # prints canonical IR JSON
```

The R1 CLI always emits JSON; a `--format` switch and capability-profile
`--profile` validation arrive with the draft/loom phase. The CLI is a
development/verification surface, not a replacement for the API. It must use the
same core packages and produce the same diagnostics as the API.

## 13. Language risks

- Freezing syntax before the dataset prevents retraining churn (D-06).
- Lark error recovery is limited; source spans and multiple diagnostics need
  explicit tests.
- Unit tokenization can create ambiguity with identifiers; use a closed unit
  vocabulary and test malformed forms.
- The SRS example is not a valid golden program; do not train on it until
  corrected (D-06/Q-04).
- IR/pattern ordering must not be "fixed" by making the IR mutable (D-04).
- Canonical hashing across Windows/Linux requires explicit newline/encoding and
  number rules.
- Grammar extensibility for future structures must not silently accept unknown
  parameters (SRS §5.5).
