# ruff: noqa: E501
"""Generate an independent diagnostic evaluation set for P6 (not human-authored).

This set uses fresh wording patterns and semantic specifications separate from the
synthetic training generator. It is deliberately labeled as assistant-authored
and NOT human-authored: it is useful for diagnostic error analysis and checkpoint
selection, but it does not satisfy the D-17 human-authored held-out requirement
or the A1 acceptance gate.

Usage:
    uv run python ml/data_generation/generate_independent_eval.py
"""

from __future__ import annotations

import hashlib
import json
from collections import Counter
from pathlib import Path

from weave_compiler import compile_source
from weave_domain.canonical import canonical_json, sha256_hex
from weave_language import DesignSpecStatus, emit_dsl, normalize_design_spec
from weave_language.model_contract import (
    MODEL_PROMPT_TEMPLATE_VERSION,
    candidate_roundtrip_matches,
    model_target_from_spec,
    semantic_projection,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
OUTPUT_PATH = REPO_ROOT / "datasets" / "raw" / "p6-independent-eval-v1.jsonl"
MANIFEST_PATH = (
    REPO_ROOT
    / "ml"
    / "data_generation"
    / "manifests"
    / "p6-independent-eval-v1.manifest.json"
)
DATASET_VERSION = "p6-independent-eval-v1"
SCHEMA_VERSION = "1.0"


def _ok(**fields: object) -> dict[str, object]:
    doc: dict[str, object] = {
        "schema_version": SCHEMA_VERSION,
        "status": "ok",
    }
    for key, value in fields.items():
        if value is not None:
            doc[key] = value
    return doc


def _rep(warp: int, weft: int) -> dict[str, int]:
    return {"warp": warp, "weft": weft}


def _yarn(
    system: str,
    *,
    material: str | None = None,
    colours: tuple[str, ...] = (),
    density: int | None = None,
) -> dict[str, object]:
    item: dict[str, object] = {"system": system}
    if material:
        item["material"] = material
    if colours:
        item["colours"] = list(colours)
    if density is not None:
        item["density"] = {
            "amount": density,
            "unit": "ends_per_cm" if system == "warp" else "picks_per_cm",
        }
    return item


def build_cases() -> list[tuple[str, str, str, dict[str, object]]]:
    cases: list[tuple[str, str, str, dict[str, object]]] = []

    def add(category: str, intent: str, prompt: str, raw: dict[str, object]) -> None:
        cases.append((category, intent, prompt, raw))

    # Plain variants (fresh phrasing).
    plain_cases = [
        ("Weave a plain cloth at 2x2.", _ok(structure="plain", repeat=_rep(2, 2))),
        ("I'd like plain weave with a 4 by 4 repeat.", _ok(structure="plain", repeat=_rep(4, 4))),
        ("Give me a plain weave, 6x6 repeat.", _ok(structure="plain", repeat=_rep(6, 6))),
        ("Plain weave please, repeat 8 x 8.", _ok(structure="plain", repeat=_rep(8, 8))),
        ("Just plain weave, standard repeat.", _ok(structure="plain")),
        (
            "A plain weave, 4x4, with cotton warp and linen weft.",
            _ok(
                structure="plain",
                repeat=_rep(4, 4),
                yarn_systems={
                    "warp": _yarn("warp", material="cotton"),
                    "weft": _yarn("weft", material="linen"),
                },
            ),
        ),
        (
            "Make plain weave, repeat 4 by 4, warp blue and white, weft cream.",
            _ok(
                structure="plain",
                repeat=_rep(4, 4),
                yarn_systems={
                    "warp": _yarn("warp", colours=("blue", "white")),
                    "weft": _yarn("weft", colours=("cream",)),
                },
            ),
        ),
        (
            "Plain weave 4x4; warp 24 ends/cm, weft 20 picks/cm.",
            _ok(
                structure="plain",
                repeat=_rep(4, 4),
                yarn_systems={
                    "warp": _yarn("warp", density=24),
                    "weft": _yarn("weft", density=20),
                },
            ),
        ),
        (
            "Plain weave with 2x2 repeat and max float warp 2 crossings.",
            _ok(
                structure="plain",
                repeat=_rep(2, 2),
                constraints={"max_float_warp": 2},
            ),
        ),
        (
            "Plain weave 6 by 6, at most 8 shafts and 8 treadles.",
            _ok(
                structure="plain",
                repeat=_rep(6, 6),
                constraints={"max_shafts": 8, "max_treadles": 8},
            ),
        ),
        (
            "Plain weave 4x4 with dimensions 8 by 8.",
            _ok(
                structure="plain",
                repeat=_rep(4, 4),
                dimensions=_rep(8, 8),
            ),
        ),
        (
            "Plain weave 4x4, symmetry none, periodic repeat required.",
            _ok(
                structure="plain",
                repeat=_rep(4, 4),
                constraints={"symmetry": "none", "require_periodic_repeat": True},
            ),
        ),
    ]
    for index, (prompt, raw) in enumerate(plain_cases):
        add("plain", f"eval-plain-{index}", prompt, raw)

    # Basket.
    basket_cases = [
        ("Use a 2/2 basket weave, return 4 by 4.", _ok(structure="basket", repeat=_rep(4, 4))),
        ("Basket weave 2/2 with an 8x8 repeat.", _ok(structure="basket", repeat=_rep(8, 8))),
        ("2/2 basket, repeat 8 x 4.", _ok(structure="basket", repeat=_rep(8, 4))),
        ("Standard 2/2 basket weave.", _ok(structure="basket")),
        (
            "2/2 basket weave 4x4 with wool warp and cotton weft.",
            _ok(
                structure="basket",
                repeat=_rep(4, 4),
                yarn_systems={
                    "warp": _yarn("warp", material="wool"),
                    "weft": _yarn("weft", material="cotton"),
                },
            ),
        ),
        (
            "Basket weave 4x4, warp red, weft white, max float weft 2.",
            _ok(
                structure="basket",
                repeat=_rep(4, 4),
                yarn_systems={
                    "warp": _yarn("warp", colours=("red",)),
                    "weft": _yarn("weft", colours=("white",)),
                },
                constraints={"max_float_weft": 2},
            ),
        ),
    ]
    for index, (prompt, raw) in enumerate(basket_cases):
        add("basket", f"eval-basket-{index}", prompt, raw)

    # Twill.
    twill_defs: list[tuple[str, str, dict[str, object]]] = [
        ("2/2", "Use a 2/2 twill with a 4 by 4 repeat.", _ok(structure="twill", variant="2/2", repeat=_rep(4, 4))),
        ("2/2", "Two-up two-down twill, 8x8.", _ok(structure="twill", variant="2/2", repeat=_rep(8, 8))),
        ("2/2", "Left-handed 2/2 twill, repeat 8 x 4.", _ok(structure="twill", variant="2/2", repeat=_rep(8, 4), parameters={"direction": "left"})),
        ("2/2", "Right-leaning 2/2 twill, 4 by 4, step 1.", _ok(structure="twill", variant="2/2", repeat=_rep(4, 4), parameters={"direction": "right", "step": 1})),
        ("2/2", "A 2/2 twill using 4x4 repeat and cotton warp.", _ok(structure="twill", variant="2/2", repeat=_rep(4, 4), yarn_systems={"warp": _yarn("warp", material="cotton")})),
        ("2/1", "Give me a 2/1 twill with repeat 3x3.", _ok(structure="twill", variant="2/1", repeat=_rep(3, 3))),
        ("2/1", "2/1 twill, 6 by 6, left direction.", _ok(structure="twill", variant="2/1", repeat=_rep(6, 6), parameters={"direction": "left"})),
        ("2/1", "Standard 2/1 twill.", _ok(structure="twill", variant="2/1")),
        ("2/1", "2/1 twill 6x3, max float warp 3 crossings.", _ok(structure="twill", variant="2/1", repeat=_rep(6, 3), constraints={"max_float_warp": 3})),
        ("3/1", "Weave 3/1 twill, 4 by 4.", _ok(structure="twill", variant="3/1", repeat=_rep(4, 4))),
        ("3/1", "3/1 twill, 8x8, left-leaning.", _ok(structure="twill", variant="3/1", repeat=_rep(8, 8), parameters={"direction": "left"})),
        ("3/1", "3/1 twill with default repeat.", _ok(structure="twill", variant="3/1")),
        ("3/1", "3/1 twill 8 by 4 with 8 shafts and 8 treadles.", _ok(structure="twill", variant="3/1", repeat=_rep(8, 4), constraints={"max_shafts": 8, "max_treadles": 8})),
        ("2/2", "A 2/2 twill 8x4 with silk warp and silk weft.", _ok(structure="twill", variant="2/2", repeat=_rep(8, 4), yarn_systems={"warp": _yarn("warp", material="silk"), "weft": _yarn("weft", material="silk")})),
        ("2/2", "2/2 twill 4x4 with 24 ends per cm warp and 20 picks per cm weft.", _ok(structure="twill", variant="2/2", repeat=_rep(4, 4), yarn_systems={"warp": _yarn("warp", density=24), "weft": _yarn("weft", density=20)})),
    ]
    for index, (_variant, prompt, raw) in enumerate(twill_defs):
        add("twill", f"eval-twill-{index}", prompt, raw)

    # Satin / sateen.
    satin_defs: list[tuple[str, str, dict[str, object]]] = [
        ("5-end", "Use 5-end warp satin, move 2.", _ok(structure="satin", variant="5-end", parameters={"face": "warp", "move": 2})),
        ("5-end", "5-end satin, warp-faced.", _ok(structure="satin", variant="5-end", parameters={"face": "warp"})),
        ("5-end", "Sateen 5-end, move 2.", _ok(structure="satin", variant="5-end", parameters={"face": "weft", "move": 2})),
        ("5-end", "5-end weft-faced satin, repeat 5x5.", _ok(structure="satin", variant="5-end", repeat=_rep(5, 5), parameters={"face": "weft"})),
        ("5-end", "5-end satin with cotton warp and density 24 ends/cm.", _ok(structure="satin", variant="5-end", parameters={"face": "warp"}, yarn_systems={"warp": _yarn("warp", material="cotton", density=24)})),
        ("8-end", "8-end satin, move 3.", _ok(structure="satin", variant="8-end", parameters={"move": 3})),
        ("8-end", "Warp-faced 8-end satin.", _ok(structure="satin", variant="8-end", parameters={"face": "warp"})),
        ("8-end", "8-end sateen, move of 3, 8 by 8 repeat.", _ok(structure="satin", variant="8-end", repeat=_rep(8, 8), parameters={"face": "weft", "move": 3})),
        ("8-end", "8-end weft-faced satin with red warp.", _ok(structure="satin", variant="8-end", parameters={"face": "weft"}, yarn_systems={"warp": _yarn("warp", colours=("red",))})),
        ("5-end", "A 5-end satin, max float warp 4 crossings.", _ok(structure="satin", variant="5-end", constraints={"max_float_warp": 4})),
        ("8-end", "8-end satin, symmetry vertical.", _ok(structure="satin", variant="8-end", constraints={"symmetry": "vertical"})),
        ("8-end", "8-end satin with 8x8 repeat and weft 20 picks/cm.", _ok(structure="satin", variant="8-end", repeat=_rep(8, 8), parameters={"face": "warp"}, yarn_systems={"weft": _yarn("weft", density=20)})),
    ]
    for index, (_variant, prompt, raw) in enumerate(satin_defs):
        add("satin", f"eval-satin-{index}", prompt, raw)

    # Diamond / herringbone.
    derived_defs: list[tuple[str, str, str, dict[str, object]]] = [
        ("diamond", "2/2", "Diamond weave based on 2/2 twill, 8 by 8.", _ok(structure="diamond", variant="2/2", repeat=_rep(8, 8))),
        ("diamond", "2/2", "2/2 diamond, 16x8 repeat.", _ok(structure="diamond", variant="2/2", repeat=_rep(16, 8))),
        ("diamond", "2/2", "Standard 2/2 diamond weave.", _ok(structure="diamond", variant="2/2")),
        ("diamond", "2/1", "Diamond from 2/1 twill, repeat 6x6.", _ok(structure="diamond", variant="2/1", repeat=_rep(6, 6))),
        ("diamond", "3/1", "3/1 diamond weave, 8 by 8.", _ok(structure="diamond", variant="3/1", repeat=_rep(8, 8))),
        ("diamond", "2/2", "2/2 diamond 8x8 with max shaft limit 8.", _ok(structure="diamond", variant="2/2", repeat=_rep(8, 8), constraints={"max_shafts": 8})),
        ("herringbone", "2/2", "Herringbone based on 2/2 twill, 8 by 4.", _ok(structure="herringbone", variant="2/2", repeat=_rep(8, 4))),
        ("herringbone", "2/2", "2/2 herringbone with block 4, repeat 16x8.", _ok(structure="herringbone", variant="2/2", repeat=_rep(16, 8), parameters={"block": 4})),
        ("herringbone", "2/2", "Standard 2/2 herringbone.", _ok(structure="herringbone", variant="2/2")),
        ("herringbone", "2/1", "Herringbone from 2/1 twill, 8x3 repeat.", _ok(structure="herringbone", variant="2/1", repeat=_rep(8, 3))),
        ("herringbone", "3/1", "3/1 herringbone, 8 by 4.", _ok(structure="herringbone", variant="3/1", repeat=_rep(8, 4))),
        ("herringbone", "2/2", "2/2 herringbone 8x4 with wool weft.", _ok(structure="herringbone", variant="2/2", repeat=_rep(8, 4), yarn_systems={"weft": _yarn("weft", material="wool")})),
    ]
    for index, (family, _variant, prompt, raw) in enumerate(derived_defs):
        add(family, f"eval-{family}-{index}", prompt, raw)

    # Ambiguous / missing required fields.
    ambiguous: list[tuple[str, str, dict[str, object]]] = [
        ("Suggest a weave for me.", _ok(structure=None)),
        ("A cream scarf.", {"schema_version": SCHEMA_VERSION, "status": "clarify"}),
        ("I want a twill.", _ok(structure="twill")),
        ("Any twill fabric will do.", _ok(structure="twill")),
        ("A diamond fabric please.", _ok(structure="diamond")),
        ("Herringbone cloth.", _ok(structure="herringbone")),
        ("Satin, please.", _ok(structure="satin")),
        ("A sateen fabric.", _ok(structure="satin")),
        ("A basket weave.", _ok(structure="basket")),
        ("Use grey yarn for a cushion.", {"schema_version": SCHEMA_VERSION, "status": "clarify"}),
        ("I'm not sure which weave; maybe plain or basket?", {
            "schema_version": SCHEMA_VERSION,
            "status": "clarify",
            "clarifications": [
                {
                    "question": "More than one structure was mentioned. Which one should be used?",
                    "field": "structure",
                    "reason": "Conflicting structure mentions.",
                    "candidates": ["basket", "plain"],
                }
            ],
        }),
        ("Make a twill or satin, 4x4.", {
            "schema_version": SCHEMA_VERSION,
            "status": "clarify",
            "clarifications": [
                {
                    "question": "More than one structure was mentioned. Which one should be used?",
                    "field": "structure",
                    "reason": "Conflicting structure mentions.",
                    "candidates": ["satin", "twill"],
                }
            ],
        }),
    ]
    for index, (prompt, raw) in enumerate(ambiguous):
        if raw.get("status") == "ok" and raw.get("structure") is None:
            raw = {"schema_version": SCHEMA_VERSION, "status": "clarify"}
        add("ambiguous", f"eval-ambiguous-{index}", prompt, raw)

    conflicts: list[tuple[str, str, dict[str, object]]] = [
        ("2/2 twill, 4x4, but warp over 3 and weft over 1.", _ok(structure="twill", variant="2/2", repeat=_rep(4, 4), parameters={"warp_over": 3, "weft_over": 1})),
        ("5-end satin with move 4.", _ok(structure="satin", variant="5-end", parameters={"move": 4})),
        ("Plain weave 2x2 repeat, dimensions 3x3.", _ok(structure="plain", repeat=_rep(2, 2), dimensions=_rep(3, 3))),
        ("8-end satin with move 2.", _ok(structure="satin", variant="8-end", parameters={"move": 2})),
        ("2/2 twill 4 by 4 with warp_over 2 and weft_over 1.", _ok(structure="twill", variant="2/2", repeat=_rep(4, 4), parameters={"warp_over": 2, "weft_over": 1})),
        ("3/1 twill, repeat 6x6? Actually set warp_over 2.", _ok(structure="twill", variant="3/1", repeat=_rep(6, 6), parameters={"warp_over": 2})),
    ]
    for index, (prompt, raw) in enumerate(conflicts):
        add("conflict", f"eval-conflict-{index}", prompt, raw)

    unsupported: list[tuple[str, str, dict[str, object]]] = [
        ("Waffle weave, please.", _ok(structure="waffle")),
        ("I want a jacquard tapestry.", _ok(structure="jacquard")),
        ("Broken twill 4x4.", _ok(structure="broken twill")),
        ("Double cloth fabric.", _ok(structure="double cloth")),
        ("Rib weave cloth.", _ok(structure="rib")),
        ("Corduroy, 8 by 8.", _ok(structure="corduroy")),
        ("Leno weave.", _ok(structure="leno")),
        ("Velvet please.", _ok(structure="velvet")),
        ("Honeycomb weave.", _ok(structure="honeycomb")),
        ("Crepe fabric.", _ok(structure="crepe")),
        ("Pile weave.", _ok(structure="pile")),
        ("A 4/4 twill, 4 by 4.", _ok(structure="twill", variant="4/4", repeat=_rep(4, 4))),
        ("12/4 twill.", _ok(structure="twill", variant="12/4")),
        ("3/3 basket weave.", _ok(structure="basket", variant="3/3")),
        ("A 12-end satin.", _ok(structure="satin", variant="12-end")),
        ("2/2 twill with step 2.", _ok(structure="twill", variant="2/2", repeat=_rep(4, 4), parameters={"step": 2})),
        ("Plain weave with 300 by 300 repeat.", {
            "schema_version": SCHEMA_VERSION,
            "status": "unsupported",
            "unsupported": [
                {
                    "item": "repeat 300x300",
                    "reason": "repeat exceeds the R1 256x256 maximum",
                    "supported": ["<= 256x256"],
                }
            ],
        }),
    ]
    for index, (prompt, raw) in enumerate(unsupported):
        add("unsupported", f"eval-unsupported-{index}", prompt, raw)

    # Additional diagnostic coverage using fresh phrasings.
    extra_twill = [
        ("A 2/2 twill 12 by 12 with cotton weft.", _ok(structure="twill", variant="2/2", repeat=_rep(12, 12), yarn_systems={"weft": _yarn("weft", material="cotton")})),
        ("2/1 twill, 9x9, wool warp.", _ok(structure="twill", variant="2/1", repeat=_rep(9, 9), yarn_systems={"warp": _yarn("warp", material="wool")})),
        ("3/1 twill 12 by 12 with 8 max shafts.", _ok(structure="twill", variant="3/1", repeat=_rep(12, 12), constraints={"max_shafts": 8})),
        ("2/2 twill 8 by 8, left-hand, red warp.", _ok(structure="twill", variant="2/2", repeat=_rep(8, 8), parameters={"direction": "left"}, yarn_systems={"warp": _yarn("warp", colours=("red",))})),
        ("2/1 twill 3x3, symmetry point.", _ok(structure="twill", variant="2/1", repeat=_rep(3, 3), constraints={"symmetry": "point"})),
        ("3/1 twill 4 by 8, weft cream.", _ok(structure="twill", variant="3/1", repeat=_rep(4, 8), yarn_systems={"weft": _yarn("weft", colours=("cream",))})),
        ("Right-handed 2/2 twill with a 4-by-4 repeat and step 1.", _ok(structure="twill", variant="2/2", repeat=_rep(4, 4), parameters={"direction": "right", "step": 1})),
        ("2/2 twill, 8 x 8 repeat, max float weft 4 crossings.", _ok(structure="twill", variant="2/2", repeat=_rep(8, 8), constraints={"max_float_weft": 4})),
    ]
    for index, (prompt, raw) in enumerate(extra_twill):
        add("twill", f"eval-extra-twill-{index}", prompt, raw)
    extra_satin = [
        ("5-end satin, move 2, weave 5 by 5, warp cotton.", _ok(structure="satin", variant="5-end", repeat=_rep(5, 5), parameters={"face": "warp", "move": 2}, yarn_systems={"warp": _yarn("warp", material="cotton")})),
        ("8-end satin with a move of 3 and grey weft.", _ok(structure="satin", variant="8-end", parameters={"face": "warp", "move": 3}, yarn_systems={"weft": _yarn("weft", colours=("grey",))})),
        ("5-end sateen, move 2, 5x5.", _ok(structure="satin", variant="5-end", repeat=_rep(5, 5), parameters={"face": "weft", "move": 2})),
        ("8-end sateen, repeat 8 by 8, move 3, cream warp.", _ok(structure="satin", variant="8-end", repeat=_rep(8, 8), parameters={"face": "weft", "move": 3}, yarn_systems={"warp": _yarn("warp", colours=("cream",))})),
        ("5-end warp satin with max treadles 8.", _ok(structure="satin", variant="5-end", constraints={"max_treadles": 8})),
        ("8-end satin, 20 picks per cm weft.", _ok(structure="satin", variant="8-end", yarn_systems={"weft": _yarn("weft", density=20)})),
    ]
    for index, (prompt, raw) in enumerate(extra_satin):
        add("satin", f"eval-extra-satin-{index}", prompt, raw)
    extra_plain = [
        ("Weave plain 10 by 10 repeat, 30 ends per cm warp.", _ok(structure="plain", repeat=_rep(10, 10), yarn_systems={"warp": _yarn("warp", density=30)})),
        ("Plain weave 4x4 with dimensions 12x12.", _ok(structure="plain", repeat=_rep(4, 4), dimensions=_rep(12, 12))),
        ("Plain weave 4 by 4 with blue warp and green weft.", _ok(structure="plain", repeat=_rep(4, 4), yarn_systems={"warp": _yarn("warp", colours=("blue",)), "weft": _yarn("weft", colours=("green",))})),
        ("Basket 2/2, 8 by 4 repeat, max float 2 warp.", _ok(structure="basket", repeat=_rep(8, 4), constraints={"max_float_warp": 2})),
        ("Diamond 2/2, 8x8, periodic repeat required.", _ok(structure="diamond", variant="2/2", repeat=_rep(8, 8), constraints={"require_periodic_repeat": True})),
        ("Herringbone 2/1, 8x3, max float warp 3.", _ok(structure="herringbone", variant="2/1", repeat=_rep(8, 3), constraints={"max_float_warp": 3})),
        ("Diamond 3/1 8x8, symmetry horizontal.", _ok(structure="diamond", variant="3/1", repeat=_rep(8, 8), constraints={"symmetry": "horizontal"})),
        ("Herringbone 3/1, 8 by 4, linen weft.", _ok(structure="herringbone", variant="3/1", repeat=_rep(8, 4), yarn_systems={"weft": _yarn("weft", material="linen")})),
    ]
    for index, (prompt, raw) in enumerate(extra_plain):
        category = raw.get("structure", "plain")
        add(str(category), f"eval-extra-struct-{index}", prompt, raw)
    extra_ambiguous = [
        ("I am not sure what to weave.", {"schema_version": SCHEMA_VERSION, "status": "clarify"}),
        ("Something warm for a blanket.", {"schema_version": SCHEMA_VERSION, "status": "clarify"}),
        ("A twill please, any repeat.", _ok(structure="twill")),
        ("Diamond weave.", _ok(structure="diamond")),
        ("Herringbone weave.", _ok(structure="herringbone")),
        ("Satin cloth.", _ok(structure="satin")),
        ("A plain or herringbone design.", {"schema_version": SCHEMA_VERSION, "status": "clarify", "clarifications": [{"question": "More than one structure was mentioned. Which one should be used?", "field": "structure", "reason": "Conflicting structure mentions.", "candidates": ["herringbone", "plain"]}]}),
    ]
    for index, (prompt, raw) in enumerate(extra_ambiguous):
        if raw.get("status") == "ok" and raw.get("structure") is None:
            raw = {"schema_version": SCHEMA_VERSION, "status": "clarify"}
        add("ambiguous", f"eval-extra-ambiguous-{index}", prompt, raw)
    extra_unsupported = [
        ("Shadow weave.", "shadow weave"),
        ("Mock leno fabric.", "mock leno"),
        ("Bedford cord.", "bedford cord"),
        ("Seersucker weave.", "seersucker"),
        ("Huckaback weave.", "huckaback"),
        ("Terry cloth weave.", "terry"),
        ("Canvas weave?", "canvas weave"),
        ("A 16/4 twill.", "16/4"),
    ]
    for index, (prompt, term) in enumerate(extra_unsupported):
        raw = (
            _ok(structure="twill", variant=term)
            if term in {"16/4"}
            else _ok(structure=term)
        )
        add("unsupported", f"eval-extra-unsupported-{index}", prompt, raw)
    return cases


def generate() -> tuple[list[dict[str, object]], dict[str, object]]:
    cases = build_cases()
    records: list[dict[str, object]] = []
    for index, (category, intent, prompt, raw) in enumerate(cases, 1):
        spec = normalize_design_spec(raw)
        if not spec.verify():
            raise SystemExit(f"invalid expected spec for {intent}")
        if spec.status == DesignSpecStatus.OK:
            compiled = compile_source(emit_dsl(spec))
            if not compiled.ok:
                raise SystemExit(f"DSL compile failure for {intent}")
        if not candidate_roundtrip_matches(spec):
            raise SystemExit(f"target roundtrip failure for {intent}")
        records.append(
            {
                "record_id": f"eval_{index:04d}",
                "schema_version": SCHEMA_VERSION,
                "dataset_version": DATASET_VERSION,
                "prompt": prompt,
                "expected_design_spec": spec.to_document(),
                "model_target": model_target_from_spec(spec),
                "target_dsl": emit_dsl(spec) if spec.status == DesignSpecStatus.OK else None,
                "grammar_version": "1.0",
                "vocabulary_version": "d11-r1-1.0",
                "source": "independent_eval_assistant_authored",
                "provenance": {
                    "generator": "ml/data_generation/generate_independent_eval.py",
                    "generator_version": "1.0.0",
                    "prompt_template_version": MODEL_PROMPT_TEMPLATE_VERSION,
                    "synthetic": True,
                    "ai_authored": True,
                    "human_authored": False,
                    "human_reviewed": False,
                    "notes": "Independent diagnostic set; NOT human-authored held-out acceptance data.",
                },
                "split": "heldout_independent_diagnostic",
                "group_id": "grp_" + sha256_hex({"intent": intent, "semantics": semantic_projection(spec)})[:20],
                "category": category,
                "intent": intent,
                "template_family": "independent-eval-v1",
                "prompt_hash": sha256_hex({"prompt": prompt}),
            }
        )
    manifest = {
        "manifest_type": "p6_independent_eval_manifest",
        "manifest_version": "1.0",
        "dataset_version": DATASET_VERSION,
        "schema_version": SCHEMA_VERSION,
        "prompt_template_version": MODEL_PROMPT_TEMPLATE_VERSION,
        "counts": {
            "total": len(records),
            "by_category": dict(sorted(Counter(r["category"] for r in records).items())),
            "by_status": dict(
                sorted(
                    Counter(r["expected_design_spec"]["status"] for r in records).items()
                )
            ),
        },
        "prompt_hashes": sha256_hex({"prompts": [r["prompt"] for r in records]}),
        "provenance_note": (
            "Assistant-authored independent diagnostic set (human_authored=false); "
            "does not satisfy D-17 human-authored held-out or A1 acceptance."
        ),
    }
    return records, manifest


def main() -> int:
    records, manifest = generate()
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    text = "".join(
        json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n" for record in records
    )
    OUTPUT_PATH.write_text(text, encoding="utf-8", newline="\n")
    # file_hash follows the pipeline's canonical-content convention
    # (sha256 of canonical JSON {"text": ...}); file_sha256 is the raw UTF-8
    # file digest for independent byte-level verification.
    manifest["file_hash"] = sha256_hex({"text": text})
    manifest["file_sha256"] = hashlib.sha256(text.encode("utf-8")).hexdigest()
    MANIFEST_PATH.parent.mkdir(parents=True, exist_ok=True)
    MANIFEST_PATH.write_text(canonical_json(manifest) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(manifest, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
