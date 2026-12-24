# P4 — Draft generation and loom mapping evidence

Status: **Done** (implementation and tests complete locally; textile formulas and
golden drafts remain provisional; DR-01..DR-10 domain review is Deferred (future
scope) per D-22 (owner, 2026-12-24), not a current-phase blocker). This page records the P4 draft/profile contract, deterministic grouping
and realization algorithms, verification integration, golden draft corpus and
measured performance. The normative draft/loom model is
[`validation-and-drafting.md`](validation-and-drafting.md) (§7–9) and
[`domain-model.md`](domain-model.md) (§7–8); implementation lives in
`packages/drafts` (`weave_drafts`), draft rules in
`packages/validation/src/weave_validation/rules/draft_checks.py`, and golden
drafts in `tests/golden/p4-drafts.json`.

Last updated: 2026-12-19.

## 1. What is implemented

| Task | Deliverable | Location |
|---|---|---|
| T4.1 | Immutable canonical `DraftArtifact` (`drf_` + 24 hex, `draft_hash`, pattern/profile parent links, counts, threading/lift plan/tie-up/treadling/reed/provenance); extended versioned `LoomProfile` and seeded bounded profiles with deterministic explicit/auto selection | `packages/drafts/src/weave_drafts/{artifact,profiles,options,errors}.py`, `packages/domain/src/weave_domain/registry.py`, `tests/drafts/test_draft_artifact.py`, `tests/drafts/test_profiles.py` |
| T4.2 | Column-signature shaft grouping: first-occurrence deterministic order, contiguous 1-based shafts, heddle-capacity split chunks, shortage diagnostics carrying required/available and distinct-signature counts | `threading.py`, `tests/drafts/test_threading.py` |
| T4.3 | Canonical direct lift plan for every pick (ascending shaft sets, all split shafts included), empty-lift detection, pick/source-row provenance | `lift_plan.py`, `tests/drafts/test_lift_plan.py`, generation provenance tests |
| T4.4 | Distinct lift sets mapped one treadle per pick in first-occurrence order; no merging/dropping; direct-lift-only vs combined realization; mechanism/treadle capability errors | `treadles.py`, `tests/drafts/test_treadles.py`, `tests/drafts/test_generation.py` |
| T4.5 | Reconstruction `R[j,i] = threading[i] ∈ lift_plan[j]` using tie-up/treadling derivation first; concrete `VAL-DRF-001..005` / `VAL-LOOM-001..004` through the P3 framework; hash-linked draft-scope verification report; invalid blocks | `verification.py`, `packages/validation/src/weave_validation/rules/draft_checks.py`, `tests/drafts/test_validation_rules.py`, `tests/drafts/test_verification.py` |
| T4.6 | Minimal `ReedMetadata` (`beat_up_enabled`, `pick_progression = "sequential"`, optional positive `reed_width_mm`); bounds/enforcement only when profile configures a width; documented as non-physical control metadata | `options.py`, `tests/drafts/test_draft_artifact.py`, `tests/drafts/test_generation.py` |
| T4.7 | Canonical JSON/hash/versioning: no timestamps, sorted keys/sets, parent hashes, deterministic bytes/hash for identical inputs, versioned algorithm `signature-grouping` v1.0 | `artifact.py`, `generation.py`, `tests/drafts/test_draft_artifact.py`, `tests/drafts/test_generation.py` |
| T4.8 | Core `generate_draft`/`build_draft`/`verify_draft` API and `weave-draft` CLI (design source or pattern JSON + profile → draft + verification report, structured capability errors); golden corpus; property/negative/CLI/performance tests; docs/progress | `generation.py`, `verification.py`, `cli.py`, `tests/golden/p4-drafts.json`, `tests/drafts/`, this page, [`validation-and-drafting.md`](validation-and-drafting.md), [`progress.md`](progress.md) |

P3's frozen `rules/draft.py` contract module remains free of generation logic
and `DEFAULT_REGISTRY` remains pattern-only; draft evaluation uses the separate
`default_draft_rules()` / `DEFAULT_DRAFT_REGISTRY`. The default pattern rule-set
hash is unchanged (`86cd20a9…`), and all P3 golden report hashes still match.

