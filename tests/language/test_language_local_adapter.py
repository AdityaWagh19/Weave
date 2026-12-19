from __future__ import annotations

import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
INFERENCE_DIR = str(REPO_ROOT / "ml" / "inference")
if INFERENCE_DIR not in sys.path:
    sys.path.insert(0, INFERENCE_DIR)

from local_hf_adapter import LocalHFAdapter, LocalModelConfig  # noqa: E402
from weave_language import (  # noqa: E402
    AdapterError,
    DesignSpec,
    GatewayOptions,
    LanguageGateway,
    normalize_design_spec,
)
from weave_language.model_contract import MODEL_PROMPT_TEMPLATE_VERSION  # noqa: E402


class _FakeBackend:
    def __init__(self, outputs: list[str]) -> None:
        self.outputs = list(outputs)
        self.messages: list[list[dict[str, str]]] = []

    def generate(self, messages: object) -> str:
        self.messages.append([dict(item) for item in messages])  # type: ignore[union-attr]
        return self.outputs.pop(0) if self.outputs else "{}"


def test_local_adapter_parses_json_and_returns_untrusted_text_raw() -> None:
    backend = _FakeBackend(
        [
            '{"status":"ok","structure":"plain","repeat":{"warp":2,"weft":2}}',
            "not json at all",
        ]
    )
    config = LocalModelConfig(
        model_id="Qwen/Qwen2.5-0.5B-Instruct",
        adapter_path="models/adapter",
        adapter_version="p6-test",
    )
    adapter = LocalHFAdapter(config, backend=backend)
    assert adapter.info.model_id == "Qwen/Qwen2.5-0.5B-Instruct"
    assert adapter.info.adapter_version == "p6-test"
    assert adapter.info.prompt_template_version == MODEL_PROMPT_TEMPLATE_VERSION
    assert adapter.info.provider == "local-hf"
    assert adapter.info.decoding_config["do_sample"] is False
    assert adapter.info.decoding_config["max_new_tokens"] == 192
    parsed = adapter.interpret("A plain weave.")
    assert isinstance(parsed, dict)
    assert parsed["structure"] == "plain"
    assert adapter.interpret("Broken output") == "not json at all"
    assert backend.messages[0][0]["role"] == "system"
    assert backend.messages[0][-1]["content"] == "A plain weave."


def test_local_adapter_through_gateway_and_repair() -> None:
    backend = _FakeBackend(
        [
            "not json",
            '{"status":"ok","structure":"twill","variant":"2/2","repeat":{"warp":4,"weft":4}}',
        ]
    )
    adapter = LocalHFAdapter(LocalModelConfig(), backend=backend)
    gateway = LanguageGateway(GatewayOptions(max_repair_attempts=1))
    result = gateway.interpret_and_compile("A 2/2 twill, 4x4.", adapter)
    assert result.ok is True
    assert result.repair_attempts == 1
    assert result.dsl_origin == "deterministic"
    assert result.model_run is not None
    assert result.model_run.info.provider == "local-hf"
    assert len(backend.messages) == 2
    assert any(
        "Previous output failed validation" in item["content"]
        for item in backend.messages[1]
    )


def test_local_adapter_model_dsl_is_disabled_by_default_and_bounded_when_enabled() -> None:
    spec = normalize_design_spec(
        {"status": "ok", "structure": "plain", "repeat": {"warp": 2, "weft": 2}}
    )
    disabled = LocalHFAdapter(LocalModelConfig(), backend=_FakeBackend([]))
    with pytest.raises(AdapterError):
        disabled.generate_dsl(spec)
    gateway = LanguageGateway(GatewayOptions(max_repair_attempts=0))
    failed = gateway.interpret_and_compile(
        "A plain weave.",
        LocalHFAdapter(
            LocalModelConfig(),
            backend=_FakeBackend(
                ['{"status":"ok","structure":"plain","repeat":{"warp":2,"weft":2}}']
            ),
        ),
        model_dsl=True,
    )
    assert failed.status == "error"
    assert failed.error_codes == ("NLP_PROVIDER_UNAVAILABLE",)

    enabled = LocalHFAdapter(
        LocalModelConfig(enable_model_dsl=True),
        backend=_FakeBackend(["weave invalid"]),
    )
    assert isinstance(enabled.generate_dsl(spec), str)
    assert type(DesignSpec) is type(DesignSpec)


def test_local_model_config_validation() -> None:
    with pytest.raises(AdapterError):
        LocalModelConfig(model_id="")
    with pytest.raises(AdapterError):
        LocalModelConfig(load_in_4bit=True)
    with pytest.raises(AdapterError):
        LocalModelConfig(max_new_tokens=0)
    with pytest.raises(AdapterError):
        LocalModelConfig(max_input_tokens=10)
