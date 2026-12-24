"""Migration, integrity verification and repair helpers for the metadata DB."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from alembic import command
from alembic.config import Config
from sqlalchemy import inspect, select
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from weave_api.artifacts import (
    ArtifactCorruptError,
    ArtifactService,
    ArtifactStoreUnavailableError,
    FilesystemArtifactStore,
)
from weave_api.config import Settings
from weave_api.db.models import ArtifactObject, Base, Design, DesignRequest, DesignVersion
from weave_api.db.session import Database, create_database, normalize_database_url


def find_repo_root(start: Path | None = None) -> Path:
    current = (start or Path(__file__)).resolve()
    for parent in [current, *current.parents]:
        if (parent / "alembic.ini").is_file() and (parent / "apps" / "api").is_dir():
            return parent
    # Fallback: apps/api/src/weave_api/db/maintenance.py -> repository root
    return Path(__file__).resolve().parents[5]


def migrate_database(
    database_url: str,
    *,
    revision: str = "head",
    repo_root: Path | None = None,
) -> None:
    """Run Alembic migrations against ``database_url`` (Postgres or SQLite)."""
    root = repo_root or find_repo_root()
    config = Config(str(root / "alembic.ini"))
    config.set_main_option("script_location", str(root / "apps" / "api" / "alembic"))
    normalized = normalize_database_url(database_url)
    config.set_main_option("sqlalchemy.url", normalized)
    # Ensure relative SQLite paths have an existing parent directory.
    url = make_url(normalized)
    if url.get_backend_name() == "sqlite" and url.database and url.database != ":memory:":
        Path(url.database).parent.mkdir(parents=True, exist_ok=True)
    command.upgrade(config, revision)


def ensure_schema(database: Database) -> dict[str, Any]:
    """Create missing tables for local/dev/tests; returns table list."""
    Base.metadata.create_all(database.engine)
    tables = sorted(inspect(database.engine).get_table_names())
    return {"tables": tables, "count": len(tables)}


def verify_artifact_integrity(
    session: Session, artifact_service: ArtifactService
) -> dict[str, Any]:
    """Verify every registered object's bytes/size/hash in the artifact store."""
    rows = session.scalars(select(ArtifactObject).order_by(ArtifactObject.hash)).all()
    ok: list[str] = []
    missing: list[str] = []
    corrupt: list[str] = []
    for row in rows:
        try:
            artifact_service.get_bytes(session, row.hash)
            ok.append(row.hash)
        except ArtifactStoreUnavailableError:
            raise
        except ArtifactCorruptError:
            if artifact_service.store.exists(row.hash):
                corrupt.append(row.hash)
            else:
                missing.append(row.hash)
        except Exception:
            corrupt.append(row.hash)
    return {
        "checked": len(rows),
        "ok": len(ok),
        "missing": missing,
        "corrupt": corrupt,
        "ok_hashes": ok,
    }


def verify_design_integrity(
    session: Session, artifact_service: ArtifactService, design: Design
) -> dict[str, Any]:
    """Load-time integrity check for all artifacts linked to a design."""
    versions = session.scalars(
        select(DesignVersion)
        .where(DesignVersion.design_id == design.id)
        .order_by(DesignVersion.version_number)
    ).all()
    results: list[dict[str, Any]] = []
    problems: list[dict[str, Any]] = []
    for version in versions:
        for item in version.artifacts_json or []:
            digest = item.get("hash") if isinstance(item, dict) else None
            if not isinstance(digest, str):
                continue
            try:
                artifact_service.get_bytes(session, digest)
            except Exception as error:
                problems.append(
                    {
                        "version_id": version.id,
                        "hash": digest,
                        "error": type(error).__name__,
                    }
                )
        results.append({"version_id": version.id, "artifacts": len(version.artifacts_json or [])})
    requests = session.scalars(
        select(DesignRequest).where(DesignRequest.design_id == design.id)
    ).all()
    return {
        "design_id": design.id,
        "versions": results,
        "requests": len(requests),
        "problems": problems,
        "ok": not problems,
    }


def repair_database(settings: Settings) -> dict[str, Any]:
    """Local/dev recovery helper: ensure schema/store, report integrity issues.

    This does not silently delete data. If a registered artifact is missing or
    corrupt, it is reported so an operator can restore from backup.
    """
    database = create_database(settings, create_schema=True)
    store = FilesystemArtifactStore(settings.artifact_root)
    service = ArtifactService(store)
    try:
        with database.session() as session:
            integrity = verify_artifact_integrity(session, service)
        tables = sorted(inspect(database.engine).get_table_names())
        return {
            "schema": "ok",
            "tables": tables,
            "artifact_store_writable": store.check_writable(),
            "artifacts": {
                "checked": integrity["checked"],
                "ok": integrity["ok"],
                "missing": integrity["missing"],
                "corrupt": integrity["corrupt"],
            },
            "ok": not integrity["missing"] and not integrity["corrupt"],
        }
    finally:
        database.dispose()


__all__ = [
    "ensure_schema",
    "find_repo_root",
    "migrate_database",
    "repair_database",
    "verify_artifact_integrity",
    "verify_design_integrity",
]
