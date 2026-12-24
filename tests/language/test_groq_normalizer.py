from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
INFERENCE_DIR = str(REPO_ROOT / "ml" / "inference")
if INFERENCE_DIR not in sys.path:
    sys.path.insert(0, INFERENCE_DIR)

from groq_normalizer import (  # noqa: E402
    GroqConfig,
    GroqNormalizer,
    GroqRequestError,
    check_preservation_guardrails,
    parse_normalizer_response,
    run_normalization,
)


def test_guardrails_detect_missing_numbers_hex_and_quoted_text() -> None:
    original = (
        'application.product="exhibition cloth"; dimensions.warp=16; '
        "colour=#ABCDEF; notes=\"keep me\""
    )
    good = (
        'Weave brief fields: application.product="exhibition cloth"; '
        'dimensions.warp=16; colour=#abcdef; notes="keep me"'
    )
    assert check_preservation_guardrails(original, good) == []
    bad = "Weave brief fields: structure=plain"
    reasons = check_preservation_guardrails(original, bad)
    assert any("numeric" in reason for reason in reasons)
    assert any("quoted" in reason for reason in reasons)
    assert any("hex" in reason for reason in reasons)


def test_parse_normalizer_response_repairs_double_escaped_quotes() -> None:
    content = json.dumps(
        {
            "normalized_prompt": 'notes=\\"independent study\\"; dimensions.warp=8',
            "status_hint": "ok",
            "notes": "",
        }
    )
    parsed = parse_normalizer_response(content)
    assert parsed["normalized_prompt"] == 'notes="independent study"; dimensions.warp=8'
    assert parsed["status_hint"] == "ok"


def test_groq_normalizer_applies_lowercase_hex_and_preserves_prompt() -> None:
    seen: list[dict[str, object]] = []

    def fake_transport(
        payload: dict[str, object], headers: dict[str, str], timeout: float
    ) -> str:
        del headers, timeout
        seen.append(payload)
        return json.dumps(
            {
                "normalized_prompt": (
                    'Weave brief fields: application.product="exhibition cloth"; '
                    "dimensions.warp=16; colourways[0].warp=[#abcdef]; "
                    'notes="keep me"'
                ),
                "status_hint": "ok",
                "notes": "",
            }
        )

    prompt = (
        'application.product="exhibition cloth"; dimensions.warp=16; '
        "colourways[0].warp=[#ABCDEF]; notes=\"keep me\""
    )
    normalizer = GroqNormalizer(
        GroqConfig(api_key="test-key", max_retries=0),
        transport=fake_transport,
    )
    record = normalizer.normalize(prompt, record_id="rec_1")
    assert record["guardrail_status"] == "ok"
    assert record["used_original_prompt"] is False
    assert record["normalized_prompt"].startswith("Weave brief fields:")
    assert "#abcdef" in str(record["normalized_prompt"])
    assert "test-key" not in json.dumps(record)
    assert seen and seen[0]["reasoning_effort"] == "low"


def test_groq_normalizer_falls_back_when_guardrail_fails() -> None:
    def fake_transport(
        payload: dict[str, object], headers: dict[str, str], timeout: float
    ) -> str:
        del payload, headers, timeout
        return json.dumps(
            {
                "normalized_prompt": "Weave brief fields: structure=plain",
                "status_hint": "ok",
                "notes": "",
            }
        )

    prompt = 'application.product="exhibition cloth"; dimensions.warp=16; colour=#ABCDEF'
    record = GroqNormalizer(
        GroqConfig(api_key="test-key", max_retries=0),
        transport=fake_transport,
    ).normalize(prompt, record_id="rec_2")
    assert record["guardrail_status"] == "fallback"
    assert record["used_original_prompt"] is True
    assert record["normalized_prompt"] == prompt
    assert record["guardrail_reasons"]


def test_groq_normalizer_rotates_key_on_rate_limit() -> None:
    seen_headers: list[dict[str, str]] = []

    def fake_transport(
        payload: dict[str, object], headers: dict[str, str], timeout: float
    ) -> str:
        del payload, timeout
        seen_headers.append(dict(headers))
        if headers["Authorization"] == "Bearer key-one":
            raise GroqRequestError(
                'HTTP 429: Rate limit reached; please try again in 2s'
            )
        return json.dumps(
            {
                "normalized_prompt": "Weave brief fields: dimensions.warp=16",
                "status_hint": "ok",
                "notes": "",
            }
        )

    record = GroqNormalizer(
        GroqConfig(api_key="key-one", max_retries=2),
        transport=fake_transport,
        api_keys=["key-one", "key-two"],
    ).normalize("dimensions.warp=16", record_id="rec_3")
    assert record["guardrail_status"] == "ok"
    assert record["normalized_prompt"] == "Weave brief fields: dimensions.warp=16"
    assert [item["Authorization"] for item in seen_headers] == [
        "Bearer key-one",
        "Bearer key-two",
    ]


def test_normalization_refuses_human_flagged_rows(tmp_path: Path) -> None:
    dataset = tmp_path / "human.jsonl"
    dataset.write_text(
        json.dumps(
            {
                "record_id": "human_1",
                "prompt": "make a plain scarf",
                "provenance": {"human_authored": True},
            }
        )
        + "\n",
        encoding="utf-8",
    )
    with pytest.raises(SystemExit, match="human-authored"):
        run_normalization(
            dataset_path=dataset,
            output_path=tmp_path / "out.json",
            config=GroqConfig(api_key="test-key", max_retries=0),
        )
