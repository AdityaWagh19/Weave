"""Deterministic bounded-vocabulary prompt baseline for P6 (T6.2/T6.6).

The baseline is a transparent rule/reference floor, not an authority for
general natural language and not a replacement for model evaluation. It only
handles the documented R1 vocabulary; unsupported requests are returned as
unsupported and missing/conflicting required fields as clarification questions.
"""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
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


# ---------------------------------------------------------------------------
# Bounded creative-vocabulary extraction (deterministic floor, not general NL)
# ---------------------------------------------------------------------------
#
# Creative fields are additive: the extractors below only emit a field when an
# explicit creative cue/grammar construct is present, so requests that use only
# the classic structure/repeat/yarn vocabulary keep their previous candidate
# mapping byte-for-byte. The recognized creative language is deliberately small
# and transparent:
#
# * application: a product word ("scarf", "sash", "table runner", "cushion",
#   "blanket", "towel", "placemat", "throw", "shawl", "bag", "apron",
#   "garment", "fabric") combined with a creative cue ("design", "with",
#   "motif", "panel", "colourway", "physical", "finish", "fringe", "hem", or
#   the phrase "for a <product>"). Optional "use: ..."/"for <use>" and
#   "style: ..."/"<style> style" clauses populate use/style.
# * physical: "physical 18x160 cm" or paired cues such as "18 cm wide" and
#   "160 cm long" (also width/length keyword forms).
# * colourway: "colourway <id> warp <colours> weft <colours>", optionally with
#   separators/connectors, or "warp and weft <colours>". Colours are frozen
#   palette names or #rrggbb hex literals.
# * motif: "motif <id> <kind> [width x height] [rows ...] [palette K=C ...]
#   [effect E] [cell N] [period N] [direction vertical|horizontal] [margin N]"
#   where kind is grid|stripes|checker|diamond|border, quoted row strings may
#   follow the kind or "rows", and effects are invert|warp_over|weft_over|keep
#   (also spelled "warp over", etc.). Natural forms such as "a checker motif",
#   "stripes", "a diamond motif", "a border motif", "a grid motif with rows
#   ..." are also recognized with deterministic ids derived from the kind.
# * panel: "panel <id> x <x> y <y> w <w> h <h> [motif <motif-id>]
#   [colourway <colourway-id>] [tile|non-tile] [label \"...\"]" (also width/
#   height and positional x y w h coordinates, and natural "centre panel"
#   phrases). Undeclared motif/colourway references are omitted; missing
#   regions default to a small area inside the weave dimensions/canvas.
# * construction: finish cues ("fringe", "twisted fringe", "hem"/"hemmed",
#   "finish: ..."), joins ("seamed", "seamed ends", "join: ..."), lining
#   notes ("lined", "lined with ...", "notes: ...") and layer counts
#   ("2 layers", "double layered", "layers: 3").
#
# The extractors are intentionally tolerant: malformed creative values are
# carried into the candidate where possible so normalize_design_spec (and the
# baseline's clarify fallback) reports them instead of crashing. Parsed
# creative spans are masked out before the classic structure parser runs so
# e.g. a motif size "4x4" or physical size "18x160" is never mistaken for a
# weave repeat.

