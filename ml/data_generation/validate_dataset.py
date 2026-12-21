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
            if not compile_source(emitted).ok:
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


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", action="append", type=Path, required=True)
    parser.add_argument("--require-human-authored", action="store_true")
    parser.add_argument("--require-human-reviewed", action="store_true")
    parser.add_argument("--require-disjoint-groups", action="store_true")
    parser.add_argument("--expected-split", action="append", default=None)
    args = parser.parse_args()
    expected_splits = set(args.expected_split) if args.expected_split else None
    all_rows: list[dict[str, Any]] = []
    reports: dict[str, Any] = {}
    for raw_path in args.dataset:
        path = raw_path if raw_path.is_absolute() else REPO_ROOT / raw_path
        rows = load_jsonl(path)
        report = validate_records(
            rows,
            require_human_authored=args.require_human_authored,
            require_human_reviewed=args.require_human_reviewed,
            expected_splits=expected_splits,
        )
        reports[str(path.relative_to(REPO_ROOT))] = report
        all_rows.extend(rows)
    leaked: list[str] = []
    if args.require_disjoint_groups:
        by_group: dict[str, set[str]] = {}
        for row in all_rows:
            by_group.setdefault(str(row.get("group_id")), set()).add(str(row.get("split")))
        leaked = sorted(group for group, splits in by_group.items() if len(splits) > 1)
    ok = all(report["ok"] for report in reports.values()) and not leaked
    output = {
        "validator_type": "p6_dataset_validation",
        "ok": ok,
        "datasets": reports,
        "split_groups_leaked": leaked,
    }
    print(json.dumps(output, indent=2))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
