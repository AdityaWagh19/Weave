from __future__ import annotations

import copy
import json
from collections.abc import Callable
from dataclasses import FrozenInstanceError
from typing import Any

import pytest
from weave_domain import Matrix, Repeat
from weave_domain.canonical import canonical_json, sha256_hex
from weave_patterns import (
    DOMAIN_REVIEW_STATUS,
    ENCODING,
    PATTERN_GENERATOR_VERSION,
    PATTERN_SCHEMA_VERSION,
    GeneratorInfo,
    PatternArtifact,
    PatternArtifactError,
    TransformationStep,
    YarnMetadata,
    apply_transform,
    build_metadata,
    create_artifact,
)
from weave_patterns.artifact import freeze_data, thaw_data
from weave_patterns.types import parameters_document

TOP_LEVEL_KEYS = {
    "artifact_type",
    "schema_version",
    "ir_hash",
    "rows",
    "columns",
    "dimensions",
    "encoding",
    "repeat",
    "fundamental_repeat",
    "matrix",
    "generator",
    "parameters",
    "transformations",
    "yarn_systems",
    "warnings",
    "pattern_id",
    "artifact_hash",
}


def _manual_artifact(
    *,
    matrix: Matrix | None = None,
    repeat: Repeat | None = None,
    parameters: dict[str, object] | None = None,
    warnings: tuple[str, ...] = (),
) -> PatternArtifact:
    return create_artifact(
        matrix=matrix or Matrix.from_rows(("10", "01")),
        declared_repeat=repeat or Repeat(warp=2, weft=2),
        generator=GeneratorInfo("manual", None),
        parameters=parameters if parameters is not None else {},
        warnings=warnings,
    )


def test_pattern_artifact_document_shape_identity_and_hashes(
    plain_artifact: PatternArtifact,
) -> None:
    assert plain_artifact.pattern_id == "pat_3b1b16a8f4b82c61bf994b0d"
    assert plain_artifact.artifact_hash() == (
        "3b1b16a8f4b82c61bf994b0d1f185582e8e5c45425a5e5b5f298ece0562ad947"
    )
    document = plain_artifact.to_document()
    assert set(document) == TOP_LEVEL_KEYS
    assert "declared_repeat" not in document
    assert document == {
        "artifact_type": "pattern",
        "schema_version": PATTERN_SCHEMA_VERSION,
        "ir_hash": None,
        "rows": 2,
        "columns": 2,
        "dimensions": {"warp": 2, "weft": 2},
        "encoding": ENCODING,
        "repeat": {"warp": 2, "weft": 2},
        "fundamental_repeat": {"warp": 2, "weft": 2},
        "matrix": ["10", "01"],
        "generator": {
            "family": "plain",
            "variant": "plain",
            "version": PATTERN_GENERATOR_VERSION,
        },
        "parameters": {},
        "transformations": [],
        "yarn_systems": {},
        "warnings": [],
        "pattern_id": plain_artifact.pattern_id,
        "artifact_hash": plain_artifact.artifact_hash(),
    }
    identity = plain_artifact.hashed_document()
    assert "pattern_id" not in identity
    assert "artifact_hash" not in identity
    assert plain_artifact.pattern_id == "pat_" + sha256_hex(identity)[:24]
    assert plain_artifact.content_hash() == sha256_hex(identity)
    assert plain_artifact.artifact_hash() == plain_artifact.content_hash()
    assert plain_artifact.canonical_json() == canonical_json(plain_artifact.to_document())
    assert json.loads(plain_artifact.canonical_json()) == document
    assert plain_artifact.verify() is True

    round_tripped = PatternArtifact.from_document(
        json.loads(json.dumps(document))
    )
    assert round_tripped == plain_artifact
    assert round_tripped.to_document() == document
    assert round_tripped.verify() is True

    same = create_artifact(
        matrix=Matrix.from_rows(("10", "01")),
        declared_repeat=Repeat(warp=2, weft=2),
        generator=GeneratorInfo("plain", "plain"),
        parameters={},
    )
    assert same == plain_artifact
    assert same.pattern_id == plain_artifact.pattern_id


