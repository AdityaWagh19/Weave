from __future__ import annotations

from collections.abc import Mapping

import pytest
from weave_domain import Repeat
from weave_domain.diagnostics import ErrorCode, Stage
from weave_patterns import (
    MIRROR_AXES,
    REVERSE_AXES,
    ROTATIONS,
    PatternArtifact,
    PatternError,
    PatternLimits,
    TransformationStep,
    YarnMetadata,
    apply_transform,
    apply_transformations,
    resolve_generator,
    validate_transform,
)


def _yarn(artifact: PatternArtifact, system: str) -> YarnMetadata:
    for yarn in artifact.yarn_systems:
        if yarn.system == system:
            return yarn
    raise AssertionError(f"missing {system} yarn")


def _yarn_documents(artifact: PatternArtifact) -> dict[str, dict[str, object]]:
    return {
        "warp": _yarn(artifact, "warp").to_document(),
        "weft": _yarn(artifact, "weft").to_document(),
    }


def test_transform_vocabulary_constants() -> None:
    assert MIRROR_AXES == ("vertical", "horizontal", "both", "point")
    assert REVERSE_AXES == ("warp", "weft", "both")
    assert ROTATIONS == (90, 180, 270)


def test_tile_transformation_tiles_matrix_and_preserves_metadata(
    twill_artifact: PatternArtifact,
) -> None:
    original_hash = twill_artifact.artifact_hash()
    tiled = apply_transform(twill_artifact, "tile", {"warp": 2, "weft": 1})
    assert tiled.matrix.to_rows() == (
        "11001100",
        "01100110",
        "00110011",
        "10011001",
    )
    assert tiled.dimensions == Repeat(warp=8, weft=4)
    assert tiled.declared_repeat == Repeat(warp=4, weft=4)
    assert tiled.fundamental_repeat == Repeat(warp=4, weft=4)
    assert _yarn_documents(tiled) == _yarn_documents(twill_artifact)
    assert tiled.generator == twill_artifact.generator
    assert tiled.parameters == twill_artifact.parameters
    assert tiled.ir_hash == twill_artifact.ir_hash
    assert tiled.transformations == (
        TransformationStep(operation="tile", value={"warp": 2, "weft": 1}),
    )
    assert twill_artifact.artifact_hash() == original_hash
    assert twill_artifact.transformations == ()

    tiled_both = apply_transform(twill_artifact, "tile", {"warp": 2, "weft": 3})
    original_rows = twill_artifact.matrix.to_rows()
    assert tiled_both.matrix.rows == 12
    assert tiled_both.matrix.columns == 8
    assert tiled_both.matrix.to_rows() == tuple(
        row * 2 for _ in range(3) for row in original_rows
    )
    assert tiled_both.fundamental_repeat == Repeat(warp=4, weft=4)


@pytest.mark.parametrize(
    ("axis", "expected_rows", "reverse_warp", "reverse_weft"),
    [
        (
            "vertical",
            ("0011", "0110", "1100", "1001"),
            True,
            False,
        ),
        (
            "horizontal",
            ("1001", "0011", "0110", "1100"),
            False,
            True,
        ),
        (
            "both",
            ("1001", "1100", "0110", "0011"),
            True,
            True,
        ),
        (
            "point",
            ("1001", "1100", "0110", "0011"),
            True,
            True,
        ),
    ],
)
def test_mirror_transformation_axes_and_yarn_sequences(
    twill_artifact: PatternArtifact,
    axis: str,
    expected_rows: tuple[str, ...],
    reverse_warp: bool,
    reverse_weft: bool,
) -> None:
    mirrored = apply_transform(twill_artifact, "mirror", axis)
    assert mirrored.matrix.to_rows() == expected_rows
    assert mirrored.declared_repeat == twill_artifact.declared_repeat
    warp = _yarn(mirrored, "warp")
    weft = _yarn(mirrored, "weft")
    original_warp = _yarn(twill_artifact, "warp")
    original_weft = _yarn(twill_artifact, "weft")
    if reverse_warp:
        assert warp.colour_repeat == original_warp.colour_repeat[::-1]
        assert warp.repeat_sequence == original_warp.repeat_sequence[::-1]
    else:
        assert warp.colour_repeat == original_warp.colour_repeat
        assert warp.repeat_sequence == original_warp.repeat_sequence
    if reverse_weft:
        assert weft.colour_repeat == original_weft.colour_repeat[::-1]
        assert weft.repeat_sequence == original_weft.repeat_sequence[::-1]
    else:
        assert weft.colour_repeat == original_weft.colour_repeat
        assert weft.repeat_sequence == original_weft.repeat_sequence
    assert warp.colours == original_warp.colours
    assert weft.colours == original_weft.colours
    assert warp.density == original_warp.density
    assert weft.density == original_weft.density
    assert mirrored.transformations[-1] == TransformationStep(
        operation="mirror", value=axis
    )


