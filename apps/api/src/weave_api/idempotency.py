"""Optional idempotency key handling for create/request/compile/simulate routes."""

from __future__ import annotations

import copy
from collections.abc import Mapping
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session
from weave_domain.canonical import sha256_hex

from weave_api.db.models import IdempotencyKey
from weave_api.errors import ApiError
from weave_api.util import utcnow


def hash_request(payload: Any) -> str:
    return sha256_hex({"request": payload})


def validate_idempotency_key(key: str | None) -> str | None:
    if key is None:
        return None
    if not isinstance(key, str) or not key.strip():
        return None
    cleaned = key.strip()
    if len(cleaned) > 200:
        raise ApiError(
            400,
            "REQUEST_INVALID",
            "idempotency_key exceeds 200 characters.",
            stage="request",
        )
    return cleaned


def lookup_idempotency(
    session: Session, scope: str, key: str, request_hash: str
) -> IdempotencyKey | None:
    row = session.scalar(
        select(IdempotencyKey).where(
            IdempotencyKey.scope == scope, IdempotencyKey.key == key
        )
    )
    if row is None:
        return None
    if row.request_hash != request_hash:
        raise ApiError(
            409,
            "IDEMPOTENCY_CONFLICT",
            "Idempotency key was already used with a different request.",
            stage="request",
            details={"scope": scope},
        )
    return row


def save_idempotency(
    session: Session,
    scope: str,
    key: str,
    request_hash: str,
    status_code: int,
    response: Mapping[str, Any],
    *,
    resource_id: str | None = None,
) -> IdempotencyKey:
    existing = lookup_idempotency(session, scope, key, request_hash)
    if existing is not None:
        return existing
    row = IdempotencyKey(
        scope=scope,
        key=key,
        request_hash=request_hash,
        status_code=status_code,
        response_json=copy.deepcopy(dict(response)),
        resource_id=resource_id,
        created_at=utcnow(),
    )
    try:
        with session.begin_nested():
            session.add(row)
            session.flush()
    except Exception:
        existing = session.scalar(
            select(IdempotencyKey).where(
                IdempotencyKey.scope == scope, IdempotencyKey.key == key
            )
        )
        if existing is None:
            raise
        if existing.request_hash != request_hash:
            raise ApiError(
                409,
                "IDEMPOTENCY_CONFLICT",
                "Idempotency key was already used with a different request.",
                stage="request",
                details={"scope": scope},
            ) from None
        return existing
    return row


def response_from_key(row: IdempotencyKey) -> dict[str, Any]:
    return copy.deepcopy(dict(row.response_json))


__all__ = [
    "hash_request",
    "lookup_idempotency",
    "response_from_key",
    "save_idempotency",
    "validate_idempotency_key",
]
