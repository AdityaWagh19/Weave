"""Artifact store: layout, atomic writes, concurrency, corruption, deletion."""

from __future__ import annotations

import hashlib
import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest
from sqlalchemy import select
from weave_api.artifacts import (
    ArtifactCorruptError,
    ArtifactNotFoundError,
    ArtifactReferencedError,
    ArtifactService,
    FilesystemArtifactStore,
    S3CompatibleArtifactStore,
    artifact_uri,
    digest_from_uri,
)
from weave_api.db.models import ArtifactObject


def test_filesystem_store_layout_and_hash_verification(tmp_path: Path) -> None:
    store = FilesystemArtifactStore(tmp_path / "store")
    data = b'{"hello":"weave"}'
    digest = hashlib.sha256(data).hexdigest()
    ref = store.put(data, "application/json", artifact_type="example")
    assert ref.hash == digest
    assert ref.size_bytes == len(data)
    assert ref.uri == artifact_uri(digest)
    assert digest_from_uri(ref.uri) == digest
    expected_path = tmp_path / "store" / "sha256" / digest[:2] / digest[2:4] / digest
    assert expected_path.is_file()
    assert expected_path.read_bytes() == data
    assert store.exists(digest)
    assert store.get(digest) == data
    assert store.verify(digest)
    # Dedupe/idempotent put does not duplicate bytes.
    ref2 = store.put(data, "application/json")
    assert ref2.hash == digest
    assert store.stat_size(digest) == len(data)


