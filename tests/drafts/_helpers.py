from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from weave_domain import Matrix, Repeat
from weave_domain.registry import LoomProfile
from weave_patterns import (
    GeneratorInfo,
    PatternArtifact,
    create_artifact,
    resolve_generator,
)


def make_pattern(
    family: str,
    variant: str | None = None,
    params: Mapping[str, object] | None = None,
    *,
    repeat_warp: int,
    repeat_weft: int,
    warp: int | None = None,
    weft: int | None = None,
) -> PatternArtifact:
    values = dict(params or {})
    generator = resolve_generator(family, variant, values)
    declared = Repeat(warp=repeat_warp, weft=repeat_weft)
    dimensions = Repeat(
        warp=warp if warp is not None else repeat_warp,
        weft=weft if weft is not None else repeat_weft,
    )
    return generator.generate(values, declared, dimensions)


def synthetic_pattern(
    rows: tuple[str, ...],
    *,
    repeat_warp: int | None = None,
    repeat_weft: int | None = None,
    family: str = "manual",
    variant: str | None = None,
) -> PatternArtifact:
    matrix = Matrix.from_rows(rows)
    declared = Repeat(
        warp=repeat_warp if repeat_warp is not None else matrix.columns,
        weft=repeat_weft if repeat_weft is not None else matrix.rows,
    )
    return create_artifact(
        matrix=matrix,
        declared_repeat=declared,
        generator=GeneratorInfo(family, variant),
        parameters={},
    )


def make_profile(profile_id: str = "test-profile", **overrides: Any) -> LoomProfile:
    values: dict[str, Any] = {
        "profile_id": profile_id,
        "profile_version": "1.0",
    }
    values.update(overrides)
    return LoomProfile(**values)


def plain_pattern() -> PatternArtifact:
    return make_pattern("plain", "plain", {}, repeat_warp=2, repeat_weft=2)


def twill_pattern(warp: int | None = None, weft: int | None = None) -> PatternArtifact:
    return make_pattern(
        "twill",
        "2/2",
        {},
        repeat_warp=4,
        repeat_weft=4,
        warp=warp,
        weft=weft,
    )


def basket_pattern() -> PatternArtifact:
    return make_pattern("basket", "2/2", {}, repeat_warp=4, repeat_weft=4)


def satin5_pattern() -> PatternArtifact:
    return make_pattern(
        "satin",
        "5-end",
        {"move": 2, "face": "warp"},
        repeat_warp=5,
        repeat_weft=5,
    )


def satin8_pattern() -> PatternArtifact:
    return make_pattern(
        "satin",
        "8-end",
        {"move": 3, "face": "warp"},
        repeat_warp=8,
        repeat_weft=8,
    )


def diamond_pattern() -> PatternArtifact:
    return make_pattern(
        "diamond",
        "2/2",
        {"base": "twill"},
        repeat_warp=8,
        repeat_weft=8,
    )


def herringbone_pattern() -> PatternArtifact:
    return make_pattern(
        "herringbone",
        "2/2",
        {"base": "twill"},
        repeat_warp=8,
        repeat_weft=4,
    )
