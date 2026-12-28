# Phase 9 — Hardening, Performance and Acceptance

**Status: Done as local release candidate `0.1.0` (2026-12-25), tagged `v0.1.0-rc1` at the original baseline commit `3e0918c`, with documented limitations.** Evidence: [Evaluation and testing](../../docs/05-evaluation-and-testing.md), [Operations and reproducibility](../../docs/06-operations-and-reproducibility.md), [Security and privacy](../../docs/07-security-and-privacy.md), and [Release and demo guide](../../docs/08-release-and-demo.md). P7 Done (commits `8e8baeb`/`4aa04b9`); P8 Done (commit `9c11555`, local SQLite evidence); P9 Done for the local release candidate. Python 951 passed (54 API, 4 hardening), Ruff/mypy/docs clean; frontend build passes, 17 Vitest tests (4 files) and 7 Playwright tests pass locally (5 functional in CI); NFR-PERF-01..07 pass/measured (08 N/A); one medium streamed-body-limit fix; reproducibility/backup/restore matched. Limitations: PostgreSQL/Docker runtime and clean-machine install not executed (SQLite fallback + Postgres-compatible DDL/Alembic verified); local/trusted boundary with no authentication; browser performance measured in headless Chromium/SwiftShader without a physical-GPU profile; human evaluation and domain review deferred and not claimed. Earlier pre-consolidation documents referenced below are preserved in git tag `v0.1.0-rc1`.

## 1. Objective

Turn the integrated R1 system into a validated release candidate: run the full
regression/property/negative suites, benchmark against NFRs, audit security and
reproducibility, execute every acceptance scenario, close documentation gaps and
package a reproducible demo.

Why: functional integration is not acceptance. R1's claims depend on evidence:
golden reproducibility, boundary correctness, performance on a defined environment,
containment, recovery and explicit known limitations.

## 2. Prerequisites

- P0–P8 complete; G9 integration gate passed (CP6).
- All R1 `Should`/`Future` items explicitly excluded or scheduled.
- Numeric acceptance thresholds (D-09) and the 3D reference scene (D-12) are
  confirmed.
- Release environment/reference hardware documented in
  `../docs/environment-and-training-profile.md` and the benchmark report.
- Backup/restore and model/adapter artifacts available; training/evaluation
  records include dataset hash, adapter, peak memory and hardware (D-17).

## 3. Implementation tasks

### T9.1 — Freeze the release scope and checklist

1. Reconcile `requirements.md` vs implemented scope; list every R1 FR/NFR and its
   evidence/owner.
2. Confirm correction remains deferred under the recorded D-15/Q-18 owner waiver;
   no correction feature is claimed or required for release.
3. Explicitly defer remaining `Should` items not done (CSV/PDF, broken twill,
   fault injection) with rationale; do not mark them passed.
4. Freeze schema/grammar/generator/validator/simulator versions for the candidate.
5. Create the release checklist: gates, benchmarks, security, docs, known
   limitations, demo script.

### T9.2 — Full regression and golden verification

1. Run all unit/component/integration/E2E/golden tests on a clean checkout.
2. Verify golden matrices/drafts/reports/traces against reviewed references; mark
   any still-provisional textile definition clearly.
3. Re-run the deterministic vertical slice and all SRS §17.6 scenarios.
4. Verify artifact hashes/canonical bytes across supported platforms/environments.
5. Check for flaky tests; fix or quarantine with a documented reason (do not hide).
6. Verify no test auto-regenerates golden data without review.

### T9.3 — Property/metamorphic/negative suite completion

1. Ensure `testing.md` §4 invariants are implemented and green:
   dimensions, tiling, mirror twice, rotate four, draft reconstruction, simulation
   final equality, illegal transitions no commit, hash stability, float K/K+1.
2. Ensure negative suites cover malformed DSL, invalid model output, impossible
   constraints, cyclic boundary violations, shaft/treadle shortage, draft refs,
   illegal phase commands, corrupt artifacts, oversized inputs.
3. Add regression tests for every bug found in P1–P8.
4. Verify tests fail when the property is violated (mutation/sanity checks for
   critical validators).

