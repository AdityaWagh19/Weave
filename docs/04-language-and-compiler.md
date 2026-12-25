# 04 — Language, Compiler, Validation and Drafting

Status: R1 language and IR contract (grammar v1.0 and IR boundary confirmed
2026-12-15, D-06/D-04), P3 validation and P4 drafting implementation contracts,
P5 simulation rule execution, and the P6 language gateway including the
creative layer extension (D-18/D-19). Textile expected values remain provisional
pending DR-01..DR-10 domain review (deferred, D-22). Architecture context is in
[02-architecture.md](02-architecture.md); decisions in
[03-implementation-review.md](03-implementation-review.md); test evidence in
[05-evaluation-and-testing.md](05-evaluation-and-testing.md).

## 1. Goals and non-goals

Goals:

- Declarative and readable by a textile-literate user.
- Deterministic to parse; no ambiguity dependent on parser preference.
- Typed declarations for yarns, structures, repeats, constraints, transforms and
  loom targets.
- Source spans on every token/AST node so diagnostics identify exact text.
- Versioned grammar; unsupported major versions rejected explicitly.
- Expressive enough for the R1 structure registry, not a general programming
  language.

Non-goals:

- Host-language expressions, loops, functions, imports, file I/O, shell,
  templates or reflection.
- Defining textile structures by unstructured prose or free-form metadata.
- Encoding generated matrices or draft instructions in the DSL (the DSL is
  design source; matrices/drafts are compiled artifacts).
- A stable syntax for all future structures; new structures extend the registry
  and grammar in a versioned way.

## 2. Frozen surface syntax v1.0 (D-06)

The SRS example is illustrative only. The corrected typed reference program is:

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

Key corrections relative to the SRS example:

- `repeat: 4x4` is the declared repeating tile; `dimensions: 8x8` is the
  requested generated region. Standard 2/2 twill has a 4×4 fundamental repeat;
  8×8 is a valid expansion (D-03). The SRS `step: 2` is not standard 2/2 twill
  under the formula.
- `warp_over: 2` replaces ambiguous `balance: 2/2`; `weft_over: 2` makes balance
  explicit. Both are required for twill in v1 and are not inferred from
  generated dimensions.
- Derived structures declare `base: twill`. Herringbone uses the DSL field
  `block` for D-11's `block_width` (default 4 at generation time; unstated
  optional parameters are not invented by the compiler).
- Field names, comment syntax and the `WxH` token are frozen in D-06. Unknown
  fields are errors in v1, including inside metadata (Q-14).

### 2.1 Lexical structure

| Element | Rule |
|---|---|
| Whitespace | Space, tab, CR/LF; insignificant outside strings |
| Comments | `//` to end of line; `/* ... */` non-nesting block comments |
| Identifiers | `[A-Za-z_][A-Za-z0-9_]*`; lowercase keywords are reserved |
| Strings | Double-quoted UTF-8 with `\"`, `\\`, `\n`, `\t`, `\uXXXX`; no interpolation |
| Integers | Decimal digits; no leading `+`; negative numbers rejected for dimensions |
| Decimals | `digits '.' digits`; no exponent unless explicitly supported; source lexeme preserved |
| Dimensions | `WxH` token (e.g. `8x8`); both positive integers; `4 x 4` is a syntax error |
| Units | Identifier suffix on a numeric literal, e.g. `24 ends_per_cm`, `4 crossings` |
| Colours | Palette key identifier or `#RRGGBB` literal (normalised lowercase) |
| Punctuation | `{ } [ ] ( ) : , ;` as required by the grammar |

Ambiguity rules:

- `2/2` is not a numeric literal. Ratios are quoted strings or typed fields
  (`warp_over`/`weft_over`); there is no ad-hoc arithmetic parsing.
- Frozen unit vocabulary (D-06): `cm`, `ends_per_cm`, `picks_per_cm`, `tex`,
  `denier` (normalised to tex), `crossings`. Imperial units and other suffixes
  are syntax errors; a bare integer is a type error where a quantity is required.
- Frozen palette keys (Q-08): `black`, `white`, `grey`, `red`, `orange`, `yellow`,
  `green`, `blue`, `navy`, `purple`, `brown`, `gold`, `beige`, `cream`.
  Unknown palette keys are semantic errors.

### 2.2 Grammar sketch

The normative Lark grammar is `packages/dsl/src/weave_dsl/grammar.lark`. It
compiles as **LALR(1) with zero conflicts** and a contextual lexer. `field:
value` is parsed generically so unknown fields can be reported with their own
name, span and expected list.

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
metadata_field   = identifier, ":", value, [";"] ;

value            = string | number | quantity | dimension | colour
                 | identifier | list | map | boolean ;
list             = "[", [ value, {",", value} ], "]" ;
map              = "{", [ identifier, ":", value,
                     {",", identifier, ":", value} ], "}" ;
```

Grammar v1.0 deliberately keeps fields generic; wrong types and unknown names are
rejected in semantic analysis with `expected`, `actual` and spans. The parser
stops at the first syntax error (P1 limitation); multiple semantic diagnostics
are collected and sorted deterministically by source span then code. Parser
ambiguity is never a language feature.

### 2.3 Declaration semantics

**`weave`** — unique design identifier string plus grammar/language version
string. The design identifier is not a filesystem path and is not trusted as
one. The version is the grammar version, not the design revision. `1.x` is
accepted; malformed or non-1 major versions are rejected. Design versioning
belongs to persistence.

**`yarn warp` / `yarn weft`** — one of each in R1. Density requires
`ends_per_cm` for warp or `picks_per_cm` for weft; unitless or wrong-system
units are errors. Colour refs resolve to palette or `#RRGGBB`. `colour_repeat`
and `repeat_sequence` entries must reference listed colours and their lengths
must compose with the declared repeat on that yarn's axis (one divides the
other); empty sequences and mismatches are semantic errors, never silently
truncated. Unknown fields are errors.

**`structure`** — family resolves through the generator registry; unknown names
error. Required parameters for the family/variant must be present and typed.
`repeat` is the declared repeat unit; optional `dimensions` default to one
repeat and must be whole multiples. Unknown fields error (D-06). The generator
may reject parameter/repeat combinations and must not silently resize (D-03).
Implemented v1 rules:

| Family | Required fields | Validation |
|---|---|---|
| `plain` | `repeat` | Variant `plain` optional; repeat even on both axes and ≥ `2x2` |
| `basket` | `repeat` | Variant `2/2`; repeat whole multiple of `4x4`; block size fixed 2×2 |
| `twill` | `repeat`, `warp_over`, `weft_over` | Counts `2/2`, `2/1`, `3/1`; optional `variant` agrees; `step` if stated must be `1`; `direction` is `left`/`right`; repeat multiple of structural `n×n` (4×4, 3×3, 4×4) |
| `satin` | `repeat`, `move` | Exactly `5x5` move `2`, or `8x8` move `3`; `face` `warp`/`weft`; optional `variant` agrees |
| `diamond` | `repeat`, `base` | `base: twill`; twill checks apply; repeat multiple of `2n×2n`; optional `block` must equal `n` (default `n`) |
| `herringbone` | `repeat`, `base` | Same twill base checks; `block` `b` positive integer default 4; repeat multiple of `2b×n` |

Optional parameters are not inferred or invented by the compiler; IR records
what the program states plus derived family/variant names. The pattern engine
enforces the same repeat rules and reports `DSL_SEMANTIC_INVALID_REPEAT` /
`PATTERN_INVALID_REPEAT` instead of resizing.

**`constraints`** — typed fields: `max_float_warp` and `max_float_weft`
(quantity in crossings), `symmetry` (`none`, `vertical`, `horizontal`, `both`,
`point`; D-06/Q-15), `require_periodic_repeat` (boolean), optional `max_shafts`
(integer 2..24), optional `max_treadles` (integer 0..24; `0` is valid for a
lift-plan-only target). Bare `symmetry: false` is not accepted. Conflicting
constraints (for example a float cap below a structure's proven minimum, or
incompatible symmetry and repeat) are reported as conflicts by semantic
analysis/validation rather than resolved by declaration order.

