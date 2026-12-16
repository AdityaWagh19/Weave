from __future__ import annotations

import pytest
from weave_domain.diagnostics import ErrorCode
from weave_dsl import validate_source

BASE = '''weave "semantics" version "1.0" {
  yarn warp { material: cotton colours: [blue, white] }
  yarn weft { material: cotton colours: [blue] }
  structure twill {
    repeat: 4x4
    warp_over: 2
    weft_over: 2
    step: 1
  }
}'''


def _codes(source: str) -> set[ErrorCode]:
    result = validate_source(source)
    return {diagnostic.code for diagnostic in result.report.diagnostics}


def test_baseline_is_valid() -> None:
    assert validate_source(BASE).ok


def test_unknown_palette_colour_is_rejected() -> None:
    source = BASE.replace("colours: [blue, white]", "colours: [blue, mauve]")
    assert ErrorCode.DSL_SEMANTIC_INVALID_VALUE in _codes(source)


def test_colour_sequence_must_reference_declared_colours() -> None:
    source = BASE.replace(
        "colours: [blue, white]",
        "colours: [blue, white] colour_repeat: [blue, red]",
    )
    assert ErrorCode.DSL_SEMANTIC_INVALID_VALUE in _codes(source)


def test_colour_sequence_length_must_compose_with_repeat() -> None:
    source = BASE.replace(
        "colours: [blue, white]",
        "colours: [blue, white] colour_repeat: [blue, white, blue]",
    )
    assert ErrorCode.DSL_SEMANTIC_INVALID_REPEAT in _codes(source)


def test_satin_repeat_must_be_square_and_supported() -> None:
    source = BASE.replace(
        '''structure twill {
    repeat: 4x4
    warp_over: 2
    weft_over: 2
    step: 1
  }''',
        '''structure satin {
    repeat: 6x6
    move: 2
    face: warp
  }''',
    )
    assert ErrorCode.DSL_SEMANTIC_INVALID_REPEAT in _codes(source)


def test_satin_variant_must_match_repeat() -> None:
    source = BASE.replace(
        '''structure twill {
    repeat: 4x4
    warp_over: 2
    weft_over: 2
    step: 1
  }''',
        '''structure satin {
    variant: "8-end"
    repeat: 5x5
    move: 2
    face: warp
  }''',
    )
    assert ErrorCode.DSL_SEMANTIC_INVALID_REPEAT in _codes(source)


def test_required_structure_fields_are_reported() -> None:
    source = BASE.replace("    warp_over: 2\n", "")
    assert ErrorCode.DSL_SEMANTIC_MISSING_FIELD in _codes(source)


def test_twill_variant_must_match_float_counts() -> None:
    source = BASE.replace("warp_over: 2", "warp_over: 3")
    assert ErrorCode.DSL_SEMANTIC_INVALID_VALUE in _codes(source)


def test_derived_structure_requires_twill_base() -> None:
    source = BASE.replace(
        '''structure twill {
    repeat: 4x4
    warp_over: 2
    weft_over: 2
    step: 1
  }''',
        '''structure diamond {
    base: jacquard
    variant: "2/2"
    repeat: 8x8
  }''',
    )
    assert ErrorCode.DSL_SEMANTIC_INVALID_VALUE in _codes(source)


@pytest.mark.parametrize(
    "loom,expected_code,valid",
    [
        ("loom dobby { shafts: auto treadles: 0 }", None, True),
        ("loom dobby { shafts: 1 }", ErrorCode.DSL_SEMANTIC_INVALID_VALUE, False),
        ("loom dobby { shafts: 25 }", ErrorCode.DSL_SEMANTIC_INVALID_VALUE, False),
        ("loom dobby { treadles: 25 }", ErrorCode.DSL_SEMANTIC_INVALID_VALUE, False),
        ("loom dobby { profile: mystery }", ErrorCode.DSL_SEMANTIC_INVALID_VALUE, False),
        ('loom dobby { profile: "r1-default" shafts: 8 treadles: 8 }', None, True),
        ("loom dobby { reed_width: 100 cm }", None, True),
        ("loom dobby { reed_width: 100 mm }", ErrorCode.DSL_SYNTAX_UNEXPECTED_TOKEN, False),
        ("loom dobby { reed_width: 100 }", ErrorCode.DSL_TYPE_EXPECTED_IDENTIFIER, False),
    ],
)
def test_loom_target_validation(
    loom: str,
    expected_code: ErrorCode | None,
    valid: bool,
) -> None:
    source = f"{BASE[:-1]}\n  {loom}\n}}"
    result = validate_source(source)
    assert result.ok is valid
    if expected_code is not None:
        assert expected_code in {diagnostic.code for diagnostic in result.report.diagnostics}


def test_constraint_conflict_is_reported() -> None:
    source = BASE[:-1] + '''
  constraints { max_shafts: 16 }
  loom dobby { shafts: 8 }
}'''
    codes = _codes(source)
    assert ErrorCode.DSL_CONFLICT_CONSTRAINTS in codes


def test_shaft_and_treadle_constraint_bounds() -> None:
    for body, valid in (
        ("max_treadles: 0", True),
        ("max_treadles: 24", True),
        ("max_treadles: 25", False),
        ("max_shafts: 2", True),
        ("max_shafts: 24", True),
        ("max_shafts: 1", False),
        ("max_shafts: 25", False),
    ):
        source = BASE[:-1] + f"\n  constraints {{ {body} }}\n}}"
        assert validate_source(source).ok is valid, body


def test_density_units_are_frozen_to_metric_units() -> None:
    source = BASE.replace(
        "material: cotton colours: [blue, white]",
        "material: cotton colours: [blue, white] density: 24 ends_per_cm",
    )
    assert validate_source(source).ok
    wrong_system = source.replace("ends_per_cm", "picks_per_cm")
    assert ErrorCode.DSL_SEMANTIC_INVALID_VALUE in _codes(wrong_system)
    for unsupported in ("ends_per_inch", "picks_per_inch", "tex", "denier"):
        bad = source.replace("ends_per_cm", unsupported)
        result = validate_source(bad)
        assert not result.ok, unsupported


def test_reed_width_requires_centimetres() -> None:
    for quantity, valid in (("100 cm", True), ("100 mm", False), ("100", False)):
        source = BASE[:-1] + f"\n  loom dobby {{ reed_width: {quantity} }}\n}}"
        assert validate_source(source).ok is valid, quantity