_CREATIVE_ID_TOKEN = r"[A-Za-z0-9_][A-Za-z0-9_.-]*"
_QUOTED_RE = re.compile(r'"(?:[^"\\]|\\.)*"|\'(?:[^\'\\]|\\.)*\'')
_PRODUCTS: tuple[str, ...] = (
    "table runner",
    "placemat",
    "cushion",
    "blanket",
    "towel",
    "throw",
    "shawl",
    "scarf",
    "sash",
    "bag",
    "apron",
    "garment",
    "fabric",
)
_PRODUCT_RE = re.compile(
    r"\b(" + "|".join(re.escape(item) for item in _PRODUCTS) + r")\b", re.I
)
_APPLICATION_CUE_RE = re.compile(
    r"\b(?:design|with|motif|pattern|panel|colou?rway|physical|finish|fringe|"
    r"fringed|hem|hemmed|seamed|lined|construction)\b",
    re.I,
)
_DESCRIPTOR_UNQUOTED = (
    r'([A-Za-z][A-Za-z0-9 _-]{0,40}?)(?=\s*(?:[,;.]|$|'
    r"\b(?:in|with|and|for|motif|pattern|panel|colou?rway|physical|finish|"
    r"join|notes|layers|construction)\b))"
)
_STYLE_EXPLICIT_RE = re.compile(
    r'\bstyle\s*[:=]\s*(?:"([^"]+)"|\'([^\']+)\'|' + _DESCRIPTOR_UNQUOTED + r")",
    re.I,
)
_STYLE_SUFFIX_RE = re.compile(r"\b(?:in\s+)?([A-Za-z][A-Za-z-]{1,20})\s+style\b", re.I)
_USE_EXPLICIT_RE = re.compile(
    r'\buse\s*[:=]\s*(?:"([^"]+)"|\'([^\']+)\'|' + _DESCRIPTOR_UNQUOTED + r")",
    re.I,
)
_USE_FOR_RE = re.compile(
    r"\bfor\s+([A-Za-z][A-Za-z ]{1,40}?)(?=\s*(?:[,.;]|$|\bwith\b|\busing\b|\bfor\b))",
    re.I,
)
_PHYSICAL_PAIR_RE = re.compile(
    r"\bphysical(?:\s+dimensions?)?\s*[:=]?\s*(\d+)\s*(?:cm)?\s*"
    r"(?:x|by)\s*(\d+)\s*(?:cm)?\b",
    re.I,
)
_WIDTH_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\b(\d+)\s*cm\s*wide\b", re.I),
    re.compile(r"\bwide\s*(\d+)\s*cm\b", re.I),
    re.compile(r"\bwidth\s*(?:of\s*)?[:=]?\s*(\d+)\s*(?:cm)?\b", re.I),
    re.compile(r"\b(\d+)\s*cm\s*width\b", re.I),
)
_LENGTH_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\b(\d+)\s*cm\s*long\b", re.I),
    re.compile(r"\blong\s*(\d+)\s*cm\b", re.I),
    re.compile(r"\blength\s*(?:of\s*)?[:=]?\s*(\d+)\s*(?:cm)?\b", re.I),
    re.compile(r"\b(\d+)\s*cm\s*length\b", re.I),
)
_COLOURWAY_START_RE = re.compile(
    r"\bcolou?rway\s+(" + _CREATIVE_ID_TOKEN + r")", re.I
)
_COLOURWAY_BOUNDARY_RE = re.compile(
    r"\b(?:colou?rway|motif|pattern|panel|physical|construction|design|finish|"
    r"join|fringe|fringed|hem|hemmed|seamed|lined|layers|notes)\b|[.;\n]",
    re.I,
)
_COLOUR_PREPOSITIONS = frozenset(
    {"on", "over", "for", "to", "from", "by", "under", "across", "in", "with"}
)
_COLOUR_FILLER_WORDS = frozenset(
    {"the", "a", "an", "of", "colours", "colors", "colour", "color", "are", "is", "and"}
)
_COLOUR_STOP_WORDS = frozenset(
    {
        "plain",
        "twill",
        "basket",
        "satin",
        "diamond",
        "herringbone",
        "weave",
        "warp",
        "weft",
        "structure",
        "repeat",
        "dimensions",
        "design",
        "motif",
        "motifs",
        "pattern",
        "panel",
        "panels",
        "physical",
        "construction",
        "colourway",
        "colorway",
        "finish",
        "join",
        "fringe",
        "fringed",
        "hem",
        "hemmed",
        "seamed",
        "lined",
        "layers",
        "notes",
        "tile",
        "label",
        "effect",
        "palette",
        "rows",
        "used",
        "use",
        "style",
        "centre",
        "center",
        "central",
        *_PRODUCTS,
    }
)
_COLOUR_TOKEN_RE = re.compile(r"#[0-9A-Fa-f]{6}|[A-Za-z_][A-Za-z0-9_]*|\d+")
_MOTIF_KIND_ALIASES: Mapping[str, str] = {
    "grid": "grid",
    "stripe": "stripes",
    "stripes": "stripes",
    "striped": "stripes",
    "checker": "checker",
    "checkered": "checker",
    "checkerboard": "checker",
    "diamond": "diamond",
    "border": "border",
}
_EFFECT_ALIASES: Mapping[str, str] = {
    "invert": "invert",
    "inverted": "invert",
    "warp over": "warp_over",
    "warp_over": "warp_over",
    "warp-over": "warp_over",
    "weft over": "weft_over",
    "weft_over": "weft_over",
    "weft-over": "weft_over",
    "keep": "keep",
}
_EFFECT_RE = re.compile(
    r"\b(?:effect\s*[:=]?\s*)?(invert(?:ed)?|warp[\s_-]+over|weft[\s_-]+over|keep)\b",
    re.I,
)
_EXPLICIT_MOTIF_START_RE = re.compile(
    r"\bmotif\s+(" + _CREATIVE_ID_TOKEN + r")", re.I
)
_MOTIF_ID_STOP_WORDS = frozenset(
    {
        "with",
        "and",
        "is",
        "a",
        "an",
        "of",
        "for",
        "that",
        "the",
        "using",
        "having",
        "on",
        "in",
        "to",
        "at",
    }
)
_NATURAL_MOTIF_SPECS: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "stripes",
        re.compile(
            r"\b(?:stripes|stripe\s+(?:motif|pattern)|striped\s+(?:motif|pattern))\b",
            re.I,
        ),
    ),
    ("grid", re.compile(r"\bgrid\s+(?:motif|pattern)\b", re.I)),
    (
        "checker",
        re.compile(
            r"\b(?:checker|checkered|checkerboard)\s+(?:motif|pattern)\b", re.I
        ),
    ),
    ("diamond", re.compile(r"\bdiamond\s+(?:motif|pattern)\b", re.I)),
    ("border", re.compile(r"\bborder\s+(?:motif|pattern)\b", re.I)),
)
_PANEL_START_RE = re.compile(r"\bpanel\s+(" + _CREATIVE_ID_TOKEN + r")", re.I)
_PANEL_ID_STOP_WORDS = frozenset(
    {"with", "and", "a", "an", "the", "is", "at", "of", "in", "for", "x", "y"}
)
_CENTRE_PANEL_RE = re.compile(
    r"\b(?:a\s+|the\s+)?(?:centre|center|central)\s+panel\b", re.I
)
_GENERIC_PANEL_RE = re.compile(r"\b(?:a\s+|the\s+)?panel\b", re.I)
_EXPLICIT_FINISH_RE = re.compile(
    r'\bfinish\b\s*[:=]?\s*(?:"([^"]+)"|\'([^\']+)\'|([A-Za-z][A-Za-z0-9 _-]{0,40}?))'
    r"(?=\s*(?:[,;.]|$|\b(?:finish|join|notes|layers|construction|motif|pattern|"
    r"panel|colou?rway|physical|design)\b))",
    re.I,
)
_EXPLICIT_JOIN_RE = re.compile(
    r'\bjoin\b\s*[:=]?\s*(?:"([^"]+)"|\'([^\']+)\'|([A-Za-z][A-Za-z0-9 _-]{0,40}?))'
    r"(?=\s*(?:[,;.]|$|\b(?:finish|join|notes|layers|construction|motif|pattern|"
    r"panel|colou?rway|physical|design)\b))",
    re.I,
)
_EXPLICIT_NOTES_RE = re.compile(
    r'\bnotes\b\s*[:=]?\s*(?:"([^"]+)"|\'([^\']+)\'|([A-Za-z][A-Za-z0-9 _-]{0,60}?))'
    r"(?=\s*(?:[,;.]|$|\b(?:finish|join|notes|layers|construction|motif|pattern|"
    r"panel|colou?rway|physical|design)\b))",
    re.I,
)
_LAYERS_EXPLICIT_RE = re.compile(r"\blayers?\b\s*[:=]?\s*(\d+)", re.I)
_LAYERS_COUNT_RE = re.compile(r"\b(\d+)\s+layers?\b", re.I)
_LAYERS_WORD_RE = re.compile(
    r"\b(single|double|triple|two|three)\s+layer(?:ed|s)?\b", re.I
)
_LAYER_WORDS = {"single": 1, "double": 2, "triple": 3, "two": 2, "three": 3}
_NATURAL_FRINGE_RE = re.compile(
    r"\b(twisted|knotted|braided|tasselled|tasseled)\s+fringe\b|\bfringed?\b", re.I
)
_NATURAL_HEM_RE = re.compile(
    r"\b(rolled|machine|hand|narrow)\s+hem\b|\bhemmed\b|\bhem\b", re.I
)
_NATURAL_SEAM_RE = re.compile(r"\bseamed(?:\s+ends?)?\b|\bseam\b", re.I)
_NATURAL_LINED_RE = re.compile(
    r"\blined\b(?:\s+with\s+([A-Za-z][A-Za-z0-9 _-]{0,40}))?", re.I
)


