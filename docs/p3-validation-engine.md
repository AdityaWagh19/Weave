# P3 — Validation engine evidence

Status: **Done** (implementation and tests complete locally; textile formulas
and golden matrices remain provisional; DR-01..DR-10 domain review is Deferred
(future scope) per D-22 (owner, 2026-12-24), not a current-phase blocker). This page records the P3 rule framework, frozen rule semantics,
report/hash contract, golden validation corpus and measured performance. The
normative validation design is
[`validation-and-drafting.md`](validation-and-drafting.md); implementation lives
in `packages/validation`, tests in `tests/validation`, and golden reports in
`tests/golden/validations.json`.

Last updated: 2026-12-18.

## 1. What is implemented

| Task | Deliverable | Location |
|---|---|---|
| T3.1 | `ValidationRule` protocol, immutable `RuleRegistry`, scope selection (`pattern`/`draft`/`simulation`), rule-ID ordering, status aggregation, rule-exception/contract safety, finding/coordinate bounds | `packages/validation/src/weave_validation/{types,registry,engine,rules/base}.py`, `tests/validation/test_framework.py` |
| T3.2 | `VAL-MAT-001..003` dimension/shape/bounds, `{0,1}` value scan, canonical encoding checks | `rules/matrix.py`, `tests/validation/test_rule_matrix.py` |
| T3.3 | `VAL-FLT-001..003` linear warp/weft and cyclic boundary scans per D-02, `L == K` legal, first violating coordinate/span/wrap evidence | `rules/floats.py`, `tests/validation/test_rule_floats.py` |
| T3.4 | `VAL-SYM-001..004` explicit symmetry modes, exact transform text, bounded mismatch list, odd/even dimensions, `both` deduplication | `rules/symmetry.py`, `tests/validation/test_symmetry.py` |
| T3.5 | `VAL-REP-001..003` exact tiling, fundamental-period metadata, structural repeat compatibility; `VAL-CON-001` documented conflict classes incl. inconclusive minima and decision bounds | `rules/repeat.py`, `rules/conflicts.py`, `rules/_util.py`, `tests/validation/test_rule_repeat.py`, `tests/validation/test_conflicts.py` |
| T3.6 | Immutable hash-linked `ValidationReport` (`schema 1.0`), canonical JSON, `from_document`/`verify`, deterministic human summary, bounded findings | `packages/validation/src/weave_validation/{report,render}.py`, `tests/validation/test_report.py` |
| T3.7 | Frozen draft/loom/simulation rule IDs and contracts plus registry extension points; no draft logic duplicated | `rules/draft.py`, `tests/validation/test_contracts.py` |
| T3.8 | Correction engine explicitly out of R1 (D-15/Q-18): no module, API, UI route or placeholder | `tests/validation/test_contracts.py` |
| T3.9 | Unit/property/negative/performance tests, golden validation corpus, updated design docs and progress dashboard | `tests/validation/`, `tests/golden/validations.json`, this page, [`validation-and-drafting.md`](validation-and-drafting.md), [`progress.md`](progress.md) |

Generators remain unvalidated; P3 is the authority that turns matrix/metadata
into a deterministic report. Draft and simulation scopes have no default rules
until P4/P5 and therefore return `inconclusive`, never `valid`.

## 2. Frozen implementation semantics

Pattern scope has 14 rules, sorted by rule ID in every report:

```text
VAL-CON-001
VAL-FLT-001  VAL-FLT-002  VAL-FLT-003
VAL-MAT-001  VAL-MAT-002  VAL-MAT-003
VAL-REP-001  VAL-REP-002  VAL-REP-003
VAL-SYM-001  VAL-SYM-002  VAL-SYM-003  VAL-SYM-004
```

- `VAL-MAT-001` checks positive shape, readable rectangular row strings, and
  the configured `max_dimension_warp`/`max_dimension_weft` (default 256).
- `VAL-MAT-002` scans both `to_cells()` and raw `to_rows()` to catch corrupted
  or reserved matrices; it rejects anything other than exact `0`/`1` and caps
  the coordinate sample while preserving `invalid_count`/`total_occurrences`.
