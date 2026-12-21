from __future__ import annotations

import copy

import pytest
from weave_compiler import compile_source
from weave_language import (
    BaselineAdapter,
    DesignSpecError,
    DesignSpecStatus,
    LanguageGateway,
    emit_dsl,
    normalize_design_spec,
)
from weave_language.baseline import extract_candidate

CREATIVE_KEYS = (
    "application",
    "physical_dimensions",
    "colourways",
    "motifs",
    "panels",
    "construction",
)
BASE_CANDIDATE_KEYS = {
    "schema_version",
    "status",
    "structure",
    "variant",
    "repeat",
    "dimensions",
    "parameters",
    "yarn_systems",
    "constraints",
    "loom_target",
    "transformations",
    "assumptions",
    "clarifications",
    "unsupported",
    "provenance",
    "notes",
    "design_id",
}
RICH_PROMPT = (
    "Design a sash, use: ceremonial wear, style: geometric, in 2/2 twill 4x4, "
    "physical 18x160 cm, colourway harbour warp navy and white weft cream, "
    'motif grid_main grid 4x2 "X.X." ".X.X" palette X=gold effect invert, '
    "panel field x 0 y 0 w 4 h 2 motif grid_main colourway harbour tile "
    'label "Centre field", finish "twisted fringe", join "seamed ends", '
    "lined with cotton, 2 layers."
)


def test_baseline_extracts_all_creative_fields_and_compiles_end_to_end() -> None:
    candidate = extract_candidate(RICH_PROMPT)
    assert candidate["structure"] == "twill"
    assert candidate["repeat"] == {"warp": 4, "weft": 4}
    assert candidate["application"] == {
        "product": "sash",
        "use": "ceremonial wear",
        "style": "geometric",
    }
    assert candidate["physical_dimensions"] == {"width_cm": 18, "length_cm": 160}
    assert candidate["colourways"] == [
        {"id": "harbour", "warp": ["navy", "white"], "weft": ["cream"]}
    ]
    assert len(candidate["motifs"]) == 1
    motif = candidate["motifs"][0]
    assert motif["id"] == "grid_main"
    assert motif["kind"] == "grid"
    assert motif["width"] == 4 and motif["height"] == 2
    assert motif["rows"] == ["X.X.", ".X.X"]
    assert motif["palette"] == {"X": "gold"}
    assert motif["effect"] == "invert"
    assert candidate["panels"] == [
        {
            "id": "field",
            "region": {"x": 0, "y": 0, "width": 4, "height": 2},
            "motif": "grid_main",
            "colourway": "harbour",
            "tile": True,
            "label": "Centre field",
        }
    ]
    assert candidate["construction"] == {
        "finish": "twisted fringe",
        "join": "seamed ends",
        "layers": 2,
        "notes": "lined with cotton",
    }

    gateway = LanguageGateway()
    result = gateway.interpret_and_compile(RICH_PROMPT, BaselineAdapter())
    assert result.ok is True
    assert result.status == "ok"
    assert result.design_spec is not None
    assert result.design_spec.status == DesignSpecStatus.OK
    assert result.design_spec.application is not None
    assert result.design_spec.application.product == "sash"
    assert result.design_spec.physical_dimensions is not None
    assert result.design_spec.physical_dimensions.length_cm == 160
    assert result.dsl_source is not None
    assert "design {" in result.dsl_source
    assert "colourway harbour {" in result.dsl_source
    assert "motif grid_main {" in result.dsl_source
    assert "panel field {" in result.dsl_source

    compiled = compile_source(result.dsl_source)
    assert compiled.ok, [item.to_dict() for item in compiled.report.diagnostics]
    ir = compiled.ir
    assert ir is not None and ir.creative is not None
    assert ir.creative["application"]["product"] == "sash"  # type: ignore[index]
    assert ir.creative["physical_dimensions"]["width_cm"] == 18  # type: ignore[index]
    assert ir.creative["colourways"][0]["id"] == "harbour"  # type: ignore[index]
    assert ir.creative["motifs"][0]["rows"] == ("X.X.", ".X.X")  # type: ignore[index]
    assert ir.creative["panels"][0]["label"] == "Centre field"  # type: ignore[index]
    assert ir.creative["construction"]["finish"] == "twisted fringe"  # type: ignore[index]


