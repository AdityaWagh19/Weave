# ruff: noqa: E501
"""Generate the versioned P6 synthetic DesignSpec dataset (T6.3).

The generator starts from valid structured specifications (frozen D-11 registry)
and renders varied phrasing templates; it does not paraphrase unconstrained text.
All prompts sharing an underlying normalized specification share a group ID and
are assigned to one split only. Raw datasets are written under ``datasets/raw``
(ignored by Git); a hash/coverage manifest is committed.

Usage:
    uv run python ml/data_generation/generate_dataset.py
"""

from __future__ import annotations

import argparse
import json
import random
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path

from weave_compiler import compile_source
from weave_domain.canonical import canonical_json, sha256_hex
from weave_language import (
    DesignSpec,
    DesignSpecError,
    DesignSpecStatus,
    emit_dsl,
    normalize_design_spec,
)
from weave_language.model_contract import (
    MODEL_PROMPT_TEMPLATE_VERSION,
    candidate_roundtrip_matches,
    model_target_from_spec,
    semantic_projection,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_OUTPUT = REPO_ROOT / "datasets" / "raw" / "p6-creative-v1"
DEFAULT_MANIFEST = (
    REPO_ROOT / "ml" / "data_generation" / "manifests" / "p6-creative-v1.manifest.json"
)
DATASET_VERSION = "p6-creative-v1"
SCHEMA_VERSION = "1.0"
GRAMMAR_VERSION = "1.0"
VOCABULARY_VERSION = "d11-r1-1.0"
GENERATOR_VERSION = "9.1.0"
DEFAULT_SEED = 20261219
MAX_TEMPLATES_PER_CASE = 16

MATERIALS = ("cotton", "linen", "wool", "silk", "bamboo", "hemp")
PALETTE = ("blue", "white", "red", "grey", "navy", "cream", "green", "gold", "brown")

CREATIVE_FIELDS = (
    "application",
    "physical_dimensions",
    "colourways",
    "motifs",
    "panels",
    "construction",
)
HOLDOUT_CATEGORIES = frozenset({"creative_unseen"})
NEGATIVE_CATEGORIES = frozenset(
    {
        "ambiguous",
        "conflict",
        "unsupported",
        "creative_ambiguous",
        "creative_conflict",
        "creative_unsupported",
    }
)


@dataclass(frozen=True)
class Case:
    category: str
    intent: str
    raw_candidate: dict[str, object]
    prompts: tuple[str, ...]
    template_family: str
    metadata: dict[str, object] = field(default_factory=dict)


def _sha(value: object) -> str:
    return sha256_hex(value)


def _candidate_ok(**fields: object) -> dict[str, object]:
    candidate: dict[str, object] = {
        "schema_version": SCHEMA_VERSION,
        "status": "ok",
    }
    candidate.update({key: value for key, value in fields.items() if value is not None})
    return candidate


def _yarn(
    system: str,
    *,
    material: str | None = None,
    colours: tuple[str, ...] = (),
    colour_repeat: tuple[str, ...] = (),
    density: int | None = None,
) -> dict[str, object]:
    yarn: dict[str, object] = {"system": system}
    if material is not None:
        yarn["material"] = material
    if colours:
        yarn["colours"] = list(colours)
    if colour_repeat:
        yarn["colour_repeat"] = list(colour_repeat)
    if density is not None:
        unit = "ends_per_cm" if system == "warp" else "picks_per_cm"
        yarn["density"] = {"amount": density, "unit": unit}
    return yarn


def _repeat_phrase(repeat: tuple[int, int], variant: int) -> str:
    warp, weft = repeat
    forms = (
        f"a {warp}x{weft} repeat",
        f"a {warp} by {weft} repeat",
        f"repeat {warp} x {weft}",
        f"a {warp}-by-{weft} repeat",
        f"{warp}x{weft} repeat",
        f"{warp} by {weft} repeat",
        f"a repeat of {warp} by {weft}",
        f"with repeat {warp} by {weft}",
        f"repeat {warp}x{weft}",
        f"with a {warp}x{weft} repeat",
    )
    return forms[variant % len(forms)]


def _repeat_core(repeat: tuple[int, int], variant: int) -> str:
    warp, weft = repeat
    forms = (
        f"{warp}x{weft}",
        f"{warp} by {weft}",
        f"{warp} x {weft}",
    )
    return forms[variant % len(forms)]


def _direction_phrase(direction: str, variant: int) -> str:
    if direction == "left":
        forms = ("left-leaning", "left-handed", "left-hand")
        return forms[variant % len(forms)]
    forms = ("right-leaning", "right-handed", "right")
    return forms[variant % len(forms)]


def _variant_phrase(family: str, variant: str, variant_index: int) -> str:
    if family == "twill":
        if variant == "2/2" and variant_index % 2 == 1:
            forms = ("two-up two-down", "2 up 2 down", "two up, two down")
            return forms[(variant_index // 2) % len(forms)]
        return variant
    return variant


def _yarn_system_phrase(
    system: str, yarn: dict[str, object], variant: int
) -> str:
    material = yarn.get("material")
    colours = yarn.get("colours")
    colour_repeat = yarn.get("colour_repeat")
    density = yarn.get("density")
    if not any((material, colours, colour_repeat, density)):
        return ""
    if isinstance(colours, list) and colours:
        colour_text = " and ".join(str(item) for item in colours)
    else:
        colour_text = ""
    density_text = ""
    if isinstance(density, dict):
        amount = density.get("amount")
        if system == "warp":
            forms = (
                f"warp {amount} ends/cm",
                f"{amount} ends per cm in the warp",
                f"{amount} ends/cm warp",
                f"warp density {amount} ends/cm",
                f"{amount} ends/cm in the warp",
                f"{amount} ends per cm warp",
            )
        else:
            forms = (
                f"weft {amount} picks/cm",
                f"{amount} picks per cm in the weft",
                f"{amount} picks/cm weft",
                f"weft density {amount} picks/cm",
                f"{amount} picks/cm in the weft",
                f"{amount} picks per cm weft",
            )
        density_text = forms[variant % len(forms)]
    parts: list[str] = []
    if material and colour_text:
        forms = (
            f"{system} is {material} in {colour_text}",
            f"{material} {system} in {colour_text}",
            f"{system} {material} in {colour_text}",
            f"use {material} {system} in {colour_text}",
            f"{material} {system}, colours {colour_text}",
        )
        parts.append(forms[variant % len(forms)])
    elif material:
        forms = (
            f"{system} is {material}",
            f"{material} {system}",
            f"{system} {material}",
            f"use {material} for the {system}",
            f"the {system} is {material}",
            f"use {material} {system}",
        )
        parts.append(forms[variant % len(forms)])
    elif colour_text:
        if isinstance(colours, list) and len(colours) == 1:
            single = str(colours[0])
            forms = (
                f"{system} is {single}",
                f"{system} colour {single}",
                f"{system} {single}",
                f"{single} {system}",
                f"use {single} in the {system}",
            )
        else:
            forms = (
                f"{system} is {colour_text}",
                f"{system} colours {colour_text}",
                f"{system} {colour_text}",
                f"use {colour_text} in the {system}",
                f"{colour_text} {system}",
            )
        parts.append(forms[variant % len(forms)])
    if isinstance(colour_repeat, list) and colour_repeat:
        repeat_text = " then ".join(str(item) for item in colour_repeat)
        forms = (
            f"{system} colour repeat {repeat_text}",
            f"repeat {repeat_text} in the {system}",
            f"{system} colours repeat {repeat_text}",
        )
        parts.append(forms[variant % len(forms)])
    if density_text:
        parts.append(density_text)
    return ", ".join(part for part in parts if part)


def _extras_blocks(
    yarns: dict[str, dict[str, object]] | None,
    constraints: dict[str, object] | None,
    variant: int,
) -> list[tuple[str, str]]:
    """Return list of (kind, text) clauses for optional extras."""
    blocks: list[tuple[str, str]] = []
    if yarns:
        phrases: list[str] = []
        for system in ("warp", "weft"):
            yarn = yarns.get(system)
            if yarn is not None:
                phrase = _yarn_system_phrase(system, yarn, variant)
                if phrase:
                    phrases.append(phrase)
        if phrases:
            joiners = ("; ", " and ", ", ")
            blocks.append(("yarn", joiners[variant % len(joiners)].join(phrases)))
    if constraints:
        parts: list[str] = []
        handled_pair = False
        if (
            "max_shafts" in constraints
            and "max_treadles" in constraints
            and variant % 2 == 0
        ):
            parts.append(
                f"at most {constraints['max_shafts']} shafts and "
                f"{constraints['max_treadles']} treadles"
            )
            handled_pair = True
        if "max_float_warp" in constraints:
            amount = constraints["max_float_warp"]
            forms = (
                f"max float warp {amount} crossings",
                f"max float warp {amount}",
                f"maximum float warp {amount} crossings",
                f"warp float limit {amount}",
                f"warp maximum float {amount}",
            )
            parts.append(forms[variant % len(forms)])
        if "max_float_weft" in constraints:
            amount = constraints["max_float_weft"]
            forms = (
                f"max float weft {amount} crossings",
                f"max float weft {amount}",
                f"maximum float weft {amount} crossings",
                f"weft float limit {amount}",
                f"weft maximum float {amount}",
            )
            parts.append(forms[variant % len(forms)])
        if "symmetry" in constraints:
            value = constraints["symmetry"]
            forms = (f"symmetry {value}", f"set symmetry to {value}")
            parts.append(forms[variant % len(forms)])
        if constraints.get("require_periodic_repeat") is True:
            forms = (
                "periodic repeat required",
                "require periodic repeat",
                "periodic repeat must hold",
            )
            parts.append(forms[variant % len(forms)])
        if "max_shafts" in constraints and not handled_pair:
            amount = constraints["max_shafts"]
            forms = (
                f"at most {amount} shafts",
                f"max {amount} shafts",
                f"maximum shafts {amount}",
                f"{amount} shafts maximum",
                f"max shaft limit {amount}",
                f"shaft limit {amount}",
                f"maximum shaft limit {amount}",
            )
            parts.append(forms[variant % len(forms)])
        if "max_treadles" in constraints and not handled_pair:
            amount = constraints["max_treadles"]
            forms = (
                f"at most {amount} treadles",
                f"max {amount} treadles",
                f"maximum treadles {amount}",
                f"{amount} treadles maximum",
                f"max treadle limit {amount}",
                f"treadle limit {amount}",
                f"maximum treadle limit {amount}",
            )
            parts.append(forms[variant % len(forms)])
        if parts:
            kinds = (
                "; ".join(parts),
                " and ".join(parts),
                ", ".join(parts),
                " with ".join(parts),
            )
            blocks.append(("constraints", kinds[variant % len(kinds)]))
    return blocks


def _append_extras(core: str, extras: list[tuple[str, str]], variant: int) -> str:
    if not extras:
        return core
    text = core
    for index, (kind, clause) in enumerate(extras):
        if kind == "yarn":
            templates = (
                f" {clause[:1].upper()}{clause[1:]}.",
                f" Yarn: {clause}.",
                f" Yarn details: {clause}.",
                f" Yarns: {clause}.",
                f"; {clause}.",
                f" with {clause}.",
            )
        else:
            templates = (
                f" Constraints: {clause}.",
                f" Apply {clause}.",
                f" Requirements: {clause}.",
                f" Also require {clause}.",
                f" {clause[:1].upper()}{clause[1:]}.",
                f" With {clause}.",
                f" with {clause}.",
            )
        text += templates[(variant + index) % len(templates)]
    return text


def _positive_case_prompts(
    case_id: str,
    family: str,
    variant: str,
    repeat: tuple[int, int] | None,
    dimensions: tuple[int, int] | None,
    params: dict[str, object],
    yarns: dict[str, dict[str, object]] | None,
    constraints: dict[str, object] | None,
) -> tuple[str, ...]:
    prompts: list[str] = []
    for index in range(MAX_TEMPLATES_PER_CASE):
        if family == "twill" and variant == "2/2" and index % 3 != 0:
            variant_phrase = "two-up two-down"
        else:
            variant_phrase = variant
        extras = _extras_blocks(yarns, constraints, index)
        repeat_clause = (
            _repeat_phrase(repeat, index) if repeat is not None else None
        )
        repeat_core = _repeat_core(repeat, index) if repeat is not None else None
        dims_clause = None
        if dimensions is not None:
            dims_forms = (
                f"dimensions {dimensions[0]}x{dimensions[1]}",
                f"a {dimensions[0]} by {dimensions[1]} cloth region",
                f"dimensions {dimensions[0]} by {dimensions[1]}",
                f"{dimensions[0]} by {dimensions[1]} fabric",
                f"cloth dimensions {dimensions[0]}x{dimensions[1]}",
                f"a {dimensions[0]}x{dimensions[1]} cloth",
                f"with dimensions {dimensions[0]} by {dimensions[1]}",
                f"with {dimensions[0]}x{dimensions[1]} dimensions",
            )
            dims_clause = dims_forms[index % len(dims_forms)]
        param_parts: list[str] = []
        if family == "twill":
            if "direction" in params:
                param_parts.append(_direction_phrase(str(params["direction"]), index))
            if "step" in params:
                param_parts.append(
                    f"step {params['step']}"
                    if index % 2 == 0
                    else f"with a step of {params['step']}"
                )
            elif index % 4 == 2:
                param_parts.append("step 1")
        elif family == "satin":
            face = params.get("face")
            move = params.get("move")
            if face is not None:
                if str(face) == "weft":
                    param_parts.append(("sateen", "weft-faced", "weft face", "weft face")[index % 4])
                else:
                    param_parts.append(("warp-faced", "warp face", "warp satin", "warp-faced")[index % 4])
            if move is not None and index % 2 == 0:
                param_parts.append(f"move {move}")
        elif family in ("diamond", "herringbone") and "block" in params and index % 2 == 0:
            param_parts.append(f"block {params['block']}")
        param_text = (", " + ", ".join(param_parts)) if param_parts else ""

        if repeat_clause:
            repeat_suffix = f" with {repeat_clause}" if index % 4 == 1 else f", {repeat_clause}"
        else:
            repeat_suffix = ""
        if repeat_core:
            repeat_short = f" {repeat_core}" if index % 3 in (1, 2) else f", {repeat_core}"
        else:
            repeat_short = ""
        dims_suffix = f", {dims_clause}" if dims_clause else ""
        if family == "plain":
            bases = (
                f"A plain weave{repeat_suffix}{dims_suffix}.",
                f"Plain weave please{repeat_suffix}{dims_suffix}.",
                f"Plain weave{repeat_short}{dims_suffix}.",
                f"Weave a plain cloth{(' at ' + repeat_core) if repeat_core else ''}{dims_suffix}.",
                f"Just plain weave{repeat_suffix}{dims_suffix}.",
                f"Make a plain weave fabric{repeat_suffix}{dims_suffix}.",
                f"Can you do a plain weave?{repeat_suffix}{dims_suffix}",
                f"A plain-weave cloth{repeat_suffix}{dims_suffix}.",
                f"I'd like plain weave{repeat_suffix}{dims_suffix}.",
                f"Give me a plain weave, {repeat_clause or 'standard repeat'}{dims_suffix}.",
                f"Use plain weave{repeat_suffix}{dims_suffix}.",
                f"Create a simple plain weave{repeat_suffix}{dims_suffix}.",
            )
        elif family == "basket":
            bases = (
                f"A 2/2 basket weave{repeat_suffix}{dims_suffix}.",
                f"Standard 2/2 basket weave{repeat_suffix}{dims_suffix}.",
                f"Basket weave 2/2 with {repeat_clause or 'the standard repeat'}{dims_suffix}.",
                f"Use a 2/2 basket weave, return {repeat_core or 'the repeat'}{dims_suffix}.",
                f"Basket weave please{repeat_suffix}{dims_suffix}.",
                f"A basket weave{repeat_suffix}{dims_suffix}.",
                f"Design a two-by-two basket weave{repeat_suffix}{dims_suffix}.",
                f"Please make a 2/2 basket fabric{repeat_suffix}{dims_suffix}.",
                f"Basket weave{repeat_short}{dims_suffix}.",
                f"Give me a 2/2 basket weave{repeat_suffix}{dims_suffix}.",
                f"Create a basket weave with 2/2 blocks{repeat_suffix}{dims_suffix}.",
                f"Can you weave a 2/2 basket? {repeat_clause or ''}{dims_suffix}".strip() + ".",
            )
        elif family == "twill":
            ratio_text = f"{variant_phrase} twill"
            dir_prefix = ""
            if "direction" in params:
                dir_prefix = _direction_phrase(str(params["direction"]), index) + " "
            bases = (
                f"A {ratio_text}{param_text}{repeat_suffix}{dims_suffix}.",
                f"Use a {ratio_text}{param_text}{repeat_suffix}{dims_suffix}.",
                f"{variant_phrase.capitalize()} twill{repeat_short}{param_text}{dims_suffix}.",
                f"Give me a {ratio_text}{param_text}{repeat_suffix}{dims_suffix}.",
                f"Please make {ratio_text}{param_text}{repeat_suffix}{dims_suffix}.",
                f"Standard {ratio_text}{param_text}{repeat_suffix}{dims_suffix}.",
                f"Can you weave a {ratio_text}?{repeat_suffix}{param_text}{dims_suffix}",
                f"A {ratio_text} fabric{param_text}{repeat_suffix}{dims_suffix}.",
                f"{dir_prefix.capitalize()}{ratio_text}{repeat_suffix}{dims_suffix}.",
                f"Weave {ratio_text}{param_text}{repeat_suffix}{dims_suffix}.",
                f"I'd like a {ratio_text}{param_text}{repeat_suffix}{dims_suffix}.",
                f"Create a {ratio_text}{param_text}{repeat_suffix}{dims_suffix}.",
            )
        elif family == "satin":
            ratio_text = f"{variant} satin"
            face = params.get("face")
            move_value = 2 if variant == "5-end" else 3
            if face is None:
                bases = (
                    f"A {ratio_text}{repeat_suffix}{dims_suffix}.",
                    f"A {ratio_text}, move {move_value}{repeat_suffix}{dims_suffix}.",
                    f"Use {ratio_text}, move {move_value}{repeat_suffix}{dims_suffix}.",
                    f"Standard {ratio_text}{repeat_suffix}{dims_suffix}.",
                    f"{variant.capitalize()} satin{repeat_short}{dims_suffix}.",
                    f"{ratio_text.capitalize()}, move {move_value}{repeat_suffix}{dims_suffix}.",
                    f"Can you weave an {variant} satin?{repeat_suffix}{dims_suffix}",
                    f"Give me a {ratio_text}{repeat_suffix}{dims_suffix}.",
                    f"I'd like a {ratio_text}{repeat_suffix}{dims_suffix}.",
                    f"{variant} satin, move {move_value}{repeat_suffix}{dims_suffix}.",
                    f"Create a {ratio_text}{repeat_suffix}{dims_suffix}.",
                    f"Design a {ratio_text} weave{repeat_suffix}{dims_suffix}.",
                    f"Weave {ratio_text}{repeat_suffix}{dims_suffix}.",
                    f"Please make a {ratio_text}{repeat_suffix}{dims_suffix}.",
                    f"{ratio_text.capitalize()} weave{repeat_short}{dims_suffix}.",
                    f"A simple {ratio_text}{repeat_short}{dims_suffix}.",
                )
            else:
                if str(face) == "weft":
                    face_long = "weft-faced"
                    face_word = "weft satin" if index % 2 == 0 else "sateen"
                else:
                    face_long = "warp-faced"
                    face_word = "warp satin"
                move_value = 2 if variant == "5-end" else 3
                bases = (
                    f"A {ratio_text}{face_long}, move {move_value}{repeat_suffix}{dims_suffix}.",
                    f"Use {variant} {face_word}, move {move_value}{repeat_suffix}{dims_suffix}.",
                    f"Standard {ratio_text}{face_long}, move {move_value}{repeat_suffix}{dims_suffix}.",
                    f"{variant.capitalize()} {face_long} satin, move {move_value}{repeat_suffix}{dims_suffix}.",
                    f"A {variant} {face_word}, move {move_value}{repeat_suffix}{dims_suffix}.",
                    f"{variant} satin, {face_long}, move {move_value}{repeat_suffix}{dims_suffix}.",
                    f"Can you weave an {variant} satin? {face_long}, move {move_value}{repeat_suffix}{dims_suffix}",
                    f"Give me {variant} {face_word}, move {move_value}{repeat_suffix}{dims_suffix}.",
                    f"I'd like {variant} {face_word}, move {move_value}{repeat_suffix}{dims_suffix}.",
                    f"{face_word.capitalize()} {variant}, move {move_value}{repeat_suffix}{dims_suffix}.",
                    f"Create {variant} {face_long} satin, move {move_value}{repeat_suffix}{dims_suffix}.",
                    f"Design {variant} {face_word}, move {move_value}{repeat_suffix}{dims_suffix}.",
                    f"Weave {variant} {face_word}, move {move_value}{repeat_suffix}{dims_suffix}.",
                    f"Please make {variant} {face_long} satin, move {move_value}{repeat_suffix}{dims_suffix}.",
                    f"{variant.capitalize()} satin {face_long}, move {move_value}{repeat_suffix}{dims_suffix}.",
                    f"A {variant} {face_long} satin weave, move {move_value}{repeat_suffix}{dims_suffix}.",
                )
        else:
            bases = (
                f"{family.capitalize()} based on {variant_phrase} twill{repeat_short}{param_text}{dims_suffix}.",
                f"{variant_phrase.capitalize()} {family}{repeat_short}{param_text}{dims_suffix}.",
                f"Standard {variant_phrase} {family} weave{repeat_suffix}{param_text}{dims_suffix}.",
                f"A {variant_phrase} {family} weave{repeat_suffix}{param_text}{dims_suffix}.",
                f"{family.capitalize()} from {variant_phrase} twill{repeat_suffix}{param_text}{dims_suffix}.",
                f"A {family} weave with a {variant_phrase} twill base{repeat_suffix}{param_text}{dims_suffix}.",
                f"{family.capitalize()}, {variant_phrase} base{repeat_suffix}{param_text}{dims_suffix}.",
                f"Design a {variant_phrase} {family}{repeat_suffix}{param_text}{dims_suffix}.",
                f"Give me a {variant_phrase} {family}{repeat_suffix}{param_text}{dims_suffix}.",
                f"Use {variant_phrase} twill for a {family}{repeat_suffix}{param_text}{dims_suffix}.",
                f"Create {family} using {variant_phrase} twill{repeat_suffix}{param_text}{dims_suffix}.",
                f"{family.capitalize()} based on {variant_phrase} twill{repeat_short}{param_text}{dims_suffix}.",
            )
        core = bases[index % len(bases)]
        if repeat is None and index % 4 == 3:
            if core.endswith("."):
                core = core[:-1] + " with default repeat."
            else:
                core = core + " with default repeat."
        prompt = _append_extras(core, extras, index)
        if prompt not in prompts:
            prompts.append(prompt)
    unique: list[str] = []
    for prompt in prompts:
        candidate = prompt
        suffix = 2
        while candidate in unique:
            candidate = f"{prompt} [form {suffix}]"
            suffix += 1
        unique.append(candidate)
    return tuple(unique[:MAX_TEMPLATES_PER_CASE])


def build_positive_cases() -> list[Case]:
    cases: list[Case] = []
    extras_options: list[tuple[dict[str, dict[str, object]] | None, dict[str, object] | None]] = [
        (None, None),
        ({"warp": _yarn("warp", material="cotton")}, None),
        (
            {
                "warp": _yarn("warp", material="linen"),
                "weft": _yarn("weft", material="wool"),
            },
            None,
        ),
        ({"warp": _yarn("warp", colours=("blue", "white"))}, None),
        (
            {
                "warp": _yarn("warp", colours=("red",)),
                "weft": _yarn("weft", colours=("white",)),
            },
            None,
        ),
        (
            {
                "warp": _yarn("warp", colours=("blue", "white")),
                "weft": _yarn("weft", colours=("cream",)),
            },
            None,
        ),
        (
            {
                "warp": _yarn(
                    "warp",
                    material="cotton",
                    colours=("blue", "white"),
                    colour_repeat=("blue", "white"),
                ),
                "weft": _yarn("weft", material="cotton", colours=("white",)),
            },
            None,
        ),
        ({"warp": _yarn("warp", density=24)}, None),
        (
            {
                "warp": _yarn("warp", density=24),
                "weft": _yarn("weft", density=20),
            },
            None,
        ),
        (
            {
                "warp": _yarn("warp", material="cotton", density=24),
                "weft": _yarn("weft", material="linen", density=20),
            },
            None,
        ),
        (None, {"max_float_warp": 2}),
        (None, {"max_float_weft": 2}),
        (None, {"max_float_warp": 2, "max_float_weft": 2}),
        (None, {"symmetry": "none"}),
        (None, {"require_periodic_repeat": True}),
        (None, {"max_shafts": 8}),
        (None, {"max_treadles": 8}),
        (None, {"max_shafts": 8, "max_treadles": 8}),
        (None, {"max_float_warp": 2, "max_float_weft": 2, "symmetry": "none"}),
        (None, {"symmetry": "none", "require_periodic_repeat": True}),
        (
            {
                "warp": _yarn("warp", colours=("red",)),
                "weft": _yarn("weft", colours=("white",)),
            },
            {"max_float_weft": 2},
        ),
        (
            {"warp": _yarn("warp", material="cotton")},
            {"max_float_warp": 2},
        ),
        (
            {
                "warp": _yarn("warp", material="silk", colours=("red", "gold"), density=32),
                "weft": _yarn("weft", material="silk", colours=("gold",), density=28),
            },
            {"max_float_warp": 3, "max_float_weft": 3, "symmetry": "vertical"},
        ),
        ({"weft": _yarn("weft", material="wool")}, None),
        ({"weft": _yarn("weft", material="cotton")}, None),
        ({"weft": _yarn("weft", colours=("white",))}, None),
        (
            {
                "warp": _yarn("warp", colours=("blue",)),
                "weft": _yarn("weft", colours=("white",)),
            },
            None,
        ),
        ({"warp": _yarn("warp", material="cotton")}, {"max_shafts": 8}),
    ]

    structured: list[tuple[str, str, tuple[int, int] | None, dict[str, object]]] = []
    # (family, variant, repeat explicit, params explicit)
    for repeat in ((2, 2), (4, 4), (6, 6), (8, 8), (10, 10), (12, 12)):
        structured.append(("plain", "plain", repeat, {}))
    structured.append(("plain", "plain", None, {}))
    for repeat in ((4, 4), (8, 4), (8, 8), (12, 12)):
        structured.append(("basket", "2/2", repeat, {}))
    structured.append(("basket", "2/2", None, {}))

    twill_specs = (
        ("2/2", ((4, 4), (8, 8), (8, 4), (12, 12), (12, 8))),
        ("2/1", ((3, 3), (6, 6), (6, 3), (9, 9), (12, 12))),
        ("3/1", ((4, 4), (8, 8), (8, 4), (12, 12), (12, 8))),
    )
    for variant, repeats in twill_specs:
        for repeat in repeats:
            structured.append(("twill", variant, repeat, {}))
            structured.append(("twill", variant, repeat, {"direction": "left"}))
            structured.append(("twill", variant, repeat, {"direction": "right"}))
        structured.append(("twill", variant, None, {}))
        structured.append(("twill", variant, None, {"direction": "left"}))

    for variant in ("5-end", "8-end"):
        period = 5 if variant == "5-end" else 8
        for face in ("warp", "weft"):
            structured.append(
                ("satin", variant, (period, period), {"face": face, "move": 2 if period == 5 else 3})
            )
            structured.append(("satin", variant, None, {"face": face}))
        structured.append(("satin", variant, None, {}))
        structured.append(("satin", variant, (period, period), {}))
        structured.append(("satin", variant, None, {"move": 2 if period == 5 else 3}))

    derived_specs = (
        ("diamond", "2/2", (8, 8), {}),
        ("diamond", "2/2", (16, 8), {}),
        ("diamond", "2/2", (16, 16), {}),
        ("diamond", "2/1", (6, 6), {}),
        ("diamond", "2/1", (12, 12), {}),
        ("diamond", "3/1", (8, 8), {}),
        ("diamond", "3/1", (16, 8), {}),
        ("diamond", "2/2", None, {}),
        ("herringbone", "2/2", (8, 4), {}),
        ("herringbone", "2/2", (16, 8), {}),
        ("herringbone", "2/2", (16, 4), {}),
        ("herringbone", "2/1", (8, 3), {}),
        ("herringbone", "2/1", (16, 6), {}),
        ("herringbone", "3/1", (8, 4), {}),
        ("herringbone", "3/1", (16, 8), {}),
        ("herringbone", "2/2", None, {"block": 4}),
        ("herringbone", "2/1", None, {}),
    )
    structured.extend(derived_specs)

    def _compatible(yarns: dict[str, dict[str, object]] | None, constraints: dict[str, object] | None, repeat: tuple[int, int] | None) -> bool:
        del constraints
        if not yarns:
            return True
        for yarn in yarns.values():
            seq = yarn.get("colour_repeat")
            if seq and isinstance(seq, list):
                if repeat is None:
                    return False
                length = len(seq)
                if repeat[0] % length and length % repeat[0]:
                    return False
                if repeat[1] % length and length % repeat[1]:
                    return False
        return True

    base_index = 0
    for family, variant, repeat, params in structured:
        chosen: list[tuple[int, dict[str, dict[str, object]] | None, dict[str, object] | None]] = [(0, None, None)]
        cursor = base_index * 2 + 1
        scanned = 0
        extra_options_count = len(extras_options)
        while len(chosen) < 2 and scanned < extra_options_count * 3:
            extra_index = (cursor + scanned) % extra_options_count
            yarns, constraints = extras_options[extra_index]
            scanned += 3
            if not _compatible(yarns, constraints, repeat):
                continue
            if any(existing[0] == extra_index for existing in chosen):
                continue
            chosen.append((extra_index, yarns, constraints))
        base_index += 1
        for extra_index, yarns, constraints in chosen:
            raw = _candidate_ok(
                structure=family,
                variant=variant if family not in ("plain", "basket") else None,
                repeat=(
                    {"warp": repeat[0], "weft": repeat[1]}
                    if repeat is not None
                    else None
                ),
                parameters=dict(params) if params else None,
                yarn_systems=yarns,
                constraints=constraints,
            )
            prompts = _positive_case_prompts(
                f"{family}-{variant}-{repeat}-{extra_index}",
                family,
                variant,
                repeat,
                None,
                params,
                yarns,
                constraints,
            )
            cases.append(
                Case(
                    category=family,
                    intent=f"{family}-{variant}",
                    raw_candidate=raw,
                    prompts=prompts,
                    template_family=f"{family}-templates-v4",
                )
            )

    dimension_specs = (
        ("plain", "plain", (4, 4), (8, 8), {}),
        ("plain", "plain", (6, 6), (12, 12), {}),
        ("basket", "2/2", (4, 4), (8, 8), {}),
        ("twill", "2/2", (4, 4), (8, 8), {}),
        ("twill", "2/1", (3, 3), (9, 9), {}),
        ("twill", "3/1", (4, 4), (12, 8), {}),
        ("satin", "5-end", (5, 5), (10, 10), {"face": "warp"}),
        ("satin", "8-end", (8, 8), (16, 16), {"face": "weft"}),
        ("diamond", "2/2", (8, 8), (16, 16), {}),
        ("herringbone", "2/2", (8, 4), (16, 8), {}),
    )
    for family, variant, repeat, dimensions, params in dimension_specs:
        for extra_index, (yarns, constraints) in enumerate(
            [(None, None), ({"warp": _yarn("warp", material="cotton")}, None)]
        ):
            raw = _candidate_ok(
                structure=family,
                variant=variant if family not in ("plain", "basket") else None,
                repeat={"warp": repeat[0], "weft": repeat[1]},
                dimensions={"warp": dimensions[0], "weft": dimensions[1]},
                parameters=dict(params) if params else None,
                yarn_systems=yarns,
                constraints=constraints,
            )
            prompts = _positive_case_prompts(
                f"dims-{family}-{variant}-{extra_index}",
                family,
                variant,
                repeat,
                dimensions,
                params,
                yarns,
                constraints,
            )
            cases.append(
                Case(
                    category=family,
                    intent=f"{family}-{variant}-dimensions",
                    raw_candidate=raw,
                    prompts=prompts,
                    template_family=f"{family}-templates-v4",
                )
            )
    return cases


def _creative_ok(**fields: object) -> dict[str, object]:
    """Build an explicit OK creative candidate; omitted fields stay additive."""
    raw = _candidate_ok(
        structure=fields.pop("structure", "plain"),
        variant=fields.pop("variant", None),
        repeat=fields.pop("repeat", (4, 4)),
        dimensions=fields.pop("dimensions", None),
        parameters=fields.pop("parameters", None),
        yarn_systems=fields.pop("yarn_systems", None),
        constraints=fields.pop("constraints", None),
        design_id=fields.pop("design_id", None),
        notes=fields.pop("notes", None),
    )
    if isinstance(raw.get("repeat"), tuple):
        repeat = raw["repeat"]
        assert isinstance(repeat, tuple)
        raw["repeat"] = {"warp": repeat[0], "weft": repeat[1]}
    if isinstance(raw.get("dimensions"), tuple):
        dimensions = raw["dimensions"]
        assert isinstance(dimensions, tuple)
        raw["dimensions"] = {"warp": dimensions[0], "weft": dimensions[1]}
    raw.update(fields)
    return raw


def _application(
    product: str, use: str | None = None, style: str | None = None
) -> dict[str, object]:
    application: dict[str, object] = {"product": product}
    if use is not None:
        application["use"] = use
    if style is not None:
        application["style"] = style
    return application


def _physical(width_cm: int, length_cm: int) -> dict[str, int]:
    return {"width_cm": width_cm, "length_cm": length_cm}


def _colourway(
    colourway_id: str,
    *,
    warp: tuple[str, ...] = (),
    weft: tuple[str, ...] = (),
) -> dict[str, object]:
    return {"id": colourway_id, "warp": list(warp), "weft": list(weft)}


def _grid_motif(
    motif_id: str,
    *,
    width: int,
    height: int,
    rows: tuple[str, ...],
    effect: str,
    palette: dict[str, str],
    cell: int | None = None,
    period: int | None = None,
    direction: str | None = None,
    margin: int | None = None,
) -> dict[str, object]:
    assert len(rows) == height
    assert all(len(row) == width for row in rows)
    joined_rows = "".join(rows)
    for symbol in palette:
        assert symbol in joined_rows, f"grid palette key {symbol!r} missing from rows"
    motif: dict[str, object] = {
        "id": motif_id,
        "kind": "grid",
        "width": width,
        "height": height,
        "effect": effect,
        "rows": list(rows),
        "palette": dict(palette),
    }
    for key, value in (
        ("cell", cell),
        ("period", period),
        ("direction", direction),
        ("margin", margin),
    ):
        if value is not None:
            motif[key] = value
    return motif


def _procedural_motif(
    motif_id: str,
    kind: str,
    *,
    width: int,
    height: int,
    effect: str,
    palette: dict[str, str] | None = None,
    cell: int | None = None,
    period: int | None = None,
    direction: str | None = None,
    margin: int | None = None,
) -> dict[str, object]:
    motif: dict[str, object] = {
        "id": motif_id,
        "kind": kind,
        "width": width,
        "height": height,
        "effect": effect,
        "rows": [],
    }
    if palette:
        motif["palette"] = dict(palette)
    for key, value in (
        ("cell", cell),
        ("period", period),
        ("direction", direction),
        ("margin", margin),
    ):
        if value is not None:
            motif[key] = value
    return motif


def _panel(
    panel_id: str,
    region: tuple[int, int, int, int],
    *,
    motif: str | None = None,
    colourway: str | None = None,
    tile: bool = True,
    label: str | None = None,
) -> dict[str, object]:
    panel: dict[str, object] = {
        "id": panel_id,
        "region": {"x": region[0], "y": region[1], "width": region[2], "height": region[3]},
        "tile": tile,
    }
    if motif is not None:
        panel["motif"] = motif
    if colourway is not None:
        panel["colourway"] = colourway
    if label is not None:
        panel["label"] = label
    return panel


def _construction(
    *,
    finish: str | None = None,
    join: str | None = None,
    layers: int | None = None,
    notes: str | None = None,
) -> dict[str, object]:
    construction: dict[str, object] = {}
    if finish is not None:
        construction["finish"] = finish
    if join is not None:
        construction["join"] = join
    if layers is not None:
        construction["layers"] = layers
    if notes is not None:
        construction["notes"] = notes
    return construction


def _creative_base_phrase(raw: dict[str, object]) -> str:
    structure = raw.get("structure")
    variant = raw.get("variant")
    repeat = raw.get("repeat")
    dimensions = raw.get("dimensions")
    if structure and isinstance(repeat, dict):
        repeat_text = f"{repeat['warp']}x{repeat['weft']}"
        if structure in ("plain", "basket"):
            text = f"A {structure} weave with a {repeat_text} repeat"
        elif structure == "satin":
            variant_text = f"{variant} " if variant else ""
            text = f"A {variant_text}satin weave with a {repeat_text} repeat"
        else:
            variant_text = f"{variant} " if variant else ""
            text = f"A {variant_text}{structure} weave with a {repeat_text} repeat"
    else:
        text = f"A {structure or 'woven'} design"
    if isinstance(dimensions, dict):
        text += f" and {dimensions['warp']}x{dimensions['weft']} dimensions"
    return text


def _creative_details(raw: dict[str, object]) -> list[str]:
    details: list[str] = []
    application = raw.get("application")
    if isinstance(application, dict):
        text = f"application {application['product']}"
        if application.get("use"):
            text += f" for {application['use']}"
        if application.get("style"):
            text += f" in {application['style']} style"
        details.append(text)
    physical = raw.get("physical_dimensions")
    if isinstance(physical, dict):
        details.append(
            f"physical dimensions {physical['width_cm']} cm wide by "
            f"{physical['length_cm']} cm long"
        )
    colourways = raw.get("colourways")
    if isinstance(colourways, list):
        for colourway in colourways:
            if not isinstance(colourway, dict):
                continue
            parts: list[str] = []
            if colourway.get("warp"):
                parts.append("warp " + ", ".join(str(c) for c in colourway["warp"]))
            if colourway.get("weft"):
                parts.append("weft " + ", ".join(str(c) for c in colourway["weft"]))
            details.append(
                f"colourway {colourway['id']} with " + " and ".join(parts)
            )
    motifs = raw.get("motifs")
    if isinstance(motifs, list):
        for motif in motifs:
            if not isinstance(motif, dict):
                continue
            text = (
                f"{motif['kind']} motif {motif['id']} at {motif['width']}x"
                f"{motif['height']} with effect {motif['effect']}"
            )
            if motif.get("kind") == "grid":
                rows = motif.get("rows") or []
                text += " rows " + " / ".join(f'"{row}"' for row in rows)
            attrs: list[str] = []
            for key in ("direction", "cell", "period", "margin"):
                if motif.get(key) is not None:
                    attrs.append(f"{key} {motif[key]}")
            if attrs and motif.get("kind") != "grid":
                text += " " + ", ".join(attrs)
            palette = motif.get("palette") or {}
            if isinstance(palette, dict) and palette:
                text += " palette " + ", ".join(
                    f"{key}={value}" for key, value in sorted(palette.items())
                )
            details.append(text)
    panels = raw.get("panels")
    if isinstance(panels, list):
        for panel in panels:
            if not isinstance(panel, dict):
                continue
            region = panel["region"]
            assert isinstance(region, dict)
            text = (
                f"panel {panel['id']} at ({region['x']},{region['y']}) size "
                f"{region['width']}x{region['height']}"
            )
            if panel.get("motif") is not None:
                text += f" with motif {panel['motif']}"
            if panel.get("colourway") is not None:
                text += f" and colourway {panel['colourway']}"
            text += " tiled" if panel.get("tile", True) else " not tiled"
            if panel.get("label") is not None:
                text += f' labelled "{panel["label"]}"'
            details.append(text)
    construction = raw.get("construction")
    if isinstance(construction, dict):
        parts: list[str] = []
        for key in ("finish", "join", "layers", "notes"):
            if construction.get(key) is not None:
                parts.append(f"{key} {construction[key]}")
        if parts:
            details.append("construction " + ", ".join(parts))
    return details


def _creative_prompt_set(base: str, details: list[str]) -> tuple[str, ...]:
    cleaned = [part.strip().rstrip(".") for part in details if part.strip()]
    detail_text = "; ".join(cleaned)
    base_text = base.strip().rstrip(".")
    forms = (
        f"{base_text}. {detail_text[:1].upper()}{detail_text[1:]}.",
        f"{base_text}, with {detail_text}.",
        f"Design {base_text[:1].lower()}{base_text[1:]}: {detail_text}.",
        f"{base_text}. Include {detail_text}.",
    )
    return tuple(forms)


def _creative_case(
    category: str,
    intent: str,
    raw: dict[str, object],
    *,
    template_family: str = "creative-templates-v1",
    metadata: dict[str, object] | None = None,
    prompts: tuple[str, ...] | None = None,
) -> Case:
    if prompts is None:
        prompts = _creative_prompt_set(
            _creative_base_phrase(raw), _creative_details(raw)
        )
    return Case(
        category=category,
        intent=intent,
        raw_candidate=raw,
        prompts=prompts,
        template_family=template_family,
        metadata=dict(metadata or {}),
    )


def _motif_cases_for_kind(kind: str, motifs: list[dict[str, object]]) -> list[Case]:
    cases: list[Case] = []
    for motif in motifs:
        effect = str(motif["effect"])
        raw = _creative_ok(repeat=(4, 4), motifs=[motif])
        cases.append(
            _creative_case(
                f"creative_motif_{kind}",
                f"creative-motif-{kind}-{effect}",
                raw,
                template_family=f"creative-motif-{kind}-v1",
            )
        )
    return cases


def build_creative_cases() -> list[Case]:
    cases: list[Case] = []

    # Creative application + physical dimensions + colourways + construction.
    application_specs: list[tuple[str, dict[str, object]]] = (
        (
            "creative-application-scarf",
            _creative_ok(
                repeat=(4, 4),
                application=_application("scarf", "winter wear", "minimal"),
            ),
        ),
        (
            "creative-application-runner",
            _creative_ok(
                repeat=(4, 4),
                application=_application("table runner", "dining", "geometric"),
                physical_dimensions=_physical(30, 120),
            ),
        ),
        (
            "creative-application-cushion",
            _creative_ok(
                structure="twill",
                variant="2/2",
                repeat=(4, 4),
                application=_application("cushion cover", style="rustic"),
                physical_dimensions=_physical(40, 40),
                design_id="cushion_rustic",
                notes="envelope back closure",
            ),
        ),
        (
            "creative-application-tote",
            _creative_ok(
                repeat=(4, 4),
                application=_application("tote bag", "market", "casual"),
                design_id="market_tote",
            ),
        ),
        (
            "creative-application-tea-towel",
            _creative_ok(
                structure="basket",
                repeat=(4, 4),
                application=_application("tea towel", "kitchen"),
            ),
        ),
    )
    for intent, raw in application_specs:
        cases.append(
            _creative_case(
                "creative_application",
                intent,
                raw,
                template_family="creative-application-v1",
            )
        )

    physical_specs: list[tuple[str, dict[str, object]]] = (
        (
            "creative-physical-sash",
            _creative_ok(repeat=(2, 2), physical_dimensions=_physical(18, 160)),
        ),
        (
            "creative-physical-stole",
            _creative_ok(
                structure="twill",
                variant="2/2",
                repeat=(4, 4),
                physical_dimensions=_physical(50, 200),
            ),
        ),
        (
            "creative-physical-coaster",
            _creative_ok(
                repeat=(4, 4),
                dimensions=(8, 8),
                physical_dimensions=_physical(12, 12),
            ),
        ),
        (
            "creative-physical-wrap",
            _creative_ok(
                structure="basket",
                repeat=(4, 4),
                physical_dimensions=_physical(45, 180),
                application=_application("wrap", "evening", "soft"),
            ),
        ),
    )
    for intent, raw in physical_specs:
        cases.append(
            _creative_case(
                "creative_physical",
                intent,
                raw,
                template_family="creative-physical-v1",
            )
        )

    colourway_specs: list[tuple[str, dict[str, object]]] = (
        (
            "creative-colourway-harbour",
            _creative_ok(
                repeat=(4, 4),
                colourways=[
                    _colourway(
                        "harbour",
                        warp=("navy", "white"),
                        weft=("cream",),
                    )
                ],
            ),
        ),
        (
            "creative-colourway-sunset",
            _creative_ok(
                structure="twill",
                variant="2/2",
                repeat=(4, 4),
                colourways=[
                    _colourway(
                        "sunset",
                        warp=("red", "gold"),
                        weft=("#112233",),
                    )
                ],
            ),
        ),
        (
            "creative-colourway-duo",
            _creative_ok(
                repeat=(4, 4),
                colourways=[
                    _colourway(
                        "daybreak",
                        warp=("blue", "white"),
                        weft=("cream",),
                    ),
                    _colourway("dusk", warp=("navy",), weft=("gold",)),
                ],
            ),
        ),
        (
            "creative-colourway-ruby",
            _creative_ok(
                structure="twill",
                variant="2/1",
                repeat=(3, 3),
                colourways=[
                    _colourway(
                        "ruby",
                        warp=("red",),
                        weft=("#aabbcc", "gold"),
                    )
                ],
                design_id="ruby_twill",
                notes="colourway study",
            ),
        ),
    )
    for intent, raw in colourway_specs:
        cases.append(
            _creative_case(
                "creative_colourway",
                intent,
                raw,
                template_family="creative-colourway-v1",
            )
        )

    construction_specs: list[tuple[str, dict[str, object]]] = (
        (
            "creative-construction-fringed",
            _creative_ok(
                repeat=(4, 4),
                construction=_construction(
                    finish="twisted fringe",
                    join="seamed ends",
                    layers=1,
                    notes="lined with plain cotton",
                ),
            ),
        ),
        (
            "creative-construction-double",
            _creative_ok(
                structure="twill",
                variant="2/2",
                repeat=(4, 4),
                construction=_construction(
                    finish="hemmed",
                    join="French seam",
                    layers=2,
                    notes="double-layer sash",
                ),
            ),
        ),
        (
            "creative-construction-rolled",
            _creative_ok(
                repeat=(4, 4),
                construction=_construction(
                    finish="hand-rolled hem",
                    layers=3,
                ),
            ),
        ),
    )
    for intent, raw in construction_specs:
        cases.append(
            _creative_case(
                "creative_construction",
                intent,
                raw,
                template_family="creative-construction-v1",
            )
        )

    # Every motif kind with every supported effect.
    grid_motifs = [
        _grid_motif(
            "grid_inv",
            width=4,
            height=4,
            rows=("X.X.", "X.X.", "X.X.", "X.X."),
            effect="invert",
            palette={"X": "gold"},
            cell=1,
        ),
        _grid_motif(
            "grid_warp",
            width=4,
            height=2,
            rows=("XoXo", "XoXo"),
            effect="warp_over",
            palette={"X": "blue", "o": "cream"},
        ),
        _grid_motif(
            "grid_weft",
            width=4,
            height=4,
            rows=("XXXX", "X..X", "X..X", "XXXX"),
            effect="weft_over",
            palette={"X": "red"},
        ),
        _grid_motif(
            "grid_keep",
            width=4,
            height=4,
            rows=("X..X", ".XX.", ".XX.", "X..X"),
            effect="keep",
            palette={"X": "#aabbcc"},
        ),
    ]
    stripe_motifs = [
        _procedural_motif(
            "stripe_inv",
            "stripes",
            width=8,
            height=8,
            effect="invert",
            direction="vertical",
            cell=1,
            period=4,
            palette={"on": "blue", "off": "cream"},
        ),
        _procedural_motif(
            "stripe_warp",
            "stripes",
            width=6,
            height=6,
            effect="warp_over",
            direction="horizontal",
            cell=2,
            period=3,
            palette={"on": "navy", "off": "white"},
        ),
        _procedural_motif(
            "stripe_weft",
            "stripes",
            width=4,
            height=4,
            effect="weft_over",
            direction="vertical",
            cell=1,
            period=2,
            palette={"on": "#112233", "off": "gold"},
        ),
        _procedural_motif(
            "stripe_keep",
            "stripes",
            width=8,
            height=4,
            effect="keep",
            direction="horizontal",
            cell=2,
            period=4,
            palette={"on": "green", "off": "beige"},
        ),
    ]
    checker_motifs = [
        _procedural_motif(
            "check_inv",
            "checker",
            width=4,
            height=4,
            effect="invert",
            cell=1,
            palette={"on": "red", "off": "white"},
        ),
        _procedural_motif(
            "check_warp",
            "checker",
            width=6,
            height=4,
            effect="warp_over",
            cell=2,
            palette={"on": "navy", "off": "gold"},
        ),
        _procedural_motif(
            "check_weft",
            "checker",
            width=6,
            height=6,
            effect="weft_over",
            cell=3,
            palette={"on": "green", "off": "cream"},
        ),
        _procedural_motif(
            "check_keep",
            "checker",
            width=4,
            height=4,
            effect="keep",
            cell=2,
            palette={"on": "#334455", "off": "beige"},
        ),
    ]
    diamond_motifs = [
        _procedural_motif(
            "diamond_inv",
            "diamond",
            width=8,
            height=8,
            effect="invert",
            cell=2,
            palette={"on": "purple", "off": "cream"},
        ),
        _procedural_motif(
            "diamond_warp",
            "diamond",
            width=6,
            height=6,
            effect="warp_over",
            cell=1,
            palette={"on": "blue", "off": "white"},
        ),
        _procedural_motif(
            "diamond_weft",
            "diamond",
            width=4,
            height=4,
            effect="weft_over",
            cell=2,
            palette={"on": "red", "off": "#aabbcc"},
        ),
        _procedural_motif(
            "diamond_keep",
            "diamond",
            width=8,
            height=4,
            effect="keep",
            cell=4,
            palette={"on": "gold", "off": "navy"},
        ),
    ]
    border_motifs = [
        _procedural_motif(
            "border_inv",
            "border",
            width=8,
            height=8,
            effect="invert",
            margin=1,
            palette={"on": "gold", "off": "navy"},
        ),
        _procedural_motif(
            "border_warp",
            "border",
            width=6,
            height=6,
            effect="warp_over",
            margin=2,
            palette={"on": "red", "off": "white"},
        ),
        _procedural_motif(
            "border_weft",
            "border",
            width=4,
            height=4,
            effect="weft_over",
            margin=1,
            palette={"on": "#112233", "off": "cream"},
        ),
        _procedural_motif(
            "border_keep",
            "border",
            width=8,
            height=8,
            effect="keep",
            margin=2,
            palette={"on": "green", "off": "beige"},
        ),
    ]
    cases.extend(_motif_cases_for_kind("grid", grid_motifs))
    cases.extend(_motif_cases_for_kind("stripes", stripe_motifs))
    cases.extend(_motif_cases_for_kind("checker", checker_motifs))
    cases.extend(_motif_cases_for_kind("diamond", diamond_motifs))
    cases.extend(_motif_cases_for_kind("border", border_motifs))

    # Panel placement, tiling, labels and declared references.
    panel_specs: list[dict[str, object]] = [
        _creative_ok(
            repeat=(4, 4),
            dimensions=(8, 8),
            colourways=[
                _colourway("harbour", warp=("navy", "white"), weft=("cream",))
            ],
            motifs=[
                _grid_motif(
                    "panel_grid",
                    width=4,
                    height=4,
                    rows=("X.X.", ".X.X", "X.X.", ".X.X"),
                    effect="invert",
                    palette={"X": "gold"},
                )
            ],
            panels=[
                _panel(
                    "centre",
                    (2, 2, 4, 4),
                    motif="panel_grid",
                    colourway="harbour",
                    tile=True,
                    label="Centre field",
                )
            ],
        ),
        _creative_ok(
            structure="twill",
            variant="2/2",
            repeat=(4, 4),
            dimensions=(12, 12),
            colourways=[
                _colourway("main", warp=("blue", "white"), weft=("cream",)),
                _colourway("edge", warp=("red",), weft=("gold",)),
            ],
            motifs=[
                _procedural_motif(
                    "panel_stripes",
                    "stripes",
                    width=4,
                    height=4,
                    effect="warp_over",
                    direction="horizontal",
                    cell=1,
                    period=2,
                    palette={"on": "navy", "off": "white"},
                ),
                _procedural_motif(
                    "panel_border",
                    "border",
                    width=4,
                    height=4,
                    effect="invert",
                    margin=1,
                    palette={"on": "gold", "off": "navy"},
                ),
            ],
            panels=[
                _panel(
                    "field",
                    (0, 0, 8, 12),
                    motif="panel_stripes",
                    colourway="main",
                    tile=True,
                    label="Field",
                ),
                _panel(
                    "band",
                    (8, 0, 4, 12),
                    motif="panel_border",
                    colourway="edge",
                    tile=True,
                    label="Border band",
                ),
            ],
        ),
        _creative_ok(
            repeat=(4, 4),
            dimensions=(8, 8),
            colourways=[
                _colourway("calm", warp=("blue",), weft=("cream",))
            ],
            panels=[
                _panel(
                    "ground",
                    (0, 0, 8, 8),
                    colourway="calm",
                    tile=False,
                    label="Ground",
                )
            ],
        ),
        _creative_ok(
            repeat=(4, 4),
            dimensions=(8, 8),
            motifs=[
                _procedural_motif(
                    "panel_checker",
                    "checker",
                    width=4,
                    height=4,
                    effect="weft_over",
                    cell=2,
                    palette={"on": "red", "off": "white"},
                )
            ],
            panels=[
                _panel(
                    "patch",
                    (1, 1, 4, 4),
                    motif="panel_checker",
                    tile=False,
                )
            ],
        ),
        _creative_ok(
            structure="basket",
            repeat=(4, 4),
            dimensions=(8, 8),
            colourways=[
                _colourway("harbour", warp=("navy", "white"), weft=("cream",)),
                _colourway("dusk", warp=("navy",), weft=("gold",)),
            ],
            motifs=[
                _procedural_motif(
                    "panel_frame",
                    "border",
                    width=4,
                    height=4,
                    effect="keep",
                    margin=1,
                    palette={"on": "gold", "off": "navy"},
                )
            ],
            panels=[
                _panel(
                    "full",
                    (0, 0, 8, 8),
                    motif="panel_frame",
                    colourway="harbour",
                    tile=True,
                    label="Full field",
                ),
                _panel(
                    "overlay",
                    (2, 2, 4, 4),
                    colourway="dusk",
                    tile=False,
                    label="Overlay",
                ),
            ],
        ),
    ]
    for index, raw in enumerate(panel_specs, 1):
        cases.append(
            _creative_case(
                "creative_panel",
                f"creative-panel-{index}",
                raw,
                template_family="creative-panel-v1",
            )
        )

    # Deliberate limitation scenarios: schema-valid placements that clip/lower.
    limitation_specs: list[tuple[str, dict[str, object]]] = (
        (
            "creative-limitation-out-of-bounds",
            _creative_ok(
                repeat=(4, 4),
                dimensions=(8, 8),
                colourways=[
                    _colourway("harbour", warp=("navy", "white"), weft=("cream",))
                ],
                motifs=[
                    _grid_motif(
                        "limit_grid",
                        width=4,
                        height=4,
                        rows=("X..X", ".XX.", ".XX.", "X..X"),
                        effect="invert",
                        palette={"X": "gold"},
                    )
                ],
                panels=[
                    _panel(
                        "wide",
                        (6, 6, 8, 8),
                        motif="limit_grid",
                        colourway="harbour",
                        tile=True,
                        label="Out-of-bounds panel",
                    )
                ],
            ),
        ),
        (
            "creative-limitation-motif-clip",
            _creative_ok(
                repeat=(4, 4),
                dimensions=(8, 8),
                motifs=[
                    _procedural_motif(
                        "limit_diamond",
                        "diamond",
                        width=8,
                        height=8,
                        effect="invert",
                        cell=2,
                        palette={"on": "blue", "off": "cream"},
                    )
                ],
                panels=[
                    _panel(
                        "small",
                        (2, 2, 4, 4),
                        motif="limit_diamond",
                        tile=False,
                        label="Clipped motif panel",
                    )
                ],
            ),
        ),
    )
    for intent, raw in limitation_specs:
        cases.append(
            _creative_case(
                "creative_limitations",
                intent,
                raw,
                template_family="creative-limitations-v1",
            )
        )

    # Multi-turn refinement records carry explicit previous prompt/patch metadata.
    update_defs: list[tuple[str, dict[str, object], str, dict[str, object]]] = (
        (
            "creative-update-scarf-style",
            _creative_ok(
                repeat=(4, 4),
                application=_application("scarf", style="minimal"),
                colourways=[
                    _colourway(
                        "harbour",
                        warp=("navy", "white"),
                        weft=("cream",),
                    )
                ],
            ),
            "A plain weave scarf with a 4x4 repeat and no colourway yet.",
            {"application.style": "minimal", "colourways": ["harbour"]},
        ),
        (
            "creative-update-stripe-effect",
            _creative_ok(
                repeat=(4, 4),
                motifs=[
                    _procedural_motif(
                        "stripes_update",
                        "stripes",
                        width=8,
                        height=8,
                        effect="warp_over",
                        direction="horizontal",
                        cell=2,
                        period=4,
                        palette={"on": "blue", "off": "cream"},
                    )
                ],
            ),
            "A plain weave 4x4 with vertical invert stripes.",
            {
                "motifs[0].effect": "warp_over",
                "motifs[0].direction": "horizontal",
            },
        ),
        (
            "creative-update-panel-label",
            _creative_ok(
                repeat=(4, 4),
                dimensions=(8, 8),
                colourways=[
                    _colourway(
                        "harbour",
                        warp=("navy", "white"),
                        weft=("cream",),
                    )
                ],
                motifs=[
                    _grid_motif(
                        "panel_grid_update",
                        width=4,
                        height=4,
                        rows=("X.X.", ".X.X", "X.X.", ".X.X"),
                        effect="invert",
                        palette={"X": "gold"},
                    )
                ],
                panels=[
                    _panel(
                        "centre",
                        (2, 2, 4, 4),
                        motif="panel_grid_update",
                        colourway="harbour",
                        tile=False,
                        label="Centre panel",
                    )
                ],
            ),
            "A plain weave 8x8 with a tiled centre panel and no label.",
            {
                "panels[0].tile": False,
                "panels[0].label": "Centre panel",
            },
        ),
        (
            "creative-update-length",
            _creative_ok(
                structure="twill",
                variant="2/2",
                repeat=(4, 4),
                application=_application("table runner", "dining", "geometric"),
                physical_dimensions=_physical(30, 140),
            ),
            "A 2/2 twill table runner 30 cm wide and 120 cm long.",
            {"physical_dimensions.length_cm": 140},
        ),
        (
            "creative-update-palette",
            _creative_ok(
                repeat=(4, 4),
                motifs=[
                    _procedural_motif(
                        "diamond_update",
                        "diamond",
                        width=8,
                        height=8,
                        effect="weft_over",
                        cell=2,
                        palette={"on": "gold", "off": "#112233"},
                    )
                ],
            ),
            "A plain weave 4x4 with an invert diamond motif in red and white.",
            {
                "motifs[0].effect": "weft_over",
                "motifs[0].palette": {"on": "gold", "off": "#112233"},
            },
        ),
        (
            "creative-update-construction",
            _creative_ok(
                structure="basket",
                repeat=(4, 4),
                construction=_construction(
                    finish="twisted fringe",
                    join="seamed ends",
                    layers=2,
                    notes="lined with cotton",
                ),
            ),
            "A 2/2 basket weave with a hemmed single-layer finish.",
            {
                "construction.finish": "twisted fringe",
                "construction.join": "seamed ends",
                "construction.layers": 2,
            },
        ),
        (
            "creative-update-colourway-size",
            _creative_ok(
                repeat=(4, 4),
                application=_application("cushion cover", "living room", "rustic"),
                physical_dimensions=_physical(45, 45),
                colourways=[
                    _colourway(
                        "moss",
                        warp=("green", "white"),
                        weft=("beige",),
                    )
                ],
            ),
            "A plain weave cushion cover 40 cm square in blue and cream.",
            {
                "application.style": "rustic",
                "physical_dimensions.width_cm": 45,
                "colourways": ["moss"],
            },
        ),
        (
            "creative-update-panel-region",
            _creative_ok(
                structure="twill",
                variant="2/2",
                repeat=(4, 4),
                dimensions=(8, 8),
                colourways=[
                    _colourway(
                        "harbour",
                        warp=("navy", "white"),
                        weft=("cream",),
                    )
                ],
                motifs=[
                    _procedural_motif(
                        "checker_update",
                        "checker",
                        width=4,
                        height=4,
                        effect="invert",
                        cell=2,
                        palette={"on": "red", "off": "white"},
                    )
                ],
                panels=[
                    _panel(
                        "field",
                        (0, 0, 8, 8),
                        motif="checker_update",
                        colourway="harbour",
                        tile=True,
                        label="Main field",
                    )
                ],
            ),
            "A 2/2 twill 8x8 with a 6x6 checker panel field.",
            {"panels[0].region": {"x": 0, "y": 0, "width": 8, "height": 8}},
        ),
    )
    for intent, raw, previous_prompt, update_patch in update_defs:
        base_phrase = _creative_base_phrase(raw)
        prompts = _creative_prompt_set(
            f"Refine the previous design to {base_phrase[:1].lower()}{base_phrase[1:]}",
            _creative_details(raw),
        )
        cases.append(
            _creative_case(
                "creative_update",
                intent,
                raw,
                template_family="creative-update-v1",
                metadata={
                    "previous_prompt": previous_prompt,
                    "update_patch": update_patch,
                },
                prompts=prompts,
            )
        )

    # Unseen palette+motif+application combinations, held out by category split.
    unseen_defs: list[dict[str, object]] = [
        _creative_ok(
            repeat=(4, 4),
            dimensions=(8, 8),
            application=_application("poncho", "festival", "bohemian"),
            physical_dimensions=_physical(70, 180),
            colourways=[
                _colourway(
                    "aurora",
                    warp=("#123456", "cream"),
                    weft=("#abcdef",),
                )
            ],
            motifs=[
                _procedural_motif(
                    "unseen_border",
                    "border",
                    width=8,
                    height=8,
                    effect="invert",
                    margin=2,
                    palette={"on": "#ffd700", "off": "navy"},
                )
            ],
            panels=[
                _panel(
                    "field",
                    (0, 0, 8, 8),
                    motif="unseen_border",
                    colourway="aurora",
                    tile=True,
                    label="Aurora field",
                )
            ],
            design_id="aurora_poncho",
        ),
        _creative_ok(
            structure="twill",
            variant="2/2",
            repeat=(4, 4),
            dimensions=(8, 8),
            application=_application("wall hanging", "living room", "modern"),
            physical_dimensions=_physical(60, 90),
            colourways=[
                _colourway(
                    "lagoon",
                    warp=("blue", "green"),
                    weft=("cream",),
                )
            ],
            motifs=[
                _procedural_motif(
                    "unseen_diamond",
                    "diamond",
                    width=8,
                    height=8,
                    effect="warp_over",
                    cell=2,
                    palette={"on": "gold", "off": "#112233"},
                )
            ],
        ),
        _creative_ok(
            repeat=(4, 4),
            application=_application("bookmark", "reading", "vintage"),
            physical_dimensions=_physical(5, 20),
            colourways=[
                _colourway(
                    "ember",
                    warp=("red", "gold"),
                    weft=("brown",),
                )
            ],
            motifs=[
                _procedural_motif(
                    "unseen_stripes",
                    "stripes",
                    width=4,
                    height=8,
                    effect="weft_over",
                    direction="horizontal",
                    cell=1,
                    period=2,
                    palette={"on": "#aa3300", "off": "cream"},
                )
            ],
        ),
        _creative_ok(
            structure="basket",
            repeat=(4, 4),
            dimensions=(8, 8),
            application=_application("apron", "cooking", "farmhouse"),
            physical_dimensions=_physical(70, 90),
            colourways=[
                _colourway(
                    "orchid",
                    warp=("purple", "white"),
                    weft=("cream",),
                )
            ],
            motifs=[
                _procedural_motif(
                    "unseen_checker",
                    "checker",
                    width=4,
                    height=4,
                    effect="keep",
                    cell=2,
                    palette={"on": "purple", "off": "#f5f5dc"},
                )
            ],
            construction=_construction(
                finish="hemmed",
                join="seamed edges",
                layers=1,
                notes="twill tape ties",
            ),
        ),
        _creative_ok(
            repeat=(4, 4),
            application=_application("lunch bag", "school", "playful"),
            physical_dimensions=_physical(25, 30),
            colourways=[
                _colourway(
                    "monsoon",
                    warp=("navy", "green"),
                    weft=("grey",),
                )
            ],
            motifs=[
                _grid_motif(
                    "unseen_grid",
                    width=4,
                    height=4,
                    rows=("X.X.", ".X.X", "X.X.", ".X.X"),
                    effect="invert",
                    palette={"X": "#445566"},
                )
            ],
        ),
        _creative_ok(
            repeat=(4, 4),
            dimensions=(12, 8),
            application=_application("curtain panel", "bedroom", "calm"),
            physical_dimensions=_physical(120, 220),
            colourways=[
                _colourway(
                    "saffron",
                    warp=("yellow", "cream"),
                    weft=("orange",),
                )
            ],
            motifs=[
                _procedural_motif(
                    "unseen_diamond_wide",
                    "diamond",
                    width=8,
                    height=4,
                    effect="invert",
                    cell=4,
                    palette={"on": "orange", "off": "cream"},
                )
            ],
            panels=[
                _panel(
                    "drape",
                    (0, 0, 12, 8),
                    motif="unseen_diamond_wide",
                    colourway="saffron",
                    tile=True,
                    label="Drape field",
                )
            ],
        ),
        _creative_ok(
            structure="twill",
            variant="2/1",
            repeat=(3, 3),
            dimensions=(6, 6),
            application=_application("shawl", "evening", "elegant"),
            physical_dimensions=_physical(55, 190),
            colourways=[
                _colourway(
                    "sea_glass",
                    warp=("green", "white"),
                    weft=("#aabbcc",),
                )
            ],
            motifs=[
                _procedural_motif(
                    "unseen_border_fine",
                    "border",
                    width=8,
                    height=8,
                    effect="warp_over",
                    margin=1,
                    palette={"on": "gold", "off": "green"},
                )
            ],
        ),
        _creative_ok(
            repeat=(4, 4),
            application=_application("pot holder", "kitchen", "rustic"),
            physical_dimensions=_physical(18, 18),
            colourways=[
                _colourway(
                    "cinder",
                    warp=("grey", "black"),
                    weft=("orange",),
                )
            ],
            motifs=[
                _procedural_motif(
                    "unseen_checker_small",
                    "checker",
                    width=4,
                    height=4,
                    effect="invert",
                    cell=1,
                    palette={"on": "orange", "off": "black"},
                )
            ],
            construction=_construction(layers=2, finish="bound edges"),
        ),
        _creative_ok(
            repeat=(4, 4),
            application=_application("pencil case", "school", "geometric"),
            physical_dimensions=_physical(22, 10),
            colourways=[
                _colourway(
                    "meadow",
                    warp=("green", "white"),
                    weft=("cream",),
                )
            ],
            motifs=[
                _procedural_motif(
                    "unseen_stripes_vertical",
                    "stripes",
                    width=8,
                    height=4,
                    effect="keep",
                    direction="vertical",
                    cell=2,
                    period=4,
                    palette={"on": "green", "off": "white"},
                )
            ],
        ),
        _creative_ok(
            structure="twill",
            variant="3/1",
            repeat=(4, 4),
            dimensions=(8, 8),
            application=_application("floor cushion", "reading nook", "eclectic"),
            physical_dimensions=_physical(55, 55),
            colourways=[
                _colourway(
                    "twilight",
                    warp=("navy", "purple"),
                    weft=("gold",),
                )
            ],
            motifs=[
                _procedural_motif(
                    "unseen_diamond_twilight",
                    "diamond",
                    width=8,
                    height=8,
                    effect="weft_over",
                    cell=2,
                    palette={"on": "purple", "off": "navy"},
                )
            ],
            design_id="twilight_floor_cushion",
        ),
        _creative_ok(
            repeat=(4, 4),
            dimensions=(12, 12),
            application=_application("hammock", "garden", "tropical"),
            physical_dimensions=_physical(100, 200),
            colourways=[
                _colourway(
                    "coral",
                    warp=("orange", "red"),
                    weft=("cream",),
                )
            ],
            motifs=[
                _procedural_motif(
                    "unseen_stripes_wide",
                    "stripes",
                    width=4,
                    height=8,
                    effect="invert",
                    direction="horizontal",
                    cell=1,
                    period=2,
                    palette={"on": "#ff7f50", "off": "cream"},
                )
            ],
            panels=[
                _panel(
                    "body",
                    (0, 0, 12, 12),
                    motif="unseen_stripes_wide",
                    colourway="coral",
                    tile=True,
                    label="Body field",
                )
            ],
        ),
        _creative_ok(
            repeat=(4, 4),
            dimensions=(8, 8),
            application=_application("table mat", "dining", "scandinavian"),
            physical_dimensions=_physical(35, 45),
            colourways=[
                _colourway(
                    "slate",
                    warp=("grey", "white"),
                    weft=("navy",),
                )
            ],
            motifs=[
                _procedural_motif(
                    "unseen_border_slate",
                    "border",
                    width=4,
                    height=4,
                    effect="keep",
                    margin=1,
                    palette={"on": "navy", "off": "white"},
                )
            ],
        ),
    ]
    for index, raw in enumerate(unseen_defs, 1):
        cases.append(
            _creative_case(
                "creative_unseen",
                f"creative-unseen-combo-{index}",
                raw,
                template_family="creative-unseen-v1",
            )
        )

    # Creative clarify cases: missing structure or variant with creative intent.
    ambiguous_defs: list[tuple[str, dict[str, object], str]] = []
    ambiguous_defs.append(
        (
            "creative-ambiguous-missing-structure-panel",
            {
                "schema_version": SCHEMA_VERSION,
                "status": "ok",
                "application": _application("scarf", "winter wear", "minimal"),
                "physical_dimensions": _physical(25, 160),
                "colourways": [
                    _colourway(
                        "harbour",
                        warp=("navy", "white"),
                        weft=("cream",),
                    )
                ],
                "motifs": [
                    _procedural_motif(
                        "amb_stripes",
                        "stripes",
                        width=4,
                        height=4,
                        effect="invert",
                        direction="vertical",
                        cell=1,
                        period=2,
                        palette={"on": "blue", "off": "white"},
                    )
                ],
                "panels": [
                    _panel(
                        "field",
                        (0, 0, 4, 4),
                        motif="amb_stripes",
                        colourway="harbour",
                        tile=True,
                        label="Field",
                    )
                ],
            },
            "A woven scarf 25 cm wide and 160 cm long in harbour navy, white and cream with the striped panel field",
        )
    )
    ambiguous_defs.append(
        (
            "creative-ambiguous-missing-structure-construction",
            {
                "schema_version": SCHEMA_VERSION,
                "status": "ok",
                "application": _application("table runner", "dining", "rustic"),
                "colourways": [
                    _colourway(
                        "harbour",
                        warp=("navy",),
                        weft=("cream",),
                    )
                ],
                "motifs": [
                    _grid_motif(
                        "amb_grid",
                        width=4,
                        height=4,
                        rows=("X..X", ".XX.", ".XX.", "X..X"),
                        effect="keep",
                        palette={"X": "gold"},
                    )
                ],
                "construction": _construction(
                    finish="twisted fringe",
                    join="seamed ends",
                    notes="lined with cotton",
                ),
            },
            "A table runner with twisted fringe, harbour colourway and the amb_grid motif",
        )
    )
    ambiguous_defs.append(
        (
            "creative-ambiguous-missing-variant-twill",
            {
                "schema_version": SCHEMA_VERSION,
                "status": "ok",
                "structure": "twill",
                "repeat": {"warp": 4, "weft": 4},
                "application": _application("scarf", "winter wear", "soft"),
                "motifs": [
                    _procedural_motif(
                        "amb_twill_stripes",
                        "stripes",
                        width=4,
                        height=4,
                        effect="warp_over",
                        direction="horizontal",
                        cell=1,
                        period=2,
                        palette={"on": "navy", "off": "white"},
                    )
                ],
                "colourways": [
                    _colourway(
                        "harbour",
                        warp=("navy", "white"),
                        weft=("cream",),
                    )
                ],
            },
            "A twill weave scarf with a 4x4 repeat, harbour colourway and horizontal stripes",
        )
    )
    ambiguous_defs.append(
        (
            "creative-ambiguous-missing-variant-diamond",
            {
                "schema_version": SCHEMA_VERSION,
                "status": "ok",
                "structure": "diamond",
                "repeat": {"warp": 8, "weft": 8},
                "application": _application("cushion", "living room", "geometric"),
                "colourways": [
                    _colourway(
                        "dusk",
                        warp=("navy",),
                        weft=("gold",),
                    )
                ],
                "motifs": [
                    _grid_motif(
                        "amb_diamond_grid",
                        width=4,
                        height=4,
                        rows=("X.X.", "X.X.", "X.X.", "X.X."),
                        effect="invert",
                        palette={"X": "gold"},
                    )
                ],
            },
            "A diamond weave cushion, 8x8 repeat, dusk colourway and amb_diamond_grid motif",
        )
    )
    ambiguous_defs.append(
        (
            "creative-ambiguous-missing-variant-satin",
            {
                "schema_version": SCHEMA_VERSION,
                "status": "ok",
                "structure": "satin",
                "application": _application("cushion cover", "bedroom", "elegant"),
                "colourways": [
                    _colourway(
                        "calm",
                        warp=("blue",),
                        weft=("cream",),
                    )
                ],
                "motifs": [
                    _procedural_motif(
                        "amb_satin_border",
                        "border",
                        width=4,
                        height=4,
                        effect="invert",
                        margin=1,
                        palette={"on": "gold", "off": "navy"},
                    )
                ],
                "construction": _construction(finish="hemmed"),
            },
            "A satin weave cushion cover with calm blue warp, cream weft and hemmed finish",
        )
    )
    ambiguous_defs.append(
        (
            "creative-ambiguous-missing-variant-herringbone",
            {
                "schema_version": SCHEMA_VERSION,
                "status": "ok",
                "structure": "herringbone",
                "repeat": {"warp": 8, "weft": 4},
                "application": _application("placemat", "dining", "rustic"),
                "colourways": [
                    _colourway(
                        "mono",
                        warp=("black", "white"),
                        weft=("grey",),
                    )
                ],
                "motifs": [
                    _procedural_motif(
                        "amb_herring_checker",
                        "checker",
                        width=4,
                        height=4,
                        effect="weft_over",
                        cell=2,
                        palette={"on": "red", "off": "white"},
                    )
                ],
            },
            "A herringbone weave placemat, 8x4 repeat, mono colourway and checker motif",
        )
    )
    for intent, raw, base in ambiguous_defs:
        prompts = _creative_prompt_set(base, _creative_details(raw))
        cases.append(
            _creative_case(
                "creative_ambiguous",
                intent,
                raw,
                template_family="creative-ambiguous-v1",
                prompts=prompts,
            )
        )

    # Creative conflict cases retain creative intent alongside clarification.
    conflict_defs: list[tuple[str, dict[str, object], str]] = (
        (
            "creative-conflict-twill-counts",
            _creative_ok(
                structure="twill",
                variant="2/2",
                repeat=(4, 4),
                parameters={"warp_over": 3, "weft_over": 1},
                application=_application("scarf", "winter wear", "minimal"),
                physical_dimensions=_physical(22, 150),
                colourways=[
                    _colourway(
                        "harbour",
                        warp=("navy", "white"),
                        weft=("cream",),
                    )
                ],
                motifs=[
                    _procedural_motif(
                        "conflict_stripes",
                        "stripes",
                        width=4,
                        height=4,
                        effect="invert",
                        direction="vertical",
                        cell=1,
                        period=2,
                        palette={"on": "blue", "off": "white"},
                    )
                ],
            ),
            "A 2/2 twill scarf with 3 warp-over, 1 weft-over, harbour colourway and stripes",
        ),
        (
            "creative-conflict-satin-move",
            _creative_ok(
                structure="satin",
                variant="5-end",
                repeat=(5, 5),
                parameters={"move": 4},
                colourways=[
                    _colourway(
                        "sunset",
                        warp=("red", "gold"),
                        weft=("#112233",),
                    )
                ],
                motifs=[
                    _procedural_motif(
                        "conflict_border",
                        "border",
                        width=4,
                        height=4,
                        effect="invert",
                        margin=1,
                        palette={"on": "gold", "off": "navy"},
                    )
                ],
            ),
            "A 5-end satin with move 4, sunset colourway and a border motif",
        ),
        (
            "creative-conflict-dimensions",
            _creative_ok(
                repeat=(2, 2),
                dimensions=(3, 3),
                application=_application("coaster", "dining", "rustic"),
                colourways=[
                    _colourway(
                        "mono",
                        warp=("black", "white"),
                        weft=("grey",),
                    )
                ],
                motifs=[
                    _procedural_motif(
                        "conflict_checker",
                        "checker",
                        width=4,
                        height=4,
                        effect="keep",
                        cell=2,
                        palette={"on": "navy", "off": "cream"},
                    )
                ],
                panels=[
                    _panel(
                        "patch",
                        (0, 0, 2, 2),
                        motif="conflict_checker",
                        colourway="mono",
                        tile=True,
                        label="Patch",
                    )
                ],
            ),
            "A plain weave with a 2x2 repeat and 3x3 dimensions, mono colourway and checker panel",
        ),
        (
            "creative-conflict-structure-mentions",
            {
                "schema_version": SCHEMA_VERSION,
                "status": "clarify",
                "clarifications": [
                    {
                        "question": "More than one structure was mentioned. Which one should be used?",
                        "field": "structure",
                        "reason": "Conflicting structure mentions.",
                        "candidates": ["plain", "twill"],
                    }
                ],
                "application": _application("scarf", "winter wear", "minimal"),
                "colourways": [
                    _colourway(
                        "harbour",
                        warp=("navy", "white"),
                        weft=("cream",),
                    )
                ],
                "motifs": [
                    _grid_motif(
                        "conflict_grid",
                        width=4,
                        height=4,
                        rows=("X.X.", "X.X.", "X.X.", "X.X."),
                        effect="invert",
                        palette={"X": "gold"},
                    )
                ],
            },
            "A plain or twill scarf with harbour colourway and the conflict_grid motif",
        ),
    )
    for intent, raw, base in conflict_defs:
        prompts = _creative_prompt_set(base, _creative_details(raw))
        cases.append(
            _creative_case(
                "creative_conflict",
                intent,
                raw,
                template_family="creative-conflict-v1",
                prompts=prompts,
            )
        )

    # Creative unsupported cases preserve explicit creative fields.
    unsupported_defs: list[tuple[str, dict[str, object], str]] = (
        (
            "creative-unsupported-jacquard",
            _creative_ok(
                structure="jacquard",
                repeat=(4, 4),
                dimensions=(8, 8),
                application=_application("tapestry", "wall art", "ornate"),
                physical_dimensions=_physical(80, 120),
                colourways=[
                    _colourway(
                        "harbour",
                        warp=("navy", "white"),
                        weft=("cream",),
                    )
                ],
                motifs=[
                    _grid_motif(
                        "unsupported_grid",
                        width=4,
                        height=4,
                        rows=("X.X.", ".X.X", "X.X.", ".X.X"),
                        effect="invert",
                        palette={"X": "gold"},
                    )
                ],
                panels=[
                    _panel(
                        "portrait",
                        (0, 0, 8, 8),
                        motif="unsupported_grid",
                        colourway="harbour",
                        tile=True,
                        label="Portrait field",
                    )
                ],
            ),
            "A jacquard tapestry 80 by 120 cm with harbour colourway and portrait field panel",
        ),
        (
            "creative-unsupported-waffle",
            _creative_ok(
                structure="waffle",
                repeat=(4, 4),
                application=_application("towel", "bath", "spa"),
                colourways=[
                    _colourway(
                        "foam",
                        warp=("white", "blue"),
                        weft=("white",),
                    )
                ],
                motifs=[
                    _procedural_motif(
                        "unsupported_waffle_border",
                        "border",
                        width=4,
                        height=4,
                        effect="invert",
                        margin=1,
                        palette={"on": "gold", "off": "navy"},
                    )
                ],
            ),
            "A waffle weave towel in foam white and blue with a border motif",
        ),
        (
            "creative-unsupported-twill-variant",
            _creative_ok(
                structure="twill",
                variant="4/4",
                repeat=(4, 4),
                application=_application("scarf", "winter wear", "minimal"),
                motifs=[
                    _procedural_motif(
                        "unsupported_stripes",
                        "stripes",
                        width=4,
                        height=4,
                        effect="warp_over",
                        direction="vertical",
                        cell=1,
                        period=2,
                        palette={"on": "navy", "off": "white"},
                    )
                ],
            ),
            "A 4/4 twill scarf with vertical navy and white stripes",
        ),
        (
            "creative-unsupported-twill-step",
            _creative_ok(
                structure="twill",
                variant="2/2",
                repeat=(4, 4),
                parameters={"step": 2},
                application=_application("runner", "dining", "geometric"),
                motifs=[
                    _procedural_motif(
                        "unsupported_checker",
                        "checker",
                        width=4,
                        height=4,
                        effect="weft_over",
                        cell=2,
                        palette={"on": "red", "off": "white"},
                    )
                ],
            ),
            "A 2/2 twill runner with step 2 and a red and white checker motif",
        ),
        (
            "creative-unsupported-double-cloth",
            _creative_ok(
                structure="double cloth",
                repeat=(4, 4),
                application=_application("blanket", "bedroom", "cosy"),
                colourways=[
                    _colourway(
                        "night",
                        warp=("navy", "purple"),
                        weft=("gold",),
                    )
                ],
                motifs=[
                    _procedural_motif(
                        "unsupported_double_checker",
                        "checker",
                        width=4,
                        height=4,
                        effect="invert",
                        cell=1,
                        palette={"on": "gold", "off": "navy"},
                    )
                ],
            ),
            "A double cloth blanket with night colourway and a gold navy checker motif",
        ),
    )
    for intent, raw, base in unsupported_defs:
        prompts = _creative_prompt_set(base, _creative_details(raw))
        cases.append(
            _creative_case(
                "creative_unsupported",
                intent,
                raw,
                template_family="creative-unsupported-v1",
                prompts=prompts,
            )
        )

    return cases


def build_negative_cases() -> list[Case]:
    cases: list[Case] = []

    def add(
        category: str,
        intent: str,
        raw: dict[str, object],
        prompts: tuple[str, ...],
        template_family: str,
    ) -> None:
        cases.append(
            Case(
                category=category,
                intent=intent,
                raw_candidate=raw,
                prompts=prompts,
                template_family=template_family,
            )
        )

    # Ambiguous / missing structure (all normalize to the same generic clarify spec).
    add(
        "ambiguous",
        "ambiguous-missing-structure-1",
        {"schema_version": SCHEMA_VERSION, "status": "clarify"},
        (
            "Make me something nice.",
            "A blue and white scarf.",
            "Something soft for a winter coat.",
            "Design a fabric with diagonal lines.",
            "I want a beautiful woven cloth.",
            "Can you suggest a pattern for a towel?",
            "I would like a nice piece of fabric.",
            "Weave something elegant.",
        ),
        "ambiguous-v1",
    )
    add(
        "ambiguous",
        "ambiguous-missing-structure-2",
        {"schema_version": SCHEMA_VERSION, "status": "clarify"},
        (
            "A light cotton fabric for summer.",
            "Something with vertical stripes in blue.",
            "A scarf with a neat pattern.",
            "I need a fabric for napkins.",
            "Make a colourful table runner.",
            "A sturdy cloth for placemats.",
            "Design a soft blanket.",
            "An airy fabric for curtains.",
        ),
        "ambiguous-v2",
    )
    # Missing required variant for twill / derived / satin.
    for family, prompts in (
        (
            "twill",
            (
                "A twill weave.",
                "Design a twill fabric.",
                "Twill fabric.",
                "Can you weave a twill?",
                "A plain old twill weave.",
                "Twill weave, please.",
                "Create a twill design.",
                "I want a twill weave.",
            ),
        ),
        (
            "diamond",
            (
                "A diamond weave.",
                "Design a diamond fabric.",
                "Diamond weave.",
                "Can you weave a diamond pattern?",
                "A diamond twill fabric.",
                "Diamond fabric.",
                "Create a diamond weave.",
                "I want a diamond weave.",
            ),
        ),
        (
            "herringbone",
            (
                "A herringbone weave.",
                "Design a herringbone fabric.",
                "Herringbone.",
                "Can you weave a herringbone?",
                "A herringbone fabric.",
                "Herringbone fabric.",
                "Create a herringbone weave.",
                "I want a herringbone pattern.",
            ),
        ),
        (
            "satin",
            (
                "A satin weave.",
                "Design a satin fabric.",
                "Satin weave.",
                "Can you weave a satin?",
                "I want a satin cloth.",
                "Create a satin design.",
                "A smooth satin weave.",
                "Satin fabric.",
            ),
        ),
    ):
        raw: dict[str, object] = {
            "schema_version": SCHEMA_VERSION,
            "status": "ok",
            "structure": family,
        }
        add("ambiguous", f"ambiguous-missing-variant-{family}", raw, prompts, f"ambiguous-{family}")

    # Conflicts -> clarify.
    add(
        "conflict",
        "conflict-twill-counts",
        _candidate_ok(
            structure="twill",
            variant="2/2",
            repeat={"warp": 4, "weft": 4},
            parameters={"warp_over": 3, "weft_over": 1},
        ),
        (
            "A 2/2 twill with 3 warp-over and 1 weft-over, 4 by 4.",
            "Twill 2/2, 4x4, but use 3 warp floats and 1 weft float.",
            "Design a 2/2 twill, 4x4 repeat, warp over 3, weft over 1.",
            "A 2/2 twill ratio with warp_over 3 and weft_over 1, repeat 4x4.",
        ),
        "conflict-v1",
    )
    add(
        "conflict",
        "conflict-satin-move",
        _candidate_ok(
            structure="satin",
            variant="5-end",
            parameters={"move": 4},
        ),
        (
            "A 5-end satin with move 4.",
            "Design a 5-end satin, move of 4.",
            "5-end satin, move 4.",
            "Can you weave a 5-end satin using move 4?",
        ),
        "conflict-v1",
    )
    add(
        "conflict",
        "conflict-dimensions",
        _candidate_ok(
            structure="plain",
            repeat={"warp": 2, "weft": 2},
            dimensions={"warp": 3, "weft": 3},
        ),
        (
            "A plain weave with a 2x2 repeat and 3x3 fabric dimensions.",
            "Plain weave, repeat 2 by 2, dimensions 3 by 3.",
            "Design a plain weave, 2x2 repeat, 3x3 cloth region.",
            "Plain weave with dimensions 3x3 on a 2x2 repeat.",
        ),
        "conflict-v2",
    )

    # Unsupported structures.
    unsupported_structures = {
        "waffle": (
            "Waffle weave towel.",
            "A waffle weave cloth.",
            "Design a waffle weave.",
            "Can you weave waffle fabric?",
            "Waffle weave, 4x4.",
        ),
        "jacquard": (
            "Jacquard portrait of my dog.",
            "A jacquard design.",
            "Design a jacquard fabric.",
            "Jacquard weave, 64x64.",
        ),
        "double cloth": (
            "Double cloth, 8 by 8.",
            "A double cloth fabric.",
            "Design a double cloth.",
            "Double cloth weave.",
        ),
        "broken twill": (
            "Broken twill, 4 by 4.",
            "A broken twill fabric.",
            "Design a broken twill.",
            "Broken twill weave.",
        ),
        "rib": (
            "Rib weave.",
            "A rib fabric.",
            "Design a rib weave.",
            "Rib weave cloth, 4x4.",
        ),
        "corduroy": (
            "Corduroy fabric.",
            "Design a corduroy weave.",
            "A corduroy cloth.",
            "Corduroy, 8x8.",
        ),
        "velvet": (
            "Velvet weave.",
            "A velvet fabric.",
            "Design a velvet cloth.",
            "Velvet pile fabric.",
        ),
        "leno": (
            "Leno weave.",
            "A leno fabric.",
            "Design a leno weave.",
            "Leno gauze fabric.",
        ),
        "crepe": (
            "Crepe weave.",
            "A crepe fabric.",
            "Design a crepe weave.",
            "Crepe cloth.",
        ),
        "pile": (
            "Pile weave.",
            "A pile fabric.",
            "Design a pile weave.",
            "Pile cloth.",
        ),
        "honeycomb": (
            "Honeycomb weave.",
            "A honeycomb fabric.",
            "Design a honeycomb weave.",
            "Honeycomb cloth.",
        ),
        "lace": (
            "Lace weave.",
            "A lace fabric.",
            "Design a lace weave.",
            "Lace cloth.",
        ),
    }
    for term, prompts in unsupported_structures.items():
        extra_prompts = (
            *tuple(prompts),
            f"{term.capitalize()} weave, please.",
            f"I want a {term} weave.",
        )
        add(
            "unsupported",
            f"unsupported-structure-{term}",
            _candidate_ok(structure=term),
            extra_prompts,
            "unsupported-structure-v1",
        )

    # Unsupported variants and parameters.
    add(
        "unsupported",
        "unsupported-twill-44",
        _candidate_ok(structure="twill", variant="4/4", repeat={"warp": 4, "weft": 4}),
        (
            "A 4/4 twill, 4 by 4.",
            "Design a 4/4 twill weave.",
            "4/4 twill fabric.",
            "Can you weave a four-up four-down twill?",
        ),
        "unsupported-variant-v1",
    )
    add(
        "unsupported",
        "unsupported-twill-124",
        _candidate_ok(structure="twill", variant="12/4"),
        (
            "A 12/4 twill.",
            "Design a 12/4 twill fabric.",
            "12/4 twill weave.",
            "Can you weave a 12/4 twill?",
        ),
        "unsupported-variant-v1",
    )
    add(
        "unsupported",
        "unsupported-basket-33",
        _candidate_ok(structure="basket", variant="3/3", repeat={"warp": 6, "weft": 6}),
        (
            "A 3/3 basket weave, 6 by 6.",
            "Design a 3/3 basket weave.",
            "Basket weave with 3/3 blocks.",
            "Can you weave a 3/3 basket fabric?",
            "3/3 basket weave.",
            "3/3 basket weave, please.",
            "Basket 3/3 weave.",
            "A 3/3 basket.",
        ),
        "unsupported-variant-v2",
    )
    add(
        "unsupported",
        "unsupported-satin-12",
        _candidate_ok(structure="satin", variant="12-end"),
        (
            "A 12-end satin.",
            "Design a 12-end satin weave.",
            "12-end satin fabric.",
            "Can you weave a twelve-end satin?",
        ),
        "unsupported-variant-v3",
    )
    add(
        "unsupported",
        "unsupported-twill-step-2",
        _candidate_ok(
            structure="twill",
            variant="2/2",
            repeat={"warp": 4, "weft": 4},
            parameters={"step": 2},
        ),
        (
            "A 2/2 twill with step 2, repeat 4x4.",
            "Design a 2/2 twill, 4 by 4, using step 2.",
            "2/2 twill, step of 2.",
            "Can you weave a 2/2 twill with a step of 2?",
        ),
        "unsupported-param-v1",
    )
    add(
        "unsupported",
        "unsupported-repeat-too-large",
        {
            "schema_version": SCHEMA_VERSION,
            "status": "unsupported",
            "unsupported": [
                {
                    "item": "repeat 300x300",
                    "reason": "repeat exceeds the R1 256x256 maximum",
                    "supported": ["<= 256x256"],
                }
            ],
        },
        (
            "A plain weave with a 300x300 repeat.",
            "Design a plain weave, repeat 300 by 300.",
            "Plain weave, 300 x 300 repeat.",
            "Create a plain weave with a 300-by-300 repeat.",
        ),
        "unsupported-param-v2",
    )
    # Conflicting structure mentions -> clarify.
    add(
        "conflict",
        "conflict-structure-mentions",
        {
            "schema_version": SCHEMA_VERSION,
            "status": "clarify",
            "clarifications": [
                {
                    "question": "More than one structure was mentioned. Which one should be used?",
                    "field": "structure",
                    "reason": "Conflicting structure mentions.",
                    "candidates": ["plain", "twill"],
                }
            ],
        },
        (
            "Make a plain or twill weave.",
            "A plain weave with a twill border.",
            "Plain and twill combined, 4x4.",
            "Could be plain, could be twill, 4 by 4.",
        ),
        "conflict-structure-v1",
    )

    # Additional balanced negative / ambiguous / conflict cases.
    ambiguous_prompt_groups = {
        "missing-structure-a": (
            "I need a scarf.",
            "A blue fabric for a shirt.",
            "Make a cozy blanket.",
            "Something light for summer.",
            "I want a woven towel.",
            "Design a tablecloth.",
        ),
        "missing-structure-b": (
            "A sturdy fabric for a bag.",
            "Some cloth for upholstery.",
            "A delicate fabric for a dress.",
            "Make a soft baby blanket.",
            "Weave a kitchen towel.",
            "I need fabric for curtains.",
        ),
        "missing-structure-c": (
            "A warm winter fabric.",
            "A breathable summer cloth.",
            "Something with stripes.",
            "A fabric with a subtle pattern.",
            "Make me a nice textile.",
            "A colourful woven piece.",
        ),
        "missing-structure-d": (
            "A fabric for a jacket.",
            "Cloth for a skirt.",
            "A towel with a border.",
            "A scarf with stripes.",
            "Some fabric for napkins.",
            "A runner for the table.",
        ),
        "missing-structure-e": (
            "A cream scarf.",
            "A blue scarf.",
            "A red scarf.",
            "A wool scarf.",
            "A cotton scarf.",
            "A knitted-looking scarf.",
            "A soft scarf for winter.",
            "A light scarf for spring.",
        ),
        "missing-structure-f": (
            "A fabric for a dress.",
            "A cloth for a shirt.",
            "A piece of cloth for a coat.",
            "A towel.",
            "A blanket.",
            "A table runner.",
            "A cushion cover.",
            "Some napkins.",
        ),
    }
    for intent, prompts in ambiguous_prompt_groups.items():
        add(
            "ambiguous",
            f"ambiguous-{intent}",
            {"schema_version": SCHEMA_VERSION, "status": "clarify"},
            prompts,
            "ambiguous-extra-v1",
        )

    # Missing required variants with stated repeats.
    missing_variant_specs = (
        ("twill", (4, 4), "A twill weave, 4 by 4.", "Twill, 4x4 repeat.", "Design a twill, repeat 4x4.", "Twill weave, 4 by 4."),
        ("twill", (6, 6), "A twill weave, 6 by 6.", "Twill, 6x6 repeat.", "Design a twill, repeat 6x6.", "Twill weave, 6 by 6."),
        ("diamond", (8, 8), "A diamond weave, 8 by 8.", "Diamond, 8x8 repeat.", "Design a diamond, repeat 8x8.", "Diamond weave, 8 by 8."),
        ("herringbone", (8, 4), "A herringbone weave, 8 by 4.", "Herringbone, 8x4 repeat.", "Design a herringbone, repeat 8x4.", "Herringbone weave, 8 by 4."),
        ("satin", (5, 5), "A satin weave, 5 by 5.", "Satin, 5x5 repeat.", "Design a satin, repeat 5x5.", "Satin weave, 5 by 5."),
        ("satin", (8, 8), "A satin weave, 8 by 8.", "Satin, 8x8 repeat.", "Design a satin, repeat 8x8.", "Satin weave, 8 by 8."),
    )
    for index, (family, repeat, *prompts) in enumerate(missing_variant_specs):
        add(
            "ambiguous",
            f"ambiguous-variant-{family}-{index}",
            _candidate_ok(
                structure=family,
                repeat={"warp": repeat[0], "weft": repeat[1]},
            ),
            tuple(prompts),
            "ambiguous-variant-extra-v1",
        )

    # Conflicts: twill float-count conflicts, satin moves, dimension mismatches.
    conflict_twill = [
        ("2/2", 2, 2, 1, 1, "2/2"),
        ("3/1", 3, 1, 2, 1, "3/1"),
        ("2/1", 2, 1, 3, 1, "2/1"),
    ]
    for index, (variant, _wo, _fo, bad_wo, bad_fo, label) in enumerate(conflict_twill):
        add(
            "conflict",
            f"conflict-twill-counts-{index}",
            _candidate_ok(
                structure="twill",
                variant=variant,
                repeat={"warp": 4 if variant != "2/1" else 3, "weft": 4 if variant != "2/1" else 3},
                parameters={"warp_over": bad_wo, "weft_over": bad_fo},
            ),
            (
                f"A {label} twill with {bad_wo} warp-over and {bad_fo} weft-over.",
                f"{label} twill, warp_over {bad_wo}, weft_over {bad_fo}.",
                f"Design a {label} twill using {bad_wo} warp-over and {bad_fo} weft-over.",
                f"Can you weave a {label} twill with warp_over {bad_wo} and weft_over {bad_fo}?",
                f"{label} twill, 4x4, but warp over {bad_wo} and weft over {bad_fo}.",
                f"A {label} twill, {bad_wo} warp floats and {bad_fo} weft floats.",
            ),
            "conflict-twill-extra-v1",
        )
    conflict_satin = (("5-end", 3), ("8-end", 2), ("8-end", 4))
    for index, (variant, move) in enumerate(conflict_satin):
        add(
            "conflict",
            f"conflict-satin-move-{index}",
            _candidate_ok(
                structure="satin",
                variant=variant,
                parameters={"move": move},
            ),
            (
                f"A {variant} satin with move {move}.",
                f"{variant} satin, move {move}.",
                f"Design a {variant} satin using move {move}.",
                f"Can you weave a {variant} satin with a move of {move}?",
            ),
            "conflict-satin-extra-v1",
        )
    conflict_dims = (
        ("plain", (2, 2), (3, 3), {}),
        ("plain", (4, 4), (6, 6), {}),
        ("basket", (4, 4), (6, 6), {}),
        ("twill", (4, 4), (6, 6), {"variant": "2/2"}),
    )
    for index, (family, repeat, dims, extra) in enumerate(conflict_dims):
        raw = _candidate_ok(
            structure=family,
            repeat={"warp": repeat[0], "weft": repeat[1]},
            dimensions={"warp": dims[0], "weft": dims[1]},
            **extra,
        )
        add(
            "conflict",
            f"conflict-dimensions-{index}",
            raw,
            (
                f"A {family} weave with a {repeat[0]}x{repeat[1]} repeat and {dims[0]}x{dims[1]} dimensions.",
                f"{family.capitalize()} weave, repeat {repeat[0]} by {repeat[1]}, dimensions {dims[0]} by {dims[1]}.",
                f"Design a {family} weave, {repeat[0]}x{repeat[1]} repeat, {dims[0]}x{dims[1]} cloth region.",
                f"{family.capitalize()} weave with {dims[0]} by {dims[1]} dimensions on a {repeat[0]}x{repeat[1]} repeat.",
            ),
            "conflict-dimensions-extra-v1",
        )
    conflict_pairs = (
        ("plain", "satin", ("plain", "satin")),
        ("twill", "diamond", ("diamond", "twill")),
        ("basket", "herringbone", ("basket", "herringbone")),
        ("satin", "diamond", ("diamond", "satin")),
        ("plain", "herringbone", ("herringbone", "plain")),
        ("plain", "basket", ("basket", "plain")),
        ("twill", "satin", ("satin", "twill")),
    )
    for _index, (left, right, candidates) in enumerate(conflict_pairs):
        add(
            "conflict",
            f"conflict-structure-{left}-{right}",
            {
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
            },
            (
                f"A {left} or {right} weave.",
                f"Could be {left} or {right}.",
                f"Design a {left} and {right} fabric.",
                f"Combine {left} with {right}.",
                f"Maybe {left} or {right}?",
                f"I'm not sure which weave; maybe {left} or {right}?",
            ),
            "conflict-structure-extra-v1",
        )

    # Unsupported structures (more terms), variants and parameters.
    extra_unsupported_terms = (
        "damask", "pique", "birdseye", "oxford weave", "gauze", "tapestry",
        "overshot", "crackle", "swivel", "beiderwand", "monks cloth", "bark weave",
        "doup weave", "whipcord", "alpaca weave", "linen damask", "shadow weave",
        "mock leno", "bedford cord", "seersucker", "huckaback", "terry",
        "canvas weave",
    )
    for term in extra_unsupported_terms:
        add(
            "unsupported",
            f"unsupported-structure-extra-{term}",
            _candidate_ok(structure=term),
            (
                f"{term.capitalize()} weave.",
                f"{term.capitalize()} weave, please.",
                f"Design a {term} fabric.",
                f"A {term} cloth.",
                f"Can you weave {term}?",
                f"I want a {term}.",
            ),
            "unsupported-extra-v1",
        )
    extra_unsupported_variants = (
        ("twill", "5/1"),
        ("twill", "1/3"),
        ("twill", "4/2"),
        ("twill", "8/4"),
        ("basket", "4/4"),
        ("basket", "3/1"),
        ("satin", "6-end"),
        ("satin", "10-end"),
        ("diamond", "4/4"),
        ("herringbone", "4/4"),
        ("twill", "16/4"),
    )
    for index, (family, variant) in enumerate(extra_unsupported_variants):
        add(
            "unsupported",
            f"unsupported-variant-extra-{index}",
            _candidate_ok(structure=family, variant=variant),
            (
                f"A {variant} {family}.",
                f"Design a {variant} {family} weave.",
                f"{variant} {family} fabric.",
                f"Can you weave a {variant} {family}?",
                f"{variant} {family} weave.",
                f"{variant} {family} weave, please.",
            ),
            "unsupported-variant-extra-v1",
        )
    for step in (3, 4):
        add(
            "unsupported",
            f"unsupported-twill-step-{step}",
            _candidate_ok(
                structure="twill",
                variant="2/2",
                repeat={"warp": 4, "weft": 4},
                parameters={"step": step},
            ),
            (
                f"A 2/2 twill with step {step}.",
                f"Design a 2/2 twill, 4 by 4, using step {step}.",
                f"2/2 twill, step of {step}.",
                f"Can you weave a 2/2 twill with a step of {step}?",
            ),
            "unsupported-param-extra-v1",
        )
    return cases


def _group_for(spec: DesignSpec, category: str, negative: bool, intent: str) -> str:
    if negative:
        core: object = {
            "category": category,
            "intent": intent,
            "semantics": semantic_projection(spec),
        }
    else:
        core = {"category": category, "semantics": semantic_projection(spec)}
    return "grp_" + _sha(core)[:20]


def _split_for_group(group_id: str, category: str, seed: int) -> str:
    if category in HOLDOUT_CATEGORIES:
        return "validation"
    bucket = int(_sha({"seed": seed, "group": group_id, "category": category})[:8], 16) % 100
    return "validation" if bucket < 15 else "train"


def _validate_expected(spec: DesignSpec) -> None:
    if not spec.verify():
        raise RuntimeError("expected DesignSpec failed verify")
    if spec.status == DesignSpecStatus.OK:
        source = emit_dsl(spec)
        compiled = compile_source(source)
        if not compiled.ok:
            raise RuntimeError(
                f"expected DSL failed compile: {[d.to_dict() for d in compiled.report.diagnostics]}"
            )
    if not candidate_roundtrip_matches(spec):
        raise RuntimeError("model target roundtrip does not match expected semantics")


def select_training_stream(records: list[dict[str, object]]) -> list[dict[str, object]]:
    """Deterministic balanced compact training stream under the local budget."""
    quotas = {
        "plain": 100,
        "basket": 80,
        "twill": 220,
        "satin": 180,
        "diamond": 90,
        "herringbone": 100,
        "ambiguous": 70,
        "conflict": 70,
        "unsupported": 150,
        "creative_application": 48,
        "creative_physical": 32,
        "creative_colourway": 40,
        "creative_construction": 24,
        "creative_motif_grid": 40,
        "creative_motif_stripes": 40,
        "creative_motif_checker": 40,
        "creative_motif_diamond": 40,
        "creative_motif_border": 40,
        "creative_panel": 64,
        "creative_limitations": 16,
        "creative_update": 48,
        "creative_ambiguous": 32,
        "creative_conflict": 24,
        "creative_unsupported": 40,
    }
    train_rows = [r for r in records if r["split"] == "train"]
    by_category: dict[str, list[dict[str, object]]] = defaultdict(list)
    for row in train_rows:
        by_category[str(row["category"])].append(row)
    selected: list[dict[str, object]] = []
    for category, quota in quotas.items():
        rows = sorted(
            by_category.get(category, []),
            key=lambda row: str(row["record_id"]),
        )
        if not rows:
            continue
        by_index: dict[int, list[dict[str, object]]] = defaultdict(list)
        for row in rows:
            by_index[int(row.get("template_index", 0))].append(row)
        rng = random.Random(int(_sha({"quota_category": category})[:8], 16))
        for items in by_index.values():
            rng.shuffle(items)
        indices = sorted(by_index)
        rng.shuffle(indices)
        chosen: list[dict[str, object]] = []
        round_no = 0
        while len(chosen) < quota:
            added = False
            for index in indices:
                if len(chosen) >= quota:
                    break
                if round_no < len(by_index[index]):
                    chosen.append(by_index[index][round_no])
                    added = True
            if not added:
                break
            round_no += 1
        selected.extend(chosen)
    selected.sort(key=lambda row: str(row["record_id"]))
    return selected


def generate(seed: int = DEFAULT_SEED) -> tuple[list[dict[str, object]], dict[str, object]]:
    cases = (
        build_positive_cases()
        + build_creative_cases()
        + build_negative_cases()
    )
    grouped: dict[tuple[str, str], list[tuple[Case, DesignSpec, str]]] = defaultdict(list)
    errors: list[str] = []
    for case in cases:
        try:
            spec = normalize_design_spec(case.raw_candidate)
        except DesignSpecError as error:
            errors.append(f"{case.intent}: {error}")
            continue
        try:
            _validate_expected(spec)
        except Exception as error:
            errors.append(f"{case.intent}: {error}")
            continue
        group_id = _group_for(
            spec,
            case.category,
            negative=case.category in NEGATIVE_CATEGORIES,
            intent=case.intent,
        )
        grouped[(case.category, group_id)].append((case, spec, group_id))
    if errors:
        raise SystemExit("invalid generated cases:\n" + "\n".join(sorted(errors)[:20]))

    records: list[dict[str, object]] = []
    prompt_seen: set[str] = set()
    groups_meta: list[dict[str, object]] = []
    for (category, group_id), entries in sorted(grouped.items()):
        # Merge all prompts from cases sharing the same group.
        split = _split_for_group(group_id, category, seed)
        prompts: list[tuple[str, Case, int]] = []
        for case, _spec, _gid in entries:
            for template_index, prompt in enumerate(case.prompts):
                prompts.append((prompt, case, template_index))
        # Deduplicate prompts within the group.
        seen_local: set[str] = set()
        for prompt, case, template_index in prompts:
            if prompt in seen_local or prompt in prompt_seen:
                continue
            seen_local.add(prompt)
            prompt_seen.add(prompt)
            spec = entries[0][1]
            intent = case.intent
            template_family = case.template_family
            target_dsl = emit_dsl(spec) if spec.status == DesignSpecStatus.OK else None
            record_id = f"syn_{len(records) + 1:05d}"
            record = {
                "record_id": record_id,
                "schema_version": SCHEMA_VERSION,
                "dataset_version": DATASET_VERSION,
                "prompt": prompt,
                "expected_design_spec": spec.to_document(),
                "model_target": model_target_from_spec(spec),
                "target_dsl": target_dsl,
                "grammar_version": GRAMMAR_VERSION,
                "vocabulary_version": VOCABULARY_VERSION,
                "source": "synthetic",
                "provenance": {
                    "generator": "ml/data_generation/generate_dataset.py",
                    "generator_version": GENERATOR_VERSION,
                    "seed": seed,
                    "prompt_template_version": MODEL_PROMPT_TEMPLATE_VERSION,
                    "synthetic": True,
                    "human_authored": False,
                    "human_reviewed": False,
                },
                "split": split,
                "group_id": group_id,
                "category": category,
                "intent": intent,
                "template_family": template_family,
                "template_index": template_index,
                "prompt_hash": _sha({"prompt": prompt}),
            }
            for meta_key, meta_value in case.metadata.items():
                record[meta_key] = meta_value
            records.append(record)
        groups_meta.append(
            {
                "group_id": group_id,
                "category": category,
                "split": split,
                "prompts": len(seen_local),
            }
        )

    # Deterministic shuffle so record order does not leak grouping/template order.
    rng = random.Random(seed)
    rng.shuffle(records)
    for index, record in enumerate(records, 1):
        record["record_id"] = f"syn_{index:05d}"

    split_records: dict[str, list[dict[str, object]]] = {"train": [], "validation": []}
    for record in records:
        split_records[str(record["split"])].append(record)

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
    stream_records = select_training_stream(records)
    stream_hash = _sha(
        {"records": [{"record_id": r["record_id"], "prompt_hash": r["prompt_hash"]} for r in stream_records]}
    )
    split_groups = {
        name: sorted({str(row["group_id"]) for row in rows})
        for name, rows in split_records.items()
    }
    leakage = sorted(set(split_groups["train"]) & set(split_groups["validation"]))

    creative_field_counts: Counter[str] = Counter()
    motif_kind_counts: Counter[str] = Counter()
    motif_effect_counts: Counter[str] = Counter()
    for record in records:
        expected_doc = record["expected_design_spec"]
        if isinstance(expected_doc, dict):
            for field_name in CREATIVE_FIELDS:
                if field_name in expected_doc:
                    creative_field_counts[field_name] += 1
            for motif in expected_doc.get("motifs", []) or []:
                if isinstance(motif, dict):
                    motif_kind_counts[str(motif.get("kind"))] += 1
                    motif_effect_counts[str(motif.get("effect"))] += 1
    coverage = {
        "by_split": {name: len(rows) for name, rows in split_records.items()},
        "by_category": dict(sorted(Counter(str(r["category"]) for r in records).items())),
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
                    f"{r['expected_design_spec'].get('variant') or 'none'}"
                    for r in records
                ).items()
            )
        ),
        "by_split_category": {
            name: dict(sorted(Counter(str(r["category"]) for r in rows).items()))
            for name, rows in split_records.items()
        },
        "creative_fields": dict(sorted(creative_field_counts.items())),
        "motif_kinds": dict(sorted(motif_kind_counts.items())),
        "motif_effects": dict(sorted(motif_effect_counts.items())),
        "update_records": sum(1 for r in records if "update_patch" in r),
        "groups": {
            "total": len({str(r["group_id"]) for r in records}),
            "train": len(split_groups["train"]),
            "validation": len(split_groups["validation"]),
            "leakage": leakage,
        },
    }

    manifest = {
        "manifest_type": "p6_dataset_manifest",
        "manifest_version": "1.0",
        "dataset_version": DATASET_VERSION,
        "schema_version": SCHEMA_VERSION,
        "grammar_version": GRAMMAR_VERSION,
        "vocabulary_version": VOCABULARY_VERSION,
        "generator": "ml/data_generation/generate_dataset.py",
        "generator_version": GENERATOR_VERSION,
        "seed": seed,
        "prompt_template_version": MODEL_PROMPT_TEMPLATE_VERSION,
        "counts": {
            "total": len(records),
            "train": len(split_records["train"]),
            "validation": len(split_records["validation"]),
            "groups_total": coverage["groups"]["total"],
        },
        "split_hashes": split_hashes,
        "dataset_hash": _sha(
            {
                "train": split_hashes["train"],
                "validation": split_hashes["validation"],
                "training_stream": stream_hash,
                "dataset_version": DATASET_VERSION,
            }
        ),
        "training_stream": {
            "records": len(stream_records),
            "hash": stream_hash,
            "balanced_category_quotas": True,
            "note": "Deterministic compact training stream covering every train group under the local compute budget.",
        },
        "coverage": coverage,
        "leakage_check": {
            "shared_groups": leakage,
            "passed": not leakage,
        },
        "provenance_note": (
            "Synthetic records generated from valid structured specifications; not "
            "human-authored or human-reviewed. Human-authored held-out prompts and "
            "human-reviewed seeds must be supplied separately with explicit provenance."
        ),
    }
    return records, manifest


