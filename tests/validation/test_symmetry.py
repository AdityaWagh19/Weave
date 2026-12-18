from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence

import pytest
from weave_domain import Matrix, Repeat
from weave_domain.diagnostics import Severity, ValidationStatus
from weave_validation import (
    CombinedSymmetryRule,
    HorizontalSymmetryRule,
    PointSymmetryRule,
    RuleRegistry,
    SymmetryMode,
    ValidationConstraints,
    ValidationContext,
    ValidationOptions,
    VerticalSymmetryRule,
    validate_context,
)

SYMMETRY_RULES = RuleRegistry(
    [
        HorizontalSymmetryRule(),
        VerticalSymmetryRule(),
        PointSymmetryRule(),
        CombinedSymmetryRule(),
    ]
)

MODE_RULE = {
    SymmetryMode.HORIZONTAL: "VAL-SYM-001",
    SymmetryMode.VERTICAL: "VAL-SYM-002",
    SymmetryMode.POINT: "VAL-SYM-003",
    SymmetryMode.BOTH: "VAL-SYM-004",
}


def _context(
    rows: Sequence[str] | Matrix,
    *,
    symmetry: SymmetryMode,
    max_coordinates: int = 64,
) -> ValidationContext:
    matrix = rows if isinstance(rows, Matrix) else Matrix.from_rows(rows)
    return ValidationContext.from_raw(
        matrix,
        Repeat(warp=matrix.columns, weft=matrix.rows),
        constraints=ValidationConstraints(symmetry=symmetry),
        options=ValidationOptions(
            boundary="linear",  # type: ignore[arg-type]
            max_coordinates=max_coordinates,
        ),
    )


@pytest.mark.parametrize(
    ("mode", "rows"),
    [
        (SymmetryMode.HORIZONTAL, ("10", "10")),
        (SymmetryMode.HORIZONTAL, ("10", "11", "10")),
        (SymmetryMode.VERTICAL, ("11", "00")),
        (SymmetryMode.VERTICAL, ("101", "010")),
        (SymmetryMode.POINT, ("10", "01")),
        (SymmetryMode.POINT, ("001", "010", "100")),
        (SymmetryMode.POINT, ("001", "000", "100")),
        (SymmetryMode.BOTH, ("11", "11")),
        (SymmetryMode.BOTH, ("101", "000", "101")),
    ],
)
def test_symmetry_mode_passes_on_matching_matrix(
    mode: SymmetryMode, rows: tuple[str, ...]
) -> None:
    report = validate_context(_context(rows, symmetry=mode), registry=SYMMETRY_RULES)
    assert report.status == ValidationStatus.VALID
    assert report.findings == ()
    assert report.rules_evaluated == (
        "VAL-SYM-001",
        "VAL-SYM-002",
        "VAL-SYM-003",
        "VAL-SYM-004",
    )


@pytest.mark.parametrize(
    ("mode", "rule_id", "transform", "operation"),
    [
        (
            SymmetryMode.HORIZONTAL,
            "VAL-SYM-001",
            "M[j,i] == M[P-1-j,i]",
            "mirror_warp (reverse rows)",
        ),
        (
            SymmetryMode.VERTICAL,
            "VAL-SYM-002",
            "M[j,i] == M[j,E-1-i]",
            "mirror_weft (reverse columns)",
        ),
        (
            SymmetryMode.POINT,
            "VAL-SYM-003",
            "M[j,i] == M[P-1-j,E-1-i]",
            "rotate_180 (reverse rows and columns)",
        ),
        (
            SymmetryMode.BOTH,
            "VAL-SYM-004",
            "M[j,i] == M[P-1-j,i] and M[j,i] == M[j,E-1-i]",
            "mirror_warp and mirror_weft combined",
        ),
    ],
)
def test_symmetry_records_exact_transform_and_first_mismatch(
    mode: SymmetryMode,
    rule_id: str,
    transform: str,
    operation: str,
) -> None:
    rows = ("10", "10") if mode == SymmetryMode.POINT else ("10", "01")
    report = validate_context(
        _context(rows, symmetry=mode),
        registry=SYMMETRY_RULES,
    )
    assert report.status == ValidationStatus.INVALID
    (finding,) = report.findings
    assert finding.rule_id == rule_id
    assert finding.severity == Severity.ERROR
    assert finding.expected == (transform,)
    assert finding.evidence["mode"] == mode.value
    assert finding.evidence["transform"] == transform
    assert finding.evidence["operation"] == operation
    assert finding.evidence["mismatch_count"] == finding.total_occurrences
    first = finding.evidence["first_mismatch"]
    assert isinstance(first, Mapping)
    assert set(first) == {"coordinate", "counterpart"}
    assert finding.suggested_action is not None