def _quoted_spans(text: str) -> tuple[tuple[int, int], ...]:
    return tuple((match.start(), match.end()) for match in _QUOTED_RE.finditer(text))


def _in_spans(position: int, spans: Sequence[tuple[int, int]]) -> bool:
    return any(start <= position < end for start, end in spans)


def _overlaps_spans(
    start: int, end: int, spans: Sequence[tuple[int, int]]
) -> bool:
    return any(start < other_end and end > other_start for other_start, other_end in spans)


def _first_unquoted(
    regex: re.Pattern[str],
    text: str,
    quote_spans: Sequence[tuple[int, int]],
    *,
    start: int = 0,
    end: int | None = None,
) -> re.Match[str] | None:
    actual_end = len(text) if end is None else end
    for match in regex.finditer(text, start, actual_end):
        if not _in_spans(match.start(), quote_spans):
            return match
    return None


def _mask_spans(text: str, spans: Sequence[tuple[int, int]]) -> str:
    if not spans:
        return text
    chars = list(text)
    for start, end in spans:
        lower = max(0, start)
        upper = min(len(chars), end)
        for index in range(lower, upper):
            if chars[index] != "\n":
                chars[index] = " "
    return "".join(chars)


def _descriptor_from_match(match: re.Match[str]) -> str:
    for group in match.groups():
        if group:
            return re.sub(r"\s+", " ", group.strip())
    return ""


def _extract_application(
    raw: str, quote_spans: Sequence[tuple[int, int]]
) -> dict[str, Any] | None:
    cue = _first_unquoted(_APPLICATION_CUE_RE, raw, quote_spans) is not None
    product: str | None = None
    for match in _PRODUCT_RE.finditer(raw):
        if _in_spans(match.start(), quote_spans):
            continue
        candidate_product = match.group(1).lower()
        if cue:
            product = candidate_product
            break
        for_cue = re.compile(
            rf"\b(?:for|as)\s+(?:a|an|the)?\s*{re.escape(candidate_product)}\b",
            re.I,
        )
        if _first_unquoted(for_cue, raw, quote_spans) is not None:
            product = candidate_product
            break
    if product is None:
        return None
    use: str | None = None
    style: str | None = None
    style_match = _first_unquoted(_STYLE_EXPLICIT_RE, raw, quote_spans)
    if style_match is not None:
        style = _descriptor_from_match(style_match)
    else:
        suffix = _first_unquoted(_STYLE_SUFFIX_RE, raw, quote_spans)
        if suffix is not None and suffix.group(1).lower() not in {
            "the",
            "a",
            "an",
            "this",
            "that",
            *_PRODUCTS,
        }:
            style = suffix.group(1).lower()
    use_match = _first_unquoted(_USE_EXPLICIT_RE, raw, quote_spans)
    if use_match is not None:
        use = _descriptor_from_match(use_match)
    else:
        for_match = _first_unquoted(_USE_FOR_RE, raw, quote_spans)
        if for_match is not None:
            candidate_use = re.sub(r"\s+", " ", for_match.group(1).strip()).lower()
            if candidate_use in _PRODUCTS or any(
                re.fullmatch(rf"(?:a|an|the)?\s*{re.escape(item)}", candidate_use)
                for item in _PRODUCTS
            ):
                candidate_use = ""
            else:
                candidate_use = re.sub(r"^(?:a|an|the)\s+", "", candidate_use)
            use = candidate_use or None
    return {
        "product": product,
        "use": use.strip() if isinstance(use, str) and use.strip() else None,
        "style": style.strip() if isinstance(style, str) and style.strip() else None,
    }


