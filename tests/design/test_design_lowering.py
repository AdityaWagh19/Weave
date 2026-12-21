from __future__ import annotations

import json

import pytest
from weave_compiler import compile_source
from weave_design import (
    LIMITATION_MOTIF_CLIPPED,
    LIMITATION_PANEL_CLIPPED,
    LIMITATION_PANEL_OUT_OF_BOUNDS,
    AppliedPlacement,
    CapabilityLimitation,
    CreativeIntent,
    LoweringError,
    LoweringResult,
    build_motif_mask,
    creative_intent_from_ir,
    creative_intent_from_spec,
    lower_pattern,
)
from weave_drafts import generate_draft, verify_draft
from weave_language import (
    DesignSpec,
    MotifSpec,
    PanelSpec,
    RegionSpec,
    emit_dsl,
    normalize_design_spec,
)


def _creative_candidate(**overrides: object) -> dict[str, object]:
    candidate: dict[str, object] = {
        "status": "ok",
        "structure": "twill",
        "variant": "2/2",
        "repeat": {"warp": 4, "weft": 4},
        "dimensions": {"warp": 4, "weft": 4},
        "yarn_systems": {
            "warp": {"system": "warp", "colours": ["navy"]},
            "weft": {"system": "weft", "colours": ["cream"]},
        },
        "motifs": [
            {
                "id": "dots",
                "kind": "grid",
                "width": 2,
                "height": 2,
                "rows": ["X.", ".X"],
                "palette": {"X": "gold"},
                "effect": "invert",
            }
        ],
        "panels": [
            {
                "id": "p",
                "region": {"x": 0, "y": 0, "width": 2, "height": 2},
                "motif": "dots",
                "tile": True,
                "label": "Patch",
            }
        ],
    }
    candidate.update(overrides)
    return candidate


def _compile(candidate: dict[str, object]) -> tuple[DesignSpec, object]:
    spec = normalize_design_spec(candidate)
    compiled = compile_source(emit_dsl(spec))
    assert compiled.ok, [item.to_dict() for item in compiled.report.diagnostics]
    assert compiled.ir is not None
    return spec, compiled.ir


def test_non_creative_ir_leaves_base_pattern_unchanged() -> None:
    spec, ir = _compile(
        {
            "status": "ok",
            "structure": "twill",
            "variant": "2/2",
            "repeat": {"warp": 4, "weft": 4},
            "dimensions": {"warp": 4, "weft": 4},
        }
    )
    assert ir.creative is None  # type: ignore[union-attr]
    assert creative_intent_from_ir(ir) == CreativeIntent()  # type: ignore[arg-type]
    assert creative_intent_from_spec(spec) == CreativeIntent()

    for lowering in (lower_pattern(ir), lower_pattern(ir, spec=spec)):  # type: ignore[arg-type]
        assert lowering.creative_applied is False
        assert lowering.pattern_changed is False
        assert lowering.pattern is lowering.base_pattern
        assert lowering.pattern.pattern_id == lowering.base_pattern.pattern_id
        assert lowering.pattern.artifact_hash() == lowering.base_pattern.artifact_hash()
        assert "creative_lowering" not in lowering.pattern.to_document()["parameters"]
        assert lowering.applied_motifs == ()
        assert lowering.applied_panels == ()
        assert lowering.placements == ()
        assert lowering.limitations == ()
        assert lowering.warnings == ()
        assert lowering.status == "ok"
        assert lowering.ok is True

        document = lowering.to_document()
        assert document["artifact_type"] == "creative_lowering"
        assert document["status"] == "ok"
        assert document["pattern_changed"] is False
        assert json.loads(lowering.canonical_json()) == document