## 2. Loom profiles and capability diagnostics

`LoomProfile` is versioned (`profile_version = "1.0"`), `loom_type = "dobby"`,
bounded 1..24 shafts (defaults 2..24), 0..24 treadles, 1..4096 picks,
1..256 repeat per axis, with optional `heddle_capacity`, optional
`reed_width_mm` (mm), booleans `supports_direct_lift_plan`,
`supports_treadle_tie_up`, `supports_empty_lift_sets`, and derived
`supported_operations`. `to_document()` emits all fields including
`supported_operations`; `content_hash()` hashes that canonical document;
`from_document()` requires core fields, rejects unknown fields and rejects
inconsistent `supported_operations`. Optional limits are enforced only when
configured, never clamped.

Seeded demo/test profiles (not hardware claims):

| Profile | Version | Shafts | Treadles | `max_picks` | Repeat | Direct / treadle | Empty lifts | Heddle / reed |
|---|---|---|---|---|---|---|---|---|
| `r1-default` | 1.0 | 2..24 | 0..24 | 4096 | 256×256 | yes / yes | no | unconfigured |
| `dobby-4` | 1.0 | 2..4 | 0..4 | 4096 | 256×256 | yes / yes | no | unconfigured |
| `dobby-8` | 1.0 | 2..8 | 0..8 | 4096 | 256×256 | yes / yes | no | unconfigured |
| `dobby-16` | 1.0 | 2..16 | 0..16 | 4096 | 256×256 | yes / yes | no | unconfigured |

`auto`/`None` selection sorts all seeded candidates by
`(max_shafts, max_treadles, profile_id)` and chooses the smallest that accepts
the pattern dimensions, shaft count (after heddle splits), distinct lift sets
for the selected realization, and reed width. Explicit selection accepts a
`LoomProfile`, a seeded ID, or a profile document. Unknown IDs raise
`DRAFT_UNKNOWN_PROFILE`; malformed documents raise `DRAFT_INVALID_PROFILE`
(wrapped as `DraftProfileError`).

Capability failures raise `DraftCapabilityError` with actionable machine-readable
fields (`resource`, `required`, `available`, `required_shafts`,
`required_treadles`, `available_shafts`, `available_treadles`,
`distinct_signatures`, `signature_count`, `profile_id`, frozen `details`,
`expected`, `actual`), `to_diagnostic()` (`stage = capability`) and
`to_document()` (`status = "capability_error"`). Codes cover shafts, treadles,
mechanism/realization, reed width, max picks, repeat bounds, empty lifts, and
`DRAFT_CAPABILITY_UNKNOWN` ("unknown within search bound"). No draft artifact is
emitted on failure.

## 3. Artifact, algorithm and verification contract

- **Grouping:** ends are grouped by identical column signature in first
  occurrence by end index; shafts are contiguous `1..N`; a configured
  `heddle_capacity` splits a group into end-order chunks of at most that size and
  every split shaft is included in lifts. Shaft count = distinct signatures +
  heddle splits.
- **Lift plan:** canonical direct lift plan per pick with strictly ascending
  unique 1-based shaft IDs; empty lifts are rejected unless the profile sets
  `supports_empty_lift_sets = true`.
- **Treadle realization:** distinct lift sets in first-occurrence pick order map
  to treadles `1..N`; `tie_up` uses canonical 1-based string keys to ascending
  shaft sets; `treadling` selects one treadle per pick (D-05). Distinct sets are
  never merged; unused treadles are rejected.
- **Realization:** `direct_lift_plan` (no tie-up/treadling) or
  `direct_lift_plan+treadle_tie_up`. `auto` produces tie-up/treadling when the
  profile supports and has capacity for the required treadles, otherwise falls
  back to direct-only when direct lift is supported and records a deterministic
  warning. Requested direct/treadle mechanisms that are unsupported fail with
  `DRAFT_CAPABILITY_MECHANISM`/`DRAFT_CAPABILITY_TREADLES`.
