"""Operation status endpoint for optional async request envelopes."""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Query, Request

from weave_api.db.models import OperationRecord
from weave_api.errors import ApiError
from weave_api.routes.deps import DbSession, get_orchestrator

router = APIRouter(tags=["operations"])


@router.get("/operations/{operation_id}")
def get_operation(
    operation_id: str,
    request: Request,
    session: DbSession,
) -> dict[str, Any]:
    operation = session.get(OperationRecord, operation_id)
    if operation is None:
        raise ApiError(
            404,
            "NOT_FOUND",
            "Operation not found.",
            stage="operations",
            details={"operation_id": operation_id},
        )
    return get_orchestrator(request).operation_to_document(operation)


@router.get("/operations")
def list_operations(
    request: Request,
    session: DbSession,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
) -> dict[str, Any]:
    from sqlalchemy import select

    capped = max(1, min(limit, 200))
    rows = session.scalars(
        select(OperationRecord).order_by(OperationRecord.created_at.desc()).limit(capped)
    ).all()
    orchestrator = get_orchestrator(request)
    return {
        "operations": [
            orchestrator.operation_to_document(row, include_result=False) for row in rows
        ],
        "count": len(rows),
    }


__all__ = ["router"]
