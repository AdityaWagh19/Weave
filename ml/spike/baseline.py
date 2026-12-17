"""Deterministic rule baseline for the P0 DesignSpec extraction spike.

The baseline intentionally uses only regular expressions and the frozen D-11
registry. It gives the model comparison an interpretable floor: a 0.5B model that
cannot beat these rules is not useful for the P6 extraction slot.

Usage:
    python ml/spike/baseline.py
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

SPIKE_DIR = Path(__file__).resolve().parent
BENCHMARK = SPIKE_DIR / "benchmark.jsonl"

SUPPORTED = {
    "plain": None,
    "twill": ("2/2", "2/1", "3/1"),
    "basket": ("2/2",),
    "satin": ("5-end move 2", "8-end move 3"),
    "diamond": None,
    "herringbone": None,
}
UNSUPPORTED_TERMS = (
    "waffle",
    "jacquard",
    "double cloth",
    "broken twill",
    "rib weave",
    "12/4",
)
REPEAT_RE = re.compile(r"(\d+)\s*(?:by|x)\s*(\d+)")
STEP_RE = re.compile(r"step\s*(?:of\s*)?(\d+)")
TWILL_RE = re.compile(r"\b([1-9]\d*)/([1-9]\d*)\b")
BASKET_RE = re.compile(r"\b([1-9]\d*)/([1-9]\d*)\b")
SATIN_END_RE = re.compile(r"\b(\d+)-end\b")
SATIN_MOVE_RE = re.compile(r"move\s*(?:of\s*)?(\d+)")


def _empty() -> dict[str, Any]:
    return {
        "structure": None,
        "variant": None,
        "repeat": None,
        "step": None,
        "direction": None,
        "face": None,
        "status": "clarify",
    }


def extract(prompt: str) -> dict[str, Any]:
    text = prompt.lower()
    spec = _empty()

    if any(term in text for term in UNSUPPORTED_TERMS):
        return {**_empty(), "status": "unsupported"}

    if "plain" in text:
        spec["structure"] = "plain"
    elif "herringbone" in text:
        spec["structure"] = "herringbone"
    elif "diamond" in text:
        spec["structure"] = "diamond"
    elif "satin" in text or "sateen" in text:
        spec["structure"] = "satin"
        ends = SATIN_END_RE.search(text)
        move = SATIN_MOVE_RE.search(text)
        if ends and move:
            variant = f"{int(ends.group(1))}-end move {int(move.group(1))}"
            if variant in SUPPORTED["satin"]:
                spec["variant"] = variant
            else:
                return {**_empty(), "status": "unsupported"}
        if "warp satin" in text:
            spec["face"] = "warp"
        elif "sateen" in text or "weft satin" in text:
            spec["face"] = "weft"
    elif "basket" in text:
        spec["structure"] = "basket"
        match = BASKET_RE.search(text)
        if match:
            variant = f"{int(match.group(1))}/{int(match.group(2))}"
            if variant in SUPPORTED["basket"]:
                spec["variant"] = variant
            else:
                return {**_empty(), "status": "unsupported"}
    elif "twill" in text:
        spec["structure"] = "twill"
        match = TWILL_RE.search(text)
        if match:
            variant = f"{int(match.group(1))}/{int(match.group(2))}"
            if variant in SUPPORTED["twill"]:
                spec["variant"] = variant
            else:
                return {**_empty(), "status": "unsupported"}
        elif "two-up two-down" in text:
            spec["variant"] = "2/2"

    if spec["structure"] is None:
        spec["status"] = "clarify"
        return spec

    repeat = REPEAT_RE.search(text)
    if repeat:
        spec["repeat"] = {
            "warp": int(repeat.group(1)),
            "weft": int(repeat.group(2)),
        }

    if spec["structure"] == "satin" and spec["variant"] is None:
        move = SATIN_MOVE_RE.search(text)
        ends = spec["repeat"]["warp"] if spec["repeat"] else None
        if move and ends in (5, 8):
            variant = f"{ends}-end move {int(move.group(1))}"
            if variant in SUPPORTED["satin"]:
                spec["variant"] = variant

    if spec["structure"] == "satin" and spec["variant"] is None:
        return {**_empty(), "status": "unsupported"}

    step = STEP_RE.search(text)
    if step:
        spec["step"] = int(step.group(1))
    if "left" in text:
        spec["direction"] = "left"
    elif "right" in text:
        spec["direction"] = "right"

    spec["status"] = "ok"
    return spec


def main() -> int:
    rows = [
        json.loads(line)
        for line in BENCHMARK.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    exact = 0
    correct_slots = 0
    total_slots = 0
    failures = []
    for row in rows:
        expected = row["expected"]
        predicted = extract(row["prompt"])
        if predicted == expected:
            exact += 1
        else:
            failures.append(
                {
                    "id": row["id"],
                    "expected": expected,
                    "predicted": predicted,
                }
            )
        correct_slots += sum(predicted[key] == expected[key] for key in expected)
        total_slots += len(expected)
    summary = {
        "cases": len(rows),
        "exact_spec_match": round(exact / len(rows), 4),
        "slot_accuracy": round(correct_slots / total_slots, 4),
        "failures": failures,
    }
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
