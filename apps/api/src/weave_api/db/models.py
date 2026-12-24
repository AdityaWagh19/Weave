"""SQLAlchemy 2 declarative models for the WEAVE metadata database.

PostgreSQL-compatible schema (architecture §5.3) with a local SQLite fallback
for development/tests. Large/immutable artifact payloads live in the artifact
store; tables keep identifiers, hashes, URIs, media type/size, small inline
metadata/JSON and linkage constraints. New requests/runs create new version
rows; previous versions remain recoverable and immutable.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from weave_api.util import utcnow


class Base(DeclarativeBase):
    pass


class Design(Base):
    """Project/design container (architecture projects table)."""

    __tablename__ = "designs"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )


class DesignRequest(Base):
    __tablename__ = "design_requests"
    __table_args__ = (
        Index("ix_design_requests_design_created", "design_id", "created_at"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    design_id: Mapped[str] = mapped_column(
        ForeignKey("designs.id", ondelete="CASCADE"), nullable=False, index=True
    )
    prompt: Mapped[str] = mapped_column(Text, nullable=False)
    prompt_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    normalized_spec_json: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    assumptions_json: Mapped[list[Any] | None] = mapped_column(JSON, nullable=True)
    clarifications_json: Mapped[list[Any] | None] = mapped_column(JSON, nullable=True)
    unsupported_json: Mapped[list[Any] | None] = mapped_column(JSON, nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="pending")
    model_run_id: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    idempotency_key: Mapped[str | None] = mapped_column(String(200), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )


class DesignVersion(Base):
    """Immutable accepted/rejected version row for a design request run."""

    __tablename__ = "design_versions"
    __table_args__ = (
        UniqueConstraint("design_id", "version_number", name="uq_design_version_number"),
        Index("ix_design_versions_design_created", "design_id", "created_at"),
        Index("ix_design_versions_simulation", "simulation_id"),
        Index("ix_design_versions_status", "design_id", "status"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    design_id: Mapped[str] = mapped_column(
        ForeignKey("designs.id", ondelete="CASCADE"), nullable=False, index=True
    )
    request_id: Mapped[str] = mapped_column(
        ForeignKey("design_requests.id", ondelete="CASCADE"), nullable=False, index=True
    )
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    ok: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    error_json: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    clarifications_json: Mapped[list[Any] | None] = mapped_column(JSON, nullable=True)
    unsupported_json: Mapped[list[Any] | None] = mapped_column(JSON, nullable=True)
    limitations_json: Mapped[list[Any] | None] = mapped_column(JSON, nullable=True)
    history_json: Mapped[list[Any] | None] = mapped_column(JSON, nullable=True)
    artifacts_json: Mapped[list[Any] | None] = mapped_column(JSON, nullable=True)

    design_spec_object_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    dsl_object_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    ir_object_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    pattern_base_object_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    pattern_object_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    validation_pattern_object_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    validation_draft_object_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    validation_simulation_object_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    draft_object_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    simulation_object_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    simulation_state_object_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    simulation_events_object_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    preview_object_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    preview_svg_object_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    model_run_id: Mapped[str | None] = mapped_column(String(64), nullable=True)

    # Core artifact hashes / identifiers (distinct from object-file sha256).
    design_spec_hash: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    ir_hash: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    pattern_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    pattern_hash: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    report_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    report_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    draft_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    draft_hash: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    simulation_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    simulation_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    preview_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    preview_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )


class WeaveProgram(Base):
    __tablename__ = "weave_programs"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    design_id: Mapped[str | None] = mapped_column(
        ForeignKey("designs.id", ondelete="SET NULL"), nullable=True, index=True
    )
    design_version_id: Mapped[str | None] = mapped_column(
        ForeignKey("design_versions.id", ondelete="SET NULL"), nullable=True, index=True
    )
    design_request_id: Mapped[str | None] = mapped_column(
        ForeignKey("design_requests.id", ondelete="SET NULL"), nullable=True, index=True
    )
    dsl_source: Mapped[str] = mapped_column(Text, nullable=False)
    dsl_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    grammar_version: Mapped[str] = mapped_column(String(32), nullable=False, default="1.0")
    source_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )


class CompilationArtifact(Base):
    __tablename__ = "compilation_artifacts"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    program_id: Mapped[str | None] = mapped_column(
        ForeignKey("weave_programs.id", ondelete="SET NULL"), nullable=True, index=True
    )
    design_version_id: Mapped[str | None] = mapped_column(
        ForeignKey("design_versions.id", ondelete="SET NULL"), nullable=True, index=True
    )
    ast_uri: Mapped[str | None] = mapped_column(String(512), nullable=True)
    ir_uri: Mapped[str] = mapped_column(String(512), nullable=False)
    ir_object_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    ir_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    compiler_version: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )


class PatternArtifactRecord(Base):
    __tablename__ = "pattern_artifacts"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    design_version_id: Mapped[str | None] = mapped_column(
        ForeignKey("design_versions.id", ondelete="SET NULL"), nullable=True, index=True
    )
    compilation_id: Mapped[str | None] = mapped_column(
        ForeignKey("compilation_artifacts.id", ondelete="SET NULL"), nullable=True, index=True
    )
    matrix_uri: Mapped[str] = mapped_column(String(512), nullable=False)
    object_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    pattern_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    rows: Mapped[int] = mapped_column(Integer, nullable=False)
    columns: Mapped[int] = mapped_column(Integer, nullable=False)
    repeat_warp: Mapped[int] = mapped_column(Integer, nullable=False)
    repeat_weft: Mapped[int] = mapped_column(Integer, nullable=False)
    encoding: Mapped[str] = mapped_column(String(64), nullable=False, default="warp_over=1")
    generator_version: Mapped[str | None] = mapped_column(String(64), nullable=True)
    transformations_json: Mapped[list[Any] | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )


class ValidationReportRecord(Base):
    __tablename__ = "validation_reports"
    __table_args__ = (
        Index("ix_validation_reports_artifact_scope", "artifact_hash", "scope"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    design_version_id: Mapped[str | None] = mapped_column(
        ForeignKey("design_versions.id", ondelete="SET NULL"), nullable=True, index=True
    )
    artifact_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    scope: Mapped[str] = mapped_column(String(32), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    report_uri: Mapped[str] = mapped_column(String(512), nullable=False)
    object_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    report_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    validator_version: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )


class WeavingDraft(Base):
    __tablename__ = "weaving_drafts"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    design_version_id: Mapped[str | None] = mapped_column(
        ForeignKey("design_versions.id", ondelete="SET NULL"), nullable=True, index=True
    )
    pattern_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    draft_uri: Mapped[str] = mapped_column(String(512), nullable=False)
    object_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    draft_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    loom_profile_id: Mapped[str] = mapped_column(String(64), nullable=False)
    shaft_count: Mapped[int] = mapped_column(Integer, nullable=False)
    treadle_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    draft_compiler_version: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )


class LoomProfileRecord(Base):
    __tablename__ = "loom_profiles"
    __table_args__ = (
        UniqueConstraint("profile_id", "version", name="uq_loom_profile_version"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    profile_id: Mapped[str] = mapped_column(String(64), nullable=False)
    version: Mapped[str] = mapped_column(String(32), nullable=False)
    profile_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    profile_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )


class SimulationRun(Base):
    __tablename__ = "simulation_runs"
    __table_args__ = (
        Index("ix_simulation_runs_status", "status"),
        Index("ix_simulation_runs_design_version", "design_version_id"),
    )

    id: Mapped[str] = mapped_column(String(128), primary_key=True)
    design_version_id: Mapped[str | None] = mapped_column(
        ForeignKey("design_versions.id", ondelete="SET NULL"), nullable=True
    )
    draft_id: Mapped[str | None] = mapped_column(
        ForeignKey("weaving_drafts.id", ondelete="SET NULL"), nullable=True, index=True
    )
    draft_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    profile_id: Mapped[str] = mapped_column(String(64), nullable=False)
    profile_version: Mapped[str] = mapped_column(String(32), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="created")
    config_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    command_log_json: Mapped[list[Any] | None] = mapped_column(JSON, nullable=True)
    final_state_uri: Mapped[str | None] = mapped_column(String(512), nullable=True)
    snapshot_object_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    result_uri: Mapped[str | None] = mapped_column(String(512), nullable=True)
    result_object_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    latest_sequence: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    event_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    final_matrix_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    simulation_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    error_json: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )
    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )


class SimulationEventRecord(Base):
    __tablename__ = "simulation_events"
    __table_args__ = (
        UniqueConstraint("simulation_id", "sequence_number", name="uq_simulation_event_seq"),
        Index("ix_simulation_events_sim_seq", "simulation_id", "sequence_number"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    simulation_id: Mapped[str] = mapped_column(
        ForeignKey("simulation_runs.id", ondelete="CASCADE"), nullable=False
    )
    sequence_number: Mapped[int] = mapped_column(Integer, nullable=False)
    event_type: Mapped[str] = mapped_column(String(64), nullable=False)
    pick_index: Mapped[int | None] = mapped_column(Integer, nullable=True)
    phase: Mapped[str | None] = mapped_column(String(32), nullable=True)
    operation: Mapped[str | None] = mapped_column(String(64), nullable=True)
    event_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    snapshot_ref: Mapped[str | None] = mapped_column(String(128), nullable=True)
    payload_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )


class ModelRun(Base):
    __tablename__ = "model_runs"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    design_version_id: Mapped[str | None] = mapped_column(
        ForeignKey("design_versions.id", ondelete="SET NULL"), nullable=True, index=True
    )
    model_id: Mapped[str] = mapped_column(String(128), nullable=False)
    model_version: Mapped[str] = mapped_column(String(64), nullable=False)
    adapter_version: Mapped[str] = mapped_column(String(64), nullable=False)
    prompt_template_version: Mapped[str] = mapped_column(String(64), nullable=False)
    decoding_json: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    input_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    output_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    latency_ms: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    provider: Mapped[str | None] = mapped_column(String(64), nullable=True)
    attempt: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    run_json: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )


class ArtifactObject(Base):
    __tablename__ = "artifact_objects"
    __table_args__ = (
        Index("ix_artifact_objects_type", "artifact_type"),
        Index("ix_artifact_objects_created", "created_at"),
    )

    hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    uri: Mapped[str] = mapped_column(String(512), nullable=False, unique=True)
    media_type: Mapped[str] = mapped_column(String(128), nullable=False)
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    artifact_type: Mapped[str | None] = mapped_column(String(64), nullable=True)
    schema_version: Mapped[str | None] = mapped_column(String(32), nullable=True)
    source_id: Mapped[str | None] = mapped_column(String(128), nullable=True, index=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )


class OperationRecord(Base):
    __tablename__ = "operations"
    __table_args__ = (Index("ix_operations_status_created", "status", "created_at"),)

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    kind: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="queued")
    stage: Mapped[str | None] = mapped_column(String(64), nullable=True)
    progress: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    result_ref: Mapped[str | None] = mapped_column(String(128), nullable=True)
    result_json: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    error_json: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    correlation_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    idempotency_key: Mapped[str | None] = mapped_column(String(200), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )


class IdempotencyKey(Base):
    __tablename__ = "idempotency_keys"
    __table_args__ = (
        UniqueConstraint("scope", "key", name="uq_idempotency_scope_key"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    scope: Mapped[str] = mapped_column(String(128), nullable=False)
    key: Mapped[str] = mapped_column(String(200), nullable=False)
    request_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    status_code: Mapped[int] = mapped_column(Integer, nullable=False)
    response_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    resource_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )


__all__ = [
    "ArtifactObject",
    "Base",
    "CompilationArtifact",
    "Design",
    "DesignRequest",
    "DesignVersion",
    "IdempotencyKey",
    "LoomProfileRecord",
    "ModelRun",
    "OperationRecord",
    "PatternArtifactRecord",
    "SimulationEventRecord",
    "SimulationRun",
    "ValidationReportRecord",
    "WeaveProgram",
    "WeavingDraft",
]
