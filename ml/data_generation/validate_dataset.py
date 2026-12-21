# ruff: noqa: E501
"""Validate P6 dataset records, provenance labels and split leakage (T6.3).

The synthetic generator and independent diagnostic set explicitly mark
``human_authored: false``. This validator enforces that human-authored or
human-reviewed inputs carry explicit human provenance metadata; synthetic data
cannot be relabeled as human evidence by accident.

Usage:
    uv run python ml/data_generation/validate_dataset.py \
      --dataset datasets/raw/p6-synthetic-v1/train.jsonl \
      --dataset datasets/raw/p6-synthetic-v1/validation.jsonl \
      --require-disjoint-groups
    uv run python ml/data_generation/validate_dataset.py \
      --dataset datasets/raw/human-heldout.jsonl --require-human-authored
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from collections import Counter
from collections.abc import Mapping
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
for _package in ("domain", "dsl", "compiler", "patterns", "validation", "drafts", "simulator", "language"):
    _path = str(REPO_ROOT / "packages" / _package / "src")
    if _path not in sys.path:
        sys.path.insert(0, _path)

from weave_compiler import compile_source  # noqa: E402
from weave_domain.canonical import sha256_hex  # noqa: E402
from weave_domain.registry import COLOUR_PALETTE  # noqa: E402
from weave_language import (  # noqa: E402
    CREATIVE_MOTIF_KINDS,
    MAX_MOTIF_DIMENSION,
    MOTIF_EFFECTS,
    DesignSpec,
    DesignSpecStatus,
    emit_dsl,
)
from weave_language.model_contract import (  # noqa: E402
    candidate_roundtrip_matches,
    model_target_from_spec,
    semantic_projection,
)

CREATIVE_FIELDS = (
    "application",
    "physical_dimensions",
    "colourways",
    "motifs",
    "panels",
    "construction",
)
V2_DATASET_VERSIONS = frozenset({"p6-creative-v2", "p6-creative-independent-v1"})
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
UPDATE_PATCH_KEY_RE = re.compile(
    r"^(?:application\.(?:product|use|style)"
    r"|physical_dimensions\.(?:width_cm|length_cm)"
    r"|colourways(?:\.(?:add|remove))?"
    r"|motifs(?:\.(?:add|remove)|\[\d+\]\.(?:effect|kind|direction|cell|period|margin|palette|rows|width|height))"
    r"|panels(?:\.(?:add|remove)|\[\d+\]\.(?:region|tile|label|motif|colourway))"
    r"|construction\.(?:finish|join|layers|notes))$"
)
_CREATIVE_ID_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
_HEX_COLOUR_RE = re.compile(r"^#[0-9a-f]{6}$")
_MOTIF_SYMBOL_RE = re.compile(r"^[A-Za-z0-9._#-]$")
_PALETTE_KEY_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


def _valid_colour(value: object) -> bool:
    return isinstance(value, str) and (
        value in COLOUR_PALETTE or _HEX_COLOUR_RE.fullmatch(value) is not None
    )


def _validate_creative_document(document: object) -> list[str]:
    """Explicit regex/invariant checks for optional creative DesignSpec fields.

    The DesignSpec parser already enforces these contracts; this validator keeps
    the dataset-level audit explicit so synthetic/human records fail with
    actionable messages if creative payloads are tampered with.
    """
    errors: list[str] = []
    if not isinstance(document, Mapping):
        return errors
    if not any(key in document for key in CREATIVE_FIELDS):
        return errors
    application = document.get("application")
    if application is not None:
        if not isinstance(application, Mapping):
            errors.append("application must be an object")
        else:
            product = application.get("product")
            if not isinstance(product, str) or not product.strip():
                errors.append("application.product must be a non-empty string")
            for name in ("use", "style"):
                value = application.get(name)
                if value is not None and (
                    not isinstance(value, str) or not value.strip()
                ):
                    errors.append(
                        f"application.{name} must be a non-empty string or null"
                    )
    physical = document.get("physical_dimensions")
    if physical is not None:
        if not isinstance(physical, Mapping):
            errors.append("physical_dimensions must be an object")
        else:
            for name in ("width_cm", "length_cm"):
                value = physical.get(name)
                if (
                    isinstance(value, bool)
                    or not isinstance(value, int)
                    or not 1 <= value <= 100_000
                ):
                    errors.append(
                        f"physical_dimensions.{name} must be an integer in 1..100000"
                    )

    colourways = document.get("colourways", [])
    colourway_ids: set[str] = set()
    if not isinstance(colourways, list):
        errors.append("colourways must be a list")
    else:
        for index, item in enumerate(colourways):
            if not isinstance(item, Mapping):
                errors.append(f"colourway[{index}] must be an object")
                continue
            colourway_id = item.get("id")
            if (
                not isinstance(colourway_id, str)
                or _CREATIVE_ID_RE.fullmatch(colourway_id) is None
            ):
                errors.append(
                    f"colourway[{index}] id must match regex ^[A-Za-z_][A-Za-z0-9_]*$"
                )
            elif colourway_id in colourway_ids:
                errors.append(f"colourway id {colourway_id!r} is duplicated")
            else:
                colourway_ids.add(colourway_id)
            has_colour = False
            for axis in ("warp", "weft"):
                values = item.get(axis, [])
                if not isinstance(values, list):
                    errors.append(
                        f"colourway {colourway_id!r} {axis} must be a list"
                    )
                    continue
                if values:
                    has_colour = True
                for colour in values:
                    if not _valid_colour(colour):
                        errors.append(
                            f"colourway {colourway_id!r} {axis} colour {colour!r} "
                            "must be a COLOUR_PALETTE key or lowercase #rrggbb"
                        )
            if not has_colour:
                errors.append(
                    f"colourway {colourway_id!r} requires at least one warp/weft colour"
                )

    motifs = document.get("motifs", [])
    motif_ids: set[str] = set()
    if not isinstance(motifs, list):
        errors.append("motifs must be a list")
    else:
        for index, item in enumerate(motifs):
            if not isinstance(item, Mapping):
                errors.append(f"motif[{index}] must be an object")
                continue
            motif_id = item.get("id")
            if not isinstance(motif_id, str) or _CREATIVE_ID_RE.fullmatch(motif_id) is None:
                errors.append(
                    f"motif[{index}] id must match regex ^[A-Za-z_][A-Za-z0-9_]*$"
                )
            elif motif_id in motif_ids:
                errors.append(f"motif id {motif_id!r} is duplicated")
            else:
                motif_ids.add(motif_id)
            kind = item.get("kind")
            if kind not in CREATIVE_MOTIF_KINDS:
                errors.append(f"motif {motif_id!r} has unsupported kind {kind!r}")
            effect = item.get("effect", "invert")
            if effect not in MOTIF_EFFECTS:
                errors.append(f"motif {motif_id!r} has unsupported effect {effect!r}")
            dimensions: dict[str, int] = {}
            for name in ("width", "height"):
                value = item.get(name)
                if (
                    isinstance(value, bool)
                    or not isinstance(value, int)
                    or not 1 <= value <= MAX_MOTIF_DIMENSION
                ):
                    errors.append(
                        f"motif {motif_id!r} {name} must be an integer in "
                        f"1..{MAX_MOTIF_DIMENSION}"
                    )
                else:
                    dimensions[name] = value
            rows = item.get("rows", [])
            if not isinstance(rows, list) or any(
                not isinstance(row, str) for row in rows
            ):
                errors.append(f"motif {motif_id!r} rows must be a list of strings")
                rows_text = ""
            else:
                rows_text = "".join(rows)
                if kind == "grid":
                    if "height" in dimensions and len(rows) != dimensions["height"]:
                        errors.append(
                            f"grid motif {motif_id!r} row count must equal height"
                        )
                    for row in rows:
                        if "width" in dimensions and len(row) != dimensions["width"]:
                            errors.append(
                                f"grid motif {motif_id!r} row length must equal width"
                            )
                        if any(_MOTIF_SYMBOL_RE.fullmatch(ch) is None for ch in row):
                            errors.append(
                                f"grid motif {motif_id!r} contains unsupported symbol"
                            )
                elif rows:
                    errors.append(
                        f"non-grid motif {motif_id!r} must have empty rows"
                    )
            palette = item.get("palette", {})
            if not isinstance(palette, Mapping):
                errors.append(f"motif {motif_id!r} palette must be an object")
            else:
                for symbol, colour in palette.items():
                    if (
                        not isinstance(symbol, str)
                        or _PALETTE_KEY_RE.fullmatch(symbol) is None
                    ):
                        errors.append(
                            f"motif {motif_id!r} palette key {symbol!r} must match "
                            "regex ^[A-Za-z_][A-Za-z0-9_]*$"
                        )
                    elif kind == "grid" and symbol not in rows_text:
                        errors.append(
                            f"grid motif {motif_id!r} palette key {symbol!r} must "
                            "appear in rows"
                        )
                    if not _valid_colour(colour):
                        errors.append(
                            f"motif {motif_id!r} palette colour {colour!r} must be "
                            "a COLOUR_PALETTE key or lowercase #rrggbb"
                        )
            for name in ("cell", "period", "margin"):
                value = item.get(name)
                if value is not None and (
                    isinstance(value, bool)
                    or not isinstance(value, int)
                    or not 1 <= value <= MAX_MOTIF_DIMENSION
                ):
                    errors.append(
                        f"motif {motif_id!r} {name} must be an integer in "
                        f"1..{MAX_MOTIF_DIMENSION}"
                    )
            direction = item.get("direction")
            if direction is not None and direction not in ("vertical", "horizontal"):
                errors.append(
                    f"motif {motif_id!r} direction must be vertical or horizontal"
                )

    panels = document.get("panels", [])
    if not isinstance(panels, list):
        errors.append("panels must be a list")
    else:
        panel_ids: set[str] = set()
        for index, item in enumerate(panels):
            if not isinstance(item, Mapping):
                errors.append(f"panel[{index}] must be an object")
                continue
            panel_id = item.get("id")
            if not isinstance(panel_id, str) or _CREATIVE_ID_RE.fullmatch(panel_id) is None:
                errors.append(
                    f"panel[{index}] id must match regex ^[A-Za-z_][A-Za-z0-9_]*$"
                )
            elif panel_id in panel_ids:
                errors.append(f"panel id {panel_id!r} is duplicated")
            else:
                panel_ids.add(panel_id)
            region = item.get("region")
            if not isinstance(region, Mapping):
                errors.append(f"panel {panel_id!r} region must be an object")
            else:
                for name, minimum in (
                    ("x", 0),
                    ("y", 0),
                    ("width", 1),
                    ("height", 1),
                ):
                    value = region.get(name)
                    if (
                        isinstance(value, bool)
                        or not isinstance(value, int)
                        or not minimum <= value <= MAX_MOTIF_DIMENSION
                    ):
                        errors.append(
                            f"panel {panel_id!r} region.{name} must be an integer "
                            f"in {minimum}..{MAX_MOTIF_DIMENSION}"
                        )
            for ref_name, known in (
                ("motif", motif_ids),
                ("colourway", colourway_ids),
            ):
                reference = item.get(ref_name)
                if reference is None:
                    continue
                if (
                    not isinstance(reference, str)
                    or _CREATIVE_ID_RE.fullmatch(reference) is None
                ):
                    errors.append(
                        f"panel {panel_id!r} {ref_name} must match identifier regex"
                    )
                elif reference not in known:
                    errors.append(
                        f"panel {panel_id!r} references unknown {ref_name} "
                        f"{reference!r}"
                    )
            tile = item.get("tile", True)
            if not isinstance(tile, bool):
                errors.append(f"panel {panel_id!r} tile must be a boolean")
            label = item.get("label")
            if label is not None and (
                not isinstance(label, str) or not label.strip()
            ):
                errors.append(
                    f"panel {panel_id!r} label must be a non-empty string or null"
                )

    construction = document.get("construction")
    if construction is not None:
        if not isinstance(construction, Mapping):
            errors.append("construction must be an object")
        else:
            for name in ("finish", "join", "notes"):
                value = construction.get(name)
                if value is not None and (
                    not isinstance(value, str) or not value.strip()
                ):
                    errors.append(
                        f"construction.{name} must be a non-empty string or null"
                    )
            layers = construction.get("layers", 1)
            if isinstance(layers, bool) or not isinstance(layers, int) or not 1 <= layers <= 8:
                errors.append("construction.layers must be an integer in 1..8")
    return errors

REQUIRED_FIELDS = (
    "record_id",
    "schema_version",
    "dataset_version",
    "prompt",
    "expected_design_spec",
    "model_target",
    "grammar_version",
    "vocabulary_version",
    "source",
    "provenance",
    "split",
    "group_id",
    "category",
    "prompt_hash",
)


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for line_number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError as error:
            raise ValueError(f"{path}:{line_number}: invalid JSON: {error}") from error
        if not isinstance(row, dict):
            raise ValueError(f"{path}:{line_number}: record must be an object")
        rows.append(row)
    return rows


def validate_records(
    rows: list[dict[str, Any]],
    *,
    require_human_authored: bool = False,
    require_human_reviewed: bool = False,
    expected_splits: set[str] | None = None,
) -> dict[str, Any]:
    errors: list[str] = []
    record_ids: set[str] = set()
    prompts: set[str] = set()
    compile_cache: dict[str, bool] = {}
    for index, row in enumerate(rows):
        label = f"record[{index}]"
        missing = [field for field in REQUIRED_FIELDS if field not in row]
        if missing:
            errors.append(f"{label}: missing fields {missing}")
            continue
        record_id = str(row["record_id"])
        label = record_id
        if record_id in record_ids:
            errors.append(f"{label}: duplicate record_id")
        record_ids.add(record_id)
        prompt = row["prompt"]
        if not isinstance(prompt, str) or not prompt.strip():
            errors.append(f"{label}: prompt must be a non-empty string")
        elif prompt in prompts:
            errors.append(f"{label}: duplicate prompt")
        else:
            prompts.add(prompt)
        if row.get("prompt_hash") != sha256_hex({"prompt": prompt}):
            errors.append(f"{label}: prompt_hash mismatch")
        if row.get("schema_version") != "1.0":
            errors.append(f"{label}: unsupported schema_version")
        if expected_splits is not None and row.get("split") not in expected_splits:
            errors.append(f"{label}: unexpected split {row.get('split')!r}")
        if "previous_prompt" in row:
            previous_prompt = row.get("previous_prompt")
            if not isinstance(previous_prompt, str) or not previous_prompt.strip():
                errors.append(f"{label}: previous_prompt must be a non-empty string")
        if "update_patch" in row:
            update_patch = row.get("update_patch")
            if not isinstance(update_patch, dict) or not update_patch:
                errors.append(f"{label}: update_patch must be a non-empty object")
            elif any(not isinstance(key, str) or not key for key in update_patch):
                errors.append(f"{label}: update_patch keys must be non-empty strings")
        provenance = row.get("provenance")
        if not isinstance(provenance, dict):
            errors.append(f"{label}: provenance must be an object")
            provenance = {}
        if require_human_authored:
            if provenance.get("human_authored") is not True:
                errors.append(f"{label}: human_authored must be true")
            if provenance.get("author_type") != "human":
                errors.append(f"{label}: author_type must be 'human'")
            if not isinstance(provenance.get("author"), str) or not provenance.get("author"):
                errors.append(f"{label}: human author identifier is required")
        if require_human_reviewed:
            if provenance.get("human_reviewed") is not True:
                errors.append(f"{label}: human_reviewed must be true")
            if not isinstance(provenance.get("reviewer"), str) or not provenance.get("reviewer"):
                errors.append(f"{label}: human reviewer identifier is required")
        expected_document = row["expected_design_spec"]
        for creative_error in _validate_creative_document(expected_document):
            errors.append(f"{label}: expected_design_spec creative: {creative_error}")
        target_document = row.get("model_target")
        if isinstance(target_document, dict):
            for creative_error in _validate_creative_document(target_document):
                errors.append(f"{label}: model_target creative: {creative_error}")
        try:
            spec = DesignSpec.from_document(expected_document)
        except Exception as error:
            errors.append(f"{label}: invalid expected_design_spec: {error}")
            continue
        if not spec.verify():
            errors.append(f"{label}: expected DesignSpec failed verify()")
        if semantic_projection(spec) != semantics_or_none(row.get("model_target")):
            errors.append(f"{label}: model_target does not roundtrip to expected semantics")
        if not candidate_roundtrip_matches(spec):
            errors.append(f"{label}: candidate_roundtrip_matches failed")
        target_dsl = row.get("target_dsl")
        if spec.status == DesignSpecStatus.OK:
            try:
                emitted = emit_dsl(spec)
            except Exception as error:
                errors.append(f"{label}: emitter failed: {error}")
                continue
            if target_dsl != emitted:
                errors.append(f"{label}: target_dsl does not match canonical emitter")
            if emitted not in compile_cache:
                compile_cache[emitted] = compile_source(emitted).ok
            if not compile_cache[emitted]:
                errors.append(f"{label}: target DSL does not compile")
        elif target_dsl is not None:
            errors.append(f"{label}: non-ok spec must have target_dsl null")
    return {
        "records": len(rows),
        "errors": errors,
        "ok": not errors,
        "counts": {
            "by_split": dict(sorted(Counter(str(r.get("split")) for r in rows).items())),
            "by_source": dict(sorted(Counter(str(r.get("source")) for r in rows).items())),
            "by_category": dict(sorted(Counter(str(r.get("category")) for r in rows).items())),
            "creative_records": sum(
                1
                for r in rows
                if isinstance(r.get("expected_design_spec"), dict)
                and any(
                    key in r["expected_design_spec"] for key in CREATIVE_FIELDS
                )
            ),
            "creative_update_records": sum(
                1 for r in rows if "update_patch" in r
            ),
            "human_authored": sum(
                1
                for r in rows
                if isinstance(r.get("provenance"), dict)
                and r["provenance"].get("human_authored") is True
            ),
            "human_reviewed": sum(
                1
                for r in rows
                if isinstance(r.get("provenance"), dict)
                and r["provenance"].get("human_reviewed") is True
            ),
        },
        "groups": sorted({str(r.get("group_id")) for r in rows}),
        "prompt_hashes": sha256_hex({"prompts": [r.get("prompt") for r in rows]}),
    }


def semantics_or_none(target: object) -> dict[str, object] | None:
    if not isinstance(target, dict):
        return None
    try:
        from weave_language import normalize_design_spec

        return semantic_projection(normalize_design_spec(target))
    except Exception:
        return None


def _creative_fields_in(document: object) -> list[str]:
    if not isinstance(document, Mapping):
        return []
    return [field for field in CREATIVE_FIELDS if field in document]


def validate_v2_records(
    rows: list[dict[str, Any]],
    *,
    require_human_authored: bool = False,
    require_human_reviewed: bool = False,
    expected_splits: set[str] | None = None,
    expected_dataset_version: str | None = None,
    require_disjoint_groups: bool = True,
    require_synthetic_provenance: bool = True,
) -> dict[str, Any]:
    """Strict validation for p6-creative-v2 / independent diagnostic records.

    Extends the legacy validator with canonical expected-spec roundtrip,
    exact model_target/target_dsl equality, creative regex/reference invariants,
    self-contained update metadata, synthetic provenance enforcement, duplicate
    prompt/hash detection, group-disjoint split leakage and group consistency.
    """
    base = validate_records(
        rows,
        require_human_authored=require_human_authored,
        require_human_reviewed=require_human_reviewed,
        expected_splits=expected_splits,
    )
    errors: list[str] = list(base["errors"])
    prompt_hash_seen: set[str] = set()
    group_meta: dict[str, set[tuple[str, str, str]]] = {}
    dataset_versions: set[str] = set()
    unique_specs: set[str] = set()
    update_patch_fields: Counter[str] = Counter()
    by_split_category: dict[str, Counter[str]] = {}
    creative_records = 0
    synthetic_ok_records = 0
    for index, row in enumerate(rows):
        record_id = str(row.get("record_id", f"record[{index}]"))
        label = record_id
        required_missing = [
            field
            for field in REQUIRED_FIELDS
            if field not in row
        ]
        if required_missing:
            continue
        dataset_version = row.get("dataset_version")
        dataset_versions.add(str(dataset_version))
        if not isinstance(dataset_version, str) or not dataset_version.strip():
            errors.append(f"{label}: dataset_version must be a non-empty string")
        elif expected_dataset_version is not None:
            if dataset_version != expected_dataset_version:
                errors.append(
                    f"{label}: dataset_version {dataset_version!r} != expected "
                    f"{expected_dataset_version!r}"
                )
        else:
            if dataset_version not in V2_DATASET_VERSIONS:
                errors.append(f"{label}: unexpected dataset_version {dataset_version!r}")
        prompt = row.get("prompt")
        prompt_hash = row.get("prompt_hash")
        if isinstance(prompt_hash, str):
            if prompt_hash in prompt_hash_seen:
                errors.append(f"{label}: duplicate prompt_hash")
            prompt_hash_seen.add(prompt_hash)
        if "previous_prompt" in row and "update_patch" not in row:
            errors.append(f"{label}: previous_prompt without update_patch")
        if "update_patch" in row and "previous_prompt" not in row:
            errors.append(f"{label}: update_patch without previous_prompt")
        provenance = row.get("provenance")
        if isinstance(provenance, Mapping):
            if require_synthetic_provenance:
                if provenance.get("synthetic") is not True:
                    errors.append(f"{label}: synthetic provenance must be true")
                if provenance.get("human_authored") is not False:
                    errors.append(f"{label}: human_authored must be false")
                if provenance.get("human_reviewed") is not False:
                    errors.append(f"{label}: human_reviewed must be false")
                if (
                    "ai_authored" in provenance
                    and provenance.get("ai_authored") is not True
                ):
                    errors.append(f"{label}: ai_authored must be true when present")
                if provenance.get("acceptance_eligible_human_heldout") not in (None, False):
                    errors.append(
                        f"{label}: acceptance_eligible_human_heldout must be false"
                    )
                if all(
                    (
                        provenance.get("synthetic") is True,
                        provenance.get("human_authored") is False,
                        provenance.get("human_reviewed") is False,
                        provenance.get("acceptance_eligible_human_heldout") in (None, False),
                    )
                ):
                    synthetic_ok_records += 1
        else:
            errors.append(f"{label}: provenance must be an object")

        expected_document = row.get("expected_design_spec")
        category = str(row.get("category", ""))
        creative_fields_expected = _creative_fields_in(expected_document)
        creative_fields_target = _creative_fields_in(row.get("model_target"))
        if creative_fields_expected:
            creative_records += 1
        if category in LEGACY_CATEGORIES or not category.startswith("creative_"):
            if creative_fields_expected or creative_fields_target:
                errors.append(
                    f"{label}: non-creative category {category!r} must omit "
                    f"creative fields {sorted(set(creative_fields_expected + creative_fields_target))}"
                )
        elif category.startswith("creative_") and not creative_fields_expected:
            errors.append(
                f"{label}: creative category {category!r} must contain at "
                "least one creative field"
            )
        try:
            spec = DesignSpec.from_document(expected_document)
        except Exception:
            spec = None
        if spec is not None:
            canonical_document = spec.to_document()
            if expected_document != canonical_document:
                errors.append(
                    f"{label}: expected_design_spec is not the canonical document"
                )
            target_expected = model_target_from_spec(spec)
            if row.get("model_target") != target_expected:
                errors.append(
                    f"{label}: model_target does not equal canonical model target"
                )
            expected_hash = sha256_hex({"semantics": semantic_projection(spec)})
            unique_specs.add(expected_hash)
            # Creative regex/reference invariants on both expected document and target.
            for where, doc in (
                ("expected_design_spec", expected_document),
                ("model_target", row.get("model_target")),
            ):
                for creative_error in _validate_creative_document(doc):
                    errors.append(f"{label}: {where} creative: {creative_error}")
            if isinstance(expected_document, Mapping):
                motif_ids = {
                    str(item.get("id"))
                    for item in expected_document.get("motifs", []) or []
                    if isinstance(item, Mapping)
                }
                colourway_ids = {
                    str(item.get("id"))
                    for item in expected_document.get("colourways", []) or []
                    if isinstance(item, Mapping)
                }
                for panel in expected_document.get("panels", []) or []:
                    if not isinstance(panel, Mapping):
                        continue
                    if (
                        panel.get("motif") is not None
                        and str(panel.get("motif")) not in motif_ids
                    ):
                        errors.append(
                            f"{label}: panel {panel.get('id')!r} references unknown "
                            f"motif {panel.get('motif')!r}"
                        )
                    if (
                        panel.get("colourway") is not None
                        and str(panel.get("colourway")) not in colourway_ids
                    ):
                        errors.append(
                            f"{label}: panel {panel.get('id')!r} references unknown "
                            f"colourway {panel.get('colourway')!r}"
                        )
            if spec.status == DesignSpecStatus.UNSUPPORTED and not spec.unsupported:
                errors.append(f"{label}: unsupported spec has no unsupported item")
            if spec.status == DesignSpecStatus.CLARIFY and not spec.clarifications:
                errors.append(f"{label}: clarify spec has no clarification")

        category = str(row.get("category", ""))
        split = str(row.get("split"))
        group_id = str(row.get("group_id"))
        by_split_category.setdefault(split, Counter())[category] += 1
        if spec is not None:
            group_meta.setdefault(group_id, set()).add(
                (
                    split,
                    category,
                    sha256_hex({"semantics": semantic_projection(spec)}),
                )
            )
        is_update = category == "creative_update"
        has_prev = "previous_prompt" in row
        has_patch = "update_patch" in row
        if is_update:
            if not has_prev or not has_patch:
                errors.append(
                    f"{label}: creative_update requires previous_prompt and update_patch"
                )
            previous_prompt = row.get("previous_prompt")
            update_patch = row.get("update_patch")
            if not isinstance(previous_prompt, str) or not previous_prompt.strip():
                errors.append(
                    f"{label}: creative_update previous_prompt must be non-empty text"
                )
            elif isinstance(prompt, str):
                if previous_prompt.strip() not in prompt:
                    errors.append(
                        f"{label}: update prompt must be self-contained and include "
                        "the previous design description"
                    )
                if len(prompt.strip()) <= len(previous_prompt.strip()) + 20:
                    errors.append(
                        f"{label}: update prompt must include refinement and final design details"
                    )
                if prompt.strip() == previous_prompt.strip():
                    errors.append(f"{label}: update prompt equals previous_prompt")
            if not isinstance(update_patch, dict) or not update_patch:
                errors.append(
                    f"{label}: creative_update update_patch must be a non-empty object"
                )
            else:
                for key in update_patch:
                    update_patch_fields[str(key)] += 1
                    if (
                        not isinstance(key, str)
                        or UPDATE_PATCH_KEY_RE.fullmatch(key) is None
                    ):
                        errors.append(
                            f"{label}: update_patch key {key!r} is not a recognised "
                            "DesignSpec patch field"
                        )
            if row.get("target_dsl") is None:
                errors.append(
                    f"{label}: creative_update must have a compiled ok target_dsl"
                )
        else:
            if has_prev or has_patch:
                errors.append(
                    f"{label}: only creative_update records may carry update metadata"
                )
    leaked: list[str] = []
    if require_disjoint_groups:
        by_group_splits: dict[str, set[str]] = {}
        for row in rows:
            if "group_id" not in row:
                continue
            by_group_splits.setdefault(str(row["group_id"]), set()).add(str(row.get("split")))
        leaked = sorted(
            group_id for group_id, splits in by_group_splits.items() if len(splits) > 1
        )
        for group_id in leaked:
            errors.append(
                f"group {group_id}: appears in multiple splits {sorted(by_group_splits[group_id])}"
            )
    for group_id, metas in sorted(group_meta.items()):
        splits = {meta[0] for meta in metas}
        categories = {meta[1] for meta in metas}
        semantics = {meta[2] for meta in metas}
        if len(splits) > 1:
            errors.append(f"group {group_id}: inconsistent split assignment")
        if len(categories) > 1:
            errors.append(f"group {group_id}: inconsistent category")
        if len(semantics) > 1:
            errors.append(f"group {group_id}: inconsistent semantic target")
    counts = dict(base["counts"])
    counts.update(
        {
            "dataset_versions": sorted(dataset_versions),
            "groups_total": len({str(r.get("group_id")) for r in rows}),
            "unique_specs": len(unique_specs),
            "unique_prompt_hashes": len(prompt_hash_seen),
            "creative_records": creative_records,
            "creative_share": round(creative_records / len(rows), 4) if rows else 0.0,
            "update_patch_fields": dict(sorted(update_patch_fields.items())),
            "by_split_category": {
                split: dict(sorted(counter.items()))
                for split, counter in sorted(by_split_category.items())
            },
            "synthetic_provenance_records": synthetic_ok_records,
        }
    )
    return {
        "validator_type": "p6_dataset_validation_v2",
        "records": len(rows),
        "errors": errors,
        "ok": not errors,
        "counts": counts,
        "groups": sorted(group_meta),
        "prompt_hashes": base["prompt_hashes"],
        "split_groups_leaked": leaked,
        "synthetic_provenance_ok": synthetic_ok_records == len(rows),
    }


def check_independent_disjoint(
    main_rows: list[dict[str, Any]], independent_rows: list[dict[str, Any]]
) -> dict[str, Any]:
    main_prompt_hashes = {str(row.get("prompt_hash")) for row in main_rows}
    ind_prompt_hashes = {str(row.get("prompt_hash")) for row in independent_rows}
    main_prompts = {str(row.get("prompt")) for row in main_rows}
    ind_prompts = {str(row.get("prompt")) for row in independent_rows}
    main_groups = {str(row.get("group_id")) for row in main_rows}
    ind_groups = {str(row.get("group_id")) for row in independent_rows}
    main_record_ids = {str(row.get("record_id")) for row in main_rows}
    ind_record_ids = {str(row.get("record_id")) for row in independent_rows}
    overlap_prompt_hashes = sorted(main_prompt_hashes & ind_prompt_hashes)
    overlap_groups = sorted(main_groups & ind_groups)
    overlap_prompts = main_prompts & ind_prompts
    overlap_record_ids = sorted(main_record_ids & ind_record_ids)
    passed = not (
        overlap_prompt_hashes
        or overlap_groups
        or overlap_prompts
        or overlap_record_ids
    )
    return {
        "passed": passed,
        "main_records": len(main_rows),
        "independent_records": len(independent_rows),
        "overlapping_prompt_hashes": overlap_prompt_hashes,
        "overlapping_prompt_count": len(overlap_prompts),
        "overlapping_groups": overlap_groups,
        "overlapping_record_ids": overlap_record_ids,
    }


def _verify_file_digest(
    path: Path,
    expected_canonical: object,
    expected_sha256: object,
) -> tuple[list[str], dict[str, object]]:
    errors: list[str] = []
    info: dict[str, object] = {"path": str(path), "present": path.exists()}
    if not path.exists():
        return errors, info
    raw = path.read_bytes()
    text = raw.decode("utf-8")
    actual_canonical = sha256_hex({"text": text})
    actual_sha = hashlib.sha256(raw).hexdigest()
    info["canonical_hash"] = actual_canonical
    info["sha256"] = actual_sha
    info["lines"] = len([line for line in text.splitlines() if line.strip()])
    if expected_canonical is not None and actual_canonical != expected_canonical:
        errors.append(
            f"{path}: canonical file hash {actual_canonical} != manifest {expected_canonical}"
        )
    if expected_sha256 is not None and actual_sha != expected_sha256:
        errors.append(f"{path}: raw sha256 {actual_sha} != manifest {expected_sha256}")
    return errors, info


def validate_manifest(
    manifest_path: Path,
    *,
    output_dir: Path | None = None,
    require_files: bool = False,
) -> dict[str, Any]:
    """Verify v2/independent manifest metadata, hashes, counts and provenance."""
    errors: list[str] = []
    checked_files: dict[str, object] = {}
    path = manifest_path if manifest_path.is_absolute() else REPO_ROOT / manifest_path
    if not path.exists():
        return {
            "manifest": str(manifest_path),
            "ok": False,
            "errors": [f"manifest not found: {path}"],
            "checked_files": checked_files,
        }
    try:
        manifest = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as error:
        return {
            "manifest": str(manifest_path),
            "ok": False,
            "errors": [f"invalid manifest JSON: {error}"],
            "checked_files": checked_files,
        }
    if not isinstance(manifest, dict):
        return {
            "manifest": str(manifest_path),
            "ok": False,
            "errors": ["manifest must be a JSON object"],
            "checked_files": checked_files,
        }
    manifest_type = manifest.get("manifest_type")
    provenance = manifest.get("provenance")
    provenance = provenance if isinstance(provenance, dict) else {}
    dataset_version = manifest.get("dataset_version")
    if manifest_type == "p6_independent_creative_diagnostic_manifest":
        if dataset_version != "p6-creative-independent-v1":
            errors.append(
                f"independent manifest dataset_version {dataset_version!r} is unexpected"
            )
        for key in ("synthetic",):
            if manifest.get(key) is not True or provenance.get(key) is not True:
                errors.append(f"independent manifest {key} must be true")
        for key in (
            "human_authored",
            "human_reviewed",
            "acceptance_eligible_human_heldout",
            "diagnostic_only",
        ):
            expected = key == "diagnostic_only"
            if manifest.get(key) is not expected:
                errors.append(f"independent manifest top-level {key} must be {expected}")
            if (
                key != "diagnostic_only" or key in provenance
            ) and provenance.get(key) is not expected:
                errors.append(
                    f"independent manifest provenance.{key} must be {expected}"
                )
        counts = manifest.get("counts")
        if not isinstance(counts, dict) or not isinstance(counts.get("total"), int):
            errors.append("independent manifest counts.total missing")
        output_file = manifest.get("output_file")
        if not isinstance(output_file, str) or not output_file:
            errors.append("independent manifest output_file missing")
        else:
            if output_dir is not None:
                file_path = output_dir / Path(output_file).name
            else:
                file_path = Path(output_file)
                if not file_path.is_absolute():
                    file_path = REPO_ROOT / file_path
            file_errors, info = _verify_file_digest(
                file_path,
                manifest.get("file_hash"),
                manifest.get("file_sha256"),
            )
            errors.extend(file_errors)
            checked_files[str(file_path)] = info
            if not file_path.exists() and require_files:
                errors.append(f"independent output file missing: {file_path}")
            if file_path.exists() and isinstance(counts, dict):
                lines = info.get("lines")
                if isinstance(lines, int) and lines != counts.get("total"):
                    errors.append(
                        f"independent manifest counts.total {counts.get('total')} != "
                        f"file line count {lines}"
                    )
    else:
        if dataset_version not in V2_DATASET_VERSIONS:
            # Legacy manifests keep backwards-compatible validation semantics; only check structure.
            pass
        if dataset_version in V2_DATASET_VERSIONS:
            for key in ("synthetic", "ai_authored"):
                if provenance.get(key) is not True:
                    errors.append(f"manifest provenance.{key} must be true")
            for key in (
                "human_authored",
                "human_reviewed",
                "acceptance_eligible_human_heldout",
            ):
                if provenance.get(key) is not False:
                    errors.append(f"manifest provenance.{key} must be false")
            if manifest_type != "p6_dataset_manifest":
                errors.append(f"unexpected manifest_type {manifest_type!r}")
            counts = manifest.get("counts")
            if not isinstance(counts, dict):
                errors.append("manifest counts missing")
                counts = {}
            else:
                for key in ("total", "train", "validation", "groups_total"):
                    if not isinstance(counts.get(key), int):
                        errors.append(f"manifest counts.{key} missing")
                total = counts.get("total")
                train = counts.get("train")
                val = counts.get("validation")
                if (
                    isinstance(total, int)
                    and isinstance(train, int)
                    and isinstance(val, int)
                    and train + val != total
                ):
                    errors.append("manifest counts train + validation != total")
            split_hashes = manifest.get("split_hashes")
            if not isinstance(split_hashes, dict) or not {
                "train",
                "validation",
            } <= set(split_hashes):
                errors.append("manifest split_hashes missing train/validation")
                split_hashes = {}
            leakage = manifest.get("leakage_check")
            if not isinstance(leakage, dict) or leakage.get("passed") is not True:
                errors.append("manifest leakage_check.passed must be true")
            elif leakage.get("shared_groups"):
                errors.append("manifest leakage_check reports shared groups")
            training_stream = manifest.get("training_stream")
            if not isinstance(training_stream, dict):
                errors.append("manifest training_stream missing")
                training_stream = {}
            else:
                if training_stream.get("all_train_groups_covered") is not True:
                    errors.append("manifest training_stream must cover every train group")
                if not isinstance(training_stream.get("records"), int) or training_stream.get(
                    "records", 0
                ) <= 0:
                    errors.append("manifest training_stream.records must be positive")
            expected_dataset_hash = sha256_hex(
                {
                    "train": split_hashes.get("train"),
                    "validation": split_hashes.get("validation"),
                    "training_stream": training_stream.get("hash"),
                    "dataset_version": dataset_version,
                }
            )
            if manifest.get("dataset_hash") != expected_dataset_hash:
                errors.append(
                    f"manifest dataset_hash mismatch: expected {expected_dataset_hash}"
                )
            file_hashes = manifest.get("file_hashes")
            file_sha256 = manifest.get("file_sha256", {})
            if not isinstance(file_hashes, dict) or not file_hashes:
                errors.append("manifest file_hashes missing")
                file_hashes = {}
            if output_dir is not None:
                out_dir = output_dir
            else:
                declared = manifest.get("output_dir")
                if isinstance(declared, str) and declared:
                    out_dir = REPO_ROOT / declared
                else:
                    out_dir = path.parent
            line_expectations = {
                "train.jsonl": counts.get("train") if isinstance(counts, dict) else None,
                "validation.jsonl": counts.get("validation")
                if isinstance(counts, dict)
                else None,
                "all.jsonl": counts.get("total") if isinstance(counts, dict) else None,
                "train-stream.jsonl": training_stream.get("records")
                if isinstance(training_stream, dict)
                else None,
            }
            for name, expected_hash in file_hashes.items():
                file_path = out_dir / name
                sha_expected = (
                    file_sha256.get(name) if isinstance(file_sha256, dict) else None
                )
                file_errors, info = _verify_file_digest(
                    file_path, expected_hash, sha_expected
                )
                errors.extend(file_errors)
                checked_files[str(file_path)] = info
                if not file_path.exists():
                    if require_files:
                        errors.append(f"manifest output file missing: {file_path}")
                    continue
                if name in line_expectations:
                    expected_lines = line_expectations[name]
                    if (
                        isinstance(expected_lines, int)
                        and info.get("lines") != expected_lines
                    ):
                        errors.append(
                            f"{file_path}: line count {info.get('lines')} != manifest "
                            f"expected {expected_lines}"
                        )
    return {
        "manifest": str(manifest_path),
        "dataset_version": dataset_version,
        "ok": not errors,
        "errors": errors,
        "checked_files": checked_files,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", action="append", type=Path, required=True)
    parser.add_argument("--require-human-authored", action="store_true")
    parser.add_argument("--require-human-reviewed", action="store_true")
    parser.add_argument("--require-disjoint-groups", action="store_true")
    parser.add_argument("--expected-split", action="append", default=None)
    parser.add_argument("--expected-dataset-version", default=None)
    parser.add_argument("--v2", action="store_true", help="force v2 strict validation")
    parser.add_argument(
        "--independent-dataset",
        action="append",
        type=Path,
        default=None,
        help="independent creative diagnostic dataset (validated strictly and checked for overlap)",
    )
    parser.add_argument(
        "--manifest",
        action="append",
        type=Path,
        default=None,
        help="manifest JSON to verify (hashes/counts/provenance)",
    )
    parser.add_argument("--manifest-output-dir", type=Path, default=None)
    parser.add_argument("--require-manifest-files", action="store_true")
    args = parser.parse_args()
    expected_splits = set(args.expected_split) if args.expected_split else None
    all_rows: list[dict[str, Any]] = []
    reports: dict[str, Any] = {}
    for raw_path in args.dataset:
        path = raw_path if raw_path.is_absolute() else REPO_ROOT / raw_path
        rows = load_jsonl(path)
        use_v2 = args.v2 or any(
            str(row.get("dataset_version")) in V2_DATASET_VERSIONS for row in rows
        )
        if use_v2:
            report = validate_v2_records(
                rows,
                require_human_authored=args.require_human_authored,
                require_human_reviewed=args.require_human_reviewed,
                expected_splits=expected_splits,
                expected_dataset_version=args.expected_dataset_version,
            )
        else:
            report = validate_records(
                rows,
                require_human_authored=args.require_human_authored,
                require_human_reviewed=args.require_human_reviewed,
                expected_splits=expected_splits,
            )
        try:
            key = str(path.relative_to(REPO_ROOT))
        except ValueError:
            key = str(path)
        reports[key] = report
        all_rows.extend(rows)
    leaked: list[str] = []
    if args.require_disjoint_groups:
        by_group: dict[str, set[str]] = {}
        for row in all_rows:
            by_group.setdefault(str(row.get("group_id")), set()).add(str(row.get("split")))
        leaked = sorted(group for group, splits in by_group.items() if len(splits) > 1)
    independent_reports: dict[str, Any] = {}
    independent_rows: list[dict[str, Any]] = []
    for raw_path in args.independent_dataset or []:
        path = raw_path if raw_path.is_absolute() else REPO_ROOT / raw_path
        rows = load_jsonl(path)
        report = validate_v2_records(
            rows,
            require_human_authored=args.require_human_authored,
            require_human_reviewed=args.require_human_reviewed,
            expected_splits={"heldout_independent_diagnostic"},
            expected_dataset_version="p6-creative-independent-v1",
        )
        try:
            key = str(path.relative_to(REPO_ROOT))
        except ValueError:
            key = str(path)
        independent_reports[key] = report
        independent_rows.extend(rows)
    overlap_check: dict[str, Any] | None = None
    if args.independent_dataset:
        overlap_check = check_independent_disjoint(all_rows, independent_rows)
    manifest_reports: dict[str, Any] = {}
    for raw_manifest in args.manifest or []:
        manifest_path = raw_manifest if raw_manifest.is_absolute() else REPO_ROOT / raw_manifest
        report = validate_manifest(
            manifest_path,
            output_dir=args.manifest_output_dir,
            require_files=args.require_manifest_files,
        )
        manifest_reports[str(raw_manifest)] = report
    ok = (
        all(report["ok"] for report in reports.values())
        and not leaked
        and all(report["ok"] for report in independent_reports.values())
        and (overlap_check is None or overlap_check["passed"])
        and all(report["ok"] for report in manifest_reports.values())
    )
    output: dict[str, Any] = {
        "validator_type": "p6_dataset_validation",
        "ok": ok,
        "datasets": reports,
        "split_groups_leaked": leaked,
    }
    if independent_reports:
        output["independent_datasets"] = independent_reports
    if overlap_check is not None:
        output["independent_overlap_check"] = overlap_check
    if manifest_reports:
        output["manifests"] = manifest_reports
    print(json.dumps(output, indent=2))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
