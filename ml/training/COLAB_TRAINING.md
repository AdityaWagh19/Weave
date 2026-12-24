# Synthetic-only Google Colab Training Runbook (P6)

This runbook documents the optional cloud-assisted LoRA/QLoRA workflow for the
WEAVE P6 DesignSpec extractor. It implements the owner-approved option to use
Google Colab CLI / cloud GPUs for **synthetic/curriculum data only**. Local
training (`ml/training/train_lora.py`) and local inference
(`ml/inference/local_hf_adapter.py`) remain first-class; deterministic stages
stay offline; D-09 thresholds and never-upload/never-fabricate human-data rules
are unchanged. Human evidence/A1 acceptance and DR-01..DR-10 domain review are
**Deferred (future scope)** per D-22 (owner, 2026-12-24), not current-phase
blockers; A1 acceptance is not claimed/passed.
LoRA/QLoRA only — no full fine-tune, no training from scratch, no 7B model
(7B requires a separate owner decision).

## Files

| Path | Purpose |
|---|---|
| `ml/training/colab_train.py` | Host orchestrator (pure Python stdlib): config validation, hard synthetic-only data guard, deterministic bundle + SHA-256 manifest, `--dry-run`, real `colab` lifecycle, local provenance JSON; `--skip-eval` runs training/artifact download only. |
| `ml/training/colab_eval.py` | Evaluation-only host orchestrator: uploads the deterministic code/data bundle plus a local trained adapter archive to a fresh Colab session, verifies hashes/synthetic guard, runs validation/independent evaluation, downloads reports and archives eval provenance. |
| `ml/training/colab/remote_train.py` | Remote runner executed inside the extracted bundle on the Colab VM: manifest/hash verification, safety re-check, training, optional evaluation, artifact packaging. |
| `ml/training/colab/remote_bootstrap_template.py` | Template for the generated per-run `remote_bootstrap.py` sent via `colab exec -f`; verifies bundle archive SHA-256 and extracts safely. |
| `ml/training/colab/remote_eval_bootstrap_template.py` | Template for the evaluation-only bootstrap sent via `colab exec -f`; verifies bundle/adapter archives and synthetic-only guard, runs `evaluate.py`, packages reports. |
| `ml/training/colab/requirements-colab.txt` | Pinned Colab runtime packages (also bundled and hash-verified). |
| `ml/training/configs/p6-creative-qwen05b-lora-smoke-v1.json` | Smoke/diagnostic FP16 LoRA on synthetic `p6-creative-v1`. |
| `ml/training/configs/p6-creative-qwen15b-qlora-smoke-v1.json` | Smoke/diagnostic 4-bit NF4 QLoRA on synthetic `p6-creative-v1`. |
| `ml/training/configs/p6-creative-qwen05b-lora-triage-v2.json` | Triage diagnostic only, Qwen2.5-0.5B FP16 LoRA on synthetic `p6-creative-v2` (800 steps, 100 validation cases, no independent eval). |
| `ml/training/configs/p6-creative-qwen15b-qlora-triage-v2.json` | Triage diagnostic only, Qwen2.5-1.5B 4-bit NF4 QLoRA on synthetic `p6-creative-v2` (800 steps, 100 validation cases, no independent eval). |
| `ml/training/configs/p6-creative-qwen05b-lora-v2.json` | Full candidate bake-off, Qwen2.5-0.5B FP16 LoRA on synthetic `p6-creative-v2`. |
| `ml/training/configs/p6-creative-qwen15b-qlora-v2.json` | Full candidate bake-off, Qwen2.5-1.5B 4-bit QLoRA on synthetic `p6-creative-v2`. |
| `ml/training/configs/p6-creative-qwen3b-qlora-v2.json` | Full candidate bake-off, Qwen2.5-3B 4-bit QLoRA on synthetic `p6-creative-v2` (paused at synced step-200 checkpoint, resumable). |
| `ml/training/configs/p6-creative-qwen15b-qlora-v2-groq-frontend.json` | Owner-directed Groq front-end query-normalizer diagnostic config (synthetic diagnostic only, not acceptance evidence; host-side query normalizer before the 1.5B SLM, not UI). |
| `ml/inference/groq_normalizer.py` | Optional host-side query normalizer before the 1.5B SLM with guardrails/fallback, multi-key pool (local, outside repo) and 429 failover; synthetic data only, never commits/logs keys. |
| `tests/training/test_colab_training.py` | Stdlib/mock tests (no torch, colab CLI or network needed). |

