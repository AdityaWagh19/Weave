"""Manual/fallback REST stage routes."""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Depends, Header, Query, Request
from fastapi.responses import JSONResponse

from weave_api import manual as manual_services
from weave_api.domain_io import (
    core_error_to_api_error,
    parse_simulation_document,
)
from weave_api.errors import ApiError
from weave_api.idempotency import (
    hash_request,
    lookup_idempotency,
    response_from_key,
    save_idempotency,
    validate_idempotency_key,
)
from weave_api.persistence import register_draft_artifact
from weave_api.routes.deps import (
    DbSession,
    get_artifacts,
    get_manager,
    get_metrics,
    get_settings,
    nlp_rate_limit,
    simulation_rate_limit,
)
from weave_api.schemas import (
    CompileRequest,
    DraftGenerateRequest,
    DslGenerateRequest,
    NlpInterpretRequest,
    PatternGenerateRequest,
    SimulationCreateRequest,
    ValidateRequest,
    check_payload_bounds,
)

router = APIRouter(tags=["pipeline"])


@router.post("/nlp/interpret", dependencies=[Depends(nlp_rate_limit)])
def interpret(
    body: NlpInterpretRequest,
    request: Request,
    session: DbSession,
) -> dict[str, Any]:
    settings = get_settings(request)
    check_payload_bounds(body.model_dump(), settings, prompt=body.prompt)
    if body.context is not None:
        check_payload_bounds(body.context, settings)
    try:
        response = manual_services.interpret_prompt(
            session,
            get_artifacts(request),
            body.prompt,
            context=body.context,
            settings=settings,
            metrics=get_metrics(request),
        )
        session.commit()
    except Exception:
        session.rollback()
        raise
    return response


@router.post("/dsl/generate")
def dsl_generate(
    body: DslGenerateRequest,
    request: Request,
    session: DbSession,
) -> dict[str, Any]:
    settings = get_settings(request)
    check_payload_bounds(body.model_dump(), settings)
    artifacts = get_artifacts(request)
    spec = manual_services.resolve_design_spec(session, artifacts, body.model_dump())
    try:
        response = manual_services.generate_dsl(
            session, artifacts, spec, metrics=get_metrics(request)
        )
        session.commit()
    except Exception:
        session.rollback()
        raise
    return response


@router.post("/compiler/compile")
def compiler_compile(
    body: CompileRequest,
    request: Request,
    session: DbSession,
    idempotency_header: Annotated[
        str | None, Header(alias="Idempotency-Key")
    ] = None,
) -> dict[str, Any]:
    settings = get_settings(request)
    artifacts = get_artifacts(request)
    dsl_source = manual_services.resolve_dsl_source(session, artifacts, body.model_dump())
    check_payload_bounds(body.model_dump(), settings, dsl_source=dsl_source)
    if (
        body.idempotency_key
        and idempotency_header
        and body.idempotency_key != idempotency_header
    ):
        raise ApiError(
            400,
            "REQUEST_INVALID",
            "idempotency_key body and Idempotency-Key header disagree.",
            stage="request",
        )
    key = body.idempotency_key or idempotency_header
    try:
        response = manual_services.compile_dsl(
            session,
            artifacts,
            dsl_source,
            idempotency_key=key,
            metrics=get_metrics(request),
        )
        session.commit()
    except Exception:
        session.rollback()
        raise
    return response


@router.post("/patterns/generate")
def patterns_generate(
    body: PatternGenerateRequest,
    request: Request,
    session: DbSession,
) -> dict[str, Any]:
    settings = get_settings(request)
    check_payload_bounds(body.model_dump(), settings)
    artifacts = get_artifacts(request)
    payload = body.model_dump()
    ir, ir_hash = manual_services.resolve_ir(session, artifacts, payload)
    try:
        response = manual_services.generate_pattern_manual(
            session,
            artifacts,
            ir,
            ir_hash=ir_hash,
            metrics=get_metrics(request),
        )
        session.commit()
    except Exception:
        session.rollback()
        raise
    return response


