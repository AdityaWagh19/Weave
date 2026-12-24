"""Evaluation-only Colab runner for WEAVE P6 trained adapters.

Runs generation evaluation in a fresh Colab T4 session (no training) using an
already-downloaded local LoRA/QLoRA adapter directory and the same deterministic
code/dataset bundle/synthetic-only guard as `ml/training/colab_train.py`.

Usage:
    python ml/training/colab_eval.py \
      --config ml/training/configs/p6-creative-qwen15b-qlora-triage-v2.json
"""

from __future__ import annotations

import argparse
import contextlib
import hashlib
import json
import os
import platform
import shutil
import sys
import threading
import time
from pathlib import Path
from typing import Any

_TRAINING_DIR = Path(__file__).resolve().parent
_COLAB_DIR = _TRAINING_DIR / "colab"
for _path in (_TRAINING_DIR, _COLAB_DIR):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

import colab_train  # noqa: E402
import remote_train  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parents[2]
EVAL_TEMPLATE = "ml/training/colab/remote_eval_bootstrap_template.py"


def _utc_now() -> str:
    return colab_train._utc_now()


def _sha256_file(path: Path) -> str:
    return colab_train._sha256_file(path)


def _render_eval_bootstrap(
    repo_root: Path, work_dir: Path, spec: dict[str, Any]
) -> Path:
    template_path = repo_root / EVAL_TEMPLATE
    if not template_path.is_file():
        raise colab_train.ConfigValidationError(
            f"eval bootstrap template not found: {EVAL_TEMPLATE}"
        )
    template = template_path.read_text(encoding="utf-8")
    if "__EVAL_RUN_SPEC_JSON__" not in template:
        raise colab_train.ConfigValidationError(
            "eval bootstrap template placeholder is missing"
        )
    rendered = template.replace(
        "__EVAL_RUN_SPEC_JSON__", json.dumps(spec, indent=2, sort_keys=True)
    )
    work_dir.mkdir(parents=True, exist_ok=True)
    output = work_dir / "remote_eval_bootstrap.py"
    output.write_text(rendered, encoding="utf-8", newline="\n")
    return output


EVAL_SYNC_POLL_SECONDS = 15.0


def _sync_eval_partials(
    *,
    base_prefix: list[str],
    colab_config: Path,
    session_name: str,
    remote_work_dir: str,
    job_names: list[str],
    local_work_dir: Path,
    stop_event: threading.Event,
) -> None:
    probe_state = local_work_dir / "sync-probe-state.json"
    try:
        shutil.copyfile(colab_config, probe_state)
    except OSError:
        return
    prefix = [*base_prefix, "--config", str(probe_state.resolve())]
    sync_log_path = local_work_dir / "eval_sync.log"

    def sync_log(message: str) -> None:
        line = f"[eval-sync] {message}"
        print(line, flush=True)
        with contextlib.suppress(OSError):
            sync_log_path.parent.mkdir(parents=True, exist_ok=True)
            with sync_log_path.open("a", encoding="utf-8") as handle:
                handle.write(line + "\n")

    seen: dict[str, int] = {}
    while not stop_event.wait(EVAL_SYNC_POLL_SECONDS):
        try:
            for name in job_names:
                local = local_work_dir / f"partial_{name}.json"
                temp = local_work_dir / f"partial_{name}.download.json"
                result = colab_train._run_silent(
                    [
                        *prefix,
                        "download",
                        "-s",
                        session_name,
                        f"{remote_work_dir}/partial_{name}.json",
                        str(temp.resolve()),
                    ]
                )
                if result.returncode != 0 or not temp.is_file():
                    with contextlib.suppress(OSError):
                        temp.unlink()
                    continue
                try:
                    payload = json.loads(temp.read_text(encoding="utf-8"))
                    next_index = int(payload.get("next_index", 0))
                    total_rows = int(payload.get("total_rows", 0))
                except (OSError, ValueError, json.JSONDecodeError):
                    with contextlib.suppress(OSError):
                        temp.unlink()
                    continue
                replaced = False
                for attempt in range(5):
                    try:
                        temp.replace(local)
                        replaced = True
                        break
                    except OSError:
                        if attempt < 4:
                            time.sleep(0.2)
                if not replaced:
                    with contextlib.suppress(OSError):
                        temp.unlink()
                    continue
                if seen.get(name) != next_index:
                    seen[name] = next_index
                    sync_log(f"{name}: {next_index}/{total_rows} cases saved")
        except Exception as error:
            sync_log(f"sync error: {type(error).__name__}: {error}")
            continue


