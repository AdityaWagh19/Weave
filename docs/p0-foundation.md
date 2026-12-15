# P0 — Foundation evidence

Status: **In progress**. The deterministic foundation is implemented and tested;
the local model feasibility spike and textile-domain review are still open
evidence items. This page records what exists, where it lives and what remains.

Last updated: 2026-12-15.

## 1. Decision baseline (T0.1)

- `docs/decisions.md` was confirmed by the project owner on 2026-12-15:
  D-01..D-17 and Q-01..Q-19.
- The documentation and plans were reconciled with the confirmed choices and
  committed before implementation started.
- Domain review is an evidence obligation, not an open decision. Every golden
  structure record is `provisional: true` until a reviewer signs it off.

## 2. Domain contract (T0.2)

Implemented in `packages/domain/src/weave_domain`:

| Contract | Module | Tests |
|---|---|---|
| Matrix: rows=picks, columns=ends, `1`=warp over, immutable rows | `matrix.py` | `tests/domain/test_matrix.py` |
| Floats: directional runs, linear/cyclic scopes, at-limit vs over-limit, wrap coordinates | `floats.py` | `tests/domain/test_floats.py` |
| Repeat: declared vs generated vs fundamental, exact tiling, divisibility | `repeat.py` | `tests/domain/test_repeat.py` |
| Canonical JSON/hash: sorted keys, UTF-8, floats rejected | `canonical.py` | `tests/domain/test_canonical.py` |

The conventions are normative in `docs/domain-model.md` §1–4. The implementation
deliberately does not treat a generated region as a new structural repeat.

## 3. Golden corpus (T0.3)

`tests/golden/` contains machine-readable reference records:

- `structures.json`: plain 2×2 and 4×4 expansion, 2/2 basket, 2/2, 2/1 and 3/1
  twills, a 4×4 twill tiled to 8×8, 5-end move-2 warp satin and its sateen
  complement, 8-end move-3 satin, and the 8×8 diamond / 8×4 herringbone
  constructions.
- `floats.json`: exactly-at-limit, one-over, cyclic-wrap and weft-run cases.
- `drafts.json`: the 4×4 2/2 twill signature-grouped draft with threading,
  lift plan, tie-up, treadling and reconstruction.

Every record carries provenance and review status. `tests/golden/test_golden.py`
checks dimensions, declared/fundamental repeat, float maxima and draft
reconstruction.

## 4. Artifact/canonicalization boundary (T0.4)

Implemented in `packages/domain/src/weave_domain/artifacts.py`:

- `ArtifactEnvelope` is immutable, typed by `ArtifactType`, carries stable
  `artifact_id`, `schema_version` and `parent_hashes`.
- `created_at` is outside the hashed document. Identical payloads hash identically.
- `from_document` verifies the recorded `content_hash`; tampering is rejected.
- `DesignBundle` lists hash-linked artifacts, rejects duplicate IDs and hashes
  independently of artifact order.
- Floats are rejected by canonicalization; physical values must be integers,
  decimal strings or typed quantities with canonical units.

Test vector: canonical JSON `{"a":1,"b":2}` hashes to
`43258cff783fe7036d8a43033f830adfc60ec037382473548ac742b888292777`.
Evidence: `tests/domain/test_artifacts.py`, `tests/domain/test_canonical.py`.

## 5. Grammar and parser spike (T0.5)

- Grammar v1.0: `packages/dsl/src/weave_dsl/grammar.lark`.
- Typed AST: `packages/dsl/src/weave_dsl/ast.py`.
- Parser/semantics: `packages/dsl/src/weave_dsl/parser.py`,
  `semantics.py`.
- Result and limitations: `docs/parser-spike.md`.
- Tests: `tests/dsl/test_parser.py`.

## 6. Repository, CI and frontend baseline (T0.6)

- Python workspace: root `pyproject.toml`, `uv.lock`, `packages/domain`,
  `packages/dsl`.
- Frontend shell: `apps/web` (React + TypeScript + Vite); `pnpm build` succeeds.
- CI: `.github/workflows/ci.yml` runs docs validation, Ruff, mypy, pytest and the
  frontend build.
- Docs validation: `scripts/check_docs.py` checks relative links, fenced blocks
  and D/Q references.

## 7. Registries and diagnostics (T0.7)

- Frozen structure/loom/transform contracts: `packages/domain/src/weave_domain/registry.py`.
- Stable error codes, severities, stages, spans and report envelope:
  `packages/domain/src/weave_domain/diagnostics.py`.
- D-11 registry names and Q-09 loom defaults are executable values, not prose.
- No generator implementation is claimed in P0.

## 8. Local model feasibility (T0.8)

Not yet measured. The P6 plan remains bounded by D-08/D-17: benchmark the three
candidate models, run the 0.5B LoRA/QLoRA smoke test first and the 1.5B 4-bit
QLoRA smoke test only if it fits. No cloud/remote training is approved.

The spike must record peak VRAM/RAM, throughput, schema validity, slot accuracy,
latency and failure modes for the hand-authored prompt/spec set. Until it runs,
P6's model gate is unproven; the deterministic DSL emitter remains the reliable
path.

## 9. Residual risks

| Risk | Owner | Blocks |
|---|---|---|
| Textile formulas and golden matrices not domain-reviewed | Project owner/domain reviewer | Certified textile claims, not code start |
| Model spike not run | ML workstream | P6 model selection/threshold evidence |
| Frontend/API integration not started | Application workstream | P7/P8 |
| Error recovery stops at first syntax error | DSL workstream | P1 refinement |
