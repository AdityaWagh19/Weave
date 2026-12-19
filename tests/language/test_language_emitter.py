from __future__ import annotations

import pytest
from weave_compiler import compile_source
from weave_language import (
    DesignSpecError,
    DesignSpecStatus,
    EmitterError,
    emit_dsl,
    normalize_design_spec,
)


def _compile_spec(raw: dict[str, object]) -> tuple[str, object]:
    spec = normalize_design_spec(raw)
    assert spec.status == DesignSpecStatus.OK
    source = emit_dsl(spec)
    compiled = compile_source(source)
    assert compiled.ok, [d.to_dict() for d in compiled.report.diagnostics]
    return source, compiled


def test_emitter_generates_compilable_dsl_for_all_r1_structures() -> None:
    cases = [
        {"status": "ok", "structure": "plain", "repeat": {"warp": 4, "weft": 4}},
        {"status": "ok", "structure": "basket", "repeat": {"warp": 4, "weft": 4}},
        {"status": "ok", "structure": "twill", "variant": "2/2", "repeat": {"warp": 4, "weft": 4}},
        {"status": "ok", "structure": "twill", "variant": "2/1", "repeat": {"warp": 3, "weft": 3}},
        {"status": "ok", "structure": "twill", "variant": "3/1", "repeat": {"warp": 4, "weft": 4}},
        {"status": "ok", "structure": "satin", "variant": "5-end"},
        {"status": "ok", "structure": "satin", "variant": "8-end", "parameters": {"face": "weft"}},
        {
            "status": "ok",
            "structure": "diamond",
            "variant": "2/2",
            "repeat": {"warp": 8, "weft": 8},
        },
        {
            "status": "ok",
            "structure": "herringbone",
            "variant": "2/2",
            "repeat": {"warp": 8, "weft": 4},
        },
    ]
    for raw in cases:
        source, compiled = _compile_spec(raw)
        assert f"structure {raw['structure']} {{" in source
        assert compiled.ir is not None
        assert compiled.ir.structure.family == raw["structure"]


def test_emitter_is_canonical_and_emits_metadata_constraints_loom_and_yarns() -> None:
    raw = {
        "status": "ok",
        "design_id": "emoji-note",
        "structure": "twill",
        "variant": "2/2",
        "repeat": {"warp": 4, "weft": 4},
        "dimensions": {"warp": 8, "weft": 8},
        "yarn_systems": {
            "warp": {
                "system": "warp",
                "material": 'cotton "combed"',
                "colours": ["blue", "#112233"],
                "colour_repeat": ["blue", "#112233"],
                "repeat_sequence": ["blue", "#112233"],
                "density": {"amount": 24, "unit": "ends_per_cm"},
            },
            "weft": {
                "system": "weft",
                "material": "linen",
                "colours": ["white"],
                "density": {"amount": 20, "unit": "picks_per_cm"},
            },
        },
        "constraints": {
            "max_float_warp": 3,
            "max_float_weft": 4,
            "symmetry": "none",
            "require_periodic_repeat": True,
            "max_shafts": 8,
            "max_treadles": 8,
        },
        "loom_target": {
            "profile": "r1-default",
            "shafts": 8,
            "treadles": 8,
            "heddle_capacity": 16,
            "reed_width_cm": 100,
            "max_picks": 512,
            "max_repeat": {"warp": 256, "weft": 256},
            "supports_direct_lift_plan": True,
            "supports_treadle_tie_up": True,
        },
        "transformations": [
            {"operation": "rotate", "value": 90},
            {"operation": "mirror", "value": "vertical"},
        ],
        "notes": 'line "one" and \\ backslash',
    }
    spec = normalize_design_spec(raw)
    assert spec.status == DesignSpecStatus.OK
    first = emit_dsl(spec)
    second = emit_dsl(spec)
    assert first == second
    assert first.endswith("\n")
    compiled = compile_source(first)
    assert compiled.ok, [d.to_dict() for d in compiled.report.diagnostics]
    assert compiled.ir is not None
    assert compiled.ir.design_id == "emoji-note"
    assert compiled.ir.structure.transformations[0].operation == "rotate"
    assert compiled.ir.structure.transformations[1].operation == "mirror"
    assert compiled.ir.loom_target is not None
    assert compiled.ir.loom_target.profile == "r1-default"
    assert 'material: "cotton \\"combed\\""' in first
    assert "constraints {" in first
    assert "loom dobby {" in first
    assert "metadata {" in first


def test_emitter_supports_tile_reverse_offset_transforms() -> None:
    spec = normalize_design_spec(
        {
            "status": "ok",
            "structure": "plain",
            "repeat": {"warp": 2, "weft": 2},
            "transformations": [
                {"operation": "tile", "value": {"warp": 2, "weft": 3}},
                {"operation": "reverse", "value": "warp"},
                {"operation": "offset", "value": {"warp": 1, "weft": 1}},
                {"operation": "mirror", "value": "horizontal"},
            ],
        }
    )
    source = emit_dsl(spec)
    compiled = compile_source(source)
    assert compiled.ok, [d.to_dict() for d in compiled.report.diagnostics]


def test_emitter_rejects_non_emittable_specs_and_malformed_values() -> None:
    clarify = normalize_design_spec({"status": "clarify", "structure": "twill"})
    with pytest.raises(EmitterError):
        emit_dsl(clarify)
    unsupported = normalize_design_spec(
        {
            "status": "unsupported",
            "structure": None,
            "unsupported": [
                {"item": "waffle", "reason": "unsupported", "supported": []}
            ],
        }
    )
    assert unsupported.status == DesignSpecStatus.UNSUPPORTED
    with pytest.raises(EmitterError):
        emit_dsl(unsupported)
    with pytest.raises(EmitterError):
        emit_dsl("not-a-spec")  # type: ignore[arg-type]

    with pytest.raises(DesignSpecError):
        normalize_design_spec(
            {
                "status": "ok",
                "structure": "plain",
                "repeat": {"warp": 2, "weft": 2},
                "transformations": [{"operation": "mirror", "value": "diagonal"}],
            }
        )
    with pytest.raises(DesignSpecError):
        normalize_design_spec(
            {
                "status": "ok",
                "structure": "plain",
                "repeat": {"warp": 2, "weft": 2},
                "transformations": [{"operation": "rotate", "value": 45}],
            }
        )
    with pytest.raises(DesignSpecError):
        normalize_design_spec(
            {
                "status": "ok",
                "structure": "plain",
                "repeat": {"warp": 2, "weft": 2},
                "transformations": [{"operation": "unknown", "value": 1}],
            }
        )
