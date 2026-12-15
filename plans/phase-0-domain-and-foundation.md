# Phase 0 — Domain Contract and Engineering Foundation

## 1. Objective

Establish the conventions, decisions, reference data and engineering baseline that
every later phase depends on. This phase prevents the most expensive failure mode
in WEAVE: building a compiler/generator/validator on an unverified or ambiguous
textile convention.

Outcomes:

- Domain/decision register signed off or explicitly provisional.
- Reference matrices/floats/drafts for the R1 structure set, reviewed by a domain
  expert.
- Repository/module skeleton, reproducible environments, CI, artifact-schema
  conventions.
- A model feasibility spike plan (not full training) to de-risk P6.

Why first: D-01/D-02/D-03/D-05/D-06/D-11 affect every downstream module and golden
test. SRS §19.4 explicitly requires domain validation before production claims.

## 2. Prerequisites

- SRS read; `../docs/context.md`, `requirements.md`,
  `decisions.md`, `domain-model.md` available.
- Access to authoritative weaving references and a domain reviewer (SRS assumption
  A-01). If unavailable, decisions remain **Proposed** and downstream textile
  claims are limited.
- Project owner available to approve scope/acceptance thresholds.
- Development environment: measured in
  `../docs/environment-and-training-profile.md` (Windows 11, i5-11320H, 8 GB RAM,
  GTX 1650 4 GB, Python 3.12). No GPU required for the deterministic core; the
  GPU or an approved cloud run is needed for the P6 model work.

## 3. Implementation tasks

### T0.1 — Run the domain decision workshop

**Modules:** domain, DSL, patterns, validation, drafts.

1. Walk through `../docs/decisions.md` D-01, D-02, D-03, D-05, D-06, D-10, D-11,
   D-13, D-15, D-16, D-17 and open questions Q-01..Q-04, Q-08, Q-09, Q-13..Q-19.
   Resolve the scope contradictions Q-16/Q-17/Q-18 with an explicit owner
   decision, not an implicit omission.
2. For each: confirm, revise or defer; record rationale, alternatives and impact.
3. Distinguish:
   - executable software conventions (matrix orientation, encoding, hash rules);
   - textile conventions requiring expert review (float counting, structure
     definitions, draft terminology).
4. Do not approve a textile definition from software intuition alone.
5. Update `../docs/decisions.md` and `../docs/progress.md`.

**Exit evidence:** signed decision records (approver/date) or explicit
"Provisional — domain review pending" notes.

### T0.2 — Freeze the matrix/float/repeat contract

**Modules:** domain, validation, patterns, drafts.

1. Implement (in the planned `packages/domain`) the canonical matrix type:
   rows=picks, columns=ends, `uint8` 0/1, encoding `warp_over=1`.
2. Add reference plain weave 2×2 and a transposition/inversion test that proves
   topology is not silently changed by display conversions.
3. Freeze float semantics per D-02: directional runs, crossing counts, cyclic vs
   linear, first-violation/full-span reporting.
4. Freeze repeat semantics per D-03: declared vs fundamental, tiling compatibility,
   info/error behavior.
5. Write a short "convention card" (can live in `domain-model.md`) with examples
   and non-examples.

**Exit evidence:** domain unit tests; reviewed convention examples.

### T0.3 — Build the initial golden corpus

**Modules:** patterns, validation, drafts.

Create `tests/golden/` structure and reference records for:

- Plain 2×2 (and 4×4 expansion).
- 2/2 twill 4×4; 2/1 twill 3×3; 3/1 twill 4×4.
- Basket 2/2 4×4 (if D-11 approves the definition).
- Satin/sateen bounded candidate (if D-11 approves; otherwise mark pending).
- Diamond/herringbone derivation example (documented construction, pending review).
- Float boundary cases: exactly at limit, one over, cyclic wrap, warp vs weft.
- Draft example: 2/2 twill 4×4 → threading/lift plan/tie-up/treadling and
  reconstruction.

Each record: matrix, repeat/fundamental, expected float metrics/status, provenance
note, convention/reference, version placeholders.

**Important:** Mark unreviewed records `provisional: true`. Do not let tests claim
textile correctness until reviewed.

### T0.4 — Freeze the artifact/canonicalization conventions

**Modules:** compiler, patterns, validation, drafts, simulator, API.

1. Decide D-04 boundary (IR vs PatternArtifact) and D-10 canonical units/JSON/hash.
2. Define artifact envelope fields: `artifact_type`, `schema_version`, IDs,
   parent hashes, version fields, no volatile timestamps in hashed payload.