All candidates in the same stage share one quality recipe (Qwen2.5-Instruct
family, LoRA `r=16/alpha=32/dropout=0.05` on the seven Qwen projections,
`lr=1e-4`, cosine schedule, seed `20261221`, deterministic data order, effective
batch 8, validation-loss early stopping patience 2, same evaluation limits and
prompt template `p6-designspec-extract-1.5`). Validation loss is evaluated every
100 steps (checkpoints saved every 200 during training, and every 100 on the
slow 1.5B triage; `best/` is saved at every validation point), so early
stopping can trigger sooner without changing the selection rule.
Memory/throughput knobs are size-appropriate: 0.5B FP16 LoRA uses
`gradient_checkpointing=false` on T4 (no activation recomputation; the small
model fits 16 GB), while 1.5B/3B 4-bit NF4 QLoRA keep
`gradient_checkpointing=true`. Configs keep effective batch 8 with
`train_batch_size=1`, `grad_accum=8` (micro-batch support exists for future
memory-safe use). The smoke configs
on `p6-creative-v1` use `seq_len=512` / `max_new_tokens=192` (v1 answers are
short). The triage configs on `p6-creative-v2` use `seq_len=1536` /
`max_new_tokens=384` with 800 optimizer steps, 100 validation cases and no
independent eval; they are diagnostic only. The full v2 configs use
`seq_len=1536` / `max_new_tokens=768` with up to 2000 steps, 400 validation
cases and the full 680-case independent diagnostic set: v2 `model_target`s
reach 631 tokens (total prompt+target up to 1473 tokens in train and 1374 in
validation; independent prompt+target reaches 1583), so 512/192 would truncate
or reject a large fraction of v2 records during training and evaluation.
Precision/quantization and gradient checkpointing are the only resource
knobs that vary by model size: 0.5B uses FP16 LoRA without gradient
checkpointing; 1.5B/3B use 4-bit NF4 QLoRA with gradient checkpointing. 3B
configs additionally require `cloud_compute: true` in `train_lora.py`.

## Windows / WSL2 / Linux / macOS notes

The official `google-colab-cli` upstream README lists **Linux and macOS** as
supported. On Windows:

- `--validate-config` and `--dry-run` work directly on Windows; they do not
  require the `colab` CLI or network.
- Real cloud runs work on **WSL2** (Ubuntu, repo mounted at e.g. `/mnt/d/weave`),
  on Linux/macOS, and on **native Windows** when the CLI is invoked with
  `--allow-unsupported-platform --colab-bin <path-to-colab.exe>`. Native
  Windows has been verified end-to-end for the Qwen2.5-0.5B LoRA / 1.5B QLoRA
  v1 smokes, clean 0.5B/1.5B v2 triage runs, the completed full 1.5B run and
  evaluation, and the 3B training paused at synced step-200 (resumable; no 3B
  result yet)
  (OAuth via the CLI's copy/paste authorization-code flow; token stored in
  Windows Credential Manager, never in the repo). The current local install is
  `D:\WSL\tmp\colab-win-venv\Scripts\colab.exe`; a dedicated venv outside the
  repo is shown below. Without the explicit flag, a real run on native Windows
  fails with a clear error before touching any session. This Colab account
  currently allows only T4 (L4/A100/H100 allocations are rejected).

```bash
# Inside WSL2 / Linux / macOS (once)
curl -LsSf https://astral.sh/uv/install.sh | sh   # if uv is not installed
uv tool install google-colab-cli
colab version
# First `colab new`/`colab sessions` triggers one-time browser OAuth login.
# Session metadata/tokens live in ~/.config/colab-cli; never copy them into the repo.
colab sessions
```

```powershell
# Native Windows (once), in a dedicated venv outside the repo:
# (current local install uses D:\WSL\tmp\colab-win-venv; any outside-repo path works)
uv venv D:\WSL\tmp\colab-win-venv
uv pip install --python D:\WSL\tmp\colab-win-venv\Scripts\python.exe google-colab-cli
D:\WSL\tmp\colab-win-venv\Scripts\colab.exe sessions   # triggers one-time OAuth
```

From the repository root, `colab_train.py` is pure standard-library Python 3.11+;
it does not need the ML virtualenv. Examples below use `python3` in
WSL2/Linux/macOS and `.venv\Scripts\python.exe` for native Windows.

## Data-safety rules (hard guard, no human-data bypass)

`colab_train.py` verifies each config and selected dataset file **before**
building/uploading a bundle, and `remote_train.py` repeats the checks after
extraction:

1. **Synthetic/curriculum only.** Every record in train, validation and any
   independent eval file must carry explicit synthetic/curriculum provenance
   and must never have `human_authored: true` or `human_reviewed: true`
   (including nested provenance fields). Records without clear synthetic
   provenance are rejected.
2. **Forbidden names.** Dataset manifest paths, dataset versions, selected file
   paths, run/output names and config paths containing `human`, `heldout` /
   `held-out`, `private`, `confidential` are refused. Human-authored,
   human-reviewed, held-out or private data is never uploaded, including as an
   independent evaluation set.
3. **Manifest hash/count proof.** Selected train/validation files must live
   under `datasets/raw/`, their dataset manifest must live under
   `ml/data_generation/manifests/`, the manifest's canonical file hash must
   match the actual JSONL content, record counts must match manifest counts,
   `leakage_check.passed` must be true, and train/validation groups must be
   disjoint. Independent eval files must match their manifest `file_sha256`
   (raw bytes) and `file_hash` (canonical content) plus `counts.total`.
4. **No path escape.** Config paths must stay inside the repository root.
   `--allow-nonstandard-eval-path` is the only path override and applies only
   to a **synthetic** independent eval file outside `datasets/raw/`; it never
   relaxes record-level human flags or train/validation path rules.