**`transform`** — ordered list of named operations, with repeats allowed.
Frozen operations are `tile`, `mirror`, `rotate`, `reverse` and `offset` (matrix
semantics in [02-architecture.md](02-architecture.md) §4.5). Each operation
records axis/value in ordered provenance. Any transform that cannot preserve the
declared repeat, symmetry or yarn-sequence invariants emits structured
diagnostics (`PATTERN_INVALID_TRANSFORM` or `DSL_SEMANTIC_INVALID_*`), never
silent clipping/resizing. Rotations/mirrors that swap or reverse yarn systems
update sequence metadata, not just matrix cells. Block composition is deferred
to v1.1.

**`loom dobby`** — `profile: auto` selects the deterministic smallest supported
profile that can realize the draft (capability error if none); an explicit
profile ID must resolve to a versioned `LoomProfile`. `shafts: auto`/`treadles:
auto` request automatic sizing; explicit integers impose caps. Capability gaps
are diagnostics, not compile crashes.

**`metadata`** — optional labels, notes and provenance labels. Must not contain
executable content and never affects structural validity. Unknown fields are
errors in v1. Metadata is validated but excluded from canonical IR and its hash.

### 2.4 Type system and bounds

- Dimensions are positive integers within configured bounds.
- Quantities require a supported unit and normalise to canonical units; no NaN,
  infinity, negative values or unsupported units.
- Strings are length-limited and non-interpolating with no path semantics.
- Enums normalise aliases; unknown values error with valid choices.
- Lists are homogeneous and bounded; colour refs resolve to palette/hex.
- Source size ≤ 65,536 characters; value nesting depth ≤ 8; list length ≤ 256;
  map entries ≤ 64. Violations emit `DSL_LIMIT_EXCEEDED`; no partial execution.
- Structure parameters are validated against the generator registry schema, loom
  refs against supported profiles/auto policy, and constraints are unit-valid and
  conflict-checked.
- Unknown fields always error with a source span in v1.

### 2.5 Diagnostics

| Class | Example | Required response |
|---|---|---|
| Lexical | Invalid character, malformed number/dimension | Span, expected token class |
| Syntax | Missing brace, malformed declaration | Span, parser expectation, recovery point |
| Type | String where integer required | Expected/actual types, span |
| Semantic | Unknown structure parameter | Valid parameter names, span |
| Constraint conflict | Repeat cannot satisfy float/symmetry | Conflicting constraints and explanation |
| Capability | Draft needs more shafts/treadles than profile | Required vs available, stage |
| Version | Unsupported grammar major version | Declared vs supported versions |

Canonical diagnostic envelope:

```json
{
  "code": "DSL_SEMANTIC_UNKNOWN_PARAMETER",
  "severity": "error",
  "message": "Unknown twill parameter 'balance'.",
  "span": {
    "start": {"line": 12, "column": 5},
    "end": {"line": 12, "column": 19}
  },
  "expected": ["step", "warp_over", "weft_over", "direction", "repeat", "dimensions"],
  "actual": "balance",
  "stage": "semantic",
  "artifact_hash": null
}
```

Errors block compilation; warnings do not. Constraint conflicts have a distinct
code/class. Capability errors occur after a valid design/pattern and are
reported at the draft stage. Multiple diagnostics are ordered deterministically;
API responses never contain stack traces.

### 2.6 AST overview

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

Every node preserves a span (start/end line, column, offset), kind and
normalised value. The AST is derived from source and cacheable by source hash; it
is not the canonical design artifact — the IR is.

## 3. Compiler pipeline, canonical IR and CLI

### 3.1 Pipeline (D-04)

```text
DSL source
  → lexer (tokens + spans)
  → parser (AST + syntax diagnostics)
  → semantic analysis (registry/type/unit/colour/constraint/loom checks)
  → normalised semantic model
  → IR builder (immutable WeaveIR + canonical hash)
  → diagnostics/report
```

The compiler is deterministic and provider-independent. It accepts only parsed,
semantically valid programs, never executes user/model code, never performs I/O
beyond its inputs, emits source locations on every diagnostic, and does not run
the pattern engine (pattern generation is separate, consuming IR). A failed
compilation never produces an executable draft.

### 3.2 Canonical WeaveIR

The SRS put `matrix_ref` in `WeaveIR`, but the compiler runs before the pattern
engine. The IR is therefore immutable and contains the requested interlacement
specification, while the generated matrix lives in `PatternArtifact`.

```text
WeaveIR {
  ir_version: string,
  design_id: string,
  source: {
    grammar_version: string,
    source_hash: string,
    prompt_reference: optional string
  },
  yarn_systems: { warp: YarnSystem, weft: YarnSystem },
  structure: {
    family: string,
    variant: optional string,
    parameters: object,             # typed, canonicalised parameter echo
    repeat: { warp: int, weft: int },
    transformations: [Transformation]
  },
  interlacement_spec: {             # requested generated region, not data
    rows: int,
    columns: int,
    encoding: "warp_over=1"
  },
  constraints: [Constraint],        # sorted by name; duplicates rejected
  loom_target: {                    # omitted declaration => {auto: true}
    profile: string | null,
    auto: bool,
    ...declared overrides
  },
  provenance: {
    compiler_version: string,
    grammar_version: string,
    assumptions: [string],
    domain_convention: string
  }
}
```

IR invariants: `ir_version` present and supported; yarn systems, structure,
constraints and provenance present; orientation/encoding explicit;
`structure.repeat` is the declared repeat unit and `interlacement_spec` gives the
requested generated region, which must be a positive integer multiple of the
declared repeat; declared repeat/dimensions stay consistent with structure
parameters; the fundamental period is not known until generation and belongs to
`PatternArtifact`; no generated matrix is part of the IR hash; downstream draft
references resolve to declared shafts/treadles/yarn systems; provenance suffices
to reproduce the matrix given generator version and parameters.

### 3.3 Pattern artifact boundary and hashing

`PatternArtifact` is separate and immutable. It holds the generated matrix,
declared repeat, generated dimensions, fundamental repeat, effective parameter
echo, ordered transform provenance, transformed yarn metadata, warnings,
generator/version and `ir_hash`, plus deterministic `pattern_id` and
`artifact_hash`. `DraftArtifact` and `ValidationReport` link by artifact hash;
`DesignBundle` links accepted version sets. Canonicalisation rules are in
[02-architecture.md](02-architecture.md) §5.3: sorted compact UTF-8 JSON, no
timestamps/volatile data, SHA-256 over canonical identity bytes, ID prefix plus
24 hex characters, verification on load.

### 3.4 Versioning and CLI

| Version | Meaning | Compatibility rule |
|---|---|---|
| Grammar/language | Syntax/semantics accepted by parser | Major rejected if unsupported; minor backward-compatible |
| IR | Shape/semantics of WeaveIR | Reader supports declared version or rejects clearly |
| Artifact schema | Pattern/draft/report/event envelopes | Same rule |
| Generator | Structure formula/implementation | Recorded; changes require golden updates |
| Compiler/validator/simulator | Deterministic engine behaviour | Recorded; replay uses exact versions |
| Loom profile | Capability set | Recorded with simulation |

R1 must identify a version and emit a clear unsupported-version diagnostic;
migration tooling is deferred.

```text
weave compile <file.weave> --out <dir>   # writes <design_id>.ir.json + hash
weave validate <file.weave>              # prints diagnostic report JSON
weave print-ir <file.weave>              # prints canonical IR JSON
```

The CLI always emits JSON in R1 and uses the same core packages/diagnostics as
the API; it is a development/verification surface, not a replacement for the API.

## 4. Validation engine (`weave-validation`)

### 4.1 Model and deterministic execution (P3)

Validation runs deterministic rules over immutable artifacts. Each rule has a
stable ID, severity, scope, parameters, algorithm and diagnostic format, and is
composable and independently testable.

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
- **valid** if there are no errors, at least one applicable rule ran (or a
  documented no-op rule set), and no inconclusive finding exists.
- **inconclusive** if no rule errored but a rule could not decide within bounds,
  or the configured rule set could not establish the property.
- Warnings/info do not make a report invalid. A failed validator must never
  produce success.

Deterministic execution contract:

- `ValidationContext` carries artifact data, constraints, encoding, profile/draft
  facts as required; rules are immutable/stateless.
