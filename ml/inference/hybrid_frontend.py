"""Deterministic hybrid router for WEAVE P6 query-normalizer experiments.

Combines the baseline SLM prompt path with the Gemini/Groq normalized prompt
path. Only unstructured creative prompts whose normalized output passed
guardrails are routed to the normalized prompt; legacy, structured, long, and
failed/fallback prompts keep the original prompt unchanged.
"""

from __future__ import annotations

import argparse
import json
import re
from collections.abc import Mapping
from pathlib import Path
from typing import Any

ROUTER_VERSION = "weave-hybrid-router-1.0"
CREATIVE_CUE_RE = re.compile(
    r"\b(application|colourway|colorway|motif|motifs|panel|panels|"
    r"construction|physical_dimensions|physical size|cm wide|cm long|"
    r"finished size|palette|tile|region|seam|hem|fringe|label|colourways|"
    r"colourways\[|motifs\[|panels\[)\b",
    re.IGNORECASE,
)
KEY_VALUE_RE = re.compile(r"(?<![A-Za-z0-9_])[A-Za-z_][A-Za-z0-9_.\[\]]*=")


def is_already_structured(prompt: str) -> bool:
    stripped = prompt.strip()
    if len(stripped) > 2000:
        return True
    if stripped.startswith(("Diagnostic field list:", "Weave brief fields:")):
        return True
    return len(KEY_VALUE_RE.findall(stripped)) >= 6


def should_use_normalized_prompt(prompt: str) -> bool:
    return not is_already_structured(prompt) and bool(
        CREATIVE_CUE_RE.search(prompt)
    )


def _load_dataset_rows(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, 1):
            stripped = line.strip()
            if not stripped:
                continue
            row = json.loads(stripped)
            if not isinstance(row, dict):
                raise SystemExit(f"{path}:{line_number}: row must be an object")
            provenance = row.get("provenance")
            if isinstance(provenance, Mapping) and (
                provenance.get("human_authored") is True
                or provenance.get("human_reviewed") is True
            ):
                raise SystemExit(
                    "refusing to route human-authored or human-reviewed data"
                )
            rows.append(row)
    return rows


def _load_frontend(path: Path) -> dict[str, Any]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict) or payload.get("schema_version") != 1:
        raise SystemExit("frontend artifact schema_version must be 1")
    records = payload.get("records")
    if not isinstance(records, list):
        raise SystemExit("frontend artifact records must be a list")
    return payload


def build_hybrid_artifact(
    *,
    dataset_path: Path,
    frontend_path: Path,
    output_path: Path,
) -> dict[str, Any]:
    rows = _load_dataset_rows(dataset_path)
    payload = _load_frontend(frontend_path)
    existing = {
        str(record["record_id"]): record
        for record in payload["records"]
        if isinstance(record, Mapping) and isinstance(record.get("record_id"), str)
    }
    output_records: list[dict[str, Any]] = []
    counts = {"normalized": 0, "baseline": 0, "router_passthrough": 0}
    for row in rows:
        record_id = str(row.get("record_id") or "")
        original = row.get("prompt")
        if not record_id or not isinstance(original, str) or not original.strip():
            raise SystemExit("dataset row lacks record_id/prompt")
        record = existing.get(record_id)
        if record is None:
            raise SystemExit(f"frontend artifact is missing record_id {record_id!r}")
        prior_status = str(record.get("guardrail_status") or "unknown")
        use_normalized = prior_status == "ok" and should_use_normalized_prompt(
            original
        )
        if use_normalized:
            normalized_prompt = str(record["normalized_prompt"])
            final_status = "ok"
            route = "normalized"
            route_reason = "unstructured creative prompt; guardrail-valid normalized output"
            latency = float(record.get("frontend_latency_s", 0.0) or 0.0)
            status_hint = record.get("status_hint", "unknown")
            reasons = record.get("guardrail_reasons", [])
        else:
            normalized_prompt = original
            final_status = (
                "router_passthrough"
                if prior_status == "ok"
                else prior_status
            )
            route = "baseline"
            route_reason = (
                "already structured/long/legacy prompt; baseline path"
                if prior_status == "ok"
                else f"normalizer status {prior_status}; original prompt"
            )
            latency = 0.0 if prior_status == "ok" else float(
                record.get("frontend_latency_s", 0.0) or 0.0
            )
            status_hint = "unknown" if prior_status == "ok" else record.get(
                "status_hint", "unknown"
            )
            reasons = (
                ["hybrid router baseline passthrough"]
                if prior_status == "ok"
                else record.get("guardrail_reasons", [])
            )
        counts[route] += 1
        if final_status == "router_passthrough":
            counts["router_passthrough"] += 1
        output_records.append(
            {
                "record_id": record_id,
                "normalized_prompt": normalized_prompt,
                "status_hint": status_hint,
                "guardrail_status": final_status,
                "guardrail_reasons": reasons,
                "used_original_prompt": not use_normalized,
                "frontend_latency_s": round(latency, 4),
                "model": record.get("model"),
                "frontend_prompt_version": record.get("frontend_prompt_version"),
                "route": route,
                "route_reason": route_reason,
            }
        )
    result = {
        "schema_version": 1,
        "frontend_prompt_version": payload.get("frontend_prompt_version"),
        "router_version": ROUTER_VERSION,
        "model": payload.get("model"),
        "records": output_records,
    }
    output_path.parent.mkdir(parents=True, exist_ok=True)
    temp = output_path.with_name(output_path.name + ".tmp")
    temp.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    temp.replace(output_path)
    print(
        json.dumps(
            {
                "output": str(output_path),
                "records": len(output_records),
                "normalized_route": counts["normalized"],
                "baseline_route": counts["baseline"],
                "statuses": {
                    status: sum(
                        1
                        for record in output_records
                        if record["guardrail_status"] == status
                    )
                    for status in sorted(
                        {record["guardrail_status"] for record in output_records}
                    )
                },
            },
            indent=2,
        )
    )
    return result


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", required=True, type=Path)
    parser.add_argument("--frontend", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    build_hybrid_artifact(
        dataset_path=args.dataset,
        frontend_path=args.frontend,
        output_path=args.output,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