def test_pattern_artifact_and_parameters_are_immutable() -> None:
    artifact = _manual_artifact(
        parameters={
            "direction": "right",
            "nested": {"order": [3, 2, 1]},
            "flags": [True, False],
        },
        warnings=("first", "second"),
    )
    with pytest.raises(FrozenInstanceError):
        artifact.pattern_id = "pat_other"  # type: ignore[misc]
    with pytest.raises(FrozenInstanceError):
        artifact.warnings = ()  # type: ignore[misc]
    with pytest.raises(TypeError):
        artifact.parameters["new"] = 1  # type: ignore[index]
    nested = artifact.parameters["nested"]
    assert isinstance(nested, dict) is False
    assert nested["order"] == (3, 2, 1)  # type: ignore[index]
    assert isinstance(artifact.parameters["flags"], tuple)
    assert artifact.warnings == ("first", "second")
    stored = TransformationStep("offset", {"warp": 1, "weft": 2})
    assert stored.value == {"warp": 1, "weft": 2}
    assert isinstance(stored.value, dict) is False
    with pytest.raises(TypeError):
        stored.value["warp"] = 3  # type: ignore[index]
    assert freeze_data({"a": [1, "x", None]}) == {"a": (1, "x", None)}
    assert thaw_data(freeze_data({"a": [1, "x", None]})) == {
        "a": [1, "x", None]
    }
    with pytest.raises(PatternArtifactError, match="unsupported pattern data type"):
        freeze_data(1.5)
    with pytest.raises(PatternArtifactError, match="mapping keys must be strings"):
        freeze_data({1: "x"})
    with pytest.raises(PatternArtifactError, match="unsupported pattern data type"):
        freeze_data(object())


def test_generator_info_and_transformation_step_validation() -> None:
    assert GeneratorInfo("plain", None).to_document() == {
        "family": "plain",
        "variant": None,
        "version": "1.0",
    }
    assert GeneratorInfo("twill", "2/2", "1.0").to_document() == {
        "family": "twill",
        "variant": "2/2",
        "version": "1.0",
    }
    for kwargs, message in [
        ({"family": "", "variant": None}, "non-empty string"),
        ({"family": 1, "variant": None}, "non-empty string"),
        ({"family": "twill", "variant": ""}, "variant"),
        ({"family": "twill", "variant": 2}, "variant"),
        ({"family": "twill", "variant": None, "version": ""}, "version"),
        ({"family": "twill", "variant": None, "version": 1}, "version"),
    ]:
        with pytest.raises(PatternArtifactError, match=message):
            GeneratorInfo(**kwargs)  # type: ignore[arg-type]

    assert TransformationStep("rotate", 90).to_document() == {
        "operation": "rotate",
        "value": 90,
    }
    assert TransformationStep("tile", {"warp": 2, "weft": 3}).to_document() == {
        "operation": "tile",
        "value": {"warp": 2, "weft": 3},
    }
    with pytest.raises(PatternArtifactError, match="unsupported transformation"):
        TransformationStep("shear", 1)
    with pytest.raises(PatternArtifactError, match="unsupported pattern data type"):
        TransformationStep("rotate", 90.0)


