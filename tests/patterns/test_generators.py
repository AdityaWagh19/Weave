from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from weave_domain import Repeat, check_floats
from weave_domain.diagnostics import ErrorCode
from weave_patterns import (
    CONVENTION_NOTES,
    DEFAULT_LIMITS,
    DOMAIN_REVIEW_STATUS,
    SATIN_DEFINITIONS,
    TWILL_DEFINITIONS,
    BasketGenerator,
    DiamondGenerator,
    GeneratorInfo,
    HerringboneGenerator,
    PatternError,
    PatternGenerator,
    PatternLimits,
    PlainGenerator,
    SatinGenerator,
    TwillGenerator,
    build_metadata,
    resolve_generator,
)

GOLDEN = Path(__file__).resolve().parents[1] / "golden"


def _records() -> list[dict[str, Any]]:
    return json.loads((GOLDEN / "structures.json").read_text(encoding="utf-8"))


def _parameters(record: dict[str, Any]) -> tuple[str, str, dict[str, object]]:
    structure = dict(record["structure"])
    family = str(structure.pop("family"))
    variant = str(structure.pop("variant"))
    return family, variant, structure


def _assert_invalid(
    generator: PatternGenerator,
    params: dict[str, object],
    repeat: Repeat,
    code: ErrorCode,
    *,
    dimensions: Repeat | None = None,
    limits: PatternLimits | None = None,
) -> PatternError:
    effective_limits = limits or DEFAULT_LIMITS
    diagnostics = generator.validate_parameters(
        params, repeat, dimensions, limits=effective_limits
    )
    assert code in {diagnostic.code for diagnostic in diagnostics}
    with pytest.raises(PatternError) as excinfo:
        generator.generate(
            params, repeat, dimensions, limits=effective_limits
        )
    assert excinfo.value.code == code
    return excinfo.value


@pytest.mark.parametrize("record", _records(), ids=lambda record: record["id"])
def test_golden_structure_generates_expected_matrix_repeat_and_metrics(
    record: dict[str, Any],
) -> None:
    family, variant, params = _parameters(record)
    generator = resolve_generator(family, variant, params)
    repeat = Repeat(**record["declared_repeat"])
    dimensions = Repeat(**record["dimensions"])
    artifact = generator.generate(params, repeat, dimensions)

    assert artifact.matrix.to_rows() == tuple(record["matrix"])
    assert artifact.rows == dimensions.weft
    assert artifact.columns == dimensions.warp
    assert artifact.encoding == "warp_over=1"
    assert artifact.declared_repeat == repeat
    assert artifact.dimensions == dimensions
    assert artifact.declared_repeat == repeat
    assert artifact.fundamental_repeat == Repeat(
        **record["expected"]["fundamental_repeat"]
    )
    assert artifact.generator == GeneratorInfo(
        family=family, variant=variant, version="1.0"
    )
    assert artifact.warnings == ()

    metadata = generator.describe(artifact)
    assert metadata.family == family
    assert metadata.variant == variant
    assert metadata.generator_version == "1.0"
    assert dict(metadata.parameters) == dict(artifact.parameters)
    assert metadata.declared_repeat == repeat
    assert metadata.dimensions == dimensions
    assert metadata.fundamental_repeat == artifact.fundamental_repeat
    assert metadata.max_linear.warp == record["expected"]["max_linear"]["warp"]
    assert metadata.max_linear.weft == record["expected"]["max_linear"]["weft"]
    assert metadata.max_cyclic.warp == record["expected"]["max_cyclic"]["warp"]
    assert metadata.max_cyclic.weft == record["expected"]["max_cyclic"]["weft"]
    assert metadata.domain_review_status == DOMAIN_REVIEW_STATUS
    assert metadata.limitations == generator.limitations
    assert metadata.convention_notes == generator.convention_notes
    floats = check_floats(artifact.matrix)
    assert metadata.max_linear == floats.max_linear
    assert metadata.max_cyclic == floats.max_cyclic
    assert metadata.distinct_column_signatures == len(
        artifact.matrix.distinct_column_signatures()
    )
    assert metadata.estimated_shafts == metadata.distinct_column_signatures
    assert metadata.estimated_treadles == metadata.distinct_lift_sets
    assert metadata.warnings == artifact.warnings

    support = generator.supports(family, variant, params)
    assert support.supported is True
    assert support.reason is None
    mismatch = generator.supports("other", variant, params)
    assert mismatch.supported is False
    assert mismatch.reason