def test_creative_lowering_applies_panel_motif_deterministically() -> None:
    spec, ir = _compile(_creative_candidate())
    intent = creative_intent_from_spec(spec)
    assert len(intent.motifs) == 1
    assert len(intent.panels) == 1
    assert len(intent.colourways) == 0
    assert intent.application is None

    lowered = lower_pattern(ir, spec=spec)  # type: ignore[arg-type]
    assert lowered.status == "ok"
    assert lowered.ok is True
    assert lowered.creative_applied is True
    assert lowered.pattern_changed is True
    assert lowered.applied_motifs == ("dots",)
    assert lowered.applied_panels == ("p",)
    assert lowered.limitations == ()
    assert lowered.warnings == ()

    base_rows = lowered.base_pattern.matrix.to_rows()
    lowered_rows = lowered.pattern.matrix.to_rows()
    assert base_rows == ("1100", "0110", "0011", "1001")
    # Invert is applied at motif cells (0, 0) and (1, 1) inside the panel only.
    assert lowered_rows == ("0100", "0010", "0011", "1001")
    for y in range(4):
        for x in range(4):
            if x >= 2 or y >= 2:
                assert lowered.pattern.matrix.cell(y, x) == lowered.base_pattern.matrix.cell(
                    y, x
                )

    assert len(lowered.placements) == 1
    placement = lowered.placements[0]
    assert isinstance(placement, AppliedPlacement)
    assert placement.panel_id == "p"
    assert placement.motif_id == "dots"
    assert placement.tile is True
    assert placement.region == RegionSpec(x=0, y=0, width=2, height=2)
    assert placement.requested_region == placement.region
    assert placement.mask.motif_id == "dots"
    assert placement.mask.effect == "invert"
    assert placement.mask.active_cells == 2

    base_pattern = lowered.base_pattern
    pattern = lowered.pattern
    assert pattern.pattern_id != base_pattern.pattern_id
    assert pattern.artifact_hash() != base_pattern.artifact_hash()
    assert pattern.verify() is True
    assert pattern.ir_hash == base_pattern.ir_hash

    base_document = base_pattern.to_document()
    pattern_document = pattern.to_document()
    assert pattern_document["generator"] == base_document["generator"]
    assert pattern_document["generator"]["family"] == "twill"
    parameters = pattern_document["parameters"]
    for key in ("direction", "step", "warp_over", "weft_over"):
        assert parameters[key] == base_document["parameters"][key]
    metadata = parameters["creative_lowering"]
    assert metadata["base_pattern_id"] == base_pattern.pattern_id
    assert metadata["applied_motifs"] == ["dots"]
    assert metadata["applied_panels"] == ["p"]

    # The lowered artifact can generate and verify a draft through the normal API.
    draft_result = generate_draft(pattern)
    assert draft_result.ok is True
    assert verify_draft(draft_result.draft, pattern).status.value == "valid"

    # Deterministic repeat through both the explicit spec and IR-only extraction.
    second = lower_pattern(ir, spec=spec)  # type: ignore[arg-type]
    ir_only = lower_pattern(ir)  # type: ignore[arg-type]
    assert second.to_document() == lowered.to_document()
    assert ir_only.to_document() == lowered.to_document()
    assert ir_only.pattern.artifact_hash() == pattern.artifact_hash()


def test_unreferenced_motifs_tile_across_whole_fabric() -> None:
    spec, ir = _compile(_creative_candidate(panels=[]))
    lowered = lower_pattern(ir, spec=spec)  # type: ignore[arg-type]

    assert lowered.status == "ok"
    assert lowered.pattern_changed is True
    assert lowered.applied_motifs == ("dots",)
    assert lowered.applied_panels == ()
    assert lowered.creative_applied is True
    assert len(lowered.placements) == 1
    placement = lowered.placements[0]
    assert placement.panel_id is None
    assert placement.motif_id == "dots"
    assert placement.region == RegionSpec(x=0, y=0, width=4, height=4)
    assert placement.requested_region == placement.region
    assert placement.tile is True

    mask = build_motif_mask(
        MotifSpec(
            id="dots",
            kind="grid",
            width=2,
            height=2,
            rows=["X.", ".X"],
            palette={"X": "gold"},
            effect="invert",
        )
    )
    for y in range(4):
        for x in range(4):
            base_value = lowered.base_pattern.matrix.cell(y, x)
            expected = 1 - base_value if mask.active(x, y) else base_value
            assert lowered.pattern.matrix.cell(y, x) == expected
    assert lowered.pattern.declared_repeat.warp == 4
    assert lowered.pattern.declared_repeat.weft == 4
    assert lowered.pattern.verify() is True


