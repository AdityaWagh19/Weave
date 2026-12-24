"""Logical backup/restore utility for metadata DB + content-addressed artifacts.

SQLite and PostgreSQL share the same logical dump (all table rows as JSON plus
every artifact object bytes). Restore verifies every artifact SHA-256 before
inserting rows, recreates schema, restores artifacts via the atomic store, and
reports integrity. No database credentials/secrets are written to the archive.
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import sys
import zipfile
from datetime import datetime
from pathlib import Path
from typing import Any

from sqlalchemy import DateTime, select

from weave_api.artifacts import ArtifactService, FilesystemArtifactStore
from weave_api.config import Settings
from weave_api.db.maintenance import verify_artifact_integrity
from weave_api.db.models import Base
from weave_api.db.session import Database, create_database
from weave_api.util import iso_utc, utcnow

BACKUP_FORMAT = "weave-backup-v1"


def _serialize_value(value: Any) -> Any:
    if isinstance(value, datetime):
        return iso_utc(value)
    return value


def _deserialize_row(table: Any, row: dict[str, Any]) -> dict[str, Any]:
    converted: dict[str, Any] = {}
    for column in table.columns:
        if column.name not in row:
            continue
        value = row[column.name]
        if isinstance(column.type, DateTime) and isinstance(value, str):
            value = datetime.fromisoformat(value.replace("Z", "+00:00"))
        converted[column.name] = value
    return converted


def _dump_database(database: Database) -> dict[str, Any]:
    tables: dict[str, list[dict[str, Any]]] = {}
    with database.read_session() as session:
        for table in Base.metadata.sorted_tables:
            rows = session.execute(select(table)).mappings().all()
            tables[table.name] = [
                {key: _serialize_value(value) for key, value in dict(row).items()}
                for row in rows
            ]
    return {"format": "weave-logical-db-v1", "tables": tables}


def create_backup(settings: Settings, destination: str | Path) -> dict[str, Any]:
    """Create a verified ZIP backup of the metadata DB and artifact store."""
    destination_path = Path(destination)
    destination_path.parent.mkdir(parents=True, exist_ok=True)
    database = create_database(settings, create_schema=False)
    store = FilesystemArtifactStore(settings.artifact_root)
    try:
        db_dump = _dump_database(database)
        database_bytes = json.dumps(
            db_dump, sort_keys=True, separators=(",", ":"), default=str
        ).encode("utf-8")
        artifact_entries: list[tuple[str, str, bytes, str, int]] = []
        media_by_hash = {
            row["hash"]: row.get("media_type") or "application/octet-stream"
            for row in db_dump["tables"].get("artifact_objects", [])
        }
        for digest in sorted(store.iter_digests()):
            data = store.get(digest)  # verifies SHA-256; rejects corrupt objects
            artifact_entries.append(
                (
                    f"artifacts/{digest}",
                    digest,
                    data,
                    media_by_hash.get(digest, "application/octet-stream"),
                    len(data),
                )
            )
        manifest = {
            "format": BACKUP_FORMAT,
            "created_at": iso_utc(utcnow()),
            "database": {
                "file": "database.json",
                "sha256": hashlib.sha256(database_bytes).hexdigest(),
                "size_bytes": len(database_bytes),
                "tables": {
                    name: len(rows) for name, rows in db_dump["tables"].items()
                },
            },
            "artifacts": [
                {
                    "path": path,
                    "sha256": digest,
                    "media_type": media_type,
                    "size_bytes": size,
                }
                for path, digest, _data, media_type, size in artifact_entries
            ],
            "artifact_count": len(artifact_entries),
        }
        manifest_bytes = json.dumps(
            manifest, sort_keys=True, separators=(",", ":")
        ).encode("utf-8")
        buffer = io.BytesIO()
        fixed_date = (1980, 1, 1, 0, 0, 0)
        with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as archive:

            def _write(name: str, data: bytes) -> None:
                info = zipfile.ZipInfo(filename=name, date_time=fixed_date)
                info.compress_type = zipfile.ZIP_DEFLATED
                info.external_attr = 0o644 << 16
                archive.writestr(info, data)

            _write("manifest.json", manifest_bytes)
            _write("database.json", database_bytes)
            for path, _digest, data, _media, _size in artifact_entries:
                _write(path, data)
        destination_path.write_bytes(buffer.getvalue())
        return {
            "ok": True,
            "path": str(destination_path),
            "size_bytes": len(buffer.getvalue()),
            "sha256": hashlib.sha256(buffer.getvalue()).hexdigest(),
            "tables": manifest["database"]["tables"],
            "artifact_count": len(artifact_entries),
        }
    finally:
        database.dispose()


def restore_backup(
    source: str | Path,
    settings: Settings,
    *,
    replace: bool = False,
) -> dict[str, Any]:
    """Restore a backup ZIP into the configured DB and artifact store."""
    source_path = Path(source)
    try:
        archive = zipfile.ZipFile(source_path, "r")
    except (FileNotFoundError, zipfile.BadZipFile) as error:
        raise ValueError("backup archive is missing or invalid") from error
    with archive:
        names = set(archive.namelist())
        if "manifest.json" not in names or "database.json" not in names:
            raise ValueError("backup missing manifest/database")
        manifest = json.loads(archive.read("manifest.json"))
        if manifest.get("format") != BACKUP_FORMAT:
            raise ValueError("unsupported backup format")
        database_bytes = archive.read("database.json")
        if hashlib.sha256(database_bytes).hexdigest() != manifest["database"]["sha256"]:
            raise ValueError("backup database hash mismatch")
        artifact_blobs: dict[str, tuple[bytes, str]] = {}
        for entry in manifest.get("artifacts", []):
            path = entry.get("path")
            if path not in names:
                raise ValueError(f"backup artifact missing: {path}")
            data = archive.read(path)
            digest = hashlib.sha256(data).hexdigest()
            if digest != entry.get("sha256"):
                raise ValueError(f"backup artifact hash mismatch: {entry.get('sha256')}")
            if len(data) != entry.get("size_bytes"):
                raise ValueError("backup artifact size mismatch")
            artifact_blobs[digest] = (data, entry.get("media_type") or "application/octet-stream")
        db_dump = json.loads(database_bytes)
        if db_dump.get("format") != "weave-logical-db-v1":
            raise ValueError("unsupported database dump format")

    database = create_database(settings, create_schema=False)
    store = FilesystemArtifactStore(settings.artifact_root)
    service = ArtifactService(store)
    try:
        with database.session() as session:
            existing_tables = set(Base.metadata.tables)
            from sqlalchemy import inspect

            present = set(inspect(database.engine).get_table_names())
            if present & existing_tables:
                if not replace:
                    # Fresh databases have no rows; allow restoring into an
                    # initialized-but-empty schema, refuse over existing rows.
                    for table in Base.metadata.sorted_tables:
                        if table.name in present:
                            count = session.execute(select(table).limit(1)).first()
                            if count is not None:
                                raise ValueError(
                                    "target database is not empty; pass replace=True"
                                )
                else:
                    database.drop_all()
            database.create_all()
        # Restore artifacts first (write through atomic verified store).
        restored_artifacts = 0
        for digest, (data, media_type) in artifact_blobs.items():
            ref = store.put(data, media_type)
            if ref.hash != digest:
                raise ValueError("restored artifact digest mismatch")
            restored_artifacts += 1
        # Insert table rows in FK-safe order.
        with database.session() as session:
            for table in Base.metadata.sorted_tables:
                raw_rows = db_dump["tables"].get(table.name, [])
                if not raw_rows:
                    continue
                rows = [_deserialize_row(table, row) for row in raw_rows]
                session.execute(table.insert(), rows)
            session.flush()
        with database.session() as session:
            integrity = verify_artifact_integrity(session, service)
            artifact_rows = db_dump["tables"].get("artifact_objects", [])
            missing_objects = [
                row["hash"]
                for row in artifact_rows
                if row["hash"] not in artifact_blobs
            ]
        report = {
            "ok": not integrity["missing"] and not integrity["corrupt"],
            "database_tables": manifest["database"]["tables"],
            "artifacts_restored": restored_artifacts,
            "artifacts_checked": integrity["checked"],
            "artifacts_ok": integrity["ok"],
            "missing": integrity["missing"],
            "corrupt": integrity["corrupt"],
            "missing_from_archive": missing_objects,
        }
        if missing_objects:
            report["ok"] = False
        return report
    finally:
        database.dispose()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="WEAVE backup/restore utility")
    sub = parser.add_subparsers(dest="command", required=True)
    create_cmd = sub.add_parser("create", help="create a backup ZIP")
    create_cmd.add_argument("destination")
    create_cmd.add_argument("--database-url")
    create_cmd.add_argument("--artifact-root")
    restore_cmd = sub.add_parser("restore", help="restore a backup ZIP")
    restore_cmd.add_argument("source")
    restore_cmd.add_argument("--database-url")
    restore_cmd.add_argument("--artifact-root")
    restore_cmd.add_argument("--replace", action="store_true")
    args = parser.parse_args(argv)
    settings = Settings.from_env()
    overrides: dict[str, Any] = {}
    if getattr(args, "database_url", None):
        overrides["database_url"] = args.database_url
    if getattr(args, "artifact_root", None):
        overrides["artifact_root"] = Path(args.artifact_root)
    if overrides:
        settings = settings.with_overrides(**overrides)
    if args.command == "create":
        report = create_backup(settings, args.destination)
    else:
        report = restore_backup(args.source, settings, replace=args.replace)
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0 if report.get("ok", True) else 1


if __name__ == "__main__":  # pragma: no cover - CLI entry
    sys.exit(main())


backup_database = create_backup
restore_database = restore_backup


__all__ = [
    "BACKUP_FORMAT",
    "backup_database",
    "create_backup",
    "main",
    "restore_backup",
    "restore_database",
]
