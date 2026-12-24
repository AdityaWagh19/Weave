# ruff: noqa: E501
"""Kaggle batch evaluation kernel for WEAVE P6 synthetic-only experiments.

Generated per-run from a spec by the host-side orchestrator. The kernel:
1. verifies asset hashes and extracts the deterministic code/dataset bundle and
   trained adapter;
2. installs the pinned runtime requirements and caches the base model;
3. runs configured evaluation jobs in parallel, one per visible T4 GPU;
4. writes reports, logs and a hash-verified summary to /kaggle/working.
"""

from __future__ import annotations

import hashlib
import json
import os
import platform
import shutil
import subprocess
import sys
import tarfile
import threading
import time
import traceback
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

_RUN_SPEC_JSON = r'''__RUN_SPEC_JSON__'''
RUN_SPEC: dict[str, Any] = json.loads(_RUN_SPEC_JSON)
WORK_DIR = Path("/kaggle/working")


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


def _log(message: str) -> None:
    print(f"[kaggle-eval] {message}", flush=True)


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
                raise RuntimeError(
                    f"archive contains non-regular member: {member.name!r}"
                )
            name = member.name
            if name.startswith("/") or "\\" in name:
                raise RuntimeError(f"unsafe archive member path: {name!r}")
            if any(part == ".." for part in Path(name).parts):
                raise RuntimeError(f"unsafe archive member path: {name!r}")
            target = (root / name).resolve()
            if not target.is_relative_to(root):
                raise RuntimeError(
                    f"archive member escapes extraction root: {name!r}"
                )
            handle = tar.extractfile(member)
            if handle is None:
                raise RuntimeError(f"could not read archive member: {name!r}")
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(handle.read())


def _find_assets() -> Path:
    deadline = time.monotonic() + 120.0
    while True:
        candidates: list[Path] = []
        configured = RUN_SPEC.get("asset_dir")
        if configured:
            candidates.append(Path(str(configured)))
        candidates.extend(Path("/kaggle/input").rglob("asset_manifest.json"))
        for manifest in candidates:
            if manifest.name == "asset_manifest.json":
                manifest_path = manifest
            else:
                manifest_path = manifest / "asset_manifest.json"
            if manifest_path.is_file():
                return manifest_path.parent
        if time.monotonic() >= deadline:
            entries = []
            try:
                entries = [str(p) for p in sorted(Path("/kaggle/input").glob("**/*"))[:30]]
            except OSError as error:
                entries = [f"list error: {error}"]
            raise RuntimeError(
                "asset_manifest.json not found under /kaggle/input; entries="
                + json.dumps(entries)
            )
        _log("waiting for /kaggle/input dataset mount...")
        time.sleep(2.0)


def _verify_asset(asset_dir: Path, manifest: dict[str, Any]) -> None:
    required = (
        ("bundle_file", "bundle_sha256"),
        ("adapter_file", "adapter_sha256"),
        ("frontend_file", "frontend_sha256"),
    )
    for file_key, sha_key in required:
        path = asset_dir / str(manifest[file_key])
        expected = str(manifest[sha_key])
        if not path.is_file():
            raise RuntimeError(f"asset missing: {path}")
        actual = _sha256_file(path)
        if actual != expected:
            raise RuntimeError(
                f"asset sha256 mismatch for {path.name}: expected {expected}, got {actual}"
            )
        _log(f"verified {path.name} sha256={actual}")


