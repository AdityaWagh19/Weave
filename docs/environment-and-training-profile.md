# WEAVE — Reference Environment and Training Capability Profile

Status: measured development environment plus the **confirmed local-only** training
envelope (D-17, 2026-12-15). This document constrains *how* the SLM is adapted and
served. It does **not** remove or reduce any R1 functional requirement. The
deterministic compiler, validator, draft generator, simulator, visualization,
persistence, API and export scope remain unchanged.

## 1. Measured development system

Checked on 2026-12-14 from the project working directory.

| Component | Observed | Planning implication |
|---|---|---|
| OS | Windows 11 (build 10.0.26300) | Native development is supported; some ML tooling is easier under WSL2 or a local Linux environment. Cloud training is not approved. |
| CPU | Intel Core i5-11320H, 4 cores / 8 threads, 3.2 GHz | Adequate for the deterministic core, parser, tests and small-model inference. |
| System RAM | 8 GB installed (7.79 GiB usable), one 8 GB DDR4-3200 module | The main constraint. Model loading, browsers and PostgreSQL compete for memory. |
| GPU | NVIDIA GeForce GTX 1650, 4 GB VRAM (4096 MiB), compute capability 7.5 | Suitable for small-model inference and tightly bounded LoRA/QLoRA, not for large-model training. |
| GPU driver / CUDA | Driver 610.74; CUDA runtime 12.1 via PyTorch | Current PyTorch build works. |
| Disk | `D:` 200 GB, ~118 GB free | Enough for small models, datasets, artifacts and a local PostgreSQL volume. |
| Python | 3.12.1 at `C:\Program Files\Python312\python.exe` | Supported by the planned backend and current PyTorch. |
| PyTorch | 2.4.1+cu121; CUDA available | GPU path is operational. |
| Node / package tools | Node 22.7.0; pnpm 10.33.0; uv available | Frontend/tooling baseline is present. |
| Git / GitHub CLI | Git 2.52.0; `gh` 2.72.0 authenticated as `AdityaWagh19` | Repository setup and push are available. |
| ML packages present | `transformers` 4.40.2, `datasets` 4.1.1, `accelerate` 0.25.0, `safetensors`, `tokenizers`, `llama_cpp`, `onnxruntime` | Small-model inference and data preparation can start. |
| ML packages missing | `peft`, `trl`, `bitsandbytes`, `lark` | Add in an isolated P0/P6 environment; do not install into the global interpreter. |

At inspection time only ~0.56 GB RAM was free because of background processes.
All performance and training measurements must run in a clean session, and the
8 GB RAM limit is treated as a real constraint, not a temporary anomaly.

## 2. Capability boundary

These are planning estimates; the P0 model spike measured the actual runs and
records them in [`model-spike.md`](model-spike.md). Measured summary: 0.5B
fp16 LoRA fits comfortably (2.812 GB peak, 112.85 tokens/s); 1.5B NF4 inference
peaks at 2.408 GB; SmolLM2-1.7B NF4 peaks at 1.603 GB but first load took
271.8 s; 1.5B QLoRA 5-step smoke peaks at 4.275 GB with 4.767 GB reserved
(exceeds physical VRAM, shared-memory spill) at 23.85 tokens/s. No model yet
meets D-09 on the spike set; P6 must benchmark on the held-out corpus before
committing to a configuration.

