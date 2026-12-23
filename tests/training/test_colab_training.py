from __future__ import annotations

import copy
import hashlib
import io
import json
import shutil
import subprocess
import sys
import tarfile
import threading
import time
from pathlib import Path
from typing import Any

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
TRAINING_DIR = str(REPO_ROOT / "ml" / "training")
COLAB_DIR = str(REPO_ROOT / "ml" / "training" / "colab")
for path in (TRAINING_DIR, COLAB_DIR):
    if path not in sys.path:
        sys.path.insert(0, path)

import colab_eval  # noqa: E402
import colab_train  # noqa: E402
import remote_train  # noqa: E402
import train_lora  # noqa: E402

PROMPT_TEMPLATE_VERSION = "p6-designspec-extract-1.5"
NEW_CONFIG_NAMES = (
    "p6-creative-qwen05b-lora-smoke-v1.json",
    "p6-creative-qwen15b-qlora-smoke-v1.json",
    "p6-creative-qwen05b-lora-triage-v2.json",
    "p6-creative-qwen15b-qlora-triage-v2.json",
    "p6-creative-qwen05b-lora-v2.json",
    "p6-creative-qwen15b-qlora-v2.json",
    "p6-creative-qwen3b-qlora-v2.json",
)


def _read_config(name: str) -> dict[str, Any]:
    return json.loads(
        (REPO_ROOT / "ml" / "training" / "configs" / name).read_text(encoding="utf-8")
    )


def _write_config(path: Path, config: dict[str, Any]) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(config, indent=2) + "\n", encoding="utf-8", newline="\n")
    return path


def _row(
    *,
    record_id: str,
    dataset_version: str,
    split: str,
    group_id: str,
    provenance: dict[str, Any] | None = None,
    **extra: Any,
) -> dict[str, Any]:
    base_provenance = {
        "synthetic": True,
        "human_authored": False,
        "human_reviewed": False,
        "prompt_template_version": PROMPT_TEMPLATE_VERSION,
    }
    if provenance:
        base_provenance.update(provenance)
    row: dict[str, Any] = {
        "record_id": record_id,
        "dataset_version": dataset_version,
        "split": split,
        "group_id": group_id,
        "category": "plain",
        "prompt": f"A plain weave test prompt {record_id}.",
        "prompt_hash": "0" * 64,
        "model_target": {"status": "ok", "structure": "plain"},
        "expected_design_spec": {"status": "ok", "structure": "plain"},
        "source": "synthetic",
        "provenance": base_provenance,
    }
    row.update(extra)
    return row


def _write_jsonl(path: Path, rows: list[dict[str, Any]]) -> str:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = "".join(
        json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n" for row in rows
    )
    path.write_text(text, encoding="utf-8", newline="\n")
    return text


def _write_dataset_manifest(
    repo: Path,
    *,
    dataset_version: str,
    dataset_dir: str,
    train_rows: list[dict[str, Any]],
    validation_rows: list[dict[str, Any]],
) -> Path:
    data_dir = repo / dataset_dir
    train_text = _write_jsonl(data_dir / "train.jsonl", train_rows)
    validation_text = _write_jsonl(data_dir / "validation.jsonl", validation_rows)
    manifest = {
        "manifest_type": "p6_dataset_manifest",
        "manifest_version": "1.0",
        "dataset_version": dataset_version,
        "schema_version": "1.0",
        "grammar_version": "1.0",
        "vocabulary_version": "d11-r1-1.0",
        "generator": "tests/training fixture",
        "generator_version": "1.0.0",
        "seed": 1,
        "prompt_template_version": PROMPT_TEMPLATE_VERSION,
        "counts": {
            "total": len(train_rows) + len(validation_rows),
            "train": len(train_rows),
            "validation": len(validation_rows),
            "groups_total": len(train_rows) + len(validation_rows),
        },
        "split_hashes": {"train": "a" * 64, "validation": "b" * 64},
        "dataset_hash": "c" * 64,
        "leakage_check": {"passed": True, "shared_groups": []},
        "provenance_note": "Synthetic test fixture; not human-authored or human-reviewed.",
        "file_hashes": {
            "train.jsonl": colab_train._canonical_sha256_text(train_text),
            "validation.jsonl": colab_train._canonical_sha256_text(validation_text),
        },
        "output_files": ["train.jsonl", "validation.jsonl"],
    }
    manifest_path = (
        repo / "ml" / "data_generation" / "manifests" / f"{dataset_version}.manifest.json"
    )
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    return manifest_path


def _write_independent_eval(repo: Path) -> Path:
    version = "p6-creative-independent-v1"
    rows = [
        _row(
            record_id="ind-eval-1",
            dataset_version=version,
            split="validation",
            group_id="grp_ind_1",
            source="independent_eval_assistant_authored",
        ),
        _row(
            record_id="ind-eval-2",
            dataset_version=version,
            split="validation",
            group_id="grp_ind_2",
            source="independent_eval_assistant_authored",
        ),
    ]
    data_path = repo / "datasets" / "raw" / "p6-creative-independent-v1.jsonl"
    text = _write_jsonl(data_path, rows)
    manifest = {
        "manifest_type": "p6_independent_creative_diagnostic_manifest",
        "manifest_version": "1.0",
        "dataset_version": version,
        "counts": {"total": len(rows), "by_status": {"ok": len(rows)}},
        "prompt_template_version": PROMPT_TEMPLATE_VERSION,
        "file_hash": colab_train._canonical_sha256_text(text),
        "file_sha256": colab_train._sha256_bytes(text.encode("utf-8")),
        "provenance_note": "Assistant-authored synthetic diagnostic test fixture.",
    }
    manifest_path = (
        repo
        / "ml"
        / "data_generation"
        / "manifests"
        / "p6-creative-independent-v1.manifest.json"
    )
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    return manifest_path


def _make_fixture_repo(tmp_path: Path) -> Path:
    repo = tmp_path / "repo"
    # Copy the minimal code/build inputs expected by the bundle builder.
    code_files = (
        "ml/training/train_lora.py",
        "ml/training/colab_train.py",
        "ml/training/colab/remote_train.py",
        "ml/training/colab/remote_bootstrap_template.py",
        "ml/training/colab/remote_eval_bootstrap_template.py",
        "ml/training/colab/requirements-colab.txt",
        "ml/evaluation/evaluate.py",
        "ml/inference/local_hf_adapter.py",
    )
    for rel in code_files:
        target = repo / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(REPO_ROOT / rel, target)
    for package in ("domain", "dsl", "compiler", "language"):
        source = REPO_ROOT / "packages" / package / "src"
        target = repo / "packages" / package / "src"
        shutil.copytree(
            source,
            target,
            ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "*.pyo"),
        )
    configs_dir = repo / "ml" / "training" / "configs"
    configs_dir.mkdir(parents=True, exist_ok=True)
    for name in NEW_CONFIG_NAMES:
        shutil.copyfile(
            REPO_ROOT / "ml" / "training" / "configs" / name,
            configs_dir / name,
        )

    _write_dataset_manifest(
        repo,
        dataset_version="p6-creative-v1",
        dataset_dir="datasets/raw/p6-creative-v1",
        train_rows=[
            _row(
                record_id="v1-train-1",
                dataset_version="p6-creative-v1",
                split="train",
                group_id="grp_v1_t1",
            ),
            _row(
                record_id="v1-train-2",
                dataset_version="p6-creative-v1",
                split="train",
                group_id="grp_v1_t2",
            ),
        ],
        validation_rows=[
            _row(
                record_id="v1-val-1",
                dataset_version="p6-creative-v1",
                split="validation",
                group_id="grp_v1_v1",
            )
        ],
    )
    _write_dataset_manifest(
        repo,
        dataset_version="p6-creative-v2",
        dataset_dir="datasets/raw/p6-creative-v2",
        train_rows=[
            _row(
                record_id="v2-train-1",
                dataset_version="p6-creative-v2",
                split="train",
                group_id="grp_v2_t1",
            ),
            _row(
                record_id="v2-train-2",
                dataset_version="p6-creative-v2",
                split="train",
                group_id="grp_v2_t2",
            ),
        ],
        validation_rows=[
            _row(
                record_id="v2-val-1",
                dataset_version="p6-creative-v2",
                split="validation",
                group_id="grp_v2_v1",
            )
        ],
    )
    _write_independent_eval(repo)
    return repo


def _config_path(repo: Path, name: str) -> Path:
    return repo / "ml" / "training" / "configs" / name


