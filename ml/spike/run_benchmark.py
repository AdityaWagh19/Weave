"""P0 model feasibility benchmark for the WEAVE DesignSpec extraction spike.

This is a bounded feasibility test, not the P6 dataset or evaluator. It loads one
candidate model, runs the hand-authored prompt set with a fixed prompt and greedy
decoding, validates the JSON, and records latency/memory. Run it locally only.

Usage:
    python ml/spike/run_benchmark.py --model Qwen/Qwen2.5-0.5B-Instruct
    python ml/spike/run_benchmark.py --model Qwen/Qwen2.5-1.5B-Instruct --device cuda
    python ml/spike/run_benchmark.py --model HuggingFaceTB/SmolLM2-1.7B-Instruct --device cpu
"""

from __future__ import annotations

import argparse
import json
import os
import re
import statistics
import sys
import time
from pathlib import Path
from typing import Any

SPIKE_DIR = Path(__file__).resolve().parent
DEFAULT_BENCHMARK = SPIKE_DIR / "benchmark.jsonl"
DEFAULT_RESULTS = SPIKE_DIR / "results"

SYSTEM_PROMPT = """You extract weaving design specifications from user requests.
Return exactly one JSON object and nothing else, with these keys:
- "structure": one of "plain", "twill", "basket", "satin", "diamond", "herringbone", or null
- "variant": a string such as "2/2", "2/1", "3/1", "5-end move 2", "8-end move 3", or null
- "repeat": {"warp": integer, "weft": integer} or null
- "step": integer or null
- "direction": "left", "right", or null
- "face": "warp", "weft", or null
- "status": "ok", "clarify", or "unsupported"

Rules:
1. If the request identifies a supported structure, set status to "ok". Copy only values
   that the request states or directly implies; unstated values are null. Do not fill defaults.
2. If no supported structure can be identified, set status to "clarify" and set every
   other field to null.
3. If the request names a structure outside the supported list, set status to "unsupported"
   and set every other field to null.
4. Only these structure families and variants are supported: plain; twill 2/2, 2/1, 3/1;
   basket 2/2; satin 5-end move 2 and 8-end move 3 (and the sateen complement);
   diamond; herringbone.
5. "step" is only the stated step value; never infer it from the twill counts. R1 twill is
   step 1 unless the request says otherwise.
6. "variant" is only a stated or directly implied variant such as "2/2" for "two-up
   two-down" or "5-end move 2" for a 5-end satin. Never derive it from the repeat size.
7. "face" is only "warp" or "weft" for satin or sateen. For every other structure it is null.
8. "status" must be exactly "ok", "clarify" or "unsupported". Never output another status."""

FEW_SHOT: tuple[tuple[str, dict[str, object]], ...] = (
    (
        "A plain weave, 3 by 3.",
        {
            "structure": "plain",
            "variant": None,
            "repeat": {"warp": 3, "weft": 3},
            "step": None,
            "direction": None,
            "face": None,
            "status": "ok",
        },
    ),
    (
        "A 3/1 twill, 6 by 6, step 1.",
        {
            "structure": "twill",
            "variant": "3/1",
            "repeat": {"warp": 6, "weft": 6},
            "step": 1,
            "direction": None,
            "face": None,
            "status": "ok",
        },
    ),
    (
        "A 5-end warp satin, move 2.",
        {
            "structure": "satin",
            "variant": "5-end move 2",
            "repeat": None,
            "step": None,
            "direction": None,
            "face": "warp",
            "status": "ok",
        },
    ),
    (
        "Make me something nice.",
        {
            "structure": None,
            "variant": None,
            "repeat": None,
            "step": None,
            "direction": None,
            "face": None,
            "status": "clarify",
        },
    ),
    (
        "Waffle weave.",
        {
            "structure": None,
            "variant": None,
            "repeat": None,
            "step": None,
            "direction": None,
            "face": None,
            "status": "unsupported",
        },
    ),
)

SCHEMA_KEYS = ("structure", "variant", "repeat", "step", "direction", "face", "status")
STRUCTURES = {"plain", "twill", "basket", "satin", "diamond", "herringbone", None}
STATUSES = {"ok", "clarify", "unsupported"}


def _load_benchmark(path: Path) -> list[dict[str, Any]]:
    rows = []
    for line_number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError as error:
            raise SystemExit(f"{path}:{line_number}: invalid JSON: {error}") from error
        for key in ("id", "category", "prompt", "expected"):
            if key not in row:
                raise SystemExit(f"{path}:{line_number}: missing {key!r}")
        rows.append(row)
    return rows


def _extract_json(text: str) -> Any:
    """Extract the first balanced JSON object from model text."""
    text = text.strip()
    text = re.sub(r"^```(?:json)?\s*", "", text)
    text = re.sub(r"\s*```$", "", text)
    start = text.find("{")
    if start < 0:
        return None
    depth = 0
    in_string = False
    escaped = False
    for index in range(start, len(text)):
        char = text[index]
        if in_string:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                in_string = False
            continue
        if char == '"':
            in_string = True
        elif char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                try:
                    return json.loads(text[start : index + 1])
                except json.JSONDecodeError:
                    return None
    return None


