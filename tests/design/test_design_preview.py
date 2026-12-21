from __future__ import annotations

import json
import re
from dataclasses import replace

import pytest
from weave_compiler import compile_source
from weave_design import (
    DEFAULT_WARP_COLOUR,
    DEFAULT_WEFT_COLOUR,
    LIMITATION_PANEL_CLIPPED,
    PREVIEW_SCHEMA_VERSION,
    CapabilityLimitation,
    DesignPreview,
    PreviewCell,
    PreviewError,
    build_design_preview,
    lower_pattern,
    preview_summary,
    render_preview_svg,
)
from weave_domain.canonical import sha256_hex
from weave_language import DesignSpec, emit_dsl, normalize_design_spec


def _twill_candidate(**overrides: object) -> dict[str, object]:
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


def _plain_candidate(**overrides: object) -> dict[str, object]:
    candidate: dict[str, object] = {
        "status": "ok",
        "structure": "plain",
        "variant": "plain",
        "repeat": {"warp": 2, "weft": 2},
        "dimensions": {"warp": 4, "weft": 4},
    }
    candidate.update(overrides)
    return candidate


def _compile(candidate: dict[str, object]) -> tuple[DesignSpec, object]:
    spec = normalize_design_spec(candidate)
    compiled = compile_source(emit_dsl(spec))
    assert compiled.ok, [item.to_dict() for item in compiled.report.diagnostics]
    assert compiled.ir is not None
    return spec, compiled.ir


def test_preview_cells_reflect_interlacement_and_default_yarn_colours() -> None:
    spec, ir = _compile(
        _plain_candidate(
            repeat={"warp": 2, "weft": 2},
            dimensions={"warp": 2, "weft": 2},
        )
    )
    lowered = lower_pattern(ir, spec=spec)  # type: ignore[arg-type]
    preview = build_design_preview(ir, spec=spec, lowering=lowered)  # type: ignore[arg-type]

    assert preview.width == 2
    assert preview.height == 2
    assert preview.schema_version == PREVIEW_SCHEMA_VERSION
    assert preview.active_colourway is None
    assert DEFAULT_WARP_COLOUR == "#808080"
    assert DEFAULT_WEFT_COLOUR == "#ffffff"
    assert preview.cell(0, 0).interlacement == 1
    assert preview.cell(1, 0).interlacement == 0

    for y in range(preview.height):
        for x in range(preview.width):
            cell = preview.cell(x, y)
            matrix_value = lowered.pattern.matrix.cell(y, x)
            assert cell.interlacement == matrix_value
            assert cell.warp_colour == "#808080"
            assert cell.weft_colour == "#ffffff"
            expected_yarn = "#808080" if matrix_value == 1 else "#ffffff"
            assert cell.yarn_colour == expected_yarn
            assert cell.colour == expected_yarn
            assert cell.motif_colour is None
            assert cell.panel_id is None
            assert cell.motif_id is None
            assert cell.colourway_id is None


def test_preview_resolves_yarn_colour_sequences_from_ir() -> None:
    spec, ir = _compile(
        _plain_candidate(
            yarn_systems={
                "warp": {
                    "system": "warp",
                    "colours": ["navy", "red", "gold"],
                    "colour_repeat": ["navy", "red"],
                },
                "weft": {
                    "system": "weft",
                    "colours": ["cream", "white"],
                    "repeat_sequence": ["cream", "white"],
                },
            }
        )
    )
    preview = build_design_preview(ir, spec=spec)  # type: ignore[arg-type]
    assert preview.width == 4 and preview.height == 4
    # colour_repeat takes precedence over the full colours list.
    expected_warp = ("#000080", "#ff0000", "#000080", "#ff0000")
    # repeat_sequence is used when colour_repeat is empty.
    expected_weft = ("#fffdd0", "#ffffff", "#fffdd0", "#ffffff")
    for y in range(4):
        for x in range(4):
            cell = preview.cell(x, y)
            assert cell.warp_colour == expected_warp[x]
            assert cell.weft_colour == expected_weft[y]
            expected_yarn = (
                expected_warp[x] if cell.interlacement == 1 else expected_weft[y]
            )
            assert cell.yarn_colour == expected_yarn
            assert cell.colour == expected_yarn

    # Without repeat metadata, the declared colours sequence is used.
    colours_spec, colours_ir = _compile(
        _plain_candidate(
            yarn_systems={
                "warp": {"system": "warp", "colours": ["navy", "gold"]},
                "weft": {"system": "weft", "colours": ["cream"]},
            }
        )
    )
    colours_preview = build_design_preview(colours_ir, spec=colours_spec)  # type: ignore[arg-type]
    for y in range(4):
        for x in range(4):
            cell = colours_preview.cell(x, y)
            assert cell.warp_colour == ("#000080", "#ffd700")[x % 2]
            assert cell.weft_colour == "#fffdd0"


