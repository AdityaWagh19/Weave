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
    adapter, adapter_meta = _make_adapter(args)
    gateway = LanguageGateway()
    deterministic = _deterministic_emitter_validation(rows)

    cases: list[dict[str, Any]] = []
    for index, row in enumerate(rows, 1):
        expected = DesignSpec.from_document(row["expected_design_spec"])
        started = time.perf_counter()
        try:
            result = gateway.interpret_and_compile(row["prompt"], adapter)
        except Exception as error:
            cases.append(
                {
                    "record_id": row["record_id"],
                    "category": row.get("category", "unknown"),
                    "expected_status": expected.status.value,
                    "predicted_status": "error",
                    "schema_valid": False,
                    "exact_match": False,
                    "dsl_syntax_valid": False,
                    "dsl_semantic_valid": False,
                    "end_to_end_compile": False,
                    "repair_attempts": 0,
                    "latency_s": round(time.perf_counter() - started, 4),
                    "model_latency_s": None,
                    "error_codes": ["HARNESS_EXCEPTION"],
                    "error_message": f"{type(error).__name__}: {error}",
                    "_slots": (0, 0, len(flatten_slots(json.loads(semantic_json(expected))))),
                    "expected_hash": sha256_hex(json.loads(semantic_json(expected))),
                    "predicted_hash": None,
                }
            )
            continue
        latency = time.perf_counter() - started
        predicted = result.design_spec
        predicted_status = predicted.status.value if predicted is not None else "error"
        schema_valid = predicted is not None
        exact = (
            predicted is not None
            and semantic_json(predicted) == semantic_json(expected)
        )
        expected_projection = json.loads(semantic_json(expected))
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
            "expected_hash": sha256_hex(json.loads(semantic_json(expected))),
            "predicted_hash": (
                sha256_hex(json.loads(semantic_json(predicted)))
                if predicted is not None
                else None
            ),
        }
        cases.append(case)
        if index % 25 == 0 or index == len(rows):
            print(
                f"[{index}/{len(rows)}] {args.adapter} exact="
                f"{sum(1 for c in cases if c['exact_match'])}/{len(cases)} "
                f"latency_p95={_p95([c['latency_s'] for c in cases]):.2f}s",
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

    model_name = adapter_meta["model"]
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
            "prompt_hashes": sha256_hex({"prompts": [r["prompt"] for r in rows]}),
        },
        "adapter": adapter_meta,
        "prompt_template_version": MODEL_PROMPT_TEMPLATE_VERSION,
        "environment": {
            "platform": platform.platform(),
            "python": platform.python_version(),
        },
        "deterministic_emitter": deterministic,
        "metrics": overall,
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
            "Latency was measured on this reference workstation with the recorded model/decoding config; load time is excluded from per-prompt latency.",
            "Raw prompt text is not stored in the report; only hashes and record IDs are recorded.",
        ],
        "cases": cases,
    }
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
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--model", default="Qwen/Qwen2.5-0.5B-Instruct")
    parser.add_argument("--adapter-path", default=None)
    parser.add_argument("--adapter-version", default=None)
    parser.add_argument("--device", default="auto", choices=("auto", "cuda", "cpu"))
    parser.add_argument("--dtype", default="float16")
    parser.add_argument("--load-in-4bit", action="store_true")
    parser.add_argument("--max-new-tokens", type=int, default=192)
    parser.add_argument("--limit", type=int, default=0)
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
    print(json.dumps(summary, indent=2))
    print(f"wrote {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
