# Local model feasibility spike (P0 T0.8)

This directory holds the **bounded local-only** feasibility spike for the P6 natural
language layer. It is not the P6 dataset, the P6 training pipeline, or a claim that
the model layer is production-ready.

> **Historical policy note (D-20, 2026-12-21):** This P0 spike ran entirely
> locally under D-17/Q-19. D-20 later approved optional synthetic-only
> cloud-assisted LoRA/QLoRA training and evaluation sweeps via Google Colab;
> the spike results here remain local-only feasibility evidence, and local
> training/inference remain the default/fallback. See
> `docs/decisions.md` and `ml/training/COLAB_TRAINING.md`.

Rules:

- Training and inference run **on this workstation only** (D-17/Q-19). No cloud GPU,
  no remote upload of weights, data or adapters (historical spike rule; see
  D-20 note above).
- The spike uses a hand-authored DesignSpec schema and 31 prompt/spec cases across
  plain, twill, basket, satin/sateen, diamond, herringbone, ambiguous and
  unsupported requests.
- The deterministic rule baseline is the floor. A model must beat it on held-out
  paraphrase data before it can be considered for P6; this set is small and
  hand-authored, so its scores are not a held-out quality estimate.
- Adapters, model weights and caches are gitignored. Only the harness, benchmark
  and small JSON result reports are committed.

## Files

| Path | Purpose |
|---|---|
| `design_spec.schema.json` | Tiny JSON Schema for the extraction target. |
| `benchmark.jsonl` | 31 prompt/expected-spec cases with category labels. |
| `baseline.py` | Deterministic regex baseline over the frozen D-11 set. |
| `run_benchmark.py` | Loads one model (optionally a PEFT adapter), runs the set greedily, validates JSON and records metrics. |
| `run_smoke.py` | Bounded LoRA (fp16 base) or QLoRA (NF4 base) smoke test with fp32 adapter weights and loss scaling. |
| `results/` | Small JSON evidence reports. |
| `out/` | Ignored adapter output from the smoke test. |

## Reproduce

```powershell
# deterministic floor
python ml/spike/baseline.py

# candidate inference, fp16 (system Python has torch/transformers)
python ml/spike/run_benchmark.py --model Qwen/Qwen2.5-0.5B-Instruct --device cuda

# bounded training environment (torch 2.4.1+cu121, transformers 4.40.2,
# peft 0.10.0, accelerate 0.29.3, bitsandbytes 0.45.5)
python -m venv ml/.venv
ml/.venv/Scripts/python.exe -m pip install -r ml/requirements-spike.txt

# 0.5B fp16 LoRA smoke test (measured run: 60 steps, grad accumulation 1)
ml/.venv/Scripts/python.exe ml/spike/run_smoke.py ^
  --model Qwen/Qwen2.5-0.5B-Instruct --steps 60 --grad-accum 1

# adapter evaluation
ml/.venv/Scripts/python.exe ml/spike/run_benchmark.py ^
  --model Qwen/Qwen2.5-0.5B-Instruct ^
  --adapter ml/spike/out/lora-qwen_qwen2.5-0.5b-instruct

# NF4 benchmarks for larger candidates (bitsandbytes lives in ml/.venv)
ml/.venv/Scripts/python.exe ml/spike/run_benchmark.py ^
  --model Qwen/Qwen2.5-1.5B-Instruct --device cuda --load-in-4bit
ml/.venv/Scripts/python.exe ml/spike/run_benchmark.py ^
  --model HuggingFaceTB/SmolLM2-1.7B-Instruct --device cuda --load-in-4bit

# bounded 1.5B QLoRA fit/throughput check (5 optimizer steps)
ml/.venv/Scripts/python.exe ml/spike/run_smoke.py ^
  --model Qwen/Qwen2.5-1.5B-Instruct --load-in-4bit --steps 5 --grad-accum 1
```

The measured results are summarized in `docs/model-spike.md`.

## Metrics

- **JSON parse rate**: output contains a balanced JSON object.
- **Schema validity**: exact key set, types, enums, ranges, and status/structure
  consistency. Unknown fields fail.
- **Exact spec match**: normalized prediction equals the expected record.
- **Slot accuracy**: per-field equality over all seven fields.
- **Unsupported hallucinations**: unsupported requests answered with `status: ok`.
- **Latency**: wall-clock generation time; p50 mean and p95 reported.
- **Memory**: peak allocated/reserved CUDA memory and process RSS.
