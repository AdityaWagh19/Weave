"""Deterministic DesignSession state machine for creative weaving.

The session is intentionally separate from the P5 loom simulator state machine:
it orchestrates NL interpretation through the contained LanguageGateway,
clarification, deterministic patch/update, validation, creative lowering,
draft/simulation realization and preview generation.
"""

from __future__ import annotations

import copy
from collections.abc import Mapping
from dataclasses import dataclass, field
from enum import StrEnum
from types import MappingProxyType
from typing import cast

from weave_compiler import CompileResult, WeaveIR, compile_source
from weave_domain.canonical import canonical_json
from weave_drafts import DraftOptions, ProfileLike
from weave_language import (
    Clarification,
    DesignSpec,
    DesignSpecError,
    DesignSpecStatus,
    GatewayResult,
    LanguageGateway,
    UnsupportedItem,
    emit_dsl,
    model_target_from_spec,
    normalize_design_spec,
)
from weave_language.adapter import DesignSpecAdapter
from weave_simulator import SimulatorOptions
from weave_validation import ValidationOptions

from weave_design.errors import DesignError, SessionError
from weave_design.lowering import CapabilityLimitation, LoweringResult
from weave_design.preview import (
    DesignPreview,
    build_design_preview,
    preview_summary,
)
from weave_design.realization import RealizationResult, realize_design

SESSION_SCHEMA_VERSION = "1.0"


class SessionState(StrEnum):
    CREATED = "created"
    AWAITING_CLARIFICATION = "awaiting_clarification"
    INTERPRETED = "interpreted"
    VALIDATED = "validated"
    REALIZED = "realized"
    COMPLETED = "completed"
    UNSUPPORTED = "unsupported"
    FAILED = "failed"


@dataclass(frozen=True, slots=True)
class SessionEvent:
    sequence: int
    state: SessionState
    action: str
    message: str
    design_spec_id: str | None = None
    design_spec_hash: str | None = None
    data: Mapping[str, object] = field(default_factory=lambda: MappingProxyType({}))

    def __post_init__(self) -> None:
        if self.sequence < 1:
            raise SessionError("SESSION_INVALID_EVENT", "event sequence must be positive")
        if not isinstance(self.action, str) or not self.action:
            raise SessionError("SESSION_INVALID_EVENT", "event action required")
        if not isinstance(self.message, str) or not self.message:
            raise SessionError("SESSION_INVALID_EVENT", "event message required")
        if isinstance(self.state, str) and not isinstance(self.state, SessionState):
            object.__setattr__(self, "state", SessionState(self.state))
        object.__setattr__(self, "data", MappingProxyType(dict(self.data)))

    def to_document(self) -> dict[str, object]:
        return {
            "sequence": self.sequence,
            "state": self.state.value,
            "action": self.action,
            "message": self.message,
            "design_spec_id": self.design_spec_id,
            "design_spec_hash": self.design_spec_hash,
            "data": dict(self.data),
        }


