# WEAVE R1 Release Checklist and Scope Reconciliation

Status (2026-12-25): **P9 Done — local release candidate `0.1.0`** (will be
tagged `v0.1.0-rc1` after the P9 commit). P7 visualization is Done (commits
`8e8baeb`, `4aa04b9`), P8 backend implementation is Done (commit `9c11555`,
local SQLite evidence; PostgreSQL/Docker not executed), and P9 hardening/
acceptance evidence is complete for the local release candidate (P9 changes
are in the working tree pending commit/tag). No public deployment or accepted
A1 claim is made; A1 and DR-01..DR-10 domain review remain Deferred (future
scope) per D-22.

Canonical evidence: [`benchmark-report.md`](benchmark-report.md),
[`security-audit.md`](security-audit.md),
[`reproducibility-report.md`](reproducibility-report.md),
[`acceptance-evidence.md`](acceptance-evidence.md), [`progress.md`](progress.md).
The decision register is [`decisions.md`](decisions.md); requirements are
[`requirements.md`](requirements.md).

## 1. Version freeze (candidate 0.1.0 / `v0.1.0-rc1`)

Versions are read from code/config, not invented. They are also emitted by
`scripts/reproducibility_check.py`.

| Contract | Frozen version / value | Source |
|---|---|---|
| Python workspace / API package / web package | `0.1.0`; Python `>=3.12` (tested 3.12.1) | `pyproject.toml`, `apps/api/src/weave_api/__init__.py`, `apps/web/package.json` |
| Artifact schema | `1.0` | `packages/domain/src/weave_domain/artifacts.py` |
| DesignSpec schema | `1.0` | `packages/language/src/weave_language/design_spec.py` |
| Model prompt template / target schema | `p6-designspec-extract-1.5` / `1.0` | `packages/language/src/weave_language/model_contract.py` |
| DSL grammar | `1.0` (frozen D-06) | `packages/dsl/src/weave_dsl/grammar.lark`, `parser.py` |
| Canonical IR / compiler | `1.0` / `0.1.0` | `packages/compiler/src/weave_compiler/ir.py` |
| Pattern generator / schema | `1.0` / `1.0` | `packages/patterns/src/weave_patterns/artifact.py` |
| Validator / validation schema / rule set | `0.1.0` / `1.0` / `1.0` | `packages/validation/src/weave_validation/types.py` |
| Pattern / draft rule-set hashes | `86cd20a9113e1d8cc226f148c02e546c9564cc6f68a2ad382f232188cda04896` / `6f15846a53d00b8e05a1e4d90b7bf8c13372f7323c1450cb823f2ba140e1281f` | [`p5-simulator.md`](p5-simulator.md) §1 |
| Draft compiler / schema / algorithm | `0.1.0` / `1.0` / `signature-grouping` `1.0` | `packages/drafts/src/weave_drafts/artifact.py` |
| Loom profile version | `1.0` (seeded `r1-default`, `dobby-4`, `dobby-8`, `dobby-16`) | `packages/drafts/src/weave_drafts/profiles.py` |
| Simulator / state / event / snapshot / result schemas | `0.1.0` / `1.0` / `1.0` / `1.0` / `1.0` | `packages/simulator/src/weave_simulator/enums.py` |
| Creative motif / lowering / realization / preview / session schemas | `1.0` each | `packages/design/src/weave_design/*.py` |
| API prefix / backup format / Alembic revision | `/api/v1` / `weave-backup-v1` / `0001_initial` | `apps/api/src/weave_api`, `backup.py`, `apps/api/alembic/versions` |
| Language authority | Deterministic DSL emitter/gateway path; SLM/front-end diagnostic **not selected**; 3B paused | [`decisions.md`](decisions.md) D-07/D-21/D-22, [`p6-model-card.md`](p6-model-card.md) |
| Release candidate tag | `v0.1.0-rc1` local RC (to be applied after the P9 commit) | [`release-notes.md`](release-notes.md) |

## 2. Release scope reconciliation (R1 requirements)

Statuses: **Implemented/tested locally** = evidence in the current tree;
**Deferred/waived** = not claimed. Textile formulas/goldens remain provisional;
DR-01..DR-10 domain review is Deferred (future scope) under D-22 and is not
claimed.

