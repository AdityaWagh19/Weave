"""Backup/restore reproducibility and integrity tests."""

from __future__ import annotations

import io
import json
import zipfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from weave_api.backup import create_backup, restore_backup
from weave_api.domain_io import parse_draft_document
from weave_api.exports import reproduce_from_bundle
from weave_api.main import create_app
from weave_simulator import simulate_draft

from tests.api.conftest import (
    SMALL_DEMO_PROMPT,
    create_design_with_run,
    make_settings,
)


def test_backup_restore_reloads_persisted_design_and_reproduces_hashes(
    tmp_path: Path,
) -> None:
    source_settings = make_settings(tmp_path / "source")
    app = create_app(source_settings)
    with TestClient(app) as client:
        design_id, run = create_design_with_run(client, SMALL_DEMO_PROMPT)
        backup_path = tmp_path / "backup.zip"
        report = create_backup(source_settings, backup_path)
        assert report["ok"] is True
        assert report["artifact_count"] >= len(run["artifacts"]) - 3
        assert report["tables"]["designs"] == 1
        assert report["tables"]["design_versions"] == 1
        assert report["tables"]["artifact_objects"] > 0

    # Restore into a completely fresh DB + artifact store.
    restored_settings = make_settings(tmp_path / "restored")
    restore_report = restore_backup(backup_path, restored_settings)
    assert restore_report["ok"] is True, restore_report
    assert restore_report["artifacts_checked"] == restore_report["artifacts_ok"]
    assert restore_report["missing"] == [] and restore_report["corrupt"] == []
    assert restore_report["artifacts_restored"] == report["artifact_count"]

    restored_app = create_app(restored_settings)
    with TestClient(restored_app) as client:
        assert client.get("/api/v1/ready").status_code == 200
        detail = client.get(f"/api/v1/designs/{design_id}")
        assert detail.status_code == 200, detail.text
        loaded = detail.json()["latest_run"]
        assert loaded["version_id"] == run["version_id"]
        assert loaded["status"] == "ok"
        assert loaded["pattern"]["artifact_hash"] == run["pattern"]["artifact_hash"]
        assert loaded["draft"]["draft_hash"] == run["draft"]["draft_hash"]
        assert loaded["simulation"]["simulation_hash"] == run["simulation"]["simulation_hash"]
        assert loaded["simulation"]["final_matrix"] == run["simulation"]["final_matrix"]
        assert loaded["preview_svg"] == run["preview_svg"]
        for artifact in loaded["artifacts"]:
            download = client.get(f"/api/v1/artifacts/{artifact['hash']}")
            assert download.status_code == 200
        exported = client.get(f"/api/v1/designs/{design_id}/export?format=zip")
        assert exported.status_code == 200
        roundtrip = reproduce_from_bundle(exported.content)
        assert roundtrip["simulation_hash"] == run["simulation"]["simulation_hash"]

    # Re-simulate directly from restored draft artifact and compare hashes.
    draft = parse_draft_document(run["draft"])
    resimulated = simulate_draft(draft)
    assert resimulated.ok is True
    assert resimulated.simulation_hash == run["simulation"]["simulation_hash"]
    assert resimulated.final_matrix == tuple(
        "".join(str(cell) for cell in row) for row in run["simulation"]["final_matrix"]
    )


def test_restore_refuses_non_empty_target_without_replace(tmp_path: Path) -> None:
    source_settings = make_settings(tmp_path / "source")
    app = create_app(source_settings)
    with TestClient(app) as client:
        create_design_with_run(client, SMALL_DEMO_PROMPT)
    backup_path = tmp_path / "backup.zip"
    create_backup(source_settings, backup_path)
    restore_backup(backup_path, make_settings(tmp_path / "first-restore"))
    with pytest.raises(ValueError, match="not empty"):
        restore_backup(backup_path, make_settings(tmp_path / "first-restore"))
    replaced = restore_backup(
        backup_path, make_settings(tmp_path / "first-restore"), replace=True
    )
    assert replaced["ok"] is True


def test_restore_detects_tampered_backup_archive(tmp_path: Path) -> None:
    source_settings = make_settings(tmp_path / "source")
    app = create_app(source_settings)
    with TestClient(app) as client:
        _design_id, run = create_design_with_run(client, SMALL_DEMO_PROMPT)
    backup_path = tmp_path / "backup.zip"
    create_backup(source_settings, backup_path)

    with zipfile.ZipFile(backup_path) as archive:
        files = {name: archive.read(name) for name in archive.namelist()}
        manifest = json.loads(files["manifest.json"])
        artifact = manifest["artifacts"][0]
        files[artifact["path"]] = files[artifact["path"]] + b"tamper"
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w") as tampered:
            for name, data in files.items():
                tampered.writestr(name, data)
        tampered_path = tmp_path / "tampered.zip"
        tampered_path.write_bytes(buffer.getvalue())
    with pytest.raises(ValueError, match="hash mismatch"):
        restore_backup(tampered_path, make_settings(tmp_path / "bad-restore"))

    # Backing up a corrupted artifact store is refused.
    from weave_api.artifacts import ArtifactCorruptError, FilesystemArtifactStore

    store = FilesystemArtifactStore(source_settings.artifact_root)
    digest = run["artifacts"][0]["hash"]
    store._path(digest).write_bytes(b"corrupt")
    with pytest.raises(ArtifactCorruptError):
        create_backup(source_settings, tmp_path / "should-fail.zip")