def test_yarn_metadata_validation_and_serialization() -> None:
    warp = YarnMetadata(
        system="warp",
        material="cotton",
        colours=("blue", "white"),
        colour_repeat=("blue", "white"),
        repeat_sequence=("a", "b"),
        density={"amount": 24, "unit": "ends_per_cm"},
    )
    assert warp.to_document() == {
        "material": "cotton",
        "colours": ["blue", "white"],
        "colour_repeat": ["blue", "white"],
        "repeat_sequence": ["a", "b"],
        "density": {"amount": 24, "unit": "ends_per_cm"},
    }
    assert dict(warp.density) == {"amount": 24, "unit": "ends_per_cm"}  # type: ignore[arg-type]
    weft = YarnMetadata(
        system="weft", density={"amount": 20, "unit": "picks_per_cm"}
    )
    assert weft.to_document() == {
        "material": None,
        "colours": [],
        "colour_repeat": [],
        "repeat_sequence": [],
        "density": {"amount": 20, "unit": "picks_per_cm"},
    }
    assert YarnMetadata(system="warp").density is None

    invalid_cases: list[tuple[dict[str, object], str]] = [
        ({"system": "diagonal"}, "warp' or 'weft"),
        ({"system": "warp", "material": 1}, "material"),
        ({"system": "warp", "colours": "blue"}, "sequence of strings"),
        ({"system": "warp", "colours": b"blue"}, "sequence of strings"),
        ({"system": "warp", "colours": ("blue", 1)}, "only strings"),
        ({"system": "warp", "colour_repeat": 1}, "sequence of strings"),
        ({"system": "warp", "repeat_sequence": (1,)}, "only strings"),
        (
            {"system": "warp", "density": {"amount": 24}},
            "exactly 'amount' and 'unit'",
        ),
        (
            {
                "system": "warp",
                "density": {"amount": 24, "unit": "ends_per_cm", "extra": 1},
            },
            "exactly 'amount' and 'unit'",
        ),
        (
            {"system": "warp", "density": {"amount": 0, "unit": "ends_per_cm"}},
            "positive integer",
        ),
        (
            {"system": "warp", "density": {"amount": -1, "unit": "ends_per_cm"}},
            "positive integer",
        ),
        (
            {"system": "warp", "density": {"amount": True, "unit": "ends_per_cm"}},
            "positive integer",
        ),
        (
            {
                "system": "warp",
                "density": {"amount": 2.5, "unit": "ends_per_cm"},
            },
            "positive integer",
        ),
        (
            {"system": "warp", "density": {"amount": 24, "unit": "picks_per_cm"}},
            "ends_per_cm",
        ),
        (
            {"system": "weft", "density": {"amount": 24, "unit": "ends_per_cm"}},
            "picks_per_cm",
        ),
        ({"system": "weft", "density": {}}, "exactly 'amount' and 'unit'"),
    ]
    for kwargs, message in invalid_cases:
        with pytest.raises(PatternArtifactError, match=message):
            YarnMetadata(**kwargs)  # type: ignore[arg-type]
    with pytest.raises(PatternArtifactError, match="object or None"):
        YarnMetadata(system="warp", density=5)  # type: ignore[arg-type]


def test_create_artifact_computes_artifact_and_validates_inputs() -> None:
    artifact = create_artifact(
        matrix=Matrix.from_rows(("10", "01")),
        declared_repeat=Repeat(warp=2, weft=2),
        generator=GeneratorInfo("plain", "plain"),
        parameters={"colour_sequence": ["blue", "white"]},
        warnings=("note",),
        transformations=(TransformationStep("mirror", "vertical"),),
        yarn_systems=(
            YarnMetadata(system="warp", colours=("blue",), colour_repeat=("blue",)),
        ),
    )
    assert artifact.parameters == {"colour_sequence": ("blue", "white")}
    assert artifact.warnings == ("note",)
    assert artifact.transformations == (
        TransformationStep("mirror", "vertical"),
    )
    assert len(artifact.yarn_systems) == 1
    assert pattern_id_matches(artifact)
    assert artifact.artifact_hash() == sha256_hex(artifact.hashed_document())

    invalid_inputs: list[tuple[dict[str, object], str]] = [
        ({"matrix": "not-a-matrix"}, "weave_domain.Matrix"),
        ({"declared_repeat": "2x2"}, "must be a Repeat"),
        ({"generator": "plain"}, "GeneratorInfo"),
        ({"parameters": [("a", 1)]}, "mapping"),
        ({"parameters": {"ratio": 1.5}}, "unsupported pattern data type"),
        ({"warnings": "oops"}, "sequence of strings"),
        ({"warnings": (1,)}, "only strings"),
        ({"warnings": 1}, "sequence of strings"),
        ({"transformations": (1,)}, "TransformationStep"),
        ({"transformations": 1}, "sequence of TransformationStep"),
        ({"yarn_systems": ("warp",)}, "YarnMetadata"),
        ({"yarn_systems": 1}, "sequence of YarnMetadata"),
        (
            {
                "matrix": Matrix.from_rows(("1000", "0100", "0010", "0001")),
                "declared_repeat": Repeat(warp=2, weft=2),
            },
            "matrix/repeat contract failed",
        ),
        ({"schema_version": "2.0"}, "unsupported pattern schema version"),
    ]
    for overrides, message in invalid_inputs:
        kwargs: dict[str, object] = {
            "matrix": Matrix.from_rows(("10", "01")),
            "declared_repeat": Repeat(warp=2, weft=2),
            "generator": GeneratorInfo("plain", "plain"),
            "parameters": {},
        }
        kwargs.update(overrides)
        with pytest.raises(PatternArtifactError, match=message):
            create_artifact(**kwargs)  # type: ignore[arg-type]


