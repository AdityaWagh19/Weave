# P1 — DSL, compiler and canonical IR evidence

Status: **Done** (implementation and tests complete; textile claims remain
provisional and DR-01..DR-10 domain review is Deferred (future scope) per D-22
(owner, 2026-12-24), not a current-phase blocker). This page records
the P1 contract, golden hashes and test evidence. The normative language/IR
contract is [`language-and-ir.md`](language-and-ir.md); implementation lives in
`packages/dsl` and `packages/compiler`.

Last updated: 2026-12-19.

## 1. What is implemented

| Task | Deliverable | Location |
|---|---|---|
| T1.1 | Frozen grammar v1.0, LALR(1), zero conflicts; golden valid/invalid programs | `packages/dsl/src/weave_dsl/grammar.lark`, `tests/golden/dsl/` |
| T1.2 | Typed AST with spans, parser diagnostics, documented limits | `packages/dsl/src/weave_dsl/ast.py`, `parser.py` |
| T1.3 | Semantic checks: registry, structure parameters, typed constraints, colors, yarn density, loom, transforms, metadata, conflicts | `packages/dsl/src/weave_dsl/semantics.py` |
| T1.4 | Immutable canonical `WeaveIR`, deep-freezing, invariants, canonical JSON/hash | `packages/compiler/src/weave_compiler/ir.py`, `builder.py` |
| T1.5 | Compile orchestration, structured diagnostics, CLI, boundary limits | `packages/compiler/src/weave_compiler/compiler.py`, `cli.py` |
| T1.6 | Grammar/IR version acceptance (`1.x`), unsupported-version diagnostics | `ir.py`, `semantics.py` |
| T1.7 | Golden IR bytes/hash vectors, unit/property/CLI/security/performance tests, docs | `tests/compiler/`, `tests/dsl/`, `tests/golden/ir/` |

The compiler consumes only a parsed, semantically valid AST. A failed compile
returns `ir = None` with a `DiagnosticReport`; it never emits a partial artifact.

## 2. Contract decisions recorded during implementation

- **Generic field parsing, typed semantic boundary.** The Lark grammar parses
  `field: value` generically so unknown fields produce
  `DSL_SEMANTIC_UNKNOWN_FIELD` with a span, `expected` choices and `actual`
  name. Types, enums, required fields and ranges are enforced semantically.
- **Frozen unit vocabulary.** Quantities accept only `cm`, `ends_per_cm`,
  `picks_per_cm`, `crossings`, `tex`, `denier`. Warp density requires
  `ends_per_cm`, weft density requires `picks_per_cm`, float constraints require
  `crossings`, and `reed_width` requires `cm`. Imperial/other units are rejected.
- **Frozen palette.** Palette keys are frozen in `weave_domain.registry`.
  Unknown keys fail; hex colors normalize to lowercase; `colour_repeat` and
  `repeat_sequence` entries must be listed in `colours` when present, and their
  lengths must compose with the repeat axis (one evenly divides the other).
- **Structure parameter validation.** Plain/basket/twill/satin rules and
  `base: twill` for diamond/herringbone are enforced per
  `language-and-ir.md` §5.3. P1 intentionally left diamond/herringbone repeat
  dimensions unconstrained; P2 later froze those rules (see
  [`p2-pattern-engine.md`](p2-pattern-engine.md)). Herringbone's block parameter
  is `block` (D-11 calls it `block_width`).
- **Constraints.** `max_shafts` is `2..24`; `max_treadles` is `0..24` (zero is
  valid for lift-plan-only targets). Explicit loom caps that conflict with
  constraint caps produce `DSL_CONFLICT_CONSTRAINTS`.
- **IR loom target.** Omitted `loom` becomes `{profile: null, auto: true}`;
  explicit `profile: auto` or `profile: r1-default` sets `auto`/`profile`;
  declared overrides are carried alongside `profile` and `auto`.
- **Metadata is inert.** Metadata is parsed, type-checked and closed to unknown
  fields, then excluded from the canonical IR document and IR hash. It still
  contributes to `source_hash` because `source_hash` covers the exact source
  text (with newline normalization).
- **Source hash newline normalization.** `source_hash` hashes UTF-8 source with
  CRLF/CR normalized to LF, so Windows/Linux checkouts of the same program hash
  identically. `compile_file` reports unreadable files (including non-UTF-8) as
  structured `DSL_IO_ERROR` diagnostics.
