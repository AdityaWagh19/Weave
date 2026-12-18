from __future__ import annotations

import copy
import json
from dataclasses import FrozenInstanceError, replace
from types import MappingProxyType
from typing import Any

import pytest
from _helpers import twill_pattern
from weave_domain import LoomProfile
from weave_domain.canonical import canonical_json, sha256_hex
from weave_drafts import (
    DRAFT_ALGORITHM,
    DRAFT_ALGORITHM_VERSION,
    DRAFT_COMPILER_VERSION,
    DRAFT_SCHEMA_VERSION,
    DraftArtifact,
    DraftArtifactError,
    DraftOptions,
    ReedMetadata,
    generate_draft,
)
from weave_drafts.artifact import _DOCUMENT_FIELDS


def _base_artifact() -> DraftArtifact:
    return generate_draft(twill_pattern()).draft


def test_draft_artifact_document_identity_and_hashes() -> None:
    artifact = _base_artifact()
    document = artifact.to_document()
    assert set(document) == _DOCUMENT_FIELDS
    assert document["artifact_type"] == "draft"
    assert document["schema_version"] == DRAFT_SCHEMA_VERSION
    assert document["compiler_version"] == DRAFT_COMPILER_VERSION
    assert document["algorithm"] == DRAFT_ALGORITHM
    assert document["algorithm_version"] == DRAFT_ALGORITHM_VERSION
    assert document["draft_id"] == artifact.draft_id
    assert document["draft_id"].startswith("drf_")
    assert len(document["draft_id"]) == 28
    assert document["draft_hash"] == artifact.artifact_hash()
    assert len(document["draft_hash"]) == 64
    assert document["pattern_id"] == twill_pattern().pattern_id
    assert document["pattern_hash"] == twill_pattern().artifact_hash()
    assert document["loom_profile"] == LoomProfile(
        profile_id="dobby-4",
        profile_version="1.0",
        min_shafts=2,
        max_shafts=4,
        min_treadles=0,
        max_treadles=4,
    ).to_document()
    assert document["loom_profile_ref"] == {
        "profile_id": "dobby-4",
        "profile_version": "1.0",
        "profile_hash": artifact.loom_profile.content_hash(),
    }
    assert document["profile_selection"] == "auto"
    assert document["realization"] == "direct_lift_plan+treadle_tie_up"
    assert document["rows"] == 4
    assert document["columns"] == 4
    assert document["shaft_count"] == 4
    assert document["treadle_count"] == 4
    assert document["threading"] == [1, 2, 3, 4]
    assert document["lift_plan"] == [[1, 2], [2, 3], [3, 4], [1, 4]]
    assert document["tie_up"] == {
        "1": [1, 2],
        "2": [2, 3],
        "3": [3, 4],
        "4": [1, 4],
    }
    assert document["treadling"] == [1, 2, 3, 4]
    assert document["reed"] == {
        "beat_up_enabled": True,
        "pick_progression": "sequential",
        "reed_width_mm": None,
    }
    assert document["warnings"] == []
    assert document["provenance"]["algorithm"] == DRAFT_ALGORITHM
    assert document["provenance"]["warnings"] == []

    identity = artifact.hashed_document()
    assert "draft_id" not in identity
    assert "draft_hash" not in identity
    assert artifact.content_hash() == sha256_hex(identity)
    assert artifact.artifact_hash() == artifact.content_hash()
    assert artifact.draft_hash == artifact.content_hash()
    assert artifact.draft_id == "drf_" + sha256_hex(identity)[:24]
    assert artifact.canonical_json() == canonical_json(document)
    assert json.loads(artifact.canonical_json()) == document
    assert artifact.verify() is True

    restored = DraftArtifact.from_document(copy.deepcopy(document))
    assert restored == artifact
    assert restored.to_document() == document
    assert restored.verify() is True


def test_draft_artifact_is_immutable_and_freezes_nested_data() -> None:
    artifact = _base_artifact()
    with pytest.raises(FrozenInstanceError):
        artifact.threading = (1, 2, 3, 4)  # type: ignore[misc]
    with pytest.raises(TypeError):
        artifact.provenance["algorithm"] = "changed"  # type: ignore[index]
    assert isinstance(artifact.threading, tuple)
    assert isinstance(artifact.lift_plan, tuple)
    assert isinstance(artifact.tie_up, MappingProxyType)
    assert isinstance(artifact.treadling, tuple)
    assert isinstance(artifact.provenance, MappingProxyType)


def test_direct_only_draft_has_no_tie_up_or_treadling() -> None:
    result = generate_draft(
        twill_pattern(),
        "dobby-4",
        options=DraftOptions(realization="direct_lift_plan"),
    )
    artifact = result.draft
    document = artifact.to_document()
    assert document["realization"] == "direct_lift_plan"
    assert document["tie_up"] is None
    assert document["treadling"] is None
    assert document["treadle_count"] == 0
    assert artifact.is_direct_only is True
    assert artifact.has_treadle_realization is False
    assert DraftArtifact.from_document(copy.deepcopy(document)) == artifact


