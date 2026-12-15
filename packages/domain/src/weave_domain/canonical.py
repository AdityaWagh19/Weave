"""Canonical serialization and hashing (D-10).

Canonical JSON is UTF-8, key-sorted, compact and free of volatile timestamps.
Floating-point values are rejected; physical quantities must be serialized as
integer canonical values or decimal strings so hashes do not drift across
platforms.
"""

from __future__ import annotations

import hashlib
import json
from typing import Any


class CanonicalizationError(ValueError):
    """Raised when a value cannot be serialized canonically."""


def _canonicalize(value: Any, path: str) -> Any:
    if value is None or isinstance(value, (bool, int, str)):
        return value
    if isinstance(value, float):
        raise CanonicalizationError(
            f"{path}: floats are not canonical; use an integer or decimal string"
        )
    if isinstance(value, (list, tuple)):
        return [_canonicalize(item, f"{path}[{index}]") for index, item in enumerate(value)]
    if isinstance(value, dict):
        result: dict[str, Any] = {}
        for key, item in value.items():
            if not isinstance(key, str):
                raise CanonicalizationError(f"{path}: object keys must be strings")
            result[key] = _canonicalize(item, f"{path}.{key}")
        return result
    raise CanonicalizationError(f"{path}: unsupported type {type(value).__name__}")


def canonical_json(value: Any) -> str:
    """Return deterministic compact JSON with sorted object keys."""
    canonical = _canonicalize(value, "$")
    return json.dumps(canonical, ensure_ascii=False, separators=(",", ":"), sort_keys=True)


def canonical_bytes(value: Any) -> bytes:
    return canonical_json(value).encode("utf-8")


def sha256_hex(value: Any) -> str:
    """Return the lowercase SHA-256 hex digest of a canonically serialized value."""
    return hashlib.sha256(canonical_bytes(value)).hexdigest()
