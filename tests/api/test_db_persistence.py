"""Persistence models, Alembic migration, integrity and version recovery tests."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import inspect, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker
from weave_api.artifacts import FilesystemArtifactStore
from weave_api.config import Settings
from weave_api.db.maintenance import (
    migrate_database,
    repair_database,
    verify_design_integrity,
)
from weave_api.db.models import (
    ArtifactObject,
    Base,
    Design,
)
from weave_api.db.session import create_database
from weave_api.main import create_app

from tests.api.conftest import (
    CLARIFY_PROMPT,
    DEMO_PROMPT,
    create_design,
    create_design_with_run,
    make_settings,
    submit_prompt,
)

EXPECTED_TABLES = {
    "designs",
    "design_requests",
    "design_versions",
    "weave_programs",
    "compilation_artifacts",
    "pattern_artifacts",
    "validation_reports",
    "weaving_drafts",
    "loom_profiles",
    "simulation_runs",
    "simulation_events",
    "model_runs",
    "artifact_objects",
    "operations",
    "idempotency_keys",
}


def test_schema_creates_expected_tables(settings: Settings) -> None:
    database = create_database(settings)
    try:
        tables = set(inspect(database.engine).get_table_names())
        assert tables >= EXPECTED_TABLES
    finally:
        database.dispose()


def test_schema_ddl_is_postgresql_compatible() -> None:
    from sqlalchemy.dialects import postgresql
    from sqlalchemy.schema import CreateTable

    dialect = postgresql.dialect()
    for table in Base.metadata.sorted_tables:
        ddl = str(CreateTable(table).compile(dialect=dialect))
        assert "CREATE TABLE" in ddl
        assert "JSON" in ddl or "VARCHAR" in ddl or "INTEGER" in ddl
    # psycopg v3 driver is available for Postgres URLs.
    import psycopg

    assert psycopg.__version__


def test_versions_are_new_rows_and_previous_versions_recoverable(
    client: TestClient,
) -> None:
    design_id = create_design(client, "Versioned Scarf")
    first = submit_prompt(client, design_id, DEMO_PROMPT)
    assert first["status"] == "ok"
    second = submit_prompt(client, design_id, CLARIFY_PROMPT)
    assert second["status"] == "clarify"
    third = submit_prompt(client, design_id, DEMO_PROMPT)
    assert third["status"] == "ok"
    assert third["version_id"] not in {first["version_id"], second["version_id"]}

    versions = client.get(f"/api/v1/designs/{design_id}/versions")
    assert versions.status_code == 200
    body = versions.json()
    assert body["count"] == 3
    assert [v["version_number"] for v in body["versions"]] == [1, 2, 3]
    assert [v["status"] for v in body["versions"]] == ["ok", "clarify", "ok"]
    assert body["latest_version_id"] == third["version_id"]
    assert body["latest_accepted_version_id"] == third["version_id"]

    old_run = client.get(
        f"/api/v1/designs/{design_id}/runs/{first['version_id']}"
    )
    assert old_run.status_code == 200
    old = old_run.json()
    assert old["version_id"] == first["version_id"]
    assert old["status"] == "ok"
    assert old["prompt"] == DEMO_PROMPT
    assert old["pattern"]["pattern_id"] == first["pattern"]["pattern_id"]
    assert old["simulation"]["simulation_hash"] == first["simulation"]["simulation_hash"]
    assert len(old["artifacts"]) == len(first["artifacts"])
    # Old artifacts remain downloadable and hash-verified.
    for artifact in old["artifacts"]:
        download = client.get(f"/api/v1/artifacts/{artifact['hash']}")
        assert download.status_code == 200
        import hashlib

        assert hashlib.sha256(download.content).hexdigest() == artifact["hash"]

    # GET /designs/{id}?version_id= selects an older version explicitly.
    selected = client.get(f"/api/v1/designs/{design_id}?version_id={first['version_id']}")
    assert selected.status_code == 200
    assert selected.json()["latest_run"]["version_id"] == first["version_id"]

    # Latest design points at the newest run (third).
    current = client.get(f"/api/v1/designs/{design_id}").json()
    assert current["latest_version_id"] == third["version_id"]
    assert current["latest_run"]["version_id"] == third["version_id"]


def test_fk_and_unique_constraints_enforced(settings: Settings) -> None:
    database = create_database(settings)
    factory: sessionmaker[Session] = database.session_factory
    try:
        with factory() as session:
            design = Design(id="dsg_fk", name="FK")
            session.add(design)
            session.commit()
            # Missing design FK fails.
            from weave_api.db.models import DesignRequest

            session.add(
                DesignRequest(
                    id="req_bad",
                    design_id="missing_design",
                    prompt="x",
                    prompt_hash="0" * 64,
                )
            )
            with pytest.raises(IntegrityError):
                session.commit()
            session.rollback()

            from weave_api.db.models import DesignVersion

            request = DesignRequest(
                id="req_ok",
                design_id="dsg_fk",
                prompt="x",
                prompt_hash="a" * 64,
            )
            session.add(request)
            session.commit()
            session.add(
                DesignVersion(
                    id="ver_1",
                    design_id="dsg_fk",
                    request_id="req_ok",
                    version_number=1,
                    status="ok",
                    ok=True,
                )
            )
            session.add(
                DesignVersion(
                    id="ver_2",
                    design_id="dsg_fk",
                    request_id="req_ok",
                    version_number=1,  # duplicate version number
                    status="ok",
                    ok=True,
                )
            )
            with pytest.raises(IntegrityError):
                session.commit()
            session.rollback()
    finally:
        database.dispose()


def test_alembic_migration_upgrade_creates_schema(tmp_path: Path) -> None:
    settings = make_settings(tmp_path / "migrated")
    migrate_database(settings.database_url)
    database = create_database(
        settings.with_overrides(auto_create_schema=False), create_schema=False
    )
    try:
        tables = set(inspect(database.engine).get_table_names())
        assert tables >= EXPECTED_TABLES
        assert "alembic_version" in tables
        with database.engine.connect() as connection:
            from sqlalchemy import text

            version = connection.execute(text("SELECT version_num FROM alembic_version")).scalar()
            assert version == "0001_initial"
    finally:
        database.dispose()

    # App works against an Alembic-migrated database without create_all.
    migrated_settings = settings.with_overrides(auto_create_schema=False)
    app = create_app(migrated_settings)
    with TestClient(app) as client:
        assert client.get("/api/v1/ready").status_code == 200
        design_id = create_design(client, "Migrated")
        run = submit_prompt(client, design_id, DEMO_PROMPT)
        assert run["status"] == "ok"


def test_repair_database_and_integrity_helpers(settings: Settings, client: TestClient) -> None:
    _design_id, run = create_design_with_run(client)
    report = repair_database(settings)
    assert report["ok"] is True
    assert report["artifacts"]["checked"] >= len(run["artifacts"])
    assert report["artifacts"]["corrupt"] == []

    database = create_database(settings, create_schema=False)
    store = FilesystemArtifactStore(settings.artifact_root)
    from weave_api.artifacts import ArtifactService

    service = ArtifactService(store)
    try:
        with database.session() as session:
            design = session.scalar(select(Design))
            assert design is not None
            integrity = verify_design_integrity(session, service, design)
            assert integrity["ok"] is True
            assert integrity["problems"] == []
            assert len(integrity["versions"]) == 1
            assert integrity["requests"] == 1
    finally:
        database.dispose()


def test_load_time_integrity_check_refuses_tampered_artifact(
    client: TestClient, settings: Settings
) -> None:
    design_id, run = create_design_with_run(client)
    pattern_artifacts = [
        a for a in run["artifacts"] if a["artifact_type"] == "pattern"
    ]
    assert pattern_artifacts
    digest = pattern_artifacts[0]["hash"]
    store = FilesystemArtifactStore(settings.artifact_root)
    path = store._path(digest)
    path.write_bytes(b'{"tampered": true}')
    response = client.get(f"/api/v1/designs/{design_id}")
    assert response.status_code == 500
    envelope = response.json()["error"]
    assert envelope["code"] == "ARTIFACT_INTEGRITY_ERROR"
    assert envelope["correlation_id"] == response.headers["x-request-id"]
    detail = client.get(f"/api/v1/artifacts/{digest}")
    assert detail.status_code == 500
    assert detail.json()["error"]["code"] == "ARTIFACT_INTEGRITY_ERROR"


def test_artifact_objects_registry_rows_persisted(client: TestClient, settings: Settings) -> None:
    _design_id, run = create_design_with_run(client)
    database = create_database(settings, create_schema=False)
    try:
        with database.read_session() as session:
            artifacts = session.scalars(select(ArtifactObject)).all()
            hashes = {row.hash for row in artifacts}
            for item in run["artifacts"]:
                assert item["hash"] in hashes
            assert any(row.artifact_type == "design_spec" for row in artifacts)
            assert any(row.artifact_type == "pattern" for row in artifacts)
            assert any(row.artifact_type == "draft" for row in artifacts)
            assert any(row.artifact_type == "simulation" for row in artifacts)
            assert any(row.artifact_type == "preview" for row in artifacts)
            for row in artifacts:
                assert row.uri == f"artifact://sha256/{row.hash}"
                assert row.size_bytes > 0
    finally:
        database.dispose()
