"""Matrix validation rules VAL-MAT-001..003 (P3 T3.2)."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from types import MappingProxyType

from weave_domain.diagnostics import Severity

from weave_validation.rules._util import bounded_coordinates
from weave_validation.types import (
    ENCODING,
    Coordinate,
    Finding,
    Frozen,
    RuleCategory,
    RuleScope,
    ValidationContext,
)


def _empty_parameters() -> Mapping[str, Frozen]:
    return MappingProxyType({})


@dataclass(frozen=True, slots=True)
class MatrixDimensionsRule:
    rule_id: str = "VAL-MAT-001"
    category: RuleCategory = RuleCategory.MATRIX
    scope: RuleScope = RuleScope.PATTERN
    severity: Severity = Severity.ERROR
    parameters: Mapping[str, Frozen] = field(default_factory=_empty_parameters)

    def evaluate(self, context: ValidationContext) -> tuple[Finding, ...]:
        findings: list[Finding] = []
        matrix = context.matrix
        rows = matrix.rows
        columns = matrix.columns
        expected_rows = context.constraints.max_dimension_weft
        expected_columns = context.constraints.max_dimension_warp

        if rows <= 0 or columns <= 0:
            findings.append(
                Finding(
                    rule_id=self.rule_id,
                    category=self.category,
                    severity=self.severity,
                    message="Matrix dimensions must be positive.",
                    expected=("rows > 0 and columns > 0",),
                    actual=f"{columns}x{rows}",
                    evidence={"rows": rows, "columns": columns},
                )
            )
        else:
            try:
                row_strings = matrix.to_rows()
            except (AttributeError, TypeError, ValueError) as error:
                findings.append(
                    Finding(
                        rule_id=self.rule_id,
                        category=self.category,
                        severity=self.severity,
                        message="Matrix cannot be read as canonical row strings.",
                        expected=("rectangular 0/1 row strings",),
                        actual=type(error).__name__,
                        evidence={"exception": type(error).__name__},
                    )
                )
            else:
                shape_ok = len(row_strings) == rows and all(
                    len(row) == columns for row in row_strings
                )
                if not shape_ok:
                    findings.append(
                        Finding(
                            rule_id=self.rule_id,
                            category=self.category,
                            severity=self.severity,
                            message="Matrix shape does not match its declared dimensions.",
                            expected=(f"{rows} rows of width {columns}",),
                            actual=f"{len(row_strings)} row strings",
                            evidence={
                                "rows": rows,
                                "columns": columns,
                                "row_string_count": len(row_strings),
                            },
                        )
                    )

        if rows > expected_rows or columns > expected_columns:
            findings.append(
                Finding(
                    rule_id=self.rule_id,
                    category=self.category,
                    severity=self.severity,
                    message=(
                        f"Matrix dimensions {columns}x{rows} exceed the configured "
                        f"bounds {expected_columns}x{expected_rows}."
                    ),
                    expected=(f"<= {expected_columns}x{expected_rows}",),
                    actual=f"{columns}x{rows}",
                    evidence={
                        "max_dimension_warp": expected_columns,
                        "max_dimension_weft": expected_rows,
                    },
                )
            )
        return tuple(findings)


@dataclass(frozen=True, slots=True)
class MatrixValuesRule:
    rule_id: str = "VAL-MAT-002"
    category: RuleCategory = RuleCategory.MATRIX
    scope: RuleScope = RuleScope.PATTERN
    severity: Severity = Severity.ERROR
    parameters: Mapping[str, Frozen] = field(default_factory=_empty_parameters)

    def evaluate(self, context: ValidationContext) -> tuple[Finding, ...]:
        invalid: list[Coordinate] = []
        seen: set[tuple[int, int]] = set()

        def record(pick: int, end: int) -> None:
            key = (pick, end)
            if key not in seen:
                seen.add(key)
                invalid.append(Coordinate(pick=pick, end=end))

        cells: tuple[tuple[int, ...], ...] | None = None
        cells_ok = False
        try:
            cells = context.matrix.to_cells()
        except (AttributeError, TypeError, ValueError):
            cells = None
        else:
            cells_ok = True
            if cells is not None:
                for pick, cell_row in enumerate(cells):
                    for end, value in enumerate(cell_row):
                        if isinstance(value, bool) or value not in (0, 1):
                            record(pick, end)

        rows_ok = False
        raw_rows: tuple[str, ...] | None = None
        try:
            raw_rows = context.matrix.to_rows()
        except (AttributeError, TypeError, ValueError):
            raw_rows = None
        else:
            rows_ok = True
            if raw_rows is not None:
                for pick, raw_row in enumerate(raw_rows):
                    if not isinstance(raw_row, str):
                        continue
                    for end, character in enumerate(raw_row):
                        if character not in ("0", "1"):
                            record(pick, end)

        if not cells_ok and not rows_ok:
            return (
                Finding(
                    rule_id=self.rule_id,
                    category=self.category,
                    severity=self.severity,
                    message="Matrix values cannot be read as binary cells.",
                    expected=("every cell is exactly 0 or 1",),
                    actual="unreadable matrix",
                    evidence={"exception": "AttributeError"},
                ),
            )
        if not invalid:
            return ()
        sample, omitted = bounded_coordinates(invalid, context.options.max_coordinates)
        first = sample[0]
        return (
            Finding(
                rule_id=self.rule_id,
                category=self.category,
                severity=self.severity,
                message=(
                    f"Matrix contains {len(invalid)} value(s) other than 0 or 1; "
                    "null/NaN/inf and other encodings are rejected."
                ),
                expected=("0 or 1",),
                actual=f"{len(invalid)} invalid cell(s)",
                coordinates=sample,
                evidence={
                    "invalid_count": len(invalid),
                    "first_invalid": first.to_document(),
                    "omitted_coordinates": omitted,
                },
                total_occurrences=len(invalid),
            ),
        )


@dataclass(frozen=True, slots=True)
class MatrixEncodingRule:
    rule_id: str = "VAL-MAT-003"
    category: RuleCategory = RuleCategory.MATRIX
    scope: RuleScope = RuleScope.PATTERN
    severity: Severity = Severity.ERROR
    parameters: Mapping[str, Frozen] = field(default_factory=_empty_parameters)

    def evaluate(self, context: ValidationContext) -> tuple[Finding, ...]:
        findings: list[Finding] = []
        if context.encoding != ENCODING:
            findings.append(
                Finding(
                    rule_id=self.rule_id,
                    category=self.category,
                    severity=self.severity,
                    message="Unsupported matrix encoding/orientation metadata.",
                    expected=(ENCODING,),
                    actual=context.encoding,
                    evidence={"encoding": context.encoding},
                )
            )
        matrix_encoding = getattr(context.matrix, "encoding", None)
        if matrix_encoding is not None and matrix_encoding != ENCODING:
            findings.append(
                Finding(
                    rule_id=self.rule_id,
                    category=self.category,
                    severity=self.severity,
                    message="Matrix encoding does not match the canonical orientation.",
                    expected=(ENCODING,),
                    actual=str(matrix_encoding),
                    evidence={"matrix_encoding": str(matrix_encoding)},
                )
            )
        return tuple(findings)
