"""Synthetic-only Google Colab training orchestrator for WEAVE P6.

This host-side tool builds a deterministic, hash-verified bundle for a
synthetic/curriculum LoRA or QLoRA training run, enforces a hard data-safety
guard (no human-authored, human-reviewed, held-out or private data), and drives
the official `google-colab-cli` lifecycle:

    colab new -s NAME --gpu GPU
    colab install -s NAME <pinned packages>
    colab exec -s NAME -f remote_prepare.py
    colab upload -s NAME BUNDLE /content/.../bundle.tar.gz
    colab exec -s NAME -f remote_bootstrap.py
    colab download -s NAME .../artifacts.tar.gz ...
    colab download -s NAME .../remote_summary.json ...
    colab download -s NAME .../run.log ...
    colab log -s NAME -o colab-session.md
    colab stop -s NAME          (always in finally unless --keep-session)

`--dry-run` performs full config/dataset/safety validation and deterministic
bundle construction without needing the `colab` CLI or network, and works on
Windows. Real execution is supported on Linux, macOS and WSL2; native Windows
also works when an explicit Colab CLI executable (`--colab-bin`) and
`--allow-unsupported-platform` are passed (the upstream CLI lists Linux/macOS
as its supported platforms).

Usage:
    python ml/training/colab_train.py \
      --config ml/training/configs/p6-creative-qwen05b-lora-smoke-v1.json \
      --dry-run

    python ml/training/colab_train.py \
      --config ml/training/configs/p6-creative-qwen05b-lora-smoke-v1.json
"""

from __future__ import annotations

import argparse
import contextlib
import gzip
import hashlib
import io
import json
import os
import platform
import re
import shlex
import shutil
import subprocess
import sys
import tarfile
import threading
import time
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
PROMPT_TEMPLATE_VERSION = "p6-designspec-extract-1.5"
BUNDLE_FORMAT_VERSION = "1.0"
BUNDLE_MANIFEST_NAME = "bundle_manifest.json"
DEFAULT_REQUIREMENTS_FILE = "ml/training/colab/requirements-colab.txt"
BOOTSTRAP_TEMPLATE = "ml/training/colab/remote_bootstrap_template.py"
REMOTE_TRAIN_SCRIPT = "ml/training/colab/remote_train.py"
DEFAULT_REMOTE_ROOT = "/content/weave_colab"
REMOTE_RECOVERY_POLL_SECONDS = 30.0
REMOTE_RECOVERY_TIMEOUT_SECONDS = 48 * 60 * 60
RESUME_UPLOAD_CHUNK_BYTES = 16 * 1024 * 1024
UPLOAD_RETRY_ATTEMPTS = 5
UPLOAD_RETRY_BASE_SECONDS = 10.0

ALLOWED_CLOUD_MODELS = (
    "Qwen/Qwen2.5-0.5B-Instruct",
    "Qwen/Qwen2.5-1.5B-Instruct",
    "Qwen/Qwen2.5-3B-Instruct",
)
ALLOWED_GPUS = ("T4", "L4", "A100", "G4", "H100")
ALLOWED_PRECISIONS = ("auto", "float16", "fp16", "bfloat16", "bf16")
RUN_ID_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,80}$")
FORBIDDEN_NAME_PATTERN = re.compile(
    r"(human|held[-_ ]?out|private|confidential)", re.IGNORECASE
)
HUMAN_FLAG_KEYS = {"human_authored", "human_reviewed"}

BUNDLED_PACKAGE_DIRS = (
    "packages/domain/src",
    "packages/dsl/src",
    "packages/compiler/src",
    "packages/language/src",
)
BUNDLED_REPO_FILES = (
    "ml/training/train_lora.py",
    "ml/training/colab_train.py",
    REMOTE_TRAIN_SCRIPT,
    "ml/training/colab/remote_bootstrap_template.py",
    "ml/evaluation/evaluate.py",
    "ml/inference/local_hf_adapter.py",
    DEFAULT_REQUIREMENTS_FILE,
)


class ColabTrainingError(Exception):
    """Base error for orchestrator failures."""


class ConfigValidationError(ColabTrainingError):
    """Raised when a cloud training config is invalid or inconsistent."""


class DataSafetyError(ColabTrainingError):
    """Raised when a dataset violates the synthetic-only upload policy."""


