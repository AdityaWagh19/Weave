"""P0 local LoRA smoke test for the WEAVE DesignSpec extraction spike.

Runs a bounded 50-100-step LoRA adaptation of a small causal LM on this machine,
records throughput and peak memory, and saves the adapter under ``ml/spike/out``.
It is a feasibility probe, not the P6 training pipeline and not a quality claim.

Usage:
    ml/.venv/Scripts/python.exe ml/spike/run_smoke.py
    ml/.venv/Scripts/python.exe ml/spike/run_smoke.py --steps 80 --seq-len 512
"""

from __future__ import annotations

import argparse
import json
import math
import os
import re
import sys
import time
from pathlib import Path
from typing import Any

SPIKE_DIR = Path(__file__).resolve().parent
BENCHMARK = SPIKE_DIR / "benchmark.jsonl"
RESULT_DIR = SPIKE_DIR / "results"
OUT_DIR = SPIKE_DIR / "out"

from run_benchmark import _build_messages  # noqa: E402


def _load_rows() -> list[dict[str, Any]]:
    return [
        json.loads(line)
        for line in BENCHMARK.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def _encode_example(
    tokenizer: Any,
    row: dict[str, Any],
    seq_len: int,
) -> tuple[list[int], list[int]]:
    messages = _build_messages(row["prompt"])
    prompt_text = tokenizer.apply_chat_template(
        messages, tokenize=False, add_generation_prompt=True
    )
    answer_text = json.dumps(row["expected"], ensure_ascii=True) + tokenizer.eos_token
    prompt_ids = tokenizer(prompt_text, add_special_tokens=False)["input_ids"]
    answer_ids = tokenizer(answer_text, add_special_tokens=False)["input_ids"]
    if len(answer_ids) >= seq_len:
        answer_ids = answer_ids[: seq_len - 1]
    prompt_ids = prompt_ids[-(seq_len - len(answer_ids)) :]
    input_ids = prompt_ids + answer_ids
    labels = [-100] * len(prompt_ids) + list(answer_ids)
    return input_ids, labels


def _collate(batch: list[tuple[list[int], list[int]]], pad_id: int) -> dict[str, Any]:
    import torch

    width = max(len(input_ids) for input_ids, _ in batch)
    input_tensor = torch.full((len(batch), width), pad_id, dtype=torch.long)
    label_tensor = torch.full((len(batch), width), -100, dtype=torch.long)
    attention = torch.zeros((len(batch), width), dtype=torch.long)
    for index, (input_ids, labels) in enumerate(batch):
        input_tensor[index, : len(input_ids)] = torch.tensor(input_ids)
        label_tensor[index, : len(labels)] = torch.tensor(labels)
        attention[index, : len(input_ids)] = 1
    return {
        "input_ids": input_tensor,
        "labels": label_tensor,
        "attention_mask": attention,
    }


def _rss_gb() -> float | None:
    try:
        import psutil
    except ImportError:
        return None
    return psutil.Process(os.getpid()).memory_info().rss / 1e9


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", default="Qwen/Qwen2.5-0.5B-Instruct")
    parser.add_argument("--steps", type=int, default=60)
    parser.add_argument("--batch-size", type=int, default=1)
    parser.add_argument("--grad-accum", type=int, default=4)
    parser.add_argument("--seq-len", type=int, default=640)
    parser.add_argument("--lr", type=float, default=2e-4)
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument(
        "--load-in-4bit",
        action="store_true",
        help="NF4 QLoRA; required for the 1.5B stretch smoke test on 4 GB VRAM",
    )
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()

    import torch
    from peft import LoraConfig, get_peft_model, prepare_model_for_kbit_training
    from transformers import AutoModelForCausalLM, AutoTokenizer

    torch.manual_seed(args.seed)
    if not torch.cuda.is_available():
        raise SystemExit("CUDA is not available in this interpreter; local GPU is required.")
    device = "cuda"
    torch.cuda.empty_cache()
    torch.cuda.reset_peak_memory_stats()

    load_start = time.perf_counter()
    tokenizer = AutoTokenizer.from_pretrained(args.model)
    if tokenizer.pad_token_id is None:
        tokenizer.pad_token_id = tokenizer.eos_token_id
    quantization_config = None
    if args.load_in_4bit:
        from transformers import BitsAndBytesConfig

        quantization_config = BitsAndBytesConfig(
            load_in_4bit=True,
            bnb_4bit_quant_type="nf4",
            bnb_4bit_compute_dtype=torch.float16,
            bnb_4bit_use_double_quant=True,
        )
    model = AutoModelForCausalLM.from_pretrained(
        args.model,
        torch_dtype=torch.float16,
        device_map=device,
        low_cpu_mem_usage=True,
        quantization_config=quantization_config,
    )
    load_seconds = time.perf_counter() - load_start

    if args.load_in_4bit:
        model = prepare_model_for_kbit_training(model, use_gradient_checkpointing=True)
    lora = LoraConfig(
        task_type="CAUSAL_LM",
        r=8,
        lora_alpha=16,
        lora_dropout=0.05,
        target_modules=["q_proj", "k_proj", "v_proj", "o_proj"],
        bias="none",
    )
    model = get_peft_model(model, lora)
    model.config.use_cache = False
    if not args.load_in_4bit:
        model.gradient_checkpointing_enable()
        model.enable_input_require_grads()
    # Keep the small trainable adapter in float32 so AdamW moments do not
    # underflow/overflow in pure fp16 (the first run produced NaN weights).
    for parameter in model.parameters():
        if parameter.requires_grad and parameter.dtype != torch.float32:
            parameter.data = parameter.data.float()
    trainable = sum(
        parameter.numel() for parameter in model.parameters() if parameter.requires_grad
    )
    total = sum(parameter.numel() for parameter in model.parameters())

    rows = _load_rows()
    encoded = [_encode_example(tokenizer, row, args.seq_len) for row in rows]
    if any(not any(label != -100 for label in labels) for _, labels in encoded):
        raise SystemExit("an example has no supervised labels; increase --seq-len")

    optimizer = torch.optim.AdamW(
        [parameter for parameter in model.parameters() if parameter.requires_grad],
        lr=args.lr,
        betas=(0.9, 0.999),
        weight_decay=0.0,
    )
    warmup = max(1, int(0.05 * args.steps))
    schedule = torch.optim.lr_scheduler.LambdaLR(
        optimizer,
        lambda step: (
            step / warmup
            if step < warmup
            else 0.5 * (1.0 + math.cos(math.pi * (step - warmup) / max(1, args.steps - warmup)))
        ),
    )

    model.train()
    scaler = torch.cuda.amp.GradScaler()
    history: list[dict[str, float]] = []
    micro = 0
    optimizer_steps = 0
    tokens_seen = 0
    non_finite_steps = 0
    train_start = time.perf_counter()
    while optimizer_steps < args.steps:
        optimizer.zero_grad(set_to_none=True)
        accumulated_loss = 0.0
        for _ in range(args.grad_accum):
            row_index = micro % len(encoded)
            input_ids, labels = encoded[row_index]
            micro += 1
            batch = _collate([(input_ids, labels)], tokenizer.pad_token_id)
            batch = {key: value.to(device) for key, value in batch.items()}
            with torch.autocast(device_type="cuda", dtype=torch.float16):
                output = model(**batch)
                loss = output.loss / args.grad_accum
            scaler.scale(loss).backward()
            accumulated_loss += loss.item()
            tokens_seen += int(batch["attention_mask"].sum())
        scaler.unscale_(optimizer)
        torch.nn.utils.clip_grad_norm_(
            [parameter for parameter in model.parameters() if parameter.requires_grad], 1.0
        )
        scaler.step(optimizer)
        scaler.update()
        schedule.step()
        if not math.isfinite(accumulated_loss):
            non_finite_steps += 1
        optimizer_steps += 1
        if (
            optimizer_steps % 10 == 0
            or optimizer_steps == 1
            or optimizer_steps == args.steps
        ):
            elapsed = time.perf_counter() - train_start
            entry = {
                "step": optimizer_steps,
                "loss": round(accumulated_loss, 4),
                "lr": round(schedule.get_last_lr()[0], 8),
                "elapsed_s": round(elapsed, 2),
                "steps_per_s": round(optimizer_steps / elapsed, 4),
            }
            history.append(entry)
            print(json.dumps(entry))

    train_seconds = time.perf_counter() - train_start
    peak_vram = torch.cuda.max_memory_allocated() / 1e9
    reserved_vram = torch.cuda.max_memory_reserved() / 1e9

    ADAPTER_DIR = OUT_DIR / f"lora-{re.sub(r'[^A-Za-z0-9._-]+', '_', args.model).lower()}"
    ADAPTER_DIR.mkdir(parents=True, exist_ok=True)
    model.save_pretrained(ADAPTER_DIR)
    adapter_bytes = sum(
        path.stat().st_size for path in ADAPTER_DIR.rglob("*") if path.is_file()
    )

    summary = {
        "model": args.model,
        "device": device,
        "dtype": "float16",
        "quantization": "nf4" if args.load_in_4bit else None,
        "lora": {
            "r": 8,
            "alpha": 16,
            "dropout": 0.05,
            "target_modules": ["q_proj", "k_proj", "v_proj", "o_proj"],
        },
        "gradient_checkpointing": True,
        "steps": args.steps,
        "batch_size": args.batch_size,
        "grad_accum": args.grad_accum,
        "seq_len": args.seq_len,
        "lr": args.lr,
        "trainable_parameters": trainable,
        "total_parameters": total,
        "trainable_fraction": round(trainable / total, 6),
        "adapter_dtype": "float32",
        "grad_scaler": True,
        "non_finite_steps": non_finite_steps,
        "non_finite_parameters": sum(
            int((~torch.isfinite(parameter)).sum())
            for parameter in model.parameters()
            if parameter.requires_grad
        ),
        "tokens_seen": tokens_seen,
        "train_seconds": round(train_seconds, 2),
        "steps_per_s": round(args.steps / train_seconds, 4),
        "tokens_per_s": round(tokens_seen / train_seconds, 2),
        "peak_vram_gb": round(peak_vram, 3),
        "reserved_vram_gb": round(reserved_vram, 3),
        "process_rss_gb": round(_rss_gb(), 3) if _rss_gb() is not None else None,
        "final_loss": history[-1]["loss"] if history else None,
        "adapter_dir": str(ADAPTER_DIR.relative_to(SPIKE_DIR.parent.parent)),
        "adapter_bytes": adapter_bytes,
        "load_seconds": round(load_seconds, 2),
        "history": history,
    }
    output = args.output
    if output is None:
        safe = re.sub(r"[^A-Za-z0-9._-]+", "_", args.model)
        output = RESULT_DIR / f"smoke-{safe}.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2))
    print(f"wrote {output}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