def test_mirror_twice_restores_matrix_and_matches_reverse(
    twill_artifact: PatternArtifact,
) -> None:
    for axis in MIRROR_AXES:
        once = apply_transform(twill_artifact, "mirror", axis)
        twice = apply_transform(once, "mirror", axis)
        assert twice.matrix == twill_artifact.matrix
        assert twice.declared_repeat == twill_artifact.declared_repeat
        assert twice.fundamental_repeat == twill_artifact.fundamental_repeat
        assert _yarn_documents(twice) == _yarn_documents(twill_artifact)
        assert twice.transformations == (
            TransformationStep(operation="mirror", value=axis),
            TransformationStep(operation="mirror", value=axis),
        )
        assert twice.pattern_id != twill_artifact.pattern_id

    vertical = apply_transform(twill_artifact, "mirror", "vertical")
    reverse_warp = apply_transform(twill_artifact, "reverse", "warp")
    assert vertical.matrix == reverse_warp.matrix
    assert _yarn_documents(vertical) == _yarn_documents(reverse_warp)
    horizontal = apply_transform(twill_artifact, "mirror", "horizontal")
    reverse_weft = apply_transform(twill_artifact, "reverse", "weft")
    assert horizontal.matrix == reverse_weft.matrix
    assert _yarn_documents(horizontal) == _yarn_documents(reverse_weft)
    both = apply_transform(twill_artifact, "mirror", "both")
    reverse_both = apply_transform(twill_artifact, "reverse", "both")
    assert both.matrix == reverse_both.matrix
    assert _yarn_documents(both) == _yarn_documents(reverse_both)


def test_reverse_transformation_axes(twill_artifact: PatternArtifact) -> None:
    warp = apply_transform(twill_artifact, "reverse", "warp")
    assert warp.matrix.to_rows() == ("0011", "0110", "1100", "1001")
    assert _yarn(warp, "warp").colour_repeat == ("green", "red", "white", "blue")
    assert _yarn(warp, "warp").repeat_sequence == (
        "warp-d",
        "warp-c",
        "warp-b",
        "warp-a",
    )
    assert _yarn(warp, "weft").colour_repeat == _yarn(
        twill_artifact, "weft"
    ).colour_repeat

    weft = apply_transform(twill_artifact, "reverse", "weft")
    assert weft.matrix.to_rows() == ("1001", "0011", "0110", "1100")
    assert _yarn(weft, "warp").colour_repeat == _yarn(
        twill_artifact, "warp"
    ).colour_repeat
    assert _yarn(weft, "weft").colour_repeat == ("black", "grey", "gold", "navy")
    assert _yarn(weft, "weft").repeat_sequence == (
        "weft-d",
        "weft-c",
        "weft-b",
        "weft-a",
    )

    both = apply_transform(twill_artifact, "reverse", "both")
    assert both.matrix.to_rows() == ("1001", "1100", "0110", "0011")
    assert both.transformations[-1] == TransformationStep(
        operation="reverse", value="both"
    )


@pytest.mark.parametrize(
    (
        "degrees",
        "expected_rows",
        "warp_source",
        "warp_reversed",
        "weft_source",
        "weft_reversed",
    ),
    [
        (90, ("1001", "0011", "0110", "1100"), "weft", True, "warp", False),
        (180, ("1001", "1100", "0110", "0011"), "warp", True, "weft", True),
        (270, ("0011", "0110", "1100", "1001"), "weft", False, "warp", True),
    ],
)
def test_rotate_transformation_clockwise_and_yarn_system_swaps(
    twill_artifact: PatternArtifact,
    degrees: int,
    expected_rows: tuple[str, ...],
    warp_source: str,
    warp_reversed: bool,
    weft_source: str,
    weft_reversed: bool,
) -> None:
    rotated = apply_transform(twill_artifact, "rotate", degrees)
    assert rotated.matrix.to_rows() == expected_rows
    assert rotated.declared_repeat == Repeat(warp=4, weft=4)
    assert rotated.fundamental_repeat == Repeat(warp=4, weft=4)
    originals = {
        "warp": _yarn(twill_artifact, "warp"),
        "weft": _yarn(twill_artifact, "weft"),
    }
    units = {"warp": "ends_per_cm", "weft": "picks_per_cm"}
    for target_system, source_system, reverse in (
        ("warp", warp_source, warp_reversed),
        ("weft", weft_source, weft_reversed),
    ):
        actual = _yarn(rotated, target_system)
        source = originals[source_system]
        assert actual.material == source.material
        assert actual.colours == source.colours
        assert dict(actual.density) == {
            "amount": source.density["amount"],
            "unit": units[target_system],
        }
        if reverse:
            assert actual.colour_repeat == source.colour_repeat[::-1]
            assert actual.repeat_sequence == source.repeat_sequence[::-1]
        else:
            assert actual.colour_repeat == source.colour_repeat
            assert actual.repeat_sequence == source.repeat_sequence
    assert rotated.transformations[-1] == TransformationStep(
        operation="rotate", value=degrees
    )


