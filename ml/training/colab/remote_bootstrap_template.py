"""Generated per-run Colab bootstrap (template).

Host-side `ml/training/colab_train.py` replaces `__RUN_SPEC_JSON__` with a
canonical JSON object and transmits this file to the Colab kernel with
`colab exec -s NAME -f remote_bootstrap.py`. The official Colab CLI `exec`
command does not forward script arguments, so all run-specific values are
embedded in the generated file. Only `colab run` forwards arbitrary script
arguments, but it does not provide the explicit upload/download/stop lifecycle
we need for provenance and guaranteed teardown.

The bootstrap:
1. verifies the SHA-256 of the uploaded deterministic bundle tarball;
2. extracts the bundle safely into the remote work directory;
3. runs `ml/training/colab/remote_train.py` inside the extracted bundle,
   streaming output into `out/run.log`;
4. always leaves a `remote_summary.json` behind for artifact retrieval.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
import tarfile
from pathlib import Path

_RUN_SPEC_JSON = r'''__RUN_SPEC_JSON__'''
RUN_SPEC = json.loads(_RUN_SPEC_JSON)


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _safe_extract(archive: Path, destination: Path, *, clean: bool = True) -> None:
    if clean and destination.exists():
        shutil.rmtree(destination)
    destination.mkdir(parents=True, exist_ok=True)
    root = destination.resolve()
    with tarfile.open(archive, "r:gz") as tar:
        for member in tar.getmembers():
            if member.isdir():
                continue
            if not member.isfile():
                raise SystemExit(f"bundle contains non-regular tar member: {member.name!r}")
            name = member.name
            if name.startswith("/") or "\\" in name:
                raise SystemExit(f"unsafe bundle member path: {name!r}")
            if any(part == ".." for part in Path(name).parts):
                raise SystemExit(f"unsafe bundle member path: {name!r}")
            target = (root / name).resolve()
            if not target.is_relative_to(root):
                raise SystemExit(f"bundle member escapes extraction root: {name!r}")
            extracted = tar.extractfile(member)
            if extracted is None:
                raise SystemExit(f"could not read bundle member: {name!r}")
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(extracted.read())


def main() -> int:
    run_id = str(RUN_SPEC["run_id"])
    bundle_path = Path(str(RUN_SPEC["remote_bundle_path"]))
    expected_sha = str(RUN_SPEC["bundle_sha256"])
    work_dir = Path(str(RUN_SPEC["remote_work_dir"]))
    bundle_root = work_dir / "bundle"
    out_dir = work_dir / "out"
    out_dir.mkdir(parents=True, exist_ok=True)
    summary_path = out_dir / "remote_summary.json"

    print(f"WEAVE_RUN_ID={run_id}", flush=True)
    print(f"WEAVE_BUNDLE_PATH={bundle_path}", flush=True)
    if not bundle_path.is_file():
        summary = {
            "status": "failed",
            "run_id": run_id,
            "stage": "bootstrap",
            "error": f"uploaded bundle not found at {bundle_path}",
            "expected_bundle_sha256": expected_sha,
        }
        summary_path.write_text(
            json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )
        print(f"WEAVE_STATUS=failed: missing bundle {bundle_path}", flush=True)
        return 2

    actual_sha = _sha256_file(bundle_path)
    if actual_sha != expected_sha:
        summary = {
            "status": "failed",
            "run_id": run_id,
            "stage": "bootstrap",
            "error": f"bundle sha256 mismatch: expected {expected_sha}, got {actual_sha}",
            "expected_bundle_sha256": expected_sha,
            "actual_bundle_sha256": actual_sha,
        }
        summary_path.write_text(
            json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )
        print("WEAVE_STATUS=failed: bundle sha256 mismatch", flush=True)
        return 2

    _safe_extract(bundle_path, bundle_root)
    remote_train = bundle_root / "ml" / "training" / "colab" / "remote_train.py"
    if not remote_train.is_file():
        summary = {
            "status": "failed",
            "run_id": run_id,
            "stage": "bootstrap",
            "error": "bundle is missing ml/training/colab/remote_train.py",
            "bundle_sha256": actual_sha,
        }
        summary_path.write_text(
            json.dumps(summary, indent=2) + "\n", encoding="utf-8"
        )
        print("WEAVE_STATUS=failed: missing remote_train.py", flush=True)
        return 2

    resume_archive_value = RUN_SPEC.get("resume_archive_path")
    resume_checkpoint_path_value = RUN_SPEC.get("resume_checkpoint_path")
    if resume_archive_value:
        resume_archive = Path(str(resume_archive_value))
        expected_resume_sha = str(RUN_SPEC["resume_archive_sha256"])
        if not resume_archive.is_file():
            summary = {
                "status": "failed",
                "run_id": run_id,
                "stage": "bootstrap",
                "error": f"uploaded resume archive not found at {resume_archive}",
                "bundle_sha256": actual_sha,
            }
            summary_path.write_text(
                json.dumps(summary, indent=2) + "\n", encoding="utf-8"
            )
            print("WEAVE_STATUS=failed: missing resume archive", flush=True)
            return 2
        actual_resume_sha = _sha256_file(resume_archive)
        if actual_resume_sha != expected_resume_sha:
            summary = {
                "status": "failed",
                "run_id": run_id,
                "stage": "bootstrap",
                "error": (
                    "resume archive sha256 mismatch: expected "
                    f"{expected_resume_sha}, got {actual_resume_sha}"
                ),
                "bundle_sha256": actual_sha,
            }
            summary_path.write_text(
                json.dumps(summary, indent=2) + "\n", encoding="utf-8"
            )
            print("WEAVE_STATUS=failed: resume archive sha256 mismatch", flush=True)
            return 2
        resume_extract_dir = Path(str(RUN_SPEC["resume_extract_dir"]))
        _safe_extract(resume_archive, resume_extract_dir, clean=False)
        print(f"WEAVE_RESUME_ARCHIVE_SHA256={actual_resume_sha}", flush=True)
        print(
            f"WEAVE_RESUME_CHECKPOINT={resume_checkpoint_path_value}",
            flush=True,
        )

    log_path = out_dir / "run.log"
    command = [
        sys.executable,
        str(remote_train),
        "--bundle-root",
        str(bundle_root),
        "--work-dir",
        str(work_dir),
        "--out-dir",
        str(out_dir),
        "--expected-bundle-sha256",
        actual_sha,
        "--run-log",
        str(log_path),
    ]
    if bool(RUN_SPEC.get("skip_eval", False)):
        command.append("--skip-eval")
    if resume_checkpoint_path_value:
        command.extend(["--resume-checkpoint", str(resume_checkpoint_path_value)])
    env = os.environ.copy()
    env["WEAVE_COLAB_RUN_ID"] = run_id
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    log_path.write_text("", encoding="utf-8", newline="\n")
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
    assert process.stdout is not None
    for line in process.stdout:
        print(line, end="", flush=True)
    returncode = process.wait()

    if not summary_path.is_file():
        summary = {
            "status": "failed",
            "run_id": run_id,
            "stage": "remote_train",
            "error": f"remote_train.py exited with code {returncode} before writing summary",
            "bundle_sha256": actual_sha,
        }
        summary_path.write_text(
            json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )

    print(f"WEAVE_ARTIFACT_TAR={out_dir / 'artifacts.tar.gz'}", flush=True)
    print(f"WEAVE_REMOTE_SUMMARY={summary_path}", flush=True)
    print(f"WEAVE_RUN_LOG={log_path}", flush=True)
    if returncode != 0:
        print(f"WEAVE_STATUS=failed rc={returncode}", flush=True)
        return returncode
    print("WEAVE_STATUS=succeeded", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
