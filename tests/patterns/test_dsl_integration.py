from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from weave_compiler import compile_file, compile_source
from weave_domain import Repeat
from weave_domain.diagnostics import ErrorCode
from weave_dsl import validate_source
from weave_patterns import PatternArtifact, generate_pattern

GOLDEN = Path(__file__).resolve().parents[1] / "golden"

EXPECTED_GOLDEN = {
    "plain-2x2": {
        "ir_hash": "bd73fd653a39f31684592ad73372b4b566349b10f8d85ed9c6b668c22df76033",
        "pattern_id": "pat_185e323dfb2e353670e30e3d",
        "artifact_hash": (
            "185e323dfb2e353670e30e3d0d3ca396fbf03761904bcfe8bf53ae5b64c56d81"
        ),
        "matrix": ("10", "01"),
        "repeat": {"warp": 2, "weft": 2},
        "dimensions": {"warp": 2, "weft": 2},
        "fundamental_repeat": {"warp": 2, "weft": 2},
        "parameters": {},
        "transformations": [],
        "yarn_systems": {
            "warp": {
                "material": "cotton",
                "colours": ["blue", "white"],
                "colour_repeat": ["blue", "white"],
                "repeat_sequence": [],
                "density": {"amount": 24, "unit": "ends_per_cm"},
            },
            "weft": {
                "material": "cotton",
                "colours": ["white"],
                "colour_repeat": [],
                "repeat_sequence": [],
                "density": {"amount": 20, "unit": "picks_per_cm"},
            },
        },
    },
    "twill-22": {
        "ir_hash": "864fc71096ce55c5523a47f649dc61c566f6d318ee5d8fc421f945fb36fbdc98",
        "pattern_id": "pat_51058972f76564f65584d384",
        "artifact_hash": (
            "51058972f76564f65584d384ca79dce71ccfe7ec15a82a263c688da22930439c"
        ),
        "matrix": (
            "10011001",
            "00110011",
            "01100110",
            "11001100",
            "10011001",
            "00110011",
            "01100110",
            "11001100",
        ),
        "repeat": {"warp": 4, "weft": 4},
        "dimensions": {"warp": 8, "weft": 8},
        "fundamental_repeat": {"warp": 4, "weft": 4},
        "parameters": {
            "direction": "right",
            "step": 1,
            "warp_over": 2,
            "weft_over": 2,
        },
        "transformations": [{"operation": "rotate", "value": 90}],
        "yarn_systems": {
            "warp": {
                "material": "cotton",
                "colours": ["#778899"],
                "colour_repeat": [],
                "repeat_sequence": [],
                "density": {"amount": 22, "unit": "ends_per_cm"},
            },
            "weft": {
                "material": "cotton",
                "colours": ["#112233", "#445566"],
                "colour_repeat": [],
                "repeat_sequence": [],
                "density": {"amount": 24, "unit": "picks_per_cm"},
            },
        },
    },
    "satin-5": {
        "ir_hash": "171c62c24d12a1e8ee27be2f7a290d1137f47165c542709f0583a466318432e7",
        "pattern_id": "pat_05b4c192d02e59a3895e4e49",
        "artifact_hash": (
            "05b4c192d02e59a3895e4e49980f2106a136250ed2b9e635dc47a37bd93afa1b"
        ),
        "matrix": ("01111", "11011", "11110", "10111", "11101"),
        "repeat": {"warp": 5, "weft": 5},
        "dimensions": {"warp": 5, "weft": 5},
        "fundamental_repeat": {"warp": 5, "weft": 5},
        "parameters": {"face": "warp", "move": 2},
        "transformations": [],
        "yarn_systems": {
            "warp": {
                "material": "silk",
                "colours": ["gold"],
                "colour_repeat": [],
                "repeat_sequence": [],
                "density": {"amount": 30, "unit": "ends_per_cm"},
            },
            "weft": {
                "material": "silk",
                "colours": ["gold"],
                "colour_repeat": [],
                "repeat_sequence": [],
                "density": {"amount": 28, "unit": "picks_per_cm"},
            },
        },
    },
    "diamond-8x8": {
        "ir_hash": "fc1e7ce590734fdf8f3a0ddc8d05f9343e5ac626eda08f298cdb6941f2a5c5e4",
        "pattern_id": "pat_e4a46b36120cbfd6aa38419e",
        "artifact_hash": (
            "e4a46b36120cbfd6aa38419e3bc3936c61e2dcb802e503c1e06f8ad107e39267"
        ),
        "matrix": (
            "11000011",
            "01100110",
            "00111100",
            "10011001",
            "10011001",
            "00111100",
            "01100110",
            "11000011",
        ),
        "repeat": {"warp": 8, "weft": 8},
        "dimensions": {"warp": 8, "weft": 8},
        "fundamental_repeat": {"warp": 8, "weft": 8},
        "parameters": {
            "base": "twill",
            "block": 4,
            "direction": "right",
            "step": 1,
            "warp_over": 2,
            "weft_over": 2,
        },
        "transformations": [],
        "yarn_systems": {
            "warp": {
                "material": "wool",
                "colours": ["grey"],
                "colour_repeat": [],
                "repeat_sequence": [],
                "density": {"amount": 18, "unit": "ends_per_cm"},
            },
            "weft": {
                "material": "wool",
                "colours": ["grey"],
                "colour_repeat": [],
                "repeat_sequence": [],
                "density": {"amount": 16, "unit": "picks_per_cm"},
            },
        },
    },
    "herringbone-8x4": {
        "ir_hash": "a82673022e467a6d5c665f6a42dc03615efceeaa65ff419fca3122777d3d8736",
        "pattern_id": "pat_212603f707d52fc7fe80d5f1",
        "artifact_hash": (
            "212603f707d52fc7fe80d5f1ad2e1e7d5730c9647b58f887ba8eee6b9d010847"
        ),
        "matrix": (
            "11001100",
            "01101001",
            "00110011",
            "10010110",
        ),
        "repeat": {"warp": 8, "weft": 4},
        "dimensions": {"warp": 8, "weft": 4},
        "fundamental_repeat": {"warp": 8, "weft": 4},
        "parameters": {
            "base": "twill",
            "block": 4,
            "direction": "right",
            "step": 1,
            "warp_over": 2,
            "weft_over": 2,
        },
        "transformations": [],
        "yarn_systems": {
            "warp": {
                "material": "wool",
                "colours": ["navy"],
                "colour_repeat": [],
                "repeat_sequence": [],
                "density": {"amount": 18, "unit": "ends_per_cm"},
            },
            "weft": {
                "material": "wool",
                "colours": ["navy"],
                "colour_repeat": [],
                "repeat_sequence": [],
                "density": {"amount": 16, "unit": "picks_per_cm"},
            },
        },
    },
}


