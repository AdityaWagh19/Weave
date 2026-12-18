from __future__ import annotations

import time

import pytest
from weave_compiler import compile_source
from weave_domain import Repeat
from weave_patterns import generate_pattern, resolve_generator

PERFORMANCE_CASES = [
    ("plain", "plain", {}, 64, 64),
    ("basket", "2/2", {}, 64, 64),
    ("twill", "2/2", {}, 64, 64),
    ("satin", "8-end", {"move": 3, "face": "warp"}, 8, 8),
    ("diamond", "2/2", {"base": "twill"}, 64, 64),
    ("herringbone", "2/2", {"base": "twill"}, 64, 64),
]


@pytest.mark.parametrize(
    ("family", "variant", "params", "repeat_warp", "repeat_weft"),
    PERFORMANCE_CASES,
    ids=[f"{item[0]}-{item[1]}" for item in PERFORMANCE_CASES],
)
def test_64x64_generation_meets_one_second_target(
    family: str,
    variant: str,
    params: dict[str, object],
    repeat_warp: int,
    repeat_weft: int,
) -> None:
    generator = resolve_generator(family, variant, params)
    repeat = Repeat(warp=repeat_warp, weft=repeat_weft)
    dimensions = Repeat(warp=64, weft=64)
    warmup = generator.generate(params, repeat, dimensions)
    assert warmup.matrix.rows == 64
    assert warmup.matrix.columns == 64

    timings: list[float] = []
    artifact = warmup
    for _ in range(3):
        started = time.perf_counter()
        artifact = generator.generate(params, repeat, dimensions)
        timings.append(time.perf_counter() - started)
    assert artifact.matrix.rows == 64
    assert artifact.matrix.columns == 64
    assert artifact.verify() is True
    assert min(timings) < 1.0


def test_generate_pattern_end_to_end_meets_one_second_target() -> None:
    source = '''weave "perf-64" version "1.0" {
  yarn warp { material: cotton colours: [blue, white] density: 24 ends_per_cm }
  yarn weft { material: cotton colours: [white] density: 20 picks_per_cm }
  structure twill {
    variant: "2/2"
    repeat: 4x4
    dimensions: 64x64
    warp_over: 2
    weft_over: 2
    step: 1
  }
  transform {
    rotate: 90
    mirror: vertical
  }
}'''
    compiled = compile_source(source)
    assert compiled.ok and compiled.ir is not None

    warmup = generate_pattern(compiled.ir)
    assert warmup.matrix.rows == 64
    assert warmup.matrix.columns == 64

    timings: list[float] = []
    artifact = warmup
    for _ in range(3):
        started = time.perf_counter()
        artifact = generate_pattern(compiled.ir)
        timings.append(time.perf_counter() - started)
    assert artifact.rows == 64
    assert artifact.columns == 64
    assert artifact.verify() is True
    assert min(timings) < 1.0