- Registry selects applicable rules by scope (`pattern`, `draft`, `simulation`)
  and sorts by `rule_id`.
- Findings are sorted by `(rule_id, first coordinate pick, first coordinate end,
  message)`; findings without coordinates sort after coordinate findings of the
  same rule. `rules_evaluated` is a sorted duplicate-free tuple.
- A rule exception becomes a `VAL-*` error finding under that rule's ID with
  `evidence.failure = "rule-exception"` or `"rule-contract"`. Malformed or
  contradictory constraint documents passed through the IR path produce an
  invalid report under internal `VAL-SYS-001` (`category="system"`), never an
  exception-as-valid.
- An empty applicable rule set yields `inconclusive` (`ok = false`).
- Bounds: each finding keeps at most `max_coordinates` (default 64) coordinates
  but preserves `total_occurrences` and omitted count; each rule emits at most
  `max_findings_per_rule` (default 256) findings plus a deterministic
  `finding-bound` summary carrying the severity/inconclusive status of omitted
  findings.
- Rule IDs match `^VAL-[A-Z]{3,8}-[0-9]{3}$`. The rule-set snapshot (version,
  category, scope, severity, parameters of every rule) is hashed into
  `rule_set_hash`.

P3 implements **14 pattern-scope rules** (`VAL-MAT-*`, `VAL-REP-*`, `VAL-FLT-*`,
`VAL-SYM-*`, `VAL-CON-001`). P4 adds nine draft/loom rules in
`rules/draft_checks.py` via `default_draft_rules()` / `DEFAULT_DRAFT_REGISTRY`; P5
adds three simulation rules in `rules/simulation_checks.py` via
`default_simulation_rules()` / `DEFAULT_SIMULATION_REGISTRY`. The frozen
`DEFAULT_REGISTRY` deliberately remains pattern-only so P3 golden report hashes
stay unchanged; validating draft scope with it yields `inconclusive`. The
simulation rule-set hash is
`49ca8b46a7beb4ac1d9c90f62d462a1d1a19b39b5d31b7be7c6742c45b2219c4`.

### 4.2 Full rule catalogue

| Rule ID | Category | Scope | Check | Default severity |
|---|---|---|---|---|
| `VAL-MAT-001` | Matrix | pattern | Dimensions positive, within bounds, match declaration | error |
| `VAL-MAT-002` | Matrix | pattern | Values exactly `0`/`1`; no null/NaN/inf | error |
| `VAL-MAT-003` | Matrix | pattern | Encoding/orientation metadata present and supported | error |
| `VAL-REP-001` | Repeat | pattern | Expanded matrix is exact tiling of declared repeat | error |
| `VAL-REP-002` | Repeat | pattern | Fundamental period (if enabled) is consistent | info/warning |
| `VAL-REP-003` | Repeat | pattern | Declared repeat compatible with generator/metadata | error/inconclusive |
| `VAL-FLT-001` | Float | pattern | Warp float runs ≤ `max_float_warp` (linear) | error |
| `VAL-FLT-002` | Float | pattern | Weft float runs ≤ `max_float_weft` (linear) | error |
| `VAL-FLT-003` | Float | pattern | Cyclic boundary runs handled per mode | error |
| `VAL-SYM-001` | Symmetry | pattern | `horizontal` mode: `mirror_warp` (reverse rows) | error |
| `VAL-SYM-002` | Symmetry | pattern | `vertical` mode: `mirror_weft` (reverse columns) | error |
| `VAL-SYM-003` | Symmetry | pattern | `point` mode: rotate 180° | error |
| `VAL-SYM-004` | Symmetry | pattern | `both` mode: both reflections | error |
| `VAL-CON-001` | Conflict | pattern | Known constraint conflict classes | error/info |
| `VAL-DRF-001` | Draft | draft | Every shaft reference exists | error |
| `VAL-DRF-002` | Draft | draft | Every treadle reference exists | error |
| `VAL-DRF-003` | Draft | draft | Every warp end has exactly one threading | error |
| `VAL-DRF-004` | Draft | draft | Every pick resolves to a legal lift set | error |
| `VAL-DRF-005` | Draft | draft | Reconstructed matrix equals source | error |
| `VAL-LOOM-001` | Capability | draft | Shaft count within profile bounds | error |
| `VAL-LOOM-002` | Capability | draft | Treadle count within profile bounds (if used) | error |
| `VAL-LOOM-003` | Capability | draft | Profile supports required operations and empty lifts | error |
| `VAL-LOOM-004` | Capability | draft | Configured heddle/reed/max-pick/repeat limits | error |
| `VAL-SIM-001` | Simulation | simulation | Legal phase transitions only; faults are errors | error |
| `VAL-SIM-002` | Simulation | simulation | Pick/event sequence and count consistent with draft | error |
| `VAL-SIM-003` | Simulation | simulation | Final simulated matrix equals expected matrix | error |

### 4.3 Matrix and repeat validation

- `VAL-MAT-001` verifies positive dimensions, rectangular row strings matching
  the declared shape, and configured bounds (`max_dimension_warp`/
  `max_dimension_weft`, default 256).
- `VAL-MAT-002` checks both canonical cells and raw row strings so corrupt
  matrices cannot hide invalid characters; findings report a bounded coordinate
  sample, first invalid coordinate and total count.
- `VAL-MAT-003` requires canonical encoding `warp_over=1` on the context and,
  when present, on the matrix.
- `VAL-REP-001` rejects dimensions that are not whole multiples of the declared
  repeat, then compares every cell against `matrix[pick % weft, end % warp]`,
  reporting first mismatch tuple (`coordinate`, `expected`, `actual`, `source`),
  bounded coordinates and `mismatch_count`/`omitted_coordinates`.
- `VAL-REP-002` checks the recorded `fundamental_repeat` (controllable with
  `check_fundamental`): a smaller computed period dividing the recorded period is
  `info`; an inconsistent recorded period is `warning`; both keep status valid.
- `VAL-REP-003` requires the computed fundamental period to divide the declared
  repeat and enforces the frozen per-family structural repeat compatibility
  (plain even ≥ 2×2; basket multiple of 4×4; twill multiple of `n×n`; satin
  exactly `n×n`; diamond multiple of `2n×2n` with `block == n`; herringbone
  multiple of `2b×n`, default `b = 4`). Generator metadata is interpreted in
  pre-transform orientation: ordered 90°/270° rotations swap repeat axes. Unknown
  families/variants yield `inconclusive` with a reason, never a guess.

### 4.4 Float validation

Definitions follow D-02 (see [02](02-architecture.md) §4.6). Implementation
mapping:

- `VAL-FLT-001`: linear warp float violations with `max_float_warp`; inactive
  when boundary is `cyclic`.
- `VAL-FLT-002`: linear weft float violations with `max_float_weft`; inactive
  when boundary is `cyclic`.
- `VAL-FLT-003`: cyclic warp/weft float violations for any configured limit;
  inactive when boundary is `linear`.
- `boundary = both` is the default and runs both scopes separately;
  `require_periodic_repeat = true` upgrades `linear` to `both` before evaluation,
  and the effective boundary is recorded in the report.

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

Weft rows run on `0` instead of `1`. Cyclic mode processes the sequence twice or
computes prefix/suffix runs, caps reported length at the cycle size `n`, and
records whether the run wraps. A uniform column/row has cyclic length `n`, not
`2n`. Every float finding records the first violating coordinate (the
`(K+1)`-th crossing, wrapping modulo axis length in cyclic scope), the full
inclusive span, `boundary_crossing`, evidence (`constraint`, `direction`,
`boundary`, `length`, `limit`, `wraps`, `first_violating_coordinate`, `span`),
`expected <= K` and `actual = run length`.

Boundary cases required in tests: run exactly `K` valid; `K+1` invalid at the
`(K+1)`-th coordinate; cyclic run spanning the seam; uniform column/row length
`n`; expanded tiling seam not crossing the fundamental boundary; independent
warp/weft limits.

### 4.5 Symmetry validation

