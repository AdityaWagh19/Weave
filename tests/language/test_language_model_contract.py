from __future__ import annotations

import json

import pytest
from weave_language import (
    AdapterInfo,
    DesignSpec,
    FakeAdapter,
    GatewayOptions,
    LanguageGateway,
    emit_dsl,
    normalize_design_spec,
)
from weave_language.errors import GatewayError
from weave_language.model_contract import (
    MODEL_PROMPT_TEMPLATE_VERSION,
    SYSTEM_PROMPT,
    build_model_messages,
    build_model_prompt,
    candidate_roundtrip_matches,
    extract_json_object,
    flatten_slots,
    model_target_from_spec,
    semantic_json,
    semantic_projection,
)


def test_model_target_emits_explicit_fields_and_roundtrips() -> None:
    spec = normalize_design_spec(
        {
            "status": "ok",
            "structure": "twill",
            "variant": "2/2",
            "repeat": {"warp": 4, "weft": 4},
            "parameters": {"direction": "left", "step": 1},
            "yarn_systems": {
                "warp": {
                    "system": "warp",
                    "material": "cotton",
                    "colours": ["blue", "white"],
                    "colour_repeat": ["blue", "white"],
                    "density": {"amount": 24, "unit": "ends_per_cm"},
                }
            },
            "constraints": {"max_float_warp": 2, "symmetry": "none"},
        }
    )
    target = model_target_from_spec(spec)
    # Inferred warp_over/weft_over and defaulted values are omitted from the model target.
    assert target["parameters"] == {"direction": "left", "step": 1}
    assert "provenance" not in target and "design_spec_id" not in target
    assert candidate_roundtrip_matches(spec)
    restored = normalize_design_spec(target)
    assert semantic_projection(restored) == semantic_projection(spec)
    assert restored.provenance == spec.provenance

    plain = normalize_design_spec({"status": "ok", "structure": "plain"})
    plain_target = model_target_from_spec(plain)
    assert "repeat" not in plain_target  # defaulted documented minimum
    assert "variant" not in plain_target
    assert candidate_roundtrip_matches(plain)

    clarify = normalize_design_spec({"status": "ok", "structure": "twill"})
    clarify_target = model_target_from_spec(clarify)
    assert clarify_target["status"] == "clarify"
    assert clarify_target["clarifications"]
    assert candidate_roundtrip_matches(clarify)

    unsupported = normalize_design_spec({"status": "ok", "structure": "waffle"})
    unsupported_target = model_target_from_spec(unsupported)
    assert unsupported_target["status"] == "unsupported"
    assert unsupported_target["unsupported"]
    assert candidate_roundtrip_matches(unsupported)


def test_model_target_passes_gateway_validation_and_compiles() -> None:
    spec = normalize_design_spec(
        {"status": "ok", "structure": "satin", "variant": "8-end", "parameters": {"face": "weft"}}
    )
    target = model_target_from_spec(spec)
    adapter = FakeAdapter({"prompt": target})
    gateway = LanguageGateway()
    result = gateway.interpret_and_compile("prompt", adapter)
    assert result.ok is True
    assert result.dsl_source == emit_dsl(spec)
    assert result.model_run is not None
    assert result.model_run.prompt_template_version == "fake-template-1.0"


def test_prompt_template_and_json_extraction() -> None:
    prompt = build_model_prompt("A plain weave.")
    assert prompt.startswith(SYSTEM_PROMPT)
    assert "A plain weave." in prompt and prompt.endswith("JSON:")
    assert "Previous output failed validation" in build_model_prompt(
        "A plain weave.", previous_error="bad schema"
    )
    messages = build_model_messages("A plain weave.")
    assert messages == [{"role": "user", "content": prompt}]
    assert MODEL_PROMPT_TEMPLATE_VERSION.startswith("p6-designspec-extract-")
    assert extract_json_object('{"status":"ok"}') == {"status": "ok"}
    assert extract_json_object('prefix ```json\n{"status":"ok"}\n``` suffix') == {
        "status": "ok"
    }
    assert extract_json_object('{"status":"ok"} trailing') == {"status": "ok"}
    assert extract_json_object("not json") is None
    assert extract_json_object("") is None
    assert extract_json_object('{"status": "broken"}') == {"status": "broken"}
    assert extract_json_object("{broken") is None
    assert extract_json_object(123) is None
    assert extract_json_object('{"a":"}"}') == {"a": "}"}


def test_semantic_projection_and_slot_flattening() -> None:
    spec = normalize_design_spec(
        {
            "status": "ok",
            "structure": "plain",
            "repeat": {"warp": 4, "weft": 4},
            "yarn_systems": {
                "warp": {"system": "warp", "material": "cotton", "colours": ["blue", "white"]}
            },
            "constraints": {"max_float_warp": 2},
        }
    )
    doc = semantic_projection(spec)
    assert doc["status"] == "ok"
    assert "provenance" not in doc
    assert semantic_json(spec) == semantic_json(DesignSpec.from_document(spec.to_document()))
    slots = flatten_slots(doc)
    assert slots["structure"] == "plain"
    assert slots["repeat.warp"] == 4
    assert slots["yarn_systems.warp.material"] == "cotton"
    assert slots["constraints.max_float_warp"] == 2
    assert "clarifications" not in flatten_slots(model_target_from_spec(spec))
    assert flatten_slots({}) == {}
    assert json.loads(semantic_json(spec))["structure"] == "plain"


def test_gateway_options_validate_limiter_fields() -> None:
    with pytest.raises(GatewayError):
        GatewayOptions(max_concurrent_calls=0)
    with pytest.raises(GatewayError):
        GatewayOptions(max_concurrent_calls=65)
    with pytest.raises(GatewayError):
        GatewayOptions(max_calls_per_minute=0)
    with pytest.raises(GatewayError):
        GatewayOptions(rate_window_seconds=0)
    assert AdapterInfo("m", "1", "a", "t", {}).provider == "local"
