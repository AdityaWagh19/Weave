from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from hypothesis import assume, given, settings
from hypothesis import strategies as st
from weave_domain import Boundary, Matrix, Repeat, check_floats
from weave_domain.diagnostics import ValidationStatus
from weave_validation import (
    CombinedSymmetryRule,
    Coordinate,
    CyclicFloatRule,
    HorizontalSymmetryRule,
    PointSymmetryRule,
    RepeatTilingRule,
    RuleRegistry,
    RuleScope,
    SymmetryMode,
    ValidationConstraints,
    ValidationContext,
    ValidationOptions,
    VerticalSymmetryRule,
    WarpFloatRule,
    WeftFloatRule,
    validate_context,
)

FLOAT_RULES = RuleRegistry([WarpFloatRule(), WeftFloatRule(), CyclicFloatRule()])
TILING_RULES = RuleRegistry([RepeatTilingRule()])
SYMMETRY_RULES = RuleRegistry(
    [
        HorizontalSymmetryRule(),
        VerticalSymmetryRule(),
        PointSymmetryRule(),
        CombinedSymmetryRule(),
    ]
)

BOUNDARIES = st.sampled_from([Boundary.LINEAR, Boundary.CYCLIC, Boundary.BOTH])


def _draw_matrix(data: st.DataObject, *, max_side: int = 4) -> Matrix:
    rows = data.draw(st.integers(1, max_side), label="rows")
    columns = data.draw(st.integers(1, max_side), label="columns")
    values = tuple(
        "".join(
            str(data.draw(st.integers(0, 1), label=f"cell-{row}-{column}"))
            for column in range(columns)
        )
        for row in range(rows)
    )
    return Matrix.from_rows(values)


@settings(max_examples=80, deadline=None)
@given(data=st.data())
def test_float_validation_matches_domain_check(data: st.DataObject) -> None:
    matrix = _draw_matrix(data)
    max_warp = data.draw(st.one_of(st.none(), st.integers(1, 4)), label="max_warp")
    max_weft = data.draw(st.one_of(st.none(), st.integers(1, 4)), label="max_weft")
    boundary = data.draw(BOUNDARIES, label="boundary")
    context = ValidationContext.from_raw(
        matrix,
        Repeat(warp=matrix.columns, weft=matrix.rows),
        constraints=ValidationConstraints(
            max_float_warp=max_warp,
            max_float_weft=max_weft,
        ),
        options=ValidationOptions(boundary=boundary),
    )
    report = validate_context(context, registry=FLOAT_RULES)
    expected = check_floats(
        matrix,
        max_warp=max_warp,
        max_weft=max_weft,
        boundary=boundary,
    )
    assert (report.status == ValidationStatus.INVALID) is (not expected.ok)
    assert len(report.findings) == len(expected.violations)

    actual_summary = sorted(
        (
            str(finding.evidence["boundary"]),
            str(finding.evidence["direction"]),
            int(finding.evidence["limit"]),
            int(finding.evidence["length"]),
            bool(finding.evidence["wraps"]),
            (
                finding.coordinates[0].pick,
                finding.coordinates[0].end,
            ),
        )
        for finding in report.findings
    )
    expected_summary = sorted(
        (
            violation.boundary.value,
            violation.direction.value,
            violation.limit,
            violation.run.length,
            violation.run.wraps,
            _first_violation_coordinate(
                matrix,
                violation.direction.value,
                violation.run.start,
                violation.run.wraps,
                violation.limit,
            ),
        )
        for violation in expected.violations
    )
    assert actual_summary == expected_summary


def _first_violation_coordinate(
    matrix: Matrix,
    direction: str,
    start: tuple[int, int],
    wraps: bool,
    limit: int,
) -> tuple[int, int]:
    if direction == "warp":
        pick = (start[0] + limit) % matrix.rows if wraps else start[0] + limit
        return (pick, start[1])
    end = (start[1] + limit) % matrix.columns if wraps else start[1] + limit
    return (start[0], end)


