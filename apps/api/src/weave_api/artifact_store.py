"""Compatibility shim exposing the artifact store module as ``artifact_store``."""

from __future__ import annotations

from weave_api.artifacts import (
    HASH_RE,
    MEDIA_CSV,
    MEDIA_DSL,
    MEDIA_JSON,
    MEDIA_PNG,
    MEDIA_SVG,
    MEDIA_ZIP,
    URI_PREFIX,
    ArtifactCorruptError,
    ArtifactError,
    ArtifactNotFoundError,
    ArtifactRef,
    ArtifactReferencedError,
    ArtifactService,
    ArtifactStore,
    ArtifactStoreUnavailableError,
    FilesystemArtifactStore,
    S3CompatibleArtifactStore,
    artifact_uri,
    digest_from_uri,
)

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