def _extract_physical(
    raw: str, quote_spans: Sequence[tuple[int, int]]
) -> tuple[dict[str, int] | None, list[tuple[int, int]]]:
    spans: list[tuple[int, int]] = []
    pair = _first_unquoted(_PHYSICAL_PAIR_RE, raw, quote_spans)
    if pair is not None:
        spans.append(pair.span())
        return {
            "width_cm": int(pair.group(1)),
            "length_cm": int(pair.group(2)),
        }, spans
    width: int | None = None
    length: int | None = None
    for pattern in _WIDTH_PATTERNS:
        match = _first_unquoted(pattern, raw, quote_spans)
        if match is not None:
            width = int(match.group(1))
            spans.append(match.span())
            break
    for pattern in _LENGTH_PATTERNS:
        match = _first_unquoted(pattern, raw, quote_spans)
        if match is not None:
            length = int(match.group(1))
            spans.append(match.span())
            break
    if width is None or length is None:
        return None, spans
    return {"width_cm": width, "length_cm": length}, spans


def _parse_colour_list(fragment: str) -> tuple[list[str], int]:
    tokens: list[str] = []
    last_end = 0
    started = False
    for match in _COLOUR_TOKEN_RE.finditer(fragment):
        raw_token = match.group(0)
        token = raw_token.lower()
        if raw_token.startswith("#"):
            tokens.append(token)
            last_end = match.end()
            started = True
            continue
        if token.isdigit():
            break
        if token in _COLOUR_STOP_WORDS:
            break
        if token in _COLOUR_PREPOSITIONS:
            if started:
                break
            continue
        if token in _COLOUR_FILLER_WORDS:
            continue
        tokens.append(token)
        last_end = match.end()
        started = True
    return tokens, last_end


def _extract_colourways(
    raw: str, quote_spans: Sequence[tuple[int, int]]
) -> tuple[list[dict[str, Any]], list[tuple[int, int]]]:
    colourways: list[dict[str, Any]] = []
    spans: list[tuple[int, int]] = []
    for match in _COLOURWAY_START_RE.finditer(raw):
        if _in_spans(match.start(), quote_spans):
            continue
        if any(start <= match.start() < end for start, end in spans):
            continue
        cid = match.group(1)
        if cid.lower() in {
            "with",
            "in",
            "for",
            "and",
            "a",
            "an",
            "the",
            "is",
            "of",
            "warp",
            "weft",
        }:
            continue
        after = match.end()
        boundary_end = len(raw)
        for boundary in _COLOURWAY_BOUNDARY_RE.finditer(raw, after):
            if _in_spans(boundary.start(), quote_spans):
                continue
            boundary_end = boundary.start()
            break
        region = re.sub(r"[()[\]{}]", " ", raw[after:boundary_end])
        warp_tokens: list[str] = []
        weft_tokens: list[str] = []
        last_fragment_end = 0
        combined = re.search(r"\bwarp\s*(?:and|&)\s*weft\b", region, re.I)
        warp_match = (
            None if combined is not None else re.search(r"\bwarp\b", region, re.I)
        )
        weft_match = (
            None if combined is not None else re.search(r"\bweft\b", region, re.I)
        )
        if combined is None and warp_match is None and weft_match is None:
            # A panel "colourway <id>" reference is not a colourway declaration.
            continue
        if combined is not None:
            tokens, rel_end = _parse_colour_list(region[combined.end() :])
            warp_tokens = list(tokens)
            weft_tokens = list(tokens)
            last_fragment_end = combined.end() + rel_end
        else:
            if warp_match is not None:
                frag_start = warp_match.end()
                frag_end = (
                    weft_match.start()
                    if weft_match is not None and weft_match.start() >= frag_start
                    else len(region)
                )
                tokens, rel_end = _parse_colour_list(region[frag_start:frag_end])
                warp_tokens = list(tokens)
                if tokens and rel_end:
                    last_fragment_end = max(last_fragment_end, frag_start + rel_end)
            if weft_match is not None:
                frag_start = weft_match.end()
                frag_end = (
                    warp_match.start()
                    if warp_match is not None and warp_match.start() >= frag_start
                    else len(region)
                )
                tokens, rel_end = _parse_colour_list(region[frag_start:frag_end])
                weft_tokens = list(tokens)
                if tokens and rel_end:
                    last_fragment_end = max(last_fragment_end, frag_start + rel_end)
        colourways.append({"id": cid, "warp": warp_tokens, "weft": weft_tokens})
        spans.append((match.start(), max(match.end(), after + last_fragment_end)))
    return colourways, spans


def _make_motif(cid: str, kind: str) -> dict[str, Any]:
    return {
        "id": cid,
        "kind": kind,
        "width": 4,
        "height": 4,
        "effect": "invert",
        "rows": [],
        "palette": {},
        "cell": None,
        "period": None,
        "direction": None,
        "margin": None,
    }


def _finalize_motif(motif: dict[str, Any]) -> None:
    if motif["kind"] != "grid":
        return
    rows: list[str] = motif["rows"]
    if rows:
        motif["width"] = len(rows[0])
        motif["height"] = len(rows)
        return
    width = motif["width"]
    height = motif["height"]
    if (
        isinstance(width, int)
        and isinstance(height, int)
        and 0 < width <= 256
        and 0 < height <= 256
    ):
        motif["rows"] = [
            "".join("X" if (x + y) % 2 == 0 else "." for x in range(width))
            for y in range(height)
        ]


def _skip_option_separators(text: str, pos: int, *, words: tuple[str, ...]) -> int:
    while pos < len(text):
        chunk = text[pos:]
        match = re.match(r"[\s,]+", chunk)
        if match is not None:
            pos += match.end()
            continue
        if words:
            pattern = r"(?:" + "|".join(words) + r")\b\s*"
            match = re.match(pattern, chunk, re.I)
            if match is not None:
                pos += match.end()
                continue
        break
    return pos


def _parse_quoted_at(text: str, pos: int) -> tuple[str, int] | None:
    if pos >= len(text) or text[pos] not in "\"'":
        return None
    match = _QUOTED_RE.match(text, pos)
    if match is None:
        return None
    return match.group(0)[1:-1], match.end()


