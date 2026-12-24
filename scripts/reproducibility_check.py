"""End-to-end reproducibility and backup/restore verification for WEAVE P9.

Runs a complete design request through the API (compile -> pattern -> validation
-> draft -> simulation -> creative preview -> exports), independently reproduces
the hash chain from the exported DSL in the core packages, creates a logical
backup (DB + artifact store), restores it into a completely fresh SQLite DB and
artifact store, reloads the accepted design, verifies every artifact hash,
re-simulates the restored draft and compares all logical hashes.

Usage::

    .venv\\Scripts\\python.exe scripts/reproducibility_check.py --work-dir <dir>

Without --work-dir a temporary directory is used and removed on exit. No
network access or secrets are used. Output is JSON on stdout (exit code 0 only
if every check passes).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import tempfile
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
for _relative in (
    "packages/domain/src",
    "packages/dsl/src",
    "packages/compiler/src",
    "packages/patterns/src",
    "packages/validation/src",
    "packages/drafts/src",
    "packages/simulator/src",
    "packages/language/src",
    "packages/design/src",
    "apps/api/src",
):
    _path = str(ROOT / _relative)
    if _path not in sys.path:
        sys.path.insert(0, _path)

from fastapi.testclient import TestClient  # noqa: E402
from weave_api import __version__ as api_version  # noqa: E402
from weave_api.backup import BACKUP_FORMAT, create_backup, restore_backup  # noqa: E402
from weave_api.config import Settings  # noqa: E402
from weave_api.domain_io import (  # noqa: E402
    ir_from_document,
    parse_draft_document,
)
from weave_api.exports import reproduce_from_bundle, verify_bundle_zip  # noqa: E402
from weave_api.main import create_app  # noqa: E402
from weave_compiler import COMPILER_VERSION, IR_VERSION, compile_source  # noqa: E402
from weave_design import (  # noqa: E402
    LOWERING_SCHEMA_VERSION,
    MOTIF_SCHEMA_VERSION,
    PREVIEW_SCHEMA_VERSION,
    REALIZATION_SCHEMA_VERSION,
    SESSION_SCHEMA_VERSION,
)
from weave_domain import ARTIFACT_SCHEMA_VERSION  # noqa: E402
from weave_drafts import (  # noqa: E402
    DRAFT_ALGORITHM_VERSION,
    DRAFT_COMPILER_VERSION,
    DRAFT_SCHEMA_VERSION,
    PROFILE_VERSION,
    generate_draft,
)
from weave_language import (  # noqa: E402
    DESIGN_SPEC_SCHEMA_VERSION,
    MODEL_PROMPT_TEMPLATE_VERSION,
    MODEL_TARGET_SCHEMA_VERSION,
)
from weave_patterns import (  # noqa: E402
    PATTERN_GENERATOR_VERSION,
    PATTERN_SCHEMA_VERSION,
    generate_pattern,
)
from weave_simulator import (  # noqa: E402
    EVENT_SCHEMA_VERSION,
    RESULT_SCHEMA_VERSION,
    SIMULATOR_VERSION,
    SNAPSHOT_SCHEMA_VERSION,
    STATE_SCHEMA_VERSION,
    simulate_draft,
)
from weave_validation import (  # noqa: E402
    RULE_SET_VERSION,
    VALIDATION_SCHEMA_VERSION,
    VALIDATOR_VERSION,
    validate_pattern_from_ir,
)

REPRO_PROMPT = (
    "A navy 2/2 twill scarf with a 4x4 repeat, 20 cm wide and 160 cm long, "
    "and a four-pick float limit."
)


def _versions() -> dict[str, str]:
    return {
        "api": api_version,
        "artifact_schema": ARTIFACT_SCHEMA_VERSION,
        "design_spec_schema": DESIGN_SPEC_SCHEMA_VERSION,
        "model_prompt_template": MODEL_PROMPT_TEMPLATE_VERSION,
        "model_target_schema": MODEL_TARGET_SCHEMA_VERSION,
        "grammar": "1.0",
        "ir": IR_VERSION,
        "compiler": COMPILER_VERSION,
        "pattern_generator": PATTERN_GENERATOR_VERSION,
        "pattern_schema": PATTERN_SCHEMA_VERSION,
        "validator": VALIDATOR_VERSION,
        "validation_schema": VALIDATION_SCHEMA_VERSION,
        "rule_set": RULE_SET_VERSION,
        "draft_compiler": DRAFT_COMPILER_VERSION,
        "draft_schema": DRAFT_SCHEMA_VERSION,
        "draft_algorithm": DRAFT_ALGORITHM_VERSION,
        "loom_profile": PROFILE_VERSION,
        "simulator": SIMULATOR_VERSION,
        "state_schema": STATE_SCHEMA_VERSION,
        "event_schema": EVENT_SCHEMA_VERSION,
        "snapshot_schema": SNAPSHOT_SCHEMA_VERSION,
        "simulation_result_schema": RESULT_SCHEMA_VERSION,
        "creative_motif_schema": MOTIF_SCHEMA_VERSION,
        "creative_lowering_schema": LOWERING_SCHEMA_VERSION,
        "creative_realization_schema": REALIZATION_SCHEMA_VERSION,
        "creative_preview_schema": PREVIEW_SCHEMA_VERSION,
        "creative_session_schema": SESSION_SCHEMA_VERSION,
        "backup_format": BACKUP_FORMAT,
        "alembic_revision": "0001_initial",
    }


def _hash_chain(run: dict[str, Any]) -> dict[str, str]:
    return {
        "ir_hash": run["ir_hash"],
        "pattern_hash": run["pattern"]["artifact_hash"],
        "validation_report_hash": run["validation"]["report_hash"],
        "draft_hash": run["draft"]["draft_hash"],
        "simulation_hash": run["simulation"]["simulation_hash"],
        "final_matrix_hash": run["simulation"]["final_matrix_hash"],
        "preview_content_hash": (run.get("preview") or {}).get("content_hash", ""),
    }


def _verify_artifacts(client: TestClient, run: dict[str, Any]) -> None:
    for artifact in run["artifacts"]:
        response = client.get(f"/api/v1/artifacts/{artifact['hash']}")
        if response.status_code != 200:
            raise RuntimeError(f"artifact {artifact['hash']} returned {response.status_code}")
        if hashlib.sha256(response.content).hexdigest() != artifact["hash"]:
            raise RuntimeError(f"artifact {artifact['hash']} hash mismatch")
        if len(response.content) != artifact["size_bytes"]:
            raise RuntimeError(f"artifact {artifact['hash']} size mismatch")


def run_check(work_dir: Path) -> dict[str, Any]:
    source_dir = work_dir / "source"
    restored_dir = work_dir / "restored"
    backup_path = work_dir / "backup.zip"
    for directory in (source_dir, restored_dir):
        directory.mkdir(parents=True, exist_ok=True)
    backup_path.unlink(missing_ok=True)

    source_settings = Settings(
        database_url=f"sqlite:///{(source_dir / 'weave.db').as_posix()}",
        artifact_root=source_dir / "artifacts",
        environment="reproducibility",
        log_level="ERROR",
        log_json=False,
        rate_limit_enabled=False,
    )
    source_app = create_app(source_settings)
    with TestClient(source_app) as client:
        created = client.post("/api/v1/designs", json={"name": "Repro Twill"})
        if created.status_code != 201:
            raise RuntimeError(f"design create failed: {created.text}")
        design_id = created.json()["design_id"]
        response = client.post(
            f"/api/v1/designs/{design_id}/requests", json={"prompt": REPRO_PROMPT}
        )
        if response.status_code != 200:
            raise RuntimeError(f"design request failed: {response.text}")
        run = response.json()
        if run["status"] != "ok" or not run["ok"]:
            raise RuntimeError(f"design request status: {run['status']}")
        _verify_artifacts(client, run)
        export_response = client.get(f"/api/v1/designs/{design_id}/export?format=zip")
        if export_response.status_code != 200:
            raise RuntimeError(f"export failed: {export_response.text}")
        export_bytes = export_response.content
        verify_bundle_zip(export_bytes)
        bundle_roundtrip = reproduce_from_bundle(export_bytes)
        if bundle_roundtrip["simulation_hash"] != run["simulation"]["simulation_hash"]:
            raise RuntimeError("export bundle reproduction hash mismatch")

    # Independent offline reproduction from exported DSL with the recorded versions.
    compiled = compile_source(run["dsl_source"])
    if not compiled.ok or compiled.ir is None:
        raise RuntimeError("offline DSL recompilation failed")
    ir = compiled.ir
    parsed_ir = ir_from_document(run["ir"])
    regenerated_pattern = generate_pattern(ir)
    regenerated_report = validate_pattern_from_ir(regenerated_pattern, ir)
    regenerated_draft = generate_draft(regenerated_pattern)
    if not regenerated_draft.ok:
        raise RuntimeError(f"offline draft regeneration failed: {regenerated_draft.verification}")
    restored_draft_core = parse_draft_document(run["draft"])
    regenerated_simulation = simulate_draft(restored_draft_core)
    if not regenerated_simulation.ok:
        raise RuntimeError("offline simulation regeneration failed")
    offline = {
        "ir_hash": ir.content_hash(),
        "parsed_ir_hash": parsed_ir.content_hash(),
        "pattern_hash": regenerated_pattern.artifact_hash(),
        "validation_report_hash": regenerated_report.report_hash(),
        "draft_hash": regenerated_draft.draft.artifact_hash(),
        "simulation_hash": regenerated_simulation.simulation_hash,
        "final_matrix_hash": regenerated_simulation.final_matrix_hash,
        "source_hashes": _hash_chain(run),
    }
    for key, source_key in (
        ("ir_hash", "ir_hash"),
        ("pattern_hash", "pattern_hash"),
        ("validation_report_hash", "validation_report_hash"),
        ("draft_hash", "draft_hash"),
        ("simulation_hash", "simulation_hash"),
        ("final_matrix_hash", "final_matrix_hash"),
    ):
        if offline[key] != offline["source_hashes"][source_key]:
            raise RuntimeError(f"offline reproduction mismatch for {key}")

    backup_report = create_backup(source_settings, backup_path)
    if not backup_report.get("ok"):
        raise RuntimeError("backup failed")
    backup_sha256 = hashlib.sha256(backup_path.read_bytes()).hexdigest()
    if backup_sha256 != backup_report["sha256"]:
        raise RuntimeError("backup sha256 mismatch")

    restored_settings = Settings(
        database_url=f"sqlite:///{(restored_dir / 'weave.db').as_posix()}",
        artifact_root=restored_dir / "artifacts",
        environment="reproducibility",
        log_level="ERROR",
        log_json=False,
        rate_limit_enabled=False,
    )
    restore_report = restore_backup(backup_path, restored_settings)
    if not restore_report.get("ok"):
        raise RuntimeError(f"restore failed: {restore_report}")
    if restore_report["missing"] or restore_report["corrupt"]:
        raise RuntimeError(f"restore integrity problems: {restore_report}")

    restored_app = create_app(restored_settings)
    with TestClient(restored_app) as client:
        if client.get("/api/v1/ready").status_code != 200:
            raise RuntimeError("restored API is not ready")
        detail = client.get(f"/api/v1/designs/{design_id}")
        if detail.status_code != 200:
            raise RuntimeError(f"restored design load failed: {detail.text}")
        restored_run = detail.json()["latest_run"]
        if restored_run["version_id"] != run["version_id"]:
            raise RuntimeError("restored version id mismatch")
        if _hash_chain(restored_run) != _hash_chain(run):
            raise RuntimeError("restored hash chain mismatch")
        _verify_artifacts(client, restored_run)
        restored_export = client.get(f"/api/v1/designs/{design_id}/export?format=zip")
        if restored_export.status_code != 200:
            raise RuntimeError("restored export failed")
        verify_bundle_zip(restored_export.content)
        restored_roundtrip = reproduce_from_bundle(restored_export.content)
        if restored_roundtrip["simulation_hash"] != run["simulation"]["simulation_hash"]:
            raise RuntimeError("restored export reproduction hash mismatch")
        if restored_run["simulation"]["final_matrix"] != run["simulation"]["final_matrix"]:
            raise RuntimeError("restored final matrix differs")

    # Re-simulate directly from the restored DB draft artifact.
    restored_draft = parse_draft_document(restored_run["draft"])
    re_simulated = simulate_draft(restored_draft)
    if not re_simulated.ok:
        raise RuntimeError("restored draft re-simulation failed")
    if re_simulated.simulation_hash != run["simulation"]["simulation_hash"]:
        raise RuntimeError("restored draft re-simulation hash mismatch")

    return {
        "schema": "weave-reproducibility-v1",
        "ok": True,
        "prompt": REPRO_PROMPT,
        "design_id": design_id,
        "version_id": run["version_id"],
        "versions": _versions(),
        "source_hashes": _hash_chain(run),
        "offline_reproduction": offline,
        "export_bundle": {
            "sha256": hashlib.sha256(export_bytes).hexdigest(),
            "roundtrip_simulation_hash": bundle_roundtrip["simulation_hash"],
        },
        "backup": {
            "path": str(backup_path),
            "sha256": backup_sha256,
            "size_bytes": backup_report["size_bytes"],
            "artifact_count": backup_report["artifact_count"],
            "tables": backup_report["tables"],
        },
        "restore": restore_report,
        "restored_reload": {
            "not_modified": True,
            "hash_chain_equal": True,
            "all_artifact_hashes_verified": True,
            "artifacts": len(restored_run["artifacts"]),
            "re_simulation_hash": re_simulated.simulation_hash,
            "final_matrix_hash": re_simulated.final_matrix_hash,
        },
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="WEAVE P9 reproducibility check")
    parser.add_argument("--work-dir", type=Path, default=None)
    args = parser.parse_args(argv)
    try:
        if args.work_dir is None:
            with tempfile.TemporaryDirectory(prefix="weave-repro-") as temp_dir:
                report = run_check(Path(temp_dir))
        else:
            work_dir = args.work_dir
            work_dir.mkdir(parents=True, exist_ok=True)
            report = run_check(work_dir)
    except Exception as error:  # pragma: no cover - CLI error surface
        print(json.dumps({"ok": False, "error": f"{type(error).__name__}: {error}"}, indent=2))
        return 1
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