def write_dataset(
    records: list[dict[str, object]],
    manifest: dict[str, object],
    output_dir: Path,
    manifest_path: Path,
) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    by_split: dict[str, list[dict[str, object]]] = {"train": [], "validation": []}
    for record in records:
        by_split[str(record["split"])].append(record)
    file_hashes: dict[str, str] = {}
    for split, rows in by_split.items():
        path = output_dir / f"{split}.jsonl"
        text = "".join(
            json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n" for row in rows
        )
        path.write_text(text, encoding="utf-8", newline="\n")
        file_hashes[f"{split}.jsonl"] = _sha({"text": text})
    all_path = output_dir / "all.jsonl"
    all_text = "".join(
        json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n" for row in records
    )
    all_path.write_text(all_text, encoding="utf-8", newline="\n")
    file_hashes["all.jsonl"] = _sha({"text": all_text})
    stream_records = select_training_stream(records)
    stream_text = "".join(
        json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n"
        for row in stream_records
    )
    stream_path = output_dir / "train-stream.jsonl"
    stream_path.write_text(stream_text, encoding="utf-8", newline="\n")
    file_hashes["train-stream.jsonl"] = _sha({"text": stream_text})
    manifest["file_hashes"] = file_hashes
    manifest["output_files"] = sorted(file_hashes)
    manifest_path.write_text(
        canonical_json(manifest) + "\n", encoding="utf-8", newline="\n"
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    args = parser.parse_args()
    records, manifest = generate(args.seed)
    write_dataset(records, manifest, args.output, args.manifest)
    print(
        json.dumps(
            {
                "counts": manifest["counts"],
                "split_hashes": manifest["split_hashes"],
                "dataset_hash": manifest["dataset_hash"],
                "leakage": manifest["leakage_check"],
                "manifest": str(args.manifest),
                "output": str(args.output),
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