def pattern_id_matches(artifact: PatternArtifact) -> bool:
    return artifact.pattern_id == "pat_" + sha256_hex(artifact.hashed_document())[:24]


def test_pattern_artifact_rejects_inconsistent_constructor_state() -> None:
    base = _manual_artifact()
    assert base.verify() is True
    valid_kwargs: dict[str, object] = {
        "pattern_id": base.pattern_id,
        "ir_hash": None,
        "matrix": base.matrix,
        "declared_repeat": base.declared_repeat,
        "fundamental_repeat": base.fundamental_repeat,
        "generator": base.generator,
        "parameters": base.parameters,
    }
    invalid_overrides: list[tuple[dict[str, object], str]] = [
        ({"schema_version": "0.9"}, "schema version"),
        ({"schema_version": 1}, "schema version"),
        ({"pattern_id": "", "ir_hash": None}, "stable identifier"),
        ({"pattern_id": "bad id"}, "stable identifier"),
        ({"ir_hash": "ABCDEF"}, "lowercase SHA-256"),
        ({"ir_hash": "a" * 63}, "lowercase SHA-256"),
        ({"ir_hash": 1}, "lowercase SHA-256"),
        ({"matrix": "10"}, "weave_domain.Matrix"),
        ({"declared_repeat": (2, 2)}, "must be a Repeat"),
        ({"fundamental_repeat": (2, 2)}, "must be a Repeat"),
        ({"generator": {"family": "plain"}}, "GeneratorInfo"),
        ({"parameters": [1]}, "mapping"),
        ({"parameters": {"ratio": 1.5}}, "unsupported pattern data type"),
        ({"transformations": [1]}, "TransformationStep"),
        ({"transformations": 1}, "sequence of TransformationStep"),
        ({"yarn_systems": ["warp"]}, "YarnMetadata"),
        ({"yarn_systems": 1}, "sequence of YarnMetadata"),
        (
            {
                "yarn_systems": (
                    YarnMetadata(
                        system="warp",
                        colour_repeat=("a", "b", "c"),
                    ),
                )
            },
            "must compose with the declared repeat axis",
        ),
        ({"warnings": [1]}, "only strings"),
        ({"warnings": 1}, "sequence of strings"),
        (
            {
                "matrix": Matrix.from_rows(("10", "10")),
                "declared_repeat": Repeat(warp=2, weft=2),
                "fundamental_repeat": Repeat(warp=2, weft=2),
            },
            "does not match the computed smallest period",
        ),
        (
            {
                "matrix": Matrix.from_rows(("1000", "0100", "0010", "0001")),
                "declared_repeat": Repeat(warp=2, weft=2),
                "fundamental_repeat": Repeat(warp=4, weft=4),
            },
            "matrix/repeat contract failed",
        ),
        ({"pattern_id": "pat_" + "0" * 24}, "does not match the artifact identity"),
    ]
    for overrides, message in invalid_overrides:
        kwargs = dict(valid_kwargs)
        kwargs.update(overrides)
        with pytest.raises(PatternArtifactError, match=message):
            PatternArtifact(**kwargs)  # type: ignore[arg-type]

    assert base.verify() is True
    duplicate = (
        YarnMetadata(system="warp"),
        YarnMetadata(system="warp"),
    )
    with pytest.raises(PatternArtifactError, match="duplicate systems"):
        PatternArtifact(  # type: ignore[arg-type]
            **{**valid_kwargs, "yarn_systems": duplicate}
        )


