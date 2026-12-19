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
import sys
from collections import Counter
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
for _package in ("domain", "dsl", "compiler", "patterns", "validation", "drafts", "simulator", "language"):
    _path = str(REPO_ROOT / "packages" / _package / "src")
    if _path not in sys.path:
        sys.path.insert(0, _path)

from weave_compiler import compile_source  # noqa: E402
from weave_domain.canonical import sha256_hex  # noqa: E402
from weave_language import DesignSpec, DesignSpecStatus, emit_dsl  # noqa: E402
from weave_language.model_contract import (  # noqa: E402
    candidate_roundtrip_matches,
    semantic_projection,
)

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
        try:
            spec = DesignSpec.from_document(row["expected_design_spec"])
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
