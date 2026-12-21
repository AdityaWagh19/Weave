"""Build the deterministic 36-case validation selection subset for P6 checkpoints.

The subset is stratified across supported structures plus clarification and
unsupported cases, and is drawn from the synthetic validation split only. It is
used for checkpoint selection with the frozen evaluation harness; final
diagnostic evaluation uses the separate assistant-authored independent set.

Usage:
    uv run python ml/data_generation/build_selection_subset.py
"""

from __future__ import annotations

import argparse
import json
import random
from pathlib import Path

from weave_domain.canonical import canonical_json, sha256_hex

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_INPUT = REPO_ROOT / "datasets" / "raw" / "p6-synthetic-v9" / "validation.jsonl"
DEFAULT_OUTPUT = (
    REPO_ROOT / "datasets" / "raw" / "p6-synthetic-v9" / "selection-subset.jsonl"
)
DEFAULT_MANIFEST = (
    REPO_ROOT
    / "ml"
    / "data_generation"
    / "manifests"
    / "p6-selection-subset-v9.manifest.json"
)
SEED = 43
SUPPORTED_TARGET = 24
NEGATIVE_TARGET = 6


def build_selection_subset(
    input_path: Path = DEFAULT_INPUT,
    seed: int = SEED,
    supported_target: int = SUPPORTED_TARGET,
    negative_target: int = NEGATIVE_TARGET,
) -> tuple[list[dict[str, object]], dict[str, object]]:
    rows = [
        json.loads(line)
        for line in input_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    if not rows:
        raise SystemExit(f"empty validation dataset: {input_path}")
    if any(row.get("split") != "validation" for row in rows):
        raise SystemExit("selection subset input must contain only validation records")

    rng = random.Random(seed)
    by_status: dict[str, list[dict[str, object]]] = {}
    for row in rows:
        status = str(row["expected_design_spec"]["status"])
        by_status.setdefault(status, []).append(row)

    selected: list[dict[str, object]] = []
    by_structure: dict[str, list[dict[str, object]]] = {}
    for row in by_status.get("ok", []):
        structure = str(row["expected_design_spec"].get("structure"))
        by_structure.setdefault(structure, []).append(row)
    for structure in sorted(by_structure):
        items = list(by_structure[structure])
        rng.shuffle(items)
        selected.append(items[0])

    rest = [
        row
        for row in by_status.get("ok", [])
        if row not in selected
    ]
    rng.shuffle(rest)
    selected.extend(rest[: max(0, supported_target - len(selected))])
    for status in ("clarify", "unsupported"):
        pool = list(by_status.get(status, []))
        rng.shuffle(pool)
        selected.extend(pool[:negative_target])
    rng.shuffle(selected)

    text = "".join(
        json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n" for row in selected
    )
    manifest: dict[str, object] = {
        "manifest_type": "p6_selection_subset_manifest",
        "manifest_version": "1.0",
        "source_file": str(input_path.relative_to(REPO_ROOT)).replace("\\", "/"),
        "seed": seed,
        "targets": {
            "supported": supported_target,
            "clarify": negative_target,
            "unsupported": negative_target,
        },
        "records": len(selected),
        "file_hash": sha256_hex({"text": text}),
    }
    return selected, manifest


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument("--seed", type=int, default=SEED)
    args = parser.parse_args()

    selected, manifest = build_selection_subset(args.input, args.seed)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    text = "".join(
        json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n" for row in selected
    )
    args.output.write_text(text, encoding="utf-8", newline="\n")
    args.manifest.parent.mkdir(parents=True, exist_ok=True)
    args.manifest.write_text(
        canonical_json(manifest) + "\n", encoding="utf-8", newline="\n"
    )
    print(json.dumps(manifest, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