def _validate(value: Any) -> tuple[bool, str]:
    if not isinstance(value, dict):
        return False, "not an object"
    if set(value) != set(SCHEMA_KEYS):
        missing = sorted(set(SCHEMA_KEYS) - set(value))
        extra = sorted(set(value) - set(SCHEMA_KEYS))
        return False, f"keys missing={missing} extra={extra}"
    structure = value["structure"]
    if structure not in STRUCTURES:
        return False, "invalid structure"
    variant = value["variant"]
    if variant is not None and (not isinstance(variant, str) or len(variant) > 32):
        return False, "invalid variant"
    repeat = value["repeat"]
    if repeat is not None:
        if not isinstance(repeat, dict) or set(repeat) != {"warp", "weft"}:
            return False, "invalid repeat object"
        for axis in ("warp", "weft"):
            amount = repeat[axis]
            if not isinstance(amount, int) or isinstance(amount, bool):
                return False, f"repeat.{axis} is not an integer"
            if not 1 <= amount <= 256:
                return False, f"repeat.{axis} out of range"
    step = value["step"]
    if step is not None and (
        not isinstance(step, int) or isinstance(step, bool) or not 1 <= step <= 32
    ):
        return False, "invalid step"
    if value["direction"] not in {"left", "right", None}:
        return False, "invalid direction"
    if value["face"] not in {"warp", "weft", None}:
        return False, "invalid face"
    if value["status"] not in STATUSES:
        return False, "invalid status"
    return True, ""


def _consistent(value: Any) -> tuple[bool, str]:
    if not isinstance(value, dict):
        return False, "not an object"
    status = value.get("status")
    structure = value.get("structure")
    if status == "ok" and structure is None:
        return False, "ok without a structure"
    if status in {"clarify", "unsupported"} and structure is not None:
        return False, f"{status} with a structure"
    if status in {"clarify", "unsupported"} and any(
        value.get(key) is not None for key in SCHEMA_KEYS if key not in {"status"}
    ):
        return False, f"{status} with non-null fields"
    return True, ""


def _normalize(value: Any) -> Any:
    if isinstance(value, dict):
        if set(value) == {"warp", "weft"}:
            return {"warp": value["warp"], "weft": value["weft"]}
        return {key: _normalize(value.get(key)) for key in SCHEMA_KEYS}
    if isinstance(value, list):
        return [_normalize(item) for item in value]
    return value


def _slot_accuracy(parsed: Any, expected: dict[str, Any]) -> tuple[int, int]:
    if not isinstance(parsed, dict):
        return 0, len(SCHEMA_KEYS)
    correct = 0
    for key in SCHEMA_KEYS:
        if parsed.get(key) == expected.get(key):
            correct += 1
    return correct, len(SCHEMA_KEYS)


def _build_messages(prompt: str) -> list[dict[str, str]]:
    messages: list[dict[str, str]] = [{"role": "system", "content": SYSTEM_PROMPT}]
    for example_prompt, example_output in FEW_SHOT:
        messages.append({"role": "user", "content": example_prompt})
        messages.append(
            {"role": "assistant", "content": json.dumps(example_output, ensure_ascii=True)}
        )
    messages.append({"role": "user", "content": prompt})
    return messages