def test_baseline_extracts_natural_creative_cues_with_safe_defaults() -> None:
    prompt = (
        "Design a scarf in plain weave 4x4 with horizontal stripes invert effect, "
        "18 cm wide and 160 cm long, fringe finish, centre panel"
    )
    candidate = extract_candidate(prompt)
    assert candidate["application"]["product"] == "scarf"
    assert candidate["physical_dimensions"] == {"width_cm": 18, "length_cm": 160}
    motif = candidate["motifs"][0]
    assert motif["id"] == "stripes"
    assert motif["kind"] == "stripes"
    assert motif["width"] == 4 and motif["height"] == 4
    assert motif["direction"] == "horizontal"
    assert motif["effect"] == "invert"
    panel = candidate["panels"][0]
    assert panel["id"] == "centre"
    region = panel["region"]
    assert region["x"] >= 0 and region["y"] >= 0
    assert region["width"] <= 4 and region["height"] <= 4
    assert candidate["construction"]["finish"] == "fringe"

    result = LanguageGateway().interpret_and_compile(prompt, BaselineAdapter())
    assert result.ok is True
    assert result.compile_result is not None
    assert result.compile_result.ir is not None
    assert result.compile_result.ir.creative is not None
    assert result.compile_result.ir.creative["motifs"][0]["kind"] == "stripes"  # type: ignore[index]
    assert compile_source(emit_dsl(result.design_spec)).ok is True


@pytest.mark.parametrize(
    ("phrase", "kind", "rows"),
    [
        ("a checker motif", "checker", []),
        ("a diamond motif", "diamond", []),
        ("a border motif", "border", []),
        ('a grid motif with rows "X.X." ".X.X"', "grid", ["X.X.", ".X.X"]),
        ("stripes", "stripes", []),
    ],
)
def test_baseline_natural_motif_kinds_are_valid_and_compile(
    phrase: str, kind: str, rows: list[str]
) -> None:
    prompt = f"Design a scarf in 2/2 twill 4x4 with {phrase}."
    candidate = extract_candidate(prompt)
    assert candidate["structure"] == "twill"
    motif = candidate["motifs"][0]
    assert motif["kind"] == kind
    assert motif["effect"] == "invert"
    assert motif["rows"] == rows
    if kind == "grid":
        assert motif["width"] == 4 and motif["height"] == 2
    else:
        assert motif["width"] == 4 and motif["height"] == 4
    result = LanguageGateway().interpret_and_compile(prompt, BaselineAdapter())
    assert result.ok is True, result.error_codes
    assert result.compile_result is not None
    assert result.compile_result.ir is not None
    assert result.compile_result.ir.creative is not None
    assert result.compile_result.ir.creative["motifs"][0]["kind"] == kind  # type: ignore[index]