def test_generator_metadata_and_frozen_dictionaries() -> None:
    assert TWILL_DEFINITIONS == {
        "2/2": (4, 2, 2),
        "2/1": (3, 2, 1),
        "3/1": (4, 3, 1),
    }
    assert SATIN_DEFINITIONS == {"5-end": (5, 2), "8-end": (8, 3)}
    assert CONVENTION_NOTES
    assert DOMAIN_REVIEW_STATUS == "domain-review-pending"
    for family, variants in (
        ("plain", ("plain",)),
        ("basket", ("2/2",)),
        ("twill", ("2/2", "2/1", "3/1")),
        ("diamond", ("2/2", "2/1", "3/1")),
        ("herringbone", ("2/2", "2/1", "3/1")),
        ("satin", ("5-end", "8-end")),
    ):
        for variant in variants:
            generator = resolve_generator(family, variant)
            assert generator.family == family
            assert generator.variant == variant
            assert generator.version == "1.0"
            assert generator.limitations
            assert generator.convention_notes


def test_plain_generator_expansion_and_parameters() -> None:
    generator = PlainGenerator()
    artifact = generator.generate({}, Repeat(warp=2, weft=2), Repeat(warp=4, weft=4))
    assert artifact.matrix.to_rows() == ("1010", "0101", "1010", "0101")
    assert artifact.declared_repeat == Repeat(warp=2, weft=2)
    assert artifact.fundamental_repeat == Repeat(warp=2, weft=2)

    artifact = generator.generate({"colour_sequence": ["blue", "white"]}, Repeat(2, 2))
    assert artifact.matrix.to_rows() == ("10", "01")
    assert artifact.parameters == {"colour_sequence": ("blue", "white")}

    # A declared repeat larger than the structural period is valid when it is
    # a whole multiple of the fundamental period (D-03).
    artifact = generator.generate({}, Repeat(warp=4, weft=4))
    assert artifact.matrix.to_rows() == ("1010", "0101", "1010", "0101")
    assert artifact.declared_repeat == Repeat(warp=4, weft=4)
    assert artifact.fundamental_repeat == Repeat(warp=2, weft=2)

    assert generator.supports("plain", None, {}).supported
    assert generator.supports("plain", "plain", {}).supported
    assert not generator.supports("plain", "twill", {}).supported
    assert not generator.supports("basket", "plain", {}).supported


@pytest.mark.parametrize(
    ("repeat", "dimensions"),
    [
        (Repeat(warp=1, weft=1), None),
        (Repeat(warp=2, weft=3), None),
        (Repeat(warp=3, weft=2), None),
        (Repeat(warp=2, weft=2), Repeat(warp=3, weft=3)),
        (Repeat(warp=2, weft=2), Repeat(warp=4, weft=5)),
    ],
)
def test_plain_rejects_invalid_repeats_and_dimensions(
    repeat: Repeat, dimensions: Repeat | None
) -> None:
    _assert_invalid(
        PlainGenerator(),
        {},
        repeat,
        ErrorCode.PATTERN_INVALID_REPEAT,
        dimensions=dimensions,
    )


def test_plain_rejects_unknown_parameters() -> None:
    _assert_invalid(
        PlainGenerator(),
        {"balance": "2/2"},
        Repeat(warp=2, weft=2),
        ErrorCode.PATTERN_INVALID_PARAMETER,
    )


def test_basket_generator_reference_and_expansion() -> None:
    generator = BasketGenerator()
    artifact = generator.generate({}, Repeat(warp=4, weft=4))
    assert artifact.matrix.to_rows() == ("1100", "1100", "0011", "0011")
    assert artifact.fundamental_repeat == Repeat(warp=4, weft=4)

    artifact = generator.generate({}, Repeat(warp=8, weft=8), Repeat(warp=8, weft=8))
    assert artifact.fundamental_repeat == Repeat(warp=4, weft=4)
    assert artifact.declared_repeat == Repeat(warp=8, weft=8)
    assert artifact.matrix.rows == 8

    artifact = generator.generate(
        {"colour_sequence": ["blue", "white"]}, Repeat(warp=4, weft=4)
    )
    assert artifact.parameters == {"colour_sequence": ("blue", "white")}

    assert generator.supports("basket", "2/2", {}).supported
    assert not generator.supports("basket", "1/1", {}).supported
    assert not generator.supports("plain", "2/2", {}).supported