def _rss_gb() -> float | None:
    try:
        import psutil
    except ImportError:
        return None
    return psutil.Process(os.getpid()).memory_info().rss / 1e9


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", required=True)
    parser.add_argument("--adapter", default=None, help="optional PEFT adapter directory")
    parser.add_argument("--benchmark", type=Path, default=DEFAULT_BENCHMARK)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--device", default="auto", choices=("auto", "cuda", "cpu"))
    parser.add_argument("--dtype", default="auto", choices=("auto", "float16", "float32"))
    parser.add_argument(
        "--load-in-4bit",
        action="store_true",
        help="NF4 quantization via bitsandbytes (required to fit 1.5B/1.7B on 4 GB VRAM)",
    )
    parser.add_argument("--max-new-tokens", type=int, default=160)
    parser.add_argument("--limit", type=int, default=0, help="debug: run the first N cases")
    args = parser.parse_args()

    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer

    if args.device == "auto":
        device = "cuda" if torch.cuda.is_available() else "cpu"
    else:
        device = args.device
    if args.dtype == "auto":
        dtype = torch.float16 if device == "cuda" else torch.float32
    else:
        dtype = getattr(torch, args.dtype)

    torch.manual_seed(0)
    if device == "cuda":
        torch.cuda.empty_cache()
        torch.cuda.reset_peak_memory_stats()

    load_start = time.perf_counter()
    tokenizer = AutoTokenizer.from_pretrained(args.model)
    quantization_config = None
    if args.load_in_4bit:
        from transformers import BitsAndBytesConfig

        quantization_config = BitsAndBytesConfig(
            load_in_4bit=True,
            bnb_4bit_quant_type="nf4",
            bnb_4bit_compute_dtype=torch.float16,
            bnb_4bit_use_double_quant=True,
        )
    model = AutoModelForCausalLM.from_pretrained(
        args.model,
        torch_dtype=dtype,
        device_map=device,
        low_cpu_mem_usage=True,
        quantization_config=quantization_config,
    )
    model.eval()
    if args.adapter:
        from peft import PeftModel

        model = PeftModel.from_pretrained(model, args.adapter)
        model.eval()
    load_seconds = time.perf_counter() - load_start
    load_vram = (
        torch.cuda.memory_allocated() / 1e9 if device == "cuda" else 0.0
    )

    rows = _load_benchmark(args.benchmark)
    if args.limit:
        rows = rows[: args.limit]

    results = []
    for row in rows:
        messages = _build_messages(row["prompt"])
        try:
            text = tokenizer.apply_chat_template(
                messages, tokenize=False, add_generation_prompt=True
            )
        except Exception:
            text = SYSTEM_PROMPT + "\n\n" + row["prompt"] + "\n"
        inputs = tokenizer(text, return_tensors="pt", truncation=True, max_length=2048).to(
            device
        )
        if device == "cuda":
            torch.cuda.synchronize()
        start = time.perf_counter()
        with torch.inference_mode():
            output = model.generate(
                **inputs,
                max_new_tokens=args.max_new_tokens,
                do_sample=False,
                temperature=None,
                top_p=None,
                pad_token_id=tokenizer.eos_token_id,
            )
        if device == "cuda":
            torch.cuda.synchronize()
        elapsed = time.perf_counter() - start
        generated = output[0][inputs["input_ids"].shape[1] :]
        raw = tokenizer.decode(generated, skip_special_tokens=True)
        parsed = _extract_json(raw)
        valid, error = _validate(parsed)
        consistent, consistency_error = _consistent(parsed)
        expected = _normalize(row["expected"])
        normalized = _normalize(parsed) if valid else None
        slot_correct, slot_total = _slot_accuracy(normalized, expected)
        results.append(
            {
                "id": row["id"],
                "category": row["category"],
                "prompt": row["prompt"],
                "expected": expected,
                "raw": raw,
                "parsed": normalized,
                "schema_valid": valid,
                "schema_error": error,
                "status_consistent": consistent,
                "consistency_error": consistency_error,
                "exact_match": bool(valid and consistent and normalized == expected),
                "slots_correct": slot_correct,
                "slots_total": slot_total,
                "latency_s": round(elapsed, 3),
                "generated_tokens": int(generated.shape[0]),
            }
        )
        print(
            f"{row['id']:<22} valid={valid!s:<5} consistent={consistent!s:<5} "
            f"exact={results[-1]['exact_match']!s:<5} {elapsed:6.2f}s"
        )

    valid_count = sum(result["schema_valid"] for result in results)
    consistent_count = sum(result["status_consistent"] for result in results)
    exact_count = sum(result["exact_match"] for result in results)
    slot_correct = sum(result["slots_correct"] for result in results)
    slot_total = sum(result["slots_total"] for result in results)
    latencies = sorted(result["latency_s"] for result in results)
    unsupported = [result for result in results if result["expected"]["status"] == "unsupported"]
    unsupported_hallucinations = [
        result
        for result in unsupported
        if result["schema_valid"] and result["parsed"]["status"] == "ok"
    ]
    peak_vram = torch.cuda.max_memory_allocated() / 1e9 if device == "cuda" else 0.0
    reserved_vram = torch.cuda.max_memory_reserved() / 1e9 if device == "cuda" else 0.0
    p95_index = max(0, min(len(latencies) - 1, round(0.95 * (len(latencies) - 1))))
    summary = {
        "model": args.model,
        "adapter": args.adapter,
        "device": device,
        "dtype": str(dtype).replace("torch.", ""),
        "load_in_4bit": bool(args.load_in_4bit),
        "cases": len(results),
        "load_seconds": round(load_seconds, 2),
        "load_vram_gb": round(load_vram, 3),
        "peak_vram_gb": round(peak_vram, 3),
        "reserved_vram_gb": round(reserved_vram, 3),
        "process_rss_gb": round(_rss_gb(), 3) if _rss_gb() is not None else None,
        "json_parse_rate": round(
            sum(result["parsed"] is not None for result in results) / len(results), 4
        ),
        "schema_validity": round(valid_count / len(results), 4),
        "status_consistency": round(consistent_count / len(results), 4),
        "exact_spec_match": round(exact_count / len(results), 4),
        "slot_accuracy": round(slot_correct / slot_total, 4) if slot_total else 0.0,
        "unsupported_cases": len(unsupported),
        "unsupported_hallucinations": len(unsupported_hallucinations),
        "latency_mean_s": round(statistics.mean(latencies), 3),
        "latency_p95_s": latencies[p95_index],
        "max_new_tokens": args.max_new_tokens,
    }
    document = {"summary": summary, "results": results}

    output = args.output
    if output is None:
        safe = re.sub(r"[^A-Za-z0-9._-]+", "_", args.model)
        if args.adapter:
            safe += "-lora"
        output = DEFAULT_RESULTS / f"{safe}.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(document, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2))
    print(f"wrote {output}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