| Workload | Local feasibility | Notes |
|---|---|---|
| Deterministic core (DSL, compiler, patterns, validation, draft, simulator) | **High** | CPU-only; no GPU or model required. This remains the product backbone. |
| 2D matrix/draft UI | **High** | Canvas 2D at 256×256 is not GPU-bound. |
| 3D simplified loom at 60 FPS target | **Medium** | Achievable with a simplified mechanism and textured fabric, not per-yarn tube meshes. 30 FPS is the degraded floor. |
| Local inference, ≤0.5B, 4-bit | **High** | Small weights and KV cache fit comfortably in 4 GB. |
| Local inference, 1.5B, 4-bit | **Medium** | Roughly 1 GB of weights plus KV/context overhead; must be measured with the actual runtime. |
| Local inference, 7B, 4-bit | **Not feasible** | Weights alone approach or exceed 4 GB; context and runtime overhead do not fit. |
| Local LoRA, 0.5B, FP16 | **Feasible** | Preferred first training target on this machine. |
| Local QLoRA, 1.5B, 4-bit | **Tight** | Possible only with sequence ≤768, batch 1, gradient checkpointing/accumulation and a clean session. Smoke-test before committing. |
| Local full fine-tune, 1.5B+ | **Not feasible** | Weights, gradients and optimizer state exceed 4 GB VRAM. |
| Local 7B training | **Not feasible** | Requires a different hardware class. |
| Cloud/remote QLoRA, 1.5B–3B | **Not approved** | D-17/Q-19: R1 training is local-only; no third-party compute upload. |

## 3. Confirmed local-only training strategy

### 3.1 Model envelope

Benchmark two sizes from one family so tokenizer/schema behaviour is comparable:

- **Primary quality candidate:** `Qwen2.5-1.5B-Instruct` (Apache-2.0).
- **Low-memory candidate:** `Qwen2.5-0.5B-Instruct` (Apache-2.0).
- **Alternative:** `SmolLM2-1.7B-Instruct` (Apache-2.0) if its JSON/schema
  behaviour is better in the spike.

No model is selected until the P0/P6 benchmark. Do not train a 7B model, do not
full fine-tune, and do not train from scratch for R1. If the 1.5B/1.7B candidate
does not fit or misses the quality gate, select the 0.5B candidate and improve the
data/emitter. Do not use cloud training or lower the thresholds.

### 3.2 Adaptation method

- LoRA or QLoRA only; no full fine-tuning.
- Suggested starting configuration (to be tuned by the spike):
  - LoRA rank 8–16, alpha 16–32, dropout 0.05, target all linear projections.
  - Sequence length 512–768; batch size 1; gradient accumulation 8–16.
  - Learning rate 1e-4–2e-4; 2–3 epochs; early stopping on validation metrics.
  - FP16 on the GTX 1650. PyTorch reports BF16 support, but this GPU generation
    should use FP16 unless a smoke test proves otherwise.
  - 4-bit NF4 with double quantization for the 1.5B variant; FP16 LoRA for the
    0.5B variant.
  - Gradient checkpointing enabled. Keep evaluation batch size small.
- The model is trained for **schema-constrained DesignSpec extraction** and
  **DSL target generation**. The production-critical path uses a deterministic
  DSL emitter from the validated DesignSpec; model-authored DSL is evaluated
  behind the same parser/semantic contract. This preserves FR-NLP-005 while
  preventing syntax failures from blocking the workflow.
- Store the reproducible config, seed, dataset hash, adapter and model card with
  every run.

### 3.3 Data budget

These are right-sized targets for a narrow R1 vocabulary, not a claim that more
data is harmful:

| Split | Target | Rules |
|---|---|---|
| Synthetic train/validation | 2,500–5,000 prompts | Generated from valid structured specifications and templates; includes paraphrases, omissions, conflicts, invalid values and unsupported requests. |
| Human-reviewed seed/training | 300–600 prompts | Textile-literate review where possible; provenance recorded. |
| Held-out human-authored test | 150–300 prompts | Never used for training, template design or threshold tuning; grouped by underlying pattern specification. |

If human-authored data is scarce, keep the held-out set small but genuinely
independent rather than reusing synthetic templates. Quality and leakage control
matter more than raw size.

### 3.4 Compute plan and fallback ladder

1. **Local 0.5B LoRA** — first reproducible training run; establish the pipeline,
   metrics and model card.
