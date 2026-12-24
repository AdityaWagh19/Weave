"""Generated per-run Colab evaluation bootstrap (template).

Host-side `ml/training/colab_eval.py` replaces `__EVAL_RUN_SPEC_JSON__` with a
canonical JSON object and transmits this file to the Colab kernel with
`colab exec -s NAME -f remote_eval_bootstrap.py`.

The bootstrap:
1. verifies the uploaded deterministic code/dataset bundle SHA-256, extracts it
   safely, verifies every bundle file and re-runs the synthetic-only data guard;
2. verifies and extracts the uploaded trained LoRA/QLoRA adapter archive;
3. runs `ml/evaluation/evaluate.py` for the configured validation and/or
   independent-eval jobs, streaming to `out/eval_run.log`;
4. packages reports/log into `out/artifacts.tar.gz` and writes
   `out/remote_summary.json` with hashes.
"""

from __future__ import annotations

import hashlib
import json
import shlex
import shutil
import subprocess
import sys
import tarfile
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

_RUN_SPEC_JSON = r'''__EVAL_RUN_SPEC_JSON__'''
RUN_SPEC = json.loads(_RUN_SPEC_JSON)


class EvalStageError(Exception):
    def __init__(self, stage: str, message: str) -> None:
        super().__init__(message)
        self.stage = stage


def _utc_now() -> str:
    return (
        datetime.now(UTC)
        .isoformat(timespec="seconds")
        .replace("+00:00", "Z")
    )


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _safe_extract(archive: Path, destination: Path) -> None:
    if destination.exists():
        shutil.rmtree(destination)
    destination.mkdir(parents=True, exist_ok=True)
    root = destination.resolve()
    with tarfile.open(archive, "r:gz") as tar:
        for member in tar.getmembers():
            if member.isdir():
                continue
            if not member.isfile():
                raise SystemExit(f"archive contains non-regular member: {member.name!r}")
            name = member.name
            if name.startswith("/") or "\\" in name:
                raise SystemExit(f"unsafe archive member path: {name!r}")
            if any(part == ".." for part in Path(name).parts):
                raise SystemExit(f"unsafe archive member path: {name!r}")
            target = (root / name).resolve()
            if not target.is_relative_to(root):
                raise SystemExit(f"archive member escapes extraction root: {name!r}")
            extracted = tar.extractfile(member)
            if extracted is None:
                raise SystemExit(f"could not read archive member: {name!r}")
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(extracted.read())


def _check_archive(archive: Path, expected_sha: str, label: str) -> str:
    if not archive.is_file():
        raise EvalStageError("bootstrap", f"uploaded {label} not found at {archive}")
    actual = _sha256_file(archive)
    if actual != expected_sha:
        raise EvalStageError(
            "bootstrap",
            f"{label} sha256 mismatch: expected {expected_sha}, got {actual}",
        )
    return actual