@dataclass(frozen=True, slots=True)
class SessionResult:
    """Immutable snapshot of a DesignSession state."""

    state: SessionState
    design_spec: DesignSpec | None
    dsl_source: str | None
    ir: WeaveIR | None
    clarifications: tuple[Clarification, ...]
    unsupported: tuple[UnsupportedItem, ...]
    gateway_result: GatewayResult | None
    lowering: LoweringResult | None
    realization: RealizationResult | None
    preview: DesignPreview | None
    limitations: tuple[CapabilityLimitation, ...]
    history: tuple[SessionEvent, ...]
    error: str | None = None
    error_code: str | None = None
    schema_version: str = SESSION_SCHEMA_VERSION

    @property
    def status(self) -> str:
        if self.state == SessionState.COMPLETED:
            if self.realization is not None:
                return self.realization.status
            return "ok"
        if self.state == SessionState.AWAITING_CLARIFICATION:
            return "clarify"
        if self.state == SessionState.UNSUPPORTED:
            return "unsupported"
        if self.state == SessionState.FAILED:
            return "failed"
        return "in_progress"

    @property
    def ok(self) -> bool:
        return self.state == SessionState.COMPLETED

    @property
    def error_codes(self) -> tuple[str, ...]:
        if self.gateway_result is not None and self.gateway_result.status == "error":
            return self.gateway_result.error_codes
        return (self.error_code,) if self.error_code else ()

    def to_document(self) -> dict[str, object]:
        return {
            "artifact_type": "design_session_result",
            "schema_version": self.schema_version,
            "state": self.state.value,
            "status": self.status,
            "ok": self.ok,
            "design_spec": (
                self.design_spec.to_document()
                if self.design_spec is not None
                else None
            ),
            "dsl_source": self.dsl_source,
            "ir_hash": self.ir.content_hash() if self.ir is not None else None,
            "gateway": (
                {
                    "status": self.gateway_result.status,
                    "ok": self.gateway_result.ok,
                    "repair_attempts": self.gateway_result.repair_attempts,
                    "prompt_hash": self.gateway_result.prompt_hash,
                    "error_codes": list(self.gateway_result.error_codes),
                }
                if self.gateway_result is not None
                else None
            ),
            "clarifications": [
                item.to_document() for item in self.clarifications
            ],
            "unsupported": [
                item.to_document() for item in self.unsupported
            ],
            "lowering": self.lowering.to_document() if self.lowering is not None else None,
            "realization": (
                self.realization.to_document() if self.realization is not None else None
            ),
            "preview": (
                preview_summary(self.preview) if self.preview is not None else None
            ),
            "limitations": [item.to_document() for item in self.limitations],
            "history": [item.to_document() for item in self.history],
            "error": self.error,
            "error_code": self.error_code,
        }

    def canonical_json(self) -> str:
        return canonical_json(self.to_document())


def _plain_json(value: object, path: str) -> object:
    if value is None or isinstance(value, (str, bool, int)):
        return value
    if isinstance(value, float):
        raise SessionError(
            "DESIGN_PATCH_INVALID",
            f"patch value at {path} must not be a float",
        )
    if isinstance(value, Mapping):
        result: dict[str, object] = {}
        for key, item in value.items():
            if not isinstance(key, str) or not key:
                raise SessionError(
                    "DESIGN_PATCH_INVALID",
                    f"patch mapping at {path} requires non-empty string keys",
                )
            result[key] = _plain_json(item, f"{path}.{key}")
        return result
    if isinstance(value, (list, tuple)):
        return [_plain_json(item, f"{path}[]") for item in value]
    raise SessionError(
        "DESIGN_PATCH_INVALID",
        f"unsupported patch value type {type(value).__name__} at {path}",
    )


def _merge_patch(
    base: dict[str, object], patch: Mapping[str, object], *, path: str = ""
) -> dict[str, object]:
    result = copy.deepcopy(base)
    for key, raw_value in patch.items():
        if not isinstance(key, str) or not key:
            raise SessionError(
                "DESIGN_PATCH_INVALID",
                "patch keys must be non-empty strings",
            )
        location = f"{path}.{key}" if path else key
        if raw_value is None:
            result.pop(key, None)
            continue
        value = _plain_json(raw_value, location)
        existing = result.get(key)
        if isinstance(value, dict) and isinstance(existing, Mapping):
            result[key] = _merge_patch(
                cast("dict[str, object]", dict(existing)),
                cast("dict[str, object]", value),
                path=location,
            )
        else:
            result[key] = value
    return result


