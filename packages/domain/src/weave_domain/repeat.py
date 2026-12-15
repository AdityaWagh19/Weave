"""Declared repeat, generated dimensions and fundamental-period analysis (D-03).

``Repeat(warp=e, weft=p)`` describes a tile with ``e`` warp ends and ``p`` weft
picks. The matrix may be a larger generated region that tiles the declared repeat;
the fundamental repeat is the smallest block that reproduces the matrix exactly.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from weave_domain.matrix import Matrix


class RepeatError(ValueError):
    """Raised when a repeat request is structurally invalid."""


@dataclass(frozen=True, slots=True)
class Repeat:
    warp: int
    weft: int

    def __post_init__(self) -> None:
        if self.warp <= 0 or self.weft <= 0:
            raise RepeatError("repeat dimensions must be positive integers")

    def divides(self, other: Repeat) -> bool:
        return other.warp % self.warp == 0 and other.weft % self.weft == 0

    def as_dict(self) -> dict[str, int]:
        return {"warp": self.warp, "weft": self.weft}


@dataclass(frozen=True, slots=True)
class RepeatAnalysis:
    declared: Repeat
    dimensions: Repeat
    fundamental: Repeat
    exact_tiling: bool
    compatible: bool
    diagnostics: tuple[str, ...]

    @property
    def ok(self) -> bool:
        return self.exact_tiling and self.compatible and not self.diagnostics


def _divisors(value: int) -> tuple[int, ...]:
    return tuple(candidate for candidate in range(1, value + 1) if value % candidate == 0)


def fundamental_repeat(matrix: Matrix) -> Repeat:
    """Return the smallest block whose tiling reproduces the whole matrix."""
    for pick_period in _divisors(matrix.rows):
        for end_period in _divisors(matrix.columns):
            if all(
                matrix.cell(pick, end)
                == matrix.cell(pick % pick_period, end % end_period)
                for pick in range(matrix.rows)
                for end in range(matrix.columns)
            ):
                return Repeat(warp=end_period, weft=pick_period)
    raise AssertionError("the full matrix is always a valid fundamental repeat")


def _exact_tiling(matrix: Matrix, declared: Repeat) -> bool:
    if matrix.columns % declared.warp != 0 or matrix.rows % declared.weft != 0:
        return False
    return all(
        matrix.cell(pick, end)
        == matrix.cell(pick % declared.weft, end % declared.warp)
        for pick in range(matrix.rows)
        for end in range(matrix.columns)
    )


def analyze_repeat(matrix: Matrix, declared: Repeat | None = None) -> RepeatAnalysis:
    """Analyze a matrix against a declared repeat.

    If ``declared`` is omitted, the full matrix is treated as the declared tile.
    The matrix must be an exact whole-number tiling of the declared repeat, and
    the detected fundamental period must divide the declared repeat.
    """
    dimensions = Repeat(warp=matrix.columns, weft=matrix.rows)
    effective = declared or dimensions
    diagnostics: list[str] = []

    if matrix.columns % effective.warp != 0 or matrix.rows % effective.weft != 0:
        diagnostics.append(
            "generated dimensions must be whole multiples of the declared repeat "
            f"({matrix.columns}x{matrix.rows} vs {effective.warp}x{effective.weft})"
        )

    exact_tiling = _exact_tiling(matrix, effective)
    if not exact_tiling and not diagnostics:
        diagnostics.append("matrix does not exactly tile the declared repeat")

    fundamental = fundamental_repeat(matrix)
    compatible = fundamental.divides(effective)
    if not compatible:
        diagnostics.append(
            "fundamental repeat "
            f"{fundamental.warp}x{fundamental.weft} does not divide declared repeat "
            f"{effective.warp}x{effective.weft}"
        )

    return RepeatAnalysis(
        declared=effective,
        dimensions=dimensions,
        fundamental=fundamental,
        exact_tiling=exact_tiling,
        compatible=compatible,
        diagnostics=tuple(diagnostics),
    )
