from __future__ import annotations

import copy

import pytest
from weave_compiler import compile_source
from weave_domain.registry import COLOUR_PALETTE
from weave_language import (
    AdapterInfo,
    ColourwaySpec,
    DesignSpec,
    DesignSpecError,
    DesignSpecStatus,
    FakeAdapter,
    LanguageGateway,
    MotifSpec,
    PanelSpec,
    ProvenanceSource,
    RegionSpec,
    candidate_roundtrip_matches,
    design_spec_json_schema,
    emit_dsl,
    model_target_from_spec,
    normalize_design_spec,
    semantic_json,
)


def _creative_candidate() -> dict[str, object]:
    return {
        "status": "ok",
        "design_id": "blue-sash",
        "structure": "twill",
        "variant": "2/2",
        "repeat": {"warp": 4, "weft": 4},
        "dimensions": {"warp": 8, "weft": 8},
        "yarn_systems": {
            "warp": {
                "system": "warp",
                "material": "cotton",
                "colours": ["navy", "cream"],
                "colour_repeat": ["navy", "cream"],
            },
            "weft": {
                "system": "weft",
                "material": "linen",
                "colours": ["cream"],
            },
        },
        "application": {
            "product": "sash",
            "use": "ceremonial wear",
            "style": "geometric",
        },
        "physical_dimensions": {"width_cm": 18, "length_cm": 160},
        "colourways": [
            {"id": "harbour", "warp": ["navy", "white"], "weft": ["cream"]},
            {"id": "sunset", "warp": ["red", "gold"], "weft": ["#112233"]},
        ],
        "motifs": [
            {
                "id": "diamond_grid",
                "kind": "grid",
                "width": 4,
                "height": 2,
                "rows": ["X.X.", ".X.X"],
                "palette": {"X": "gold"},
                "effect": "invert",
            },
            {
                "id": "pinstripe",
                "kind": "stripes",
                "width": 8,
                "height": 8,
                "direction": "vertical",
                "cell": 1,
                "period": 4,
                "effect": "warp_over",
            },
            {
                "id": "stripe_band",
                "kind": "stripes",
                "width": 4,
                "height": 4,
                "direction": "horizontal",
                "cell": 2,
                "effect": "keep",
            },
            {
                "id": "check",
                "kind": "checker",
                "width": 4,
                "height": 4,
                "cell": 2,
                "effect": "weft_over",
            },
            {
                "id": "lozenge",
                "kind": "diamond",
                "width": 8,
                "height": 8,
                "cell": 2,
                "effect": "invert",
            },
            {
                "id": "frame",
                "kind": "border",
                "width": 8,
                "height": 8,
                "margin": 1,
                "effect": "invert",
            },
        ],
        "panels": [
            {
                "id": "centre",
                "region": {"x": 2, "y": 2, "width": 4, "height": 4},
                "motif": "diamond_grid",
                "colourway": "harbour",
                "tile": True,
                "label": "Centre field",
            },
            {
                "id": "ends",
                "region": {"x": 0, "y": 0, "width": 2, "height": 8},
                "motif": "pinstripe",
                "colourway": "sunset",
                "tile": False,
            },
        ],
        "construction": {
            "finish": "twisted fringe",
            "join": "seamed ends",
            "layers": 1,
            "notes": "lined with plain cotton",
        },
        "notes": "sash for ceremony",
    }


def test_creative_schema_and_canonical_roundtrip() -> None:
    schema = design_spec_json_schema()
    properties = schema["properties"]
    for key in (
        "application",
        "physical_dimensions",
        "colourways",
        "motifs",
        "panels",
        "construction",
    ):
        assert key in properties
    schema["properties"]["motifs"] = {}  # type: ignore[index]
    assert design_spec_json_schema()["properties"]["motifs"] != {}

    spec = normalize_design_spec(_creative_candidate())
    assert spec.status == DesignSpecStatus.OK
    assert spec.application is not None and spec.application.product == "sash"
    assert spec.physical_dimensions is not None
    assert spec.physical_dimensions.width_cm == 18
    assert isinstance(spec.colourways, tuple)
    assert isinstance(spec.colourways[0], ColourwaySpec)
    assert spec.colourways[0].warp == ("navy", "white")
    assert isinstance(spec.motifs[0], MotifSpec)
    assert spec.motifs[0].palette["X"] == "gold"
    assert spec.motifs[1].direction == "vertical"
    assert isinstance(spec.panels[0], PanelSpec)
    assert spec.panels[0].region == RegionSpec(2, 2, 4, 4)
    assert spec.panels[0].label == "Centre field"
    assert spec.construction is not None and spec.construction.finish == "twisted fringe"
    assert spec.provenance["motifs"].source == ProvenanceSource.EXPLICIT
    assert spec.provenance["application"].source == ProvenanceSource.EXPLICIT
    assert spec.verify() is True

    document = spec.to_document()
    restored = DesignSpec.from_document(copy.deepcopy(document))
    assert restored == spec
    assert restored.canonical_json() == spec.canonical_json()
    assert restored.design_spec_id == spec.design_spec_id
    assert restored.content_hash() == spec.content_hash()

    tampered = copy.deepcopy(document)
    tampered["motifs"][0]["rows"] = ["#"]  # type: ignore[index]
    with pytest.raises(DesignSpecError):
        DesignSpec.from_document(tampered)