def _parse_motif_options(
    text: str, pos: int, motif: dict[str, Any]
) -> int:
    end = pos
    while True:
        trial = _skip_option_separators(text, pos, words=("with", "and"))
        if trial >= len(text):
            break
        quoted = _parse_quoted_at(text, trial)
        if quoted is not None:
            row, new_pos = quoted
            motif["rows"].append(row)
            pos = end = new_pos
            continue
        chunk = text[trial:]
        rows_match = re.match(r"rows\b\s*[:=]?\s*\[?", chunk, re.I)
        if rows_match is not None:
            new_pos = trial + rows_match.end()
            while True:
                skipped = re.match(r"[\s,]*", text[new_pos:])
                assert skipped is not None
                new_pos += skipped.end()
                quoted = _parse_quoted_at(text, new_pos)
                if quoted is None:
                    break
                row, new_pos = quoted
                motif["rows"].append(row)
            if new_pos < len(text) and text[new_pos] == "]":
                new_pos += 1
            pos = end = new_pos
            continue
        palette_match = re.match(r"palette\b\s*[:=]?\s*\{?", chunk, re.I)
        if palette_match is not None:
            new_pos = trial + palette_match.end()
            pair_re = re.compile(
                r"([A-Za-z_][A-Za-z0-9_-]*)\s*[:=]\s*"
                r"(#[0-9A-Fa-f]{6}|[A-Za-z_][A-Za-z0-9_]*)"
            )
            while True:
                skipped = re.match(r"[\s,;]*(?:(?:and)\b\s*)?", text[new_pos:], re.I)
                assert skipped is not None
                candidate_pos = new_pos + skipped.end()
                pair = pair_re.match(text, candidate_pos)
                if pair is None:
                    break
                motif["palette"][pair.group(1)] = pair.group(2).lower()
                new_pos = pair.end()
            if new_pos < len(text) and text[new_pos] == "}":
                new_pos += 1
            pos = end = new_pos
            continue
        dims_match = re.match(
            r"(?:(?:size|dimensions?|dims?)\s*[:=]?\s*)?"
            r"(\d+)\s*(?:x|by)\s*(\d+)\b",
            chunk,
            re.I,
        )
        if dims_match is not None:
            motif["width"] = int(dims_match.group(1))
            motif["height"] = int(dims_match.group(2))
            pos = end = trial + dims_match.end()
            continue
        int_opt = re.match(
            r"(width|height|cell|period|margin)\b\s*[:=]?\s*(\d+)", chunk, re.I
        )
        if int_opt is not None:
            motif[int_opt.group(1).lower()] = int(int_opt.group(2))
            pos = end = trial + int_opt.end()
            continue
        direction_match = re.match(
            r"(?:direction\b\s*[:=]?\s*)?(vertical|horizontal)\b", chunk, re.I
        )
        if direction_match is not None:
            motif["direction"] = direction_match.group(1).lower()
            pos = end = trial + direction_match.end()
            continue
        effect_match = _EFFECT_RE.match(chunk)
        if effect_match is not None:
            raw_effect = re.sub(r"[\s_-]+", " ", effect_match.group(1).lower())
            motif["effect"] = _EFFECT_ALIASES.get(raw_effect, raw_effect)
            pos = end = trial + effect_match.end()
            continue
        invalid_effect = re.match(
            r"effect\b\s*[:=]?\s*([A-Za-z_][A-Za-z0-9_-]*)\b", chunk, re.I
        )
        if invalid_effect is not None:
            motif["effect"] = invalid_effect.group(1).lower()
            pos = end = trial + invalid_effect.end()
            continue
        break
    return end


def _extract_motifs(
    raw: str,
    quote_spans: Sequence[tuple[int, int]],
    claimed_spans: Sequence[tuple[int, int]],
) -> tuple[list[dict[str, Any]], list[tuple[int, int]]]:
    motifs: list[dict[str, Any]] = []
    spans: list[tuple[int, int]] = []
    used_ids: set[str] = set()
    for start_match in _EXPLICIT_MOTIF_START_RE.finditer(raw):
        if _in_spans(start_match.start(), quote_spans):
            continue
        if _overlaps_spans(start_match.start(), start_match.end(), claimed_spans):
            continue
        cid = start_match.group(1)
        if cid.lower() in _MOTIF_ID_STOP_WORDS:
            continue
        pos = start_match.end()
        while True:
            separator = re.match(r"[\s,:]+", raw[pos:])
            if separator is not None and separator.end():
                pos += separator.end()
                continue
            optional = re.match(r"(?:is|a|an|of|with)\b\s*", raw[pos:], re.I)
            if optional is not None:
                pos += optional.end()
                continue
            break
        kind_match = re.match(
            r"(grid|stripes?|striped|checker|checkered|checkerboard|diamond|border)\b",
            raw[pos:],
            re.I,
        )
        if kind_match is None:
            continue
        kind = _MOTIF_KIND_ALIASES[kind_match.group(1).lower()]
        pos += kind_match.end()
        motif = _make_motif(cid, kind)
        end_pos = _parse_motif_options(raw, pos, motif)
        _finalize_motif(motif)
        motifs.append(motif)
        used_ids.add(cid)
        span = (start_match.start(), max(end_pos, pos))
        spans.append(span)
    natural_claimed = list(claimed_spans) + spans
    natural_matches: list[tuple[int, int, str]] = []
    for kind, pattern in _NATURAL_MOTIF_SPECS:
        for match in pattern.finditer(raw):
            if _in_spans(match.start(), quote_spans):
                continue
            if _overlaps_spans(match.start(), match.end(), natural_claimed):
                continue
            natural_matches.append((match.start(), match.end(), kind))
    natural_matches.sort()
    natural_kind_ids: dict[str, str] = {}
    for match_start, match_end, kind in natural_matches:
        if _overlaps_spans(match_start, match_end, natural_claimed):
            continue
        direction: str | None = None
        direction_start = match_start
        prefix = raw[max(0, match_start - 24) : match_start]
        direction_prefix = re.search(
            r"\b(vertical|horizontal)\s+$", prefix, re.I
        )
        if direction_prefix is not None:
            direction = direction_prefix.group(1).lower()
            direction_start = match_start - (len(prefix) - direction_prefix.start())
        if kind in natural_kind_ids:
            motif = _make_motif(natural_kind_ids[kind], kind)
            end_pos = _parse_motif_options(raw, match_end, motif)
            span = (direction_start, max(end_pos, match_end))
            spans.append(span)
            natural_claimed.append(span)
            continue
        base_id = kind
        cid = base_id
        suffix = 2
        while cid in used_ids:
            cid = f"{base_id}_{suffix}"
            suffix += 1
        motif = _make_motif(cid, kind)
        if direction is not None:
            motif["direction"] = direction
        end_pos = _parse_motif_options(raw, match_end, motif)
        _finalize_motif(motif)
        motifs.append(motif)
        used_ids.add(cid)
        natural_kind_ids[kind] = cid
        span = (direction_start, max(end_pos, match_end))
        spans.append(span)
        natural_claimed.append(span)
    return motifs, spans


