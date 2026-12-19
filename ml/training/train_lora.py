"""Reproducible local-only LoRA training for the P6 DesignSpec extractor (T6.5).

Runs only on the local workstation under the D-17 envelope (Qwen2.5-0.5B-Instruct,
FP16 base, FP32 LoRA adapter, gradient checkpointing, batch 1). No cloud/remote
compute, no full fine-tune, no 7B model.

Usage:
    ml/.venv/Scripts/python.exe ml/training/train_lora.py \
      --config ml/training/configs/p6-qwen05b-lora-v1.json
"""

from __future__ import annotations

import argparse
import json
import math
import os
import platform
import random
import sys
import time
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
for package in (
    "domain",
    "dsl",
    "compiler",
    "language",
):
    sys.path.insert(0, str(REPO_ROOT / "packages" / package / "src"))

from weave_language.model_contract import build_model_messages  # noqa: E402


def _rss_gb() -> float | None:
    try:
        import psutil
    except ImportError:
        return None
    return psutil.Process(os.getpid()).memory_info().rss / 1e9


def _load_jsonl(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for line_number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError as error:
            raise SystemExit(f"{path}:{line_number}: invalid JSON: {error}") from error
        for key in ("record_id", "prompt", "model_target", "split"):
            if key not in row:
                raise SystemExit(f"{path}:{line_number}: missing {key!r}")
        rows.append(row)
    return rows


def _encode_example(
    tokenizer: Any,
    row: dict[str, Any],
    seq_len: int,
) -> tuple[list[int], list[int]]:
    messages = build_model_messages(row["prompt"], include_examples=False)
    prompt_text = tokenizer.apply_chat_template(
        messages, tokenize=False, add_generation_prompt=True
    )
    answer_text = (
        json.dumps(
            row["model_target"],
            ensure_ascii=True,
            separators=(",", ":"),
            sort_keys=True,
        )
        + tokenizer.eos_token
    )
    prompt_ids = tokenizer(prompt_text, add_special_tokens=False)["input_ids"]
    answer_ids = tokenizer(answer_text, add_special_tokens=False)["input_ids"]
    if len(answer_ids) >= seq_len:
        raise ValueError(f"record answer exceeds seq_len: {row['record_id']}")
    max_prompt = seq_len - len(answer_ids)
    if len(prompt_ids) > max_prompt:
        # Preserve the user request at the end of the prompt; the system prompt
        # may be trimmed only for unusually long records.
        prompt_ids = prompt_ids[-max_prompt:]
    input_ids = list(prompt_ids) + list(answer_ids)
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


def _save_adapter(model: Any, path: Path) -> None:
    path.mkdir(parents=True, exist_ok=True)
    model.save_pretrained(path)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--max-steps", type=int, default=None)
    parser.add_argument("--output-dir", type=Path, default=None)
    parser.add_argument("--result", type=Path, default=None)
    args = parser.parse_args()

    config = json.loads(args.config.read_text(encoding="utf-8"))
    if args.max_steps is not None:
        config["max_steps"] = args.max_steps
    if args.output_dir is not None:
        config["output_dir"] = str(args.output_dir)
    model_name = str(config["model"])
    allowed_models = {
        "Qwen/Qwen2.5-0.5B-Instruct",
        "Qwen/Qwen2.5-1.5B-Instruct",
        "HuggingFaceTB/SmolLM2-1.7B-Instruct",
    }
    if model_name not in allowed_models:
        raise SystemExit(f"model {model_name!r} is outside the confirmed D-08 candidates")
    quantization = config.get("quantization")
    if model_name != "Qwen/Qwen2.5-0.5B-Instruct" and quantization != "nf4":
        raise SystemExit("1.5B/1.7B local candidates require NF4 QLoRA")
    if config.get("full_finetune") or config.get("train_from_scratch"):
        raise SystemExit("full fine-tune / training from scratch is prohibited by D-17")

    train_path = Path(config["train_data"])
    if not train_path.is_absolute():
        train_path = REPO_ROOT / train_path
    validation_path = Path(config["validation_data"])
    if not validation_path.is_absolute():
        validation_path = REPO_ROOT / validation_path
    output_dir = Path(config["output_dir"])
    if not output_dir.is_absolute():
        output_dir = REPO_ROOT / output_dir
    output_dir.mkdir(parents=True, exist_ok=True)
    result_path = args.result
    if result_path is not None and not result_path.is_absolute():
        result_path = REPO_ROOT / result_path

    train_rows = _load_jsonl(train_path)
    validation_rows = _load_jsonl(validation_path)
    if any(row["split"] != "train" for row in train_rows):
        raise SystemExit("training file contains non-train split records")
    if any(row["split"] != "validation" for row in validation_rows):
        raise SystemExit("validation file contains non-validation records")
    train_groups = {row["group_id"] for row in train_rows if "group_id" in row}
    val_groups = {row["group_id"] for row in validation_rows if "group_id" in row}
    if train_groups & val_groups:
        raise SystemExit("group leakage detected between train and validation files")
    max_examples = int(config.get("max_train_examples", 0) or 0)
    if max_examples > 0:
        train_rows = train_rows[:max_examples]
    negative_repeat = int(config.get("negative_repeat", 1))
    if negative_repeat < 1 or negative_repeat > 10:
        raise SystemExit("negative_repeat must be in 1..10")
    if negative_repeat > 1:
        balanced_rows: list[dict[str, Any]] = []
        for row in train_rows:
            copies = negative_repeat if row.get("category") in {
                "ambiguous",
                "conflict",
                "unsupported",
            } else 1
            balanced_rows.extend(row for _ in range(copies))
        train_rows = balanced_rows

    import psutil
    import torch
    from peft import LoraConfig, get_peft_model
    from transformers import AutoModelForCausalLM, AutoTokenizer

    seed = int(config.get("seed", 0))
    random.seed(seed)
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)
        torch.backends.cudnn.deterministic = True
        torch.backends.cudnn.benchmark = False
    os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")

    if not torch.cuda.is_available():
        raise SystemExit("CUDA is not available in this interpreter; local GPU is required.")
    device = "cuda"
    torch.cuda.empty_cache()
    torch.cuda.reset_peak_memory_stats()

    use_4bit = quantization == "nf4"
    load_start = time.perf_counter()
    tokenizer = AutoTokenizer.from_pretrained(
        model_name,
        local_files_only=bool(config.get("local_files_only", True)),
    )
    if tokenizer.pad_token_id is None:
        tokenizer.pad_token_id = tokenizer.eos_token_id
    quantization_config = None
    if use_4bit:
        from transformers import BitsAndBytesConfig

        quantization_config = BitsAndBytesConfig(
            load_in_4bit=True,
            bnb_4bit_quant_type="nf4",
            bnb_4bit_compute_dtype=torch.float16,
            bnb_4bit_use_double_quant=True,
        )
    model = AutoModelForCausalLM.from_pretrained(
        model_name,
        torch_dtype=torch.float16,
        device_map=device,
        low_cpu_mem_usage=True,
        quantization_config=quantization_config,
        local_files_only=bool(config.get("local_files_only", True)),
    )
    if use_4bit:
        from peft import prepare_model_for_kbit_training

        model = prepare_model_for_kbit_training(model, use_gradient_checkpointing=True)
    lora_cfg = config["lora"]
    resume_adapter = config.get("resume_adapter")
    if resume_adapter:
        from peft import PeftModel

        resume_path = Path(str(resume_adapter))
        if not resume_path.is_absolute():
            resume_path = REPO_ROOT / resume_path
        if not resume_path.exists():
            raise SystemExit(f"resume adapter path does not exist: {resume_path}")
        model = PeftModel.from_pretrained(model, str(resume_path), is_trainable=True)
    else:
        lora = LoraConfig(
            task_type="CAUSAL_LM",
            r=int(lora_cfg["r"]),
            lora_alpha=int(lora_cfg["alpha"]),
            lora_dropout=float(lora_cfg.get("dropout", 0.05)),
            target_modules=list(lora_cfg["target_modules"]),
            bias="none",
        )
        model = get_peft_model(model, lora)
    model.config.use_cache = False
    if bool(config.get("gradient_checkpointing", True)) and not use_4bit:
        model.gradient_checkpointing_enable()
        model.enable_input_require_grads()
    if model_name == "Qwen/Qwen2.5-0.5B-Instruct" and not use_4bit:
        # Keep the small trainable adapter in float32 for stability (P0 finding).
        for parameter in model.parameters():
            if parameter.requires_grad and parameter.dtype != torch.float32:
                parameter.data = parameter.data.float()
    trainable = sum(
        parameter.numel() for parameter in model.parameters() if parameter.requires_grad
    )
    total = sum(parameter.numel() for parameter in model.parameters())
    load_seconds = time.perf_counter() - load_start

    seq_len = int(config.get("seq_len", 512))
    encoded = [_encode_example(tokenizer, row, seq_len) for row in train_rows]
    if any(not any(label != -100 for label in labels) for _, labels in encoded):
        raise SystemExit("an example has no supervised labels; increase seq_len")

    max_steps = int(config["max_steps"])
    grad_accum = int(config.get("grad_accum", 4))
    lr = float(config.get("lr", 2e-4))
    weight_decay = float(config.get("weight_decay", 0.01))
    warmup_steps = max(1, int(config.get("warmup_steps", max(1, int(0.05 * max_steps)))))
    save_steps = sorted(
        {int(step) for step in config.get("save_steps", []) if int(step) <= max_steps}
    )

    optimizer = torch.optim.AdamW(
        [parameter for parameter in model.parameters() if parameter.requires_grad],
        lr=lr,
        betas=(0.9, 0.999),
        weight_decay=weight_decay,
    )

    def lr_lambda(step: int) -> float:
        if step < warmup_steps:
            return step / warmup_steps
        progress = (step - warmup_steps) / max(1, max_steps - warmup_steps)
        return 0.5 * (1.0 + math.cos(math.pi * progress))

    schedule = torch.optim.lr_scheduler.LambdaLR(optimizer, lr_lambda)
    scaler = torch.cuda.amp.GradScaler(enabled=True)
    model.train()

    rng = random.Random(seed)
    order = list(range(len(encoded)))
    rng.shuffle(order)
    order_position = 0
    micro = 0
    tokens_seen = 0
    non_finite_steps = 0
    history: list[dict[str, object]] = []
    checkpoints: list[dict[str, object]] = []
    train_start = time.perf_counter()
    for optimizer_step in range(1, max_steps + 1):
        optimizer.zero_grad(set_to_none=True)
        accumulated_loss = 0.0
        step_tokens = 0
        for _ in range(grad_accum):
            if order_position >= len(order):
                rng.shuffle(order)
                order_position = 0
            row_index = order[order_position]
            order_position += 1
            micro += 1
            input_ids, labels = encoded[row_index]
            batch = _collate([(input_ids, labels)], tokenizer.pad_token_id)
            batch = {key: value.to(device) for key, value in batch.items()}
            with torch.autocast(device_type="cuda", dtype=torch.float16):
                output = model(**batch)
                loss = output.loss / grad_accum
            scaler.scale(loss).backward()
            accumulated_loss += float(loss.item())
            count = int(batch["attention_mask"].sum())
            step_tokens += count
            tokens_seen += count
        scaler.unscale_(optimizer)
        torch.nn.utils.clip_grad_norm_(
            [parameter for parameter in model.parameters() if parameter.requires_grad],
            1.0,
        )
        scaler.step(optimizer)
        scaler.update()
        schedule.step()
        if not math.isfinite(accumulated_loss):
            non_finite_steps += 1
        if (
            optimizer_step % 10 == 0
            or optimizer_step == 1
            or optimizer_step == max_steps
        ):
            elapsed = time.perf_counter() - train_start
            entry: dict[str, object] = {
                "step": optimizer_step,
                "loss": round(accumulated_loss, 4),
                "lr": round(schedule.get_last_lr()[0], 8),
                "elapsed_s": round(elapsed, 2),
                "steps_per_s": round(optimizer_step / elapsed, 4),
                "tokens_per_s": round(tokens_seen / elapsed, 2),
                "step_tokens": step_tokens,
            }
            history.append(entry)
            print(json.dumps(entry), flush=True)
        if optimizer_step in save_steps:
            checkpoint_dir = output_dir / "checkpoints" / f"step-{optimizer_step}"
            _save_adapter(model, checkpoint_dir)
            checkpoints.append(
                {
                    "step": optimizer_step,
                    "adapter_dir": str(checkpoint_dir.relative_to(REPO_ROOT)),
                    "elapsed_s": round(time.perf_counter() - train_start, 2),
                }
            )
            print(json.dumps({"checkpoint": checkpoints[-1]}), flush=True)

    train_seconds = time.perf_counter() - train_start
    peak_vram = torch.cuda.max_memory_allocated() / 1e9
    reserved_vram = torch.cuda.max_memory_reserved() / 1e9
    _save_adapter(model, output_dir)
    adapter_bytes = sum(
        path.stat().st_size for path in output_dir.rglob("*") if path.is_file()
    )

    dataset_manifest_path = Path(config["dataset_manifest"])
    if not dataset_manifest_path.is_absolute():
        dataset_manifest_path = REPO_ROOT / dataset_manifest_path
    dataset_manifest = json.loads(dataset_manifest_path.read_text(encoding="utf-8"))

    summary: dict[str, object] = {
        "run_id": config.get("run_id", "p6-qwen05b-lora-v1"),
        "model": model_name,
        "model_revision": config.get("model_revision"),
        "license": config.get("license"),
        "dataset_version": dataset_manifest["dataset_version"],
        "dataset_hash": dataset_manifest["dataset_hash"],
        "dataset_manifest": str(dataset_manifest_path.relative_to(REPO_ROOT)),
        "train_data": str(train_path.relative_to(REPO_ROOT)),
        "validation_data": str(validation_path.relative_to(REPO_ROOT)),
        "train_records_available": len(_load_jsonl(train_path)),
        "train_records_used": len(train_rows),
        "validation_records": len(validation_rows),
        "seed": seed,
        "device": device,
        "gpu": torch.cuda.get_device_name(0),
        "gpu_vram_gb": round(torch.cuda.get_device_properties(0).total_memory / 1e9, 3),
        "host_ram_gb": round(psutil.virtual_memory().total / 1e9, 3),
        "platform": platform.platform(),
        "python": platform.python_version(),
        "torch": torch.__version__,
        "transformers": __import__("transformers").__version__,
        "peft": __import__("peft").__version__,
        "dtype": "float16",
        "quantization": quantization,
        "adapter_dtype": "float32",
        "full_finetune": False,
        "train_from_scratch": False,
        "cloud_compute": False,
        "lora": dict(lora_cfg),
        "resume_adapter": config.get("resume_adapter"),
        "gradient_checkpointing": bool(config.get("gradient_checkpointing", True)),
        "grad_scaler": True,
        "max_steps": max_steps,
        "grad_accum": grad_accum,
        "effective_batch_examples": grad_accum,
        "seq_len": seq_len,
        "lr": lr,
        "weight_decay": weight_decay,
        "warmup_steps": warmup_steps,
        "max_train_examples": max_examples or None,
        "negative_repeat": negative_repeat,
        "train_rows_after_balancing": len(train_rows),
        "trainable_parameters": trainable,
        "total_parameters": total,
        "trainable_fraction": round(trainable / total, 6),
        "examples_seen": micro,
        "tokens_seen": tokens_seen,
        "train_seconds": round(train_seconds, 2),
        "steps_per_s": round(max_steps / train_seconds, 4),
        "tokens_per_s": round(tokens_seen / train_seconds, 2),
        "peak_vram_gb": round(peak_vram, 3),
        "reserved_vram_gb": round(reserved_vram, 3),
        "process_rss_gb": round(_rss_gb(), 3) if _rss_gb() is not None else None,
        "non_finite_steps": non_finite_steps,
        "non_finite_parameters": sum(
            int((~torch.isfinite(parameter)).sum())
            for parameter in model.parameters()
            if parameter.requires_grad
        ),
        "final_loss": history[-1]["loss"] if history else None,
        "load_seconds": round(load_seconds, 2),
        "adapter_dir": str(output_dir.relative_to(REPO_ROOT)),
        "adapter_bytes": adapter_bytes,
        "checkpoints": checkpoints,
        "history": history,
    }
    summary_path = output_dir / "training_result.json"
    summary_path.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    if result_path is not None:
        result_path.parent.mkdir(parents=True, exist_ok=True)
        result_path.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
