"""Small shared helpers: UTC timestamps, stable IDs, bounded string checks."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any


def utcnow() -> datetime:
    return datetime.now(UTC)


def iso_utc(value: datetime | str | None) -> str | None:
    if value is None:
        return None
    if isinstance(value, str):
        return value
    if value.tzinfo is None:
        value = value.replace(tzinfo=UTC)
    return value.astimezone(UTC).isoformat().replace("+00:00", "Z")


def new_id(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:24]}"


def slugify(value: str, *, max_length: int = 48) -> str:
    allowed = [ch.lower() if ch.isalnum() else "-" for ch in value]
    slug = "".join(allowed)
    while "--" in slug:
        slug = slug.replace("--", "-")
    slug = slug.strip("-")
    return (slug or "design")[:max_length].strip("-") or "design"


def json_safe(value: Any) -> Any:
    """Convert tuples/Sets/datetimes recursively into JSON-compatible values."""
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    if isinstance(value, datetime):
        return iso_utc(value)
    if isinstance(value, dict):
        return {str(k): json_safe(v) for k, v in value.items()}
    if isinstance(value, (list, tuple, set, frozenset)):
        return [json_safe(item) for item in value]
    return str(value)


__all__ = ["iso_utc", "json_safe", "new_id", "slugify", "utcnow"]
