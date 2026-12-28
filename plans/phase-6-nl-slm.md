# Phase 6 — Natural-Language Intelligence and SLM

**Status: Done as a phase (2026-12-24) — diagnostic experiment closed and not selected.** P6 is Done as a phase: the deterministic language path (DesignSpec baseline extraction, deterministic DSL emitter, contained gateway, clarification/unsupported handling, creative layer/session) is implemented/tested and selected as the authoritative R1 path. The SLM/front-end experiment (Qwen 0.5B/1.5B/3B bake-off, Groq/Gemini normalizer, hybrid router) is complete as synthetic diagnostic only and not selected for product/default/authority; both Gemini and hybrid evaluations failed D-09 gates and the 85–90% target; reports/provenance are committed (latest `b9c80b1`); no active Kaggle runs remain; 3B remains paused at the synced step-200 checkpoint (resumable; no 3B result; pending owner stop/go). A1 acceptance is not claimed/passed; human-reviewed seeds (0/300–600), human-authored held-out prompts (0/150–300) and DR-01..DR-10 domain review remain Deferred (future scope) per D-22 (not current-phase blockers); D-09 thresholds unchanged; synthetic diagnostics are not acceptance-eligible. P7 visualization (commits `8e8baeb`/`4aa04b9`), P8 integration (commit `9c11555`) and P9 hardening/acceptance are Done for the local release candidate `0.1.0` (`v0.1.0-rc1` after commit). Task details below are retained as history; no acceptance is forged.

> **Decision update (D-20/D-21, 2026-12-21):** This plan was originally drafted
> under the D-17/Q-19 local-only envelope. D-20 amended Q-19 to approve optional
> cloud-assisted LoRA/QLoRA training and synthetic-only evaluation sweeps via
> Google Colab CLI / cloud GPU for synthetic/curriculum data only, while local
> training and local inference remain the default and first-class path. The
> dated **D-20 amendment (owner, 2026-12-24)** adds Kaggle Notebooks T4 x2
> (approx. 30 GPU-h/week, 12h sessions) for long synthetic-only runs alongside
> existing Colab tooling/fallback under the same guardrails (never upload
> human-authored held-out prompts, human-reviewed seeds, private/user data,
> secrets, API keys or Kaggle/OAuth tokens; Kaggle credentials/API keys outside
> repo; private datasets/kernels with manifest/hash verification; LoRA/QLoRA
> only; local inference first-class; deterministic core offline; D-09 thresholds
> unchanged; 7B+ separate owner decision). D-21 added the `p6-creative-v2` /
> `p6-creative-independent-v1` sets and the family-consistent Qwen2.5-Instruct
> 0.5B/1.5B/3B ladder. All human-data rules, D-09 thresholds, containment and
> the deterministic offline core are unchanged. Statements below about "no
> cloud" are historical where they conflict with D-20; see
> `../docs/decisions.md`, `../docs/p6-dataset-and-evaluation.md`,
> `../docs/p6-model-card.md`, `../ml/training/COLAB_TRAINING.md` and Kaggle batch
> template `../ml/training/kaggle_eval_kernel_template.py`. **D-22 (owner,
> 2026-12-24):** human-reviewed seeds (300–600), human-authored held-out
> prompts (150–300), A1 acceptance evidence and DR-01..DR-10 domain review are
> deferred to **future scope** and are not active blockers for the current
> phase; A1 acceptance is not claimed/passed. Budgets/rules (never
> upload/fabricate human data), D-09 thresholds, containment and the
> deterministic offline core are unchanged. 3B training is paused at the synced
> step-200 checkpoint (preserved; resumable; no 3B result; pending owner stop/go);
> the owner-directed Groq/Gemini front-end diagnostic is synthetic diagnostic
> only, not acceptance evidence (full Gemini and official hybrid evaluations
> completed with all exact metrics/provenance in the canonical P6 docs; both
> failed D-09 gates and the 85–90% target). Last verified full local Python
> suite: 951 passed (2026-12-25; includes 54 API + 4 hardening tests); frontend
> separately build passes + 17 Vitest + 7 Playwright E2E locally (5 functional in CI); Ruff, strict mypy (80
> source files) and docs checks clean at that snapshot.