@pytest.mark.parametrize(
    ("repeat", "dimensions"),
    [
        (Repeat(warp=2, weft=2), None),
        (Repeat(warp=6, weft=4), None),
        (Repeat(warp=4, weft=6), None),
        (Repeat(warp=4, weft=4), Repeat(warp=6, weft=4)),
        (Repeat(warp=4, weft=4), Repeat(warp=4, weft=6)),
    ],
)
def test_basket_rejects_invalid_repeats_and_dimensions(
    repeat: Repeat, dimensions: Repeat | None
) -> None:
    _assert_invalid(
        BasketGenerator(),
        {},
        repeat,
        ErrorCode.PATTERN_INVALID_REPEAT,
        dimensions=dimensions,
    )


def test_basket_rejects_unknown_and_disallowed_parameters() -> None:
    _assert_invalid(
        BasketGenerator(),
        {"colour_repeat": ["blue"]},
        Repeat(warp=4, weft=4),
        ErrorCode.PATTERN_INVALID_PARAMETER,
    )
    _assert_invalid(
        BasketGenerator(),
        {"block": 3},
        Repeat(warp=4, weft=4),
        ErrorCode.PATTERN_INVALID_PARAMETER,
    )


def test_twill_generator_reference_directions_and_expansion() -> None:
    right = TwillGenerator("2/2")
    artifact = right.generate({}, Repeat(warp=4, weft=4))
    assert artifact.matrix.to_rows() == ("1100", "0110", "0011", "1001")
    assert artifact.parameters == {
        "direction": "right",
        "step": 1,
        "warp_over": 2,
        "weft_over": 2,
    }

    left = right.generate({"direction": "left"}, Repeat(warp=4, weft=4))
    assert left.matrix.to_rows() == ("1100", "1001", "0011", "0110")
    assert left.parameters["direction"] == "left"

    expanded = right.generate({}, Repeat(warp=4, weft=4), Repeat(warp=8, weft=8))
    assert expanded.declared_repeat == Repeat(warp=4, weft=4)
    assert expanded.fundamental_repeat == Repeat(warp=4, weft=4)
    assert expanded.matrix.rows == 8

    # D-11/D-03: a declared repeat larger than the twill period is accepted
    # only as a whole multiple of the period.
    wide_repeat = right.generate({}, Repeat(warp=8, weft=8))
    assert wide_repeat.declared_repeat == Repeat(warp=8, weft=8)
    assert wide_repeat.fundamental_repeat == Repeat(warp=4, weft=4)
    assert right.validate_parameters({}, Repeat(warp=8, weft=8)) == []

    two_one = TwillGenerator("2/1").generate(
        {}, Repeat(warp=6, weft=6)
    )
    assert two_one.fundamental_repeat == Repeat(warp=3, weft=3)
    assert two_one.parameters["warp_over"] == 2
    assert two_one.parameters["weft_over"] == 1

    three_one = TwillGenerator("3/1").generate({}, Repeat(warp=4, weft=4))
    assert three_one.parameters["warp_over"] == 3
    assert three_one.parameters["weft_over"] == 1

    assert right.supports("twill", "2/2", {}).supported
    assert not right.supports("twill", "2/1", {}).supported
    assert not right.supports("plain", "2/2", {}).supported
    with pytest.raises(ValueError, match="unknown twill variant"):
        TwillGenerator("4/4")


@pytest.mark.parametrize(
    ("variant", "repeat"),
    [
        ("2/2", Repeat(warp=3, weft=3)),
        ("2/2", Repeat(warp=6, weft=6)),
        ("2/1", Repeat(warp=4, weft=4)),
        ("3/1", Repeat(warp=6, weft=6)),
    ],
)
def test_twill_rejects_repeat_not_multiple_of_period(
    variant: str, repeat: Repeat
) -> None:
    _assert_invalid(
        TwillGenerator(variant),
        {},
        repeat,
        ErrorCode.PATTERN_INVALID_REPEAT,
    )