def test_baseline_explicit_motifs_effects_colourways_and_panels_compile() -> None:
    prompt = (
        "Design a scarf in 2/2 twill 4x4, colourway c1 warp and weft navy and cream, "
        "motif m1 stripes direction horizontal cell 2 period 4 effect warp over, "
        "motif m2 checker effect weft over, motif m3 border margin 1 effect keep, "
        'motif m4 grid 2x2 "X." ".X" palette X=#AABBCC effect invert, '
        'panel p1 0 0 2 2 motif m1 colourway c1 non-tile label "End band", '
        "panel p2 x 2 y 0 w 2 h 2 motif m4 tile"
    )
    candidate = extract_candidate(prompt)
    assert candidate["structure"] == "twill"
    assert candidate["colourways"] == [
        {"id": "c1", "warp": ["navy", "cream"], "weft": ["navy", "cream"]}
    ]
    motifs = {item["id"]: item for item in candidate["motifs"]}
    assert list(motifs) == ["m1", "m2", "m3", "m4"]
    assert motifs["m1"]["kind"] == "stripes"
    assert motifs["m1"]["direction"] == "horizontal"
    assert motifs["m1"]["cell"] == 2
    assert motifs["m1"]["period"] == 4
    assert motifs["m1"]["effect"] == "warp_over"
    assert motifs["m2"]["effect"] == "weft_over"
    assert motifs["m3"]["margin"] == 1
    assert motifs["m3"]["effect"] == "keep"
    assert motifs["m4"]["palette"] == {"X": "#aabbcc"}
    assert motifs["m4"]["effect"] == "invert"
    panels = {item["id"]: item for item in candidate["panels"]}
    assert panels["p1"]["region"] == {"x": 0, "y": 0, "width": 2, "height": 2}
    assert panels["p1"]["motif"] == "m1"
    assert panels["p1"]["colourway"] == "c1"
    assert panels["p1"]["tile"] is False
    assert panels["p1"]["label"] == "End band"
    assert panels["p2"]["region"] == {"x": 2, "y": 0, "width": 2, "height": 2}
    assert panels["p2"]["motif"] == "m4"
    assert panels["p2"]["tile"] is True

    result = LanguageGateway().interpret_and_compile(prompt, BaselineAdapter())
    assert result.ok is True, result.error_codes
    assert result.design_spec is not None
    assert result.design_spec.colourways[0].warp == ("navy", "cream")
    assert result.design_spec.motifs[3].palette["X"] == "#aabbcc"
    assert result.compile_result is not None
    assert result.compile_result.ir is not None
    assert result.compile_result.ir.creative is not None
    assert result.compile_result.ir.creative["panels"][1]["motif"] == "m4"  # type: ignore[index]


def test_non_creative_prompts_do_not_gain_creative_fields_or_dsl_blocks() -> None:
    expected_plain = {
        "schema_version": "1.0",
        "status": "ok",
        "structure": "plain",
        "variant": None,
        "repeat": {"warp": 2, "weft": 2},
        "dimensions": None,
        "parameters": {},
        "yarn_systems": {},
        "constraints": {},
        "loom_target": None,
        "transformations": [],
        "assumptions": [],
        "clarifications": [],
        "unsupported": [],
        "provenance": {},
        "notes": None,
        "design_id": None,
    }
    assert extract_candidate("A plain weave, 2 by 2.") == expected_plain
    spec = normalize_design_spec(expected_plain)
    for key in CREATIVE_KEYS:
        assert key not in spec.to_document()
    source = emit_dsl(spec)
    assert "design {" not in source
    assert "motif " not in source
    assert "panel " not in source
    compiled = compile_source(source)
    assert compiled.ok and compiled.ir is not None
    assert compiled.ir.creative is None

    for prompt in [
        "A plain weave, 4 by 4.",
        "A 2/2 twill, 4 by 4, with a step of 1.",
        "A 5-end warp satin, move 2.",
        "A herringbone 2/2, 8 by 4, block 4.",
        "A cotton 2/2 twill, 4 by 4, with max float warp 3 crossings.",
        "Make me something nice.",
    ]:
        candidate = extract_candidate(prompt)
        assert set(candidate) == BASE_CANDIDATE_KEYS
        for key in CREATIVE_KEYS:
            assert key not in candidate
        result = LanguageGateway().interpret(prompt, BaselineAdapter())
        assert result.design_spec is not None
        for key in CREATIVE_KEYS:
            assert key not in result.design_spec.to_document()


def test_creative_prompt_without_structure_still_clarifies_and_retains_creative_fields() -> None:
    prompt = "Design a scarf with a checker motif and fringe"
    result = LanguageGateway().interpret_and_compile(prompt, BaselineAdapter())
    assert result.ok is False
    assert result.status == "clarify"
    assert result.dsl_source is None
    assert result.design_spec is not None
    assert result.design_spec.status == DesignSpecStatus.CLARIFY
    assert result.design_spec.clarifications
    assert result.design_spec.application is not None
    assert result.design_spec.application.product == "scarf"
    assert result.design_spec.motifs[0].kind == "checker"
    assert result.design_spec.construction is not None
    assert result.design_spec.construction.finish == "fringe"


