"""Contained model-adapter contract and deterministic language gateway (P6 T6.6/T6.7)."""

from __future__ import annotations

import copy
import threading
import time
from collections import deque
from collections.abc import Callable, Mapping
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as FutureTimeoutError
from dataclasses import dataclass, replace
from typing import Any, Protocol, cast

from weave_compiler import CompileResult, compile_source
from weave_domain.canonical import canonical_json, sha256_hex
from weave_domain.diagnostics import Diagnostic, ErrorCode, Severity, Stage
from weave_domain.registry import STRUCTURE_SPECS

from weave_language.design_spec import (
    DESIGN_SPEC_SCHEMA_VERSION,
    DesignSpec,
    DesignSpecError,
    DesignSpecStatus,
    FieldProvenance,
    ProvenanceSource,
    _freeze,
    _thaw,
    design_spec_json_schema,
    normalize_design_spec,
)
from weave_language.emitter import emit_dsl
from weave_language.errors import (
    AdapterError,
    AdapterTimeoutError,
    EmitterError,
    GatewayError,
)

_ADAPTER_INFO_VERSION = "1.0"
_MODEL_RUN_SCHEMA_VERSION = "1.0"
_RUN_ID_RE_LENGTH = 24
_CANDIDATE_FIELDS = frozenset(
    {
        "schema_version",
        "design_id",
        "status",
        "structure",
        "variant",
        "repeat",
        "dimensions",
        "parameters",
        "yarn_systems",
        "constraints",
        "loom_target",
        "transformations",
        "assumptions",
        "clarifications",
        "unsupported",
        "provenance",
        "notes",
        "design_spec_id",
        "application",
        "physical_dimensions",
        "colourways",
        "motifs",
        "panels",
        "construction",
    }
)


@dataclass(frozen=True, slots=True)
class AdapterInfo:
    """Version/config metadata recorded for every adapter call."""

    model_id: str
    model_version: str
    adapter_version: str
    prompt_template_version: str
    decoding_config: Mapping[str, object]
    provider: str = "local"

    def __post_init__(self) -> None:
        for name in (
            "model_id",
            "model_version",
            "adapter_version",
            "prompt_template_version",
            "provider",
        ):
            value = getattr(self, name)
            if not isinstance(value, str) or not value:
                raise GatewayError(f"adapter info {name} must be a non-empty string")
        if not isinstance(self.decoding_config, Mapping):
            raise GatewayError("adapter decoding_config must be an object")
        frozen = _freeze(dict(self.decoding_config))
        if not isinstance(frozen, Mapping):
            raise GatewayError("adapter decoding_config must be an object")
        object.__setattr__(self, "decoding_config", frozen)

    def to_document(self) -> dict[str, object]:
        return {
            "model_id": self.model_id,
            "model_version": self.model_version,
            "adapter_version": self.adapter_version,
            "prompt_template_version": self.prompt_template_version,
            "decoding_config": _thaw(self.decoding_config),
            "provider": self.provider,
        }

    @classmethod
    def from_document(cls, value: object) -> AdapterInfo:
        if not isinstance(value, Mapping):
            raise GatewayError("adapter info must be an object")
        required = {
            "model_id",
            "model_version",
            "adapter_version",
            "prompt_template_version",
            "decoding_config",
        }
        if not required <= set(value):
            raise GatewayError("adapter info is missing required fields")
        raw_decoding = value.get("decoding_config")
        if not isinstance(raw_decoding, Mapping):
            raise GatewayError("adapter decoding_config must be an object")
        provider = value.get("provider", "local")
        if not isinstance(provider, str):
            raise GatewayError("adapter provider must be a string")
        return cls(
            model_id=cast("str", value.get("model_id")),
            model_version=cast("str", value.get("model_version")),
            adapter_version=cast("str", value.get("adapter_version")),
            prompt_template_version=cast(
                "str", value.get("prompt_template_version")
            ),
            decoding_config=dict(raw_decoding),
            provider=provider,
        )