def test_yarn_sequence_composability_rules() -> None:
    def build(
        colour_repeat: tuple[str, ...], repeat: Repeat | None = None
    ) -> PatternArtifact:
        resolved_repeat = repeat or Repeat(4, 4)
        return create_artifact(
            matrix=Matrix.from_rows(("1100", "0110", "0011", "1001")),
            declared_repeat=resolved_repeat,
            generator=GeneratorInfo("twill", "2/2"),
            parameters={},
            yarn_systems=(
                YarnMetadata(
                    system="warp",
                    colour_repeat=colour_repeat,
                    repeat_sequence=colour_repeat,
                ),
            ),
        )

    assert build(()).yarn_systems[0].colour_repeat == ()
    assert build(("a", "b")).yarn_systems[0].colour_repeat == ("a", "b")
    assert len(build(tuple("abcdefgh")).yarn_systems[0].colour_repeat) == 8
    for bad_length in (3, 5, 6, 7):
        with pytest.raises(PatternArtifactError, match="compose"):
            create_artifact(
                matrix=Matrix.from_rows(("1100", "0110", "0011", "1001")),
                declared_repeat=Repeat(warp=4, weft=4),
                generator=GeneratorInfo("twill", "2/2"),
                parameters={},
                yarn_systems=(
                    YarnMetadata(
                        system="warp",
                        colour_repeat=tuple("x" * bad_length),
                    ),
                ),
            )


def test_from_document_round_trip_for_transformed_artifact_with_yarns(
    twill_artifact: PatternArtifact,
) -> None:
    complex_artifact = apply_transform(
        apply_transform(twill_artifact, "offset", {"warp": 1, "weft": 2}),
        "rotate",
        90,
    )
    document = complex_artifact.to_document()
    restored = PatternArtifact.from_document(json.loads(json.dumps(document)))
    assert restored == complex_artifact
    assert restored.to_document() == document
    assert restored.canonical_json() == complex_artifact.canonical_json()
    assert restored.verify() is True
    assert restored.transformations == complex_artifact.transformations
    assert restored.yarn_systems == complex_artifact.yarn_systems


def test_from_document_accepts_repeat_alias_and_optional_fields(
    twill_artifact: PatternArtifact,
) -> None:
    document = twill_artifact.to_document()
    alias_document = dict(document)
    alias_document["declared_repeat"] = alias_document.pop("repeat")
    assert PatternArtifact.from_document(alias_document) == twill_artifact

    minimal = {
        "pattern_id": document["pattern_id"],
        "matrix": document["matrix"],
        "repeat": document["repeat"],
        "fundamental_repeat": document["fundamental_repeat"],
        "generator": {
            "family": document["generator"]["family"],
            "variant": document["generator"]["variant"],
        },
        "parameters": document["parameters"],
        "yarn_systems": document["yarn_systems"],
        "artifact_hash": document["artifact_hash"],
    }
    assert PatternArtifact.from_document(minimal) == twill_artifact

    missing_hash = dict(document)
    del missing_hash["artifact_hash"]
    with pytest.raises(PatternArtifactError, match="malformed"):
        PatternArtifact.from_document(missing_hash)

    missing_repeat = dict(document)
    del missing_repeat["repeat"]
    with pytest.raises(PatternArtifactError, match="repeat must be an object"):
        PatternArtifact.from_document(missing_repeat)


def _set(path: str, value: object) -> Callable[[dict[str, Any]], object]:
    def mutate(document: dict[str, Any]) -> object:
        target: Any = document
        parts = path.split(".")
        for part in parts[:-1]:
            target = target[part]
        target[parts[-1]] = value
        return value

    return mutate