## 1. Objective

Build the natural-language front end: a schema-valid, provenance-aware DesignSpec
extractor and a validated DSL path, backed by a small instruction model plus a
deterministic DSL emitter for the guaranteed production path, with bounded repair,
evaluation and strict containment.

Why: this is the only ML component in R1 and the highest schedule/quality risk.
It must improve accessibility without becoming an authority or a bypass around the
compiler. The SRS requires a fine-tuned/adapted small model; D-07 keeps the
deterministic emitter as the reliable DSL author while the model is still trained
and evaluated on DSL targets.

## 2. Prerequisites

- P1 grammar/IR frozen enough for targets; P2 registry names/parameters match the
  supported vocabulary.
- P0 model spike completed with a recommendation (D-07/D-08) and draft thresholds
  (D-09), using the measured reference environment in
  `../docs/environment-and-training-profile.md`.
- DesignSpec schema (SRS §6.4) and clarification/provenance contract.
- Dataset generation/evaluation plan (human-authored held-out prompts are
  owner-deferred to future scope per D-22, not a current-phase blocker).
- Compute plan confirmed: local-first 4 GB GPU for 0.5B–1.5B LoRA/QLoRA,
  with optional cloud-assisted synthetic/curriculum LoRA/QLoRA training and
  synthetic-only evaluation sweeps via Google Colab (existing tooling/fallback)
  and, per the dated 2026-12-24 D-20 amendment, Kaggle Notebooks T4 x2 (approx.
  30 GPU-h/week, 12h sessions) approved under D-20 (local default/fallback;
  same guardrails; credentials/API keys outside repo and private datasets/kernels
  with manifest/hash verification). No full fine-tune, training from scratch or
  7B model without separate owner approval (D-17/Q-19 as amended by D-20).
- A deterministic baseline for comparison (rule/template parser or manual spec).

## 3. Implementation tasks

### T6.1 — Freeze the DesignSpec schema

**Modules:** `ml/inference`, `apps/api` language gateway, `packages/domain`.

1. Implement a versioned JSON Schema/Pydantic model for DesignSpec:
   - structure family/variant; repeat warp/weft; warp/weft yarn objects; constraints;
     loom target; assumptions; clarifications; unsupported items.
2. Add provenance per field: `explicit | inferred | defaulted`, with rationale.
3. Define required vs optional fields and supported defaults; do not invent a repeat
   without an explicit supported default (SRS §6.5).
4. Define clarification objects (question, field, reason, candidate options).
5. Define an `unsupported` list for structures/parameters outside the registry.
6. Version the schema; reject incompatible versions explicitly.

### T6.2 — Implement the deterministic baseline and DSL emitter

**Modules:** `ml/inference` baseline, `packages/dsl` emitter.

1. Implement a rule/template parser for a bounded prompt vocabulary as a reference
   path and fallback.
2. Implement a deterministic DSL emitter:
   `validated DesignSpec → canonical WEAVE DSL`.
3. Ensure the emitter uses the frozen grammar and registry, not string concatenation
   that bypasses validation.
4. Use this path in tests/E2E so the deterministic core can progress independently
   of model quality.
5. Keep model-authored DSL behind an explicit interface and the same
   parser/semantic/capability checks. The emitter remains the production path; the
   model path is evaluated against the approved threshold (D-07/D-09).

### T6.3 — Build the dataset pipeline

**Modules:** `ml/data_generation`, `ml/datasets`.

1. Define a versioned record schema:
   prompt, normalized DesignSpec, target DSL (if applicable), grammar version,
   supported vocabulary version, source/provenance label, split/group ID.
2. Generate synthetic records from **valid structured specifications**, not
   unconstrained paraphrasing (SRS §6.7). Use templates over structure/repeat/
   colour/material/constraint dimensions, with varied phrasing.
3. Include negative/ambiguous cases: omissions, conflicts, invalid values,
   unsupported structures, terminology variants.
