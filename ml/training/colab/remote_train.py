"""Remote Linux/Colab training runner for the synthetic-only WEAVE P6 workflow.

Runs inside the extracted deterministic bundle on the Colab VM:
1. verifies every bundled file against `bundle_manifest.json` (defense in depth
   after the bootstrap's archive SHA-256 check);
2. re-runs the synthetic-only dataset/manifest safety guard on the extracted
   data;
3. runs `ml/training/train_lora.py` (LoRA/QLoRA only) and streams its log;
4. optionally runs `ml/evaluation/evaluate.py` on validation and/or a synthetic
   independent eval file;
5. packages adapter/checkpoints/results/evaluation/log into `out/artifacts.tar.gz`
   and writes `out/remote_summary.json` with hashes and deterministic paths.

Usage (inside the bundle):
    python ml/training/colab/remote_train.py \
      --bundle-root /content/weave_colab/<run>/bundle \
      --work-dir /content/weave_colab/<run> \
      --out-dir /content/weave_colab/<run>/out
"""

from __future__ import annotations

import argparse
import contextlib
import gzip
import hashlib
import importlib.metadata
import io
import json
import platform
import subprocess
import sys
import tarfile
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

sys.dont_write_bytecode = True
_TRAINING_DIR = str(Path(__file__).resolve().parents[1])
if _TRAINING_DIR not in sys.path:
    sys.path.insert(0, _TRAINING_DIR)

import colab_train  # noqa: E402

PINNED_PACKAGES = (
    "torch",
    "torchvision",
    "transformers",
    "accelerate",
    "peft",
    "bitsandbytes",
    "datasets",
    "psutil",
)
EXCLUDED_DIR_NAMES = {"__pycache__"}


class RemoteTrainingError(Exception):
    """Raised when a remote verification/training/evaluation stage fails."""


class RemoteStageError(RemoteTrainingError):
    def __init__(self, stage: str, message: str) -> None:
        super().__init__(message)
        self.stage = stage


def _utc_now() -> str:
    return (
        datetime.now(UTC)
        .isoformat(timespec="seconds")
        .replace("+00:00", "Z")
    )


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _safe_rel_path(value: object) -> str:
    if not isinstance(value, str) or not value:
        raise RemoteTrainingError("bundle manifest contains an invalid file path")
    if value.startswith("/") or "\\" in value:
        raise RemoteTrainingError(f"unsafe bundle file path: {value!r}")
    if any(part == ".." for part in Path(value).parts):
        raise RemoteTrainingError(f"unsafe bundle file path: {value!r}")
    return value


def verify_expected_archive_sha256(archive_path: Path, expected: str) -> str:
    if not archive_path.is_file():
        raise RemoteTrainingError(f"bundle archive not found: {archive_path}")
    actual = _sha256_file(archive_path)
    if actual != expected:
        raise RemoteTrainingError(
            f"bundle archive sha256 mismatch: expected {expected}, got {actual}"
        )
    return actual


