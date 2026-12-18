from __future__ import annotations

from collections.abc import Callable
from typing import Any

import pytest
from weave_domain import Matrix, Repeat
from weave_domain.diagnostics import Severity, ValidationStatus
from weave_validation import (
    ENCODING,
    MatrixDimensionsRule,
    MatrixEncodingRule,
    MatrixValuesRule,
    RuleRegistry,
    ValidationConstraints,
    ValidationContext,
    validate_context,
)

ONLY_MAT_001 = RuleRegistry([MatrixDimensionsRule()])
ONLY_MAT_002 = RuleRegistry([MatrixValuesRule()])
ONLY_MAT_003 = RuleRegistry([MatrixEncodingRule()])


class _StubMatrix:
    """Matrix-like test double for malformed values that Matrix rejects."""

    def __init__(
        self,
        *,
        rows: int = 1,
        columns: int = 3,
        rows_data: tuple[Any, ...] = ("100",),
        cells_data: Any = ((1, 0, 0),),
        encoding: str = ENCODING,
        rows_error: Exception | None = None,
        cells_error: Exception | None = None,
    ) -> None:
        self._rows = rows
        self._columns = columns
        self._rows_data = rows_data
        self._cells_data = cells_data
        self._encoding = encoding
        self._rows_error = rows_error
        self._cells_error = cells_error

    @property
    def rows(self) -> int:
        return self._rows

    @property
    def columns(self) -> int:
        return self._columns

    @property
    def encoding(self) -> str:
        return self._encoding

    def to_rows(self) -> tuple[Any, ...]:
        if self._rows_error is not None:
            raise self._rows_error
        return self._rows_data

    def to_cells(self) -> Any:
        if self._cells_error is not None:
            raise self._cells_error
        return self._cells_data


def _stub_context(matrix: _StubMatrix) -> ValidationContext:
    return ValidationContext.from_raw(
        matrix,  # type: ignore[arg-type]
        Repeat(warp=3, weft=1),
        fundamental_repeat_value=Repeat(warp=3, weft=1),
        artifact_hash="0" * 64,
    )


def test_valid_matrix_has_no_matrix_findings(
    raw_context: Callable[..., ValidationContext],
) -> None:
    report = validate_context(raw_context())
    assert report.status == ValidationStatus.VALID
    assert report.findings == ()
    assert report.rules_evaluated == (
        "VAL-CON-001",
        "VAL-FLT-001",
        "VAL-FLT-002",
        "VAL-FLT-003",
        "VAL-MAT-001",
        "VAL-MAT-002",
        "VAL-MAT-003",
        "VAL-REP-001",
        "VAL-REP-002",
        "VAL-REP-003",
        "VAL-SYM-001",
        "VAL-SYM-002",
        "VAL-SYM-003",
        "VAL-SYM-004",
    )


def test_mat_001_rejects_dimensions_over_bounds(
    raw_context: Callable[..., ValidationContext],
) -> None:
    context = raw_context(
        constraints=ValidationConstraints(max_dimension_warp=1, max_dimension_weft=2)
    )
    report = validate_context(context, registry=ONLY_MAT_001)
    assert report.status == ValidationStatus.INVALID
    (finding,) = report.findings
    assert finding.rule_id == "VAL-MAT-001"
    assert finding.severity == Severity.ERROR
    assert finding.expected == ("<= 1x2",)
    assert finding.actual == "2x2"
    assert finding.evidence["max_dimension_warp"] == 1
    assert finding.evidence["max_dimension_weft"] == 2


def test_mat_001_accepts_exact_dimension_bounds(
    raw_context: Callable[..., ValidationContext],
) -> None:
    context = raw_context(
        constraints=ValidationConstraints(max_dimension_warp=2, max_dimension_weft=2)
    )
    report = validate_context(context, registry=ONLY_MAT_001)
    assert report.status == ValidationStatus.VALID
    assert report.findings == ()


def test_mat_001_detects_shape_mismatch_with_matrix_double() -> None:
    matrix = _StubMatrix(rows=2, columns=2, rows_data=("10", "0"))
    report = validate_context(_stub_context(matrix), registry=ONLY_MAT_001)
    assert report.status == ValidationStatus.INVALID
    (finding,) = report.findings
    assert finding.rule_id == "VAL-MAT-001"
    assert finding.actual == "2 row strings"
    assert finding.evidence["row_string_count"] == 2


@pytest.mark.parametrize("rows", [0, -1])
def test_mat_001_rejects_non_positive_dimensions(rows: int) -> None:
    matrix = _StubMatrix(
        rows=rows,
        columns=2,
        rows_data=(),
        cells_data=(),
    )
    report = validate_context(_stub_context(matrix), registry=ONLY_MAT_001)
    assert report.status == ValidationStatus.INVALID
    (finding,) = report.findings
    assert "dimensions must be positive" in finding.message.lower()
    assert finding.evidence == {"rows": rows, "columns": 2}


