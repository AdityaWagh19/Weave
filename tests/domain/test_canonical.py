from __future__ import annotations

import pytest
from weave_domain import CanonicalizationError, canonical_json, sha256_hex


def test_canonical_json_sorts_keys_and_is_compact() -> None:
    assert canonical_json({"b": 2, "a": 1}) == '{"a":1,"b":2}'
    assert canonical_json([3, 1, 2]) == "[3,1,2]"
    assert canonical_json("café") == '"café"'


def test_canonical_json_rejects_floats_and_non_string_keys() -> None:
    with pytest.raises(CanonicalizationError):
        canonical_json({"value": 1.5})
    with pytest.raises(CanonicalizationError):
        canonical_json({1: "one"})


def test_canonical_hash_is_order_independent() -> None:
    first = {"matrix": ["10", "01"], "repeat": {"warp": 2, "weft": 2}}
    second = {"repeat": {"weft": 2, "warp": 2}, "matrix": ["10", "01"]}
    assert sha256_hex(first) == sha256_hex(second)
    assert len(sha256_hex(first)) == 64


def test_canonical_hash_test_vector() -> None:
    assert canonical_json({"b": 2, "a": 1}) == '{"a":1,"b":2}'
    assert (
        sha256_hex({"b": 2, "a": 1})
        == "43258cff783fe7036d8a43033f830adfc60ec037382473548ac742b888292777"
    )