def test_preview_first_colourway_is_global_when_unreferenced() -> None:
    spec, ir = _compile(
        _plain_candidate(
            yarn_systems={
                "warp": {"system": "warp", "colours": ["navy"]},
                "weft": {"system": "weft", "colours": ["cream"]},
            },
            colourways=[
                {"id": "harbour", "warp": ["red", "gold"], "weft": ["white"]},
                {"id": "sunset", "warp": ["blue"], "weft": ["#112233"]},
            ],
        )
    )
    preview = build_design_preview(ir, spec=spec)  # type: ignore[arg-type]

    assert preview.active_colourway == "harbour"
    expected_warp = ("#ff0000", "#ffd700", "#ff0000", "#ffd700")
    for y in range(4):
        for x in range(4):
            cell = preview.cell(x, y)
            assert cell.colourway_id == "harbour"
            assert cell.warp_colour == expected_warp[x]
            assert cell.weft_colour == "#ffffff"
            expected_yarn = (
                expected_warp[x] if cell.interlacement == 1 else "#ffffff"
            )
            assert cell.yarn_colour == expected_yarn
            assert cell.colour == expected_yarn
            assert cell.panel_id is None


def test_preview_panel_colourway_overrides_cells_in_panel_region() -> None:
    spec, ir = _compile(
        _plain_candidate(
            yarn_systems={
                "warp": {"system": "warp", "colours": ["navy"]},
                "weft": {"system": "weft", "colours": ["cream"]},
            },
            colourways=[
                {"id": "harbour", "warp": ["blue"], "weft": ["white"]},
                {"id": "sunset", "warp": ["red", "gold"], "weft": ["#112233"]},
            ],
            panels=[
                {
                    "id": "p1",
                    "region": {"x": 0, "y": 0, "width": 2, "height": 2},
                    "colourway": "sunset",
                    "label": "Sun",
                },
                {
                    "id": "p2",
                    "region": {"x": 2, "y": 0, "width": 2, "height": 2},
                    "label": "Rest",
                },
            ],
        )
    )
    preview = build_design_preview(ir, spec=spec)  # type: ignore[arg-type]

    # A referenced colourway disables the global first-colourway fallback.
    assert preview.active_colourway is None

    # Plain 2x2 base repeated to 4x4: row 0 is 1010, row 1 is 0101.
    p1_00 = preview.cell(0, 0)
    assert p1_00.interlacement == 1
    assert p1_00.panel_id == "p1"
    assert p1_00.colourway_id == "sunset"
    assert p1_00.warp_colour == "#ff0000"
    assert p1_00.weft_colour == "#112233"
    assert p1_00.yarn_colour == "#ff0000"
    assert p1_00.colour == "#ff0000"

    p1_10 = preview.cell(1, 0)
    assert p1_10.interlacement == 0
    assert p1_10.panel_id == "p1"
    assert p1_10.colourway_id == "sunset"
    assert p1_10.warp_colour == "#ffd700"
    assert p1_10.weft_colour == "#112233"
    assert p1_10.yarn_colour == "#112233"

    p1_01 = preview.cell(0, 1)
    assert p1_01.interlacement == 0
    assert p1_01.yarn_colour == "#112233"
    assert p1_01.colour == "#112233"
    p1_11 = preview.cell(1, 1)
    assert p1_11.interlacement == 1
    assert p1_11.warp_colour == "#ffd700"
    assert p1_11.yarn_colour == "#ffd700"

    p2_20 = preview.cell(2, 0)
    assert p2_20.interlacement == 1
    assert p2_20.panel_id == "p2"
    assert p2_20.colourway_id is None
    assert p2_20.warp_colour == "#000080"
    assert p2_20.weft_colour == "#fffdd0"
    assert p2_20.yarn_colour == "#000080"

    p2_30 = preview.cell(3, 0)
    assert p2_30.interlacement == 0
    assert p2_30.panel_id == "p2"
    assert p2_30.colourway_id is None
    assert p2_30.yarn_colour == "#fffdd0"

    outside = preview.cell(0, 2)
    assert outside.panel_id is None
    assert outside.colourway_id is None
    assert outside.warp_colour == "#000080"
    assert outside.weft_colour == "#fffdd0"


