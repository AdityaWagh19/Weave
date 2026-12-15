from __future__ import annotations

from weave_domain import (
    Boundary,
    Direction,
    Matrix,
    check_floats,
    measure_floats,
)


def test_plain_weave_has_unit_floats() -> None:
    report = check_floats(Matrix.from_rows(("10", "01")), max_warp=1, max_weft=1)
    assert report.ok
    assert report.max_linear.warp == 1
    assert report.max_linear.weft == 1
    assert report.max_cyclic.warp == 1
    assert report.max_cyclic.weft == 1


def test_2_2_twill_has_two_crossing_floats() -> None:
    report = check_floats(
        Matrix.from_rows(("1100", "0110", "0011", "1001")),
        max_warp=2,
        max_weft=2,
    )
    assert report.ok
    assert report.max_linear.warp == 2
    assert report.max_linear.weft == 2
    assert report.max_cyclic.warp == 2
    assert report.max_cyclic.weft == 2


def test_2_1_twill_cyclic_warp_float_differs_from_linear() -> None:
    report = check_floats(Matrix.from_rows(("101", "010", "101")), max_warp=2)
    assert report.ok
    assert report.max_linear.warp == 1
    assert report.max_cyclic.warp == 2
    assert report.max_for(Direction.WARP, Boundary.LINEAR) == 1
    assert report.max_for(Direction.WARP, Boundary.CYCLIC) == 2


def test_boundary_k_and_k_plus_one() -> None:
    matrix = Matrix.from_rows(("1", "1", "0", "1"))
    linear, cyclic = measure_floats(matrix)
    assert max(run.length for run in linear if run.direction == Direction.WARP) == 2
    assert max(run.length for run in cyclic if run.direction == Direction.WARP) == 3

    report = check_floats(matrix, max_warp=2, boundary=Boundary.BOTH)
    assert not report.ok
    assert len(report.violations) == 1
    violation = report.violations[0]
    assert violation.boundary == Boundary.CYCLIC
    assert violation.direction == Direction.WARP
    assert violation.run.length == 3
    assert violation.run.wraps
    assert violation.run.start == (3, 0)
    assert violation.run.end == (1, 0)


def test_all_ones_column_wraps_in_cyclic_scope() -> None:
    report = check_floats(Matrix.from_rows(("1", "1", "1")), max_warp=2)
    assert not report.ok
    assert [violation.boundary for violation in report.violations] == [
        Boundary.LINEAR,
        Boundary.CYCLIC,
    ]
    assert all(violation.run.length == 3 for violation in report.violations)


def test_weft_limit_counts_zero_runs() -> None:
    report = check_floats(Matrix.from_rows(("101", "111")), max_weft=1)
    assert report.ok
    assert report.max_linear.weft == 1

    # The first row has two consecutive zeros, so it violates max_weft=1.
    report = check_floats(Matrix.from_rows(("100", "111")), max_weft=1)
    assert not report.ok
    assert report.max_linear.weft == 2


def test_weft_violation_reports_direction_and_limit() -> None:
    report = check_floats(Matrix.from_rows(("100", "100")), max_weft=1)
    assert not report.ok
    assert {violation.direction for violation in report.violations} == {Direction.WEFT}
    assert {violation.limit for violation in report.violations} == {1}


def test_invalid_limits_are_rejected() -> None:
    matrix = Matrix.from_rows(("10", "01"))
    try:
        check_floats(matrix, max_warp=-1)
    except ValueError:
        pass
    else:
        raise AssertionError("negative max_warp should raise ValueError")