5. **Hash proof for upload.** The deterministic bundle tarball has a SHA-256
   recorded locally (`bundle.tar.gz.sha256`, `bundle_manifest.json`). The
   generated bootstrap checks the uploaded archive SHA-256 before extraction;
   `remote_train.py` then verifies every file against the internal
   `bundle_manifest.json` and re-runs the dataset guard. Extra/tampered files
   abort the run.
6. **No secrets in repo.** Never place OAuth tokens, credentials, `.env` files
   or private/human prompts in configs, datasets or the bundle. The bundle only
   contains selected synthetic datasets, manifests, config, pinned requirements
   and minimal deterministic repo modules (`packages/{domain,dsl,compiler,language}`,
   `train_lora.py`, `evaluate.py`, `local_hf_adapter.py`, Colab scripts).

## Validate configs offline (Windows-friendly)

```powershell
.venv\Scripts\python.exe ml\training\colab_train.py `
  --config ml\training\configs\p6-creative-qwen05b-lora-smoke-v1.json `
  --validate-config
```

`--validate-config` validates schema/model family/quantization/LoRA flags/paths
and outputs the shared recipe without requiring dataset files. It rejects old
local-only configs (`cloud_compute` missing), 7B models, full fine-tunes,
training from scratch, 0.5B quantization, and 1.5B/3B without NF4.

## Smoke test on existing synthetic `p6-creative-v1`

The raw `p6-creative-v1` dataset already exists locally; do **not** regenerate
it just for this workflow (that could overwrite manifests). Smoke runs are
labeled `smoke-diagnostic`, use 100 steps, 20 validation + 20 independent
generation cases from the creative independent diagnostic set, and are **not**
acceptance evidence.

Dry-run (works on native Windows and ensures no `colab`/network call):

```powershell
.venv\Scripts\python.exe ml\training\colab_train.py `
  --config ml\training\configs\p6-creative-qwen05b-lora-smoke-v1.json `
  --dry-run
.venv\Scripts\python.exe ml\training\colab_train.py `
  --config ml\training\configs\p6-creative-qwen15b-qlora-smoke-v1.json `
  --dry-run
```

The dry-run builds the deterministic bundle, checks the dataset manifest and
safety guard, writes `ml/out/colab/<run_id>/bundle.tar.gz`,
`bundle_manifest.json`, `remote_bootstrap.py` and `run_provenance.json`
(`mode: dry_run`), and prints the exact commands. It also proves the bundle
hash is reproducible.

Real smoke run (sequential default; parallel requires distinct `--colab-config` files):

```bash
# WSL2 / Linux / macOS
python3 ml/training/colab_train.py \
  --config ml/training/configs/p6-creative-qwen05b-lora-smoke-v1.json
python3 ml/training/colab_train.py \
  --config ml/training/configs/p6-creative-qwen15b-qlora-smoke-v1.json
```

```powershell
# Native Windows
.venv\Scripts\python.exe ml\training\colab_train.py `
  --config ml\training\configs\p6-creative-qwen05b-lora-smoke-v1.json `
  --colab-bin D:\WSL\tmp\colab-win-venv\Scripts\colab.exe --allow-unsupported-platform
.venv\Scripts\python.exe ml\training\colab_train.py `
  --config ml\training\configs\p6-creative-qwen15b-qlora-smoke-v1.json `
  --colab-bin D:\WSL\tmp\colab-win-venv\Scripts\colab.exe --allow-unsupported-platform
```

Optional cloud overrides: `--gpu T4|L4|A100` (config default `T4`; `G4`/`H100`
also accepted by the CLI), `--high-mem` (requires Colab Pro/Pro+ entitlement
for supported accelerators), `--session-name NAME`. Debug only:
`--keep-session` skips `colab stop` for inspection; default always stops the
session in a `finally` block, including on failure.

Example generated lifecycle commands:

```text
colab new -s weave-<run_id>-<bundle-hash8> --gpu T4
colab install -s <session> torch==2.6.0 torchvision==0.21.0 transformers==4.46.3 accelerate==1.1.1 peft==0.13.2 bitsandbytes==0.45.5 datasets==3.1.0 psutil==6.1.0 lark==1.3.1
colab exec -s <session> -f <work>/remote_prepare.py
colab upload -s <session> <work>/bundle.tar.gz /content/weave_colab/<run_id>/bundle.tar.gz
colab exec -s <session> --timeout 0 -f <work>/remote_bootstrap.py
colab download -s <session> /content/weave_colab/<run_id>/out/artifacts.tar.gz <work>/artifacts.tar.gz
colab download -s <session> /content/weave_colab/<run_id>/out/remote_summary.json <work>/remote_summary.json
colab download -s <session> /content/weave_colab/<run_id>/out/run.log <work>/run.log
colab log -s <session> -o <work>/colab-session.md
colab stop -s <session>
```

`--timeout 0` disables the `colab exec` client's default 30-second silence
timeout, which would otherwise abort long training/evaluation periods that do
not print output frequently (the session is still secured by the orchestrator's
`finally` teardown).

The `remote_prepare.py` step exists because `google-colab-cli` has no `mkdir`
command and its contents API returns HTTP 500 when uploading into a directory
that does not yet exist; the generated script calls `os.makedirs` for the
per-run remote work directory before the bundle is uploaded.

