from __future__ import annotations

import pytest
from weave_domain import Matrix, MatrixError


def test_matrix_contract_and_encoding() -> None:
    matrix = Matrix.from_rows(("10", "01"))
    assert matrix.rows == 2
    assert matrix.columns == 2
    assert matrix.encoding == "warp_over=1"
    assert matrix.cell(0, 0) == 1
    assert matrix.cell(0, 1) == 0
    assert matrix.to_rows() == ("10", "01")
    assert matrix.to_cells() == ((1, 0), (0, 1))
    assert str(matrix) == "10\n01"


def test_matrix_rejects_non_binary_and_ragged_rows() -> None:
    with pytest.raises(MatrixError):
        Matrix.from_rows(("10", "0"))
    with pytest.raises(MatrixError):
        Matrix.from_rows(("12", "01"))
    with pytest.raises(MatrixError):
        Matrix.from_rows(())


def test_transpose_and_invert_are_involutions() -> None:
    matrix = Matrix.from_rows(("1100", "0110", "0011"))
    assert matrix.transpose().transpose() == matrix
    assert matrix.invert().invert() == matrix
    assert matrix.transpose().rows == matrix.columns
    assert matrix.transpose().columns == matrix.rows


def test_tile_repeats_across_warp_and_weft() -> None:
    plain = Matrix.from_rows(("10", "01"))
    assert plain.tile(2, 1).to_rows() == ("1010", "0101")
    assert plain.tile(1, 2).to_rows() == ("10", "01", "10", "01")
    tiled = plain.tile(2, 3)
    assert (tiled.rows, tiled.columns) == (6, 4)
    assert tiled.cell(4, 3) == plain.cell(0, 1)
    assert tiled.cell(5, 3) == plain.cell(1, 1)


def test_column_signatures_are_ordered_and_distinct() -> None:
    twill = Matrix.from_rows(("1100", "0110", "0011", "1001"))
    assert twill.column_signature(0) == b"1001"
    assert twill.distinct_column_signatures() == (b"1001", b"1100", b"0110", b"0011")