@pytest.mark.parametrize(
    "params",
    [
        {"balance": "2/2"},
        {"warp_over": 3},
        {"weft_over": 1},
        {"warp_over": True},
        {"weft_over": "2"},
        {"step": 2},
        {"step": "1"},
        {"step": True},
        {"direction": "up"},
        {"direction": 1},
    ],
)
def test_twill_rejects_invalid_parameters(params: dict[str, object]) -> None:
    _assert_invalid(
        TwillGenerator("2/2"),
        params,
        Repeat(warp=4, weft=4),
        ErrorCode.PATTERN_INVALID_PARAMETER,
    )


def test_twill_rejects_invalid_dimensions() -> None:
    _assert_invalid(
        TwillGenerator("2/2"),
        {},
        Repeat(warp=4, weft=4),
        ErrorCode.PATTERN_INVALID_REPEAT,
        dimensions=Repeat(warp=6, weft=8),
    )


def test_satin_generator_face_complement_and_variants() -> None:
    warp = SatinGenerator("5-end")
    artifact = warp.generate({"move": 2, "face": "warp"}, Repeat(warp=5, weft=5))
    assert artifact.matrix.to_rows() == (
        "01111",
        "11011",
        "11110",
        "10111",
        "11101",
    )
    for pick in range(5):
        assert artifact.matrix.row(pick).count(0) == 1
    for end in range(5):
        assert artifact.matrix.column(end).count(0) == 1

    weft = warp.generate({"move": 2, "face": "weft"}, Repeat(warp=5, weft=5))
    assert weft.matrix.to_rows() == tuple(
        row.translate(str.maketrans("01", "10")) for row in artifact.matrix.to_rows()
    )
    assert weft.parameters == {"face": "weft", "move": 2}

    default_face = warp.generate({"move": 2}, Repeat(warp=5, weft=5))
    assert default_face.parameters == {"face": "warp", "move": 2}

    eight = SatinGenerator("8-end").generate(
        {"move": 3, "face": "warp"}, Repeat(warp=8, weft=8)
    )
    assert eight.fundamental_repeat == Repeat(warp=8, weft=8)
    assert eight.matrix.row(0).count(0) == 1
    assert eight.matrix.column(0).count(0) == 1
    assert build_metadata(eight).max_linear.warp == 7
    assert build_metadata(eight).max_linear.weft == 1

    expanded = warp.generate(
        {"move": 2, "face": "warp"},
        Repeat(warp=5, weft=5),
        Repeat(warp=10, weft=10),
    )
    assert expanded.declared_repeat == Repeat(warp=5, weft=5)
    assert expanded.fundamental_repeat == Repeat(warp=5, weft=5)
    assert expanded.matrix.rows == 10

    assert warp.supports("satin", "5-end", {}).supported
    assert not warp.supports("satin", "8-end", {}).supported
    assert not warp.supports("twill", "5-end", {}).supported
    with pytest.raises(ValueError, match="unknown satin variant"):
        SatinGenerator("6-end")


@pytest.mark.parametrize(
    ("variant", "params", "repeat", "code"),
    [
        ("5-end", {"move": 3}, Repeat(5, 5), ErrorCode.PATTERN_INVALID_PARAMETER),
        ("8-end", {"move": 2}, Repeat(8, 8), ErrorCode.PATTERN_INVALID_PARAMETER),
        ("5-end", {"move": True}, Repeat(5, 5), ErrorCode.PATTERN_INVALID_PARAMETER),
        ("5-end", {"move": "2"}, Repeat(5, 5), ErrorCode.PATTERN_INVALID_PARAMETER),
        (
            "5-end",
            {"move": 2, "face": "diagonal"},
            Repeat(5, 5),
            ErrorCode.PATTERN_INVALID_PARAMETER,
        ),
        ("5-end", {"move": 2, "face": 1}, Repeat(5, 5), ErrorCode.PATTERN_INVALID_PARAMETER),
        ("5-end", {"move": 2, "block": 4}, Repeat(5, 5), ErrorCode.PATTERN_INVALID_PARAMETER),
        ("5-end", {"move": 2}, Repeat(6, 6), ErrorCode.PATTERN_INVALID_REPEAT),
        ("5-end", {"move": 2}, Repeat(5, 8), ErrorCode.PATTERN_INVALID_REPEAT),
        ("8-end", {"move": 3}, Repeat(5, 5), ErrorCode.PATTERN_INVALID_REPEAT),
        ("8-end", {"move": 3}, Repeat(16, 16), ErrorCode.PATTERN_INVALID_REPEAT),
    ],
)
def test_satin_rejects_invalid_parameters_and_repeats(
    variant: str,
    params: dict[str, object],
    repeat: Repeat,
    code: ErrorCode,
) -> None:
    _assert_invalid(SatinGenerator(variant), params, repeat, code)