def _make_panel(cid: str, auto: str) -> dict[str, Any]:
    return {
        "id": cid,
        "region": {},
        "motif": None,
        "colourway": None,
        "tile": True,
        "label": None,
        "_auto": auto,
    }


def _parse_panel_options(
    raw: str, pos: int, panel: dict[str, Any]
) -> int:
    end = pos
    while True:
        trial = _skip_option_separators(
            raw, pos, words=("with", "and", "at", "region")
        )
        if trial >= len(raw):
            break
        chunk = raw[trial:]
        label_match = re.match(
            r'label\b\s*[:=]?\s*(?:"([^"]*)"|\'([^\']*)\'|([A-Za-z][A-Za-z0-9 _-]{0,40}?))'
            r"(?=\s*(?:[,;.]|$|\b(?:motif|colourway|colorway|tile|non-tile|label|"
            r"x|y|w|h|width|height)\b))",
            chunk,
            re.I,
        )
        if label_match is not None:
            value = next(group for group in label_match.groups() if group is not None)
            panel["label"] = value
            pos = end = trial + label_match.end()
            continue
        motif_ref = re.match(
            r"motif\b\s*[:=]?\s*(" + _CREATIVE_ID_TOKEN + r")", chunk, re.I
        )
        if motif_ref is not None:
            panel["motif"] = motif_ref.group(1)
            pos = end = trial + motif_ref.end()
            continue
        natural_motif_ref = re.match(
            r"(grid|stripes?|striped|checker|checkered|checkerboard|diamond|border)"
            r"\s+motif\b",
            chunk,
            re.I,
        )
        if natural_motif_ref is not None:
            panel["motif"] = _MOTIF_KIND_ALIASES[natural_motif_ref.group(1).lower()]
            pos = end = trial + natural_motif_ref.end()
            continue
        colourway_ref = re.match(
            r"colou?rway\b\s*[:=]?\s*(" + _CREATIVE_ID_TOKEN + r")", chunk, re.I
        )
        if colourway_ref is not None:
            panel["colourway"] = colourway_ref.group(1)
            pos = end = trial + colourway_ref.end()
            continue
        non_tile = re.match(
            r"\b(?:non[-\s]?tile(?:d)?|no\s+tile|untiled)\b", chunk, re.I
        )
        if non_tile is not None:
            panel["tile"] = False
            pos = end = trial + non_tile.end()
            continue
        tile_match = re.match(
            r"\btile\b(?:\s*[:=]?\s*(false|no|off|true|yes|on)\b)?", chunk, re.I
        )
        if tile_match is not None:
            value = (tile_match.group(1) or "true").lower()
            panel["tile"] = value in {"true", "yes", "on"}
            pos = end = trial + tile_match.end()
            continue
        coord_match = re.match(
            r"\b(x|y|width|w|height|h)\b\s*[:=]?\s*(-?\d+)\b", chunk, re.I
        )
        if coord_match is not None:
            key = coord_match.group(1).lower()
            key = {"w": "width", "h": "height"}.get(key, key)
            panel["region"][key] = int(coord_match.group(2))
            pos = end = trial + coord_match.end()
            continue
        if not panel["region"]:
            positional = re.match(
                r"(-?\d+)\s*,?\s*(-?\d+)\s*,?\s*(-?\d+)\s*,?\s*(-?\d+)\b",
                chunk,
            )
            if positional is not None:
                panel["region"] = {
                    "x": int(positional.group(1)),
                    "y": int(positional.group(2)),
                    "width": int(positional.group(3)),
                    "height": int(positional.group(4)),
                }
                pos = end = trial + positional.end()
                continue
        break
    return end


def _resolve_panel_refs(
    panel: dict[str, Any],
    motif_ids: set[str],
    colourway_ids: set[str],
) -> None:
    motif_ref = panel.get("motif")
    if motif_ref is not None and motif_ref not in motif_ids:
        canonical = _MOTIF_KIND_ALIASES.get(str(motif_ref).lower())
        panel["motif"] = canonical if canonical in motif_ids else None
    colourway_ref = panel.get("colourway")
    if colourway_ref is not None and colourway_ref not in colourway_ids:
        panel["colourway"] = None