def verify_bundle_tree(
    bundle_root: Path, manifest_path: Path | None = None
) -> dict[str, Any]:
    """Verify every file in the extracted bundle against bundle_manifest.json."""
    root = bundle_root.resolve()
    manifest_file = (
        manifest_path.resolve()
        if manifest_path is not None
        else root / colab_train.BUNDLE_MANIFEST_NAME
    )
    if not manifest_file.is_file():
        raise RemoteTrainingError(f"bundle manifest not found: {manifest_file}")
    try:
        manifest = json.loads(manifest_file.read_text(encoding="utf-8"))
    except json.JSONDecodeError as error:
        raise RemoteTrainingError(f"bundle manifest is invalid JSON: {error}") from error
    if not isinstance(manifest, dict):
        raise RemoteTrainingError("bundle manifest must be a JSON object")
    if manifest.get("bundle_format_version") != colab_train.BUNDLE_FORMAT_VERSION:
        raise RemoteTrainingError(
            f"unsupported bundle_format_version: "
            f"{manifest.get('bundle_format_version')!r}"
        )
    files = manifest.get("files")
    if not isinstance(files, dict) or not files:
        raise RemoteTrainingError("bundle manifest has no files map")
    listed: set[str] = set()
    for rel_value, entry in sorted(files.items()):
        rel = _safe_rel_path(rel_value)
        listed.add(rel)
        if not isinstance(entry, dict):
            raise RemoteTrainingError(f"invalid manifest entry for {rel!r}")
        expected_sha = entry.get("sha256")
        expected_bytes = entry.get("bytes")
        candidate = (root / rel).resolve()
        if not candidate.is_relative_to(root):
            raise RemoteTrainingError(f"bundle path escapes root: {rel!r}")
        if not candidate.is_file() or candidate.is_symlink():
            raise RemoteTrainingError(f"bundle file missing or not regular: {rel!r}")
        data = candidate.read_bytes()
        if expected_bytes != len(data):
            raise RemoteTrainingError(
                f"bundle file size mismatch for {rel!r}: expected {expected_bytes}, "
                f"got {len(data)}"
            )
        actual_sha = _sha256_bytes(data)
        if actual_sha != expected_sha:
            raise RemoteTrainingError(
                f"bundle file hash mismatch for {rel!r}: expected {expected_sha}, "
                f"got {actual_sha}"
            )
    extras: list[str] = []
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        if any(part in EXCLUDED_DIR_NAMES for part in path.parts):
            continue
        rel = path.relative_to(root).as_posix()
        if rel == colab_train.BUNDLE_MANIFEST_NAME:
            continue
        if rel.startswith("ml/out/"):
            # Generated adapters/checkpoints/resume state live here after
            # verification and are not part of the code/data bundle manifest.
            continue
        if rel not in listed:
            extras.append(rel)
    if extras:
        raise RemoteTrainingError(
            f"bundle contains unlisted/tampered files: {extras[:5]}"
        )
    required = {
        "ml/training/train_lora.py",
        "ml/training/colab_train.py",
        "ml/training/colab/remote_train.py",
        "ml/evaluation/evaluate.py",
        "ml/inference/local_hf_adapter.py",
    }
    missing = sorted(rel for rel in required if rel not in listed)
    if missing:
        raise RemoteTrainingError(f"bundle missing required modules: {missing}")
    return manifest


def load_verified_config(
    bundle_root: Path, manifest: dict[str, Any]
) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    root = bundle_root.resolve()
    config_rel = _safe_rel_path(manifest.get("config_path"))
    config_path = (root / config_rel).resolve()
    if not config_path.is_file() or not config_path.is_relative_to(root):
        raise RemoteTrainingError(f"config not found in bundle: {config_rel}")
    config = colab_train.load_config(config_path)
    allow_nonstandard = bool(manifest.get("allow_nonstandard_eval_path", False))
    normalized = colab_train.validate_cloud_config(
        config, root, allow_nonstandard_eval_path=allow_nonstandard
    )
    if normalized["run_id"] != manifest.get("run_id"):
        raise RemoteTrainingError("config run_id does not match bundle manifest")
    if normalized["model"] != manifest.get("model"):
        raise RemoteTrainingError("config model does not match bundle manifest")
    dataset_info = colab_train.verify_dataset_safety(
        config,
        root,
        allow_nonstandard_eval_path=allow_nonstandard,
        normalized=normalized,
    )
    if dataset_info["dataset"]["version"] != manifest.get("dataset_version"):
        raise RemoteTrainingError("dataset_version does not match bundle manifest")
    if dataset_info["dataset"]["hash"] != manifest.get("dataset_hash"):
        raise RemoteTrainingError("dataset_hash does not match bundle manifest")
    return config, normalized, dataset_info


def _package_versions() -> dict[str, str | None]:
    versions: dict[str, str | None] = {}
    for name in PINNED_PACKAGES:
        try:
            versions[name] = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            versions[name] = None
    return versions