def _fake_artifacts(tmp_path: Path, run_id: str) -> tuple[Path, Path]:
    out_dir = tmp_path / "fake_output"
    out_dir.mkdir()
    training_result = {
        "run_id": run_id,
        "model": "Qwen/Qwen2.5-0.5B-Instruct",
        "adapter_dir": f"ml/out/{run_id}",
        "selected_adapter": "final",
        "selected_adapter_dir": f"ml/out/{run_id}",
        "train_records_used": 2,
    }
    (out_dir / "training_result.json").write_text(
        json.dumps(training_result, indent=2) + "\n", encoding="utf-8"
    )
    (out_dir / "adapter_config.json").write_text('{"r": 16}\n', encoding="utf-8")
    archive = tmp_path / "fake_artifacts.tar.gz"
    remote_train.write_artifacts_tar_gz(out_dir, archive)
    return archive, out_dir


def _write_fake_summary(
    tmp_path: Path, *, bundle_sha256: str, artifacts_sha256: str, artifacts_bytes: int
) -> Path:
    summary = {
        "status": "succeeded",
        "stage": "complete",
        "run_id": "p6-creative-qwen05b-lora-smoke-v1",
        "bundle_sha256": bundle_sha256,
        "artifacts": {
            "filename": "artifacts.tar.gz",
            "sha256": artifacts_sha256,
            "bytes": artifacts_bytes,
        },
    }
    path = tmp_path / "fake_summary.json"
    path.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    return path


FAKE_COLAB_SCRIPT = """import json
import os
import shutil
import sys
from pathlib import Path

log_path = Path(os.environ["FAKE_COLAB_LOG"])
args = sys.argv[1:]
with log_path.open("a", encoding="utf-8") as handle:
    handle.write(json.dumps(args) + "\\n")
stage = args[0]
fail_stage = os.environ.get("FAKE_COLAB_FAIL_STAGE", "")
connection_lost = os.environ.get("FAKE_COLAB_CONNECTION_LOST", "") == "1"
is_exec_remote = stage == "exec" and "remote_bootstrap.py" in " ".join(args)
if is_exec_remote and connection_lost:
    print("RuntimeError: Connection was lost.", flush=True)
    raise SystemExit(1)
if stage == fail_stage or (fail_stage == "exec_remote" and is_exec_remote):
    print(f"simulated failure at {stage}", flush=True)
    raise SystemExit(7)
if stage == "download":
    remote = args[-2]
    local = args[-1]
    if remote.endswith("artifacts.tar.gz"):
        shutil.copyfile(os.environ["FAKE_COLAB_ARTIFACTS"], local)
    elif remote.endswith("remote_summary.json"):
        shutil.copyfile(os.environ["FAKE_COLAB_SUMMARY"], local)
    elif remote.endswith("run.log"):
        Path(local).write_text("fake remote log\\n", encoding="utf-8")
elif stage == "ls":
    print("remote_summary.json", flush=True)
elif stage == "log":
    output = args[args.index("-o") + 1]
    Path(output).write_text("# fake session log\\n", encoding="utf-8")
print(f"fake colab {stage} ok", flush=True)
"""


# ---------------------------------------------------------------------------
# Config validity / candidate consistency / train_lora compatibility
# ---------------------------------------------------------------------------


def test_new_configs_validate_and_have_expected_model_dataset_and_quantization() -> None:
    for name in NEW_CONFIG_NAMES:
        config = _read_config(name)
        normalized = colab_train.validate_cloud_config(config, REPO_ROOT)
        assert normalized["run_id"] == config["run_id"]
        assert config["cloud_compute"] is True
        assert config["full_finetune"] is False
        assert config["train_from_scratch"] is False
        assert config["prompt_template_version"] == PROMPT_TEMPLATE_VERSION
        assert config["local_files_only"] is False
        assert config["output_dir"] == f"ml/out/{config['run_id']}"
        assert config["result_path"] == f"ml/training/results/{config['run_id']}.json"
        assert config["model"].startswith("Qwen/Qwen2.5-")
        assert "7B" not in config["model"]
        if config["model"] == "Qwen/Qwen2.5-0.5B-Instruct":
            assert config["quantization"] is None
            assert config["evaluation"]["load_in_4bit"] is False
        else:
            assert config["quantization"] == "nf4"
            assert config["evaluation"]["load_in_4bit"] is True

    smoke_05 = _read_config("p6-creative-qwen05b-lora-smoke-v1.json")
    smoke_15 = _read_config("p6-creative-qwen15b-qlora-smoke-v1.json")
    for config in (smoke_05, smoke_15):
        assert config["run_kind"] == "smoke-diagnostic"
        assert config["train_data"] == "datasets/raw/p6-creative-v1/train.jsonl"
        assert config["validation_data"] == "datasets/raw/p6-creative-v1/validation.jsonl"
        assert (
            config["dataset_manifest"]
            == "ml/data_generation/manifests/p6-creative-v1.manifest.json"
        )
        assert config["dataset_version"] == "p6-creative-v1"
        assert config["max_steps"] == 100
        assert config["evaluation"]["validation_limit"] == 20
        assert config["evaluation"]["independent_eval_limit"] == 20
        assert config["evaluation"]["dataset"] == "datasets/raw/p6-creative-independent-v1.jsonl"
        assert (
            config["evaluation"]["dataset_manifest"]
            == "ml/data_generation/manifests/p6-creative-independent-v1.manifest.json"
        )

    triage_models = {
        "p6-creative-qwen05b-lora-triage-v2.json": "Qwen/Qwen2.5-0.5B-Instruct",
        "p6-creative-qwen15b-qlora-triage-v2.json": "Qwen/Qwen2.5-1.5B-Instruct",
    }
    for name, model in triage_models.items():
        config = _read_config(name)
        assert config["run_kind"] == "triage-diagnostic"
        assert config["model"] == model
        assert config["train_data"] == "datasets/raw/p6-creative-v2/train.jsonl"
        assert config["validation_data"] == "datasets/raw/p6-creative-v2/validation.jsonl"
        assert (
            config["dataset_manifest"]
            == "ml/data_generation/manifests/p6-creative-v2.manifest.json"
        )
        assert config["dataset_version"] == "p6-creative-v2"
        assert config["max_steps"] == 800
        assert config["seq_len"] == 1536
        assert config["evaluation"]["validation_limit"] == 100
        assert config["evaluation"]["independent_eval_limit"] == 0
        assert config["evaluation"]["run_independent_eval"] is False
        assert config["evaluation"]["max_new_tokens"] == 384
        assert "dataset" not in config["evaluation"]

    full_models = {
        "p6-creative-qwen05b-lora-v2.json": "Qwen/Qwen2.5-0.5B-Instruct",
        "p6-creative-qwen15b-qlora-v2.json": "Qwen/Qwen2.5-1.5B-Instruct",
        "p6-creative-qwen3b-qlora-v2.json": "Qwen/Qwen2.5-3B-Instruct",
    }
    for name, model in full_models.items():
        config = _read_config(name)
        assert config["run_kind"] == "full-candidate"
        assert config["model"] == model
        assert config["train_data"] == "datasets/raw/p6-creative-v2/train.jsonl"
        assert config["validation_data"] == "datasets/raw/p6-creative-v2/validation.jsonl"
        assert (
            config["dataset_manifest"]
            == "ml/data_generation/manifests/p6-creative-v2.manifest.json"
        )
        assert config["dataset_version"] == "p6-creative-v2"
        assert config["max_steps"] == 2000
        assert config["evaluation"]["validation_limit"] == 400
        assert config["evaluation"]["independent_eval_limit"] == 680