- `VAL-MAT-003` requires `encoding = "warp_over=1"` on the context and on the
  matrix when present.
- `VAL-REP-001` checks exact whole-repeat tiling and records the first
  `{coordinate, expected, actual, source}` mismatch plus bounded coordinates.
- `VAL-REP-002` reports a smaller recorded fundamental period as `info` and an
  inconsistent recorded period as `warning` when `check_fundamental` is on;
  warnings/info do not change status to invalid.
- `VAL-REP-003` checks fundamental-vs-declared divisibility and structural
  repeat compatibility per generator family/variant (pre-transform orientation;
  90°/270° rotations swap repeat axes). Unknown family/variant is
  `inconclusive`.
- `VAL-FLT-001`/`002` are the linear warp/weft rules; `VAL-FLT-003` is the
  cyclic rule. `boundary = both` runs both scopes and reports them separately.
  `require_periodic_repeat = true` upgrades `linear` to `both` and the effective
  boundary is recorded. Cyclic runs wrap and are capped at the axis length;
  `L == K` is legal and `L > K` is invalid.
- Symmetry mode mapping is frozen: `horizontal` → `VAL-SYM-001` (`mirror_warp`,
  reverse rows), `vertical` → `VAL-SYM-002` (`mirror_weft`, reverse columns),
  `point` → `VAL-SYM-003` (`rotate_180`), `both` → `VAL-SYM-004` (both
  reflections). The exact transform string is stored in `expected` and
  evidence; all modes are defined for odd/even dimensions.
- `VAL-CON-001` implements only documented classes: `contradictory-constraints`,
  `float-minimum` (plain `1/1`, basket `2/2`, twill variants and parameter
  fallback, satin faces), `float-minimum-undecidable` (`inconclusive` INFO with
  `reason`/`decision_bound`), `symmetry-incompatibility`, `repeat-tiling`,
  `shaft-cap`, `treadle-cap` (`max_treadles = 0` disables the cap),
  `yarn-sequence-length`, `colour-sequence-membership`. All bounded evidence
  records `decision_bound`; no SAT search or conflict-free claim is made when
  undecided.

Safety and bounds:

- Rule exceptions/contract violations become error findings under that rule ID;
  malformed IR constraints become an invalid report with internal
  `VAL-SYS-001` (`category = system`).
- An empty applicable rule set produces `inconclusive` (`ok = false`).
- Coordinates per finding are capped at `max_coordinates` (default 64) and
  findings per rule at `max_findings_per_rule` (default 256) with a
  `finding-bound` summary finding preserving omitted severity/inconclusive
  state. `total_occurrences` retains the full count.
- Findings sort deterministically by `(rule_id, first pick, first end,
  message)`, with no-coordinate findings last.

## 3. Report, version and hash contract

- `schema_version = "1.0"`, `validator_version = "0.1.0"`,
  `rule_set_version = "1.0"`.
- Default rule-set snapshot hash:
  `86cd20a9113e1d8cc226f148c02e546c9564cc6f68a2ad382f232188cda04896`.
- `report_id` is `val_` + the first 24 hex characters of the canonical identity
  digest; `report_hash` is the full 64-hex digest. Both exclude `created_at`,
  so the same artifact/configuration/findings produce the same identity
  regardless of timestamp.
- `artifact_hash` links to the validated `PatternArtifact`/context; reports
  never embed matrix cells or unbounded coordinate payloads.
- `ValidationReport` is immutable; `to_document()`/`canonical_json()` provide
  canonical JSON; `from_document()` rejects unknown fields, version/type
  tampering, inconsistent summary/status/hash; `verify()` recomputes identity
  and status. `human_summary()` returns deterministic explanatory text.
- `tests/validation/test_report.py` covers immutability, stable keys, hash
  stability, `created_at` exclusion, roundtrip/tamper rejection, ordering,
  bounds and human summary determinism.

## 4. Golden validation corpus

`tests/golden/validations.json` contains 15 cases with provenance
`domain-review-pending`, `provisional: true`, validator/rule-set versions and
expected summary/findings/report hashes. `tests/golden/test_golden.py` rebuilds
each context and verifies status, `ok`, boundary, summary, rules evaluated,
artifact hash, report ID/hash, full findings document, reload equality and
`verify()`.