def test_non_creative_document_omits_creative_keys_and_preserves_legacy_shape() -> None:
    spec = normalize_design_spec(
        {
            "status": "ok",
            "structure": "twill",
            "variant": "2/2",
            "repeat": {"warp": 4, "weft": 4},
        }
    )
    document = spec.to_document()
    for key in (
        "application",
        "physical_dimensions",
        "colourways",
        "motifs",
        "panels",
        "construction",
    ):
        assert key not in document
    restored = DesignSpec.from_document(copy.deepcopy(document))
    assert restored == spec
    assert restored.canonical_json() == spec.canonical_json()
    assert "motif " not in emit_dsl(spec)
    assert "colourway " not in emit_dsl(spec)
    assert "design {" not in emit_dsl(spec)
    assert "physical {" not in emit_dsl(spec)


def test_creative_validation_rejects_bad_ids_references_and_payloads() -> None:
    base = _creative_candidate()

    def mutate(mutator):  # type: ignore[no-untyped-def]
        candidate = copy.deepcopy(base)
        mutator(candidate)
        return normalize_design_spec(candidate)

    # DSL-unsafe creative identifier.
    with pytest.raises(DesignSpecError):
        mutate(lambda item: item["motifs"][0].__setitem__("id", "bad-id"))
    with pytest.raises(DesignSpecError):
        mutate(lambda item: item["colourways"][0].__setitem__("id", "1bad"))
    # Duplicate ids and unknown panel references.
    with pytest.raises(DesignSpecError):
        mutate(lambda item: item["motifs"].append(copy.deepcopy(item["motifs"][0])))
    with pytest.raises(DesignSpecError):
        mutate(lambda item: item["panels"][0].__setitem__("motif", "missing"))
    with pytest.raises(DesignSpecError):
        mutate(lambda item: item["panels"][0].__setitem__("colourway", "missing"))
    # Grid row mismatch / unsupported symbols / rows on procedural motif.
    with pytest.raises(DesignSpecError):
        mutate(lambda item: item["motifs"][0].__setitem__("rows", ["#"]))
    with pytest.raises(DesignSpecError):
        mutate(lambda item: item["motifs"][0].__setitem__("rows", ["# @.", ".X.X"]))
    with pytest.raises(DesignSpecError):
        mutate(lambda item: item["motifs"][1].__setitem__("rows", ["##"]))
    # Unknown colour / bad palette key / invalid enum.
    with pytest.raises(DesignSpecError):
        mutate(lambda item: item["colourways"][0].__setitem__("warp", ["chartreuse"]))
    with pytest.raises(DesignSpecError):
        mutate(lambda item: item["motifs"][0].__setitem__("palette", {"bad-key": "red"}))
    with pytest.raises(DesignSpecError):
        mutate(lambda item: item["motifs"][1].__setitem__("effect", "flip"))
    with pytest.raises(DesignSpecError):
        mutate(lambda item: item["construction"].__setitem__("layers", 0))
    # Hex colours normalize to lowercase.
    normalized = mutate(
        lambda item: item["motifs"][0].__setitem__(
            "palette", {"X": "#AABBCC"}
        )
    )
    assert normalized.motifs[0].palette["X"] == "#aabbcc"


def test_emitter_emits_creative_blocks_that_compile_roundtrip() -> None:
    spec = normalize_design_spec(_creative_candidate())
    source = emit_dsl(spec)
    assert "design {" in source
    assert "physical {" in source
    assert "colourway harbour {" in source
    assert "motif diamond_grid {" in source
    assert "panel centre {" in source
    assert "construction {" in source
    assert "rows: [\"X.X.\", \".X.X\"]" in source
    assert "palette: {X: gold}" in source
    assert "warp: [navy, white]" in source

    compiled = compile_source(source)
    assert compiled.ok, [d.to_dict() for d in compiled.report.diagnostics]
    ir = compiled.ir
    assert ir is not None
    assert ir.creative is not None
    creative = ir.creative
    assert creative["application"]["product"] == "sash"  # type: ignore[index]
    assert creative["physical_dimensions"]["width_cm"] == 18  # type: ignore[index]
    assert len(creative["colourways"]) == 2  # type: ignore[arg-type]
    assert creative["motifs"][0]["palette"]["X"] == "gold"  # type: ignore[index]
    assert creative["panels"][0]["motif"] == "diamond_grid"  # type: ignore[index]

    second_source = emit_dsl(spec)
    assert second_source == source
    second = compile_source(second_source)
    assert second.ok and second.ir is not None
    assert second.ir.content_hash() == ir.content_hash()

    # Non-creative DSL keeps IR creative absent and old document keys.
    old = compile_source(
        'weave "plain" version "1.0" {\n'
        "  yarn warp {\n  }\n"
        "  yarn weft {\n  }\n"
        "  structure plain {\n    repeat: 2x2\n  }\n"
        "}\n"
    )
    assert old.ok and old.ir is not None
    assert old.ir.creative is None
    assert "creative" not in old.ir.to_document()