Note on CLI argument forwarding: the official `colab exec` signature is
`colab exec [-s NAME] [-f FILE] [--output-image PATH]` and does **not** forward
script arguments (`colab run SCRIPT [ARGS...]` does, but is ephemeral and does
not fit our explicit upload/download/stop provenance flow). The orchestrator
therefore generates a self-contained `remote_bootstrap.py` with the run-specific
paths/hash embedded and invokes the documented no-argument `colab exec -f` form.
If your CLI version differs, check `colab exec --help` and adapt clearly rather
than relying on undocumented `--` forwarding.

## Triage before full `p6-creative-v2` bake-off

The owner-directed staged bake-off (2026-12-22) runs cheap triage first and
pays for a full run only for the triage winner:

1. Run the 0.5B triage, then the 1.5B triage (sequentially on the current
   Colab account, which permits one active T4 assignment).
2. Run the full v2 recipe only for the triage winner (up to 2000 steps, 400
   validation cases, full 680 independent cases, `max_new_tokens=768`).
3. Train 3B only if both 0.5B and 1.5B fail the quality gates.

```bash
python3 ml/training/colab_train.py \
  --config ml/training/configs/p6-creative-qwen05b-lora-triage-v2.json
python3 ml/training/colab_train.py \
  --config ml/training/configs/p6-creative-qwen15b-qlora-triage-v2.json
```

Triage runs use 800 optimizer steps, 100 validation cases,
`max_new_tokens=384` and skip independent eval. They are diagnostic only and
must never be cited as D-09/A1 acceptance evidence; record their
result/provenance JSON like any other run, but keep the `triage-diagnostic`
label. A triage run does not replace the full recipe for the winner.

Both v2 triage diagnostics were evaluated on the same first 100 validation cases
with an explicit 180 s gateway timeout (the D-09 latency gates remain 8 s for
0.5B and 15 s for 1.5B):

| Candidate | Best val loss | Schema | Exact supported | E2E compile | Creative exact | Clarification P/R | Latency mean / p95 | Failed gates |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| 0.5B FP16 LoRA | 0.00571 | 0.9529 | 0.8471 | 0.9412 | 55/67 | 0.9231 / 1.0 | 9.362 s / 20.308 s | exact_match, latency_p95 |
| 1.5B NF4 QLoRA | 0.003815 | 0.9529 | 0.9176 | 0.9529 | 61/67 | 1.0 / 0.9167 | 18.377 s / 33.48 s | latency_p95 |

1.5B is the quality winner (both have 0/3 unsupported hallucinations and
deterministic emitter 1.0; both are synthetic diagnostics only). Its full
`p6-creative-v2` run completed training (commit `fd3e838`: 15,587 train
records; config max_steps 2000 / max_epochs 1 = 1,949 steps/epoch; early
stopping patience 2, min_delta 0.0; stopped early at step 1200; best step 900
with val_loss 0.002287; resumed exactly from step 1000 after session loss;
train_seconds 6685.8; non_finite_steps 0; selected adapter = best, SHA-256
`4428c0620e8fc4ad76c9de43101a6d23635f663702d4e0aaf6db81b01007cbc2`) and full
evaluation (commit `6adc4a0`: 400 validation cases and full 680 independent
cases with `max_new_tokens=768`; synthetic diagnostics only,
`acceptance_eligible_human_heldout=false`, `a1_acceptance_status=fail`, D-09
thresholds unchanged):

- Validation (400 cases, 333 supported): schema 0.991, exact 0.9369 (exact all
  0.885), E2E compile 0.991, creative 276/293, unsupported hallucinations 0,
  clarification precision 1.0 / recall 0.975, deterministic emitter 1.0
  (333/333), latency mean 19.196 s / p95 39.137 s. Quality checks (schema,
  exact, unsupported, clarification, E2E, deterministic emitter) PASS;
  `latency_p95` FAIL (limit 15 s); `quality_thresholds_met=false`.
- Independent evaluation (680 cases, 608 supported, 680 creative): schema
  0.9605, exact 0.3882 (exact all 0.3691), E2E compile 0.9589, creative
  276/680, unsupported hallucinations 0, clarification precision 0.9318 /
  recall 0.9318, deterministic emitter 1.0 (608/608), latency mean 24.78 s /
  p95 61.875 s (model p95 57.822 s). Failed gates: `exact_match` (< 0.85) and
  `latency_p95` (> 15 s); `quality_thresholds_met=false`.

Both 0.5B and 1.5B fail the quality gates (0.5B triage failed exact_match 0.8471
and latency; 1.5B full independent failed exact_match 0.3882 and latency; 1.5B
triage had failed only latency and was selected as triage winner), so 3B
fallback training started on 2026-12-24 using
`ml/training/configs/p6-creative-qwen3b-qlora-v2.json` with the same shared
recipe and resumable Colab workflow. It was then cleanly **paused at the synced
step-200 checkpoint**
(`ml/out/colab/p6-creative-qwen3b-qlora-v2/synced/checkpoints/step-200`,
preserved; resumable; no 3B result yet) to free the T4 for the owner-directed
Groq front-end diagnostic experiment (synthetic diagnostic only, not acceptance
evidence; two 60-case smokes done, full 1080-case normalization running, full
evaluation next, no full results yet; no threshold/acceptance changes).
`evaluate.py --timeout-seconds` and config `evaluation.timeout_seconds` default
to 180 s and are recorded in the report/resume state; this prevents the
gateway's old 15 s default from cancelling long generations without relaxing
the latency acceptance gates.