def test_candidate_recipes_are_shared_across_model_sizes() -> None:
    smoke = [
        _read_config("p6-creative-qwen05b-lora-smoke-v1.json"),
        _read_config("p6-creative-qwen15b-qlora-smoke-v1.json"),
    ]
    full = [
        _read_config("p6-creative-qwen05b-lora-v2.json"),
        _read_config("p6-creative-qwen15b-qlora-v2.json"),
        _read_config("p6-creative-qwen3b-qlora-v2.json"),
    ]
    assert colab_train.shared_recipe(smoke[0]) == colab_train.shared_recipe(smoke[1])
    assert colab_train.shared_recipe(full[0]) == colab_train.shared_recipe(full[1])
    assert colab_train.shared_recipe(full[0]) == colab_train.shared_recipe(full[2])
    recipe = colab_train.shared_recipe(full[0])
    assert recipe["lora"]["target_modules"] == [
        "q_proj",
        "k_proj",
        "v_proj",
        "o_proj",
        "gate_proj",
        "up_proj",
        "down_proj",
    ]
    assert recipe["lora"]["r"] == 16
    assert recipe["lora"]["alpha"] == 32
    assert recipe["lora"]["dropout"] == 0.05
    assert recipe["seed"] == 20261221
    assert recipe["seq_len"] == 1536
    assert recipe["effective_batch_examples"] == 8
    assert recipe["early_stopping_patience"] == 2
    assert full[0]["gradient_checkpointing"] is False
    assert full[1]["gradient_checkpointing"] is True
    assert full[2]["gradient_checkpointing"] is True
    triage = [
        _read_config("p6-creative-qwen05b-lora-triage-v2.json"),
        _read_config("p6-creative-qwen15b-qlora-triage-v2.json"),
    ]
    assert colab_train.shared_recipe(triage[0]) == colab_train.shared_recipe(triage[1])
    assert triage[0]["train_batch_size"] * triage[0]["grad_accum"] == 8
    assert triage[1]["train_batch_size"] * triage[1]["grad_accum"] == 8
    assert triage[0]["gradient_checkpointing"] is False
    assert triage[1]["gradient_checkpointing"] is True
    assert recipe["evaluation"]["run_validation"] is True
    assert recipe["evaluation"]["run_independent_eval"] is True
    assert recipe["evaluation"]["max_new_tokens"] == 768
    assert recipe["evaluation"]["timeout_seconds"] == 180.0


def test_resume_archive_and_plan_uploads_checkpoint_for_exact_resume(
    tmp_path: Path,
) -> None:
    repo = _make_fixture_repo(tmp_path)
    config_name = "p6-creative-qwen15b-qlora-triage-v2.json"
    config_path = _config_path(repo, config_name)
    work_dir = tmp_path / "run_resume"
    bundle = colab_train.build_bundle(repo, config_path, work_dir)
    checkpoint_dir = tmp_path / "synced" / "checkpoints" / "step-100"
    checkpoint_dir.mkdir(parents=True)
    for filename, content in (
        ("adapter_config.json", b'{"r":16}\n'),
        ("adapter_model.safetensors", b"weights\n"),
        ("checkpoint_state.pt", b"state\n"),
    ):
        (checkpoint_dir / filename).write_bytes(content)
    best_dir = tmp_path / "synced" / "best"
    best_dir.mkdir(parents=True)
    (best_dir / "adapter_config.json").write_text('{"r":16}\n', encoding="utf-8")
    (best_dir / "adapter_model.safetensors").write_bytes(b"best\n")
    archive = tmp_path / "resume_archive.tar.gz"
    info = colab_train.write_resume_archive(checkpoint_dir, best_dir, archive)
    assert info["step"] == "step-100"
    assert info["checkpoint_rel"] == "checkpoints/step-100"
    assert "checkpoints/step-100/checkpoint_state.pt" in info["files"]
    assert "best/adapter_model.safetensors" in info["files"]
    extracted = tmp_path / "resume_extracted"
    colab_train.safe_extract_tar_gz(archive, extracted)
    assert (extracted / "checkpoints" / "step-100" / "checkpoint_state.pt").is_file()
    assert (extracted / "best" / "adapter_model.safetensors").is_file()
    plan = colab_train.build_plan(
        bundle,
        repo,
        work_dir,
        colab_bin="colab",
        skip_eval=True,
        resume_checkpoint=checkpoint_dir,
        resume_best_dir=best_dir,
    )
    steps = [command["step"] for command in plan["commands"]]
    assert steps.index("upload_resume") < steps.index("exec_remote")
    assert plan["skip_eval"] is True
    assert plan["resume_archive"]["sha256"] == info["sha256"]
    bootstrap_text = (work_dir / "remote_bootstrap.py").read_text(encoding="utf-8")
    compile(bootstrap_text, "remote_bootstrap.py", "exec")
    assert info["sha256"] in bootstrap_text
    assert "resume_checkpoint_path" in bootstrap_text
    assert "--resume-checkpoint" in bootstrap_text
    assert "--skip-eval" in bootstrap_text


