"""Immutable, content-addressed artifact store and registry service.

Filesystem layout (R1): ``<root>/sha256/<xx>/<yy>/<digest>`` where ``xx`` and
``yy`` are the first two and next two lowercase hex characters of the SHA-256
digest. Writes use a unique temp file in the same directory, fsync, then an
atomic ``os.replace``. Reads verify the SHA-256 digest and reject missing or
corrupt objects. An S3-compatible adapter seam is provided without changing the
core packages.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import threading
import time
import uuid
from collections.abc import Callable, Collection, Iterator, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol, runtime_checkable

from sqlalchemy import select
from sqlalchemy.orm import Session
from weave_domain.canonical import canonical_json

from weave_api.db.models import ArtifactObject
from weave_api.util import iso_utc, utcnow

HASH_RE = re.compile(r"^[0-9a-f]{64}$")
URI_PREFIX = "artifact://sha256/"
MEDIA_JSON = "application/json"
MEDIA_DSL = "text/x-weave; charset=utf-8"
MEDIA_SVG = "image/svg+xml"
MEDIA_PNG = "image/png"
MEDIA_CSV = "text/csv; charset=utf-8"
MEDIA_ZIP = "application/zip"


def artifact_uri(digest: str) -> str:
    return f"{URI_PREFIX}{digest}"


def digest_from_uri(uri: str) -> str:
    if uri.startswith(URI_PREFIX):
        candidate = uri[len(URI_PREFIX) :]
    elif uri.startswith("sha256/"):
        candidate = uri.rsplit("/", 1)[-1]
    else:
        candidate = uri
    if not HASH_RE.fullmatch(candidate):
        raise ArtifactNotFoundError("artifact not found")
    return candidate


class ArtifactError(Exception):
    """Base class for artifact store/registry errors."""


class ArtifactNotFoundError(ArtifactError):
    """Object or registry row is missing."""


class ArtifactCorruptError(ArtifactError):
    """Object bytes are missing/corrupt or fail hash verification."""


class ArtifactReferencedError(ArtifactError):
    """Deletion refused because the artifact is still referenced."""


class ArtifactStoreUnavailableError(ArtifactError):
    """Filesystem/backend failure (maps to HTTP 503)."""


@dataclass(frozen=True, slots=True)
class ArtifactRef:
    hash: str
    media_type: str
    size_bytes: int
    uri: str
    artifact_type: str | None = None

    def to_document(self) -> dict[str, Any]:
        return {
            "hash": self.hash,
            "media_type": self.media_type,
            "size_bytes": self.size_bytes,
            "uri": self.uri,
            "artifact_type": self.artifact_type,
        }


@runtime_checkable
class ArtifactStore(Protocol):
    def put(
        self, data: bytes, media_type: str, *, artifact_type: str | None = None
    ) -> ArtifactRef: ...

    def get(self, digest: str) -> bytes: ...

    def exists(self, digest: str) -> bool: ...

    def delete_unreferenced(
        self,
        digest: str,
        referenced: Collection[str] | Callable[[str], bool] = (),
    ) -> bool: ...

    def verify(self, digest: str) -> bool: ...


def _validate_digest(digest: str) -> str:
    if not isinstance(digest, str) or not HASH_RE.fullmatch(digest):
        raise ArtifactNotFoundError("artifact not found")
    return digest


class FilesystemArtifactStore:
    """Filesystem content-addressed store with atomic durable writes."""

    def __init__(self, root: str | os.PathLike[str]) -> None:
        self.root = Path(root)
        self._locks_guard = threading.Lock()
        self._path_locks: dict[str, threading.Lock] = {}
        try:
            self.root.mkdir(parents=True, exist_ok=True)
        except OSError as error:  # pragma: no cover - environment failure
            raise ArtifactStoreUnavailableError(
                "artifact store root is unavailable"
            ) from error

    def _lock_for(self, digest: str) -> threading.Lock:
        with self._locks_guard:
            lock = self._path_locks.get(digest)
            if lock is None:
                lock = threading.Lock()
                self._path_locks[digest] = lock
            return lock

    def _path(self, digest: str) -> Path:
        digest = _validate_digest(digest)
        return self.root / "sha256" / digest[:2] / digest[2:4] / digest

    def _ref(
        self,
        digest: str,
        data_len: int,
        media_type: str,
        artifact_type: str | None,
    ) -> ArtifactRef:
        return ArtifactRef(
            hash=digest,
            media_type=media_type,
            size_bytes=data_len,
            uri=artifact_uri(digest),
            artifact_type=artifact_type,
        )

    @staticmethod
    def _hash_file(path: Path) -> str:
        last_error: OSError | None = None
        for attempt in range(8):
            try:
                hasher = hashlib.sha256()
                with path.open("rb") as handle:
                    while True:
                        chunk = handle.read(1024 * 128)
                        if not chunk:
                            break
                        hasher.update(chunk)
                return hasher.hexdigest()
            except PermissionError as error:  # transient Windows sharing race
                last_error = error
                time.sleep(0.005 * (attempt + 1))
        assert last_error is not None
        raise last_error

    def _fsync_dir(self, directory: Path) -> None:
        # Directory fsync is a no-op/unsupported on Windows; best effort only.
        try:
            fd = os.open(str(directory), os.O_RDONLY)
        except OSError:
            return
        try:
            os.fsync(fd)
        except OSError:
            pass
        finally:
            os.close(fd)

    def put(
        self, data: bytes, media_type: str, *, artifact_type: str | None = None
    ) -> ArtifactRef:
        if not isinstance(data, (bytes, bytearray, memoryview)):
            raise TypeError("artifact data must be bytes")
        raw = bytes(data)
        if not isinstance(media_type, str) or not media_type.strip():
            raise ValueError("media_type is required")
        digest = hashlib.sha256(raw).hexdigest()
        target = self._path(digest)
        ref = self._ref(digest, len(raw), media_type, artifact_type)
        lock = self._lock_for(digest)
        try:
            with lock:
                target.parent.mkdir(parents=True, exist_ok=True)
                if target.is_file():
                    try:
                        if (
                            target.stat().st_size == len(raw)
                            and self._hash_file(target) == digest
                        ):
                            return ref
                    except OSError:
                        pass
                    # Existing object is corrupt; atomically repair it below.
                temp = target.parent / f".{digest}.{uuid.uuid4().hex}.tmp"
                try:
                    with temp.open("wb") as handle:
                        handle.write(raw)
                        handle.flush()
                        os.fsync(handle.fileno())
                    os.replace(temp, target)
                    self._fsync_dir(target.parent)
                except OSError as error:
                    # Concurrent writer may have completed the same object; verify.
                    try:
                        if (
                            target.is_file()
                            and target.stat().st_size == len(raw)
                            and self._hash_file(target) == digest
                        ):
                            return ref
                    except OSError:
                        pass
                    raise ArtifactStoreUnavailableError(
                        "artifact store write failed"
                    ) from error
                finally:
                    try:
                        if temp.exists():
                            temp.unlink()
                    except OSError:
                        pass
                return ref
        except ArtifactError:
            raise
        except OSError as error:
            raise ArtifactStoreUnavailableError("artifact store write failed") from error

    def get(self, digest: str | ArtifactRef) -> bytes:
        path = self._path(self._resolve_digest(digest))
        data: bytes | None = None
        for attempt in range(8):
            try:
                data = path.read_bytes()
                break
            except FileNotFoundError as error:
                raise ArtifactNotFoundError("artifact not found") from error
            except PermissionError as error:
                if attempt == 7:
                    raise ArtifactStoreUnavailableError(
                        "artifact store read failed"
                    ) from error
                time.sleep(0.005 * (attempt + 1))
            except OSError as error:
                raise ArtifactStoreUnavailableError("artifact store read failed") from error
        assert data is not None
        actual = hashlib.sha256(data).hexdigest()
        expected = self._resolve_digest(digest)
        if actual != expected:
            raise ArtifactCorruptError("artifact integrity check failed")
        return data

    def _resolve_digest(self, digest: str | ArtifactRef) -> str:
        if isinstance(digest, ArtifactRef):
            return _validate_digest(digest.hash)
        return _validate_digest(digest)

    def exists(self, digest: str | ArtifactRef) -> bool:
        try:
            return self._path(self._resolve_digest(digest)).is_file()
        except ArtifactNotFoundError:
            return False

    def verify(self, digest: str | ArtifactRef) -> bool:
        try:
            self.get(digest)
        except ArtifactError:
            return False
        return True

    def stat_size(self, digest: str) -> int:
        path = self._path(digest)
        try:
            return path.stat().st_size
        except FileNotFoundError as error:
            raise ArtifactNotFoundError("artifact not found") from error
        except OSError as error:
            raise ArtifactStoreUnavailableError("artifact store stat failed") from error

    def delete_unreferenced(
        self,
        digest: str,
        referenced: Collection[str] | Callable[[str], bool] = (),
    ) -> bool:
        digest = _validate_digest(digest)
        is_ref = (
            bool(referenced(digest)) if callable(referenced) else digest in referenced
        )
        if is_ref:
            raise ArtifactReferencedError("artifact is still referenced")
        path = self._path(digest)
        try:
            path.unlink()
        except FileNotFoundError:
            return False
        except OSError as error:
            raise ArtifactStoreUnavailableError("artifact store delete failed") from error
        # Best-effort cleanup of empty shard directories.
        for directory in (path.parent, path.parent.parent):
            try:
                directory.rmdir()
            except OSError:
                break
        return True

    def iter_digests(self) -> Iterator[str]:
        base = self.root / "sha256"
        if not base.is_dir():
            return
        for path in base.glob("*/*/*"):
            if path.is_file() and HASH_RE.fullmatch(path.name):
                yield path.name

    def check_writable(self) -> bool:
        probe = self.root / f".probe-{uuid.uuid4().hex}.tmp"
        try:
            with probe.open("wb") as handle:
                handle.write(b"ok")
                handle.flush()
                os.fsync(handle.fileno())
            probe.unlink()
            return True
        except OSError:
            try:
                if probe.exists():
                    probe.unlink()
            except OSError:
                pass
            return False


class S3CompatibleArtifactStore:
    """S3-compatible adapter seam (not required/enabled for R1).

    Inject a boto3-compatible client or create one lazily with boto3 when
    configured. The R1 app uses FilesystemArtifactStore; this adapter exists so
    later object storage support does not change core or API contracts.
    """

    def __init__(
        self,
        bucket: str,
        *,
        client: Any | None = None,
        prefix: str = "sha256",
        endpoint_url: str | None = None,
        region_name: str | None = None,
    ) -> None:
        self.bucket = bucket
        self.prefix = prefix.strip("/")
        self._client = client
        self._endpoint_url = endpoint_url
        self._region_name = region_name

    def _get_client(self) -> Any:
        if self._client is None:
            try:
                import boto3  # type: ignore[import-not-found]
            except ImportError as error:  # pragma: no cover - optional dependency
                raise ArtifactStoreUnavailableError(
                    "S3-compatible store requires boto3 or an injected client"
                ) from error
            self._client = boto3.client(
                "s3", endpoint_url=self._endpoint_url, region_name=self._region_name
            )
        return self._client

    def _key(self, digest: str) -> str:
        digest = _validate_digest(digest)
        return f"{self.prefix}/{digest[:2]}/{digest[2:4]}/{digest}"

    def put(
        self, data: bytes, media_type: str, *, artifact_type: str | None = None
    ) -> ArtifactRef:
        raw = bytes(data)
        digest = hashlib.sha256(raw).hexdigest()
        try:
            self._get_client().put_object(
                Bucket=self.bucket,
                Key=self._key(digest),
                Body=raw,
                ContentType=media_type,
            )
        except ArtifactError:
            raise
        except Exception as error:  # pragma: no cover - requires S3
            raise ArtifactStoreUnavailableError("S3-compatible store put failed") from error
        return ArtifactRef(
            hash=digest,
            media_type=media_type,
            size_bytes=len(raw),
            uri=artifact_uri(digest),
            artifact_type=artifact_type,
        )

    def get(self, digest: str) -> bytes:
        _validate_digest(digest)
        try:
            response = self._get_client().get_object(
                Bucket=self.bucket, Key=self._key(digest)
            )
            body = response["Body"]
            data = body.read() if hasattr(body, "read") else bytes(body)
        except ArtifactError:
            raise
        except Exception as error:  # pragma: no cover - requires S3
            code = getattr(error, "response", {}).get("Error", {}).get("Code")
            if code in {"NoSuchKey", "404", "NotFound"}:
                raise ArtifactNotFoundError("artifact not found") from error
            raise ArtifactStoreUnavailableError("S3-compatible store read failed") from error
        if hashlib.sha256(data).hexdigest() != digest:
            raise ArtifactCorruptError("artifact integrity check failed")
        return data

    def exists(self, digest: str) -> bool:
        try:
            self._get_client().head_object(Bucket=self.bucket, Key=self._key(digest))
            return True
        except Exception:
            return False

    def verify(self, digest: str) -> bool:
        try:
            self.get(digest)
        except ArtifactError:
            return False
        return True

    def delete_unreferenced(
        self,
        digest: str,
        referenced: Collection[str] | Callable[[str], bool] = (),
    ) -> bool:
        digest = _validate_digest(digest)
        is_ref = referenced(digest) if callable(referenced) else digest in referenced
        if is_ref:
            raise ArtifactReferencedError("artifact is still referenced")
        if not self.exists(digest):
            return False
        try:
            self._get_client().delete_object(
                Bucket=self.bucket, Key=self._key(digest)
            )
        except Exception as error:  # pragma: no cover - requires S3
            raise ArtifactStoreUnavailableError("S3-compatible store delete failed") from error
        return True


class ArtifactService:
    """Registry-aware artifact reads/writes bound to a SQLAlchemy Session.

    Artifact bytes are written atomically to the store before the DB row is
    flushed/committed. If the DB transaction fails afterwards, the object is an
    unreferenced orphan (safe for maintenance deletion), never a completed DB
    record pointing at missing/incomplete bytes.
    """

    def __init__(self, store: ArtifactStore) -> None:
        self.store = store

    def put_bytes(
        self,
        session: Session,
        data: bytes,
        *,
        media_type: str,
        artifact_type: str | None = None,
        schema_version: str | None = None,
        source_id: str | None = None,
    ) -> ArtifactObject:
        ref = self.store.put(data, media_type, artifact_type=artifact_type)
        existing = session.get(ArtifactObject, ref.hash)
        if existing is None:
            obj = ArtifactObject(
                hash=ref.hash,
                uri=ref.uri,
                media_type=media_type,
                size_bytes=ref.size_bytes,
                artifact_type=artifact_type,
                schema_version=schema_version,
                source_id=source_id,
                created_at=utcnow(),
            )
            try:
                with session.begin_nested():
                    session.add(obj)
                    session.flush()
            except Exception:
                # Concurrent identical put may have inserted the row; use the
                # existing row without rolling back the caller's transaction.
                existing = session.get(ArtifactObject, ref.hash)
                if existing is None:
                    raise
                obj = existing
            else:
                return obj
        # Content-addressed dedupe: fill optional metadata if previously unset.
        if existing.artifact_type is None and artifact_type:
            existing.artifact_type = artifact_type
        if existing.schema_version is None and schema_version:
            existing.schema_version = schema_version
        if existing.source_id is None and source_id:
            existing.source_id = source_id
        session.flush()
        return existing

    def put_json(
        self,
        session: Session,
        document: Mapping[str, Any] | list[Any],
        *,
        artifact_type: str,
        schema_version: str | None = None,
        source_id: str | None = None,
    ) -> ArtifactObject:
        text = canonical_json(document)
        return self.put_bytes(
            session,
            text.encode("utf-8"),
            media_type=MEDIA_JSON,
            artifact_type=artifact_type,
            schema_version=schema_version,
            source_id=source_id,
        )

    def put_text(
        self,
        session: Session,
        text: str,
        *,
        media_type: str = MEDIA_DSL,
        artifact_type: str,
        schema_version: str | None = None,
        source_id: str | None = None,
    ) -> ArtifactObject:
        return self.put_bytes(
            session,
            text.encode("utf-8"),
            media_type=media_type,
            artifact_type=artifact_type,
            schema_version=schema_version,
            source_id=source_id,
        )

    def resolve_object_hash(self, session: Session, identifier: str) -> str | None:
        """Resolve an object digest or a core artifact hash to a stored object hash."""
        if session.get(ArtifactObject, identifier) is not None:
            return identifier
        from weave_api.db.models import (
            DesignVersion,
            PatternArtifactRecord,
            ValidationReportRecord,
            WeavingDraft,
        )

        lookups: list[tuple[type[Any], str]] = [
            (PatternArtifactRecord, "pattern_hash"),
            (WeavingDraft, "draft_hash"),
            (ValidationReportRecord, "report_hash"),
        ]
        for model, column_name in lookups:
            column = getattr(model, column_name)
            row = session.scalar(select(model).where(column == identifier).limit(1))
            if row is not None:
                object_hash = getattr(row, "object_hash", None)
                if isinstance(object_hash, str) and session.get(ArtifactObject, object_hash):
                    return object_hash
        version_fields = [
            ("design_spec_hash", "design_spec_object_hash"),
            ("ir_hash", "ir_object_hash"),
            ("pattern_hash", "pattern_object_hash"),
            ("draft_hash", "draft_object_hash"),
            ("simulation_hash", "simulation_object_hash"),
            ("report_hash", "validation_pattern_object_hash"),
            ("preview_hash", "preview_object_hash"),
        ]
        for hash_field, object_field in version_fields:
            row = session.scalar(
                select(DesignVersion)
                .where(getattr(DesignVersion, hash_field) == identifier)
                .limit(1)
            )
            if row is not None:
                object_hash = getattr(row, object_field)
                if isinstance(object_hash, str) and session.get(ArtifactObject, object_hash):
                    return object_hash
        return None

    def get_bytes(self, session: Session, digest: str) -> tuple[bytes, ArtifactObject]:
        _validate_digest(digest)
        obj = session.get(ArtifactObject, digest)
        if obj is None:
            resolved = self.resolve_object_hash(session, digest)
            if resolved is None:
                raise ArtifactNotFoundError("artifact not found")
            obj = session.get(ArtifactObject, resolved)
            if obj is None:
                raise ArtifactNotFoundError("artifact not found")
            digest = resolved
        try:
            data = self.store.get(digest)
        except ArtifactNotFoundError as error:
            raise ArtifactCorruptError("artifact bytes are missing or corrupt") from error
        except ArtifactStoreUnavailableError:
            raise
        except ArtifactCorruptError:
            raise
        if len(data) != obj.size_bytes:
            raise ArtifactCorruptError("artifact size does not match registry")
        return data, obj

    def get_json(self, session: Session, digest: str) -> tuple[Any, ArtifactObject]:
        data, obj = self.get_bytes(session, digest)
        try:
            parsed = json.loads(data.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as error:
            raise ArtifactCorruptError("artifact is not canonical JSON") from error
        return parsed, obj

    def get_text(self, session: Session, digest: str) -> tuple[str, ArtifactObject]:
        data, obj = self.get_bytes(session, digest)
        try:
            return data.decode("utf-8"), obj
        except UnicodeDecodeError as error:
            raise ArtifactCorruptError("artifact is not UTF-8 text") from error

    def summary(self, obj: ArtifactObject) -> dict[str, Any]:
        return {
            "hash": obj.hash,
            "artifact_type": obj.artifact_type or "unknown",
            "media_type": obj.media_type,
            "size_bytes": obj.size_bytes,
            "uri": obj.uri,
            "created_at": iso_utc(obj.created_at),
            "schema_version": obj.schema_version,
            "source_id": obj.source_id,
        }

    def verify_registered(self, session: Session, digest: str) -> ArtifactObject:
        _, obj = self.get_bytes(session, digest)
        return obj

    def collect_referenced_hashes(self, session: Session) -> set[str]:
        """Gather object hashes referenced by persisted versions/rows/runs."""
        from weave_api.db.models import (
            CompilationArtifact,
            DesignVersion,
            PatternArtifactRecord,
            SimulationRun,
            ValidationReportRecord,
            WeaveProgram,
            WeavingDraft,
        )

        referenced: set[str] = set()
        for version in session.scalars(select(DesignVersion)).all():
            for item in version.artifacts_json or []:
                if isinstance(item, Mapping) and isinstance(item.get("hash"), str):
                    referenced.add(item["hash"])
        for run in session.scalars(select(SimulationRun)).all():
            if run.snapshot_object_hash:
                referenced.add(run.snapshot_object_hash)
            if run.result_object_hash:
                referenced.add(run.result_object_hash)
        for draft in session.scalars(select(WeavingDraft)).all():
            if draft.object_hash:
                referenced.add(draft.object_hash)
        for pattern in session.scalars(select(PatternArtifactRecord)).all():
            if pattern.object_hash:
                referenced.add(pattern.object_hash)
        for report in session.scalars(select(ValidationReportRecord)).all():
            if report.object_hash:
                referenced.add(report.object_hash)
        for compilation in session.scalars(select(CompilationArtifact)).all():
            if compilation.ir_object_hash:
                referenced.add(compilation.ir_object_hash)
        for program in session.scalars(select(WeaveProgram)).all():
            if program.dsl_hash:
                referenced.add(program.dsl_hash)
        return referenced

    def delete_unreferenced(self, session: Session, digest: str) -> bool:
        """Maintenance-only deletion with DB reference checks + registry cleanup."""
        _validate_digest(digest)
        referenced = self.collect_referenced_hashes(session)
        row = session.get(ArtifactObject, digest)
        if digest in referenced:
            raise ArtifactReferencedError("artifact is still referenced")
        deleted = self.store.delete_unreferenced(digest, referenced)
        if row is not None:
            session.delete(row)
            session.flush()
            return True
        return deleted


__all__ = [
    "HASH_RE",
    "MEDIA_CSV",
    "MEDIA_DSL",
    "MEDIA_JSON",
    "MEDIA_PNG",
    "MEDIA_SVG",
    "MEDIA_ZIP",
    "URI_PREFIX",
    "ArtifactCorruptError",
    "ArtifactError",
    "ArtifactNotFoundError",
    "ArtifactRef",
    "ArtifactReferencedError",
    "ArtifactService",
    "ArtifactStore",
    "ArtifactStoreUnavailableError",
    "FilesystemArtifactStore",
    "S3CompatibleArtifactStore",
    "artifact_uri",
    "digest_from_uri",
]