- **Artifact identity:** `DraftArtifact` is frozen with normalized nested data.
  `hashed_document()` excludes only `draft_id`/`draft_hash` and includes
  `artifact_type`, `schema_version`, `pattern_id`, `pattern_hash`, full
  `loom_profile`, `loom_profile_ref` (`profile_id`/`profile_version`/
  `profile_hash`), `profile_selection`, `realization`, `rows`, `columns`,
  `shaft_count`, `treadle_count`, `threading`, `lift_plan`, `tie_up`,
  `treadling`, `reed`, `compiler_version`, `algorithm`, `algorithm_version`,
  `warnings` and `provenance`. `draft_hash = sha256(canonical JSON(identity))`
  (no timestamps/floats); `draft_id = "drf_" + draft_hash[:24]`.
  `to_document()` adds both; `from_document()` rejects unknown fields, tampered
  topology/profile-ref/hash/id values and missing `draft_id`/`draft_hash`;
  `verify()` recomputes the contract.
- **Provenance:** algorithm/version, selection/realization, pattern and profile
  references, distinct signatures, counts, heddle capacity/splits, deterministic
  group documents, and per-pick `{pick, source_pick, source_row, lift_set,
  treadle}` links to source matrix rows; plus warnings/versions and
  `domain_review_status = "domain-review-pending"`.
- **Verification:** `verify_draft` builds a P3 `ValidationContext` with the
  source matrix, draft artifact hash and canonical draft payload and runs
  `DEFAULT_DRAFT_REGISTRY` (nine rules sorted by ID). Reports have
  `scope = "draft"`, `artifact_hash = draft.artifact_hash()`,
  `rule_set_hash = 6f15846a53d00b8e05a1e4d90b7bf8c13372f7323c1450cb823f2ba140e1281f`,
  and the P3 immutable/hash-linked report contract. Parent `pattern_hash`
  mismatch yields an invalid `VAL-SYS-001` report. `ensure_draft_valid` /
  generation raise `DraftVerificationError` carrying the report on any
  non-`valid` status; malformed/missing draft/profile fields produce findings
  (never rule exceptions). `generate_draft` returns a `DraftResult` exposing
  `draft`, `verification` (aliases `artifact`, `report`) and delegated draft
  fields/methods; `build_draft` returns the verified `DraftArtifact`;
  `DraftResult.to_document()`/`canonical_json()` combine both documents.

Draft rules implemented: `VAL-DRF-001` shaft references, `VAL-DRF-002` treadle
references, `VAL-DRF-003` one threading per warp end, `VAL-DRF-004` legal lift
set per pick plus one-treadle-per-pick agreement, `VAL-DRF-005` reconstruction
equality (tie-up/treadling derivation first; bounded coordinates/first
mismatch/counts), `VAL-LOOM-001` shaft bounds, `VAL-LOOM-002` treadle bounds
when used, `VAL-LOOM-003` required mechanism and empty-lift support,
`VAL-LOOM-004` configured max picks/repeat/heddle/reed limits.

## 4. Golden draft corpus

`tests/golden/p4-drafts.json` has provenance `domain-review-pending`,
`provisional: true`, schema/compiler/algorithm versions and expected topology,
`draft_id`/`draft_hash`, profile reference/hash and verification report hashes.
`tests/drafts/test_draft_golden.py` rebuilds each structure, generates the draft,
asserts all expected fields, reloads artifact/report with `from_document()` +
`verify()`, reconstructs the matrix and checks count invariants; capability
failure expects `DRAFT_CAPABILITY_SHAFTS` with 4 required / 2 available.