def _delete(path: str) -> Callable[[dict[str, Any]], object]:
    def mutate(document: dict[str, Any]) -> object:
        target: Any = document
        parts = path.split(".")
        for part in parts[:-1]:
            target = target[part]
        return target.pop(parts[-1])

    return mutate


def _copy(source: str, target_path: str) -> Callable[[dict[str, Any]], object]:
    def mutate(document: dict[str, Any]) -> object:
        source_value: Any = document
        for part in source.split("."):
            source_value = source_value[part]
        target: Any = document
        parts = target_path.split(".")
        for part in parts[:-1]:
            target = target[part]
        target[parts[-1]] = copy.deepcopy(source_value)
        return source_value

    return mutate


def test_from_document_rejects_malformed_and_tampered_documents(
    twill_artifact: PatternArtifact,
) -> None:
    valid = twill_artifact.to_document()
    zero_id = "pat_" + "0" * 24

    for bad_document in ([], None, "pattern", 1):
        with pytest.raises(PatternArtifactError, match="must be an object"):
            PatternArtifact.from_document(bad_document)  # type: ignore[arg-type]

    mutations: list[tuple[Callable[[dict[str, Any]], object], str]] = [
        (_set("extra", 1), "unknown pattern artifact field"),
        (_copy("repeat", "declared_repeat"), "must not contain both"),
        (_set("artifact_hash", "0" * 64), "recorded artifact_hash does not match"),
        (_set("artifact_hash", "A" * 64), "lowercase SHA-256"),
        (_set("artifact_hash", 1), "must be a string"),
        (_set("artifact_type", "other"), "unsupported artifact_type"),
        (_set("schema_version", "2.0"), "unsupported pattern schema version"),
        (_set("pattern_id", zero_id), "does not match the artifact identity"),
        (_set("ir_hash", "z" * 64), "lowercase SHA-256"),
        (_set("ir_hash", 1), "must be a string"),
        (_set("rows", 5), "recorded rows"),
        (_set("rows", True), "recorded rows"),
        (_set("columns", "4"), "recorded columns"),
        (_set("encoding", "weft_over=1"), "recorded encoding"),
        (_set("dimensions", {"warp": 8, "weft": 8}), "recorded dimensions"),
        (_set("dimensions", {"warp": 8}), "repeat must contain exactly"),
        (_set("repeat", {"warp": 4}), "repeat must contain exactly"),
        (_set("repeat", {"warp": True, "weft": 4}), "repeat.warp must be an integer"),
        (_set("repeat", {"warp": 0, "weft": 4}), "invalid repeat"),
        (
            _set("fundamental_repeat", {"warp": 2, "weft": 2}),
            "does not match the computed smallest period",
        ),
        (_set("generator", []), "generator must be an object"),
        (_set("generator.extra", 1), "unknown generator field"),
        (_set("generator.family", ""), "non-empty string"),
        (_set("generator.family", 1), "must be a string"),
        (_set("generator.variant", 1), "must be a string"),
        (_set("generator.version", ""), "non-empty string"),
        (_delete("generator.family"), "malformed"),
        (_set("matrix", "1100"), "list of row strings"),
        (_set("matrix", ["1100", 1]), "list of row strings"),
        (_set("matrix", ["1100", "12"]), "malformed"),
        (_set("matrix", ["1100", "011"]), "malformed"),
        (_set("parameters", []), "parameters must be an object"),
        (_set("parameters", {"ratio": 1.5}), "unsupported pattern data type"),
        (_set("parameters", {1: "x"}), "mapping keys must be strings"),
        (_set("transformations", {}), "transformations must be a list"),
        (_set("transformations", ["rotate"]), "must be an object"),
        (
            _set("transformations", [{"operation": "rotate", "value": 90, "extra": 1}]),
            "unknown field",
        ),
        (_set("transformations", [{"value": 90}]), "missing 'operation'"),
        (
            _set("transformations", [{"operation": "shear"}]),
            "unsupported transformation",
        ),
        (
            _set("transformations", [{"operation": "rotate", "value": 90.0}]),
            "unsupported pattern data type",
        ),
        (_set("yarn_systems", []), "yarn_systems must be an object"),
        (
            _set("yarn_systems", {"warp": {}, "weft": {}, "extra": {}}),
            "unknown yarn_systems field",
        ),
        (_set("yarn_systems", {"warp": []}), "yarn_systems.warp must be an object"),
        (_set("yarn_systems.warp.extra", 1), "unknown field"),
        (_set("yarn_systems.warp.material", 1), "material must be a string"),
        (_set("yarn_systems.warp.colours", "blue"), "list of strings"),
        (_set("yarn_systems.warp.colour_repeat", [1]), "list of strings"),
        (_set("yarn_systems.warp.repeat_sequence", 1), "list of strings"),
        (_set("yarn_systems.warp.density", []), "object or null"),
        (
            _set("yarn_systems.warp.density", {"amount": 1}),
            "exactly 'amount' and 'unit'",
        ),
        (
            _set("yarn_systems.warp.density", {"amount": 0, "unit": "ends_per_cm"}),
            "positive integer",
        ),
        (
            _set("yarn_systems.warp.density", {"amount": 1, "unit": "picks_per_cm"}),
            "ends_per_cm",
        ),
        (_set("warnings", "note"), "list of strings"),
        (_set("warnings", [1]), "list of strings"),
    ]

    for mutate, message in mutations:
        document = copy.deepcopy(valid)
        mutate(document)
        with pytest.raises(PatternArtifactError, match=message):
            PatternArtifact.from_document(document)

    flipped = copy.deepcopy(valid)
    flipped["matrix"][0] = "0110"
    with pytest.raises(PatternArtifactError):
        PatternArtifact.from_document(flipped)