def _extract_panels(
    raw: str,
    quote_spans: Sequence[tuple[int, int]],
    claimed_spans: Sequence[tuple[int, int]],
    motifs: Sequence[Mapping[str, Any]],
    colourways: Sequence[Mapping[str, Any]],
) -> tuple[list[dict[str, Any]], list[tuple[int, int]]]:
    panels: list[dict[str, Any]] = []
    spans: list[tuple[int, int]] = []
    used_ids: set[str] = set()
    for start_match in _PANEL_START_RE.finditer(raw):
        if _in_spans(start_match.start(), quote_spans):
            continue
        if _overlaps_spans(start_match.start(), start_match.end(), claimed_spans):
            continue
        cid = start_match.group(1)
        if cid.lower() in _PANEL_ID_STOP_WORDS:
            continue
        panel = _make_panel(cid, "corner")
        end_pos = _parse_panel_options(raw, start_match.end(), panel)
        panels.append(panel)
        used_ids.add(cid)
        span = (start_match.start(), max(end_pos, start_match.end()))
        spans.append(span)
    claimed = list(claimed_spans) + spans
    natural_specs: list[tuple[int, int, str, str]] = []
    for match in _CENTRE_PANEL_RE.finditer(raw):
        if _in_spans(match.start(), quote_spans):
            continue
        if _overlaps_spans(match.start(), match.end(), claimed):
            continue
        natural_specs.append((match.start(), match.end(), "centre", "centre"))
    for match in _GENERIC_PANEL_RE.finditer(raw):
        if _in_spans(match.start(), quote_spans):
            continue
        if _overlaps_spans(match.start(), match.end(), claimed):
            continue
        natural_specs.append((match.start(), match.end(), "panel", "corner"))
    natural_specs.sort()
    for match_start, match_end, base_id, auto in natural_specs:
        if _overlaps_spans(match_start, match_end, claimed):
            continue
        cid = base_id
        suffix = 2
        while cid in used_ids:
            cid = f"{base_id}_{suffix}"
            suffix += 1
        panel = _make_panel(cid, auto)
        end_pos = _parse_panel_options(raw, match_end, panel)
        panels.append(panel)
        used_ids.add(cid)
        span = (match_start, max(end_pos, match_end))
        spans.append(span)
        claimed.append(span)
    motif_ids = {str(item["id"]) for item in motifs}
    colourway_ids = {str(item["id"]) for item in colourways}
    for panel in panels:
        _resolve_panel_refs(panel, motif_ids, colourway_ids)
    return panels, spans


def _explicit_construction_value(
    regex: re.Pattern[str],
    raw: str,
    quote_spans: Sequence[tuple[int, int]],
    *,
    forbidden_prefix: re.Pattern[str] | None = None,
) -> tuple[str | None, tuple[int, int] | None]:
    for match in regex.finditer(raw):
        if _in_spans(match.start(), quote_spans):
            continue
        if forbidden_prefix is not None and forbidden_prefix.search(
            raw[max(0, match.start() - 24) : match.start()]
        ):
            continue
        value = _descriptor_from_match(match)
        if value and value.lower() not in {"and", "with", "the", "a", "an", "construction"}:
            return value, match.span()
    return None, None


def _extract_construction(
    raw: str, quote_spans: Sequence[tuple[int, int]]
) -> tuple[dict[str, Any] | None, list[tuple[int, int]]]:
    spans: list[tuple[int, int]] = []
    finish: str | None = None
    join: str | None = None
    notes: str | None = None
    layers = 1
    finish_prefix = re.compile(
        r"\b(?:twisted|knotted|braided|tasselled|tasseled|fringed?|hemmed?|raw|"
        r"bound|sewn|seamed)\s+$",
        re.I,
    )
    explicit_finish, span = _explicit_construction_value(
        _EXPLICIT_FINISH_RE, raw, quote_spans, forbidden_prefix=finish_prefix
    )
    if explicit_finish is not None and span is not None:
        finish = explicit_finish.lower()
        spans.append(span)
    explicit_join, span = _explicit_construction_value(_EXPLICIT_JOIN_RE, raw, quote_spans)
    if explicit_join is not None and span is not None:
        join = explicit_join.lower()
        spans.append(span)
    explicit_notes, span = _explicit_construction_value(_EXPLICIT_NOTES_RE, raw, quote_spans)
    if explicit_notes is not None and span is not None:
        notes = explicit_notes
        spans.append(span)

    natural_finish_candidates: list[tuple[int, str, tuple[int, int]]] = []
    fringe_match = _first_unquoted(_NATURAL_FRINGE_RE, raw, quote_spans)
    if fringe_match is not None:
        prefix = fringe_match.group(1)
        value = f"{prefix.lower()} fringe" if prefix else "fringe"
        natural_finish_candidates.append((fringe_match.start(), value, fringe_match.span()))
    hem_match = _first_unquoted(_NATURAL_HEM_RE, raw, quote_spans)
    if hem_match is not None:
        prefix = hem_match.group(1)
        value = f"{prefix.lower()} hem" if prefix else "hem"
        natural_finish_candidates.append((hem_match.start(), value, hem_match.span()))
    natural_finish_candidates.sort()
    for _, value, span in natural_finish_candidates:
        spans.append(span)
        if finish is None:
            finish = value
    if finish is None and natural_finish_candidates:
        finish = natural_finish_candidates[0][1]

    seam_match = _first_unquoted(_NATURAL_SEAM_RE, raw, quote_spans)
    if seam_match is not None:
        spans.append(seam_match.span())
        if join is None:
            value = re.sub(r"\s+", " ", seam_match.group(0).strip().lower())
            join = value if value in {"seamed", "seamed ends", "seamed end"} else "seamed"

    lined_match = _first_unquoted(_NATURAL_LINED_RE, raw, quote_spans)
    if lined_match is not None:
        spans.append(lined_match.span())
        if notes is None:
            if lined_match.group(1):
                detail = re.split(
                    r"\s+(?:and|with|for)\s+", lined_match.group(1), maxsplit=1
                )[0]
                notes = f"lined with {detail.strip().lower()}"
            else:
                notes = "lined"

    layer_match = _first_unquoted(_LAYERS_EXPLICIT_RE, raw, quote_spans)
    if layer_match is None:
        layer_match = _first_unquoted(_LAYERS_COUNT_RE, raw, quote_spans)
    if layer_match is not None:
        layers = int(layer_match.group(1))
        spans.append(layer_match.span())
    else:
        word_match = _first_unquoted(_LAYERS_WORD_RE, raw, quote_spans)
        if word_match is not None:
            layers = _LAYER_WORDS[word_match.group(1).lower()]
            spans.append(word_match.span())

    if finish is None and join is None and notes is None and layers == 1:
        return None, spans
    return {
        "finish": finish,
        "join": join,
        "layers": layers,
        "notes": notes,
    }, spans