@pytest.mark.parametrize(
    ("prompt", "reason_fragment"),
    [
        (
            "Design a scarf in plain weave 4x4, colourway 1bad warp navy weft cream.",
            "identifier",
        ),
        (
            'Design a scarf in plain weave 4x4, motif m1 grid 4x4 "X.X." "XX".',
            "row length",
        ),
        (
            "Design a scarf in plain weave 4x4, motif m1 grid 2x2 "
            '"X." ".X" palette bad-key=gold.',
            "palette",
        ),
        (
            "Design a scarf in plain weave 4x4, motif m1 stripes effect flip.",
            "effect",
        ),
        (
            "Design a scarf in plain weave 4x4, panel 1bad x 0 y 0 w 2 h 2.",
            "identifier",
        ),
    ],
)
def test_invalid_creative_values_clarify_without_crashing(
    prompt: str, reason_fragment: str
) -> None:
    candidate = extract_candidate(prompt)
    assert isinstance(candidate, dict)
    with pytest.raises(DesignSpecError):
        normalize_design_spec(candidate)
    result = LanguageGateway().interpret_and_compile(prompt, BaselineAdapter())
    assert result.ok is False
    assert result.status == "clarify"
    assert result.design_spec is not None
    assert result.design_spec.status == DesignSpecStatus.CLARIFY
    assert result.design_spec.clarifications
    assert reason_fragment in result.design_spec.clarifications[0].reason
    assert result.compile_result is None
    assert result.dsl_source is None


def test_undeclared_panel_references_are_omitted_and_invalid_direct_refs_rejected() -> None:
    prompt = (
        "Design a scarf in plain weave 4x4, "
        "panel p1 x 0 y 0 w 2 h 2 motif missing colourway missing "
        "label \"Missing refs\""
    )
    candidate = extract_candidate(prompt)
    panel = candidate["panels"][0]
    assert panel["motif"] is None
    assert panel["colourway"] is None
    result = LanguageGateway().interpret_and_compile(prompt, BaselineAdapter())
    assert result.ok is True
    assert result.compile_result is not None
    assert result.compile_result.ir is not None
    assert result.compile_result.ir.creative is not None
    assert result.compile_result.ir.creative["panels"][0]["motif"] is None  # type: ignore[index]

    bad = copy.deepcopy(extract_candidate(RICH_PROMPT))
    bad["panels"][0]["motif"] = "missing_motif"
    with pytest.raises(DesignSpecError):
        normalize_design_spec(bad)
    bad_colourway = copy.deepcopy(extract_candidate(RICH_PROMPT))
    bad_colourway["panels"][0]["colourway"] = "missing_colourway"
    with pytest.raises(DesignSpecError):
        normalize_design_spec(bad_colourway)


def test_creative_baseline_is_deterministic() -> None:
    prompts = [
        RICH_PROMPT,
        (
            "Design a scarf in plain weave 4x4 with horizontal stripes invert effect, "
            "18 cm wide and 160 cm long, fringe finish, centre panel"
        ),
    ]
    gateway = LanguageGateway()
    adapter = BaselineAdapter()
    for prompt in prompts:
        first = extract_candidate(prompt)
        second = extract_candidate(prompt)
        assert first == second
        first_result = gateway.interpret_and_compile(prompt, adapter)
        second_result = gateway.interpret_and_compile(prompt, adapter)
        assert first_result.ok is True
        assert first_result.design_spec is not None
        assert second_result.design_spec is not None
        assert first_result.dsl_source == second_result.dsl_source
        assert (
            first_result.design_spec.design_spec_id
            == second_result.design_spec.design_spec_id
        )
        assert first_result.compile_result is not None
        assert second_result.compile_result is not None
        assert first_result.compile_result.ir is not None
        assert second_result.compile_result.ir is not None
        assert (
            first_result.compile_result.ir.content_hash()
            == second_result.compile_result.ir.content_hash()
        )


def test_unsupported_terms_remain_unsupported_when_creative_cues_are_present() -> None:
    prompt = "Design a jacquard scarf in 2/2 twill 4x4."
    result = LanguageGateway().interpret_and_compile(prompt, BaselineAdapter())
    assert result.status == "unsupported"
    assert result.ok is False
    assert result.dsl_source is None
    assert result.design_spec is not None
    assert result.design_spec.status == DesignSpecStatus.UNSUPPORTED
    assert result.design_spec.unsupported
    assert "application" not in extract_candidate(prompt)