def test_satin_rejects_invalid_dimensions() -> None:
    _assert_invalid(
        SatinGenerator("5-end"),
        {"move": 2, "face": "warp"},
        Repeat(warp=5, weft=5),
        ErrorCode.PATTERN_INVALID_REPEAT,
        dimensions=Repeat(warp=10, weft=12),
    )


def test_diamond_generator_reference_and_variants() -> None:
    generator = DiamondGenerator("2/2")
    base = {"base": "twill", "block": 4}
    artifact = generator.generate(base, Repeat(warp=8, weft=8))
    assert artifact.matrix.to_rows() == (
        "11000011",
        "01100110",
        "00111100",
        "10011001",
        "10011001",
        "00111100",
        "01100110",
        "11000011",
    )
    assert artifact.parameters == {
        "base": "twill",
        "block": 4,
        "direction": "right",
        "step": 1,
        "warp_over": 2,
        "weft_over": 2,
    }
    assert artifact.fundamental_repeat == Repeat(warp=8, weft=8)

    default_block = generator.generate({"base": "twill"}, Repeat(warp=8, weft=8))
    assert default_block.parameters["block"] == 4
    assert default_block.matrix == artifact.matrix

    expanded = generator.generate(base, Repeat(warp=16, weft=16))
    assert expanded.declared_repeat == Repeat(warp=16, weft=16)
    assert expanded.fundamental_repeat == Repeat(warp=8, weft=8)

    two_one = DiamondGenerator("2/1").generate(
        {"base": "twill"}, Repeat(warp=6, weft=6)
    )
    assert two_one.parameters["block"] == 3
    assert two_one.fundamental_repeat == Repeat(warp=6, weft=6)

    three_one = DiamondGenerator("3/1").generate(
        {"base": "twill"}, Repeat(warp=8, weft=8)
    )
    assert three_one.parameters["block"] == 4
    assert three_one.parameters["warp_over"] == 3

    assert generator.supports("diamond", "2/2", {}).supported
    assert not generator.supports("diamond", "2/1", {}).supported
    assert not generator.supports("twill", "2/2", {}).supported
    with pytest.raises(ValueError, match="unknown diamond variant"):
        DiamondGenerator("4/4")


@pytest.mark.parametrize(
    ("params", "repeat", "code"),
    [
        ({}, Repeat(8, 8), ErrorCode.PATTERN_INVALID_PARAMETER),
        ({"base": "twill", "block": 3}, Repeat(8, 8), ErrorCode.PATTERN_INVALID_PARAMETER),
        (
            {"base": "twill", "block": 4, "warp_over": 3},
            Repeat(8, 8),
            ErrorCode.PATTERN_INVALID_PARAMETER,
        ),
        ({"base": "jacquard"}, Repeat(8, 8), ErrorCode.PATTERN_INVALID_PARAMETER),
        ({"base": 1}, Repeat(8, 8), ErrorCode.PATTERN_INVALID_PARAMETER),
        (
            {"base": "twill", "block": 4, "extra": 1},
            Repeat(8, 8),
            ErrorCode.PATTERN_INVALID_PARAMETER,
        ),
        ({"base": "twill", "block": "4"}, Repeat(8, 8), ErrorCode.PATTERN_INVALID_PARAMETER),
        ({"base": "twill", "block": True}, Repeat(8, 8), ErrorCode.PATTERN_INVALID_PARAMETER),
        ({"base": "twill"}, Repeat(4, 4), ErrorCode.PATTERN_INVALID_REPEAT),
        ({"base": "twill"}, Repeat(8, 4), ErrorCode.PATTERN_INVALID_REPEAT),
        ({"base": "twill"}, Repeat(16, 4), ErrorCode.PATTERN_INVALID_REPEAT),
        ({"base": "twill"}, Repeat(12, 12), ErrorCode.PATTERN_INVALID_REPEAT),
    ],
)
def test_diamond_rejects_invalid_parameters_and_repeats(
    params: dict[str, object],
    repeat: Repeat,
    code: ErrorCode,
) -> None:
    _assert_invalid(DiamondGenerator("2/2"), params, repeat, code)