@dataclass(frozen=True, slots=True)
class ModelRunProvenance:
    """Deterministic ModelRun metadata (DR-NLP-002)."""

    info: AdapterInfo
    input_hash: str
    output_hash: str
    latency_ms: int
    attempt: int = 1
    schema_version: str = _MODEL_RUN_SCHEMA_VERSION
    run_id: str = ""

    def __post_init__(self) -> None:
        if self.schema_version != _MODEL_RUN_SCHEMA_VERSION:
            raise GatewayError("unsupported ModelRun schema version")
        if not isinstance(self.info, AdapterInfo):
            raise GatewayError("ModelRun info must be AdapterInfo")
        for name in ("input_hash", "output_hash"):
            value = getattr(self, name)
            if (
                not isinstance(value, str)
                or len(value) != 64
                or any(char not in "0123456789abcdef" for char in value)
            ):
                raise GatewayError(f"{name} must be a lowercase SHA-256 digest")
        if (
            isinstance(self.latency_ms, bool)
            or not isinstance(self.latency_ms, int)
            or self.latency_ms < 0
        ):
            raise GatewayError("latency_ms must be a non-negative integer")
        if (
            isinstance(self.attempt, bool)
            or not isinstance(self.attempt, int)
            or self.attempt < 1
        ):
            raise GatewayError("attempt must be a positive integer")
        identity = self.identity_document()
        expected_id = "mr_" + sha256_hex(identity)[:_RUN_ID_RE_LENGTH]
        if not self.run_id:
            object.__setattr__(self, "run_id", expected_id)
        elif self.run_id != expected_id:
            raise GatewayError("run_id does not match ModelRun identity")

    @property
    def model_id(self) -> str:
        return self.info.model_id

    @property
    def model_version(self) -> str:
        return self.info.model_version

    @property
    def adapter_version(self) -> str:
        return self.info.adapter_version

    @property
    def prompt_template_version(self) -> str:
        return self.info.prompt_template_version

    @property
    def decoding_config(self) -> Mapping[str, object]:
        return self.info.decoding_config

    def identity_document(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "model_id": self.info.model_id,
            "model_version": self.info.model_version,
            "adapter_version": self.info.adapter_version,
            "prompt_template_version": self.info.prompt_template_version,
            "decoding_config": _thaw(self.info.decoding_config),
            "provider": self.info.provider,
            "input_hash": self.input_hash,
            "output_hash": self.output_hash,
            "latency_ms": self.latency_ms,
            "attempt": self.attempt,
        }

    def to_document(self) -> dict[str, Any]:
        document = self.identity_document()
        document["run_id"] = self.run_id
        return document

    def canonical_json(self) -> str:
        return canonical_json(self.to_document())

    def content_hash(self) -> str:
        return sha256_hex(self.identity_document())

    @classmethod
    def from_document(cls, document: Mapping[str, Any]) -> ModelRunProvenance:
        if not isinstance(document, Mapping):
            raise GatewayError("ModelRun document must be an object")
        unknown = set(document) - (
            set(cls.__dataclass_fields__) - {"info"}
            | {
                "model_id",
                "model_version",
                "adapter_version",
                "prompt_template_version",
                "decoding_config",
                "provider",
            }
        )
        if unknown:
            raise GatewayError(
                "unknown ModelRun field(s): "
                + ", ".join(sorted(str(key) for key in unknown))
            )
        try:
            info = AdapterInfo(
                model_id=cast("str", document.get("model_id")),
                model_version=cast("str", document.get("model_version")),
                adapter_version=cast("str", document.get("adapter_version")),
                prompt_template_version=cast(
                    "str", document.get("prompt_template_version")
                ),
                decoding_config=cast("Mapping[str, object]", document.get("decoding_config")),
                provider=cast("str", document.get("provider", "local")),
            )
            return cls(
                info=info,
                input_hash=cast("str", document.get("input_hash")),
                output_hash=cast("str", document.get("output_hash")),
                latency_ms=cast("int", document.get("latency_ms")),
                attempt=cast("int", document.get("attempt", 1)),
                schema_version=cast("str", document.get("schema_version")),
                run_id=cast("str", document.get("run_id", "")),
            )
        except GatewayError:
            raise
        except (TypeError, ValueError) as error:
            raise GatewayError(f"malformed ModelRun: {error}") from error


class DesignSpecAdapter(Protocol):
    """Model/adapter boundary: untrusted JSON-shaped candidate in, never tools."""

    @property
    def info(self) -> AdapterInfo: ...

    def interpret(
        self,
        prompt: str,
        *,
        schema: Mapping[str, object] | None = None,
        context: Mapping[str, object] | None = None,
    ) -> object: ...