4. Add manually authored, held-out prompts for validation/test; do not derive them
   from training templates.
5. Split by underlying pattern specification/template group to prevent paraphrase
   leakage; record split hashes.
6. Build a right-sized dataset: target 2,500–5,000 synthetic prompts, 300–600
   human-reviewed prompts and 150–300 held-out human-authored prompts (D-17).
   Report actual counts and coverage; quality/leakage control matters more than
   raw size.
7. Make generation reproducible from scripts + seed + dataset version.
8. Balance coverage across R1 structures and edge cases; measure coverage.
9. Store no secrets/sensitive user prompts in the dataset.

### T6.4 — Benchmark candidate models

**Modules:** `ml/training`, `ml/evaluation`.

1. Select Qwen2.5-0.5B-Instruct, Qwen2.5-1.5B-Instruct and optionally
   SmolLM2-1.7B-Instruct per D-08; check license, tokenizer behavior on textile
   terms, JSON reliability, quantization and memory fit.
2. Define prompts/templates and schema-constrained decoding (JSON schema/grammar)
   where supported.
3. Compare zero/few-shot vs LoRA/QLoRA; record prompt template, decoding config,
   model/adapter versions.
4. Run a 50–100-step smoke test on the 0.5B model first; record peak VRAM/RAM and
   throughput. Only then test 1.5B 4-bit QLoRA. If local memory is insufficient,
   fall back to the 0.5B model and improve data/emitter; optional cloud-assisted
   synthetic-only training is allowed only under D-20 (never human data/secrets;
   local path remains first-class).
5. Measure:
   - schema validity;
   - slot precision/recall/F1;
   - exact DesignSpec match;
   - unsupported hallucination rate;
   - clarification precision;
   - latency on the documented reference hardware.
6. Compare against the deterministic baseline.
7. Recommend final model/config and record any approved fallback; update
   D-07/D-08/D-09. A fallback does not remove the SLM evaluation obligation.

### T6.5 — Train/adapt the selected model

1. Prepare training/validation splits from the versioned dataset.
2. Fine-tune with LoRA/QLoRA (PEFT/TRL) using a reproducible config:
   seed, epochs, batch size, learning rate, max length, quantization, hardware.
   Start from rank 8–16, seq 512–768, batch 1, gradient accumulation 8–16,
   gradient checkpointing, FP16 on the local GTX 1650.
3. Record peak VRAM/RAM, tokens/s and wall-clock time for every run. If the local
   run OOMs, reduce sequence length/accumulation or fall back to the 0.5B model;
   do not shrink evaluation/features or upload human data/secrets. Optional
   cloud-assisted synthetic/curriculum runs are allowed only under D-20.
4. Evaluate after each checkpoint on validation; select by the agreed metrics, not
   loss alone.
5. Record model card: base model/license, adapter, dataset version/hash, config,
   hardware, known limitations, evaluation results.
6. Do not train on the test split; do not tune thresholds on test results.
7. Keep training local, offline and separable from request-time execution
   (SRS §3.2, D-17).

### T6.6 — Implement the inference adapter and orchestration

**Modules:** `ml/inference`, language gateway.

1. Define an adapter interface: `interpret(prompt, schema, context) -> candidate
   DesignSpec` and optional `generate_dsl(spec) -> DSL`.
2. Support local HF/llama.cpp implementations behind the same contract;
   configuration externalized. R1 does not use a hosted inference API (D-17).
3. Enforce timeouts, retries/backoff, max tokens, max input length, and bounded
   repair attempts (default 1–2) with diagnostics; never loop.
4. Validate schema/grammar/semantic/capability before accepting; model output is
   untrusted data.
5. Record `ModelRun` provenance: model ID/version, adapter, prompt template,
   decoding config, input/output hashes, latency.
6. Ensure the model has no DB/file/shell/tool/simulator access and receives no
   secrets (SRS §6.10, §16.2).
7. Return structured errors/clarifications, not free-form prose, as the authoritative
   result.

### T6.7 — Integrate with DSL/compile

