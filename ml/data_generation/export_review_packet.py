# ruff: noqa: E501
"""Export a deterministic human-review worksheet from synthetic training prompts.

This does not create human-reviewed evidence. It selects 300 stratified prompts
from the synthetic training split into an ignored raw JSONL with blank reviewer
fields, so the owner/domain reviewer can record decisions and then import the
reviewed rows with provenance via ``import_human.py`` (or an equivalent custom
mapping). The worksheet stays under gitignored ``datasets/raw``.

Usage:
    uv run python ml/data_generation/export_review_packet.py
"""

from __future__ import annotations

import argparse
import json
import random
from collections import defaultdict
from pathlib import Path

from weave_domain.canonical import canonical_json, sha256_hex

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_INPUT = REPO_ROOT / "datasets" / "raw" / "p6-synthetic-v4" / "train.jsonl"
DEFAULT_OUTPUT = (
    REPO_ROOT / "datasets" / "raw" / "p6-review-packet-v1" / "review-worksheet.jsonl"
)
DEFAULT_TARGET = 300
SEED = 20261219


def export_packet(path: Path, output: Path, target: int = DEFAULT_TARGET) -> dict[str, object]:
    rows = [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    rng = random.Random(SEED)
    buckets: dict[str, list[dict[str, object]]] = defaultdict(list)
    for row in rows:
        status = str(row["expected_design_spec"]["status"])
        family = str(row.get("category", "unknown"))
        buckets[f"{status}:{family}"].append(row)
    selected: list[dict[str, object]] = []
    keys = sorted(buckets)
    while len(selected) < target and any(buckets[key] for key in keys):
        for key in keys:
            if len(selected) >= target:
                break
            bucket = buckets[key]
            if not bucket:
                continue
            if not selected or bucket is buckets[key]:
                rng.shuffle(bucket)
            selected.append(bucket.pop())
    worksheet = []
    for index, row in enumerate(selected, 1):
        worksheet.append(
            {
                "packet_id": f"review_{index:04d}",
                "record_id": row["record_id"],
                "dataset_version": row["dataset_version"],
                "prompt": row["prompt"],
                "proposed_candidate": row["model_target"],
                "proposed_expected_status": row["expected_design_spec"]["status"],
                "category": row.get("category"),
                "review_status": "pending_human_review",
                "reviewer_decision": "",
                "reviewer_notes": "",
                "reviewer_name": "",
                "review_date": "",
                "reviewed_candidate": None,
            }
        )
    output.parent.mkdir(parents=True, exist_ok=True)
    text = "".join(
        json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n" for row in worksheet
    )
    output.write_text(text, encoding="utf-8", newline="\n")
    manifest = {
        "packet_type": "p6_human_review_packet",
        "packet_version": "1.0",
        "source_dataset_version": rows[0]["dataset_version"] if rows else None,
        "source_prompt_hashes": sha256_hex(
            {"prompts": [row["prompt"] for row in rows]}
        ),
        "target_records": target,
        "records": len(worksheet),
        "seed": SEED,
        "provenance": {
            "human_reviewed": False,
            "status": "pending_human_review",
            "note": "Worksheet only; not human-reviewed evidence until a human reviewer signs decisions and supplied metadata.",
        },
        "file_hash": sha256_hex({"text": text}),
    }
    manifest_path = output.with_name("review-packet.manifest.json")
    manifest_path.write_text(canonical_json(manifest) + "\n", encoding="utf-8", newline="\n")
    return {"manifest": manifest, "output": str(output), "manifest_path": str(manifest_path)}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--target", type=int, default=DEFAULT_TARGET)
    args = parser.parse_args()
    result = export_packet(args.input, args.output, args.target)
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