| Case | Status | E/W/I/Inc | Fired rules | `report_hash` |
|---|---|---|---|---|
| `positive-plain-2x2` | valid | 0/0/0/0 | — | `5c0314ae29dbd014083417db9a66dbf1dddafae1d220c16badec281e09fc3aff` |
| `positive-plain-4x4-expanded` | valid | 0/0/0/0 | — | `53325261632cd9928602309ae4c8efd4148c948fd69721429f1a22b5cf2b0256` |
| `positive-basket-2-2-4x4` | valid | 0/0/0/0 | — | `49cbeff6d8a57b797417e2317319b5a091a97097cff73daa3b5f1ea9b2224833` |
| `positive-twill-2-2-4x4` | valid | 0/0/0/0 | — | `c079d1884aa7a264534e7a7bb61f4a135e5a7e820f2ea8418a4500425c5f865e` |
| `positive-satin-5-warp-face` | valid | 0/0/0/0 | — | `a6880e470f3b52b7f02f28fc30592ad350e7a4e4c6014bf9a1c39643e6d19995` |
| `positive-diamond-8x8-symmetry-both` | valid | 0/0/0/0 | — | `a894a12507aeda729806e0430c7fa70a0a2d385e029dee9d147b1db7f68abaec` |
| `positive-herringbone-8x4` | valid | 0/0/0/0 | — | `c3674dae69092de76e3c33645bf5c00d9608ad91643f4ca2db05d2daf24d2c5f` |
| `negative-cyclic-wrap-warp` | invalid | 1/0/0/0 | `VAL-FLT-003` | `fa1283905f8df1abd29b7a2d05ea408dfb532cdfb2b689cc86d062860d5f1d55` |
| `negative-cyclic-wrap-weft` | invalid | 1/0/0/0 | `VAL-FLT-003` | `7bf9ced0164851e074a79225c6e280a0df640bd7f6fd5fac91cc31d3e86aadf7` |
| `negative-linear-warp-k-plus-one` | invalid | 1/0/0/0 | `VAL-FLT-001` | `dd8cddd9d73ae823798b9cf679acfc5fb123496d037b6ec0cea3d02222030a5c` |
| `negative-linear-weft-k-plus-one` | invalid | 1/0/0/0 | `VAL-FLT-002` | `8749dd28b7d3c83d8e914f44433b9ade3fd1cfb739803b17485f920c5c7f6457` |
| `negative-tiling-mismatch` | invalid | 3/0/0/0 | `VAL-CON-001`, `VAL-REP-001`, `VAL-REP-003` | `d558519bc4efcf62b17f98fc9feb108e05e59baefbd7d741933a1d75eaafb381` |
| `negative-symmetry-horizontal-plain` | invalid | 2/0/0/0 | `VAL-CON-001`, `VAL-SYM-001` | `8f9452efe4bd71c847c163c0144bc2b827615c1caf792587c772902836ebc0cd` |
| `negative-float-minimum-conflict-twill` | invalid | 8/0/0/0 | `VAL-CON-001` ×2, `VAL-FLT-001` ×3, `VAL-FLT-002` ×3 | `bbcfcf5f4ee36d09bda1e193ce22edc9f9eafeffb005b78e8168f9401b960a18` |
| `inconclusive-unknown-satin-variant` | inconclusive | 0/0/3/3 | `VAL-CON-001` ×2, `VAL-REP-003` | `79505b6d36709325e8b8b712015d2554cb36bae43ad36a0608f78d76ba7b49d3` |

## 5. Test evidence

Last full local run: **599 passed** (238 in `tests/validation`, 32 in
`tests/golden` including the 15 validation cases); Ruff clean; strict mypy clean
across 42 source files in the five package source trees; docs validation passes.

- `test_framework.py`: registry ordering/scope, status aggregation, rule
  failure/contract safety, finding bounds, configuration errors, system rule.
- `test_rule_matrix.py`, `test_rule_repeat.py`, `test_rule_floats.py`,
  `test_symmetry.py`, `test_conflicts.py`: per-rule positive, negative,
  status/ordering/report-field tests including cyclic wrap, K/K+1, odd/even
  symmetry, coordinate bounding, inconclusive float minima, all conflict
  classes and decision bounds.
