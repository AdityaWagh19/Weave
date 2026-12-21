from __future__ import annotations

import pytest
from weave_design import (
    MOTIF_SCHEMA_VERSION,
    DesignError,
    MotifMask,
    build_motif_mask,
    resolve_colour,
)
from weave_domain.registry import COLOUR_PALETTE
from weave_language import MOTIF_EFFECTS, MotifSpec


def _rows(mask: MotifMask) -> list[str]:
    return mask.to_document()["rows"]  # type: ignore[return-value]


def test_grid_motif_active_symbols_palette_and_document() -> None:
    motif = MotifSpec(
        id="grid_one",
        kind="grid",
        width=4,
        height=2,
        effect="weft_over",
        rows=["X.0_", "..X_"],
        palette={"X": "gold", "_": "navy"},
    )
    mask = build_motif_mask(motif)

    assert mask.motif_id == "grid_one"
    assert mask.kind == "grid"
    assert mask.width == 4
    assert mask.height == 2
    assert mask.effect == "weft_over"
    assert mask.schema_version == MOTIF_SCHEMA_VERSION
    assert mask.cells == (
        (True, False, False, False),
        (False, False, True, False),
    )
    assert mask.colours == (
        ("#ffd700", None, None, "#000080"),
        (None, None, "#ffd700", "#000080"),
    )
    assert mask.active_cells == 2
    assert mask.active(0, 0) is True
    assert mask.active(1, 0) is False
    assert mask.active(2, 1) is True
    # Active/colour lookups tile with the motif period.
    assert mask.active(4, 2) is True
    assert mask.active(5, 2) is False
    assert mask.colour(0, 0) == "#ffd700"
    assert mask.colour(4, 2) == "#ffd700"
    assert mask.colour(3, 0) == "#000080"

    document = mask.to_document()
    assert document == {
        "motif_id": "grid_one",
        "kind": "grid",
        "width": 4,
        "height": 2,
        "effect": "weft_over",
        "rows": ["1000", "0010"],
        "colours": [
            ["#ffd700", None, None, "#000080"],
            [None, None, "#ffd700", "#000080"],
        ],
        "active_cells": 2,
    }


def test_grid_motif_background_symbols_are_inactive() -> None:
    mask = build_motif_mask(
        MotifSpec(id="empty_grid", kind="grid", width=3, height=1, rows=[".0_"])
    )
    assert mask.cells == ((False, False, False),)
    assert mask.colours == ((None, None, None),)
    assert mask.active_cells == 0


def test_all_motif_effects_are_preserved() -> None:
    for effect in MOTIF_EFFECTS:
        mask = build_motif_mask(
            MotifSpec(
                id="effect_motif",
                kind="grid",
                width=1,
                height=1,
                rows=["X"],
                effect=effect,
            )
        )
        assert mask.effect == effect


def test_stripes_defaults_for_vertical_and_horizontal() -> None:
    vertical = build_motif_mask(
        MotifSpec(
            id="vert",
            kind="stripes",
            width=5,
            height=3,
            direction="vertical",
            palette={"on": "gold", "off": "white"},
        )
    )
    assert vertical.kind == "stripes"
    assert vertical.width == 5
    assert vertical.height == 3
    # cell defaults to 1, period defaults to 2 * cell -> active on even columns.
    assert _rows(vertical) == ["10101", "10101", "10101"]
    assert vertical.colours[0] == (
        "#ffd700",
        "#ffffff",
        "#ffd700",
        "#ffffff",
        "#ffd700",
    )

    horizontal = build_motif_mask(
        MotifSpec(
            id="horiz",
            kind="stripes",
            width=3,
            height=4,
            direction="horizontal",
        )
    )
    # cell defaults to 1, period defaults to 2 * cell -> active on even rows.
    assert _rows(horizontal) == ["111", "000", "111", "000"]
    assert horizontal.colours == (
        (None, None, None),
        (None, None, None),
        (None, None, None),
        (None, None, None),
    )
    assert horizontal.active_cells == 6


def test_stripes_explicit_cell_period_and_min_thickness() -> None:
    explicit = build_motif_mask(
        MotifSpec(
            id="banded",
            kind="stripes",
            width=6,
            height=2,
            direction="vertical",
            cell=2,
            period=6,
        )
    )
    # thickness = min(cell, period) = 2; active for indexes 0,1 mod 6.
    assert _rows(explicit) == ["110000", "110000"]

    narrow = build_motif_mask(
        MotifSpec(
            id="narrow",
            kind="stripes",
            width=4,
            height=1,
            direction="vertical",
            cell=3,
            period=2,
        )
    )
    # thickness = min(3, 2) = 2; every column satisfies index % 2 < 2.
    assert _rows(narrow) == ["1111"]


def test_checker_mask_defaults_and_cell_size() -> None:
    default = build_motif_mask(
        MotifSpec(
            id="check_one",
            kind="checker",
            width=3,
            height=3,
            palette={"on": "#010203", "off": "#040506"},
        )
    )
    assert _rows(default) == ["101", "010", "101"]
    assert default.colours == (
        ("#010203", "#040506", "#010203"),
        ("#040506", "#010203", "#040506"),
        ("#010203", "#040506", "#010203"),
    )

    blocky = build_motif_mask(
        MotifSpec(id="check_two", kind="checker", width=4, height=4, cell=2)
    )
    assert _rows(blocky) == ["1100", "1100", "0011", "0011"]
    assert blocky.active_cells == 8