## Full `p6-creative-v2` candidate bake-off

Once the other dataset work item has produced
`datasets/raw/p6-creative-v2/{train,validation}.jsonl` and
`ml/data_generation/manifests/p6-creative-v2.manifest.json` with matching hashes,
validate and dry-run each candidate (dry-run needs the v2 files present):

```bash
python3 ml/training/colab_train.py \
  --config ml/training/configs/p6-creative-qwen05b-lora-v2.json --validate-config
python3 ml/training/colab_train.py \
  --config ml/training/configs/p6-creative-qwen05b-lora-v2.json --dry-run
python3 ml/training/colab_train.py \
  --config ml/training/configs/p6-creative-qwen15b-qlora-v2.json --dry-run
python3 ml/training/colab_train.py \
  --config ml/training/configs/p6-creative-qwen3b-qlora-v2.json --dry-run
```

Real candidate runs. Run only the triage winner's full config first; the other
full configs are retained in case the winner fails and a larger candidate has
to be run later. The 1.5B winner full run/evaluation completed and failed
`exact_match` and `latency_p95`, so the 3B fallback was started on 2026-12-24
and then cleanly paused at the synced step-200 checkpoint (preserved; resumable;
no 3B result yet). Sequential execution is the safe default, and the current Colab
account permits only one active T4 assignment. Parallel runs are supported
when each process uses its own `--colab-config <state.json>` session-state
file (and therefore its own run/session names, remote directory and outputs)
and the Colab account permits multiple concurrent GPU assignments — a second
concurrent T4 allocation was refused on this account. Every concurrent session
consumes compute units at the account's hourly rate. Do not point parallel runs
at the same state file: the Colab CLI's local session state is a single JSON
store.

```bash
# Completed 1.5B winner run/evaluation (training fd3e838; eval 6adc4a0)
# Split train/eval sessions with exact checkpoint resume/resumable evaluation
python3 ml/training/colab_train.py \
  --config ml/training/configs/p6-creative-qwen15b-qlora-v2.json \
  --skip-eval --colab-config ml/out/colab/p6-creative-qwen15b-qlora-v2/colab-state.json
python3 ml/training/colab_eval.py \
  --config ml/training/configs/p6-creative-qwen15b-qlora-v2.json

# 3B fallback started 2026-12-24 (both 0.5B and 1.5B failed quality gates);
# PAUSED at synced step-200 checkpoint, resumable - no 3B result yet
# Checkpoint preserved at:
#   ml/out/colab/p6-creative-qwen3b-qlora-v2/synced/checkpoints/step-200
# Resume with --resume-checkpoint plus that path (and --skip-eval as needed)
# python3 ml/training/colab_train.py \
#   --config ml/training/configs/p6-creative-qwen3b-qlora-v2.json \
#   --skip-eval \
#   --resume-checkpoint ml/out/colab/p6-creative-qwen3b-qlora-v2/synced/checkpoints/step-200
```

Use a distinct `--colab-config <state.json>` when running separate jobs (the
Colab CLI's local session state is a single JSON store; do not point parallel
runs at the same file). This account permits only one active T4 assignment, so
runs are sequential in practice. On native Windows use the
`.venv\Scripts\python.exe` / `--colab-bin
D:\WSL\tmp\colab-win-venv\Scripts\colab.exe --allow-unsupported-platform` form
and start long runs as a PowerShell background job.

All full configs use the same seed/data order, up to 2000 steps/one
epoch (covering the full 15,587-record train split with effective batch 8:
`train_batch_size=1`, `grad_accum=8`), validation-loss evaluation every 100
steps on a fixed deterministic 128-example validation subset, early stopping
patience 2, and evaluation on up to 400 validation cases plus the full 680-case
creative independent diagnostic set (`p6-creative-independent-v1`; same
harness/limits for every candidate). T4 sessions are the slowest; use `--gpu L4` or `--gpu
A100` only if your Colab account has access and you accept the cost. This
account was probed on 2026-12-22: L4 and A100 allocations were rejected
(no quota/entitlement), so only T4 is available here. If the v2 dataset
changes, re-run the triage/full candidates; never mix candidates trained on
different dataset hashes.

## Cross-session checkpoint resume (exact)

While training runs with an isolated `--colab-config` state file, a host
monitor thread downloads the remote `run.log`, every checkpoint
(`checkpoints/step-N/adapter_config.json`, `adapter_model.safetensors`,
`checkpoint_state.pt`) and the latest `best/` adapter into
`ml/out/colab/<run_id>/synced/`. `checkpoint_state.pt` stores the optimizer,
scheduler, GradScaler, RNG, data-order/position and early-stopping state, so a
new session can resume exactly without repeating or skipping examples. If the
Colab session disappears, rerun with the latest synced checkpoint:

```bash
python3 ml/training/colab_train.py \
  --config ml/training/configs/p6-creative-qwen15b-qlora-v2.json \
  --skip-eval \
  --resume-checkpoint ml/out/colab/p6-creative-qwen15b-qlora-v2/synced/checkpoints/step-200
```

(For the completed 1.5B triage the equivalent checkpoint was
`ml/out/colab/p6-creative-qwen15b-qlora-triage-v2/synced/checkpoints/step-N`.
The full 1.5B run used the same mechanism to resume exactly from step 1000
after session loss and complete early-stopped training at step 1200; tooling
fixes for large uploads are committed in `2d984eb` (chunked resume upload),
`2039ddd` (chunked adapter upload for eval) and `15128f9` (eval sync Windows
lock resilience). The full local suite has not been rerun since these changes.)

`best/` beside `synced/checkpoints` is packed automatically (or pass
`--resume-best-dir`). The archive is uploaded, SHA-256 verified by the
bootstrap, extracted under the output directory and passed to `train_lora.py
--resume-checkpoint`; the state resumes at the next optimizer step and keeps
the LR schedule/validation history. Checkpoints resume only when config,
seed, seq_len and effective batch match the saved state; always use synthetic
data and stop sessions cleanly. This keeps 1.5B/3B long training resilient to
Colab session limits (save every 100 steps for triage).

## Training-only + evaluation-only sessions (split long runs)

Longer candidates (for example 1.5B triage/full) can exceed a single Colab
session with generation evaluation. Split the run into two fresh-session stages
using the same config and bundle:

```bash
# Stage 1: train, download adapter/training result, stop session
python3 ml/training/colab_train.py \
  --config ml/training/configs/p6-creative-qwen15b-qlora-triage-v2.json \
  --skip-eval

# Stage 2: evaluate the saved adapter in a fresh session, then stop
python3 ml/training/colab_eval.py \
  --config ml/training/configs/p6-creative-qwen15b-qlora-triage-v2.json
```

`colab_eval.py` resolves the local adapter from `selected_adapter_dir` in
`ml/training/results/<run_id>.json` (or accepts `--adapter-dir`), reuses the
same deterministic bundle and synthetic-only guard, verifies bundle/adapter
SHA-256 hashes, runs the configured validation/independent evaluation jobs,
extracts reports into `ml/out/<run_id>/evaluation/`, copies them to
`ml/evaluation/results/<run_id>-<job>.json`, and archives provenance as
`ml/training/results/<run_id>.eval.provenance.json`.

Generation evaluation is resumable per job: `evaluate.py --save-state`
atomically writes completed cases/counters/elapsed state after each case, and
the eval sync monitor downloads the remote partial state to
`ml/out/colab/<run_id>-eval/partial_<job>.json` (logged in `eval_sync.log`).
Re-running `colab_eval.py` with a matching bundle/adapter context uploads that
partial state and passes `--resume-state`, skipping completed cases and
continuing; partial files are cleared after a successful report. The local
`partial_context.json` binds partial states to adapter SHA, bundle SHA,
`max_new_tokens` and job names so a different adapter cannot mix predictions.
Never upload human data or adapter files from untrusted sources; only the
synthetic-guarded bundle and the local trained adapter archive are uploaded.
The full 1.5B winner completed training and evaluation via this
split/resumable flow (commits `fd3e838`, `6adc4a0`); the 3B fallback training
started 2026-12-24 and was cleanly paused at the synced step-200 checkpoint
(preserved; resumable; no 3B result yet) to free the T4 for the owner-directed
Groq front-end diagnostic experiment (synthetic diagnostic only, not acceptance
evidence; two 60-case smokes done, full 1080-case normalization running, full
evaluation next, no full results yet).

## Remote behavior, artifacts and provenance

- Session name: deterministic `weave-<sanitized-run_id>-<bundle sha256[:8]>`.
- Remote root: `/content/weave_colab/<run_id>/` (bundle, extracted tree,
  `out/run.log`, `out/training_result.json`, `out/remote_summary.json`,
  `out/training_artifacts.tar.gz`, `out/artifacts.tar.gz`). The
  `training_artifacts.tar.gz` snapshot (adapter(s) + `training_result.json`,
  excluding checkpoints/evaluation) is written immediately after training and
  before generation evaluation; if the CLI websocket drops, the host recovery
  poller downloads it as soon as it appears so a later session loss cannot
  discard the trained adapter.
- Progress logging: `train_lora.py` emits `epoch_start`, step rows with
  `epoch`, `epoch_examples`/`epoch_examples_total`, `epoch_progress`,
  `run_progress`, `examples_seen`/`planned_examples`, `elapsed_s`, `eta_s`,
  `steps_per_s`, `tokens_per_s`, then `epoch_complete`/`train_complete`.
  `evaluate.py` emits `evaluation_start`, `evaluation_ready` and progress rows
  with `elapsed`/`eta` plus `evaluation_complete`.
- The trainer supports the existing config fields unchanged plus optional
  `precision` (`auto` picks bf16 on GPUs that support it, otherwise fp16; T4
  uses fp16 with GradScaler, L4/A100 use bf16 without scaler),
  `gradient_checkpointing`, deterministic order, `seq_len`, `train_batch_size`
  (per-device micro-batch; default 1), `grad_accum`, `save_steps`, `eval_steps`,
  `eval_max_examples`, `eval_batch_size`, `early_stopping_patience`, and
  `max_epochs` cap. Old v9/v10 configs without these fields keep their original
  fp16/local behavior.
