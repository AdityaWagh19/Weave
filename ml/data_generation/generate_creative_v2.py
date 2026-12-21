# ruff: noqa: E501
"""Generate the high-coverage P6 creative DesignSpec dataset v2 and independent diagnostic set.

This generator is additive: it does not modify or replace the historical
``generate_dataset.py`` (v1), ``p6-synthetic-v9`` or ``p6-creative-v1``
manifests/outputs.  It builds a large deterministic grouped dataset from valid
structured DesignSpec candidates and renders genuinely varied prompt phrasings
per underlying specification (4-8 prompts per group, all unique), including
self-contained creative refinement prompts with ``previous_prompt`` and
``update_patch`` metadata.

Outputs:
  * ``datasets/raw/p6-creative-v2/{all,train,validation,train-stream}.jsonl``
    (gitignored) and committed manifest
    ``ml/data_generation/manifests/p6-creative-v2.manifest.json``.
  * ``datasets/raw/p6-creative-independent-v1.jsonl`` (gitignored) and
    committed manifest
    ``ml/data_generation/manifests/p6-creative-independent-v1.manifest.json``.

All records are explicitly synthetic/assistant-authored; none claim human
authorship or human review and none are acceptance-eligible human held-out
data.

Usage:
    uv run python ml/data_generation/generate_creative_v2.py
    uv run python ml/data_generation/generate_creative_v2.py --max-groups 200 --output ...
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import random
import re
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
for _package in (
    "domain",
    "dsl",
    "compiler",
    "patterns",
    "validation",
    "drafts",
    "simulator",
    "language",
    "design",
):
    _path = str(REPO_ROOT / "packages" / _package / "src")
    if _path not in sys.path:
        sys.path.insert(0, _path)

from weave_compiler import compile_source  # noqa: E402
from weave_domain.canonical import canonical_json, sha256_hex  # noqa: E402
from weave_domain.registry import COLOUR_PALETTE  # noqa: E402
from weave_language import (  # noqa: E402
    CREATIVE_MOTIF_KINDS,
    MAX_MOTIF_DIMENSION,
    MOTIF_EFFECTS,
    DesignSpec,
    DesignSpecError,
    DesignSpecStatus,
    emit_dsl,
    normalize_design_spec,
)
from weave_language.model_contract import (  # noqa: E402
    MODEL_PROMPT_TEMPLATE_VERSION,
    candidate_roundtrip_matches,
    model_target_from_spec,
    semantic_projection,
)

DEFAULT_SEED = 20261221
DATASET_VERSION = "p6-creative-v2"
INDEPENDENT_DATASET_VERSION = "p6-creative-independent-v1"
SCHEMA_VERSION = "1.0"
GRAMMAR_VERSION = "1.0"
VOCABULARY_VERSION = "d11-r1-1.0"
GENERATOR_VERSION = "10.0.0"

DEFAULT_OUTPUT = REPO_ROOT / "datasets" / "raw" / DATASET_VERSION
DEFAULT_MANIFEST = (
    REPO_ROOT / "ml" / "data_generation" / "manifests" / f"{DATASET_VERSION}.manifest.json"
)
INDEPENDENT_OUTPUT = REPO_ROOT / "datasets" / "raw" / f"{INDEPENDENT_DATASET_VERSION}.jsonl"
INDEPENDENT_MANIFEST = (
    REPO_ROOT
    / "ml"
    / "data_generation"
    / "manifests"
    / f"{INDEPENDENT_DATASET_VERSION}.manifest.json"
)

CREATIVE_FIELDS = (
    "application",
    "physical_dimensions",
    "colourways",
    "motifs",
    "panels",
    "construction",
)
HOLDOUT_CATEGORIES = frozenset({"creative_unseen"})
LEGACY_CATEGORIES = frozenset(
    {
        "plain",
        "basket",
        "twill",
        "satin",
        "diamond",
        "herringbone",
        "ambiguous",
        "conflict",
        "unsupported",
    }
)

MATERIALS = ("cotton", "linen", "wool", "silk", "bamboo", "hemp")
PALETTE_NAMES = tuple(COLOUR_PALETTE)
HEX_POOL = (
    "#112233",
    "#aabbcc",
    "#334455",
    "#f5f5dc",
    "#dda0dd",
    "#778899",
    "#2e8b57",
    "#cd5c5c",
    "#4682b4",
    "#ffd700",
    "#6b8e23",
    "#8b4513",
    "#1e90ff",
    "#c71585",
    "#556b2f",
    "#b0c4de",
)
HEX_POOL_UPPER = tuple(value.upper() for value in HEX_POOL[:8])

PRODUCTS = (
    "scarf",
    "table runner",
    "cushion cover",
    "tote bag",
    "tea towel",
    "placemat",
    "napkin",
    "blanket",
    "throw",
    "shawl",
    "wrap",
    "sash",
    "apron",
    "curtain panel",
    "book cover",
    "bookmark",
    "coaster",
    "pot holder",
    "tablecloth",
    "skirt panel",
    "upholstery panel",
    "bag strap",
    "baby blanket",
    "quilt panel",
    "pillowcase",
    "seat pad",
    "tapestry",
    "banner",
    "pennant",
    "mat",
    "floor cushion",
    "pencil case",
    "lunch bag",
    "potluck cloth",
    "hand towel",
    "wall hanging",
)
USES = (
    "winter wear",
    "summer wear",
    "dining",
    "kitchen",
    "living room",
    "bedroom",
    "bathroom",
    "garden",
    "travel",
    "market",
    "everyday use",
    "ceremonial wear",
    "evening wear",
    "workwear",
    "children's play",
    "reading nook",
    "picnic",
    "festival",
    "studio",
    "gift",
    "outdoor seating",
    "table setting",
    "bedding",
    "accessory",
)
STYLES = (
    "minimal",
    "rustic",
    "geometric",
    "elegant",
    "modern",
    "bohemian",
    "vintage",
    "nautical",
    "scandinavian",
    "traditional",
    "playful",
    "botanical",
    "abstract",
    "industrial",
    "coastal",
    "farmhouse",
    "art deco",
    "japandi",
    "maximalist",
    "organic",
    "classic",
    "contemporary",
    "heritage",
    "soft",
)
UNSEEN_PRODUCTS = (
    "poncho",
    "hammock",
    "tea cosy",
    "sampler banner",
    "wrap skirt",
    "picnic blanket",
    "yoga mat",
    "table mat",
    "journal cover",
    "pet blanket",
)
UNSEEN_USES = (
    "weekend outing",
    "gallery display",
    "meditation",
    "storytelling",
    "garden party",
    "handmade sale",
    "study corner",
    "hiking",
    "sunroom",
    "holiday gift",
)
UNSEEN_STYLES = (
    "eclectic",
    "tropical",
    "calm",
    "luminous",
    "storybook",
    "nomadic",
    "wabi-sabi",
    "solar",
)
UNSEEN_COLOURWAY_NAMES = (
    "aurora",
    "lagoon",
    "ember",
    "orchid",
    "monsoon",
    "saffron",
    "sea_glass",
    "cinder",
    "coral",
    "twilight",
    "meadow",
    "canyon",
)
COLOURWAY_NAMES = (
    "harbour",
    "sunset",
    "dawn",
    "dusk",
    "moss",
    "foam",
    "night",
    "calm",
    "ruby",
    "slate",
    "sky",
    "ocean",
    "forest",
    "berry",
    "lavender",
    "terracotta",
    "ivory",
    "indigo",
    "ochre",
    "jade",
    "plum",
    "rose",
    "cobalt",
    "olive",
    "charcoal",
    "linen",
    "almond",
    "glacier",
    "tide",
    "honey",
    "spice",
    "sand",
)

INDEPENDENT_PRODUCTS = (
    "gallery runner",
    "studio stole",
    "sample banner",
    "exhibition cloth",
    "prototype poncho",
    "field blanket",
    "display towel",
    "trial sash",
    "audit wrap",
    "pilot table mat",
    "bench cushion",
    "workshop apron",
)
INDEPENDENT_USES = (
    "studio display",
    "material study",
    "design review",
    "archive sample",
    "showroom",
    "teaching demo",
    "bench testing",
    "pattern library",
    "concept board",
    "sample wall",
)
INDEPENDENT_STYLES = (
    "diagnostic minimal",
    "diagnostic ornate",
    "diagnostic geometric",
    "diagnostic organic",
    "diagnostic vintage",
    "diagnostic modern",
)
INDEPENDENT_COLOURWAY_NAMES = (
    "verdigris",
    "cobalt_drift",
    "saffron_mist",
    "graphite",
    "rosewood",
    "teal_haze",
    "plum_dusk",
    "amber_frost",
    "clay_earth",
    "mint_fog",
    "ash_gold",
    "ink_lily",
)
INDEPENDENT_PALETTE_COLOURS = (
    "#123456",
    "#654321",
    "#abcdef",
    "#fedcba",
    "#224466",
    "#886644",
    "#a1b2c3",
    "#c3b2a1",
    "blue",
    "navy",
    "gold",
    "cream",
    "black",
    "white",
)
INDEPENDENT_HEX_UPPER = ("#A1B2C3", "#C3B2A1", "#123456", "#ABCDEF")

FINISHES = (
    "hemmed",
    "hand-rolled hem",
    "twisted fringe",
    "knotted fringe",
    "bound edges",
    "overlocked",
    "blanket stitch",
    "raw frayed edge",
    "turned hem",
    "picot finish",
)
JOINS = (
    "seamed ends",
    "French seam",
    "flat-felled seam",
    "whipstitched edges",
    "joined panels",
    "narrow seam",
    "butt seam",
    "lapped seam",
)
NOTES = (
    "lined with plain cotton",
    "double-layer sash",
    "twill tape ties",
    "reinforced corners",
    "envelope back closure",
    "colourway study",
    "reversible finish",
    "gift ribbon loop",
    "weighted hem",
    "interfaced band",
)
PANEL_LABELS = (
    "Centre field",
    "Border band",
    "End panel",
    "Main field",
    "Accent patch",
    "Hem band",
    "Frame",
    "Inset",
    "Side panel",
    "Top band",
    "Bottom border",
    "Corner block",
    "Overlay",
    "Drape field",
    "Body field",
)

STYLES_V2 = (
    "terse",
    "field_list",
    "conversational",
    "verbose",
    "narrative",
    "spec_sheet",
    "synonym",
    "question",
)
STYLES_INDEPENDENT = (
    "diagnostic_compact",
    "diagnostic_prose",
    "diagnostic_bullets",
    "diagnostic_dialogue",
)


@dataclass(frozen=True)
class Case:
    category: str
    intent: str
    raw_candidate: dict[str, object]
    expected_status: str
    metadata: dict[str, object] = field(default_factory=dict)
    prompt_context: dict[str, object] = field(default_factory=dict)


def _sha(value: object) -> str:
    return sha256_hex(value)


def _rng_for(seed: int, tag: object) -> random.Random:
    return random.Random(int(_sha({"seed": seed, "tag": tag})[:16], 16))


def _rep(warp: int, weft: int) -> dict[str, int]:
    return {"warp": warp, "weft": weft}


def _ok(**fields: object) -> dict[str, object]:
    doc: dict[str, object] = {"schema_version": SCHEMA_VERSION, "status": "ok"}
    for key, value in fields.items():
        if value is not None:
            doc[key] = value
    return doc


def _yarn_doc(
    system: str,
    *,
    material: str | None = None,
    colours: tuple[str, ...] = (),
    colour_repeat: tuple[str, ...] = (),
    repeat_sequence: tuple[str, ...] = (),
    density: int | None = None,
) -> dict[str, object]:
    item: dict[str, object] = {"system": system}
    if material is not None:
        item["material"] = material
    if colours:
        item["colours"] = list(colours)
    if colour_repeat:
        item["colour_repeat"] = list(colour_repeat)
    if repeat_sequence:
        item["repeat_sequence"] = list(repeat_sequence)
    if density is not None:
        item["density"] = {
            "amount": density,
            "unit": "ends_per_cm" if system == "warp" else "picks_per_cm",
        }
    return item


def _application_doc(
    product: str, use: str | None = None, style: str | None = None
) -> dict[str, object]:
    doc: dict[str, object] = {"product": product}
    if use is not None:
        doc["use"] = use
    if style is not None:
        doc["style"] = style
    return doc


def _physical_doc(width_cm: int, length_cm: int) -> dict[str, int]:
    return {"width_cm": width_cm, "length_cm": length_cm}


def _colourway_doc(
    colourway_id: str, *, warp: tuple[str, ...] = (), weft: tuple[str, ...] = ()
) -> dict[str, object]:
    doc: dict[str, object] = {"id": colourway_id}
    if warp:
        doc["warp"] = list(warp)
    if weft:
        doc["weft"] = list(weft)
    return doc


def _motif_doc(
    motif_id: str,
    kind: str,
    *,
    width: int,
    height: int,
    effect: str,
    rows: tuple[str, ...] = (),
    palette: dict[str, str] | None = None,
    cell: int | None = None,
    period: int | None = None,
    direction: str | None = None,
    margin: int | None = None,
) -> dict[str, object]:
    doc: dict[str, object] = {
        "id": motif_id,
        "kind": kind,
        "width": width,
        "height": height,
        "effect": effect,
    }
    if kind == "grid":
        assert len(rows) == height
        assert all(len(row) == width for row in rows)
        joined = "".join(rows)
        for key in palette or {}:
            assert key in joined, f"grid palette key {key!r} missing from rows"
        doc["rows"] = list(rows)
    if palette:
        doc["palette"] = dict(palette)
    if cell is not None:
        doc["cell"] = cell
    if period is not None:
        doc["period"] = period
    if direction is not None:
        doc["direction"] = direction
    if margin is not None:
        doc["margin"] = margin
    return doc


def _panel_doc(
    panel_id: str,
    region: tuple[int, int, int, int],
    *,
    motif: str | None = None,
    colourway: str | None = None,
    tile: bool = True,
    label: str | None = None,
) -> dict[str, object]:
    doc: dict[str, object] = {
        "id": panel_id,
        "region": {
            "x": region[0],
            "y": region[1],
            "width": region[2],
            "height": region[3],
        },
        "tile": tile,
    }
    if motif is not None:
        doc["motif"] = motif
    if colourway is not None:
        doc["colourway"] = colourway
    if label is not None:
        doc["label"] = label
    return doc


def _construction_doc(
    *,
    finish: str | None = None,
    join: str | None = None,
    layers: int | None = None,
    notes: str | None = None,
) -> dict[str, object]:
    doc: dict[str, object] = {}
    if finish is not None:
        doc["finish"] = finish
    if join is not None:
        doc["join"] = join
    if layers is not None:
        doc["layers"] = layers
    if notes is not None:
        doc["notes"] = notes
    return doc


def _constraints_doc(**fields: object) -> dict[str, object]:
    return {key: value for key, value in fields.items() if value is not None}


def _loom_doc(**fields: object) -> dict[str, object]:
    return {key: value for key, value in fields.items() if value is not None}


# ---------------------------------------------------------------------------
# Motif / grid generation helpers
# ---------------------------------------------------------------------------


def _grid_rows(
    width: int,
    height: int,
    keys: list[str],
    pattern: int,
) -> tuple[str, ...]:
    """Build deterministic valid grid rows containing every requested key."""
    grid: list[list[str]] = []
    filler = (".", "#", "-", ".")
    for y in range(height):
        row: list[str] = []
        for x in range(width):
            if pattern % 6 == 0:
                active = (x + y + pattern) % 2 == 0
            elif pattern % 6 == 1:
                active = (x + pattern) % 3 == 0
            elif pattern % 6 == 2:
                active = x in (0, width - 1) or y in (0, height - 1)
            elif pattern % 6 == 3:
                active = abs(x - width // 2) + abs(y - height // 2) <= max(1, min(width, height) // 2)
            elif pattern % 6 == 4:
                active = x == y or x + y == width - 1
            else:
                active = ((x * 3 + y * 5 + pattern * 7) % 4) != 0
            if active:
                symbol = keys[(x + y + pattern) % len(keys)]
            else:
                symbol = filler[(x + y + pattern) % len(filler)]
            row.append(symbol)
        grid.append(row)
    # Guarantee every palette key appears somewhere in the grid.
    joined = {ch for row in grid for ch in row}
    missing = [key for key in keys if key not in joined]
    for index, key in enumerate(missing):
        gy = index % height
        gx = (index // height) % width
        grid[gy][gx] = key
    return tuple("".join(row) for row in grid)


def _motif(
    motif_id: str,
    kind: str,
    effect: str,
    idx: int,
    *,
    palette_on: bool = True,
    colour_pool: tuple[str, ...] = PALETTE_NAMES + HEX_POOL + HEX_POOL_UPPER,
    key_cycle: int = 0,
) -> dict[str, object]:
    palette: dict[str, str] | None = None
    colour_a = colour_pool[(idx + key_cycle) % len(colour_pool)]
    colour_b = colour_pool[(idx * 3 + key_cycle + 5) % len(colour_pool)]
    if kind == "grid":
        dimensions = ((2, 2), (4, 2), (4, 4), (4, 3), (6, 4), (6, 6), (8, 4), (8, 8))
        width, height = dimensions[idx % len(dimensions)]
        key_sets = (["X"], ["X", "o"], ["A", "b"], ["X", "o", "A"])
        keys = list(key_sets[(idx + key_cycle) % len(key_sets)])
        if width * height < len(keys):
            keys = keys[: width * height]
        rows = _grid_rows(width, height, keys, idx + key_cycle)
        if palette_on:
            palette = {key: colour_a if pos == 0 else colour_b for pos, key in enumerate(keys)}
            if len(palette) == 1 and idx % 3 == 0:
                palette[keys[0]] = colour_b
        cell = (1, 2, 3)[idx % 3] if idx % 4 == 0 else None
        margin = (1, 2)[idx % 2] if idx % 7 == 0 else None
        return _motif_doc(
            motif_id,
            kind,
            width=width,
            height=height,
            effect=effect,
            rows=rows,
            palette=palette,
            cell=cell,
            margin=margin,
        )
    if kind == "stripes":
        width = (4, 6, 8, 10, 12)[idx % 5]
        height = (4, 6, 8, 12)[(idx // 5) % 4]
        direction = "vertical" if idx % 2 == 0 else "horizontal"
        cell = (1, 2, 3, 4)[idx % 4]
        period = (2, 3, 4, 6, 8)[(idx // 2) % 5]
        if palette_on:
            palette = {"on": colour_a, "off": colour_b}
        return _motif_doc(
            motif_id,
            kind,
            width=width,
            height=height,
            effect=effect,
            palette=palette,
            cell=cell,
            period=period,
            direction=direction if idx % 5 != 4 else None,
        )
    if kind == "checker":
        width = (2, 4, 6, 8, 10)[idx % 5]
        height = (2, 4, 6, 8, 10)[(idx // 5) % 5]
        cell = (1, 2, 3, 4)[idx % 4]
        period = (2, 4, 6)[idx % 3] if idx % 3 == 0 else None
        if palette_on:
            palette = {"on": colour_a, "off": colour_b}
        return _motif_doc(
            motif_id,
            kind,
            width=width,
            height=height,
            effect=effect,
            palette=palette,
            cell=cell,
            period=period,
        )
    if kind == "diamond":
        width = (4, 6, 8, 10, 12, 16)[idx % 6]
        height = (4, 6, 8, 12, 16)[(idx // 6) % 5]
        cell = (1, 2, 3, 4)[idx % 4]
        if palette_on:
            palette = {"on": colour_a, "off": colour_b}
        return _motif_doc(
            motif_id,
            kind,
            width=width,
            height=height,
            effect=effect,
            palette=palette,
            cell=cell,
        )
    if kind == "border":
        width = (4, 6, 8, 10, 12)[idx % 5]
        height = (4, 6, 8, 10, 12)[(idx // 5) % 5]
        margin = (1, 2, 3)[idx % 3]
        margin = min(margin, max(1, (min(width, height) - 2) // 2))
        if palette_on:
            palette = {"on": colour_a, "off": colour_b}
        return _motif_doc(
            motif_id,
            kind,
            width=width,
            height=height,
            effect=effect,
            palette=palette,
            margin=margin,
        )
    raise ValueError(f"unsupported motif kind {kind!r}")


def _motif_colour_sequence(
    colour_pool: tuple[str, ...],
    seed_index: int,
    repeat_axis: int,
    count: int = 2,
) -> tuple[tuple[str, ...], tuple[str, ...]]:
    """Return (colours, sequence) where sequence references colours and composes."""
    seq_len = 2
    for candidate in (2, 3, 4):
        if candidate <= repeat_axis and repeat_axis % candidate == 0:
            seq_len = candidate
            break
    if repeat_axis < 2:
        seq_len = 1
    if repeat_axis == 5:
        seq_len = 5
    colours: list[str] = []
    for i in range(max(count, seq_len)):
        colour = colour_pool[(seed_index + i * 3) % len(colour_pool)]
        colours.append(colour)
    unique = list(dict.fromkeys(colours))
    if len(unique) == 1 and len(colour_pool) > 1:
        unique.append(colour_pool[(seed_index + 1) % len(colour_pool)])
    sequence = tuple(unique[i % len(unique)] for i in range(seq_len))
    return tuple(unique), sequence


# ---------------------------------------------------------------------------
# Legacy v2 positive and negative cases
# ---------------------------------------------------------------------------


def _structure_config(family: str, idx: int) -> dict[str, object]:
    """Build a valid legacy structure/variant/repeat/params fragment."""
    if family == "plain":
        variants: tuple[str | None, ...] = (None, "plain")
        variant = variants[idx % 2]
        repeats = ((2, 2), (4, 4), (6, 6), (8, 8), (10, 10), (12, 12), (16, 16))
        repeat = repeats[(idx // 2) % len(repeats)]
        doc: dict[str, object] = {
            "structure": "plain",
            "repeat": _rep(*repeat),
        }
        if variant is not None:
            doc["variant"] = variant
        return doc
    if family == "basket":
        variants = (None, "2/2")
        variant = variants[idx % 2]
        repeats = ((4, 4), (8, 4), (8, 8), (12, 8), (12, 12), (16, 16), (16, 8))
        repeat = repeats[(idx // 2) % len(repeats)]
        doc = {"structure": "basket", "repeat": _rep(*repeat)}
        if variant is not None:
            doc["variant"] = variant
        return doc
    if family == "twill":
        variant = ("2/2", "2/1", "3/1")[idx % 3]
        periods = {"2/2": 4, "2/1": 3, "3/1": 4}
        period = periods[variant]
        repeat_options = {
            "2/2": ((4, 4), (8, 8), (8, 4), (12, 12), (12, 8), (16, 8)),
            "2/1": ((3, 3), (6, 6), (6, 3), (9, 9), (12, 12), (12, 6)),
            "3/1": ((4, 4), (8, 8), (8, 4), (12, 12), (12, 8), (16, 8)),
        }
        repeats = repeat_options[variant]
        repeat = repeats[(idx // 3) % len(repeats)]
        params: dict[str, object] = {}
        if idx % 4 == 1:
            params["direction"] = "left"
        elif idx % 4 == 2:
            params["direction"] = "right"
        if idx % 9 == 0:
            params["step"] = 1
        doc = {
            "structure": "twill",
            "variant": variant,
            "repeat": _rep(*repeat),
            "parameters": params,
        }
        del period
        return doc
    if family == "satin":
        variant = ("5-end", "8-end")[idx % 2]
        period = 5 if variant == "5-end" else 8
        move = 2 if variant == "5-end" else 3
        raw: dict[str, object] = {
            "structure": "satin",
            "variant": variant,
        }
        if idx % 3 != 2:
            raw["repeat"] = _rep(period, period)
        params = {}
        face_cycle = idx % 4
        if face_cycle in (1, 2):
            params["face"] = "warp" if face_cycle == 1 else "weft"
        if idx % 5 == 0:
            params["move"] = move
        if params:
            raw["parameters"] = params
        return raw
    if family == "diamond":
        variant = ("2/2", "2/1", "3/1")[idx % 3]
        period = {"2/2": 4, "2/1": 3, "3/1": 4}[variant]
        unit = 2 * period
        multipliers = ((1, 1), (2, 1), (2, 2), (3, 2), (1, 2), (3, 3))
        mw, mh = multipliers[(idx // 3) % len(multipliers)]
        raw = {
            "structure": "diamond",
            "variant": variant,
            "repeat": _rep(unit * mw, unit * mh),
        }
        if idx % 6 == 0:
            raw["parameters"] = {"block": period}
        return raw
    if family == "herringbone":
        variant = ("2/2", "2/1", "3/1")[idx % 3]
        period = {"2/2": 4, "2/1": 3, "3/1": 4}[variant]
        block_choices: tuple[int | None, ...] = (None, 2, 4, 6)
        block = block_choices[(idx // 3) % len(block_choices)]
        unit_warp = 2 * (block if block is not None else 4)
        unit_weft = period
        multipliers = ((1, 1), (2, 1), (2, 2), (3, 2), (1, 2))
        mw, mh = multipliers[(idx // 12) % len(multipliers)]
        raw = {
            "structure": "herringbone",
            "variant": variant,
            "repeat": _rep(unit_warp * mw, unit_weft * mh),
        }
        if block is not None:
            raw["parameters"] = {"block": block}
        return raw
    raise ValueError(family)


def _repeat_of(raw: dict[str, object]) -> tuple[int, int]:
    repeat = raw.get("repeat")
    if isinstance(repeat, dict):
        return int(repeat["warp"]), int(repeat["weft"])
    family = raw.get("structure")
    variant = raw.get("variant")
    params = raw.get("parameters")
    params = params if isinstance(params, dict) else {}
    if family == "plain":
        return (2, 2)
    if family == "basket":
        return (4, 4)
    if family == "twill":
        period = {"2/2": 4, "2/1": 3, "3/1": 4}.get(str(variant), 4)
        return (period, period)
    if family == "satin":
        period = 5 if variant == "5-end" or params.get("move") == 2 else 8
        return (period, period)
    if family == "diamond":
        period = {"2/2": 4, "2/1": 3, "3/1": 4}.get(str(variant), 4)
        unit = 2 * period
        return (unit, unit)
    if family == "herringbone":
        period = {"2/2": 4, "2/1": 3, "3/1": 4}.get(str(variant), 4)
        block = params.get("block", 4)
        block_int = block if isinstance(block, int) else 4
        return (2 * block_int, period)
    return (4, 4)


def _build_yarns(
    feature: int, idx: int, repeat: tuple[int, int], *, pool: tuple[str, ...] | None = None
) -> dict[str, object]:
    colours_pool = pool or (PALETTE_NAMES + HEX_POOL + HEX_POOL_UPPER)
    material_a = MATERIALS[idx % len(MATERIALS)]
    material_b = MATERIALS[(idx * 2 + 3) % len(MATERIALS)]
    if feature == 1:
        return {
            "warp": _yarn_doc("warp", material=material_a),
            "weft": _yarn_doc("weft", material=material_b),
        }
    if feature == 2:
        warp_colours = (
            colours_pool[idx % len(colours_pool)],
            colours_pool[(idx * 2 + 4) % len(colours_pool)],
        )
        weft_colours = (colours_pool[(idx * 3 + 7) % len(colours_pool)],)
        if idx % 3 == 0:
            warp_colours = warp_colours[:1]
        if idx % 4 == 0:
            weft_colours = (
                colours_pool[(idx * 3 + 7) % len(colours_pool)],
                colours_pool[(idx + 9) % len(colours_pool)],
            )
        return {
            "warp": _yarn_doc("warp", colours=warp_colours),
            "weft": _yarn_doc("weft", colours=weft_colours),
        }
    if feature == 3:
        warp_colours, warp_seq = _motif_colour_sequence(colours_pool, idx, repeat[0], 2)
        weft_colours, weft_seq = _motif_colour_sequence(colours_pool, idx + 5, repeat[1], 2)
        warp: dict[str, object] = {"system": "warp", "colours": list(warp_colours)}
        weft: dict[str, object] = {"system": "weft", "colours": list(weft_colours)}
        if idx % 2 == 0:
            warp["colour_repeat"] = list(warp_seq)
        else:
            warp["repeat_sequence"] = list(warp_seq)
        if idx % 4 in (1, 3):
            weft["colour_repeat"] = list(weft_seq)
        if idx % 4 in (2, 3):
            weft["repeat_sequence"] = list(weft_seq)
        if idx % 5 == 0:
            warp["material"] = material_a
        return {"warp": warp, "weft": weft}
    if feature == 4:
        warp_density = (12, 16, 20, 24, 28, 32, 36, 40)[idx % 8]
        weft_density = (10, 14, 18, 20, 22, 26, 30)[(idx // 2) % 7]
        return {
            "warp": _yarn_doc(
                "warp", material=material_a, density=warp_density
            ),
            "weft": _yarn_doc(
                "weft", material=material_b, density=weft_density
            ),
        }
    if feature == 5:
        warp_colours = (colours_pool[idx % len(colours_pool)],)
        weft_colours = (colours_pool[(idx + 5) % len(colours_pool)],)
        return {
            "warp": _yarn_doc(
                "warp",
                material=material_a,
                colours=warp_colours,
                density=(16, 20, 24, 32)[idx % 4],
            ),
            "weft": _yarn_doc(
                "weft",
                material=material_b,
                colours=weft_colours,
                density=(12, 18, 22, 28)[(idx // 2) % 4],
            ),
        }
    if feature == 6:
        # One axis full, other simple; exercises optionality.
        if idx % 2 == 0:
            return {"warp": _yarn_doc("warp", material=material_a)}
        return {"weft": _yarn_doc("weft", colours=(colours_pool[idx % len(colours_pool)],))}
    return {}


def _build_constraints(feature: int, idx: int) -> dict[str, object]:
    if feature == 1:
        return _constraints_doc(max_float_warp=(2, 3, 4, 1)[idx % 4])
    if feature == 2:
        return _constraints_doc(max_float_weft=(2, 3, 4, 1)[idx % 4])
    if feature == 3:
        return _constraints_doc(
            max_float_warp=(2, 3)[idx % 2], max_float_weft=(2, 4)[(idx // 2) % 2]
        )
    if feature == 4:
        return _constraints_doc(symmetry=("none", "vertical", "horizontal", "both", "point")[idx % 5])
    if feature == 5:
        return _constraints_doc(require_periodic_repeat=idx % 2 == 0)
    if feature == 6:
        return _constraints_doc(max_shafts=(4, 8, 12, 16, 24)[idx % 5])
    if feature == 7:
        return _constraints_doc(max_treadles=(4, 8, 12, 16, 24)[idx % 5])
    if feature == 8:
        return _constraints_doc(max_shafts=(8, 12, 16)[idx % 3], max_treadles=(8, 12, 16)[(idx // 3) % 3])
    if feature == 9:
        return _constraints_doc(
            max_float_warp=2,
            max_float_weft=2,
            symmetry=("none", "point", "vertical")[idx % 3],
        )
    if feature == 10:
        return _constraints_doc(
            symmetry=("point", "both", "horizontal")[idx % 3],
            require_periodic_repeat=True,
            max_shafts=(8, 16)[idx % 2],
        )
    return {}


def _build_transformations(feature: int, idx: int) -> list[dict[str, object]]:
    ops: list[dict[str, object]] = []
    if feature == 1:
        ops.append({"operation": "tile", "value": _rep(2, 2)})
    elif feature == 2:
        ops.append({"operation": "mirror", "value": ("vertical", "horizontal", "both", "point")[idx % 4]})
    elif feature == 3:
        ops.append({"operation": "rotate", "value": (90, 180, 270)[idx % 3]})
    elif feature == 4:
        ops.append({"operation": "reverse", "value": ("warp", "weft", "both")[idx % 3]})
    elif feature == 5:
        if idx % 2 == 0:
            ops.append({"operation": "offset", "value": _rep(1, 1)})
        else:
            ops.append({"operation": "offset", "value": 1})
    elif feature == 6:
        ops.extend(
            [
                {"operation": "mirror", "value": "horizontal"},
                {"operation": "rotate", "value": 180},
            ]
        )
    elif feature == 7:
        ops.extend(
            [
                {"operation": "tile", "value": _rep(1, 2)},
                {"operation": "reverse", "value": "both"},
            ]
        )
    elif feature == 8:
        ops.extend(
            [
                {"operation": "offset", "value": 1},
                {"operation": "mirror", "value": "point"},
                {"operation": "rotate", "value": 90},
            ]
        )
    return ops


def _build_loom(feature: int, idx: int, repeat: tuple[int, int]) -> dict[str, object]:
    if feature == 1:
        return {"profile": ("auto", "r1-default")[idx % 2]}
    if feature == 2:
        return {"profile": "r1-default", "shafts": (4, 8, 12)[idx % 3], "treadles": (4, 8, 12)[(idx // 3) % 3]}
    if feature == 3:
        return {
            "shafts": (8, 12, 16)[idx % 3],
            "treadles": (6, 8, 12)[idx % 3],
            "heddle_capacity": (200, 400, 600)[idx % 3],
            "reed_width_cm": (40, 60, 80)[idx % 3],
        }
    if feature == 4:
        return {
            "max_picks": (800, 1000, 1600, 2400)[idx % 4],
            "max_repeat": _rep(max(16, repeat[0] * 4), max(16, repeat[1] * 4)),
        }
    if feature == 5:
        return {
            "supports_direct_lift_plan": idx % 2 == 0,
            "supports_treadle_tie_up": idx % 2 == 1 or idx % 4 == 0,
        }
    if feature == 6:
        return {
            "profile": "r1-default",
            "shafts": 8,
            "treadles": 8,
            "heddle_capacity": 400,
            "reed_width_cm": 60,
            "max_picks": 1200,
            "max_repeat": _rep(max(32, repeat[0] * 4), max(32, repeat[1] * 4)),
            "supports_direct_lift_plan": True,
            "supports_treadle_tie_up": True,
        }
    return {}


def _build_legacy_positive_cases() -> list[Case]:
    counts = {
        "plain": 110,
        "basket": 100,
        "twill": 140,
        "satin": 120,
        "diamond": 100,
        "herringbone": 100,
    }
    cases: list[Case] = []
    for family, count in counts.items():
        for idx in range(count):
            raw = _structure_config(family, idx)
            repeat = _repeat_of(raw)
            # Rotate through rich feature slots so every legacy feature appears many times.
            slot = idx % 13
            yarns: dict[str, object] | None = None
            constraints: dict[str, object] | None = None
            transformations: list[dict[str, object]] | None = None
            loom: dict[str, object] | None = None
            dimensions: dict[str, int] | None = None
            if slot == 1:
                yarns = _build_yarns(1, idx, repeat)
            elif slot == 2:
                yarns = _build_yarns(2, idx, repeat)
            elif slot == 3:
                yarns = _build_yarns(3, idx, repeat)
            elif slot == 4:
                yarns = _build_yarns(4, idx, repeat)
            elif slot == 5:
                yarns = _build_yarns(5, idx, repeat)
                constraints = _build_constraints(1 + (idx % 3), idx)
            elif slot == 6:
                constraints = _build_constraints(1 + (idx % 10), idx)
            elif slot == 7:
                continue
            elif slot == 8:
                constraints = _build_constraints(6 + (idx % 5), idx)
            elif slot == 10:
                transformations = _build_transformations(1 + (idx % 8), idx)
            elif slot == 11:
                loom = _build_loom(1 + (idx % 6), idx, repeat)
            elif slot == 12:
                yarns = _build_yarns(6, idx, repeat)
                constraints = _build_constraints(4 + (idx % 6), idx)
                dimensions = _rep(
                    repeat[0] * (1 + idx % 3), repeat[1] * (1 + (idx // 3) % 3)
                )
            if slot == 7:
                dimensions = _rep(
                    repeat[0] * (1 + idx % 2), repeat[1] * (1 + (idx // 2) % 2)
                )
            elif slot == 9:
                # dimensions + yarn/constraints combination
                dimensions = _rep(repeat[0] * 2, repeat[1] * (1 + idx % 2))
                if idx % 2 == 0:
                    yarns = _build_yarns(1, idx + 1, repeat)
                else:
                    constraints = _build_constraints(1 + (idx % 2), idx)
            elif slot == 0 and idx % 3 == 0:
                # occasional clean yarn-only + dimensions / constraints overlap
                yarns = _build_yarns(2, idx + 3, repeat)
            raw = dict(raw)
            if yarns:
                raw["yarn_systems"] = yarns
            if constraints:
                raw["constraints"] = constraints
            if dimensions:
                raw["dimensions"] = dimensions
            if transformations:
                raw["transformations"] = transformations
            if loom:
                raw["loom_target"] = loom
            if idx % 17 == 0:
                raw["design_id"] = f"{family}_{idx:04d}"
            if idx % 19 == 0:
                raw["notes"] = f"{family} design study {idx}"
            cases.append(
                Case(
                    category=family,
                    intent=f"legacy-{family}-{idx:04d}",
                    raw_candidate=raw,
                    expected_status="ok",
                    prompt_context={"legacy": True},
                )
            )
    return cases


def _legacy_ambiguous_cases() -> list[Case]:
    cases: list[Case] = []
    # Generic missing structure (no raw structure; keep target free of creative fields).
    generic_scenarios = (
        "I would like a woven piece but have not chosen a weave structure.",
        "Design a cloth for me without deciding on the structure yet.",
        "I need a fabric, but I am not sure which structure to use.",
        "Make me something woven; please ask which structure I want.",
        "Could you weave a cloth? I have not picked a structure.",
        "I want a woven textile with no structure selected.",
        "Something handwoven would be lovely, but I cannot choose a structure.",
        "Please design a fabric and clarify the weave structure with me.",
    )
    for idx, scenario in enumerate(generic_scenarios):
        cases.append(
            Case(
                category="ambiguous",
                intent=f"legacy-ambiguous-missing-structure-generic-{idx}",
                raw_candidate={"schema_version": SCHEMA_VERSION, "status": "clarify"},
                expected_status="clarify",
                prompt_context={"cue": scenario, "scene": scenario, "legacy": True},
            )
        )
    # Missing structure with legacy yarn / constraints / dimensions (no creative fields).
    for idx in range(14):
        raw: dict[str, object] = {"schema_version": SCHEMA_VERSION, "status": "ok"}
        repeat = (4, 4)
        if idx % 3 == 0:
            raw["yarn_systems"] = _build_yarns(1, idx, repeat)
        elif idx % 3 == 1:
            raw["yarn_systems"] = _build_yarns(2, idx + 2, repeat)
        else:
            raw["constraints"] = _build_constraints(1 + idx % 5, idx)
        if idx % 4 == 0:
            raw["dimensions"] = _rep(8, 8)
        cases.append(
            Case(
                category="ambiguous",
                intent=f"legacy-ambiguous-missing-structure-fields-{idx}",
                raw_candidate=raw,
                expected_status="clarify",
                prompt_context={
                    "cue": "the weave structure was not specified",
                    "scene": "Please help with this woven request, but ask which structure to use.",
                    "legacy": True,
                },
            )
        )
    # Missing required variant for twill / diamond / herringbone / satin with repeats.
    for idx in range(24):
        family = ("twill", "diamond", "herringbone", "satin")[idx % 4]
        raw = {"schema_version": SCHEMA_VERSION, "status": "ok", "structure": family}
        if idx % 5 != 4:
            repeat_choices = {
                "twill": ((4, 4), (6, 6), (8, 4)),
                "diamond": ((8, 8), (16, 8)),
                "herringbone": ((8, 4), (16, 8)),
                "satin": ((5, 5), (8, 8)),
            }
            raw["repeat"] = _rep(*repeat_choices[family][idx % len(repeat_choices[family])])
        if idx % 3 == 0:
            raw["yarn_systems"] = _build_yarns(1, idx, _repeat_of(raw))
        if idx % 5 == 0:
            raw["constraints"] = _build_constraints(1 + idx % 3, idx)
        cases.append(
            Case(
                category="ambiguous",
                intent=f"legacy-ambiguous-missing-variant-{family}-{idx}",
                raw_candidate=raw,
                expected_status="clarify",
                prompt_context={
                    "cue": f"no {family} variant was specified",
                    "scene": "Ask which supported variant should be used.",
                    "legacy": True,
                },
            )
        )
    return cases


def _legacy_conflict_cases() -> list[Case]:
    cases: list[Case] = []
    twill_conflicts = (
        ("2/2", (4, 4), 3, 1),
        ("2/2", (8, 8), 1, 1),
        ("2/1", (3, 3), 3, 1),
        ("2/1", (6, 6), 2, 2),
        ("3/1", (4, 4), 2, 1),
        ("3/1", (8, 8), 4, 1),
    )
    for idx in range(18):
        variant, repeat, wo, fo = twill_conflicts[idx % len(twill_conflicts)]
        raw = _ok(
            structure="twill",
            variant=variant,
            repeat=_rep(*repeat),
            parameters={"warp_over": wo, "weft_over": fo},
        )
        if idx % 3 == 0:
            raw["yarn_systems"] = _build_yarns(1, idx, repeat)
        cases.append(
            Case(
                category="conflict",
                intent=f"legacy-conflict-twill-counts-{idx}",
                raw_candidate=raw,
                expected_status="clarify",
                prompt_context={
                    "cue": f"the stated warp_over {wo} and weft_over {fo} conflict with twill {variant}",
                    "scene": "The twill float counts should be clarified.",
                    "legacy": True,
                },
            )
        )
    satin_conflicts = (
        ("5-end", 4),
        ("5-end", 3),
        ("8-end", 2),
        ("8-end", 4),
        ("5-end", 1),
    )
    for idx in range(12):
        variant, move = satin_conflicts[idx % len(satin_conflicts)]
        raw = _ok(structure="satin", variant=variant, parameters={"move": move})
        if idx % 3 == 0:
            raw["repeat"] = _rep(5 if variant == "5-end" else 8, 5 if variant == "5-end" else 8)
        cases.append(
            Case(
                category="conflict",
                intent=f"legacy-conflict-satin-move-{idx}",
                raw_candidate=raw,
                expected_status="clarify",
                prompt_context={
                    "cue": f"move {move} conflicts with the {variant} satin rule",
                    "scene": "Clarify the satin move value.",
                    "legacy": True,
                },
            )
        )
    dim_conflicts = (
        ("plain", (2, 2), (3, 3), None),
        ("plain", (4, 4), (6, 6), None),
        ("basket", (4, 4), (6, 6), "2/2"),
        ("twill", (4, 4), (6, 6), "2/2"),
        ("twill", (3, 3), (4, 4), "2/1"),
        ("diamond", (8, 8), (12, 12), "2/2"),
        ("herringbone", (8, 4), (12, 8), "2/2"),
        ("plain", (6, 6), (9, 9), None),
    )
    for idx in range(16):
        family, repeat, dims, variant = dim_conflicts[idx % len(dim_conflicts)]
        raw = _ok(
            structure=family,
            variant=variant,
            repeat=_rep(*repeat),
            dimensions=_rep(*dims),
        )
        cases.append(
            Case(
                category="conflict",
                intent=f"legacy-conflict-dimensions-{idx}",
                raw_candidate=raw,
                expected_status="clarify",
                prompt_context={
                    "cue": (
                        f"dimensions {dims[0]}x{dims[1]} are not a whole multiple of "
                        f"the {repeat[0]}x{repeat[1]} repeat"
                    ),
                    "scene": "Clarify the fabric dimensions.",
                    "legacy": True,
                },
            )
        )
    period_conflicts = (
        ("twill", "2/2", (6, 6)),
        ("twill", "2/1", (8, 8)),
        ("twill", "3/1", (6, 6)),
        ("diamond", "2/2", (12, 12)),
        ("diamond", "2/1", (8, 8)),
        ("herringbone", "2/2", (12, 8)),
        ("herringbone", "2/1", (10, 6)),
        ("diamond", "2/2", None),
    )
    for idx in range(12):
        family, variant, repeat = period_conflicts[idx % len(period_conflicts)]
        raw = _ok(structure=family, variant=variant)
        if repeat is not None:
            raw["repeat"] = _rep(*repeat)
        if family == "diamond" and (
            repeat is None or idx % 2 == 0
        ):
            raw["parameters"] = {"block": 2}
        cases.append(
            Case(
                category="conflict",
                intent=f"legacy-conflict-period-{idx}",
                raw_candidate=raw,
                expected_status="clarify",
                prompt_context={
                    "cue": f"the repeat or block setting is invalid for {variant} {family}",
                    "scene": "Clarify the repeat or block value.",
                    "legacy": True,
                },
            )
        )
    pairs = (
        ("plain", "satin", ("plain", "satin")),
        ("twill", "diamond", ("diamond", "twill")),
        ("basket", "herringbone", ("basket", "herringbone")),
        ("satin", "diamond", ("diamond", "satin")),
        ("plain", "herringbone", ("herringbone", "plain")),
        ("plain", "basket", ("basket", "plain")),
        ("twill", "satin", ("satin", "twill")),
        ("diamond", "basket", ("basket", "diamond")),
        ("plain", "twill", ("plain", "twill")),
        ("herringbone", "satin", ("herringbone", "satin")),
    )
    for idx, (left, right, candidates) in enumerate(pairs):
        raw = {
            "schema_version": SCHEMA_VERSION,
            "status": "clarify",
            "clarifications": [
                {
                    "question": "More than one structure was mentioned. Which one should be used?",
                    "field": "structure",
                    "reason": "Conflicting structure mentions.",
                    "candidates": list(candidates),
                }
            ],
        }
        cases.append(
            Case(
                category="conflict",
                intent=f"legacy-conflict-structure-{left}-{right}-{idx}",
                raw_candidate=raw,
                expected_status="clarify",
                prompt_context={
                    "cue": f"both {left} and {right} were mentioned as the structure",
                    "scene": "Clarify which of the two structures should be used.",
                    "legacy": True,
                },
            )
        )
    return cases


UNSUPPORTED_STRUCTURE_TERMS = (
    "waffle",
    "jacquard",
    "double cloth",
    "broken twill",
    "rib",
    "corduroy",
    "velvet",
    "leno",
    "crepe",
    "pile",
    "honeycomb",
    "lace",
    "damask",
    "pique",
    "birdseye",
    "oxford weave",
    "gauze",
    "tapestry",
    "overshot",
    "crackle",
    "swivel",
    "beiderwand",
    "monks cloth",
    "bark weave",
    "doup weave",
    "whipcord",
    "alpaca weave",
    "linen damask",
    "shadow weave",
    "mock leno",
    "bedford cord",
    "seersucker",
    "huckaback",
    "terry",
    "canvas weave",
)
UNSUPPORTED_VARIANTS = (
    ("twill", "4/4"),
    ("twill", "12/4"),
    ("twill", "5/1"),
    ("twill", "1/3"),
    ("twill", "4/2"),
    ("twill", "8/4"),
    ("twill", "16/4"),
    ("basket", "3/3"),
    ("basket", "4/4"),
    ("basket", "3/1"),
    ("satin", "12-end"),
    ("satin", "6-end"),
    ("satin", "10-end"),
    ("diamond", "4/4"),
    ("herringbone", "4/4"),
)


def _legacy_unsupported_cases() -> list[Case]:
    cases: list[Case] = []
    for term in UNSUPPORTED_STRUCTURE_TERMS:
        for variant_idx in range(3):
            raw = _ok(structure=term)
            cases.append(
                Case(
                    category="unsupported",
                    intent=f"legacy-unsupported-structure-{term.replace(' ', '-')}-{variant_idx}",
                    raw_candidate=raw,
                    expected_status="unsupported",
                    prompt_context={
                        "cue": f"{term} is outside the supported R1 structure registry",
                        "scene": f"Request for {term} weave cannot be supported.",
                        "legacy": True,
                    },
                )
            )
    for idx, (family, variant) in enumerate(UNSUPPORTED_VARIANTS):
        raw = _ok(structure=family, variant=variant)
        if idx % 2 == 0:
            raw["repeat"] = _rep(4, 4) if family != "basket" else _rep(6, 6)
        for variant_idx in range(2):
            cases.append(
                Case(
                    category="unsupported",
                    intent=f"legacy-unsupported-variant-{family}-{variant.replace('/', '-')}-{variant_idx}",
                    raw_candidate=copy.deepcopy(raw),
                    expected_status="unsupported",
                    prompt_context={
                        "cue": f"{family} {variant} is outside the supported variant registry",
                        "scene": "The requested variant cannot be supported.",
                        "legacy": True,
                    },
                )
            )
    for step in (2, 3, 4):
        raw = _ok(
            structure="twill",
            variant="2/2",
            repeat=_rep(4, 4),
            parameters={"step": step},
        )
        for variant_idx in range(3):
            cases.append(
                Case(
                    category="unsupported",
                    intent=f"legacy-unsupported-twill-step-{step}-{variant_idx}",
                    raw_candidate=copy.deepcopy(raw),
                    expected_status="unsupported",
                    prompt_context={
                        "cue": f"twill step {step} is unsupported because R1 twill fixes step 1",
                        "scene": "The requested twill step cannot be supported.",
                        "legacy": True,
                    },
                )
            )
    for idx in range(4):
        raw = {
            "schema_version": SCHEMA_VERSION,
            "status": "unsupported",
            "unsupported": [
                {
                    "item": f"repeat {300 + idx * 10}x{300 + idx * 10}",
                    "reason": "repeat exceeds the R1 256x256 maximum",
                    "supported": ["<= 256x256"],
                }
            ],
        }
        cases.append(
            Case(
                category="unsupported",
                intent=f"legacy-unsupported-repeat-large-{idx}",
                raw_candidate=raw,
                expected_status="unsupported",
                prompt_context={
                    "cue": "the requested repeat exceeds the 256x256 maximum",
                    "scene": "The oversized repeat cannot be supported.",
                    "legacy": True,
                },
            )
        )
    return cases


# ---------------------------------------------------------------------------
# Creative v2 case builders
# ---------------------------------------------------------------------------


def _pick_named_colourways(
    names_pool: tuple[str, ...],
    colour_pool: tuple[str, ...],
    idx: int,
    count: int,
) -> list[dict[str, object]]:
    colourways: list[dict[str, object]] = []
    for offset in range(count):
        cid = names_pool[(idx * 2 + offset) % len(names_pool)]
        if any(item["id"] == cid for item in colourways):
            cid = names_pool[(idx * 2 + offset + count) % len(names_pool)]
        warp_len = 1 + (idx + offset) % 3
        weft_len = 1 + ((idx // 2) + offset) % 2
        warp = tuple(
            colour_pool[(idx + offset * 5 + j * 3) % len(colour_pool)]
            for j in range(warp_len)
        )
        weft = tuple(
            colour_pool[(idx * 3 + offset * 7 + j + 11) % len(colour_pool)]
            for j in range(weft_len)
        )
        if idx % 9 == 0 and offset == 0:
            weft = ()
        elif idx % 11 == 0 and offset == 0:
            warp = ()
        colourways.append(_colourway_doc(cid, warp=warp, weft=weft))
    return colourways


def _pick_dimensions(idx: int) -> dict[str, int]:
    widths = (5, 8, 10, 12, 15, 18, 20, 22, 25, 30, 35, 40, 45, 50, 55, 60, 70, 80, 90, 100, 120, 150)
    lengths = (12, 18, 20, 25, 30, 40, 45, 50, 60, 70, 80, 90, 100, 120, 140, 150, 160, 180, 200, 220, 240, 300)
    return _physical_doc(
        widths[idx % len(widths)],
        lengths[(idx * 5 + idx // 7) % len(lengths)],
    )


def _pick_application(idx: int, *, pool: str = "train", mode: int | None = None) -> dict[str, object]:
    if pool == "unseen":
        products, uses, styles = UNSEEN_PRODUCTS, UNSEEN_USES, UNSEEN_STYLES
    elif pool == "independent":
        products, uses, styles = (
            INDEPENDENT_PRODUCTS,
            INDEPENDENT_USES,
            INDEPENDENT_STYLES,
        )
    else:
        products, uses, styles = PRODUCTS, USES, STYLES
    product = products[idx % len(products)]
    use_index = (idx // 4 + idx) % len(uses)
    style_index = (idx // 4 + idx) % len(styles)
    use = uses[use_index]
    style = styles[style_index]
    presence = idx % 4 if mode is None else mode
    if presence == 0:
        return _application_doc(product)
    if presence == 1:
        return _application_doc(product, use=use)
    if presence == 2:
        return _application_doc(product, style=style)
    return _application_doc(product, use=use, style=style)


def _pick_construction(idx: int) -> dict[str, object]:
    mode = idx % 10
    finish = FINISHES[idx % len(FINISHES)]
    join = JOINS[(idx * 3) % len(JOINS)]
    notes = NOTES[(idx * 5) % len(NOTES)]
    layers = (1, 2, 3, 4, 6)[(idx // 2) % 5]
    if mode == 0:
        return _construction_doc(finish=finish)
    if mode == 1:
        return _construction_doc(finish=finish, join=join)
    if mode == 2:
        return _construction_doc(finish=finish, layers=layers)
    if mode == 3:
        return _construction_doc(join=join, notes=notes)
    if mode == 4:
        return _construction_doc(layers=(2, 3, 4, 6)[(idx // 2) % 4])
    if mode == 5:
        return _construction_doc(finish=finish, join=join, layers=layers)
    if mode == 6:
        return _construction_doc(finish=finish, join=join, layers=layers, notes=notes)
    if mode == 7:
        return _construction_doc(finish=finish, notes=notes)
    if mode == 8:
        return _construction_doc(join=join, layers=layers)
    return _construction_doc(finish=finish, join=join, layers=layers, notes=notes)


def _pick_base_creative_structure(idx: int) -> dict[str, object]:
    families = ("plain", "basket", "twill", "satin", "diamond", "herringbone")
    family = families[idx % len(families)]
    raw = _structure_config(family, idx * 7 + 3)
    raw.pop("notes", None)
    raw.pop("design_id", None)
    return raw


def _dimensions_for_repeat(repeat: tuple[int, int], idx: int, *, multiple: int = 2) -> dict[str, int]:
    fw = max(1, multiple + idx % 2)
    fh = max(1, multiple + (idx // 2) % 2)
    return _rep(min(256, repeat[0] * fw), min(256, repeat[1] * fh))


def _pick_region(
    dims: tuple[int, int],
    idx: int,
    pattern: str,
) -> dict[str, int]:
    cols, rows = dims
    cols = max(cols, 4)
    rows = max(rows, 4)
    width = min(cols, (2, 4, 3, 4)[idx % 4])
    height = min(rows, (2, 3, 4, 4)[(idx // 4) % 4])
    if pattern == "covered":
        x = idx % max(1, cols - width + 1)
        y = (idx // 3) % max(1, rows - height + 1)
        return {"x": x, "y": y, "width": width, "height": height}
    if pattern == "overlap_a":
        return {"x": 0, "y": 0, "width": min(cols, 4), "height": min(rows, 4)}
    if pattern == "overlap_b":
        return {"x": 1 if cols > 4 else 0, "y": 1 if rows > 4 else 0, "width": min(cols, 4), "height": min(rows, 4)}
    if pattern == "partial":
        return {
            "x": max(0, cols - 2),
            "y": max(0, rows - 2),
            "width": min(MAX_MOTIF_DIMENSION, 4),
            "height": min(MAX_MOTIF_DIMENSION, 4),
        }
    if pattern == "out_of_bounds":
        return {
            "x": min(MAX_MOTIF_DIMENSION, cols + 2),
            "y": idx % max(1, rows),
            "width": 4,
            "height": 4,
        }
    if pattern == "out_of_bounds_both":
        return {
            "x": min(MAX_MOTIF_DIMENSION, cols + 3),
            "y": min(MAX_MOTIF_DIMENSION, rows + 2),
            "width": 3,
            "height": 3,
        }
    raise ValueError(pattern)


def _creative_base(
    idx: int,
    *,
    universe: str = "train",
) -> tuple[dict[str, object], tuple[int, int], tuple[int, int]]:
    raw = _pick_base_creative_structure(idx)
    repeat = _repeat_of(raw)
    dims = _dimensions_for_repeat(repeat, idx, multiple=2)
    raw["dimensions"] = dims
    return raw, repeat, (int(dims["warp"]), int(dims["weft"]))


def _creative_pools(universe: str) -> dict[str, Any]:
    if universe == "unseen":
        return {
            "products": UNSEEN_PRODUCTS,
            "uses": UNSEEN_USES,
            "styles": UNSEEN_STYLES,
            "colourway_names": UNSEEN_COLOURWAY_NAMES,
            "colour_pool": ("#123456", "#abcdef", "#ffd700", "#112233", "cream", "navy", "gold", "purple", "grey"),
            "motif_prefix": "unseen_",
            "app_pool": "unseen",
        }
    if universe == "independent":
        return {
            "products": INDEPENDENT_PRODUCTS,
            "uses": INDEPENDENT_USES,
            "styles": INDEPENDENT_STYLES,
            "colourway_names": INDEPENDENT_COLOURWAY_NAMES,
            "colour_pool": INDEPENDENT_PALETTE_COLOURS + INDEPENDENT_HEX_UPPER,
            "motif_prefix": "ind_",
            "app_pool": "independent",
        }
    return {
        "products": PRODUCTS,
        "uses": USES,
        "styles": STYLES,
        "colourway_names": COLOURWAY_NAMES,
        "colour_pool": PALETTE_NAMES + HEX_POOL + HEX_POOL_UPPER,
        "motif_prefix": "",
        "app_pool": "train",
    }


def _build_application_cases(count: int, *seeds: int) -> list[Case]:
    cases: list[Case] = []
    for idx in range(count):
        raw, repeat, _dims = _creative_base(idx)
        raw["application"] = _pick_application(idx, mode=idx % 4)
        if idx % 5 == 0:
            raw["physical_dimensions"] = _pick_dimensions(idx + 1)
        if idx % 3 == 0:
            raw["yarn_systems"] = _build_yarns(1 + idx % 2, idx, repeat)
        cases.append(
            Case(
                category="creative_application",
                intent=f"creative-application-{idx:04d}",
                raw_candidate=raw,
                expected_status="ok",
                prompt_context={"focus": "application"},
            )
        )
    return cases


def _build_physical_cases(count: int) -> list[Case]:
    cases: list[Case] = []
    for idx in range(count):
        raw, repeat, _dims = _creative_base(idx + 1)
        raw["physical_dimensions"] = _pick_dimensions(idx)
        if idx % 3 == 0:
            raw["application"] = _pick_application(idx + 2, mode=(idx % 3))
        if idx % 4 == 0:
            raw["dimensions"] = _dimensions_for_repeat(repeat, idx + 2, multiple=2)
        cases.append(
            Case(
                category="creative_physical",
                intent=f"creative-physical-{idx:04d}",
                raw_candidate=raw,
                expected_status="ok",
                prompt_context={"focus": "physical"},
            )
        )
    return cases


def _build_colourway_cases(count: int) -> list[Case]:
    cases: list[Case] = []
    colour_pool = PALETTE_NAMES + HEX_POOL + HEX_POOL_UPPER
    for idx in range(count):
        raw, repeat, _dims = _creative_base(idx + 2)
        cw_count = 1 + (idx % 3)
        raw["colourways"] = _pick_named_colourways(
            COLOURWAY_NAMES, colour_pool, idx, cw_count
        )
        if idx % 4 == 0:
            raw["application"] = _pick_application(idx, mode=idx % 4)
        if idx % 5 == 0:
            raw["physical_dimensions"] = _pick_dimensions(idx + 5)
        if idx % 3 == 0:
            raw["yarn_systems"] = _build_yarns(2, idx, repeat)
        cases.append(
            Case(
                category="creative_colourway",
                intent=f"creative-colourway-{idx:04d}",
                raw_candidate=raw,
                expected_status="ok",
                prompt_context={"focus": "colourway"},
            )
        )
    return cases


def _build_construction_cases(count: int) -> list[Case]:
    cases: list[Case] = []
    for idx in range(count):
        raw, _repeat, _dims = _creative_base(idx + 3)
        raw["construction"] = _pick_construction(idx)
        if idx % 4 == 0:
            raw["application"] = _pick_application(idx + 1, mode=idx % 4)
        if idx % 5 == 0:
            raw["physical_dimensions"] = _pick_dimensions(idx + 3)
        if idx % 3 == 0:
            raw["colourways"] = _pick_named_colourways(
                COLOURWAY_NAMES, PALETTE_NAMES + HEX_POOL + HEX_POOL_UPPER, idx, 1
            )
        cases.append(
            Case(
                category="creative_construction",
                intent=f"creative-construction-{idx:04d}",
                raw_candidate=raw,
                expected_status="ok",
                prompt_context={"focus": "construction"},
            )
        )
    return cases


def _build_motif_single_cases(kind: str, count: int) -> list[Case]:
    cases: list[Case] = []
    for idx in range(count):
        raw, _repeat, _dims = _creative_base(idx + 4)
        effect = MOTIF_EFFECTS[idx % len(MOTIF_EFFECTS)]
        palette_on = idx % 5 != 4
        motif_id = f"{kind}_{idx:03d}"
        motif = _motif(motif_id, kind, effect, idx, palette_on=palette_on)
        raw["motifs"] = [motif]
        if idx % 4 == 0:
            raw["application"] = _pick_application(idx + 2, mode=idx % 4)
        if idx % 7 == 0:
            raw["colourways"] = _pick_named_colourways(
                COLOURWAY_NAMES, PALETTE_NAMES + HEX_POOL + HEX_POOL_UPPER, idx, 1
            )
            panel_pattern = "covered"
            dims = (int(raw["dimensions"]["warp"]), int(raw["dimensions"]["weft"]))
            raw["panels"] = [
                _panel_doc(
                    "field",
                    tuple(_pick_region(dims, idx, panel_pattern).values()),
                    motif=motif_id,
                    colourway=raw["colourways"][0]["id"],  # type: ignore[index]
                    tile=idx % 2 == 0,
                    label=PANEL_LABELS[idx % len(PANEL_LABELS)] if idx % 3 == 0 else None,
                )
            ]
        if idx % 3 == 0:
            raw["constraints"] = _build_constraints(1 + idx % 4, idx)
        cases.append(
            Case(
                category=f"creative_motif_{kind}",
                intent=f"creative-motif-{kind}-{effect}-{idx:04d}",
                raw_candidate=raw,
                expected_status="ok",
                prompt_context={"focus": "motif", "motif_kind": kind},
            )
        )
    return cases


def _multi_motif_pool(idx: int, dims: tuple[int, int], repeat: tuple[int, int]) -> list[dict[str, object]]:
    kinds = list(CREATIVE_MOTIF_KINDS)
    colours = PALETTE_NAMES + HEX_POOL + HEX_POOL_UPPER
    count = 2 + (idx % 3)  # 2..4
    motifs: list[dict[str, object]] = []
    for j in range(count):
        kind = kinds[(idx + j * 2) % len(kinds)]
        effect = MOTIF_EFFECTS[((idx // 5) + j) % len(MOTIF_EFFECTS)]
        palette_on = (idx + j) % 5 != 4
        motif_id = f"motif_{j + 1}_{kind}"
        motif = _motif(
            motif_id,
            kind,
            effect,
            idx * 5 + j * 3,
            palette_on=palette_on,
            colour_pool=colours,
            key_cycle=j,
        )
        motifs.append(motif)
    return motifs


def _build_multi_motif_cases(count: int) -> list[Case]:
    cases: list[Case] = []
    for idx in range(count):
        raw, repeat, dims = _creative_base(idx + 5)
        motifs = _multi_motif_pool(idx, dims, repeat)
        raw["motifs"] = motifs
        if idx % 3 == 0:
            raw["application"] = _pick_application(idx, mode=idx % 4)
        if idx % 2 == 0:
            raw["colourways"] = _pick_named_colourways(
                COLOURWAY_NAMES, PALETTE_NAMES + HEX_POOL + HEX_POOL_UPPER, idx, 1 + idx % 2
            )
        if idx % 4 == 0:
            # Some multi-motif designs place one motif in a panel without covering the rest.
            pattern = "covered" if idx % 8 != 4 else "partial"
            region = _pick_region(dims, idx, pattern)
            panel: dict[str, object] = {
                "id": "accent",
                "region": {
                    "x": region["x"],
                    "y": region["y"],
                    "width": region["width"],
                    "height": region["height"],
                },
                "motif": motifs[0]["id"],
                "tile": idx % 2 == 0,
            }
            if idx % 3 == 0:
                panel["label"] = PANEL_LABELS[idx % len(PANEL_LABELS)]
            if raw.get("colourways"):
                panel["colourway"] = raw["colourways"][0]["id"]  # type: ignore[index]
            raw["panels"] = [panel]
        cases.append(
            Case(
                category="creative_multi_motif",
                intent=f"creative-multi-motif-{idx:04d}",
                raw_candidate=raw,
                expected_status="ok",
                prompt_context={"focus": "multi_motif", "motif_count": len(motifs)},
            )
        )
    return cases


def _build_panel_cases(count: int, *, multi_only: bool = False) -> list[Case]:
    cases: list[Case] = []
    for idx in range(count):
        raw, repeat, dims = _creative_base(idx + 6)
        raw["dimensions"] = {
            "warp": max(dims[0], 8),
            "weft": max(dims[1], 8),
        }
        # Ensure dimensions remain whole multiples of repeat.
        d_w = int(raw["dimensions"]["warp"])
        d_h = int(raw["dimensions"]["weft"])
        d_w = ((d_w + repeat[0] - 1) // repeat[0]) * repeat[0]
        d_h = ((d_h + repeat[1] - 1) // repeat[1]) * repeat[1]
        raw["dimensions"] = {"warp": d_w, "weft": d_h}
        dims = (d_w, d_h)

        pattern_cycle = (
            "covered",
            "partial",
            "out_of_bounds",
            "covered",
            "overlap_a",
            "out_of_bounds_both",
            "covered",
            "overlap_b",
        )
        motif_ids = [f"panel_motif_{idx % 5}"]
        motif_kind = ("grid", "stripes", "checker", "diamond", "border")[idx % 5]
        motif = _motif(
            motif_ids[0],
            motif_kind,
            MOTIF_EFFECTS[(idx // 5 + idx) % len(MOTIF_EFFECTS)],
            idx * 3 + 1,
            palette_on=idx % 4 != 3,
        )
        motifs = [motif]
        colourway_names = COLOURWAY_NAMES
        if idx % 3 != 2:
            raw["colourways"] = _pick_named_colourways(
                colourway_names, PALETTE_NAMES + HEX_POOL + HEX_POOL_UPPER, idx, 1 + idx % 2
            )
        raw["motifs"] = motifs
        multi = multi_only or (idx % 3 != 0)
        panels: list[dict[str, object]] = []
        pattern = pattern_cycle[idx % len(pattern_cycle)]
        region = _pick_region(dims, idx, pattern)
        panel1: dict[str, object] = {
            "id": "field",
            "region": region,
            "motif": motif_ids[0],
            "tile": idx % 2 == 0,
        }
        if raw.get("colourways"):
            panel1["colourway"] = raw["colourways"][idx % len(raw["colourways"])]["id"]  # type: ignore[index]
        if idx % 2 == 0:
            panel1["label"] = PANEL_LABELS[idx % len(PANEL_LABELS)]
        panels.append(panel1)
        if multi:
            # Add a second (and sometimes third) panel, possibly overlapping.
            if len(motifs) < 2 and idx % 2 == 0:
                second_motif = _motif(
                    "panel_accent",
                    ("diamond", "border", "stripes", "checker", "grid")[idx % 5],
                    MOTIF_EFFECTS[((idx // 5) + 2) % len(MOTIF_EFFECTS)],
                    idx * 5 + 7,
                    palette_on=idx % 5 != 0,
                )
                motifs.append(second_motif)
            second_pattern = ("overlap_b", "covered", "partial")[idx % 3]
            region2 = _pick_region(dims, idx + 1, second_pattern)
            if region2 == region:
                region2 = _pick_region(dims, idx + 1, "covered")
            panel2: dict[str, object] = {
                "id": "accent",
                "region": region2,
                "tile": idx % 3 == 0,
            }
            if idx % 4 != 1:
                panel2["motif"] = motifs[-1]["id"]
            if raw.get("colourways") and idx % 3 != 1:
                panel2["colourway"] = raw["colourways"][-1]["id"]  # type: ignore[index]
            if idx % 3 == 0:
                panel2["label"] = PANEL_LABELS[(idx + 5) % len(PANEL_LABELS)]
            panels.append(panel2)
            if idx % 5 == 0:
                third_region = _pick_region(dims, idx + 2, "covered")
                panel3: dict[str, object] = {
                    "id": "hem_band",
                    "region": third_region,
                    "motif": motifs[0]["id"],
                    "tile": True,
                    "label": PANEL_LABELS[(idx + 7) % len(PANEL_LABELS)],
                }
                panels.append(panel3)
        raw["panels"] = panels
        cases.append(
            Case(
                category="creative_multi_panel" if multi_only else "creative_panel",
                intent=("creative-multi-panel" if multi_only else "creative-panel")
                + f"-{idx:04d}",
                raw_candidate=raw,
                expected_status="ok",
                prompt_context={"focus": "multi_panel" if multi_only else "panel", "panel_count": len(panels)},
            )
        )
    return cases


def _build_limitation_cases(count: int) -> list[Case]:
    cases: list[Case] = []
    for idx in range(count):
        raw, repeat, _dims = _creative_base(idx + 7)
        d_w = max(8, repeat[0] * 2)
        d_h = max(8, repeat[1] * 2)
        raw["dimensions"] = {"warp": d_w, "weft": d_h}
        dims = (d_w, d_h)
        kind = ("border", "checker", "diamond", "stripes", "grid")[idx % 5]
        effect = MOTIF_EFFECTS[(idx // 5 + idx) % len(MOTIF_EFFECTS)]
        if idx % 3 == 0:
            # motif clipped: non-tiled small panel containing larger motif
            motif = _motif(
                "large_motif",
                kind,
                effect,
                idx + 2,
                palette_on=True,
            )
            if motif["width"] < 6 or motif["height"] < 6:
                motif = _motif(
                    "large_motif",
                    "diamond",
                    effect,
                    idx + 2,
                    palette_on=True,
                )
                motif["width"] = 8
                motif["height"] = 8
            region = {"x": 0, "y": 0, "width": min(2, d_w), "height": min(2, d_h)}
            panel = _panel_doc(
                "small",
                (region["x"], region["y"], region["width"], region["height"]),
                motif="large_motif",
                tile=False,
                label="Clipped motif panel",
            )
            panel_map = {"x": 0, "y": 0, "width": min(2, d_w), "height": min(2, d_h)}
            del panel_map
            raw["motifs"] = [motif]
            raw["panels"] = [panel]
            ctx_kind = "motif_clip"
        elif idx % 3 == 1:
            pattern = "partial"
            region = _pick_region(dims, idx, pattern)
            motif = _motif("limit_grid", "grid" if idx % 2 == 0 else kind, effect, idx, palette_on=True)
            panel = {
                "id": "wide",
                "region": region,
                "motif": "limit_grid",
                "tile": True,
                "label": "Out-of-bounds panel",
            }
            raw["motifs"] = [motif]
            raw["panels"] = [panel]
            ctx_kind = "panel_partial"
        else:
            pattern = "out_of_bounds" if idx % 2 == 0 else "out_of_bounds_both"
            region = _pick_region(dims, idx, pattern)
            motif = _motif("limit_border", "border", effect, idx, palette_on=True)
            panel = {
                "id": "external",
                "region": region,
                "motif": "limit_border",
                "tile": idx % 4 == 0,
                "label": "Out-of-bounds panel",
            }
            raw["motifs"] = [motif]
            raw["panels"] = [panel]
            ctx_kind = "panel_out_of_bounds"
        if idx % 2 == 0:
            raw["colourways"] = _pick_named_colourways(
                COLOURWAY_NAMES, PALETTE_NAMES + HEX_POOL + HEX_POOL_UPPER, idx, 1
            )
            raw["panels"][0]["colourway"] = raw["colourways"][0]["id"]  # type: ignore[index]
        if idx % 3 != 2:
            raw["application"] = _pick_application(idx, mode=idx % 4)
        cases.append(
            Case(
                category="creative_limitations",
                intent=f"creative-limitation-{ctx_kind}-{idx:04d}",
                raw_candidate=raw,
                expected_status="ok",
                prompt_context={"focus": "limitations", "limitation_kind": ctx_kind},
            )
        )
    return cases


def _rich_combined_raw(idx: int, *, universe: str = "train", force_multi: bool = True) -> dict[str, object]:
    pools = _creative_pools(universe)
    raw, repeat, dims = _creative_base(idx + 8)
    raw["application"] = _pick_application(idx, pool=pools["app_pool"], mode=idx % 4)
    raw["physical_dimensions"] = _pick_dimensions(idx + 4)
    raw["dimensions"] = _dimensions_for_repeat(repeat, idx + 2, multiple=2)
    dims = (int(raw["dimensions"]["warp"]), int(raw["dimensions"]["weft"]))
    raw["yarn_systems"] = _build_yarns(2 if idx % 2 == 0 else 4, idx, repeat)
    if idx % 2 == 0:
        raw["constraints"] = _build_constraints(1 + idx % 10, idx)
    if idx % 3 == 0:
        raw["transformations"] = _build_transformations(1 + idx % 4, idx)
    if idx % 4 == 0:
        raw["loom_target"] = _build_loom(2 + idx % 4, idx, repeat)
    if raw.get("loom_target") and raw.get("constraints"):
        loom = raw["loom_target"]
        constraints = raw["constraints"]
        if isinstance(loom, dict) and isinstance(constraints, dict):
            if constraints.get("max_shafts") is not None and loom.get("shafts") is not None:
                loom["shafts"] = min(24, max(int(loom["shafts"]), int(constraints["max_shafts"])))
            if constraints.get("max_treadles") is not None and loom.get("treadles") is not None:
                loom["treadles"] = min(
                    24, max(int(loom["treadles"]), int(constraints["max_treadles"]))
                )
    raw["colourways"] = _pick_named_colourways(
        pools["colourway_names"], pools["colour_pool"], idx, 1 + (idx % 3)
    )
    motif_kinds = ("grid", "stripes", "checker", "diamond", "border")
    motif_count = 2 + (idx % 2) if force_multi else 1
    motifs: list[dict[str, object]] = []
    for j in range(motif_count):
        kind = motif_kinds[(idx + j * 2) % len(motif_kinds)]
        effect = MOTIF_EFFECTS[((idx // 5) + j) % len(MOTIF_EFFECTS)]
        motif_id = f"{pools['motif_prefix']}rich_{idx:03d}_{j}"
        motif = _motif(
            motif_id,
            kind,
            effect,
            idx * 3 + j * 5,
            palette_on=(idx + j) % 4 != 3,
            colour_pool=pools["colour_pool"],
            key_cycle=j,
        )
        motifs.append(motif)
    raw["motifs"] = motifs
    panel_count = 2 + (idx % 2) if force_multi else 1
    panels: list[dict[str, object]] = []
    panel_ids = ("field", "accent", "band")
    patterns = ("covered", "overlap_b", "partial")
    for j in range(panel_count):
        region = _pick_region(dims, idx + j, patterns[j % len(patterns)])
        panel: dict[str, object] = {
            "id": panel_ids[j % len(panel_ids)],
            "region": region,
            "motif": motifs[j % len(motifs)]["id"],
            "colourway": raw["colourways"][j % len(raw["colourways"])]["id"],  # type: ignore[index]
            "tile": (idx + j) % 3 != 0,
        }
        if (idx + j) % 2 == 0:
            panel["label"] = PANEL_LABELS[(idx + j) % len(PANEL_LABELS)]
        panels.append(panel)
    raw["panels"] = panels
    raw["construction"] = _pick_construction(idx + 3)
    if idx % 6 == 0:
        raw["design_id"] = f"{pools['motif_prefix']}design_{idx:04d}"
    if idx % 7 == 0:
        raw["notes"] = f"combined study {idx}"
    return raw


def _build_rich_cases(count: int) -> list[Case]:
    cases: list[Case] = []
    for idx in range(count):
        raw = _rich_combined_raw(idx, universe="train", force_multi=True)
        cases.append(
            Case(
                category="creative_rich_combined",
                intent=f"creative-rich-combined-{idx:04d}",
                raw_candidate=raw,
                expected_status="ok",
                prompt_context={
                    "focus": "rich_combined",
                    "motif_count": len(raw["motifs"]),
                    "panel_count": len(raw["panels"]),
                },
            )
        )
    return cases


def _build_unseen_cases(count: int) -> list[Case]:
    cases: list[Case] = []
    for idx in range(count):
        raw, repeat, dims = _creative_base(idx + 9, universe="unseen")
        # Unseen combination universe: specific product/palette/motif/panel mixes.
        raw["application"] = _pick_application(idx, pool="unseen", mode=3)
        raw["physical_dimensions"] = _pick_dimensions(idx + 7)
        raw["colourways"] = _pick_named_colourways(
            UNSEEN_COLOURWAY_NAMES,
            ("#123456", "#abcdef", "#ffd700", "#112233", "cream", "navy", "gold", "purple", "grey"),
            idx,
            1 + (idx % 2),
        )
        kinds = ("border", "diamond", "checker", "stripes", "grid")
        kind = kinds[idx % len(kinds)]
        effect = MOTIF_EFFECTS[(idx * 3) % len(MOTIF_EFFECTS)]
        motif = _motif(
            f"unseen_{idx:03d}_{kind}",
            kind,
            effect,
            idx * 2 + 1,
            palette_on=idx % 4 != 0,
            colour_pool=("#123456", "#abcdef", "#ffd700", "#112233", "cream", "navy", "gold", "purple", "grey", "#f5f5dc"),
        )
        raw["motifs"] = [motif]
        raw["dimensions"] = _dimensions_for_repeat(repeat, idx + 4, multiple=2)
        dims = (int(raw["dimensions"]["warp"]), int(raw["dimensions"]["weft"]))
        if idx % 2 == 0:
            region = _pick_region(dims, idx, "covered")
            raw["panels"] = [
                _panel_doc(
                    "field",
                    (region["x"], region["y"], region["width"], region["height"]),
                    motif=motif["id"],
                    colourway=raw["colourways"][0]["id"],  # type: ignore[index]
                    tile=True,
                    label="Unseen field",
                )
            ]
        if idx % 3 == 0:
            raw["construction"] = _pick_construction(idx + 2)
        if idx % 2 == 1:
            raw["yarn_systems"] = _build_yarns(2, idx, repeat)
        if idx % 5 == 0:
            raw["constraints"] = _build_constraints(4 + idx % 5, idx)
        cases.append(
            Case(
                category="creative_unseen",
                intent=f"creative-unseen-combo-{idx:04d}",
                raw_candidate=raw,
                expected_status="ok",
                prompt_context={"focus": "unseen"},
            )
        )
    return cases


def _build_update_cases(count: int, *, universe: str = "train") -> list[Case]:
    cases: list[Case] = []
    pools = _creative_pools(universe)
    update_kinds = (
        "application_style",
        "application_use",
        "application_product",
        "physical_width",
        "physical_length",
        "colourways_change",
        "colourways_add",
        "colourways_remove",
        "motif_effect",
        "motif_kind",
        "motif_direction",
        "motif_cell",
        "motif_period",
        "motif_margin",
        "motif_palette",
        "motif_rows",
        "motif_size",
        "panel_region",
        "panel_tile",
        "panel_label",
        "construction_finish",
        "construction_join",
        "construction_layers",
        "construction_notes",
        "add_motif",
        "remove_motif",
        "add_panel",
        "remove_panel",
        "combo_style_length_finish",
        "combo_add_motif_panel_label",
        "combo_effect_palette_region",
        "combo_remove_motif_tile",
    )
    for idx in range(count):
        kind = update_kinds[idx % len(update_kinds)]
        prev, final, patch = _make_update_pair(kind, idx, pools, universe)
        previous_prompt = _describe_raw_brief(prev)
        refinement_text = _refinement_text(patch, final)
        cases.append(
            Case(
                category="creative_update",
                intent=f"creative-update-{kind}-{idx:04d}",
                raw_candidate=final,
                expected_status="ok",
                metadata={
                    "previous_prompt": previous_prompt,
                    "update_patch": patch,
                },
                prompt_context={
                    "focus": "update",
                    "previous_prompt": previous_prompt,
                    "update_patch": patch,
                    "refinement_text": refinement_text,
                    "update_kind": kind,
                    "legacy": universe != "train",
                },
            )
        )
    return cases


def _update_base_raw(idx: int, pools: dict[str, Any], *, universal: bool = False) -> dict[str, object]:
    family = ("plain", "basket", "twill", "satin", "diamond", "herringbone")[idx % 6]
    raw = _structure_config(family, idx * 5 + 2)
    raw.pop("notes", None)
    raw.pop("design_id", None)
    repeat = _repeat_of(raw)
    raw["dimensions"] = _dimensions_for_repeat(repeat, idx + 1, multiple=2)
    dims = (int(raw["dimensions"]["warp"]), int(raw["dimensions"]["weft"]))
    raw["application"] = _pick_application(idx + 3, pool=pools["app_pool"], mode=3)
    raw["physical_dimensions"] = _pick_dimensions(idx + 11)
    raw["colourways"] = _pick_named_colourways(
        pools["colourway_names"], pools["colour_pool"], idx + 2, 1
    )
    kind = ("stripes", "checker", "diamond", "border")[idx % 4]
    motif = _motif(
        f"{pools['motif_prefix']}m1_{idx:03d}",
        kind,
        MOTIF_EFFECTS[(idx // 4) % len(MOTIF_EFFECTS)],
        idx * 2 + 1,
        palette_on=True,
        colour_pool=pools["colour_pool"],
    )
    raw["motifs"] = [motif]
    region = _pick_region(dims, idx, "covered")
    raw["panels"] = [
        _panel_doc(
            "field",
            (region["x"], region["y"], region["width"], region["height"]),
            motif=motif["id"],
            colourway=raw["colourways"][0]["id"],  # type: ignore[index]
            tile=idx % 2 == 0,
            label=PANEL_LABELS[idx % len(PANEL_LABELS)],
        )
    ]
    raw["construction"] = {
        "finish": FINISHES[idx % len(FINISHES)],
        "join": JOINS[idx % len(JOINS)],
        "layers": (1, 2, 3)[idx % 3],
        "notes": NOTES[idx % len(NOTES)],
    }
    return raw


def _grid_motif_for_update(motif_id: str, effect: str, idx: int) -> dict[str, object]:
    motif = _motif(motif_id, "grid", effect, idx, palette_on=True)
    assert motif["kind"] == "grid"
    return motif


def _make_update_pair(
    kind: str,
    idx: int,
    pools: dict[str, Any],
    universe: str,
) -> tuple[dict[str, object], dict[str, object], dict[str, object]]:
    universal = universe != "train"
    prev = _update_base_raw(idx, pools, universal=universal)
    final = copy.deepcopy(prev)
    patch: dict[str, object] = {}
    effect_alt = MOTIF_EFFECTS[(idx + 1) % len(MOTIF_EFFECTS)]
    effect_alt2 = MOTIF_EFFECTS[(idx + 2) % len(MOTIF_EFFECTS)]
    application = final["application"]
    assert isinstance(application, dict)
    if kind == "application_style":
        old_style = application.get("style", pools["styles"][idx % len(pools["styles"])])
        new_style = pools["styles"][(idx + 3) % len(pools["styles"])]
        if new_style == old_style:
            new_style = pools["styles"][(idx + 4) % len(pools["styles"])]
        prev["application"]["style"] = old_style  # type: ignore[index]
        application["style"] = new_style
        patch["application.style"] = new_style
    elif kind == "application_use":
        old_use = application.get("use", pools["uses"][idx % len(pools["uses"])])
        new_use = pools["uses"][(idx + 2) % len(pools["uses"])]
        if new_use == old_use:
            new_use = pools["uses"][(idx + 3) % len(pools["uses"])]
        prev["application"]["use"] = old_use  # type: ignore[index]
        application["use"] = new_use
        patch["application.use"] = new_use
    elif kind == "application_product":
        old_product = application["product"]
        products = pools["products"]
        new_product = products[(idx + 2) % len(products)]
        if new_product == old_product:
            new_product = products[(idx + 3) % len(products)]
        application["product"] = new_product
        patch["application.product"] = new_product
    elif kind == "physical_width":
        width = int(final["physical_dimensions"]["width_cm"])  # type: ignore[index]
        new_width = 12 + (width + 5 + idx) % 80
        if new_width == width:
            new_width += 1
        final["physical_dimensions"]["width_cm"] = new_width  # type: ignore[index]
        patch["physical_dimensions.width_cm"] = new_width
    elif kind == "physical_length":
        length = int(final["physical_dimensions"]["length_cm"])  # type: ignore[index]
        new_length = 20 + (length + 15 + idx) % 220
        if new_length == length:
            new_length += 1
        final["physical_dimensions"]["length_cm"] = new_length  # type: ignore[index]
        patch["physical_dimensions.length_cm"] = new_length
    elif kind == "colourways_change":
        new_colourways = _pick_named_colourways(
            pools["colourway_names"], pools["colour_pool"], idx + 7, 2
        )
        old_id = final["colourways"][0]["id"]  # type: ignore[index]
        new_first_id = new_colourways[0]["id"]
        if any(p.get("colourway") == old_id for p in final["panels"]):  # type: ignore[union-attr]
            for p in final["panels"]:  # type: ignore[union-attr]
                if p.get("colourway") == old_id:
                    p["colourway"] = new_first_id
        final["colourways"] = new_colourways
        patch["colourways"] = [item["id"] for item in new_colourways]
    elif kind == "colourways_add":
        old_names = {item["id"] for item in final["colourways"]}  # type: ignore[union-attr]
        new_cw = _pick_named_colourways(
            pools["colourway_names"],
            pools["colour_pool"],
            idx + 13,
            1,
        )[0]
        if new_cw["id"] in old_names:
            new_cw["id"] = pools["colourway_names"][(idx + 17) % len(pools["colourway_names"])]
            if new_cw["id"] in old_names:
                new_cw["id"] = f"extra_{idx % 50}"
        final["colourways"].append(new_cw)  # type: ignore[union-attr]
        patch["colourways.add"] = new_cw
    elif kind == "colourways_remove":
        second = _pick_named_colourways(
            pools["colourway_names"], pools["colour_pool"], idx + 19, 2
        )[1]
        first = final["colourways"][0]
        if first["id"] == second["id"]:
            second["id"] = f"remove_{idx % 50}"
        prev["colourways"].append(copy.deepcopy(second))  # type: ignore[union-attr]
        final["colourways"].append(copy.deepcopy(second))  # type: ignore[union-attr]
        removed_id = second["id"]
        final["colourways"] = [item for item in final["colourways"] if item["id"] != removed_id]
        for panel in final["panels"]:  # type: ignore[union-attr]
            if panel.get("colourway") == removed_id:
                panel.pop("colourway", None)
        patch["colourways.remove"] = removed_id
    elif kind == "motif_effect":
        prev["motifs"][0]["effect"] = final["motifs"][0]["effect"]  # type: ignore[index]
        final["motifs"][0]["effect"] = effect_alt  # type: ignore[index]
        patch["motifs[0].effect"] = effect_alt
    elif kind == "motif_kind":
        old_kind = final["motifs"][0]["kind"]  # type: ignore[index]
        new_kind = ("checker", "diamond", "stripes", "border")[(idx + 1) % 4]
        if new_kind == old_kind:
            new_kind = ("checker", "diamond", "stripes", "border")[(idx + 2) % 4]
        new_motif = _motif(
            final["motifs"][0]["id"],  # type: ignore[index]
            new_kind,
            final["motifs"][0]["effect"],  # type: ignore[index]
            idx * 2 + 5,
            palette_on=True,
            colour_pool=pools["colour_pool"],
        )
        final["motifs"][0] = new_motif
        patch["motifs[0].kind"] = new_kind
        if "palette" in new_motif:
            patch["motifs[0].palette"] = new_motif["palette"]
    elif kind == "motif_direction":
        old = _motif(
            final["motifs"][0]["id"],  # type: ignore[index]
            "stripes",
            final["motifs"][0]["effect"],  # type: ignore[index]
            idx,
            palette_on=True,
            colour_pool=pools["colour_pool"],
        )
        old["direction"] = "vertical"
        prev["motifs"][0] = old
        new = copy.deepcopy(old)
        new["direction"] = "horizontal"
        final["motifs"][0] = new
        patch["motifs[0].direction"] = "horizontal"
    elif kind == "motif_cell":
        old = _motif(
            final["motifs"][0]["id"],  # type: ignore[index]
            "checker",
            final["motifs"][0]["effect"],  # type: ignore[index]
            idx,
            palette_on=True,
            colour_pool=pools["colour_pool"],
        )
        old["cell"] = 2
        prev["motifs"][0] = old
        new = copy.deepcopy(old)
        new["cell"] = 4
        final["motifs"][0] = new
        patch["motifs[0].cell"] = 4
    elif kind == "motif_period":
        old = _motif(
            final["motifs"][0]["id"],  # type: ignore[index]
            "stripes",
            final["motifs"][0]["effect"],  # type: ignore[index]
            idx,
            palette_on=True,
            colour_pool=pools["colour_pool"],
        )
        old["period"] = 2
        prev["motifs"][0] = old
        new = copy.deepcopy(old)
        new["period"] = 4
        final["motifs"][0] = new
        patch["motifs[0].period"] = 4
    elif kind == "motif_margin":
        old = _motif(
            final["motifs"][0]["id"],  # type: ignore[index]
            "border",
            final["motifs"][0]["effect"],  # type: ignore[index]
            idx,
            palette_on=True,
            colour_pool=pools["colour_pool"],
        )
        old["width"] = 8
        old["height"] = 8
        old["margin"] = 1
        prev["motifs"][0] = old
        new = copy.deepcopy(old)
        new["margin"] = 2
        final["motifs"][0] = new
        patch["motifs[0].margin"] = 2
    elif kind == "motif_palette":
        old_motif = _motif(
            final["motifs"][0]["id"],  # type: ignore[index]
            "checker",
            final["motifs"][0]["effect"],  # type: ignore[index]
            idx,
            palette_on=True,
            colour_pool=pools["colour_pool"],
        )
        old_motif["palette"] = {"on": "red", "off": "white"}
        prev["motifs"][0] = old_motif
        new_motif = copy.deepcopy(old_motif)
        new_motif["palette"] = {"on": "gold", "off": "#112233"}
        final["motifs"][0] = new_motif
        patch["motifs[0].palette"] = {"on": "gold", "off": "#112233"}
    elif kind == "motif_rows":
        old_grid = _grid_motif_for_update(
            final["motifs"][0]["id"],  # type: ignore[index]
            final["motifs"][0]["effect"],  # type: ignore[index]
            idx,
        )
        old_grid["width"] = 4
        old_grid["height"] = 4
        old_grid["rows"] = ["X.X.", ".X.X", "X.X.", ".X.X"]
        old_grid["palette"] = {"X": "gold"}
        prev["motifs"][0] = old_grid
        new_grid = copy.deepcopy(old_grid)
        new_grid["rows"] = ["XXXX", "X..X", "X..X", "XXXX"]
        final["motifs"][0] = new_grid
        patch["motifs[0].rows"] = new_grid["rows"]
    elif kind == "motif_size":
        old_motif = _motif(
            final["motifs"][0]["id"],  # type: ignore[index]
            "diamond",
            final["motifs"][0]["effect"],  # type: ignore[index]
            idx,
            palette_on=True,
            colour_pool=pools["colour_pool"],
        )
        old_motif["width"] = 8
        old_motif["height"] = 8
        prev["motifs"][0] = old_motif
        new_motif = copy.deepcopy(old_motif)
        new_motif["width"] = 12
        new_motif["height"] = 12
        final["motifs"][0] = new_motif
        patch["motifs[0].width"] = 12
        patch["motifs[0].height"] = 12
    elif kind == "panel_region":
        dims_raw = final["dimensions"]
        dims = (
            int(dims_raw["warp"]),  # type: ignore[index]
            int(dims_raw["weft"]),  # type: ignore[index]
        )
        new_region = _pick_region(dims, idx + 2, "covered")
        final["panels"][0]["region"] = new_region  # type: ignore[index]
        patch["panels[0].region"] = new_region
    elif kind == "panel_tile":
        new_tile = not bool(final["panels"][0].get("tile", True))  # type: ignore[index]
        final["panels"][0]["tile"] = new_tile  # type: ignore[index]
        patch["panels[0].tile"] = new_tile
    elif kind == "panel_label":
        new_label = PANEL_LABELS[(idx + 4) % len(PANEL_LABELS)]
        final["panels"][0]["label"] = new_label  # type: ignore[index]
        patch["panels[0].label"] = new_label
    elif kind == "construction_finish":
        new_finish = FINISHES[(idx + 4) % len(FINISHES)]
        final["construction"]["finish"] = new_finish  # type: ignore[index]
        patch["construction.finish"] = new_finish
    elif kind == "construction_join":
        new_join = JOINS[(idx + 3) % len(JOINS)]
        final["construction"]["join"] = new_join  # type: ignore[index]
        patch["construction.join"] = new_join
    elif kind == "construction_layers":
        old_layers = int(final["construction"].get("layers", 1))  # type: ignore[union-attr]
        new_layers = 2 if old_layers == 1 else (3 if old_layers == 2 else 1)
        final["construction"]["layers"] = new_layers  # type: ignore[index]
        patch["construction.layers"] = new_layers
    elif kind == "construction_notes":
        new_notes = NOTES[(idx + 5) % len(NOTES)]
        final["construction"]["notes"] = new_notes  # type: ignore[index]
        patch["construction.notes"] = new_notes
    elif kind == "add_motif":
        new_motif = _motif(
            f"{pools['motif_prefix']}m2_{idx:03d}",
            ("diamond", "border", "checker", "stripes", "grid")[idx % 5],
            effect_alt2,
            idx * 3 + 7,
            palette_on=True,
            colour_pool=pools["colour_pool"],
        )
        final["motifs"].append(new_motif)  # type: ignore[union-attr]
        patch["motifs.add"] = new_motif
    elif kind == "remove_motif":
        second = _motif(
            f"{pools['motif_prefix']}m2_{idx:03d}",
            ("checker", "diamond", "border", "stripes")[(idx + 1) % 4],
            effect_alt,
            idx * 3 + 9,
            palette_on=True,
            colour_pool=pools["colour_pool"],
        )
        prev["motifs"].append(second)  # type: ignore[union-attr]
        removed_id = second["id"]
        patch["motifs.remove"] = removed_id
    elif kind == "add_panel":
        dims_raw = final["dimensions"]
        dims = (int(dims_raw["warp"]), int(dims_raw["weft"]))  # type: ignore[index]
        region = _pick_region(dims, idx + 3, "covered")
        new_panel = _panel_doc(
            "accent",
            (region["x"], region["y"], region["width"], region["height"]),
            motif=final["motifs"][0]["id"],  # type: ignore[index]
            colourway=final["colourways"][0]["id"],  # type: ignore[index]
            tile=idx % 2 == 1,
            label=PANEL_LABELS[(idx + 3) % len(PANEL_LABELS)],
        )
        final["panels"].append(new_panel)  # type: ignore[union-attr]
        patch["panels.add"] = new_panel
    elif kind == "remove_panel":
        dims_raw = final["dimensions"]
        dims = (int(dims_raw["warp"]), int(dims_raw["weft"]))  # type: ignore[index]
        region = _pick_region(dims, idx + 4, "covered")
        second = _panel_doc(
            "accent",
            (region["x"], region["y"], region["width"], region["height"]),
            motif=final["motifs"][0]["id"],  # type: ignore[index]
            colourway=final["colourways"][0]["id"],  # type: ignore[index]
            tile=False,
            label=PANEL_LABELS[(idx + 4) % len(PANEL_LABELS)],
        )
        prev["panels"].append(second)  # type: ignore[union-attr]
        patch["panels.remove"] = second["id"]
    elif kind == "combo_style_length_finish":
        new_style = pools["styles"][(idx + 3) % len(pools["styles"])]
        old_length = int(final["physical_dimensions"]["length_cm"])  # type: ignore[index]
        new_length = 30 + (idx * 7) % 200
        if new_length == old_length:
            new_length += 5
        new_finish = FINISHES[(idx + 4) % len(FINISHES)]
        prev["application"]["style"] = pools["styles"][(idx + 1) % len(pools["styles"])]  # type: ignore[index]
        final["application"]["style"] = new_style  # type: ignore[index]
        final["physical_dimensions"]["length_cm"] = new_length  # type: ignore[index]
        final["construction"]["finish"] = new_finish  # type: ignore[index]
        patch["application.style"] = new_style
        patch["physical_dimensions.length_cm"] = new_length
        patch["construction.finish"] = new_finish
    elif kind == "combo_add_motif_panel_label":
        new_motif = _motif(
            f"{pools['motif_prefix']}m2_{idx:03d}",
            "border",
            effect_alt,
            idx * 4 + 3,
            palette_on=True,
            colour_pool=pools["colour_pool"],
        )
        final["motifs"].append(new_motif)  # type: ignore[union-attr]
        dims_raw = final["dimensions"]
        dims = (int(dims_raw["warp"]), int(dims_raw["weft"]))  # type: ignore[index]
        region = _pick_region(dims, idx + 5, "covered")
        new_panel = _panel_doc(
            "band",
            (region["x"], region["y"], region["width"], region["height"]),
            motif=new_motif["id"],
            colourway=final["colourways"][0]["id"],  # type: ignore[index]
            tile=True,
            label=PANEL_LABELS[(idx + 6) % len(PANEL_LABELS)],
        )
        final["panels"].append(new_panel)  # type: ignore[union-attr]
        new_label = PANEL_LABELS[(idx + 7) % len(PANEL_LABELS)]
        final["panels"][0]["label"] = new_label  # type: ignore[index]
        patch["motifs.add"] = new_motif
        patch["panels.add"] = new_panel
        patch["panels[0].label"] = new_label
    elif kind == "combo_effect_palette_region":
        final["motifs"][0]["effect"] = effect_alt  # type: ignore[index]
        palette = {"on": "navy", "off": "#aabbcc"}
        if "palette" in final["motifs"][0]:  # type: ignore[operator]
            final["motifs"][0]["palette"] = palette  # type: ignore[index]
        else:
            final["motifs"][0]["palette"] = palette  # type: ignore[index]
        dims_raw = final["dimensions"]
        dims = (int(dims_raw["warp"]), int(dims_raw["weft"]))  # type: ignore[index]
        new_region = _pick_region(dims, idx + 6, "covered")
        final["panels"][0]["region"] = new_region  # type: ignore[index]
        patch["motifs[0].effect"] = effect_alt
        patch["motifs[0].palette"] = palette
        patch["panels[0].region"] = new_region
    elif kind == "combo_remove_motif_tile":
        second = _motif(
            f"{pools['motif_prefix']}m2_{idx:03d}",
            "checker",
            effect_alt2,
            idx * 4 + 9,
            palette_on=True,
            colour_pool=pools["colour_pool"],
        )
        prev["motifs"].append(second)  # type: ignore[union-attr]
        new_tile = not bool(final["panels"][0].get("tile", True))  # type: ignore[index]
        final["panels"][0]["tile"] = new_tile  # type: ignore[index]
        patch["motifs.remove"] = second["id"]
        patch["panels[0].tile"] = new_tile
    else:
        raise ValueError(kind)
    if not patch:
        raise ValueError(f"empty update patch for {kind}")
    return prev, final, patch


def _describe_raw_brief(raw: dict[str, object]) -> str:
    facts = _facts_from_raw(raw)
    pieces = _component_list(facts, raw, "", style="natural", salt=0)
    text = "; ".join(pieces)
    if not text:
        text = "an unspecified woven design"
    return text[:1].upper() + text[1:] + "."


def _refinement_text(patch: dict[str, object], final_raw: dict[str, object]) -> str:
    motifs = final_raw.get("motifs") or []
    panels = final_raw.get("panels") or []
    del panels
    parts: list[str] = []
    for key, value in patch.items():
        if key == "application.style":
            parts.append(f'set the application style to "{value}"')
        elif key == "application.use":
            parts.append(f'set the application use to "{value}"')
        elif key == "application.product":
            parts.append(f'change the product to "{value}"')
        elif key == "physical_dimensions.width_cm":
            parts.append(f"set the width to {value} cm")
        elif key == "physical_dimensions.length_cm":
            parts.append(f"set the length to {value} cm")
        elif key == "colourways":
            parts.append("replace the colourways with " + ", ".join(str(item) for item in value))  # type: ignore[union-attr]
        elif key == "colourways.add":
            cid = value.get("id") if isinstance(value, dict) else value
            parts.append(f"add a colourway named {cid}")
        elif key == "colourways.remove":
            parts.append(f"remove the colourway {value}")
        elif key.startswith("motifs[0]."):
            field_name = key.split(".", 1)[1]
            motif_id = None
            if isinstance(motifs, list) and motifs and isinstance(motifs[0], dict):
                motif_id = motifs[0].get("id")
            subject = f"motif {motif_id}" if motif_id else "the first motif"
            if field_name == "effect":
                parts.append(f"change {subject} effect to {value}")
            elif field_name == "kind":
                parts.append(f"change {subject} kind to {value}")
            elif field_name == "direction":
                parts.append(f"change {subject} direction to {value}")
            elif field_name == "cell":
                parts.append(f"set {subject} cell size to {value}")
            elif field_name == "period":
                parts.append(f"set {subject} period to {value}")
            elif field_name == "margin":
                parts.append(f"set {subject} margin to {value}")
            elif field_name == "palette":
                rendered = ", ".join(
                    f"{k}={v}" for k, v in sorted(value.items())  # type: ignore[union-attr]
                )
                parts.append(f"change {subject} palette to {rendered}")
            elif field_name == "rows":
                rendered = " / ".join(str(row) for row in value)  # type: ignore[union-attr]
                parts.append(f"change {subject} rows to {rendered}")
            elif field_name in ("width", "height"):
                parts.append(f"set {subject} {field_name} to {value}")
            else:
                parts.append(f"change {subject} {field_name} to {value}")
        elif key.startswith("panels[0]."):
            field_name = key.split(".", 1)[1]
            if field_name == "region" and isinstance(value, dict):
                parts.append(
                    "move the first panel to region "
                    f"x={value['x']}, y={value['y']}, width={value['width']}, height={value['height']}"
                )
            elif field_name == "tile":
                parts.append(
                    "set the first panel tiling to " + ("true" if value else "false")
                )
            elif field_name == "label":
                parts.append(f'set the first panel label to "{value}"')
            else:
                parts.append(f"change the first panel {field_name} to {value}")
        elif key.startswith("construction."):
            field_name = key.split(".", 1)[1]
            parts.append(f"change construction {field_name} to {value}")
        elif key == "motifs.add":
            motif_id = value.get("id") if isinstance(value, dict) else value
            kind = value.get("kind") if isinstance(value, dict) else None
            if kind:
                parts.append(f"add a new {kind} motif named {motif_id}")
            else:
                parts.append(f"add a new motif named {motif_id}")
        elif key == "motifs.remove":
            parts.append(f"remove motif {value}")
        elif key == "panels.add":
            panel_id = value.get("id") if isinstance(value, dict) else value
            parts.append(f"add a new panel named {panel_id}")
        elif key == "panels.remove":
            parts.append(f"remove panel {value}")
        else:
            parts.append(f"set {key} to {value}")
    if len(parts) == 1:
        return parts[0]
    if len(parts) == 2:
        return parts[0] + " and " + parts[1]
    return ", ".join(parts[:-1]) + ", and " + parts[-1]


def _build_creative_negative_cases(
    counts: dict[str, int], *, universe: str = "train"
) -> list[Case]:
    pools = _creative_pools(universe)
    cases: list[Case] = []
    colour_pool = pools["colour_pool"]

    def creative_bits(idx: int, *, with_structure: bool = True) -> dict[str, object]:
        raw, _repeat, _dims = _creative_base(idx + 10, universe=universe)
        if not with_structure:
            raw.pop("structure", None)
            raw.pop("variant", None)
            raw.pop("repeat", None)
            raw.pop("parameters", None)
        raw["application"] = _pick_application(idx, pool=pools["app_pool"], mode=3)
        raw["physical_dimensions"] = _pick_dimensions(idx + 5)
        raw["colourways"] = _pick_named_colourways(
            pools["colourway_names"], colour_pool, idx + 1, 1
        )
        motif = _motif(
            f"{pools['motif_prefix']}neg_{idx:03d}",
            ("stripes", "border", "checker", "diamond", "grid")[idx % 5],
            MOTIF_EFFECTS[idx % len(MOTIF_EFFECTS)],
            idx * 2 + 1,
            palette_on=True,
            colour_pool=colour_pool,
        )
        raw["motifs"] = [motif]
        if idx % 2 == 0:
            raw["construction"] = _pick_construction(idx + 1)
        return raw

    # creative_ambiguous: missing structure or missing variant while retaining creative fields.
    amb_count = counts["creative_ambiguous"]
    for idx in range(amb_count):
        if idx % 2 == 0:
            raw = creative_bits(idx, with_structure=False)
            cue = "no weave structure was specified, though the creative details are present"
            scene = "Ask which structure should be used while keeping the creative fields."
            intent = f"creative-ambiguous-missing-structure-{idx:04d}"
        else:
            family = ("twill", "diamond", "herringbone", "satin")[idx % 4]
            raw = creative_bits(idx, with_structure=True)
            # Remove explicit variant for families requiring one.
            raw["structure"] = family
            raw.pop("variant", None)
            raw.pop("dimensions", None)
            if family == "twill":
                raw["repeat"] = _rep(4, 4)
            elif family == "diamond":
                raw["repeat"] = _rep(8, 8)
            elif family == "herringbone":
                raw["repeat"] = _rep(8, 4)
            else:
                raw.pop("repeat", None)
            raw.pop("parameters", None)
            cue = f"no {family} variant was specified, though the creative details are present"
            scene = f"Ask which {family} variant to use while retaining the creative fields."
            intent = f"creative-ambiguous-missing-variant-{family}-{idx:04d}"
        cases.append(
            Case(
                category="creative_ambiguous",
                intent=intent,
                raw_candidate=raw,
                expected_status="clarify",
                prompt_context={"cue": cue, "scene": scene, "creative_negative": True},
            )
        )

    # creative_conflict: contradictory legacy settings plus valid creative context.
    conflict_count = counts["creative_conflict"]
    for idx in range(conflict_count):
        mode = idx % 5
        if mode == 0:
            raw = creative_bits(idx)
            raw["structure"] = "twill"
            raw["variant"] = "2/2"
            raw["repeat"] = _rep(4, 4)
            raw["dimensions"] = _rep(8, 8)
            raw["parameters"] = {"warp_over": 3, "weft_over": 1}
            cue = "the stated warp_over 3 and weft_over 1 conflict with twill 2/2"
            scene = "Clarify the conflicting twill float counts while preserving creative fields."
            intent = f"creative-conflict-twill-counts-{idx:04d}"
        elif mode == 1:
            raw = creative_bits(idx)
            raw["structure"] = "satin"
            raw["variant"] = "5-end"
            raw["repeat"] = _rep(5, 5)
            raw["dimensions"] = _rep(10, 10)
            raw["parameters"] = {"move": 4}
            cue = "move 4 conflicts with 5-end satin"
            scene = "Clarify the satin move conflict while preserving creative fields."
            intent = f"creative-conflict-satin-move-{idx:04d}"
        elif mode == 2:
            raw = creative_bits(idx)
            raw["structure"] = "plain"
            raw["variant"] = "plain"
            raw["repeat"] = _rep(2, 2)
            raw["dimensions"] = _rep(3, 3)
            raw.pop("parameters", None)
            cue = "dimensions 3x3 are not a whole multiple of the 2x2 repeat"
            scene = "Clarify the dimension conflict while preserving creative fields."
            intent = f"creative-conflict-dimensions-{idx:04d}"
        elif mode == 3:
            raw = creative_bits(idx)
            raw["structure"] = "diamond"
            raw["variant"] = "2/2"
            raw["repeat"] = _rep(8, 8)
            raw["dimensions"] = _rep(16, 16)
            raw["parameters"] = {"block": 2}
            cue = "block 2 conflicts with diamond 2/2 requiring block 4"
            scene = "Clarify the diamond block conflict while preserving creative fields."
            intent = f"creative-conflict-diamond-block-{idx:04d}"
        else:
            raw = creative_bits(idx, with_structure=False)
            raw["schema_version"] = SCHEMA_VERSION
            raw["status"] = "clarify"
            left, right = ("plain", "twill") if idx % 2 == 0 else ("basket", "diamond")
            raw["clarifications"] = [
                {
                    "question": "More than one structure was mentioned. Which one should be used?",
                    "field": "structure",
                    "reason": "Conflicting structure mentions.",
                    "candidates": [left, right],
                }
            ]
            cue = f"both {left} and {right} were mentioned as the structure"
            scene = "Clarify the conflicting structure mentions while keeping the creative fields."
            intent = f"creative-conflict-structure-{left}-{right}-{idx:04d}"
        cases.append(
            Case(
                category="creative_conflict",
                intent=intent,
                raw_candidate=raw,
                expected_status="clarify",
                prompt_context={"cue": cue, "scene": scene, "creative_negative": True},
            )
        )

    # creative_unsupported: unsupported structure/variant/step/repeat with creative context.
    uns_count = counts["creative_unsupported"]
    for idx in range(uns_count):
        mode = idx % 4
        if mode == 0:
            term = ("jacquard", "waffle", "double cloth", "broken twill", "rib", "leno", "pile")[idx % 7]
            raw = creative_bits(idx, with_structure=False)
            raw["schema_version"] = SCHEMA_VERSION
            raw["status"] = "ok"
            raw["structure"] = term
            cue = f"{term} is outside the supported R1 structure registry"
            scene = f"The requested {term} design cannot be supported even with creative fields."
            intent = f"creative-unsupported-structure-{term.replace(' ', '-')}-{idx:04d}"
        elif mode == 1:
            family, variant = (
                ("twill", "4/4"),
                ("twill", "12/4"),
                ("basket", "3/3"),
                ("satin", "12-end"),
                ("diamond", "4/4"),
                ("herringbone", "4/4"),
            )[idx % 6]
            raw = creative_bits(idx)
            raw["structure"] = family
            raw["variant"] = variant
            raw.pop("parameters", None)
            if "repeat" not in raw:
                raw["repeat"] = _rep(4, 4)
            cue = f"{family} {variant} is outside the supported variant registry"
            scene = "The requested unsupported variant cannot be supported."
            intent = f"creative-unsupported-variant-{family}-{variant.replace('/', '-')}-{idx:04d}"
        elif mode == 2:
            step = (2, 3, 4)[idx % 3]
            raw = creative_bits(idx)
            raw["structure"] = "twill"
            raw["variant"] = "2/2"
            raw["repeat"] = _rep(4, 4)
            raw["parameters"] = {"step": step}
            cue = f"twill step {step} is unsupported because R1 twill fixes step 1"
            scene = "The requested twill step cannot be supported."
            intent = f"creative-unsupported-twill-step-{step}-{idx:04d}"
        else:
            raw = creative_bits(idx, with_structure=False)
            raw["schema_version"] = SCHEMA_VERSION
            raw["status"] = "unsupported"
            raw["unsupported"] = [
                {
                    "item": f"repeat {320 + idx}x{320 + idx}",
                    "reason": "repeat exceeds the R1 256x256 maximum",
                    "supported": ["<= 256x256"],
                }
            ]
            cue = "the requested repeat exceeds the 256x256 maximum"
            scene = "The oversized repeat cannot be supported."
            intent = f"creative-unsupported-repeat-{idx:04d}"
        cases.append(
            Case(
                category="creative_unsupported",
                intent=intent,
                raw_candidate=raw,
                expected_status="unsupported",
                prompt_context={"cue": cue, "scene": scene, "creative_negative": True},
            )
        )
    return cases


def _build_v2_cases() -> list[Case]:
    cases: list[Case] = []
    cases.extend(_build_legacy_positive_cases())
    cases.extend(_legacy_ambiguous_cases())
    cases.extend(_legacy_conflict_cases())
    cases.extend(_legacy_unsupported_cases())
    cases.extend(_build_application_cases(120))
    cases.extend(_build_physical_cases(100))
    cases.extend(_build_colourway_cases(140))
    cases.extend(_build_construction_cases(100))
    for kind in CREATIVE_MOTIF_KINDS:
        cases.extend(_build_motif_single_cases(kind, 90))
    cases.extend(_build_panel_cases(150, multi_only=False))
    cases.extend(_build_panel_cases(130, multi_only=True))
    cases.extend(_build_multi_motif_cases(130))
    cases.extend(_build_limitation_cases(60))
    cases.extend(_build_rich_cases(200))
    cases.extend(_build_update_cases(180, universe="train"))
    cases.extend(_build_unseen_cases(70))
    cases.extend(
        _build_creative_negative_cases(
            {"creative_ambiguous": 60, "creative_conflict": 50, "creative_unsupported": 70},
            universe="train",
        )
    )
    return cases


# ---------------------------------------------------------------------------
# Independent diagnostic cases
# ---------------------------------------------------------------------------


def _build_independent_cases() -> list[Case]:
    cases: list[Case] = []
    pools = _creative_pools("independent")

    def make_base(idx: int) -> tuple[dict[str, object], tuple[int, int], tuple[int, int]]:
        raw, repeat, dims = _creative_base(idx + 21, universe="independent")
        # Independent dimensions universe uses a different multiple pattern.
        raw["dimensions"] = _rep(repeat[0] * (3 + idx % 2), repeat[1] * (3 + (idx // 2) % 2))
        dims = (int(raw["dimensions"]["warp"]), int(raw["dimensions"]["weft"]))
        return raw, repeat, dims

    # application / physical / colourway / construction
    for idx in range(10):
        raw, repeat, _ = make_base(idx)
        raw["application"] = _pick_application(idx, pool="independent", mode=3)
        raw["physical_dimensions"] = _pick_dimensions(idx + 17)
        cases.append(
            Case(
                category="creative_application",
                intent=f"independent-application-{idx:04d}",
                raw_candidate=raw,
                expected_status="ok",
                prompt_context={"focus": "application", "independent": True},
            )
        )
    for idx in range(8):
        raw, repeat, _ = make_base(idx + 10)
        raw["physical_dimensions"] = _pick_dimensions(idx + 23)
        raw["application"] = _pick_application(idx + 3, pool="independent", mode=3)
        cases.append(
            Case(
                category="creative_physical",
                intent=f"independent-physical-{idx:04d}",
                raw_candidate=raw,
                expected_status="ok",
                prompt_context={"focus": "physical", "independent": True},
            )
        )
    for idx in range(12):
        raw, repeat, _ = make_base(idx + 20)
        raw["colourways"] = _pick_named_colourways(
            INDEPENDENT_COLOURWAY_NAMES,
            INDEPENDENT_PALETTE_COLOURS + INDEPENDENT_HEX_UPPER,
            idx + 5,
            1 + (idx % 3),
        )
        raw["application"] = _pick_application(idx + 5, pool="independent", mode=3)
        cases.append(
            Case(
                category="creative_colourway",
                intent=f"independent-colourway-{idx:04d}",
                raw_candidate=raw,
                expected_status="ok",
                prompt_context={"focus": "colourway", "independent": True},
            )
        )
    for idx in range(10):
        raw, repeat, _ = make_base(idx + 30)
        raw["construction"] = _pick_construction(idx + 11)
        raw["application"] = _pick_application(idx + 7, pool="independent", mode=3)
        cases.append(
            Case(
                category="creative_construction",
                intent=f"independent-construction-{idx:04d}",
                raw_candidate=raw,
                expected_status="ok",
                prompt_context={"focus": "construction", "independent": True},
            )
        )
    # motifs: 5 kinds x 8 groups, effects balanced (2 per effect)
    for kind_idx, kind in enumerate(CREATIVE_MOTIF_KINDS):
        for idx in range(8):
            raw, repeat, _ = make_base(idx + 40 + kind_idx * 8)
            effect = MOTIF_EFFECTS[idx % len(MOTIF_EFFECTS)]
            motif = _motif(
                f"ind_{kind}_{idx:02d}",
                kind,
                effect,
                idx * 3 + kind_idx * 5 + 2,
                palette_on=idx % 4 != 3,
                colour_pool=INDEPENDENT_PALETTE_COLOURS + INDEPENDENT_HEX_UPPER,
            )
            raw["motifs"] = [motif]
            raw["application"] = _pick_application(idx + kind_idx, pool="independent", mode=3)
            cases.append(
                Case(
                    category=f"creative_motif_{kind}",
                    intent=f"independent-motif-{kind}-{effect}-{idx:04d}",
                    raw_candidate=raw,
                    expected_status="ok",
                    prompt_context={"focus": "motif", "independent": True, "motif_kind": kind},
                )
            )
    # multi motif
    for idx in range(10):
        raw, repeat, dims = make_base(idx + 90)
        motifs = []
        for j in range(2 + (idx % 2)):
            kind = CREATIVE_MOTIF_KINDS[(idx + j * 2) % len(CREATIVE_MOTIF_KINDS)]
            motif = _motif(
                f"ind_multi_{idx}_{j}",
                kind,
                MOTIF_EFFECTS[(idx + j) % len(MOTIF_EFFECTS)],
                idx * 4 + j * 3 + 1,
                palette_on=(idx + j) % 3 != 0,
                colour_pool=INDEPENDENT_PALETTE_COLOURS + INDEPENDENT_HEX_UPPER,
                key_cycle=j,
            )
            motifs.append(motif)
        raw["motifs"] = motifs
        raw["application"] = _pick_application(idx + 2, pool="independent", mode=3)
        cases.append(
            Case(
                category="creative_multi_motif",
                intent=f"independent-multi-motif-{idx:04d}",
                raw_candidate=raw,
                expected_status="ok",
                prompt_context={"focus": "multi_motif", "independent": True},
            )
        )
    # panels single/multi, limitations, multi_panel
    for idx in range(14):
        raw, repeat, dims = make_base(idx + 100)
        raw["dimensions"] = {
            "warp": max(8, repeat[0] * 3),
            "weft": max(8, repeat[1] * 3),
        }
        dims = (int(raw["dimensions"]["warp"]), int(raw["dimensions"]["weft"]))
        raw["colourways"] = _pick_named_colourways(
            INDEPENDENT_COLOURWAY_NAMES,
            INDEPENDENT_PALETTE_COLOURS + INDEPENDENT_HEX_UPPER,
            idx + 3,
            1,
        )
        motif = _motif(
            f"ind_panel_{idx}",
            ("grid", "stripes", "checker", "diamond", "border")[idx % 5],
            MOTIF_EFFECTS[idx % len(MOTIF_EFFECTS)],
            idx * 2 + 5,
            palette_on=idx % 3 != 2,
            colour_pool=INDEPENDENT_PALETTE_COLOURS + INDEPENDENT_HEX_UPPER,
        )
        raw["motifs"] = [motif]
        pattern = ("covered", "partial", "out_of_bounds", "overlap_b")[idx % 4]
        region = _pick_region(dims, idx, pattern)
        panel = _panel_doc(
            "field",
            (region["x"], region["y"], region["width"], region["height"]),
            motif=motif["id"],
            colourway=raw["colourways"][0]["id"],  # type: ignore[index]
            tile=idx % 2 == 0,
            label=PANEL_LABELS[idx % len(PANEL_LABELS)] if idx % 2 == 0 else None,
        )
        panels = [panel]
        if idx % 2 == 1:
            r2 = _pick_region(dims, idx + 1, "covered")
            panels.append(
                _panel_doc(
                    "accent",
                    (r2["x"], r2["y"], r2["width"], r2["height"]),
                    motif=motif["id"],
                    colourway=raw["colourways"][0]["id"],  # type: ignore[index]
                    tile=False,
                    label="Accent panel",
                )
            )
        raw["panels"] = panels
        raw["application"] = _pick_application(idx + 4, pool="independent", mode=3)
        cases.append(
            Case(
                category="creative_panel",
                intent=f"independent-panel-{idx:04d}",
                raw_candidate=raw,
                expected_status="ok",
                prompt_context={"focus": "panel", "independent": True},
            )
        )
    for idx in range(6):
        raw, repeat, _ = make_base(idx + 120)
        raw["dimensions"] = {"warp": max(8, repeat[0] * 2), "weft": max(8, repeat[1] * 2)}
        dims = (int(raw["dimensions"]["warp"]), int(raw["dimensions"]["weft"]))
        if idx % 2 == 0:
            region = _pick_region(dims, idx, "partial" if idx % 3 == 0 else "out_of_bounds")
            motif = _motif(
                "ind_limit",
                "border",
                MOTIF_EFFECTS[idx % len(MOTIF_EFFECTS)],
                idx,
                palette_on=True,
                colour_pool=INDEPENDENT_PALETTE_COLOURS + INDEPENDENT_HEX_UPPER,
            )
            panel = _panel_doc(
                "limit",
                (region["x"], region["y"], region["width"], region["height"]),
                motif="ind_limit",
                tile=True,
                label="Limitation panel",
            )
        else:
            motif = _motif(
                "ind_limit",
                "diamond",
                MOTIF_EFFECTS[idx % len(MOTIF_EFFECTS)],
                idx + 100,
                palette_on=True,
                colour_pool=INDEPENDENT_PALETTE_COLOURS + INDEPENDENT_HEX_UPPER,
            )
            motif["width"] = 8
            motif["height"] = 8
            panel = _panel_doc("small", (0, 0, 2, 2), motif="ind_limit", tile=False)
        raw["motifs"] = [motif]
        raw["panels"] = [panel]
        raw["application"] = _pick_application(idx + 8, pool="independent", mode=3)
        cases.append(
            Case(
                category="creative_limitations",
                intent=f"independent-limitations-{idx:04d}",
                raw_candidate=raw,
                expected_status="ok",
                prompt_context={"focus": "limitations", "independent": True},
            )
        )
    for idx in range(10):
        raw, repeat, _ = make_base(idx + 130)
        raw["dimensions"] = {"warp": max(8, repeat[0] * 3), "weft": max(8, repeat[1] * 3)}
        dims = (int(raw["dimensions"]["warp"]), int(raw["dimensions"]["weft"]))
        raw["colourways"] = _pick_named_colourways(
            INDEPENDENT_COLOURWAY_NAMES,
            INDEPENDENT_PALETTE_COLOURS + INDEPENDENT_HEX_UPPER,
            idx + 9,
            2,
        )
        motif = _motif(
            f"ind_mp_{idx}",
            ("checker", "stripes", "border", "diamond", "grid")[idx % 5],
            MOTIF_EFFECTS[idx % len(MOTIF_EFFECTS)],
            idx * 3 + 8,
            palette_on=True,
            colour_pool=INDEPENDENT_PALETTE_COLOURS + INDEPENDENT_HEX_UPPER,
        )
        raw["motifs"] = [motif]
        panels = []
        for j in range(2 + (idx % 2)):
            region = _pick_region(dims, idx + j, ("covered", "overlap_b")[j % 2])
            panels.append(
                _panel_doc(
                    ("field", "accent", "band")[j],
                    (region["x"], region["y"], region["width"], region["height"]),
                    motif=motif["id"],
                    colourway=raw["colourways"][j % len(raw["colourways"])]["id"],  # type: ignore[index]
                    tile=(idx + j) % 2 == 0,
                    label=PANEL_LABELS[(idx + j) % len(PANEL_LABELS)] if (idx + j) % 2 == 0 else None,
                )
            )
        raw["panels"] = panels
        raw["application"] = _pick_application(idx + 10, pool="independent", mode=3)
        cases.append(
            Case(
                category="creative_multi_panel",
                intent=f"independent-multi-panel-{idx:04d}",
                raw_candidate=raw,
                expected_status="ok",
                prompt_context={"focus": "multi_panel", "independent": True},
            )
        )
    # rich combined
    for idx in range(12):
        raw = _rich_combined_raw(idx + 200, universe="independent", force_multi=True)
        raw["design_id"] = f"ind_design_{idx:03d}"
        raw["notes"] = f"independent diagnostic combined study {idx}"
        cases.append(
            Case(
                category="creative_rich_combined",
                intent=f"independent-rich-combined-{idx:04d}",
                raw_candidate=raw,
                expected_status="ok",
                prompt_context={"focus": "rich_combined", "independent": True},
            )
        )
    # updates: 10 independent update kinds
    for idx in range(10):
        kind = (
            "application_style",
            "physical_length",
            "colourways_add",
            "motif_effect",
            "motif_palette",
            "panel_region",
            "panel_label",
            "construction_finish",
            "add_motif",
            "combo_style_length_finish",
        )[idx]
        prev, final, patch = _make_update_pair(kind, idx + 300, pools, "independent")
        previous_prompt = _describe_raw_brief(prev)
        cases.append(
            Case(
                category="creative_update",
                intent=f"independent-update-{kind}-{idx:04d}",
                raw_candidate=final,
                expected_status="ok",
                metadata={"previous_prompt": previous_prompt, "update_patch": patch},
                prompt_context={
                    "focus": "update",
                    "independent": True,
                    "previous_prompt": previous_prompt,
                    "update_patch": patch,
                    "refinement_text": _refinement_text(patch, final),
                    "update_kind": kind,
                },
            )
        )
    # clarify / conflict / unsupported with independent creative universe
    for idx in range(6):
        raw, repeat, _ = make_base(idx + 150)
        if idx % 2 == 0:
            raw.pop("structure", None)
            raw.pop("variant", None)
            raw.pop("repeat", None)
            raw.pop("parameters", None)
            cue = "no weave structure was specified, though the creative details are present"
            intent = f"independent-ambiguous-structure-{idx:04d}"
        else:
            raw["structure"] = "twill"
            raw.pop("variant", None)
            raw["repeat"] = _rep(4, 4)
            raw.pop("parameters", None)
            cue = "no twill variant was specified, though the creative details are present"
            intent = f"independent-ambiguous-variant-{idx:04d}"
        raw["application"] = _pick_application(idx + 2, pool="independent", mode=3)
        raw["colourways"] = _pick_named_colourways(
            INDEPENDENT_COLOURWAY_NAMES,
            INDEPENDENT_PALETTE_COLOURS + INDEPENDENT_HEX_UPPER,
            idx + 4,
            1,
        )
        raw["motifs"] = [
            _motif(
                f"ind_amb_{idx}",
                "border",
                MOTIF_EFFECTS[idx % len(MOTIF_EFFECTS)],
                idx,
                palette_on=True,
                colour_pool=INDEPENDENT_PALETTE_COLOURS + INDEPENDENT_HEX_UPPER,
            )
        ]
        cases.append(
            Case(
                category="creative_ambiguous",
                intent=intent,
                raw_candidate=raw,
                expected_status="clarify",
                prompt_context={"cue": cue, "scene": "Clarify the design while keeping creative fields.", "independent": True},
            )
        )
    for idx in range(5):
        raw, repeat, _ = make_base(idx + 160)
        raw["application"] = _pick_application(idx + 4, pool="independent", mode=3)
        raw["colourways"] = _pick_named_colourways(
            INDEPENDENT_COLOURWAY_NAMES,
            INDEPENDENT_PALETTE_COLOURS + INDEPENDENT_HEX_UPPER,
            idx + 6,
            1,
        )
        raw["motifs"] = [
            _motif(
                f"ind_conf_{idx}",
                "checker",
                MOTIF_EFFECTS[idx % len(MOTIF_EFFECTS)],
                idx + 20,
                palette_on=True,
                colour_pool=INDEPENDENT_PALETTE_COLOURS + INDEPENDENT_HEX_UPPER,
            )
        ]
        if idx % 3 == 0:
            raw["structure"] = "twill"
            raw["variant"] = "2/2"
            raw["repeat"] = _rep(4, 4)
            raw["dimensions"] = _rep(8, 8)
            raw["parameters"] = {"warp_over": 3, "weft_over": 1}
            cue = "the stated warp_over 3 and weft_over 1 conflict with twill 2/2"
        elif idx % 3 == 1:
            raw["structure"] = "satin"
            raw["variant"] = "5-end"
            raw["repeat"] = _rep(5, 5)
            raw["dimensions"] = _rep(10, 10)
            raw["parameters"] = {"move": 4}
            cue = "move 4 conflicts with 5-end satin"
        else:
            raw["structure"] = "plain"
            raw["variant"] = "plain"
            raw["repeat"] = _rep(2, 2)
            raw["dimensions"] = _rep(3, 3)
            raw.pop("parameters", None)
            cue = "dimensions 3x3 are not a whole multiple of the 2x2 repeat"
        cases.append(
            Case(
                category="creative_conflict",
                intent=f"independent-conflict-{idx:04d}",
                raw_candidate=raw,
                expected_status="clarify",
                prompt_context={"cue": cue, "scene": "Clarify the conflict while keeping creative fields.", "independent": True},
            )
        )
    for idx in range(7):
        raw, repeat, _ = make_base(idx + 170)
        raw["application"] = _pick_application(idx + 6, pool="independent", mode=3)
        raw["colourways"] = _pick_named_colourways(
            INDEPENDENT_COLOURWAY_NAMES,
            INDEPENDENT_PALETTE_COLOURS + INDEPENDENT_HEX_UPPER,
            idx + 8,
            1,
        )
        raw["motifs"] = [
            _motif(
                f"ind_uns_{idx}",
                "diamond",
                MOTIF_EFFECTS[idx % len(MOTIF_EFFECTS)],
                idx + 30,
                palette_on=True,
                colour_pool=INDEPENDENT_PALETTE_COLOURS + INDEPENDENT_HEX_UPPER,
            )
        ]
        mode = idx % 4
        if mode == 0:
            term = ("jacquard", "waffle", "double cloth", "broken twill")[idx % 4]
            raw.pop("structure", None)
            raw.pop("variant", None)
            raw.pop("repeat", None)
            raw.pop("parameters", None)
            raw["schema_version"] = SCHEMA_VERSION
            raw["status"] = "ok"
            raw["structure"] = term
            cue = f"{term} is outside the supported R1 structure registry"
            intent = f"independent-unsupported-structure-{term.replace(' ', '-')}-{idx}"
        elif mode == 1:
            raw["structure"] = "twill"
            raw["variant"] = "4/4"
            raw["repeat"] = _rep(4, 4)
            raw["dimensions"] = _rep(8, 8)
            raw.pop("parameters", None)
            cue = "twill 4/4 is outside the supported variant registry"
            intent = f"independent-unsupported-variant-{idx}"
        elif mode == 2:
            raw["structure"] = "twill"
            raw["variant"] = "2/2"
            raw["repeat"] = _rep(4, 4)
            raw["dimensions"] = _rep(8, 8)
            raw["parameters"] = {"step": 2 + (idx % 2)}
            cue = "the requested twill step is unsupported because R1 twill fixes step 1"
            intent = f"independent-unsupported-step-{idx}"
        else:
            raw.pop("structure", None)
            raw.pop("variant", None)
            raw.pop("repeat", None)
            raw.pop("parameters", None)
            raw["schema_version"] = SCHEMA_VERSION
            raw["status"] = "unsupported"
            raw["unsupported"] = [
                {
                    "item": f"repeat {350 + idx}x{350 + idx}",
                    "reason": "repeat exceeds the R1 256x256 maximum",
                    "supported": ["<= 256x256"],
                }
            ]
            cue = "the requested repeat exceeds the 256x256 maximum"
            intent = f"independent-unsupported-repeat-{idx}"
        cases.append(
            Case(
                category="creative_unsupported",
                intent=intent,
                raw_candidate=raw,
                expected_status="unsupported",
                prompt_context={"cue": cue, "scene": "The request cannot be supported.", "independent": True},
            )
        )
    # unseen combinations
    for idx in range(10):
        raw = _rich_combined_raw(idx + 300, universe="independent", force_multi=True)
        raw["application"] = _pick_application(idx + 1, pool="independent", mode=3)
        raw["design_id"] = f"ind_unseen_{idx:03d}"
        cases.append(
            Case(
                category="creative_unseen",
                intent=f"independent-unseen-combo-{idx:04d}",
                raw_candidate=raw,
                expected_status="ok",
                prompt_context={"focus": "unseen", "independent": True},
            )
        )
    return cases


# ---------------------------------------------------------------------------
# Prompt rendering
# ---------------------------------------------------------------------------


def _facts_from_raw(raw: dict[str, object]) -> dict[str, Any]:
    return {
        "structure": raw.get("structure"),
        "variant": raw.get("variant"),
        "repeat": raw.get("repeat"),
        "dimensions": raw.get("dimensions"),
        "parameters": raw.get("parameters") or {},
        "yarn_systems": raw.get("yarn_systems") or {},
        "constraints": raw.get("constraints") or {},
        "transformations": raw.get("transformations") or [],
        "loom_target": raw.get("loom_target") or {},
        "design_id": raw.get("design_id"),
        "notes": raw.get("notes"),
        "application": raw.get("application"),
        "physical_dimensions": raw.get("physical_dimensions"),
        "colourways": raw.get("colourways") or [],
        "motifs": raw.get("motifs") or [],
        "panels": raw.get("panels") or [],
        "construction": raw.get("construction"),
        "clarifications": raw.get("clarifications") or [],
        "unsupported": raw.get("unsupported") or [],
    }


def _fmt_colour_list(colours: Any) -> str:
    if isinstance(colours, list):
        return ", ".join(str(item) for item in colours)
    return str(colours)


def _fmt_region(region: Any) -> str:
    if isinstance(region, dict):
        return (
            f"x={region.get('x')} y={region.get('y')} "
            f"width={region.get('width')} height={region.get('height')}"
        )
    return str(region)


def _fmt_palette(palette: Any) -> str:
    if isinstance(palette, dict) and palette:
        return ", ".join(f"{key}={value}" for key, value in sorted(palette.items()))
    return ""


def _json_scalar(value: object) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    if value is None:
        return "null"
    if isinstance(value, str):
        if re.fullmatch(r"[A-Za-z0-9_#./+<>=-]+", value):
            return value
        return json.dumps(value, ensure_ascii=False)
    return str(value)


def _flatten_fragments(value: object, prefix: str = "") -> list[str]:
    fragments: list[str] = []
    if isinstance(value, dict):
        for key, item in value.items():
            if item is None or item == [] or item == {}:
                continue
            child = f"{prefix}.{key}" if prefix else str(key)
            fragments.extend(_flatten_fragments(item, child))
        return fragments
    if isinstance(value, list):
        if not value:
            return fragments
        if all(not isinstance(item, (dict, list)) for item in value):
            rendered = ", ".join(_json_scalar(item) for item in value)
            fragments.append(f"{prefix}=[{rendered}]")
        else:
            for index, item in enumerate(value):
                child = f"{prefix}[{index}]"
                if isinstance(item, dict):
                    fragments.extend(_flatten_fragments(item, child))
                else:
                    fragments.append(f"{child}={_json_scalar(item)}")
        return fragments
    fragments.append(f"{prefix}={_json_scalar(value)}")
    return fragments


def _parameter_phrases(family: str | None, params: dict[str, object], variant: int) -> list[str]:
    phrases: list[str] = []
    if not params:
        return phrases
    for key in ("direction", "step", "warp_over", "weft_over", "face", "move", "block", "colour_sequence", "colour_repeat"):
        if key not in params or params[key] is None:
            continue
        value = params[key]
        if key == "direction":
            if value == "left":
                phrasings = ("left-leaning direction", "left-hand direction", "direction left")
            else:
                phrasings = ("right-leaning direction", "right-hand direction", "direction right")
            phrases.append(phrasings[variant % len(phrasings)])
        elif key == "step":
            phrases.append(f"step {value}")
        elif key in ("warp_over", "weft_over"):
            phrases.append(f"{key} {value}")
        elif key == "face":
            phrases.append(f"{value}-faced" if value in ("warp", "weft") else f"face {value}")
        elif key == "move":
            phrases.append(f"move {value}")
        elif key == "block":
            phrases.append(f"block {value}")
        else:
            phrases.append(f"{key} [{_fmt_colour_list(value)}]")
    for key, value in params.items():
        if key in {"direction", "step", "warp_over", "weft_over", "face", "move", "block", "colour_sequence", "colour_repeat"}:
            continue
        phrases.append(f"{key} {value}")
    return phrases


def _structure_phrase(family: str | None, variant: str | None, variant_idx: int) -> str:
    if family is None:
        return ""
    if family == "plain":
        forms = ("plain weave", "plain-weave cloth", "plain structure")
        base = forms[variant_idx % len(forms)]
        if variant and variant != "plain":
            base += f" variant {variant}"
        elif variant == "plain" and variant_idx % 2 == 0:
            base = "plain weave (variant plain)"
        return base
    if family == "basket":
        forms = ("2/2 basket weave", "basket weave 2/2", "two-by-two basket weave")
        base = forms[variant_idx % len(forms)]
        if variant and variant != "2/2":
            base += f" variant {variant}"
        return base
    if family == "twill":
        if variant is None:
            return "twill weave"
        if variant == "2/2":
            forms = ("2/2 twill", "two-up two-down twill", "2 up 2 down twill")
            return forms[variant_idx % len(forms)]
        return f"{variant} twill"
    if family == "satin":
        if variant is None:
            return "satin weave"
        if variant == "5-end":
            forms = ("5-end satin", "five-end satin", "5 end satin")
            return forms[variant_idx % len(forms)]
        if variant == "8-end":
            forms = ("8-end satin", "eight-end satin", "8 end satin")
            return forms[variant_idx % len(forms)]
        return f"{variant} satin"
    if family == "diamond":
        if variant is None:
            return "diamond weave"
        forms = (f"{variant} diamond weave", f"diamond based on {variant} twill", f"{variant} diamond")
        return forms[variant_idx % len(forms)]
    if family == "herringbone":
        if variant is None:
            return "herringbone weave"
        forms = (f"{variant} herringbone weave", f"herringbone based on {variant} twill", f"{variant} herringbone")
        return forms[variant_idx % len(forms)]
    return f"{family} weave"


def _negative_cue_text(
    facts: dict[str, Any],
    context: dict[str, object],
    variant_idx: int = 0,
) -> str:
    cue = context.get("cue")
    scene = context.get("scene")
    pieces: list[str] = []
    clarifications = facts.get("clarifications") or []
    for item in clarifications:
        if isinstance(item, dict):
            candidates = item.get("candidates") or []
            cand_text = " or ".join(str(c) for c in candidates)
            if candidates:
                pieces.append(f"clarification requested for {item.get('field')}: choose {cand_text}")
            else:
                pieces.append(f"clarification requested for {item.get('field')}: {item.get('question')}")
    unsupported = facts.get("unsupported") or []
    for item in unsupported:
        if isinstance(item, dict):
            supported = item.get("supported") or []
            sup_text = ", ".join(str(c) for c in supported) if isinstance(supported, list) else str(supported)
            text = f"unsupported item {item.get('item')}: {item.get('reason')}"
            if sup_text:
                text += f" (supported: {sup_text})"
            pieces.append(text)
    cue_text = str(cue) if cue else ""
    if scene:
        if cue_text:
            pieces.append(f"{scene} ({cue_text})")
        else:
            pieces.append(str(scene))
    elif cue_text:
        pieces.append(cue_text)
    if pieces:
        forms = (
            "; ".join(pieces),
            ". ".join(piece.rstrip(".") for piece in pieces) + ".",
            "note: " + "; ".join(pieces),
        )
        return forms[variant_idx % len(forms)]
    return ""


def _component_list(
    facts: dict[str, Any],
    raw: dict[str, object],
    cue_text: str,
    *,
    style: str,
    salt: int,
) -> list[str]:
    """Return ordered semantic component phrases in the requested style."""
    natural = style in {"conversational", "verbose", "narrative", "synonym", "question"}
    terse = style in {"terse"}
    components: list[tuple[str, str, str]] = []  # (kind, natural, compact)
    family = facts.get("structure")
    if isinstance(family, str) or family is None:
        if family is not None:
            variant = facts.get("variant")
            variant_text = str(variant) if variant is not None else None
            base = _structure_phrase(str(family), variant_text, salt)
            param_phrases = _parameter_phrases(str(family), facts.get("parameters") or {}, salt)
            repeat = facts.get("repeat")
            dims = facts.get("dimensions")
            repeat_txt = ""
            if isinstance(repeat, dict):
                repeat_txt = f"{repeat['warp']}x{repeat['weft']} repeat"
            dims_txt = ""
            if isinstance(dims, dict):
                dims_txt = f"{dims['warp']}x{dims['weft']} dimensions"
            compact_parts = [base]
            if repeat_txt:
                compact_parts.append(repeat_txt)
            if dims_txt:
                compact_parts.append(dims_txt)
            compact_parts.extend(param_phrases)
            compact = ", ".join(compact_parts)
            if natural:
                sentence = base
                if param_phrases:
                    sentence += " with " + ", ".join(param_phrases)
                if repeat_txt:
                    sentence += f" and a {repeat_txt}"
                if dims_txt:
                    sentence += f" on {dims_txt}"
                nat = sentence
            else:
                nat = compact
            components.append(("structure", nat, compact))
        elif cue_text:
            # pure missing-structure prompt handled through negative component
            pass
    yarns = facts.get("yarn_systems") or {}
    if isinstance(yarns, dict) and yarns:
        compact_phrases: list[str] = []
        natural_phrases: list[str] = []
        for system in ("warp", "weft"):
            yarn = yarns.get(system)
            if not isinstance(yarn, dict):
                continue
            parts: list[str] = []
            natural_parts: list[str] = []
            if yarn.get("material"):
                parts.append(f"material {yarn['material']}")
                natural_parts.append(f"material {yarn['material']}")
            if yarn.get("colours"):
                cols = _fmt_colour_list(yarn["colours"])
                parts.append(f"colours [{cols}]")
                natural_parts.append(f"colours {cols}")
            if yarn.get("colour_repeat"):
                cols = " then ".join(str(x) for x in yarn["colour_repeat"])
                parts.append(f"colour_repeat [{_fmt_colour_list(yarn['colour_repeat'])}]")
                natural_parts.append(f"colour repeat {cols}")
            if yarn.get("repeat_sequence"):
                cols = " then ".join(str(x) for x in yarn["repeat_sequence"])
                parts.append(f"repeat_sequence [{_fmt_colour_list(yarn['repeat_sequence'])}]")
                natural_parts.append(f"repeat sequence {cols}")
            if isinstance(yarn.get("density"), dict):
                amount = yarn["density"].get("amount")
                unit = yarn["density"].get("unit")
                parts.append(f"density {amount} {unit}")
                natural_parts.append(f"density {amount} {unit}")
            compact_phrases.append(f"{system} yarn: " + ", ".join(parts))
            natural_phrases.append(f"the {system} yarn uses " + ", ".join(natural_parts))
        if compact_phrases:
            components.append(
                ("yarn", " and ".join(natural_phrases), "; ".join(compact_phrases))
            )
    constraints = facts.get("constraints") or {}
    if isinstance(constraints, dict) and constraints:
        pairs = []
        for key, value in constraints.items():
            if value is None:
                continue
            rendered = ("true" if value else "false") if isinstance(value, bool) else str(value)
            pairs.append(f"{key}={rendered}")
        compact = "constraints: " + ", ".join(pairs)
        natural_text = "constraints require " + ", ".join(
            pair.replace("=", " ") for pair in pairs
        )
        components.append(("constraints", natural_text, compact))
    transforms = facts.get("transformations") or []
    if isinstance(transforms, list) and transforms:
        parts = []
        natural_parts = []
        for item in transforms:
            if not isinstance(item, dict):
                continue
            op = item.get("operation")
            value = item.get("value")
            if isinstance(value, dict) and "warp" in value and "weft" in value:
                val_text = f"{value['warp']}x{value['weft']}"
            else:
                val_text = str(value)
            parts.append(f"{op} {val_text}")
            natural_parts.append(f"{op} {val_text}")
        components.append(
            ("transformations", "apply transforms " + ", ".join(natural_parts), "transforms: " + ", ".join(parts))
        )
    loom = facts.get("loom_target") or {}
    if isinstance(loom, dict) and loom:
        parts = []
        for key, value in loom.items():
            if value is None:
                continue
            if isinstance(value, dict) and "warp" in value and "weft" in value:
                rendered = f"{value['warp']}x{value['weft']}"
            elif isinstance(value, bool):
                rendered = "true" if value else "false"
            else:
                rendered = str(value)
            parts.append(f"{key}={rendered}")
        components.append(
            ("loom_target", "loom target " + ", ".join(p.replace("=", " ") for p in parts), "loom_target: " + ", ".join(parts))
        )
    application = facts.get("application")
    if isinstance(application, dict):
        parts = [f"product {application.get('product')}"]
        if application.get("use") is not None:
            parts.append(f"use {application.get('use')}")
        if application.get("style") is not None:
            parts.append(f"style {application.get('style')}")
        compact = "application: " + ", ".join(parts)
        natural_text = f"a {application.get('product')}"
        if application.get("use"):
            natural_text += f" for {application.get('use')}"
        if application.get("style"):
            natural_text += f" in {application.get('style')} style"
        components.append(("application", "application " + natural_text, compact))
    physical = facts.get("physical_dimensions")
    if isinstance(physical, dict):
        compact = f"physical_dimensions: {physical.get('width_cm')} cm wide by {physical.get('length_cm')} cm long"
        natural_text = f"{physical.get('width_cm')} cm wide and {physical.get('length_cm')} cm long"
        components.append(("physical_dimensions", "physical size " + natural_text, compact))
    colourways = facts.get("colourways") or []
    if isinstance(colourways, list):
        for _index, cw in enumerate(colourways):
            if not isinstance(cw, dict):
                continue
            pieces = [f"colourway {cw.get('id')}"]
            nat_pieces = [f"colourway {cw.get('id')}"]
            if cw.get("warp"):
                rendered = _fmt_colour_list(cw["warp"])
                pieces.append(f"warp [{rendered}]")
                nat_pieces.append(f"warp {rendered}")
            if cw.get("weft"):
                rendered = _fmt_colour_list(cw["weft"])
                pieces.append(f"weft [{rendered}]")
                nat_pieces.append(f"weft {rendered}")
            components.append(
                (
                    "colourway",
                    "use " + " with ".join(nat_pieces),
                    " and ".join(pieces),
                )
            )
    motifs = facts.get("motifs") or []
    if isinstance(motifs, list):
        for motif in motifs:
            if not isinstance(motif, dict):
                continue
            parts = [
                f"motif {motif.get('id')}",
                f"kind {motif.get('kind')}",
                f"width {motif.get('width')}",
                f"height {motif.get('height')}",
                f"effect {motif.get('effect')}",
            ]
            if motif.get("rows"):
                rows_text = " / ".join(json.dumps(row) for row in motif["rows"])
                parts.append(f"rows [{rows_text}]")
            if motif.get("palette"):
                parts.append(f"palette {{{_fmt_palette(motif['palette'])}}}")
            for key in ("cell", "period", "direction", "margin"):
                if motif.get(key) is not None:
                    parts.append(f"{key} {motif[key]}")
            compact = ", ".join(parts)
            nat_parts = [
                f"motif {motif.get('id')} is a {motif.get('kind')} motif {motif.get('width')}x{motif.get('height')} with effect {motif.get('effect')}"
            ]
            if motif.get("rows"):
                rows_text = " / ".join(json.dumps(row) for row in motif["rows"])
                nat_parts.append(f"rows {rows_text}")
            if motif.get("palette"):
                nat_parts.append(f"palette {_fmt_palette(motif['palette'])}")
            attrs = [
                f"{key} {motif[key]}"
                for key in ("cell", "period", "direction", "margin")
                if motif.get(key) is not None
            ]
            if attrs:
                nat_parts.append(", ".join(attrs))
            components.append(("motif", "; ".join(nat_parts), compact))
    panels = facts.get("panels") or []
    if isinstance(panels, list):
        for panel in panels:
            if not isinstance(panel, dict):
                continue
            region = panel.get("region") or {}
            parts = [f"panel {panel.get('id')}", f"region {_fmt_region(region)}"]
            if panel.get("motif") is not None:
                parts.append(f"motif {panel['motif']}")
            if panel.get("colourway") is not None:
                parts.append(f"colourway {panel['colourway']}")
            parts.append(f"tile {'true' if panel.get('tile', True) else 'false'}")
            if panel.get("label") is not None:
                parts.append(f"label {json.dumps(panel['label'])}")
            compact = ", ".join(parts)
            nat_parts = [
                f"panel {panel.get('id')} occupies {_fmt_region(region)}"
            ]
            if panel.get("motif") is not None:
                nat_parts.append(f"using motif {panel['motif']}")
            if panel.get("colourway") is not None:
                nat_parts.append(f"with colourway {panel['colourway']}")
            nat_parts.append("tiled" if panel.get("tile", True) else "not tiled")
            if panel.get("label") is not None:
                nat_parts.append(f'labelled "{panel["label"]}"')
            components.append(("panel", " ".join(nat_parts), compact))
    construction = facts.get("construction")
    if isinstance(construction, dict) and construction:
        parts = []
        nat_parts = []
        for key in ("finish", "join", "layers", "notes"):
            if construction.get(key) is not None:
                parts.append(f"{key} {construction[key]}")
                nat_parts.append(f"{key} {construction[key]}")
        if parts:
            components.append(
                ("construction", "construction: " + ", ".join(nat_parts), "construction: " + ", ".join(parts))
            )
    meta_parts = []
    if facts.get("design_id") is not None:
        meta_parts.append(f"design_id {facts['design_id']}")
    if facts.get("notes") is not None:
        meta_parts.append(f"notes {json.dumps(facts['notes'])}")
    if meta_parts:
        components.append(("meta", ", ".join(meta_parts), ", ".join(meta_parts)))
    if cue_text:
        components.append(("negative", cue_text, cue_text))
    ordered = components
    if style in {"narrative", "synonym", "diagnostic_prose"}:
        # creative-first narrative ordering, keeping technical structure near front
        creative_kinds = {"application", "physical_dimensions", "colourway", "motif", "panel", "construction"}
        first = [item for item in components if item[0] in creative_kinds]
        rest = [item for item in components if item[0] not in creative_kinds]
        ordered = first + rest
    result: list[str] = []
    for _kind, natural_text, compact in ordered:
        if natural and not terse:
            result.append(natural_text)
        else:
            result.append(compact)
    # Apply light synonym variation for synonym/diagnostic_prose styles.
    if style in {"synonym", "diagnostic_prose"}:
        replacements = (
            ("plain weave", "plain-weave structure"),
            ("colourway", "colour scheme"),
            ("physical_dimensions", "finished size"),
            ("physical size", "finished size"),
            ("construction:", "finishing details:"),
            ("panel ", "placement "),
            ("motif ", "pattern "),
            ("constraints require", "requirements state"),
            ("repeat", "repeat unit"),
        )
        if salt % 2 == 0:
            result = [_apply_replacements(text, replacements) for text in result]
    return result


def _apply_replacements(text: str, replacements: tuple[tuple[str, str], ...]) -> str:
    # Only replace outside quoted/identifier-heavy tokens where practical.
    # These replacements keep identifiers prefixed with letters intact because
    # they target whole English terms with trailing spaces/colons.
    for old, new in replacements:
        text = text.replace(old, new + " ") if old.endswith(" ") else text.replace(old, new)
    return text


def _field_fragments(raw: dict[str, object], context: dict[str, object]) -> list[str]:
    fragments: list[str] = []
    for key in (
        "status",
        "structure",
        "variant",
        "repeat",
        "dimensions",
        "parameters",
        "yarn_systems",
        "constraints",
        "transformations",
        "loom_target",
        "application",
        "physical_dimensions",
        "colourways",
        "motifs",
        "panels",
        "construction",
        "design_id",
        "notes",
        "clarifications",
        "unsupported",
    ):
        value = raw.get(key)
        if value is None or value == [] or value == {}:
            continue
        prefix = key if key != "status" else "status"
        fragments.extend(_flatten_fragments(value, prefix))
    if context.get("cue"):
        fragments.append(f"clarification_cue={_json_scalar(context.get('cue'))}")
    return fragments


def _openers(style: str, salt: int) -> tuple[str, str]:
    openers = {
        "terse": ("", ""),
        "field_list": ("Request fields:", ""),
        "conversational": (
            ("Hi, could you help with this weave?", "I'd like to commission a woven piece.", "Hello! Can you make this design?", "Please help me set up a weave.")[salt % 4],
            ("Thanks!", "Many thanks.", "Thank you!", "Cheers.")[salt % 4],
        ),
        "verbose": (
            ("Please create a woven design with the following requirements.", "I would like a woven design described in full below.", "Create a textile according to this detailed specification.")[salt % 3],
            "",
        ),
        "narrative": (
            ("Here is the design brief:", "For this piece, the plan is as follows:", "The story of this textile starts with these details:")[salt % 3],
            "",
        ),
        "spec_sheet": ("Design brief", ""),
        "synonym": (
            ("Craft a woven piece to this specification:", "Build a textile with these requirements:", "Fashion this cloth according to the brief:")[salt % 3],
            "",
        ),
        "question": (
            ("Could you make this woven design?", "Can you weave the following piece?", "Would you create this textile?")[salt % 3],
            "",
        ),
    }
    return openers.get(style, ("", ""))


def _render_v2_prompt(
    raw: dict[str, object],
    context: dict[str, object],
    style: str,
    salt: int,
) -> str:
    facts = _facts_from_raw(raw)
    cue_text = _negative_cue_text(facts, context, salt)
    components = _component_list(facts, raw, cue_text, style=style, salt=salt)
    opener, closer = _openers(style, salt)

    if style == "field_list":
        fragments = _field_fragments(raw, context)
        # Ensure every component is represented even when raw omits status.
        if len(fragments) > 2 and salt % 2 == 0:
            fragments = list(reversed(fragments))
        if len(fragments) > 1:
            shift = salt % len(fragments)
            fragments = fragments[shift:] + fragments[:shift]
        body = "; ".join(fragments)
        if context.get("scene") and str(context["scene"]) not in body:
            body += f"; scene={_json_scalar(context['scene'])}"
        headers = (
            "Request fields:",
            "Design request fields:",
            "Weave brief fields:",
            "Specification fields:",
            "Field summary:",
            "Design fields:",
        )
        header = headers[salt % len(headers)]
        return f"{header} {body}."
    if style == "spec_sheet":
        pieces = list(components) if components else [str(context.get("scene", "unspecified design"))]
        if len(pieces) > 2:
            shift = salt % len(pieces)
            pieces = pieces[shift:] + pieces[:shift]
        if salt % 2 == 0 and len(pieces) > 1:
            pieces = list(reversed(pieces))
        headers = (
            "Design brief",
            "Specification sheet",
            "Weave spec sheet",
            "Design record",
            "Request sheet",
        )
        header = headers[salt % len(headers)]
        return f"{header} | " + " | ".join(pieces) + "."
    if style == "terse":
        pieces = list(components) if components else [f"Unspecified weave: {context.get('scene', 'unspecified woven request')}"]
        if len(pieces) > 2:
            shift = salt % len(pieces)
            pieces = pieces[shift:] + pieces[:shift]
        if salt % 3 == 0 and len(pieces) > 1:
            pieces = list(reversed(pieces))
        separator = ("; ", ", ", " / ")[salt % 3]
        prefixes = ("", "Brief: ", "Spec: ", "Request: ", "Terse: ")
        return prefixes[salt % len(prefixes)] + separator.join(pieces).rstrip(".") + "."
    if style == "conversational":
        if not components:
            scene = str(context.get("scene", "I need a woven piece but have not chosen a structure."))
            return f"{opener} {scene} {closer}".strip()
        body = " ".join(component.rstrip(".") + "." for component in components)
        sentences = [opener, body]
        if salt % 2 == 0:
            sentences.append("Please keep all stated field values unchanged.")
        if closer:
            sentences.append(closer)
        return " ".join(part for part in sentences if part)
    if style == "verbose":
        if not components:
            scene = str(context.get("scene", "an unspecified woven piece"))
            return f"{opener} The request is: {scene}."
        body = " ".join(component.rstrip(".") + "." for component in components)
        prefix = (
            "Please make sure every detail below is represented.",
            "All fields listed here are required.",
            "The specification is complete as follows.",
        )[salt % 3]
        return f"{opener} {prefix} {body}".strip()
    if style == "narrative":
        if not components:
            scene = str(context.get("scene", "an unspecified woven piece"))
            return f"{opener} {scene}."
        body = " ".join(component.rstrip(".") + "." for component in components)
        suffix = (
            "That is the full story of the design.",
            "These are all the design details.",
            "The brief ends with these requirements.",
        )[salt % 3]
        return f"{opener} {body} {suffix}".strip()
    if style == "synonym":
        if not components:
            scene = str(context.get("scene", "an unspecified woven piece"))
            return f"{opener} {scene}."
        body = "; ".join(components)
        variants = (
            f"{opener} {body}.",
            f"{opener} Please follow these details: {body}.",
            f"{opener} The cloth should satisfy: {body}.",
            f"{opener} Ensure the textile matches: {body}.",
            f"{opener} Build the piece to this plan: {body}.",
            f"{opener} Keep to this specification: {body}.",
        )
        return variants[salt % len(variants)]
    if style == "question":
        if not components:
            scene = str(context.get("scene", "an unspecified woven request"))
            return f"{opener} {scene} Can you advise?"
        sentences = []
        for index, component in enumerate(components):
            if index == 0:
                sentences.append(f"{opener} Please use {component}.")
            elif index == len(components) - 1:
                sentences.append(f"Finally, integrate {component}.")
            elif index % 2 == 1:
                sentences.append(f"Make sure to include {component}.")
            else:
                sentences.append(f"Also set {component}.")
        if salt % 2 == 0:
            sentences.insert(1, "Is that clear from this request?")
        return " ".join(sentences)
    return " ".join(components) + "."


def _render_update_prompt(
    raw: dict[str, object],
    context: dict[str, object],
    style: str,
    salt: int,
) -> str:
    previous = str(context.get("previous_prompt", ""))
    refinement = str(context.get("refinement_text", ""))
    update_patch = context.get("update_patch") or {}
    facts = _facts_from_raw(raw)
    components = _component_list(facts, raw, "", style=style, salt=salt)
    if style in {"field_list", "diagnostic_bullets"}:
        fragments = _field_fragments(raw, {})
        patch_json = json.dumps(update_patch, ensure_ascii=False, sort_keys=True)
        if style == "field_list":
            headers = (
                "Update request",
                "Refinement request",
                "Revision request",
                "Update brief",
            )
            order = fragments if salt % 2 == 0 else list(reversed(fragments))
            return (
                f"{headers[salt % len(headers)]}; previous_prompt={previous}; "
                f"update_patch={patch_json}; refinement={refinement}; final_fields: "
                + "; ".join(order)
                + "."
            )
        headers = ("Diagnostic update request", "Independent update brief", "Diagnostic revision")
        return (
            f"{headers[salt % len(headers)]}\n"
            f"- previous design: {previous}\n"
            f"- requested refinement: {refinement}\n"
            f"- patch: {patch_json}\n"
            f"- final fields: {'; '.join(fragments)}"
        )
    if style == "terse":
        final_text = "; ".join(components)
        return f"Previous: {previous} Refine: {refinement}. Final: {final_text}."

    if style == "diagnostic_compact":
        return (
            f"Diagnostic update | previous: {previous} | change: {refinement} | "
            f"final: {'; '.join(components)}"
        )
    if style == "diagnostic_prose":
        return (
            f"For this diagnostic revision, the earlier design was: {previous} "
            f"The requested modification is: {refinement}. "
            f"The revised specification should be: {'; '.join(components)}."
        )
    if style == "diagnostic_dialogue":
        return (
            f"Reviewer note: the previous request was \"{previous}\" "
            f"Please revise it so that {refinement}. "
            f"After the edit the design should include: {'; '.join(components)}."
        )

    final_text = "; ".join(components)
    if style == "conversational":
        return (
            f"Earlier I asked for this design: {previous} "
            f"Now I'd like you to update it: {refinement}. "
            f"The revised design should have: {final_text}. Thanks!"
        )
    if style == "verbose":
        return (
            f"Start with the previous design described as follows: {previous} "
            f"Apply this refinement: {refinement}. "
            f"After the change, the complete final design must include: {final_text}."
        )
    if style == "narrative":
        return (
            f"Begin with the earlier brief: {previous} "
            f"Then revise the design so that {refinement}. "
            f"The finished piece should combine these details: {final_text}."
        )
    if style == "spec_sheet":
        patch_text = ", ".join(f"{key}={value}" for key, value in update_patch.items())
        return (
            f"Update brief | Previous: {previous} | Refinement: {refinement} | "
            f"Patch: {patch_text} | Final: {' | '.join(components)}"
        )
    if style == "synonym":
        return (
            f"Taking the prior brief \"{previous}\" as the starting point, "
            f"modify the piece: {refinement}. "
            f"The revised design calls for: {final_text}."
        )
    if style == "question":
        return (
            f"I previously requested: {previous} "
            f"Could you change it so that {refinement}? "
            f"Please make sure the updated design uses: {final_text}."
        )
    return (
        f"Previous design: {previous} Refinement: {refinement}. "
        f"Final design: {final_text}."
    )


def _render_independent_prompt(
    raw: dict[str, object],
    context: dict[str, object],
    style: str,
    salt: int,
) -> str:
    if context.get("previous_prompt"):
        return _render_update_prompt(raw, context, style, salt)
    facts = _facts_from_raw(raw)
    cue_text = _negative_cue_text(facts, context, salt)
    components = _component_list(facts, raw, cue_text, style="diagnostic_prose" if style == "diagnostic_prose" else "spec_sheet", salt=salt)
    if style == "diagnostic_compact":
        fragments = _field_fragments(raw, context)
        if not fragments:
            fragments = [f"scene={_json_scalar(context.get('scene', 'unspecified woven request'))}"]
        if len(fragments) > 2:
            shift = salt % len(fragments)
            fragments = fragments[shift:] + fragments[:shift]
        headers = ("Diagnostic case:", "Independent diagnostic brief:", "Diagnostic request:", "Diagnostic specification:")
        return f"{headers[salt % len(headers)]} " + "; ".join(fragments) + "."
    if style == "diagnostic_prose":
        if not components:
            scene = str(context.get("scene", "an unspecified woven design"))
            return f"Diagnostic prose brief: {scene}."
        return (
            "Diagnostic prose brief: "
            + " ".join(component.rstrip(".") + "." for component in components)
        )
    if style == "diagnostic_bullets":
        fragments = _field_fragments(raw, context)
        if not fragments:
            fragments = [f"scene={_json_scalar(context.get('scene', 'unspecified woven request'))}"]
        if len(fragments) > 2 and salt % 2 == 0:
            fragments = list(reversed(fragments))
        headers = ("Diagnostic checklist:", "Diagnostic field list:", "Diagnostic brief items:")
        return f"{headers[salt % len(headers)]}\n" + "\n".join(f"* {item}" for item in fragments)
    if style == "diagnostic_dialogue":
        if not components:
            scene = str(context.get("scene", "an unspecified woven design"))
            return f"Diagnostic dialogue: please help with this request. {scene}"
        closers = (
            "Please confirm the creative specification.",
            "Can you confirm these field values?",
            "Let me know if this brief is complete.",
        )
        return (
            "Diagnostic dialogue: can you build this? "
            + "; ".join(components)
            + ". "
            + closers[salt % len(closers)]
        )
    return "Diagnostic case: " + "; ".join(components) + "."


# ---------------------------------------------------------------------------
# Generation, validation, splits, manifests
# ---------------------------------------------------------------------------


def _validate_spec(
    spec: DesignSpec,
    *,
    expected_status: str | None,
    category: str,
    intent: str,
) -> None:
    if expected_status is not None and spec.status.value != expected_status:
        raise RuntimeError(
            f"{intent}: normalized status {spec.status.value!r} != expected {expected_status!r}"
        )
    if not spec.verify():
        raise RuntimeError(f"{intent}: expected DesignSpec failed verify()")
    if spec.status == DesignSpecStatus.OK:
        source = emit_dsl(spec)
        compiled = compile_source(source)
        if not compiled.ok:
            raise RuntimeError(
                f"{intent}: expected DSL failed compile: {[d.to_dict() for d in compiled.report.diagnostics]}"
            )
    if not candidate_roundtrip_matches(spec):
        raise RuntimeError(f"{intent}: model target roundtrip does not match expected semantics")
    document = spec.to_document()
    target = model_target_from_spec(spec)
    if category in LEGACY_CATEGORIES:
        for key in CREATIVE_FIELDS:
            if key in document or key in target:
                raise RuntimeError(
                    f"{intent}: non-creative category {category!r} contains creative field {key!r}"
                )
    elif category.startswith("creative_") and not any(
        key in document for key in CREATIVE_FIELDS
    ):
        raise RuntimeError(
            f"{intent}: creative category {category!r} is missing creative fields"
        )
    if spec.status == DesignSpecStatus.UNSUPPORTED and not spec.unsupported:
        raise RuntimeError(f"{intent}: unsupported spec has no unsupported item")
    if spec.status == DesignSpecStatus.CLARIFY and not spec.clarifications:
        raise RuntimeError(f"{intent}: clarify spec has no clarification")


def _split_groups(
    group_categories: dict[str, str], seed: int, *, subset: bool
) -> dict[str, str]:
    by_category: dict[str, list[str]] = defaultdict(list)
    for group_id, category in group_categories.items():
        by_category[category].append(group_id)
    assignments: dict[str, str] = {}
    for category in sorted(by_category):
        groups = sorted(
            by_category[category],
            key=lambda gid: _sha({"seed": seed, "split_key": gid, "category": category}),
        )
        if category in HOLDOUT_CATEGORIES:
            for gid in groups:
                assignments[gid] = "validation"
            continue
        raw_val = [
            gid
            for gid in groups
            if int(_sha({"seed": seed, "group": gid, "category": category})[:8], 16) % 100 < 8
        ]
        val_list = sorted(
            raw_val,
            key=lambda gid: _sha({"seed": seed, "val_key": gid}),
        )
        min_val = 1 if subset else min(5, len(groups))
        if len(groups) >= 2:
            min_val = min(min_val, len(groups) - 1)
        for gid in groups:
            if len(val_list) >= min_val:
                break
            if gid not in val_list:
                val_list.append(gid)
        while len(groups) >= 2 and len(val_list) >= len(groups):
            val_list.pop()
        val_set = set(val_list)
        for gid in groups:
            assignments[gid] = "validation" if gid in val_set else "train"
    return assignments


def _choose_subset(cases: list[Case], max_groups: int, seed: int) -> list[Case]:
    if max_groups >= len(cases):
        return list(cases)
    by_category: dict[str, list[Case]] = defaultdict(list)
    for case in cases:
        by_category[case.category].append(case)
    categories = sorted(by_category)
    for category in categories:
        by_category[category].sort(
            key=lambda case: _sha(
                {"seed": seed, "subset_category": category, "intent": case.intent}
            )
        )
    selected: list[Case] = []
    # First ensure one case per category when budget permits.
    for category in categories:
        if len(selected) >= max_groups:
            break
        selected.append(by_category[category].pop(0))
    cursor = 0
    while len(selected) < max_groups and any(by_category[cat] for cat in categories):
        category = categories[cursor % len(categories)]
        cursor += 1
        if by_category[category]:
            selected.append(by_category[category].pop(0))
    return selected


def _prompt_count_for_group(group_id: str, seed: int) -> int:
    return 4 + int(_sha({"seed": seed, "group": group_id, "count": True})[:8], 16) % 5


def _styles_for_group(group_id: str, seed: int, styles: tuple[str, ...]) -> list[str]:
    ordered = sorted(
        styles,
        key=lambda style: _sha({"seed": seed, "group": group_id, "style": style}),
    )
    return ordered


def _generate_dataset(
    cases: list[Case],
    *,
    seed: int,
    dataset_version: str,
    style_set: tuple[str, ...],
    source_name: str,
    dataset_key: str,
    record_prefix: str,
    group_prefix: str,
    template_suffix: str,
    max_groups: int | None = None,
) -> tuple[list[dict[str, object]], dict[str, object]]:
    selected_cases = (
        _choose_subset(cases, max_groups, seed) if max_groups is not None else list(cases)
    )
    prompt_seen: set[str] = set()
    prepared: list[tuple[Case, DesignSpec, str, str]] = []
    errors: list[str] = []
    for case in selected_cases:
        try:
            spec = normalize_design_spec(case.raw_candidate)
        except DesignSpecError as error:
            errors.append(f"{case.intent}: {error}")
            continue
        try:
            _validate_spec(
                spec,
                expected_status=case.expected_status,
                category=case.category,
                intent=case.intent,
            )
        except Exception as error:
            errors.append(f"{case.intent}: {error}")
            continue
        group_id = (
            group_prefix
            + _sha(
                {
                    "dataset": dataset_version,
                    "category": case.category,
                    "intent": case.intent,
                    "semantics": semantic_projection(spec),
                }
            )[:20]
        )
        template_family = f"{case.category}-{template_suffix}"
        prepared.append((case, spec, group_id, template_family))
    if errors:
        raise SystemExit("invalid generated cases:\n" + "\n".join(sorted(errors)[:40]))

    group_categories = {group_id: case.category for case, _spec, group_id, _tf in prepared}
    assert len(group_categories) == len(prepared)
    split_map = _split_groups(group_categories, seed, subset=max_groups is not None)
    records: list[dict[str, object]] = []
    group_prompt_counts: dict[str, int] = {}
    for case, spec, group_id, _tf in prepared:
        split = split_map[group_id]
        styles = _styles_for_group(group_id, seed, style_set)
        count = (
            min(4, len(styles))
            if dataset_key == "independent"
            else _prompt_count_for_group(group_id, seed)
        )
        prompts: list[tuple[str, str]] = []
        for style_index in range(count):
            style = styles[style_index % len(styles)]
            rendered: str | None = None
            for attempt in range(80):
                salt = int(
                    _sha(
                        {
                            "seed": seed,
                            "group": group_id,
                            "style": style,
                            "attempt": attempt,
                        }
                    )[:8],
                    16,
                )
                if case.category == "creative_update" or case.prompt_context.get(
                    "previous_prompt"
                ):
                    candidate_prompt = _render_update_prompt(
                        case.raw_candidate, case.prompt_context, style, salt
                    )
                elif dataset_key == "independent":
                    candidate_prompt = _render_independent_prompt(
                        case.raw_candidate, case.prompt_context, style, salt
                    )
                else:
                    candidate_prompt = _render_v2_prompt(
                        case.raw_candidate, case.prompt_context, style, salt
                    )
                if candidate_prompt.strip() and candidate_prompt not in prompt_seen:
                    rendered = candidate_prompt
                    break
            if rendered is None:
                raise SystemExit(
                    f"could not render unique prompt for {case.intent} style {style}"
                )
            prompt_seen.add(rendered)
            prompts.append((rendered, style))
        group_prompt_counts[group_id] = len(prompts)
        target_dsl = emit_dsl(spec) if spec.status == DesignSpecStatus.OK else None
        target_doc = model_target_from_spec(spec)
        for template_index, (prompt, style) in enumerate(prompts):
            template_family = (
                f"independent-{case.category}-{style}-{template_suffix}"
                if dataset_key == "independent"
                else f"{case.category}-{style}-{template_suffix}"
            )
            record: dict[str, object] = {
                "record_id": f"{record_prefix}_{len(records) + 1:05d}",
                "schema_version": SCHEMA_VERSION,
                "dataset_version": dataset_version,
                "prompt": prompt,
                "expected_design_spec": spec.to_document(),
                "model_target": target_doc,
                "target_dsl": target_dsl,
                "grammar_version": GRAMMAR_VERSION,
                "vocabulary_version": VOCABULARY_VERSION,
                "source": source_name,
                "provenance": {
                    "generator": "ml/data_generation/generate_creative_v2.py",
                    "generator_version": GENERATOR_VERSION,
                    "seed": seed,
                    "prompt_template_version": MODEL_PROMPT_TEMPLATE_VERSION,
                    "synthetic": True,
                    "ai_authored": True,
                    "human_authored": False,
                    "human_reviewed": False,
                    "acceptance_eligible_human_heldout": False,
                    "notes": (
                        "Synthetic assistant-authored data generated from valid DesignSpec "
                        "candidates; not human-authored, not human-reviewed and not "
                        "acceptance-eligible human held-out evidence."
                    ),
                },
                "split": split,
                "group_id": group_id,
                "category": case.category,
                "intent": case.intent,
                "template_family": template_family,
                "prompt_style": style,
                "template_index": template_index,
                "prompt_hash": _sha({"prompt": prompt}),
            }
            for meta_key, meta_value in case.metadata.items():
                record[meta_key] = meta_value
            records.append(record)

    rng = random.Random(seed)
    rng.shuffle(records)
    for index, record in enumerate(records, 1):
        record["record_id"] = f"{record_prefix}_{index:05d}"

    split_records: dict[str, list[dict[str, object]]] = {"train": [], "validation": []}
    for record in records:
        split_records[str(record["split"])].append(record)

    manifest = _build_manifest(
        records,
        split_records,
        prepared,
        group_prompt_counts,
        seed=seed,
        dataset_version=dataset_version,
        styles=style_set,
        max_groups=max_groups,
    )
    return records, manifest


def _prompt_length_stats(records: list[dict[str, object]]) -> dict[str, object]:
    lengths = [len(str(record["prompt"])) for record in records]
    word_counts = [len(str(record["prompt"]).split()) for record in records]
    if not lengths:
        return {"count": 0}

    def _quantile(values: list[int], q: float) -> int:
        ordered = sorted(values)
        index = min(len(ordered) - 1, max(0, round(q * (len(ordered) - 1))))
        return ordered[index]

    return {
        "count": len(lengths),
        "min_chars": min(lengths),
        "max_chars": max(lengths),
        "mean_chars": f"{sum(lengths) / len(lengths):.2f}",
        "p50_chars": _quantile(lengths, 0.5),
        "p95_chars": _quantile(lengths, 0.95),
        "min_words": min(word_counts),
        "max_words": max(word_counts),
        "mean_words": f"{sum(word_counts) / len(word_counts):.2f}",
    }


def _panel_region_class(panel: dict[str, object], dims: tuple[int, int], motifs: dict[str, dict[str, object]]) -> str:
    region = panel.get("region")
    if not isinstance(region, dict):
        return "unknown"
    cols, rows = dims
    x = int(region["x"])
    y = int(region["y"])
    w = int(region["width"])
    h = int(region["height"])
    if x >= cols or y >= rows:
        return "out_of_bounds"
    if x + w > cols or y + h > rows:
        return "partial_out_of_bounds"
    motif_id = panel.get("motif")
    if (
        motif_id is not None
        and panel.get("tile", True) is False
        and motif_id in motifs
    ):
        motif = motifs[motif_id]
        if int(motif["width"]) > w or int(motif["height"]) > h:
            return "motif_clipped"
    return "covered"


def _panels_overlap(panels: list[dict[str, object]]) -> bool:
    regions = []
    for panel in panels:
        region = panel.get("region")
        if isinstance(region, dict):
            regions.append(
                (
                    int(region["x"]),
                    int(region["y"]),
                    int(region["x"]) + int(region["width"]),
                    int(region["y"]) + int(region["height"]),
                )
            )
    for i, a in enumerate(regions):
        for b in regions[i + 1 :]:
            if a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]:
                return True
    return False


def _build_manifest(
    records: list[dict[str, object]],
    split_records: dict[str, list[dict[str, object]]],
    prepared: list[tuple[Case, DesignSpec, str, str]],
    group_prompt_counts: dict[str, int],
    *,
    seed: int,
    dataset_version: str,
    styles: tuple[str, ...],
    max_groups: int | None,
) -> dict[str, object]:
    def _records_hash(rows: list[dict[str, object]]) -> str:
        return _sha(
            {
                "records": [
                    {
                        "prompt_hash": row["prompt_hash"],
                        "target_hash": _sha({"target": row["model_target"]}),
                        "group_id": row["group_id"],
                    }
                    for row in rows
                ]
            }
        )

    split_hashes = {name: _records_hash(rows) for name, rows in split_records.items()}
    stream_records = select_training_stream(records, seed=seed)
    stream_hash = _sha(
        {
            "records": [
                {"record_id": r["record_id"], "prompt_hash": r["prompt_hash"]}
                for r in stream_records
            ]
        }
    )
    split_groups = {
        name: sorted({str(row["group_id"]) for row in rows})
        for name, rows in split_records.items()
    }
    leakage = sorted(set(split_groups["train"]) & set(split_groups["validation"]))

    creative_field_counts: Counter[str] = Counter()
    creative_field_by_split: dict[str, Counter[str]] = {
        "train": Counter(),
        "validation": Counter(),
    }
    motif_kind_counts: Counter[str] = Counter()
    motif_effect_counts: Counter[str] = Counter()
    motif_kind_effect: Counter[str] = Counter()
    motif_palette_counts: Counter[str] = Counter()
    panel_tile_counts: Counter[str] = Counter()
    panel_label_counts: Counter[str] = Counter()
    panel_region_counts: Counter[str] = Counter()
    construction_field_counts: Counter[str] = Counter()
    update_patch_counts: Counter[str] = Counter()
    update_change_kinds: Counter[str] = Counter()
    template_family_counts: Counter[str] = Counter()
    prompt_style_counts: Counter[str] = Counter()
    category_counts: Counter[str] = Counter()
    status_counts: Counter[str] = Counter()
    family_variant_counts: Counter[str] = Counter()
    split_category_counts: dict[str, Counter[str]] = {
        "train": Counter(),
        "validation": Counter(),
    }
    split_status_counts: dict[str, Counter[str]] = {
        "train": Counter(),
        "validation": Counter(),
    }
    multi_motif_records = 0
    multi_panel_records = 0
    single_panel_records = 0
    panel_records = 0
    total_panels = 0
    overlapping_panel_records = 0
    multi_colourway_records = 0
    colourway_records = 0
    application_records = 0
    physical_records = 0
    construction_records = 0
    update_records = 0
    creative_records = 0
    motif_records = 0
    total_motifs = 0
    panel_limitation_records = 0
    product_values: set[str] = set()
    use_values: set[str] = set()
    style_values: set[str] = set()
    colourway_id_values: set[str] = set()
    colour_value_set: set[str] = set()
    attributable_prompts: set[str] = set()
    prompt_hashes: set[str] = set()
    semantic_specs: set[str] = set()
    previous_prompt_count = 0
    self_contained_updates = 0
    semantic_by_group = {
        group_id: _sha({"semantics": semantic_projection(spec)})
        for _case, spec, group_id, _template in prepared
    }
    legacy_yarn_fields: Counter[str] = Counter()
    legacy_yarn_materials: Counter[str] = Counter()
    legacy_constraint_fields: Counter[str] = Counter()
    legacy_constraint_symmetry: Counter[str] = Counter()
    legacy_constraint_periodic: Counter[str] = Counter()
    legacy_transformation_ops: Counter[str] = Counter()
    legacy_transformation_records = 0
    legacy_dimensions_records = 0
    legacy_loom_records = 0
    legacy_loom_fields: Counter[str] = Counter()
    unsupported_item_classes: Counter[str] = Counter()
    hex_colour_records = 0
    named_colour_records = 0
    for record in records:
        split = str(record.get("split"))
        category = str(record.get("category"))
        category_counts[category] += 1
        split_category_counts[split][category] += 1
        template_family_counts[str(record.get("template_family"))] += 1
        prompt_style_counts[str(record.get("prompt_style", "unknown"))] += 1
        attributable_prompts.add(str(record["prompt"]))
        prompt_hashes.add(str(record["prompt_hash"]))
        expected = record["expected_design_spec"]
        assert isinstance(expected, dict)
        status = str(expected.get("status"))
        status_counts[status] += 1
        split_status_counts[split][status] += 1
        family_variant_counts[
            f"{expected.get('structure') or 'none'}:{expected.get('variant') or 'none'}"
        ] += 1
        semantic_specs.add(
            semantic_by_group.get(
                str(record.get("group_id")),
                _sha({"semantics": semantic_projection(DesignSpec.from_document(expected))}),
            )
        )
        has_creative = any(key in expected for key in CREATIVE_FIELDS)
        if has_creative:
            creative_records += 1
            for field_name in CREATIVE_FIELDS:
                if field_name in expected:
                    creative_field_counts[field_name] += 1
                    creative_field_by_split[split][field_name] += 1
        if isinstance(expected.get("application"), dict):
            application_records += 1
            product_values.add(str(expected["application"].get("product")))
            if expected["application"].get("use") is not None:
                use_values.add(str(expected["application"]["use"]))
            if expected["application"].get("style") is not None:
                style_values.add(str(expected["application"]["style"]))
        if isinstance(expected.get("physical_dimensions"), dict):
            physical_records += 1
        colourways = expected.get("colourways") or []
        if isinstance(colourways, list) and colourways:
            colourway_records += 1
            if len(colourways) > 1:
                multi_colourway_records += 1
            for cw in colourways:
                if isinstance(cw, dict):
                    colourway_id_values.add(str(cw.get("id")))
                    for axis in ("warp", "weft"):
                        for colour in cw.get(axis) or []:
                            colour_value_set.add(str(colour))
        motifs = [item for item in (expected.get("motifs") or []) if isinstance(item, dict)]
        if motifs:
            motif_records += 1
            total_motifs += len(motifs)
            if len(motifs) >= 2:
                multi_motif_records += 1
            for motif in motifs:
                kind = str(motif.get("kind"))
                effect = str(motif.get("effect", "invert"))
                motif_kind_counts[kind] += 1
                motif_effect_counts[effect] += 1
                motif_kind_effect[f"{kind}:{effect}"] += 1
                motif_palette_counts["with_palette" if motif.get("palette") else "without_palette"] += 1
        panels = [item for item in (expected.get("panels") or []) if isinstance(item, dict)]
        dims = expected.get("dimensions")
        dims_tuple = (
            (int(dims["warp"]), int(dims["weft"]))
            if isinstance(dims, dict)
            else (8, 8)
        )
        motif_map = {str(m["id"]): m for m in motifs if m.get("id") is not None}
        if panels:
            panel_records += 1
            total_panels += len(panels)
            if len(panels) >= 2:
                multi_panel_records += 1
            else:
                single_panel_records += 1
            if _panels_overlap(panels):
                overlapping_panel_records += 1
            region_classes = []
            for panel in panels:
                panel_tile_counts["tile_true" if panel.get("tile", True) else "tile_false"] += 1
                panel_label_counts["with_label" if panel.get("label") is not None else "no_label"] += 1
                region_class = _panel_region_class(panel, dims_tuple, motif_map)
                region_classes.append(region_class)
                panel_region_counts[region_class] += 1
            if any(rc != "covered" for rc in region_classes):
                panel_limitation_records += 1
        construction = expected.get("construction")
        if (isinstance(construction, dict) and any(
            construction.get(key) is not None for key in ("finish", "join", "notes")
        )) or (
            isinstance(construction, dict) and construction.get("layers", 1) != 1
        ):
            construction_records += 1
            if isinstance(construction, dict):
                for key in ("finish", "join", "layers", "notes"):
                    if construction.get(key) is not None:
                        construction_field_counts[key] += 1
        if "update_patch" in record:
            update_records += 1
            patch = record.get("update_patch")
            if isinstance(patch, dict):
                for key in patch:
                    update_patch_counts[str(key)] += 1
                    if key.endswith(".add"):
                        update_change_kinds["add"] += 1
                    elif key.endswith(".remove"):
                        update_change_kinds["remove"] += 1
                    else:
                        update_change_kinds["change"] += 1
            prev = record.get("previous_prompt")
            if isinstance(prev, str) and prev.strip():
                previous_prompt_count += 1
                prompt = str(record.get("prompt", ""))
                if prev.strip() in prompt and len(prompt) > len(prev) + 20:
                    self_contained_updates += 1
        if category in LEGACY_CATEGORIES:
            yarns = expected.get("yarn_systems")
            if isinstance(yarns, dict):
                for axis in ("warp", "weft"):
                    yarn = yarns.get(axis)
                    if not isinstance(yarn, dict):
                        continue
                    for key in (
                        "material",
                        "colours",
                        "colour_repeat",
                        "repeat_sequence",
                        "density",
                    ):
                        value = yarn.get(key)
                        if value not in (None, [], {}):
                            legacy_yarn_fields[key] += 1
                    if isinstance(yarn.get("material"), str):
                        legacy_yarn_materials[yarn["material"]] += 1
            constraints = expected.get("constraints")
            if isinstance(constraints, dict):
                for key, value in constraints.items():
                    if value is None:
                        continue
                    legacy_constraint_fields[str(key)] += 1
                    if key == "symmetry":
                        legacy_constraint_symmetry[str(value)] += 1
                    if key == "require_periodic_repeat":
                        legacy_constraint_periodic[
                            "true" if value else "false"
                        ] += 1
            if expected.get("dimensions") is not None:
                legacy_dimensions_records += 1
            transformations = expected.get("transformations") or []
            if isinstance(transformations, list) and transformations:
                legacy_transformation_records += 1
                for step in transformations:
                    if isinstance(step, dict) and step.get("operation") is not None:
                        legacy_transformation_ops[str(step["operation"])] += 1
            loom = expected.get("loom_target")
            if isinstance(loom, dict) and any(value is not None for value in loom.values()):
                legacy_loom_records += 1
                for key, value in loom.items():
                    if value is not None:
                        legacy_loom_fields[str(key)] += 1
            if expected.get("status") == "unsupported":
                for item in expected.get("unsupported") or []:
                    if not isinstance(item, dict):
                        continue
                    label = str(item.get("item", ""))
                    if "step" in label:
                        unsupported_item_classes["twill_step"] += 1
                    elif "repeat" in label:
                        unsupported_item_classes["repeat_exceeds_max"] += 1
                    elif "/" in label or label.endswith("-end") or "step" in label:
                        unsupported_item_classes["variant"] += 1
                    else:
                        unsupported_item_classes["structure_term"] += 1
        colour_values: list[str] = []
        if isinstance(colourways, list):
            for cw in colourways:
                if isinstance(cw, dict):
                    for axis in ("warp", "weft"):
                        colour_values.extend(str(c) for c in cw.get(axis) or [])
        for motif in motifs:
            palette = motif.get("palette")
            if isinstance(palette, dict):
                colour_values.extend(str(c) for c in palette.values())
        if any(value.startswith("#") for value in colour_values):
            hex_colour_records += 1
        if any(not value.startswith("#") for value in colour_values):
            named_colour_records += 1
    prompts_per_group = [group_prompt_counts[gid] for gid in sorted(group_prompt_counts)]
    coverage = {
        "by_split": {name: len(rows) for name, rows in split_records.items()},
        "by_category": dict(sorted(category_counts.items())),
        "by_status": dict(sorted(status_counts.items())),
        "by_family_variant": dict(sorted(family_variant_counts.items())),
        "by_split_category": {
            name: dict(sorted(counter.items()))
            for name, counter in split_category_counts.items()
        },
        "by_split_status": {
            name: dict(sorted(counter.items()))
            for name, counter in split_status_counts.items()
        },
        "creative_records": creative_records,
        "creative_share": (
            f"{creative_records / len(records):.4f}" if records else "0.0000"
        ),
        "legacy_records": len(records) - creative_records,
        "creative_fields": dict(sorted(creative_field_counts.items())),
        "creative_fields_by_split": {
            name: dict(sorted(counter.items()))
            for name, counter in creative_field_by_split.items()
        },
        "application_records": application_records,
        "distinct_products": len(product_values),
        "distinct_uses": len(use_values),
        "distinct_styles": len(style_values),
        "physical_records": physical_records,
        "colourway_records": colourway_records,
        "multi_colourway_records": multi_colourway_records,
        "distinct_colourway_ids": len(colourway_id_values),
        "distinct_colour_values": len(colour_value_set),
        "construction_records": construction_records,
        "construction_fields": dict(sorted(construction_field_counts.items())),
        "motif_records": motif_records,
        "total_motifs": total_motifs,
        "multi_motif_records": multi_motif_records,
        "motif_kinds": dict(sorted(motif_kind_counts.items())),
        "motif_effects": dict(sorted(motif_effect_counts.items())),
        "motif_kind_effect": dict(sorted(motif_kind_effect.items())),
        "motif_palette": dict(sorted(motif_palette_counts.items())),
        "panel_records": panel_records,
        "total_panels": total_panels,
        "single_panel_records": single_panel_records,
        "multi_panel_records": multi_panel_records,
        "overlapping_panel_records": overlapping_panel_records,
        "panel_tile": dict(sorted(panel_tile_counts.items())),
        "panel_labels": dict(sorted(panel_label_counts.items())),
        "panel_region_patterns": dict(sorted(panel_region_counts.items())),
        "panel_limitation_records": panel_limitation_records,
        "update_records": update_records,
        "previous_prompt_records": previous_prompt_count,
        "self_contained_update_prompts": self_contained_updates,
        "update_patch_fields": dict(sorted(update_patch_counts.items())),
        "update_change_kinds": dict(sorted(update_change_kinds.items())),
        "colour_formats": {
            "hex_colour_records": hex_colour_records,
            "named_colour_records": named_colour_records,
        },
        "legacy_features": {
            "legacy_records_omit_creative_fields": True,
            "yarn_fields": dict(sorted(legacy_yarn_fields.items())),
            "yarn_materials": dict(sorted(legacy_yarn_materials.items())),
            "constraint_fields": dict(sorted(legacy_constraint_fields.items())),
            "constraint_symmetry_values": dict(sorted(legacy_constraint_symmetry.items())),
            "constraint_periodic_values": dict(sorted(legacy_constraint_periodic.items())),
            "dimensions_records": legacy_dimensions_records,
            "transformation_records": legacy_transformation_records,
            "transformation_operations": dict(sorted(legacy_transformation_ops.items())),
            "loom_target_records": legacy_loom_records,
            "loom_target_fields": dict(sorted(legacy_loom_fields.items())),
            "unsupported_item_classes": dict(sorted(unsupported_item_classes.items())),
        },
        "prompt_template_diversity": {
            "distinct_template_families": len(template_family_counts),
            "template_families": dict(sorted(template_family_counts.items())),
            "distinct_prompt_styles": len(prompt_style_counts),
            "prompt_styles": dict(sorted(prompt_style_counts.items())),
            "prompts_per_group": {
                "min": min(prompts_per_group) if prompts_per_group else 0,
                "max": max(prompts_per_group) if prompts_per_group else 0,
                "mean": (
                    f"{sum(prompts_per_group) / len(prompts_per_group):.2f}"
                    if prompts_per_group
                    else "0.00"
                ),
            },
            "prompt_length": _prompt_length_stats(records),
            "unique_prompts": len(attributable_prompts),
            "unique_prompt_hashes": len(prompt_hashes),
        },
        "unique_specs": len(semantic_specs),
        "groups": {
            "total": len(group_prompt_counts),
            "train": len(split_groups["train"]),
            "validation": len(split_groups["validation"]),
            "leakage": leakage,
            "unseen_validation_groups": len(
                {
                    str(r["group_id"])
                    for r in records
                    if r["category"] == "creative_unseen"
                }
            ),
        },
    }
    stream_category_counts = Counter(str(r["category"]) for r in stream_records)
    train_groups = {str(r["group_id"]) for r in split_records["train"]}
    stream_groups = {str(r["group_id"]) for r in stream_records}
    manifest: dict[str, object] = {
        "manifest_type": "p6_dataset_manifest",
        "manifest_version": "1.1",
        "dataset_version": dataset_version,
        "schema_version": SCHEMA_VERSION,
        "grammar_version": GRAMMAR_VERSION,
        "vocabulary_version": VOCABULARY_VERSION,
        "generator": "ml/data_generation/generate_creative_v2.py",
        "generator_version": GENERATOR_VERSION,
        "seed": seed,
        "max_groups": max_groups,
        "prompt_template_version": MODEL_PROMPT_TEMPLATE_VERSION,
        "output_dir": str(
            (REPO_ROOT / "datasets" / "raw" / dataset_version).relative_to(REPO_ROOT)
        ).replace("\\", "/"),
        "counts": {
            "total": len(records),
            "train": len(split_records["train"]),
            "validation": len(split_records["validation"]),
            "groups_total": len(group_prompt_counts),
            "unique_specs": coverage["unique_specs"],
            "creative_records": creative_records,
            "legacy_records": len(records) - creative_records,
        },
        "split_hashes": split_hashes,
        "dataset_hash": _sha(
            {
                "train": split_hashes["train"],
                "validation": split_hashes["validation"],
                "training_stream": stream_hash,
                "dataset_version": dataset_version,
            }
        ),
        "training_stream": {
            "records": len(stream_records),
            "groups_covered": len(stream_groups),
            "train_groups_total": len(train_groups),
            "all_train_groups_covered": train_groups <= stream_groups,
            "hash": stream_hash,
            "balanced_category_quotas": True,
            "category_counts": dict(sorted(stream_category_counts.items())),
            "note": (
                "Deterministic category-balanced training stream covering every train group "
                "(one representative prompt per group, then deterministic style-balanced fills)."
            ),
        },
        "coverage": coverage,
        "leakage_check": {
            "shared_groups": leakage,
            "passed": not leakage,
        },
        "provenance": {
            "synthetic": True,
            "ai_authored": True,
            "human_authored": False,
            "human_reviewed": False,
            "acceptance_eligible_human_heldout": False,
            "diagnostic_only": True,
            "note": (
                "All records are synthetic/assistant-authored from valid structured "
                "specifications. Not human-authored, not human-reviewed, and not "
                "acceptance-eligible human held-out evidence."
            ),
        },
        "provenance_note": (
            "Synthetic records generated from valid structured specifications; not "
            "human-authored or human-reviewed. Human-authored held-out prompts and "
            "human-reviewed seeds must be supplied separately with explicit provenance. "
            "acceptance_eligible_human_heldout=false."
        ),
    }
    return manifest


def select_training_stream(
    records: list[dict[str, object]], *, seed: int = DEFAULT_SEED
) -> list[dict[str, object]]:
    """Deterministic balanced stream covering every train group."""
    train_rows = [r for r in records if r["split"] == "train"]
    by_category: dict[str, list[dict[str, object]]] = defaultdict(list)
    for row in train_rows:
        by_category[str(row["category"])].append(row)
    selected: list[dict[str, object]] = []
    for category in sorted(by_category):
        rows = sorted(
            by_category[category],
            key=lambda row: str(row["record_id"]),
        )
        by_group: dict[str, list[dict[str, object]]] = defaultdict(list)
        for row in rows:
            by_group[str(row["group_id"])].append(row)
        group_reps: list[dict[str, object]] = []
        for group_id in sorted(by_group):
            group_rows = sorted(
                by_group[group_id],
                key=lambda row: (
                    str(row.get("prompt_style", "")),
                    int(row.get("template_index", 0)),
                    str(row["record_id"]),
                ),
            )
            group_reps.append(group_rows[0])
        selected.extend(group_reps)
        # Fill deterministically to a modest balanced category quota.
        quota = max(len(group_reps), min(len(rows), 180))
        if len(group_reps) < quota:
            rng = random.Random(
                int(_sha({"seed": seed, "stream_category": category})[:16], 16)
            )
            chosen_ids = {str(r["record_id"]) for r in group_reps}
            remaining = [r for r in rows if str(r["record_id"]) not in chosen_ids]
            rng.shuffle(remaining)
            # Round-robin styles for variety across groups.
            by_style: dict[str, list[dict[str, object]]] = defaultdict(list)
            for row in remaining:
                by_style[str(row.get("prompt_style", ""))].append(row)
            style_order = sorted(by_style)
            cursor = 0
            category_selected = list(group_reps)
            while len(category_selected) < quota and any(
                by_style[s] for s in style_order
            ):
                style = style_order[cursor % len(style_order)]
                cursor += 1
                if not by_style[style]:
                    continue
                pick = by_style[style].pop()
                if str(pick["record_id"]) in chosen_ids:
                    continue
                chosen_ids.add(str(pick["record_id"]))
                category_selected.append(pick)
            # Remove the provisional group_reps from the global list and add final selection.
            selected = [r for r in selected if r["category"] != category]
            selected.extend(category_selected)
    selected.sort(key=lambda row: str(row["record_id"]))
    return selected


def generate_creative_v2(
    seed: int = DEFAULT_SEED,
    max_groups: int | None = None,
    limit: int | None = None,
) -> tuple[list[dict[str, object]], dict[str, object]]:
    """Generate the deterministic v2 dataset (full by default, fast subset optional)."""
    if max_groups is not None and limit is not None:
        group_cap = min(max_groups, limit)
    else:
        group_cap = max_groups if max_groups is not None else limit
    if group_cap is not None:
        if group_cap <= 0:
            raise ValueError("max_groups/limit must be positive")
        group_cap = int(group_cap)
    cases = _build_v2_cases()
    return _generate_dataset(
        cases,
        seed=seed,
        dataset_version=DATASET_VERSION,
        style_set=STYLES_V2,
        source_name="synthetic",
        dataset_key="v2",
        record_prefix="syn",
        group_prefix="grp_",
        template_suffix="v2",
        max_groups=group_cap,
    )


def generate_creative_independent_v1(
    seed: int = DEFAULT_SEED,
    max_groups: int | None = None,
    limit: int | None = None,
) -> tuple[list[dict[str, object]], dict[str, object]]:
    """Generate the independent creative diagnostic set (disjoint universe/templates)."""
    if max_groups is not None and limit is not None:
        group_cap = min(max_groups, limit)
    else:
        group_cap = max_groups if max_groups is not None else limit
    if group_cap is not None:
        if group_cap <= 0:
            raise ValueError("max_groups/limit must be positive")
        group_cap = int(group_cap)
    cases = _build_independent_cases()
    records, manifest = _generate_dataset(
        cases,
        seed=seed,
        dataset_version=INDEPENDENT_DATASET_VERSION,
        style_set=STYLES_INDEPENDENT,
        source_name="independent_creative_diagnostic_assistant_authored",
        dataset_key="independent",
        record_prefix="ind",
        group_prefix="igrp_",
        template_suffix="v1-independent",
        max_groups=group_cap,
    )
    # Force all independent records into the diagnostic split and mark provenance explicitly.
    for record in records:
        record["split"] = "heldout_independent_diagnostic"
        provenance = record["provenance"]
        if isinstance(provenance, dict):
            provenance["notes"] = (
                "Independent assistant-authored creative diagnostic set; synthetic=True, "
                "human_authored=False, human_reviewed=False, "
                "acceptance_eligible_human_heldout=False. Not human evidence."
            )
    # Rebuild independent manifest cleanly from its actual records (all one split).
    manifest = _build_independent_manifest(records, seed=seed, max_groups=group_cap)
    return records, manifest


def _build_independent_manifest(
    records: list[dict[str, object]], *, seed: int, max_groups: int | None
) -> dict[str, object]:
    # We do not need prepared cases for independent manifest; build lightweight equivalent.
    group_ids = sorted({str(r["group_id"]) for r in records})
    [str(r["prompt_hash"]) for r in records]
    prompts = [str(r["prompt"]) for r in records]
    creative_fields: Counter[str] = Counter()
    motif_kinds: Counter[str] = Counter()
    motif_effects: Counter[str] = Counter()
    motif_kind_effect: Counter[str] = Counter()
    panel_tile: Counter[str] = Counter()
    panel_regions: Counter[str] = Counter()
    construction_fields: Counter[str] = Counter()
    update_patch_fields: Counter[str] = Counter()
    template_families: Counter[str] = Counter()
    prompt_styles: Counter[str] = Counter()
    multi_motif_records = 0
    multi_panel_records = 0
    update_records = 0
    creative_records = 0
    panel_records = 0
    for record in records:
        expected = record["expected_design_spec"]
        assert isinstance(expected, dict)
        if any(key in expected for key in CREATIVE_FIELDS):
            creative_records += 1
            for key in CREATIVE_FIELDS:
                if key in expected:
                    creative_fields[key] += 1
        motifs = [m for m in (expected.get("motifs") or []) if isinstance(m, dict)]
        if len(motifs) >= 2:
            multi_motif_records += 1
        for motif in motifs:
            kind = str(motif.get("kind"))
            effect = str(motif.get("effect", "invert"))
            motif_kinds[kind] += 1
            motif_effects[effect] += 1
            motif_kind_effect[f"{kind}:{effect}"] += 1
        panels = [p for p in (expected.get("panels") or []) if isinstance(p, dict)]
        if panels:
            panel_records += 1
            if len(panels) >= 2:
                multi_panel_records += 1
            dims = expected.get("dimensions")
            dims_tuple = (
                (int(dims["warp"]), int(dims["weft"]))
                if isinstance(dims, dict)
                else (8, 8)
            )
            motif_map = {str(m["id"]): m for m in motifs if m.get("id") is not None}
            for panel in panels:
                panel_tile["tile_true" if panel.get("tile", True) else "tile_false"] += 1
                panel_regions[_panel_region_class(panel, dims_tuple, motif_map)] += 1
        construction = expected.get("construction")
        if isinstance(construction, dict):
            for key in ("finish", "join", "layers", "notes"):
                if construction.get(key) is not None:
                    construction_fields[key] += 1
        if "update_patch" in record:
            update_records += 1
            patch = record.get("update_patch")
            if isinstance(patch, dict):
                for key in patch:
                    update_patch_fields[str(key)] += 1
        template_families[str(record.get("template_family"))] += 1
        prompt_styles[str(record.get("prompt_style"))] += 1
    manifest: dict[str, object] = {
        "manifest_type": "p6_independent_creative_diagnostic_manifest",
        "manifest_version": "1.0",
        "dataset_version": INDEPENDENT_DATASET_VERSION,
        "schema_version": SCHEMA_VERSION,
        "grammar_version": GRAMMAR_VERSION,
        "vocabulary_version": VOCABULARY_VERSION,
        "generator": "ml/data_generation/generate_creative_v2.py",
        "generator_version": GENERATOR_VERSION,
        "seed": seed,
        "max_groups": max_groups,
        "prompt_template_version": MODEL_PROMPT_TEMPLATE_VERSION,
        "output_file": str(INDEPENDENT_OUTPUT.relative_to(REPO_ROOT)).replace("\\", "/"),
        "counts": {
            "total": len(records),
            "heldout_independent_diagnostic": len(records),
            "groups": len(group_ids),
            "creative_records": creative_records,
            "by_category": dict(
                sorted(Counter(str(r["category"]) for r in records).items())
            ),
            "by_status": dict(
                sorted(
                    Counter(
                        str(r["expected_design_spec"]["status"])  # type: ignore[index]
                        for r in records
                    ).items()
                )
            ),
            "by_family_variant": dict(
                sorted(
                    Counter(
                        f"{r['expected_design_spec'].get('structure') or 'none'}:"
                        f"{r['expected_design_spec'].get('variant') or 'none'}"  # type: ignore[index]
                        for r in records
                    ).items()
                )
            ),
        },
        "coverage": {
            "creative_fields": dict(sorted(creative_fields.items())),
            "motif_kinds": dict(sorted(motif_kinds.items())),
            "motif_effects": dict(sorted(motif_effects.items())),
            "motif_kind_effect": dict(sorted(motif_kind_effect.items())),
            "multi_motif_records": multi_motif_records,
            "multi_panel_records": multi_panel_records,
            "panel_records": panel_records,
            "panel_tile": dict(sorted(panel_tile.items())),
            "panel_region_patterns": dict(sorted(panel_regions.items())),
            "construction_fields": dict(sorted(construction_fields.items())),
            "update_records": update_records,
            "update_patch_fields": dict(sorted(update_patch_fields.items())),
            "prompt_template_diversity": {
                "distinct_template_families": len(template_families),
                "template_families": dict(sorted(template_families.items())),
                "distinct_prompt_styles": len(prompt_styles),
                "prompt_styles": dict(sorted(prompt_styles.items())),
                "prompt_length": _prompt_length_stats(records),
            },
        },
        "prompt_hashes": _sha({"prompts": prompts}),
        "group_ids_hash": _sha({"groups": group_ids}),
        "record_ids_hash": _sha({"records": [r["record_id"] for r in records]}),
        "provenance": {
            "synthetic": True,
            "ai_authored": True,
            "human_authored": False,
            "human_reviewed": False,
            "acceptance_eligible_human_heldout": False,
            "diagnostic_only": True,
            "note": (
                "Independent assistant-authored creative diagnostic set; NOT human-authored "
                "held-out acceptance data and NOT human-reviewed."
            ),
        },
        "acceptance_eligible_human_heldout": False,
        "human_authored": False,
        "human_reviewed": False,
        "synthetic": True,
        "ai_authored": True,
        "diagnostic_only": True,
        "template_family_disjoint_note": (
            "Uses dedicated independent diagnostic template families and a disjoint "
            "specification universe (independent product/colourway/motif-id values)."
        ),
        "provenance_note": (
            "Assistant-authored independent creative diagnostic set: synthetic=true, "
            "ai_authored=true, human_authored=false, human_reviewed=false, "
            "acceptance_eligible_human_heldout=false. Not human-authored or "
            "human-reviewed evidence; does not satisfy D-17 human-authored held-out "
            "or A1 acceptance."
        ),
    }
    return manifest


def write_dataset(
    records: list[dict[str, object]],
    manifest: dict[str, object],
    output_dir: Path = DEFAULT_OUTPUT,
    manifest_path: Path = DEFAULT_MANIFEST,
) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    by_split: dict[str, list[dict[str, object]]] = {"train": [], "validation": []}
    for record in records:
        by_split[str(record["split"])].append(record)
    file_hashes: dict[str, str] = {}
    file_sha256: dict[str, str] = {}
    for split, rows in by_split.items():
        path = output_dir / f"{split}.jsonl"
        text = "".join(
            json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n" for row in rows
        )
        path.write_text(text, encoding="utf-8", newline="\n")
        file_hashes[f"{split}.jsonl"] = _sha({"text": text})
        file_sha256[f"{split}.jsonl"] = hashlib.sha256(text.encode("utf-8")).hexdigest()
    all_path = output_dir / "all.jsonl"
    all_text = "".join(
        json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n" for row in records
    )
    all_path.write_text(all_text, encoding="utf-8", newline="\n")
    file_hashes["all.jsonl"] = _sha({"text": all_text})
    file_sha256["all.jsonl"] = hashlib.sha256(all_text.encode("utf-8")).hexdigest()
    stream_records = select_training_stream(records, seed=int(manifest.get("seed", DEFAULT_SEED)))
    stream_text = "".join(
        json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n"
        for row in stream_records
    )
    stream_path = output_dir / "train-stream.jsonl"
    stream_path.write_text(stream_text, encoding="utf-8", newline="\n")
    file_hashes["train-stream.jsonl"] = _sha({"text": stream_text})
    file_sha256["train-stream.jsonl"] = hashlib.sha256(
        stream_text.encode("utf-8")
    ).hexdigest()
    manifest["file_hashes"] = file_hashes
    manifest["file_sha256"] = file_sha256
    manifest["output_files"] = sorted(file_hashes)
    manifest_path.write_text(
        canonical_json(manifest) + "\n", encoding="utf-8", newline="\n"
    )


def write_independent_dataset(
    records: list[dict[str, object]],
    manifest: dict[str, object],
    output_path: Path = INDEPENDENT_OUTPUT,
    manifest_path: Path = INDEPENDENT_MANIFEST,
) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    text = "".join(
        json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n"
        for record in records
    )
    output_path.write_text(text, encoding="utf-8", newline="\n")
    manifest["file_hash"] = _sha({"text": text})
    manifest["file_sha256"] = hashlib.sha256(text.encode("utf-8")).hexdigest()
    manifest["output_file"] = (
        str(output_path.relative_to(REPO_ROOT)).replace("\\", "/")
        if output_path.is_relative_to(REPO_ROOT)
        else str(output_path)
    )
    manifest_path.write_text(
        canonical_json(manifest) + "\n", encoding="utf-8", newline="\n"
    )


def generate_all(
    seed: int = DEFAULT_SEED,
    *,
    max_groups: int | None = None,
    independent_max_groups: int | None = None,
) -> tuple[
    list[dict[str, object]],
    dict[str, object],
    list[dict[str, object]],
    dict[str, object],
]:
    v2_records, v2_manifest = generate_creative_v2(seed=seed, max_groups=max_groups)
    ind_records, ind_manifest = generate_creative_independent_v1(
        seed=seed, max_groups=independent_max_groups
    )
    return v2_records, v2_manifest, ind_records, ind_manifest


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    parser.add_argument("--max-groups", type=int, default=None)
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument("--independent-output", type=Path, default=INDEPENDENT_OUTPUT)
    parser.add_argument("--independent-manifest", type=Path, default=INDEPENDENT_MANIFEST)
    parser.add_argument("--independent-max-groups", type=int, default=None)
    parser.add_argument("--skip-independent", action="store_true")
    args = parser.parse_args()
    group_cap = (
        min(args.max_groups, args.limit)
        if args.max_groups is not None and args.limit is not None
        else (args.max_groups if args.max_groups is not None else args.limit)
    )
    records, manifest = generate_creative_v2(seed=args.seed, max_groups=group_cap)
    write_dataset(records, manifest, args.output, args.manifest)
    summary: dict[str, object] = {
        "counts": manifest["counts"],
        "split_hashes": manifest["split_hashes"],
        "dataset_hash": manifest["dataset_hash"],
        "leakage": manifest["leakage_check"],
        "manifest": str(args.manifest),
        "output": str(args.output),
    }
    if not args.skip_independent:
        ind_records, ind_manifest = generate_creative_independent_v1(
            seed=args.seed, max_groups=args.independent_max_groups
        )
        write_independent_dataset(
            ind_records,
            ind_manifest,
            args.independent_output,
            args.independent_manifest,
        )
        summary["independent"] = {
            "counts": ind_manifest["counts"],
            "file_hash": ind_manifest["file_hash"],
            "manifest": str(args.independent_manifest),
            "output": str(args.independent_output),
        }
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
