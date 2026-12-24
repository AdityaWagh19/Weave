"""Artifact download route."""

from __future__ import annotations

from fastapi import APIRouter, Request
from fastapi.responses import Response

from weave_api.routes.deps import DbSession, get_artifacts

router = APIRouter(tags=["artifacts"])


@router.get("/artifacts/{digest}")
def download_artifact(
    digest: str,
    request: Request,
    session: DbSession,
) -> Response:
    artifacts = get_artifacts(request)
    data, obj = artifacts.get_bytes(session, digest)
    headers = {
        "X-Artifact-Hash": obj.hash,
        "Content-Disposition": f'attachment; filename="{obj.hash}"',
    }
    return Response(content=data, media_type=obj.media_type, headers=headers)


__all__ = ["router"]
