"""Build the deterministic targeted training curriculum used for P6 v10.

The full ``p6-synthetic-v9`` training split is grouped and balanced across
categories, but a compact local-compute curriculum still needs to cover the
failure modes that matter for D-09: status/clarification/unsupported behaviour,
yarn systems (material/colour/density), constraints and dimensions, plus clean
structure-only positives. This script deterministically selects that mix from
the synthetic train split only (never validation or diagnostic data).

Usage:
    uv run python ml/data_generation/build_curriculum.py
"""

from __future__ import annotations

import argparse
import json
import random
from collections import Counter, defaultdict
from collections.abc import Callable
from pathlib import Path

from weave_domain.canonical import canonical_json, sha256_hex

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_INPUT = REPO_ROOT / "datasets" / "raw" / "p6-synthetic-v9" / "train.jsonl"
DEFAULT_OUTPUT = (
    REPO_ROOT / "datasets" / "raw" / "p6-synthetic-v9" / "phase-v10-train.jsonl"
)
DEFAULT_MANIFEST = (
    REPO_ROOT
    / "ml"
    / "data_generation"
    / "manifests"
    / "p6-curriculum-v10.manifest.json"
)
SEED = 20261220
QUOTAS: tuple[tuple[str, int], ...] = (
    ("clean", 250),
    ("yarn_only", 200),
    ("constraints_only", 180),
    ("both", 80),
    ("yarn_dims", 40),
    ("dims_only", 30),
)


def _stratum(row: dict[str, object]) -> str:
    target = row["model_target"]
    assert isinstance(target, dict)
    yarn = bool(target.get("yarn_systems"))
    constraints = bool(target.get("constraints"))
    dimensions = bool(target.get("dimensions"))
    if yarn and constraints:
        return "both"
    if yarn and dimensions:
        return "yarn_dims"
    if yarn:
        return "yarn_only"
    if constraints:
        return "constraints_only"
    if dimensions:
        return "dims_only"
    return "clean"


def _yarn_signature(row: dict[str, object]) -> tuple[str, ...]:
    target = row["model_target"]
    assert isinstance(target, dict)
    systems = target.get("yarn_systems")
    if not isinstance(systems, dict):
        return ()
    keys = [
        str(key)
        for system in systems.values()
        if isinstance(system, dict)
        for key in system
    ]
    return tuple(sorted(keys))


def _constraint_signature(row: dict[str, object]) -> tuple[str, ...]:
    target = row["model_target"]
    assert isinstance(target, dict)
    constraints = target.get("constraints")
    if not isinstance(constraints, dict):
        return ()
    return tuple(sorted(str(key) for key in constraints))


def _sample_stratified(
    pool: list[dict[str, object]],
    quota: int,
    key_fn: Callable[[dict[str, object]], object],
    seed: int,
) -> list[dict[str, object]]:
    rng = random.Random(seed)
    groups: dict[object, list[dict[str, object]]] = defaultdict(list)
    for row in pool:
        groups[key_fn(row)].append(row)
    for group in groups.values():
        rng.shuffle(group)
    keys = sorted(groups)
    selected: list[dict[str, object]] = []
    while len(selected) < quota and any(groups[key] for key in keys):
        for key in keys:
            if len(selected) >= quota:
                break
            if groups[key]:
                selected.append(groups[key].pop())
    return selected


def build_curriculum(
    input_path: Path = DEFAULT_INPUT,
    seed: int = SEED,
) -> tuple[list[dict[str, object]], dict[str, object]]:
    rows = [
        json.loads(line)
        for line in input_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    if not rows:
        raise SystemExit(f"empty training dataset: {input_path}")
    if any(row.get("split") != "train" for row in rows):
        raise SystemExit("curriculum input must contain only train-split records")

    negatives = [
        row for row in rows if row["expected_design_spec"]["status"] != "ok"
    ]
    positives = [row for row in rows if row["expected_design_spec"]["status"] == "ok"]
    selected: list[dict[str, object]] = list(negatives)

    for index, (stratum, quota) in enumerate(QUOTAS):
        pool = [row for row in positives if _stratum(row) == stratum]
        if stratum in ("yarn_only", "yarn_dims"):
            picked = _sample_stratified(
                pool,
                quota,
                lambda row: (
                    str(row["category"]),
                    _yarn_signature(row),
                ),
                seed + index,
            )
        elif stratum == "constraints_only":
            picked = _sample_stratified(
                pool,
                quota,
                lambda row: (
                    _constraint_signature(row),
                    str(row["category"]),
                ),
                seed + index,
            )
        else:
            picked = _sample_stratified(
                pool,
                quota,
                lambda row: str(row["category"]),
                seed + index,
            )
        selected.extend(picked)

    rng = random.Random(seed)
    rng.shuffle(selected)
    text = "".join(
        json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n" for row in selected
    )
    manifest: dict[str, object] = {
        "manifest_type": "p6_training_curriculum_manifest",
        "manifest_version": "1.0",
        "source_dataset_version": rows[0].get("dataset_version"),
        "source_file": str(input_path.relative_to(REPO_ROOT)).replace("\\", "/"),
        "seed": seed,
        "selection": {
            "all_negative_records": len(negatives),
            "positive_quotas": dict(QUOTAS),
        },
        "records": len(selected),
        "counts": {
            "by_status": dict(
                sorted(
                    Counter(
                        str(row["expected_design_spec"]["status"]) for row in selected
                    ).items()
                )
            ),
            "by_category": dict(
                sorted(Counter(str(row["category"]) for row in selected).items())
            ),
        },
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

    selected, manifest = build_curriculum(args.input, args.seed)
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
