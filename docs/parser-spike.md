# Parser spike — WEAVE grammar v1.0

Status: **Passed** for the frozen v1.0 surface. Implementation lives in
`packages/dsl/src/weave_dsl`; the normative grammar is
`packages/dsl/src/weave_dsl/grammar.lark`.

## 1. Result

- Lark 1.3.1 builds the grammar as **LALR(1)** with zero conflicts.
- `parse` produces the typed AST in `weave_dsl/ast.py` with source spans on every
  declaration, field, operation and value.
- `validate_source` runs parse + semantic checks and returns a
  `DiagnosticReport`; it never raises for user input.
- Lexical and syntax failures become `DSL_LEXICAL_*` / `DSL_SYNTAX_*`
  diagnostics with line, column and offset.
- Unknown fields, registry names and typed values become semantic diagnostics
  with stable codes and expected-value lists.
- The corrected 2/2 twill example in `docs/language-and-ir.md` parses and checks
  cleanly. The SRS `8x8/step:2/balance:2/2` form fails on `balance` as an unknown
  field, as intended.

## 2. Frozen lexical decisions exercised

| Rule | Implementation |
|---|---|
| Lowercase keywords | Literals are lowercase; `Weave` is not accepted. |
| `//` comments | `LINE_COMMENT` ignored. |
| `/* ... */` comments | Non-nesting `BLOCK_COMMENT` ignored. |
| `WxH` dimensions | One `DIMENSION` token; `4 x 4` is a syntax error, not two integers. |
| Explicit units | `QUANTITY` token (`24 ends_per_cm`, `4 crossings`) with a supported-unit vocabulary. |
| Booleans | `BOOLEAN` has higher priority than `IDENT`, so `true`/`false` are typed values. |
| Strings | JSON-style escapes are decoded; invalid escapes are diagnostics. |
| Colours | Bare identifiers and `#RRGGBB` literals are distinct values. |
| Unknown fields | Parsed as generic fields, rejected semantically with a span and expected list. |

The generic `field: value` production is deliberate. It lets the parser accept a
field name and then report `DSL_SEMANTIC_UNKNOWN_FIELD` with the correct expected
set, instead of dropping the field or producing an unhelpful syntax error. The
semantic layer is the typed boundary.

## 3. Semantic coverage

- Grammar version: `1.x` accepted; malformed or non-1 major rejected.
- One `yarn warp`, one `yarn weft`, one `structure` required.
- Duplicate yarn/declaration/field/transform detection.
- Registry check against the frozen D-11 families and variants.
- Repeat/dimension positivity and whole-multiple generated regions.
- Yarn density unit matching the warp/weft system.
- Constraint types: `max_float_*` in crossings, typed symmetry enum, boolean
  periodic requirement, positive shaft/treadle caps.
- Loom profile, auto-sizing tokens, optional capability fields and booleans.
  `reed_width` requires a positive quantity in `cm`.
- Transform operations: `tile`, `mirror`, `rotate`, `reverse`, `offset` with typed
  parameters.
- Metadata fields are closed in v1; unknown metadata is an error.
- Palette keys and `#RRGGBB` colours resolve against the frozen D-06/Q-08 palette;
  `colour_repeat`/`repeat_sequence` entries and lengths are checked.
- Frozen unit vocabulary only (`cm`, `ends_per_cm`, `picks_per_cm`, `crossings`,
  `tex`, `denier`); wrong-system and unitless quantities are rejected.

The full compiler/IR contract and golden hashes are recorded in
[`p1-compiler-ir.md`](p1-compiler-ir.md).

## 4. Test evidence

`tests/dsl/test_parser.py` covers the valid reference program, comments, string
escapes, unknown fields, unknown structures, versions, missing/duplicate
declarations, unitless density, symmetry typing, transforms, malformed dimensions,
positive repeats and span positions. `tests/dsl/test_semantics.py` covers palette,
structure and loom/constraint rules; `tests/dsl/test_properties.py` fuzzes the
parser; `tests/compiler/` covers golden IR bytes/hashes, limits and the CLI.

Run:

```text
uv run pytest tests/dsl tests/compiler -q
uv run ruff check .
uv run mypy packages/domain/src packages/dsl/src packages/compiler/src
```

## 5. Known limitations and deferred items

- Syntax error recovery stops at the first syntax error; semantic diagnostics are
  collected and sorted deterministically.
- Transform semantics are type-checked here; matrix application and invariant
  checks were implemented in P2 (see [`p2-pattern-engine.md`](p2-pattern-engine.md)).
- Diamond/herringbone repeat rules were frozen in P2; textile-domain review is
  Deferred (future scope) per D-22 (claims remain provisional).
- `tex`/`denier` are recognized units but no R1 field consumes linear density yet.
- Any grammar change requires a version bump and a golden/parser corpus update.