- **Design identifier safety.** IDs must be non-empty, at most 128 characters,
  contain no control characters, `/`, `\`, and must not be `.` or `..`. Path-like
  IDs are semantic errors before an IR can exist.
- **Boundary limits (DR-SEC-001).** Source ≤ 65,536 characters; value nesting
  depth ≤ 8; list length ≤ 256; map entries ≤ 64. Violations emit
  `DSL_LIMIT_EXCEEDED`.

## 3. Golden IR vectors

Each valid fixture in `tests/golden/dsl/` has a canonical IR snapshot in
`tests/golden/ir/<id>.ir.json` (canonical JSON plus trailing newline) and a
record in `tests/golden/ir.json`. The test compares exact canonical bytes and
the SHA-256 `content_hash`.

| Fixture | Family / variant | Declared repeat | Requested region | IR SHA-256 |
|---|---|---|---|---|
| `plain-2x2.weave` | plain / plain | 2×2 | 2×2 | `bd73fd653a39f31684592ad73372b4b566349b10f8d85ed9c6b668c22df76033` |
| `twill-22.weave` | twill / 2/2 | 4×4 | 8×8 | `864fc71096ce55c5523a47f649dc61c566f6d318ee5d8fc421f945fb36fbdc98` |
| `satin-5.weave` | satin / 5-end | 5×5 | 5×5 | `171c62c24d12a1e8ee27be2f7a290d1137f47165c542709f0583a466318432e7` |
| `diamond-8x8.weave` | diamond / 2/2 | 8×8 | 8×8 | `fc1e7ce590734fdf8f3a0ddc8d05f9343e5ac626eda08f298cdb6941f2a5c5e4` |
| `herringbone-8x4.weave` | herringbone / 2/2 | 8×4 | 8×4 | `a82673022e467a6d5c665f6a42dc03615efceeaa65ff419fca3122777d3d8736` |

Invalid fixtures and expected diagnostic codes:

| Fixture | Expected code |
|---|---|
| `invalid-unknown-field.weave` | `DSL_SEMANTIC_UNKNOWN_FIELD` |
| `invalid-version.weave` | `DSL_VERSION_UNSUPPORTED` |
| `invalid-twill-repeat.weave` | `DSL_SEMANTIC_INVALID_REPEAT` |
| `invalid-satin-move.weave` | `DSL_SEMANTIC_INVALID_VALUE` |
| `invalid-diamond-missing-base.weave` | `DSL_SEMANTIC_MISSING_FIELD` |

## 4. Test evidence

- `tests/compiler/test_compiler.py`: golden IR bytes and hashes; invalid fixtures
  return no IR with source-located diagnostics; newline normalization and repeat
  compilation determinism; deep immutability; IR invariant rejection; version
  helpers; boundary limits; security/inert-string and path-ID checks; valid-hex
  normalization; performance budget.
- `tests/compiler/test_cli.py`: `validate`, `print-ir`, `compile` output and exit
  codes; structured diagnostics for invalid programs; missing/unreadable/non-UTF-8
  files.
- `tests/dsl/test_semantics.py`: palette and colour sequences, satin/twill/derived
  structure rules, required fields, loom/constraint bounds and conflicts, frozen
  units, reed width.
- `tests/dsl/test_properties.py`: Hypothesis fuzz tests that arbitrary bounded
  ASCII/Unicode input never crashes the parser and that emitted spans stay in
  bounds.
- `tests/dsl/test_parser.py`: frozen grammar behavior, AST/spans, comments,
  escapes, version handling, transforms, malformed tokens.
- `tests/domain` and `tests/golden`: matrix/float/repeat/canonical/artifact
  contracts and golden structure/float/draft records (unchanged from P0).

Last full local run: **131 passed**; Ruff clean; strict mypy clean across
`packages/domain`, `packages/dsl` and `packages/compiler`; docs check passes.

## 5. Performance (NFR-PERF-01)

Measured on the reference workstation with the in-memory program from
`test_ten_kilobyte_program_compiles_within_performance_budget` (9,162 UTF-8 bytes,
> 9 KB of metadata notes):

- warm compile median: **7.1 ms**, max **11.2 ms** over 20 runs;
- budget: **≤ 500 ms** for a < 10 KB program.

The committed test asserts the 500 ms budget after warming the cached LALR parser,
so CI scheduling noise does not cause false failures.

## 6. CLI

```text
weave validate <file.weave>              # diagnostic report JSON; 0 valid / 1 invalid / 2 missing file
weave print-ir <file.weave>              # canonical IR JSON; 1 on invalid
weave compile <file.weave> [--out PATH]  # writes <design_id>.ir.json + newline, prints path and ir_hash
```

`--out` is treated as a directory when it exists as a directory or has no suffix;
otherwise it is the target file path. Default output is `<source>.ir.json` next to
the input. The CLI uses the same compiler core as the library; no separate
semantics.

## 7. Scope notes and deferred items

- **Single-error syntax diagnostics (v1.0 contract).** The lexer/parser reports
  the first lexical or syntax error with its exact source span and stops; it
  does not perform declaration-boundary multi-error recovery. Semantic
  diagnostics are collected and sorted deterministically. This is the documented
  v1.0 parser scope and a non-blocking diagnostic enhancement, not an incomplete
  P1 requirement; adding boundary recovery later is backwards-compatible with
  grammar v1.0.
- Diamond/herringbone generated repeat semantics were frozen in P2
  ([`p2-pattern-engine.md`](p2-pattern-engine.md)); textile-domain review of the
  formulas and seams remains pending.
- The D-11 `block_width` name is represented as `block` in the frozen grammar;
  reconcile naming at the next grammar version if the reviewer requires it.
- `tex`/`denier` are accepted tokens in the frozen unit vocabulary, but no R1
  yarn field currently consumes linear density; conversions arrive with the
  field that needs them.
- Capability validation against a concrete loom profile belongs to P4; P1 checks
  profile names and explicit shaft/treadle ranges.
- Migration tooling for future grammar/IR majors is deferred; unsupported majors
  are rejected with declared/supported versions.