def test_preview_motif_palette_colours_overlay_yarn_colours() -> None:
    spec, ir = _compile(_twill_candidate())
    lowered = lower_pattern(ir, spec=spec)  # type: ignore[arg-type]
    preview = build_design_preview(ir, spec=spec, lowering=lowered)  # type: ignore[arg-type]

    assert preview.active_colourway is None
    assert lowered.pattern.matrix.to_rows() == ("0100", "0010", "0011", "1001")

    # Active motif cell with weft visible still gets the motif palette overlay.
    cell_00 = preview.cell(0, 0)
    assert cell_00.interlacement == 0
    assert cell_00.panel_id == "p"
    assert cell_00.motif_id == "dots"
    assert cell_00.motif_colour == "#ffd700"
    assert cell_00.yarn_colour == "#fffdd0"
    assert cell_00.colour == "#ffd700"

    # Inactive motif cell without a palette colour falls back to yarn colour.
    cell_10 = preview.cell(1, 0)
    assert cell_10.interlacement == 1
    assert cell_10.motif_id == "dots"
    assert cell_10.motif_colour is None
    assert cell_10.yarn_colour == "#000080"
    assert cell_10.colour == "#000080"

    # Active motif cell on a weft-visible cell gets the gold overlay.
    cell_11 = preview.cell(1, 1)
    assert cell_11.interlacement == 0
    assert cell_11.motif_colour == "#ffd700"
    assert cell_11.colour == "#ffd700"

    # Outside the applied panel region no motif attribution or overlay occurs.
    cell_20 = preview.cell(2, 0)
    assert cell_20.panel_id is None
    assert cell_20.motif_id is None
    assert cell_20.motif_colour is None
    assert cell_20.colour == cell_20.yarn_colour == "#fffdd0"
    outside_corner = preview.cell(3, 3)
    assert outside_corner.panel_id is None
    assert outside_corner.motif_id is None
    assert outside_corner.motif_colour is None
    assert outside_corner.yarn_colour == "#000080"


def test_preview_procedural_motif_palette_overlay() -> None:
    spec, ir = _compile(
        _twill_candidate(
            motifs=[
                {
                    "id": "stripe",
                    "kind": "stripes",
                    "width": 2,
                    "height": 2,
                    "direction": "vertical",
                    "cell": 1,
                    "period": 2,
                    "effect": "invert",
                    "palette": {"on": "gold", "off": "white"},
                }
            ],
            panels=[
                {
                    "id": "p",
                    "region": {"x": 0, "y": 0, "width": 2, "height": 2},
                    "motif": "stripe",
                    "tile": True,
                }
            ],
        )
    )
    preview = build_design_preview(ir, spec=spec)  # type: ignore[arg-type]
    active = preview.cell(0, 0)
    inactive = preview.cell(1, 0)
    assert active.motif_id == "stripe"
    assert active.motif_colour == "#ffd700"
    assert active.colour == "#ffd700"
    assert inactive.motif_id == "stripe"
    assert inactive.motif_colour == "#ffffff"
    assert inactive.colour == "#ffffff"


