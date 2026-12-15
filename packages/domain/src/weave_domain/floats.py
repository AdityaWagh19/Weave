"""Float counting and validation (D-02).

A warp float is a maximal run of consecutive ``1`` values in a column; a weft
float is a maximal run of consecutive ``0`` values in a row. A run of length ``K``
is legal for a configured maximum of ``K``; ``K + 1`` is the first violation.

Linear validation reads the finite matrix top-to-bottom/left-to-right. Cyclic
validation treats the matrix as the repeating unit and allows runs to wrap across
the repeat boundary. ``both`` reports each scope separately (Q-13).
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Sequence

    from weave_domain.matrix import Matrix


class Boundary(StrEnum):
    LINEAR = "linear"
    CYCLIC = "cyclic"
    BOTH = "both"


class Direction(StrEnum):
    WARP = "warp"
    WEFT = "weft"


@dataclass(frozen=True, slots=True)
class FloatRun:
    """A maximal over/under run with its exact coordinates."""

    direction: Direction
    length: int
    start: tuple[int, int]
    end: tuple[int, int]
    wraps: bool = False


@dataclass(frozen=True, slots=True)
class FloatStats:
    warp: int
    weft: int


@dataclass(frozen=True, slots=True)
class FloatViolation:
    boundary: Boundary
    direction: Direction
    limit: int
    run: FloatRun


@dataclass(frozen=True, slots=True)
class FloatReport:
    boundary: Boundary
    max_linear: FloatStats
    max_cyclic: FloatStats
    violations: tuple[FloatViolation, ...]

    @property
    def ok(self) -> bool:
        return not self.violations

    def max_for(self, direction: Direction, boundary: Boundary) -> int:
        """Return the observed maximum for one direction and a single scope."""
        if boundary == Boundary.BOTH:
            raise ValueError("BOTH has two maxima; choose LINEAR or CYCLIC")
        stats = self.max_linear if boundary == Boundary.LINEAR else self.max_cyclic
        return stats.warp if direction == Direction.WARP else stats.weft


def _linear_runs(
    cells: Sequence[tuple[int, int]],
    values: Sequence[int],
    direction: Direction,
    target: int,
) -> tuple[FloatRun, ...]:
    runs: list[FloatRun] = []
    index = 0
    while index < len(values):
        if values[index] != target:
            index += 1
            continue
        start = index
        while index + 1 < len(values) and values[index + 1] == target:
            index += 1
        runs.append(
            FloatRun(
                direction=direction,
                length=index - start + 1,
                start=cells[start],
                end=cells[index],
            )
        )
        index += 1
    return tuple(runs)


def _cyclic_runs(
    cells: Sequence[tuple[int, int]],
    values: Sequence[int],
    direction: Direction,
    target: int,
) -> tuple[FloatRun, ...]:
    count = len(values)
    if count == 0:
        return ()
    if all(value == target for value in values):
        return (
            FloatRun(
                direction=direction,
                length=count,
                start=cells[0],
                end=cells[-1],
                wraps=True,
            ),
        )

    # Start immediately after a non-target cell so no circular run is split.
    break_index = next(index for index, value in enumerate(values) if value != target)
    runs: list[FloatRun] = []
    index = 0
    while index < count:
        position = (break_index + 1 + index) % count
        if values[position] != target:
            index += 1
            continue
        start_index = index
        while index + 1 < count and values[(break_index + 1 + index + 1) % count] == target:
            index += 1
        start_position = (break_index + 1 + start_index) % count
        end_position = (break_index + 1 + index) % count
        runs.append(
            FloatRun(
                direction=direction,
                length=index - start_index + 1,
                start=cells[start_position],
                end=cells[end_position],
                wraps=start_position > end_position,
            )
        )
        index += 1
    return tuple(runs)


def _column_runs(matrix: Matrix, cyclic: bool) -> tuple[FloatRun, ...]:
    runs: list[FloatRun] = []
    for end in range(matrix.columns):
        cells = tuple((pick, end) for pick in range(matrix.rows))
        values = matrix.column(end)
        scan = _cyclic_runs if cyclic else _linear_runs
        runs.extend(scan(cells, values, Direction.WARP, target=1))
    return tuple(runs)


def _row_runs(matrix: Matrix, cyclic: bool) -> tuple[FloatRun, ...]:
    runs: list[FloatRun] = []
    for pick in range(matrix.rows):
        cells = tuple((pick, end) for end in range(matrix.columns))
        values = matrix.row(pick)
        scan = _cyclic_runs if cyclic else _linear_runs
        runs.extend(scan(cells, values, Direction.WEFT, target=0))
    return tuple(runs)


def measure_floats(matrix: Matrix) -> tuple[tuple[FloatRun, ...], tuple[FloatRun, ...]]:
    """Return ``(linear_runs, cyclic_runs)`` for every warp and weft run."""
    linear = _column_runs(matrix, cyclic=False) + _row_runs(matrix, cyclic=False)
    cyclic = _column_runs(matrix, cyclic=True) + _row_runs(matrix, cyclic=True)
    return linear, cyclic


def _max_run(runs: Sequence[FloatRun], direction: Direction) -> int:
    return max((run.length for run in runs if run.direction == direction), default=0)


def check_floats(
    matrix: Matrix,
    *,
    max_warp: int | None = None,
    max_weft: int | None = None,
    boundary: Boundary = Boundary.BOTH,
) -> FloatReport:
    """Measure and validate float runs.

    ``max_warp``/``max_weft`` are inclusive maxima in crossings. A run of exactly
    the limit is legal. ``None`` disables the corresponding limit while still
    reporting measured maxima.
    """
    if max_warp is not None and max_warp < 0:
        raise ValueError("max_warp must be non-negative or None")
    if max_weft is not None and max_weft < 0:
        raise ValueError("max_weft must be non-negative or None")

    linear_runs, cyclic_runs = measure_floats(matrix)
    violations: list[FloatViolation] = []

    scopes: tuple[tuple[Boundary, tuple[FloatRun, ...]], ...] = (
        (Boundary.LINEAR, linear_runs),
        (Boundary.CYCLIC, cyclic_runs),
    )
    if boundary == Boundary.LINEAR:
        scopes = scopes[:1]
    elif boundary == Boundary.CYCLIC:
        scopes = scopes[1:]

    for scope, runs in scopes:
        for run in runs:
            limit = max_warp if run.direction == Direction.WARP else max_weft
            if limit is not None and run.length > limit:
                violations.append(
                    FloatViolation(
                        boundary=scope,
                        direction=run.direction,
                        limit=limit,
                        run=run,
                    )
                )

    return FloatReport(
        boundary=boundary,
        max_linear=FloatStats(
            warp=_max_run(linear_runs, Direction.WARP),
            weft=_max_run(linear_runs, Direction.WEFT),
        ),
        max_cyclic=FloatStats(
            warp=_max_run(cyclic_runs, Direction.WARP),
            weft=_max_run(cyclic_runs, Direction.WEFT),
        ),
        violations=tuple(violations),
    )
