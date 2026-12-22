"""Reproducible LoRA/QLoRA training for the P6 DesignSpec extractor (T6.5).

Defaults preserve the local D-17 envelope (Qwen2.5-0.5B-Instruct, FP16 base,
FP32 LoRA adapter, batch 1). The optional synthetic-only Google Colab workflow
(`ml/training/colab_train.py`) may run LoRA/QLoRA candidates on cloud GPUs for
synthetic/curriculum data only; full fine-tuning, training from scratch, 7B
models and human-authored/human-reviewed/private data are never supported here.

Usage (local):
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

from weave_language.model_contract import build_model_prompt  # noqa: E402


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
    prompt_text = build_model_prompt(row["prompt"])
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


CLOUD_MODELS = {
    "Qwen/Qwen2.5-0.5B-Instruct",
    "Qwen/Qwen2.5-1.5B-Instruct",
    "Qwen/Qwen2.5-3B-Instruct",
}
ALLOWED_TRAINING_MODELS = CLOUD_MODELS | {"HuggingFaceTB/SmolLM2-1.7B-Instruct"}


def validate_training_config(config: dict[str, Any]) -> dict[str, Any]:
    """Policy validation shared by local and synthetic-only cloud training.

    Pure stdlib so tests and the Colab orchestrator can validate configs without
    importing torch/transformers.
    """
    model_name = str(config.get("model", ""))
    if model_name not in ALLOWED_TRAINING_MODELS:
        if "7B" in model_name.upper():
            raise SystemExit(
                f"model {model_name!r} is not approved; 7B requires a separate owner decision"
            )
        raise SystemExit(f"model {model_name!r} is outside the confirmed D-08 candidates")
    quantization = config.get("quantization")
    if model_name == "Qwen/Qwen2.5-0.5B-Instruct":
        if quantization not in (None, "none"):
            raise SystemExit("0.5B local candidate must use FP16 LoRA, not quantization")
    elif quantization != "nf4":
        raise SystemExit("1.5B/1.7B/3B candidates require NF4 QLoRA")
    if model_name == "Qwen/Qwen2.5-3B-Instruct" and not bool(
        config.get("cloud_compute", False)
    ):
        raise SystemExit("Qwen2.5-3B-Instruct requires cloud_compute=true (Colab workflow)")
    if config.get("full_finetune") or config.get("train_from_scratch"):
        raise SystemExit("full fine-tune / training from scratch is prohibited by D-17")
    precision = str(config.get("precision", config.get("dtype", "float16"))).lower()
    if precision not in {"auto", "float16", "fp16", "bfloat16", "bf16"}:
        raise SystemExit(f"unsupported precision {precision!r}")
    return {
        "model": model_name,
        "quantization": quantization,
        "precision": precision,
    }


def _select_validation_rows(
    rows: list[dict[str, Any]], limit: int, seed: int
) -> list[dict[str, Any]]:
    if limit <= 0 or limit >= len(rows):
        return list(rows)
    indices = list(range(len(rows)))
    random.Random(seed ^ 0x5A5A5A5A).shuffle(indices)
    selected = sorted(indices[:limit])
    return [rows[index] for index in selected]


def _validation_loss(
    model: Any,
    tokenizer: Any,
    encoded: list[tuple[list[int], list[int]]],
    *,
    device: str,
    compute_dtype: Any,
    batch_size: int,
) -> float:
    import torch

    if not encoded:
        raise ValueError("validation evaluation requires at least one example")
    model.eval()
    total_loss = 0.0
    total_supervised = 0
    with torch.inference_mode():
        for start in range(0, len(encoded), batch_size):
            batch_examples = encoded[start : start + batch_size]
            batch = _collate(batch_examples, tokenizer.pad_token_id)
            batch = {key: value.to(device) for key, value in batch.items()}
            with torch.autocast(device_type="cuda", dtype=compute_dtype):
                output = model(**batch)
                loss = output.loss
            supervised = int((batch["labels"] != -100).sum().item())
            total_loss += float(loss.item()) * supervised
            total_supervised += supervised
    model.train()
    if total_supervised <= 0:
        raise ValueError("validation examples have no supervised labels")
    return total_loss / total_supervised


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--max-steps", type=int, default=None)
    parser.add_argument("--output-dir", type=Path, default=None)
    parser.add_argument("--result", type=Path, default=None)
    parser.add_argument(
        "--resume-checkpoint",
        type=Path,
        default=None,
        help=(
            "checkpoint directory containing adapter weights and "
            "checkpoint_state.pt for exact continuation (cloud resume)"
        ),
    )
    args = parser.parse_args()

    config = json.loads(args.config.read_text(encoding="utf-8"))
    if args.max_steps is not None:
        config["max_steps"] = args.max_steps
    if args.output_dir is not None:
        config["output_dir"] = str(args.output_dir)
    policy = validate_training_config(config)
    model_name = policy["model"]
    quantization = policy["quantization"]
    precision = policy["precision"]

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

    def _bf16_supported() -> bool:
        try:
            major, _minor = torch.cuda.get_device_capability()
        except Exception:
            return False
        return major >= 8 and bool(torch.cuda.is_bf16_supported())

    if precision == "auto":
        compute_dtype = (
            torch.bfloat16 if _bf16_supported() else torch.float16
        )
    elif precision in ("bfloat16", "bf16"):
        if not _bf16_supported():
            raise SystemExit("bf16 precision requested but this GPU does not support bfloat16")
        compute_dtype = torch.bfloat16
    else:
        compute_dtype = torch.float16
    dtype_name = "bfloat16" if compute_dtype == torch.bfloat16 else "float16"
    use_scaler = compute_dtype == torch.float16
    use_4bit = quantization == "nf4"
    use_gradient_checkpointing = bool(config.get("gradient_checkpointing", True))
    local_files_only = bool(config.get("local_files_only", True))
    model_revision = str(config.get("model_revision") or "main")
    load_start = time.perf_counter()
    tokenizer = AutoTokenizer.from_pretrained(
        model_name,
        revision=model_revision,
        local_files_only=local_files_only,
    )
    if tokenizer.pad_token_id is None:
        tokenizer.pad_token_id = tokenizer.eos_token_id
    quantization_config = None
    if use_4bit:
        from transformers import BitsAndBytesConfig

        quantization_config = BitsAndBytesConfig(
            load_in_4bit=True,
            bnb_4bit_quant_type="nf4",
            bnb_4bit_compute_dtype=compute_dtype,
            bnb_4bit_use_double_quant=True,
        )
    model = AutoModelForCausalLM.from_pretrained(
        model_name,
        revision=model_revision,
        torch_dtype=compute_dtype,
        device_map=device,
        low_cpu_mem_usage=True,
        quantization_config=quantization_config,
        local_files_only=local_files_only,
    )
    if use_4bit:
        from peft import prepare_model_for_kbit_training

        model = prepare_model_for_kbit_training(
            model, use_gradient_checkpointing=use_gradient_checkpointing
        )
    lora_cfg = config["lora"]
    resume_adapter = config.get("resume_adapter")
    resume_checkpoint_path: Path | None = None
    if args.resume_checkpoint is not None:
        resume_checkpoint_path = args.resume_checkpoint.resolve()
        if not resume_checkpoint_path.is_dir():
            raise SystemExit(
                f"resume checkpoint directory does not exist: {resume_checkpoint_path}"
            )
        if not (resume_checkpoint_path / "checkpoint_state.pt").is_file():
            raise SystemExit(
                "resume checkpoint lacks checkpoint_state.pt: "
                f"{resume_checkpoint_path}"
            )
        if resume_adapter:
            raise SystemExit(
                "use either config resume_adapter or --resume-checkpoint, not both"
            )
    if resume_checkpoint_path is not None:
        from peft import PeftModel

        model = PeftModel.from_pretrained(
            model, str(resume_checkpoint_path), is_trainable=True
        )
    elif resume_adapter:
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
    if use_gradient_checkpointing and not use_4bit:
        model.gradient_checkpointing_enable()
        model.enable_input_require_grads()
    # Keep the small trainable adapter in float32 for stability (P0 finding),
    # including QLoRA adapters; only the frozen base stays fp16/NF4.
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

    train_batch_size = int(config.get("train_batch_size", 1))
    if train_batch_size < 1 or train_batch_size > 16:
        raise SystemExit("train_batch_size must be in 1..16")
    grad_accum = int(config.get("grad_accum", 4))
    if grad_accum < 1:
        raise SystemExit("grad_accum must be >= 1")
    effective_batch = train_batch_size * grad_accum
    max_steps_config = config.get("max_steps")
    max_epochs = int(config.get("max_epochs", 0) or 0)
    steps_per_epoch = max(1, math.ceil(len(train_rows) / effective_batch))
    if max_steps_config is None:
        if max_epochs <= 0:
            raise SystemExit("config must specify max_steps or max_epochs")
        max_steps = steps_per_epoch * max_epochs
    else:
        max_steps = int(max_steps_config)
        if max_steps <= 0:
            raise SystemExit("max_steps must be positive")
        if max_epochs > 0:
            max_steps = min(max_steps, steps_per_epoch * max_epochs)
    epochs_total = max_epochs if max_epochs > 0 else math.ceil(max_steps / steps_per_epoch)
    planned_examples = max_steps * effective_batch
    lr = float(config.get("lr", 2e-4))
    weight_decay = float(config.get("weight_decay", 0.01))
    warmup_steps = max(1, int(config.get("warmup_steps", max(1, int(0.05 * max_steps)))))
    save_steps = sorted(
        {
            int(step)
            for step in config.get("save_steps", [])
            if 0 < int(step) <= max_steps
        }
    )
    eval_steps = sorted(
        {
            int(step)
            for step in config.get("eval_steps", [])
            if 0 < int(step) <= max_steps
        }
    )
    eval_max_examples = int(config.get("eval_max_examples", 0) or 0)
    eval_batch_size = max(1, int(config.get("eval_batch_size", 1)))
    early_stopping_patience = int(config.get("early_stopping_patience", 0) or 0)
    early_stopping_min_delta = float(config.get("early_stopping_min_delta", 0.0))
    encoded_validation: list[tuple[list[int], list[int]]] = []
    if eval_steps:
        eval_rows = _select_validation_rows(validation_rows, eval_max_examples, seed)
        encoded_validation = [
            _encode_example(tokenizer, row, seq_len) for row in eval_rows
        ]

    trainable_params = [
        parameter for parameter in model.parameters() if parameter.requires_grad
    ]
    optimizer = torch.optim.AdamW(
        trainable_params,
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
    scaler = torch.cuda.amp.GradScaler(enabled=use_scaler)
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
    validation_history: list[dict[str, object]] = []
    best_val_loss: float | None = None
    best_step: int | None = None
    best_adapter_dir: str | None = None
    evals_without_improvement = 0
    stopped_early = False
    steps_completed = 0
    train_start = time.perf_counter()
    train_elapsed_offset = 0.0
    epoch_number = 1
    epoch_examples = 0
    epoch_tokens = 0
    epoch_started = train_start
    epochs_history: list[dict[str, object]] = []
    start_step = 0

    def _elapsed() -> float:
        return train_elapsed_offset + (time.perf_counter() - train_start)

    if resume_checkpoint_path is not None:
        checkpoint_state_path = resume_checkpoint_path / "checkpoint_state.pt"
        loaded_state = torch.load(
            checkpoint_state_path, map_location="cpu", weights_only=False
        )
        if not isinstance(loaded_state, dict):
            raise SystemExit("resume checkpoint state must be a dictionary")
        expected_state = {
            "max_steps": max_steps,
            "seed": seed,
            "seq_len": seq_len,
            "train_batch_size": train_batch_size,
            "grad_accum": grad_accum,
            "effective_batch": effective_batch,
        }
        for key, expected_value in expected_state.items():
            if loaded_state.get(key) != expected_value:
                raise SystemExit(
                    f"resume checkpoint mismatch for {key}: "
                    f"{loaded_state.get(key)!r} != {expected_value!r}"
                )
        optimizer.load_state_dict(loaded_state["optimizer"])
        for optimizer_state in optimizer.state.values():
            for key, value in optimizer_state.items():
                if torch.is_tensor(value):
                    optimizer_state[key] = value.to(device)
        schedule.load_state_dict(loaded_state["scheduler"])
        if use_scaler and loaded_state.get("scaler"):
            scaler.load_state_dict(loaded_state["scaler"])
        random.setstate(loaded_state["random_rng"])
        rng.setstate(loaded_state["python_rng"])
        if loaded_state.get("torch_rng") is not None:
            torch.set_rng_state(loaded_state["torch_rng"].cpu())
        if loaded_state.get("cuda_rng") and torch.cuda.is_available():
            torch.cuda.set_rng_state_all(
                [item.cpu() for item in loaded_state["cuda_rng"]]
            )
        order = [int(item) for item in loaded_state["order"]]
        if sorted(order) != list(range(len(encoded))):
            raise SystemExit("resume checkpoint data order does not match dataset")
        order_position = int(loaded_state["order_position"])
        micro = int(loaded_state["micro"])
        tokens_seen = int(loaded_state["tokens_seen"])
        non_finite_steps = int(loaded_state["non_finite_steps"])
        history = list(loaded_state["history"])
        checkpoints = list(loaded_state["checkpoints"])
        validation_history = list(loaded_state["validation_history"])
        best_val_loss = loaded_state["best_val_loss"]
        best_step = loaded_state["best_step"]
        best_adapter_dir = loaded_state["best_adapter_dir"]
        evals_without_improvement = int(loaded_state["evals_without_improvement"])
        stopped_early = bool(loaded_state["stopped_early"])
        steps_completed = int(loaded_state["steps_completed"])
        start_step = int(loaded_state["optimizer_step"])
        if start_step < 0 or start_step > max_steps:
            raise SystemExit(
                f"resume checkpoint step {start_step} is outside 0..{max_steps}"
            )
        train_elapsed_offset = float(loaded_state.get("train_elapsed_s", 0.0))
        epoch_number = int(loaded_state.get("epoch_number", 1))
        epoch_examples = int(loaded_state.get("epoch_examples", 0))
        epoch_tokens = int(loaded_state.get("epoch_tokens", 0))
        epochs_history = list(loaded_state.get("epochs_history", []))
        epoch_started = time.perf_counter()
        print(
            json.dumps(
                {
                    "resume_start": {
                        "from_step": start_step,
                        "steps_total": max_steps,
                        "checkpoint": str(resume_checkpoint_path),
                        "elapsed_before_s": round(train_elapsed_offset, 2),
                        "best_val_loss": (
                            round(float(best_val_loss), 6)
                            if best_val_loss is not None
                            else None
                        ),
                        "best_step": best_step,
                    }
                }
            ),
            flush=True,
        )

    def _checkpoint_state_payload(optimizer_step: int) -> dict[str, object]:
        return {
            "schema_version": 1,
            "optimizer_step": optimizer_step,
            "steps_completed": optimizer_step,
            "max_steps": max_steps,
            "seed": seed,
            "seq_len": seq_len,
            "train_batch_size": train_batch_size,
            "grad_accum": grad_accum,
            "effective_batch": effective_batch,
            "optimizer": optimizer.state_dict(),
            "scheduler": schedule.state_dict(),
            "scaler": scaler.state_dict(),
            "random_rng": random.getstate(),
            "python_rng": rng.getstate(),
            "torch_rng": torch.get_rng_state().cpu(),
            "cuda_rng": (
                [item.cpu() for item in torch.cuda.get_rng_state_all()]
                if torch.cuda.is_available()
                else []
            ),
            "order": list(order),
            "order_position": order_position,
            "micro": micro,
            "tokens_seen": tokens_seen,
            "non_finite_steps": non_finite_steps,
            "history": list(history),
            "checkpoints": list(checkpoints),
            "validation_history": list(validation_history),
            "best_val_loss": best_val_loss,
            "best_step": best_step,
            "best_adapter_dir": best_adapter_dir,
            "evals_without_improvement": evals_without_improvement,
            "stopped_early": stopped_early,
            "epoch_number": epoch_number,
            "epoch_examples": epoch_examples,
            "epoch_tokens": epoch_tokens,
            "epochs_history": list(epochs_history),
            "train_elapsed_s": _elapsed(),
        }

    def _epoch_start_payload(epoch: int) -> dict[str, object]:
        return {
            "epoch": epoch,
            "epochs_total": epochs_total,
            "examples_total": len(encoded),
            "steps_per_epoch": steps_per_epoch,
            "planned_steps": max_steps,
            "planned_examples": planned_examples,
            "train_batch_size": train_batch_size,
            "grad_accum": grad_accum,
            "effective_batch_examples": effective_batch,
            "elapsed_s": round(_elapsed(), 2),
        }

    print(
        json.dumps({"epoch_start": _epoch_start_payload(epoch_number)}),
        flush=True,
    )
    for optimizer_step in range(start_step + 1, max_steps + 1):
        optimizer.zero_grad(set_to_none=True)
        accumulated_loss = 0.0
        step_tokens = 0
        for _ in range(grad_accum):
            batch_examples: list[tuple[list[int], list[int]]] = []
            for _ in range(train_batch_size):
                if order_position >= len(order):
                    if epoch_examples > 0:
                        epoch_record = {
                            "epoch": epoch_number,
                            "examples": epoch_examples,
                            "examples_total": len(encoded),
                            "tokens": epoch_tokens,
                            "elapsed_s": round(
                                time.perf_counter() - epoch_started, 2
                            ),
                            "elapsed_train_s": round(_elapsed(), 2),
                            "completed": True,
                        }
                        epochs_history.append(epoch_record)
                        print(
                            json.dumps({"epoch_complete": epoch_record}),
                            flush=True,
                        )
                    rng.shuffle(order)
                    order_position = 0
                    epoch_number += 1
                    epoch_examples = 0
                    epoch_tokens = 0
                    epoch_started = time.perf_counter()
                    print(
                        json.dumps(
                            {"epoch_start": _epoch_start_payload(epoch_number)}
                        ),
                        flush=True,
                    )
                row_index = order[order_position]
                order_position += 1
                epoch_examples += 1
                batch_examples.append(encoded[row_index])
            micro += len(batch_examples)
            batch = _collate(batch_examples, tokenizer.pad_token_id)
            batch = {key: value.to(device) for key, value in batch.items()}
            with torch.autocast(device_type="cuda", dtype=compute_dtype):
                output = model(**batch)
                loss = output.loss / grad_accum
            scaler.scale(loss).backward()
            accumulated_loss += float(loss.item())
            count = int(batch["attention_mask"].sum())
            step_tokens += count
            tokens_seen += count
            epoch_tokens += count
        scaler.unscale_(optimizer)
        torch.nn.utils.clip_grad_norm_(trainable_params, 1.0)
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
            elapsed = _elapsed()
            remaining_steps = max(0, max_steps - optimizer_step)
            entry: dict[str, object] = {
                "step": optimizer_step,
                "steps_total": max_steps,
                "run_progress": round(optimizer_step / max_steps, 4),
                "epoch": epoch_number,
                "epoch_examples": epoch_examples,
                "epoch_examples_total": len(encoded),
                "epoch_progress": round(
                    min(1.0, epoch_examples / max(1, len(encoded))), 4
                ),
                "examples_seen": micro,
                "planned_examples": planned_examples,
                "loss": round(accumulated_loss, 4),
                "lr": round(schedule.get_last_lr()[0], 8),
                "elapsed_s": round(elapsed, 2),
                "eta_s": round((elapsed / optimizer_step) * remaining_steps, 1),
                "steps_per_s": round(optimizer_step / elapsed, 4),
                "tokens_per_s": round(tokens_seen / elapsed, 2),
                "step_tokens": step_tokens,
            }
            history.append(entry)
            print(json.dumps(entry), flush=True)
        steps_completed = optimizer_step
        if optimizer_step in save_steps:
            checkpoint_dir = output_dir / "checkpoints" / f"step-{optimizer_step}"
            _save_adapter(model, checkpoint_dir)
            elapsed_now = _elapsed()
            state_path = checkpoint_dir / "checkpoint_state.pt"
            checkpoints.append(
                {
                    "step": optimizer_step,
                    "adapter_dir": str(checkpoint_dir.relative_to(REPO_ROOT)),
                    "state_file": str(state_path.relative_to(REPO_ROOT)),
                    "elapsed_s": round(elapsed_now, 2),
                }
            )
            torch.save(
                _checkpoint_state_payload(optimizer_step),
                state_path,
            )
            print(json.dumps({"checkpoint": checkpoints[-1]}), flush=True)
        if optimizer_step in eval_steps:
            val_loss = _validation_loss(
                model,
                tokenizer,
                encoded_validation,
                device=device,
                compute_dtype=compute_dtype,
                batch_size=eval_batch_size,
            )
            validation_history.append(
                {
                    "step": optimizer_step,
                    "val_loss": round(val_loss, 6),
                    "elapsed_s": round(_elapsed(), 2),
                }
            )
            print(json.dumps({"validation": validation_history[-1]}), flush=True)
            improved = best_val_loss is None or (
                val_loss < best_val_loss - early_stopping_min_delta
            )
            if improved:
                best_val_loss = val_loss
                best_step = optimizer_step
                evals_without_improvement = 0
                best_dir = output_dir / "best"
                _save_adapter(model, best_dir)
                best_adapter_dir = str(best_dir.relative_to(REPO_ROOT))
                print(
                    json.dumps(
                        {
                            "best_checkpoint": {
                                "step": best_step,
                                "val_loss": round(best_val_loss, 6),
                                "adapter_dir": best_adapter_dir,
                            }
                        }
                    ),
                    flush=True,
                )
            else:
                evals_without_improvement += 1
            if (
                early_stopping_patience > 0
                and evals_without_improvement >= early_stopping_patience
                and optimizer_step < max_steps
            ):
                stopped_early = True
                print(
                    json.dumps(
                        {
                            "early_stop": {
                                "step": optimizer_step,
                                "patience": early_stopping_patience,
                                "best_step": best_step,
                            }
                        }
                    ),
                    flush=True,
                )
                break

    train_seconds = _elapsed()
    session_train_seconds = time.perf_counter() - train_start
    if (
        best_adapter_dir is not None
        and not (REPO_ROOT / best_adapter_dir).is_dir()
    ):
        print(
            json.dumps(
                {
                    "resume_warning": (
                        "best adapter directory from resumed state is missing; "
                        "falling back to final adapter"
                    )
                }
            ),
            flush=True,
        )
        best_adapter_dir = None
        best_step = None
        best_val_loss = None
    train_complete = {
        "steps_completed": steps_completed,
        "steps_total": max_steps,
        "run_progress": round(steps_completed / max_steps, 4),
        "epoch": epoch_number,
        "epochs_total": epochs_total,
        "epoch_examples": epoch_examples,
        "epoch_examples_total": len(encoded),
        "epoch_progress": round(
            min(1.0, epoch_examples / max(1, len(encoded))), 4
        ),
        "examples_seen": micro,
        "planned_examples": planned_examples,
        "tokens_seen": tokens_seen,
        "elapsed_s": round(train_seconds, 2),
        "steps_per_s": round(max(1, steps_completed) / train_seconds, 4),
        "tokens_per_s": round(tokens_seen / train_seconds, 2),
        "best_val_loss": (
            round(best_val_loss, 6) if best_val_loss is not None else None
        ),
        "best_step": best_step,
        "stopped_early": stopped_early,
    }
    print(json.dumps({"train_complete": train_complete}), flush=True)
    peak_vram = torch.cuda.max_memory_allocated() / 1e9
    reserved_vram = torch.cuda.max_memory_reserved() / 1e9
    _save_adapter(model, output_dir)
    adapter_dir_rel = str(output_dir.relative_to(REPO_ROOT))
    selected_adapter = "best" if best_adapter_dir else "final"
    selected_adapter_dir = best_adapter_dir or adapter_dir_rel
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
        "dtype": dtype_name,
        "requested_precision": precision,
        "quantization": quantization,
        "adapter_dtype": "float32",
        "full_finetune": False,
        "train_from_scratch": False,
        "cloud_compute": bool(config.get("cloud_compute", False)),
        "lora": dict(lora_cfg),
        "resume_adapter": config.get("resume_adapter"),
        "resume_checkpoint": (
            str(resume_checkpoint_path)
            if resume_checkpoint_path is not None
            else None
        ),
        "resumed_from_step": start_step,
        "gradient_checkpointing": use_gradient_checkpointing,
        "grad_scaler": use_scaler,
        "max_steps": max_steps,
        "steps_completed": steps_completed,
        "max_epochs": max_epochs or None,
        "steps_per_epoch": steps_per_epoch,
        "stopped_early": stopped_early,
        "early_stopping_patience": early_stopping_patience,
        "eval_steps": eval_steps,
        "validation_eval_examples": len(encoded_validation),
        "validation_history": validation_history,
        "best_val_loss": round(best_val_loss, 6) if best_val_loss is not None else None,
        "best_step": best_step,
        "best_adapter_dir": best_adapter_dir,
        "selected_adapter": selected_adapter,
        "selected_adapter_dir": selected_adapter_dir,
        "train_batch_size": train_batch_size,
        "grad_accum": grad_accum,
        "effective_batch_examples": effective_batch,
        "epochs_total": epochs_total,
        "epochs": epochs_history,
        "epoch_progress": round(
            min(1.0, epoch_examples / max(1, len(encoded))), 4
        ),
        "run_progress": round(steps_completed / max_steps, 4),
        "planned_examples": planned_examples,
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
        "session_train_seconds": round(session_train_seconds, 2),
        "steps_per_s": round(max(1, steps_completed) / train_seconds, 4),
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
        "adapter_dir": adapter_dir_rel,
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