def _extract_creative(
    raw: str,
) -> tuple[dict[str, Any], list[tuple[int, int]]]:
    quote_spans = _quoted_spans(raw)
    creative: dict[str, Any] = {}
    mask_spans: list[tuple[int, int]] = []
    application = _extract_application(raw, quote_spans)
    if application is not None:
        creative["application"] = application
    physical, physical_spans = _extract_physical(raw, quote_spans)
    if physical is not None:
        creative["physical_dimensions"] = physical
    mask_spans.extend(physical_spans)
    colourways, colourway_spans = _extract_colourways(raw, quote_spans)
    if colourways:
        creative["colourways"] = colourways
    mask_spans.extend(colourway_spans)
    motifs, motif_spans = _extract_motifs(
        raw, quote_spans, claimed_spans=mask_spans
    )
    if motifs:
        creative["motifs"] = motifs
    mask_spans.extend(motif_spans)
    panels, panel_spans = _extract_panels(
        raw,
        quote_spans,
        claimed_spans=mask_spans,
        motifs=motifs,
        colourways=colourways,
    )
    if panels:
        creative["panels"] = panels
    mask_spans.extend(panel_spans)
    construction, construction_spans = _extract_construction(raw, quote_spans)
    if construction is not None:
        creative["construction"] = construction
    mask_spans.extend(construction_spans)
    return creative, mask_spans


def _finalize_creative(candidate: dict[str, Any]) -> None:
    panels = candidate.get("panels")
    if not panels:
        return
    dimensions = candidate.get("dimensions")
    repeat = candidate.get("repeat")
    if isinstance(dimensions, Mapping):
        canvas_w = max(1, int(dimensions.get("warp", 4)))
        canvas_h = max(1, int(dimensions.get("weft", 4)))
    elif isinstance(repeat, Mapping):
        canvas_w = max(1, int(repeat.get("warp", 4)))
        canvas_h = max(1, int(repeat.get("weft", 4)))
    else:
        canvas_w, canvas_h = 4, 4
    default_w = min(4, canvas_w)
    default_h = min(4, canvas_h)
    for panel in panels:
        auto = panel.pop("_auto", "corner")
        raw_region = panel.get("region") or {}
        if auto == "centre":
            default_x = (canvas_w - default_w) // 2
            default_y = (canvas_h - default_h) // 2
        else:
            default_x, default_y = 0, 0
        panel["region"] = {
            "x": int(raw_region.get("x", default_x)),
            "y": int(raw_region.get("y", default_y)),
            "width": int(raw_region.get("width", default_w)),
            "height": int(raw_region.get("height", default_h)),
        }


def _finalized_candidate(candidate: dict[str, Any]) -> dict[str, Any]:
    _finalize_creative(candidate)
    return candidate


def extract_candidate(prompt: str) -> dict[str, Any]:
    """Extract a bounded-vocabulary candidate mapping from a prompt.

    The classic structure/yarn/constraint vocabulary is parsed first in spirit
    (after masking recognized creative spans); the bounded creative extraction
    grammar is documented in the block comment above ``_extract_creative``.
    Creative top-level keys are only present when explicit creative cues were
    recognized.
    """
    if not isinstance(prompt, str):
        raise AdapterError("prompt must be a string")
    raw = prompt.strip()
    candidate = _empty_candidate()
    if not raw:
        candidate["status"] = "clarify"
        candidate["clarifications"] = [
            Clarification(
                question="What weave would you like to design?",
                field="structure",
                reason="The request is empty.",
                candidates=SUPPORTED_STRUCTURES,
            ).to_document()
        ]
        return _finalized_candidate(candidate)

    full_text = raw.lower()
    for term in UNSUPPORTED_TERMS:
        if re.search(rf"\b{re.escape(term)}\b", full_text):
            candidate["status"] = "unsupported"
            candidate["unsupported"] = [
                UnsupportedItem(
                    item=term,
                    reason="requested structure/feature is outside the frozen R1 registry",
                    supported=SUPPORTED_STRUCTURES,
                ).to_document()
            ]
            return _finalized_candidate(candidate)

    creative, mask_spans = _extract_creative(raw)
    if creative:
        candidate.update(creative)
    text = _mask_spans(raw, mask_spans).lower() if mask_spans else full_text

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
        return _finalized_candidate(candidate)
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
        return _finalized_candidate(candidate)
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
                return _finalized_candidate(candidate)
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
                return _finalized_candidate(candidate)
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
                return _finalized_candidate(candidate)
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
            return _finalized_candidate(candidate)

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
    return _finalized_candidate(candidate)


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