| Mode | Rule | Operation | Comparison |
|---|---|---|---|
| `horizontal` | `VAL-SYM-001` | `mirror_warp` (reverse rows) | `M[j,i] == M[P-1-j,i]` |
| `vertical` | `VAL-SYM-002` | `mirror_weft` (reverse columns) | `M[j,i] == M[j,E-1-i]` |
| `point` | `VAL-SYM-003` | rotate 180° | `M[j,i] == M[P-1-j,E-1-i]` |
| `both` | `VAL-SYM-004` | both reflections | both identities hold |
| `none` | — | no symmetry constraint | no symmetry rule fires |

All modes are defined for odd and even dimensions: reversing maps the centre
row/column of an odd dimension to itself (a fixed point that cannot mismatch);
no centre is dropped. A matrix that fails the requested mode is an error in the
symmetry rule and also a `symmetry-incompatibility` conflict in `VAL-CON-001`.
Findings include the first mismatching `{coordinate, counterpart}` pair, a
bounded list of unique mismatching coordinates sorted by `(pick, end)`,
`mismatch_count` and `omitted_coordinates`; `both` mode deduplicates
coordinates across reflections. Reports state the exact transform string and
mode/operation evidence so "symmetry" is never a generic claim.

### 4.6 Constraint conflict detection (`VAL-CON-001`)

R1 detects documented conflict classes deterministically; it is not a general
SAT solver. Evidence `class` identifies each:

| Evidence class | Trigger | Outcome |
|---|---|---|
| `contradictory-constraints` | Contradictory constraint record (two different maxima for one name) | error |
| `float-minimum` | Float cap below proven structural minimum: plain (1,1), basket (2,2), twill 2/2 (2,2), 2/1 (2,1), 3/1 (3,1), satin 5-end/8-end warp face (n-1,1) / weft face (1,n-1) | error |
| `float-minimum-undecidable` | Generator metadata names family/variant without a proven structural minimum while a float limit is set | info + inconclusive with reason and decision bound |
| `symmetry-incompatibility` | Requested symmetry does not hold | error with bounded mismatches and decision bound |
| `repeat-tiling` | Non-exact tiling or fundamental/declared incompatibility | error with diagnostics, declared/fundamental/dimensions and decision bound |
| `shaft-cap` / `treadle-cap` | `max_shafts`/`max_treadles` below required distinct column signatures / distinct lift sets | error with required/limit/decision bound; `max_treadles = 0` means disabled and never conflicts |
| `yarn-sequence-length` | Non-empty colour/repeat sequence length neither divides nor is a multiple of declared repeat axis | error with system/sequence/length/axis/decision bound |
| `colour-sequence-membership` | `colour_repeat` references a colour absent from the yarn palette | error with missing/listed colours and decision bound |

Proven conflicts make the report invalid with implicated constraint IDs and an
explanation. Undecidable checks yield `inconclusive` with the bound recorded,
never a false "conflict-free" claim. Without generator metadata, float-minimum
conflicts are not claimed while actual float rules still evaluate the matrix.
Bounded search for satisfying patterns is not required for R1; correction search
is out of R1 (D-15/Q-18).

### 4.7 Draft and loom validation (P4)

Draft-scope rules live in `draft_checks.py`; the frozen `rules/draft.py` remains
contract-only. `DEFAULT_DRAFT_REGISTRY` contains the nine draft/loom rules.
`ValidationContext` for draft scope supplies the source matrix, draft artifact
hash and the canonical draft document. Rules are defensive: missing/malformed
fields produce error findings, never rule exceptions or false validity.
Validating a draft against the pattern-only `DEFAULT_REGISTRY` remains
`inconclusive`. `verify_draft(draft, pattern)` returns an immutable P3-style
report with `scope="draft"`, `artifact_hash = draft.artifact_hash()` and the
draft rule-set hash. `draft.pattern_hash` must equal `pattern.artifact_hash()`;
a parent-hash mismatch yields an invalid report under internal `VAL-SYS-001`
(`evidence.failure = "parent-hash-mismatch"`). `ensure_draft_valid` and the
generation pipeline raise `DraftVerificationError` carrying the report whenever
verification is not valid; invalid/inconclusive reports block simulation.

Implemented checks:

- `VAL-DRF-001` — every shaft reference in `threading`, `lift_plan` and `tie_up`
  exists in `1..shaft_count` (declared or derived from max positive reference).
  Non-positive/out-of-range/malformed counts produce bounded findings.
- `VAL-DRF-002` — `tie_up` and `treadling` are supplied together or both absent
  (direct-only). When used, `tie_up` is a non-empty mapping with canonical
  contiguous 1-based treadle keys `"1".."N"`; every `treadling` entry references a
  tie-up treadle and every tie-up treadle is used. Missing/incomplete/malformed
  pairs and unused treadles are findings.
- `VAL-DRF-003` — threading is a dense integer sequence of exactly
  `pattern.columns` entries; missing/extra entries are reported with bounded
  index samples/counts.
- `VAL-DRF-004` — `lift_plan` has exactly `pattern.rows` lift sets, each unique
  shaft IDs in ascending canonical order; empty lift sets are illegal unless
  `loom_profile.supports_empty_lift_sets` is true. With treadle realization,
  `treadling` has one treadle per pick, references existing treadles, and
  `tie_up[treadling[pick]] == lift_plan[pick]` (one treadle per pick, D-05).
- `VAL-DRF-005` — reconstruction derives `R[j,i] = 1` iff
  `threading[i] in lift_plan[j]`; when tie-up/treadling are present it derives
  lift sets from `tie_up[treadling[j]]` (`evidence.source = "treadle_tie_up"`),
  otherwise direct lift plan (`"direct_lift_plan"`). Unresolvable/malformed
  realizations are errors. Dimensions must match the source matrix before
  row-major cell comparison. Mismatches record bounded coordinates,
  `total_occurrences`, `evidence.mismatch_count`, omitted count, source and
  `first_mismatch = {pick, end, expected, actual}`. Any mismatch blocks
  simulation; visual checks never substitute for comparison.
- `VAL-LOOM-001` — shaft count within `loom_profile.min_shafts..max_shafts`.
- `VAL-LOOM-002` — treadle count within `min_treadles..max_treadles` when
  treadle realization is used; direct-only passes even with `max_treadles = 0`.
- `VAL-LOOM-003` — direct-only requires `supports_direct_lift_plan`;
  tie-up/treadling requires `supports_treadle_tie_up`; incomplete pairs are
  findings; empty lift sets require `supports_empty_lift_sets = true`.
- `VAL-LOOM-004` — configured limits: max picks (larger of pattern rows and
  lift-plan length), max repeat warp/weft, heddle load per shaft when configured,
  reed width vs profile when both supplied, malformed threading/reed metadata.
  Unconfigured optional limits are not enforced.
- Missing/malformed `loom_profile` produces error findings with
  `evidence.failure = "profile-unavailable"` and variants, never exceptions.

### 4.8 Simulation validation (P5)

`VAL-SIM-001..003` live in `simulation_checks.py`; their registry hash is
`49ca8b46a7beb4ac1d9c90f62d462a1d1a19b39b5d31b7be7c6742c45b2219c4`. Simulation
payloads contain ordered logical event documents, final matrix/hash and result
identity; the context supplies the canonical draft payload and expected pattern
matrix. Missing/malformed fields produce error findings.

- `VAL-SIM-001` validates event types/operations, exact six-operation ordering,
  legal `from_phase`/`to_phase` transitions and phase payload consistency;
  operation events after completion/fault (without reset) and any `fault` event
  are errors; reset restarts validation.
- `VAL-SIM-002` validates positive consecutive duplicate-free sequence numbers
  starting at 1, consistent simulation IDs, operation/pick-index sequence,
  complete pick cycles, and completed pick count against `draft.lift_plan`
  (handling reset restarts).
- `VAL-SIM-003` compares `simulation.final_matrix` cell-by-cell with the expected
  matrix, reporting shape errors or bounded mismatch coordinates,
  `first_mismatch`, `mismatch_count`, `omitted_coordinates` and
  `total_occurrences`. All rules are defensive.

`SimulationResult.verification` is an immutable `ValidationReport` with
`scope="simulation"` and `artifact_hash=simulation_hash`; any fault or mismatch
makes it invalid, and only a completed, matching result with a valid report has
`ok = true`.

### 4.9 ValidationReport schema, bounds and hashing