def test_rotate_four_times_is_identity_and_180_is_two_90s(
    twill_artifact: PatternArtifact,
) -> None:
    twice = apply_transform(
        apply_transform(twill_artifact, "rotate", 90), "rotate", 90
    )
    direct = apply_transform(twill_artifact, "rotate", 180)
    assert twice.matrix == direct.matrix
    assert twice.declared_repeat == direct.declared_repeat
    assert _yarn_documents(twice) == _yarn_documents(direct)

    current = twill_artifact
    for _ in range(4):
        current = apply_transform(current, "rotate", 90)
    assert current.matrix == twill_artifact.matrix
    assert current.declared_repeat == twill_artifact.declared_repeat
    assert current.fundamental_repeat == twill_artifact.fundamental_repeat
    assert _yarn_documents(current) == _yarn_documents(twill_artifact)
    assert len(current.transformations) == 4

    round_trip = apply_transform(
        apply_transform(twill_artifact, "rotate", 90), "rotate", 270
    )
    assert round_trip.matrix == twill_artifact.matrix
    assert _yarn_documents(round_trip) == _yarn_documents(twill_artifact)


def test_rotate_rectangular_pattern_swaps_repeat_axes() -> None:
    herringbone = resolve_generator("herringbone", "2/2").generate(
        {"base": "twill", "block": 4}, Repeat(warp=8, weft=4)
    )
    rotated = apply_transform(herringbone, "rotate", 90)
    assert rotated.matrix.rows == 8
    assert rotated.matrix.columns == 4
    assert rotated.declared_repeat == Repeat(warp=4, weft=8)
    assert rotated.dimensions == Repeat(warp=4, weft=8)
    assert rotated.fundamental_repeat == Repeat(warp=4, weft=8)
    restored = apply_transform(rotated, "rotate", 270)
    assert restored.matrix == herringbone.matrix
    assert restored.declared_repeat == herringbone.declared_repeat
    assert restored.fundamental_repeat == herringbone.fundamental_repeat


def test_offset_transformation_wraps_matrix_and_sequences(
    twill_artifact: PatternArtifact,
) -> None:
    shifted = apply_transform(twill_artifact, "offset", {"warp": 1, "weft": 0})
    assert shifted.matrix.to_rows() == ("0110", "0011", "1001", "1100")
    assert shifted.declared_repeat == twill_artifact.declared_repeat
    warp = _yarn(shifted, "warp")
    weft = _yarn(shifted, "weft")
    assert warp.colour_repeat == ("green", "blue", "white", "red")
    assert warp.repeat_sequence == ("warp-d", "warp-a", "warp-b", "warp-c")
    assert weft == _yarn(twill_artifact, "weft")

    diagonal = apply_transform(twill_artifact, "offset", {"warp": 1, "weft": 2})
    assert diagonal.matrix.to_rows() == ("1001", "1100", "0110", "0011")
    assert _yarn(diagonal, "warp").colour_repeat == (
        "green",
        "blue",
        "white",
        "red",
    )
    assert _yarn(diagonal, "weft").colour_repeat == (
        "grey",
        "black",
        "navy",
        "gold",
    )
    assert _yarn(diagonal, "weft").repeat_sequence == (
        "weft-c",
        "weft-d",
        "weft-a",
        "weft-b",
    )

    scalar = apply_transform(twill_artifact, "offset", 1)
    paired = apply_transform(twill_artifact, "offset", {"warp": 1, "weft": 1})
    assert scalar.matrix == paired.matrix
    assert _yarn_documents(scalar) == _yarn_documents(paired)
    assert scalar.matrix.to_rows() == twill_artifact.matrix.to_rows()
    assert _yarn(scalar, "weft").colour_repeat == (
        "black",
        "navy",
        "gold",
        "grey",
    )

    wrapped = apply_transform(twill_artifact, "offset", {"warp": 5, "weft": 6})
    assert wrapped.matrix == diagonal.matrix
    assert _yarn_documents(wrapped) == _yarn_documents(diagonal)

    zero = apply_transform(twill_artifact, "offset", 0)
    assert zero.matrix == twill_artifact.matrix
    assert _yarn_documents(zero) == _yarn_documents(twill_artifact)
    assert zero.transformations[-1].to_document() == {
        "operation": "offset",
        "value": 0,
    }

    stored = diagonal.transformations[-1]
    assert isinstance(stored.value, Mapping)
    assert stored.to_document() == {
        "operation": "offset",
        "value": {"warp": 1, "weft": 2},
    }