class DesignSession:
    """Stateful deterministic creative design workflow."""

    def __init__(
        self,
        gateway: LanguageGateway | None = None,
        *,
        profile: ProfileLike = None,
        draft_options: DraftOptions | None = None,
        validation_options: ValidationOptions | None = None,
        simulation_options: SimulatorOptions | None = None,
    ) -> None:
        if gateway is not None and not isinstance(gateway, LanguageGateway):
            raise SessionError("SESSION_INVALID_CONFIGURATION", "gateway must be LanguageGateway")
        self.gateway = gateway or LanguageGateway()
        self.profile = profile
        self.draft_options = draft_options
        self.validation_options = validation_options
        self.simulation_options = simulation_options

        self.state = SessionState.CREATED
        self.design_spec: DesignSpec | None = None
        self.dsl_source: str | None = None
        self.ir: WeaveIR | None = None
        self.gateway_result: GatewayResult | None = None
        self.compile_result: CompileResult | None = None
        self.lowering: LoweringResult | None = None
        self.realization: RealizationResult | None = None
        self.preview: DesignPreview | None = None
        self.error: str | None = None
        self.error_code: str | None = None
        self._history: list[SessionEvent] = []

    @property
    def history(self) -> tuple[SessionEvent, ...]:
        return tuple(self._history)

    @property
    def clarifications(self) -> tuple[Clarification, ...]:
        if self.design_spec is None:
            return ()
        return tuple(self.design_spec.clarifications)

    @property
    def unsupported(self) -> tuple[UnsupportedItem, ...]:
        if self.design_spec is None:
            return ()
        return tuple(self.design_spec.unsupported)

    @property
    def limitations(self) -> tuple[CapabilityLimitation, ...]:
        if self.realization is not None:
            return tuple(self.realization.limitations)
        if self.lowering is not None:
            return tuple(self.lowering.limitations)
        return ()

    def _record(
        self,
        state: SessionState,
        action: str,
        message: str,
        *,
        data: Mapping[str, object] | None = None,
    ) -> None:
        self.state = state
        spec = self.design_spec
        event = SessionEvent(
            sequence=len(self._history) + 1,
            state=state,
            action=action,
            message=message,
            design_spec_id=spec.design_spec_id if spec is not None else None,
            design_spec_hash=spec.content_hash() if spec is not None else None,
            data=data or {},
        )
        self._history.append(event)

    def snapshot(self) -> SessionResult:
        return SessionResult(
            state=self.state,
            design_spec=self.design_spec,
            dsl_source=self.dsl_source,
            ir=self.ir,
            clarifications=self.clarifications,
            unsupported=self.unsupported,
            gateway_result=self.gateway_result,
            lowering=self.lowering,
            realization=self.realization,
            preview=self.preview,
            limitations=self.limitations,
            history=self.history,
            error=self.error,
            error_code=self.error_code,
        )

    def reset(self) -> SessionResult:
        self.state = SessionState.CREATED
        self.design_spec = None
        self.dsl_source = None
        self.ir = None
        self.gateway_result = None
        self.compile_result = None
        self.lowering = None
        self.realization = None
        self.preview = None
        self.error = None
        self.error_code = None
        self._history.clear()
        self._record(SessionState.CREATED, "reset", "session reset")
        return self.snapshot()

    def submit(
        self,
        prompt: str,
        adapter: DesignSpecAdapter,
        *,
        context: Mapping[str, object] | None = None,
    ) -> SessionResult:
        """Interpret a natural-language request and run the creative pipeline."""
        self.design_spec = None
        self.dsl_source = None
        self.ir = None
        self.compile_result = None
        self.lowering = None
        self.realization = None
        self.preview = None
        self.error = None
        self.error_code = None
        result = self.gateway.interpret_and_compile(
            prompt, adapter, context=context
        )
        self.gateway_result = result
        return self._handle_gateway_result(result)

    def answer(
        self,
        text: str,
        adapter: DesignSpecAdapter,
        *,
        context: Mapping[str, object] | None = None,
    ) -> SessionResult:
        """Re-interpret after a clarification, passing prior context to the adapter."""
        if self.state != SessionState.AWAITING_CLARIFICATION:
            raise SessionError(
                "SESSION_NOT_AWAITING_CLARIFICATION",
                "answer() requires a session awaiting clarification",
            )
        merged_context: dict[str, object] = dict(context or {})
        if self.design_spec is not None:
            merged_context.setdefault(
                "previous_design_spec", self.design_spec.to_document()
            )
            merged_context.setdefault(
                "clarifications",
                [item.to_document() for item in self.design_spec.clarifications],
            )
        self._record(
            SessionState.AWAITING_CLARIFICATION,
            "answer",
            "clarification answer received",
        )
        return self.submit(text, adapter, context=merged_context)

    def update(self, patch: Mapping[str, object]) -> SessionResult:
        """Deterministically patch the current spec and re-run the pipeline."""
        if self.design_spec is None:
            raise SessionError(
                "SESSION_NO_DESIGN",
                "update() requires an interpreted design spec",
            )
        if not isinstance(patch, Mapping):
            raise SessionError("DESIGN_PATCH_INVALID", "patch must be a mapping")
        base = cast(
            "dict[str, object]",
            _plain_json(model_target_from_spec(self.design_spec), "base"),
        )
        # Clear prior clarification/unsupported artefacts so the patched design
        # can be re-normalized from scratch.
        base.pop("clarifications", None)
        base.pop("unsupported", None)
        base["status"] = "ok"
        merged = _merge_patch(base, patch)
        if "status" not in patch:
            merged["status"] = "ok"
        try:
            updated = normalize_design_spec(merged)
        except DesignSpecError as error:
            raise SessionError("DESIGN_PATCH_INVALID", str(error)) from error
        self.lowering = None
        self.realization = None
        self.preview = None
        self.error = None
        self.error_code = None
        self.gateway_result = None
        return self._handle_updated_spec(updated, patch_keys=sorted(patch))

    def _handle_gateway_result(self, result: GatewayResult) -> SessionResult:
        if result.design_spec is not None:
            self.design_spec = result.design_spec
        if result.status == "ok":
            if (
                result.design_spec is None
                or result.compile_result is None
                or result.compile_result.ir is None
            ):
                return self._fail(
                    "SESSION_INCOMPLETE_COMPILE",
                    "gateway reported ok without a compiled IR",
                )
            self.design_spec = result.design_spec
            self.dsl_source = result.dsl_source
            self.compile_result = result.compile_result
            self.ir = result.compile_result.ir
            self._record(
                SessionState.INTERPRETED,
                "interpret",
                "request interpreted into DesignSpec and compiled IR",
                data={
                    "structure": self.design_spec.structure,
                    "dsl_origin": result.dsl_origin,
                    "design_spec_status": self.design_spec.status.value,
                },
            )
            return self._run_realization()
        if result.status == "clarify":
            self.dsl_source = None
            self.ir = None
            self.compile_result = None
            self._record(
                SessionState.AWAITING_CLARIFICATION,
                "interpret",
                "request needs clarification",
                data={
                    "questions": [
                        item.question for item in result.design_spec.clarifications
                    ]
                    if result.design_spec is not None
                    else []
                },
            )
            return self.snapshot()
        if result.status == "unsupported":
            self.dsl_source = None
            self.ir = None
            self.compile_result = None
            self._record(
                SessionState.UNSUPPORTED,
                "interpret",
                "request contains unsupported features",
                data={
                    "unsupported": [
                        item.item for item in result.design_spec.unsupported
                    ]
                    if result.design_spec is not None
                    else []
                },
            )
            return self.snapshot()
        message = (
            result.diagnostics[0].message
            if result.diagnostics
            else "gateway interpretation failed"
        )
        code = (
            result.diagnostics[0].code.value
            if result.diagnostics
            else "SESSION_GATEWAY_ERROR"
        )
        return self._fail(code, message)

    def _handle_updated_spec(
        self,
        spec: DesignSpec,
        *,
        patch_keys: list[str] | None = None,
    ) -> SessionResult:
        self.design_spec = spec
        if spec.status == DesignSpecStatus.CLARIFY:
            self.dsl_source = None
            self.ir = None
            self.compile_result = None
            self._record(
                SessionState.AWAITING_CLARIFICATION,
                "update",
                "updated design requires clarification",
                data={"questions": [item.question for item in spec.clarifications]},
            )
            return self.snapshot()
        if spec.status == DesignSpecStatus.UNSUPPORTED:
            self.dsl_source = None
            self.ir = None
            self.compile_result = None
            self._record(
                SessionState.UNSUPPORTED,
                "update",
                "updated design contains unsupported features",
                data={"unsupported": [item.item for item in spec.unsupported]},
            )
            return self.snapshot()
        try:
            dsl_source = emit_dsl(spec)
        except Exception as error:
            return self._fail("SESSION_EMIT_FAILED", f"DSL emission failed: {error}")
        compiled = compile_source(dsl_source)
        self.compile_result = compiled
        if not compiled.ok or compiled.ir is None:
            message = (
                compiled.report.diagnostics[0].message
                if compiled.report.diagnostics
                else "deterministic DSL emission did not compile"
            )
            return self._fail("SESSION_COMPILE_FAILED", message)
        self.dsl_source = dsl_source
        self.ir = compiled.ir
        self._record(
            SessionState.INTERPRETED,
            "update",
            "patch applied and recompiled",
            data={
                "structure": spec.structure,
                "patch_keys": list(patch_keys or []),
            },
        )
        return self._run_realization()

    def _run_realization(self) -> SessionResult:
        assert self.ir is not None
        assert self.design_spec is not None
        try:
            realization = realize_design(
                self.ir,
                spec=self.design_spec,
                profile=self.profile,
                draft_options=self.draft_options,
                validation_options=self.validation_options,
                simulation_options=self.simulation_options,
            )
        except DesignError as error:
            return self._fail(error.code, error.message)
        self.lowering = realization.lowering
        self.realization = realization
        validation = realization.validation
        self._record(
            SessionState.VALIDATED,
            "validate",
            "pattern validation completed",
            data={
                "validation_ok": bool(validation.ok) if validation is not None else False,
                "report_id": validation.report_id if validation is not None else None,
            },
        )
        if not realization.pipeline_complete:
            limitation_codes = [item.code for item in realization.limitations]
            return self._fail(
                "SESSION_REALIZATION_FAILED",
                "creative realization did not complete the draft/simulation pipeline",
                data={"limitations": limitation_codes},
            )
        self._record(
            SessionState.REALIZED,
            "realize",
            "lowered pattern validated, drafted and simulated",
            data={
                "realization_status": realization.status,
                "pattern_id": realization.lowering.pattern.pattern_id,
                "limit_count": len(realization.limitations),
            },
        )
        try:
            self.preview = build_design_preview(
                self.ir,
                spec=self.design_spec,
                lowering=realization.lowering,
                limitations=realization.limitations,
            )
        except DesignError as error:
            return self._fail(error.code, error.message)
        self._record(
            SessionState.REALIZED,
            "preview",
            "higher-level design preview generated",
            data={"preview_id": self.preview.preview_id},
        )
        self._record(
            SessionState.COMPLETED,
            "complete",
            "design session completed",
            data={
                "status": realization.status,
                "limit_count": len(realization.limitations),
            },
        )
        return self.snapshot()

    def _fail(
        self,
        code: str,
        message: str,
        *,
        data: Mapping[str, object] | None = None,
    ) -> SessionResult:
        self.error = message
        self.error_code = code
        self._record(
            SessionState.FAILED,
            "fail",
            message,
            data={"error_code": code, **(dict(data) if data else {})},
        )
        return self.snapshot()


__all__ = [
    "SESSION_SCHEMA_VERSION",
    "DesignSession",
    "SessionEvent",
    "SessionResult",
    "SessionState",
]