def test_horizontal_symmetry_reverses_rows() -> None:
    # Rows 0 and 1 differ, so reversing row order changes the matrix.
    report = validate_context(
        _context(("10", "11"), symmetry=SymmetryMode.HORIZONTAL),
        registry=SYMMETRY_RULES,
    )
    (finding,) = report.findings
    assert finding.rule_id == "VAL-SYM-001"
    assert finding.coordinates[0].to_document() == {"pick": 0, "end": 1}
    assert finding.evidence["first_mismatch"] == {
        "coordinate": {"pick": 0, "end": 1},
        "counterpart": {"pick": 1, "end": 1},
    }


def test_vertical_symmetry_reverses_columns() -> None:
    report = validate_context(
        _context(("10", "11"), symmetry=SymmetryMode.VERTICAL),
        registry=SYMMETRY_RULES,
    )
    (finding,) = report.findings
    assert finding.rule_id == "VAL-SYM-002"
    assert finding.coordinates[0].to_document() == {"pick": 0, "end": 0}
    assert finding.evidence["first_mismatch"] == {
        "coordinate": {"pick": 0, "end": 0},
        "counterpart": {"pick": 0, "end": 1},
    }


def test_point_symmetry_reverses_both_axes() -> None:
    report = validate_context(
        _context(("10", "10"), symmetry=SymmetryMode.POINT),
        registry=SYMMETRY_RULES,
    )
    (finding,) = report.findings
    assert finding.rule_id == "VAL-SYM-003"
    assert [coordinate.to_document() for coordinate in finding.coordinates] == [
        {"pick": 0, "end": 0},
        {"pick": 0, "end": 1},
    ]
    assert finding.total_occurrences == 2


def test_both_mode_deduplicates_coordinates_across_axes() -> None:
    report = validate_context(
        _context(("10", "01"), symmetry=SymmetryMode.BOTH),
        registry=SYMMETRY_RULES,
    )
    (finding,) = report.findings
    assert finding.rule_id == "VAL-SYM-004"
    assert [coordinate.to_document() for coordinate in finding.coordinates] == [
        {"pick": 0, "end": 0},
        {"pick": 0, "end": 1},
        {"pick": 1, "end": 0},
    ]
    assert finding.total_occurrences == 3
    assert finding.evidence["mismatch_count"] == 3
    assert finding.evidence["first_mismatch"] == {
        "coordinate": {"pick": 0, "end": 0},
        "counterpart": {"pick": 1, "end": 0},
    }


def test_odd_dimension_center_row_and_column_are_fixed_points() -> None:
    # Horizontal symmetry: center row can be arbitrary.
    report = validate_context(
        _context(("10", "11", "10"), symmetry=SymmetryMode.HORIZONTAL),
        registry=SYMMETRY_RULES,
    )
    assert report.status == ValidationStatus.VALID

    # Vertical symmetry: center column can be arbitrary.
    report = validate_context(
        _context(("101", "010"), symmetry=SymmetryMode.VERTICAL),
        registry=SYMMETRY_RULES,
    )
    assert report.status == ValidationStatus.VALID

    # Point symmetry on odd x odd: center cell maps to itself.
    for center in ("0", "1"):
        rows = ("001", f"0{center}0", "100")
        report = validate_context(
            _context(rows, symmetry=SymmetryMode.POINT),
            registry=SYMMETRY_RULES,
        )
        assert report.status == ValidationStatus.VALID


def test_symmetry_rule_ignores_other_modes(
    raw_context: Callable[..., ValidationContext],
) -> None:
    context = raw_context(
        rows=("10", "11"),
        constraints=ValidationConstraints(symmetry=SymmetryMode.NONE),
    )
    report = validate_context(context, registry=SYMMETRY_RULES)
    assert report.status == ValidationStatus.VALID
    assert report.findings == ()

    horizontal = validate_context(
        _context(("10", "11"), symmetry=SymmetryMode.HORIZONTAL),
        registry=RuleRegistry([VerticalSymmetryRule()]),
    )
    assert horizontal.status == ValidationStatus.VALID
    assert horizontal.findings == ()