def test_offset_sequence_longer_than_generated_axis_wraps_on_matrix_axis() -> None:
    sequence = tuple(f"c{index}" for index in range(8))
    weft = YarnMetadata(
        system="weft",
        material="cotton",
        colours=sequence,
        colour_repeat=sequence,
        repeat_sequence=sequence,
        density={"amount": 20, "unit": "picks_per_cm"},
    )
    artifact = resolve_generator("twill", "2/2").generate(
        {}, Repeat(warp=4, weft=4), yarn_systems=(weft,)
    )
    shifted = apply_transform(artifact, "offset", {"warp": 0, "weft": 1})
    new_weft = _yarn(shifted, "weft")
    for index in range(4):
        assert new_weft.colour_repeat[index] == sequence[((index - 1) % 4) % 8]
        assert new_weft.repeat_sequence[index] == sequence[((index - 1) % 4) % 8]
    assert len(new_weft.colour_repeat) == 8


def test_offset_wraps_on_rectangular_dimensions() -> None:
    herringbone = resolve_generator("herringbone", "2/2").generate(
        {"base": "twill", "block": 4}, Repeat(warp=8, weft=4)
    )
    shifted = apply_transform(herringbone, "offset", {"warp": 9, "weft": 5})
    direct = apply_transform(herringbone, "offset", {"warp": 1, "weft": 1})
    assert shifted.matrix == direct.matrix
    assert shifted.declared_repeat == herringbone.declared_repeat
    assert shifted.fundamental_repeat == herringbone.fundamental_repeat


def test_transformations_record_ordered_provenance(
    twill_artifact: PatternArtifact,
) -> None:
    steps = [
        TransformationStep(operation="mirror", value="vertical"),
        TransformationStep(operation="rotate", value=90),
        TransformationStep(operation="offset", value={"warp": 1, "weft": 2}),
    ]
    combined = apply_transformations(twill_artifact, steps)
    sequential = twill_artifact
    for step in steps:
        sequential = apply_transform(sequential, step.operation, step.value)
    assert combined.matrix == sequential.matrix
    assert combined.declared_repeat == sequential.declared_repeat
    assert combined.fundamental_repeat == sequential.fundamental_repeat
    assert _yarn_documents(combined) == _yarn_documents(sequential)
    assert combined.transformations == (
        steps[0],
        steps[1],
        steps[2],
    )
    assert [step.to_document() for step in combined.transformations] == [
        {"operation": "mirror", "value": "vertical"},
        {"operation": "rotate", "value": 90},
        {"operation": "offset", "value": {"warp": 1, "weft": 2}},
    ]
    assert apply_transformations(twill_artifact, []) is twill_artifact


@pytest.mark.parametrize(
    ("operation", "value"),
    [
        ("tile", None),
        ("tile", 2),
        ("tile", "2x2"),
        ("tile", {"warp": 1}),
        ("tile", {"warp": 1, "weft": 1, "extra": 1}),
        ("tile", {"warp": 0, "weft": 1}),
        ("tile", {"warp": 1, "weft": -1}),
        ("tile", {"warp": True, "weft": 1}),
        ("mirror", None),
        ("mirror", "diagonal"),
        ("mirror", 1),
        ("mirror", True),
        ("rotate", None),
        ("rotate", 0),
        ("rotate", 45),
        ("rotate", 360),
        ("rotate", "90"),
        ("rotate", True),
        ("rotate", 90.0),
        ("reverse", None),
        ("reverse", "vertical"),
        ("reverse", "diagonal"),
        ("reverse", 1),
        ("offset", None),
        ("offset", "1"),
        ("offset", True),
        ("offset", -1),
        ("offset", {"warp": 1}),
        ("offset", {"warp": -1, "weft": 0}),
        ("offset", {"warp": "1", "weft": 0}),
        ("offset", {"warp": 1, "weft": 0, "extra": 1}),
        ("offset", [1, 2]),
        ("unknown", None),
    ],
)
def test_invalid_transformations_raise_structured_errors(
    twill_artifact: PatternArtifact, operation: str, value: object
) -> None:
    original_hash = twill_artifact.artifact_hash()
    diagnostics = validate_transform(twill_artifact, operation, value)
    assert len(diagnostics) == 1
    diagnostic = diagnostics[0]
    assert diagnostic.code == ErrorCode.PATTERN_INVALID_TRANSFORM
    assert diagnostic.stage == Stage.SEMANTIC
    assert diagnostic.severity.value == "error"
    with pytest.raises(PatternError) as excinfo:
        apply_transform(twill_artifact, operation, value)
    assert excinfo.value.code == ErrorCode.PATTERN_INVALID_TRANSFORM
    assert twill_artifact.artifact_hash() == original_hash
    assert twill_artifact.transformations == ()


