"""Design creation, design requests, versions, artifacts and exports."""

from __future__ import annotations

import hashlib
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Header, Query, Request
from fastapi.responses import JSONResponse, Response

from weave_api.context import get_correlation_id
from weave_api.db.models import Design, DesignRequest, DesignVersion
from weave_api.errors import ApiError
from weave_api.exports import export_version
from weave_api.routes.deps import (
    DbSession,
    get_artifacts,
    get_metrics,
    get_orchestrator,
    get_settings,
    nlp_rate_limit,
)
from weave_api.schemas import (
    DesignCreateRequest,
    DesignRequestBody,
    DesignRunResponse,
    check_payload_bounds,
)

router = APIRouter(tags=["designs"])


def _resolved_header_key(body_key: str | None, header_key: str | None) -> str | None:
    if body_key and header_key and body_key != header_key:
        raise ApiError(
            400,
            "REQUEST_INVALID",
            "idempotency_key body and Idempotency-Key header disagree.",
            stage="request",
        )
    return body_key or header_key


@router.post("/designs")
def create_design(
    body: DesignCreateRequest,
    request: Request,
    session: DbSession,
    idempotency_header: Annotated[
        str | None, Header(alias="Idempotency-Key")
    ] = None,
) -> JSONResponse:
    settings = get_settings(request)
    if len(body.name) > settings.max_string_chars:
        raise ApiError(
            400,
            "REQUEST_TOO_LARGE",
            "name exceeds the configured limit.",
            stage="request",
        )
    key = _resolved_header_key(body.idempotency_key, idempotency_header)
    orchestrator = get_orchestrator(request)
    response, status_code = orchestrator.create_design(session, body.name, idempotency_key=key)
    session.commit()
    return JSONResponse(content=response, status_code=status_code)


@router.get("/designs")
def list_designs(
    request: Request,
    session: DbSession,
    limit: Annotated[int, Query(ge=1, le=200)] = 100,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> dict[str, Any]:
    return get_orchestrator(request).list_designs(session, limit=limit, offset=offset)


@router.get("/designs/{design_id}")
def get_design(
    design_id: str,
    request: Request,
    session: DbSession,
    version_id: Annotated[str | None, Query()] = None,
) -> dict[str, Any]:
    return get_orchestrator(request).get_design(session, design_id, version_id=version_id)


@router.get("/designs/{design_id}/versions")
def get_design_versions(
    design_id: str,
    request: Request,
    session: DbSession,
) -> dict[str, Any]:
    return get_orchestrator(request).get_versions(session, design_id)


@router.get("/designs/{design_id}/versions/{version_id}")
def get_design_version_run(
    design_id: str,
    version_id: str,
    request: Request,
    session: DbSession,
) -> dict[str, Any]:
    response = get_orchestrator(request).get_design(
        session, design_id, version_id=version_id
    )
    run = response.get("latest_run")
    if run is None:
        raise ApiError(404, "NOT_FOUND", "Design version not found.", stage="design")
    return DesignRunResponse.model_validate(run).model_dump()


@router.get("/designs/{design_id}/runs/{version_id}")
def get_design_run_alias(
    design_id: str,
    version_id: str,
    request: Request,
    session: DbSession,
) -> dict[str, Any]:
    return get_design_version_run(design_id, version_id, request, session)


@router.post(
    "/designs/{design_id}/requests",
    dependencies=[Depends(nlp_rate_limit)],
)
def submit_design_request(
    design_id: str,
    body: DesignRequestBody,
    request: Request,
    session: DbSession,
    idempotency_header: Annotated[
        str | None, Header(alias="Idempotency-Key")
    ] = None,
) -> Response:
    settings = get_settings(request)
    check_payload_bounds(
        body.model_dump(by_alias=True),
        settings,
        prompt=body.prompt,
    )
    if body.context is not None:
        check_payload_bounds(body.context, settings)
    key = _resolved_header_key(body.idempotency_key, idempotency_header)
    orchestrator = get_orchestrator(request)
    correlation_id = get_correlation_id()
    if body.async_:
        operation = orchestrator.submit_design_request_async(
            session,
            design_id,
            body.prompt,
            idempotency_key=key,
            correlation_id=correlation_id,
        )
        session.commit()
        return JSONResponse(
            content=operation,
            status_code=202,
            headers={"Location": f"/api/v1/operations/{operation['operation_id']}"},
        )
    try:
        response = orchestrator.execute_design_request(
            session,
            design_id,
            body.prompt,
            idempotency_key=key,
            correlation_id=correlation_id,
        )
        validated = DesignRunResponse.model_validate(response).model_dump()
        session.commit()
    except Exception:
        session.rollback()
        raise
    return JSONResponse(content=validated, status_code=200)


@router.get("/designs/{design_id}/artifacts")
def get_design_artifacts(
    design_id: str,
    request: Request,
    session: DbSession,
) -> dict[str, Any]:
    return get_orchestrator(request).get_design_artifacts(session, design_id)


@router.get("/designs/{design_id}/export")
def export_design(
    design_id: str,
    request: Request,
    session: DbSession,
    format: Annotated[str, Query(max_length=32)] = "json",
    include_events: bool = False,
    version_id: Annotated[str | None, Query()] = None,
) -> Response:
    design = session.get(Design, design_id)
    if design is None:
        raise ApiError(404, "NOT_FOUND", "Design not found.", stage="export")
    orchestrator = get_orchestrator(request)
    version: DesignVersion | None
    if version_id is not None:
        version = session.get(DesignVersion, version_id)
        if version is None or version.design_id != design_id:
            raise ApiError(
                404,
                "NOT_FOUND",
                "Design version not found.",
                stage="export",
                details={"design_id": design_id, "version_id": version_id},
            )
    else:
        version = orchestrator._latest_accepted_version(session, design_id)
        if version is None:
            raise ApiError(
                422,
                "EXPORT_NO_ACCEPTED_VERSION",
                "Design has no accepted (ok/limited) version to export.",
                stage="export",
                details={"design_id": design_id},
            )
    request_row = session.get(DesignRequest, version.request_id)
    artifacts = get_artifacts(request)
    result = export_version(
        session,
        artifacts,
        design=design,
        version=version,
        request=request_row,
        fmt=format,
        include_events=include_events,
    )
    metrics = get_metrics(request)
    metrics.inc("exports_total")
    metrics.inc(f"exports_{result.format}")
    metrics.inc("export_bytes_total", len(result.data))
    metrics.stage("export", "ok")
    headers = {
        "Content-Disposition": f'attachment; filename="{result.filename}"',
        "X-Weave-Export-Format": result.format,
        "X-Weave-Version-Id": version.id,
        "X-Weave-Artifact-Hash": hashlib.sha256(result.data).hexdigest(),
    }
    return Response(content=result.data, media_type=result.media_type, headers=headers)


__all__ = ["router"]