def build_adapter_archive(adapter_dir: Path, archive_path: Path) -> dict[str, Any]:
    adapter_dir = adapter_dir.resolve()
    if not adapter_dir.is_dir():
        raise colab_train.ConfigValidationError(
            f"adapter directory not found: {adapter_dir}"
        )
    if not (adapter_dir / "adapter_config.json").is_file():
        raise colab_train.ConfigValidationError(
            f"adapter directory lacks adapter_config.json: {adapter_dir}"
        )
    if not (
        (adapter_dir / "adapter_model.safetensors").is_file()
        or (adapter_dir / "adapter_model.bin").is_file()
    ):
        raise colab_train.ConfigValidationError(
            f"adapter directory lacks adapter weights: {adapter_dir}"
        )
    return remote_train.write_artifacts_tar_gz(adapter_dir, archive_path)


def _resolve_adapter_dir(
    repo_root: Path, run_id: str, explicit: Path | None
) -> tuple[Path, dict[str, Any] | None]:
    training_result: dict[str, Any] | None = None
    result_path = repo_root / "ml" / "training" / "results" / f"{run_id}.json"
    if result_path.is_file():
        try:
            training_result = json.loads(result_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            training_result = None
    if explicit is not None:
        candidate = explicit if explicit.is_absolute() else repo_root / explicit
    elif isinstance(training_result, dict) and training_result.get(
        "selected_adapter_dir"
    ):
        candidate = repo_root / str(training_result["selected_adapter_dir"])
    else:
        base = repo_root / "ml" / "out" / run_id
        candidate = base / "best" if (base / "best").is_dir() else base
    return candidate.resolve(), training_result


def _resolve_eval_dtype(
    config: dict[str, Any], training_result: dict[str, Any] | None
) -> str:
    configured = str(
        (config.get("evaluation") or {}).get("dtype", "auto")
    ).lower()
    if configured in {"bfloat16", "bf16"}:
        return "bfloat16"
    if configured in {"float16", "fp16"}:
        return "float16"
    if isinstance(training_result, dict):
        dtype = str(training_result.get("dtype") or "").lower()
        if dtype in {"bfloat16", "bf16"}:
            return "bfloat16"
    return "float16"


def _write_provenance(work_dir: Path, payload: dict[str, Any]) -> Path:
    path = work_dir / "run_provenance.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return path


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", required=True, type=Path)
    parser.add_argument(
        "--adapter-dir",
        type=Path,
        default=None,
        help="local trained adapter directory (default: selected_adapter_dir in result)",
    )
    parser.add_argument(
        "--frontend-prompts",
        type=Path,
        default=None,
        help="host-precomputed front-end normalized prompt artifact JSON",
    )
    parser.add_argument("--work-dir", type=Path, default=None)
    parser.add_argument("--gpu", default=None)
    parser.add_argument("--high-mem", action="store_true", default=None)
    parser.add_argument("--keep-session", action="store_true", default=None)
    parser.add_argument("--session-name", default=None)
    parser.add_argument(
        "--colab-bin",
        default=os.environ.get("WEAVE_COLAB_BIN", "colab"),
    )
    parser.add_argument("--colab-config", type=Path, default=None)
    parser.add_argument(
        "--allow-nonstandard-eval-path", action="store_true"
    )
    parser.add_argument(
        "--repo-root",
        type=Path,
        default=REPO_ROOT,
        help=argparse.SUPPRESS,
    )
    parser.add_argument("--local-output-dir", type=Path, default=None)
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
            candidate = Path.cwd() / config_path
        config_path = candidate
    config_path = config_path.resolve()
    started_at = _utc_now()
    work_dir = (
        args.work_dir.resolve()
        if args.work_dir is not None
        else repo_root / "ml" / "out" / "colab" / "eval"
    )
    transcript_path = work_dir / "colab-transcript.log"
    work_dir.mkdir(parents=True, exist_ok=True)
    transcript_path.parent.mkdir(parents=True, exist_ok=True)
    step_results: list[dict[str, Any]] = []
    status = "failed"
    error_message: str | None = None
    extra: dict[str, Any] = {
        "mode": "eval",
        "error": None,
        "step_results": step_results,
    }
    session_started = False
    stop_command: list[str] | None = None
    keep_session = False
    plan_payload: dict[str, Any] = {}
    partial_stop = threading.Event()
    partial_thread: threading.Thread | None = None
    job_names: list[str] = []
    resumed_partials: list[str] = []
    try:
        effective_platform = platform.system()
        if effective_platform == "Windows" and not args.allow_unsupported_platform:
            raise colab_train.ColabTrainingError(
                "Google Colab CLI officially supports Linux and macOS only; pass "
                "--allow-unsupported-platform with --colab-bin on native Windows."
            )
        config = colab_train.load_config(config_path)
        normalized = colab_train.validate_cloud_config(
            config,
            repo_root,
            allow_nonstandard_eval_path=args.allow_nonstandard_eval_path,
        )
        run_id = normalized["run_id"]
        work_dir = (
            args.work_dir.resolve()
            if args.work_dir is not None
            else repo_root / "ml" / "out" / "colab" / f"{run_id}-eval"
        )
        work_dir.mkdir(parents=True, exist_ok=True)
        transcript_path = work_dir / "colab-transcript.log"
        evaluation_cfg = normalized["evaluation"]
        if not (
            evaluation_cfg["run_validation"]
            or evaluation_cfg["run_independent_eval"]
        ):
            raise colab_train.ConfigValidationError(
                "config has no evaluation jobs (run_validation/run_independent_eval false)"
            )
        job_names = []
        if evaluation_cfg["run_validation"]:
            job_names.append("validation")
        if evaluation_cfg["run_independent_eval"]:
            job_names.append("independent_eval")
        adapter_dir, training_result = _resolve_adapter_dir(
            repo_root, run_id, args.adapter_dir
        )
        eval_dtype = _resolve_eval_dtype(config, training_result)
        bundle = colab_train.build_bundle(
            repo_root,
            config_path,
            work_dir,
            allow_nonstandard_eval_path=args.allow_nonstandard_eval_path,
        )
        adapter_archive = work_dir / "adapter.tar.gz"
        adapter_info = build_adapter_archive(adapter_dir, adapter_archive)
        colab_cfg = normalized["colab"]
        chosen_gpu = (args.gpu or colab_cfg["gpu"]).upper()
        if chosen_gpu not in colab_train.ALLOWED_GPUS:
            raise colab_train.ConfigValidationError(
                f"GPU must be one of {colab_train.ALLOWED_GPUS}, got {chosen_gpu!r}"
            )
        chosen_high_mem = (
            colab_cfg["high_mem"] if args.high_mem is None else bool(args.high_mem)
        )
        keep_session = (
            colab_cfg["keep_session"]
            if args.keep_session is None
            else bool(args.keep_session)
        )
        requirements = (
            colab_train.load_requirements(repo_root, colab_cfg["requirements_file"])
            if colab_cfg["install_requirements"]
            else []
        )
        remote_root = colab_cfg["remote_root"].rstrip("/")
        remote_work_dir = f"{remote_root}/{run_id}-eval"
        remote_bundle_path = f"{remote_work_dir}/eval_bundle.tar.gz"
        remote_adapter_path = f"{remote_work_dir}/adapter.tar.gz"
        remote_out_dir = f"{remote_work_dir}/out"
        frontend_prompts_path: Path | None = None
        frontend_prompts_sha: str | None = None
        remote_frontend_path: str | None = None
        if args.frontend_prompts is not None:
            candidate_frontend = args.frontend_prompts
            if not candidate_frontend.is_absolute():
                candidate_frontend = repo_root / candidate_frontend
            if not candidate_frontend.is_file():
                raise colab_train.ConfigValidationError(
                    f"frontend prompts file not found: {candidate_frontend}"
                )
            frontend_prompts_path = candidate_frontend.resolve()
            frontend_prompts_sha = colab_train._sha256_file(frontend_prompts_path)
            remote_frontend_path = f"{remote_work_dir}/frontend_prompts.json"
        adapter_chunks: list[dict[str, Any]] = []
        adapter_assemble_path: Path | None = None
        if adapter_archive.stat().st_size > colab_train.RESUME_UPLOAD_CHUNK_BYTES:
            adapter_chunks = colab_train.write_resume_chunks(adapter_archive)
            adapter_assemble_path = colab_train.write_resume_assemble_script(
                work_dir,
                remote_work_dir=remote_work_dir,
                remote_resume_path=remote_adapter_path,
                part_names=[str(chunk["name"]) for chunk in adapter_chunks],
                expected_sha256=str(adapter_info["sha256"]),
                script_name="remote_assemble_adapter.py",
                marker="WEAVE_ADAPTER_ASSEMBLED_SHA256",
            )
        partial_context_path = work_dir / "partial_context.json"
        partial_context = {
            "adapter_sha256": adapter_info["sha256"],
            "bundle_sha256": bundle.bundle_sha256,
            "max_new_tokens": evaluation_cfg["max_new_tokens"],
            "timeout_seconds": evaluation_cfg["timeout_seconds"],
            "jobs": job_names,
        }
        if frontend_prompts_sha is not None:
            partial_context["frontend_sha256"] = frontend_prompts_sha
        existing_context: object = None
        with contextlib.suppress(OSError, json.JSONDecodeError):
            if partial_context_path.is_file():
                existing_context = json.loads(
                    partial_context_path.read_text(encoding="utf-8")
                )
        if existing_context != partial_context:
            for name in job_names:
                (work_dir / f"partial_{name}.json").unlink(missing_ok=True)
            partial_context_path.write_text(
                json.dumps(partial_context, indent=2) + "\n", encoding="utf-8"
            )
        resumed_partials = [
            name
            for name in job_names
            if (work_dir / f"partial_{name}.json").is_file()
        ]
        extra["resumed_partials"] = list(resumed_partials)
        remote_state_paths = {
            name: f"partial_{name}.json" for name in job_names
        }
        combined_sha = hashlib.sha256(
            (
                bundle.bundle_sha256
                + adapter_info["sha256"]
                + (frontend_prompts_sha or "")
            ).encode("utf-8")
        ).hexdigest()
        session_name = args.session_name or colab_train.make_session_name(
            f"{run_id}-eval", combined_sha
        )
        spec = {
            "run_id": run_id,
            "bundle_sha256": bundle.bundle_sha256,
            "adapter_sha256": adapter_info["sha256"],
            "remote_work_dir": remote_work_dir,
            "remote_bundle_path": remote_bundle_path,
            "remote_adapter_path": remote_adapter_path,
            "frontend_prompts_path": remote_frontend_path,
            "frontend_prompts_sha256": frontend_prompts_sha,
            "eval_dtype": eval_dtype,
            "state_paths": remote_state_paths,
            "resume_states": resumed_partials,
        }
        bootstrap_path = _render_eval_bootstrap(repo_root, work_dir, spec)
        prepare_path = colab_train.write_remote_prepare_script(
            work_dir, remote_work_dir=remote_work_dir
        )
        prefix = colab_train.resolve_colab_prefix(args.colab_bin, args.colab_config)
        new_command = [*prefix, "new", "-s", session_name, "--gpu", chosen_gpu]
        if chosen_high_mem:
            new_command.append("--high-mem")
        commands: list[tuple[str, list[str], bool]] = [
            ("new", new_command, True)
        ]
        if requirements:
            commands.append(
                ("install", [*prefix, "install", "-s", session_name, *requirements], True)
            )
        if adapter_chunks:
            assert adapter_assemble_path is not None
            adapter_upload_commands: list[tuple[str, list[str], bool]] = [
                (
                    f"upload_adapter_part_{index:03d}",
                    [
                        *prefix,
                        "upload",
                        "-s",
                        session_name,
                        str(chunk["path"]),
                        f"{remote_work_dir}/{chunk['name']}",
                    ],
                    True,
                )
                for index, chunk in enumerate(adapter_chunks)
            ]
            adapter_upload_commands.append(
                (
                    "assemble_adapter",
                    [
                        *prefix,
                        "exec",
                        "-s",
                        session_name,
                        "-f",
                        str(adapter_assemble_path.resolve()),
                    ],
                    True,
                )
            )
        else:
            adapter_upload_commands = [
                (
                    "upload_adapter",
                    [
                        *prefix,
                        "upload",
                        "-s",
                        session_name,
                        str(adapter_archive),
                        remote_adapter_path,
                    ],
                    True,
                )
            ]
        frontend_upload_commands: list[tuple[str, list[str], bool]] = []
        if frontend_prompts_path is not None and remote_frontend_path is not None:
            frontend_upload_commands.append(
                (
                    "upload_frontend_prompts",
                    [
                        *prefix,
                        "upload",
                        "-s",
                        session_name,
                        str(frontend_prompts_path),
                        remote_frontend_path,
                    ],
                    True,
                )
            )
        commands.extend(
            [
                (
                    "prepare_remote",
                    [*prefix, "exec", "-s", session_name, "-f", str(prepare_path)],
                    True,
                ),
                (
                    "upload_bundle",
                    [
                        *prefix,
                        "upload",
                        "-s",
                        session_name,
                        str(bundle.bundle_path),
                        remote_bundle_path,
                    ],
                    True,
                ),
                *adapter_upload_commands,
                *frontend_upload_commands,
                (
                    "exec_eval",
                    [
                        *prefix,
                        "exec",
                        "-s",
                        session_name,
                        "--timeout",
                        "0",
                        "-f",
                        str(bootstrap_path),
                    ],
                    True,
                ),
                (
                    "download_artifacts",
                    [
                        *prefix,
                        "download",
                        "-s",
                        session_name,
                        f"{remote_out_dir}/artifacts.tar.gz",
                        str((work_dir / "artifacts.tar.gz").resolve()),
                    ],
                    True,
                ),
                (
                    "download_summary",
                    [
                        *prefix,
                        "download",
                        "-s",
                        session_name,
                        f"{remote_out_dir}/remote_summary.json",
                        str((work_dir / "remote_summary.json").resolve()),
                    ],
                    True,
                ),
                (
                    "download_log",
                    [
                        *prefix,
                        "download",
                        "-s",
                        session_name,
                        f"{remote_out_dir}/eval_run.log",
                        str((work_dir / "eval_run.log").resolve()),
                    ],
                    False,
                ),
                (
                    "export_session_log",
                    [
                        *prefix,
                        "log",
                        "-s",
                        session_name,
                        "-o",
                        str((work_dir / "colab-session.md").resolve()),
                    ],
                    False,
                ),
            ]
        )
        if resumed_partials:
            exec_index = next(
                index
                for index, command in enumerate(commands)
                if command[0] == "exec_eval"
            )
            for offset, name in enumerate(resumed_partials):
                commands.insert(
                    exec_index + offset,
                    (
                        f"upload_partial_{name}",
                        [
                            *prefix,
                            "upload",
                            "-s",
                            session_name,
                            str((work_dir / f"partial_{name}.json").resolve()),
                            f"{remote_work_dir}/partial_{name}.json",
                        ],
                        True,
                    ),
                )
        if not keep_session:
            stop_command = [*prefix, "stop", "-s", session_name]
        base_prefix = list(prefix)
        if "--config" in base_prefix:
            config_index = base_prefix.index("--config")
            del base_prefix[config_index : config_index + 2]
        plan_payload = {
            "run_id": run_id,
            "model": normalized["model"],
            "dataset_version": bundle.dataset_info["dataset"]["version"],
            "dataset_hash": bundle.dataset_info["dataset"]["hash"],
            "config_path": colab_train._config_rel_for(repo_root, config_path)
            if hasattr(colab_train, "_config_rel_for")
            else str(config_path),
            "safety": bundle.safety,
            "bundle_sha256": bundle.bundle_sha256,
            "bundle_path": str(bundle.bundle_path.resolve()),
            "adapter_dir": str(adapter_dir),
            "adapter_sha256": adapter_info["sha256"],
            "adapter_archive": str(adapter_archive.resolve()),
            "adapter_upload_mode": "chunked" if adapter_chunks else "single",
            "adapter_upload_chunk_count": len(adapter_chunks),
            "adapter_assemble_path": (
                str(adapter_assemble_path.resolve())
                if adapter_assemble_path is not None
                else None
            ),
            "adapter_assemble_sha256": (
                colab_train._sha256_file(adapter_assemble_path)
                if adapter_assemble_path is not None
                else None
            ),
            "frontend_prompts_path": (
                str(frontend_prompts_path) if frontend_prompts_path else None
            ),
            "frontend_prompts_sha256": frontend_prompts_sha,
            "remote_frontend_prompts_path": remote_frontend_path,
            "eval_dtype": eval_dtype,
            "session_name": session_name,
            "gpu": chosen_gpu,
            "remote_work_dir": remote_work_dir,
            "commands": [
                {"step": step, "argv": argv, "required": required}
                for step, argv, required in commands
            ],
            "colab_state_path": (
                str(args.colab_config.resolve())
                if args.colab_config is not None
                else None
            ),
        }
        for step, argv, required in commands:
            if step == "new":
                new_attempts = 0
                while True:
                    completed = colab_train._execute_command(
                        argv, transcript_path=transcript_path
                    )
                    if completed.returncode == 0 or not colab_train._is_transient_new_error(
                        completed.stdout or ""
                    ):
                        break
                    new_attempts += 1
                    if new_attempts >= colab_train.NEW_RETRY_ATTEMPTS:
                        break
                    wait_seconds = min(
                        300.0, colab_train.NEW_RETRY_BASE_SECONDS * new_attempts
                    )
                    print(
                        "[retry] colab new failed transiently "
                        f"(attempt {new_attempts}/{colab_train.NEW_RETRY_ATTEMPTS}); "
                        f"retrying in {wait_seconds:.0f}s",
                        flush=True,
                    )
                    time.sleep(wait_seconds)
            elif step.startswith("upload_"):
                upload_attempts = 0
                while True:
                    completed = colab_train._execute_command(
                        argv, transcript_path=transcript_path
                    )
                    if (
                        completed.returncode == 0
                        or not colab_train._is_transient_upload_error(
                            completed.stdout or ""
                        )
                    ):
                        break
                    upload_attempts += 1
                    if upload_attempts >= colab_train.UPLOAD_RETRY_ATTEMPTS:
                        break
                    wait_seconds = min(
                        60.0, colab_train.UPLOAD_RETRY_BASE_SECONDS * upload_attempts
                    )
                    print(
                        f"[retry] colab {step} failed transiently "
                        f"(attempt {upload_attempts}/{colab_train.UPLOAD_RETRY_ATTEMPTS}); "
                        f"retrying in {wait_seconds:.0f}s",
                        flush=True,
                    )
                    time.sleep(wait_seconds)
            else:
                completed = colab_train._execute_command(
                    argv, transcript_path=transcript_path
                )
            step_results.append(
                {"step": step, "argv": argv, "returncode": completed.returncode}
            )
            if step == "new" and completed.returncode == 0:
                session_started = True
                if args.colab_config is not None and job_names:
                    partial_thread = threading.Thread(
                        target=_sync_eval_partials,
                        kwargs={
                            "base_prefix": base_prefix,
                            "colab_config": args.colab_config.resolve(),
                            "session_name": session_name,
                            "remote_work_dir": remote_work_dir,
                            "job_names": job_names,
                            "local_work_dir": work_dir,
                            "stop_event": partial_stop,
                        },
                        daemon=True,
                    )
                    partial_thread.start()
            if (
                step == "exec_eval"
                and completed.returncode != 0
                and "Connection was lost." in (completed.stdout or "")
            ):
                ls_argv = [
                    *prefix,
                    "ls",
                    "-s",
                    session_name,
                    remote_out_dir,
                ]
                log_command = next(c for c in commands if c[0] == "download_log")
                attempts, elapsed = colab_train._wait_for_remote_summary(
                    ls_argv=ls_argv,
                    log_argv=log_command[1],
                    snapshot_argv=None,
                    snapshot_path=work_dir / "__no_snapshot__",
                    log_path=work_dir / "eval_run.log",
                    transcript_path=transcript_path,
                )
                step_results.append(
                    {
                        "step": "recover_remote",
                        "argv": ls_argv,
                        "returncode": 0,
                        "poll_attempts": attempts,
                        "elapsed_s": round(elapsed, 1),
                    }
                )
                continue
            if completed.returncode != 0:
                if required:
                    raise colab_train.ColabTrainingError(
                        f"colab eval step {step!r} failed with exit code "
                        f"{completed.returncode}: {colab_train.render_command(argv)}"
                    )
                print(
                    f"warning: optional colab eval step {step!r} failed with "
                    f"exit code {completed.returncode}",
                    flush=True,
                )
        summary_path = work_dir / "remote_summary.json"
        artifacts_path = work_dir / "artifacts.tar.gz"
        if not summary_path.is_file():
            raise colab_train.ColabTrainingError(
                f"eval summary was not downloaded: {summary_path}"
            )
        summary = json.loads(summary_path.read_text(encoding="utf-8"))
        if summary.get("status") != "succeeded":
            raise colab_train.ColabTrainingError(
                f"eval run failed with status {summary.get('status')!r}: "
                f"{summary.get('error') or summary.get('stage')}"
            )
        if summary.get("bundle_sha256") != bundle.bundle_sha256:
            raise colab_train.ColabTrainingError(
                "eval summary bundle_sha256 does not match local bundle"
            )
        if not artifacts_path.is_file():
            raise colab_train.ColabTrainingError(
                f"eval artifacts archive was not downloaded: {artifacts_path}"
            )
        artifacts_sha = _sha256_file(artifacts_path)
        if (summary.get("artifacts") or {}).get("sha256") != artifacts_sha:
            raise colab_train.ColabTrainingError(
                "eval artifacts SHA-256 does not match eval summary"
            )
        target_output = (
            args.local_output_dir.resolve()
            if args.local_output_dir is not None
            else Path(bundle.normalized["output_dir_path"]).resolve()
        )
        extracted = colab_train.safe_extract_tar_gz(artifacts_path, target_output)
        report_copies: dict[str, str] = {}
        eval_results_dir = repo_root / "ml" / "evaluation" / "results"
        for report_name, report_info in (summary.get("reports") or {}).items():
            report_file = target_output / str(report_info["report"])
            if not report_file.is_file():
                raise colab_train.ColabTrainingError(
                    f"extracted evaluation report missing: {report_file}"
                )
            suffix = "independent-eval" if report_name == "independent_eval" else report_name
            destination = eval_results_dir / f"{run_id}-{suffix}.json"
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(report_file, destination)
            report_copies[report_name] = str(destination.resolve())
        for name in job_names:
            (work_dir / f"partial_{name}.json").unlink(missing_ok=True)
        extra["partial_states_cleared"] = True
        extra.update(
            {
                "remote_summary": summary,
                "downloaded_artifacts": {
                    "path": str(artifacts_path),
                    "sha256": artifacts_sha,
                    "bytes": artifacts_path.stat().st_size,
                },
                "extracted_artifacts": {
                    "output_dir": str(target_output),
                    "files": extracted,
                },
                "report_copies": report_copies,
            }
        )
        status = "succeeded"
    except BaseException as error:
        error_message = f"{type(error).__name__}: {error}"
        print(f"error: {error_message}", file=sys.stderr, flush=True)
    finally:
        partial_stop.set()
        if partial_thread is not None:
            partial_thread.join(timeout=5.0)
        partial_status: dict[str, Any] = {}
        for name in job_names:
            partial_file = work_dir / f"partial_{name}.json"
            if partial_file.is_file():
                try:
                    partial_payload = json.loads(
                        partial_file.read_text(encoding="utf-8")
                    )
                    partial_status[name] = {
                        "path": str(partial_file),
                        "next_index": partial_payload.get("next_index"),
                        "total_rows": partial_payload.get("total_rows"),
                    }
                except (OSError, json.JSONDecodeError):
                    partial_status[name] = {"path": str(partial_file), "invalid": True}
        extra["partial_states"] = partial_status
        stop_error: str | None = None
        if session_started and not keep_session and stop_command is not None:
            try:
                completed = colab_train._execute_command(
                    stop_command, transcript_path=transcript_path
                )
                step_results.append(
                    {
                        "step": "stop",
                        "argv": stop_command,
                        "returncode": completed.returncode,
                    }
                )
                if completed.returncode != 0:
                    stop_error = (
                        f"colab eval stop failed with exit code {completed.returncode}"
                    )
            except Exception as stop_exc:
                stop_error = f"colab eval stop failed: {stop_exc}"
        elif keep_session and session_started:
            extra["stop_skipped"] = "keep_session=true (debug)"
        if stop_error is not None:
            if status == "succeeded":
                status = "failed"
                error_message = stop_error
            else:
                extra["stop_error"] = stop_error
        extra["error"] = error_message
        provenance = {
            "schema_version": "1.0",
            "provenance_type": "weave_colab_eval_provenance",
            "mode": "real",
            "status": status,
            "started_at": started_at,
            "finished_at": _utc_now(),
            **plan_payload,
            **extra,
        }
        provenance_path = _write_provenance(work_dir, provenance)
        provenance["provenance_path"] = str(provenance_path)
        if status == "succeeded" and plan_payload:
            archive = (
                repo_root
                / "ml"
                / "training"
                / "results"
                / f"{plan_payload['run_id']}.eval.provenance.json"
            )
            archive.parent.mkdir(parents=True, exist_ok=True)
            archive.write_text(
                json.dumps(provenance, indent=2) + "\n", encoding="utf-8"
            )
            provenance["provenance_archive_path"] = str(archive)
            _write_provenance(work_dir, provenance)
        print(f"eval provenance: {work_dir / 'run_provenance.json'}", flush=True)
    return 0 if status == "succeeded" else 1


if __name__ == "__main__":
    raise SystemExit(main())
