# Phase 1 — DSL, Compiler and Canonical IR

## 1. Objective

Build the deterministic language front end and compiler: DSL source → tokens →
AST → semantic model → immutable canonical `WeaveIR`. This is the contract every
downstream module consumes and the foundation for the SLM dataset/generation.

Why: the SRS makes the model an untrusted front end and the compiler the authority
for structural validity. Without a stable grammar/IR, pattern, validation, draft,
training data and persistence cannot be built consistently.

## 2. Prerequisites

- P0 complete or its decision gates explicitly bounded:
  - D-01 matrix convention, D-03 repeat semantics, D-04 IR/pattern split,
    D-06 grammar, D-10 canonical units/serialization.
- Frozen/validated DSL examples (including a corrected 2/2 twill example).
- Repository skeleton, Python environment, CI, test conventions.
- Registry/error/report interfaces from P0.
- No dependency on the pattern engine or SLM.

## 3. Implementation tasks

### T1.1 — Finalize the grammar and lexical rules

**Modules:** `packages/dsl/grammar`, `packages/dsl/lexer_parser`.

1. Turn the P0 grammar proposal into a versioned Lark grammar (or justified
   equivalent).
2. Freeze tokens: keywords, identifiers, strings, integers/decimals, dimensions
   (`8x8` or explicit fields), units, colours, lists/maps, comments.
3. Define reserved words and reject them as identifiers where ambiguous.
4. Define source-span representation (line, column, start/end offset) and newline
   handling (CRLF/LF).
5. Produce valid/invalid example files under `tests/golden/dsl/`.
6. Record the grammar version and compatibility policy.

**Exit:** parser accepts/rejects the golden examples deterministically; grammar
conflicts documented.

### T1.2 — Implement lexer/parser and AST

**Modules:** `packages/dsl`.

1. Implement tokenization with precise spans and deterministic error ordering.
2. Implement AST node types from `../docs/language-and-ir.md` §8:
   `Program`, `YarnDecl`, `StructureDecl`, `ConstraintsDecl`, `TransformDecl`,
   `LoomDecl`, `MetadataDecl`, typed values/fields.
3. Preserve spans on every node; no executable expressions.
4. Implement syntax diagnostics: expected token/declaration, span, recovery point.
5. Error recovery: synchronize at declaration boundaries; report multiple errors
   where safe; never loop.
6. Add unit tests for precedence/ambiguity, malformed input, CRLF, Unicode strings,
   comments, EOF.

**Exit:** AST snapshots/structural assertions; parser fuzz/property test does not
crash on arbitrary bounded input.

### T1.3 — Implement semantic analysis

**Modules:** `packages/dsl/semantic`, registries from `packages/domain`/`patterns`.

1. Resolve structure names/variants against the generator registry (stubs allowed
   until P2, but contracts must exist).
2. Validate structure-specific parameter schemas: required/optional, types, units,
   ranges, repeat compatibility.
3. Normalize aliases/enums; reject unknown values with valid choices.
4. Resolve yarn systems and colour references; normalize colours.
5. Validate constraints: typed, unit-valid, known conflict classes; do not resolve
   conflicts by declaration order.
6. Resolve loom profile or explicit auto policy; validate requested caps.
7. Validate transform compatibility (axis/repeat/sequence) per the frozen subset.
8. Emit errors for unknown execution-affecting fields; warnings for supported
   non-critical metadata; never silently ignore (SRS §5.5).
9. Produce a normalized semantic model suitable for IR building (no parser nodes
   leaked downstream).

**Exit:** positive/negative semantic tests; diagnostics include source spans and
expected/actual values.

### T1.4 — Implement the canonical IR

**Modules:** `packages/compiler/ir`.

1. Implement `WeaveIR` per D-04 / `language-and-ir.md` §10. Do not embed a
   generated matrix reference; include `interlacement_spec` only.
2. Include yarn systems, structure/parameters/declared repeat/transformations,
   constraints, loom target, provenance/versions, plus requested generated
   dimensions/encoding in `interlacement_spec`.
3. Validate IR invariants before emitting:
   - supported `ir_version`;
   - positive dimensions/repeat;
   - orientation/encoding present;
   - parameter/type completeness;
   - generated dimensions are integer multiples of the declared repeat;
   - no fundamental period is invented before pattern generation;
   - loom/profile reference or explicit auto.
4. Implement a single canonical serialization/hash utility per D-10:
   sorted keys, UTF-8, canonical numbers, no volatile fields.
5. Add hash test vectors and cross-platform newline tests.
6. Ensure the IR is immutable (frozen model / no mutation APIs).

**Exit:** golden DSL → expected IR bytes/hash; invalid programs never produce an
IR.

### T1.5 — Implement compiler orchestration and diagnostics

**Modules:** `packages/compiler`, `packages/dsl`.

1. Pipeline: parse → semantic → IR; stop at the appropriate stage.
2. Aggregate diagnostics deterministically; warnings attached to IR/report.
3. Ensure a failed compile produces no executable artifact (SRS §15.2).
4. Add a CLI (`weave compile`, `weave validate`, `weave print-ir`) using the same
   core.