def test_diamond_mask_default_period_and_cell() -> None:
    diamond = build_motif_mask(
        MotifSpec(
            id="lozenge",
            kind="diamond",
            width=5,
            height=5,
            cell=2,
            palette={"on": "red"},
        )
    )
    # period defaults to 2 * cell + 1 = 5, center = 2, active when dx + dy <= cell.
    assert _rows(diamond) == [
        "00100",
        "01110",
        "11111",
        "01110",
        "00100",
    ]
    assert diamond.active_cells == 13
    assert diamond.colours[2][2] == "#ff0000"
    assert diamond.colours[0][0] is None

    explicit = build_motif_mask(
        MotifSpec(
            id="small_diamond",
            kind="diamond",
            width=3,
            height=3,
            cell=1,
            period=3,
        )
    )
    assert _rows(explicit) == ["010", "111", "010"]


def test_border_mask_default_and_explicit_margin() -> None:
    border = build_motif_mask(
        MotifSpec(
            id="frame",
            kind="border",
            width=5,
            height=4,
            margin=1,
            palette={"on": "gold", "off": "navy"},
        )
    )
    # margin defaults to 1 * cell = 1; border cells are active.
    assert _rows(border) == ["11111", "10001", "10001", "11111"]
    assert border.colours[0][0] == "#ffd700"
    assert border.colours[1][1] == "#000080"
    assert border.active_cells == 14

    thick = build_motif_mask(
        MotifSpec(id="frame2", kind="border", width=8, height=8, cell=2, margin=1)
    )
    # margin = margin * cell = 2.
    assert _rows(thick) == [
        "11111111",
        "11111111",
        "11000011",
        "11000011",
        "11000011",
        "11000011",
        "11111111",
        "11111111",
    ]


def test_procedural_palette_aliases_and_precedence() -> None:
    # on/foreground/X/x and off/background/O/o aliases are accepted.
    singleton_on_off = build_motif_mask(
        MotifSpec(
            id="aliases",
            kind="checker",
            width=2,
            height=1,
            palette={"X": "#010203", "o": "#040506"},
        )
    )
    assert singleton_on_off.colours == (("#010203", "#040506"),)

    priority = build_motif_mask(
        MotifSpec(
            id="priority",
            kind="checker",
            width=2,
            height=1,
            palette={
                "foreground": "red",
                "on": "#00ff00",
                "background": "blue",
                "off": "white",
            },
        )
    )
    # Canonical on/off keys win over their aliases regardless of dict order.
    assert priority.colours == (("#00ff00", "#ffffff"),)

    foreground = build_motif_mask(
        MotifSpec(
            id="foreground",
            kind="checker",
            width=2,
            height=1,
            palette={"foreground": "red", "X": "gold", "O": "navy"},
        )
    )
    assert foreground.colours == (("#ff0000", "#000080"),)

    background = build_motif_mask(
        MotifSpec(
            id="background",
            kind="checker",
            width=2,
            height=1,
            palette={"x": "gold", "background": "blue", "o": "white"},
        )
    )
    assert background.colours == (("#ffd700", "#0000ff"),)


def test_resolve_colour_palette_and_hex() -> None:
    assert resolve_colour("gold") == COLOUR_PALETTE["gold"] == "#ffd700"
    assert resolve_colour("NAVY") == "#000080"
    assert resolve_colour("#AABBCC") == "#aabbcc"
    assert resolve_colour("#112233") == "#112233"
    for key, value in COLOUR_PALETTE.items():
        assert resolve_colour(key) == value

    for bad in ("chartreuse", "", "#12345", "#gggggg", "rgb(0,0,0)", "#aabbccdd"):
        with pytest.raises(DesignError) as excinfo:
            resolve_colour(bad)
        assert excinfo.value.code == "DESIGN_INVALID_COLOUR"
        assert excinfo.value.to_document()["status"] == "error"

    with pytest.raises(DesignError) as excinfo:
        resolve_colour(123)  # type: ignore[arg-type]
    assert excinfo.value.code == "DESIGN_INVALID_COLOUR"


def test_motif_mask_and_spec_validation_errors() -> None:
    with pytest.raises(DesignError) as excinfo:
        build_motif_mask({"kind": "grid"})  # type: ignore[arg-type]
    assert excinfo.value.code == "DESIGN_INVALID_MOTIF"

    cells = ((True,),)
    colours = ((None,),)
    with pytest.raises(DesignError) as excinfo:
        MotifMask(
            motif_id="bad",
            kind="unknown",
            width=1,
            height=1,
            effect="invert",
            cells=cells,
            colours=colours,
        )
    assert excinfo.value.code == "DESIGN_INVALID_MOTIF"

    with pytest.raises(DesignError) as excinfo:
        MotifMask(
            motif_id="bad",
            kind="grid",
            width=1,
            height=1,
            effect="flip",
            cells=cells,
            colours=colours,
        )
    assert excinfo.value.code == "DESIGN_INVALID_MOTIF"

    with pytest.raises(DesignError) as excinfo:
        MotifMask(
            motif_id="bad",
            kind="grid",
            width=2,
            height=1,
            effect="invert",
            cells=cells,
            colours=colours,
        )
    assert excinfo.value.code == "DESIGN_INVALID_MOTIF"

    with pytest.raises(DesignError) as excinfo:
        MotifMask(
            motif_id="bad",
            kind="grid",
            width=1,
            height=1,
            effect="invert",
            cells=cells,
            colours=colours,
            schema_version="9.9",
        )
    assert excinfo.value.code == "DESIGN_INVALID_MOTIF"

    with pytest.raises(DesignError) as excinfo:
        MotifMask(
            motif_id="",
            kind="grid",
            width=1,
            height=1,
            effect="invert",
            cells=cells,
            colours=colours,
        )
    assert excinfo.value.code == "DESIGN_INVALID_MOTIF"