@dataclass(frozen=True, slots=True)
class GatewayOptions:
    max_input_chars: int = 4000
    timeout_seconds: float = 15.0
    max_repair_attempts: int = 1
    max_concurrent_calls: int = 4
    max_calls_per_minute: int | None = None
    rate_window_seconds: float = 60.0
    max_provider_retries: int = 0
    retry_backoff_seconds: float = 0.05

    def __post_init__(self) -> None:
        if (
            isinstance(self.max_input_chars, bool)
            or not isinstance(self.max_input_chars, int)
            or self.max_input_chars < 1
        ):
            raise GatewayError("max_input_chars must be a positive integer")
        if (
            isinstance(self.timeout_seconds, bool)
            or not isinstance(self.timeout_seconds, (int, float))
            or self.timeout_seconds <= 0
        ):
            raise GatewayError("timeout_seconds must be positive")
        if (
            isinstance(self.max_repair_attempts, bool)
            or not isinstance(self.max_repair_attempts, int)
            or self.max_repair_attempts < 0
            or self.max_repair_attempts > 3
        ):
            raise GatewayError("max_repair_attempts must be in 0..3")
        if (
            isinstance(self.max_concurrent_calls, bool)
            or not isinstance(self.max_concurrent_calls, int)
            or not 1 <= self.max_concurrent_calls <= 64
        ):
            raise GatewayError("max_concurrent_calls must be in 1..64")
        if self.max_calls_per_minute is not None and (
            isinstance(self.max_calls_per_minute, bool)
            or not isinstance(self.max_calls_per_minute, int)
            or self.max_calls_per_minute < 1
        ):
            raise GatewayError("max_calls_per_minute must be a positive integer or None")
        if (
            isinstance(self.rate_window_seconds, bool)
            or not isinstance(self.rate_window_seconds, (int, float))
            or self.rate_window_seconds <= 0
        ):
            raise GatewayError("rate_window_seconds must be positive")
        if (
            isinstance(self.max_provider_retries, bool)
            or not isinstance(self.max_provider_retries, int)
            or not 0 <= self.max_provider_retries <= 3
        ):
            raise GatewayError("max_provider_retries must be in 0..3")
        if (
            isinstance(self.retry_backoff_seconds, bool)
            or not isinstance(self.retry_backoff_seconds, (int, float))
            or not 0 <= self.retry_backoff_seconds <= 5
        ):
            raise GatewayError("retry_backoff_seconds must be in 0..5")


@dataclass(frozen=True, slots=True)
class GatewayResult:
    """Structured result of interpretation/compilation: never free-form prose."""

    status: str
    design_spec: DesignSpec | None
    dsl_source: str | None = None
    dsl_origin: str | None = None
    compile_result: CompileResult | None = None
    diagnostics: tuple[Diagnostic, ...] = ()
    model_run: ModelRunProvenance | None = None
    repair_attempts: int = 0
    prompt_hash: str | None = None

    def __post_init__(self) -> None:
        if self.status not in ("ok", "clarify", "unsupported", "error"):
            raise GatewayError("invalid GatewayResult status")
        diagnostics = tuple(sorted(self.diagnostics, key=Diagnostic.sort_key))
        object.__setattr__(self, "diagnostics", diagnostics)
        if (
            isinstance(self.repair_attempts, bool)
            or not isinstance(self.repair_attempts, int)
            or self.repair_attempts < 0
        ):
            raise GatewayError("repair_attempts must be a non-negative integer")

    @property
    def ok(self) -> bool:
        return (
            self.status == "ok"
            and self.design_spec is not None
            and self.design_spec.status == DesignSpecStatus.OK
            and self.dsl_source is not None
            and self.compile_result is not None
            and self.compile_result.ok
        )

    @property
    def error_codes(self) -> tuple[str, ...]:
        return tuple(item.code.value for item in self.diagnostics)

    def to_document(self) -> dict[str, Any]:
        document: dict[str, Any] = {
            "artifact_type": "language_result",
            "schema_version": DESIGN_SPEC_SCHEMA_VERSION,
            "status": self.status,
            "ok": self.ok,
            "design_spec": (
                self.design_spec.to_document()
                if self.design_spec is not None
                else None
            ),
            "dsl_source": self.dsl_source,
            "dsl_origin": self.dsl_origin,
            "diagnostics": [item.to_dict() for item in self.diagnostics],
            "model_run": (
                self.model_run.to_document() if self.model_run is not None else None
            ),
            "repair_attempts": self.repair_attempts,
            "prompt_hash": self.prompt_hash,
        }
        if self.compile_result is not None:
            document["compile_report"] = self.compile_result.report.to_dict()
            document["ir_hash"] = (
                self.compile_result.ir.content_hash()
                if self.compile_result.ir is not None
                else None
            )
            document["ir"] = (
                self.compile_result.ir.to_document()
                if self.compile_result.ir is not None
                else None
            )
        return document

    def canonical_json(self) -> str:
        return canonical_json(self.to_document())