```text
ValidationReport {
  artifact_type: "validation_report",
  schema_version: "1.0",
  report_id: "val_<24 hex>",
  report_hash: "<sha256>",
  artifact_hash: "<sha256>",
  scope: "pattern"|"draft"|"simulation",
  status: "valid"|"invalid"|"inconclusive",
  summary: {errors, warnings, info, inconclusive, total},
  findings: [{
    rule_id, category, severity: "error"|"warning"|"info",
    message, expected: [string], actual: string|null,
    coordinates: [{pick, end}],
    span: {start: {pick,end}, end: {pick,end}} | null,
    boundary_crossing: boolean,
    evidence: object,
    suggested_action: string|null,
    inconclusive: boolean,
    total_occurrences: int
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

- Report identity hashes all fields except `report_id`, `report_hash` and
  `created_at`; `report_id = "val_" + hash[:24]`. Identical findings/configuration
  produce the same identity regardless of timestamp.
- `from_document` rejects unknown/missing fields, wrong types/versions,
  tampered summaries/hashes/status and non-canonical rule IDs; `verify()`
  recomputes identity and status so reloading cannot turn invalid/inconclusive
  into success.
- `created_at` is optional metadata excluded from hashing. Reports link to the
  artifact via `artifact_hash` and never embed matrix payloads.
- `to_document()`/`canonical_json()` are machine-readable;
  `human_summary()`/`render_human_summary()` produce deterministic explanations
  with status, summary, rules, bounded coordinates, spans, evidence and
  suggested actions.
- Findings sorting, coordinate bounds (64) and per-rule finding bounds (256)
  preserve full counts and decision bounds for reproducibility.

### 4.10 Correction engine (deferred, D-15)

The correction engine is not implemented in R1: no correction module, API, UI
placeholder or route (D-15/Q-18). The project owner waived SRS §19.1 inclusion
for R1 on 2026-12-15. If reopened after R1 gates, it must be a separate module
that never mutates the original artifact, generates bounded candidate
transformations/parameter changes, re-runs the full validator, ranks only
hard-constraint-satisfying candidates, preserves declared invariants unless the
user permits relaxation, shows which properties changed, recompiles/revalidates
every accepted correction, bounds search iterations/time with a documented
objective, and never silently relaxes hard constraints. It is not part of
A1–A8 acceptance.

## 5. Draft generation (`weave-drafts`, D-05)

### 5.1 Modules and inputs/outputs

| Module | Responsibility |
|---|---|
| `threading.py` | Deterministic column-signature grouping and heddle splits |
| `lift_plan.py` | Canonical per-pick lift plan and empty-lift detection |
| `treadles.py` | Distinct lift sets, one-treadle-per-pick tie-up/treadling |
| `profiles.py` | Versioned seeded profiles, explicit/auto selection |
| `artifact.py` | Immutable canonical DraftArtifact and hash/version contract |
| `options.py` | `DraftOptions` and minimal `ReedMetadata` |
| `generation.py` | `generate_draft` / `build_draft` orchestration and capability preflight |
| `verification.py` | Draft-scope ValidationReport via P3 rules |
| `errors.py` | Draft error hierarchy and machine-readable capability errors |
| `cli.py` | `weave-draft` CLI: source/pattern + profile → draft + verification report |

Inputs are a `PatternArtifact`, a `LoomProfile` object/ID/document or `"auto"`/
`None`, and `DraftOptions`:

- `realization`: `"auto"` (default), `"direct_lift_plan"` or
  `"treadle_tie_up"`.
- `reed`: optional `ReedMetadata`/JSON with `beat_up_enabled` (bool, default
  true), `pick_progression` (only `"sequential"` in R1) and optional positive
  integer `reed_width_mm`. Generated drafts default to `ReedMetadata()`; R1 does
  not model physical reed-width mechanics or tension.

Canonical draft document fields: `artifact_type="draft"`, `schema_version="1.0"`,
`draft_id`, `draft_hash`, `pattern_id`, `pattern_hash`, full `loom_profile`,
`loom_profile_ref` (`profile_id`, `profile_version`, `profile_hash`),
`profile_selection` (`auto`/`explicit`), `realization`
(`direct_lift_plan` or `direct_lift_plan+treadle_tie_up`), rows/columns,
shaft/treadle counts, 1-based dense `threading`, canonical ascending
`lift_plan`, optional `tie_up`/`treadling`, optional `reed`, compiler version
`0.1.0`, `algorithm="signature-grouping"`, `algorithm_version="1.0"`,
`warnings` and `provenance`. Hash identity excludes `draft_id`/`draft_hash`;
`draft_hash = sha256(canonical JSON(identity))` and `draft_id = "drf_" +
draft_hash[:24]`. Provenance records algorithm/version, profile selection and
reference, pattern reference, distinct signatures/count, shaft/treadle counts,
heddle capacity/split count, deterministic groups (`shaft_id`, `signature`,
`signature_index`, `ends`, `split_index`, `split_count`), per-pick records
(`pick`, `source_pick`, `source_row`, `lift_set`, `treadle`), warnings/version
block and `domain_review_status = "domain-review-pending"`.
`provenance.warnings` equals artifact `warnings`. `from_document()` recomputes
identity and rejects unknown/tampered fields; `verify()` checks hashes.

### 5.2 Shaft grouping algorithm

```text
for each end i:
    signature[i] = canonical bit-packed column M[:,i]   # 1 = warp over
groups = group_by_column_signature(signature)           # first occurrence by end
shafts = assign_ids(groups, 1..N)                       # contiguous 1-based
for each end: threading[i] = shaft(signature[i])
for each pick j:
    lift_plan[j] = sorted({shaft(g) : signature(g)[j] == 1})
```

- Signatures are ordered by first end index; shaft IDs are assigned `1..N` in
  that order.
- With `heddle_capacity`, each signature group is split into chunks of at most
  that capacity in end order; every chunk becomes an additional shaft with the
  same signature, and every lifted group raises all its split shafts.
- Shaft count = distinct signatures + heddle splits (exact under the
  single-shaft-per-end, one-shed-per-pick model). Heddle capacity forcing more
  shafts than the profile allows is a capability error, never a lossy draft.
- Empty lift sets are rejected unless `supports_empty_lift_sets = true`
  (`DRAFT_CAPABILITY_EMPTY_LIFT`).

### 5.3 Lift plan, treadles and realization selection

The direct lift plan is canonical and always produced: for pick `j`, the sorted
ascending set of all shafts whose group signature has `1` at `j`. Treadle
realization is additional:

```text
distinct_lift_sets = unique(lift_plan, canonical sorted-set comparison,
                            first-occurrence pick order)
