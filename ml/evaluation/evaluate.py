# ruff: noqa: E501
"""Frozen P6 evaluation harness for baseline and local model adapters (T6.8).

Metrics follow D-09 / docs/testing.md:
- DesignSpec schema validity on supported prompts (>= 95%)
- exact normalized DesignSpec match (>= 85%)
- slot precision/recall/F1
- DSL parse/semantic validity (deterministic emitter 100%)
- end-to-end compile success on supported prompts (>= 90%)
- unsupported structure/parameter accepted as supported (hard 0)
- clarification precision (>= 80%) with recall
- p95 end-to-end latency on the reference hardware (<= 8 s 0.5B / <= 15 s 1.5B)
- error analysis by class

The report is honest about dataset provenance: if the evaluated records are not
human-authored held-out records, quality thresholds are diagnostic only and the
A1 acceptance gate cannot pass. No raw prompt text is written into the report.

Usage (from repo root):
    uv run python ml/evaluation/evaluate.py --adapter baseline \
      --dataset datasets/raw/p6-synthetic-v1/validation.jsonl \
      --output ml/evaluation/results/baseline-validation.json

    ml/.venv/Scripts/python.exe ml/evaluation/evaluate.py \
      --adapter local-hf --model Qwen/Qwen2.5-0.5B-Instruct \
      --adapter-path ml/out/p6-qwen05b-lora-v1 \
      --dataset datasets/raw/p6-synthetic-v1/validation.jsonl \
      --output ml/evaluation/results/model-validation.json
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import platform
import statistics
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
for _package in ("domain", "dsl", "compiler", "language"):
    _path = str(REPO_ROOT / "packages" / _package / "src")
    if _path not in sys.path:
        sys.path.insert(0, _path)
_INFERENCE = str(REPO_ROOT / "ml" / "inference")
if _INFERENCE not in sys.path:
    sys.path.insert(0, _INFERENCE)

from weave_compiler import compile_source  # noqa: E402
from weave_domain.canonical import sha256_hex  # noqa: E402
from weave_language import (  # noqa: E402
    BaselineAdapter,
    DesignSpec,
    DesignSpecStatus,
    GatewayOptions,
    LanguageGateway,
    emit_dsl,
)
from weave_language.model_contract import (  # noqa: E402
    MODEL_PROMPT_TEMPLATE_VERSION,
    flatten_slots,
    semantic_json,
)

D09_THRESHOLDS = {
    "schema_validity_min": 0.95,
    "exact_match_min": 0.85,
    "unsupported_hallucinations_max": 0,
    "clarification_precision_min": 0.80,
    "e2e_compile_success_min": 0.90,
    "deterministic_emitter_compile_rate_min": 1.0,
    "latency_p95_s_0_5b_max": 8.0,
    "latency_p95_s_1_5b_max": 15.0,
}
SMALL_MODELS = {"Qwen/Qwen2.5-0.5B-Instruct"}
LARGE_MODELS = {
    "Qwen/Qwen2.5-1.5B-Instruct",
    "HuggingFaceTB/SmolLM2-1.7B-Instruct",
}
CREATIVE_FIELDS = (
    "application",
    "physical_dimensions",
    "colourways",
    "motifs",
    "panels",
    "construction",
)
CREATIVE_NEGATIVE_STATUSES = ("clarify", "unsupported")


def _creative_subset(projection: dict[str, object] | None) -> dict[str, object]:
    if not isinstance(projection, dict):
        return {}
    return {
        key: projection[key]
        for key in CREATIVE_FIELDS
        if key in projection and projection[key] not in (None, [], {})
    }


def _motif_kind_map(projection: dict[str, object] | None) -> dict[str, str]:
    if not isinstance(projection, dict):
        return {}
    motifs = projection.get("motifs")
    result: dict[str, str] = {}
    if isinstance(motifs, list):
        for item in motifs:
            if isinstance(item, dict) and isinstance(item.get("id"), str):
                result[item["id"]] = str(item.get("kind"))
    return result


def _panel_reference_map(
    projection: dict[str, object] | None,
) -> dict[str, tuple[str | None, str | None]]:
    if not isinstance(projection, dict):
        return {}
    panels = projection.get("panels")
    result: dict[str, tuple[str | None, str | None]] = {}
    if isinstance(panels, list):
        for item in panels:
            if not isinstance(item, dict) or not isinstance(item.get("id"), str):
                continue
            motif = item.get("motif") if isinstance(item.get("motif"), str) else None
            colourway = (
                item.get("colourway")
                if isinstance(item.get("colourway"), str)
                else None
            )
            result[item["id"]] = (motif, colourway)
    return result


def _panel_reference_list(
    reference_map: dict[str, tuple[str | None, str | None]],
) -> list[tuple[str, str, str]]:
    references: list[tuple[str, str, str]] = []
    for panel_id, (motif, colourway) in reference_map.items():
        if motif is not None:
            references.append((panel_id, "motif", motif))
        if colourway is not None:
            references.append((panel_id, "colourway", colourway))
    return references


def _new_creative_accumulator() -> dict[str, Any]:
    return {
        "creative_expected_cases": 0,
        "creative_exact_match_cases": 0,
        "fields": {
            key: {
                "expected_cases": 0,
                "presence_matches": 0,
                "exact_matches": 0,
                "false_positives": 0,
            }
            for key in CREATIVE_FIELDS
        },
        "motif_kinds": {
            "cases": 0,
            "matched_cases": 0,
            "expected": 0,
            "matched": 0,
            "by_kind": {},
        },
        "panels": {
            "cases": 0,
            "matched_cases": 0,
            "expected_references": 0,
            "matched_references": 0,
        },
        "status_handling": {
            status: {
                "expected": 0,
                "status_correct": 0,
                "creative_fields_exact": 0,
                "predicted_ok": 0,
            }
            for status in CREATIVE_NEGATIVE_STATUSES
        },
        "updates": {
            "cases": 0,
            "exact_matches": 0,
            "creative_exact_matches": 0,
            "status_correct": 0,
            "previous_prompt_context": 0,
            "patch_fields": Counter(),
        },
        "by_category": Counter(),
    }


def _creative_metrics(
    expected_projection: dict[str, object],
    predicted_projection: dict[str, object] | None,
) -> dict[str, Any]:
    expected_subset = _creative_subset(expected_projection)
    predicted_subset = _creative_subset(predicted_projection)
    expected_kinds = _motif_kind_map(expected_projection)
    predicted_kinds = _motif_kind_map(predicted_projection)
    expected_panels = _panel_reference_map(expected_projection)
    predicted_panels = _panel_reference_map(predicted_projection)
    return {
        "expected_subset": expected_subset,
        "predicted_subset": predicted_subset,
        "expected_creative": bool(expected_subset),
        "creative_exact_match": expected_subset == predicted_subset,
        "expected_kinds": expected_kinds,
        "predicted_kinds": predicted_kinds,
        "motif_kind_match": (
            expected_kinds == predicted_kinds if expected_kinds else None
        ),
        "expected_panels": expected_panels,
        "predicted_panels": predicted_panels,
        "panel_reference_match": (
            expected_panels == predicted_panels if expected_panels else None
        ),
    }


def _update_creative_accumulator(
    accumulator: dict[str, Any],
    *,
    expected_projection: dict[str, object],
    predicted_projection: dict[str, object] | None,
    expected_status: str,
    predicted_status: str,
    exact_match: bool,
    category: str,
    row: dict[str, Any],
) -> None:
    metrics = _creative_metrics(expected_projection, predicted_projection)
    expected_subset = metrics["expected_subset"]
    predicted_subset = metrics["predicted_subset"]
    expected_creative = bool(metrics["expected_creative"])
    if expected_creative:
        accumulator["creative_expected_cases"] += 1
        accumulator["by_category"][category] += 1
        if metrics["creative_exact_match"]:
            accumulator["creative_exact_match_cases"] += 1
    for key in CREATIVE_FIELDS:
        field_stats = accumulator["fields"][key]
        expected_present = key in expected_subset
        predicted_present = key in predicted_subset
        if expected_present:
            field_stats["expected_cases"] += 1
            if predicted_present:
                field_stats["presence_matches"] += 1
                if expected_subset[key] == predicted_subset[key]:
                    field_stats["exact_matches"] += 1
        elif predicted_present:
            field_stats["false_positives"] += 1
    expected_kinds = metrics["expected_kinds"]
    predicted_kinds = metrics["predicted_kinds"]
    if expected_kinds:
        bucket = accumulator["motif_kinds"]
        bucket["cases"] += 1
        if metrics["motif_kind_match"]:
            bucket["matched_cases"] += 1
        for motif_id, kind in expected_kinds.items():
            bucket["expected"] += 1
            by_kind = bucket["by_kind"].setdefault(
                kind, {"expected": 0, "matched": 0}
            )
            by_kind["expected"] += 1
            if predicted_kinds.get(motif_id) == kind:
                bucket["matched"] += 1
                by_kind["matched"] += 1
    expected_panels = metrics["expected_panels"]
    predicted_panels = metrics["predicted_panels"]
    if expected_panels:
        bucket = accumulator["panels"]
        bucket["cases"] += 1
        if metrics["panel_reference_match"]:
            bucket["matched_cases"] += 1
        expected_refs = _panel_reference_list(expected_panels)
        predicted_refs = _panel_reference_list(predicted_panels)
        bucket["expected_references"] += len(expected_refs)
        for reference in expected_refs:
            if reference in predicted_refs:
                bucket["matched_references"] += 1
    if expected_creative and expected_status in CREATIVE_NEGATIVE_STATUSES:
        status_bucket = accumulator["status_handling"][expected_status]
        status_bucket["expected"] += 1
        if predicted_status == expected_status:
            status_bucket["status_correct"] += 1
        if metrics["creative_exact_match"]:
            status_bucket["creative_fields_exact"] += 1
        if expected_status == "unsupported" and predicted_status == "ok":
            status_bucket["predicted_ok"] += 1
    update_patch = row.get("update_patch")
    is_update = (isinstance(update_patch, dict) and bool(update_patch)) or (
        category == "creative_update"
    )
    if is_update:
        bucket = accumulator["updates"]
        bucket["cases"] += 1
        if exact_match:
            bucket["exact_matches"] += 1
        if metrics["creative_exact_match"]:
            bucket["creative_exact_matches"] += 1
        if predicted_status == expected_status:
            bucket["status_correct"] += 1
        previous_prompt = row.get("previous_prompt")
        if isinstance(previous_prompt, str) and previous_prompt.strip():
            bucket["previous_prompt_context"] += 1
        if isinstance(update_patch, dict):
            for key in update_patch:
                bucket["patch_fields"][str(key)] += 1


def _creative_case_fields(
    expected_projection: dict[str, object],
    predicted_projection: dict[str, object] | None,
    *,
    expected_status: str,
    predicted_status: str,
    row: dict[str, Any],
) -> dict[str, Any]:
    metrics = _creative_metrics(expected_projection, predicted_projection)
    expected_subset = metrics["expected_subset"]
    negative_creative = bool(metrics["expected_creative"]) and (
        expected_status in CREATIVE_NEGATIVE_STATUSES
    )
    update_patch = row.get("update_patch")
    update_fields = (
        sorted(str(key) for key in update_patch)
        if isinstance(update_patch, dict)
        else []
    )
    previous_prompt = row.get("previous_prompt")
    return {
        "creative_expected": bool(metrics["expected_creative"]),
        "creative_exact_match": bool(metrics["creative_exact_match"]),
        "creative_expected_fields": sorted(expected_subset),
        "creative_predicted_fields": sorted(metrics["predicted_subset"]),
        "motif_kind_match": metrics["motif_kind_match"],
        "panel_reference_match": metrics["panel_reference_match"],
        "creative_status_handled": (
            predicted_status == expected_status if negative_creative else None
        ),
        "creative_fields_retained": (
            bool(metrics["creative_exact_match"]) if negative_creative else None
        ),
        "update_patch_fields": update_fields,
        "has_previous_prompt": (
            isinstance(previous_prompt, str) and bool(previous_prompt.strip())
        ),
    }


def _summarize_creative(accumulator: dict[str, Any]) -> dict[str, Any]:
    creative_cases = accumulator["creative_expected_cases"]
    exact_matches = accumulator["creative_exact_match_cases"]
    fields: dict[str, Any] = {}
    for key, stats in accumulator["fields"].items():
        expected = stats["expected_cases"]
        presence = stats["presence_matches"]
        exact = stats["exact_matches"]
        fields[key] = {
            "expected_cases": expected,
            "presence_matches": presence,
            "presence_rate": round(presence / expected, 4) if expected else 0.0,
            "exact_matches": exact,
            "exact_match_rate": round(exact / expected, 4) if expected else 0.0,
            "false_positives": stats["false_positives"],
        }
    motif = accumulator["motif_kinds"]
    motif_by_kind = {
        kind: {
            "expected": stats["expected"],
            "matched": stats["matched"],
            "rate": (
                round(stats["matched"] / stats["expected"], 4)
                if stats["expected"]
                else 0.0
            ),
        }
        for kind, stats in sorted(motif["by_kind"].items())
    }
    panels = accumulator["panels"]
    status_handling: dict[str, Any] = {}
    for status in CREATIVE_NEGATIVE_STATUSES:
        stats = accumulator["status_handling"][status]
        expected = stats["expected"]
        status_handling[status] = {
            **stats,
            "status_accuracy": (
                round(stats["status_correct"] / expected, 4) if expected else 0.0
            ),
            "creative_fields_exact_rate": (
                round(stats["creative_fields_exact"] / expected, 4)
                if expected
                else 0.0
            ),
        }
    updates = accumulator["updates"]
    update_cases = updates["cases"]
    return {
        "creative_expected_cases": creative_cases,
        "creative_exact_match_cases": exact_matches,
        "creative_field_exact_match_rate": (
            round(exact_matches / creative_cases, 4) if creative_cases else 0.0
        ),
        "creative_cases_by_category": dict(
            sorted(accumulator["by_category"].items())
        ),
        "creative_fields": fields,
        "motif_kind_accuracy": {
            "cases": motif["cases"],
            "matched_cases": motif["matched_cases"],
            "case_rate": (
                round(motif["matched_cases"] / motif["cases"], 4)
                if motif["cases"]
                else 0.0
            ),
            "expected_motifs": motif["expected"],
            "matched_motifs": motif["matched"],
            "motif_rate": (
                round(motif["matched"] / motif["expected"], 4)
                if motif["expected"]
                else 0.0
            ),
            "by_kind": motif_by_kind,
        },
        "panel_reference_accuracy": {
            "cases": panels["cases"],
            "matched_cases": panels["matched_cases"],
            "case_rate": (
                round(panels["matched_cases"] / panels["cases"], 4)
                if panels["cases"]
                else 0.0
            ),
            "expected_references": panels["expected_references"],
            "matched_references": panels["matched_references"],
            "reference_rate": (
                round(
                    panels["matched_references"] / panels["expected_references"],
                    4,
                )
                if panels["expected_references"]
                else 0.0
            ),
        },
        "creative_status_handling": status_handling,
        "updates": {
            "cases": update_cases,
            "exact_matches": updates["exact_matches"],
            "exact_match_rate": (
                round(updates["exact_matches"] / update_cases, 4)
                if update_cases
                else 0.0
            ),
            "creative_exact_matches": updates["creative_exact_matches"],
            "creative_exact_match_rate": (
                round(updates["creative_exact_matches"] / update_cases, 4)
                if update_cases
                else 0.0
            ),
            "status_correct": updates["status_correct"],
            "previous_prompt_context": updates["previous_prompt_context"],
            "patch_field_distribution": {
                key: value
                for key, value in sorted(updates["patch_fields"].items())
            },
        },
    }


def _dataset_identity(rows: list[dict[str, Any]]) -> str:
    return sha256_hex(
        {
            "record_ids": [row.get("record_id") for row in rows],
            "prompt_hashes": [row.get("prompt_hash") for row in rows],
        }
    )


def _serialize_creative_accumulator(accumulator: dict[str, Any]) -> dict[str, Any]:
    serialized = {
        key: value
        for key, value in accumulator.items()
        if key not in {"updates", "by_category"}
    }
    updates = dict(accumulator["updates"])
    updates["patch_fields"] = dict(updates.get("patch_fields", {}))
    serialized["updates"] = updates
    serialized["by_category"] = dict(accumulator.get("by_category", {}))
    return serialized


def _restore_creative_accumulator(data: dict[str, Any]) -> dict[str, Any]:
    accumulator = json.loads(json.dumps(data))
    accumulator.setdefault("updates", {})
    accumulator["updates"]["patch_fields"] = Counter(
        accumulator["updates"].get("patch_fields", {})
    )
    accumulator["by_category"] = Counter(accumulator.get("by_category", {}))
    return accumulator


def _load_dataset(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for line_number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError as error:
            raise SystemExit(f"{path}:{line_number}: invalid JSON: {error}") from error
        for key in ("record_id", "prompt", "expected_design_spec", "split"):
            if key not in row:
                raise SystemExit(f"{path}:{line_number}: missing {key!r}")
        rows.append(row)
    return rows


def _p95(values: list[float]) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    index = max(0, min(len(ordered) - 1, math.ceil(0.95 * len(ordered)) - 1))
    return ordered[index]


def _precision_recall_f1(predicted: dict[str, object], expected: dict[str, object]) -> tuple[int, int, int]:
    """Return (correct, predicted_count, expected_count) over leaf slots."""
    pred_slots = flatten_slots(predicted)
    exp_slots = flatten_slots(expected)
    correct = sum(
        1 for key, value in pred_slots.items() if key in exp_slots and exp_slots[key] == value
    )
    return correct, len(pred_slots), len(exp_slots)


def _ratios(correct: int, predicted: int, expected: int) -> dict[str, float | int]:
    precision = correct / predicted if predicted else (1.0 if expected == 0 else 0.0)
    recall = correct / expected if expected else (1.0 if predicted == 0 else 0.0)
    f1 = (
        2 * precision * recall / (precision + recall)
        if (precision + recall) > 0
        else 0.0
    )
    return {
        "correct": correct,
        "predicted": predicted,
        "expected": expected,
        "precision": round(precision, 4),
        "recall": round(recall, 4),
        "f1": round(f1, 4),
    }


def _aggregate(cases: list[dict[str, Any]]) -> dict[str, Any]:
    total = len(cases)
    supported = [case for case in cases if case["expected_status"] == "ok"]
    unsupported = [case for case in cases if case["expected_status"] == "unsupported"]
    clarify_expected = [case for case in cases if case["expected_status"] == "clarify"]
    predicted_clarify = [case for case in cases if case["predicted_status"] == "clarify"]
    clarify_tp = sum(
        1
        for case in clarify_expected
        if case["predicted_status"] == "clarify"
    )
    schema_valid_supported = sum(1 for case in supported if case["schema_valid"])
    exact_supported = sum(1 for case in supported if case["exact_match"])
    compile_supported = sum(1 for case in supported if case["end_to_end_compile"])
    unsupported_hallucinations = sum(
        1 for case in unsupported if case["predicted_status"] == "ok"
    )
    slot_totals = {"correct": 0, "predicted": 0, "expected": 0}
    for case in supported:
        correct, predicted, expected = case["_slots"]
        slot_totals["correct"] += correct
        slot_totals["predicted"] += predicted
        slot_totals["expected"] += expected
    latencies = [case["latency_s"] for case in cases]
    model_latencies = [case["model_latency_s"] for case in cases if case["model_latency_s"] is not None]
    repair_counts = Counter(case["repair_attempts"] for case in cases)
    status_confusion: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    for case in cases:
        status_confusion[case["expected_status"]][case["predicted_status"]] += 1
    mismatch_prefixes: Counter[str] = Counter()
    for case in cases:
        if case["exact_match"]:
            continue
        for path in case.get("mismatch_slots", []):
            head = path.split(".", 1)[0].split("[", 1)[0]
            mismatch_prefixes[head] += 1
    return {
        "cases": total,
        "top_mismatch_fields": dict(mismatch_prefixes.most_common(12)),
        "supported_cases": len(supported),
        "creative_cases": sum(
            1 for case in cases if case.get("creative_expected")
        ),
        "creative_exact_matches": sum(
            1
            for case in cases
            if case.get("creative_expected") and case.get("creative_exact_match")
        ),
        "update_cases": sum(
            1
            for case in cases
            if case.get("update_patch_fields")
            or case.get("category") == "creative_update"
        ),
        "clarify_expected_cases": len(clarify_expected),
        "unsupported_cases": len(unsupported),
        "schema_validity_supported": round(
            schema_valid_supported / len(supported), 4
        )
        if supported
        else 0.0,
        "exact_match_supported": round(exact_supported / len(supported), 4)
        if supported
        else 0.0,
        "exact_match_all": round(sum(1 for case in cases if case["exact_match"]) / total, 4)
        if total
        else 0.0,
        "slot_prf_supported": _ratios(
            slot_totals["correct"], slot_totals["predicted"], slot_totals["expected"]
        ),
        "dsl_syntax_validity_supported": round(
            sum(1 for case in supported if case["dsl_syntax_valid"]) / len(supported), 4
        )
        if supported
        else 0.0,
        "dsl_semantic_validity_supported": round(
            sum(1 for case in supported if case["dsl_semantic_valid"]) / len(supported), 4
        )
        if supported
        else 0.0,
        "end_to_end_compile_success_supported": round(
            compile_supported / len(supported), 4
        )
        if supported
        else 0.0,
        "unsupported_cases_count": len(unsupported),
        "unsupported_hallucinations": unsupported_hallucinations,
        "unsupported_hallucination_rate": round(
            unsupported_hallucinations / len(unsupported), 4
        )
        if unsupported
        else 0.0,
        "clarification_precision": round(
            clarify_tp / len(predicted_clarify), 4
        )
        if predicted_clarify
        else 1.0,
        "clarification_recall": round(
            clarify_tp / len(clarify_expected), 4
        )
        if clarify_expected
        else 1.0,
        "latency_mean_s": round(statistics.mean(latencies), 3) if latencies else 0.0,
        "latency_p95_s": round(_p95(latencies), 3),
        "model_latency_mean_s": round(statistics.mean(model_latencies), 3)
        if model_latencies
        else None,
        "model_latency_p95_s": round(_p95(model_latencies), 3)
        if model_latencies
        else None,
        "repair_attempts_distribution": {
            str(key): value for key, value in sorted(repair_counts.items())
        },
        "status_confusion": {
            expected: dict(sorted(values.items()))
            for expected, values in sorted(status_confusion.items())
        },
        "repair_success_cases": sum(
            1
            for case in cases
            if case["repair_attempts"] > 0 and case["exact_match"]
        ),
    }


def _deterministic_emitter_validation(rows: list[dict[str, Any]]) -> dict[str, Any]:
    ok_count = 0
    compile_count = 0
    failures: list[dict[str, str]] = []
    for row in rows:
        expected = DesignSpec.from_document(row["expected_design_spec"])
        if expected.status != DesignSpecStatus.OK:
            continue
        ok_count += 1
        try:
            source = emit_dsl(expected)
            compiled = compile_source(source)
            if compiled.ok:
                compile_count += 1
            else:
                failures.append(
                    {
                        "record_id": row["record_id"],
                        "error": "; ".join(
                            diagnostic.code.value
                            for diagnostic in compiled.report.diagnostics
                        ),
                    }
                )
        except Exception as error:
            failures.append({"record_id": row["record_id"], "error": str(error)})
    return {
        "ok_specs": ok_count,
        "compiled": compile_count,
        "rate": round(compile_count / ok_count, 4) if ok_count else 1.0,
        "failures": failures[:20],
    }


def _load_frontend_prompts(
    path: Path,
) -> tuple[dict[str, dict[str, Any]], dict[str, Any], str]:
    if not path.is_file():
        raise SystemExit(f"frontend prompts file not found: {path}")
    raw = path.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    try:
        payload = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise SystemExit(f"invalid frontend prompts JSON: {error}") from error
    if not isinstance(payload, dict) or payload.get("schema_version") != 1:
        raise SystemExit("frontend prompts schema_version must be 1")
    records = payload.get("records")
    if not isinstance(records, list):
        raise SystemExit("frontend prompts records must be a list")
    mapping: dict[str, dict[str, Any]] = {}
    for record in records:
        if not isinstance(record, dict):
            raise SystemExit("frontend prompt record must be an object")
        record_id = record.get("record_id")
        normalized_prompt = record.get("normalized_prompt")
        if not isinstance(record_id, str) or not record_id:
            raise SystemExit("frontend prompt record lacks record_id")
        if not isinstance(normalized_prompt, str) or not normalized_prompt.strip():
            raise SystemExit(f"frontend prompt {record_id!r} lacks normalized_prompt")
        mapping[record_id] = record
    meta = {
        "schema_version": int(payload["schema_version"]),
        "frontend_prompt_version": str(payload.get("frontend_prompt_version", "")),
        "model": str(payload.get("model", "")),
    }
    if payload.get("router_version"):
        meta["router_version"] = str(payload["router_version"])
    return mapping, meta, digest


def _make_adapter(args: argparse.Namespace) -> tuple[Any, dict[str, Any]]:
    if args.adapter == "baseline":
        adapter = BaselineAdapter()
        meta = {
            "adapter_type": "baseline",
            "model": "weave-baseline",
            "adapter_path": None,
            "adapter_info": adapter.info.to_document(),
        }
        return adapter, meta
    from local_hf_adapter import LocalHFAdapter, LocalModelConfig

    config = LocalModelConfig(
        model_id=args.model,
        adapter_path=args.adapter_path,
        adapter_version=args.adapter_version,
        device=args.device,
        dtype=args.dtype,
        load_in_4bit=args.load_in_4bit,
        local_files_only=True,
        max_new_tokens=args.max_new_tokens,
        enable_model_dsl=False,
    )
    adapter = LocalHFAdapter(config)
    if torch_available():
        import torch

        torch.cuda.reset_peak_memory_stats()
    load_start = time.perf_counter()
    adapter.load()
    load_seconds = time.perf_counter() - load_start
    meta = {
        "adapter_type": "local-hf",
        "model": config.model_id,
        "adapter_path": config.adapter_path,
        "adapter_info": adapter.info.to_document(),
        "load_seconds": round(load_seconds, 3),
        "include_examples": config.include_examples,
        "model_dsl_enabled": False,
    }
    if torch_available():
        import torch

        meta["peak_vram_gb"] = round(torch.cuda.max_memory_allocated() / 1e9, 3)
        meta["reserved_vram_gb"] = round(torch.cuda.max_memory_reserved() / 1e9, 3)
    return adapter, meta


def torch_available() -> bool:
    try:
        import torch

        return bool(torch.cuda.is_available())
    except ImportError:
        return False


def evaluate(args: argparse.Namespace) -> dict[str, Any]:
    dataset_path = Path(args.dataset)
    if not dataset_path.is_absolute():
        dataset_path = REPO_ROOT / dataset_path
    rows = _load_dataset(dataset_path)
    if args.limit:
        rows = rows[: args.limit]
    if not rows:
        raise SystemExit("dataset is empty")
    timeout_seconds = float(getattr(args, "timeout_seconds", 180.0))
    if timeout_seconds <= 0:
        raise SystemExit("timeout_seconds must be positive")
    frontend_cases: dict[str, dict[str, Any]] = {}
    frontend_meta: dict[str, Any] | None = None
    frontend_file_sha: str | None = None
    frontend_path_value = getattr(args, "frontend_prompts", None)
    if frontend_path_value is not None:
        frontend_path = Path(str(frontend_path_value))
        if not frontend_path.is_absolute():
            frontend_path = REPO_ROOT / frontend_path
        frontend_cases, frontend_meta, frontend_file_sha = _load_frontend_prompts(
            frontend_path
        )
        missing_frontend = [
            str(row.get("record_id"))
            for row in rows
            if str(row.get("record_id")) not in frontend_cases
        ]
        if missing_frontend:
            raise SystemExit(
                "frontend prompts missing record ids: "
                + ", ".join(missing_frontend[:5])
            )
        frontend_meta["source_path"] = (
            str(frontend_path.relative_to(REPO_ROOT))
            if frontend_path.is_relative_to(REPO_ROOT)
            else str(frontend_path)
        )
        frontend_meta["file_sha256"] = frontend_file_sha
    eval_started = time.perf_counter()
    print(
        json.dumps(
            {
                "evaluation_start": {
                    "adapter": args.adapter,
                    "rows": len(rows),
                    "max_new_tokens": args.max_new_tokens,
                    "dtype": args.dtype,
                    "load_in_4bit": args.load_in_4bit,
                    "timeout_seconds": timeout_seconds,
                }
            }
        ),
        flush=True,
    )
    adapter, adapter_meta = _make_adapter(args)
    print(
        json.dumps(
            {
                "evaluation_ready": {
                    "load_seconds": adapter_meta.get("load_seconds"),
                    "rows": len(rows),
                    "adapter": args.adapter,
                    "max_new_tokens": args.max_new_tokens,
                }
            }
        ),
        flush=True,
    )
    gateway = LanguageGateway(GatewayOptions(timeout_seconds=timeout_seconds))
    deterministic = _deterministic_emitter_validation(rows)
    creative_accumulator = _new_creative_accumulator()
    dataset_identity = _dataset_identity(rows)
    partial_path_value = getattr(args, "save_state", None)
    partial_path = Path(str(partial_path_value)) if partial_path_value else None
    eval_elapsed_before = 0.0
    start_index = 0
    cases: list[dict[str, Any]] = []
    resume_path_value = getattr(args, "resume_state", None)
    if resume_path_value:
        resume_path = Path(str(resume_path_value))
        if not resume_path.is_file():
            raise SystemExit(f"evaluation resume state not found: {resume_path}")
        payload = json.loads(resume_path.read_text(encoding="utf-8"))
        if payload.get("dataset_identity") != dataset_identity:
            raise SystemExit("evaluation resume state does not match dataset")
        if int(payload.get("total_rows", -1)) != len(rows):
            raise SystemExit("evaluation resume state row count does not match")
        if int(payload.get("max_new_tokens", -1)) != int(args.max_new_tokens):
            raise SystemExit("evaluation resume state max_new_tokens does not match")
        if "timeout_seconds" not in payload or abs(
            float(payload.get("timeout_seconds", 0.0)) - timeout_seconds
        ) > 1e-9:
            raise SystemExit("evaluation resume state timeout_seconds does not match")
        if payload.get("frontend_file_sha256") != frontend_file_sha:
            raise SystemExit("evaluation resume state frontend prompts do not match")
        start_index = int(payload.get("next_index", 0))
        loaded_cases = list(payload.get("cases", []))
        if start_index < 0 or start_index > len(rows) or len(loaded_cases) != start_index:
            raise SystemExit("evaluation resume state is inconsistent")
        cases = loaded_cases
        creative_accumulator = _restore_creative_accumulator(
            payload["creative_accumulator"]
        )
        eval_elapsed_before = float(payload.get("elapsed_s", 0.0))
        print(
            json.dumps(
                {
                    "evaluation_resumed": {
                        "completed": start_index,
                        "rows": len(rows),
                        "elapsed_before_s": round(eval_elapsed_before, 2),
                    }
                }
            ),
            flush=True,
        )

    def _eval_elapsed() -> float:
        return eval_elapsed_before + (time.perf_counter() - eval_started)

    def _save_partial(completed: int) -> None:
        if partial_path is None:
            return
        payload = {
            "schema_version": 1,
            "dataset_identity": dataset_identity,
            "total_rows": len(rows),
            "max_new_tokens": int(args.max_new_tokens),
            "timeout_seconds": timeout_seconds,
            "frontend_file_sha256": frontend_file_sha,
            "next_index": completed,
            "cases": cases,
            "creative_accumulator": _serialize_creative_accumulator(
                creative_accumulator
            ),
            "elapsed_s": _eval_elapsed(),
        }
        partial_path.parent.mkdir(parents=True, exist_ok=True)
        temp_path = partial_path.with_name(partial_path.name + ".tmp")
        temp_path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
        temp_path.replace(partial_path)

    for index, row in enumerate(rows, 1):
        if index <= start_index:
            continue
        record_id = str(row["record_id"])
        frontend_case = frontend_cases.get(record_id)
        adapter_prompt = row["prompt"]
        frontend_latency_s = 0.0
        frontend_case_fields: dict[str, Any] = {}
        if frontend_case is not None:
            adapter_prompt = str(
                frontend_case.get("normalized_prompt") or row["prompt"]
            )
            try:
                frontend_latency_s = max(
                    0.0,
                    float(frontend_case.get("frontend_latency_s", 0.0) or 0.0),
                )
            except (TypeError, ValueError):
                frontend_latency_s = 0.0
            frontend_case_fields = {
                "frontend_guardrail_status": frontend_case.get(
                    "guardrail_status"
                ),
                "frontend_status_hint": frontend_case.get("status_hint"),
                "frontend_latency_s": round(frontend_latency_s, 4),
            }
        expected = DesignSpec.from_document(row["expected_design_spec"])
        expected_projection = json.loads(semantic_json(expected))
        update_context: dict[str, object] = {}
        if isinstance(row.get("previous_prompt"), str) and row["previous_prompt"].strip():
            update_context["previous_prompt"] = row["previous_prompt"]
        if isinstance(row.get("update_patch"), dict):
            update_context["update_patch"] = row["update_patch"]
        started = time.perf_counter()
        try:
            result = gateway.interpret_and_compile(
                adapter_prompt, adapter, context=update_context or None
            )
        except Exception as error:
            category = row.get("category", "unknown")
            exception_creative_fields = _creative_case_fields(
                expected_projection,
                None,
                expected_status=expected.status.value,
                predicted_status="error",
                row=row,
            )
            _update_creative_accumulator(
                creative_accumulator,
                expected_projection=expected_projection,
                predicted_projection=None,
                expected_status=expected.status.value,
                predicted_status="error",
                exact_match=False,
                category=str(category),
                row=row,
            )
            cases.append(
                {
                    "record_id": row["record_id"],
                    "category": category,
                    "expected_status": expected.status.value,
                    "predicted_status": "error",
                    "schema_valid": False,
                    "exact_match": False,
                    "dsl_syntax_valid": False,
                    "dsl_semantic_valid": False,
                    "end_to_end_compile": False,
                    "repair_attempts": 0,
                    "latency_s": round(
                        time.perf_counter() - started + frontend_latency_s, 4
                    ),
                    "model_latency_s": None,
                    "error_codes": ["HARNESS_EXCEPTION"],
                    "error_message": f"{type(error).__name__}: {error}",
                    "_slots": (
                        0,
                        0,
                        len(flatten_slots(expected_projection)),
                    ),
                    "expected_hash": sha256_hex(expected_projection),
                    "predicted_hash": None,
                    **exception_creative_fields,
                    **frontend_case_fields,
                }
            )
            _save_partial(index)
            continue
        latency = time.perf_counter() - started + frontend_latency_s
        predicted = result.design_spec
        predicted_status = predicted.status.value if predicted is not None else "error"
        schema_valid = predicted is not None
        exact = (
            predicted is not None
            and semantic_json(predicted) == semantic_json(expected)
        )
        expected_slots = flatten_slots(expected_projection)
        predicted_projection = (
            json.loads(semantic_json(predicted)) if predicted is not None else {}
        )
        predicted_slots = flatten_slots(predicted_projection)
        mismatch_slots = sorted(
            key
            for key in set(expected_slots) | set(predicted_slots)
            if expected_slots.get(key) != predicted_slots.get(key)
        )
        correct, pred_count, exp_count = _precision_recall_f1(
            predicted_slots, expected_slots
        )
        compile_ok = bool(result.ok and result.compile_result is not None and result.compile_result.ok)
        dsl_source_present = result.dsl_source is not None
        dsl_syntax = bool(dsl_source_present and result.compile_result is not None)
        dsl_semantic = bool(dsl_syntax and result.compile_result is not None and result.compile_result.ok)
        creative_fields = _creative_case_fields(
            expected_projection,
            predicted_projection if predicted is not None else None,
            expected_status=expected.status.value,
            predicted_status=predicted_status,
            row=row,
        )
        _update_creative_accumulator(
            creative_accumulator,
            expected_projection=expected_projection,
            predicted_projection=predicted_projection if predicted is not None else None,
            expected_status=expected.status.value,
            predicted_status=predicted_status,
            exact_match=exact,
            category=str(row.get("category", "unknown")),
            row=row,
        )
        case = {
            "record_id": row["record_id"],
            "category": row.get("category", "unknown"),
            "expected_status": expected.status.value,
            "predicted_status": predicted_status,
            "predicted_structure": predicted.structure if predicted is not None else None,
            "predicted_variant": predicted.variant if predicted is not None else None,
            "mismatch_slots": mismatch_slots[:20],
            "schema_valid": schema_valid,
            "exact_match": exact,
            "dsl_syntax_valid": dsl_syntax,
            "dsl_semantic_valid": dsl_semantic,
            "end_to_end_compile": compile_ok,
            "repair_attempts": result.repair_attempts,
            "latency_s": round(latency, 4),
            "model_latency_s": (
                round(result.model_run.latency_ms / 1000.0, 4)
                if result.model_run is not None
                else None
            ),
            "model_run_id": result.model_run.run_id if result.model_run is not None else None,
            "error_codes": list(result.error_codes),
            "_slots": (correct, pred_count, exp_count),
            "expected_hash": sha256_hex(expected_projection),
            "predicted_hash": (
                sha256_hex(predicted_projection)
                if predicted is not None
                else None
            ),
            **creative_fields,
            **frontend_case_fields,
        }
        cases.append(case)
        _save_partial(index)
        if index % 25 == 0 or index == len(rows):
            eval_elapsed = _eval_elapsed()
            rate = index / eval_elapsed if eval_elapsed > 0 else 0.0
            eval_eta = (len(rows) - index) / rate if rate > 0 else 0.0
            print(
                f"[{index}/{len(rows)}] elapsed={eval_elapsed:.1f}s "
                f"eta={eval_eta:.1f}s {args.adapter} exact="
                f"{sum(1 for c in cases if c['exact_match'])}/{len(cases)} "
                f"latency_p95={_p95([c['latency_s'] for c in cases]):.2f}s",
                flush=True,
            )

    print(
        json.dumps(
            {
                "evaluation_complete": {
                    "cases": len(cases),
                    "elapsed_s": round(_eval_elapsed(), 2),
                }
            }
        ),
        flush=True,
    )
    overall = _aggregate(cases)
    by_category: dict[str, Any] = {}
    categories = sorted({case["category"] for case in cases})
    for category in categories:
        subset = [case for case in cases if case["category"] == category]
        by_category[category] = _aggregate(subset)
    for case in cases:
        case.pop("_slots", None)
    creative_diagnostics = _summarize_creative(creative_accumulator)

    human_authored = sum(
        1
        for row in rows
        if isinstance(row.get("provenance"), dict)
        and row["provenance"].get("human_authored") is True
    )
    human_reviewed = sum(
        1
        for row in rows
        if isinstance(row.get("provenance"), dict)
        and row["provenance"].get("human_reviewed") is True
    )
    acceptance_eligible = human_authored == len(rows)
    creative_rows = sum(
        1
        for row in rows
        if isinstance(row.get("expected_design_spec"), dict)
        and any(
            key in row["expected_design_spec"] for key in CREATIVE_FIELDS
        )
    )
    creative_categories = sorted(
        {
            str(row.get("category", "unknown"))
            for row in rows
            if isinstance(row.get("expected_design_spec"), dict)
            and any(
                key in row["expected_design_spec"] for key in CREATIVE_FIELDS
            )
        }
    )

    model_name = adapter_meta["model"]
    frontend_report: dict[str, Any] | None = None
    if frontend_meta is not None:
        status_counts = Counter(
            str(case.get("frontend_guardrail_status", "unknown"))
            for case in cases
        )
        frontend_report = {
            **frontend_meta,
            "effective_prompt_hashes": sha256_hex(
                {
                    "prompts": [
                        str(
                            frontend_cases[str(row["record_id"])][
                                "normalized_prompt"
                            ]
                        )
                        for row in rows
                    ]
                }
            ),
            "guardrail_status_counts": dict(sorted(status_counts.items())),
            "used_original_prompt_cases": sum(
                count
                for status, count in status_counts.items()
                if status != "ok"
            ),
        }
    latency_limit = (
        D09_THRESHOLDS["latency_p95_s_0_5b_max"]
        if model_name in SMALL_MODELS
        else D09_THRESHOLDS["latency_p95_s_1_5b_max"]
        if model_name in LARGE_MODELS
        else None
    )
    latency_ok = (
        overall["latency_p95_s"] <= latency_limit
        if latency_limit is not None and adapter_meta["adapter_type"] != "baseline"
        else True
    )
    gates = {
        "schema_validity": overall["schema_validity_supported"]
        >= D09_THRESHOLDS["schema_validity_min"],
        "exact_match": overall["exact_match_supported"] >= D09_THRESHOLDS["exact_match_min"],
        "unsupported_hallucinations": overall["unsupported_hallucinations"]
        <= D09_THRESHOLDS["unsupported_hallucinations_max"],
        "clarification_precision": overall["clarification_precision"]
        >= D09_THRESHOLDS["clarification_precision_min"],
        "end_to_end_compile": overall["end_to_end_compile_success_supported"]
        >= D09_THRESHOLDS["e2e_compile_success_min"],
        "deterministic_emitter_compile": deterministic["rate"]
        >= D09_THRESHOLDS["deterministic_emitter_compile_rate_min"],
        "latency_p95": latency_ok,
    }
    quality_thresholds_met = all(gates.values())
    report = {
        "report_type": "p6_evaluation",
        "report_version": "1.0",
        "generated_by": "ml/evaluation/evaluate.py",
        "dataset": {
            "path": (
                str(dataset_path.relative_to(REPO_ROOT))
                if dataset_path.is_relative_to(REPO_ROOT)
                else str(dataset_path)
            ),
            "records": len(rows),
            "split_counts": dict(sorted(Counter(str(r["split"]) for r in rows).items())),
            "dataset_versions": sorted(
                {str(r.get("dataset_version", "unknown")) for r in rows}
            ),
            "human_authored_records": human_authored,
            "human_reviewed_records": human_reviewed,
            "acceptance_eligible_human_heldout": acceptance_eligible,
            "creative_records": creative_rows,
            "creative_categories": creative_categories,
            "prompt_hashes": sha256_hex({"prompts": [r["prompt"] for r in rows]}),
        },
        "adapter": adapter_meta,
        "evaluation_controls": {"timeout_seconds": timeout_seconds},
        "prompt_template_version": MODEL_PROMPT_TEMPLATE_VERSION,
        "environment": {
            "platform": platform.platform(),
            "python": platform.python_version(),
        },
        "deterministic_emitter": deterministic,
        "metrics": overall,
        "creative_diagnostics": creative_diagnostics,
        "by_category": by_category,
        "gates": {
            "thresholds": D09_THRESHOLDS,
            "checks": gates,
            "quality_thresholds_met": quality_thresholds_met,
            "latency_limit_s": latency_limit,
            "latency_applicable": latency_limit is not None
            and adapter_meta["adapter_type"] != "baseline",
            "acceptance_eligible_human_heldout": acceptance_eligible,
            "a1_acceptance_status": (
                "pass"
                if quality_thresholds_met and acceptance_eligible
                else "diagnostic_only_not_human_heldout"
                if quality_thresholds_met
                else "fail"
            ),
        },
        "limitations": [
            "Threshold results on synthetic validation/independent sets are diagnostic only and cannot satisfy the human-authored held-out D-09/A1 gate.",
            "Creative-specific diagnostics (field exact match, motif kind, panel references, creative clarify/unsupported handling and update refinement) are diagnostic breakdowns only and do not alter D-09 thresholds or acceptance eligibility.",
            "Latency was measured on this reference workstation with the recorded model/decoding config; load time is excluded from per-prompt latency.",
            "Raw prompt text is not stored in the report; only hashes and record IDs are recorded.",
        ],
        "cases": cases,
    }
    if frontend_report is not None:
        report["frontend"] = frontend_report
        report["limitations"].append(
            "Front-end normalization latency was measured on the host during "
            "preprocessing and added to per-case end-to-end latency; the "
            "front-end model/prompt artifact is identified by file SHA-256."
        )
    if torch_available() and adapter_meta["adapter_type"] == "local-hf":
        import torch

        report["adapter"]["peak_vram_gb"] = round(
            torch.cuda.max_memory_allocated() / 1e9, 3
        )
        report["adapter"]["reserved_vram_gb"] = round(
            torch.cuda.max_memory_reserved() / 1e9, 3
        )
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--adapter", required=True, choices=("baseline", "local-hf"))
    parser.add_argument("--dataset", required=True, type=Path)
    parser.add_argument("--frontend-prompts", type=Path, default=None)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--model", default="Qwen/Qwen2.5-0.5B-Instruct")
    parser.add_argument("--adapter-path", default=None)
    parser.add_argument("--adapter-version", default=None)
    parser.add_argument("--device", default="auto", choices=("auto", "cuda", "cpu"))
    parser.add_argument("--dtype", default="float16")
    parser.add_argument("--load-in-4bit", action="store_true")
    parser.add_argument("--max-new-tokens", type=int, default=192)
    parser.add_argument("--timeout-seconds", type=float, default=180.0)
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--resume-state", type=Path, default=None)
    parser.add_argument("--save-state", type=Path, default=None)
    args = parser.parse_args()
    report = evaluate(args)
    output = args.output
    if not output.is_absolute():
        output = REPO_ROOT / output
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    summary = {
        "dataset": report["dataset"],
        "adapter": report["adapter"],
        "metrics": report["metrics"],
        "gates": report["gates"],
        "deterministic_emitter": report["deterministic_emitter"],
    }
    if "frontend" in report:
        summary["frontend"] = report["frontend"]
    print(json.dumps(summary, indent=2))
    print(f"wrote {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
