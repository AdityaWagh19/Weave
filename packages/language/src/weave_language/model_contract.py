# ruff: noqa: E501
"""Shared prompt/target contract for the P6 DesignSpec extraction model.

This module is dependency-free and lives in the deterministic language package so
that dataset generation, evaluation, training and local inference all use the
same prompt template and canonical target projection. The model output is always
an untrusted candidate mapping; the gateway still validates and normalizes it.
"""

from __future__ import annotations

import json
import re
from collections.abc import Mapping
from typing import Any

from weave_domain.canonical import canonical_json

from weave_language.design_spec import (
    DESIGN_SPEC_SCHEMA_VERSION,
    DesignSpec,
    DesignSpecError,
    normalize_design_spec,
)

MODEL_PROMPT_TEMPLATE_VERSION = "p6-designspec-extract-1.4"
MODEL_TARGET_SCHEMA_VERSION = "1.0"

SYSTEM_PROMPT = """Extract WEAVE DesignSpec JSON only. status: ok|clarify|unsupported.
Use only stated values. Missing/conflicting => clarify with clarifications[{question,field,reason,candidates}]. Unsupported structure/variant/feature => unsupported with unsupported[{item,reason,supported}].
Keys: status,structure,variant,repeat,dimensions,parameters,yarn_systems,constraints,clarifications,unsupported."""

_FEW_SHOT: tuple[tuple[str, dict[str, object]], ...] = (
    (
        "A 2/2 twill, 4 by 4.",
        {
            "schema_version": "1.0",
            "status": "ok",
            "structure": "twill",
            "variant": "2/2",
            "repeat": {"warp": 4, "weft": 4},
            "parameters": {
                "direction": "right",
                "step": 1,
                "warp_over": 2,
                "weft_over": 2,
            },
        },
    ),
    (
        "Make me something nice.",
        {
            "schema_version": "1.0",
            "status": "clarify",
            "clarifications": [
                {
                    "question": "Which structure would you like to weave?",
                    "field": "structure",
                    "reason": "No supported structure was identified.",
                    "candidates": [
                        "plain",
                        "basket",
                        "twill",
                        "satin",
                        "diamond",
                        "herringbone",
                    ],
                }
            ],
        },
    ),
)


def build_model_messages(
    prompt: str, *, include_examples: bool = False
) -> list[dict[str, str]]:
    """Return chat messages for the shared extraction prompt template."""
    messages: list[dict[str, str]] = [{"role": "system", "content": SYSTEM_PROMPT}]
    if include_examples:
        for example_prompt, example_output in _FEW_SHOT:
            messages.append({"role": "user", "content": example_prompt})
            messages.append(
                {
                    "role": "assistant",
                    "content": json.dumps(
                        example_output, ensure_ascii=True, separators=(",", ":")
                    ),
                }
            )
    messages.append({"role": "user", "content": prompt})
    return messages


def extract_json_object(text: object) -> Any | None:
    """Extract the first balanced JSON object from untrusted model text."""
    if not isinstance(text, str):
        return None
    text = text.strip()
    text = re.sub(r"^```(?:json)?\s*", "", text)
    text = re.sub(r"\s*```$", "", text)
    start = text.find("{")
    if start < 0:
        return None
    depth = 0
    in_string = False
    escaped = False
    for index in range(start, len(text)):
        char = text[index]
        if in_string:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                in_string = False
            continue
        if char == '"':
            in_string = True
        elif char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                try:
                    return json.loads(text[start : index + 1])
                except json.JSONDecodeError:
                    return None
    return None


def _compact_yarn(yarn: Any) -> dict[str, object] | None:
    if yarn is None:
        return None
    document: dict[str, object] = {"system": yarn.system}
    if yarn.material is not None:
        document["material"] = yarn.material
    if yarn.colours:
        document["colours"] = list(yarn.colours)
    if yarn.colour_repeat:
        document["colour_repeat"] = list(yarn.colour_repeat)
    if yarn.repeat_sequence:
        document["repeat_sequence"] = list(yarn.repeat_sequence)
    if yarn.density is not None:
        document["density"] = yarn.density.to_document()
    return document


def _compact_non_null(document: Mapping[str, object]) -> dict[str, object]:
    return {key: value for key, value in document.items() if value is not None}


def compact_spec_document(spec: DesignSpec) -> dict[str, object]:
    """Compact semantic projection of a normalized DesignSpec (no provenance/id)."""
    result: dict[str, object] = {
        "schema_version": DESIGN_SPEC_SCHEMA_VERSION,
        "status": spec.status.value,
    }
    if spec.structure is not None:
        result["structure"] = spec.structure
    if spec.variant is not None:
        result["variant"] = spec.variant
    if spec.repeat is not None:
        result["repeat"] = spec.repeat.to_document()
    if spec.dimensions is not None:
        result["dimensions"] = spec.dimensions.to_document()
    if spec.parameters:
        result["parameters"] = json.loads(canonical_json(dict(spec.parameters)))
    warp = _compact_yarn(spec.yarn_warp)
    weft = _compact_yarn(spec.yarn_weft)
    if warp is not None or weft is not None:
        yarns: dict[str, object] = {}
        if warp is not None:
            yarns["warp"] = warp
        if weft is not None:
            yarns["weft"] = weft
        result["yarn_systems"] = yarns
    constraints = _compact_non_null(spec.constraints.to_document())
    if constraints:
        result["constraints"] = constraints
    if spec.loom_target is not None and not spec.loom_target.is_empty():
        loom = _compact_non_null(spec.loom_target.to_document())
        result["loom_target"] = loom
    if spec.transformations:
        result["transformations"] = [
            item.to_document() for item in spec.transformations
        ]
    if spec.assumptions:
        result["assumptions"] = [item.to_document() for item in spec.assumptions]
    if spec.clarifications:
        result["clarifications"] = [item.to_document() for item in spec.clarifications]
    if spec.unsupported:
        result["unsupported"] = [item.to_document() for item in spec.unsupported]
    if spec.design_id is not None:
        result["design_id"] = spec.design_id
    if spec.notes is not None:
        result["notes"] = spec.notes
    return result