### T9.4 — Performance benchmarks

1. Record the reference environment (CPU/RAM/OS/Python/DB/browser/GPU/model)
   against `../docs/environment-and-training-profile.md`; report any deviation.
2. Benchmark NFR-PERF-01..08 with representative workloads:
   - 10 KB DSL parse/semantic;
   - 64×64 pattern;
   - 256×256 validation;
   - draft within configured shaft bound;
   - 100-pick step + accelerated simulation;
   - 2D 256×256 interaction;
   - 3D reference scene FPS;
   - inference latency with model/quantization/hardware.
3. Report median/p95, not a single run; compare to targets; profile/fix hot spots
   if missed.
4. Test configured worst-case limits/event volume; document degradation behavior.
5. Record results in a benchmark report; update `progress.md`/NFR status.

### T9.5 — Security, isolation and privacy audit

1. Verify DSL/model content cannot execute code/shell/templates/paths.
2. Verify model adapter has no DB/filesystem/shell/tool/simulator access and no
   secrets.
3. Test input/body/matrix/repeat/event limits; rate limits if exposed.
4. Verify artifact hash/tamper detection; DB parameterization/least privilege.
5. Verify logs/errors/exports do not leak secrets or unnecessary prompts.
6. If auth enabled: test project/artifact authorization boundaries; if not,
   verify/documented local/trusted deployment and no public exposure claim.
7. Dependency/license audit; pin/record model artifacts/checksums.

### T9.6 — Reproducibility and recovery audit

1. Reload an accepted design from PostgreSQL/artifact store and reproduce IR,
   pattern, draft, validation and simulation using recorded versions.
2. Re-run with the same versions/options → identical hashes/logical traces
   (timestamps excluded).
3. Restore from backup into a clean environment; reload/re-simulate; compare.
4. Verify interrupted-simulation behavior: no false completion, replay possible.
5. Record version matrix and reproduction commands in the release notes.

### T9.7 — Acceptance gate execution

Execute and record evidence for:

| Gate | Evidence required |
|---|---|
| A1 Language | Held-out evaluation report vs approved thresholds; containment/negative results. |
| A2 Compiler | Golden IR/hash + invalid diagnostic suite. |
| A3 Pattern | Golden matrices/repeats/float metadata for every R1 structure. |
| A4 Validation | Positive/negative/cyclic corpus report. |
| A5 Draft | Reconstruction equality + capability failure report. |
| A6 Simulator | Completion/final equality + illegal-transition/replay report. |
| A7 Visualization | 2D/draft/validation views + 3D sync/accessibility/visual evidence. |
| A8 Reproducibility | Reload/reproduce/hash/version report. |
| G9 Integration/data | API/DB/artifact/export/recovery E2E report. |
| G10 Quality/ops | Performance/security/docs/release checklist. |

D-22 owner deferral (2026-12-24): human evidence/A1 acceptance evidence and
DR-01..DR-10 domain review are deferred to future scope and are not active
current-phase blockers; A1 acceptance is not claimed/passed, human data budgets
and never-upload/never-fabricate rules remain unchanged, and synthetic diagnostics
are not acceptance-eligible. When gate execution resumes those items, require
genuine human-authored held-out/human-reviewed data without threshold changes.

If a threshold is unapproved or a gate fails, the candidate is not R1-releasable;
narrow scope or fix, do not relabel.

### T9.8 — Documentation and demo

1. Finalize `docs/` for implemented behavior: decisions/status, known limitations,
   textile convention provenance, API/examples.
2. Write a user/demo guide: start services, run a twill example, inspect artifacts,
   step simulation, export/reload.
3. Write an operator guide: config, secrets, DB/artifact backup, model adapter,
   limits, troubleshooting.
4. Record model card/dataset/evaluation versions and limitations.
5. Create a repeatable demo script/scenario with expected outputs/hashes.
6. Ensure no doc claims a `Should`/Future capability as delivered.

### T9.9 — Package and release candidate