5. Add structured error codes for lexical/syntax/type/semantic/conflict/version/
   capability (capability may be stubbed for P4).
6. Enforce input size limits at the boundary (DSL length, nesting depth, list/map
   sizes).

**Exit:** CLI compiles golden programs and returns structured diagnostics for
invalid ones.

### T1.6 — Versioning and compatibility

1. Implement grammar/IR version parsing and supported-version checks.
2. Reject unsupported major versions with declared/supported versions.
3. Define behavior for minor versions/unknown optional fields (per D-06).
4. Document migration as future work; do not silently reinterpret old programs.

### T1.7 — Test and document the contract

1. Unit tests: lexer/parser/AST/semantic/IR/canonicalization.
2. Golden tests: valid programs → AST/IR/hash; invalid programs → diagnostics.
3. Property tests: parser never crashes; round-trip canonicalization is stable;
   source spans are within bounds; IR invariants hold for generated valid inputs.
4. Performance: < 10 KB program parses/semantic-validates in ≤ 500 ms
   (NFR-PERF-01).
5. Update `../docs/language-and-ir.md` with the frozen grammar/schema and any
   deviations; update `progress.md`.

## 4. Technical references

- SRS §1.3, §3.1–3.4, §5, §7, §15.3, §17, §18.1 A2, Appendix A/B/C.
- `../docs/requirements.md` FR-DSL-001..004, DR-DSL-001..005, FR-IR-001..003,
  DR-IR-001..004, NFR-PERF-01.
- `../docs/decisions.md` D-01, D-03, D-04, D-06, D-10, Q-04, Q-08, Q-14, Q-15.
- `../docs/language-and-ir.md` (whole document).
- `../docs/domain-model.md` §1, §3, §4, §9.
- `../docs/testing.md` §3–6, §9.

## 5. Deliverables

- Versioned grammar + lexer/parser + AST with source spans.
- Semantic analyser with registry/type/unit/colour/constraint/loom checks.
- Immutable canonical `WeaveIR` + canonical serialization/hash library.
- Compiler CLI and structured diagnostics.
- Golden valid/invalid DSL and IR corpus; hash test vectors.
- Updated language/IR documentation and `progress.md`.

## 6. Dependencies and parallelism

- T1.1/T1.2 can start immediately after P0 grammar freeze.
- T1.3 depends on registry contracts (stubs acceptable) and grammar.
- T1.4 depends on D-04/D-10.
- T1.5 depends on T1.2–T1.4.
- T1.6/T1.7 run alongside.
- P2 can start once IR structure parameters are stable; P6 can start dataset/schema
  work once grammar/DesignSpec contracts are stable. P3/P4/P5 depend on IR.

## 7. Testing and validation

- Golden: valid plain/twill examples compile; expected IR/hash matches.
- Negative: malformed tokens/braces, wrong types, unknown structures/params,
  unitless density, unresolved colours/loom, conflicting constraints, unsupported
  versions, unknown execution-affecting fields.
- Source spans: every diagnostic points to the correct line/column/offset.
- Determinism: repeated compile yields identical canonical bytes/hash; key order/
  newline/timestamp variations do not change hash.
- Security: DSL containing code/shell/template/path content is parsed as data and
  never executed; oversize input rejected.
- Performance: NFR-PERF-01 on the recorded reference environment.

## 8. Completion criteria

- Grammar/IR versions are frozen and documented; unsupported versions rejected.
- All golden valid programs compile to expected canonical IR/hash.
- All negative cases produce structured, source-located diagnostics; no crash/
  stack trace.
- IR invariants enforced; IR immutable; D-04 boundary respected (no generated
  matrix inside IR).
- Canonicalization/hash tests pass across runs/platforms.
- Compiler CLI works; performance target met.
- P2's IR input contract is stable; P6 can target the frozen grammar.
- `progress.md` updated with evidence.

## 9. Challenges and mitigation

| Challenge | Risk | Mitigation |
|---|---|---|
| Grammar ambiguity/error recovery | Medium | Parser spike in P0; prefer LALR; test malformed input; bounded recovery. |
| SRS example inconsistency | High | Use the corrected twill example; record Q-04 resolution; never train/parse `2/2` as arithmetic. |
| IR schema conflict | High | D-04 split; immutable IR + pattern artifact; document deviation from SRS §7.4. |
| Unit token ambiguity | Medium | Closed unit vocabulary; lexer-level quantity tests; reject unknown suffixes. |
| Canonical hash drift | Medium | Single utility, test vectors, no bare `json.dumps`, integer/string numbers. |
| Unknown-field policy | Medium | Error for execution-affecting fields; warn for non-critical; test both. |
| Semantic registry stubs | Low/medium | Define interfaces in P0/P1; P2 fills generators; semantic tests use test doubles. |
| Scope creep (new syntax) | High | Freeze grammar; new constructs require versioning and dataset impact review. |