| Case | Profile | Shafts/Treadles | Threading | Lift plan | `draft_hash` | `report_hash` |
|---|---|---|---|---|---|---|
| `plain-2x2` | auto → `dobby-4` | 2 / 2 | `[1, 2]` | `[[1], [2]]` | `2d98a344b039d58e719e05749a7ed923f290f587dcb54acff245e11e7ef7237c` | `e5d3fc81afaeb00f974b248524d52d9759b0fd31814716ab1933493904784496` |
| `twill-2-2-4x4` | auto → `dobby-4` | 4 / 4 | `[1, 2, 3, 4]` | `[[1,2], [2,3], [3,4], [1,4]]` | `455c4b8ea222419aa6f9dd62219315319cb769a8b331f6a66fea0c20b6f55ef2` | `2f781495d2f66ee24e8a5edb7c22ead13c51b91defbf33dae5129021f156e79f` |
| `basket-2-2-4x4` | auto → `dobby-4` | 2 / 2 | `[1, 1, 2, 2]` | `[[1], [1], [2], [2]]` | `98f30fa8ec1944d381b9973d3d2471b6735dd67b3289a209ffc79049ec44e695` | `3c127ed1e07eaa7270cfd0e78e961da914d4bd888e94664956dfd55db909a31f` |
| `satin-5-end-5x5` | auto → `dobby-8` | 5 / 5 | `[1, 2, 3, 4, 5]` | 5 distinct 4-shaft lift sets (see corpus) | `e9765be92e7862ea2f26c2b0117eea976125ed5570fcb58fa0346fb28e1316be` | `341d9028b97a6d8a870ee53dcd572260be2faef7fa62904d2deb6d2fdc026188` |
| `twill-2-2-8x8-expansion` | auto → `dobby-4` | 4 / 4 | `[1,2,3,4,1,2,3,4]` | 4 lifts repeated twice | `eab98abb68611e9858018fbb9b5cecf79688e58920d593731c5016adf11c01cd` | `f3775bbefed1eb8a181f512245aad49b1f05fefdaf77c439acd2bad610b82898` |

Capability failure case: `twill-2-2-4x4-dobby-2-shaft-shortage` (profile
`dobby-2`, 2..2 shafts) returns `DRAFT_CAPABILITY_SHAFTS`, `required = 4`,
`available = 2`, `required_shafts = 4`, `available_shafts = 2`,
`distinct_signatures = 4`, `signature_count = 4`, `expected = ["2..2 shafts"]`,
`actual = "4 shaft(s) required"` and emits no draft. `twill-2-2-4x4` canonical
lift/tie-up last set is `[1, 4]`; the P3 reference `tests/golden/drafts.json`
uses equivalent set order `[4, 1]` and remains untouched.

## 5. Test evidence

Last full local run: **680 passed** (81 in `tests/drafts`, including 7 P4 golden
tests: corpus header, 5 draft cases and the capability failure; the 599 existing
P0-P3 tests are unchanged); Ruff clean; strict mypy clean across 55 source files
in the six package source trees; docs validation passes.

- `test_profiles.py`: seeded bounds/documents/hashes, malformed/unknown profile
  rejection, deterministic auto selection (4/8/16 shafts), shaft/treadle/empty
  lift/repeat/max-pick capability failures, option/reed handling.
- `test_threading.py`, `test_lift_plan.py`, `test_treadles.py`: first-occurrence
  grouping, 1-based IDs, heddle-capacity chunk splits/flags, sorted lift sets,
  empty-pick detection, distinct lift sets and one-treadle-per-pick realization,
  no merging, malformed heddle capacity rejection.
- `test_draft_artifact.py`: exact document keys/identity/hashes, frozen immutability,
  canonical JSON, roundtrip `from_document`, tamper/unknown/missing field
  rejection, constructor validation negatives, reed metadata normalization,
  direct-only draft shape.
- `test_generation.py`: golden structures (plain, twill, basket, satin, 8×8
  expansion, diamond, herringbone), reconstruction, determinism/identical
  bytes/hash, explicit vs auto profiles, profile references, provenance
  group/pick/source-row links, direct vs treadle realization, auto fallback
  warning, heddle splits and warnings, shaft/treadle/mechanism/reed/max-pick/
  repeat/empty-lift capability errors, document profile input, wrong-type errors.