- `test_validation_properties.py` (Hypothesis): float validation agrees with
  domain `check_floats` (boundary/direction/limit/length/wraps/first violating
  coordinate), K/K+1 legality, tiled matrices and single-cell flip detection,
  symmetry vs direct transform over random matrices/modes, report
  roundtrip/hash determinism.
- `test_report.py`: immutability, schema keys, hash/id stability, `created_at`
  exclusion, tamper rejection, bounds and deterministic human summary.
- `test_contracts.py`: frozen draft/loom/simulation IDs/contracts/categories,
  registry extension points, default registry empty for draft/simulation, no
  correction API/module.
- `test_integration.py`: all five valid golden DSL artifacts compile → generate
  → validate from IR (`valid`, 0 findings), rotated herringbone artifacts,
  diamond symmetry, twill float violation end-to-end.
- `test_validation_performance.py`: 256×256 worst case under 2 s with bounded
  findings and report payload.

## 6. Performance (NFR-PERF-03)

Environment: Windows 11 Home Single Language (version 10.0.26300, build 26300),
Intel Core i5-11320H @ 3.20 GHz (4 cores / 8 logical), 7.8 GB RAM, CPU-only
execution, Python 3.12.1.

Workload: 2/2 twill generated region 256×256 (declared repeat 4×4), constraints
`max_float_warp = max_float_weft = 4`, `symmetry = horizontal`,
`require_periodic_repeat = true`, `boundary = both`, 3 warm-up runs followed by
15 measured runs. This worst case triggers both `VAL-CON-001` and `VAL-SYM-001`
with 16,384 mismatches each.

| Workload | Min | Median | p95 | Max | Result |
|---|---|---|---|---|---|
| 256×256 twill worst case (invalid) | 0.6095 s | 0.6298 s | 0.6444 s | 0.6631 s | 2 findings; 64 coordinates each; totals 16,384 each; canonical JSON 5,012 bytes |
| 256×256 twill default (valid) | 0.1151 s | 0.1174 s | 0.1210 s | 0.1333 s | 0 findings; canonical JSON 1,078 bytes |

The ≤ 2 s target is met with margin. Findings/coordinates are bounded and the
report remains small because it stores counts plus capped samples and links to
the artifact hash instead of embedding matrix cells.

## 7. Limitations and follow-ups

- **Textile domain review Deferred (future scope).** The frozen D-11 structure
  formulas, reference matrices, float conventions, symmetry axis naming and
  golden expectations are implemented as confirmed decisions, but they remain
  provisional and are not claimed as domain-validated; expert review
  (`domain-review-checklist.md` DR-01..DR-10) is Deferred (future scope) per D-22
  (owner, 2026-12-24) and is not a current-phase blocker.
- **Draft and simulation rules.** P3 freezes their IDs/contracts and registry
  extension points; concrete evaluation is implemented in P4 (draft/loom) and
  P5 (simulator) through separate registries. The default pattern-only registry
  still reports `inconclusive` for draft/simulation scopes, leaving P3 golden
  report hashes unchanged; see [`p4-draft-generation.md`](p4-draft-generation.md)
  and [`p5-simulator.md`](p5-simulator.md).
- **Correction engine.** Deferred out of R1 by D-15/Q-18; no API/UI placeholder
  exists.
- **Frontend.** P7 visualization (commits `8e8baeb`/`4aa04b9`), P8 integration (commit `9c11555`) and P9 hardening/acceptance are Done for the local release candidate `0.1.0` (`v0.1.0-rc1` after commit; P7 browser build/9 Vitest/5 Playwright E2E pass; PostgreSQL/Docker runtime not executed); P3 adds no web UI changes.

Reproduce the checks from the repository root:

```bash
uv run pytest tests/validation -q
uv run pytest tests/golden -q
uv run pytest -q
uv run ruff check .
uv run mypy packages/domain/src packages/dsl/src packages/compiler/src packages/patterns/src packages/validation/src
uv run python scripts/check_docs.py
```