for each distinct set: create treadle t with tie_up["t"] = set
treadling[j] = treadle_id(lift_plan[j])
```

Distinct lift sets are never merged, shafts are never dropped, and no treadle is
unused. Required treadles = number of distinct lift sets; shortage is a
capability error with required/available counts (`DRAFT_CAPABILITY_TREADLES`),
no draft emitted.

- `direct_lift_plan`: no tie-up/treadling; requires `supports_direct_lift_plan`;
  realization `direct_lift_plan`.
- `treadle_tie_up`: emits tie-up/treadling; requires
  `supports_treadle_tie_up`, positive `max_treadles`, and treadle count within
  bounds; otherwise `DRAFT_CAPABILITY_MECHANISM` or
  `DRAFT_CAPABILITY_TREADLES`; realization
  `direct_lift_plan+treadle_tie_up`.
- `auto` (default): produces tie-up/treadling when the profile supports
  treadles, has positive capacity and accepts the required count; otherwise
  falls back to canonical direct lift when supported, recording a warning.
  If neither is possible, an actionable capability error is returned.
- Direct-only drafts have `tie_up = null`, `treadling = null`,
  `treadle_count = 0`. `VAL-LOOM-003` enforces the exact mechanism used.

### 5.4 Seeded profiles, selection and capability errors

Profile fields are defined in [02-architecture.md](02-architecture.md) §4.7.
Seeded profiles (version `1.0`): `r1-default` (2..24 shafts, 0..24 treadles),
`dobby-4` (2..4), `dobby-8` (2..8), `dobby-16` (2..16); all max 4096 picks,
256×256 repeat, both realizations allowed, optional heddle/reed limits
unconfigured, empty lifts unsupported.

Explicit resolution accepts a profile object, seeded ID or document; unknown IDs
raise `DRAFT_UNKNOWN_PROFILE` with known IDs, malformed documents raise
`DRAFT_INVALID_PROFILE`. Auto/None selection evaluates seeded candidates in
deterministic ascending `(max_shafts, max_treadles, profile_id)` order and
selects the first exact fit. If none fits, a capability error reports the
minimum known requirement (shafts/signatures, distinct lift sets, dimensions/
limits) with machine-readable fields; unknown requirements say `unknown within
search bound` (`DRAFT_CAPABILITY_UNKNOWN`). Capability error documents include
`resource`, `required`, `available`, `required_shafts`, `required_treadles`,
`available_shafts`, `available_treadles`, `distinct_signatures`,
`signature_count`, `profile_id`, frozen `details`, `expected`, `actual`;
`to_diagnostic()` uses stage `capability`; `to_document()` reports
`status = "capability_error"`. No draft artifact is produced on capability or
verification failure.

Why no constraint solver is needed under R1 assumptions: a shaft is raised/not
raised as a unit, so two ends can share a shaft only if their column signatures
are identical over every pick; the distinct-signature count is an exact lower
bound and is achievable by grouping; heddle capacity can only split groups into
more shafts; treadle count follows distinct lift sets. Search is only needed for
additional constraints such as conventional draw styles, multi-layer structures
or multiple treadles per pick, which are post-R1 (D-05/Q-01, Q-03).

Worked 2/2 twill example (also used in golden tests): matrix
`1100/0110/0011/1001`; signatures (first occurrence by end) `1001`, `1100`,
`0110`, `0011`; shafts `1..4`; threading `[1,2,3,4]`; lift plan
`[[1,2],[2,3],[3,4],[1,4]]`; tie-up `{"1":[1,2],"2":[2,3],"3":[3,4],
"4":[1,4]}`; treadling `[1,2,3,4]`; reconstruction equals the source; auto
selects `dobby-4`; an 8×8 generated region from the 4×4 repeat uses the same
four shafts/treadles and the pattern reports a 4×4 fundamental repeat. The P3
golden record lists the last set in insertion order `[4, 1]`; P4 serializes all
sets ascending. A 2-shaft profile fails with `DRAFT_CAPABILITY_SHAFTS`
(`required = 4`, `available = 2`, `required_shafts = 4`, `available_shafts = 2`,
`distinct_signatures = 4`) and emits no lossy draft.

## 6. Parser spike

Status: **Passed** for the frozen v1.0 surface. Lark 1.3.1 builds
`packages/dsl/src/weave_dsl/grammar.lark` as LALR(1) with **zero conflicts**.
`parse` produces a typed AST with source spans on every declaration, field,
operation and value; `validate_source` runs parse + semantic checks and returns a
`DiagnosticReport` without raising for user input. Lexical/syntax failures
become `DSL_LEXICAL_*` / `DSL_SYNTAX_*` diagnostics with line, column and offset.
Unknown fields, registry names and typed values become semantic diagnostics with
stable codes and expected lists. The corrected 2/2 twill example parses cleanly;
the SRS `balance: 2/2` program fails on `balance` as an unknown field, as
intended.

Frozen lexical decisions exercised: lowercase keywords (`Weave` rejected);
`//` line and non-nesting `/* ... */` comments; `WxH` single dimension token
(`4 x 4` syntax error); explicit units via `QUANTITY` tokens; `BOOLEAN` higher
priority than `IDENT`; JSON-style string escapes; colours as bare identifiers or
`#RRGGBB`; generic fields rejected semantically with spans and expected lists.

Semantic coverage: grammar version `1.x` accepted and malformed/non-1 majors
rejected; one warp yarn, one weft yarn and one structure required; duplicate
yarn/declaration/field/transform detection; registry checks against D-11
families/variants; repeat/dimension positivity and whole-multiple generated
regions; density unit matching warp/weft system; constraint types (float caps in
crossings, typed symmetry, boolean periodic requirement, positive shaft/treadle
caps); loom profile/auto tokens/capability booleans (`reed_width` requires
positive `cm`); transform operations `tile`, `mirror`, `rotate`, `reverse`,
`offset` with typed parameters; closed metadata fields; palette/hex resolution
and sequence membership/length checks; frozen units only.

Parser/compiler test evidence: `tests/dsl` **49** tests and `tests/compiler`
**32** at the final snapshot, including 5 golden IRs in `tests/golden/ir` and
`tests/golden/ir.json`; P1's earlier full local run had **131 passed** (Ruff and
strict mypy clean). Parser runs: `uv run pytest tests/dsl tests/compiler -q`,
`uv run ruff check .`, `uv run mypy packages/domain/src packages/dsl/src
packages/compiler/src`.

Known limitations: syntax error recovery stops at the first syntax error (semantic
diagnostics are collected/sorted deterministically); transform semantics are
type-checked here while matrix application/invariants are P2; diamond/herringbone
repeat rules are frozen in P2 with textile review deferred (D-22); `tex`/`denier`
are recognised units but no R1 field consumes linear density yet; any grammar
change requires a version bump and corpus/golden update.

## 7. P6 language gateway

### 7.1 Phase and gate status

- **P6 Done as a phase (2026-12-24).** The deterministic language path is
  implemented, tested and authoritative for R1: DesignSpec baseline extraction,
  deterministic DSL emitter, contained gateway, clarification/unsupported
  handling and the creative layer/session.
- The SLM/front-end diagnostic experiment is **closed as synthetic diagnostic
  only**, not selected for product/default/authority; reports/provenance are
  committed (latest `b9c80b1`), there are no active Kaggle runs, and 3B training
  is **paused at the synced step-200 checkpoint** (resumable, no 3B result,
  pending owner stop/go). See [05](05-evaluation-and-testing.md) for the full
  numeric evaluation record.
- A1 acceptance is **not claimed or passed**: human-reviewed seeds remain
  0/300–600 and human-authored held-out prompts 0/150–300; DR-01..DR-10 domain
  review is deferred (D-22). D-09 thresholds are unchanged and synthetic
  diagnostics are not acceptance-eligible.
- Implementation lives in `packages/language/src/weave_language`. Related:
  `tests/language`, `tests/design`, `tests/golden`, `ml/`.

### 7.2 Natural-language instruction rules

Natural language is strictly a front-end instruction layer: it extracts a
schema-validated, provenance-aware `DesignSpec` and is never authority for
textile correctness or a bypass around the compiler/validator.

- Every value carries provenance: `explicit` (stated by input), `inferred`
  (derived from frozen domain registries/rules with rationale) or `defaulted`
  (documented structural defaults only; no invented repeat/feature without a
  documented default).
- Missing required fields, ambiguity and conflicts produce structured
  `Clarification` objects (`question`, `field`, `reason`, `candidates`); the
  gateway does not compile them.
- Out-of-registry structures/parameters produce explicit `UnsupportedItem`
  records and `status="unsupported"`.
- The deterministic DSL emitter from a validated DesignSpec is the guaranteed
  production path (D-07). Model-authored DSL is optional, disabled by default,
  behind the same parser/semantic/compiler gates and bounded repair.
- Model/adapter output is untrusted data: schema/type/containment checks,
  timeouts, bounded repair (default 1 additional attempt, max 3), no tools/
  database/filesystem/shell/secrets access, and no raw prompt logging by default.

### 7.3 Implemented tasks T6.1–T6.9