def test_panel_out_of_bounds_is_error_limitation() -> None:
    spec, ir = _compile(
        _creative_candidate(
            panels=[
                {
                    "id": "oob",
                    "region": {"x": 6, "y": 6, "width": 2, "height": 2},
                    "motif": "dots",
                }
            ]
        )
    )
    lowered = lower_pattern(ir, spec=spec)  # type: ignore[arg-type]

    assert lowered.status == "failed"
    assert lowered.ok is False
    assert lowered.pattern_changed is False
    assert lowered.creative_applied is False
    assert lowered.pattern is lowered.base_pattern
    assert lowered.placements == ()
    assert lowered.applied_motifs == ()
    assert lowered.applied_panels == ()
    assert len(lowered.limitations) == 1
    limitation = lowered.limitations[0]
    assert limitation.code == LIMITATION_PANEL_OUT_OF_BOUNDS == "PANEL_OUT_OF_BOUNDS"
    assert limitation.severity == "error"
    assert limitation.scope == "panel:oob"
    assert "outside" in limitation.message
    assert limitation.alternative
    assert dict(limitation.details) == {
        "panel_id": "oob",
        "requested_region": {"x": 6, "y": 6, "width": 2, "height": 2},
        "fabric_dimensions": {"warp": 4, "weft": 4},
    }
    document = lowered.to_document()
    assert document["status"] == "failed"
    assert document["limitations"][0]["code"] == "PANEL_OUT_OF_BOUNDS"


def test_panel_clipping_is_warning_limitation() -> None:
    spec, ir = _compile(
        _creative_candidate(
            panels=[
                {
                    "id": "clip",
                    "region": {"x": 2, "y": 2, "width": 4, "height": 4},
                    "motif": "dots",
                    "tile": True,
                }
            ]
        )
    )
    lowered = lower_pattern(ir, spec=spec)  # type: ignore[arg-type]

    assert lowered.status == "limited"
    assert lowered.ok is False
    assert lowered.pattern_changed is True
    assert lowered.creative_applied is True
    assert len(lowered.limitations) == 1
    limitation = lowered.limitations[0]
    assert limitation.code == LIMITATION_PANEL_CLIPPED == "PANEL_CLIPPED_TO_DIMENSIONS"
    assert limitation.severity == "warning"
    assert limitation.scope == "panel:clip"
    assert limitation.alternative
    assert dict(limitation.details) == {
        "panel_id": "clip",
        "requested_region": {"x": 2, "y": 2, "width": 4, "height": 4},
        "effective_region": {"x": 2, "y": 2, "width": 2, "height": 2},
        "fabric_dimensions": {"warp": 4, "weft": 4},
    }
    placement = lowered.placements[0]
    assert placement.region == RegionSpec(x=2, y=2, width=2, height=2)
    assert placement.requested_region == RegionSpec(x=2, y=2, width=4, height=4)
    assert lowered.pattern.matrix.cell(2, 2) == 0
    assert lowered.pattern.matrix.cell(3, 3) == 0
    assert lowered.pattern.verify() is True
    assert lowered.to_document()["status"] == "limited"