def run_eval(spec: dict[str, Any]) -> int:
    run_id = str(spec["run_id"])
    work_dir = Path(str(spec["remote_work_dir"])).resolve()
    out_dir = work_dir / "out"
    out_dir.mkdir(parents=True, exist_ok=True)
    stage_dir = work_dir / "eval_stage"
    stage_dir.mkdir(parents=True, exist_ok=True)
    log_path = out_dir / "eval_run.log"
    summary: dict[str, Any] = {
        "status": "failed",
        "mode": "eval",
        "stage": "bootstrap",
        "run_id": run_id,
        "started_at": _utc_now(),
    }
    _log_handle = log_path.open("w", encoding="utf-8", newline="\n")

    def log_line(text: str = "") -> None:
        print(text, flush=True)
        _log_handle.write(text + "\n")
        _log_handle.flush()

    try:
        bundle_path = Path(str(spec["remote_bundle_path"]))
        adapter_archive = Path(str(spec["remote_adapter_path"]))
        _check_archive(bundle_path, str(spec["bundle_sha256"]), "bundle")
        _check_archive(adapter_archive, str(spec["adapter_sha256"]), "adapter archive")
        bundle_root = work_dir / "eval_bundle"
        adapter_dir = work_dir / "adapter"
        _safe_extract(bundle_path, bundle_root)
        _safe_extract(adapter_archive, adapter_dir)
        if not (adapter_dir / "adapter_config.json").is_file():
            raise EvalStageError(
                "adapter", "adapter archive is missing adapter_config.json"
            )
        if not (
            (adapter_dir / "adapter_model.safetensors").is_file()
            or (adapter_dir / "adapter_model.bin").is_file()
        ):
            raise EvalStageError(
                "adapter", "adapter archive is missing adapter_model weights"
            )
        frontend_path_value = spec.get("frontend_prompts_path")
        frontend_file_path: Path | None = None
        if frontend_path_value:
            frontend_file_path = Path(str(frontend_path_value))
            if not frontend_file_path.is_file():
                raise EvalStageError(
                    "frontend",
                    f"uploaded frontend prompts not found at {frontend_file_path}",
                )
            actual_frontend_sha = _sha256_file(frontend_file_path)
            expected_frontend_sha = str(spec.get("frontend_prompts_sha256") or "")
            if expected_frontend_sha and actual_frontend_sha != expected_frontend_sha:
                raise EvalStageError(
                    "frontend",
                    "frontend prompts sha256 mismatch: expected "
                    f"{expected_frontend_sha}, got {actual_frontend_sha}",
                )
            log_line(f"frontend prompts verified sha256={actual_frontend_sha}")
            summary["frontend_prompts_path"] = str(frontend_file_path)
            summary["frontend_prompts_sha256"] = actual_frontend_sha

        sys.path.insert(0, str(bundle_root / "ml" / "training" / "colab"))
        sys.path.insert(0, str(bundle_root / "ml" / "training"))
        import remote_train  # type: ignore[import-not-found]

        manifest = remote_train.verify_bundle_tree(bundle_root)
        manifest_sha = _sha256_file(bundle_root / "bundle_manifest.json")
        _config, normalized, dataset_info = remote_train.load_verified_config(
            bundle_root, manifest
        )
        if normalized["run_id"] != run_id:
            raise EvalStageError(
                "verify",
                f"config run_id {normalized['run_id']!r} != spec run_id {run_id!r}",
            )
        log_line(f"bundle verified: {len(manifest['files'])} files")
        log_line(
            "safety guard passed: synthetic_only=true "
            f"records={json.dumps(dataset_info['safety']['record_counts'], sort_keys=True)}"
        )

        model_id = str(normalized["model"])
        log_line(f"caching base model files for offline evaluation: {model_id}")
        try:
            from huggingface_hub import snapshot_download  # type: ignore[import-not-found]
        except ImportError as error:
            raise EvalStageError(
                "model_cache", "huggingface_hub is unavailable in the eval runtime"
            ) from error
        try:
            snapshot_download(repo_id=model_id)
        except Exception as error:
            raise EvalStageError(
                "model_cache",
                f"could not cache base model {model_id!r}: {error}",
            ) from error
        log_line(f"base model cache ready: {model_id}")

        evaluation_cfg = normalized["evaluation"]
        jobs: list[tuple[str, str, Path, int]] = []
        if evaluation_cfg["run_validation"]:
            jobs.append(
                (
                    "validation",
                    str(normalized["validation_data"]),
                    stage_dir / "evaluation" / "validation.json",
                    int(evaluation_cfg["validation_limit"]),
                )
            )
        if evaluation_cfg["run_independent_eval"]:
            if not evaluation_cfg.get("dataset"):
                raise EvalStageError(
                    "evaluation", "run_independent_eval requires evaluation.dataset"
                )
            jobs.append(
                (
                    "independent_eval",
                    str(evaluation_cfg["dataset"]),
                    stage_dir / "evaluation" / "independent_eval.json",
                    int(evaluation_cfg["independent_eval_limit"]),
                )
            )
        if not jobs:
            raise EvalStageError("evaluation", "config has no evaluation jobs")

        eval_dtype = str(spec.get("eval_dtype") or "float16")
        max_new_tokens = int(evaluation_cfg["max_new_tokens"])
        state_paths = {
            str(key): str(value)
            for key, value in (spec.get("state_paths") or {}).items()
        }
        resume_states = {str(name) for name in (spec.get("resume_states") or [])}
        reports: dict[str, Any] = {}
        summary["stage"] = "evaluation"
        summary["dataset"] = dataset_info["dataset"]
        summary["safety"] = dataset_info["safety"]
        summary["manifest_sha256"] = manifest_sha
        summary["bundle_sha256"] = str(spec["bundle_sha256"])
        summary["adapter_archive_sha256"] = str(spec["adapter_sha256"])
        summary["model"] = normalized["model"]
        summary["packages"] = remote_train._package_versions()
        summary["python"] = __import__("platform").python_version()
        summary["platform"] = __import__("platform").platform()
        summary["gpu"] = remote_train._gpu_name()
        for name, dataset_rel, report_path, limit in jobs:
            report_path.parent.mkdir(parents=True, exist_ok=True)
            command = [
                sys.executable,
                str(bundle_root / "ml" / "evaluation" / "evaluate.py"),
                "--adapter",
                "local-hf",
                "--model",
                normalized["model"],
                "--adapter-path",
                str(adapter_dir),
                "--dataset",
                str(bundle_root / dataset_rel),
                "--output",
                str(report_path),
                "--device",
                "cuda",
                "--dtype",
                eval_dtype,
                "--max-new-tokens",
                str(max_new_tokens),
                "--timeout-seconds",
                str(evaluation_cfg["timeout_seconds"]),
            ]
            if frontend_file_path is not None:
                command.extend(["--frontend-prompts", str(frontend_file_path)])
            if limit > 0:
                command.extend(["--limit", str(limit)])
            if evaluation_cfg["load_in_4bit"]:
                command.append("--load-in-4bit")
            state_path: Path | None = None
            if name in state_paths:
                state_path = work_dir / state_paths[name]
                state_path.parent.mkdir(parents=True, exist_ok=True)
                command.extend(["--save-state", str(state_path)])
                if name in resume_states:
                    if not state_path.is_file():
                        raise EvalStageError(
                            f"evaluation:{name}",
                            f"resume state requested but missing: {state_path}",
                        )
                    command.extend(["--resume-state", str(state_path)])
                    log_line(f"resuming evaluation:{name} from {state_path}")
            log_line(f"$ {shlex.join(command)}")
            process = subprocess.Popen(
                command,
                cwd=str(bundle_root),
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding="utf-8",
                errors="replace",
            )
            assert process.stdout is not None
            for line in process.stdout:
                log_line(line.rstrip("\n"))
            returncode = process.wait()
            log_line(f"[evaluation:{name} exit {returncode}]")
            if returncode != 0:
                raise EvalStageError(
                    f"evaluation:{name}",
                    f"evaluate.py failed with exit code {returncode}",
                )
            if not report_path.is_file():
                raise EvalStageError(
                    f"evaluation:{name}", f"evaluation report missing: {report_path}"
                )
            report = json.loads(report_path.read_text(encoding="utf-8"))
            reports[name] = {
                "report": f"evaluation/{report_path.name}",
                "sha256": _sha256_file(report_path),
                "dataset": dataset_rel,
                "limit": limit,
                "load_in_4bit": evaluation_cfg["load_in_4bit"],
                "dtype": eval_dtype,
                "state_path": state_paths.get(name),
                "resumed": name in resume_states,
                "summary": remote_train._evaluation_summary(report),
            }

        summary["stage"] = "package"
        context_bytes = (
            json.dumps(
                {
                    "run_id": run_id,
                    "model": normalized["model"],
                    "bundle_sha256": str(spec["bundle_sha256"]),
                    "bundle_manifest_sha256": manifest_sha,
                    "adapter_archive_sha256": str(spec["adapter_sha256"]),
                    "prompt_template_version": remote_train.colab_train.PROMPT_TEMPLATE_VERSION,
                },
                indent=2,
                sort_keys=True,
            )
            + "\n"
        ).encode("utf-8")
        extra_files = {
            "eval_run.log": log_path.read_bytes(),
            "eval_context.json": context_bytes,
        }
        artifacts_path = out_dir / "artifacts.tar.gz"
        artifacts = remote_train.write_artifacts_tar_gz(
            stage_dir, artifacts_path, extra_files=extra_files
        )
        summary["reports"] = reports
        summary["artifacts"] = artifacts
        summary["stage"] = "complete"
        summary["status"] = "succeeded"
        summary["finished_at"] = _utc_now()
        summary_path = out_dir / "remote_summary.json"
        summary_path.write_text(
            json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )
        log_line("WEAVE_EVAL_STATUS=succeeded")
        log_line(f"WEAVE_ARTIFACT_TAR={artifacts_path}")
        log_line(f"WEAVE_ARTIFACT_SHA256={artifacts['sha256']}")
        log_line(f"WEAVE_REMOTE_SUMMARY={summary_path}")
        return 0
    except BaseException as error:
        stage = getattr(error, "stage", summary.get("stage", "unknown"))
        summary["status"] = "failed"
        summary["stage"] = stage
        summary["error"] = f"{type(error).__name__}: {error}"
        summary["finished_at"] = _utc_now()
        try:
            if stage_dir.is_dir() and any(stage_dir.rglob("*")):
                artifacts_path = out_dir / "artifacts.tar.gz"
                summary["artifacts"] = remote_train.write_artifacts_tar_gz(
                    stage_dir, artifacts_path, extra_files={}
                )
        except Exception:
            pass
        try:
            summary_path = out_dir / "remote_summary.json"
            summary_path.write_text(
                json.dumps(summary, indent=2, sort_keys=True) + "\n",
                encoding="utf-8",
            )
        except OSError:
            pass
        log_line(f"WEAVE_EVAL_STATUS=failed stage={stage}")
        log_line(f"WEAVE_EVAL_ERROR={summary['error']}")
        return 1
    finally:
        _log_handle.close()


if __name__ == "__main__":
    raise SystemExit(run_eval(RUN_SPEC))
