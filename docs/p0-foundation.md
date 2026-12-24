# P0 — Foundation evidence

Status: **Done** (2026-12-17). The deterministic foundation is implemented and
tested, and the local model feasibility spike is measured and recorded. Textile
claims remain provisional; DR-01..DR-10 domain review is Deferred (future scope)
per D-22 (owner, 2026-12-24) and is not an active current-phase blocker (see
[`domain-review-checklist.md`](domain-review-checklist.md)), not an open
software task. This page records what exists, where it lives and what remains.

Last updated: 2026-12-24.

> **Historical policy note (D-20, 2026-12-21; provider amendment 2026-12-24):** P0 was executed under the
> D-17/Q-19 local-only envelope recorded below. D-20 subsequently approved
> optional cloud-assisted LoRA/QLoRA training and synthetic-only evaluation
> sweeps via Google Colab (and, per the 2026-12-24 amendment, Kaggle Notebooks
> T4 x2 for long synthetic-only runs) for synthetic/curriculum data only, with local
> training and inference remaining default/fallback, R1 guardrails and
> human-data rules unchanged, and D-09 thresholds unchanged. Statements below
> about "no cloud" describe the P0 baseline and are superseded only for
> synthetic/curriculum P6 runs; see [`decisions.md`](decisions.md).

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

Completed locally on the reference workstation (GTX 1650, 4 GB VRAM, 8 GB RAM;
no cloud/remote compute, D-17/Q-19). Harness and 31-case hand-authored prompt/spec
set live in `ml/spike/`; measurements and failure analysis are in
[`model-spike.md`](model-spike.md) and `ml/spike/results/`.

| Candidate / run | Schema | Exact | Unsupported hallucinations | Latency p95 | Peak VRAM |
|---|---|---|---|---|---|
| Qwen2.5-0.5B fp16 baseline | 80.65% | 25.81% | 2/7 | 5.176 s | 1.835 GB |
| Qwen2.5-0.5B + 60-step LoRA (in-sample) | 100% | 61.29% | 1/7 | 5.709 s | 1.972 GB |
| Qwen2.5-1.5B NF4 baseline | 100% | 41.94% | 7/7 | 11.985 s | 2.408 GB |
| SmolLM2-1.7B NF4 baseline | 100% | 48.39% | 2/7 | 13.667 s | 1.603 GB |
| Qwen2.5-1.5B QLoRA 5-step smoke | — (fit check only) | — | — | — | 4.275 GB peak / 4.767 GB reserved (spill) |

- An initial 0.5B fp16-adapter smoke produced NaNs; the fixed fp32-adapter +
  `GradScaler` run was finite (0 non-finite steps/parameters, 112.85 tokens/s).
- The 0.5B adapter evaluation is in-sample (the 31 examples were also the smoke
  training examples), so it is not a held-out quality result.
- The rule baseline scores 100% on the hand-authored set (harness sanity check
  only); it is not evidence of generalization.
- At P0 time none of the measured runs met D-09; the 0.5B adapter numbers were
  in-sample only and the P6 evaluation had not yet run. P6 later executed under
  D-20/D-21 and is Done as a phase (2026-12-24): the deterministic language path
  is authoritative and the SLM/front-end diagnostic is closed as synthetic
  diagnostic only and not selected; no SLM is selected for A1, and human
  evidence/A1 acceptance and DR-01..DR-10 domain review are Deferred (future
  scope) per D-22. The historical P0 recommendation was local-only P6 with the
  0.5B candidate first, no cloud, no 7B, and no lowering of thresholds; D-20/D-21
  later approved optional synthetic-only cloud runs under guardrails, while
  local-only remains default/fallback and 7B+ still requires a separate owner
  decision. The 0.5B model remained the comfortable local adaptation target; the
  1.5B QLoRA smoke had no 4 GB VRAM memory margin (4.275 GB peak / 4.767 GB
  reserved, ~26.8 s/step); SmolLM2's first load took 271.8 s.
- The deterministic DSL emitter/compiler/validator remains the authoritative
  path; model output is untrusted until schema/grammar/capability validation.

## 9. Residual risks

| Risk | Owner | Blocks |
|---|---|---|
| Textile formulas and golden matrices not domain-reviewed (`domain-review-checklist.md` DR-01..DR-10) | Project owner/domain reviewer | Deferred (future scope) per D-22 (owner, 2026-12-24); not a current-phase blocker. Claims remain provisional; blocks certified textile claims only when review resumes |
| No SLM selected / A1 not met | ML workstream | Deterministic language path authoritative; P6 SLM/front-end diagnostic closed synthetic only/not selected; human evidence/A1 acceptance and DR-01..DR-10 Deferred (future scope) per D-22; D-09 thresholds unchanged |
| 1.5B QLoRA lacked local memory margin; 0.5B was local training target | ML workstream | D-21 ran 0.5B/1.5B/3B candidates via approved synthetic-only cloud (1.5B failed gates; 3B paused at step-200); local-only remains default/fallback |
| P7 visualization and P8 integration implementation Done (P7 commits `8e8baeb`/`4aa04b9`, P8 commit `9c11555`); P9 Done as local release candidate `0.1.0` (`v0.1.0-rc1` after commit) with local scope limitations (PostgreSQL/Docker not executed; no public deployment/A1 claim) | Application workstream | P7/P8/P9 local release candidate complete |
| Single-error syntax recovery documented as accepted v1.0 scope (`p1-compiler-ir.md` §7) | DSL workstream | — (not an open P1 blocker) |