def test_motif_larger_than_non_tiled_panel_is_clipped_limitation() -> None:
    big_motif = {
        "id": "big",
        "kind": "grid",
        "width": 4,
        "height": 4,
        "rows": ["XXXX", "X..X", "X..X", "XXXX"],
        "effect": "invert",
    }
    clipped_panel = {
        "id": "small",
        "region": {"x": 0, "y": 0, "width": 2, "height": 2},
        "motif": "big",
        "tile": False,
    }
    spec, ir = _compile(
        _creative_candidate(motifs=[big_motif], panels=[clipped_panel])
    )
    lowered = lower_pattern(ir, spec=spec)  # type: ignore[arg-type]

    assert lowered.status == "limited"
    assert lowered.pattern_changed is True
    assert len(lowered.limitations) == 1
    limitation = lowered.limitations[0]
    assert limitation.code == LIMITATION_MOTIF_CLIPPED == "MOTIF_CLIPPED_TO_PANEL"
    assert limitation.severity == "warning"
    assert limitation.scope == "panel:small"
    assert "clipped" in limitation.message
    assert dict(limitation.details) == {
        "panel_id": "small",
        "motif_id": "big",
        "motif_dimensions": {"warp": 4, "weft": 4},
        "panel_dimensions": {"warp": 2, "weft": 2},
    }
    placement = lowered.placements[0]
    assert placement.tile is False
    assert placement.region == RegionSpec(x=0, y=0, width=2, height=2)
    # Only the in-panel part of the 4x4 motif was applied.
    assert lowered.pattern.matrix.to_rows() == (
        "0000",
        "1110",
        "0011",
        "1001",
    )

    tiled_spec, tiled_ir = _compile(
        _creative_candidate(
            motifs=[big_motif], panels=[{**clipped_panel, "tile": True}]
        )
    )
    tiled = lower_pattern(tiled_ir, spec=tiled_spec)  # type: ignore[arg-type]
    assert all(
        item.code != LIMITATION_MOTIF_CLIPPED for item in tiled.limitations
    )
    assert tiled.status == "ok"


def test_repeat_expansion_warning_when_placement_breaks_base_repeat() -> None:
    spec, ir = _compile(
        _creative_candidate(
            structure="plain",
            variant="plain",
            repeat={"warp": 2, "weft": 2},
            dimensions={"warp": 4, "weft": 4},
        )
    )
    lowered = lower_pattern(ir, spec=spec)  # type: ignore[arg-type]

    assert lowered.status == "ok"
    assert lowered.pattern_changed is True
    assert lowered.base_pattern.declared_repeat.warp == 2
    assert lowered.base_pattern.declared_repeat.weft == 2
    assert lowered.pattern.declared_repeat.warp == 4
    assert lowered.pattern.declared_repeat.weft == 4
    assert lowered.to_document()["declared_repeat"] == {"warp": 4, "weft": 4}
    assert lowered.warnings
    assert any(
        "repeat" in warning.lower() and "full fabric" in warning.lower()
        for warning in lowered.warnings
    )
    assert lowered.pattern.ir_hash == lowered.base_pattern.ir_hash
    assert lowered.pattern.verify() is True
    assert generate_draft(lowered.pattern).ok is True


def test_motif_effects_are_applied_to_the_base_matrix() -> None:
    # Base twill 2/2 4x4 has (0, 0) == 1 and (2, 0) == 0.
    cases = (
        ("warp_over", 2, 0, 1),
        ("weft_over", 0, 0, 0),
        ("invert", 0, 0, 0),
        ("keep", 0, 0, 1),
    )
    for effect, x, y, expected in cases:
        spec, ir = _compile(
            _creative_candidate(
                motifs=[
                    {
                        "id": "cell",
                        "kind": "grid",
                        "width": 1,
                        "height": 1,
                        "rows": ["X"],
                        "effect": effect,
                    }
                ],
                panels=[
                    {
                        "id": "p",
                        "region": {"x": x, "y": y, "width": 1, "height": 1},
                        "motif": "cell",
                        "tile": True,
                    }
                ],
            )
        )
        lowered = lower_pattern(ir, spec=spec)  # type: ignore[arg-type]
        assert lowered.pattern.matrix.cell(y, x) == expected
        if effect == "keep":
            assert lowered.pattern_changed is False
            assert lowered.pattern is lowered.base_pattern
        else:
            assert lowered.pattern_changed is True