- Split evaluation: `--skip-eval` runs training/artifact download in one
  session; `colab_eval.py` runs configured evaluation from the saved adapter in
  a fresh session, with its own bundle/adapter hash verification and
  `eval.provenance.json` audit record.
- Validation selection: at each `eval_steps` step validation loss is computed;
  the best adapter is saved to `ml/out/<run_id>/best/`, periodic checkpoints to
  `checkpoints/step-N/`, and the final adapter to `ml/out/<run_id>/`.
  `training_result.json` records `selected_adapter`/`selected_adapter_dir`,
  validation history, early-stop state and GPU/package metadata. Remote
  evaluation uses the selected adapter (best if present, else final).
- Artifact download: host verifies the downloaded `artifacts.tar.gz` SHA-256
  against `remote_summary.json`, verifies bundle hash match, safely extracts
  into `ml/out/<run_id>/` (adapter, `best/`, checkpoints, `training_result.json`,
  `evaluation/validation.json`, `evaluation/independent_eval.json`, `run.log`),
  and copies `training_result.json` to `ml/training/results/<run_id>.json`.
  Raw prompts are not written into evaluation reports.
- Local provenance: `ml/out/colab/<run_id>/run_provenance.json` records model,
  config SHA-256, dataset version/hash/manifest hashes, safety summary, bundle
  SHA-256/manifest SHA-256, remote paths, session/GPU/keep-session flags,
  all commands with return codes, timestamps (real runs), downloaded artifact
  hashes/extraction paths, and final status. When `--colab-config` is used the
  isolated session-state path is recorded as `colab_state_path` (path only;
  never copy the state file or OAuth tokens into the repository). On success a
  copy is archived
  next to the tracked result as
  `ml/training/results/<run_id>.provenance.json` so the run record is
  version-controlled without committing bundles, adapters, or checkpoints.
  Dry-run provenance omits timestamps and is deterministic. Bundles tar entries
  use fixed mtime/uid/gid and sorted paths so the same inputs produce the same
  archive SHA-256.

## Cost, session limits, preemption and checkpoints

- Run one training session at a time; Colab quotas and GPU availability vary
  by account. Check usage/status with `colab sessions`, `colab status -s NAME`,
  `colab usage` (if available in your CLI version). Always let the orchestrator
  stop sessions; if it was interrupted, run `colab stop -s <session>`.
- Free/preemptible sessions can disconnect mid-run. If the local `colab exec`
  websocket drops (`Connection was lost.`) while the kernel is still running,
  the Colab VM keeps executing `remote_bootstrap.py`; the orchestrator polls the
  remote output directory via the contents API (every 30s, up to 48h), prints
  remote log progress and resumes artifact/summary download once
  `remote_summary.json` appears. The recovery is recorded as a
  `recover_remote` step in provenance. While `--colab-config` is set, the sync
  monitor downloads each checkpoint/state and latest `best/` adapter into
  `<work_dir>/synced/` during training, so a preempted session can resume
  exactly with `--resume-checkpoint` (see above). `resume_adapter` in cloud
  configs remains rejected; resume uses the verified checkpoint state archive.
  If no synced checkpoint exists, restart from the base model. Use
  `--keep-session` only for debugging a live session, then stop it manually.
- Early stopping (patience 2, min delta 0) limits wasted steps when validation
  loss plateaus (the full 1.5B run stopped early at step 1200 with best step
  900 val_loss 0.002287 and resumed exactly from step 1000 after session loss).
  Full runs can resume from the latest synced checkpoint if a session
  disappears; 3B QLoRA on T4 is the slowest/most memory-constrained candidate
  and may take substantially longer than 0.5B/1.5B. Both 0.5B and 1.5B failed
  the quality gates, so 3B fallback training started 2026-12-24 and was cleanly
  paused at the synced step-200 checkpoint (preserved; resumable; no 3B result
  yet) to free the T4 for the Groq front-end diagnostic experiment.
  Prefer L4/A100 only when budget/entitlement
  allow (this account currently rejects both).
- Cleanup: stop sessions, optionally delete remote `/content/weave_colab/<run>`
  (`colab ssh`/kernel command) or let the stopped VM disappear. Commit the
  small `ml/training/results/<run_id>.json` and
  `<run_id>.provenance.json` (plus final evaluation JSON in
  `ml/evaluation/results/`) for audit; large bundles, adapters and checkpoints
  under `ml/out/` are gitignored and can be archived/deleted per retention
  policy. Never commit model weights, raw datasets, Colab tokens or human
  data.

## Local evaluation after download

The host extracts the selected adapter. Use the frozen evaluation harness:

```powershell
# 0.5B candidate example (local workstation)
.venv\Scripts\python.exe ml\evaluation\evaluate.py `
  --adapter local-hf --model Qwen/Qwen2.5-0.5B-Instruct `
  --adapter-path ml\out\p6-creative-qwen05b-lora-v2 `
  --dataset datasets\raw\p6-creative-v2\validation.jsonl `
  --output ml\evaluation\results\p6-creative-qwen05b-lora-v2-validation.json
```

