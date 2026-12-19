"""Convert human-authored/reviewed prompt+candidate JSONL into P6 dataset records.

Input JSONL row fields:
- prompt (required string)
- candidate (required raw DesignSpec candidate mapping; normalized by the gateway)
- author (required human author name)
- reviewer (required when --reviewed is set)
- category, intent, split (required), group_id (optional)
- notes (optional)

The tool never invents human provenance: rows are labeled human-authored only
when the caller/owner supplies author metadata, and human-reviewed only when a
reviewer is supplied. Raw human datasets remain under ignored ``datasets/raw``.

Usage:
    uv run python ml/data_generation/import_human.py \
      --input datasets/raw/human-heldout.raw.jsonl \
      --output datasets/raw/p6-human-v1/heldout_human.jsonl \
      --mode human-authored --split heldout_human
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
for _package in ("domain", "dsl", "compiler", "language"):
    _path = str(REPO_ROOT / "packages" / _package / "src")
    if _path not in sys.path:
        sys.path.insert(0, _path)

from weave_compiler import compile_source  # noqa: E402
from weave_domain.canonical import sha256_hex  # noqa: E402
from weave_language import DesignSpecStatus, emit_dsl, normalize_design_spec  # noqa: E402
from weave_language.model_contract import model_target_from_spec, semantic_projection  # noqa: E402

SCHEMA_VERSION = "1.0"
GRAMMAR_VERSION = "1.0"
VOCABULARY_VERSION = "d11-r1-1.0"


def convert_rows(
    rows: list[dict[str, Any]],
    *,
    mode: str,
    split: str,
    dataset_version: str,
) -> list[dict[str, Any]]:
    if split not in {"train", "validation", "heldout_human"}:
        raise ValueError("split must be train, validation or heldout_human")
    records: list[dict[str, Any]] = []
    for index, row in enumerate(rows, 1):
        prompt = row.get("prompt")
        if not isinstance(prompt, str) or not prompt.strip():
            raise ValueError(f"row {index}: prompt is required")
        candidate = row.get("candidate")
        if not isinstance(candidate, dict):
            raise ValueError(f"row {index}: candidate object is required")
        author = row.get("author")
        if not isinstance(author, str) or not author.strip():
            raise ValueError(f"row {index}: human author name is required")
        reviewer = row.get("reviewer")
        if mode == "human-reviewed":
            if not isinstance(reviewer, str) or not reviewer.strip():
                raise ValueError(f"row {index}: reviewer is required for human-reviewed mode")
        elif mode != "human-authored":
            raise ValueError("mode must be human-authored or human-reviewed")
        try:
            spec = normalize_design_spec(candidate)
        except Exception as error:
            raise ValueError(f"row {index}: invalid candidate: {error}") from error
        if not spec.verify():
            raise ValueError(f"row {index}: normalized DesignSpec failed verification")
        target_dsl = None
        if spec.status == DesignSpecStatus.OK:
            target_dsl = emit_dsl(spec)
            compiled = compile_source(target_dsl)
            if not compiled.ok:
                raise ValueError(f"row {index}: emitted DSL did not compile")
        category = str(row.get("category") or spec.structure or spec.status.value)
        intent = str(row.get("intent") or category)
        group_id = row.get("group_id")
        if not isinstance(group_id, str) or not group_id:
            group_id = "grp_" + sha256_hex(
                {"semantics": semantic_projection(spec), "intent": intent}
            )[:20]
        provenance: dict[str, object] = {
            "author_type": "human",
            "author": author,
            "source": "human_input",
            "synthetic": False,
            "human_authored": mode == "human-authored",
            "human_reviewed": mode == "human-reviewed",
        }
        if mode == "human-reviewed":
            provenance["reviewer"] = reviewer
        if row.get("notes"):
            provenance["notes"] = str(row["notes"])
        records.append(
            {
                "record_id": f"{mode.replace('-', '_')}_{index:04d}",
                "schema_version": SCHEMA_VERSION,
                "dataset_version": dataset_version,
                "prompt": prompt.strip(),
                "expected_design_spec": spec.to_document(),
                "model_target": model_target_from_spec(spec),
                "target_dsl": target_dsl,
                "grammar_version": GRAMMAR_VERSION,
                "vocabulary_version": VOCABULARY_VERSION,
                "source": mode,
                "provenance": provenance,
                "split": split,
                "group_id": group_id,
                "category": category,
                "intent": intent,
                "template_family": "human",
                "prompt_hash": sha256_hex({"prompt": prompt.strip()}),
            }
        )
    return records


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--mode", choices=("human-authored", "human-reviewed"), required=True)
    parser.add_argument("--split", choices=("train", "validation", "heldout_human"), required=True)
    parser.add_argument("--dataset-version", default="p6-human-v1")
    args = parser.parse_args()
    input_path = args.input if args.input.is_absolute() else REPO_ROOT / args.input
    output_path = args.output if args.output.is_absolute() else REPO_ROOT / args.output
    rows = [
        json.loads(line)
        for line in input_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    records = convert_rows(
        rows,
        mode=args.mode,
        split=args.split,
        dataset_version=args.dataset_version,
    )
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        "".join(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n" for row in records),
        encoding="utf-8",
        newline="\n",
    )
    print(json.dumps({"records": len(records), "output": str(output_path)}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