- `test_validation_rules.py`: isolated positive/negative tests for all nine
  `VAL-DRF-*`/`VAL-LOOM-*` rules, malformed contexts without rule exceptions,
  reconstruction bounded coordinates/omitted counts, tie-up derivation priority,
  configured vs unconfigured limits, frozen mapping semantics.
- `test_verification.py`: valid report scope/hash/rules, deterministic IDs and
  `created_at` exclusion, parent-hash mismatch `VAL-SYS-001` invalid report,
  tampered topology/pattern-hash rules mismatch, `DraftVerificationError`
  carrying report, context/payload shape, configuration errors, result type.
- `test_draft_cli.py`: `.weave` source and `--pattern-json` paths, profiles/seeded/
  custom file, realization/reed options, `--out` canonical file, structured
  capability/profile/pattern/compile errors, exit codes 0/1/2.
- `test_property.py` (Hypothesis): grouping/lift/treadle invariants and full
  draft reconstruction + count/shaft/treadle invariants over small random
  matrices (including heddle splits/empty lifts).
- `test_draft_performance.py`: NFR-PERF-04 256×256 draft generation/report bounds.

## 6. Performance (NFR-PERF-04)

Environment: Windows 11 Home Single Language (version 10.0.26300, build 26300),
Intel Core i5-11320H @ 3.20 GHz (4 cores / 8 logical), 7.8 GB RAM, CPU-only
execution, Python 3.12.1. Workload: 2/2 twill generated region 256×256
(declared repeat 4×4), auto profile → `dobby-4` (4 shafts, 4 treadles), 3
warm-up runs followed by 15 measured runs.

| Workload | Min | Median | p95 | Max | Result |
|---|---|---|---|---|---|
| 256×256 twill draft + verification | 0.1779 s | 0.1870 s | 0.1917 s | 0.1984 s | `valid`, 0 findings; draft canonical JSON 157,947 bytes; verification report canonical JSON 1,010 bytes |

The ≤ 5 s target is met with wide margin. Verification findings/coordinates are
bounded by the P3 report contract; the report links to the draft hash rather than
embedding draft cells.

## 7. Limitations and follow-ups

- **Textile domain review Deferred (future scope).** D-05 signature grouping and
  the frozen D-11 structure matrices are implemented as confirmed decisions, but
  they remain provisional and are not claimed as domain-validated; expert review
  (`domain-review-checklist.md` DR-01..DR-10, including draft threading/tie-up/
  treadling terminology and shaft/treadle minima) is Deferred (future scope) per
  D-22 (owner, 2026-12-24) and is not a current-phase blocker.
- **No conventional draft aesthetics.** R1 produces executable drafts that
  reconstruct the matrix (D-05/Q-01); point draws, straight draws, tie-up
  minimization, multiple treadles per pick and conventional hand-weaving style
  rules are deferred.
- **Flat/cylindrical heddle and physical reed models.** Only optional capacity
  bounds and minimal simulator control metadata are modeled; R1 is not a
  physical beat-up/tension/reed simulation.
- **Simulation.** P5 consumes the verified `DraftArtifact`; deterministic
  execution, atomic pick commits, replay/snapshots and concrete `VAL-SIM-001..003`
  rules are implemented and evidenced in [`p5-simulator.md`](p5-simulator.md). Any
  invalid/inconclusive draft or capability failure blocks simulation.
- **Frontend.** P7 visualization (commits `8e8baeb`/`4aa04b9`), P8 integration (commit `9c11555`) and P9 hardening/acceptance are Done for the local release candidate `0.1.0` (`v0.1.0-rc1` after commit; P7 browser build/9 Vitest/5 Playwright E2E pass; PostgreSQL/Docker runtime not executed); P4 adds no web UI changes.

Reproduce the checks from the repository root:

```bash
uv run pytest tests/drafts -q
uv run pytest tests/drafts/test_draft_golden.py -q
uv run pytest -q
uv run ruff check .
uv run mypy packages/domain/src packages/dsl/src packages/compiler/src packages/patterns/src packages/validation/src packages/drafts/src
uv run python scripts/check_docs.py
```