def _diagnostic(
    code: ErrorCode,
    message: str,
    *,
    stage: Stage = Stage.SEMANTIC,
    expected: tuple[str, ...] = (),
    actual: str | None = None,
) -> Diagnostic:
    return Diagnostic(
        code=code,
        severity=Severity.ERROR,
        message=message,
        stage=stage,
        expected=expected,
        actual=actual,
    )


def _hash_prompt(prompt: str) -> str:
    return sha256_hex({"prompt": prompt})


def _hash_output(output: object) -> str:
    try:
        return sha256_hex({"output": output})
    except (TypeError, ValueError):
        return sha256_hex({"output_repr": repr(output)})


def _validate_candidate(candidate: Mapping[str, object]) -> DesignSpec:
    unknown = set(candidate) - _CANDIDATE_FIELDS
    if unknown:
        raise DesignSpecError(
            "unknown candidate field(s): "
            + ", ".join(sorted(str(key) for key in unknown))
        )
    if "status" not in candidate:
        raise DesignSpecError("candidate must include status")
    raw_status = candidate.get("status")
    if not isinstance(raw_status, str) or raw_status not in (
        "ok",
        "clarify",
        "unsupported",
    ):
        raise DesignSpecError("status must be ok|clarify|unsupported")
    raw_structure = candidate.get("structure")
    if raw_structure is not None and (
        not isinstance(raw_structure, str)
        or raw_structure not in STRUCTURE_SPECS
    ):
        raise DesignSpecError(
            f"structure {raw_structure!r} is not in the frozen R1 registry"
        )
    raw_variant = candidate.get("variant")
    if raw_variant is not None:
        if not isinstance(raw_variant, str):
            raise DesignSpecError("variant must be a string or null")
        if (
            raw_structure is not None
            and raw_status == "ok"
            and not STRUCTURE_SPECS[raw_structure].supports(raw_variant)
        ):
            raise DesignSpecError(
                f"variant {raw_variant!r} is not supported for {raw_structure}"
            )
    raw_schema = candidate.get("schema_version", DESIGN_SPEC_SCHEMA_VERSION)
    if raw_schema != DESIGN_SPEC_SCHEMA_VERSION:
        raise DesignSpecError(f"unsupported schema_version {raw_schema!r}")
    supplied_id = candidate.get("design_spec_id")
    stripped = {
        key: value for key, value in candidate.items() if key != "design_spec_id"
    }
    spec = normalize_design_spec(stripped)
    if raw_status == "ok" and spec.status != DesignSpecStatus.OK:
        raise DesignSpecError(
            "candidate claimed status 'ok' but the normalized DesignSpec is "
            f"{spec.status.value}: "
            + "; ".join(item.reason for item in spec.clarifications)
            + "; ".join(item.reason for item in spec.unsupported)
        )
    if supplied_id is not None and (
        not isinstance(supplied_id, str) or supplied_id != spec.design_spec_id
    ):
        raise DesignSpecError("candidate design_spec_id does not match DesignSpec")
    return spec