| Requirement IDs | Status | Evidence / note |
|---|---|---|
| FR-NLP-001..006, DR-NLP-001..004 | Implemented/tested locally | Deterministic BaselineAdapter, DesignSpec schema, clarification/unsupported handling, deterministic emitter, contained gateway, provenance, bounded repair; `tests/language` (81), `tests/api` (54), [`p6-language-gateway.md`](p6-language-gateway.md) |
| DR-NLP-005 | Delivered as phase; not selected | D-21 dataset/tooling/synthetic diagnostics complete; full 1.5B and Gemini/hybrid failed D-09 gates/85–90% target; deterministic path authoritative; 3B paused; A1 not claimed. See [`p6-dataset-and-evaluation.md`](p6-dataset-and-evaluation.md), [`p6-model-card.md`](p6-model-card.md) |
| FR-DSL-001..004, DR-DSL-001..005 | Implemented/tested locally | Parser/semantics/spans/version/unknown fields/conflicts/units; no host execution; `tests/dsl` (49), `tests/compiler` (32), [`p1-compiler-ir.md`](p1-compiler-ir.md) |
| FR-IR-001..003, DR-IR-001..004 | Implemented/tested locally | Versioned canonical IR, orientation/encoding, repeat/provenance, canonical hash; golden IR `tests/golden/ir` (5) + `tests/golden/ir.json`; P1 |
| FR-PAT-001..005, DR-PAT-001..005 | Implemented/tested locally | Frozen D-11 registry: plain, 2/2 basket, twill 2/2, 2/1, 3/1, 5-end/8-end satin/sateen, diamond, herringbone; validation separate; `tests/patterns` (215), 12 golden structures; P2 |
| FR-VAL-001..006, DR-VAL-001..005 | Implemented/tested locally | 14 pattern rules, float directions/cyclic boundary, symmetry, repeat, conflicts, coordinate findings, valid/invalid/inconclusive, draft refs/reconstruction; `tests/validation` (238), 15 golden reports; P3 |
| FR-COR-001..002, DR-COR-001..002 | **Deferred (D-15 owner waiver)** | No correction module/API/UI; not an A1–A8 gate; re-open requires new decision |
| FR-DRF-001..005, DR-DRF-001..005 | Implemented/tested locally | Signature grouping, heddle split, tie-up/treadling/lift plan, reconstruction, capability errors, provenance, one treadle per pick (D-05); `tests/drafts` (81), golden drafts + capability failure; P4 |
| FR-SIM-001..006, DR-SIM-001..003 | Implemented/tested locally | Six-operation state machine, atomic `BEAT_UP`, commands, ordered events, final equality, deterministic replay, snapshot/reconnect, bounded fast-forward; `tests/simulator` (47), golden traces + fault; P5 |
| DR-SIM-004 (Should) | Internal test hook only | Fault injection exists in the simulator behind disabled-by-default test options and is covered by golden tests; it is not exposed as a product/API control and is not R1 release-gating |
| FR-VIZ-001..004, DR-VIZ-001..004 | Implemented/tested locally (P7 Done, commits `8e8baeb`/`4aa04b9`) | React 19/Vite workspace in `apps/web` with landing/gallery/live studio/designs routes; 2D Canvas matrix (fill container, repeat/expanded, zoom/pan/fit, validation highlights, selection/inspector, accessible table, viewport-culled cell cache/fast raster for 256×256); synchronized draft panels; validation/artifact inspectors; WebSocket simulation sync (snapshot + ordered events, duplicate/stale guards, `after_sequence` reconnect, REST controls); non-WebGL SVG/text fallback. Build passes; 9 Vitest + 5 Playwright E2E pass; visual screenshots reviewed; NFR-PERF-06/07 measured (see below). |
| DR-VIZ-005 | Implemented/tested locally | Simulator correctness is independent of animation timing (P5 deterministic event/state tests); P7 WebSocket/state-sync E2E and Vitest duplicate/reconnect tests verify UI state follows authoritative events, never drives them |
| FR-DAT-001..002, DR-DAT-001..005 | Implemented/tested locally | Versioned DB rows, content-addressed artifact store, integrity checks, new versions per edit, atomic writes, exact draft/profile refs; `tests/api` (54), [`reproducibility-report.md`](reproducibility-report.md) |
| FR-EXP-001, DR-EXP-001, DR-EXP-004 (R1 per D-16) | Implemented/tested locally | `.weave`, JSON/ZIP bundle with manifest, SVG, PNG, CSV matrix, validation reports in bundle; manifest hash verification and round-trip; `tests/api/test_exports.py`, demo/repro reports |
| FR-EXP-002, DR-EXP-002 (Should) | CSV implemented; PDF **deferred** | CSV matrix export is tested; PDF returns `422 EXPORT_FORMAT_UNSUPPORTED` (`Should` not claimed/passed). PNG/SVG are required by D-16 |
| DR-EXP-003 | **Future / out of scope** | No loom machine file in R1 |
| DR-API-001..006 | Implemented/tested locally | `/api/v1`, correlation IDs, structured errors, async operation envelope, schema/size limits, WebSocket replay/duplicate suppression, retrieval endpoints; `tests/api` (54), [`apps/api/README.md`](../apps/api/README.md) |
| DR-SEC-001..004 | Implemented/tested locally | Bounded inputs/no code execution, contained model, env-only secrets, rate limits; `tests/hardening` (4), `tests/api/test_security_observability.py`, [`security-audit.md`](security-audit.md) |
| DR-SEC-005 (D-14) | Documented local/trusted boundary | Single-user local/trusted network, no accounts/auth; default bind `127.0.0.1`; public exposure blocked until auth/authorization/TLS is added |
| DR-OBS-001, DR-OBS-003 | Implemented/tested locally | Structured JSON logs with correlation IDs/no prompts; backup/restore integrity and re-simulation evidenced in [`reproducibility-report.md`](reproducibility-report.md) |
| DR-OBS-002 (Should) | Basic metrics implemented, not gated | `/metrics` counters/status codes; not a release gate |
| DR-CRT-001..008 | Implemented/tested locally | Creative DesignSpec/DSL/IR additive fields, motif masks, lowering/limitations, realization, DesignPreview/SVG, DesignSession; `tests/design` (46), `tests/language`; non-creative hashes preserved |
| DR-CRT-009 | Delivered (D-21) | `p6-creative-v2` (17,355 synthetic records) and `p6-creative-independent-v1` (680 assistant-authored diagnostic prompts, not acceptance-eligible); manifests and reports linked from [`p6-dataset-and-evaluation.md`](p6-dataset-and-evaluation.md) |
| NFR-PERF-01..05 | **Benchmarked, pass locally** | See [`benchmark-report.md`](benchmark-report.md): 9800-byte DSL median 6.21 ms; 64×64 pattern p95 26.05 ms; 256×256 validation worst-case median 1112.64 ms / p95 1275.68 ms; 256×256 draft p95 239.92 ms; 100-pick step/accelerated complete |
| NFR-PERF-06 | **Measured/pass (local; software/headless caveat)** | Live 256×256 plain-weave request 15.12 s end-to-end (backend pipeline + WebSocket snapshot + frontend); zoom frame 160.8 ms; fit frame 228.8 ms; canvas 809×380 CSS px; no table-open on giant grid (accessible table toggle remains available); Playwright headless Chromium 161, 1280×900, SwiftShader. Hardware-GPU browser not profiled |
| NFR-PERF-07 | **Measured/pass (local; software/headless caveat)** | 3D loom reference scene: 181 frames / 3.01 s = **60.16 FPS** (60 target / 30 floor) in headless Chromium WebGL (ANGLE/SwiftShader, 1280×900); no physical-GPU reference-scene profile |
| NFR-PERF-08 | **Not applicable to selected path** | SLM/front-end diagnostic not selected (deterministic path authoritative); P6 candidate latency diagnostics remain recorded in P6 docs, not R1 runtime acceptance |
| Reliability, Maintainability, Portability | Implemented/tested locally (with limits) | Atomic simulator commits, failure no-downstream-artifact rules, registry-based modules, core independent of API/DB/web, Windows/Python 3.12 verified; SQLite fallback tested; PostgreSQL/Docker not executed |
| Scalability and limits | Implemented/tested locally | Configurable body/prompt/DSL/matrix/event/fast-forward bounds; structured rejection (400/413/422), no silent truncation; `tests/api/test_api_contract.py`, `tests/hardening`, limit probes in benchmark; 256×256 rendering uses viewport culling/fast raster |
| Usability and explainability | Implemented/tested locally | Source spans, finding coordinates, provenance, inspectable DSL/IR/artifacts, simulation phase/pick; P7 browser workspace presents 2D/draft/validation/3D/artifact views with accessible/non-WebGL fallback |
| Security and operations | Implemented/tested locally for local/trusted scope | See [`security-audit.md`](security-audit.md); no auth before public exposure; one P9 middleware fix (streamed body limit); P7 frontend E2E/build tested; full frontend dependency/license audit remains a follow-up before public distribution |