def _source(body: str) -> str:
    return f'''weave "p2" version "1.0" {{
  yarn warp {{ material: cotton colours: [blue, white] }}
  yarn weft {{ material: cotton colours: [white] }}
{body}
}}'''


def _codes(source: str) -> set[ErrorCode]:
    result = validate_source(source)
    return {diagnostic.code for diagnostic in result.report.diagnostics}


@pytest.mark.parametrize(
    "name", sorted(EXPECTED_GOLDEN), ids=sorted(EXPECTED_GOLDEN)
)
def test_golden_dsl_generates_expected_artifact(name: str) -> None:
    expected: dict[str, Any] = EXPECTED_GOLDEN[name]
    compiled = compile_file(GOLDEN / "dsl" / f"{name}.weave")
    assert compiled.ok and compiled.ir is not None
    assert compiled.ir.content_hash() == expected["ir_hash"]

    artifact = generate_pattern(compiled.ir)
    assert artifact.ir_hash == expected["ir_hash"]
    assert artifact.pattern_id == expected["pattern_id"]
    assert artifact.artifact_hash() == expected["artifact_hash"]
    assert artifact.matrix.to_rows() == expected["matrix"]
    assert artifact.declared_repeat.as_dict() == expected["repeat"]
    assert artifact.dimensions.as_dict() == expected["dimensions"]
    assert artifact.fundamental_repeat.as_dict() == expected["fundamental_repeat"]
    assert dict(artifact.parameters) == expected["parameters"]
    assert [step.to_document() for step in artifact.transformations] == expected[
        "transformations"
    ]
    assert {
        yarn.system: yarn.to_document() for yarn in artifact.yarn_systems
    } == expected["yarn_systems"]
    assert artifact.warnings == ()
    assert artifact.verify() is True

    document = artifact.to_document()
    assert PatternArtifact.from_document(document) == artifact
    assert artifact.canonical_json() == PatternArtifact.from_document(
        artifact.to_document()
    ).canonical_json()


