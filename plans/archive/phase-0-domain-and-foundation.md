# Phase 0 — Domain Contract and Engineering Foundation

> **Historical policy note (D-20, 2026-12-21; provider amendment 2026-12-24):**
> This plan was written under the
> D-17/Q-19 local-only envelope. D-20 later approved optional cloud-assisted
> LoRA/QLoRA training and synthetic-only evaluation sweeps via Google Colab
> (and, per the 2026-12-24 amendment, Kaggle Notebooks T4 x2 for long
> synthetic-only runs) for synthetic/curriculum data only; local
> training/inference remain
> default/fallback, R1 guardrails and D-09 thresholds are unchanged, and
> human data is never uploaded. Statements below about "no cloud" describe the
> original P0 plan; see `docs/decisions.md`.

## 1. Objective

Turn the confirmed decision baseline into executable contracts, reference data and
an engineering foundation that every later phase depends on. This phase prevents
the most expensive failure mode in WEAVE: building a compiler, generator,
validator or draft engine on an ambiguous textile convention.

Outcomes:

- Decision register verified and traceable; no open decisions.
- Domain contract implemented or specified: matrix orientation, floats, repeats and
  canonical artifacts.
- Reference matrices/floats/drafts for the frozen R1 structure set, with explicit
  domain-review status.
- Repository/module skeleton, reproducible environments, CI and schema
  conventions.
- A local-only model feasibility spike plan (not full training) to de-risk P6.

Why first: D-01/D-02/D-03/D-05/D-06/D-11 shape every downstream module and golden
test. The decisions are confirmed, but SRS §19.4 still requires domain-review
evidence before textile claims are final.

## 2. Prerequisites

- SRS read; `../docs/context.md`, `../docs/requirements.md`,
  `../docs/decisions.md`, `../docs/domain-model.md` available.
- Decision register confirmed by the project owner on 2026-12-15: D-01..D-17 and
  Q-01..Q-19. Grammar v1.0 is frozen.
- Access to authoritative weaving references and a domain reviewer (SRS assumption
  A-01). Review is an evidence obligation, not a blocker to starting the software
  foundation.
- Development environment measured in
  `../docs/environment-and-training-profile.md` (Windows 11, i5-11320H, 8 GB RAM,
  GTX 1650 4 GB, Python 3.12). No GPU is required for the deterministic core.
  Training is local-only at P0; no cloud/remote GPU is approved under then-current
  D-17 (historical P0 plan; superseded for synthetic/curriculum P6 runs by D-20
  as amended on 2026-12-24).

## 3. Implementation tasks

### T0.1 — Verify the decision baseline and domain-review plan

**Modules:** domain, DSL, patterns, validation, drafts.

1. Audit `../docs/decisions.md`: every D-01..D-17 is **Confirmed** or explicitly
   **Deferred**; every Q-01..Q-19 has a resolution and a decision reference.
2. Reconcile requirements, design documents and plans with the confirmed choices;
   remove stale open/proposed/cloud language.
3. Record the domain-review plan: which formulas, matrices, seam examples and draft
   claims need an expert signature, who owns them, and when they gate P2/P3 exit.
4. Distinguish executable software conventions (matrix orientation, encoding, hash
   rules) from textile conventions requiring external review.
5. Do not re-open a confirmed decision without a recorded change and rationale.

**Exit evidence:** confirmed decision register, validation report (links, fences,
ID coverage), and a domain-review evidence checklist.

### T0.2 — Implement and freeze the matrix/float/repeat contract

**Modules:** domain, validation, patterns, drafts.

1. Implement (in the planned `packages/domain`) the canonical matrix type:
   rows=picks, columns=ends, `uint8` 0/1, encoding `warp_over=1`.
2. Add reference plain weave 2×2 and a transposition/inversion test proving topology
   is not silently changed by display conversions.
3. Implement float semantics per D-02: directional runs, crossing counts, cyclic vs
   linear, first-violation/full-span reporting.
4. Implement repeat semantics per D-03: declared vs fundamental, tiling
   compatibility, info/error behavior.
5. Write a short convention card (can live in `domain-model.md`) with examples and
   non-examples.

**Exit evidence:** domain unit tests; reviewed convention examples; D-02/D-03
conformance cases.

### T0.3 — Build the initial golden corpus

**Modules:** patterns, validation, drafts.

Create `tests/golden/` structure and reference records for the frozen D-11 set:

- Plain 2×2 and 4×4 expansion.
- 2/2 twill 4×4; 2/1 twill 3×3; 3/1 twill 4×4.
- 2/2 basket 4×4.
- 5-end move 2 warp-faced satin and its sateen complement; 8-end move 3.
- Diamond/herringbone derivation examples with documented seams.
- Float boundary cases: exactly at limit, one over, cyclic wrap, warp vs weft.
- Draft example: 2/2 twill 4×4 → threading/lift plan/tie-up/treadling and
  reconstruction.

Each record: matrix, repeat/fundamental, expected float metrics/status, provenance
note, convention/reference, version placeholders.

**Important:** mark unreviewed records `provisional: true`. Tests must not claim
textile correctness until the domain reviewer signs off.

### T0.4 — Freeze the artifact/canonicalization conventions

**Modules:** compiler, patterns, validation, drafts, simulator, API.

1. Implement the D-04 boundary (immutable IR vs `PatternArtifact`) and D-10
   canonical units/JSON/hash.
2. Define artifact envelope fields: `artifact_type`, `schema_version`, IDs, parent
   hashes, version fields; no volatile timestamps in hashed payloads.
3. Write a canonicalization utility specification (sorted keys, UTF-8, number
   rules, matrix row strings) and hash test vectors.
4. Define a `DesignBundle` manifest shape linking accepted artifacts.
5. Confirm that no artifact is mutated after acceptance; edits create revisions.

**Exit evidence:** schema notes + hash test vectors; reviewed by backend/compiler
owners.

### T0.5 — Implement the frozen grammar and parser spike

**Modules:** DSL, NLP, patterns.

1. Encode grammar v1.0 from `../docs/language-and-ir.md` as the normative Lark
   grammar: declarations, typed fields, units, dimensions, colours, transforms,
   constraints, comments and version.
2. Test the frozen rules: lowercase keywords, `//` and `/* */` comments, `WxH`
   dimensions, explicit units, typed symmetry enum and strict unknown-field errors.
3. Correct the SRS example's `8x8/step:2/balance:2/2` inconsistency; publish a valid
   2/2 twill example.
4. Run a parser spike (Lark LALR preferred, Earley only if the frozen grammar cannot
   be factored) to check conflicts and error quality.
5. Do **not** generate training data before the grammar/parser contract is tested
   (SRS §5.2; D-06 is already frozen).

**Exit evidence:** normative grammar, valid/invalid examples, parser spike report.

### T0.6 — Create the repository and module skeleton

**Modules:** all.

1. The documentation repository and remote are initialized (README, license, ignore
   rules). Add the intended application layout from `../docs/architecture.md` §13
   (directories, package metadata, README links).
2. Configure Python (uv/pyproject, Ruff, mypy, pytest, Hypothesis) and frontend
   (pnpm, TypeScript, Vite, lint/test) baselines.
3. Add CI: lint, typecheck, unit tests, frontend build. PostgreSQL integration is
   added when P8 needs it.
4. Add pre-commit hooks and a conventional commit/PR template if desired.
5. Add `.gitignore`/editorconfig/license as appropriate; never commit secrets,
   model weights, adapters, datasets or generated artifacts.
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

### T0.8 — Local model feasibility spike

**Modules:** ML, NLP.

1. Use the measured local environment in
   `../docs/environment-and-training-profile.md`. Benchmark the D-08 candidates:
   Qwen2.5-0.5B-Instruct, Qwen2.5-1.5B-Instruct and SmolLM2-1.7B-Instruct.
2. Build a tiny hand-authored DesignSpec schema and 20–50 prompt/spec examples
   across plain/twill/satin/ambiguous/unsupported cases.
3. Run a 50–100-step LoRA/QLoRA smoke test on the 0.5B model first; record peak
   VRAM/RAM, throughput and failure modes. Only then smoke-test 1.5B 4-bit QLoRA.
4. Test schema-constrained JSON extraction with zero/few-shot prompting and the
   adapter; measure schema validity, slot accuracy, latency and failure modes.
5. Compare a deterministic parser/rule baseline and the deterministic DSL emitter.
6. Recommend: model family/size, local inference mode, whether model-authored DSL
   should be enabled (D-07), and realistic thresholds (D-09).
7. Training is local-only. If the 1.5B candidate does not fit or misses quality,
   select the 0.5B candidate and improve data/emitter; do not propose cloud training
   or weaken thresholds (D-17/Q-19).
8. Do not train on synthetic data before the grammar/schema freeze; this is a
   feasibility spike, not the P6 dataset.

**Exit evidence:** spike report with measured numbers, peak memory, a local-only
recommendation, and any required D-07/D-08/D-09/D-17 evidence update.

### T0.9 — Publish the foundation checkpoint

1. Update `../docs/decisions.md`, `../docs/progress.md` and any convention docs.
2. Record remaining evidence obligations as explicit risks for P2/P3/P6, not as
   open decisions.