| Task | Deliverable | Location |
|---|---|---|
| T6.1 | Versioned DesignSpec schema (`1.0`) with structure/variant/repeat/dimensions/parameters, yarn systems, constraints, loom target, transformations, assumptions, clarifications, unsupported items, notes, per-field provenance; JSON Schema export; strict document/hash/verify; normalisation applying documented defaults/inferences | `packages/language/src/weave_language/design_spec.py`, `tests/language/test_language_design_spec.py` |
| T6.2 | Deterministic bounded-vocabulary baseline and canonical DesignSpec→DSL emitter using frozen grammar/registry; emitted DSL compiles; unsupported/ambiguous prompts return structured clarification/unsupported | `baseline.py`, `emitter.py`, `tests/language/test_language_emitter.py` |
| T6.6 | `DesignSpecAdapter` protocol + `AdapterInfo`; contained timeout-safe `LanguageGateway`; bounded schema/DSL repair; deterministic vs optional model-DSL origin; `ModelRunProvenance`; `FakeAdapter`; no tools/authority | `adapter.py`, `tests/language/test_language_gateway.py` |
| T6.7 | DesignSpec → deterministic DSL or gated model DSL → parser/semantic/IR compile; structured error/clarification/unsupported results; approved-assumption recording before compile; end-to-end P1–P5 vertical slice | `adapter.py`, `tests/language/test_language_integration.py` |
| T6.3 | Versioned grouped synthetic dataset generator (`p6-synthetic-v9`: 3,647 records / 265 groups; 1,060-record compact stream), validator, human-authored import contract, review worksheet, curriculum/selection builders, independent diagnostic set | `ml/data_generation/`, manifests |
| T6.4/T6.5 | Historical local v10 Qwen2.5-0.5B-Instruct LoRA adapter (FP16 base, FP32 LoRA r16; final run 309 steps from v9, peak memory/time recorded; 1.5B/SmolLM2 smoke crashes on 4 GB VRAM/8 GB RAM documented) and model card; diagnostic D-09 gates on independent assistant-authored v1 set | `ml/training/`, [05](05-evaluation-and-testing.md) |
| D-21 follow-on | Creative dataset v2 `p6-creative-v2` (17,355 records); independent creative diagnostics `p6-creative-independent-v1` (680 prompts/170 disjoint groups, not acceptance-eligible); Colab/Kaggle tooling/configs/runbook; local 100-step smoke; Colab T4 v1 smokes and 0.5B/1.5B v2 triage; full 1.5B training/evaluation; paused 3B fallback; Groq/Gemini front-end diagnostic + official hybrid evaluation (not selected) | `ml/data_generation/generate_creative_v2.py`, manifests, `ml/training/COLAB_TRAINING.md`, `colab_train.py`, `colab_eval.py`, `kaggle_eval_kernel_template.py`, configs, `ml/inference/groq_normalizer.py`, `hybrid_frontend.py`, tests |
| T6.6 local | Contained local HF/PEFT adapter implementing the same contract, lazy ML imports, greedy decoding, local-only cache, optional model-DSL flag disabled by default | `ml/inference/local_hf_adapter.py`, `tests/language/test_language_local_adapter.py` |
| T6.8 | Frozen evaluation harness with D-09 checks, by-category metrics/mismatch analysis, provenance eligibility (`acceptance_eligible_human_heldout`), committed baseline/model reports | `ml/evaluation/evaluate.py`, `ml/evaluation/results/` |
| T6.9 | Input/timeout/concurrency/rate-limit bounds, bounded provider retries/backoff, prompt-injection/malformed-output containment tests, no raw prompt logging/hashes only, secret-safe errors, degraded baseline/manual path | `adapter.py`, `local_hf_adapter.py`, `test_language_safety.py` |

### 7.4 DesignSpec schema and normalisation

`schema_version = "1.0"` fields:

```text
design_spec_id (derived "ds_" + 24 hex; omitted from identity),
schema_version, design_id, status ("ok"|"clarify"|"unsupported"),
structure (plain|basket|twill|satin|diamond|herringbone|null),
variant, repeat {warp,weft}|null, dimensions {warp,weft}|null,
parameters {structure parameters}, yarn_systems {warp,weft},
constraints {max_float_warp, max_float_weft, symmetry,
             require_periodic_repeat, max_shafts, max_treadles},
loom_target {profile, shafts, treadles, heddle_capacity,
             reed_width_cm, max_picks, max_repeat,
             supports_direct_lift_plan, supports_treadle_tie_up},
transformations [{operation,value}], assumptions
[{field,rationale,approved}], clarifications
[{question,field,reason,candidates}], unsupported
[{item,reason,supported}], provenance {field_path: {source,rationale}},
notes
```

Documented normalisation defaults/inferences (frozen D-11 semantics):

- `plain`: variant `plain` defaulted; repeat `2x2` defaulted; repeat even ≥
  `2x2`.
- `basket`: variant `2/2` defaulted; repeat `4x4` defaulted; multiple of `4x4`.
- `twill`: variant required unless derivable from `warp_over`/`weft_over`;
  float counts inferred from variant (`2/2`, `2/1`, `3/1`); `step = 1` and
  `direction = right` defaulted; repeat defaults to the structural period and
  must be a whole multiple; unsupported step/variant → unsupported.
- `satin`: variant required or derived from `move`; `move` inferred from variant
  (`5-end -> 2`, `8-end -> 3`); `face = warp` defaulted; repeat exactly `5x5`/
  `8x8`; conflicts/invalid repeats → clarification.
- `diamond`: base `twill` defaulted; variant required; repeat defaults to
  `2n x 2n`.
- `herringbone`: block `4` defaulted; repeat defaults to `2b x n`.
- Explicit repeats must be whole multiples of their structural unit.
- Status consistency: `ok` requires no clarifications/unsupported items and
  provenance for all set structure/parameter fields; `clarify` requires
  clarification objects; `unsupported` requires unsupported items.

### 7.5 Baseline extractor and deterministic emitter

`BaselineAdapter` is a transparent deterministic floor over the documented R1
vocabulary (structures, twill ratios, satin ends/move/face, repeats,
dimensions, step/direction/block, simple materials/colours/density,
constraints). It returns structured clarification/unsupported results for
missing, conflicting or out-of-registry requests. It is not a general NLU model;
it is the reference path and fallback independent of model quality.

`emit_dsl(spec)` requires an `ok`, emittable DesignSpec and produces canonical
deterministic DSL using the frozen grammar: yarn blocks (density units,
palette/hex colours), structure declaration with typed fields, constraints,
ordered transformations, loom dobby block, metadata notes and JSON-style
escaping. It is compiled in tests for every R1 structure and all supported
transforms and never performs semantic bypasses.

### 7.6 Gateway containment and provenance

`LanguageGateway(options)` normalises prompt whitespace, rejects
non-string/empty/oversized input (default max 4,000 chars) with structured
`NLP_INVALID_INPUT`, calls the adapter through a bounded timeout (default 15 s)
in a worker thread (`NLP_MODEL_TIMEOUT`), and maps adapter exceptions to
`NLP_PROVIDER_UNAVAILABLE` with secret-safe messages. Configurable bounds:

| Option | Default | Bound |
|---|---|---|
| `max_input_chars` | 4000 | non-empty string ≤ limit → `NLP_INVALID_INPUT` |
| `timeout_seconds` | 15.0 | call timeout → `NLP_MODEL_TIMEOUT` |
| `max_repair_attempts` | 1 | 0..3 bounded schema/DSL repair |
| `max_concurrent_calls` | 4 | 1..64; excess fails fast with `NLP_CONCURRENCY_EXCEEDED` |
| `max_calls_per_minute` | None (off in core) | positive integer sliding window → `NLP_RATE_LIMITED` |
| `rate_window_seconds` | 60.0 | positive window |
| `max_provider_retries` | 0 | 0..3 retries on transient provider exceptions |
| `retry_backoff_seconds` | 0.05 | 0..5 exponential backoff base |

The local HF adapter also bounds `max_input_tokens` (default 2048) and
`max_new_tokens` (default 192), uses greedy decoding (`do_sample: false`) and
`local_files_only: true` by default. The evaluation harness passes an explicit
gateway timeout (default 180 s, validated 1..900) and records it in
`evaluation_controls` and resumable state; D-09 latency measurement is unchanged.

Strict candidate validation checks allowed fields, types, registry membership
and `status = ok` consistency. Malformed candidates yield `NLP_SCHEMA_INVALID`
and are retried at most `max_repair_attempts` with previous diagnostics.
Clarification/unsupported results are interpreted without emitting DSL/IR.
`interpret_and_compile` uses the deterministic emitter by default; optional
`model_dsl=True` requires `adapter.generate_dsl` and compiles model-authored DSL
through the normal parser/semantic checks with bounded repair, never bypassing
validation.