def test_symmetry_mismatch_coordinates_are_bounded() -> None:
    rows = tuple(
        "".join("1" if end == pick else "0" for end in range(10)) for pick in range(10)
    )
    report = validate_context(
        _context(rows, symmetry=SymmetryMode.HORIZONTAL, max_coordinates=3),
        registry=SYMMETRY_RULES,
    )
    (finding,) = report.findings
    assert len(finding.coordinates) == 3
    assert finding.total_occurrences == finding.evidence["mismatch_count"]
    assert finding.total_occurrences > 3
    assert finding.evidence["omitted_coordinates"] == (
        finding.total_occurrences - 3
    )


def test_symmetry_findings_are_sorted_by_coordinate() -> None:
    rows = ("001", "010", "100")  # point symmetric; horizontal is not
    report = validate_context(
        _context(rows, symmetry=SymmetryMode.HORIZONTAL),
        registry=SYMMETRY_RULES,
    )
    assert report.status == ValidationStatus.INVALID
    finding = report.findings[0]
    positions = [(item.pick, item.end) for item in finding.coordinates]
    assert positions == sorted(positions)


def test_symmetry_empty_findings_for_all_modes_when_rule_selected() -> None:
    # The default registry includes every symmetry rule; a matrix that satisfies
    # none of the constraints never fires any of them when symmetry is "none".
    from weave_validation import DEFAULT_REGISTRY

    matrix = Matrix.from_rows(("10", "01"))
    context = ValidationContext.from_raw(
        matrix,
        Repeat(warp=2, weft=2),
        options=ValidationOptions(boundary="linear"),  # type: ignore[arg-type]
    )
    report = validate_context(context, registry=DEFAULT_REGISTRY)
    assert report.status == ValidationStatus.VALID
    assert report.findings == ()


@pytest.mark.parametrize(
    ("mode", "rows", "first_coordinate", "first_counterpart"),
    [
        (SymmetryMode.HORIZONTAL, ("1100", "0110", "0011", "1001"), None, None),
        (SymmetryMode.VERTICAL, ("10", "11"), (0, 0), (0, 1)),
        (SymmetryMode.POINT, ("10", "10"), (0, 0), (1, 1)),
        (SymmetryMode.BOTH, ("10", "01"), (0, 0), (1, 0)),
    ],
)
def test_symmetry_first_mismatch_independently_verifies_pair(
    mode: SymmetryMode,
    rows: tuple[str, ...],
    first_coordinate: tuple[int, int] | None,
    first_counterpart: tuple[int, int] | None,
) -> None:
    report = validate_context(_context(rows, symmetry=mode), registry=SYMMETRY_RULES)
    if first_coordinate is None:
        assert report.status == ValidationStatus.INVALID
        return
    finding = report.findings[0]
    first = finding.evidence["first_mismatch"]
    assert isinstance(first, Mapping)
    assert first["coordinate"] == {
        "pick": first_coordinate[0],
        "end": first_coordinate[1],
    }
    assert first["counterpart"] == {
        "pick": first_counterpart[0],  # type: ignore[index]
        "end": first_counterpart[1],  # type: ignore[index]
    }


def test_horizontal_symmetry_twill_fails_with_coordinates() -> None:
    report = validate_context(
        _context(("1100", "0110", "0011", "1001"), symmetry=SymmetryMode.HORIZONTAL),
        registry=SYMMETRY_RULES,
    )
    assert report.status == ValidationStatus.INVALID
    finding = report.findings[0]
    assert finding.rule_id == "VAL-SYM-001"
    assert finding.coordinates


def test_symmetry_works_in_full_default_report_with_conflict_rule() -> None:
    from weave_validation import DEFAULT_REGISTRY

    matrix = Matrix.from_rows(("10", "01"))
    context = ValidationContext.from_raw(
        matrix,
        Repeat(warp=2, weft=2),
        constraints=ValidationConstraints(symmetry=SymmetryMode.HORIZONTAL),
        options=ValidationOptions(boundary="linear"),  # type: ignore[arg-type]
    )
    report = validate_context(context, registry=DEFAULT_REGISTRY)
    assert report.status == ValidationStatus.INVALID
    assert [finding.rule_id for finding in report.findings] == [
        "VAL-CON-001",
        "VAL-SYM-001",
    ]
    assert report.findings[0].evidence["class"] == "symmetry-incompatibility"
