"""Manual/fallback stage services exposed by the REST API.

These routes operate on explicit DesignSpec/DSL/IR/pattern/draft inputs (SRS
§20.4). Each successful artifact is still stored immutably in the artifact
store and registered in the metadata database; failures return structured
errors and never create downstream rows.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session
from weave_compiler import compile_source
from weave_drafts import (
    DraftArtifact,
    DraftError,
    DraftOptions,
    generate_draft,
    verify_draft,
)
from weave_language import (
    BaselineAdapter,
    DesignSpec,
    GatewayOptions,
    LanguageGateway,
    emit_dsl,
)
from weave_patterns import PatternArtifact, PatternError, generate_pattern
from weave_validation import (
    ValidationError,
    validate_pattern,
    validate_pattern_from_ir,
)

from weave_api.artifacts import ArtifactNotFoundError, ArtifactService
from weave_api.config import Settings
from weave_api.db.models import (
    ModelRun,
    PatternArtifactRecord,
    WeavingDraft,
)
from weave_api.domain_io import (
    core_error_to_api_error,
    diagnostics_to_findings,
    draft_artifact_to_api_doc,
    ir_from_document,
    parse_design_spec_input,
    parse_draft_document,
    parse_pattern_document,
    pattern_artifact_to_api_doc,
    validation_report_to_api,
)
from weave_api.errors import ApiError
from weave_api.idempotency import (
    hash_request,
    lookup_idempotency,
    response_from_key,
    save_idempotency,
    validate_idempotency_key,
)
from weave_api.metrics import Metrics
from weave_api.persistence import (
    artifact_summary_from_object,
    register_compilation_artifact,
    register_draft_artifact,
    register_pattern_artifact,
    register_validation_report,
    register_weave_program,
)
from weave_api.util import utcnow


def _obj_summary(obj: Any) -> dict[str, Any]:
    return artifact_summary_from_object(obj)


# ----------------------------------------------------------------------
# Input resolution helpers
# ----------------------------------------------------------------------
def resolve_design_spec(
    session: Session, artifacts: ArtifactService, payload: Mapping[str, Any]
) -> DesignSpec:
    raw = payload.get("design_spec")
    if raw is None and isinstance(payload.get("design_spec_hash"), str):
        digest = payload["design_spec_hash"]
        document, _ = artifacts.get_json(session, digest)
        raw = document
    if raw is None and isinstance(payload.get("design_spec_id"), str):
        from sqlalchemy import select

        from weave_api.db.models import ArtifactObject

        artifact = session.scalar(
            select(ArtifactObject)
            .where(
                ArtifactObject.source_id == payload["design_spec_id"],
                ArtifactObject.artifact_type == "design_spec",
            )
            .order_by(ArtifactObject.created_at.desc())
            .limit(1)
        )
        if artifact is None:
            raise ApiError(
                404,
                "NOT_FOUND",
                "DesignSpec artifact not found.",
                stage="nlp",
                details={"design_spec_id": payload["design_spec_id"]},
            )
        document, _ = artifacts.get_json(session, artifact.hash)
        raw = document
    if not isinstance(raw, Mapping):
        raise ApiError(
            400,
            "REQUEST_INVALID",
            "design_spec must be an object.",
            stage="request",
        )
    try:
        return parse_design_spec_input(raw)
    except Exception as error:
        raise core_error_to_api_error(error, stage="nlp") from error


def resolve_dsl_source(
    session: Session, artifacts: ArtifactService, payload: Mapping[str, Any]
) -> str:
    source = payload.get("dsl_source")
    if source is None:
        source = payload.get("dsl")
    if source is None:
        source = payload.get("source")
    if source is None and isinstance(payload.get("dsl_hash"), str):
        text, _ = artifacts.get_text(session, payload["dsl_hash"])
        source = text
    if source is None and isinstance(payload.get("artifact_hash"), str):
        text, _ = artifacts.get_text(session, payload["artifact_hash"])
        source = text
    if not isinstance(source, str) or not source.strip():
        raise ApiError(
            400,
            "REQUEST_INVALID",
            "dsl_source is required.",
            stage="request",
        )
    return source


def resolve_ir(
    session: Session, artifacts: ArtifactService, payload: Mapping[str, Any]
) -> tuple[Any, str | None]:
    raw = payload.get("ir")
    provided_hash = payload.get("ir_hash") if isinstance(payload.get("ir_hash"), str) else None
    if raw is None and isinstance(payload.get("ir_hash"), str):
        document, _ = artifacts.get_json(session, payload["ir_hash"])
        raw = document
    if raw is None and isinstance(payload.get("artifact_hash"), str):
        document, _ = artifacts.get_json(session, payload["artifact_hash"])
        raw = document
    if raw is None and isinstance(payload.get("dsl_source"), str):
        compiled = compile_source(payload["dsl_source"])
        if not compiled.ok or compiled.ir is None:
            diagnostics = [item.to_dict() for item in compiled.report.diagnostics]
            raise ApiError(
                422,
                diagnostics[0]["code"] if diagnostics else "DSL_COMPILE_ERROR",
                diagnostics[0]["message"] if diagnostics else "DSL compilation failed.",
                stage="compiler",
                details={"report": compiled.report.to_dict()},
                findings=diagnostics_to_findings(diagnostics),
            )
        return compiled.ir, compiled.ir.content_hash()
    if not isinstance(raw, Mapping):
        raise ApiError(
            400,
            "REQUEST_INVALID",
            "ir document, ir_hash, or dsl_source is required.",
            stage="request",
        )
    try:
        ir = ir_from_document(raw)
    except Exception as error:
        raise ApiError(
            422,
            "DSL_INVALID_IR",
            f"IR document is invalid: {error}",
            stage="pattern",
        ) from error
    ir_hash = ir.content_hash()
    if provided_hash is not None and provided_hash != ir_hash:
        raise ApiError(
            422,
            "ARTIFACT_HASH_MISMATCH",
            "Provided ir_hash does not match the IR document content.",
            stage="pattern",
            details={"expected": ir_hash, "actual": provided_hash},
        )
    return ir, ir_hash


def _lookup_pattern_by_core_hash(
    session: Session, artifacts: ArtifactService, pattern_hash: str
) -> PatternArtifact:
    row = session.scalar(
        select(PatternArtifactRecord).where(
            PatternArtifactRecord.pattern_hash == pattern_hash
        )
    )
    if row is not None and row.object_hash:
        document, _ = artifacts.get_json(session, row.object_hash)
        return parse_pattern_document(document)
    # Also accept an object digest for convenience.
    try:
        document, _ = artifacts.get_json(session, pattern_hash)
        return parse_pattern_document(document)
    except ArtifactNotFoundError as error:
        raise ApiError(
            404,
            "NOT_FOUND",
            "Pattern artifact not found.",
            stage="pattern",
            details={"pattern_hash": pattern_hash},
        ) from error


def resolve_pattern(
    session: Session, artifacts: ArtifactService, payload: Mapping[str, Any]
) -> PatternArtifact:
    raw = payload.get("pattern")
    try:
        if isinstance(raw, Mapping):
            return parse_pattern_document(raw)
        for field_name in ("pattern_hash", "artifact_hash", "object_hash"):
            value = payload.get(field_name)
            if isinstance(value, str):
                if field_name == "pattern_hash":
                    return _lookup_pattern_by_core_hash(session, artifacts, value)
                document, _ = artifacts.get_json(session, value)
                return parse_pattern_document(document)
        # Accept a pattern document supplied as the top-level body.
        if "matrix" in payload and isinstance(payload.get("artifact_hash"), str):
            return parse_pattern_document(payload)
    except ApiError:
        raise
    except ArtifactNotFoundError as error:
        raise ApiError(
            404,
            "NOT_FOUND",
            "Pattern artifact not found.",
            stage="pattern",
        ) from error
    except Exception as error:
        raise ApiError(
            422,
            "PATTERN_INVALID_ARTIFACT",
            f"Pattern input is invalid: {error}",
            stage="pattern",
        ) from error
    raise ApiError(
        400,
        "REQUEST_INVALID",
        "pattern document, pattern_hash, or artifact_hash is required.",
        stage="request",
    )


def resolve_draft(
    session: Session, artifacts: ArtifactService, payload: Mapping[str, Any]
) -> DraftArtifact:
    raw = payload.get("draft")
    try:
        if isinstance(raw, Mapping):
            return parse_draft_document(raw)
        for field_name in ("draft_hash", "artifact_hash", "object_hash"):
            value = payload.get(field_name)
            if isinstance(value, str):
                if field_name == "draft_hash":
                    row = session.scalar(
                        select(WeavingDraft).where(WeavingDraft.draft_hash == value)
                    )
                    if row is not None and row.object_hash:
                        document, _ = artifacts.get_json(session, row.object_hash)
                        return parse_draft_document(document)
                document, _ = artifacts.get_json(session, value)
                return parse_draft_document(document)
        draft_id = payload.get("draft_id")
        if isinstance(draft_id, str):
            row = session.get(WeavingDraft, draft_id)
            if row is None or not row.object_hash:
                raise ApiError(
                    404,
                    "NOT_FOUND",
                    "Draft not found.",
                    stage="draft",
                    details={"draft_id": draft_id},
                )
            document, _ = artifacts.get_json(session, row.object_hash)
            return parse_draft_document(document)
        if "threading" in payload and "draft_hash" in payload:
            return parse_draft_document(payload)
    except ApiError:
        raise
    except ArtifactNotFoundError as error:
        raise ApiError(
            404,
            "NOT_FOUND",
            "Draft artifact not found.",
            stage="draft",
        ) from error
    except Exception as error:
        raise ApiError(
            422,
            "DRAFT_INVALID_ARTIFACT",
            f"Draft input is invalid: {error}",
            stage="draft",
        ) from error
    raise ApiError(
        400,
        "REQUEST_INVALID",
        "draft document, draft_hash, draft_id, or artifact_hash is required.",
        stage="request",
    )


# ----------------------------------------------------------------------
# Stage services
# ----------------------------------------------------------------------
def interpret_prompt(
    session: Session,
    artifacts: ArtifactService,
    prompt: str,
    *,
    context: Mapping[str, Any] | None = None,
    settings: Settings,
    metrics: Metrics | None = None,
) -> dict[str, Any]:
    gateway = LanguageGateway(
        GatewayOptions(max_input_chars=settings.max_prompt_chars, max_calls_per_minute=None)
    )
    result = gateway.interpret(prompt, BaselineAdapter(), context=context)
    document = result.to_document()
    document["ok"] = result.status == "ok"
    document["status"] = result.status
    document["clarifications"] = (
        [item.to_document() for item in result.design_spec.clarifications]
        if result.design_spec is not None
        else []
    )
    document["unsupported"] = (
        [item.to_document() for item in result.design_spec.unsupported]
        if result.design_spec is not None
        else []
    )
    document["findings"] = diagnostics_to_findings(
        [item.to_dict() for item in result.diagnostics]
    )
    artifact_summaries: list[dict[str, Any]] = []
    if result.design_spec is not None:
        spec = result.design_spec
        obj = artifacts.put_json(
            session,
            spec.to_document(),
            artifact_type="design_spec",
            schema_version=spec.schema_version,
            source_id=spec.design_spec_id,
        )
        document["design_spec_hash"] = spec.content_hash()
        document["artifact"] = _obj_summary(obj)
        document["artifacts"] = [_obj_summary(obj)]
        artifact_summaries = [_obj_summary(obj)]
    if result.model_run is not None:
        model_run = result.model_run
        existing = session.get(ModelRun, model_run.run_id)
        if existing is None:
            session.add(
                ModelRun(
                    id=model_run.run_id,
                    design_version_id=None,
                    model_id=model_run.model_id,
                    model_version=model_run.model_version,
                    adapter_version=model_run.adapter_version,
                    prompt_template_version=model_run.prompt_template_version,
                    decoding_json=dict(model_run.decoding_config),
                    input_hash=model_run.input_hash,
                    output_hash=model_run.output_hash,
                    latency_ms=model_run.latency_ms,
                    provider=model_run.info.provider,
                    attempt=model_run.attempt,
                    run_json=model_run.to_document(),
                    created_at=utcnow(),
                )
            )
            session.flush()
    if metrics is not None:
        metrics.stage("nlp", result.status)
        metrics.inc("model_calls")
    document.setdefault("artifacts", artifact_summaries)
    return document


def generate_dsl(
    session: Session,
    artifacts: ArtifactService,
    spec: DesignSpec,
    *,
    metrics: Metrics | None = None,
) -> dict[str, Any]:
    if spec.status.value != "ok":
        findings = diagnostics_to_findings(
            [
                {
                    "rule_id": "DESIGN_SPEC_NOT_READY",
                    "severity": "error",
                    "message": "DesignSpec is not ready for DSL generation.",
                }
            ]
        )
        raise ApiError(
            422,
            "DESIGN_SPEC_NOT_READY",
            "DesignSpec requires clarification or contains unsupported features.",
            stage="dsl",
            details={
                "status": spec.status.value,
                "clarifications": [item.to_document() for item in spec.clarifications],
                "unsupported": [item.to_document() for item in spec.unsupported],
            },
            findings=findings,
        )
    try:
        dsl_source = emit_dsl(spec)
    except Exception as error:
        raise core_error_to_api_error(error, stage="dsl") from error
    obj = artifacts.put_text(
        session,
        dsl_source,
        artifact_type="dsl_source",
        schema_version=spec.schema_version,
        source_id=spec.design_spec_id,
    )
    response = {
        "ok": True,
        "design_spec_id": spec.design_spec_id,
        "design_spec_hash": spec.content_hash(),
        "dsl_source": dsl_source,
        "dsl_hash": obj.hash,
        "grammar_version": spec.schema_version,
        "artifact": _obj_summary(obj),
        "artifacts": [_obj_summary(obj)],
    }
    if metrics is not None:
        metrics.stage("dsl", "ok")
    return response


def compile_dsl(
    session: Session,
    artifacts: ArtifactService,
    dsl_source: str,
    *,
    idempotency_key: str | None = None,
    metrics: Metrics | None = None,
) -> dict[str, Any]:
    key = validate_idempotency_key(idempotency_key)
    scope = "compiler_compile"
    request_hash = hash_request({"dsl_source": dsl_source})
    if key:
        hit = lookup_idempotency(session, scope, key, request_hash)
        if hit is not None:
            return response_from_key(hit)
    compiled = compile_source(dsl_source)
    report_doc = compiled.report.to_dict()
    if not compiled.ok or compiled.ir is None:
        diagnostics = list(report_doc.get("diagnostics") or [])
        findings = diagnostics_to_findings(diagnostics)
        error_diag = next(
            (
                item
                for item in diagnostics
                if isinstance(item, Mapping) and item.get("severity") == "error"
            ),
            diagnostics[0] if diagnostics else None,
        )
        code = (
            str(error_diag.get("code"))
            if isinstance(error_diag, Mapping) and error_diag.get("code")
            else "DSL_COMPILE_ERROR"
        )
        message = (
            str(error_diag.get("message"))
            if isinstance(error_diag, Mapping) and error_diag.get("message")
            else "DSL compilation failed."
        )
        if metrics is not None:
            metrics.stage("compiler", "failed")
        raise ApiError(
            422,
            code,
            message,
            stage="compiler",
            details={"report": report_doc},
            findings=findings,
        )
    ir = compiled.ir
    program_row, dsl_obj = register_weave_program(
        session,
        artifacts,
        dsl_source,
        design_id=None,
        design_version_id=None,
        design_request_id=None,
        grammar_version=ir.source.grammar_version,
    )
    compilation_row, ir_obj = register_compilation_artifact(
        session,
        artifacts,
        ir,
        program_id=program_row.id,
        design_version_id=None,
    )
    response = {
        "ok": True,
        "ir": ir.to_document(),
        "ir_hash": ir.content_hash(),
        "dsl_source": dsl_source,
        "dsl_hash": dsl_obj.hash,
        "source_hash": program_row.source_hash,
        "grammar_version": ir.source.grammar_version,
        "compiler_version": ir.provenance.compiler_version,
        "program_id": program_row.id,
        "compilation_id": compilation_row.id,
        "report": report_doc,
        "artifact": _obj_summary(ir_obj),
        "artifacts": [_obj_summary(dsl_obj), _obj_summary(ir_obj)],
    }
    if key:
        save_idempotency(
            session,
            scope,
            key,
            request_hash,
            200,
            response,
            resource_id=ir_obj.hash,
        )
    if metrics is not None:
        metrics.stage("compiler", "ok")
    return response


def generate_pattern_manual(
    session: Session,
    artifacts: ArtifactService,
    ir: Any,
    *,
    ir_hash: str | None = None,
    metrics: Metrics | None = None,
) -> dict[str, Any]:
    computed_hash = ir.content_hash()
    if ir_hash is not None and ir_hash != computed_hash:
        raise ApiError(
            422,
            "ARTIFACT_HASH_MISMATCH",
            "Provided IR hash does not match the IR content.",
            stage="pattern",
            details={"expected": computed_hash, "actual": ir_hash},
        )
    try:
        pattern = generate_pattern(ir)
    except PatternError as error:
        if metrics is not None:
            metrics.stage("pattern", "failed")
        raise core_error_to_api_error(error, stage="pattern") from error
    except Exception as error:
        raise core_error_to_api_error(error, stage="pattern") from error
    _, obj, _ = register_pattern_artifact(
        session,
        artifacts,
        pattern,
        design_version_id=None,
        compilation_id=None,
        artifact_type="pattern",
    )
    api_doc = pattern_artifact_to_api_doc(pattern)
    response = {
        "ok": True,
        "pattern": api_doc,
        "pattern_id": pattern.pattern_id,
        "pattern_hash": pattern.artifact_hash(),
        "artifact_hash": pattern.artifact_hash(),
        "object_hash": obj.hash,
        "ir_hash": computed_hash,
        "rows": pattern.rows,
        "columns": pattern.columns,
        "artifact": _obj_summary(obj),
        "artifacts": [_obj_summary(obj)],
    }
    if metrics is not None:
        metrics.stage("pattern", "ok")
    return response


def validate_manual(
    session: Session,
    artifacts: ArtifactService,
    *,
    scope: str,
    pattern: PatternArtifact | None = None,
    draft: DraftArtifact | None = None,
    ir: Any | None = None,
    simulation: Any | None = None,
    metrics: Metrics | None = None,
) -> dict[str, Any]:
    normalized_scope = scope.strip().lower()
    try:
        if normalized_scope == "pattern":
            if pattern is None:
                raise ApiError(
                    400,
                    "REQUEST_INVALID",
                    "pattern is required for scope=pattern.",
                    stage="validation",
                )
            report = (
                validate_pattern_from_ir(pattern, ir)
                if ir is not None
                else validate_pattern(pattern)
            )
        elif normalized_scope == "draft":
            if draft is None or pattern is None:
                raise ApiError(
                    400,
                    "REQUEST_INVALID",
                    "pattern and draft are required for scope=draft.",
                    stage="validation",
                )
            report = verify_draft(draft, pattern)
        elif normalized_scope == "simulation":
            if simulation is None:
                raise ApiError(
                    400,
                    "REQUEST_INVALID",
                    "simulation result is required for scope=simulation.",
                    stage="validation",
                )
            report = simulation.verification
        else:
            raise ApiError(
                422,
                "VALIDATION_SCOPE_INVALID",
                "scope must be pattern, draft or simulation.",
                stage="validation",
                details={"scope": scope},
            )
    except ApiError:
        raise
    except (ValidationError, Exception) as error:
        if isinstance(error, (ValidationError,)):
            raise core_error_to_api_error(error, stage="validation") from error
        from weave_validation import ValidationConfigError

        if isinstance(error, ValidationConfigError):
            raise core_error_to_api_error(error, stage="validation") from error
        raise
    _, obj, _ = register_validation_report(
        session, artifacts, report, design_version_id=None
    )
    report_doc = validation_report_to_api(report)
    response = {
        "ok": bool(report.ok),
        "status": report.status.value,
        "scope": report.scope.value,
        "report": report_doc,
        "report_id": report.report_id,
        "report_hash": report.report_hash(),
        "findings": report_doc["findings"],
        "summary": report_doc.get("summary"),
        "artifact": _obj_summary(obj),
        "artifacts": [_obj_summary(obj)],
    }
    if metrics is not None:
        metrics.stage("validation", "ok" if report.ok else "invalid")
    return response


def generate_draft_manual(
    session: Session,
    artifacts: ArtifactService,
    pattern: PatternArtifact,
    *,
    profile: Any = None,
    options: Mapping[str, Any] | None = None,
    metrics: Metrics | None = None,
) -> dict[str, Any]:
    draft_options: DraftOptions | None = None
    if options is not None:
        if not isinstance(options, Mapping):
            raise ApiError(
                400,
                "REQUEST_INVALID",
                "options must be an object.",
                stage="draft",
            )
        unknown = set(options) - {"realization", "reed"}
        if unknown:
            raise ApiError(
                400,
                "REQUEST_INVALID",
                "Unknown draft option field(s): " + ", ".join(sorted(str(k) for k in unknown)),
                stage="draft",
            )
        try:
            draft_options = DraftOptions(
                realization=options.get("realization", "auto"),
                reed=options.get("reed"),
            )
        except DraftError as error:
            raise core_error_to_api_error(error, stage="draft") from error
        except Exception as error:
            raise ApiError(
                422,
                "DRAFT_INVALID_OPTIONS",
                f"Draft options are invalid: {error}",
                stage="draft",
            ) from error
    profile_input: Any = profile
    if profile_input == "auto" or profile_input == "":
        profile_input = None
    if isinstance(profile_input, list):
        raise ApiError(
            422,
            "DRAFT_INVALID_PROFILE",
            "profile must be a profile id string, profile object, or 'auto'.",
            stage="draft",
        )
    try:
        draft_result = generate_draft(
            pattern,
            profile_input,
            options=draft_options,
        )
    except DraftError as error:
        if metrics is not None:
            metrics.stage("draft", "failed")
        raise core_error_to_api_error(error, stage="draft") from error
    except Exception as error:
        if metrics is not None:
            metrics.stage("draft", "failed")
        raise core_error_to_api_error(error, stage="draft") from error
    _, draft_obj, _ = register_draft_artifact(
        session, artifacts, draft_result.draft, design_version_id=None
    )
    report_row, report_obj, _ = register_validation_report(
        session, artifacts, draft_result.verification, design_version_id=None
    )
    draft_doc = draft_artifact_to_api_doc(
        draft_result.draft,
        verification_status=draft_result.verification.status.value,
    )
    report_doc = validation_report_to_api(draft_result.verification)
    response = {
        "ok": bool(draft_result.ok),
        "draft": draft_doc,
        "verification": report_doc,
        "verification_status": draft_result.verification.status.value,
        "draft_id": draft_result.draft.draft_id,
        "draft_hash": draft_result.draft.artifact_hash(),
        "pattern_hash": draft_result.draft.pattern_hash,
        "object_hash": draft_obj.hash,
        "report_id": report_row.id,
        "report_hash": report_row.report_hash,
        "profile_id": draft_result.draft.loom_profile.profile_id,
        "profile_version": draft_result.draft.loom_profile.profile_version,
        "artifact": _obj_summary(draft_obj),
        "artifacts": [_obj_summary(draft_obj), _obj_summary(report_obj)],
    }
    if metrics is not None:
        metrics.stage("draft", "ok")
    return response


__all__ = [
    "compile_dsl",
    "generate_draft_manual",
    "generate_dsl",
    "generate_pattern_manual",
    "interpret_prompt",
    "resolve_design_spec",
    "resolve_draft",
    "resolve_dsl_source",
    "resolve_ir",
    "resolve_pattern",
    "validate_manual",
]