`ModelRunProvenance` records model ID/version, adapter version, prompt template
version, decoding config, provider, SHA-256 hashes of input and output, integer
latency and attempt number, with a deterministic `mr_` run ID. Prompt text is
not stored in results — only its hash and output hashes.
`approve_assumption(spec, field, rationale)` marks an assumption approved and
updates field provenance before compilation. Adversarial prompts and malicious
model output (unknown fields such as `__import__`/`command`, shell/SQL/path
text, invalid JSON/enums/types, out-of-registry structures, contradictory
`status=ok`) become ordinary invalid-candidate diagnostics. If inference is
unavailable, timed out, rate-limited or still invalid after bounded repair, the
gateway returns structured errors with no partial DSL/IR; the deterministic
`BaselineAdapter` and manual DesignSpec path (`normalize_design_spec` →
`emit_dsl` → `compile_source`) remain available without ML dependencies, and
failed model calls never corrupt an existing design.

## 8. Creative extension (D-18/D-19)

### 8.1 Additive DesignSpec, DSL and IR changes (D-18)

- `DesignSpec` keeps `schema_version="1.0"` and adds six optional creative
  fields: `application`, `physical_dimensions`, `colourways`, `motifs`, `panels`,
  `construction`. When absent they are omitted from canonical documents and the
  model contract projection, so non-creative canonical bytes/hashes and P6
  v9/v10 fixtures/evidence are unchanged.
- Motif, panel and colourway IDs must be DSL-safe
  `^[A-Za-z_][A-Za-z0-9_]*`.
- The DSL gains additive optional declarations: `design`, `physical`,
  `colourway <id>`, `motif <id>`, `panel <id>` and `construction`. The
  deterministic emitter emits those blocks only when the corresponding creative
  fields exist, keeping non-creative DSL output byte-identical.
- `WeaveIR` gains an optional `creative` section populated from creative
  DSL/DesignSpec, omitted entirely when absent; `ir_version` stays `"1.0"`.
  Readers are compatible with 1.x grammar/IR versions.
- Model containment is unchanged: the compact projection/target includes
  creative fields when explicit, the model still produces only untrusted
  candidate DesignSpec with provenance/clarifications/unsupported, and the
  deterministic emitter remains authoritative.
- Motif vocabulary at schema level: kinds `grid`, `stripes`, `checker`,
  `diamond`, `border`; effects `invert`, `warp_over`, `weft_over`, `keep`.
  All are structured bounded declarative data, never executable code.

### 8.2 Lowering, limitations, DesignPreview and DesignSession (D-19)

New package `packages/design` (`weave-design` / `weave_design`) depends on
`domain`, `dsl`, `compiler`, `patterns`, `validation`, `drafts`, `simulator` and
`language`. `weave-language` stays independent of `weave-design`; creative
orchestration lives in `weave-design`, wrapping the gateway. Realization reuses
the existing `PatternArtifact` → validation → draft → simulator chain instead of
duplicating the deterministic core.

- **Motif masks:** `MotifSpec` definitions resolve deterministically to explicit
  masks for `grid`, `stripes`, `checker`, `diamond`, `border` with effects
  `invert`, `warp_over`, `weft_over`, `keep`, using frozen palette/`#RRGGBB`
  rules.
- **Creative lowering:** compose creative placements onto a base structure
  matrix from the P2 pipeline. Panels are placed/tiled and clipped to the fabric
  region; motifs not referenced by any panel are tiled over the whole fabric.
  Creative intent is never silently simplified or rejected. Structured,
  actionable `CapabilityLimitation` records (`code`, `scope`, `severity`,
  `alternative`, `details`) and warnings report panel clipping, out-of-bounds
  panels, motif clipping (non-tiled motif larger than its panel), repeat
  expansion, and validation/draft/loom/simulation failures. The lowered result
  includes applied placements, repeat warnings and limitations, and its lowered
  `PatternArtifact` flows through existing validation → drafting → simulation.
- **`DesignPreview`:** a hash-linked immutable artifact built from the lowered
  interlacement, yarn/colourway/motif colours, panel placement,
  application/construction context and limitations, with a deterministic SVG
  renderer. It does not replace or alter P5 simulation or the D-12 3D scene and
  is separate from visualization render specs.
- **`DesignSession`:** deterministic state machine in `weave-design` with
  interpretation → clarification → patch/update → validation → realization →
  completion, plus unsupported/failed states and ordered history
  events/snapshots. It wraps the contained `LanguageGateway`, re-emits and
  recompiles patched specs deterministically, records append-only session events
  and snapshots, and outputs spec/DSL/IR, realization, preview and limitations.
  It is separate from the P5 simulator state machine and simulation session
  manager, not a second loom simulator.
- Hash compatibility: optional creative fields/declarations/section are omitted
  when absent; golden regression protects non-creative DesignSpec/DSL/IR and P6
  v9/v10 fixtures. Any future change to creative canonical serialisation needs
  its own compatibility review.

## 9. P6 verification, evidence and reproduce commands

At the final snapshot (2026-12-25): Python **951 passed** across P0–P9, including
`tests/language` **81**, `tests/design` **46**, `tests/dsl` **49**,
`tests/compiler` **32**, `tests/patterns` **215**, `tests/validation` **238**,
`tests/drafts` **81**, `tests/simulator` **47**, `tests/domain` **33**,
`tests/golden` **32**, `tests/api` **54**, `tests/hardening` **4** and
`tests/training` **39**. Frontend evidence is separate (build + 9 Vitest + 5
Playwright E2E in the P9 snapshot; the later frontend revamp added unit tests —
see [05](05-evaluation-and-testing.md)). Ruff, strict mypy (80 source files) and
docs checks were clean. Historical snapshots (766, 893) are recorded in
[05](05-evaluation-and-testing.md).

Language test suites cover DesignSpec schema/immutability/normalisation/
clarification/unsupported/document-hash/tamper, emitter determinism and
compilability across all structures/transforms, gateway baseline/clarify/
unsupported/repair/timeout/containment/model-DSL/assumptions, end-to-end NL→spec
→DSL→IR→pattern→draft→simulation equality, model contract and local adapter,
dataset pipeline and evaluation harness, Groq normalizer and hybrid frontend,
and safety/containment (rate limits, concurrency bound, prompt injection,
malicious output, secret redaction, bounded retries, degraded fallback).
Creative tests in `tests/design` cover D-18/D-19 behaviour; the creative layer
implementation/evidence commit was `a53bf53` (838 tests at that commit).

Reproduce:

```bash
uv run pytest tests/language -q
uv run pytest -q
uv run ruff check .
uv run mypy packages/domain/src packages/dsl/src packages/compiler/src packages/patterns/src packages/validation/src packages/drafts/src packages/simulator/src packages/language/src
uv run python scripts/check_docs.py
```

Dataset/evaluation reproduction commands are in
[05-evaluation-and-testing.md](05-evaluation-and-testing.md) and
[06-operations-and-reproducibility.md](06-operations-and-reproducibility.md).

Key facts: grammar v1.0 frozen 2026-12-15; Lark 1.3.1 LALR(1) zero conflicts;
DSL limits 65,536 chars / depth 8 / list 256 / map 64; validation bounds
`max_coordinates=64`, `max_findings_per_rule=256`, matrix bound 256; 14 pattern
+ 9 draft/loom + 3 simulation rules (26 catalogued IDs plus internal
`VAL-SYS-001`); pattern-only `DEFAULT_REGISTRY` hash unchanged from P3; draft
rule-set hash `6f15846a…281f` unchanged through P5; simulation rule-set hash
`49ca8b46…19c4`; P3 golden validations 15; draft IDs `drf_` + 24 hex; report IDs
`val_` + 24 hex; seeded profiles `r1-default`, `dobby-4`, `dobby-8`, `dobby-16`;
2/2 twill example threading `[1,2,3,4]`, lift plan
`[[1,2],[2,3],[3,4],[1,4]]`, treadling `[1,2,3,4]`, auto selects `dobby-4`;
P6 defaults max prompt 4000, timeout 15 s, provider retries 0..3, repair attempts
default 1/max 3, model-DSL off by default; A1 not passed; human evidence
0/300–600 and 0/150–300; SLM not selected; 3B paused at step-200; P6 diagnostic
commit `b9c80b1`; P7 commits `8e8baeb`/`4aa04b9`; P8 implementation commit
`9c11555`.
