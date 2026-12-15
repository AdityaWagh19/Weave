# WEAVE — Language and Intermediate Representation

Status: Proposed language design for R1. The SRS fixes the language's purpose,
required constructs and semantic rules (§5, §7) but explicitly leaves the concrete
syntax to be frozen before dataset generation. This document proposes a surface
syntax and contract; it is not final until D-06 is confirmed and the parser is
tested. The IR contract follows D-04 (immutable compiled design; generated matrix
is a separate artifact).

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

## 2. Proposed surface syntax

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
  float balance explicit. A `weft_over` default may be defined in the frozen
  grammar, but it must not be inferred from the generated dimensions.
- Exact field names, comment syntax and whether `repeat`/`dimensions` use a `WxH`
  token or separate warp/weft fields remain open (D-06).

## 3. Lexical structure (proposed)

| Element | Rule |
|---|---|
| Whitespace | Space, tab, CR/LF; insignificant outside strings. |
| Comments | `//` to end of line; `/* ... */` block comments non-nesting. (Freeze in D-06.) |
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

## 4. Grammar sketch

This is an implementation-oriented sketch, not the final Lark grammar. The P1
task is to freeze it, eliminate conflicts and publish examples.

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

The final grammar should use typed fields rather than a generic `value` where
possible, so the parser can reject wrong types early. For example:

```ebnf
repeat_field     = "repeat", ":", dimension ;
dimensions_field = "dimensions", ":", dimension ;
density_field    = "density", ":", number, density_unit ;
```

Lark guidance (SRS §5.4): prefer LALR(1) for deterministic, fast parsing. Use
Earley only if the frozen grammar cannot be factored without conflicts; document
the reason. Parser error recovery should synchronize at declaration boundaries and
report multiple errors where safe. Do not rely on parser ambiguity resolution as a
language feature.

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
- Density requires a unit (`ends_per_cm`, `picks_per_cm`). Unitless density is an
  error.
- Colour references resolve to the palette or valid `#RRGGBB` literals.
- A `colour_repeat`/`repeat_sequence` length must compose with the repeat; a
  mismatch is a semantic error, not a silent truncation.
- Unknown optional fields produce explicit diagnostics; execution-affecting
  unknown fields are errors (SRS §5.5).

### 5.3 `structure`

- Family name resolves through the generator registry; unknown names are errors.
- Required parameters for that family/variant must be present and typed.
- `repeat` dimensions are positive integers within configured bounds.
- `repeat` is the declared repeat unit; optional `dimensions` requests the
  generated region (defaults to one repeat). Generated dimensions must be whole
  multiples of the repeat; the generator rejects incompatible requests (D-03).
- `variant` may be implicit in the family (e.g., `twill` with parameters) or
  explicit (e.g., `satin` + `face: warp`). The frozen registry decides.
- Parameter names must not be silently ignored. Unknown required/execution-
  affecting fields are errors; unsupported optional metadata may warn.
- The generator may reject a parameter/repeat combination with a diagnostic; it
  must not silently resize (D-03).

### 5.4 `constraints`

Typed constraints, each with a rule ID in the normalized IR. Proposed fields:

| Field | Type | Semantics |
|---|---|---|
| `max_float_warp` | quantity in crossings | Maximum warp-over run. |
| `max_float_weft` | quantity in crossings | Maximum weft-over run. |
| `max_float` | quantity in crossings | Shorthand for both; normalized to separate fields. |
| `symmetry` | enum | `none`, `mirror_warp`, `mirror_weft`, `rotate_180`, or a named combination (freeze names). |
| `require_periodic_repeat` | boolean | Periodic/cyclic validation semantics. |
| `max_shafts` | positive integer | Optional cap independent of profile. |
| `max_treadles` | positive integer | Optional cap independent of profile. |

The final DSL must not use a bare `symmetry: false`; that is insufficient for
the SRS's symmetry requirement (§9.5). A boolean may be accepted only as a
backward-compatible shorthand for `none`/unspecified, not as the authoritative
model.

Conflicting constraints (e.g., `max_float_warp: 2` with a structure whose minimum
warp float is 3, or incompatible symmetry and repeat) are reported as conflicts by
semantic analysis/validation; they are not resolved by declaration order.

### 5.5 `transform`

- Ordered list of named operations with typed parameters.
- Supported operations: tile, mirror, rotate, reverse, offset, block composition
  (R1 subset to be frozen; see domain model §5).
- Each operation records axis/parameters in provenance.
- A transform that cannot preserve declared repeat/symmetry/yarn-sequence
  invariants produces a diagnostic.
- Rotations/mirrors that swap or reverse yarn systems must update the metadata,
  not just the matrix.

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
- Unsupported non-critical metadata may warn; unknown execution-affecting fields
  are errors.

## 6. Type system and semantic rules

- Dimensions: positive integers; repeat dimensions within configured bounds.
- Quantities: number + supported unit; normalized to canonical units; no NaN,
  infinity, negative or unsupported units.
- Strings: length-limited; no interpolation; no path semantics.
- Enums: normalized aliases; unknown values error with valid choices.
- Lists: homogeneous where the schema requires it; bounded length.
- Colour refs: resolve to palette/hex; unknown names error.
- Structure params: validated against the generator registry's schema.
- Loom refs: resolve to a supported profile or explicit auto policy.
- Constraints: typed, unit-valid, conflict-checked.
- Transform compatibility: repeat/dimension/axis checks.
- Unknown mandatory/execution-affecting fields: error; unknown optional metadata:
  warning with source span (do not silently ignore).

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

Diagnostic envelope (proposed):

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

Proposed `WeaveIR`:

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
    variant: string,
    parameters: object,           # typed, canonicalized, parameter echo
    repeat: { warp: int, weft: int },   # declared repeat unit
    transformations: [Transformation]
  },
  interlacement_spec: {           # requested generated region, not generated data
    rows: int,
    columns: int,
    encoding: "warp_over=1"
  },
  constraints: [Constraint],
  loom_target: LoomProfileReference | { auto: true },
  provenance: {
    compiler_version: string,
    grammar_version: string,
    assumptions: [string],
    domain_convention: string
  }
}
```

`PatternArtifact` (separate, immutable) carries the generated matrix, repeat,
fundamental repeat, generator/transform provenance and `ir_hash`. `DraftArtifact`
and `ValidationReport` link by artifact hash. A `DesignBundle` manifest links the
accepted version set.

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

## 12. Compiler CLI (proposed)

```text
weave compile <file.weave> --out <dir> --format json
weave validate <file.weave> --profile <profile-id>
weave print-ir <file.weave>
```

The CLI is a development/verification surface, not a replacement for the API. It
must use the same core packages and produce the same diagnostics as the API.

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