3. Write a canonicalization utility specification (sorted keys, UTF-8, number
   rules, matrix row strings) and hash test vectors.
4. Define a `DesignBundle` manifest shape linking accepted artifacts.
5. Confirm that no artifact is mutated after acceptance; edits create revisions.

**Exit evidence:** schema notes + hash test vectors; reviewed by backend/compiler
owners.

### T0.5 — Freeze the DSL surface (or bound the open questions)

**Modules:** DSL, NLP, patterns.

1. Produce a concrete grammar proposal from `../docs/language-and-ir.md`:
   declarations, typed fields, units, dimensions, colours, transforms, constraints,
   comments, version.
2. Resolve or explicitly bound D-06/Q-14/Q-15: `repeat` syntax, ratio/`balance`
   representation, symmetry modes, unknown optional-field policy.
3. Correct the SRS example's `8x8/step:2/balance:2/2` inconsistency; publish a
   valid 2/2 twill example.
4. Run a small parser spike (Lark LALR vs Earley) to check ambiguity/error quality.
5. Do **not** generate training data before the grammar is frozen (SRS §5.2).

**Exit evidence:** grammar document + valid/invalid examples + parser spike report.

### T0.6 — Create the repository and module skeleton

**Modules:** all.

1. The documentation repository and remote are initialized (README, license,
   ignore rules). Add the intended application layout from
   `../docs/architecture.md` §13 (directories, package metadata, README links) when
   implementation starts. No feature implementation.
2. Configure Python (uv/pyproject, Ruff, mypy, pytest, Hypothesis) and frontend
   (pnpm, TypeScript, Vite, lint/test) baselines.
3. Add CI: lint, typecheck, unit tests, frontend build. PostgreSQL integration is
   added when P8 needs it.
4. Add pre-commit hooks and a conventional commit/PR template if desired.
5. Add `.gitignore`/editorconfig/license as appropriate; never commit secrets or
   model weights.
6. Ensure source requirements remain unchanged and documentation links resolve.

**Exit evidence:** clean checkout builds/lints/tests (even if only skeleton tests).

### T0.7 — Seed registries and error taxonomy

**Modules:** domain, patterns, validation, drafts.

1. Define registry interfaces for generators, validators, transformations and loom
   profiles (no implementations beyond stubs).
2. Define error/diagnostic codes for lexical/syntax/type/semantic/conflict/
   capability stages, with stable identifiers.
3. Define validation statuses (`valid`/`invalid`/`inconclusive`) and report
   envelope, including coordinate/span fields.
4. Define version fields and supported-version rejection policy.

**Exit evidence:** interface/error contract notes + skeleton tests.

### T0.8 — Model feasibility spike

**Modules:** ML, NLP.

1. Use the measured environment in `../docs/environment-and-training-profile.md`.
   Select 2–3 candidate small instruct models (D-08), starting with
   Qwen2.5-0.5B-Instruct and Qwen2.5-1.5B-Instruct; include SmolLM2-1.7B-Instruct
   only if it fits the benchmark envelope.
2. Build a tiny hand-authored DesignSpec schema and 20–50 prompt/spec examples
   across plain/twill/satin/ambiguous/unsupported cases.
3. Run a 50–100-step LoRA/QLoRA smoke test on the 0.5B model first; record peak
   VRAM/RAM, throughput and failure modes. Only then smoke-test 1.5B 4-bit QLoRA.
4. Test schema-constrained JSON extraction with zero/few-shot prompting and the
   adapter; measure schema validity, slot accuracy, latency and failure modes.
5. Compare a deterministic parser/rule baseline and the deterministic DSL emitter.
6. Recommend: model family/size, local vs cloud training, inference mode, whether
   model-authored DSL should be enabled (D-07), and realistic thresholds (D-09).
7. Approve Q-19 before any paid cloud run; record the budget/data-handling choice.
8. Do not train on synthetic data before the grammar/schema freeze; this is a
   feasibility spike, not the P6 dataset.

**Exit evidence:** spike report with measured numbers, peak memory, a local/cloud
recommendation, and updated D-07/D-08/D-09/D-17 status.

### T0.9 — Publish the foundation checkpoint

1. Update `../docs/decisions.md`, `../docs/progress.md`, and any convention docs.
2. Record unresolved items as explicit blockers for P1/P2/P3/P4.
3. Tag/checkpoint the documentation + skeleton (no release claim).

## 4. Technical references