def test_golden_twill_rotation_swaps_yarn_systems_and_units() -> None:
    compiled = compile_file(GOLDEN / "dsl" / "twill-22.weave")
    assert compiled.ok and compiled.ir is not None
    ir_warp = compiled.ir.yarn_systems["warp"]
    ir_weft = compiled.ir.yarn_systems["weft"]
    assert ir_warp.colours == ("#112233", "#445566")
    assert ir_weft.colours == ("#778899",)
    assert ir_warp.density == {"amount": 24, "unit": "ends_per_cm"}
    assert ir_weft.density == {"amount": 22, "unit": "picks_per_cm"}

    artifact = generate_pattern(compiled.ir)
    yarns = {yarn.system: yarn for yarn in artifact.yarn_systems}
    # A clockwise 90 degree rotation maps old weft picks onto new warp ends
    # and old warp ends onto new weft picks, converting density units.
    assert yarns["warp"].colours == ir_weft.colours
    assert yarns["weft"].colours == ir_warp.colours
    assert dict(yarns["warp"].density) == {"amount": 22, "unit": "ends_per_cm"}
    assert dict(yarns["weft"].density) == {"amount": 24, "unit": "picks_per_cm"}
    assert artifact.transformations[0].operation == "rotate"
    assert artifact.transformations[0].value == 90


@pytest.mark.parametrize(
    ("body", "valid", "code"),
    [
        ("structure plain { repeat: 2x2 }", True, None),
        ("structure plain { repeat: 3x3 }", False, ErrorCode.DSL_SEMANTIC_INVALID_REPEAT),
        ("structure basket { repeat: 4x4 }", True, None),
        ("structure basket { repeat: 8x8 }", True, None),
        ("structure basket { repeat: 6x6 }", False, ErrorCode.DSL_SEMANTIC_INVALID_REPEAT),
        (
            'structure twill { variant: "2/2" repeat: 4x4 warp_over: 2 weft_over: 2 }',
            True,
            None,
        ),
        (
            'structure twill { variant: "2/2" repeat: 8x8 warp_over: 2 weft_over: 2 }',
            True,
            None,
        ),
        (
            'structure twill { variant: "2/2" repeat: 6x6 warp_over: 2 weft_over: 2 }',
            False,
            ErrorCode.DSL_SEMANTIC_INVALID_REPEAT,
        ),
        (
            'structure twill { variant: "2/1" repeat: 6x6 warp_over: 2 weft_over: 1 }',
            True,
            None,
        ),
        (
            'structure twill { variant: "2/1" repeat: 4x4 warp_over: 2 weft_over: 1 }',
            False,
            ErrorCode.DSL_SEMANTIC_INVALID_REPEAT,
        ),
        (
            'structure twill { variant: "3/1" repeat: 8x8 warp_over: 3 weft_over: 1 }',
            True,
            None,
        ),
        (
            'structure diamond { base: twill variant: "2/2" repeat: 8x8 }',
            True,
            None,
        ),
        (
            'structure diamond { base: twill variant: "2/2" repeat: 16x16 }',
            True,
            None,
        ),
        (
            'structure diamond { base: twill variant: "2/2" repeat: 12x12 }',
            False,
            ErrorCode.DSL_SEMANTIC_INVALID_REPEAT,
        ),
        (
            'structure diamond { base: twill variant: "2/2" repeat: 8x8 block: 3 }',
            False,
            ErrorCode.DSL_SEMANTIC_INVALID_VALUE,
        ),
        (
            'structure diamond { base: twill variant: "2/1" repeat: 6x6 }',
            True,
            None,
        ),
        (
            'structure herringbone { base: twill variant: "2/2" repeat: 8x4 block: 4 }',
            True,
            None,
        ),
        (
            'structure herringbone { base: twill variant: "2/2" repeat: 8x3 block: 4 }',
            False,
            ErrorCode.DSL_SEMANTIC_INVALID_REPEAT,
        ),
        (
            'structure herringbone { base: twill variant: "2/2" repeat: 4x4 block: 4 }',
            False,
            ErrorCode.DSL_SEMANTIC_INVALID_REPEAT,
        ),
        (
            'structure herringbone { base: twill variant: "2/2" repeat: 8x4 block: 2 }',
            True,
            None,
        ),
        (
            'structure herringbone { base: twill variant: "2/1" repeat: 8x3 block: 4 }',
            True,
            None,
        ),
    ],
)
def test_dsl_structure_repeat_validation_matches_engine_rules(
    body: str, valid: bool, code: ErrorCode | None
) -> None:
    source = _source(body)
    result = validate_source(source)
    assert result.ok is valid
    if code is not None:
        assert code in {item.code for item in result.report.diagnostics}
    if valid:
        compiled = compile_source(source)
        assert compiled.ok and compiled.ir is not None
        artifact = generate_pattern(compiled.ir)
        assert artifact.declared_repeat.warp > 0
        assert artifact.verify() is True