def model_target_from_spec(spec: DesignSpec) -> dict[str, object]:
    """Return the compact candidate the model is trained to emit.

    For an OK DesignSpec the model emits only explicit fields; deterministic
    normalization derives documented defaults and registry inferences and
    records their provenance. Non-OK partial specs keep their normalized
    fields because the clarifications/unsupported path intentionally does not
    run the OK inference branch. Derived IDs and provenance are never output.
    """
    if spec.status.value != "ok":
        non_ok_document = compact_spec_document(spec)
        for key in ("assumptions", "design_id", "notes", "schema_version"):
            non_ok_document.pop(key, None)
        return non_ok_document
    explicit = {
        key
        for key, item in spec.provenance.items()
        if item.source.value == "explicit"
    }
    document: dict[str, object] = {
        "status": spec.status.value,
    }
    if "structure" in explicit and spec.structure is not None:
        document["structure"] = spec.structure
    if "variant" in explicit and spec.variant is not None:
        document["variant"] = spec.variant
    if "repeat" in explicit and spec.repeat is not None:
        document["repeat"] = spec.repeat.to_document()
    if "dimensions" in explicit and spec.dimensions is not None:
        document["dimensions"] = spec.dimensions.to_document()
    if spec.parameters:
        params = {
            key: value
            for key, value in spec.parameters.items()
            if f"parameters.{key}" in explicit
        }
        if params:
            document["parameters"] = json.loads(canonical_json(params))
    if "yarn_systems" in explicit:
        warp = _compact_yarn(spec.yarn_warp)
        weft = _compact_yarn(spec.yarn_weft)
        yarns: dict[str, object] = {}
        if warp is not None:
            yarns["warp"] = warp
        if weft is not None:
            yarns["weft"] = weft
        if yarns:
            document["yarn_systems"] = yarns
    if "constraints" in explicit:
        constraints = _compact_non_null(spec.constraints.to_document())
        if constraints:
            document["constraints"] = constraints
    if (
        "loom_target" in explicit
        and spec.loom_target is not None
        and not spec.loom_target.is_empty()
    ):
        document["loom_target"] = _compact_non_null(spec.loom_target.to_document())
    if "transformations" in explicit and spec.transformations:
        document["transformations"] = [item.to_document() for item in spec.transformations]
    if "assumptions" in explicit and spec.assumptions:
        document["assumptions"] = [item.to_document() for item in spec.assumptions]
    if spec.clarifications:
        document["clarifications"] = [item.to_document() for item in spec.clarifications]
    if spec.unsupported:
        document["unsupported"] = [item.to_document() for item in spec.unsupported]
    return document


def semantic_projection(spec: DesignSpec) -> dict[str, object]:
    """Canonical semantic fields used for exact-match evaluation.

    Derived IDs and free-text provenance rationales are excluded; all typed
    normalized fields, clarifications and unsupported items are included.
    """
    return compact_spec_document(spec)


def semantic_json(spec: DesignSpec) -> str:
    return canonical_json(semantic_projection(spec))


def candidate_roundtrip_matches(spec: DesignSpec) -> bool:
    """Check that model_target_from_spec re-normalizes to the same semantics."""
    try:
        restored = normalize_design_spec(model_target_from_spec(spec))
    except DesignSpecError:
        return False
    return semantic_projection(restored) == semantic_projection(spec)


def flatten_slots(value: object, prefix: str = "") -> dict[str, object]:
    """Flatten semantic fields into path -> scalar values for slot metrics."""
    result: dict[str, object] = {}
    if isinstance(value, Mapping):
        for key, item in value.items():
            if key in {"schema_version", "design_id", "notes"}:
                continue
            if key in {"clarifications", "unsupported", "assumptions"}:
                continue
            path = f"{prefix}.{key}" if prefix else str(key)
            if item is None:
                continue
            result.update(flatten_slots(item, path))
        return result
    if isinstance(value, list):
        if not value:
            return result
        if all(not isinstance(item, (Mapping, list)) for item in value):
            result[prefix] = value
            return result
        for index, item in enumerate(value):
            result.update(flatten_slots(item, f"{prefix}[{index}]"))
        return result
    if prefix:
        result[prefix] = value
    return result


__all__ = [
    "MODEL_PROMPT_TEMPLATE_VERSION",
    "MODEL_TARGET_SCHEMA_VERSION",
    "SYSTEM_PROMPT",
    "build_model_messages",
    "candidate_roundtrip_matches",
    "compact_spec_document",
    "extract_json_object",
    "flatten_slots",
    "model_target_from_spec",
    "semantic_json",
    "semantic_projection",
]
