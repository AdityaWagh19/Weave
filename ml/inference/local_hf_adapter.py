"""Local-only Hugging Face / PEFT inference adapter for P6 (T6.6).

The deterministic language package never imports ML libraries. This module lives
under ``ml/inference`` and loads a cached local model only when requested. It
implements the contained ``DesignSpecAdapter`` boundary: untrusted text from the
model is parsed into a JSON candidate and returned to ``LanguageGateway`` for
schema/semantic validation, bounded repair and provenance recording.

No network access, tools, filesystem/DB access or secrets are exposed to the
model. Default ``local_files_only=True`` keeps inference entirely local.
"""

from __future__ import annotations

import json
import sys
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol, cast

REPO_ROOT = Path(__file__).resolve().parents[2]
for _package in ("domain", "dsl", "compiler", "language"):
    _path = str(REPO_ROOT / "packages" / _package / "src")
    if _path not in sys.path:
        sys.path.insert(0, _path)

from weave_language.adapter import AdapterInfo  # noqa: E402
from weave_language.design_spec import (  # noqa: E402
    DesignSpec,
)
from weave_language.errors import AdapterError  # noqa: E402
from weave_language.model_contract import (  # noqa: E402
    MODEL_PROMPT_TEMPLATE_VERSION,
    build_model_prompt,
    extract_json_object,
)

DSL_SYSTEM_PROMPT = """Convert the WEAVE DesignSpec JSON to WEAVE DSL version 1.0.
Output only DSL source. Use yarn warp/weft, structure with the frozen registry
fields, constraints, transform, loom dobby and metadata blocks as needed."""


def _has_complete_json_object(text: str) -> bool:
    start = text.find("{")
    if start < 0:
        return False
    depth = 0
    in_string = False
    escaped = False
    for char in text[start:]:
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
                return True
    return False


class GenerationBackend(Protocol):
    """Minimal model backend contract (injectable for tests)."""

    def generate(self, prompt: str) -> str: ...


@dataclass(frozen=True, slots=True)
class LocalModelConfig:
    model_id: str = "Qwen/Qwen2.5-0.5B-Instruct"
    model_revision: str = "main"
    adapter_path: str | None = None
    adapter_version: str | None = None
    device: str = "auto"
    dtype: str = "float16"
    load_in_4bit: bool = False
    local_files_only: bool = True
    max_input_tokens: int = 2048
    max_new_tokens: int = 192
    include_examples: bool = False
    enable_model_dsl: bool = False

    def __post_init__(self) -> None:
        for name in ("model_id", "model_revision", "device", "dtype"):
            value = getattr(self, name)
            if not isinstance(value, str) or not value:
                raise AdapterError(f"local model config {name} must be a non-empty string")
        if self.adapter_path is not None and not isinstance(self.adapter_path, str):
            raise AdapterError("adapter_path must be a string or None")
        if self.load_in_4bit and self.model_id == "Qwen/Qwen2.5-0.5B-Instruct":
            raise AdapterError("0.5B local inference should use fp16, not 4-bit")
        if self.max_new_tokens < 1 or self.max_new_tokens > 2048:
            raise AdapterError("max_new_tokens must be in 1..2048")
        if self.max_input_tokens < 128 or self.max_input_tokens > 8192:
            raise AdapterError("max_input_tokens must be in 128..8192")


