from __future__ import annotations

import pytest
from weave_domain import (
    ArtifactEnvelope,
    ArtifactError,
    ArtifactType,
    DesignBundle,
    sha256_hex,
)


def _pattern() -> ArtifactEnvelope:
    return ArtifactEnvelope(
        artifact_type=ArtifactType.PATTERN,
        artifact_id="pattern-1",
        payload={
            "matrix": ["10", "01"],
            "repeat": {"warp": 2, "weft": 2},
            "generator": "plain@1",
        },
        parent_hashes=(sha256_hex({"ir": "plain"}),),
    )


def test_artifact_hash_is_stable_across_key_order_and_timestamp() -> None:
    first = ArtifactEnvelope(
        artifact_type=ArtifactType.PATTERN,
        artifact_id="pattern-1",
        payload={"a": 1, "b": ["10", "01"]},
    )
    second = ArtifactEnvelope(
        artifact_type=ArtifactType.PATTERN,
        artifact_id="pattern-1",
        payload={"b": ["10", "01"], "a": 1},
        created_at="2026-12-15T10:00:00Z",
    )
    assert first.content_hash() == second.content_hash()
    assert first.to_document()["created_at"] is None
    assert second.to_document()["created_at"] == "2026-12-15T10:00:00Z"


def test_artifact_payload_or_parent_change_changes_hash() -> None:
    base = _pattern()
    changed_payload = ArtifactEnvelope(
        artifact_type=ArtifactType.PATTERN,
        artifact_id="pattern-1",
        payload={**base.payload, "generator": "plain@2"},
        parent_hashes=base.parent_hashes,
    )
    assert base.content_hash() != changed_payload.content_hash()

    changed_parent = ArtifactEnvelope(
        artifact_type=ArtifactType.PATTERN,
        artifact_id="pattern-1",
        payload=base.payload,
        parent_hashes=(sha256_hex({"ir": "other"}),),
    )
    assert base.content_hash() != changed_parent.content_hash()


def test_artifact_round_trip_and_tamper_detection() -> None:
    artifact = _pattern()
    document = artifact.to_document()
    loaded = ArtifactEnvelope.from_document(document)
    assert loaded.content_hash() == artifact.content_hash()
    assert loaded.verify()

    document["payload"] = {"matrix": ["11", "11"]}
    with pytest.raises(ArtifactError, match="content_hash"):
        ArtifactEnvelope.from_document(document)


def test_artifact_rejects_invalid_ids_and_parent_hashes() -> None:
    with pytest.raises(ArtifactError):
        ArtifactEnvelope(
            artifact_type=ArtifactType.PATTERN,
            artifact_id="not/a/path",
            payload={},
        )
    with pytest.raises(ArtifactError):
        ArtifactEnvelope(
            artifact_type=ArtifactType.PATTERN,
            artifact_id="pattern-1",
            payload={},
            parent_hashes=("not-a-hash",),
        )


def test_artifact_rejects_floats_in_payload() -> None:
    with pytest.raises(ArtifactError, match="not canonicalizable"):
        ArtifactEnvelope(
            artifact_type=ArtifactType.PATTERN,
            artifact_id="pattern-1",
            payload={"value": 1.5},
        )


def test_bundle_is_order_independent_and_immutable() -> None:
    pattern = _pattern()
    report = ArtifactEnvelope(
        artifact_type=ArtifactType.VALIDATION_REPORT,
        artifact_id="report-1",
        payload={"status": "valid"},
        parent_hashes=(pattern.content_hash(),),
    )
    first = DesignBundle(bundle_id="design-1", artifacts=(pattern, report))
    second = DesignBundle(bundle_id="design-1", artifacts=(report, pattern))
    assert first.content_hash() == second.content_hash()
    assert first.artifact("pattern-1").content_hash() == pattern.content_hash()

    with pytest.raises(ArtifactError):
        DesignBundle(bundle_id="design-1", artifacts=(pattern, pattern))
    with pytest.raises(ArtifactError):
        first.artifact("missing")
