"""Persistence helpers linking core artifacts to relational metadata rows."""

from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session
from weave_compiler import WeaveIR, stable_source_hash
from weave_drafts import DraftArtifact
from weave_patterns import PatternArtifact
from weave_validation import ValidationReport

from weave_api.artifacts import ArtifactObject, ArtifactService
from weave_api.db.models import (
    CompilationArtifact,
    LoomProfileRecord,
    PatternArtifactRecord,
    ValidationReportRecord,
    WeaveProgram,
    WeavingDraft,
)
from weave_api.util import new_id, utcnow


def register_loom_profile(session: Session, draft: DraftArtifact) -> LoomProfileRecord:
    profile = draft.loom_profile
    profile_doc = profile.to_document()
    profile_hash = profile.content_hash()
    existing = session.scalar(
        select(LoomProfileRecord).where(
            LoomProfileRecord.profile_id == profile.profile_id,
            LoomProfileRecord.version == profile.profile_version,
        )
    )
    if existing is not None:
        if existing.profile_hash is None:
            existing.profile_hash = profile_hash
        return existing
    row = LoomProfileRecord(
        profile_id=profile.profile_id,
        version=profile.profile_version,
        profile_hash=profile_hash,
        profile_json=profile_doc,
        created_at=utcnow(),
    )
    session.add(row)
    session.flush()
    return row


def register_draft_artifact(
    session: Session,
    artifacts: ArtifactService,
    draft: DraftArtifact,
    *,
    design_version_id: str | None = None,
) -> tuple[WeavingDraft, ArtifactObject, dict[str, Any]]:
    register_loom_profile(session, draft)
    document = draft.to_document()
    obj = artifacts.put_json(
        session,
        document,
        artifact_type="draft",
        schema_version=draft.schema_version,
        source_id=draft.draft_id,
    )
    existing = session.get(WeavingDraft, draft.draft_id)
    if existing is not None:
        if existing.draft_hash != draft.artifact_hash():
            raise ValueError("draft_id collision with a different draft hash")
        if existing.design_version_id is None and design_version_id is not None:
            existing.design_version_id = design_version_id
        if existing.object_hash is None:
            existing.object_hash = obj.hash
            existing.draft_uri = obj.uri
        return existing, obj, document
    row = WeavingDraft(
        id=draft.draft_id,
        design_version_id=design_version_id,
        pattern_hash=draft.pattern_hash,
        draft_uri=obj.uri,
        object_hash=obj.hash,
        draft_hash=draft.artifact_hash(),
        loom_profile_id=draft.loom_profile.profile_id,
        shaft_count=draft.shaft_count,
        treadle_count=draft.treadle_count,
        draft_compiler_version=draft.compiler_version,
        created_at=utcnow(),
    )
    session.add(row)
    session.flush()
    return row, obj, document


def register_pattern_artifact(
    session: Session,
    artifacts: ArtifactService,
    pattern: PatternArtifact,
    *,
    design_version_id: str | None = None,
    compilation_id: str | None = None,
    artifact_type: str = "pattern",
) -> tuple[PatternArtifactRecord, ArtifactObject, dict[str, Any]]:
    document = pattern.to_document()
    obj = artifacts.put_json(
        session,
        document,
        artifact_type=artifact_type,
        schema_version=pattern.schema_version,
        source_id=pattern.pattern_id,
    )
    existing = session.get(PatternArtifactRecord, pattern.pattern_id)
    if existing is not None:
        if existing.pattern_hash != pattern.artifact_hash():
            raise ValueError("pattern_id collision with a different pattern hash")
        if existing.design_version_id is None and design_version_id is not None:
            existing.design_version_id = design_version_id
        if existing.object_hash is None:
            existing.object_hash = obj.hash
            existing.matrix_uri = obj.uri
        return existing, obj, document
    row = PatternArtifactRecord(
        id=pattern.pattern_id,
        design_version_id=design_version_id,
        compilation_id=compilation_id,
        matrix_uri=obj.uri,
        object_hash=obj.hash,
        pattern_hash=pattern.artifact_hash(),
        rows=pattern.rows,
        columns=pattern.columns,
        repeat_warp=pattern.declared_repeat.warp,
        repeat_weft=pattern.declared_repeat.weft,
        encoding=pattern.encoding,
        generator_version=pattern.generator.version,
        transformations_json=[step.to_document() for step in pattern.transformations],
        created_at=utcnow(),
    )
    session.add(row)
    session.flush()
    return row, obj, document


