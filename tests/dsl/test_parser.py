from __future__ import annotations

import pytest
from weave_domain.diagnostics import ErrorCode, Stage
from weave_dsl import (
    BooleanValue,
    DimensionValue,
    IdentifierValue,
    QuantityValue,
    StringValue,
    parse,
    validate_source,
)

VALID = '''weave "Blue_White_Twill" version "1.0" {
  // warp yarn
  yarn warp {
    material: cotton
    colours: [blue, white]
    colour_repeat: [blue, white]
    density: 24 ends_per_cm
  }

  yarn weft {
    material: cotton
    colours: [blue]
    density: 20 picks_per_cm
  }

  structure twill {
    repeat: 4x4
    dimensions: 8x8
    step: 1
    warp_over: 2
    weft_over: 2
    direction: right
  }

  /* typed constraints */
  constraints {
    max_float_warp: 4 crossings
    max_float_weft: 4 crossings
    symmetry: none
    require_periodic_repeat: true
  }

  loom dobby {
    profile: auto
    shafts: auto
    treadles: auto
  }

  metadata {
    notes: "R1 reference example; domain review required"
  }
}'''


def test_valid_program_parses_and_checks() -> None:
    result = validate_source(VALID)
    assert result.ok
    assert result.program is not None
    program = result.program
    assert program.design_id == "Blue_White_Twill"
    assert program.grammar_version == "1.0"

    warp = program.yarn("warp")
    assert warp is not None
    assert isinstance(warp.fields[0].value, IdentifierValue)
    assert warp.fields[0].value.name == "cotton"
    assert isinstance(warp.fields[3].value, QuantityValue)
    assert warp.fields[3].value.quantity.amount == 24
    assert warp.fields[3].value.quantity.unit == "ends_per_cm"

    structure = program.structure()
    assert structure is not None
    assert structure.family == "twill"
    assert isinstance(structure.fields[0].value, DimensionValue)
    assert structure.fields[0].value.dimension.warp == 4

    constraints = program.constraints()
    assert constraints is not None
    periodic = next(
        field for field in constraints.fields if field.name == "require_periodic_repeat"
    )
    assert isinstance(periodic.value, BooleanValue)
    assert periodic.value.flag is True

    metadata = program.metadata()
    assert metadata is not None
    assert isinstance(metadata.fields[0].value, StringValue)
    assert "domain review" in metadata.fields[0].value.text


def test_parse_details_and_spans() -> None:
    program = parse(VALID)
    assert program.span.start.line == 1
    assert program.span.start.column == 1
    structure = program.structure()
    assert structure is not None
    assert structure.span.start.line == 16
    field = structure.fields[0]
    assert field.name == "repeat"
    assert field.span.start.line == 17


def test_comments_are_ignored() -> None:
    source = '''weave "Comments" version "1.0" { // header
  yarn warp { material: cotton } /* inline */
  yarn weft { material: cotton }
  structure plain { repeat: 2x2 } // trailing
}'''
    assert validate_source(source).ok


def test_unknown_field_is_a_semantic_error() -> None:
    source = '''weave "Bad" version "1.0" {
  yarn warp { material: cotton }
  yarn weft { material: cotton }
  structure twill {
    repeat: 8x8
    step: 2
    balance: "2/2"
  }
}'''
    result = validate_source(source)
    assert not result.ok
    matching = [
        diagnostic
        for diagnostic in result.report.diagnostics
        if diagnostic.code == ErrorCode.DSL_SEMANTIC_UNKNOWN_FIELD
    ]
    assert matching
    assert matching[0].actual == "balance"
    assert "warp_over" in matching[0].expected
    assert matching[0].stage == Stage.SEMANTIC


def test_unknown_structure_family_is_rejected() -> None:
    source = '''weave "Unknown" version "1.0" {
  yarn warp { material: cotton }
  yarn weft { material: cotton }
  structure jacquard { repeat: 4x4 }
}'''
    result = validate_source(source)
    codes = {diagnostic.code for diagnostic in result.report.diagnostics}
    assert ErrorCode.DSL_SEMANTIC_UNKNOWN_STRUCTURE in codes


def test_unsupported_version_is_rejected() -> None:
    source = VALID.replace('version "1.0"', 'version "2.0"')
    result = validate_source(source)
    codes = {diagnostic.code for diagnostic in result.report.diagnostics}
    assert ErrorCode.DSL_VERSION_UNSUPPORTED in codes


def test_minor_version_is_accepted() -> None:
    source = VALID.replace('version "1.0"', 'version "1.1"')
    assert validate_source(source).ok


def test_unknown_metadata_field_is_rejected() -> None:
    source = VALID.replace('notes: "R1 reference example; domain review required"', "secret: 1")
    result = validate_source(source)
    matching = [
        diagnostic
        for diagnostic in result.report.diagnostics
        if diagnostic.code == ErrorCode.DSL_SEMANTIC_UNKNOWN_FIELD
    ]
    assert matching
    assert matching[0].actual == "secret"


def test_generated_dimensions_must_be_whole_multiples() -> None:
    source = VALID.replace("dimensions: 8x8", "dimensions: 6x8")
    result = validate_source(source)
    codes = {diagnostic.code for diagnostic in result.report.diagnostics}
    assert ErrorCode.DSL_SEMANTIC_INVALID_REPEAT in codes


def test_duplicate_declarations_are_rejected() -> None:
    source = VALID.replace(
        "  metadata {",
        '  structure plain { repeat: 2x2 }\n\n  metadata {',
    )
    result = validate_source(source)
    codes = {diagnostic.code for diagnostic in result.report.diagnostics}
    assert ErrorCode.DSL_SEMANTIC_DUPLICATE_DECLARATION in codes


