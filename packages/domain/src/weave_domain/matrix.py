"""Canonical interlacement matrix.

Conventions (D-01):
- rows are weft picks, indexed ``j``;
- columns are warp ends, indexed ``i``;
- cell value ``1`` means warp over weft; ``0`` means weft over warp;
- the origin is the first pick, first end.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass


class MatrixError(ValueError):
    """Raised when a matrix violates the canonical contract."""


@dataclass(frozen=True, slots=True)
class Matrix:
    """Immutable binary interlacement matrix."""

    _rows: tuple[bytes, ...]

    def __post_init__(self) -> None:
        if not self._rows:
            raise MatrixError("matrix must contain at least one pick row")
        width = len(self._rows[0])
        if width == 0:
            raise MatrixError("matrix must contain at least one warp column")
        for row_index, row in enumerate(self._rows):
            if len(row) != width:
                raise MatrixError(
                    f"row {row_index} has width {len(row)}; expected {width}"
                )
            if any(value not in (48, 49) for value in row):
                raise MatrixError(
                    f"row {row_index} must contain only '0' and '1' characters"
                )

    @property
    def rows(self) -> int:
        """Number of weft picks."""
        return len(self._rows)

    @property
    def columns(self) -> int:
        """Number of warp ends."""
        return len(self._rows[0])

    @property
    def encoding(self) -> str:
        return "warp_over=1"

    @classmethod
    def from_rows(cls, rows: Sequence[str]) -> Matrix:
        """Build a matrix from row strings such as ``("10", "01")``."""
        return cls(tuple(row.encode("ascii") for row in rows))

    @classmethod
    def from_cells(cls, cells: Sequence[Sequence[int]]) -> Matrix:
        """Build a matrix from a rectangular sequence of 0/1 integers."""
        rows: list[bytes] = []
        for row_index, row in enumerate(cells):
            values = tuple(row)
            if any(value not in (0, 1) for value in values):
                raise MatrixError(f"row {row_index} contains a value other than 0 or 1")
            rows.append(bytes(49 if value else 48 for value in values))
        return cls(tuple(rows))

    def to_rows(self) -> tuple[str, ...]:
        return tuple(row.decode("ascii") for row in self._rows)

    def to_cells(self) -> tuple[tuple[int, ...], ...]:
        return tuple(tuple(1 if value == 49 else 0 for value in row) for row in self._rows)

    def cell(self, pick: int, end: int) -> int:
        """Return the cell at ``(pick, end)``; indices are zero-based."""
        if not 0 <= pick < self.rows:
            raise IndexError(f"pick index {pick} outside 0..{self.rows - 1}")
        if not 0 <= end < self.columns:
            raise IndexError(f"end index {end} outside 0..{self.columns - 1}")
        return 1 if self._rows[pick][end] == 49 else 0

    def row(self, pick: int) -> tuple[int, ...]:
        if not 0 <= pick < self.rows:
            raise IndexError(f"pick index {pick} outside 0..{self.rows - 1}")
        return tuple(1 if value == 49 else 0 for value in self._rows[pick])

    def column(self, end: int) -> tuple[int, ...]:
        if not 0 <= end < self.columns:
            raise IndexError(f"end index {end} outside 0..{self.columns - 1}")
        return tuple(1 if row[end] == 49 else 0 for row in self._rows)

    def transpose(self) -> Matrix:
        return Matrix(
            tuple(
                bytes(self.cell(pick, end) + 48 for pick in range(self.rows))
                for end in range(self.columns)
            )
        )

    def invert(self) -> Matrix:
        return Matrix(
            tuple(bytes(49 if value == 48 else 48 for value in row) for row in self._rows)
        )

    def tile(self, warp_factor: int, weft_factor: int) -> Matrix:
        """Repeat the matrix across warp columns and weft rows."""
        if warp_factor <= 0 or weft_factor <= 0:
            raise MatrixError("tile factors must be positive integers")
        rows = tuple(
            row * warp_factor for _ in range(weft_factor) for row in self._rows
        )
        return Matrix(rows)

    def column_signature(self, end: int) -> bytes:
        """Return the lift signature for one warp end over all picks."""
        if not 0 <= end < self.columns:
            raise IndexError(f"end index {end} outside 0..{self.columns - 1}")
        return bytes(row[end] for row in self._rows)

    def distinct_column_signatures(self) -> tuple[bytes, ...]:
        """Return distinct column signatures in first-occurrence order."""
        seen: dict[bytes, None] = {}
        for end in range(self.columns):
            seen.setdefault(self.column_signature(end), None)
        return tuple(seen)

    def __str__(self) -> str:
        return "\n".join(self.to_rows())