def test_from_document_round_trip_with_declared_repeat_alias_does_not_allow_both(
    twill_artifact: PatternArtifact,
) -> None:
    document = twill_artifact.to_document()
    document["declared_repeat"] = document["repeat"]
    with pytest.raises(PatternArtifactError, match="must not contain both"):
        PatternArtifact.from_document(document)


def test_structure_metadata_is_frozen_and_serializable(
    twill_artifact: PatternArtifact,
) -> None:
    metadata = build_metadata(
        twill_artifact,
        limitations=("limited",),
        convention_notes=("note",),
    )
    assert metadata.family == "twill"
    assert metadata.variant == "2/2"
    assert metadata.generator_version == PATTERN_GENERATOR_VERSION
    assert metadata.domain_review_status == DOMAIN_REVIEW_STATUS
    assert metadata.parameters == twill_artifact.parameters
    with pytest.raises(TypeError):
        metadata.parameters["warp_over"] = 3  # type: ignore[index]
    document = metadata.to_document()
    assert document["parameters"] == dict(twill_artifact.parameters)
    assert document["declared_repeat"] == {"warp": 4, "weft": 4}
    assert document["dimensions"] == {"warp": 4, "weft": 4}
    assert document["fundamental_repeat"] == {"warp": 4, "weft": 4}
    assert document["max_linear"] == {"warp": 2, "weft": 2}
    assert document["max_cyclic"] == {"warp": 2, "weft": 2}
    assert document["warnings"] == []
    assert document["limitations"] == ["limited"]
    assert document["convention_notes"] == ["note"]
    assert document["domain_review_status"] == DOMAIN_REVIEW_STATUS
    assert list(document) == [
        "family",
        "variant",
        "generator_version",
        "parameters",
        "declared_repeat",
        "dimensions",
        "fundamental_repeat",
        "distinct_column_signatures",
        "distinct_lift_sets",
        "estimated_shafts",
        "estimated_treadles",
        "max_linear",
        "max_cyclic",
        "warnings",
        "limitations",
        "convention_notes",
        "domain_review_status",
    ]
    assert parameters_document(dict(twill_artifact.parameters)) == {
        "direction": "right",
        "step": 1,
        "warp_over": 2,
        "weft_over": 2,
    }