def test_twill_declared_repeat_whole_multiple_generates_region() -> None:
    source = _source(
        'structure twill { variant: "2/2" repeat: 8x8 '
        "warp_over: 2 weft_over: 2 step: 1 direction: right }"
    )
    assert validate_source(source).ok
    compiled = compile_source(source)
    assert compiled.ok and compiled.ir is not None
    artifact = generate_pattern(compiled.ir)
    assert artifact.declared_repeat == Repeat(warp=8, weft=8)
    assert artifact.dimensions == Repeat(warp=8, weft=8)
    assert artifact.fundamental_repeat == Repeat(warp=4, weft=4)
    assert artifact.rows == 8
    assert artifact.columns == 8
    for pick in range(8):
        for end in range(4):
            assert artifact.matrix.cell(pick, end) == artifact.matrix.cell(
                pick, end + 4
            )


def test_repeated_dsl_transforms_are_valid_and_ordered() -> None:
    mirrored_source = _source(
        'structure plain { repeat: 2x2 }\n'
        "  transform {\n"
        "    mirror: vertical\n"
        "    mirror: vertical\n"
        "  }"
    )
    assert validate_source(mirrored_source).ok
    compiled = compile_source(mirrored_source)
    assert compiled.ok and compiled.ir is not None
    assert len(compiled.ir.structure.transformations) == 2
    assert [t.operation for t in compiled.ir.structure.transformations] == [
        "mirror",
        "mirror",
    ]
    mirrored = generate_pattern(compiled.ir)
    plain = generate_pattern(
        compile_source(_source("structure plain { repeat: 2x2 }")).ir  # type: ignore[arg-type]
    )
    assert mirrored.matrix == plain.matrix
    assert len(mirrored.transformations) == 2
    assert mirrored.pattern_id != plain.pattern_id

    rotated_source = _source(
        'structure twill { variant: "2/2" repeat: 4x4 '
        "warp_over: 2 weft_over: 2 step: 1 }\n"
        "  transform {\n"
        "    rotate: 90\n"
        "    rotate: 90\n"
        "    rotate: 90\n"
        "    rotate: 90\n"
        "  }"
    )
    assert validate_source(rotated_source).ok
    compiled_rotated = compile_source(rotated_source)
    assert compiled_rotated.ok and compiled_rotated.ir is not None
    rotated = generate_pattern(compiled_rotated.ir)
    base = generate_pattern(
        compile_source(
            _source(
                'structure twill { variant: "2/2" repeat: 4x4 '
                "warp_over: 2 weft_over: 2 step: 1 }"
            )
        ).ir  # type: ignore[arg-type]
    )
    assert rotated.matrix == base.matrix
    assert len(rotated.transformations) == 4
    assert rotated.pattern_id != base.pattern_id


def test_dsl_transform_value_errors_are_structured() -> None:
    for transform, message in [
        ("    mirror: diagonal\n", "one of: vertical, horizontal, both, point"),
        ("    rotate: 45\n", "90, 180 or 270"),
        ("    reverse: diagonal\n", "one of: warp, weft, both"),
        ("    shear: 1\n", None),
    ]:
        source = _source(
            "structure plain { repeat: 2x2 }\n  transform {\n" + transform + "  }"
        )
        result = validate_source(source)
        assert not result.ok
        codes = {item.code for item in result.report.diagnostics}
        assert ErrorCode.DSL_SEMANTIC_UNKNOWN_TRANSFORM in codes or (
            ErrorCode.DSL_SEMANTIC_INVALID_VALUE in codes
        )
        if message is not None:
            assert any(
                message in item.message for item in result.report.diagnostics
            ), result.report.diagnostics