def test_preview_preserves_design_documents_and_summary() -> None:
    spec, ir = _compile(
        _twill_candidate(
            application={
                "product": "sash",
                "use": "ceremonial wear",
                "style": "geometric",
            },
            physical_dimensions={"width_cm": 18, "length_cm": 160},
            construction={
                "finish": "twisted fringe",
                "join": "seamed ends",
                "layers": 2,
                "notes": "lined with cotton",
            },
            colourways=[
                {"id": "harbour", "warp": ["navy", "white"], "weft": ["cream"]},
            ],
        )
    )
    preview = build_design_preview(ir, spec=spec)  # type: ignore[arg-type]

    assert dict(preview.application) == spec.application.to_document()  # type: ignore[union-attr]
    assert dict(preview.physical_dimensions) == spec.physical_dimensions.to_document()  # type: ignore[union-attr]
    assert dict(preview.construction) == spec.construction.to_document()  # type: ignore[union-attr]
    assert preview.colourways == tuple(
        item.to_document() for item in spec.colourways
    )
    assert preview.motifs == tuple(item.to_document() for item in spec.motifs)
    assert len(preview.panels) == 1
    panel_document = dict(preview.panels[0])
    assert panel_document["id"] == "p"
    assert panel_document["region"] == {"x": 0, "y": 0, "width": 2, "height": 2}
    assert panel_document["effective_region"] == {
        "x": 0,
        "y": 0,
        "width": 2,
        "height": 2,
    }
    assert panel_document["motif"] == "dots"
    assert panel_document["tile"] is True
    assert panel_document["label"] == "Patch"
    assert preview.active_colourway == "harbour"

    summary = preview_summary(preview)
    assert summary["preview_id"] == preview.preview_id
    assert summary["schema_version"] == preview.schema_version
    assert summary["width"] == preview.width
    assert summary["height"] == preview.height
    assert summary["base_pattern_id"] == preview.base_pattern_id
    assert summary["pattern_id"] == preview.pattern_id
    assert summary["pattern_hash"] == preview.pattern_hash
    assert summary["preview_hash"] == preview.content_hash()
    assert summary["active_colourway"] == "harbour"
    assert summary["application"] == dict(preview.application)
    assert summary["physical_dimensions"] == dict(preview.physical_dimensions)
    assert summary["panel_count"] == 1
    assert summary["motif_count"] == 1
    assert summary["colourway_count"] == 1
    assert summary["limitations"] == []
    json.dumps(summary)