1. Build reproducible backend/frontend artifacts; Docker Compose (web/api/db,
   optional inference) with pinned versions.
2. Include migrations, seed/demo data, sample `.weave` programs and expected
   artifacts (no secrets/model weights unless licensed/distributable).
3. Tag/version the release candidate; archive benchmark/acceptance/security
   reports.
4. Run a clean-environment install + demo one final time.
5. Update `progress.md` and release notes with evidence links and known issues.

## 4. Technical references

- SRS §15–19, §20.2, Appendices A–D.
- `../docs/requirements.md` §4–6 (NFRs/gates/traceability).
- `../docs/decisions.md` D-09, D-12, D-14, D-15, D-16, D-17, Q-06, Q-11, Q-16,
  Q-17, Q-18, Q-19.
- `../docs/environment-and-training-profile.md` §1–6.
- `../docs/testing.md` (whole document, especially §8–14).
- `../docs/workflows.md` §11–12.
- `../docs/architecture.md` §9–12.
- `../docs/future-plans.md` (scope guard).
- `../docs/instructions.md` definition of done/change control.

## 5. Deliverables

- Release-scope checklist and version freeze.
- Green full regression/golden/property/negative suites.
- Benchmark report against NFRs with reference environment.
- Security/isolation/privacy audit report.
- Reproducibility/recovery report with hashes and commands.
- Acceptance evidence for A1–A8/G9/G10.
- Final docs: user/demo/operator guides, model card, known limitations.
- Reproducible release candidate/package + demo script.
- Updated `progress.md` and release notes.

## 6. Dependencies and parallelism

- T9.1 starts as soon as P8 is stable; T9.2/T9.3 can begin while final P8 fixes
  land, but acceptance runs on a frozen candidate.
- T9.4 depends on the frozen candidate/reference environment.
- T9.5/T9.6 can run in parallel; T9.7 depends on all evidence.
- T9.8/T9.9 run alongside T9.7, but release is blocked until gates pass.
- No new features in P9; only fixes/tests/docs/packaging.

## 7. Testing and validation

- Clean-checkout full suite green; no hidden/skipped critical tests.
- Golden/hash reproducibility across runs/platforms; no timestamp drift.
- Performance targets met or formally waived with impact documented.
- Security/containment tests pass; no public-deployment claim without auth.
- Recovery test proves reload/re-simulate from persisted versions.
- Every gate has linked evidence, not a verbal assertion.
- Demo script runs from a clean environment.

## 8. Completion criteria

- A1–A8 and G9/G10 have evidence; open thresholds resolved or explicitly waived by
  the project owner (a waiver is not a pass).
- All R1 mandatory FR/NFR implemented and tested; `Should`/Future explicitly
  deferred.
- No known high-severity security/reproducibility defect.
- Reference benchmarks recorded; performance claims match the environment.
- Documentation matches behavior; known limitations and textile provenance stated.
- Release candidate installs/runs from clean environment with a reproducible demo.
- `progress.md` and release notes complete.

## 9. Challenges and mitigation

| Challenge | Risk | Mitigation |
|---|---|---|
| Late defects/regressions | High | Feature freeze; regression suite; prioritize gates; fix, don't relabel. |
| Performance misses | Medium | Profile early; bound workloads; optimize hot paths; document degradation; adjust targets only with owner approval. |
| Textile definitions still provisional | High | State limitation clearly; claims remain provisional (DR-01..DR-10 review Deferred (future scope) per D-22); do not claim certification/domain validation. |
| A1 threshold/thin held-out set | High | D-22 defers human evidence/A1 acceptance to future scope (not current-phase blocker; A1 not claimed/passed); when resumed, expand genuine human-authored data and report confidence/limitations without threshold changes. |
| Auth/public deployment pressure | High | Default local/trusted; if public, implement auth/security before exposure; no shortcuts. |
| 3D visual flakiness | Medium | State/DOM assertions primary; deterministic fixtures/tolerance; manual review. |
| Documentation drift | Medium | Reconcile requirements→tests→docs; release checklist. |
| Scope creep in hardening | High | No new features; defer to future-plans. |