2. **Local 1.5B QLoRA smoke test** — 50–100 steps; record peak VRAM/RAM. If it
   fits, run the full bounded training. If it OOMs, fall back to the 0.5B model
   and reduce sequence length/accumulation; do not move to cloud and do not shrink
   the evaluation or features.
3. **Local 1.5B full bounded run** — only if the smoke test fits with margin.
4. **Few-shot + deterministic emitter** — operational fallback if adaptation
   cannot meet the approved quality gate. This keeps R1 usable but does **not**
   replace the SLM evaluation obligation; the model work continues locally.

**Cloud/remote training is not approved for R1 (D-17/Q-19).** Training data,
adapters and evaluation artifacts stay on the project-controlled machine. If A1
cannot be met locally, report that honestly and require a new owner decision
before any scope or hardware change; do not silently lower thresholds.

## 4. Memory budget (order-of-magnitude)

| Configuration | Weights | Training overhead | Fit on 4 GB |
|---|---|---|---|
| 0.5B, FP16 LoRA | ~1 GB | ~1.5–2.5 GB | Likely, with batch 1 and checkpointing |
| 1.5B, 4-bit QLoRA | ~1 GB | ~2–3 GB | Tight; smoke-test required |
| 1.5B, FP16 LoRA | ~3 GB | >3 GB | No |
| 7B, 4-bit inference | ~4 GB | KV/context overhead | No |

These are rough estimates; use the measured P0 spike numbers in
[`model-spike.md`](model-spike.md) for actual peak VRAM/RAM, tokens/s and failure
modes. Do not use these planning numbers as benchmark evidence.

## 5. Environment actions

1. Add a second 8 GB RAM module (16 GB total) if the laptop has a free SODIMM
   slot. This is the highest-return hardware upgrade for local development.
2. Create an isolated `uv` environment for the backend and a separate ML
   environment; pin versions in lockfiles when implementation begins.
3. Install `peft`, `trl` and `bitsandbytes` only in the ML environment. If 4-bit
   training is unstable on native Windows, use WSL2 or a local Linux environment;
   cloud training is not approved.
4. Use `llama.cpp`/GGUF or HF Transformers behind the inference adapter; do not
   make the deterministic core import ML libraries.
5. Keep model weights, adapters, raw datasets and generated artifacts out of Git;
   commit only manifests, configs, evaluation reports and dataset-generation code.
6. Run training and evaluation offline from request-time serving. No secrets,
   API keys or private prompts in the repository.

## 6. Scope guard and acceptance

- **No functional scope is removed.** All R1 requirements, gates A1–A8, the
  deterministic core, 3D view, persistence, API and required exports remain.
- Hardware changes the **adaptation method, model size and data budget**, not the
  product's correctness requirements.
- Quality thresholds are not lowered to fit the GPU. If the model misses the
  approved threshold, improve the data/model within the local envelope or use the
  0.5B model; never weaken validation or claim unsupported behavior.
- Local-only is a hard owner constraint. The main residual risk is that the 1.5B
  candidate cannot meet A1 on this machine; the deterministic emitter keeps the
  product usable, but A1 must still be reported honestly.
- Latency is reported on this documented reference environment per NFR-PERF-08.
  A faster machine may report better numbers; a slower one must be labelled.
- The SLM remains an R1 component and must be evaluated on held-out data. The
  deterministic fallback is a reliability path, not an excuse to skip model work.

## 7. Resolved items

| Item | Status | Where resolved |
|---|---|---|
| Final model family/size | Confirmed benchmark plan | D-08; P0/P6 benchmark selects the smallest passing model |
| Numeric quality thresholds | Confirmed | D-09/Q-06 |
| Cloud provider and budget | Not approved | D-17/Q-19: local-only training |
| 16 GB RAM upgrade | Recommended, not required | P0 environment setup |
| 3D reference scene/performance | Confirmed | D-12: 1280×720, 60 FPS target/30 FPS floor |