@settings(max_examples=80, deadline=None)
@given(data=st.data())
def test_float_rule_k_is_legal_and_k_plus_one_is_invalid(data: st.DataObject) -> None:
    limit = data.draw(st.integers(1, 4), label="limit")
    direction = data.draw(st.sampled_from(["warp", "weft"]), label="direction")
    boundary = data.draw(
        st.sampled_from([Boundary.LINEAR, Boundary.CYCLIC]),
        label="boundary",
    )
    if direction == "warp":
        legal_rows = tuple(["0"] + ["1"] * limit)
        violating_rows = tuple(["0"] + ["1"] * (limit + 1))
        constraints_legal = ValidationConstraints(max_float_warp=limit)
        constraints_violating = ValidationConstraints(max_float_warp=limit)
    else:
        legal_rows = ("1" + "0" * limit,)
        violating_rows = ("1" + "0" * (limit + 1),)
        constraints_legal = ValidationConstraints(max_float_weft=limit)
        constraints_violating = ValidationConstraints(max_float_weft=limit)

    def run(rows: tuple[str, ...], constraints: ValidationConstraints) -> Any:
        matrix = Matrix.from_rows(rows)
        context = ValidationContext.from_raw(
            matrix,
            Repeat(warp=matrix.columns, weft=matrix.rows),
            constraints=constraints,
            options=ValidationOptions(boundary=boundary),
        )
        return validate_context(context, registry=FLOAT_RULES)

    legal_report = run(legal_rows, constraints_legal)
    violating_report = run(violating_rows, constraints_violating)
    assert legal_report.status == ValidationStatus.VALID
    assert violating_report.status == ValidationStatus.INVALID
    assert violating_report.findings


@settings(max_examples=60, deadline=None)
@given(data=st.data())
def test_repeat_tiling_accepts_tiles_and_detects_single_flip(
    data: st.DataObject,
) -> None:
    base_rows = data.draw(st.integers(1, 3), label="base_rows")
    base_columns = data.draw(st.integers(1, 3), label="base_columns")
    base_values = tuple(
        "".join(
            str(data.draw(st.integers(0, 1), label="base_cell"))
            for _ in range(base_columns)
        )
        for _ in range(base_rows)
    )
    warp_factor = data.draw(st.integers(1, 3), label="warp_factor")
    weft_factor = data.draw(st.integers(1, 3), label="weft_factor")
    assume(warp_factor * weft_factor > 1)
    base = Matrix.from_rows(base_values)
    tiled = base.tile(warp_factor, weft_factor)
    declared = Repeat(warp=base.columns, weft=base.rows)

    context = ValidationContext.from_raw(tiled, declared)
    report = validate_context(context, registry=TILING_RULES)
    assert report.status == ValidationStatus.VALID
    assert report.findings == ()

    pick = data.draw(st.integers(0, tiled.rows - 1), label="flip_pick")
    end = data.draw(st.integers(0, tiled.columns - 1), label="flip_end")
    rows = list(tiled.to_rows())
    original = rows[pick][end]
    replacement = "1" if original == "0" else "0"
    rows[pick] = rows[pick][:end] + replacement + rows[pick][end + 1 :]
    corrupted = Matrix.from_rows(tuple(rows))

    inside_reference_tile = pick < base.rows and end < base.columns
    if inside_reference_tile:
        expected_coordinates = sorted(
            (
                Coordinate(
                    pick + row_offset * base.rows,
                    end + column_offset * base.columns,
                )
                for row_offset in range(weft_factor)
                for column_offset in range(warp_factor)
                if not (row_offset == 0 and column_offset == 0)
            ),
            key=lambda coordinate: (coordinate.pick, coordinate.end),
        )
    else:
        expected_coordinates = [Coordinate(pick, end)]

    context = ValidationContext.from_raw(
        corrupted,
        declared,
        fundamental_repeat_value=Repeat(warp=1, weft=1),
    )
    report = validate_context(context, registry=TILING_RULES)
    assert report.status == ValidationStatus.INVALID
    (finding,) = report.findings
    assert finding.rule_id == "VAL-REP-001"
    assert list(finding.coordinates) == expected_coordinates
    assert finding.total_occurrences == len(expected_coordinates)
    first = finding.evidence["first_mismatch"]
    assert isinstance(first, Mapping)
    assert first["coordinate"] == expected_coordinates[0].to_document()


def _direct_symmetry(matrix: Matrix, mode: SymmetryMode) -> bool:
    rows = matrix.rows
    columns = matrix.columns
    if mode == SymmetryMode.NONE:
        return True
    if mode == SymmetryMode.HORIZONTAL:
        return all(
            matrix.cell(pick, end) == matrix.cell(rows - 1 - pick, end)
            for pick in range(rows)
            for end in range(columns)
        )
    if mode == SymmetryMode.VERTICAL:
        return all(
            matrix.cell(pick, end) == matrix.cell(pick, columns - 1 - end)
            for pick in range(rows)
            for end in range(columns)
        )
    if mode == SymmetryMode.POINT:
        return all(
            matrix.cell(pick, end) == matrix.cell(rows - 1 - pick, columns - 1 - end)
            for pick in range(rows)
            for end in range(columns)
        )
    return _direct_symmetry(matrix, SymmetryMode.HORIZONTAL) and _direct_symmetry(
        matrix, SymmetryMode.VERTICAL
    )