3. Tag/checkpoint the documentation + skeleton (no release claim).

## 4. Technical references

- SRS §1–5, §8–10, §15.3, §19, §20.1–20.4, Appendices B–C.
- `../docs/context.md` §8–11 (assumptions/feasibility).
- `../docs/requirements.md` §3.1–3.8, §5 (gates).
- `../docs/decisions.md` D-01..D-17; Q-01..Q-19.
- `../docs/environment-and-training-profile.md` §1–6.
- `../docs/domain-model.md` §1–10.
- `../docs/language-and-ir.md` §3–7, §10.
- `../docs/validation-and-drafting.md` §3–8.
- `../docs/architecture.md` §4, §7, §13.
- `../docs/testing.md` §2–3.

## 5. Deliverables

- Verified decision register (confirmed/deferred statuses, approvers, resolutions).
- Domain contract for matrix, floats, repeats and canonical artifacts.
- Golden corpus skeleton with provenance and domain-review status.
- Canonical artifact/hash convention and test vectors.
- Normative grammar v1.0, parser spike report and valid/invalid examples.
- Repository/module/CI skeleton that builds and lints.
- Registry/error/report interface contracts.
- Local-only model feasibility spike report.
- Updated `progress.md` with P0 evidence and residual risks.

## 6. Dependencies and parallelism

- T0.1 is complete when the decision baseline is verified; it does not need another
  owner workshop.
- T0.2/T0.3 and T0.5 are the technical critical path. Domain review runs in
  parallel and gates the acceptance evidence, not code start.
- T0.6/T0.7 can start immediately because they do not depend on textile review.
- T0.4 depends on D-04/D-10; T0.5 on D-06; T0.8 can run in parallel with all.
- T0.2/T0.3 feed P1/P2/P3; T0.5 feeds P1/P6; T0.4 feeds P1/P8; T0.8 feeds P6.

## 7. Testing and validation

- Domain unit tests: plain weave reference, transpose/inversion invariants, matrix
  encoding, float at/over limit, cyclic boundary, repeat tiling.
- Canonicalization: identical payload → identical bytes/hash across runs; key-order
  and newline variations normalize; timestamp changes do not alter hash.
- Grammar: valid/invalid examples, conflict report, source spans, strict unknown
  fields.
- CI: clean checkout installs, lints, typechecks, runs tests, builds frontend.
- Review: domain reviewer signs off reference records or marks them provisional.
- Model spike: reproducibility of prompt/eval, schema-validity/latency numbers,
  failure analysis and local memory measurements.

## 8. Completion criteria

- D-01..D-17 are confirmed or explicitly deferred; Q-01..Q-19 are resolved and
  traceable. No task is blocked by an open decision.
- The R1 structure list is bounded by D-11; no "we'll figure it out in P2" names
  remain.
- Golden examples exist for the bounded list, with provenance and review status.
- Canonicalization/hash rules have test vectors.
- Grammar v1.0 is implemented and the parser spike passes the example corpus.
- Repository/CI skeleton is green on a clean checkout.
- The model spike reports measured local memory/throughput and a local-only
  go/no-go recommendation for P6. No cloud training is proposed.
- Remaining textile-domain review (DR-01..DR-10) is owner-deferred to future
  scope per D-22 (not a current-phase blocker); claims remain provisional.
  Recorded as an evidence risk with an owner.
- `progress.md` reflects evidence and residual risks.

## 9. Challenges and mitigation

| Challenge | Risk | Mitigation |
|---|---|---|
| No domain expert available | High: textile claims unverified | Use authoritative references; keep records `provisional: true`; do not present golden data as certified; schedule review before P2/P3 exit. |
| SRS examples are inconsistent | High: wrong golden data | Treat them as illustrative; use the corrected D-11/Q-04 examples; test both the formula and the seam. |
| Decision drift after freeze | High: rework | Change only through the recorded procedure; version the grammar/artifacts; regenerate affected datasets. |
| Grammar ambiguity | Medium | Parser spike; prefer LALR; test malformed forms; reject unknown fields. |
| Scope creep into future structures | High | Use the D-11 bounded registry; defer multi-layer/Jacquard per `future-plans.md`. |
| Model spike inconclusive | Medium | Compare the deterministic baseline; keep the SLM behind the adapter; do not let P6 block the core. |
| Local hardware insufficient | High for P6 | 0.5B first; smoke-test 1.5B locally; fall back to 0.5B and the deterministic emitter; do not cut R1 features or use cloud training (D-17/Q-19). |
| CI/environment drift | Low/medium | Lockfiles, pinned versions, clean-checkout check. |