## 3. Deferred / excluded items (not claimed as delivered)

- **Correction engine** FR-COR/DR-COR: deferred by D-15 owner waiver.
- **PDF summary report** DR-EXP-002: `Should`, deferred; API returns
  `422 EXPORT_FORMAT_UNSUPPORTED`. CSV matrix export (`Should`) is implemented.
- **Broken twill, rib, multi-layer/double cloth, Jacquard**: out of the frozen
  R1 registry (D-11 / requirements §1); unsupported requests are rejected or
  returned as unsupported, never fabricated.
- **Fault injection as a product feature** (DR-SIM-004, Should): only the
  internal simulator test hook exists; it is disabled by default and not
  exposed through API/UI.
- **A1 language acceptance, human-authored held-out prompts, human-reviewed
  seeds, DR-01..DR-10 domain review**: Deferred (future scope) per D-22; A1 is
  **not claimed/passed**, human counts remain 0/150–300 and 0/300–600, textile
  claims remain provisional, and synthetic/assistant diagnostics are not
  acceptance-eligible. 3B remains paused (no result).
- **Interactive matrix/draft editing**, correction UI, machine files: post-R1
  (`future-plans.md`).
- **PostgreSQL/Docker runtime and clean-machine install**: not executed in this
  environment; SQLite fallback and PostgreSQL-compatible schema/Alembic
  migration are tested. G9/G10 are complete for the **local** release candidate
  with this documented limitation.