@dataclass(frozen=True)
class BundleResult:
    bundle_path: Path
    bundle_manifest_path: Path
    bundle_sha256: str
    bundle_bytes: int
    bundle_manifest: dict[str, Any]
    config: dict[str, Any]
    normalized: dict[str, Any]
    safety: dict[str, Any]
    dataset_info: dict[str, Any]


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _canonical_sha256_text(text: str) -> str:
    payload = json.dumps(
        {"text": text},
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    return _sha256_bytes(payload)


def _forbidden_name_token(value: object) -> str | None:
    match = FORBIDDEN_NAME_PATTERN.search(str(value))
    return match.group(0) if match else None


def _reject_forbidden_name(value: object, description: str) -> None:
    token = _forbidden_name_token(value)
    if token is not None:
        raise DataSafetyError(
            f"refusing {description} {value!r}: contains forbidden token "
            f"{token!r}; human-authored/human-reviewed/held-out/private data "
            "must never be uploaded"
        )


def _resolve_repo_path(
    repo_root: Path, value: object, field: str
) -> tuple[str, Path]:
    if not isinstance(value, str) or not value.strip():
        raise ConfigValidationError(f"{field} must be a non-empty relative path")
    raw = Path(value)
    root = repo_root.resolve()
    if raw.is_absolute():
        resolved = raw.resolve()
        try:
            rel = resolved.relative_to(root)
        except ValueError as error:
            raise ConfigValidationError(
                f"{field} must be inside the repository root: {value!r}"
            ) from error
    else:
        if any(part == ".." for part in raw.parts):
            raise ConfigValidationError(f"{field} must not contain '..': {value!r}")
        resolved = (root / raw).resolve()
        try:
            rel = resolved.relative_to(root)
        except ValueError as error:
            raise ConfigValidationError(
                f"{field} must be inside the repository root: {value!r}"
            ) from error
    rel_posix = rel.as_posix()
    if rel_posix in ("", "."):
        raise ConfigValidationError(f"{field} must name a file path")
    return rel_posix, resolved


def _require_bool(config: dict[str, Any], key: str, *, default: bool) -> bool:
    value = config.get(key, default)
    if not isinstance(value, bool):
        raise ConfigValidationError(f"{key} must be a boolean")
    return value


def _require_int(
    config: dict[str, Any],
    key: str,
    *,
    default: int | None = None,
    minimum: int | None = None,
) -> int:
    value = config.get(key, default)
    if value is None:
        raise ConfigValidationError(f"{key} is required")
    if isinstance(value, bool) or not isinstance(value, int):
        raise ConfigValidationError(f"{key} must be an integer")
    if minimum is not None and value < minimum:
        raise ConfigValidationError(f"{key} must be >= {minimum}")
    return value


def load_config(path: Path) -> dict[str, Any]:
    try:
        config = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as error:
        raise ConfigValidationError(f"config not found: {path}") from error
    except json.JSONDecodeError as error:
        raise ConfigValidationError(f"config {path}: invalid JSON: {error}") from error
    if not isinstance(config, dict):
        raise ConfigValidationError(f"config {path} must be a JSON object")
    return config


def load_requirements(repo_root: Path, rel_path: str) -> list[str]:
    path = repo_root / rel_path
    if not path.is_file():
        raise ConfigValidationError(f"requirements file not found: {rel_path}")
    packages: list[str] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if "==" not in stripped:
            raise ConfigValidationError(
                f"requirements entry must be pinned with '==': {stripped!r}"
            )
        packages.append(stripped)
    if not packages:
        raise ConfigValidationError(f"requirements file is empty: {rel_path}")
    return packages


def shared_recipe(config: dict[str, Any]) -> dict[str, Any]:
    """Return the model-size-independent recipe used for candidate comparability."""
    lora = config.get("lora")
    if not isinstance(lora, dict):
        raise ConfigValidationError("lora must be an object")
    evaluation = config.get("evaluation")
    if not isinstance(evaluation, dict):
        evaluation = {}
    target_modules = lora.get("target_modules")
    if not isinstance(target_modules, list):
        raise ConfigValidationError("lora.target_modules must be a list")
    return {
        "lora": {
            "r": lora.get("r"),
            "alpha": lora.get("alpha"),
            "dropout": lora.get("dropout"),
            "target_modules": list(target_modules),
        },
        "lr": config.get("lr", 2e-4),
        "weight_decay": config.get("weight_decay", 0.01),
        "warmup_steps": config.get("warmup_steps"),
        "max_steps": config.get("max_steps"),
        "max_epochs": config.get("max_epochs"),
        "effective_batch_examples": int(config.get("train_batch_size", 1))
        * int(config.get("grad_accum", 4)),
        "seq_len": config.get("seq_len", 512),
        "seed": config.get("seed", 0),
        "negative_repeat": config.get("negative_repeat", 1),
        "max_train_examples": config.get("max_train_examples"),
        "eval_steps": list(config.get("eval_steps", [])),
        "eval_max_examples": config.get("eval_max_examples", 0),
        "eval_batch_size": config.get("eval_batch_size", 1),
        "early_stopping_patience": config.get("early_stopping_patience", 0),
        "early_stopping_min_delta": config.get("early_stopping_min_delta", 0.0),
        "evaluation": {
            "run_validation": evaluation.get("run_validation", False),
            "run_independent_eval": evaluation.get("run_independent_eval", False),
            "validation_limit": evaluation.get("validation_limit", 0),
            "independent_eval_limit": evaluation.get("independent_eval_limit", 0),
            "max_new_tokens": evaluation.get("max_new_tokens", 192),
            "timeout_seconds": evaluation.get("timeout_seconds", 180.0),
            "dtype": evaluation.get("dtype", "auto"),
        },
    }


def validate_cloud_config(
    config: dict[str, Any],
    repo_root: Path = REPO_ROOT,
    *,
    allow_nonstandard_eval_path: bool = False,
) -> dict[str, Any]:
    """Validate a synthetic-only cloud config without requiring dataset files."""
    repo_root = repo_root.resolve()
    run_id = config.get("run_id")
    if not isinstance(run_id, str) or not RUN_ID_PATTERN.match(run_id):
        raise ConfigValidationError(
            "run_id must match [A-Za-z0-9][A-Za-z0-9._-]{0,80}"
        )
    _reject_forbidden_name(run_id, "run_id")

    model = config.get("model")
    if model not in ALLOWED_CLOUD_MODELS:
        if isinstance(model, str) and "7B" in model.upper():
            raise ConfigValidationError(
                f"model {model!r} is not allowed; 7B training requires a separate "
                "owner decision"
            )
        raise ConfigValidationError(
            f"model {model!r} is not an allowed Qwen2.5-Instruct cloud candidate "
            f"({', '.join(ALLOWED_CLOUD_MODELS)}); do not mix model families"
        )
    quantization = config.get("quantization")
    if model == "Qwen/Qwen2.5-0.5B-Instruct":
        if quantization not in (None, "none"):
            raise ConfigValidationError(
                "Qwen2.5-0.5B-Instruct must use FP16 LoRA (quantization=null)"
            )
    elif quantization != "nf4":
        raise ConfigValidationError(
            f"{model} must use 4-bit NF4 QLoRA (quantization='nf4')"
        )
    if config.get("full_finetune") or config.get("train_from_scratch"):
        raise ConfigValidationError(
            "full fine-tune and training from scratch are prohibited by D-17"
        )
    if config.get("cloud_compute") is not True:
        raise ConfigValidationError(
            "cloud_compute must be true for Colab orchestrator runs "
            "(old local-only configs stay local)"
        )
    if config.get("local_files_only", False) is not False:
        raise ConfigValidationError(
            "local_files_only must be false in cloud configs so the base model "
            "can be downloaded on the fresh Colab VM"
        )
    if config.get("resume_adapter"):
        raise ConfigValidationError(
            "resume_adapter is not supported by the cloud orchestrator; start "
            "from the base model (use checkpoints for preemption recovery)"
        )
    precision = str(
        config.get("precision", config.get("dtype", "float16"))
    ).lower()
    if precision not in ALLOWED_PRECISIONS:
        raise ConfigValidationError(
            f"precision must be one of {ALLOWED_PRECISIONS}, got {precision!r}"
        )

    seed = _require_int(config, "seed")
    if seed < 0:
        raise ConfigValidationError("seed must be >= 0")
    max_steps_value = config.get("max_steps")
    max_epochs_value = config.get("max_epochs")
    if max_steps_value is None and max_epochs_value is None:
        raise ConfigValidationError("config must specify max_steps and/or max_epochs")
    max_steps = (
        _require_int(config, "max_steps", minimum=1)
        if max_steps_value is not None
        else None
    )
    max_epochs = (
        _require_int(config, "max_epochs", minimum=1)
        if max_epochs_value is not None
        else None
    )
    grad_accum = _require_int(config, "grad_accum", default=4, minimum=1)
    train_batch_size = _require_int(config, "train_batch_size", default=1, minimum=1)
    if train_batch_size > 16:
        raise ConfigValidationError("train_batch_size must be <= 16")
    seq_len = _require_int(config, "seq_len", default=512, minimum=64)
    if seq_len > 8192:
        raise ConfigValidationError("seq_len must be <= 8192")
    lr = config.get("lr", 2e-4)
    if isinstance(lr, bool) or not isinstance(lr, (int, float)) or lr <= 0:
        raise ConfigValidationError("lr must be a positive number")
    weight_decay = config.get("weight_decay", 0.01)
    if (
        isinstance(weight_decay, bool)
        or not isinstance(weight_decay, (int, float))
        or weight_decay < 0
    ):
        raise ConfigValidationError("weight_decay must be a non-negative number")
    if config.get("warmup_steps") is not None:
        _require_int(config, "warmup_steps", minimum=0)
    negative_repeat = _require_int(config, "negative_repeat", default=1, minimum=1)
    if negative_repeat > 10:
        raise ConfigValidationError("negative_repeat must be in 1..10")
    gradient_checkpointing = _require_bool(
        config, "gradient_checkpointing", default=True
    )
    save_steps = config.get("save_steps", [])
    if not isinstance(save_steps, list) or any(
        isinstance(step, bool) or not isinstance(step, int) or step <= 0
        for step in save_steps
    ):
        raise ConfigValidationError("save_steps must be a list of positive integers")
    eval_steps = config.get("eval_steps", [])
    if not isinstance(eval_steps, list) or any(
        isinstance(step, bool) or not isinstance(step, int) or step <= 0
        for step in eval_steps
    ):
        raise ConfigValidationError("eval_steps must be a list of positive integers")
    _require_int(config, "eval_max_examples", default=0, minimum=0)
    _require_int(config, "eval_batch_size", default=1, minimum=1)
    _require_int(config, "early_stopping_patience", default=0, minimum=0)
    early_stopping_min_delta = config.get("early_stopping_min_delta", 0.0)
    if (
        isinstance(early_stopping_min_delta, bool)
        or not isinstance(early_stopping_min_delta, (int, float))
        or early_stopping_min_delta < 0
    ):
        raise ConfigValidationError(
            "early_stopping_min_delta must be a non-negative number"
        )
    max_train_examples = config.get("max_train_examples", 0)
    if (
        isinstance(max_train_examples, bool)
        or not isinstance(max_train_examples, int)
        or max_train_examples < 0
    ):
        raise ConfigValidationError("max_train_examples must be an integer >= 0")

    lora = config.get("lora")
    if not isinstance(lora, dict):
        raise ConfigValidationError("lora must be an object")
    r = _require_int(lora, "r", minimum=1)
    alpha = _require_int(lora, "alpha", minimum=1)
    dropout = lora.get("dropout", 0.05)
    if (
        isinstance(dropout, bool)
        or not isinstance(dropout, (int, float))
        or dropout < 0
        or dropout > 1
    ):
        raise ConfigValidationError("lora.dropout must be between 0 and 1")
    target_modules = lora.get("target_modules")
    if (
        not isinstance(target_modules, list)
        or not target_modules
        or any(not isinstance(item, str) or not item for item in target_modules)
    ):
        raise ConfigValidationError("lora.target_modules must be a non-empty string list")

    template_version = config.get("prompt_template_version")
    if template_version is not None and template_version != PROMPT_TEMPLATE_VERSION:
        raise ConfigValidationError(
            f"prompt_template_version must be {PROMPT_TEMPLATE_VERSION!r}, got "
            f"{template_version!r}"
        )
    configured_version = config.get("dataset_version")
    if configured_version is not None:
        if not isinstance(configured_version, str) or not configured_version:
            raise ConfigValidationError("dataset_version must be a non-empty string")
        _reject_forbidden_name(configured_version, "dataset_version")

    train_rel, train_path = _resolve_repo_path(repo_root, config.get("train_data"), "train_data")
    validation_rel, validation_path = _resolve_repo_path(
        repo_root, config.get("validation_data"), "validation_data"
    )
    manifest_rel, manifest_path = _resolve_repo_path(
        repo_root, config.get("dataset_manifest"), "dataset_manifest"
    )
    for field, rel in (
        ("train_data", train_rel),
        ("validation_data", validation_rel),
        ("dataset_manifest", manifest_rel),
    ):
        _reject_forbidden_name(rel, field)
    if not train_rel.startswith("datasets/raw/"):
        raise ConfigValidationError(
            f"train_data must live under datasets/raw/ (got {train_rel!r})"
        )
    if not validation_rel.startswith("datasets/raw/"):
        raise ConfigValidationError(
            f"validation_data must live under datasets/raw/ (got {validation_rel!r})"
        )
    if not manifest_rel.startswith("ml/data_generation/manifests/"):
        raise ConfigValidationError(
            "dataset_manifest must live under ml/data_generation/manifests/ "
            f"(got {manifest_rel!r})"
        )
    if train_rel == validation_rel:
        raise ConfigValidationError("train_data and validation_data must differ")

    output_rel, output_path = _resolve_repo_path(
        repo_root, config.get("output_dir"), "output_dir"
    )
    _reject_forbidden_name(output_rel, "output_dir")
    if not output_rel.startswith("ml/out/") or output_rel == "ml/out":
        raise ConfigValidationError(
            f"output_dir must live under ml/out/ (got {output_rel!r})"
        )
    result_default = f"ml/training/results/{run_id}.json"
    result_rel, result_path = _resolve_repo_path(
        repo_root, config.get("result_path", result_default), "result_path"
    )
    _reject_forbidden_name(result_rel, "result_path")
    if not result_rel.startswith("ml/training/results/"):
        raise ConfigValidationError(
            f"result_path must live under ml/training/results/ (got {result_rel!r})"
        )

    evaluation_cfg = config.get("evaluation") or {}
    if not isinstance(evaluation_cfg, dict):
        raise ConfigValidationError("evaluation must be an object")
    for bool_key in ("run_validation", "run_independent_eval"):
        if bool_key in evaluation_cfg and not isinstance(
            evaluation_cfg[bool_key], bool
        ):
            raise ConfigValidationError(f"evaluation.{bool_key} must be a boolean")
    run_validation = bool(evaluation_cfg.get("run_validation", False))
    run_independent_eval = bool(evaluation_cfg.get("run_independent_eval", False))
    validation_limit = evaluation_cfg.get("validation_limit", 0)
    independent_eval_limit = evaluation_cfg.get("independent_eval_limit", 0)
    for name, value in (
        ("validation_limit", validation_limit),
        ("independent_eval_limit", independent_eval_limit),
    ):
        if isinstance(value, bool) or not isinstance(value, int) or value < 0:
            raise ConfigValidationError(f"evaluation.{name} must be an integer >= 0")
    max_new_tokens = evaluation_cfg.get("max_new_tokens", 192)
    if (
        isinstance(max_new_tokens, bool)
        or not isinstance(max_new_tokens, int)
        or max_new_tokens < 1
        or max_new_tokens > 2048
    ):
        raise ConfigValidationError("evaluation.max_new_tokens must be in 1..2048")
    if "load_in_4bit" in evaluation_cfg and not isinstance(
        evaluation_cfg["load_in_4bit"], bool
    ):
        raise ConfigValidationError("evaluation.load_in_4bit must be a boolean")
    eval_load_in_4bit = bool(evaluation_cfg.get("load_in_4bit", False))
    timeout_seconds = evaluation_cfg.get("timeout_seconds", 180.0)
    if (
        isinstance(timeout_seconds, bool)
        or not isinstance(timeout_seconds, (int, float))
        or not 1.0 <= float(timeout_seconds) <= 900.0
    ):
        raise ConfigValidationError(
            "evaluation.timeout_seconds must be between 1 and 900"
        )
    if eval_load_in_4bit and model == "Qwen/Qwen2.5-0.5B-Instruct":
        raise ConfigValidationError(
            "evaluation.load_in_4bit must be false for Qwen2.5-0.5B-Instruct"
        )
    eval_dtype = str(evaluation_cfg.get("dtype", "auto")).lower()
    if eval_dtype not in ALLOWED_PRECISIONS:
        raise ConfigValidationError(
            f"evaluation.dtype must be one of {ALLOWED_PRECISIONS}, got {eval_dtype!r}"
        )
    eval_dataset_rel: str | None = None
    eval_manifest_rel: str | None = None
    eval_dataset_value = evaluation_cfg.get("dataset")
    eval_manifest_value = evaluation_cfg.get("dataset_manifest")
    if eval_dataset_value is not None or run_independent_eval:
        if not eval_dataset_value or not eval_manifest_value:
            raise ConfigValidationError(
                "evaluation.dataset and evaluation.dataset_manifest are required "
                "when running independent evaluation"
            )
        eval_dataset_rel, _ = _resolve_repo_path(
            repo_root, eval_dataset_value, "evaluation.dataset"
        )
        eval_manifest_rel, _ = _resolve_repo_path(
            repo_root, eval_manifest_value, "evaluation.dataset_manifest"
        )
        _reject_forbidden_name(eval_dataset_rel, "evaluation.dataset")
        _reject_forbidden_name(eval_manifest_rel, "evaluation.dataset_manifest")
        if not eval_dataset_rel.startswith("datasets/raw/") and not (
            allow_nonstandard_eval_path
        ):
            raise ConfigValidationError(
                "evaluation.dataset must live under datasets/raw/ unless "
                "--allow-nonstandard-eval-path is given explicitly for "
                f"synthetic independent eval data (got {eval_dataset_rel!r})"
            )
        if not eval_manifest_rel.startswith("ml/data_generation/manifests/"):
            raise ConfigValidationError(
                "evaluation.dataset_manifest must live under "
                f"ml/data_generation/manifests/ (got {eval_manifest_rel!r})"
            )

    colab_cfg = config.get("colab") or {}
    if not isinstance(colab_cfg, dict):
        raise ConfigValidationError("colab must be an object")
    gpu = str(colab_cfg.get("gpu", "T4")).upper()
    if gpu not in ALLOWED_GPUS:
        raise ConfigValidationError(
            f"colab.gpu must be one of {ALLOWED_GPUS}, got {gpu!r}"
        )
    high_mem = bool(colab_cfg.get("high_mem", False))
    keep_session = bool(colab_cfg.get("keep_session", False))
    install_requirements = bool(colab_cfg.get("install_requirements", True))
    requirements_rel, _ = _resolve_repo_path(
        repo_root,
        colab_cfg.get("requirements_file", DEFAULT_REQUIREMENTS_FILE),
        "colab.requirements_file",
    )
    _reject_forbidden_name(requirements_rel, "colab.requirements_file")
    remote_root = str(colab_cfg.get("remote_root", DEFAULT_REMOTE_ROOT)).rstrip("/")
    if (
        not remote_root.startswith("/content/")
        or ".." in Path(remote_root).parts
        or "\\" in remote_root
    ):
        raise ConfigValidationError(
            "colab.remote_root must be an absolute path under /content/"
        )
    _reject_forbidden_name(remote_root, "colab.remote_root")

    model_size = model.split("/")[-1].split("-")[1]
    return {
        "run_id": run_id,
        "model": model,
        "model_size": model_size,
        "quantization": quantization,
        "precision": precision,
        "seed": seed,
        "max_steps": max_steps,
        "max_epochs": max_epochs,
        "train_batch_size": train_batch_size,
        "grad_accum": grad_accum,
        "seq_len": seq_len,
        "gradient_checkpointing": gradient_checkpointing,
        "lora": {
            "r": r,
            "alpha": alpha,
            "dropout": float(dropout),
            "target_modules": list(target_modules),
        },
        "train_data": train_rel,
        "train_data_path": train_path,
        "validation_data": validation_rel,
        "validation_data_path": validation_path,
        "dataset_manifest": manifest_rel,
        "dataset_manifest_path": manifest_path,
        "dataset_version_expected": configured_version,
        "prompt_template_version": PROMPT_TEMPLATE_VERSION,
        "output_dir": output_rel,
        "output_dir_path": output_path,
        "result_path": result_rel,
        "result_path_absolute": result_path,
        "require_result_path": config.get("result_path") is not None,
        "evaluation": {
            "run_validation": run_validation,
            "run_independent_eval": run_independent_eval,
            "validation_limit": validation_limit,
            "independent_eval_limit": independent_eval_limit,
            "max_new_tokens": max_new_tokens,
            "timeout_seconds": float(timeout_seconds),
            "load_in_4bit": eval_load_in_4bit,
            "dtype": eval_dtype,
            "dataset": eval_dataset_rel,
            "dataset_manifest": eval_manifest_rel,
        },
        "colab": {
            "gpu": gpu,
            "high_mem": high_mem,
            "keep_session": keep_session,
            "install_requirements": install_requirements,
            "requirements_file": requirements_rel,
            "remote_root": remote_root,
        },
        "allow_nonstandard_eval_path": allow_nonstandard_eval_path,
    }


def _is_truthy_flag(value: object) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return value != 0
    if isinstance(value, str):
        return value.strip().lower() not in {"", "0", "false", "no", "none", "null"}
    return bool(value)


def _scan_for_human_flags(value: object) -> str | None:
    stack: list[tuple[str, object]] = [("row", value)]
    while stack:
        path, current = stack.pop()
        if isinstance(current, dict):
            for key, item in current.items():
                key_text = str(key)
                normalized = key_text.strip().lower().replace("-", "_").replace(" ", "_")
                if normalized in HUMAN_FLAG_KEYS and _is_truthy_flag(item):
                    return f"{path}.{key_text}={item!r}"
                if isinstance(item, (dict, list)):
                    stack.append((f"{path}.{key_text}", item))
        elif isinstance(current, list):
            for index, item in enumerate(current):
                if isinstance(item, (dict, list)):
                    stack.append((f"{path}[{index}]", item))
    return None


def _assert_synthetic_row(
    row: dict[str, Any], rel_path: str, line_number: int
) -> None:
    record_id = row.get("record_id", f"line-{line_number}")
    flag = _scan_for_human_flags(row)
    if flag is not None:
        raise DataSafetyError(
            f"{rel_path}:{line_number} record {record_id!r} has human-data flag "
            f"{flag}; human-authored/human-reviewed data is never allowed on Colab"
        )
    provenance = row.get("provenance")
    if not isinstance(provenance, dict):
        raise DataSafetyError(
            f"{rel_path}:{line_number} record {record_id!r} lacks provenance; "
            "only synthetic/curriculum records with explicit provenance are allowed"
        )
    source = str(row.get("source", "")).strip().lower()
    synthetic_marker = provenance.get("synthetic") is True or source in {
        "synthetic",
        "curriculum",
    }
    if not synthetic_marker:
        raise DataSafetyError(
            f"{rel_path}:{line_number} record {record_id!r} is not marked as "
            "synthetic/curriculum provenance; refusing upload"
        )
    for key in ("human_authored", "human_reviewed"):
        if (
            key in provenance
            and not isinstance(provenance[key], bool)
            and _is_truthy_flag(provenance[key])
        ):
            raise DataSafetyError(
                f"{rel_path}:{line_number} record {record_id!r} has "
                f"provenance.{key}={provenance[key]!r}"
            )
    for forbidden_field in ("source",):
        token = _forbidden_name_token(row.get(forbidden_field, ""))
        if token is not None:
            raise DataSafetyError(
                f"{rel_path}:{line_number} record {record_id!r} {forbidden_field} "
                f"contains forbidden token {token!r}"
            )


def _load_jsonl_checked(
    path: Path, rel_path: str
) -> tuple[list[dict[str, Any]], bytes, str]:
    if not path.is_file():
        raise ConfigValidationError(f"dataset file not found: {rel_path}")
    data = path.read_bytes()
    if not data:
        raise DataSafetyError(f"{rel_path} is empty")
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError as error:
        raise ConfigValidationError(f"{rel_path} is not valid UTF-8: {error}") from error
    rows: list[dict[str, Any]] = []
    for line_number, line in enumerate(text.splitlines(), 1):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError as error:
            raise ConfigValidationError(
                f"{rel_path}:{line_number}: invalid JSON: {error}"
            ) from error
        if not isinstance(row, dict):
            raise ConfigValidationError(f"{rel_path}:{line_number}: row must be an object")
        _assert_synthetic_row(row, rel_path, line_number)
        rows.append(row)
    if not rows:
        raise DataSafetyError(f"{rel_path} has no records")
    return rows, data, text


def _verify_dataset_manifest(
    manifest: dict[str, Any],
    *,
    manifest_rel: str,
    expected_version: str | None,
) -> None:
    manifest_type = manifest.get("manifest_type")
    if manifest_type != "p6_dataset_manifest":
        raise DataSafetyError(
            f"{manifest_rel}: expected manifest_type p6_dataset_manifest, "
            f"got {manifest_type!r}"
        )
    version = manifest.get("dataset_version")
    if not isinstance(version, str) or not version:
        raise DataSafetyError(f"{manifest_rel}: missing dataset_version")
    _reject_forbidden_name(version, "manifest dataset_version")
    _reject_forbidden_name(manifest_rel, "dataset manifest path")
    if expected_version is not None and version != expected_version:
        raise ConfigValidationError(
            f"config dataset_version {expected_version!r} does not match manifest "
            f"dataset_version {version!r}"
        )
    template_version = manifest.get("prompt_template_version")
    if template_version != PROMPT_TEMPLATE_VERSION:
        raise ConfigValidationError(
            f"{manifest_rel}: prompt_template_version must be "
            f"{PROMPT_TEMPLATE_VERSION!r}, got {template_version!r}"
        )
    dataset_hash = manifest.get("dataset_hash")
    if not isinstance(dataset_hash, str) or len(dataset_hash) != 64:
        raise DataSafetyError(f"{manifest_rel}: invalid or missing dataset_hash")
    counts = manifest.get("counts")
    if not isinstance(counts, dict):
        raise DataSafetyError(f"{manifest_rel}: missing counts")
    for key in ("total", "train", "validation"):
        value = counts.get(key)
        if isinstance(value, bool) or not isinstance(value, int) or value < 0:
            raise DataSafetyError(f"{manifest_rel}: counts.{key} must be a non-negative int")
    if counts["total"] != counts["train"] + counts["validation"]:
        raise DataSafetyError(
            f"{manifest_rel}: counts.total must equal counts.train + counts.validation"
        )
    leakage = manifest.get("leakage_check")
    if not isinstance(leakage, dict) or leakage.get("passed") is not True:
        raise DataSafetyError(f"{manifest_rel}: leakage_check.passed must be true")
    if leakage.get("shared_groups"):
        raise DataSafetyError(f"{manifest_rel}: leakage_check.shared_groups must be empty")
    if not isinstance(manifest.get("file_hashes"), dict):
        raise DataSafetyError(f"{manifest_rel}: missing file_hashes")
    if not isinstance(manifest.get("split_hashes"), dict):
        raise DataSafetyError(f"{manifest_rel}: missing split_hashes")


def _expected_manifest_count(manifest: dict[str, Any], key: str) -> int:
    counts = manifest.get("counts", {})
    if key == "train.jsonl":
        return int(counts["train"])
    if key == "validation.jsonl":
        return int(counts["validation"])
    if key == "all.jsonl":
        return int(counts["total"])
    if key == "train-stream.jsonl":
        stream = manifest.get("training_stream")
        if not isinstance(stream, dict) or not isinstance(stream.get("records"), int):
            raise DataSafetyError(
                "manifest training_stream.records is required for train-stream.jsonl"
            )
        return int(stream["records"])
    raise DataSafetyError(
        f"selected dataset file {key!r} is not covered by the manifest count "
        "contract (expected train.jsonl, validation.jsonl, all.jsonl or "
        "train-stream.jsonl)"
    )


def _verify_selected_file(
    *,
    role: str,
    path: Path,
    rel_path: str,
    manifest: dict[str, Any],
    manifest_rel: str,
    expected_split: str | None,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    rows, data, text = _load_jsonl_checked(path, rel_path)
    key = Path(rel_path).name
    file_hashes = manifest.get("file_hashes")
    if not isinstance(file_hashes, dict) or key not in file_hashes:
        raise DataSafetyError(
            f"{manifest_rel}: selected file {rel_path!r} (key {key!r}) is not "
            "covered by manifest file_hashes; refusing unverified upload"
        )
    canonical_sha = _canonical_sha256_text(text)
    raw_sha = _sha256_bytes(data)
    expected_hash = file_hashes[key]
    if expected_hash not in {canonical_sha, raw_sha}:
        raise DataSafetyError(
            f"{rel_path}: content hash mismatch against manifest file_hashes[{key!r}] "
            f"(expected {expected_hash}, got canonical {canonical_sha} / raw {raw_sha}); "
            "file was modified"
        )
    expected_count = _expected_manifest_count(manifest, key)
    if len(rows) != expected_count:
        raise DataSafetyError(
            f"{rel_path}: record count {len(rows)} does not match manifest count "
            f"{expected_count} for {key!r}"
        )
    dataset_version = manifest["dataset_version"]
    for index, row in enumerate(rows, 1):
        for required in ("record_id", "prompt", "split"):
            if required not in row:
                raise DataSafetyError(f"{rel_path}:{index}: missing {required!r}")
        if "dataset_version" not in row or row["dataset_version"] != dataset_version:
            raise DataSafetyError(
                f"{rel_path}:{index}: dataset_version does not match manifest "
                f"{dataset_version!r}"
            )
        if expected_split is not None and row["split"] != expected_split:
            raise DataSafetyError(
                f"{rel_path}:{index}: expected split {expected_split!r}, "
                f"got {row['split']!r}"
            )
        if role in {"train", "validation"} and "model_target" not in row:
            raise DataSafetyError(f"{rel_path}:{index}: missing 'model_target'")
        if role == "independent_eval" and any(
            key_name not in row
            for key_name in ("expected_design_spec", "prompt", "record_id", "split")
        ):
            raise DataSafetyError(
                f"{rel_path}:{index}: independent eval row is missing evaluation fields"
            )
        provenance = row.get("provenance")
        if isinstance(provenance, dict):
            row_template = provenance.get("prompt_template_version")
            if row_template is not None and row_template != PROMPT_TEMPLATE_VERSION:
                raise DataSafetyError(
                    f"{rel_path}:{index}: prompt_template_version "
                    f"{row_template!r} does not match {PROMPT_TEMPLATE_VERSION!r}"
                )
    info = {
        "role": role,
        "path": rel_path,
        "sha256": raw_sha,
        "canonical_sha256": canonical_sha,
        "bytes": len(data),
        "records": len(rows),
        "manifest_file_key": key,
    }
    return rows, info


def _verify_independent_eval_manifest(
    manifest: dict[str, Any],
    *,
    manifest_rel: str,
    data_file_rel: str,
) -> str:
    manifest_type = manifest.get("manifest_type")
    if manifest_type not in {
        "p6_independent_eval_manifest",
        "p6_independent_creative_diagnostic_manifest",
    }:
        raise DataSafetyError(
            f"{manifest_rel}: expected manifest_type p6_independent_eval_manifest, "
            f"got {manifest_type!r}"
        )
    version = manifest.get("dataset_version")
    if not isinstance(version, str) or not version:
        raise DataSafetyError(f"{manifest_rel}: missing dataset_version")
    _reject_forbidden_name(version, "evaluation manifest dataset_version")
    _reject_forbidden_name(manifest_rel, "evaluation manifest path")
    _reject_forbidden_name(data_file_rel, "evaluation data path")
    template_version = manifest.get("prompt_template_version")
    if template_version != PROMPT_TEMPLATE_VERSION:
        raise ConfigValidationError(
            f"{manifest_rel}: prompt_template_version must be "
            f"{PROMPT_TEMPLATE_VERSION!r}, got {template_version!r}"
        )
    counts = manifest.get("counts")
    if not isinstance(counts, dict) or not isinstance(counts.get("total"), int):
        raise DataSafetyError(f"{manifest_rel}: missing counts.total")
    return version


def verify_dataset_safety(
    config: dict[str, Any],
    repo_root: Path = REPO_ROOT,
    *,
    allow_nonstandard_eval_path: bool = False,
    normalized: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Validate selected datasets and manifests, enforcing synthetic-only data."""
    repo_root = repo_root.resolve()
    normalized = normalized or validate_cloud_config(
        config,
        repo_root,
        allow_nonstandard_eval_path=allow_nonstandard_eval_path,
    )
    manifest_path = Path(normalized["dataset_manifest_path"])
    manifest_rel = normalized["dataset_manifest"]
    if not manifest_path.is_file():
        raise ConfigValidationError(f"dataset manifest not found: {manifest_rel}")
    manifest_bytes = manifest_path.read_bytes()
    try:
        manifest = json.loads(manifest_bytes.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise DataSafetyError(f"{manifest_rel}: invalid manifest JSON: {error}") from error
    if not isinstance(manifest, dict):
        raise DataSafetyError(f"{manifest_rel}: manifest must be an object")
    _verify_dataset_manifest(
        manifest,
        manifest_rel=manifest_rel,
        expected_version=normalized.get("dataset_version_expected"),
    )
    dataset_version = manifest["dataset_version"]
    file_infos: dict[str, dict[str, Any]] = {}
    train_rows, train_info = _verify_selected_file(
        role="train",
        path=Path(normalized["train_data_path"]),
        rel_path=normalized["train_data"],
        manifest=manifest,
        manifest_rel=manifest_rel,
        expected_split="train",
    )
    validation_rows, validation_info = _verify_selected_file(
        role="validation",
        path=Path(normalized["validation_data_path"]),
        rel_path=normalized["validation_data"],
        manifest=manifest,
        manifest_rel=manifest_rel,
        expected_split="validation",
    )
    file_infos[train_info["path"]] = train_info
    file_infos[validation_info["path"]] = validation_info
    train_groups = {
        str(row["group_id"]) for row in train_rows if row.get("group_id")
    }
    validation_groups = {
        str(row["group_id"])
        for row in validation_rows
        if row.get("group_id")
    }
    leaked = sorted(train_groups & validation_groups)
    if leaked:
        raise DataSafetyError(
            "group leakage detected between train and validation files: "
            f"{leaked[:5]}"
        )
    eval_info: dict[str, Any] | None = None
    evaluation = normalized["evaluation"]
    if evaluation.get("dataset"):
        eval_rel = evaluation["dataset"]
        eval_manifest_rel = evaluation["dataset_manifest"]
        eval_path = repo_root / eval_rel
        eval_manifest_path = repo_root / eval_manifest_rel
        if not eval_path.is_file():
            raise ConfigValidationError(f"evaluation dataset not found: {eval_rel}")
        if not eval_manifest_path.is_file():
            raise ConfigValidationError(
                f"evaluation dataset manifest not found: {eval_manifest_rel}"
            )
        eval_manifest_bytes = eval_manifest_path.read_bytes()
        try:
            eval_manifest = json.loads(eval_manifest_bytes.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as error:
            raise DataSafetyError(
                f"{eval_manifest_rel}: invalid manifest JSON: {error}"
            ) from error
        if not isinstance(eval_manifest, dict):
            raise DataSafetyError(f"{eval_manifest_rel}: manifest must be an object")
        eval_version = _verify_independent_eval_manifest(
            eval_manifest,
            manifest_rel=eval_manifest_rel,
            data_file_rel=eval_rel,
        )
        eval_rows, eval_data, eval_text = _load_jsonl_checked(eval_path, eval_rel)
        raw_sha = _sha256_bytes(eval_data)
        canonical_sha = _canonical_sha256_text(eval_text)
        expected_sha256 = eval_manifest.get("file_sha256")
        expected_file_hash = eval_manifest.get("file_hash")
        if expected_sha256 is None and expected_file_hash is None:
            raise DataSafetyError(
                f"{eval_rel}: {eval_manifest_rel} has neither file_sha256 nor file_hash"
            )
        if expected_sha256 is not None and expected_sha256 != raw_sha:
            raise DataSafetyError(
                f"{eval_rel}: file_sha256 mismatch against {eval_manifest_rel} "
                f"(expected {expected_sha256}, got {raw_sha})"
            )
        if expected_file_hash is not None and expected_file_hash != canonical_sha:
            raise DataSafetyError(
                f"{eval_rel}: file_hash mismatch against {eval_manifest_rel} "
                f"(expected {expected_file_hash}, got {canonical_sha})"
            )
        if len(eval_rows) != int(eval_manifest["counts"]["total"]):
            raise DataSafetyError(
                f"{eval_rel}: record count {len(eval_rows)} does not match "
                f"evaluation manifest counts.total {eval_manifest['counts']['total']}"
            )
        for index, row in enumerate(eval_rows, 1):
            for required in ("record_id", "prompt", "split", "expected_design_spec"):
                if required not in row:
                    raise DataSafetyError(f"{eval_rel}:{index}: missing {required!r}")
            if row.get("dataset_version") != eval_version:
                raise DataSafetyError(
                    f"{eval_rel}:{index}: dataset_version does not match "
                    f"{eval_version!r}"
                )
        eval_info = {
            "role": "independent_eval",
            "path": eval_rel,
            "manifest_path": eval_manifest_rel,
            "manifest_sha256": _sha256_bytes(eval_manifest_bytes),
            "manifest_dataset_version": eval_version,
            "sha256": raw_sha,
            "canonical_sha256": canonical_sha,
            "bytes": len(eval_data),
            "records": len(eval_rows),
        }
        file_infos[eval_rel] = {
            "role": "independent_eval",
            "path": eval_rel,
            "sha256": raw_sha,
            "canonical_sha256": canonical_sha,
            "bytes": len(eval_data),
            "records": len(eval_rows),
            "manifest_file_key": eval_rel,
        }
    safety = {
        "synthetic_only": True,
        "human_authored_records": 0,
        "human_reviewed_records": 0,
        "record_counts": {
            "train": len(train_rows),
            "validation": len(validation_rows),
            "independent_eval": eval_info["records"] if eval_info else 0,
        },
        "group_leakage": False,
        "checks": [
            "no human_authored/human_reviewed true flags in any selected record",
            "all selected records carry synthetic/curriculum provenance",
            "no forbidden human/held-out/private tokens in dataset/manifest paths/versions",
            "manifest file content hashes and record counts verified",
            "manifest leakage_check passed and train/validation groups disjoint",
        ],
    }
    return {
        "dataset": {
            "version": dataset_version,
            "hash": manifest["dataset_hash"],
            "manifest_path": manifest_rel,
            "manifest_sha256": _sha256_bytes(manifest_bytes),
            "train_data": normalized["train_data"],
            "validation_data": normalized["validation_data"],
        },
        "files": file_infos,
        "independent_eval": eval_info,
        "manifest": manifest,
        "safety": safety,
    }


def _collect_bundle_files(
    repo_root: Path,
    config_path: Path,
    config: dict[str, Any],
    normalized: dict[str, Any],
    dataset_info: dict[str, Any],
    *,
    allow_nonstandard_eval_path: bool,
) -> tuple[dict[str, bytes], str]:
    root = repo_root.resolve()
    if config_path.resolve().is_relative_to(root):
        config_rel = config_path.resolve().relative_to(root).as_posix()
    else:
        raise ConfigValidationError(
            f"config path must be inside repository root: {config_path}"
        )
    _reject_forbidden_name(config_rel, "config path")
    files: dict[str, bytes] = {}

    def add_bytes(rel: str, data: bytes) -> None:
        if rel in files and files[rel] != data:
            raise ConfigValidationError(f"bundle file path collision: {rel}")
        files[rel] = data

    def add_source(rel: str, source: Path) -> None:
        if not source.is_file():
            raise ConfigValidationError(f"required bundle source file not found: {source}")
        add_bytes(rel, source.read_bytes())

    add_source(config_rel, config_path.resolve())
    add_source(normalized["train_data"], Path(normalized["train_data_path"]))
    add_source(normalized["validation_data"], Path(normalized["validation_data_path"]))
    add_source(
        normalized["dataset_manifest"], Path(normalized["dataset_manifest_path"])
    )
    eval_info = dataset_info.get("independent_eval")
    if eval_info:
        add_source(eval_info["path"], root / eval_info["path"])
        add_source(eval_info["manifest_path"], root / eval_info["manifest_path"])
    for rel in BUNDLED_REPO_FILES:
        add_source(rel, root / rel)
    requirements_rel = normalized["colab"]["requirements_file"]
    add_source(requirements_rel, root / requirements_rel)
    for package_dir in BUNDLED_PACKAGE_DIRS:
        package_root = root / package_dir
        if not package_root.is_dir():
            raise ConfigValidationError(f"required package directory missing: {package_dir}")
        for path in sorted(package_root.rglob("*")):
            if not path.is_file():
                continue
            if "__pycache__" in path.parts or path.suffix in {".pyc", ".pyo"}:
                continue
            rel = path.relative_to(root).as_posix()
            add_source(rel, path)
    return files, config_rel


def _write_deterministic_tar_gz(files: dict[str, bytes], target: Path) -> str:
    target.parent.mkdir(parents=True, exist_ok=True)
    buffer = io.BytesIO()
    with gzip.GzipFile(
        filename="", mode="wb", fileobj=buffer, compresslevel=9, mtime=0
    ) as gz, tarfile.open(fileobj=gz, mode="w", format=tarfile.GNU_FORMAT) as tar:
        for name in sorted(files):
            data = files[name]
            info = tarfile.TarInfo(name=name)
            info.size = len(data)
            info.mtime = 0
            info.mode = 0o644
            info.uid = 0
            info.gid = 0
            info.uname = ""
            info.gname = ""
            info.type = tarfile.REGTYPE
            tar.addfile(info, io.BytesIO(data))
    archive_bytes = buffer.getvalue()
    target.write_bytes(archive_bytes)
    return _sha256_bytes(archive_bytes)


def _canonical_json_bytes(value: object) -> bytes:
    return (
        json.dumps(value, indent=2, sort_keys=True, ensure_ascii=True) + "\n"
    ).encode("utf-8")


def build_bundle(
    repo_root: Path,
    config_path: Path,
    work_dir: Path,
    *,
    allow_nonstandard_eval_path: bool = False,
) -> BundleResult:
    repo_root = repo_root.resolve()
    work_dir = work_dir.resolve()
    config_path = config_path.resolve()
    if not config_path.is_file():
        raise ConfigValidationError(f"config not found: {config_path}")
    if config_path.resolve().is_relative_to(repo_root):
        config_rel = config_path.resolve().relative_to(repo_root).as_posix()
    else:
        raise ConfigValidationError(
            f"config path must be inside repository root: {config_path}"
        )
    _reject_forbidden_name(config_rel, "config path")
    config = load_config(config_path)
    normalized = validate_cloud_config(
        config,
        repo_root,
        allow_nonstandard_eval_path=allow_nonstandard_eval_path,
    )
    dataset_info = verify_dataset_safety(
        config,
        repo_root,
        allow_nonstandard_eval_path=allow_nonstandard_eval_path,
        normalized=normalized,
    )
    files, config_rel = _collect_bundle_files(
        repo_root,
        config_path,
        config,
        normalized,
        dataset_info,
        allow_nonstandard_eval_path=allow_nonstandard_eval_path,
    )
    inner_manifest_files = {
        rel: {
            "sha256": _sha256_bytes(data),
            "bytes": len(data),
        }
        for rel, data in sorted(files.items())
    }
    evaluation = normalized["evaluation"]
    inner_manifest = {
        "bundle_format_version": BUNDLE_FORMAT_VERSION,
        "run_id": normalized["run_id"],
        "config_path": config_rel,
        "model": normalized["model"],
        "prompt_template_version": PROMPT_TEMPLATE_VERSION,
        "dataset_version": dataset_info["dataset"]["version"],
        "dataset_hash": dataset_info["dataset"]["hash"],
        "dataset_manifest_path": normalized["dataset_manifest"],
        "train_data": normalized["train_data"],
        "validation_data": normalized["validation_data"],
        "allow_nonstandard_eval_path": bool(allow_nonstandard_eval_path),
        "evaluation": {
            "run_validation": evaluation["run_validation"],
            "run_independent_eval": evaluation["run_independent_eval"],
            "validation_limit": evaluation["validation_limit"],
            "independent_eval_limit": evaluation["independent_eval_limit"],
            "max_new_tokens": evaluation["max_new_tokens"],
            "load_in_4bit": evaluation["load_in_4bit"],
            "dtype": evaluation["dtype"],
            "dataset": evaluation["dataset"],
            "dataset_manifest": evaluation["dataset_manifest"],
        },
        "safety": dataset_info["safety"],
        "files": inner_manifest_files,
    }
    inner_manifest_bytes = _canonical_json_bytes(inner_manifest)
    files[BUNDLE_MANIFEST_NAME] = inner_manifest_bytes
    work_dir.mkdir(parents=True, exist_ok=True)
    bundle_path = work_dir / "bundle.tar.gz"
    archive_sha = _write_deterministic_tar_gz(files, bundle_path)
    bundle_bytes = bundle_path.stat().st_size
    (work_dir / "bundle.tar.gz.sha256").write_text(
        f"{archive_sha}  bundle.tar.gz\n", encoding="utf-8", newline="\n"
    )
    outer_manifest = {
        "bundle_manifest_type": "weave_colab_bundle_manifest",
        "manifest_version": "1.0",
        "bundle_format_version": BUNDLE_FORMAT_VERSION,
        "run_id": normalized["run_id"],
        "model": normalized["model"],
        "prompt_template_version": PROMPT_TEMPLATE_VERSION,
        "config": {"path": config_rel, "sha256": _sha256_bytes(files[config_rel])},
        "dataset": {
            "version": dataset_info["dataset"]["version"],
            "hash": dataset_info["dataset"]["hash"],
            "manifest_path": dataset_info["dataset"]["manifest_path"],
            "manifest_sha256": dataset_info["dataset"]["manifest_sha256"],
            "files": dataset_info["files"],
        },
        "evaluation": inner_manifest["evaluation"],
        "safety": dataset_info["safety"],
        "archive": {
            "filename": "bundle.tar.gz",
            "sha256": archive_sha,
            "bytes": bundle_bytes,
        },
        "files": {
            rel: {"sha256": _sha256_bytes(data), "bytes": len(data)}
            for rel, data in sorted(files.items())
        },
    }
    manifest_path = work_dir / BUNDLE_MANIFEST_NAME
    outer_bytes = _canonical_json_bytes(outer_manifest)
    manifest_path.write_bytes(outer_bytes)
    return BundleResult(
        bundle_path=bundle_path,
        bundle_manifest_path=manifest_path,
        bundle_sha256=archive_sha,
        bundle_bytes=bundle_bytes,
        bundle_manifest=outer_manifest,
        config=config,
        normalized=normalized,
        safety=dataset_info["safety"],
        dataset_info=dataset_info,
    )


def make_session_name(run_id: str, bundle_sha256: str) -> str:
    cleaned = re.sub(r"[^a-z0-9-]+", "-", run_id.lower()).strip("-")
    if not cleaned:
        cleaned = "run"
    suffix = f"-{bundle_sha256[:8]}"
    max_prefix = 63 - len("weave-") - len(suffix)
    prefix = cleaned[:max_prefix].rstrip("-")
    return f"weave-{prefix}{suffix}"


def write_bootstrap_script(
    repo_root: Path,
    work_dir: Path,
    *,
    run_id: str,
    bundle_sha256: str,
    remote_work_dir: str,
    remote_bundle_path: str,
    skip_eval: bool = False,
    resume_archive_path: str | None = None,
    resume_archive_sha256: str | None = None,
    resume_extract_dir: str | None = None,
    resume_checkpoint_path: str | None = None,
) -> Path:
    template_path = repo_root / BOOTSTRAP_TEMPLATE
    if not template_path.is_file():
        raise ConfigValidationError(f"bootstrap template not found: {BOOTSTRAP_TEMPLATE}")
    template = template_path.read_text(encoding="utf-8")
    if "__RUN_SPEC_JSON__" not in template:
        raise ConfigValidationError("bootstrap template placeholder is missing")
    spec = {
        "run_id": run_id,
        "bundle_sha256": bundle_sha256,
        "remote_work_dir": remote_work_dir,
        "remote_bundle_path": remote_bundle_path,
        "skip_eval": bool(skip_eval),
        "resume_archive_path": resume_archive_path,
        "resume_archive_sha256": resume_archive_sha256,
        "resume_extract_dir": resume_extract_dir,
        "resume_checkpoint_path": resume_checkpoint_path,
    }
    rendered = template.replace(
        "__RUN_SPEC_JSON__", json.dumps(spec, indent=2, sort_keys=True)
    )
    work_dir.mkdir(parents=True, exist_ok=True)
    bootstrap_path = work_dir / "remote_bootstrap.py"
    bootstrap_path.write_text(rendered, encoding="utf-8", newline="\n")
    return bootstrap_path


def _add_tar_file(tar: tarfile.TarFile, source: Path, arcname: str) -> None:
    info = tarfile.TarInfo(arcname)
    info.size = source.stat().st_size
    info.mtime = 0
    info.mode = 0o644
    info.uid = 0
    info.gid = 0
    info.uname = ""
    info.gname = ""
    info.type = tarfile.REGTYPE
    with source.open("rb") as handle:
        tar.addfile(info, handle)


def write_resume_archive(
    checkpoint_dir: Path,
    best_dir: Path | None,
    archive_path: Path,
) -> dict[str, Any]:
    """Package a synced checkpoint (plus best adapter) for remote resume."""
    checkpoint_dir = checkpoint_dir.resolve()
    if not re.fullmatch(r"step-\d+", checkpoint_dir.name):
        raise ConfigValidationError(
            f"resume checkpoint directory must be named step-<N>: {checkpoint_dir}"
        )
    required_files = (
        "adapter_config.json",
        "adapter_model.safetensors",
        "checkpoint_state.pt",
    )
    for filename in required_files:
        if not (checkpoint_dir / filename).is_file():
            raise ConfigValidationError(
                f"resume checkpoint lacks {filename}: {checkpoint_dir}"
            )
    files: list[str] = []
    entries: list[tuple[Path, str]] = []
    for path in sorted(checkpoint_dir.rglob("*")):
        if not path.is_file() or path.is_symlink():
            continue
        rel = path.relative_to(checkpoint_dir).as_posix()
        arcname = f"checkpoints/{checkpoint_dir.name}/{rel}"
        entries.append((path, arcname))
        files.append(arcname)
    if best_dir is not None:
        best_dir = best_dir.resolve()
        if best_dir.is_dir():
            if not (best_dir / "adapter_config.json").is_file():
                raise ConfigValidationError(
                    f"resume best adapter lacks adapter_config.json: {best_dir}"
                )
            if not (
                (best_dir / "adapter_model.safetensors").is_file()
                or (best_dir / "adapter_model.bin").is_file()
            ):
                raise ConfigValidationError(
                    f"resume best adapter lacks adapter weights: {best_dir}"
                )
            for path in sorted(best_dir.rglob("*")):
                if not path.is_file() or path.is_symlink():
                    continue
                rel = path.relative_to(best_dir).as_posix()
                arcname = f"best/{rel}"
                entries.append((path, arcname))
                files.append(arcname)
    archive_path.parent.mkdir(parents=True, exist_ok=True)
    with archive_path.open("wb") as raw, gzip.GzipFile(
        filename="", mode="wb", fileobj=raw, compresslevel=6, mtime=0
    ) as gz, tarfile.open(
        fileobj=gz, mode="w", format=tarfile.GNU_FORMAT
    ) as tar:
        for source, arcname in entries:
            _add_tar_file(tar, source, arcname)
    return {
        "path": str(archive_path.resolve()),
        "sha256": _sha256_file(archive_path),
        "bytes": archive_path.stat().st_size,
        "step": checkpoint_dir.name,
        "checkpoint_rel": f"checkpoints/{checkpoint_dir.name}",
        "files": sorted(files),
    }


def write_resume_chunks(
    archive_path: Path,
    *,
    chunk_size: int | None = None,
) -> list[dict[str, Any]]:
    """Split a large resume archive into deterministic upload-sized chunks."""
    archive_path = archive_path.resolve()
    if chunk_size is None:
        chunk_size = RESUME_UPLOAD_CHUNK_BYTES
    if chunk_size <= 0:
        raise ConfigValidationError("resume chunk_size must be positive")
    for old in sorted(archive_path.parent.glob(f"{archive_path.name}.part*")):
        if old.is_file():
            old.unlink()
    chunks: list[dict[str, Any]] = []
    with archive_path.open("rb") as handle:
        index = 0
        while True:
            data = handle.read(chunk_size)
            if not data:
                break
            name = f"{archive_path.name}.part{index:03d}"
            part = archive_path.parent / name
            part.write_bytes(data)
            chunks.append(
                {
                    "name": name,
                    "path": str(part.resolve()),
                    "bytes": len(data),
                    "sha256": hashlib.sha256(data).hexdigest(),
                }
            )
            index += 1
    if not chunks:
        raise ConfigValidationError(f"resume archive is empty: {archive_path}")
    return chunks


def write_resume_assemble_script(
    work_dir: Path,
    *,
    remote_work_dir: str,
    remote_resume_path: str,
    part_names: list[str],
    expected_sha256: str,
    script_name: str = "remote_assemble_resume.py",
    marker: str = "WEAVE_RESUME_ASSEMBLED_SHA256",
) -> Path:
    """Write the remote script that reassembles chunked resume uploads."""
    work_dir.mkdir(parents=True, exist_ok=True)
    assemble_path = work_dir / script_name
    lines = [
        '"""Generated per-run Colab resume archive assembly (template)."""',
        "from __future__ import annotations",
        "import hashlib",
        "from pathlib import Path",
        "",
        f"REMOTE_WORK_DIR = Path({remote_work_dir!r})",
        f"REMOTE_RESUME_PATH = Path({remote_resume_path!r})",
        f"PART_NAMES = {part_names!r}",
        f"EXPECTED_SHA256 = {expected_sha256!r}",
        "",
        "",
        "def main() -> int:",
        "    digest = hashlib.sha256()",
        "    with REMOTE_RESUME_PATH.open(\"wb\") as out:",
        "        for name in PART_NAMES:",
        "            part = REMOTE_WORK_DIR / name",
        "            if not part.is_file():",
        "                raise SystemExit(f\"missing resume chunk: {part}\")",
        "            with part.open(\"rb\") as handle:",
        "                while True:",
        "                    block = handle.read(1024 * 1024)",
        "                    if not block:",
        "                        break",
        "                    out.write(block)",
        "                    digest.update(block)",
        "    actual = digest.hexdigest()",
        "    if actual != EXPECTED_SHA256:",
        "        raise SystemExit(",
        "            \"resume archive sha256 mismatch after assembly: \"",
        "            f\"expected {EXPECTED_SHA256}, got {actual}\"",
        "        )",
        "    for name in PART_NAMES:",
        "        (REMOTE_WORK_DIR / name).unlink(missing_ok=True)",
        f'    print(f"{marker}={{actual}}", flush=True)',
        "    return 0",
        "",
        "",
        "if __name__ == \"__main__\":",
        "    raise SystemExit(main())",
    ]
    assemble_path.write_text(
        "\n".join(lines) + "\n", encoding="utf-8", newline="\n"
    )
    return assemble_path


SYNC_POLL_SECONDS = 15.0


def _sync_remote_artifacts(
    *, plan: dict[str, Any], work_dir: Path, stop_event: threading.Event
) -> None:
    """Mirror checkpoints, best adapter and snapshot while remote training runs."""
    colab_config_value = plan.get("colab_config")
    if not colab_config_value:
        return
    original_state = Path(str(colab_config_value))
    probe_state = work_dir / "sync-probe-state.json"
    try:
        shutil.copyfile(original_state, probe_state)
    except OSError:
        return
    base_prefix = list(plan["colab_prefix"])
    if "--config" in base_prefix:
        index = base_prefix.index("--config")
        del base_prefix[index : index + 2]
    prefix = [*base_prefix, "--config", str(probe_state.resolve())]
    session = str(plan["session_name"])
    remote_out_dir = str(plan["remote_out_dir"])
    remote_output_dir = str(plan["remote_output_dir"])
    sync_root = work_dir / "synced"
    checkpoints_root = sync_root / "checkpoints"
    best_root = sync_root / "best"
    with contextlib.suppress(OSError):
        sync_root.mkdir(parents=True, exist_ok=True)
    sync_log_path = work_dir / "sync.log"
    probe_log_path = work_dir / "sync-run.log"
    seen_steps: set[int] = set()
    seen_best_step: int | None = None
    snapshot_done = False

    def sync_log(message: str) -> None:
        line = f"[sync] {message}"
        print(line, flush=True)
        try:
            sync_log_path.parent.mkdir(parents=True, exist_ok=True)
            with sync_log_path.open("a", encoding="utf-8") as handle:
                handle.write(line + "\n")
        except OSError:
            pass

    while not stop_event.wait(SYNC_POLL_SECONDS):
        download = _run_silent(
            [
                *prefix,
                "download",
                "-s",
                session,
                f"{remote_out_dir}/run.log",
                str(probe_log_path.resolve()),
            ]
        )
        if download.returncode != 0 or not probe_log_path.is_file():
            continue
        try:
            lines = probe_log_path.read_text(
                encoding="utf-8", errors="replace"
            ).splitlines()
        except OSError:
            continue
        pending_steps: list[int] = []
        best_event: dict[str, Any] | None = None
        for line in lines:
            stripped = line.strip()
            if not stripped.startswith(("{",)):
                continue
            try:
                payload = json.loads(stripped)
            except json.JSONDecodeError:
                continue
            if isinstance(payload, dict) and "checkpoint" in payload:
                event = payload["checkpoint"]
                if isinstance(event, dict):
                    try:
                        step = int(event["step"])
                    except (KeyError, TypeError, ValueError):
                        continue
                    if step not in seen_steps and step not in pending_steps:
                        pending_steps.append(step)
            if isinstance(payload, dict) and "best_checkpoint" in payload:
                event = payload["best_checkpoint"]
                if isinstance(event, dict):
                    try:
                        step = int(event["step"])
                    except (KeyError, TypeError, ValueError):
                        continue
                    if step != seen_best_step:
                        best_event = event
        for step in pending_steps:
            step_dir = checkpoints_root / f"step-{step}"
            step_dir.mkdir(parents=True, exist_ok=True)
            complete = True
            for filename in (
                "adapter_config.json",
                "adapter_model.safetensors",
                "checkpoint_state.pt",
            ):
                destination = step_dir / filename
                result = _run_silent(
                    [
                        *prefix,
                        "download",
                        "-s",
                        session,
                        f"{remote_output_dir}/checkpoints/step-{step}/{filename}",
                        str(destination.resolve()),
                    ]
                )
                if result.returncode != 0 or not destination.is_file():
                    complete = False
                    break
            if complete:
                seen_steps.add(step)
                sync_log(f"saved checkpoint step {step} -> {step_dir}")
            else:
                sync_log(f"checkpoint step {step} not fully available yet")
        if best_event is not None:
            try:
                step = int(best_event["step"])
            except (KeyError, TypeError, ValueError):
                step = -1
            if step > 0:
                temp_dir = work_dir / f"synced_best_tmp_step-{step}"
                if temp_dir.exists():
                    shutil.rmtree(temp_dir, ignore_errors=True)
                temp_dir.mkdir(parents=True, exist_ok=True)
                complete = True
                for filename in (
                    "adapter_config.json",
                    "adapter_model.safetensors",
                ):
                    destination = temp_dir / filename
                    result = _run_silent(
                        [
                            *prefix,
                            "download",
                            "-s",
                            session,
                            f"{remote_output_dir}/best/{filename}",
                            str(destination.resolve()),
                        ]
                    )
                    if result.returncode != 0 or not destination.is_file():
                        complete = False
                        break
                if complete:
                    best_root.parent.mkdir(parents=True, exist_ok=True)
                    if best_root.exists():
                        shutil.rmtree(best_root, ignore_errors=True)
                    temp_dir.rename(best_root)
                    seen_best_step = step
                    with contextlib.suppress(OSError):
                        (sync_root / "best_meta.json").write_text(
                            json.dumps(best_event, indent=2) + "\n",
                            encoding="utf-8",
                        )
                    sync_log(f"saved best adapter step {step}")
                else:
                    shutil.rmtree(temp_dir, ignore_errors=True)
        if not snapshot_done and any(
            "WEAVE_TRAINING_ARTIFACTS=" in line for line in lines
        ):
            target = work_dir / "training_artifacts.tar.gz"
            result = _run_silent(
                [
                    *prefix,
                    "download",
                    "-s",
                    session,
                    f"{remote_out_dir}/training_artifacts.tar.gz",
                    str(target.resolve()),
                ]
            )
            if result.returncode == 0 and target.is_file():
                snapshot_done = True
                sync_log("saved post-training snapshot")


def write_remote_prepare_script(work_dir: Path, *, remote_work_dir: str) -> Path:
    """Write a minimal script that creates the per-run remote directory.

    The Google Colab CLI has no `mkdir` command, and its contents API rejects
    uploads whose parent directory does not exist yet (HTTP 500). Running this
    script via `colab exec -f` before uploading the bundle makes the upload
    target directory exist on the fresh Colab VM.
    """
    script = (
        '"""Generated per-run Colab directory preparation script."""\n'
        "import os\n\n"
        f"REMOTE_WORK_DIR = {json.dumps(remote_work_dir)}\n"
        "os.makedirs(REMOTE_WORK_DIR, exist_ok=True)\n"
        'print(f"WEAVE_REMOTE_DIR_READY={REMOTE_WORK_DIR}", flush=True)\n'
    )
    work_dir.mkdir(parents=True, exist_ok=True)
    prepare_path = work_dir / "remote_prepare.py"
    prepare_path.write_text(script, encoding="utf-8", newline="\n")
    return prepare_path


def build_plan(
    bundle: BundleResult,
    repo_root: Path,
    work_dir: Path,
    *,
    colab_bin: str = "colab",
    gpu: str | None = None,
    high_mem: bool | None = None,
    keep_session: bool | None = None,
    session_name: str | None = None,
    allow_unsupported_platform: bool = False,
    colab_config: Path | None = None,
    skip_eval: bool = False,
    resume_checkpoint: Path | None = None,
    resume_best_dir: Path | None = None,
) -> dict[str, Any]:
    repo_root = repo_root.resolve()
    work_dir = work_dir.resolve()
    normalized = bundle.normalized
    colab_cfg = normalized["colab"]
    chosen_gpu = (gpu or colab_cfg["gpu"]).upper()
    if chosen_gpu not in ALLOWED_GPUS:
        raise ConfigValidationError(
            f"GPU must be one of {ALLOWED_GPUS}, got {chosen_gpu!r}"
        )
    chosen_high_mem = colab_cfg["high_mem"] if high_mem is None else bool(high_mem)
    chosen_keep = (
        colab_cfg["keep_session"] if keep_session is None else bool(keep_session)
    )
    if session_name is None:
        chosen_session = make_session_name(normalized["run_id"], bundle.bundle_sha256)
    else:
        chosen_session = session_name
        if not RUN_ID_PATTERN.match(chosen_session) or len(chosen_session) > 63:
            raise ConfigValidationError(
                "session_name must match [A-Za-z0-9][A-Za-z0-9._-]{0,62}"
            )
    requirements = load_requirements(repo_root, colab_cfg["requirements_file"])
    remote_root = colab_cfg["remote_root"].rstrip("/")
    remote_work_dir = f"{remote_root}/{normalized['run_id']}"
    remote_bundle_path = f"{remote_work_dir}/bundle.tar.gz"
    remote_out_dir = f"{remote_work_dir}/out"
    remote_output_dir = (
        f"{remote_work_dir}/bundle/{str(normalized['output_dir']).replace(os.sep, '/')}"
    )
    resume_info: dict[str, Any] | None = None
    resume_remote_path: str | None = None
    resume_extract_dir: str | None = None
    resume_checkpoint_path: str | None = None
    resume_chunks: list[dict[str, Any]] = []
    resume_assemble_path: Path | None = None
    if resume_checkpoint is not None:
        resume_info = write_resume_archive(
            resume_checkpoint, resume_best_dir, work_dir / "resume.tar.gz"
        )
        resume_remote_path = f"{remote_work_dir}/resume.tar.gz"
        resume_extract_dir = remote_output_dir
        resume_checkpoint_path = (
            f"{resume_extract_dir}/{resume_info['checkpoint_rel']}"
        )
        resume_archive_path = Path(str(resume_info["path"]))
        if resume_archive_path.stat().st_size > RESUME_UPLOAD_CHUNK_BYTES:
            resume_chunks = write_resume_chunks(resume_archive_path)
            resume_assemble_path = write_resume_assemble_script(
                work_dir,
                remote_work_dir=remote_work_dir,
                remote_resume_path=resume_remote_path,
                part_names=[str(chunk["name"]) for chunk in resume_chunks],
                expected_sha256=str(resume_info["sha256"]),
            )
    bootstrap_path = write_bootstrap_script(
        repo_root,
        work_dir,
        run_id=normalized["run_id"],
        bundle_sha256=bundle.bundle_sha256,
        remote_work_dir=remote_work_dir,
        remote_bundle_path=remote_bundle_path,
        skip_eval=skip_eval,
        resume_archive_path=resume_remote_path,
        resume_archive_sha256=(
            str(resume_info["sha256"]) if resume_info is not None else None
        ),
        resume_extract_dir=resume_extract_dir,
        resume_checkpoint_path=resume_checkpoint_path,
    )
    prepare_path = write_remote_prepare_script(
        work_dir, remote_work_dir=remote_work_dir
    )
    resolved_colab_config = (
        str(colab_config.resolve()) if colab_config is not None else None
    )
    prefix = resolve_colab_prefix(colab_bin, resolved_colab_config)
    artifacts_local = work_dir / "artifacts.tar.gz"
    summary_local = work_dir / "remote_summary.json"
    run_log_local = work_dir / "run.log"
    session_log_local = work_dir / "colab-session.md"
    commands: list[dict[str, Any]] = []
    new_argv = [*prefix, "new", "-s", chosen_session, "--gpu", chosen_gpu]
    if chosen_high_mem:
        new_argv.append("--high-mem")
    commands.append({"step": "new", "argv": new_argv, "required": True})
    if colab_cfg["install_requirements"]:
        commands.append(
            {
                "step": "install",
                "argv": [*prefix, "install", "-s", chosen_session, *requirements],
                "required": True,
            }
        )
    commands.extend(
        [
            {
                "step": "prepare_remote",
                "argv": [
                    *prefix,
                    "exec",
                    "-s",
                    chosen_session,
                    "-f",
                    str(prepare_path.resolve()),
                ],
                "required": True,
            },
            {
                "step": "upload_bundle",
                "argv": [
                    *prefix,
                    "upload",
                    "-s",
                    chosen_session,
                    str(bundle.bundle_path.resolve()),
                    remote_bundle_path,
                ],
                "required": True,
            },
            {
                "step": "exec_remote",
                "argv": [
                    *prefix,
                    "exec",
                    "-s",
                    chosen_session,
                    "--timeout",
                    "0",
                    "-f",
                    str(bootstrap_path.resolve()),
                ],
                "required": True,
            },
            {
                "step": "download_artifacts",
                "argv": [
                    *prefix,
                    "download",
                    "-s",
                    chosen_session,
                    f"{remote_out_dir}/artifacts.tar.gz",
                    str(artifacts_local.resolve()),
                ],
                "required": True,
            },
            {
                "step": "download_summary",
                "argv": [
                    *prefix,
                    "download",
                    "-s",
                    chosen_session,
                    f"{remote_out_dir}/remote_summary.json",
                    str(summary_local.resolve()),
                ],
                "required": True,
            },
            {
                "step": "download_log",
                "argv": [
                    *prefix,
                    "download",
                    "-s",
                    chosen_session,
                    f"{remote_out_dir}/run.log",
                    str(run_log_local.resolve()),
                ],
                "required": False,
            },
            {
                "step": "export_session_log",
                "argv": [
                    *prefix,
                    "log",
                    "-s",
                    chosen_session,
                    "-o",
                    str(session_log_local.resolve()),
                ],
                "required": False,
            },
        ]
    )
    if resume_info is not None and resume_remote_path is not None:
        exec_index = next(
            index
            for index, command in enumerate(commands)
            if command["step"] == "exec_remote"
        )
        if resume_chunks:
            assert resume_assemble_path is not None
            resume_commands = [
                {
                    "step": f"upload_resume_part_{index:03d}",
                    "argv": [
                        *prefix,
                        "upload",
                        "-s",
                        chosen_session,
                        str(chunk["path"]),
                        f"{remote_work_dir}/{chunk['name']}",
                    ],
                    "required": True,
                }
                for index, chunk in enumerate(resume_chunks)
            ]
            resume_commands.append(
                {
                    "step": "assemble_resume",
                    "argv": [
                        *prefix,
                        "exec",
                        "-s",
                        chosen_session,
                        "-f",
                        str(resume_assemble_path.resolve()),
                    ],
                    "required": True,
                }
            )
            commands[exec_index:exec_index] = resume_commands
        else:
            upload_resume = {
                "step": "upload_resume",
                "argv": [
                    *prefix,
                    "upload",
                    "-s",
                    chosen_session,
                    str((work_dir / "resume.tar.gz").resolve()),
                    resume_remote_path,
                ],
                "required": True,
            }
            commands.insert(exec_index, upload_resume)
    if not chosen_keep:
        commands.append(
            {
                "step": "stop",
                "argv": [*prefix, "stop", "-s", chosen_session],
                "required": True,
                "finally": True,
            }
        )
    return {
        "run_id": normalized["run_id"],
        "model": normalized["model"],
        "gpu": chosen_gpu,
        "high_mem": chosen_high_mem,
        "keep_session": chosen_keep,
        "session_name": chosen_session,
        "remote_work_dir": remote_work_dir,
        "remote_bundle_path": remote_bundle_path,
        "remote_out_dir": remote_out_dir,
        "remote_output_dir": remote_output_dir,
        "resume_archive": resume_info,
        "resume_remote_path": resume_remote_path,
        "resume_extract_dir": resume_extract_dir,
        "resume_checkpoint_path": resume_checkpoint_path,
        "resume_upload_mode": (
            "chunked"
            if resume_chunks
            else ("single" if resume_info is not None else None)
        ),
        "resume_upload_chunks": resume_chunks,
        "resume_assemble_path": (
            str(resume_assemble_path.resolve())
            if resume_assemble_path is not None
            else None
        ),
        "resume_assemble_sha256": (
            _sha256_file(resume_assemble_path)
            if resume_assemble_path is not None
            else None
        ),
        "prepare_remote_path": str(prepare_path.resolve()),
        "prepare_remote_sha256": _sha256_file(prepare_path),
        "bootstrap_path": str(bootstrap_path.resolve()),
        "bootstrap_sha256": _sha256_file(bootstrap_path),
        "bundle_path": str(bundle.bundle_path.resolve()),
        "bundle_manifest_path": str(bundle.bundle_manifest_path.resolve()),
        "bundle_manifest_sha256": _sha256_file(bundle.bundle_manifest_path),
        "bundle_sha256": bundle.bundle_sha256,
        "bundle_bytes": bundle.bundle_bytes,
        "skip_eval": bool(skip_eval),
        "config_path": bundle.bundle_manifest["config"]["path"],
        "config_sha256": bundle.bundle_manifest["config"]["sha256"],
        "requirements": requirements,
        "commands": commands,
        "colab_prefix": prefix,
        "colab_config": resolved_colab_config,
        "allow_unsupported_platform": allow_unsupported_platform,
    }


def resolve_colab_prefix(
    colab_bin: str, colab_config: str | Path | None = None
) -> list[str]:
    if not colab_bin or not colab_bin.strip():
        raise ConfigValidationError("colab binary must be non-empty")
    if colab_bin.lower().endswith(".py"):
        prefix = [sys.executable, str(Path(colab_bin).resolve())]
    else:
        prefix = [colab_bin]
    if colab_config is not None:
        prefix.extend(["--config", str(Path(colab_config).resolve())])
    return prefix


def render_command(argv: list[str]) -> str:
    return shlex.join(argv)


def _utc_now() -> str:
    return (
        datetime.now(UTC)
        .isoformat(timespec="seconds")
        .replace("+00:00", "Z")
    )


def make_provenance(
    *,
    plan: dict[str, Any],
    bundle: BundleResult,
    config_path: str,
    mode: str,
    status: str,
    started_at: str | None = None,
    finished_at: str | None = None,
    extra: dict[str, Any] | None = None,
) -> dict[str, Any]:
    dataset_info = bundle.dataset_info
    provenance: dict[str, Any] = {
        "schema_version": "1.0",
        "provenance_type": "weave_colab_run_provenance",
        "mode": mode,
        "status": status,
        "run_id": plan["run_id"],
        "config_path": config_path,
        "config_sha256": plan["config_sha256"],
        "model": plan["model"],
        "dataset_version": dataset_info["dataset"]["version"],
        "dataset_hash": dataset_info["dataset"]["hash"],
        "dataset_manifest": dataset_info["dataset"]["manifest_path"],
        "dataset_manifest_sha256": dataset_info["dataset"]["manifest_sha256"],
        "dataset_files": dataset_info["files"],
        "prompt_template_version": PROMPT_TEMPLATE_VERSION,
        "safety": bundle.safety,
        "bundle_path": plan["bundle_path"],
        "bundle_sha256": plan["bundle_sha256"],
        "bundle_bytes": plan["bundle_bytes"],
        "skip_eval": bool(plan.get("skip_eval", False)),
        "bundle_manifest_path": plan["bundle_manifest_path"],
        "bundle_manifest_sha256": plan["bundle_manifest_sha256"],
        "prepare_remote_path": plan["prepare_remote_path"],
        "prepare_remote_sha256": plan["prepare_remote_sha256"],
        "bootstrap_path": plan["bootstrap_path"],
        "bootstrap_sha256": plan["bootstrap_sha256"],
        "session_name": plan["session_name"],
        "gpu": plan["gpu"],
        "high_mem": plan["high_mem"],
        "keep_session": plan["keep_session"],
        "remote_work_dir": plan["remote_work_dir"],
        "remote_bundle_path": plan["remote_bundle_path"],
        "remote_out_dir": plan["remote_out_dir"],
        "commands": [
            {
                "step": command["step"],
                "argv": command["argv"],
                "rendered": render_command(command["argv"]),
                "required": command["required"],
                "finally": bool(command.get("finally", False)),
            }
            for command in plan["commands"]
        ],
    }
    if plan.get("colab_config") is not None:
        provenance["colab_state_path"] = plan["colab_config"]
    if plan.get("resume_archive") is not None:
        resume_archive = plan["resume_archive"]
        provenance["resume_archive_path"] = resume_archive["path"]
        provenance["resume_archive_sha256"] = resume_archive["sha256"]
        provenance["resume_checkpoint_step"] = resume_archive["step"]
        provenance["resume_checkpoint_path"] = plan.get("resume_checkpoint_path")
        provenance["resume_extract_dir"] = plan.get("resume_extract_dir")
        provenance["resume_upload_mode"] = plan.get(
            "resume_upload_mode", "single"
        )
        resume_chunks = plan.get("resume_upload_chunks") or []
        if resume_chunks:
            provenance["resume_upload_chunk_count"] = len(resume_chunks)
            provenance["resume_upload_chunk_bytes"] = sum(
                int(chunk["bytes"]) for chunk in resume_chunks
            )
            provenance["resume_assemble_path"] = plan.get("resume_assemble_path")
            provenance["resume_assemble_sha256"] = plan.get(
                "resume_assemble_sha256"
            )
    if started_at is not None or finished_at is not None:
        provenance["started_at"] = started_at
        provenance["finished_at"] = finished_at
    if extra:
        provenance.update(extra)
    return provenance


def write_provenance(work_dir: Path, provenance: dict[str, Any]) -> Path:
    work_dir.mkdir(parents=True, exist_ok=True)
    path = work_dir / "run_provenance.json"
    path.write_text(json.dumps(provenance, indent=2) + "\n", encoding="utf-8")
    return path


def safe_extract_tar_gz(archive: Path, destination: Path) -> list[str]:
    destination = destination.resolve()
    destination.mkdir(parents=True, exist_ok=True)
    extracted: list[str] = []
    with tarfile.open(archive, "r:gz") as tar:
        for member in tar.getmembers():
            if member.isdir():
                continue
            if not member.isfile():
                raise ColabTrainingError(
                    f"archive contains unsupported non-regular member: {member.name!r}"
                )
            name = member.name
            if name.startswith("/") or "\\" in name:
                raise ColabTrainingError(f"unsafe archive member path: {name!r}")
            if any(part == ".." for part in Path(name).parts):
                raise ColabTrainingError(f"unsafe archive member path: {name!r}")
            target = (destination / name).resolve()
            if not target.is_relative_to(destination):
                raise ColabTrainingError(
                    f"archive member escapes destination: {name!r}"
                )
            handle = tar.extractfile(member)
            if handle is None:
                raise ColabTrainingError(f"could not read archive member: {name!r}")
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(handle.read())
            extracted.append(name)
    return extracted


def _execute_command(
    argv: list[str],
    *,
    transcript_path: Path,
    workdir: Path | None = None,
) -> subprocess.CompletedProcess[str]:
    print(f"$ {render_command(argv)}", flush=True)
    try:
        completed = subprocess.run(
            argv,
            cwd=str(workdir) if workdir is not None else None,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=False,
        )
    except OSError as error:
        raise ColabTrainingError(
            f"failed to launch {argv[0]!r}: {error}. The official google-colab-cli "
            "supports Linux/macOS (and WSL2 on Windows); install it with "
            "`uv tool install google-colab-cli`."
        ) from error
    transcript_path.parent.mkdir(parents=True, exist_ok=True)
    with transcript_path.open("a", encoding="utf-8", newline="\n") as log:
        log.write(f"$ {render_command(argv)}\n")
        if completed.stdout:
            log.write(completed.stdout)
            if not completed.stdout.endswith("\n"):
                log.write("\n")
        log.write(f"[exit {completed.returncode}]\n")
    if completed.stdout:
        print(completed.stdout, end="" if completed.stdout.endswith("\n") else "\n", flush=True)
    return completed


NEW_RETRY_ATTEMPTS = 24
NEW_RETRY_BASE_SECONDS = 30.0


def _is_transient_new_error(output: str) -> bool:
    lowered = output.lower()
    return any(
        token in lowered
        for token in (
            "http 503",
            "http 502",
            "http 504",
            "http 429",
            "capacity for this runtime may be temporarily unavailable",
            "allocation refused",
            "temporarily unavailable",
        )
    )


def _is_transient_upload_error(output: str) -> bool:
    lowered = output.lower()
    return any(
        token in lowered
        for token in (
            "timed out",
            "timeout",
            "connection aborted",
            "connection reset",
            "broken pipe",
            "http 500",
            "http 502",
            "http 503",
            "http 504",
        )
    )


def _run_silent(argv: list[str]) -> subprocess.CompletedProcess[str]:
    """Run a Colab CLI probe without echoing it; used while polling a remote run."""
    try:
        return subprocess.run(
            argv,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=False,
        )
    except OSError as error:
        return subprocess.CompletedProcess(argv, 127, f"failed to launch: {error}")


def _wait_for_remote_summary(
    *,
    ls_argv: list[str],
    log_argv: list[str] | None,
    snapshot_argv: list[str] | None,
    snapshot_path: Path,
    log_path: Path,
    transcript_path: Path,
) -> tuple[int, float]:
    """Poll remote files after a dropped `colab exec` websocket.

    The Colab kernel keeps executing the bootstrap after the CLI websocket
    disconnects (verified on 2026-12-22); only the local stream is lost. Poll
    the contents API for `remote_summary.json`, which remote_train writes last,
    surface the latest remote log line, and save the post-training snapshot as
    soon as it is available. The snapshot is local durable protection against a
    session disappearing during the later generation-evaluation stage.
    """
    started = time.monotonic()
    attempts = 0
    last_status = -60.0
    snapshot_saved = snapshot_path.is_file()
    while True:
        attempts += 1
        probe = _run_silent(ls_argv)
        if probe.returncode == 0:
            entries = {
                line.strip()
                for line in (probe.stdout or "").splitlines()
                if line.strip()
            }
            if (
                not snapshot_saved
                and snapshot_argv is not None
                and "training_artifacts.tar.gz" in entries
            ):
                snapshot_probe = _run_silent(snapshot_argv)
                if snapshot_probe.returncode == 0 and snapshot_path.is_file():
                    snapshot_saved = True
                    print(
                        "[recover] saved remote training snapshot to "
                        f"{snapshot_path}",
                        flush=True,
                    )
            if "remote_summary.json" in entries:
                elapsed = time.monotonic() - started
                with transcript_path.open(
                    "a", encoding="utf-8", newline="\n"
                ) as log:
                    log.write(
                        f"$ {render_command(ls_argv)}  # recovery probe {attempts}\n"
                    )
                    if probe.stdout:
                        log.write(probe.stdout)
                    log.write("[exit 0]\n")
                return attempts, elapsed
        else:
            output = probe.stdout or ""
            if "Session '" in output and "not found" in output:
                raise ColabTrainingError(
                    "Colab session disappeared after connection loss: "
                    f"{output.strip()[:240]}"
                )
            if "ls" in ls_argv:
                ls_index = ls_argv.index("ls")
                sessions_probe = _run_silent(
                    [*ls_argv[:ls_index], "sessions"]
                )
                sessions_output = sessions_probe.stdout or ""
                if (
                    sessions_probe.returncode == 0
                    and "No active sessions found on server" in sessions_output
                ):
                    raise ColabTrainingError(
                        "Colab session disappeared after connection loss "
                        "(no active sessions on server)"
                    )
        elapsed = time.monotonic() - started
        if elapsed >= REMOTE_RECOVERY_TIMEOUT_SECONDS:
            raise ColabTrainingError(
                "remote Colab connection was lost and remote_summary.json did "
                f"not appear within {REMOTE_RECOVERY_TIMEOUT_SECONDS:.0f}s "
                f"({attempts} probes)"
            )
        if attempts == 1 or elapsed - last_status >= 60.0:
            detail = ""
            if log_argv is not None:
                log_probe = _run_silent(log_argv)
                if log_probe.returncode == 0 and log_path.is_file():
                    try:
                        lines = [
                            line
                            for line in log_path.read_text(
                                encoding="utf-8", errors="replace"
                            ).splitlines()
                            if line.strip()
                        ]
                        if lines:
                            detail = f" | {lines[-1][:160]}"
                    except OSError:
                        detail = ""
            print(
                "[recover] connection lost; waiting for the remote run "
                f"(elapsed {elapsed:.0f}s, probes {attempts}){detail}",
                flush=True,
            )
            last_status = elapsed
        time.sleep(REMOTE_RECOVERY_POLL_SECONDS)


def _write_failure_provenance(
    *,
    plan: dict[str, Any],
    bundle: BundleResult,
    config_rel: str,
    work_dir: Path,
    error: str,
    started_at: str,
    extra: dict[str, Any] | None = None,
) -> dict[str, Any]:
    payload = {
        "error": error,
        "step_results": [],
        **(extra or {}),
    }
    provenance = make_provenance(
        plan=plan,
        bundle=bundle,
        config_path=config_rel,
        mode="real",
        status="failed",
        started_at=started_at,
        finished_at=_utc_now(),
        extra=payload,
    )
    write_provenance(work_dir, provenance)
    return provenance


def execute_plan(
    *,
    plan: dict[str, Any],
    bundle: BundleResult,
    repo_root: Path,
    work_dir: Path,
    config_rel: str,
    colab_bin: str | None = None,
    allow_unsupported_platform: bool = False,
    platform_name: str | None = None,
    local_output_dir: Path | None = None,
    local_result_path: Path | None = None,
) -> dict[str, Any]:
    """Execute a real Colab plan, with `colab stop` guaranteed in finally."""
    del repo_root  # paths in the plan/bundle are already resolved
    work_dir = work_dir.resolve()
    effective_platform = platform_name or platform.system()
    if effective_platform == "Windows" and not allow_unsupported_platform:
        error = ColabTrainingError(
            "Google Colab CLI officially supports Linux and macOS only. On "
            "Windows, run ml/training/colab_train.py inside WSL2 (or a "
            "Linux/macOS machine), or pass --allow-unsupported-platform with "
            "--colab-bin <path-to-colab.exe> to use the native Windows CLI. "
            "Use --dry-run for local Windows validation/bundle construction."
        )
        _write_failure_provenance(
            plan=plan,
            bundle=bundle,
            config_rel=config_rel,
            work_dir=work_dir,
            error=str(error),
            started_at=_utc_now(),
        )
        raise error
    prefix = list(plan["colab_prefix"])
    if colab_bin is not None:
        prefix = resolve_colab_prefix(colab_bin, plan.get("colab_config"))
    if (
        prefix
        and not Path(prefix[0]).exists()
        and shutil.which(prefix[0]) is None
    ):
        error = ColabTrainingError(
            f"colab CLI {prefix[0]!r} not found. Install it on Linux/macOS/WSL2 "
            "with `uv tool install google-colab-cli` (or pass --colab-bin)."
        )
        _write_failure_provenance(
            plan=plan,
            bundle=bundle,
            config_rel=config_rel,
            work_dir=work_dir,
            error=str(error),
            started_at=_utc_now(),
        )
        raise error
    commands = [
        {
            **command,
            "argv": [
                *prefix,
                *command["argv"][len(plan["colab_prefix"]) :],
            ],
        }
        for command in plan["commands"]
    ]
    stop_command = next(
        (command for command in commands if command["step"] == "stop"), None
    )
    main_commands = [command for command in commands if command["step"] != "stop"]
    transcript_path = work_dir / "colab-transcript.log"
    transcript_path.parent.mkdir(parents=True, exist_ok=True)
    started_at = _utc_now()
    step_results: list[dict[str, Any]] = []
    session_started = False
    status = "failed"
    error_message: str | None = None
    extra: dict[str, Any] = {"step_results": step_results}
    completed_steps: set[str] = set()
    provenance: dict[str, Any] | None = None
    result_target: Path | None = None
    monitor_stop = threading.Event()
    monitor_thread: threading.Thread | None = None

    def record_result(command: dict[str, Any], rc: int) -> None:
        step_results.append(
            {
                "step": command["step"],
                "argv": command["argv"],
                "returncode": rc,
            }
        )

    try:
        for command in main_commands:
            if command["step"] == "new":
                new_attempts = 0
                while True:
                    completed = _execute_command(
                        command["argv"], transcript_path=transcript_path
                    )
                    if completed.returncode == 0 or not _is_transient_new_error(
                        completed.stdout or ""
                    ):
                        break
                    new_attempts += 1
                    if new_attempts >= NEW_RETRY_ATTEMPTS:
                        break
                    wait_seconds = min(
                        300.0, NEW_RETRY_BASE_SECONDS * new_attempts
                    )
                    print(
                        "[retry] colab new failed transiently "
                        f"(attempt {new_attempts}/{NEW_RETRY_ATTEMPTS}); "
                        f"retrying in {wait_seconds:.0f}s",
                        flush=True,
                    )
                    time.sleep(wait_seconds)
            elif command["step"].startswith("upload_"):
                upload_attempts = 0
                while True:
                    completed = _execute_command(
                        command["argv"], transcript_path=transcript_path
                    )
                    if (
                        completed.returncode == 0
                        or not _is_transient_upload_error(completed.stdout or "")
                    ):
                        break
                    upload_attempts += 1
                    if upload_attempts >= UPLOAD_RETRY_ATTEMPTS:
                        break
                    wait_seconds = min(
                        60.0, UPLOAD_RETRY_BASE_SECONDS * upload_attempts
                    )
                    print(
                        f"[retry] colab {command['step']} failed transiently "
                        f"(attempt {upload_attempts}/{UPLOAD_RETRY_ATTEMPTS}); "
                        f"retrying in {wait_seconds:.0f}s",
                        flush=True,
                    )
                    time.sleep(wait_seconds)
            else:
                completed = _execute_command(
                    command["argv"], transcript_path=transcript_path
                )
            if (
                command["step"] == "exec_remote"
                and completed.returncode != 0
                and "Connection was lost." in (completed.stdout or "")
            ):
                record_result(command, completed.returncode)
                new_command = next(c for c in commands if c["step"] == "new")
                prefix = new_command["argv"][: new_command["argv"].index("new")]
                ls_argv = [
                    *prefix,
                    "ls",
                    "-s",
                    plan["session_name"],
                    plan["remote_out_dir"],
                ]
                log_command = next(
                    (c for c in main_commands if c["step"] == "download_log"),
                    None,
                )
                snapshot_path = work_dir / "training_artifacts.tar.gz"
                snapshot_argv = [
                    *prefix,
                    "download",
                    "-s",
                    plan["session_name"],
                    f"{plan['remote_out_dir']}/training_artifacts.tar.gz",
                    str(snapshot_path.resolve()),
                ]
                attempts, elapsed = _wait_for_remote_summary(
                    ls_argv=ls_argv,
                    log_argv=log_command["argv"] if log_command else None,
                    snapshot_argv=snapshot_argv,
                    snapshot_path=snapshot_path,
                    log_path=work_dir / "run.log",
                    transcript_path=transcript_path,
                )
                step_results.append(
                    {
                        "step": "recover_remote",
                        "argv": ls_argv,
                        "returncode": 0,
                        "poll_attempts": attempts,
                        "elapsed_s": round(elapsed, 1),
                        "training_snapshot_saved": snapshot_path.is_file(),
                    }
                )
                completed_steps.add("exec_remote")
                print(
                    "[recover] remote run finished after connection loss "
                    f"({attempts} poll(s), {elapsed:.1f}s); resuming downloads",
                    flush=True,
                )
                continue
            record_result(command, completed.returncode)
            if command["step"] == "new" and completed.returncode == 0:
                session_started = True
                if plan.get("colab_config"):
                    monitor_thread = threading.Thread(
                        target=_sync_remote_artifacts,
                        kwargs={
                            "plan": plan,
                            "work_dir": work_dir,
                            "stop_event": monitor_stop,
                        },
                        daemon=True,
                    )
                    monitor_thread.start()
            if completed.returncode != 0:
                if command["required"]:
                    raise ColabTrainingError(
                        f"colab step {command['step']!r} failed with exit code "
                        f"{completed.returncode}: {render_command(command['argv'])}"
                    )
                print(
                    f"warning: optional colab step {command['step']!r} failed with "
                    f"exit code {completed.returncode}",
                    flush=True,
                )
            else:
                completed_steps.add(command["step"])
        summary_path = work_dir / "remote_summary.json"
        artifacts_path = work_dir / "artifacts.tar.gz"
        if not summary_path.is_file():
            raise ColabTrainingError(
                f"remote summary was not downloaded: {summary_path}"
            )
        try:
            remote_summary = json.loads(summary_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as error:
            raise ColabTrainingError(
                f"remote summary is not valid JSON: {error}"
            ) from error
        remote_status = remote_summary.get("status")
        if remote_status != "succeeded":
            raise ColabTrainingError(
                f"remote run failed with status {remote_status!r}: "
                f"{remote_summary.get('error') or remote_summary.get('stage')}"
            )
        if remote_summary.get("bundle_sha256") != plan["bundle_sha256"]:
            raise ColabTrainingError(
                "remote summary bundle_sha256 does not match local bundle "
                f"({remote_summary.get('bundle_sha256')!r} != "
                f"{plan['bundle_sha256']!r})"
            )
        if not artifacts_path.is_file():
            raise ColabTrainingError(
                f"artifacts archive was not downloaded: {artifacts_path}"
            )
        artifacts_sha = _sha256_file(artifacts_path)
        summary_artifacts = remote_summary.get("artifacts")
        if (
            not isinstance(summary_artifacts, dict)
            or summary_artifacts.get("sha256") != artifacts_sha
        ):
            raise ColabTrainingError(
                "downloaded artifacts.tar.gz sha256 does not match remote summary"
            )
        target_output = (
            local_output_dir.resolve()
            if local_output_dir is not None
            else Path(bundle.normalized["output_dir_path"]).resolve()
        )
        extracted = safe_extract_tar_gz(artifacts_path, target_output)
        result_target = (
            local_result_path.resolve()
            if local_result_path is not None
            else Path(bundle.normalized["result_path_absolute"]).resolve()
        )
        training_result = target_output / "training_result.json"
        if not training_result.is_file():
            raise ColabTrainingError(
                "artifacts archive is missing training_result.json"
            )
        result_target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(training_result, result_target)
        try:
            training_payload = json.loads(training_result.read_text(encoding="utf-8"))
            selected_rel = (
                training_payload.get("selected_adapter_dir")
                or training_payload.get("adapter_dir")
            )
            if isinstance(selected_rel, str):
                extra["local_selected_adapter_dir"] = str(
                    (target_output / Path(selected_rel).name).resolve()
                    if Path(selected_rel).name == "best"
                    and (target_output / "best").is_dir()
                    else target_output
                )
        except (OSError, json.JSONDecodeError):
            pass
        extra.update(
            {
                "remote_summary": remote_summary,
                "downloaded_artifacts": {
                    "path": str(artifacts_path),
                    "sha256": artifacts_sha,
                    "bytes": artifacts_path.stat().st_size,
                },
                "extracted_artifacts": {
                    "output_dir": str(target_output),
                    "files": extracted,
                },
                "result_path": str(result_target),
                "result_sha256": _sha256_file(result_target),
            }
        )
        status = "succeeded"
    except BaseException as error:
        error_message = f"{type(error).__name__}: {error}"
        extra["error"] = error_message
        if session_started:
            # Best-effort salvage of logs/summary/artifacts after a failure.
            for command in main_commands:
                if command["step"] not in {
                    "download_artifacts",
                    "download_summary",
                    "download_log",
                    "export_session_log",
                }:
                    continue
                if command["step"] in completed_steps:
                    continue
                try:
                    completed = _execute_command(
                        command["argv"], transcript_path=transcript_path
                    )
                except ColabTrainingError:
                    continue
                record_result(command, completed.returncode)
                if completed.returncode == 0:
                    completed_steps.add(command["step"])
    finally:
        monitor_stop.set()
        if monitor_thread is not None:
            monitor_thread.join(timeout=5.0)
        stop_error: str | None = None
        if session_started and not plan["keep_session"] and stop_command is not None:
            try:
                completed = _execute_command(
                    stop_command["argv"], transcript_path=transcript_path
                )
                record_result(stop_command, completed.returncode)
                if completed.returncode != 0:
                    stop_error = (
                        f"colab stop failed with exit code {completed.returncode}"
                    )
            except ColabTrainingError as error:
                stop_error = f"colab stop failed: {error}"
        elif plan["keep_session"]:
            extra["stop_skipped"] = "keep_session=true (debug)"
        elif not session_started:
            extra["stop_skipped"] = "session was never created"
        if stop_error is not None:
            if status == "succeeded":
                status = "failed"
                error_message = stop_error
            else:
                extra["stop_error"] = stop_error
        extra["error"] = error_message
        finished_at = _utc_now()
        provenance = make_provenance(
            plan=plan,
            bundle=bundle,
            config_path=config_rel,
            mode="real",
            status=status,
            started_at=started_at,
            finished_at=finished_at,
            extra=extra,
        )
        provenance_path = work_dir / "run_provenance.json"
        provenance["provenance_path"] = str(provenance_path)
        archive_path: Path | None = None
        if status == "succeeded" and result_target is not None:
            archive_path = result_target.with_name(
                f"{result_target.stem}.provenance.json"
            )
            provenance["provenance_archive_path"] = str(archive_path)
        write_provenance(work_dir, provenance)
        if archive_path is not None:
            archive_path.parent.mkdir(parents=True, exist_ok=True)
            archive_path.write_text(
                json.dumps(provenance, indent=2) + "\n", encoding="utf-8"
            )
        if error_message is not None:
            print(f"error: {error_message}", file=sys.stderr, flush=True)
    assert provenance is not None
    return provenance


def _config_rel_for(
    repo_root: Path, config_path: Path
) -> str:
    root = repo_root.resolve()
    resolved = config_path.resolve()
    if not resolved.is_relative_to(root):
        raise ConfigValidationError(
            f"config path must be inside repository root: {config_path}"
        )
    return resolved.relative_to(root).as_posix()


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", required=True, type=Path)
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="validate, build deterministic bundle/manifest and print commands",
    )
    parser.add_argument(
        "--validate-config",
        action="store_true",
        help="validate config schema/policy only (no dataset files required)",
    )
    parser.add_argument("--work-dir", type=Path, default=None)
    parser.add_argument("--gpu", default=None, help="override colab.gpu (T4/L4/A100)")
    parser.add_argument("--high-mem", action="store_true", default=None)
    parser.add_argument("--keep-session", action="store_true", default=None)
    parser.add_argument("--session-name", default=None)
    parser.add_argument(
        "--skip-eval",
        action="store_true",
        help=(
            "train and download artifacts now; run colab_eval.py later for "
            "generation evaluation in a fresh session"
        ),
    )
    parser.add_argument(
        "--resume-checkpoint",
        type=Path,
        default=None,
        help=(
            "local synced checkpoint directory (checkpoints/step-N with "
            "checkpoint_state.pt) for exact cloud resume"
        ),
    )
    parser.add_argument(
        "--resume-best-dir",
        type=Path,
        default=None,
        help="optional synced best adapter directory to include in resume archive",
    )
    parser.add_argument(
        "--colab-bin",
        default=os.environ.get("WEAVE_COLAB_BIN", "colab"),
        help="colab CLI executable (or .py shim for tests)",
    )
    parser.add_argument(
        "--colab-config",
        type=Path,
        default=None,
        help=(
            "path to an isolated Colab CLI session-state JSON file; use a "
            "different file per run when launching runs in parallel"
        ),
    )
    parser.add_argument(
        "--allow-nonstandard-eval-path",
        action="store_true",
        help="explicitly allow synthetic independent eval data outside datasets/raw",
    )
    parser.add_argument(
        "--repo-root",
        type=Path,
        default=REPO_ROOT,
        help=argparse.SUPPRESS,
    )
    parser.add_argument("--local-output-dir", type=Path, default=None)
    parser.add_argument("--local-result", type=Path, default=None)
    parser.add_argument(
        "--allow-unsupported-platform",
        action="store_true",
        help=argparse.SUPPRESS,
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    repo_root = args.repo_root.resolve()
    config_path = args.config
    if not config_path.is_absolute():
        candidate = repo_root / config_path
        if not candidate.is_file():
            cwd_candidate = Path.cwd() / config_path
            if cwd_candidate.is_file():
                candidate = cwd_candidate
        config_path = candidate
    config_path = config_path.resolve()
    try:
        config = load_config(config_path)
        if args.validate_config:
            normalized = validate_cloud_config(
                config,
                repo_root,
                allow_nonstandard_eval_path=args.allow_nonstandard_eval_path,
            )
            print(
                json.dumps(
                    {
                        "status": "valid",
                        "run_id": normalized["run_id"],
                        "model": normalized["model"],
                        "quantization": normalized["quantization"],
                        "train_data": normalized["train_data"],
                        "validation_data": normalized["validation_data"],
                        "dataset_manifest": normalized["dataset_manifest"],
                        "output_dir": normalized["output_dir"],
                        "shared_recipe": shared_recipe(config),
                    },
                    indent=2,
                )
            )
            return 0
        work_dir = (
            args.work_dir.resolve()
            if args.work_dir is not None
            else repo_root / "ml" / "out" / "colab" / config.get("run_id", "run")
        )
        bundle = build_bundle(
            repo_root,
            config_path,
            work_dir,
            allow_nonstandard_eval_path=args.allow_nonstandard_eval_path,
        )
        resume_best_dir = args.resume_best_dir
        if args.resume_checkpoint is not None and resume_best_dir is None:
            candidate = args.resume_checkpoint.resolve().parent.parent / "best"
            if candidate.is_dir():
                resume_best_dir = candidate
        plan = build_plan(
            bundle,
            repo_root,
            work_dir,
            colab_bin=args.colab_bin,
            gpu=args.gpu,
            high_mem=args.high_mem,
            keep_session=args.keep_session,
            session_name=args.session_name,
            allow_unsupported_platform=args.allow_unsupported_platform,
            colab_config=args.colab_config,
            skip_eval=args.skip_eval,
            resume_checkpoint=args.resume_checkpoint,
            resume_best_dir=resume_best_dir,
        )
        config_rel = _config_rel_for(repo_root, config_path)
        if args.dry_run:
            provenance = make_provenance(
                plan=plan,
                bundle=bundle,
                config_path=config_rel,
                mode="dry_run",
                status="dry_run",
                extra={
                    "note": (
                        "Dry run only: no colab CLI commands were executed and no "
                        "network/authentication was used."
                    )
                },
            )
            provenance_path = write_provenance(work_dir, provenance)
            print("Dry run OK (no colab/network calls).")
            print(f"bundle: {plan['bundle_path']}")
            print(f"bundle_sha256: {plan['bundle_sha256']}")
            print(f"bundle_manifest: {plan['bundle_manifest_path']}")
            print(f"provenance: {provenance_path}")
            print(f"safety: {json.dumps(bundle.safety, sort_keys=True)}")
            print("commands:")
            for command in plan["commands"]:
                print(f"  {render_command(command['argv'])}")
            return 0
        provenance = execute_plan(
            plan=plan,
            bundle=bundle,
            repo_root=repo_root,
            work_dir=work_dir,
            config_rel=config_rel,
            colab_bin=args.colab_bin,
            allow_unsupported_platform=args.allow_unsupported_platform,
            local_output_dir=args.local_output_dir,
            local_result_path=args.local_result,
        )
        print(f"provenance: {work_dir / 'run_provenance.json'}")
        return 0 if provenance["status"] == "succeeded" else 1
    except ColabTrainingError as error:
        print(f"error: {error}", file=sys.stderr, flush=True)
        return 2
    except Exception as error:
        print(f"unexpected error: {type(error).__name__}: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