class HFLocalBackend:
    """Lazy local transformers/peft backend. Keeps ML imports out of core/tests."""

    def __init__(self, config: LocalModelConfig) -> None:
        self.config = config
        self._tokenizer: Any = None
        self._model: Any = None
        self._device: str = "cpu"
        self._torch: Any = None
        self._loaded = False

    def load(self) -> None:
        if self._loaded:
            return
        import torch
        from transformers import AutoModelForCausalLM, AutoTokenizer

        self._torch = torch
        if self.config.device == "auto":
            device = "cuda" if torch.cuda.is_available() else "cpu"
        else:
            device = self.config.device
        if device not in ("cuda", "cpu"):
            raise AdapterError("device must be auto, cuda or cpu")
        dtype = getattr(torch, self.config.dtype, None)
        if dtype is None:
            raise AdapterError(f"unsupported dtype {self.config.dtype!r}")
        tokenizer = AutoTokenizer.from_pretrained(
            self.config.model_id,
            local_files_only=self.config.local_files_only,
        )
        if tokenizer.pad_token_id is None:
            tokenizer.pad_token_id = tokenizer.eos_token_id
        quantization_config = None
        model_kwargs: dict[str, Any] = {
            "torch_dtype": dtype,
            "device_map": device,
            "low_cpu_mem_usage": True,
            "local_files_only": self.config.local_files_only,
        }
        if self.config.load_in_4bit:
            from transformers import BitsAndBytesConfig

            quantization_config = BitsAndBytesConfig(
                load_in_4bit=True,
                bnb_4bit_quant_type="nf4",
                bnb_4bit_compute_dtype=torch.float16,
                bnb_4bit_use_double_quant=True,
            )
            model_kwargs["quantization_config"] = quantization_config
        model = AutoModelForCausalLM.from_pretrained(self.config.model_id, **model_kwargs)
        if self.config.adapter_path:
            from peft import PeftModel

            adapter_path = Path(self.config.adapter_path)
            if not adapter_path.is_absolute():
                adapter_path = REPO_ROOT / adapter_path
            if not adapter_path.exists():
                raise AdapterError(f"local adapter path does not exist: {adapter_path}")
            model = PeftModel.from_pretrained(
                model,
                str(adapter_path),
                is_trainable=False,
            )
        model.eval()
        self._tokenizer = tokenizer
        self._model = model
        self._device = device
        self._loaded = True

    def generate(self, prompt: str) -> str:
        if not self._loaded:
            self.load()
        assert self._torch is not None
        tokenizer = self._tokenizer
        model = self._model
        inputs = tokenizer(
            prompt,
            return_tensors="pt",
            truncation=True,
            max_length=self.config.max_input_tokens,
            add_special_tokens=False,
        )
        inputs = {key: value.to(self._device) for key, value in inputs.items()}
        from transformers import StoppingCriteria, StoppingCriteriaList

        prompt_length = int(inputs["input_ids"].shape[1])

        class _JsonStopping(StoppingCriteria):
            def __call__(
                self, input_ids: object, scores: object, **kwargs: object
            ) -> bool:
                del scores, kwargs
                token_ids = input_ids[0]  # type: ignore[index]
                if int(token_ids.shape[0]) <= prompt_length:
                    return False
                # Avoid decoding the whole generated suffix at every step: only
                # run the balanced-brace check when the newest token may close
                # an object.
                piece = tokenizer.decode(
                    token_ids[-1:], skip_special_tokens=True
                )
                if "}" not in piece:
                    return False
                decoded = tokenizer.decode(
                    token_ids[prompt_length:], skip_special_tokens=True
                )
                return _has_complete_json_object(decoded)

        with self._torch.inference_mode():
            output = model.generate(
                **inputs,
                max_new_tokens=self.config.max_new_tokens,
                do_sample=False,
                temperature=None,
                top_p=None,
                pad_token_id=tokenizer.eos_token_id,
                stopping_criteria=StoppingCriteriaList([_JsonStopping()]),
            )
        generated = output[0][inputs["input_ids"].shape[1] :]
        return cast("str", tokenizer.decode(generated, skip_special_tokens=True))


class LocalHFAdapter:
    """Contained ``DesignSpecAdapter`` backed by a local HF/GGUF model."""

    def __init__(
        self,
        config: LocalModelConfig | None = None,
        *,
        backend: GenerationBackend | None = None,
    ) -> None:
        self.config = config or LocalModelConfig()
        self._backend: GenerationBackend = backend or HFLocalBackend(self.config)
        adapter_version = (
            self.config.adapter_version
            or (
                f"local-adapter:{Path(self.config.adapter_path).name}"
                if self.config.adapter_path
                else "base"
            )
        )
        self.info = AdapterInfo(
            model_id=self.config.model_id,
            model_version=self.config.model_revision,
            adapter_version=adapter_version,
            prompt_template_version=MODEL_PROMPT_TEMPLATE_VERSION,
            decoding_config={
                "do_sample": False,
                "max_new_tokens": self.config.max_new_tokens,
                "max_input_tokens": self.config.max_input_tokens,
                "device": self.config.device,
                "dtype": self.config.dtype,
                "load_in_4bit": self.config.load_in_4bit,
                "local_files_only": self.config.local_files_only,
                "include_examples": self.config.include_examples,
            },
            provider="local-hf",
        )

    def load(self) -> None:
        loader = getattr(self._backend, "load", None)
        if callable(loader):
            loader()

    def interpret(
        self,
        prompt: str,
        *,
        schema: Mapping[str, object] | None = None,
        context: Mapping[str, object] | None = None,
    ) -> object:
        del schema
        if not isinstance(prompt, str) or not prompt.strip():
            raise AdapterError("prompt must be a non-empty string")
        previous_error = (
            str(context["previous_error"])
            if context and "previous_error" in context
            else None
        )
        prompt_text = build_model_prompt(prompt, previous_error=previous_error)
        if getattr(self._backend, "_loaded", None) is False:
            self.load()
        raw = self._backend.generate(prompt_text)
        parsed = extract_json_object(raw)
        # Return parsed candidate mapping, or the raw untrusted text so the
        # gateway records NLP_SCHEMA_INVALID and can perform bounded repair.
        return parsed if parsed is not None else raw

    def generate_dsl(
        self,
        spec: DesignSpec,
        *,
        schema: Mapping[str, object] | None = None,
        context: Mapping[str, object] | None = None,
    ) -> object:
        del schema
        if not self.config.enable_model_dsl:
            raise AdapterError(
                "model-authored DSL is disabled; the deterministic emitter is authoritative"
            )
        spec_json = json.dumps(spec.to_document(), ensure_ascii=True, sort_keys=True)
        previous = (
            "\nPrevious error: " + str(context["previous_error"])
            if context and "previous_error" in context
            else ""
        )
        user = DSL_SYSTEM_PROMPT + "\nDesignSpec:\n" + spec_json + previous
        if getattr(self._backend, "_loaded", None) is False:
            self.load()
        return self._backend.generate(user)


__all__ = [
    "DSL_SYSTEM_PROMPT",
    "GenerationBackend",
    "HFLocalBackend",
    "LocalHFAdapter",
    "LocalModelConfig",
]