def _start_job(
    *,
    bundle_root: Path,
    adapter_dir: Path,
    model_id: str,
    job: dict[str, Any],
    log_path: Path,
) -> tuple[subprocess.Popen[str], threading.Thread, dict[str, Any]]:
    name = str(job["name"])
    output_path = WORK_DIR / str(job["output"])
    output_path.parent.mkdir(parents=True, exist_ok=True)
    command = [
        sys.executable,
        str(bundle_root / "ml" / "evaluation" / "evaluate.py"),
        "--adapter",
        "local-hf",
        "--model",
        model_id,
        "--adapter-path",
        str(adapter_dir),
        "--dataset",
        str(bundle_root / str(job["dataset"])),
        "--output",
        str(output_path),
        "--device",
        "cuda",
        "--dtype",
        str(RUN_SPEC.get("eval_dtype", "float16")),
        "--max-new-tokens",
        str(RUN_SPEC["max_new_tokens"]),
        "--timeout-seconds",
        str(RUN_SPEC["timeout_seconds"]),
        "--limit",
        str(job["limit"]),
        "--frontend-prompts",
        str(WORK_DIR / "frontend_prompts.json"),
    ]
    if RUN_SPEC.get("load_in_4bit", True):
        command.append("--load-in-4bit")
    env = os.environ.copy()
    env["CUDA_VISIBLE_DEVICES"] = str(job["gpu"])
    env["PYTHONUNBUFFERED"] = "1"
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    _log(f"starting job {name}: {job['dataset']} limit={job['limit']} gpu={job['gpu']}")
    process = subprocess.Popen(
        command,
        cwd=str(bundle_root),
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=env,
    )

    def stream() -> None:
        log_path.parent.mkdir(parents=True, exist_ok=True)
        with log_path.open("w", encoding="utf-8", newline="\n") as log_handle:
            assert process.stdout is not None
            for line in process.stdout:
                log_handle.write(line)
                log_handle.flush()
                print(f"[{name}] {line.rstrip()}", flush=True)

    thread = threading.Thread(target=stream, daemon=True)
    thread.start()
    metadata = {
        "name": name,
        "command": command,
        "output_file": output_path.name,
        "log_file": log_path.name,
        "started_at": _utc_now(),
        "limit": job["limit"],
        "dataset": job["dataset"],
        "gpu": job["gpu"],
    }
    return process, thread, metadata