- SRS §1–5, §8–10, §15.3, §19, §20.1–20.4, Appendices B–C.
- `../docs/context.md` §8–11 (assumptions/feasibility).
- `../docs/requirements.md` §3.1–3.8, §5 (gates).
- `../docs/decisions.md` D-01..D-06, D-10, D-11, D-13, D-15, D-16, D-17,
  Q-01..Q-04, Q-08, Q-09, Q-13..Q-19.
- `../docs/environment-and-training-profile.md` §1–4.
- `../docs/domain-model.md` §1–9.
- `../docs/language-and-ir.md` §3–7, §10.
- `../docs/validation-and-drafting.md` §3–8.
- `../docs/architecture.md` §4, §7, §13.
- `../docs/testing.md` §2–3.

## 5. Deliverables

- Updated decision register with approved/provisional statuses and approvers.
- Convention card + reference matrices/floats/drafts (provisional or reviewed).
- Golden corpus skeleton with provenance labels.
- Canonical artifact/hash convention and test vectors.
- Frozen/bounded grammar proposal and parser spike report.
- Repository/module/CI skeleton that builds and lints.
- Registry/error/report interface contracts.
- Model feasibility spike report + updated D-07/D-08/D-09/D-17.
- Updated `progress.md` with P0 evidence and open blockers.

## 6. Dependencies and parallelism

- T0.1/T0.2/T0.3 are the critical path; domain review may take time. Start T0.6/
  T0.7 in parallel because they do not depend on textile correctness.
- T0.4 depends on D-04/D-10; T0.5 on D-06; T0.8 can run in parallel with all.
- T0.2/T0.3 feed P1/P2/P3; T0.5 feeds P1/P6; T0.4 feeds P1/P8; T0.8 feeds P6.

## 7. Testing and validation

- Domain unit tests: plain weave reference, transpose/inversion invariants, matrix
  encoding, float at/over limit, cyclic boundary, repeat tiling.
- Canonicalization: identical payload → identical bytes/hash across runs; key-order
  and newline variations normalize; timestamp changes do not alter hash.
- Grammar spike: valid/invalid examples, ambiguity/conflict report, source spans.
- CI: clean checkout installs, lints, typechecks, runs tests, builds frontend.
- Review: domain reviewer signs off on reference records or marks them provisional.
- Model spike: reproducibility of prompt/eval, schema-validity/latency numbers,
  failure analysis.

## 8. Completion criteria

- D-01/D-02/D-03/D-04/D-05/D-06/D-10/D-11 (at least the R1 subset) are either
  Confirmed or explicitly Provisional with a named owner/review date.
- The scope contradictions Q-16 (export priority), Q-17 (editor vs inspector) and
  Q-18 (correction engine) are resolved or explicitly waived by the owner; the
  affected phases are marked accordingly.
- The R1 structure list is bounded; no "we'll figure it out in P2" names remain.
- Golden examples exist for the bounded list, with provenance and review status.
- Canonicalization/hash rules have test vectors.
- Grammar is frozen enough to start P1; unresolved syntax items are bounded and
  do not block the core example.
- Repository/CI skeleton is green on a clean checkout.
- Model spike report and a go/no-go recommendation for P6 exist, including a
  measured memory/throughput result on the reference hardware and a local/cloud
  decision (D-17/Q-19).
- `progress.md` reflects evidence and blockers.

## 9. Challenges and mitigation

| Challenge | Risk | Mitigation |
|---|---|---|
| No domain expert available | High: textile claims unverified | Keep decisions Provisional; use authoritative references; do not present golden data as certified; schedule review before P2/P3 exit. |
| SRS examples are inconsistent | High: wrong golden data | Treat them as illustrative; correct with a documented example; get review (Q-04). |
| Decision debates stall | High: blocks P1 | Timebox; choose the SRS-recommended convention provisionally behind interfaces; record revisit date. |
| Grammar ambiguity | Medium | Parser spike; prefer LALR; freeze before dataset; test malformed forms. |
| Scope creep into future structures | High | Use D-11 bounded registry; defer multi-layer/Jacquard per future-plans. |
| Model spike inconclusive | Medium | Compare deterministic baseline; keep SLM as an adapter; do not let P6 block core. |
| Local hardware insufficient | High for P6 | 0.5B first; smoke-test 1.5B; use approved cloud GPU or few-shot fallback; do not cut R1 features (D-17/Q-19). |
| CI/environment drift | Low/medium | Lockfiles, pinned versions, clean-checkout check. |