If `training_result.json` selected `best`, use `--adapter-path ml/out/<run_id>/best`.
For 1.5B/3B QLoRA adapters, add `--load-in-4bit` on a GPU machine with enough
VRAM (local 4 GB VRAM/8 GB RAM cannot reliably serve 3B). On the local
workstation, 0.5B FP16 evaluation remains the reference latency/serving target.
You can also evaluate synthetic validation/independent splits on the cloud
with the same harness; remote runs already do so with the configured limits.
Synthetic/assistant-authored results are diagnostic only:
`acceptance_eligible_human_heldout=false`; they cannot satisfy the D-09/A1
human-authored held-out acceptance gate, and human data must never be uploaded
through this workflow.

## Groq front-end diagnostic experiment (owner-directed, synthetic diagnostic only; not acceptance evidence)

The optional host-side Groq query normalizer runs before the 1.5B SLM (backend
preprocessing, **not** a UI layer). It is an owner-directed diagnostic
experiment with no threshold or acceptance changes, implemented with
guardrails/fallback and optional evaluation plumbing
(`ml/inference/groq_normalizer.py`; `--frontend-prompts` in
`ml/evaluation/evaluate.py` and `ml/training/colab_eval.py`; config
`ml/training/configs/p6-creative-qwen15b-qlora-v2-groq-frontend.json`; tests
`tests/language/test_groq_normalizer.py`). A multi-key pool (5 keys local,
outside the repo) provides 429 failover; keys are never committed, logged,
archived or uploaded to Colab. The normalizer only accepts synthetic data and
falls back to the original prompt on guardrail failure.

Recorded 60-case independent smokes (synthetic diagnostic only):

- First 60-case independent smoke with the older prompt was mixed: exact 30/60
  vs baseline 27/60; schema/E2E 40/54 vs baseline 50/54.
- Refined prompt + canonical guardrails reran the 60-case smoke with
  `gpt-oss-120b`: exact 39/60 vs baseline 27/60; supported exact 37/54 vs
  baseline 25/54; schema/E2E 50/54 (same as baseline); unsupported
  hallucinations 0; deterministic emitter 1.0. Front-end latency measurement in
  that smoke included transient 429 waits (later fixed to measure API time and
  pass through structured/long prompts).
- Reports: `ml/evaluation/results/p6-creative-qwen15b-qlora-v2-groq-ind60-smoke-independent-eval.json`
  and `...-smoke-v2-independent-eval.json`; provenance copies under
  `ml/training/results/p6-creative-qwen15b-qlora-v2-groq-ind60-smoke*.eval.provenance.json`.

Full 1080-case normalization is in progress/running in the background and full
evaluation is next; no full results exist yet. 3B training is paused at the
synced step-200 checkpoint (`ml/out/colab/p6-creative-qwen3b-qlora-v2/synced/checkpoints/step-200`,
preserved; resumable) to free the T4 for this diagnostic. Do not cite these
results as D-09/A1 acceptance evidence or change thresholds/acceptance.

## Selection rule

1. Compare only candidates trained on the same dataset version/hash and
   evaluated with the same frozen harness, prompt template and splits.
2. Require the frozen D-09 diagnostic gates (schema validity, exact match,
   unsupported hallucinations = 0, clarification precision, end-to-end compile,
   deterministic emitter) plus creative diagnostics (creative field exact match,
   motif-kind accuracy, panel references, creative clarify/unsupported handling,
   update refinement) on the diagnostic sets.
3. Apply the local-serving constraint: latency/memory must fit the reference
   local hardware (0.5B p95 latency <= 8 s target; 1.5B <= 15 s if locally
   serviceable; 3B is cloud-trained and must still be shown locally serviceable
   or explicitly accepted by the owner for serving constraints).
4. Select the **smallest** candidate meeting the gates and constraints; do not
   relax thresholds or relabel synthetic data as human evidence. Any 7B run
   requires a separate owner decision and is not supported by these configs.

Current D-21 status: 0.5B triage and the full 1.5B evaluation failed quality
gates (`exact_match` and/or `latency_p95`; validation passed all quality checks
except latency p95 39.137 s, independent failed exact_match 0.3882 and latency
p95 61.875 s; synthetic diagnostics only). 3B fallback training started
2026-12-24 and was cleanly paused at the synced step-200 checkpoint
(`ml/out/colab/p6-creative-qwen3b-qlora-v2/synced/checkpoints/step-200`,
preserved; resumable; no 3B result yet) to free the T4 for the owner-directed
Groq front-end diagnostic experiment (synthetic diagnostic only, not acceptance
evidence; two 60-case smokes done, full 1080-case normalization running, full
evaluation next, no full results yet; no threshold/acceptance changes). D-09
thresholds unchanged; human data remains 0/300–600 reviewed and 0/150–300
held-out, and human evidence/A1 acceptance and DR-01..DR-10 domain review are
Deferred (future scope) per D-22 (not current-phase blockers; A1 acceptance not
claimed/passed; never fabricated or uploaded).