def test_missing_yarn_and_structure_are_reported() -> None:
    source = 'weave "Empty" version "1.0" { }'
    result = validate_source(source)
    missing = [
        diagnostic
        for diagnostic in result.report.diagnostics
        if diagnostic.code == ErrorCode.DSL_SEMANTIC_MISSING_DECLARATION
    ]
    assert len(missing) == 3


def test_unitless_density_is_rejected() -> None:
    source = VALID.replace("density: 24 ends_per_cm", "density: 24")
    result = validate_source(source)
    codes = {diagnostic.code for diagnostic in result.report.diagnostics}
    assert ErrorCode.DSL_TYPE_EXPECTED_IDENTIFIER in codes


def test_float_limits_require_crossings() -> None:
    source = VALID.replace("max_float_warp: 4 crossings", "max_float_warp: 4")
    result = validate_source(source)
    codes = {diagnostic.code for diagnostic in result.report.diagnostics}
    assert ErrorCode.DSL_TYPE_EXPECTED_IDENTIFIER in codes

    source = VALID.replace("max_float_warp: 4 crossings", "max_float_warp: 4 ends_per_cm")
    result = validate_source(source)
    codes = {diagnostic.code for diagnostic in result.report.diagnostics}
    assert ErrorCode.DSL_SEMANTIC_INVALID_VALUE in codes


def test_symmetry_must_be_the_typed_enum() -> None:
    source = VALID.replace("symmetry: none", "symmetry: false")
    result = validate_source(source)
    matching = [
        diagnostic
        for diagnostic in result.report.diagnostics
        if diagnostic.actual == "false" or diagnostic.message.startswith("Field 'symmetry'")
    ]
    assert matching
    assert ErrorCode.DSL_TYPE_EXPECTED_IDENTIFIER in {
        diagnostic.code for diagnostic in result.report.diagnostics
    }


def test_transforms_parse_and_validate() -> None:
    source = VALID.replace(
        "  metadata {",
        "  transform {\n"
        "    tile: 2x2\n"
        "    mirror: vertical\n"
        "    rotate: 90\n"
        "    reverse: both\n"
        "    offset: 1x1\n"
        "  }\n\n  metadata {",
    )
    result = validate_source(source)
    assert result.ok
    transforms = result.program.transforms() if result.program else None
    assert transforms is not None
    assert [operation.name for operation in transforms.operations] == [
        "tile",
        "mirror",
        "rotate",
        "reverse",
        "offset",
    ]


def test_unknown_transform_is_rejected() -> None:
    source = VALID.replace("  metadata {", "  transform { shear: 1 }\n\n  metadata {")
    result = validate_source(source)
    codes = {diagnostic.code for diagnostic in result.report.diagnostics}
    assert ErrorCode.DSL_SEMANTIC_UNKNOWN_TRANSFORM in codes


def test_uppercase_keyword_is_a_syntax_error() -> None:
    source = VALID.replace("weave \"", "Weave \"", 1)
    result = validate_source(source)
    assert not result.ok
    assert result.program is None
    assert result.report.diagnostics[0].stage in {Stage.LEXICAL, Stage.SYNTAX}


def test_string_escapes_are_decoded() -> None:
    source = VALID.replace(
        'notes: "R1 reference example; domain review required"',
        'notes: "line\\nA\\u0042"',
    )
    result = validate_source(source)
    assert result.ok
    metadata = result.program.metadata() if result.program else None
    assert metadata is not None
    assert isinstance(metadata.fields[0].value, StringValue)
    assert metadata.fields[0].value.text == "line\nAB"


def test_dimension_must_be_a_single_token() -> None:
    source = VALID.replace("repeat: 4x4", "repeat: 4 x 4")
    result = validate_source(source)
    assert not result.ok
    assert result.program is None


def test_repeat_must_be_positive() -> None:
    source = VALID.replace("repeat: 4x4", "repeat: 0x4")
    result = validate_source(source)
    codes = {diagnostic.code for diagnostic in result.report.diagnostics}
    assert ErrorCode.DSL_SEMANTIC_INVALID_REPEAT in codes


def test_duplicate_field_is_rejected() -> None:
    source = VALID.replace("step: 1\n    warp_over: 2", "step: 1\n    step: 2\n    warp_over: 2")
    result = validate_source(source)
    codes = {diagnostic.code for diagnostic in result.report.diagnostics}
    assert ErrorCode.DSL_SEMANTIC_DUPLICATE_FIELD in codes


def test_tree_structure_is_typed() -> None:
    program = parse(VALID)
    assert isinstance(program.declarations, tuple)
    assert all(hasattr(declaration, "span") for declaration in program.declarations)


@pytest.mark.parametrize(
    "source",
    [
        (
            'weave "Minimal" version "1.0" { '
            "yarn warp {} yarn weft {} structure plain { repeat: 2x2 } }"
        ),
        (
            'weave "X" version "1.0" { '
            "yarn warp { material: cotton } "
            "yarn weft { material: cotton } "
            "structure plain { repeat: 2x2 } "
            'metadata { notes: "ok" } }'
        ),
    ],
)
def test_small_programs_are_accepted(source: str) -> None:
    assert validate_source(source).ok


def test_empty_design_id_is_rejected() -> None:
    source = 'weave "" version "1.0" { yarn warp {} yarn weft {} structure plain { repeat: 2x2 } }'
    result = validate_source(source)
    assert not result.ok
    assert any(
        "design identifier" in diagnostic.message
        for diagnostic in result.report.diagnostics
    )
