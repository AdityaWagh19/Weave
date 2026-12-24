"""Pydantic v2 request/response models and payload bounds validation."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from weave_api.config import Settings
from weave_api.errors import ApiError


class DesignCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", populate_by_name=True)

    name: str = Field(min_length=1, max_length=200)
    idempotency_key: str | None = Field(default=None, max_length=200)

    @field_validator("name")
    @classmethod
    def _name_not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("name must not be blank")
        return value


class DesignRequestBody(BaseModel):
    model_config = ConfigDict(extra="forbid", populate_by_name=True)

    prompt: str = Field(min_length=1, max_length=100_000)
    context: dict[str, Any] | None = None
    idempotency_key: str | None = Field(default=None, max_length=200)
    async_: bool = Field(default=False, alias="async")

    @field_validator("prompt")
    @classmethod
    def _prompt_not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("prompt must not be blank")
        return value


class NlpInterpretRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    prompt: str = Field(min_length=1, max_length=100_000)
    context: dict[str, Any] | None = None

    @field_validator("prompt")
    @classmethod
    def _prompt_not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("prompt must not be blank")
        return value


class DslGenerateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    design_spec: dict[str, Any] | None = None
    design_spec_hash: str | None = Field(default=None, max_length=128)
    design_spec_id: str | None = Field(default=None, max_length=128)


class CompileRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    dsl_source: str | None = Field(default=None, max_length=1_000_000)
    dsl: str | None = Field(default=None, max_length=1_000_000)
    source: str | None = Field(default=None, max_length=1_000_000)
    dsl_hash: str | None = Field(default=None, max_length=128)
    artifact_hash: str | None = Field(default=None, max_length=128)
    idempotency_key: str | None = Field(default=None, max_length=200)


class PatternGenerateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ir: dict[str, Any] | None = None
    ir_hash: str | None = Field(default=None, max_length=128)
    artifact_hash: str | None = Field(default=None, max_length=128)
    dsl_source: str | None = Field(default=None, max_length=1_000_000)


class ValidateRequest(BaseModel):
    model_config = ConfigDict(extra="allow")

    scope: str = Field(default="pattern", max_length=32)
    pattern: dict[str, Any] | None = None
    draft: dict[str, Any] | None = None
    ir: dict[str, Any] | None = None
    simulation: dict[str, Any] | None = None
    pattern_hash: str | None = Field(default=None, max_length=128)
    draft_hash: str | None = Field(default=None, max_length=128)
    artifact_hash: str | None = Field(default=None, max_length=128)
    ir_hash: str | None = Field(default=None, max_length=128)


class DraftGenerateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    pattern: dict[str, Any] | None = None
    pattern_hash: str | None = Field(default=None, max_length=128)
    artifact_hash: str | None = Field(default=None, max_length=128)
    profile: str | dict[str, Any] | None = None
    options: dict[str, Any] | None = None


class SimulationCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", populate_by_name=True)

    draft: dict[str, Any] | None = None
    draft_hash: str | None = Field(default=None, max_length=128)
    draft_id: str | None = Field(default=None, max_length=128)
    artifact_hash: str | None = Field(default=None, max_length=128)
    options: dict[str, Any] | None = None
    auto_run: bool = False
    simulation_id: str | None = Field(default=None, max_length=128)
    idempotency_key: str | None = Field(default=None, max_length=200)


class SimulationCommandRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    command: str | None = Field(default=None, max_length=64)
    action: str | None = Field(default=None, max_length=64)
    type: str | None = Field(default=None, max_length=64)
    max_picks: int | None = Field(default=None, ge=1, le=100_000)
    count: int | None = Field(default=None, ge=1, le=100_000)
    idempotency_key: str | None = Field(default=None, max_length=200)

    @model_validator(mode="after")
    def _command_present(self) -> SimulationCommandRequest:
        candidates = [item for item in (self.command, self.action, self.type) if item]
        if not candidates:
            raise ValueError("command is required")
        normalized = {item.strip().lower() for item in candidates}
        if len(normalized) > 1:
            raise ValueError("command/action/type disagree")
        if (
            self.max_picks is not None
            and self.count is not None
            and self.max_picks != self.count
        ):
            raise ValueError("max_picks and count disagree")
        return self

    @property
    def resolved_command(self) -> str:
        return (self.command or self.action or self.type or "").strip().lower()

    @property
    def resolved_max_picks(self) -> int | None:
        return self.max_picks if self.max_picks is not None else self.count


class ArtifactSummary(BaseModel):
    model_config = ConfigDict(extra="allow")

    hash: str
    artifact_type: str
    media_type: str
    size_bytes: int
    uri: str | None = None
    created_at: str | None = None
    schema_version: str | None = None
    source_id: str | None = None


class DesignRunResponse(BaseModel):
    model_config = ConfigDict(extra="allow")

    design_id: str
    version_id: str
    prompt: str
    status: Literal["ok", "clarify", "unsupported", "failed", "limited"]
    ok: bool
    design_spec: dict[str, Any] | None
    dsl_source: str | None
    ir: dict[str, Any] | None
    ir_hash: str | None
    pattern: dict[str, Any] | None
    validation: dict[str, Any] | None
    draft: dict[str, Any] | None
    simulation: dict[str, Any] | None
    preview: dict[str, Any] | None
    preview_svg: str | None
    clarifications: list[Any]
    unsupported: list[Any]
    limitations: list[Any]
    history: list[Any]
    artifacts: list[ArtifactSummary]
    guardrails: dict[str, Any]
    error: dict[str, Any] | None


class OperationResponse(BaseModel):
    model_config = ConfigDict(extra="allow")

    operation_id: str
    kind: str
    status: str
    stage: str | None = None
    progress: int = 0
    result_ref: str | None = None
    error: dict[str, Any] | None = None
    correlation_id: str | None = None
    created_at: str | None = None
    updated_at: str | None = None
    result: dict[str, Any] | None = None


def check_payload_bounds(
    payload: Any,
    settings: Settings,
    *,
    prompt: str | None = None,
    dsl_source: str | None = None,
    matrix_fields: tuple[str, ...] = ("matrix", "final_matrix", "expected_matrix"),
) -> None:
    """Enforce string/list/depth/matrix bounds before core processing."""
    if prompt is not None and len(prompt) > settings.max_prompt_chars:
        raise ApiError(
            400,
            "REQUEST_TOO_LARGE",
            f"prompt exceeds {settings.max_prompt_chars} characters.",
            stage="request",
            details={"max_prompt_chars": settings.max_prompt_chars},
        )
    if dsl_source is not None and len(dsl_source) > settings.max_dsl_chars:
        raise ApiError(
            400,
            "REQUEST_TOO_LARGE",
            f"dsl_source exceeds {settings.max_dsl_chars} characters.",
            stage="request",
            details={"max_dsl_chars": settings.max_dsl_chars},
        )

    large_string_keys = {"prompt", "dsl_source", "dsl", "source"}

    def _walk(value: Any, depth: int, path: str, *, allow_large: bool = False) -> None:
        if depth > 16:
            raise ApiError(
                400,
                "REQUEST_INVALID",
                "Request payload nesting is too deep.",
                stage="request",
                details={"path": path, "max_depth": 16},
            )
        if isinstance(value, str):
            limit = settings.max_string_chars * 64 if allow_large else settings.max_string_chars
            if len(value) > limit:
                raise ApiError(
                    400,
                    "REQUEST_TOO_LARGE",
                    "Request contains an oversized string value.",
                    stage="request",
                    details={"path": path, "max_string_chars": limit},
                )
            return
        if isinstance(value, Mapping):
            if len(value) > settings.max_list_items * 4:
                raise ApiError(
                    400,
                    "REQUEST_TOO_LARGE",
                    "Request object has too many fields.",
                    stage="request",
                )
            for key, item in value.items():
                key_name = str(key)
                if len(key_name) > 256:
                    raise ApiError(
                        400,
                        "REQUEST_INVALID",
                        "Request contains an oversized key.",
                        stage="request",
                    )
                _walk(
                    item,
                    depth + 1,
                    f"{path}.{key_name}" if path else key_name,
                    allow_large=(depth == 0 and key_name in large_string_keys),
                )
            return
        if isinstance(value, Sequence) and not isinstance(value, (str, bytes, bytearray)):
            if len(value) > max(settings.max_list_items, settings.max_matrix_dimension):
                # Matrices are checked separately below; generic lists are bounded.
                raise ApiError(
                    400,
                    "REQUEST_TOO_LARGE",
                    "Request list exceeds the configured bound.",
                    stage="request",
                    details={"path": path, "max_list_items": settings.max_list_items},
                )
            for index, item in enumerate(value):
                _walk(item, depth + 1, f"{path}[{index}]")
            return

    _walk(payload, 0, "")

    def _check_matrix(value: Any, path: str) -> None:
        if not isinstance(value, Sequence) or isinstance(value, (str, bytes)):
            return
        if not value:
            return
        first = value[0]
        if isinstance(first, str):
            rows = len(value)
            cols = max((len(row) for row in value if isinstance(row, str)), default=0)
        elif isinstance(first, Sequence) and not isinstance(first, (str, bytes)):
            rows = len(value)
            cols = len(first)
        else:
            return
        if rows > settings.max_matrix_dimension or cols > settings.max_matrix_dimension:
            message = (
                f"Matrix exceeds {settings.max_matrix_dimension}x"
                f"{settings.max_matrix_dimension} bounds."
            )
            raise ApiError(
                400,
                "REQUEST_TOO_LARGE",
                message,
                stage="request",
                details={
                    "path": path,
                    "rows": rows,
                    "columns": cols,
                    "max_matrix_dimension": settings.max_matrix_dimension,
                },
            )
        if rows * cols > settings.max_matrix_cells:
            raise ApiError(
                400,
                "REQUEST_TOO_LARGE",
                "Matrix exceeds the configured cell bound.",
                stage="request",
                details={"path": path, "max_matrix_cells": settings.max_matrix_cells},
            )

    def _find_matrices(value: Any, depth: int = 0, path: str = "") -> None:
        if depth > 8 or not isinstance(value, Mapping):
            return
        for key, item in value.items():
            key_name = str(key)
            child_path = f"{path}.{key_name}" if path else key_name
            if key_name in matrix_fields:
                _check_matrix(item, child_path)
            elif isinstance(item, Mapping):
                _find_matrices(item, depth + 1, child_path)

    if isinstance(payload, Mapping):
        _find_matrices(payload)


__all__ = [
    "ArtifactSummary",
    "CompileRequest",
    "DesignCreateRequest",
    "DesignRequestBody",
    "DesignRunResponse",
    "DraftGenerateRequest",
    "DslGenerateRequest",
    "NlpInterpretRequest",
    "OperationResponse",
    "PatternGenerateRequest",
    "SimulationCommandRequest",
    "SimulationCreateRequest",
    "ValidateRequest",
    "check_payload_bounds",
]