def test_large_resume_archive_uses_chunked_upload_and_remote_assembly(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    repo = _make_fixture_repo(tmp_path)
    config_path = _config_path(repo, "p6-creative-qwen15b-qlora-triage-v2.json")
    work_dir = tmp_path / "run_resume_chunked"
    bundle = colab_train.build_bundle(repo, config_path, work_dir)
    checkpoint_dir = tmp_path / "synced" / "checkpoints" / "step-100"
    checkpoint_dir.mkdir(parents=True)
    for filename, content in (
        ("adapter_config.json", b'{"r":16}\n'),
        ("adapter_model.safetensors", b"weights\n"),
        ("checkpoint_state.pt", b"state\n"),
    ):
        (checkpoint_dir / filename).write_bytes(content)
    best_dir = tmp_path / "synced" / "best"
    best_dir.mkdir(parents=True)
    (best_dir / "adapter_config.json").write_text('{"r":16}\n', encoding="utf-8")
    (best_dir / "adapter_model.safetensors").write_bytes(b"best\n")
    archive = tmp_path / "resume_archive.tar.gz"
    info = colab_train.write_resume_archive(checkpoint_dir, best_dir, archive)
    monkeypatch.setattr(
        colab_train,
        "RESUME_UPLOAD_CHUNK_BYTES",
        max(1, int(info["bytes"]) // 4),
    )
    plan = colab_train.build_plan(
        bundle,
        repo,
        work_dir,
        colab_bin="colab",
        skip_eval=True,
        resume_checkpoint=checkpoint_dir,
        resume_best_dir=best_dir,
    )
    steps = [command["step"] for command in plan["commands"]]
    part_steps = [step for step in steps if step.startswith("upload_resume_part_")]
    assert len(part_steps) >= 4
    assert "upload_resume" not in steps
    assert (
        steps.index(part_steps[-1])
        < steps.index("assemble_resume")
        < steps.index("exec_remote")
    )
    chunks = plan["resume_upload_chunks"]
    assert len(chunks) == len(part_steps)
    assert sum(int(chunk["bytes"]) for chunk in chunks) == info["bytes"]
    reassembled = b"".join(Path(chunk["path"]).read_bytes() for chunk in chunks)
    assert hashlib.sha256(reassembled).hexdigest() == info["sha256"]
    assert plan["resume_upload_mode"] == "chunked"
    assemble_path = Path(plan["resume_assemble_path"])
    assemble_text = assemble_path.read_text(encoding="utf-8")
    compile(assemble_text, "remote_assemble_resume.py", "exec")
    assert info["sha256"] in assemble_text
    for chunk in chunks:
        assert str(chunk["name"]) in assemble_text


def test_upload_retry_classifier_matches_transient_transport_errors() -> None:
    assert colab_train._is_transient_upload_error(
        "[colab] Upload failed: ('Connection aborted.', "
        "TimeoutError('The write operation timed out'))"
    )
    assert colab_train._is_transient_upload_error("[colab] Upload failed: HTTP 503")
    assert not colab_train._is_transient_upload_error(
        "[colab] Upload failed: File or directory not found"
    )


def test_eval_sync_survives_transient_replace_permission_error(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    work_dir = tmp_path / "eval_sync"
    work_dir.mkdir()
    colab_config = work_dir / "colab-state.json"
    colab_config.write_text("{}", encoding="utf-8")
    payloads = iter(
        [
            json.dumps({"next_index": 1, "total_rows": 4}),
            json.dumps({"next_index": 2, "total_rows": 4}),
            json.dumps({"next_index": 3, "total_rows": 4}),
        ]
    )

    def fake_run(argv: list[str]) -> subprocess.CompletedProcess[str]:
        destination = Path(argv[-1])
        destination.write_text(next(payloads), encoding="utf-8")
        return subprocess.CompletedProcess(argv, 0, "")

    original_replace = Path.replace
    replace_calls = {"count": 0}

    def flaky_replace(self: Path, target: Path) -> Path:
        replace_calls["count"] += 1
        if replace_calls["count"] == 1:
            raise PermissionError("locked by reader")
        return original_replace(self, target)

    monkeypatch.setattr(colab_eval, "EVAL_SYNC_POLL_SECONDS", 0.01)
    monkeypatch.setattr(colab_train, "_run_silent", fake_run)
    monkeypatch.setattr(Path, "replace", flaky_replace)
    stop = threading.Event()
    thread = threading.Thread(
        target=colab_eval._sync_eval_partials,
        kwargs={
            "base_prefix": ["colab"],
            "colab_config": colab_config,
            "session_name": "session",
            "remote_work_dir": "/content/run",
            "job_names": ["validation"],
            "local_work_dir": work_dir,
            "stop_event": stop,
        },
        daemon=True,
    )
    thread.start()
    deadline = time.time() + 3.0
    local_partial = work_dir / "partial_validation.json"
    while time.time() < deadline:
        if local_partial.is_file():
            try:
                payload = json.loads(local_partial.read_text(encoding="utf-8"))
                if int(payload.get("next_index", 0)) >= 2:
                    break
            except (OSError, json.JSONDecodeError):
                pass
        time.sleep(0.01)
    stop.set()
    thread.join(timeout=2.0)
    assert not thread.is_alive()
    assert json.loads(local_partial.read_text(encoding="utf-8"))["next_index"] >= 2


def test_sync_monitor_creates_synced_root_before_persisting_best(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    work_dir = tmp_path / "work"
    work_dir.mkdir()
    state = work_dir / "colab-state.json"
    state.write_text("{}", encoding="utf-8")
    plan = {
        "colab_config": str(state),
        "colab_prefix": ["colab", "--config", str(state)],
        "session_name": "test-session",
        "remote_out_dir": "/content/test/out",
        "remote_output_dir": "/content/test/bundle/out",
    }
    best_event = json.dumps({"best_checkpoint": {"step": 100, "val_loss": 0.05}})

    def fake_run(argv: list[str]) -> subprocess.CompletedProcess[str]:
        source = argv[-2]
        destination = Path(argv[-1])
        destination.parent.mkdir(parents=True, exist_ok=True)
        if source.endswith("/run.log"):
            destination.write_text(best_event + "\n", encoding="utf-8")
        elif source.endswith("adapter_config.json"):
            destination.write_text('{"r": 16}\n', encoding="utf-8")
        elif source.endswith("adapter_model.safetensors"):
            destination.write_bytes(b"best weights\n")
        else:
            return subprocess.CompletedProcess(argv, 1)
        return subprocess.CompletedProcess(argv, 0)

    class _StopAfterOnePoll:
        def __init__(self) -> None:
            self.polls = 0

        def wait(self, _timeout: float) -> bool:
            self.polls += 1
            return self.polls > 1

    monkeypatch.setattr(colab_train, "_run_silent", fake_run)
    colab_train._sync_remote_artifacts(
        plan=plan, work_dir=work_dir, stop_event=_StopAfterOnePoll()  # type: ignore[arg-type]
    )
    synced = work_dir / "synced"
    assert (synced / "best" / "adapter_config.json").is_file()
    assert (synced / "best" / "adapter_model.safetensors").is_file()
    assert (synced / "best_meta.json").is_file()
    assert not (work_dir / "synced_best_tmp_step-100").exists()


def test_train_lora_config_compatibility_preserves_old_and_accepts_new() -> None:
    old_v9 = _read_config("p6-qwen05b-lora-v9.json")
    old_v10 = _read_config("p6-qwen05b-lora-v10.json")
    assert old_v9["resume_adapter"] == "ml/out/p6-qwen05b-lora-v8"
    assert old_v10["max_steps"] == 309
    assert old_v10["seed"] == 20261220
    for old in (old_v9, old_v10):
        policy = train_lora.validate_training_config(old)
        assert policy == {
            "model": "Qwen/Qwen2.5-0.5B-Instruct",
            "quantization": None,
            "precision": "float16",
        }
        # Old local-only configs must not be accepted by the Colab orchestrator.
        with pytest.raises(colab_train.ConfigValidationError):
            colab_train.validate_cloud_config(old, REPO_ROOT)
    for name in NEW_CONFIG_NAMES:
        config = _read_config(name)
        policy = train_lora.validate_training_config(config)
        assert policy["model"] == config["model"]
        assert policy["quantization"] == config["quantization"]
        assert policy["precision"] == "auto"
    assert train_lora.validate_training_config(
        {
            "model": "HuggingFaceTB/SmolLM2-1.7B-Instruct",
            "quantization": "nf4",
            "dtype": "float16",
        }
    )["quantization"] == "nf4"


def test_train_lora_rejects_prohibited_configs() -> None:
    base = _read_config("p6-creative-qwen15b-qlora-v2.json")
    bad_7b = copy.deepcopy(base)
    bad_7b["model"] = "Qwen/Qwen2.5-7B-Instruct"
    with pytest.raises(SystemExit):
        train_lora.validate_training_config(bad_7b)
    with pytest.raises(colab_train.ConfigValidationError):
        colab_train.validate_cloud_config(bad_7b, REPO_ROOT)

    no_quant = copy.deepcopy(base)
    no_quant["quantization"] = None
    with pytest.raises(SystemExit):
        train_lora.validate_training_config(no_quant)
    with pytest.raises(colab_train.ConfigValidationError):
        colab_train.validate_cloud_config(no_quant, REPO_ROOT)

    full_ft = copy.deepcopy(base)
    full_ft["full_finetune"] = True
    with pytest.raises(SystemExit):
        train_lora.validate_training_config(full_ft)
    with pytest.raises(colab_train.ConfigValidationError):
        colab_train.validate_cloud_config(full_ft, REPO_ROOT)

    three_b_local = _read_config("p6-creative-qwen3b-qlora-v2.json")
    three_b_local["cloud_compute"] = False
    with pytest.raises(SystemExit):
        train_lora.validate_training_config(three_b_local)

    smoke_05 = _read_config("p6-creative-qwen05b-lora-smoke-v1.json")
    smoke_05["quantization"] = "nf4"
    with pytest.raises(SystemExit):
        train_lora.validate_training_config(smoke_05)
    with pytest.raises(colab_train.ConfigValidationError):
        colab_train.validate_cloud_config(smoke_05, REPO_ROOT)


def test_validation_subset_selection_is_deterministic() -> None:
    rows = [{"record_id": f"r{i}"} for i in range(20)]
    first = train_lora._select_validation_rows(rows, 5, 20261221)
    second = train_lora._select_validation_rows(rows, 5, 20261221)
    assert first == second
    assert len(first) == 5
    assert len({row["record_id"] for row in first}) == 5
    assert train_lora._select_validation_rows(rows, 0, 1) == rows


# ---------------------------------------------------------------------------
# Bundle determinism / manifest verification
# ---------------------------------------------------------------------------


def test_bundle_builder_is_deterministic_and_self_verifying(tmp_path: Path) -> None:
    repo = _make_fixture_repo(tmp_path)
    config_path = _config_path(repo, "p6-creative-qwen05b-lora-smoke-v1.json")
    work_a = tmp_path / "work_a"
    work_b = tmp_path / "work_b"
    bundle_a = colab_train.build_bundle(repo, config_path, work_a)
    bundle_b = colab_train.build_bundle(repo, config_path, work_b)
    assert bundle_a.bundle_sha256 == bundle_b.bundle_sha256
    assert bundle_a.bundle_path.read_bytes() == bundle_b.bundle_path.read_bytes()
    assert bundle_a.bundle_manifest_path.read_bytes() == (
        bundle_b.bundle_manifest_path.read_bytes()
    )
    manifest = bundle_a.bundle_manifest
    assert manifest["run_id"] == "p6-creative-qwen05b-lora-smoke-v1"
    assert manifest["archive"]["sha256"] == colab_train._sha256_file(bundle_a.bundle_path)
    assert manifest["safety"]["synthetic_only"] is True
    assert manifest["dataset"]["version"] == "p6-creative-v1"
    assert manifest["dataset"]["files"]["datasets/raw/p6-creative-v1/train.jsonl"][
        "records"
    ] == 2
    with tarfile.open(bundle_a.bundle_path, "r:gz") as tar:
        names = tar.getnames()
        assert names == sorted(names)
        assert "bundle_manifest.json" in names
        assert "ml/training/train_lora.py" in names
        assert "ml/training/colab/remote_train.py" in names
        assert "ml/training/colab/remote_bootstrap_template.py" in names
        assert "datasets/raw/p6-creative-v1/train.jsonl" in names
        assert "datasets/raw/p6-creative-v1/validation.jsonl" in names
        assert "datasets/raw/p6-creative-independent-v1.jsonl" in names
        assert "ml/data_generation/manifests/p6-creative-v1.manifest.json" in names
        assert "ml/data_generation/manifests/p6-creative-independent-v1.manifest.json" in names
        assert "packages/language/src/weave_language/model_contract.py" in names
        for member in tar.getmembers():
            assert member.mtime == 0
            assert member.uid == 0 and member.gid == 0
    inner_manifest = json.loads(
        (work_a / "bundle_manifest.json").read_text(encoding="utf-8")
    )
    assert inner_manifest["archive"]["sha256"] == bundle_a.bundle_sha256
    assert set(inner_manifest["files"]) == set(names)
    extract_dir = tmp_path / "extract"
    colab_train.safe_extract_tar_gz(bundle_a.bundle_path, extract_dir)
    remote_manifest = remote_train.verify_bundle_tree(extract_dir)
    assert remote_manifest == json.loads(
        (extract_dir / "bundle_manifest.json").read_text(encoding="utf-8")
    )
    _config, normalized, dataset_info = remote_train.load_verified_config(
        extract_dir, remote_manifest
    )
    assert normalized["run_id"] == "p6-creative-qwen05b-lora-smoke-v1"
    assert dataset_info["dataset"]["version"] == "p6-creative-v1"


def test_remote_bundle_verification_detects_tampering(tmp_path: Path) -> None:
    repo = _make_fixture_repo(tmp_path)
    config_path = _config_path(repo, "p6-creative-qwen05b-lora-smoke-v1.json")
    bundle = colab_train.build_bundle(repo, config_path, tmp_path / "work")
    root = tmp_path / "extract"
    colab_train.safe_extract_tar_gz(bundle.bundle_path, root)
    remote_train.verify_bundle_tree(root)

    target = root / "ml" / "training" / "train_lora.py"
    original = target.read_bytes()
    target.write_bytes(original + b"\n# tampered\n")
    with pytest.raises(remote_train.RemoteTrainingError, match="mismatch"):
        remote_train.verify_bundle_tree(root)
    target.write_bytes(original)

    extra = root / "extra.txt"
    extra.write_text("unexpected\n", encoding="utf-8")
    with pytest.raises(remote_train.RemoteTrainingError, match="unlisted"):
        remote_train.verify_bundle_tree(root)
    extra.unlink()

    (root / "bundle_manifest.json").unlink()
    with pytest.raises(remote_train.RemoteTrainingError, match="manifest not found"):
        remote_train.verify_bundle_tree(root)


def test_remote_archive_hash_and_artifact_packaging(tmp_path: Path) -> None:
    archive = tmp_path / "bundle.tar.gz"
    archive.write_bytes(b"deterministic-bundle-bytes")
    expected = colab_train._sha256_file(archive)
    assert remote_train.verify_expected_archive_sha256(archive, expected) == expected
    with pytest.raises(remote_train.RemoteTrainingError, match="sha256 mismatch"):
        remote_train.verify_expected_archive_sha256(archive, "0" * 64)

    output_dir = tmp_path / "adapter_out"
    (output_dir / "evaluation").mkdir(parents=True)
    (output_dir / "training_result.json").write_text("{}\n", encoding="utf-8")
    (output_dir / "adapter_config.json").write_text('{"r":16}\n', encoding="utf-8")
    (output_dir / "evaluation" / "validation.json").write_text("{}\n", encoding="utf-8")
    artifacts_a = tmp_path / "a.tar.gz"
    artifacts_b = tmp_path / "b.tar.gz"
    info_a = remote_train.write_artifacts_tar_gz(
        output_dir, artifacts_a, extra_files={"remote_context.json": b"{}\n"}
    )
    info_b = remote_train.write_artifacts_tar_gz(
        output_dir, artifacts_b, extra_files={"remote_context.json": b"{}\n"}
    )
    assert artifacts_a.read_bytes() == artifacts_b.read_bytes()
    assert info_a["sha256"] == info_b["sha256"]
    assert info_a["files"] == [
        "adapter_config.json",
        "evaluation/validation.json",
        "remote_context.json",
        "training_result.json",
    ]
    extracted = tmp_path / "extracted"
    colab_train.safe_extract_tar_gz(artifacts_a, extracted)
    assert (extracted / "training_result.json").read_text(encoding="utf-8") == "{}\n"
    snapshot = tmp_path / "training_artifacts.tar.gz"
    snapshot_info = remote_train.write_artifacts_tar_gz(
        output_dir, snapshot, exclude_dirs=("evaluation",)
    )
    assert snapshot_info["files"] == ["adapter_config.json", "training_result.json"]


def test_safe_extract_rejects_path_traversal(tmp_path: Path) -> None:
    archive = tmp_path / "evil.tar.gz"
    with tarfile.open(archive, "w:gz") as tar:
        info = tarfile.TarInfo(name="../escape.txt")
        payload = b"bad"
        info.size = len(payload)
        tar.addfile(info, fileobj=io.BytesIO(payload))
    with pytest.raises(colab_train.ColabTrainingError, match="unsafe archive member"):
        colab_train.safe_extract_tar_gz(archive, tmp_path / "dest")
    assert not (tmp_path / "escape.txt").exists()


# ---------------------------------------------------------------------------
# Hard data-safety guard
# ---------------------------------------------------------------------------


def _expect_safety_error(
    repo: Path, needle: str, name: str = "p6-creative-qwen05b-lora-smoke-v1.json"
) -> None:
    config_path = _config_path(repo, name)
    with pytest.raises(colab_train.DataSafetyError, match=needle):
        colab_train.build_bundle(repo, config_path, repo.parent / "work")


def test_guard_rejects_human_authored_record_flag(tmp_path: Path) -> None:
    repo = _make_fixture_repo(tmp_path)
    path = repo / "datasets" / "raw" / "p6-creative-v1" / "train.jsonl"
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    rows[0]["provenance"]["human_authored"] = True
    _write_jsonl(path, rows)
    _expect_safety_error(repo, "human_authored")


def test_guard_rejects_human_reviewed_flag_anywhere_in_record(tmp_path: Path) -> None:
    repo = _make_fixture_repo(tmp_path)
    path = repo / "datasets" / "raw" / "p6-creative-v1" / "validation.jsonl"
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    rows[0]["human_reviewed"] = True
    _write_jsonl(path, rows)
    _expect_safety_error(repo, "human_reviewed")


def test_guard_rejects_human_records_in_independent_eval(tmp_path: Path) -> None:
    repo = _make_fixture_repo(tmp_path)
    path = repo / "datasets" / "raw" / "p6-creative-independent-v1.jsonl"
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    rows[0]["provenance"]["human_authored"] = True
    rows[0]["provenance"]["synthetic"] = False
    _write_jsonl(path, rows)
    _expect_safety_error(repo, "human_authored")


def test_guard_rejects_missing_synthetic_provenance(tmp_path: Path) -> None:
    repo = _make_fixture_repo(tmp_path)
    path = repo / "datasets" / "raw" / "p6-creative-v1" / "train.jsonl"
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    rows[0]["provenance"] = {"human_authored": False, "human_reviewed": False}
    rows[0]["source"] = "manual"
    _write_jsonl(path, rows)
    _expect_safety_error(repo, "synthetic/curriculum provenance")


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("train_data", "datasets/raw/p6-human-v1/train.jsonl"),
        ("validation_data", "datasets/raw/p6-heldout-v1/validation.jsonl"),
        ("dataset_manifest", "ml/data_generation/manifests/p6-private-v1.manifest.json"),
    ],
)
def test_guard_rejects_forbidden_path_names(
    tmp_path: Path, field: str, value: str
) -> None:
    repo = _make_fixture_repo(tmp_path)
    config = _read_config("p6-creative-qwen05b-lora-smoke-v1.json")
    config[field] = value
    config_path = _write_config(
        repo / "ml" / "training" / "configs" / "p6-creative-qwen05b-lora-smoke-v1.json",
        config,
    )
    with pytest.raises(colab_train.DataSafetyError):
        colab_train.build_bundle(repo, config_path, tmp_path / "work")


def test_guard_rejects_forbidden_dataset_version_and_manifest_name(tmp_path: Path) -> None:
    repo = _make_fixture_repo(tmp_path)
    manifest_path = (
        repo / "ml" / "data_generation" / "manifests" / "p6-creative-v1.manifest.json"
    )
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["dataset_version"] = "p6-private-v1"
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    config_path = _config_path(repo, "p6-creative-qwen05b-lora-smoke-v1.json")
    with pytest.raises(colab_train.DataSafetyError, match="forbidden token"):
        colab_train.build_bundle(repo, config_path, tmp_path / "work")

    renamed = repo / "ml" / "data_generation" / "manifests" / "p6-human-v1.manifest.json"
    manifest["dataset_version"] = "p6-creative-v1"
    renamed.write_text(json.dumps(manifest), encoding="utf-8")
    config = _read_config("p6-creative-qwen05b-lora-smoke-v1.json")
    config["dataset_manifest"] = "ml/data_generation/manifests/p6-human-v1.manifest.json"
    config_path = _write_config(
        repo / "ml" / "training" / "configs" / "p6-creative-qwen05b-lora-smoke-v1.json",
        config,
    )
    with pytest.raises(colab_train.DataSafetyError, match="forbidden token"):
        colab_train.build_bundle(repo, config_path, tmp_path / "work")


def test_guard_rejects_nonstandard_train_path_and_eval_override_policy(
    tmp_path: Path,
) -> None:
    repo = _make_fixture_repo(tmp_path)
    config = _read_config("p6-creative-qwen05b-lora-smoke-v1.json")
    config["train_data"] = "custom/train.jsonl"
    with pytest.raises(colab_train.ConfigValidationError, match="datasets/raw"):
        colab_train.validate_cloud_config(
            config, repo, allow_nonstandard_eval_path=True
        )

    eval_source = repo / "datasets" / "raw" / "p6-creative-independent-v1.jsonl"
    eval_rows = [json.loads(line) for line in eval_source.read_text(encoding="utf-8").splitlines()]
    custom_eval = repo / "synthetic_evals" / "custom-eval.jsonl"
    text = _write_jsonl(custom_eval, eval_rows)
    eval_manifest = (
        repo
        / "ml"
        / "data_generation"
        / "manifests"
        / "p6-creative-independent-v1.manifest.json"
    )
    manifest = json.loads(eval_manifest.read_text(encoding="utf-8"))
    manifest["file_hash"] = colab_train._canonical_sha256_text(text)
    manifest["file_sha256"] = colab_train._sha256_bytes(text.encode("utf-8"))
    eval_manifest.write_text(json.dumps(manifest), encoding="utf-8")
    config = _read_config("p6-creative-qwen05b-lora-smoke-v1.json")
    config["evaluation"]["dataset"] = "synthetic_evals/custom-eval.jsonl"
    config_path = _write_config(
        repo / "ml" / "training" / "configs" / "p6-creative-qwen05b-lora-smoke-v1.json",
        config,
    )
    with pytest.raises(colab_train.ConfigValidationError, match="allow-nonstandard"):
        colab_train.build_bundle(repo, config_path, tmp_path / "work_no_flag")
    # Explicit override relaxes only the synthetic eval path location, never human safety.
    bundle = colab_train.build_bundle(
        repo,
        config_path,
        tmp_path / "work_with_flag",
        allow_nonstandard_eval_path=True,
    )
    assert bundle.safety["synthetic_only"] is True
    custom_rows = [
        json.loads(line) for line in custom_eval.read_text(encoding="utf-8").splitlines()
    ]
    custom_rows[0]["provenance"]["human_authored"] = True
    _write_jsonl(custom_eval, custom_rows)
    with pytest.raises(colab_train.DataSafetyError, match="human_authored"):
        colab_train.build_bundle(
            repo,
            config_path,
            tmp_path / "work_human",
            allow_nonstandard_eval_path=True,
        )


def test_guard_rejects_tampered_file_missing_manifest_and_bad_counts(
    tmp_path: Path,
) -> None:
    repo = _make_fixture_repo(tmp_path)
    config_path = _config_path(repo, "p6-creative-qwen05b-lora-smoke-v1.json")
    train_path = repo / "datasets" / "raw" / "p6-creative-v1" / "train.jsonl"
    original = train_path.read_bytes()
    rows = [json.loads(line) for line in original.decode("utf-8").splitlines()]
    rows[0]["prompt"] = "Tampered prompt text."
    _write_jsonl(train_path, rows)
    with pytest.raises(colab_train.DataSafetyError, match="hash mismatch"):
        colab_train.build_bundle(repo, config_path, tmp_path / "work_tamper")
    train_path.write_bytes(original)

    manifest_path = (
        repo / "ml" / "data_generation" / "manifests" / "p6-creative-v1.manifest.json"
    )
    original_manifest = manifest_path.read_bytes()
    manifest = json.loads(original_manifest.decode("utf-8"))
    manifest["counts"]["validation"] = 2
    manifest["counts"]["total"] = 4
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    with pytest.raises(colab_train.DataSafetyError, match="record count"):
        colab_train.build_bundle(repo, config_path, tmp_path / "work_count")
    manifest_path.write_bytes(original_manifest)

    manifest["file_hashes"].pop("train.jsonl")
    manifest["counts"]["validation"] = 1
    manifest["counts"]["total"] = 3
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    with pytest.raises(colab_train.DataSafetyError, match="not covered by manifest"):
        colab_train.build_bundle(repo, config_path, tmp_path / "work_missing_hash")

    manifest_path.unlink()
    with pytest.raises(colab_train.ConfigValidationError, match="manifest not found"):
        colab_train.build_bundle(repo, config_path, tmp_path / "work_no_manifest")


def test_real_v1_dataset_passes_safety_guard_if_present() -> None:
    required = [
        REPO_ROOT / "datasets" / "raw" / "p6-creative-v1" / "train.jsonl",
        REPO_ROOT / "datasets" / "raw" / "p6-creative-v1" / "validation.jsonl",
        REPO_ROOT / "ml" / "data_generation" / "manifests" / "p6-creative-v1.manifest.json",
        REPO_ROOT / "datasets" / "raw" / "p6-creative-independent-v1.jsonl",
        REPO_ROOT
        / "ml"
        / "data_generation"
        / "manifests"
        / "p6-creative-independent-v1.manifest.json",
    ]
    if not all(path.is_file() for path in required):
        pytest.skip("raw p6-creative-v1 dataset is not present")
    config = _read_config("p6-creative-qwen05b-lora-smoke-v1.json")
    info = colab_train.verify_dataset_safety(config, REPO_ROOT)
    assert info["dataset"]["version"] == "p6-creative-v1"
    assert info["safety"]["record_counts"]["train"] == 3420
    assert info["safety"]["record_counts"]["validation"] == 539
    assert info["safety"]["record_counts"]["independent_eval"] == 680


# ---------------------------------------------------------------------------
# Dry-run command generation
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "config_name",
    [
        "p6-creative-qwen05b-lora-smoke-v1.json",
        "p6-creative-qwen15b-qlora-smoke-v1.json",
        "p6-creative-qwen05b-lora-triage-v2.json",
        "p6-creative-qwen05b-lora-v2.json",
        "p6-creative-qwen3b-qlora-v2.json",
    ],
)
def test_dry_run_generates_ordered_commands_and_provenance(
    tmp_path: Path, config_name: str, capsys: pytest.CaptureFixture[str]
) -> None:
    repo = _make_fixture_repo(tmp_path)
    work_dir = tmp_path / "dry"
    rc = colab_train.main(
        [
            "--repo-root",
            str(repo),
            "--config",
            f"ml/training/configs/{config_name}",
            "--dry-run",
            "--work-dir",
            str(work_dir),
        ]
    )
    assert rc == 0
    output = capsys.readouterr().out
    assert "Dry run OK" in output
    assert "colab new" in output
    config = _read_config(config_name)
    provenance = json.loads(
        (work_dir / "run_provenance.json").read_text(encoding="utf-8")
    )
    assert provenance["mode"] == "dry_run"
    assert provenance["status"] == "dry_run"
    assert "started_at" not in provenance
    steps = [entry["step"] for entry in provenance["commands"]]
    assert steps == [
        "new",
        "install",
        "prepare_remote",
        "upload_bundle",
        "exec_remote",
        "download_artifacts",
        "download_summary",
        "download_log",
        "export_session_log",
        "stop",
    ]
    commands = [entry["argv"] for entry in provenance["commands"]]
    assert commands[0][:4] == ["colab", "new", "-s", provenance["session_name"]]
    assert "--gpu" in commands[0] and "T4" in commands[0]
    assert provenance["session_name"].startswith("weave-")
    assert len(provenance["session_name"]) <= 63
    assert commands[1][0:3] == ["colab", "install", "-s"]
    assert "torch==2.6.0" in commands[1]
    assert "torchvision==0.21.0" in commands[1]
    assert "transformers==4.46.3" in commands[1]
    assert "peft==0.13.2" in commands[1]
    assert "lark==1.3.1" in commands[1]
    assert commands[2][0:4] == ["colab", "exec", "-s", provenance["session_name"]]
    assert "-f" in commands[2] and "remote_prepare.py" in commands[2][-1]
    assert commands[3][0:4] == ["colab", "upload", "-s", provenance["session_name"]]
    assert commands[3][-1] == (
        f"/content/weave_colab/{config['run_id']}/bundle.tar.gz"
    )
    assert commands[4][0:4] == ["colab", "exec", "-s", provenance["session_name"]]
    assert commands[4][commands[4].index("--timeout") + 1] == "0"
    assert "-f" in commands[4] and "remote_bootstrap.py" in commands[4][-1]
    assert "--" not in commands[2]
    assert "--" not in commands[4]
    assert commands[-1][0:4] == ["colab", "stop", "-s", provenance["session_name"]]
    assert provenance["bundle_sha256"] == colab_train._sha256_file(
        Path(provenance["bundle_path"])
    )
    assert provenance["dataset_version"] == config["dataset_version"]
    assert provenance["safety"]["human_authored_records"] == 0
    prepare_text = (work_dir / "remote_prepare.py").read_text(encoding="utf-8")
    compile(prepare_text, "remote_prepare.py", "exec")
    assert f"/content/weave_colab/{config['run_id']}" in prepare_text
    assert provenance["prepare_remote_sha256"] == colab_train._sha256_file(
        work_dir / "remote_prepare.py"
    )
    bootstrap_text = (work_dir / "remote_bootstrap.py").read_text(encoding="utf-8")
    compile(bootstrap_text, "remote_bootstrap.py", "exec")
    assert provenance["bundle_sha256"] in bootstrap_text
    assert "PYTHONDONTWRITEBYTECODE" in bootstrap_text
    assert (work_dir / "bundle_manifest.json").is_file()
    assert (work_dir / "bundle.tar.gz.sha256").is_file()


def test_dry_run_flags_keep_session_and_high_mem(tmp_path: Path) -> None:
    repo = _make_fixture_repo(tmp_path)
    work_dir = tmp_path / "dry_flags"
    rc = colab_train.main(
        [
            "--repo-root",
            str(repo),
            "--config",
            "ml/training/configs/p6-creative-qwen15b-qlora-smoke-v1.json",
            "--dry-run",
            "--work-dir",
            str(work_dir),
            "--high-mem",
            "--keep-session",
            "--gpu",
            "L4",
        ]
    )
    assert rc == 0
    provenance = json.loads(
        (work_dir / "run_provenance.json").read_text(encoding="utf-8")
    )
    steps = [entry["step"] for entry in provenance["commands"]]
    assert "stop" not in steps
    assert provenance["high_mem"] is True
    assert provenance["gpu"] == "L4"
    new_argv = provenance["commands"][0]["argv"]
    assert "--high-mem" in new_argv
    assert "L4" in new_argv


def test_dry_run_isolated_colab_state_file(tmp_path: Path) -> None:
    repo = _make_fixture_repo(tmp_path)
    work_dir = tmp_path / "dry_isolated"
    state_path = tmp_path / "state" / "run-a.json"
    rc = colab_train.main(
        [
            "--repo-root",
            str(repo),
            "--config",
            "ml/training/configs/p6-creative-qwen15b-qlora-v2.json",
            "--dry-run",
            "--work-dir",
            str(work_dir),
            "--colab-config",
            str(state_path),
        ]
    )
    assert rc == 0
    provenance = json.loads(
        (work_dir / "run_provenance.json").read_text(encoding="utf-8")
    )
    resolved_state = str(state_path.resolve())
    assert provenance["colab_state_path"] == resolved_state
    for entry in provenance["commands"]:
        argv = entry["argv"]
        assert argv[0:4] == ["colab", "--config", resolved_state, argv[3]]
        assert argv[3] in {
            "new",
            "install",
            "exec",
            "upload",
            "download",
            "log",
            "stop",
        }


# ---------------------------------------------------------------------------
# Fake colab CLI execution ordering and guaranteed stop
# ---------------------------------------------------------------------------


def _run_fake_colab(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    *,
    fail_stage: str = "",
    keep_session: bool = False,
    connection_lost: bool = False,
) -> tuple[dict[str, Any], Path, Path]:
    repo = _make_fixture_repo(tmp_path)
    config_name = "p6-creative-qwen05b-lora-smoke-v1.json"
    config_path = _config_path(repo, config_name)
    work_dir = tmp_path / "run"
    bundle = colab_train.build_bundle(repo, config_path, work_dir)
    fake_script = tmp_path / "fake_colab.py"
    fake_script.write_text(FAKE_COLAB_SCRIPT, encoding="utf-8")
    plan = colab_train.build_plan(
        bundle,
        repo,
        work_dir,
        colab_bin=str(fake_script),
        keep_session=keep_session,
    )
    artifacts, _out_dir = _fake_artifacts(tmp_path, config_name.removesuffix(".json"))
    artifacts_sha = colab_train._sha256_file(artifacts)
    summary = _write_fake_summary(
        tmp_path,
        bundle_sha256=bundle.bundle_sha256,
        artifacts_sha256=artifacts_sha,
        artifacts_bytes=artifacts.stat().st_size,
    )
    log_path = tmp_path / "fake_colab_calls.jsonl"
    monkeypatch.setenv("FAKE_COLAB_LOG", str(log_path))
    monkeypatch.setenv("FAKE_COLAB_ARTIFACTS", str(artifacts))
    monkeypatch.setenv("FAKE_COLAB_SUMMARY", str(summary))
    monkeypatch.setenv("FAKE_COLAB_FAIL_STAGE", fail_stage)
    monkeypatch.setenv("FAKE_COLAB_CONNECTION_LOST", "1" if connection_lost else "")
    provenance = colab_train.execute_plan(
        plan=plan,
        bundle=bundle,
        repo_root=repo,
        work_dir=work_dir,
        config_rel=f"ml/training/configs/{config_name}",
        colab_bin=str(fake_script),
        allow_unsupported_platform=True,
        platform_name="Linux",
        local_output_dir=tmp_path / "local_out",
        local_result_path=tmp_path / "local_result.json",
    )
    return provenance, log_path, work_dir


def test_fake_colab_success_order_and_stop(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    provenance, log_path, work_dir = _run_fake_colab(tmp_path, monkeypatch)
    calls = [
        json.loads(line)
        for line in log_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    stages = [call[0] for call in calls]
    assert stages == [
        "new",
        "install",
        "exec",
        "upload",
        "exec",
        "download",
        "download",
        "download",
        "log",
        "stop",
    ]
    assert provenance["status"] == "succeeded"
    assert provenance["error"] is None
    assert [entry["step"] for entry in provenance["step_results"]][-1] == "stop"
    assert provenance["step_results"][-1]["argv"][-2:] == [
        "-s",
        provenance["session_name"],
    ]
    stored = json.loads(
        (work_dir / "run_provenance.json").read_text(encoding="utf-8")
    )
    assert stored["status"] == "succeeded"
    assert stored["bundle_sha256"] == colab_train._sha256_file(
        Path(stored["bundle_path"])
    )
    assert "started_at" in stored and "finished_at" in stored
    local_out = tmp_path / "local_out"
    assert (local_out / "training_result.json").is_file()
    assert (local_out / "adapter_config.json").is_file()
    assert (tmp_path / "local_result.json").is_file()
    archived = tmp_path / "local_result.provenance.json"
    assert archived.is_file()
    archived_payload = json.loads(archived.read_text(encoding="utf-8"))
    assert archived_payload["status"] == "succeeded"
    assert archived_payload["provenance_archive_path"] == str(archived.resolve())
    assert archived_payload["downloaded_artifacts"]["sha256"] == colab_train._sha256_file(
        work_dir / "artifacts.tar.gz"
    )
    assert (work_dir / "colab-transcript.log").is_file()


def test_fake_colab_recovers_when_exec_websocket_connection_is_lost(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(colab_train, "REMOTE_RECOVERY_POLL_SECONDS", 0.01)
    provenance, log_path, work_dir = _run_fake_colab(
        tmp_path, monkeypatch, connection_lost=True
    )
    calls = [
        json.loads(line)
        for line in log_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    stages = [call[0] for call in calls]
    assert "ls" in stages
    assert stages[-1] == "stop"
    assert provenance["status"] == "succeeded"
    results = provenance["step_results"]
    exec_results = [entry for entry in results if entry["step"] == "exec_remote"]
    assert len(exec_results) == 1 and exec_results[0]["returncode"] == 1
    recovery = [entry for entry in results if entry["step"] == "recover_remote"]
    assert len(recovery) == 1 and recovery[0]["poll_attempts"] >= 1
    assert results[-1]["step"] == "stop"
    assert (tmp_path / "local_result.json").is_file()
    assert (work_dir / "run_provenance.json").is_file()


def test_fake_colab_stop_runs_in_finally_on_failure(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    provenance, log_path, work_dir = _run_fake_colab(
        tmp_path, monkeypatch, fail_stage="exec_remote"
    )
    calls = [
        json.loads(line)
        for line in log_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    assert calls[-1][0] == "stop"
    assert [call[0] for call in calls].count("stop") == 1
    assert provenance["status"] == "failed"
    assert "exec_remote" in (provenance["error"] or "")
    stop_results = [
        entry for entry in provenance["step_results"] if entry["step"] == "stop"
    ]
    assert len(stop_results) == 1
    assert stop_results[0]["returncode"] == 0
    assert provenance["step_results"][-1]["step"] == "stop"
    stored = json.loads(
        (work_dir / "run_provenance.json").read_text(encoding="utf-8")
    )
    assert stored["status"] == "failed"
    assert not (tmp_path / "local_result.provenance.json").exists()


def test_fake_colab_keep_session_skips_stop(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    provenance, log_path, _work_dir = _run_fake_colab(
        tmp_path, monkeypatch, keep_session=True
    )
    calls = [
        json.loads(line)
        for line in log_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    assert all(call[0] != "stop" for call in calls)
    assert provenance["status"] == "succeeded"
    assert provenance["stop_skipped"] == "keep_session=true (debug)"


def test_eval_bootstrap_render_and_adapter_archive(tmp_path: Path) -> None:
    adapter_dir = tmp_path / "adapter"
    adapter_dir.mkdir()
    (adapter_dir / "adapter_config.json").write_text('{"r":16}\n', encoding="utf-8")
    (adapter_dir / "adapter_model.safetensors").write_bytes(b"weights\n")
    archive_a = tmp_path / "adapter-a.tar.gz"
    archive_b = tmp_path / "adapter-b.tar.gz"
    info_a = colab_eval.build_adapter_archive(adapter_dir, archive_a)
    info_b = colab_eval.build_adapter_archive(adapter_dir, archive_b)
    assert archive_a.read_bytes() == archive_b.read_bytes()
    assert info_a["sha256"] == info_b["sha256"]
    assert info_a["files"] == ["adapter_config.json", "adapter_model.safetensors"]
    render_dir = tmp_path / "eval_work"
    spec = {
        "run_id": "p6-creative-qwen15b-qlora-triage-v2",
        "bundle_sha256": "a" * 64,
        "adapter_sha256": info_a["sha256"],
        "remote_work_dir": "/content/weave_colab/run-eval",
        "remote_bundle_path": "/content/weave_colab/run-eval/eval_bundle.tar.gz",
        "remote_adapter_path": "/content/weave_colab/run-eval/adapter.tar.gz",
        "eval_dtype": "float16",
    }
    bootstrap = colab_eval._render_eval_bootstrap(REPO_ROOT, render_dir, spec)
    text = bootstrap.read_text(encoding="utf-8")
    compile(text, "remote_eval_bootstrap.py", "exec")
    assert "__EVAL_RUN_SPEC_JSON__" not in text
    assert info_a["sha256"] in text
    assert "WEAVE_EVAL_STATUS=succeeded" in text
    assert "snapshot_download(repo_id=model_id)" in text
    assert "caching base model files for offline evaluation" in text
    assert '"--timeout-seconds"' in text
    assert 'evaluation_cfg["timeout_seconds"]' in text
    empty_dir = tmp_path / "empty_adapter"
    empty_dir.mkdir()
    with pytest.raises(colab_train.ConfigValidationError, match="adapter_config"):
        colab_eval.build_adapter_archive(empty_dir, tmp_path / "bad.tar.gz")


def test_fake_colab_eval_only_success_stop_and_provenance(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = _make_fixture_repo(tmp_path)
    config_name = "p6-creative-qwen15b-qlora-triage-v2.json"
    config_path = _config_path(repo, config_name)
    config = _read_config(config_name)
    pre_work = tmp_path / "prebuild"
    bundle = colab_train.build_bundle(repo, config_path, pre_work)
    adapter_dir = tmp_path / "trained_adapter"
    adapter_dir.mkdir()
    (adapter_dir / "adapter_config.json").write_text('{"r":16}\n', encoding="utf-8")
    (adapter_dir / "adapter_model.safetensors").write_bytes(b"weights\n")
    stage_dir = tmp_path / "fake_eval_stage"
    (stage_dir / "evaluation").mkdir(parents=True)
    (stage_dir / "evaluation" / "validation.json").write_text(
        '{"metrics": {}}\n', encoding="utf-8"
    )
    artifacts = tmp_path / "fake_eval_artifacts.tar.gz"
    artifacts_info = remote_train.write_artifacts_tar_gz(stage_dir, artifacts)
    summary = {
        "status": "succeeded",
        "mode": "eval",
        "run_id": config["run_id"],
        "bundle_sha256": bundle.bundle_sha256,
        "artifacts": artifacts_info,
        "reports": {
            "validation": {
                "report": "evaluation/validation.json",
                "sha256": colab_train._sha256_file(
                    stage_dir / "evaluation" / "validation.json"
                ),
            }
        },
    }
    summary_path = tmp_path / "fake_eval_summary.json"
    summary_path.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    fake_script = tmp_path / "fake_eval_colab.py"
    fake_script.write_text(
        """import json
import os
import shutil
import sys
from pathlib import Path

args = sys.argv[1:]
if "--config" in args:
    index = args.index("--config")
    del args[index : index + 2]
with Path(os.environ["FAKE_EVAL_COLAB_LOG"]).open("a", encoding="utf-8") as handle:
    handle.write(json.dumps(args) + "\\n")
stage = args[0]
if stage == "download":
    remote = args[-2]
    local = args[-1]
    if remote.endswith("artifacts.tar.gz"):
        shutil.copyfile(os.environ["FAKE_EVAL_ARTIFACTS"], local)
    elif remote.endswith("remote_summary.json"):
        shutil.copyfile(os.environ["FAKE_EVAL_SUMMARY"], local)
    elif remote.endswith("eval_run.log"):
        Path(local).write_text("fake eval log\\n", encoding="utf-8")
elif stage == "log":
    output = args[args.index("-o") + 1]
    Path(output).write_text("# fake eval session log\\n", encoding="utf-8")
print(f"fake eval colab {stage} ok", flush=True)
""",
        encoding="utf-8",
    )
    calls_log = tmp_path / "fake_eval_calls.jsonl"
    monkeypatch.setenv("FAKE_EVAL_COLAB_LOG", str(calls_log))
    monkeypatch.setenv("FAKE_EVAL_ARTIFACTS", str(artifacts))
    monkeypatch.setenv("FAKE_EVAL_SUMMARY", str(summary_path))
    work_dir = tmp_path / "eval_work"
    local_out = tmp_path / "local_out_eval"
    rc = colab_eval.main(
        [
            "--repo-root",
            str(repo),
            "--config",
            f"ml/training/configs/{config_name}",
            "--adapter-dir",
            str(adapter_dir),
            "--work-dir",
            str(work_dir),
            "--local-output-dir",
            str(local_out),
            "--colab-bin",
            str(fake_script),
            "--allow-unsupported-platform",
            "--colab-config",
            str(tmp_path / "eval_state.json"),
        ]
    )
    assert rc == 0
    calls = [
        json.loads(line)
        for line in calls_log.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    stages = [call[0] for call in calls]
    assert stages == [
        "new",
        "install",
        "exec",
        "upload",
        "upload",
        "exec",
        "download",
        "download",
        "download",
        "log",
        "stop",
    ]
    provenance = json.loads(
        (work_dir / "run_provenance.json").read_text(encoding="utf-8")
    )
    assert provenance["status"] == "succeeded"
    assert provenance["adapter_sha256"] == colab_eval.build_adapter_archive(
        adapter_dir, tmp_path / "compare_adapter.tar.gz"
    )["sha256"]
    copied = (
        repo
        / "ml"
        / "evaluation"
        / "results"
        / f"{config['run_id']}-validation.json"
    )
    assert copied.is_file()
    assert (local_out / "evaluation" / "validation.json").is_file()
    archived = (
        repo
        / "ml"
        / "training"
        / "results"
        / f"{config['run_id']}.eval.provenance.json"
    )
    assert archived.is_file()


def test_windows_real_run_fails_clearly_without_colab(tmp_path: Path) -> None:
    repo = _make_fixture_repo(tmp_path)
    config_path = _config_path(repo, "p6-creative-qwen05b-lora-smoke-v1.json")
    work_dir = tmp_path / "run_win"
    bundle = colab_train.build_bundle(repo, config_path, work_dir)
    plan = colab_train.build_plan(bundle, repo, work_dir)
    with pytest.raises(colab_train.ColabTrainingError, match="WSL2"):
        colab_train.execute_plan(
            plan=plan,
            bundle=bundle,
            repo_root=repo,
            work_dir=work_dir,
            config_rel="ml/training/configs/p6-creative-qwen05b-lora-smoke-v1.json",
            platform_name="Windows",
        )
    provenance = json.loads(
        (work_dir / "run_provenance.json").read_text(encoding="utf-8")
    )
    assert provenance["status"] == "failed"
    assert "WSL2" in provenance["error"]