def test_diamond_rejects_invalid_dimensions() -> None:
    _assert_invalid(
        DiamondGenerator("2/2"),
        {"base": "twill"},
        Repeat(warp=8, weft=8),
        ErrorCode.PATTERN_INVALID_REPEAT,
        dimensions=Repeat(warp=16, weft=12),
    )


def test_herringbone_generator_reference_and_block_variants() -> None:
    generator = HerringboneGenerator("2/2")
    base = {"base": "twill", "block": 4}
    artifact = generator.generate(base, Repeat(warp=8, weft=4))
    assert artifact.matrix.to_rows() == (
        "11001100",
        "01101001",
        "00110011",
        "10010110",
    )
    assert artifact.parameters == {
        "base": "twill",
        "block": 4,
        "direction": "right",
        "step": 1,
        "warp_over": 2,
        "weft_over": 2,
    }
    assert artifact.fundamental_repeat == Repeat(warp=8, weft=4)

    default_block = generator.generate({"base": "twill"}, Repeat(warp=8, weft=4))
    assert default_block.parameters["block"] == 4
    assert default_block.matrix == artifact.matrix

    block_two = generator.generate(
        {"base": "twill", "block": 2}, Repeat(warp=4, weft=4)
    )
    assert block_two.parameters["block"] == 2
    assert block_two.matrix.rows == 4
    assert block_two.matrix.columns == 4

    flipped = generator.generate(
        {"base": "twill", "block": 4, "direction": "left"},
        Repeat(warp=8, weft=4),
    )
    assert flipped.parameters["direction"] == "left"
    assert flipped.matrix.to_rows() != artifact.matrix.to_rows()

    expanded = generator.generate(base, Repeat(warp=8, weft=8))
    assert expanded.fundamental_repeat == Repeat(warp=8, weft=4)
    assert expanded.declared_repeat == Repeat(warp=8, weft=8)

    three_one = HerringboneGenerator("3/1").generate(
        {"base": "twill", "block": 4}, Repeat(warp=8, weft=4)
    )
    assert three_one.parameters["warp_over"] == 3

    assert generator.supports("herringbone", "2/2", {}).supported
    assert not generator.supports("herringbone", "2/1", {}).supported
    assert not generator.supports("twill", "2/2", {}).supported
    with pytest.raises(ValueError, match="unknown herringbone variant"):
        HerringboneGenerator("4/4")