def main() -> int:
    started_at = _utc_now()
    start_time = time.perf_counter()
    summary: dict[str, Any] = {
        "status": "failed",
        "run_id": RUN_SPEC.get("run_id"),
        "started_at": started_at,
        "python": sys.version,
        "platform": platform.platform(),
        "jobs": {},
    }
    log_handle = None
    try:
        asset_dir = _find_assets()
        asset_manifest = json.loads(
            (asset_dir / "asset_manifest.json").read_text(encoding="utf-8")
        )
        if asset_manifest.get("synthetic_only") is not True:
            raise RuntimeError("asset manifest is not marked synthetic_only=true")
        _verify_asset(asset_dir, asset_manifest)
        if str(asset_manifest.get("run_id")) != str(RUN_SPEC.get("run_id")):
            raise RuntimeError("asset manifest run_id does not match run spec")
        summary["asset_manifest"] = asset_manifest
        summary["asset_dir"] = str(asset_dir)

        bundle_root = WORK_DIR / "bundle"
        adapter_dir = WORK_DIR / "adapter"
        _safe_extract(asset_dir / str(asset_manifest["bundle_file"]), bundle_root)
        _safe_extract(asset_dir / str(asset_manifest["adapter_file"]), adapter_dir)
        if not (adapter_dir / "adapter_config.json").is_file():
            raise RuntimeError("extracted adapter lacks adapter_config.json")

        sys.path.insert(0, str(bundle_root / "ml" / "training" / "colab"))
        sys.path.insert(0, str(bundle_root / "ml" / "training"))
        import remote_train  # type: ignore[import-not-found]

        manifest = remote_train.verify_bundle_tree(bundle_root)
        _config, normalized, dataset_info = remote_train.load_verified_config(
            bundle_root, manifest
        )
        if str(normalized["run_id"]) != str(RUN_SPEC["run_id"]):
            raise RuntimeError(
                f"bundle run_id {normalized['run_id']!r} != spec run_id {RUN_SPEC['run_id']!r}"
            )
        summary["bundle_manifest_sha256"] = _sha256_file(
            bundle_root / "bundle_manifest.json"
        )
        summary["dataset"] = dataset_info["dataset"]
        summary["safety"] = dataset_info["safety"]
        _log(
            "bundle verified; safety synthetic_only=true records="
            + json.dumps(dataset_info["safety"]["record_counts"], sort_keys=True)
        )

        requirements_path = bundle_root / str(RUN_SPEC["requirements_file"])
        _log(f"installing pinned requirements from {requirements_path.name}")
        install = subprocess.run(
            [
                sys.executable,
                "-m",
                "pip",
                "install",
                "--quiet",
                "--no-input",
                "--progress-bar",
                "off",
                "-r",
                str(requirements_path),
            ],
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=False,
        )
        (WORK_DIR / "pip-install.log").write_text(
            install.stdout or "", encoding="utf-8", newline="\n"
        )
        if install.returncode != 0:
            raise RuntimeError(
                f"pip install failed rc={install.returncode}: {(install.stdout or '')[-1000:]}"
            )
        _log("pinned requirements installed")

        model_id = str(normalized["model"])
        _log(f"caching base model for offline evaluation: {model_id}")
        from huggingface_hub import snapshot_download  # type: ignore[import-not-found]

        snapshot_download(repo_id=model_id)
        _log("base model cache ready")

        shutil.copyfile(
            asset_dir / str(asset_manifest["frontend_file"]),
            WORK_DIR / "frontend_prompts.json",
        )
        logs_dir = WORK_DIR / "logs"
        logs_dir.mkdir(parents=True, exist_ok=True)
        running: list[tuple[dict[str, Any], subprocess.Popen[str], threading.Thread, dict[str, Any]]] = []
        for job in RUN_SPEC["jobs"]:
            process, thread, metadata = _start_job(
                bundle_root=bundle_root,
                adapter_dir=adapter_dir,
                model_id=model_id,
                job=job,
                log_path=logs_dir / f"{job['name']}.log",
            )
            running.append((job, process, thread, metadata))

        all_ok = True
        for job, process, thread, metadata in running:
            returncode = process.wait()
            thread.join(timeout=10)
            metadata["returncode"] = returncode
            metadata["finished_at"] = _utc_now()
            output_path = WORK_DIR / str(metadata["output_file"])
            metadata["report_exists"] = output_path.is_file()
            if output_path.is_file():
                metadata["report_sha256"] = _sha256_file(output_path)
                report = json.loads(output_path.read_text(encoding="utf-8"))
                metadata["metrics"] = report.get("metrics")
                metadata["gates"] = report.get("gates")
                metadata["frontend"] = report.get("frontend")
            if returncode != 0 or not output_path.is_file():
                all_ok = False
            summary["jobs"][str(job["name"])] = metadata
            _log(
                f"job {job['name']} finished rc={returncode} report={output_path.is_file()}"
            )
        if all_ok:
            shutil.rmtree(bundle_root, ignore_errors=True)
            shutil.rmtree(adapter_dir, ignore_errors=True)
            (WORK_DIR / "frontend_prompts.json").unlink(missing_ok=True)
        summary["status"] = "succeeded" if all_ok else "failed"
        summary["environment"] = {
            "python": sys.version,
            "platform": platform.platform(),
        }
        try:
            import torch  # type: ignore[import-not-found]

            summary["environment"]["torch"] = torch.__version__
            summary["environment"]["cuda_available"] = torch.cuda.is_available()
            summary["environment"]["device_count"] = torch.cuda.device_count()
            summary["environment"]["gpus"] = [
                torch.cuda.get_device_name(index)
                for index in range(torch.cuda.device_count())
            ]
        except Exception as error:
            summary["environment"]["torch_error"] = repr(error)
        summary["finished_at"] = _utc_now()
        summary["elapsed_s"] = round(time.perf_counter() - start_time, 2)
        (WORK_DIR / "remote_summary.json").write_text(
            json.dumps(summary, indent=2) + "\n", encoding="utf-8"
        )
        (WORK_DIR / "eval_provenance.json").write_text(
            json.dumps(
                {
                    "provenance_type": "kaggle_eval",
                    "status": summary["status"],
                    "run_id": summary["run_id"],
                    "started_at": started_at,
                    "finished_at": summary["finished_at"],
                    "asset_manifest": asset_manifest,
                    "jobs": summary["jobs"],
                    "environment": summary.get("environment"),
                },
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )
        _log(f"status={summary['status']} elapsed={summary['elapsed_s']}s")
        return 0 if all_ok else 1
    except Exception as error:
        summary["error"] = f"{type(error).__name__}: {error}"
        summary["traceback"] = traceback.format_exc()
        summary["finished_at"] = _utc_now()
        summary["elapsed_s"] = round(time.perf_counter() - start_time, 2)
        _log(f"FAILED: {summary['error']}")
        print(summary["traceback"], flush=True)
        (WORK_DIR / "remote_summary.json").write_text(
            json.dumps(summary, indent=2) + "\n", encoding="utf-8"
        )
        return 1
    finally:
        if log_handle is not None:
            log_handle.close()


if __name__ == "__main__":
    raise SystemExit(main())
