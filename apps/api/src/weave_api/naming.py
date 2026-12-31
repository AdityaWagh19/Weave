"""Human-friendly design names shared by runs, lists and exports.

Names come from the latest run's design spec (product + short structure),
falling back to a product parsed from the brief. Raw prompts are never used
as titles; outcome-only runs get a small plain fallback instead.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any

PROMPT_START = re.compile(
    r"^(design|make|weave|create|build|i(?:'m| am| want| need| would like)|please|a |an |the )",
    re.IGNORECASE,
)
GENERIC_NAMES = frozenset({"untitled design", "untitled", "new design"})
PRODUCT_STOPWORDS = re.compile(
    r"^(make|weave|design|create|build|something|anything|nice|please|very|really|simple|i)\b",
    re.IGNORECASE,
)
PRODUCT_RE = re.compile(
    r"^([a-z][a-z -]{1,24}?)(?=\s+(?:in|with|using|from|made|for)\b|[,.]|$)",
    re.IGNORECASE,
)
STRUCTURE_RE = re.compile(
    r"\b((?:\d+/\d+\s+)?(?:twill|herringbone|satin|basket|diamond|plain(?:\s+weave)?))\b",
    re.IGNORECASE,
)


def title_case(value: str) -> str:
    cleaned = re.sub(r"\s+", " ", value.strip())
    if not cleaned:
        return ""
    return cleaned[0].upper() + cleaned[1:]


def strip_prompt_lead(value: str) -> str:
    text = re.sub(
        r"^\s*(please\s+)?(design|make|weave|create|build)\s+(me\s+)?(a|an|the)\s+",
        "",
        value,
        flags=re.IGNORECASE,
    )
    text = re.sub(
        r"^\s*i(?:'m| am)\s+(making|weaving|designing)\s+(a|an|the)?\s*",
        "",
        text,
        flags=re.IGNORECASE,
    )
    text = re.sub(
        r"^\s*i\s+(want|need|would like)\s+(a|an|the)?\s*",
        "",
        text,
        flags=re.IGNORECASE,
    )
    return text.strip()


def looks_like_prompt(value: str) -> bool:
    trimmed = value.strip()
    if not trimmed:
        return False
    return len(trimmed) > 42 or bool(PROMPT_START.match(trimmed))


def short_structure(spec: Any) -> str | None:
    if not isinstance(spec, Mapping):
        return None
    structure = spec.get("structure")
    if not isinstance(structure, str) or not structure.strip():
        return None
    structure = structure.strip()
    variant = spec.get("variant") if isinstance(spec.get("variant"), str) else ""
    variant = variant.strip()
    if structure == "plain":
        return "Plain weave"
    label = title_case(structure.replace("_", " "))
    if variant and variant != structure:
        return f"{variant} {label.lower()}"
    return label


def _structure_from_prompt(prompt: str) -> str | None:
    match = STRUCTURE_RE.search(prompt or "")
    if not match:
        return None
    return title_case(re.sub(r"\s+", " ", match.group(1)))


def _product_from_prompt(prompt: str) -> str | None:
    stripped = strip_prompt_lead(prompt or "")
    match = PRODUCT_RE.match(stripped)
    if not match:
        return None
    product = title_case(match.group(1))
    if not product or PRODUCT_STOPWORDS.match(product):
        return None
    return product


def _prompt_clean(prompt: str) -> str:
    return title_case(strip_prompt_lead(prompt or "").strip().rstrip(".,;:"))


def _join_product_structure(product: str, structure: str | None) -> str:
    if structure and structure.lower() not in product.lower():
        return f"{product} · {structure}"
    return product


def derived_design_name(
    spec: Any,
    prompt: str | None,
    status: str | None = None,
    *,
    fallback: str = "Untitled design",
) -> str:
    product = ""
    if isinstance(spec, Mapping):
        application = spec.get("application")
        if isinstance(application, Mapping) and isinstance(application.get("product"), str):
            product = application["product"].strip()
    structure = short_structure(spec)

    if product:
        return _join_product_structure(title_case(product), structure)

    prompt_product = _product_from_prompt(prompt or "")
    if prompt_product:
        prompt_structure = structure or _structure_from_prompt(prompt or "")
        return _join_product_structure(prompt_product, prompt_structure)

    normalized_status = (status or "").strip().lower()
    if normalized_status == "clarify":
        return "Details needed"
    if normalized_status == "unsupported":
        return "Unsupported brief"
    if normalized_status in {"failed", "invalid"}:
        return "Needs changes"
    return fallback


def is_auto_name(
    name: str | None,
    prompt: str | None = None,
    previous_derived: str | None = None,
) -> bool:
    value = (name or "").strip()
    if not value:
        return True
    if value.lower() in GENERIC_NAMES:
        return True
    if looks_like_prompt(value):
        return True
    if " · " in value:
        return True
    if previous_derived and value == previous_derived:
        return True
    if prompt:
        cleaned_prompt = _prompt_clean(prompt)
        if cleaned_prompt and value.lower() == cleaned_prompt.lower():
            return True
    return False


def effective_design_name(
    stored_name: str | None,
    spec: Any,
    prompt: str | None,
    status: str | None = None,
    *,
    fallback: str = "Untitled design",
) -> str:
    derived = derived_design_name(spec, prompt, status, fallback=fallback)
    if is_auto_name(stored_name, prompt):
        return derived
    return (stored_name or "").strip() or derived


__all__ = [
    "derived_design_name",
    "effective_design_name",
    "is_auto_name",
    "looks_like_prompt",
    "short_structure",
    "strip_prompt_lead",
    "title_case",
]