1. DesignSpec → DSL (model or deterministic emitter) → parser/semantic/IR.
2. If generation fails, return controlled diagnostics and optional bounded repair;
   never bypass validation.
3. If clarification is needed, do not compile; return questions and preserve the
   partial spec/provenance.
4. A user-approved assumption is recorded in DesignSpec provenance before compile.
5. Test the full path with a fake adapter (no model) and the real adapter.

### T6.8 — Evaluate against held-out data and thresholds

1. Run the frozen evaluation harness on the held-out human-authored/test set.
2. Report metrics overall and by structure/parameter/ambiguity class; include
   confusion/error analysis.
3. Enforce hard containment: zero unsupported structures/parameters accepted as
   supported; no fabricated repeat without provenance/default.
4. Compare to baseline and prior checkpoints; record dataset/model versions.
5. Gate P6 on the confirmed D-09 thresholds; if not met, improve data/model
   within the local envelope or approved synthetic-only cloud path (D-20), fall
   back to the 0.5B model, or narrow the supported vocabulary—do not weaken
   validation or lower thresholds.
6. Document model latency/hardware/quantization separately (NFR-PERF-08).
7. Record peak VRAM/RAM, training time, dataset hash and adapter version; a local
   OOM is a compute blocker, not an acceptance pass.

### T6.9 — Safety, privacy and operations

1. Verify prompt-injection/oversized input/invalid JSON handling.
2. Ensure logs avoid sensitive prompt content by default; redact secrets.
3. Rate-limit inference endpoints when exposed; bound concurrency.
4. Provide a degraded/manual DesignSpec path if inference is unavailable.
5. Document data retention/privacy expectations for prompts/model runs.
6. Keep training data, adapters and evaluation artifacts on the project-controlled
   machine by default (D-17); optional cloud upload is only synthetic/curriculum
   data under D-20 as amended (never human-authored held-out prompts,
   human-reviewed seeds, private/user data, secrets, API keys or Kaggle/OAuth
   tokens; Colab tooling/fallback and Kaggle T4 x2 under same guardrails).

## 4. Technical references

- SRS §6, §13.3, §15.1 NFR-PERF-08, §16.2, §17.1, §18.1 A1, §19.3.
- `../docs/requirements.md` FR-NLP-001..006, DR-NLP-001..004, NFR-PERF-08,
  security.
- `../docs/decisions.md` D-07, D-08, D-09, D-17, Q-05, Q-06, Q-19.
- `../docs/environment-and-training-profile.md` §1–6.
- `../docs/language-and-ir.md` §2–5, §10.
- `../docs/context.md` §10–11 (feasibility).
- `../docs/architecture.md` §3, §9.
- `../docs/testing.md` §7–8, §10.
- `../docs/workflows.md` §2.

## 5. Deliverables

- Versioned DesignSpec schema with provenance/clarification/unsupported fields.
- Deterministic baseline + DSL emitter.
- Versioned synthetic dataset + held-out human-authored set + split hashes;
  report actual counts against the D-17 target.
- Model benchmark report and model card.
- Selected model/adapter (or approved fallback) + inference adapter.
- Bounded repair/containment and ModelRun provenance.
- Integrated DesignSpec → DSL → IR path.
- Evaluation report with metrics/error analysis and threshold decision.
- Updated docs/decisions/progress.

## 6. Dependencies and parallelism

- T6.1/T6.2 can start once P1 grammar/registry names are stable; do not wait for
  the full model.
- T6.3 depends on the frozen schema/vocabulary; generation can run while P3–P5
  proceed.
- T6.4/T6.5 depend on dataset + hardware; training can run in parallel with core
  phases, but integration waits for P1.
- T6.6/T6.7 depend on P1 compile path; T6.8 depends on the held-out set/thresholds.
- P8 exposes the language gateway; P7 needs a clarification/assumption review UI
  for the full workflow (can be simple forms).

## 7. Testing and validation

- Schema/negative: invalid JSON, extra fields, wrong types, unsupported values,
  invented structures/parameters, oversized input.
