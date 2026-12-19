"""Deterministic bounded-vocabulary prompt baseline for P6 (T6.2/T6.6).

The baseline is a transparent rule/reference floor, not an authority for
general natural language and not a replacement for model evaluation. It only
handles the documented R1 vocabulary; unsupported requests are returned as
unsupported and missing/conflicting required fields as clarification questions.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any

from weave_domain.registry import COLOUR_PALETTE

from weave_language.design_spec import (
    DESIGN_SPEC_SCHEMA_VERSION,
    SATIN_VARIANTS,
    SUPPORTED_STRUCTURES,
    TWILL_VARIANTS,
    Clarification,
    DesignSpec,
    DesignSpecError,
    DesignSpecStatus,
    UnsupportedItem,
    normalize_design_spec,
)
from weave_language.errors import AdapterError

UNSUPPORTED_TERMS: tuple[str, ...] = (
    "waffle",
    "jacquard",
    "double cloth",
    "broken twill",
    "rib weave",
    "rib",
    "leno",
    "lace",
    "pile",
    "velvet",
    "corduroy",
    "crepe",
    "shadow weave",
)
MATERIALS: tuple[str, ...] = (
    "cotton",
    "linen",
    "silk",
    "wool",
    "hemp",
    "bamboo",
    "viscose",
    "polyester",
)
_REPEAT_RE = re.compile(r"\b(\d+)\s*(?:-?\s*(?:x|by)\s*-?|-)\s*(\d+)\b")
_DIMENSIONS_RE = re.compile(
    r"dimensions?\s*(?:of\s*|[:=]\s*)?(\d+)\s*(?:x|by)\s*(\d+)"
    r"|\b(\d+)\s*(?:x|by)\s*(\d+)\s*(?:region|cloth|fabric|area)\b"
)
_RATIO_RE = re.compile(r"\b(\d+)\s*/\s*(\d+)\b")
_SATIN_END_RE = re.compile(r"\b(\d+)\s*-\s*end\b|\b(\d+)\s+end\b")


def _empty_candidate() -> dict[str, Any]:
    return {
        "schema_version": DESIGN_SPEC_SCHEMA_VERSION,
        "status": "ok",
        "structure": None,
        "variant": None,
        "repeat": None,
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


def _clarification_result(
    question: str, field: str, reason: str, candidates: tuple[str, ...] = ()
) -> DesignSpec:
    return DesignSpec(
        status=DesignSpecStatus.CLARIFY,
        clarifications=(
            Clarification(
                question=question,
                field=field,
                reason=reason,
                candidates=candidates,
            ),
        ),
    )


def _unsupported_result(item: str, reason: str, supported: tuple[str, ...] = ()) -> DesignSpec:
    return DesignSpec(
        status=DesignSpecStatus.UNSUPPORTED,
        unsupported=(
            UnsupportedItem(item=item, reason=reason, supported=supported),
        ),
    )


def extract_candidate(prompt: str) -> dict[str, Any]:
    """Extract a bounded-vocabulary candidate mapping from a prompt."""
    if not isinstance(prompt, str):
        raise AdapterError("prompt must be a string")
    text = prompt.strip().lower()
    candidate = _empty_candidate()
    if not text:
        candidate["status"] = "clarify"
        candidate["clarifications"] = [
            Clarification(
                question="What weave would you like to design?",
                field="structure",
                reason="The request is empty.",
                candidates=SUPPORTED_STRUCTURES,
            ).to_document()
        ]
        return candidate

    for term in UNSUPPORTED_TERMS:
        if re.search(rf"\b{re.escape(term)}\b", text):
            candidate["status"] = "unsupported"
            candidate["unsupported"] = [
                UnsupportedItem(
                    item=term,
                    reason="requested structure/feature is outside the frozen R1 registry",
                    supported=SUPPORTED_STRUCTURES,
                ).to_document()
            ]
            return candidate

    detected: list[str] = []
    if re.search(r"\bplain\b", text):
        detected.append("plain")
    if re.search(r"\bbasket\b", text):
        detected.append("basket")
    if (
        re.search(r"\btwill\b", text)
        or re.search(r"\b\d+\s*/\s*\d+\b", text)
        or "two-up two-down" in text
    ):
        detected.append("twill")
    if re.search(r"\bsatin\b", text) or re.search(r"\bsateen\b", text):
        detected.append("satin")
    if re.search(r"\bdiamond\b", text):
        detected.append("diamond")
    if re.search(r"\bherringbone\b", text):
        detected.append("herringbone")
    # Remove twill inference from ratio when a ratio belongs to another named structure.
    if detected and detected != ["twill"] and "twill" in detected:
        others = [item for item in detected if item != "twill"]
        if others and not re.search(r"\btwill\b", text) and "two-up two-down" not in text:
            detected = others
    unique_structures = sorted(set(detected))
    if len(unique_structures) > 1:
        candidate["status"] = "clarify"
        candidate["clarifications"] = [
            Clarification(
                question=(
                    "More than one structure was mentioned ("
                    + ", ".join(unique_structures)
                    + "). Which one should be used?"
                ),
                field="structure",
                reason="Conflicting structure mentions.",
                candidates=tuple(unique_structures),
            ).to_document()
        ]
        return candidate
    if not unique_structures:
        candidate["status"] = "clarify"
        candidate["clarifications"] = [
            Clarification(
                question="Which structure would you like to weave?",
                field="structure",
                reason="No supported structure was identified.",
                candidates=SUPPORTED_STRUCTURES,
            ).to_document()
        ]
        return candidate
    structure = unique_structures[0]
    candidate["structure"] = structure

    params: dict[str, Any] = {}
    variant: str | None = None

    if structure in ("twill", "diamond", "herringbone"):
        if "two-up two-down" in text:
            variant = "2/2"
        ratio = _RATIO_RE.search(text)
        if ratio is not None:
            value = f"{int(ratio.group(1))}/{int(ratio.group(2))}"
            if value in TWILL_VARIANTS:
                variant = value
            else:
                candidate["status"] = "unsupported"
                candidate["structure"] = None
                candidate["unsupported"] = [
                    UnsupportedItem(
                        item=f"{structure} {value}",
                        reason="variant is outside the frozen R1 structure registry",
                        supported=tuple(TWILL_VARIANTS),
                    ).to_document()
                ]
                return candidate
    elif structure == "basket":
        ratio = _RATIO_RE.search(text)
        if ratio is not None:
            value = f"{int(ratio.group(1))}/{int(ratio.group(2))}"
            if value != "2/2":
                candidate["status"] = "unsupported"
                candidate["structure"] = None
                candidate["unsupported"] = [
                    UnsupportedItem(
                        item=f"basket {value}",
                        reason="R1 fixes basket at 2/2",
                        supported=("2/2",),
                    ).to_document()
                ]
                return candidate
            variant = "2/2"
        else:
            variant = "2/2"
    elif structure == "satin":
        ends_match = _SATIN_END_RE.search(text)
        if ends_match is not None:
            ends = int(ends_match.group(1) or ends_match.group(2))
            candidate_variant = f"{ends}-end"
            if candidate_variant not in SATIN_VARIANTS:
                candidate["status"] = "unsupported"
                candidate["structure"] = None
                candidate["unsupported"] = [
                    UnsupportedItem(
                        item=f"satin {candidate_variant}",
                        reason="satin variant is outside the frozen R1 registry",
                        supported=tuple(SATIN_VARIANTS),
                    ).to_document()
                ]
                return candidate
            variant = candidate_variant
        move_match = re.search(r"move\s*(?:of\s*)?(\d+)", text)
        if move_match is not None:
            params["move"] = int(move_match.group(1))
        if "sateen" in text or "weft satin" in text or "weft-faced" in text:
            params["face"] = "weft"
        elif "warp satin" in text or "warp-faced" in text:
            params["face"] = "warp"
    elif structure in ("plain",):
        variant = None

    if structure == "twill":
        step_match = re.search(r"\bstep\s*(?:of\s*)?(\d+)\b", text)
        if step_match is not None:
            params["step"] = int(step_match.group(1))
        if re.search(r"\bleft(?:[\s-]*(?:handed|leaning|hand))?\b", text) and "left" in text:
            params["direction"] = "left"
        elif "right" in text:
            params["direction"] = "right"
    elif structure in ("diamond", "herringbone"):
        block_match = re.search(r"\bblock\s*(?:width\s*)?(?:of\s*)?(\d+)\b", text)
        if block_match is not None:
            params["block"] = int(block_match.group(1))
    if structure in ("plain", "basket") and "step" in text:
        step_match = re.search(r"\bstep\s*(?:of\s*)?(\d+)\b", text)
        if step_match is not None:
            params["step"] = int(step_match.group(1))

    dimensions_match = _DIMENSIONS_RE.search(text)
    dimensions = None
    if dimensions_match is not None:
        groups = [group for group in dimensions_match.groups() if group is not None]
        if len(groups) == 2:
            dimensions = {"warp": int(groups[0]), "weft": int(groups[1])}
            text_without_dimensions = (
                text[: dimensions_match.start()]
                + " "
                + text[dimensions_match.end() :]
            )
        else:  # pragma: no cover - regex always yields two groups for a match
            text_without_dimensions = text
    else:
        text_without_dimensions = text
    repeat = None
    repeat_match = _REPEAT_RE.search(text_without_dimensions)
    if repeat_match is not None:
        repeat = {
            "warp": int(repeat_match.group(1)),
            "weft": int(repeat_match.group(2)),
        }
        if repeat["warp"] > 256 or repeat["weft"] > 256:
            candidate["status"] = "unsupported"
            candidate["structure"] = None
            candidate["unsupported"] = [
                UnsupportedItem(
                    item=f"repeat {repeat['warp']}x{repeat['weft']}",
                    reason="repeat exceeds the R1 256x256 maximum",
                    supported=("<= 256x256",),
                ).to_document()
            ]
            return candidate

    # Simple yarn extraction (material, palette colours, density).
    yarns: dict[str, Any] = {}
    for system in ("warp", "weft"):
        material_match = re.search(
            rf"\b{system}\b[^.]{{0,35}}?\b({'|'.join(MATERIALS)})\b", text
        )
        material = material_match.group(1) if material_match else None
        if material is None:
            all_materials = [
                word for word in MATERIALS if re.search(rf"\b{word}\b", text)
            ]
            if len(all_materials) == 1:
                material = all_materials[0]
        colour_tokens = [
            colour
            for colour in COLOUR_PALETTE
            if re.search(rf"\b{re.escape(colour)}\b", text)
        ]
        if material is not None or colour_tokens:
            yarn: dict[str, Any] = {"system": system}
            if material is not None:
                yarn["material"] = material
            if colour_tokens:
                segment = re.split(rf"\b{system}\b", text, maxsplit=1)[-1]
                if "," in segment or " and " in segment:
                    system_colours = [
                        colour
                        for colour in COLOUR_PALETTE
                        if re.search(rf"\b{re.escape(colour)}\b", segment)
                    ]
                    if system_colours:
                        yarn["colours"] = system_colours
                if "colours" not in yarn:
                    yarn["colours"] = colour_tokens
            yarns[system] = yarn
    # Density extraction.
    for system, unit_pattern, canonical_unit in (
        ("warp", r"ends\s*(?:per|/)\s*cm|ends_per_cm", "ends_per_cm"),
        ("weft", r"picks\s*(?:per|/)\s*cm|picks_per_cm", "picks_per_cm"),
    ):
        density_match = re.search(rf"(\d+)\s*(?:{unit_pattern})\b", text)
        if density_match is not None:
            yarns.setdefault(system, {"system": system})
            yarns[system]["density"] = {
                "amount": int(density_match.group(1)),
                "unit": canonical_unit,
            }
    if yarns:
        candidate["yarn_systems"] = {
            "warp": yarns.get("warp"),
            "weft": yarns.get("weft"),
        }

    constraints: dict[str, Any] = {}
    for axis in ("warp", "weft"):
        match = re.search(
            rf"max(?:imum)?[\s_]*(?:float[\s_]*)?{axis}\s*(?:float\s*)?(?:limit\s*)?(?:of\s*|[:=]\s*)?(\d+)(?:\s*crossings?)?",
            text,
        )
        if match is not None:
            constraints[f"max_float_{axis}"] = int(match.group(1))
    symmetry_match = re.search(
        r"\bsymmetry\s*(?:of\s*|[:=]\s*)?(none|vertical|horizontal|both|point)\b",
        text,
    )
    if symmetry_match is not None:
        constraints["symmetry"] = symmetry_match.group(1)
    if "require_periodic_repeat" in text or re.search(
        r"\bperiodic repeat\b", text
    ):
        constraints["require_periodic_repeat"] = True
    for key, pattern in (
        ("max_shafts", r"max(?:imum)?[\s_]*shafts?\s*(?:of\s*|[:=]\s*)?(\d+)"),
        ("max_treadles", r"max(?:imum)?[\s_]*treadles?\s*(?:of\s*|[:=]\s*)?(\d+)"),
    ):
        match = re.search(pattern, text)
        if match is not None:
            constraints[key] = int(match.group(1))
    if constraints:
        candidate["constraints"] = constraints

    if variant is not None:
        candidate["variant"] = variant
    if repeat is not None:
        candidate["repeat"] = repeat
    if dimensions is not None:
        candidate["dimensions"] = dimensions
    if params:
        candidate["parameters"] = params
    return candidate


class BaselineAdapter:
    """Deterministic rule adapter implementing the DesignSpecAdapter protocol."""

    info = None  # set below to avoid circular import at module load

    def __init__(self) -> None:
        from weave_language.adapter import AdapterInfo

        self.info = AdapterInfo(
            model_id="weave-baseline",
            model_version="1.0",
            adapter_version="1.0",
            prompt_template_version="baseline-rules-1.0",
            decoding_config={"deterministic": True, "max_new_tokens": 0},
            provider="deterministic",
        )

    def interpret(
        self,
        prompt: str,
        *,
        schema: Mapping[str, object] | None = None,
        context: Mapping[str, object] | None = None,
    ) -> DesignSpec:
        del schema, context
        try:
            candidate = extract_candidate(prompt)
            return normalize_design_spec(candidate)
        except DesignSpecError as error:
            return _clarification_result(
                "Please clarify the requested weave design.",
                "request",
                str(error),
            )

    def __repr__(self) -> str:
        return "BaselineAdapter()"



__all__ = [
    "MATERIALS",
    "UNSUPPORTED_TERMS",
    "BaselineAdapter",
    "extract_candidate",
]