def test_mat_001_reports_unreadable_rows() -> None:
    matrix = _StubMatrix(
        rows=1,
        columns=2,
        rows_error=ValueError("broken"),
        cells_data=((1, 0),),
    )
    report = validate_context(_stub_context(matrix), registry=ONLY_MAT_001)
    assert report.status == ValidationStatus.INVALID
    (finding,) = report.findings
    assert finding.actual == "ValueError"
    assert finding.evidence == {"exception": "ValueError"}


@pytest.mark.parametrize(
    "value",
    [float("nan"), float("inf"), float("-inf"), None, True, False, 2, -1, "1"],
)
def test_mat_002_rejects_non_binary_cell_values(value: object) -> None:
    matrix = _StubMatrix(
        rows_data=("100",),
        cells_data=((1, value, 0),),
    )
    report = validate_context(_stub_context(matrix), registry=ONLY_MAT_002)
    assert report.status == ValidationStatus.INVALID
    (finding,) = report.findings
    assert finding.rule_id == "VAL-MAT-002"
    assert finding.coordinates[0].to_document() == {"pick": 0, "end": 1}
    assert finding.evidence["invalid_count"] == 1
    assert finding.total_occurrences == 1


def test_mat_002_rejects_invalid_raw_row_characters() -> None:
    matrix = _StubMatrix(
        rows_data=("1x0",),
        cells_data=((1, 0, 0),),
    )
    report = validate_context(_stub_context(matrix), registry=ONLY_MAT_002)
    assert report.status == ValidationStatus.INVALID
    (finding,) = report.findings
    assert finding.message.startswith("Matrix contains 1 value(s)")
    assert finding.coordinates[0].to_document() == {"pick": 0, "end": 1}


def test_mat_002_detects_corrupted_matrix_bytes() -> None:
    corrupted = object.__new__(Matrix)
    object.__setattr__(corrupted, "_rows", (b"12",))
    context = ValidationContext.from_raw(
        corrupted,
        Repeat(warp=2, weft=1),
        fundamental_repeat_value=Repeat(warp=2, weft=1),
        artifact_hash="0" * 64,
    )
    report = validate_context(context, registry=ONLY_MAT_002)
    assert report.status == ValidationStatus.INVALID
    (finding,) = report.findings
    assert finding.coordinates[0].to_document() == {"pick": 0, "end": 1}
    assert finding.total_occurrences == 1


def test_mat_002_reports_unreadable_values() -> None:
    matrix = _StubMatrix(
        rows_error=ValueError("rows broken"),
        cells_error=ValueError("cells broken"),
    )
    report = validate_context(_stub_context(matrix), registry=ONLY_MAT_002)
    assert report.status == ValidationStatus.INVALID
    (finding,) = report.findings
    assert finding.actual == "unreadable matrix"
    assert finding.evidence == {"exception": "AttributeError"}


def test_mat_002_bounds_invalid_coordinates() -> None:
    rows = 10
    columns = 10
    nan = float("nan")
    matrix = _StubMatrix(
        rows=rows,
        columns=columns,
        rows_data=("0" * columns,) * rows,
        cells_data=((nan,) * columns,) * rows,
    )
    from weave_validation import ValidationOptions

    context = ValidationContext.from_raw(
        matrix,  # type: ignore[arg-type]
        Repeat(warp=columns, weft=rows),
        fundamental_repeat_value=Repeat(warp=1, weft=1),
        artifact_hash="0" * 64,
        options=ValidationOptions(max_coordinates=8),
    )
    report = validate_context(context, registry=ONLY_MAT_002)
    assert report.status == ValidationStatus.INVALID
    (finding,) = report.findings
    assert len(finding.coordinates) == 8
    assert finding.total_occurrences == 100
    assert finding.evidence["invalid_count"] == 100
    assert finding.evidence["omitted_coordinates"] == 92


def test_mat_003_rejects_unsupported_context_encoding(
    raw_context: Callable[..., ValidationContext],
) -> None:
    context = raw_context(encoding="weft_over=1")
    report = validate_context(context, registry=ONLY_MAT_003)
    assert report.status == ValidationStatus.INVALID
    (finding,) = report.findings
    assert finding.rule_id == "VAL-MAT-003"
    assert finding.expected == (ENCODING,)
    assert finding.actual == "weft_over=1"
    assert finding.evidence == {"encoding": "weft_over=1"}


def test_mat_003_rejects_unsupported_matrix_encoding() -> None:
    matrix = _StubMatrix(encoding="other_encoding")
    report = validate_context(_stub_context(matrix), registry=ONLY_MAT_003)
    assert report.status == ValidationStatus.INVALID
    (finding,) = report.findings
    assert finding.actual == "other_encoding"
    assert finding.evidence == {"matrix_encoding": "other_encoding"}


def test_mat_003_reports_both_encoding_mismatches() -> None:
    matrix = _StubMatrix(encoding="other_encoding")
    context = _stub_context(matrix)
    from dataclasses import replace

    context = replace(context, encoding="also_wrong")
    report = validate_context(context, registry=ONLY_MAT_003)
    assert report.status == ValidationStatus.INVALID
    assert len(report.findings) == 2
    assert {finding.actual for finding in report.findings} == {
        "other_encoding",
        "also_wrong",
    }