class LanguageGateway:
    """Bounded, timeout-safe, provenance-recording NL → DesignSpec → DSL → IR gateway."""

    def __init__(self, options: GatewayOptions | None = None) -> None:
        if options is not None and not isinstance(options, GatewayOptions):
            raise GatewayError("options must be GatewayOptions or None")
        self.options = options or GatewayOptions()
        self._rate_lock = threading.Lock()
        self._call_times: deque[float] = deque()
        self._concurrency = threading.BoundedSemaphore(
            self.options.max_concurrent_calls
        )

    def _check_rate_limit(self) -> Diagnostic | None:
        limit = self.options.max_calls_per_minute
        if limit is None:
            return None
        now = time.monotonic()
        cutoff = now - self.options.rate_window_seconds
        with self._rate_lock:
            while self._call_times and self._call_times[0] <= cutoff:
                self._call_times.popleft()
            if len(self._call_times) >= limit:
                return _diagnostic(
                    ErrorCode.NLP_RATE_LIMITED,
                    f"inference rate limit exceeded ({limit} calls per "
                    f"{self.options.rate_window_seconds} s).",
                    stage=Stage.RUNTIME,
                )
            self._call_times.append(now)
        return None

    def _error_result(
        self,
        diagnostic: Diagnostic,
        *,
        prompt_hash: str | None,
        design_spec: DesignSpec | None = None,
        model_run: ModelRunProvenance | None = None,
        repair_attempts: int = 0,
        compile_result: CompileResult | None = None,
        dsl_source: str | None = None,
        dsl_origin: str | None = None,
    ) -> GatewayResult:
        return GatewayResult(
            status="error",
            design_spec=design_spec,
            dsl_source=dsl_source,
            dsl_origin=dsl_origin,
            compile_result=compile_result,
            diagnostics=(diagnostic,),
            model_run=model_run,
            repair_attempts=repair_attempts,
            prompt_hash=prompt_hash,
        )

    def _normalize_prompt(self, prompt: object) -> tuple[str | None, Diagnostic | None]:
        if not isinstance(prompt, str):
            return None, _diagnostic(
                ErrorCode.NLP_INVALID_INPUT,
                "prompt must be a string.",
                expected=("string prompt",),
                actual=type(prompt).__name__,
            )
        normalized = prompt.strip()
        if not normalized:
            return None, _diagnostic(
                ErrorCode.NLP_INVALID_INPUT,
                "prompt must not be empty.",
                expected=("non-empty prompt",),
                actual="empty",
            )
        if len(normalized) > self.options.max_input_chars:
            return None, _diagnostic(
                ErrorCode.NLP_INVALID_INPUT,
                f"prompt length {len(normalized)} exceeds the configured limit "
                f"{self.options.max_input_chars}.",
                expected=(f"<= {self.options.max_input_chars} characters",),
                actual=str(len(normalized)),
            )
        return normalized, None

    def _call_adapter(
        self, adapter: DesignSpecAdapter, prompt: str, context: Mapping[str, object]
    ) -> object:
        if not hasattr(adapter, "info") or not isinstance(
            adapter.info, AdapterInfo
        ):
            raise AdapterError("adapter must expose AdapterInfo as .info")
        interpret = getattr(adapter, "interpret", None)
        if not callable(interpret):
            raise AdapterError("adapter must implement interpret()")
        if not self._concurrency.acquire(blocking=False):
            raise AdapterError(
                "concurrent inference limit exceeded",
                code=ErrorCode.NLP_CONCURRENCY_EXCEEDED,
            )
        executor = ThreadPoolExecutor(max_workers=1)
        try:
            future = executor.submit(
                interpret,
                prompt,
                schema=design_spec_json_schema(),
                context=context,
            )
            try:
                return future.result(timeout=self.options.timeout_seconds)
            except FutureTimeoutError as error:
                raise AdapterTimeoutError(
                    f"adapter call exceeded timeout of {self.options.timeout_seconds} s"
                ) from error
        finally:
            executor.shutdown(wait=False, cancel_futures=True)
            self._concurrency.release()

    def interpret(
        self,
        prompt: object,
        adapter: DesignSpecAdapter,
        *,
        context: Mapping[str, object] | None = None,
    ) -> GatewayResult:
        normalized, input_error = self._normalize_prompt(prompt)
        if input_error is not None or normalized is None:
            return GatewayResult(
                status="error",
                design_spec=None,
                diagnostics=(input_error,) if input_error is not None else (),
            )
        prompt_hash = _hash_prompt(normalized)
        limited = self._check_rate_limit()
        if limited is not None:
            return GatewayResult(
                status="error",
                design_spec=None,
                diagnostics=(limited,),
                prompt_hash=prompt_hash,
            )
        attempt_context: dict[str, object] = dict(context or {})
        last_model_run: ModelRunProvenance | None = None
        last_diagnostic: Diagnostic | None = None
        total_attempts = self.options.max_repair_attempts + 1
        for attempt in range(1, total_attempts + 1):
            started = time.perf_counter()
            raw: object | None = None
            provider_failure: BaseException | None = None
            for provider_try in range(self.options.max_provider_retries + 1):
                try:
                    raw = self._call_adapter(adapter, normalized, attempt_context)
                    provider_failure = None
                    break
                except AdapterTimeoutError as error:
                    return GatewayResult(
                        status="error",
                        design_spec=None,
                        diagnostics=(
                            _diagnostic(
                                ErrorCode.NLP_MODEL_TIMEOUT,
                                error.message,
                                stage=Stage.RUNTIME,
                            ),
                        ),
                        prompt_hash=prompt_hash,
                        repair_attempts=attempt - 1,
                    )
                except AdapterError as error:
                    return GatewayResult(
                        status="error",
                        design_spec=None,
                        diagnostics=(error.to_diagnostic(stage=Stage.RUNTIME),),
                        prompt_hash=prompt_hash,
                        repair_attempts=attempt - 1,
                    )
                except Exception as error:  # adapter boundary: untrusted failure
                    provider_failure = error
                    if provider_try < self.options.max_provider_retries:
                        if self.options.retry_backoff_seconds > 0:
                            time.sleep(
                                self.options.retry_backoff_seconds * (2**provider_try)
                            )
                        continue
                    break
            if provider_failure is not None:
                return GatewayResult(
                    status="error",
                    design_spec=None,
                    diagnostics=(
                        _diagnostic(
                            ErrorCode.NLP_PROVIDER_UNAVAILABLE,
                            f"adapter call failed: {type(provider_failure).__name__}",
                            stage=Stage.RUNTIME,
                        ),
                    ),
                    prompt_hash=prompt_hash,
                    repair_attempts=attempt - 1,
                )
            latency_ms = max(0, round((time.perf_counter() - started) * 1000))
            info = adapter.info
            last_model_run = ModelRunProvenance(
                info=info,
                input_hash=prompt_hash,
                output_hash=_hash_output(raw),
                latency_ms=latency_ms,
                attempt=attempt,
            )
            try:
                if isinstance(raw, DesignSpec):
                    spec = raw
                    if not spec.verify():
                        raise DesignSpecError("adapter returned an invalid DesignSpec")
                elif isinstance(raw, Mapping):
                    spec = _validate_candidate(cast("Mapping[str, object]", raw))
                else:
                    raise DesignSpecError(
                        "adapter output must be a design-spec object or DesignSpec"
                    )
            except DesignSpecError as error:
                diagnostic = _diagnostic(
                    ErrorCode.NLP_SCHEMA_INVALID,
                    str(error),
                    expected=("schema-valid DesignSpec candidate",),
                    actual="invalid candidate",
                )
                last_diagnostic = diagnostic
                if attempt < total_attempts:
                    attempt_context = {
                        **attempt_context,
                        "previous_error": str(error),
                        "previous_diagnostics": [diagnostic.to_dict()],
                        "repair_attempt": attempt,
                    }
                    continue
                return GatewayResult(
                    status="error",
                    design_spec=None,
                    diagnostics=(diagnostic,),
                    model_run=last_model_run,
                    repair_attempts=self.options.max_repair_attempts,
                    prompt_hash=prompt_hash,
                )
            status = spec.status.value
            return GatewayResult(
                status=status,
                design_spec=spec,
                model_run=last_model_run,
                repair_attempts=attempt - 1,
                prompt_hash=prompt_hash,
            )
        # pragma: no cover - loop always returns
        return GatewayResult(
            status="error",
            design_spec=None,
            diagnostics=(
                last_diagnostic
                or _diagnostic(
                    ErrorCode.NLP_MODEL_REPAIR_EXHAUSTED,
                    "bounded repair attempts exhausted.",
                    stage=Stage.RUNTIME,
                ),
            ),
            model_run=last_model_run,
            repair_attempts=self.options.max_repair_attempts,
            prompt_hash=prompt_hash,
        )

    def interpret_and_compile(
        self,
        prompt: object,
        adapter: DesignSpecAdapter,
        *,
        context: Mapping[str, object] | None = None,
        model_dsl: bool = False,
    ) -> GatewayResult:
        result = self.interpret(prompt, adapter, context=context)
        if result.status != "ok" or result.design_spec is None:
            return result
        spec = result.design_spec
        if model_dsl:
            return self._compile_model_dsl(spec, adapter, result, context=context)
        try:
            dsl_source = emit_dsl(spec)
        except EmitterError as error:
            return self._error_result(
                error.to_diagnostic(),
                prompt_hash=result.prompt_hash,
                design_spec=spec,
                model_run=result.model_run,
                repair_attempts=result.repair_attempts,
            )
        compiled = compile_source(dsl_source)
        if not compiled.ok or compiled.ir is None:
            return GatewayResult(
                status="error",
                design_spec=spec,
                dsl_source=dsl_source,
                dsl_origin="deterministic",
                compile_result=compiled,
                diagnostics=tuple(
                    item
                    for item in compiled.report.diagnostics
                    if item.severity == Severity.ERROR
                )
                or (
                    _diagnostic(
                        ErrorCode.NLP_DSL_INVALID,
                        "deterministic DSL emission did not compile.",
                    ),
                ),
                model_run=result.model_run,
                repair_attempts=result.repair_attempts,
                prompt_hash=result.prompt_hash,
            )
        return GatewayResult(
            status="ok",
            design_spec=spec,
            dsl_source=dsl_source,
            dsl_origin="deterministic",
            compile_result=compiled,
            diagnostics=(),
            model_run=result.model_run,
            repair_attempts=result.repair_attempts,
            prompt_hash=result.prompt_hash,
        )

    def _compile_model_dsl(
        self,
        spec: DesignSpec,
        adapter: DesignSpecAdapter,
        interpretation: GatewayResult,
        *,
        context: Mapping[str, object] | None,
    ) -> GatewayResult:
        generate = getattr(adapter, "generate_dsl", None)
        if not callable(generate):
            return self._error_result(
                _diagnostic(
                    ErrorCode.NLP_PROVIDER_UNAVAILABLE,
                    "adapter does not implement optional generate_dsl().",
                    expected=("generate_dsl(spec, context)",),
                    actual="missing",
                ),
                prompt_hash=interpretation.prompt_hash,
                design_spec=spec,
                model_run=interpretation.model_run,
                repair_attempts=interpretation.repair_attempts,
            )
        info = adapter.info
        spec_hash = spec.content_hash()
        repair_context: dict[str, object] = dict(context or {})
        last_compile: CompileResult | None = None
        last_source: str | None = None
        last_model_run: ModelRunProvenance | None = None
        total_attempts = self.options.max_repair_attempts + 1
        for attempt in range(1, total_attempts + 1):
            started = time.perf_counter()
            try:
                source = self._call_dsl_provider(
                    generate, spec, repair_context
                )
            except AdapterTimeoutError as error:
                return GatewayResult(
                    status="error",
                    design_spec=spec,
                    diagnostics=(
                        _diagnostic(
                            ErrorCode.NLP_MODEL_TIMEOUT,
                            error.message,
                            stage=Stage.RUNTIME,
                        ),
                    ),
                    model_run=last_model_run or interpretation.model_run,
                    repair_attempts=attempt - 1,
                    prompt_hash=interpretation.prompt_hash,
                )
            except AdapterError as error:
                return GatewayResult(
                    status="error",
                    design_spec=spec,
                    diagnostics=(error.to_diagnostic(stage=Stage.RUNTIME),),
                    model_run=last_model_run or interpretation.model_run,
                    repair_attempts=attempt - 1,
                    prompt_hash=interpretation.prompt_hash,
                )
            except Exception as error:
                return GatewayResult(
                    status="error",
                    design_spec=spec,
                    diagnostics=(
                        _diagnostic(
                            ErrorCode.NLP_DSL_INVALID,
                            f"model DSL generation failed: {type(error).__name__}",
                        ),
                    ),
                    model_run=last_model_run or interpretation.model_run,
                    repair_attempts=attempt - 1,
                    prompt_hash=interpretation.prompt_hash,
                )
            latency_ms = max(0, round((time.perf_counter() - started) * 1000))
            last_model_run = ModelRunProvenance(
                info=info,
                input_hash=spec_hash,
                output_hash=_hash_output(source),
                latency_ms=latency_ms,
                attempt=attempt,
            )
            if not isinstance(source, str) or not source.strip():
                diagnostic = _diagnostic(
                    ErrorCode.NLP_DSL_INVALID,
                    "model-authored DSL must be a non-empty string.",
                    expected=("non-empty DSL source string",),
                    actual=type(source).__name__,
                )
                if attempt < total_attempts:
                    repair_context = {
                        **repair_context,
                        "previous_error": diagnostic.message,
                        "previous_diagnostics": [diagnostic.to_dict()],
                        "repair_attempt": attempt,
                    }
                    continue
                return GatewayResult(
                    status="error",
                    design_spec=spec,
                    diagnostics=(diagnostic,),
                    model_run=last_model_run,
                    repair_attempts=attempt - 1,
                    prompt_hash=interpretation.prompt_hash,
                )
            last_source = source
            compiled = compile_source(source)
            last_compile = compiled
            if compiled.ok and compiled.ir is not None:
                return GatewayResult(
                    status="ok",
                    design_spec=spec,
                    dsl_source=source,
                    dsl_origin="model",
                    compile_result=compiled,
                    diagnostics=(),
                    model_run=last_model_run,
                    repair_attempts=attempt - 1,
                    prompt_hash=interpretation.prompt_hash,
                )
            errors = tuple(
                item
                for item in compiled.report.diagnostics
                if item.severity == Severity.ERROR
            ) or (
                _diagnostic(
                    ErrorCode.NLP_DSL_INVALID,
                    "model-authored DSL failed compilation.",
                ),
            )
            if attempt < total_attempts:
                repair_context = {
                    **repair_context,
                    "previous_error": errors[0].message,
                    "previous_diagnostics": [item.to_dict() for item in errors],
                    "repair_attempt": attempt,
                }
                continue
            return GatewayResult(
                status="error",
                design_spec=spec,
                dsl_source=None,
                dsl_origin="model",
                compile_result=last_compile,
                diagnostics=errors,
                model_run=last_model_run,
                repair_attempts=attempt - 1,
                prompt_hash=interpretation.prompt_hash,
            )
        return GatewayResult(
            status="error",
            design_spec=spec,
            dsl_source=last_source,
            dsl_origin="model",
            compile_result=last_compile,
            diagnostics=(
                _diagnostic(
                    ErrorCode.NLP_MODEL_REPAIR_EXHAUSTED,
                    "bounded model-DSL repair attempts exhausted.",
                    stage=Stage.RUNTIME,
                ),
            ),
            model_run=last_model_run or interpretation.model_run,
            repair_attempts=self.options.max_repair_attempts,
            prompt_hash=interpretation.prompt_hash,
        )

    def _call_dsl_provider(
        self,
        generate: Callable[..., object],
        spec: DesignSpec,
        context: Mapping[str, object],
    ) -> object:
        if not self._concurrency.acquire(blocking=False):
            raise AdapterError(
                "concurrent inference limit exceeded",
                code=ErrorCode.NLP_CONCURRENCY_EXCEEDED,
            )
        executor = ThreadPoolExecutor(max_workers=1)
        try:
            future = executor.submit(generate, spec, context=context)
            try:
                return future.result(timeout=self.options.timeout_seconds)
            except FutureTimeoutError as error:
                raise AdapterTimeoutError(
                    f"model DSL call exceeded timeout of {self.options.timeout_seconds} s"
                ) from error
        finally:
            executor.shutdown(wait=False, cancel_futures=True)
            self._concurrency.release()

    def approve_assumption(
        self, spec: DesignSpec, field: str, *, rationale: str | None = None
    ) -> DesignSpec:
        if not isinstance(spec, DesignSpec):
            raise GatewayError("approve_assumption requires a DesignSpec")
        if not isinstance(field, str) or not field:
            raise GatewayError("assumption field must be a non-empty string")
        found = False
        assumptions = []
        for assumption in spec.assumptions:
            if assumption.field == field:
                found = True
                assumptions.append(replace(assumption, approved=True))
            else:
                assumptions.append(assumption)
        if not found:
            raise GatewayError(f"no assumption exists for field {field!r}")
        rationale_text = rationale or next(
            item.rationale for item in spec.assumptions if item.field == field
        )
        provenance = dict(spec.provenance)
        provenance[field] = FieldProvenance(
            ProvenanceSource.INFERRED, rationale_text
        )
        return replace(
            spec,
            assumptions=tuple(assumptions),
            provenance=provenance,
        )


