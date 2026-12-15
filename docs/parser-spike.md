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
- Transform operations: `tile`, `mirror`, `rotate`, `reverse`, `offset` with typed
  parameters.
- Metadata fields are closed in v1; unknown metadata is an error.

## 4. Test evidence

`tests/dsl/test_parser.py` covers the valid reference program, comments, string
escapes, unknown fields, unknown structures, versions, missing/duplicate
declarations, unitless density, symmetry typing, transforms, malformed dimensions,
positive repeats and span positions.

Run:

```text
uv run pytest tests/dsl -q
uv run ruff check .
uv run mypy packages/domain/src packages/dsl/src
```

## 5. Known limitations / P1 work

- The AST currently uses one `Value` union and a generic field list; P1 will add
  the normalized IR and per-family parameter schemas.
- Colour names are not yet resolved against a palette.
- Transform semantics are type-checked here; matrix application and invariant
  checks belong to P2.
- Error recovery stops at the first syntax error. P1 may add declaration-boundary
  synchronization; it must not change accepted syntax.
- Any grammar change requires a version bump and a golden/parser corpus update.