def register_validation_report(
    session: Session,
    artifacts: ArtifactService,
    report: ValidationReport,
    *,
    design_version_id: str | None = None,
) -> tuple[ValidationReportRecord, ArtifactObject, dict[str, Any]]:
    document = report.to_document()
    obj = artifacts.put_json(
        session,
        document,
        artifact_type="validation_report",
        schema_version=report.schema_version,
        source_id=report.report_id,
    )
    existing = session.get(ValidationReportRecord, report.report_id)
    if existing is not None:
        if existing.report_hash != report.report_hash():
            raise ValueError("report_id collision with a different report hash")
        if existing.design_version_id is None and design_version_id is not None:
            existing.design_version_id = design_version_id
        if existing.object_hash is None:
            existing.object_hash = obj.hash
            existing.report_uri = obj.uri
        return existing, obj, document
    row = ValidationReportRecord(
        id=report.report_id,
        design_version_id=design_version_id,
        artifact_hash=report.artifact_hash,
        scope=report.scope.value,
        status=report.status.value,
        report_uri=obj.uri,
        object_hash=obj.hash,
        report_hash=report.report_hash(),
        validator_version=report.validator_version,
        created_at=utcnow(),
    )
    session.add(row)
    session.flush()
    return row, obj, document


def register_weave_program(
    session: Session,
    artifacts: ArtifactService,
    dsl_source: str,
    *,
    design_id: str | None = None,
    design_version_id: str | None = None,
    design_request_id: str | None = None,
    grammar_version: str = "1.0",
) -> tuple[WeaveProgram, ArtifactObject]:
    obj = artifacts.put_text(
        session,
        dsl_source,
        artifact_type="dsl_source",
        schema_version=grammar_version,
        source_id=None,
    )
    row = WeaveProgram(
        id=new_id("prog"),
        design_id=design_id,
        design_version_id=design_version_id,
        design_request_id=design_request_id,
        dsl_source=dsl_source,
        dsl_hash=obj.hash,
        grammar_version=grammar_version,
        source_hash=stable_source_hash(dsl_source),
        created_at=utcnow(),
    )
    session.add(row)
    session.flush()
    return row, obj


def register_compilation_artifact(
    session: Session,
    artifacts: ArtifactService,
    ir: WeaveIR,
    *,
    program_id: str | None = None,
    design_version_id: str | None = None,
) -> tuple[CompilationArtifact, ArtifactObject]:
    obj = artifacts.put_json(
        session,
        ir.to_document(),
        artifact_type="ir",
        schema_version=ir.ir_version,
        source_id=ir.design_id,
    )
    row = CompilationArtifact(
        id=new_id("cmp"),
        program_id=program_id,
        design_version_id=design_version_id,
        ast_uri=None,
        ir_uri=obj.uri,
        ir_object_hash=obj.hash,
        ir_hash=ir.content_hash(),
        compiler_version=ir.provenance.compiler_version,
        created_at=utcnow(),
    )
    session.add(row)
    session.flush()
    return row, obj


def artifact_summary_from_object(obj: ArtifactObject) -> dict[str, Any]:
    from weave_api.util import iso_utc

    return {
        "hash": obj.hash,
        "artifact_type": obj.artifact_type or "unknown",
        "media_type": obj.media_type,
        "size_bytes": obj.size_bytes,
        "uri": obj.uri,
        "created_at": iso_utc(obj.created_at),
        "schema_version": obj.schema_version,
        "source_id": obj.source_id,
    }


__all__ = [
    "artifact_summary_from_object",
    "register_compilation_artifact",
    "register_draft_artifact",
    "register_loom_profile",
    "register_pattern_artifact",
    "register_validation_report",
    "register_weave_program",
]