@router.post("/validate")
def validate(
    body: ValidateRequest,
    request: Request,
    session: DbSession,
) -> dict[str, Any]:
    settings = get_settings(request)
    check_payload_bounds(body.model_dump(), settings)
    artifacts = get_artifacts(request)
    scope = body.scope.strip().lower()
    payload = body.model_dump()
    try:
        if scope == "pattern":
            pattern = manual_services.resolve_pattern(session, artifacts, payload)
            ir = None
            if body.ir is not None or body.ir_hash is not None:
                ir, _ = manual_services.resolve_ir(session, artifacts, payload)
            response = manual_services.validate_manual(
                session,
                artifacts,
                scope="pattern",
                pattern=pattern,
                ir=ir,
                metrics=get_metrics(request),
            )
        elif scope == "draft":
            pattern = manual_services.resolve_pattern(session, artifacts, payload)
            draft = manual_services.resolve_draft(session, artifacts, payload)
            response = manual_services.validate_manual(
                session,
                artifacts,
                scope="draft",
                pattern=pattern,
                draft=draft,
                metrics=get_metrics(request),
            )
        elif scope == "simulation":
            raw = body.simulation
            if raw is None and body.artifact_hash:
                raw, _ = artifacts.get_json(session, body.artifact_hash)
            if raw is None:
                raise ApiError(
                    400,
                    "REQUEST_INVALID",
                    "simulation document or artifact_hash is required.",
                    stage="validation",
                )
            try:
                simulation = parse_simulation_document(raw)
            except Exception as error:
                raise ApiError(
                    422,
                    "VALIDATION_INVALID_SIMULATION",
                    f"Simulation input is invalid: {error}",
                    stage="validation",
                ) from error
            response = manual_services.validate_manual(
                session,
                artifacts,
                scope="simulation",
                simulation=simulation,
                metrics=get_metrics(request),
            )
        else:
            raise ApiError(
                422,
                "VALIDATION_SCOPE_INVALID",
                "scope must be pattern, draft or simulation.",
                stage="validation",
                details={"scope": body.scope},
            )
        session.commit()
    except Exception:
        session.rollback()
        raise
    return response


@router.post("/drafts/generate")
def drafts_generate(
    body: DraftGenerateRequest,
    request: Request,
    session: DbSession,
) -> dict[str, Any]:
    settings = get_settings(request)
    check_payload_bounds(body.model_dump(), settings)
    artifacts = get_artifacts(request)
    pattern = manual_services.resolve_pattern(session, artifacts, body.model_dump())
    try:
        response = manual_services.generate_draft_manual(
            session,
            artifacts,
            pattern,
            profile=body.profile,
            options=body.options,
            metrics=get_metrics(request),
        )
        session.commit()
    except Exception:
        session.rollback()
        raise
    return response


@router.post("/simulations", dependencies=[Depends(simulation_rate_limit)])
def create_simulation(
    body: SimulationCreateRequest,
    request: Request,
    session: DbSession,
    idempotency_header: Annotated[
        str | None, Header(alias="Idempotency-Key")
    ] = None,
) -> JSONResponse:
    settings = get_settings(request)
    check_payload_bounds(body.model_dump(), settings)
    artifacts = get_artifacts(request)
    manager = get_manager(request)
    if (
        body.idempotency_key
        and idempotency_header
        and body.idempotency_key != idempotency_header
    ):
        raise ApiError(
            400,
            "REQUEST_INVALID",
            "idempotency_key body and Idempotency-Key header disagree.",
            stage="request",
        )
    key = validate_idempotency_key(body.idempotency_key or idempotency_header)
    scope = "simulation_create"
    payload_for_hash = body.model_dump()
    payload_for_hash.pop("idempotency_key", None)
    request_hash = hash_request(payload_for_hash)
    if key:
        hit = lookup_idempotency(session, scope, key, request_hash)
        if hit is not None:
            return JSONResponse(content=response_from_key(hit), status_code=hit.status_code)
    draft = manual_services.resolve_draft(session, artifacts, body.model_dump())
    options = None
    if body.options is not None:
        from weave_simulator import SimulatorOptions

        try:
            options = SimulatorOptions.from_document(body.options)
        except Exception as error:
            raise core_error_to_api_error(error, stage="simulation") from error
    try:
        draft_row, _draft_obj, _doc = register_draft_artifact(
            session, artifacts, draft, design_version_id=None
        )
        session.commit()
    except Exception:
        session.rollback()
        raise
    try:
        response = manager.create_simulation(
            draft=draft,
            draft_record_id=draft_row.id,
            options=options,
            auto_run=body.auto_run,
            simulation_id=body.simulation_id,
        )
    except Exception:
        session.rollback()
        raise
    if key:
        try:
            save_idempotency(
                session,
                scope,
                key,
                request_hash,
                201,
                response,
                resource_id=response.get("simulation_id"),
            )
            session.commit()
        except Exception:
            session.rollback()
            raise
    return JSONResponse(content=response, status_code=201)


@router.get("/simulations")
def list_simulations(
    request: Request,
    limit: Annotated[int, Query(ge=1, le=500)] = 100,
    design_id: Annotated[str | None, Query()] = None,
) -> dict[str, Any]:
    items = get_manager(request).list_simulations(limit=limit, design_id=design_id)
    return {"simulations": items, "count": len(items)}


__all__ = ["router"]