class FakeAdapter:
    """Deterministic test adapter: scripted responses, delays or optional DSL."""

    def __init__(
        self,
        responses: Mapping[str, object] | Callable[[str, Mapping[str, object] | None], object],
        *,
        dsl_responses: (
            Mapping[str, object]
            | Callable[[DesignSpec, Mapping[str, object] | None], object]
            | None
        ) = None,
        info: AdapterInfo | None = None,
        delay_seconds: float = 0.0,
    ) -> None:
        self._responses = responses
        self._dsl_responses = dsl_responses
        self._delay_seconds = delay_seconds
        self.info = info or AdapterInfo(
            model_id="fake-adapter",
            model_version="1.0",
            adapter_version="fake-1.0",
            prompt_template_version="fake-template-1.0",
            decoding_config={"temperature": 0, "max_new_tokens": 256},
            provider="test",
        )

    def interpret(
        self,
        prompt: str,
        *,
        schema: Mapping[str, object] | None = None,
        context: Mapping[str, object] | None = None,
    ) -> object:
        del schema
        if self._delay_seconds > 0:
            time.sleep(self._delay_seconds)
        if callable(self._responses):
            return self._responses(prompt, context)
        if prompt not in self._responses:
            raise AdapterError(f"fake adapter has no response for {prompt!r}")
        response = self._responses[prompt]
        if isinstance(response, Exception):
            raise response
        return copy.deepcopy(response)

    def generate_dsl(
        self,
        spec: DesignSpec,
        *,
        schema: Mapping[str, object] | None = None,
        context: Mapping[str, object] | None = None,
    ) -> object:
        del schema
        if self._dsl_responses is None:
            raise AdapterError("fake adapter has no DSL provider configured")
        if self._delay_seconds > 0:
            time.sleep(self._delay_seconds)
        if callable(self._dsl_responses):
            return self._dsl_responses(spec, context)
        key = spec.design_id or "weave-design"
        if key not in self._dsl_responses:
            raise AdapterError(f"fake adapter has no DSL response for {key!r}")
        response = self._dsl_responses[key]
        if isinstance(response, Exception):
            raise response
        return response


__all__ = [
    "AdapterInfo",
    "DesignSpecAdapter",
    "FakeAdapter",
    "GatewayOptions",
    "GatewayResult",
    "LanguageGateway",
    "ModelRunProvenance",
]