def test_temp_write_uses_atomic_replace_and_cleans_up_on_failure(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    store = FilesystemArtifactStore(tmp_path / "store")
    calls: list[tuple[str, str]] = []
    real_replace = os.replace

    def tracking_replace(src: object, dst: object) -> None:
        calls.append((str(src), str(dst)))
        real_replace(src, dst)

    monkeypatch.setattr(os, "replace", tracking_replace)
    ref = store.put(b"atomic-bytes", "application/octet-stream")
    assert calls
    assert Path(calls[0][0]).name.endswith(".tmp")
    assert calls[0][1].endswith(ref.hash)
    assert not Path(calls[0][0]).exists()

    def failing_replace(src: object, dst: object) -> None:
        raise OSError("simulated crash before rename")

    monkeypatch.setattr(os, "replace", failing_replace)
    from weave_api.artifacts import ArtifactStoreUnavailableError

    with pytest.raises(ArtifactStoreUnavailableError):
        store.put(b"will-fail", "application/octet-stream")
    failed_digest = hashlib.sha256(b"will-fail").hexdigest()
    assert not store.exists(failed_digest)
    failed_dir = tmp_path / "store" / "sha256" / failed_digest[:2] / failed_digest[2:4]
    if failed_dir.exists():
        assert not any(p.name.endswith(".tmp") for p in failed_dir.iterdir())


def test_missing_and_corrupt_objects_rejected(tmp_path: Path) -> None:
    store = FilesystemArtifactStore(tmp_path / "store")
    missing = "0" * 64
    with pytest.raises(ArtifactNotFoundError):
        store.get(missing)
    assert not store.exists(missing)
    assert not store.verify(missing)
    with pytest.raises(ArtifactNotFoundError):
        store.get("../../etc/passwd")

    ref = store.put(b"good", "text/plain")
    path = tmp_path / "store" / "sha256" / ref.hash[:2] / ref.hash[2:4] / ref.hash
    path.write_bytes(b"tampered")
    with pytest.raises(ArtifactCorruptError):
        store.get(ref.hash)
    assert not store.verify(ref.hash)
    # A subsequent put repairs the corrupt object atomically.
    repaired = store.put(b"good", "text/plain")
    assert repaired.hash == ref.hash
    assert store.get(ref.hash) == b"good"


def test_concurrent_puts_are_safe_and_deduplicated(tmp_path: Path) -> None:
    store = FilesystemArtifactStore(tmp_path / "store")
    payloads = [f"payload-{i}".encode() for i in range(8)]

    def work(index: int) -> str:
        data = payloads[index % len(payloads)]
        ref = store.put(data, "text/plain")
        assert store.get(ref.hash) == data
        return ref.hash

    with ThreadPoolExecutor(max_workers=12) as pool:
        digests = list(pool.map(work, range(120)))
    assert len(set(digests)) == len(payloads)
    for payload in payloads:
        digest = hashlib.sha256(payload).hexdigest()
        assert store.exists(digest)
        assert store.get(digest) == payload
    files = [p for p in (tmp_path / "store").rglob("*") if p.is_file()]
    assert len(files) == len(payloads)
    assert not any(p.name.endswith(".tmp") for p in files)


def test_delete_only_when_unreferenced(tmp_path: Path) -> None:
    store = FilesystemArtifactStore(tmp_path / "store")
    ref = store.put(b"delete-me", "text/plain")
    with pytest.raises(ArtifactReferencedError):
        store.delete_unreferenced(ref.hash, referenced={ref.hash})
    with pytest.raises(ArtifactReferencedError):
        store.delete_unreferenced(ref.hash, referenced=lambda digest: digest == ref.hash)
    assert store.exists(ref.hash)
    assert store.delete_unreferenced(ref.hash, referenced=set()) is True
    assert not store.exists(ref.hash)
    assert store.delete_unreferenced(ref.hash, referenced=set()) is False


def test_s3_seam_with_injected_fake_client() -> None:
    class FakeBody:
        def __init__(self, data: bytes) -> None:
            self._data = data

        def read(self) -> bytes:
            return self._data

    class FakeS3:
        def __init__(self) -> None:
            self.objects: dict[str, bytes] = {}

        def put_object(self, *, Bucket: str, Key: str, Body: bytes, ContentType: str) -> None:
            assert Bucket == "bucket"
            self.objects[Key] = Body

        def get_object(self, *, Bucket: str, Key: str) -> dict[str, object]:
            if Key not in self.objects:
                raise KeyError(Key)
            return {"Body": FakeBody(self.objects[Key])}

        def head_object(self, *, Bucket: str, Key: str) -> dict[str, object]:
            if Key not in self.objects:
                raise KeyError(Key)
            return {}

        def delete_object(self, *, Bucket: str, Key: str) -> None:
            self.objects.pop(Key, None)

    client = FakeS3()
    store = S3CompatibleArtifactStore("bucket", client=client)
    ref = store.put(b"s3-data", "text/plain")
    assert ref.uri.startswith("artifact://sha256/")
    assert store.exists(ref.hash)
    assert store.get(ref.hash) == b"s3-data"
    assert store.verify(ref.hash)
    with pytest.raises(ArtifactReferencedError):
        store.delete_unreferenced(ref.hash, referenced={ref.hash})
    assert store.delete_unreferenced(ref.hash, referenced=set()) is True
    assert not store.exists(ref.hash)


def test_artifact_service_registry_and_integrity(tmp_path: Path) -> None:
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    from weave_api.db.models import Base

    engine = create_engine(f"sqlite:///{(tmp_path / 'svc.db').as_posix()}", future=True)
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    store = FilesystemArtifactStore(tmp_path / "store")
    service = ArtifactService(store)
    with factory() as session:
        obj = service.put_json(session, {"a": 1}, artifact_type="example")
        session.commit()
        assert session.scalar(select(ArtifactObject).where(ArtifactObject.hash == obj.hash))
        data, meta = service.get_bytes(session, obj.hash)
        assert data == b'{"a":1}'
        assert meta.artifact_type == "example"
        parsed, _ = service.get_json(session, obj.hash)
        assert parsed == {"a": 1}
        summary = service.summary(meta)
        assert summary["hash"] == obj.hash
        assert summary["uri"] == artifact_uri(obj.hash)
        with pytest.raises(ArtifactNotFoundError):
            service.get_bytes(session, "f" * 64)
        # get()/exists() accept ArtifactRef as well as digest strings.
        from weave_api.artifacts import ArtifactRef

        ref = ArtifactRef(
            hash=obj.hash,
            media_type=meta.media_type,
            size_bytes=meta.size_bytes,
            uri=meta.uri,
        )
        assert store.get(ref) == data
        assert store.exists(ref)
        # Maintenance deletion is allowed only when nothing references it.
        assert service.delete_unreferenced(session, obj.hash) is True
        session.commit()
        assert session.get(ArtifactObject, obj.hash) is None
        assert not store.exists(obj.hash)
        # Tamper / missing bytes are integrity failures, not "not found".
        obj2 = service.put_json(session, {"b": 2}, artifact_type="example")
        session.commit()
        path = store._path(obj2.hash)
        path.unlink()
        with pytest.raises(ArtifactCorruptError):
            service.get_bytes(session, obj2.hash)
    engine.dispose()


def test_artifact_service_refuses_deleting_referenced_design_artifacts(
    client, settings
) -> None:
    from tests.api.conftest import create_design_with_run

    _design_id, run = create_design_with_run(client)
    from weave_api.artifacts import ArtifactReferencedError

    database = create_database_for_settings(settings)
    try:
        with database.session() as session:
            from weave_api.db.session import get_db_session  # noqa: F401

            service = ArtifactService(FilesystemArtifactStore(settings.artifact_root))
            digest = run["artifacts"][0]["hash"]
            with pytest.raises(ArtifactReferencedError):
                service.delete_unreferenced(session, digest)
            assert FilesystemArtifactStore(settings.artifact_root).exists(digest)
    finally:
        database.dispose()


def create_database_for_settings(settings):  # type: ignore[no-untyped-def]
    from weave_api.db.session import create_database

    return create_database(settings, create_schema=False)
