from __future__ import annotations

import pytest
from weave_domain import Matrix, Repeat, RepeatError, analyze_repeat, fundamental_repeat


def test_plain_fundamental_is_2x2() -> None:
    matrix = Matrix.from_rows(("10", "01")).tile(2, 2)
    assert fundamental_repeat(matrix) == Repeat(warp=2, weft=2)


def test_twill_generated_region_reports_4x4_fundamental() -> None:
    twill = Matrix.from_rows(("1100", "0110", "0011", "1001"))
    generated = twill.tile(2, 2)
    analysis = analyze_repeat(generated, Repeat(warp=4, weft=4))
    assert analysis.ok
    assert analysis.dimensions == Repeat(warp=8, weft=8)
    assert analysis.fundamental == Repeat(warp=4, weft=4)
    assert analysis.exact_tiling
    assert analysis.compatible


def test_declared_8x8_region_is_compatible_with_4x4_fundamental() -> None:
    twill = Matrix.from_rows(("1100", "0110", "0011", "1001"))
    generated = twill.tile(2, 2)
    analysis = analyze_repeat(generated, Repeat(warp=8, weft=8))
    assert analysis.ok
    assert analysis.fundamental == Repeat(warp=4, weft=4)


def test_non_multiple_declared_repeat_is_rejected() -> None:
    twill = Matrix.from_rows(("1100", "0110", "0011", "1001"))
    analysis = analyze_repeat(twill, Repeat(warp=3, weft=3))
    assert not analysis.ok
    assert not analysis.exact_tiling
    assert any("whole multiples" in diagnostic for diagnostic in analysis.diagnostics)


def test_repeat_must_be_positive() -> None:
    with pytest.raises(RepeatError):
        Repeat(warp=0, weft=4)


def test_identity_analysis_without_declared_repeat() -> None:
    matrix = Matrix.from_rows(("1100", "0110", "0011", "1001"))
    analysis = analyze_repeat(matrix)
    assert analysis.declared == Repeat(warp=4, weft=4)
    assert analysis.fundamental == Repeat(warp=4, weft=4)
    assert analysis.ok