def test_validate_transform_accepts_valid_operations(
    twill_artifact: PatternArtifact,
) -> None:
    assert validate_transform(twill_artifact, "tile", {"warp": 2, "weft": 2}) == []
    assert validate_transform(twill_artifact, "mirror", "vertical") == []
    assert validate_transform(twill_artifact, "rotate", 270) == []
    assert validate_transform(twill_artifact, "reverse", "both") == []
    assert validate_transform(twill_artifact, "offset", {"warp": 1, "weft": 1}) == []
    assert validate_transform(twill_artifact, "offset", 3) == []
    assert twill_artifact.transformations == ()


def test_transformation_limit_is_enforced(
    twill_artifact: PatternArtifact,
) -> None:
    limits = PatternLimits(max_transformations=2)
    once = apply_transform(twill_artifact, "mirror", "vertical", limits=limits)
    twice = apply_transform(once, "mirror", "vertical", limits=limits)
    assert len(twice.transformations) == 2
    diagnostics = validate_transform(twice, "offset", 1, limits=limits)
    assert len(diagnostics) == 1
    assert diagnostics[0].code == ErrorCode.PATTERN_LIMIT_EXCEEDED
    with pytest.raises(PatternError) as excinfo:
        apply_transform(twice, "offset", 1, limits=limits)
    assert excinfo.value.code == ErrorCode.PATTERN_LIMIT_EXCEEDED
    assert excinfo.value.expected == ("<= 2",)
    assert excinfo.value.actual == "3"

    too_many = [
        TransformationStep(operation="offset", value=1),
        TransformationStep(operation="offset", value=2),
        TransformationStep(operation="offset", value=3),
    ]
    with pytest.raises(PatternError) as excinfo:
        apply_transformations(twill_artifact, too_many, limits=limits)
    assert excinfo.value.code == ErrorCode.PATTERN_LIMIT_EXCEEDED
    assert excinfo.value.actual == "3"
    assert twill_artifact.transformations == ()


def test_transformation_dimension_limits_are_enforced(
    twill_artifact: PatternArtifact,
) -> None:
    narrow = PatternLimits(
        max_repeat_warp=4,
        max_repeat_weft=4,
        max_dimension_warp=4,
        max_dimension_weft=8,
    )
    with pytest.raises(PatternError) as excinfo:
        apply_transform(twill_artifact, "tile", {"warp": 2, "weft": 1}, limits=narrow)
    assert excinfo.value.code == ErrorCode.PATTERN_LIMIT_EXCEEDED
    assert excinfo.value.actual == "8x4"

    herringbone = resolve_generator("herringbone", "2/2").generate(
        {"base": "twill", "block": 4}, Repeat(warp=8, weft=4)
    )
    tight = PatternLimits(
        max_repeat_warp=8,
        max_repeat_weft=8,
        max_dimension_warp=8,
        max_dimension_weft=8,
    )
    rotated = apply_transform(herringbone, "rotate", 90, limits=tight)
    assert rotated.dimensions == Repeat(warp=4, weft=8)
    with pytest.raises(PatternError) as excinfo:
        apply_transform(twill_artifact, "rotate", 90, limits=PatternLimits(
            max_repeat_warp=4,
            max_repeat_weft=4,
            max_dimension_warp=2,
            max_dimension_weft=4,
        ))
    assert excinfo.value.code == ErrorCode.PATTERN_LIMIT_EXCEEDED
    assert excinfo.value.actual == "4x4" or excinfo.value.actual == "4x4"