- Slot/exact-match metrics on held-out data; per-class error analysis.
- DSL path: deterministic emitter always parses/compiles for valid DesignSpec;
  model-DSL path (if enabled) passes parser/semantic gates or is rejected.
- Clarification: unresolved required fields/conflicts produce questions, not
  invented values; approved assumptions are recorded.
- Containment: no tools/DB/filesystem/shell; timeout/repair bounds; no secrets in
  output/logs.
- Latency: measured on documented hardware with model/quantization.
- Reproducibility: dataset/model/adapter/config versions recorded; evaluation can
  be re-run.

## 8. Completion criteria

- DesignSpec schema and provenance/clarification contract frozen/versioned.
- Dataset is versioned, reproducible and grouped. Human-authored held-out
  prompts and human-reviewed seeds are owner-deferred to future scope per D-22
  (not current-phase gating; A1 acceptance not claimed/passed; human data never
  fabricated/uploaded).
- Deterministic language path (baseline extraction, deterministic emitter,
  contained gateway, clarification/unsupported handling, creative layer/session)
  is implemented and authoritative. The diagnostic SLM/front-end experiment
  (0.5B/1.5B/3B bake-off, Groq/Gemini normalizer, hybrid router) is closed as
  synthetic diagnostic only and not selected for product/default/authority; the
  historical local v10 adapter passes D-09 diagnostic gates on the
  assistant-authored v1 set, while the D-21 full 1.5B, Gemini and hybrid
  evaluations failed gates and 3B remains paused at step-200 (no 3B result;
  pending owner stop/go). Unsupported hallucination is zero-accepted. A1
  acceptance is not claimed/passed and remains pending future scope (D-22); no
  documented temporary fallback is counted as passing the model gate. Exact
  metrics/provenance are in `../docs/p6-dataset-and-evaluation.md` and
  `../docs/p6-model-card.md`.
- Training config, dataset hash, adapter, peak memory/RAM, hardware and model card
  are recorded; training is local-first, any optional cloud run is synthetic-only
  curriculum data under D-20 (never human data/secrets), and no full fine-tune,
  training from scratch or 7B run without owner approval is claimed.
- Inference adapter is contained, bounded, timeout-safe and provenance-recording.
- DesignSpec → DSL → IR path works end-to-end; invalid output never bypasses
  validation.
- Model card/evaluation report and limitations documented.
- `progress.md` updated with measured evidence; unresolved model risks recorded.

## 9. Challenges and mitigation

| Challenge | Risk | Mitigation |
|---|---|---|
| Synthetic data teaches templates, not language | High | Human-authored held-out set; varied templates; grouped splits; error analysis. |
| Model quality below threshold | High | Narrow vocabulary; deterministic emitter; LoRA/few-shot; improve data; do not weaken validation. |
| No GPU / model too large | Medium | 0.5B first; 1.5B QLoRA smoke test; fall back to 0.5B and GGUF CPU inference; benchmark before commit; optional synthetic-only cloud path under D-20 (D-17/Q-19 as amended). |
| Local RAM/VRAM insufficient | High for local training | Clean session, 16 GB RAM upgrade if possible, batch 1/checkpointing; fall back to the 0.5B model; do not cut R1 scope; optional cloud-assisted synthetic-only training under D-20 (never human data/secrets). |
| Circular dataset/spec generation | High | Generate synthetic prompts from valid specs, but keep human prompts/test separate; no leakage. |
| Grammar changes invalidate data | High | Freeze D-06 before dataset generation; version records. |
| Hallucinated structures/params | High | Registry/schema/semantic gates; hard zero-accepted; explicit unsupported list. |
| Latency/ops | Medium | Timeouts, quantization, adapter, measured thresholds; degrade to manual/deterministic. |
| Privacy/prompt logging | Medium | Redaction, retention policy, no secrets, local option. |
| Model licensing | Medium | License review before training; fallback model. |
| Scope creep (model does DSL, RAG, agents) | High | D-07 boundary; no tools; model-authored DSL only through the validated path; no RAG/agents in R1. |