@pytest.mark.parametrize(
    ("variant", "params", "repeat", "code"),
    [
        ("2/2", {}, Repeat(8, 4), ErrorCode.PATTERN_INVALID_PARAMETER),
        ("2/2", {"base": "twill", "block": 0}, Repeat(8, 4), ErrorCode.PATTERN_INVALID_PARAMETER),
        ("2/2", {"base": "twill", "block": -2}, Repeat(8, 4), ErrorCode.PATTERN_INVALID_PARAMETER),
        ("2/2", {"base": "twill", "block": "4"}, Repeat(8, 4), ErrorCode.PATTERN_INVALID_PARAMETER),
        (
            "2/2",
            {"base": "twill", "block": True},
            Repeat(8, 4),
            ErrorCode.PATTERN_INVALID_PARAMETER,
        ),
        ("2/2", {"base": "jacquard"}, Repeat(8, 4), ErrorCode.PATTERN_INVALID_PARAMETER),
        (
            "2/2",
            {"base": "twill", "block": 4, "extra": 1},
            Repeat(8, 4),
            ErrorCode.PATTERN_INVALID_PARAMETER,
        ),
        (
            "2/2",
            {"base": "twill", "block": 4, "direction": "up"},
            Repeat(8, 4),
            ErrorCode.PATTERN_INVALID_PARAMETER,
        ),
        ("2/2", {"base": "twill", "block": 4}, Repeat(4, 4), ErrorCode.PATTERN_INVALID_REPEAT),
        ("2/2", {"base": "twill", "block": 4}, Repeat(8, 3), ErrorCode.PATTERN_INVALID_REPEAT),
        ("2/2", {"base": "twill", "block": 3}, Repeat(8, 4), ErrorCode.PATTERN_INVALID_REPEAT),
        ("2/1", {"base": "twill", "block": 4}, Repeat(8, 4), ErrorCode.PATTERN_INVALID_REPEAT),
    ],
)
def test_herringbone_rejects_invalid_parameters_and_repeats(
    variant: str,
    params: dict[str, object],
    repeat: Repeat,
    code: ErrorCode,
) -> None:
    _assert_invalid(HerringboneGenerator(variant), params, repeat, code)


def test_herringbone_rejects_invalid_dimensions() -> None:
    _assert_invalid(
        HerringboneGenerator("2/2"),
        {"base": "twill", "block": 4},
        Repeat(warp=8, weft=4),
        ErrorCode.PATTERN_INVALID_REPEAT,
        dimensions=Repeat(warp=8, weft=6),
    )


def test_pattern_limits_defaults_and_checks() -> None:
    assert PatternLimits(
        max_repeat_warp=256,
        max_repeat_weft=256,
        max_dimension_warp=256,
        max_dimension_weft=256,
        max_transformations=16,
    ) == DEFAULT_LIMITS
    limits = PatternLimits()
    limits.check_repeat(Repeat(warp=256, weft=256))
    limits.check_dimensions(Repeat(warp=256, weft=256))
    with pytest.raises(PatternError) as excinfo:
        limits.check_repeat(Repeat(warp=257, weft=256))
    assert excinfo.value.code == ErrorCode.PATTERN_LIMIT_EXCEEDED
    assert excinfo.value.expected == ("<= 256x256",)
    assert excinfo.value.actual == "257x256"
    with pytest.raises(PatternError) as excinfo:
        limits.check_dimensions(Repeat(warp=256, weft=257))
    assert excinfo.value.code == ErrorCode.PATTERN_LIMIT_EXCEEDED
    assert excinfo.value.expected == ("<= 256x256",)
    assert excinfo.value.actual == "256x257"
    for field in (
        "max_repeat_warp",
        "max_repeat_weft",
        "max_dimension_warp",
        "max_dimension_weft",
        "max_transformations",
    ):
        with pytest.raises(ValueError, match=field):
            PatternLimits(**{field: 0})
        with pytest.raises(ValueError, match=field):
            PatternLimits(**{field: -1})


def test_generators_enforce_custom_limits() -> None:
    repeat_limited = PatternLimits(
        max_repeat_warp=4,
        max_repeat_weft=4,
        max_dimension_warp=8,
        max_dimension_weft=8,
    )
    _assert_invalid(
        PlainGenerator(),
        {},
        Repeat(warp=6, weft=6),
        ErrorCode.PATTERN_LIMIT_EXCEEDED,
        limits=repeat_limited,
    )

    dimension_limited = PatternLimits(
        max_repeat_warp=4,
        max_repeat_weft=4,
        max_dimension_warp=4,
        max_dimension_weft=8,
    )
    _assert_invalid(
        PlainGenerator(),
        {},
        Repeat(warp=2, weft=2),
        ErrorCode.PATTERN_LIMIT_EXCEEDED,
        dimensions=Repeat(warp=8, weft=4),
        limits=dimension_limited,
    )
    _assert_invalid(
        TwillGenerator("2/2"),
        {},
        Repeat(warp=4, weft=4),
        ErrorCode.PATTERN_LIMIT_EXCEEDED,
        dimensions=Repeat(warp=8, weft=8),
        limits=dimension_limited,
    )