def test_gateway_and_model_contract_accept_creative_fields() -> None:
    candidate = _creative_candidate()
    gateway = LanguageGateway()
    info = AdapterInfo(
        model_id="creative-fake",
        model_version="1.0",
        adapter_version="1.0",
        prompt_template_version="creative-test-1.0",
        decoding_config={"temperature": 0},
        provider="test",
    )
    adapter = FakeAdapter({"design a sash": candidate}, info=info)
    result = gateway.interpret_and_compile("design a sash", adapter)
    assert result.ok is True
    assert result.design_spec is not None
    assert result.design_spec.application is not None
    assert result.design_spec.application.product == "sash"
    assert result.compile_result is not None and result.compile_result.ir is not None
    assert result.compile_result.ir.creative is not None

    spec = normalize_design_spec(candidate)
    target = model_target_from_spec(spec)
    for key in (
        "application",
        "physical_dimensions",
        "colourways",
        "motifs",
        "panels",
        "construction",
    ):
        assert key in target
    assert candidate_roundtrip_matches(spec) is True
    assert semantic_json(spec) == semantic_json(DesignSpec.from_document(spec.to_document()))
    # Creative target carries no derived provenance/id fields.
    assert "provenance" not in target and "design_spec_id" not in target


def test_creative_dsl_semantic_errors_are_diagnosed() -> None:
    base = emit_dsl(normalize_design_spec(_creative_candidate()))

    bad_grid = base.replace('rows: ["X.X.", ".X.X"]', 'rows: ["X.X."]')
    compiled = compile_source(bad_grid)
    assert compiled.ok is False
    assert any(
        item.code.value == "DSL_SEMANTIC_INVALID_VALUE"
        for item in compiled.report.diagnostics
    )

    bad_panel = base.replace("motif: diamond_grid", "motif: missing_motif")
    compiled = compile_source(bad_panel)
    assert compiled.ok is False
    assert any("unknown motif" in item.message for item in compiled.report.diagnostics)

    bad_colour = base.replace("warp: [navy, white]", "warp: [chartreuse, white]")
    compiled = compile_source(bad_colour)
    assert compiled.ok is False
    assert any(
        item.code.value == "DSL_SEMANTIC_INVALID_VALUE"
        for item in compiled.report.diagnostics
    )

    duplicate = base.replace(
        "  construction {",
        "  colourway harbour {\n    warp: [red]\n  }\n  construction {",
    )
    compiled = compile_source(duplicate)
    assert compiled.ok is False
    assert any(
        item.code.value == "DSL_SEMANTIC_DUPLICATE_DECLARATION"
        for item in compiled.report.diagnostics
    )

    missing_product = base.replace('product: "sash"', 'use: "sash"')
    compiled = compile_source(missing_product)
    assert compiled.ok is False
    assert any(
        item.code.value == "DSL_SEMANTIC_MISSING_FIELD"
        for item in compiled.report.diagnostics
    )

    bad_effect = base.replace("effect: warp_over", "effect: flip")
    compiled = compile_source(bad_effect)
    assert compiled.ok is False
    assert any(
        item.code.value == "DSL_SEMANTIC_INVALID_VALUE"
        for item in compiled.report.diagnostics
    )


def test_creative_palette_names_and_hex_are_accepted() -> None:
    spec = normalize_design_spec(
        {
            "status": "ok",
            "structure": "plain",
            "repeat": {"warp": 2, "weft": 2},
            "dimensions": {"warp": 4, "weft": 4},
            "yarn_systems": {
                "warp": {"system": "warp", "colours": ["navy"]},
                "weft": {"system": "weft", "colours": ["#aabbcc"]},
            },
            "colourways": [
                {
                    "id": "main",
                    "warp": ["navy", "gold"],
                    "weft": ["#aabbcc", "white"],
                }
            ],
            "motifs": [
                {
                    "id": "band",
                    "kind": "border",
                    "width": 4,
                    "height": 4,
                    "margin": 1,
                    "palette": {"on": COLOUR_PALETTE["gold"]},
                }
            ],
            "panels": [
                {
                    "id": "whole",
                    "region": {"x": 0, "y": 0, "width": 4, "height": 4},
                    "motif": "band",
                    "colourway": "main",
                }
            ],
        }
    )
    source = emit_dsl(spec)
    assert "palette: {on: #ffd700}" in source
    compiled = compile_source(source)
    assert compiled.ok, [d.to_dict() for d in compiled.report.diagnostics]