def test_draft_artifact_from_document_rejects_tampering_and_unknown_fields() -> None:
    artifact = _base_artifact()
    base = copy.deepcopy(artifact.to_document())

    def rejects(document: dict[str, Any]) -> None:
        with pytest.raises(DraftArtifactError):
            DraftArtifact.from_document(document)

    rejects({**base, "unknown": 1})
    missing_id = copy.deepcopy(base)
    del missing_id["draft_id"]
    rejects(missing_id)
    missing_hash = copy.deepcopy(base)
    del missing_hash["draft_hash"]
    rejects(missing_hash)
    rejects({**base, "draft_hash": "0" * 64})
    rejects({**base, "draft_id": "drf_" + "0" * 24})
    tampered = copy.deepcopy(base)
    tampered["threading"] = [1, 2, 4, 3]
    rejects(tampered)
    tampered = copy.deepcopy(base)
    tampered["loom_profile_ref"]["profile_hash"] = "0" * 64
    rejects(tampered)
    tampered = copy.deepcopy(base)
    tampered["loom_profile"]["max_shafts"] = 8
    rejects(tampered)
    tampered = copy.deepcopy(base)
    tampered["provenance"]["algorithm"] = "other"
    rejects(tampered)
    tampered = copy.deepcopy(base)
    tampered["realization"] = "direct_lift_plan"
    rejects(tampered)
    tampered = copy.deepcopy(base)
    tampered["reed"] = {"unknown": True}
    rejects(tampered)
    tampered = copy.deepcopy(base)
    tampered["draft_hash"] = "not-a-hash"
    rejects(tampered)
    rejects({**base, "artifact_type": "pattern"})
    rejects({**base, "schema_version": "2.0"})


def test_draft_artifact_constructor_validation_negatives() -> None:
    artifact = _base_artifact()

    def rejects(**changes: object) -> None:
        changes.setdefault("draft_id", "")
        with pytest.raises(DraftArtifactError):
            replace(artifact, **changes)

    rejects(schema_version="2.0")
    rejects(compiler_version="")
    rejects(algorithm="")
    rejects(algorithm_version="")
    rejects(pattern_hash="not-a-hash")
    rejects(pattern_id="bad id")
    rejects(loom_profile="not-a-profile")
    rejects(profile_selection="other")
    rejects(warnings="not-a-sequence")
    rejects(warnings=("warning",))  # provenance warnings mismatch
    rejects(threading=(1, 2, 3))
    rejects(threading=(1, 2, 3, 5))
    rejects(threading=(1, 2, 3, 0))
    rejects(threading=())
    rejects(lift_plan=((1, 2), (2, 3), (3, 4)))
    rejects(lift_plan=((1, 2), (2, 3), (3, 4), (4, 1)))
    rejects(lift_plan=((1, 2), (2, 3), (3, 4), (1, 9)))
    rejects(lift_plan=())
    rejects(tie_up=None)
    rejects(treadling=None)
    rejects(treadling=(1, 2, 3))
    rejects(treadling=(1, 2, 3, 9))
    rejects(treadling=(1, 2, 3, 3))
    rejects(tie_up={"01": (1, 2), "2": (2, 3), "3": (3, 4), "4": (1, 4)})
    rejects(tie_up={"2": (1, 2), "3": (2, 3), "4": (3, 4), "5": (1, 4)})
    rejects(tie_up={"1": (1, 2), "2": (2, 3), "3": (3, 4), "4": (1, 5)})
    rejects(tie_up={})
    rejects(treadle_count=3)
    rejects(realization="direct_lift_plan")
    rejects(rows=3)
    rejects(columns=3)
    rejects(shaft_count=3)
    rejects(reed={"unknown": 1})
    rejects(provenance={"warnings": ["different"]})
    rejects(provenance="not-a-mapping")
    direct = generate_draft(
        twill_pattern(),
        "dobby-4",
        options=DraftOptions(realization="direct_lift_plan"),
    ).draft
    with pytest.raises(DraftArtifactError):
        replace(direct, realization="direct_lift_plan+treadle_tie_up")
    with pytest.raises(DraftArtifactError):
        replace(direct, treadle_count=1)


def test_reed_metadata_normalization_and_validation() -> None:
    assert ReedMetadata().to_document() == {
        "beat_up_enabled": True,
        "pick_progression": "sequential",
        "reed_width_mm": None,
    }
    assert ReedMetadata.from_document(
        {"beat_up_enabled": False, "pick_progression": "sequential", "reed_width_mm": 80}
    ) == ReedMetadata(beat_up_enabled=False, reed_width_mm=80)
    for invalid in [
        {"beat_up_enabled": 1},
        {"pick_progression": "random"},
        {"reed_width_mm": 0},
        {"reed_width_mm": True},
        {"unknown": 1},
        [],
    ]:
        with pytest.raises(ValueError):
            ReedMetadata.from_document(invalid)  # type: ignore[arg-type]

    artifact = _base_artifact()
    with_reed = replace(
        artifact,
        reed=ReedMetadata(reed_width_mm=100, beat_up_enabled=False),
        draft_id="",
    )
    document = with_reed.to_document()
    assert document["reed"] == {
        "beat_up_enabled": False,
        "pick_progression": "sequential",
        "reed_width_mm": 100,
    }
    assert DraftArtifact.from_document(copy.deepcopy(document)) == with_reed
