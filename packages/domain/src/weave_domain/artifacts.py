"""Immutable artifact envelopes, canonical hashing and design bundles (D-04/D-10).

Artifacts are frozen envelopes. A revision creates a new artifact; accepted
artifacts are never mutated. ``created_at`` is operational metadata and is excluded
from the content hash so identical payloads hash identically across runs.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any

from weave_domain.canonical import CanonicalizationError, sha256_hex

ARTIFACT_SCHEMA_VERSION = "1.0"
_HASH_RE = re.compile(r"^[0-9a-f]{64}$")
_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")


class ArtifactError(ValueError):
    """Raised when an artifact envelope or bundle violates its contract."""


class ArtifactType(StrEnum):
    IR = "ir"
    PATTERN = "pattern"
    DRAFT = "draft"
    VALIDATION_REPORT = "validation_report"
    SIMULATION_EVENT_LOG = "simulation_event_log"
    MODEL_RUN = "model_run"


@dataclass(frozen=True, slots=True)
class ArtifactEnvelope:
    artifact_type: ArtifactType
    artifact_id: str
    payload: dict[str, Any]
    parent_hashes: tuple[str, ...] = ()
    schema_version: str = ARTIFACT_SCHEMA_VERSION
    created_at: str | None = None

    def __post_init__(self) -> None:
        if not _ID_RE.fullmatch(self.artifact_id):
            raise ArtifactError(
                "artifact_id must be 1-128 characters of letters, digits, '.', '_' or '-'"
            )
        if not self.schema_version:
            raise ArtifactError("schema_version is required")
        for parent in self.parent_hashes:
            if not _HASH_RE.fullmatch(parent):
                raise ArtifactError(f"invalid parent hash: {parent!r}")
        try:
            sha256_hex(self.hashed_document())
        except CanonicalizationError as error:
            raise ArtifactError(f"payload is not canonicalizable: {error}") from error

    def hashed_document(self) -> dict[str, Any]:
        """Return the deterministic portion of the envelope (no timestamp)."""
        return {
            "artifact_id": self.artifact_id,
            "artifact_type": self.artifact_type.value,
            "parent_hashes": list(self.parent_hashes),
            "payload": self.payload,
            "schema_version": self.schema_version,
        }

    def content_hash(self) -> str:
        return sha256_hex(self.hashed_document())

    def to_document(self) -> dict[str, Any]:
        document = self.hashed_document()
        document["content_hash"] = self.content_hash()
        document["created_at"] = self.created_at
        return document

    def verify(self) -> bool:
        """Return True when this envelope satisfies its own contract."""
        try:
            ArtifactEnvelope(
                artifact_type=self.artifact_type,
                artifact_id=self.artifact_id,
                payload=self.payload,
                parent_hashes=self.parent_hashes,
                schema_version=self.schema_version,
            )
        except ArtifactError:
            return False
        return True

    @classmethod
    def from_document(cls, document: dict[str, Any]) -> ArtifactEnvelope:
        """Load an envelope and verify its recorded content hash."""
        try:
            artifact_type = ArtifactType(document["artifact_type"])
            envelope = cls(
                artifact_type=artifact_type,
                artifact_id=document["artifact_id"],
                payload=document["payload"],
                parent_hashes=tuple(document.get("parent_hashes", ())),
                schema_version=document["schema_version"],
                created_at=document.get("created_at"),
            )
        except (KeyError, TypeError) as error:
            raise ArtifactError(f"malformed artifact document: {error}") from error
        recorded = document.get("content_hash")
        if recorded is not None and recorded != envelope.content_hash():
            raise ArtifactError("recorded content_hash does not match the artifact payload")
        return envelope


@dataclass(frozen=True, slots=True)
class DesignBundle:
    bundle_id: str
    artifacts: tuple[ArtifactEnvelope, ...]
    schema_version: str = ARTIFACT_SCHEMA_VERSION
    bundle_version: str = "1"
    created_at: str | None = None
    _artifacts_by_id: dict[str, ArtifactEnvelope] = field(
        init=False, repr=False, compare=False
    )

    def __post_init__(self) -> None:
        if not _ID_RE.fullmatch(self.bundle_id):
            raise ArtifactError("bundle_id is not a valid stable identifier")
        if not self.artifacts:
            raise ArtifactError("a design bundle must contain at least one artifact")
        by_id: dict[str, ArtifactEnvelope] = {}
        for artifact in self.artifacts:
            if artifact.artifact_id in by_id:
                raise ArtifactError(f"duplicate artifact id: {artifact.artifact_id}")
            by_id[artifact.artifact_id] = artifact
        object.__setattr__(self, "_artifacts_by_id", by_id)

    def artifact(self, artifact_id: str) -> ArtifactEnvelope:
        try:
            return self._artifacts_by_id[artifact_id]
        except KeyError as error:
            raise ArtifactError(f"unknown artifact id: {artifact_id}") from error

    def hashed_document(self) -> dict[str, Any]:
        return {
            "artifacts": [
                {
                    "artifact_id": artifact.artifact_id,
                    "artifact_type": artifact.artifact_type.value,
                    "content_hash": artifact.content_hash(),
                }
                for artifact in sorted(self.artifacts, key=lambda item: item.artifact_id)
            ],
            "bundle_id": self.bundle_id,
            "bundle_version": self.bundle_version,
            "schema_version": self.schema_version,
        }

    def content_hash(self) -> str:
        return sha256_hex(self.hashed_document())

    def to_document(self) -> dict[str, Any]:
        document = self.hashed_document()
        document["content_hash"] = self.content_hash()
        document["created_at"] = self.created_at
        return document