def test_panels_are_applied_in_declared_order() -> None:
    motifs = [
        {
            "id": "flip",
            "kind": "grid",
            "width": 1,
            "height": 1,
            "rows": ["X"],
            "effect": "invert",
        },
        {
            "id": "on",
            "kind": "grid",
            "width": 1,
            "height": 1,
            "rows": ["X"],
            "effect": "warp_over",
        },
    ]
    region = {"x": 0, "y": 0, "width": 1, "height": 1}
    # Base cell (0, 0) is 1. flip -> 0 then on -> 1; reversed order gives 0.
    spec, ir = _compile(
        _creative_candidate(
            motifs=motifs,
            panels=[
                {"id": "first", "region": region, "motif": "flip", "tile": True},
                {"id": "second", "region": region, "motif": "on", "tile": True},
            ],
        )
    )
    lowered = lower_pattern(ir, spec=spec)  # type: ignore[arg-type]
    assert lowered.pattern.matrix.cell(0, 0) == 1
    assert lowered.applied_panels == ("first", "second")
    assert [placement.panel_id for placement in lowered.placements] == [
        "first",
        "second",
    ]

    reversed_spec, reversed_ir = _compile(
        _creative_candidate(
            motifs=motifs,
            panels=[
                {"id": "second", "region": region, "motif": "on", "tile": True},
                {"id": "first", "region": region, "motif": "flip", "tile": True},
            ],
        )
    )
    reversed_lowered = lower_pattern(reversed_ir, spec=reversed_spec)  # type: ignore[arg-type]
    assert reversed_lowered.pattern.matrix.cell(0, 0) == 0
    assert reversed_lowered.applied_panels == ("second", "first")


def test_lowering_validation_errors_and_limitation_contract() -> None:
    spec, ir = _compile(_creative_candidate())
    with pytest.raises(LoweringError) as excinfo:
        lower_pattern({"not": "ir"})  # type: ignore[arg-type]
    assert excinfo.value.code == "DESIGN_INVALID_IR"

    with pytest.raises(LoweringError) as excinfo:
        lower_pattern(ir, spec={"not": "spec"})  # type: ignore[arg-type]
    assert excinfo.value.code == "DESIGN_INVALID_SPEC"

    clarify = normalize_design_spec(
        {
            "status": "clarify",
            "structure": "twill",
            "clarifications": [
                {
                    "question": "Which twill variant?",
                    "field": "variant",
                    "reason": "variant required",
                }
            ],
        }
    )
    with pytest.raises(LoweringError) as excinfo:
        lower_pattern(ir, spec=clarify)  # type: ignore[arg-type]
    assert excinfo.value.code == "DESIGN_SPEC_NOT_READY"

    with pytest.raises(LoweringError) as excinfo:
        creative_intent_from_spec({"not": "spec"})  # type: ignore[arg-type]
    assert excinfo.value.code == "DESIGN_INVALID_SPEC"
    with pytest.raises(LoweringError) as excinfo:
        creative_intent_from_ir({"not": "ir"})  # type: ignore[arg-type]
    assert excinfo.value.code == "DESIGN_INVALID_IR"

    custom = CapabilityLimitation(
        code="CUSTOM",
        message="custom limitation",
        details={"a": 1},
    )
    document = custom.to_document()
    assert document == {
        "code": "CUSTOM",
        "message": "custom limitation",
        "scope": "design",
        "severity": "warning",
        "alternative": None,
        "details": {"a": 1},
    }
    for kwargs in (
        {"code": "", "message": "message"},
        {"code": "C", "message": ""},
        {"code": "C", "message": "message", "scope": ""},
        {"code": "C", "message": "message", "severity": "info"},
        {"code": "C", "message": "message", "alternative": ""},
    ):
        with pytest.raises(LoweringError) as excinfo:
            CapabilityLimitation(**kwargs)  # type: ignore[arg-type]
        assert excinfo.value.code == "DESIGN_INVALID_LIMITATION"

    lowered = lower_pattern(ir, spec=spec)  # type: ignore[arg-type]
    assert isinstance(lowered, LoweringResult)
    with pytest.raises(LoweringError):
        LoweringResult(
            base_pattern=lowered.base_pattern,
            pattern=lowered.pattern,
            creative_applied=True,
            pattern_changed=True,
            applied_motifs=(),
            applied_panels=(),
            placements=(),
            schema_version="9.9",
        )
    assert isinstance(spec.motifs[0], MotifSpec)
    assert isinstance(spec.panels[0], PanelSpec)