class RemoteLog:
    def __init__(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        self.path = path
        self._handle = path.open("w", encoding="utf-8", newline="\n")

    def line(self, text: str = "") -> None:
        print(text, flush=True)
        self._handle.write(text + "\n")
        self._handle.flush()

    def emit_json(self, value: object) -> None:
        self.line(json.dumps(value, sort_keys=True))

    def close(self) -> None:
        with contextlib.suppress(OSError):
            self._handle.close()


def run_streamed(
    command: list[str], *, cwd: Path, log: RemoteLog, stage: str
) -> None:
    log.line(f"$ {colab_train.render_command(command)}")
    started = time.perf_counter()
    try:
        process = subprocess.Popen(
            command,
            cwd=str(cwd),
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
    except OSError as error:
        raise RemoteStageError(stage, f"failed to start {command[0]!r}: {error}") from error
    assert process.stdout is not None
    for line in process.stdout:
        log.line(line.rstrip("\n"))
    returncode = process.wait()
    elapsed = time.perf_counter() - started
    log.line(f"[{stage} exit {returncode} in {elapsed:.2f}s]")
    if returncode != 0:
        raise RemoteStageError(
            stage, f"{stage} failed with exit code {returncode}"
        )


def write_artifacts_tar_gz(
    output_dir: Path,
    archive_path: Path,
    *,
    extra_files: dict[str, bytes] | None = None,
    exclude_dirs: tuple[str, ...] = (),
    exclude_names: tuple[str, ...] = (),
) -> dict[str, Any]:
    """Package output_dir contents plus extra files into a deterministic tar.gz."""
    output_dir = output_dir.resolve()
    entries: dict[str, bytes] = {}
    if output_dir.is_dir():
        for path in sorted(output_dir.rglob("*")):
            if not path.is_file():
                continue
            if path.is_symlink():
                raise RemoteTrainingError(
                    f"refusing to package symlink: {path.relative_to(output_dir)}"
                )
            if any(part in EXCLUDED_DIR_NAMES for part in path.parts):
                continue
            rel = path.relative_to(output_dir).as_posix()
            if rel == archive_path.name:
                continue
            if path.name in exclude_names:
                continue
            if any(
                rel == excluded or rel.startswith(excluded + "/")
                for excluded in exclude_dirs
            ):
                continue
            entries[rel] = path.read_bytes()
    for rel, data in (extra_files or {}).items():
        safe_rel = _safe_rel_path(rel)
        entries[safe_rel] = data
    buffer = io.BytesIO()
    with gzip.GzipFile(
        filename="", mode="wb", fileobj=buffer, compresslevel=9, mtime=0
    ) as gz, tarfile.open(fileobj=gz, mode="w", format=tarfile.GNU_FORMAT) as tar:
        for name in sorted(entries):
            data = entries[name]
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
    data_bytes = buffer.getvalue()
    archive_path.parent.mkdir(parents=True, exist_ok=True)
    archive_path.write_bytes(data_bytes)
    return {
        "path": str(archive_path.resolve()),
        "filename": archive_path.name,
        "sha256": _sha256_bytes(data_bytes),
        "bytes": len(data_bytes),
        "files": sorted(entries),
    }


def _evaluation_summary(report: dict[str, Any]) -> dict[str, Any]:
    return {
        "dataset": report.get("dataset"),
        "adapter": report.get("adapter"),
        "metrics": report.get("metrics"),
        "gates": report.get("gates"),
        "creative_diagnostics": report.get("creative_diagnostics"),
        "prompt_template_version": report.get("prompt_template_version"),
        "deterministic_emitter": report.get("deterministic_emitter"),
        "report_version": report.get("report_version"),
    }


def _resolve_eval_dtype(requested: str, training_summary: dict[str, Any]) -> str:
    lowered = requested.lower()
    if lowered == "auto":
        dtype = str(training_summary.get("dtype") or "float16").lower()
        return "bfloat16" if dtype in {"bfloat16", "bf16"} else "float16"
    if lowered in {"bf16", "bfloat16"}:
        return "bfloat16"
    return "float16"


def _write_summary(out_dir: Path, summary: dict[str, Any]) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / "remote_summary.json"
    path.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return path


def run_remote(args: argparse.Namespace) -> int:
    bundle_root = Path(args.bundle_root).resolve()
    work_dir = Path(args.work_dir).resolve()
    out_dir = Path(args.out_dir).resolve() if args.out_dir else work_dir / "out"
    out_dir.mkdir(parents=True, exist_ok=True)
    log_path = Path(args.run_log).resolve() if args.run_log else out_dir / "run.log"
    log_path.parent.mkdir(parents=True, exist_ok=True)
    log = RemoteLog(log_path)
    run_id = "unknown"
    started_at = _utc_now()
    output_dir = bundle_root / "ml" / "out" / "unknown"
    summary: dict[str, Any] = {
        "status": "failed",
        "stage": "verify",
        "run_id": run_id,
        "started_at": started_at,
    }
    try:
        log.line(f"WEAVE_REMOTE_START run_id={run_id} bundle_root={bundle_root}")
        if args.expected_bundle_sha256:
            archive = work_dir / "bundle.tar.gz"
            if archive.is_file():
                verify_expected_archive_sha256(archive, args.expected_bundle_sha256)
                log.line(f"bundle archive sha256 verified: {args.expected_bundle_sha256}")
        manifest = verify_bundle_tree(bundle_root)
        manifest_sha = (
            _sha256_file(bundle_root / colab_train.BUNDLE_MANIFEST_NAME)
        )
        run_id = str(manifest.get("run_id"))
        summary["run_id"] = run_id
        summary["bundle_manifest_sha256"] = manifest_sha
        summary["bundle_sha256"] = args.expected_bundle_sha256
        log.line(f"bundle tree verified: {len(manifest['files'])} files")
        _config, normalized, dataset_info = load_verified_config(bundle_root, manifest)
        if normalized["run_id"] != run_id:
            raise RemoteTrainingError("config run_id mismatch")
        output_dir = bundle_root / normalized["output_dir"]
        output_dir.mkdir(parents=True, exist_ok=True)
        summary.update(
            {
                "model": normalized["model"],
                "config_path": manifest["config_path"],
                "dataset": dataset_info["dataset"],
                "safety": dataset_info["safety"],
                "evaluation_data": dataset_info.get("independent_eval"),
                "packages": _package_versions(),
                "python": platform.python_version(),
                "platform": platform.platform(),
                "gpu": _gpu_name(),
            }
        )
        log.line(
            f"config valid: run_id={run_id} model={normalized['model']} "
            f"dataset={dataset_info['dataset']['version']} "
            f"hash={dataset_info['dataset']['hash']}"
        )
        log.line(
            "safety guard passed: synthetic_only=true "
            f"records={json.dumps(dataset_info['safety']['record_counts'], sort_keys=True)}"
        )

        summary["stage"] = "training"
        train_result_out = out_dir / "training_result.json"
        train_command = [
            sys.executable,
            str(bundle_root / "ml" / "training" / "train_lora.py"),
            "--config",
            str(bundle_root / manifest["config_path"]),
            "--result",
            str(train_result_out),
        ]
        if args.resume_checkpoint is not None:
            train_command.extend(
                ["--resume-checkpoint", str(args.resume_checkpoint.resolve())]
            )
            summary["resume_checkpoint"] = str(args.resume_checkpoint.resolve())
        run_streamed(train_command, cwd=bundle_root, log=log, stage="training")
        training_result_path = output_dir / "training_result.json"
        if not train_result_out.is_file() and training_result_path.is_file():
            train_result_out.write_bytes(training_result_path.read_bytes())
        if not train_result_out.is_file():
            raise RemoteStageError(
                "training", "training finished without writing training_result.json"
            )
        training_result = json.loads(train_result_out.read_text(encoding="utf-8"))
        summary["training_result"] = {
            "filename": "training_result.json",
            "sha256": _sha256_file(train_result_out),
            "records_used": training_result.get("train_records_used"),
            "steps_completed": training_result.get("steps_completed"),
            "stopped_early": training_result.get("stopped_early"),
            "best_val_loss": training_result.get("best_val_loss"),
            "best_step": training_result.get("best_step"),
            "selected_adapter": training_result.get("selected_adapter"),
            "selected_adapter_dir": training_result.get("selected_adapter_dir"),
        }
        adapter_rel = training_result.get("selected_adapter_dir") or training_result.get(
            "adapter_dir"
        )
        if not isinstance(adapter_rel, str) or not adapter_rel:
            raise RemoteStageError("training", "training result lacks adapter_dir")
        adapter_path = (bundle_root / adapter_rel).resolve()
        if not adapter_path.is_dir() or not adapter_path.is_relative_to(bundle_root):
            raise RemoteStageError("training", f"adapter directory missing: {adapter_rel}")
        summary["selected_adapter_dir"] = adapter_rel

        # Preserve the trained adapter/result before the slower generation
        # evaluation starts, so a Colab session loss during evaluation does not
        # throw away training. The host recovery poller downloads this as soon
        # as it appears.
        snapshot_path = out_dir / "training_artifacts.tar.gz"
        snapshot = write_artifacts_tar_gz(
            output_dir,
            snapshot_path,
            exclude_dirs=("checkpoints", "evaluation"),
        )
        summary["training_artifacts"] = snapshot
        log.line(f"WEAVE_TRAINING_ARTIFACTS={snapshot_path}")
        log.line(f"WEAVE_TRAINING_ARTIFACTS_SHA256={snapshot['sha256']}")

        evaluation_reports: dict[str, Any] = {}
        if not args.skip_eval:
            summary["stage"] = "evaluation"
            evaluation_cfg = normalized["evaluation"]
            eval_dir = output_dir / "evaluation"
            eval_dir.mkdir(parents=True, exist_ok=True)
            eval_dtype = _resolve_eval_dtype(
                str(evaluation_cfg.get("dtype", "auto")), training_result
            )
            jobs: list[tuple[str, str, str, int]] = []
            if evaluation_cfg["run_validation"]:
                jobs.append(
                    (
                        "validation",
                        normalized["validation_data"],
                        str(eval_dir / "validation.json"),
                        int(evaluation_cfg["validation_limit"]),
                    )
                )
            if evaluation_cfg["run_independent_eval"]:
                if not evaluation_cfg.get("dataset"):
                    raise RemoteStageError(
                        "evaluation", "run_independent_eval requires evaluation.dataset"
                    )
                jobs.append(
                    (
                        "independent_eval",
                        str(evaluation_cfg["dataset"]),
                        str(eval_dir / "independent_eval.json"),
                        int(evaluation_cfg["independent_eval_limit"]),
                    )
                )
            for name, dataset_rel, report_path, limit in jobs:
                command = [
                    sys.executable,
                    str(bundle_root / "ml" / "evaluation" / "evaluate.py"),
                    "--adapter",
                    "local-hf",
                    "--model",
                    normalized["model"],
                    "--adapter-path",
                    str(adapter_path),
                    "--dataset",
                    str(bundle_root / dataset_rel),
                    "--output",
                    report_path,
                    "--device",
                    "cuda",
                    "--dtype",
                    eval_dtype,
                    "--max-new-tokens",
                    str(evaluation_cfg["max_new_tokens"]),
                    "--timeout-seconds",
                    str(evaluation_cfg["timeout_seconds"]),
                ]
                if limit > 0:
                    command.extend(["--limit", str(limit)])
                if evaluation_cfg["load_in_4bit"]:
                    command.append("--load-in-4bit")
                run_streamed(command, cwd=bundle_root, log=log, stage=f"evaluation:{name}")
                report_file = Path(report_path)
                if not report_file.is_file():
                    raise RemoteStageError(
                        "evaluation", f"{name} report missing: {report_file}"
                    )
                report = json.loads(report_file.read_text(encoding="utf-8"))
                evaluation_reports[name] = {
                    "report": f"evaluation/{report_file.name}",
                    "sha256": _sha256_file(report_file),
                    "dataset": dataset_rel,
                    "limit": limit,
                    "load_in_4bit": evaluation_cfg["load_in_4bit"],
                    "dtype": eval_dtype,
                    "summary": _evaluation_summary(report),
                }
            summary["evaluation"] = evaluation_reports

        summary["stage"] = "package"
        context_bytes = (
            json.dumps(
                {
                    "run_id": run_id,
                    "model": normalized["model"],
                    "config_path": manifest["config_path"],
                    "dataset": dataset_info["dataset"],
                    "bundle_manifest_sha256": manifest_sha,
                    "bundle_sha256": args.expected_bundle_sha256,
                    "prompt_template_version": colab_train.PROMPT_TEMPLATE_VERSION,
                },
                indent=2,
                sort_keys=True,
            )
            + "\n"
        ).encode("utf-8")
        extra_files = {"remote_context.json": context_bytes}
        try:
            if log_path.is_file():
                extra_files[log_path.name] = log_path.read_bytes()
        except OSError:
            pass
        artifacts_path = out_dir / "artifacts.tar.gz"
        artifacts = write_artifacts_tar_gz(
            output_dir,
            artifacts_path,
            extra_files=extra_files,
            exclude_names=("checkpoint_state.pt",),
        )
        summary["artifacts"] = artifacts
        summary["stage"] = "complete"
        summary["status"] = "succeeded"
        summary["finished_at"] = _utc_now()
        summary_path = _write_summary(out_dir, summary)
        log.line("WEAVE_REMOTE_STATUS=succeeded")
        log.line(f"WEAVE_ARTIFACT_TAR={artifacts_path}")
        log.line(f"WEAVE_ARTIFACT_SHA256={artifacts['sha256']}")
        log.line(f"WEAVE_REMOTE_SUMMARY={summary_path}")
        log.line(f"WEAVE_RUN_LOG={log_path}")
        return 0
    except BaseException as error:
        stage = getattr(error, "stage", summary.get("stage", "unknown"))
        message = f"{type(error).__name__}: {error}"
        summary["status"] = "failed"
        summary["stage"] = stage
        summary["error"] = message
        summary["finished_at"] = _utc_now()
        try:
            if output_dir.is_dir() and any(output_dir.rglob("*")):
                artifacts_path = out_dir / "artifacts.tar.gz"
                summary["artifacts"] = write_artifacts_tar_gz(
                    output_dir,
                    artifacts_path,
                    extra_files={},
                    exclude_names=("checkpoint_state.pt",),
                )
        except Exception:
            pass
        summary_path = _write_summary(out_dir, summary)
        log.line(f"WEAVE_REMOTE_STATUS=failed stage={stage}")
        log.line(f"WEAVE_ERROR={message}")
        log.line(f"WEAVE_REMOTE_SUMMARY={summary_path}")
        log.line(f"WEAVE_RUN_LOG={log_path}")
        return 1
    finally:
        log.close()


def _gpu_name() -> str | None:
    try:
        import torch

        if torch.cuda.is_available():
            return str(torch.cuda.get_device_name(0))
    except Exception:
        return None
    return None


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle-root", type=Path, required=True)
    parser.add_argument("--work-dir", type=Path, required=True)
    parser.add_argument("--out-dir", type=Path, default=None)
    parser.add_argument("--expected-bundle-sha256", default=None)
    parser.add_argument("--run-log", type=Path, default=None)
    parser.add_argument("--skip-eval", action="store_true")
    parser.add_argument("--resume-checkpoint", type=Path, default=None)
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    return run_remote(_parse_args(argv))


if __name__ == "__main__":
    raise SystemExit(main())
