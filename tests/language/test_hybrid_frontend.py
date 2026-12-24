from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
INFERENCE_DIR = str(REPO_ROOT / "ml" / "inference")
if INFERENCE_DIR not in sys.path:
    sys.path.insert(0, INFERENCE_DIR)

from hybrid_frontend import (  # noqa: E402
    ROUTER_VERSION,
    build_hybrid_artifact,
    is_already_structured,
    should_use_normalized_prompt,
)


def test_router_detects_structured_and_long_prompts() -> None:
    assert is_already_structured(
        "Diagnostic field list: dimensions.warp=16; dimensions.weft=8"
    )
    assert is_already_structured(
        "dimensions.warp=16; dimensions.weft=8; repeat.warp=4; "
        "repeat.weft=4; variant=3/1; structure=twill"
    )
    assert is_already_structured("x" * 2001)
    assert not is_already_structured("Create a woven wall hanging with motifs.")
    assert should_use_normalized_prompt(
        "Create a woven wall hanging with colourways and motifs for a gallery."
    )
    assert not should_use_normalized_prompt(
        "Create a plain-weave textile with a 12x12 repeat and 16x16 dimensions."
    )


def test_build_hybrid_artifact_routes_only_guardrail_valid_creative_prompts(
    tmp_path: Path,
) -> None:
    structured_prompt = (
        "Weave brief fields: motifs[0].name=panel; colourways[0].warp=[#112233]"
    )
    creative_prompt = (
        "Design a wall hanging with colourways and motifs for a bedroom."
    )
    fallback_prompt = "Create a garment with construction details and a hem."
    passthrough_prompt = "Make a woven blanket with a palette of indigo and cream."
    legacy_prompt = "Create a plain weave textile with a 12x12 repeat."
    rows = [
        {"record_id": "structured", "prompt": structured_prompt},
        {"record_id": "creative", "prompt": creative_prompt},
        {"record_id": "fallback", "prompt": fallback_prompt},
        {"record_id": "passthrough", "prompt": passthrough_prompt},
        {"record_id": "legacy", "prompt": legacy_prompt},
    ]
    dataset = tmp_path / "dataset.jsonl"
    dataset.write_text(
        "".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8"
    )
    frontend = tmp_path / "frontend.json"
    frontend.write_text(
        json.dumps(
            {
                "schema_version": 1,
                "frontend_prompt_version": "weave-groq-query-normalizer-1.0",
                "model": "test-normalizer",
                "records": [
                    {
                        "record_id": "structured",
                        "normalized_prompt": "Weave brief fields: structure=plain",
                        "status_hint": "ok",
                        "guardrail_status": "ok",
                        "guardrail_reasons": [],
                        "used_original_prompt": False,
                        "frontend_latency_s": 1.5,
                        "model": "test-normalizer",
                        "frontend_prompt_version": "weave-groq-query-normalizer-1.0",
                    },
                    {
                        "record_id": "creative",
                        "normalized_prompt": "Weave brief fields: motifs=[panel]",
                        "status_hint": "ok",
                        "guardrail_status": "ok",
                        "guardrail_reasons": [],
                        "used_original_prompt": False,
                        "frontend_latency_s": 2.0,
                        "model": "test-normalizer",
                        "frontend_prompt_version": "weave-groq-query-normalizer-1.0",
                    },
                    {
                        "record_id": "fallback",
                        "normalized_prompt": fallback_prompt,
                        "status_hint": "unknown",
                        "guardrail_status": "fallback",
                        "guardrail_reasons": ["guardrail failed"],
                        "used_original_prompt": True,
                        "frontend_latency_s": 0.75,
                        "model": "test-normalizer",
                        "frontend_prompt_version": "weave-groq-query-normalizer-1.0",
                    },
                    {
                        "record_id": "passthrough",
                        "normalized_prompt": passthrough_prompt,
                        "status_hint": "unknown",
                        "guardrail_status": "passthrough",
                        "guardrail_reasons": ["structured passthrough"],
                        "used_original_prompt": True,
                        "frontend_latency_s": 0.25,
                        "model": "test-normalizer",
                        "frontend_prompt_version": "weave-groq-query-normalizer-1.0",
                    },
                    {
                        "record_id": "legacy",
                        "normalized_prompt": "Weave brief fields: structure=plain",
                        "status_hint": "ok",
                        "guardrail_status": "ok",
                        "guardrail_reasons": [],
                        "used_original_prompt": False,
                        "frontend_latency_s": 3.0,
                        "model": "test-normalizer",
                        "frontend_prompt_version": "weave-groq-query-normalizer-1.0",
                    },
                ],
            }
        ),
        encoding="utf-8",
    )
    output = tmp_path / "hybrid.json"
    result = build_hybrid_artifact(
        dataset_path=dataset,
        frontend_path=frontend,
        output_path=output,
    )
    assert result["router_version"] == ROUTER_VERSION
    by_id = {record["record_id"]: record for record in result["records"]}
    assert by_id["structured"]["guardrail_status"] == "router_passthrough"
    assert by_id["structured"]["route"] == "baseline"
    assert by_id["structured"]["normalized_prompt"] == structured_prompt
    assert by_id["structured"]["used_original_prompt"] is True
    assert by_id["structured"]["frontend_latency_s"] == 0.0
    assert by_id["creative"]["guardrail_status"] == "ok"
    assert by_id["creative"]["route"] == "normalized"
    assert by_id["creative"]["normalized_prompt"] == (
        "Weave brief fields: motifs=[panel]"
    )
    assert by_id["creative"]["frontend_latency_s"] == 2.0
    assert by_id["fallback"]["guardrail_status"] == "fallback"
    assert by_id["fallback"]["normalized_prompt"] == fallback_prompt
    assert by_id["fallback"]["frontend_latency_s"] == 0.75
    assert by_id["passthrough"]["guardrail_status"] == "passthrough"
    assert by_id["passthrough"]["normalized_prompt"] == passthrough_prompt
    assert by_id["legacy"]["guardrail_status"] == "router_passthrough"
    assert by_id["legacy"]["normalized_prompt"] == legacy_prompt
    assert dict(by_id["creative"])["route_reason"]
    assert output.is_file()


def test_build_hybrid_artifact_refuses_human_flagged_rows(
    tmp_path: Path,
) -> None:
    dataset = tmp_path / "human.jsonl"
    dataset.write_text(
        json.dumps(
            {
                "record_id": "human_1",
                "prompt": "Make a plain scarf",
                "provenance": {"human_reviewed": True},
            }
        )
        + "\n",
        encoding="utf-8",
    )
    frontend = tmp_path / "frontend.json"
    frontend.write_text(
        json.dumps(
            {
                "schema_version": 1,
                "frontend_prompt_version": "weave-groq-query-normalizer-1.0",
                "model": "test",
                "records": [],
            }
        ),
        encoding="utf-8",
    )
    with pytest.raises(SystemExit, match="human-reviewed"):
        build_hybrid_artifact(
            dataset_path=dataset,
            frontend_path=frontend,
            output_path=tmp_path / "out.json",
        )