def _coordinate_is_mismatch(
    matrix: Matrix, mode: SymmetryMode, pick: int, end: int
) -> bool:
    rows = matrix.rows
    columns = matrix.columns
    value = matrix.cell(pick, end)
    if mode in (SymmetryMode.HORIZONTAL, SymmetryMode.BOTH) and value != matrix.cell(
        rows - 1 - pick, end
    ):
        return True
    if mode in (SymmetryMode.VERTICAL, SymmetryMode.BOTH) and value != matrix.cell(
        pick, columns - 1 - end
    ):
        return True
    if mode == SymmetryMode.POINT:
        return value != matrix.cell(rows - 1 - pick, columns - 1 - end)
    return mode == SymmetryMode.HORIZONTAL and value != matrix.cell(
        rows - 1 - pick, end
    )


@settings(max_examples=100, deadline=None)
@given(data=st.data())
def test_symmetry_validator_agrees_with_direct_transform(data: st.DataObject) -> None:
    matrix = _draw_matrix(data, max_side=5)
    mode = data.draw(
        st.sampled_from(
            [
                SymmetryMode.NONE,
                SymmetryMode.HORIZONTAL,
                SymmetryMode.VERTICAL,
                SymmetryMode.POINT,
                SymmetryMode.BOTH,
            ]
        ),
        label="mode",
    )
    context = ValidationContext.from_raw(
        matrix,
        Repeat(warp=matrix.columns, weft=matrix.rows),
        constraints=ValidationConstraints(symmetry=mode),
        options=ValidationOptions(boundary=Boundary.LINEAR),
    )
    report = validate_context(context, registry=SYMMETRY_RULES)
    direct = _direct_symmetry(matrix, mode)
    if direct:
        assert report.status == ValidationStatus.VALID
        assert report.findings == ()
        return
    assert report.status == ValidationStatus.INVALID
    (finding,) = report.findings
    expected_rule = {
        SymmetryMode.HORIZONTAL: "VAL-SYM-001",
        SymmetryMode.VERTICAL: "VAL-SYM-002",
        SymmetryMode.POINT: "VAL-SYM-003",
        SymmetryMode.BOTH: "VAL-SYM-004",
    }[mode]
    assert finding.rule_id == expected_rule
    assert finding.total_occurrences == len(finding.coordinates)
    for coordinate in finding.coordinates:
        assert _coordinate_is_mismatch(
            matrix, mode, coordinate.pick, coordinate.end
        )
    first = finding.evidence["first_mismatch"]
    assert isinstance(first, Mapping)
    assert first["coordinate"] in [
        coordinate.to_document() for coordinate in finding.coordinates
    ]
    counterpart = first["counterpart"]
    assert isinstance(counterpart, Mapping)
    assert matrix.cell(counterpart["pick"], counterpart["end"]) != matrix.cell(
        first["coordinate"]["pick"], first["coordinate"]["end"]
    )


@settings(max_examples=40, deadline=None)
@given(data=st.data())
def test_report_roundtrip_and_hash_are_deterministic(data: st.DataObject) -> None:
    from weave_validation import ValidationReport

    matrix = _draw_matrix(data, max_side=3)
    context = ValidationContext.from_raw(
        matrix,
        Repeat(warp=matrix.columns, weft=matrix.rows),
        scope=RuleScope.PATTERN,
        constraints=ValidationConstraints(
            max_float_warp=data.draw(st.one_of(st.none(), st.integers(1, 3))),
            max_float_weft=data.draw(st.one_of(st.none(), st.integers(1, 3))),
        ),
        options=ValidationOptions(boundary=data.draw(BOUNDARIES)),
    )
    first = validate_context(context)
    second = validate_context(context)
    assert first.report_id == second.report_id
    assert first.report_hash() == second.report_hash()
    assert first.to_document() == second.to_document()
    restored = ValidationReport.from_document(first.to_document())
    assert restored == first
    assert restored.verify() is True