- **Authentication/public deployment**: not implemented (D-14); R1 is
  single-user/local-trusted only. Public deployment or accepted A1 is not
  claimed.
- **Physical-GPU browser profiling / full frontend dependency-license audit**:
  frontend captured with headless Chromium/SwiftShader at 1280×900; no
  physical-GPU profile or full frontend license review in this pass.

## 4. Release-candidate checklist

- [x] Full Python regression suite passes locally (`951 passed`; 54 API + 4
  hardening tests).
- [x] Frontend production build passes (`pnpm --dir apps/web build`).
- [x] Frontend Vitest passes (`9 passed`, 3 files) and Playwright E2E passes
  (`5 passed` against live API + Vite + WebSocket); reported separately from
  the Python count.
- [x] Golden corpus unchanged in P9 (no auto-regeneration); golden tests pass.
- [x] Ruff, strict mypy (80 core source files), `scripts/check_docs.py` pass.
- [x] Performance benchmark recorded for NFR-PERF-01..07 with environment and
  medians/p95 or frame measurements ([`benchmark-report.md`](benchmark-report.md));
  NFR-PERF-08 not applicable.
- [x] Security/isolation/privacy audit recorded; streamed body-limit bypass
  fixed and regression-tested ([`security-audit.md`](security-audit.md)).
- [x] Reproducibility/backup/restore/re-simulation check executed with matching
  hashes ([`reproducibility-report.md`](reproducibility-report.md)).
- [x] Acceptance evidence mapped for A1–A8/G9/G10
  ([`acceptance-evidence.md`](acceptance-evidence.md)); A1 not claimed, A7
  complete locally, G9/G10 complete for local release candidate with stated
  limitations.
- [x] P7 visualization complete and A7/NFR-PERF-06/07 verified locally
  (commits `8e8baeb`, `4aa04b9`; visual screenshots reviewed).
- [x] Demo script, demo guide, operator guide and release notes added
  ([`demo-guide.md`](demo-guide.md), [`operator-guide.md`](operator-guide.md),
  [`release-notes.md`](release-notes.md)); `scripts/demo.py` runs clean.
- [x] P9 local release candidate `0.1.0` ready; tag `v0.1.0-rc1` after commit
  (P9 changes currently uncommitted in working tree).
- [ ] PostgreSQL/Docker Compose runtime executed in a Docker-enabled environment
  (out of local scope; documented limitation).
- [ ] Clean-machine install + public-deployment auth/security review (out of
  local release-candidate scope; no public deployment claim).