def test_preview_id_identity_canonical_json_and_limitations() -> None:
    spec, ir = _compile(
        _twill_candidate(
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
    preview = build_design_preview(ir, spec=spec, lowering=lowered)  # type: ignore[arg-type]

    assert len(preview.limitations) == 1
    assert dict(preview.limitations[0]) == lowered.limitations[0].to_document()
    assert preview.limitations[0]["code"] == LIMITATION_PANEL_CLIPPED

    identity = preview.identity_document()
    assert "preview_id" not in identity
    assert "content_hash" not in identity
    assert identity["artifact_type"] == "design_preview"
    assert identity["schema_version"] == PREVIEW_SCHEMA_VERSION
    assert identity["width"] == 4 and identity["height"] == 4
    assert identity["limitations"] == [lowered.limitations[0].to_document()]
    assert len(identity["cells"]) == 4

    document = preview.to_document()
    assert "preview_id" in document and "content_hash" in document
    assert document["preview_id"] == preview.preview_id
    assert document["content_hash"] == preview.content_hash()
    assert preview.content_hash() == sha256_hex(identity)
    assert preview.preview_id == "dp_" + preview.content_hash()[:24]
    assert re.fullmatch(r"dp_[0-9a-f]{24}", preview.preview_id)
    assert document["limitations"] == identity["limitations"]
    assert json.loads(json.dumps(document)) == document
    assert json.loads(preview.canonical_json()) == document
    assert preview.canonical_json() == preview.canonical_json()

    # Deterministic repeat, including auto-lowering equivalence.
    repeated = build_design_preview(ir, spec=spec, lowering=lowered)  # type: ignore[arg-type]
    assert repeated.preview_id == preview.preview_id
    assert repeated.content_hash() == preview.content_hash()
    assert repeated.canonical_json() == preview.canonical_json()
    auto = build_design_preview(ir, spec=spec)  # type: ignore[arg-type]
    assert auto.preview_id == preview.preview_id

    # Explicit limitations replace the lowering limitations and change identity.
    custom = CapabilityLimitation(
        code="CUSTOM_LIMIT",
        message="custom limitation",
        scope="design",
        severity="warning",
        alternative="try another approach",
    )
    custom_preview = build_design_preview(
        ir,  # type: ignore[arg-type]
        spec=spec,
        lowering=lowered,
        limitations=[custom],
    )
    assert custom_preview.limitations == (custom.to_document(),)
    assert custom_preview.preview_id != preview.preview_id
    assert custom_preview.content_hash() != preview.content_hash()

    empty_preview = build_design_preview(
        ir,  # type: ignore[arg-type]
        spec=spec,
        lowering=lowered,
        limitations=[],
    )
    assert empty_preview.limitations == ()
    assert empty_preview.preview_id != preview.preview_id


def test_render_preview_svg_deterministic_rects_labels_and_escaping() -> None:
    spec, ir = _compile(
        _twill_candidate(
            panels=[
                {
                    "id": "p",
                    "region": {"x": 0, "y": 0, "width": 2, "height": 2},
                    "motif": "dots",
                    "tile": True,
                    "label": 'Patch <&> "quoted"',
                }
            ]
        )
    )
    preview = build_design_preview(ir, spec=spec)  # type: ignore[arg-type]

    svg = render_preview_svg(preview)
    assert svg == render_preview_svg(preview)
    assert svg.startswith('<svg xmlns="http://www.w3.org/2000/svg"')
    assert 'width="48" height="48" viewBox="0 0 48 48"' in svg
    assert (
        '<rect x="0" y="0" width="48" height="48" fill="#111111"/>' in svg
    )
    assert svg.count("<rect ") == preview.width * preview.height + 1
    assert f'fill="{preview.cell(0, 0).colour}"' in svg
    assert f'fill="{preview.cell(1, 1).colour}"' in svg
    assert svg.count("<text") == 1
    assert 'Patch &lt;&amp;&gt; "quoted"' in svg
    assert "Patch <&>" not in svg
    assert '<text x="2" y="10"' in svg
    assert 'font-family="sans-serif" font-size="10" fill="#111111"' in svg
    # Lowered twill cell (0, 0) has weft visible -> horizontal line.
    assert (
        '<line x1="0" y1="6" x2="12" y2="6" stroke="#000000" '
        'stroke-opacity="0.22" stroke-width="1"/>'
    ) in svg
    # Lowered twill cell (1, 0) has warp visible -> vertical line.
    assert (
        '<line x1="18" y1="0" x2="18" y2="12" stroke="#000000" '
        'stroke-opacity="0.22" stroke-width="1"/>'
    ) in svg

    compact = render_preview_svg(preview, cell_size=8, show_labels=False)
    assert compact == render_preview_svg(preview, cell_size=8, show_labels=False)
    assert 'width="32" height="32" viewBox="0 0 32 32"' in compact
    assert "<text" not in compact
    assert "Patch" not in compact
    assert compact.count("<rect ") == preview.width * preview.height + 1

    for bad_size in (0, -1, True, 1.5, "12"):
        with pytest.raises(PreviewError) as excinfo:
            render_preview_svg(preview, cell_size=bad_size)  # type: ignore[arg-type]
        assert excinfo.value.code == "DESIGN_INVALID_PREVIEW"
    with pytest.raises(PreviewError) as excinfo:
        render_preview_svg({"not": "preview"})  # type: ignore[arg-type]
    assert excinfo.value.code == "DESIGN_INVALID_PREVIEW"


def test_preview_validation_errors() -> None:
    with pytest.raises(PreviewError) as excinfo:
        PreviewCell(
            interlacement=2,
            warp_colour="#808080",
            weft_colour="#ffffff",
            yarn_colour="#808080",
            motif_colour=None,
            colour="#808080",
        )
    assert excinfo.value.code == "DESIGN_INVALID_PREVIEW"

    with pytest.raises(PreviewError) as excinfo:
        PreviewCell(
            interlacement=1,
            warp_colour="chartreuse",
            weft_colour="#ffffff",
            yarn_colour="#808080",
            motif_colour=None,
            colour="#808080",
        )
    assert excinfo.value.code == "DESIGN_INVALID_PREVIEW"

    with pytest.raises(PreviewError) as excinfo:
        PreviewCell(
            interlacement=1,
            warp_colour="#808080",
            weft_colour="#ffffff",
            yarn_colour="#808080",
            motif_colour="not-a-colour",
            colour="#808080",
        )
    assert excinfo.value.code == "DESIGN_INVALID_PREVIEW"

    spec, ir = _compile(_plain_candidate())
    preview = build_design_preview(ir, spec=spec)  # type: ignore[arg-type]
    assert isinstance(preview, DesignPreview)
    with pytest.raises(PreviewError) as excinfo:
        replace(preview, preview_id="dp_" + "0" * 24)
    assert excinfo.value.code == "DESIGN_INVALID_PREVIEW"
    with pytest.raises(PreviewError) as excinfo:
        replace(preview, schema_version="9.9")
    assert excinfo.value.code == "DESIGN_INVALID_PREVIEW"
    with pytest.raises(PreviewError) as excinfo:
        build_design_preview({"not": "ir"})  # type: ignore[arg-type]
    assert excinfo.value.code == "DESIGN_INVALID_IR"
