from __future__ import annotations

from collections.abc import Callable, Sequence
from typing import Any

import pytest
from weave_domain import Boundary, Matrix, Repeat
from weave_domain.diagnostics import Severity, ValidationStatus
from weave_patterns import YarnMetadata
from weave_validation import (
    ConstraintConflictRule,
    RuleRegistry,
    SymmetryMode,
    ValidationConstraints,
    ValidationContext,
    ValidationOptions,
    validate_context,
)

ONLY_CON = RuleRegistry([ConstraintConflictRule()])


def _context(
    rows: Sequence[str] | Matrix,
    *,
    repeat: tuple[int, int] | None = None,
    constraints: ValidationConstraints | None = None,
    options: ValidationOptions | None = None,
    **kwargs: Any,
) -> ValidationContext:
    matrix = rows if isinstance(rows, Matrix) else Matrix.from_rows(rows)
    declared = repeat or (matrix.columns, matrix.rows)
    return ValidationContext.from_raw(
        matrix,
        Repeat(warp=declared[0], weft=declared[1]),
        constraints=constraints,
        options=options,
        **kwargs,
    )


def test_contradictory_constraint_records_become_conflicts() -> None:
    context = _context(
        ("10", "01"),
        constraint_conflicts=(
            "max_float_warp has contradictory values 2 and 3",
            "max_shafts has contradictory values 4 and 8",
        ),
    )
    report = validate_context(context, registry=ONLY_CON)
    assert report.status == ValidationStatus.INVALID
    assert len(report.findings) == 2
    assert all(
        finding.rule_id == "VAL-CON-001"
        and finding.evidence["class"] == "contradictory-constraints"
        for finding in report.findings
    )
    conflicts = {str(finding.evidence["constraint"]) for finding in report.findings}
    assert conflicts == {
        "max_float_warp has contradictory values 2 and 3",
        "max_shafts has contradictory values 4 and 8",
    }


@pytest.mark.parametrize(
    ("family", "variant", "parameters", "constraints", "conflicts"),
    [
        ("plain", "plain", {}, ValidationConstraints(max_float_warp=1, max_float_weft=1), 0),
        ("basket", "2/2", {}, ValidationConstraints(max_float_warp=1, max_float_weft=1), 2),
        ("basket", "2/2", {}, ValidationConstraints(max_float_warp=2, max_float_weft=2), 0),
        ("twill", "2/2", {}, ValidationConstraints(max_float_warp=1, max_float_weft=2), 1),
        ("twill", "2/1", {}, ValidationConstraints(max_float_warp=2, max_float_weft=1), 0),
        ("twill", "2/1", {}, ValidationConstraints(max_float_warp=1, max_float_weft=1), 1),
        ("twill", "3/1", {}, ValidationConstraints(max_float_warp=2, max_float_weft=1), 1),
        (
            "twill",
            "3/1",
            {},
            ValidationConstraints(max_float_warp=3, max_float_weft=1),
            0,
        ),
        (
            "twill",
            "5/1",
            {"warp_over": 4, "weft_over": 2},
            ValidationConstraints(max_float_warp=3, max_float_weft=2),
            1,
        ),
        (
            "satin",
            "5-end",
            {"face": "warp"},
            ValidationConstraints(max_float_warp=3, max_float_weft=1),
            1,
        ),
        (
            "satin",
            "5-end",
            {"face": "warp"},
            ValidationConstraints(max_float_warp=4, max_float_weft=1),
            0,
        ),
        (
            "satin",
            "5-end",
            {"face": "weft"},
            ValidationConstraints(max_float_warp=1, max_float_weft=4),
            0,
        ),
        (
            "satin",
            "5-end",
            {"face": "weft"},
            ValidationConstraints(max_float_warp=1, max_float_weft=3),
            1,
        ),
        (
            "satin",
            "8-end",
            {"move": 3, "face": "warp"},
            ValidationConstraints(max_float_warp=6, max_float_weft=1),
            1,
        ),
        (
            "satin",
            "8-end",
            {"move": 3, "face": "warp"},
            ValidationConstraints(max_float_warp=7, max_float_weft=2),
            0,
        ),
    ],
)
def test_proven_float_minimum_conflicts(
    family: str,
    variant: str,
    parameters: dict[str, Any],
    constraints: ValidationConstraints,
    conflicts: int,
) -> None:
    context = _context(
        ("10", "01"),
        constraints=constraints,
        generator_family=family,
        generator_variant=variant,
        generator_parameters=parameters,
    )
    report = validate_context(context, registry=ONLY_CON)
    assert len(report.findings) == conflicts
    for finding in report.findings:
        assert finding.rule_id == "VAL-CON-001"
        assert finding.severity == Severity.ERROR
        assert finding.evidence["class"] == "float-minimum"
        assert finding.evidence["generator_family"] == family
        assert finding.evidence["generator_variant"] == variant
        assert finding.actual == str(finding.evidence["limit"])
        assert finding.expected == (f">= {finding.evidence['minimum']}",)


@pytest.mark.parametrize(
    ("family", "variant", "parameters"),
    [
        ("satin", "12-end", {"face": "warp"}),
        ("diamond", "2/2", {"base": "twill", "block": 4}),
        ("herringbone", "2/2", {"base": "twill", "block": 4}),
        ("twill", "5/1", {}),
        ("jacquard", "plain", {}),
    ],
)
def test_unknown_float_minimum_is_inconclusive_not_valid(
    family: str,
    variant: str,
    parameters: dict[str, Any],
) -> None:
    context = _context(
        ("10", "01"),
        constraints=ValidationConstraints(max_float_warp=3, max_float_weft=3),
        generator_family=family,
        generator_variant=variant,
        generator_parameters=parameters,
        options=ValidationOptions(max_coordinates=8, max_findings_per_rule=16),
    )
    report = validate_context(context, registry=ONLY_CON)
    assert report.status == ValidationStatus.INCONCLUSIVE
    assert not report.ok
    assert len(report.findings) == 2
    for finding in report.findings:
        assert finding.severity == Severity.INFO
        assert finding.inconclusive is True
        assert finding.evidence["class"] == "float-minimum-undecidable"
        assert finding.evidence["reason"]
        assert finding.evidence["decision_bound"] == {
            "max_coordinates": 8,
            "max_findings_per_rule": 16,
        }
        assert finding.expected == ("proven structural minimum",)
        assert finding.actual == "undecidable"
        assert finding.suggested_action is not None
    assert not any("error" in finding.message.lower() for finding in report.findings)


def test_float_constraints_without_generator_metadata_are_not_conflicted() -> None:
    context = _context(
        ("10", "01"),
        constraints=ValidationConstraints(max_float_warp=1, max_float_weft=1),
    )
    report = validate_context(context, registry=ONLY_CON)
    assert report.status == ValidationStatus.VALID
    assert report.findings == ()


def test_symmetry_incompatibility_reports_bounded_coordinates() -> None:
    context = _context(
        ("10", "01"),
        constraints=ValidationConstraints(symmetry=SymmetryMode.HORIZONTAL),
        options=ValidationOptions(max_coordinates=1),
    )
    report = validate_context(context, registry=ONLY_CON)
    assert report.status == ValidationStatus.INVALID
    (finding,) = report.findings
    assert finding.evidence["class"] == "symmetry-incompatibility"
    assert finding.evidence["constraint"] == "symmetry"
    assert finding.evidence["mode"] == "horizontal"
    assert finding.evidence["transform"] == "M[j,i] == M[P-1-j,i]"
    assert finding.evidence["dimensions"] == {"warp": 2, "weft": 2}
    assert finding.evidence["mismatch_count"] == 2
    assert finding.evidence["omitted_coordinates"] == 1
    assert finding.evidence["decision_bound"] == {"max_coordinates": 1}
    assert len(finding.coordinates) == 1
    assert finding.total_occurrences == 2


def test_satisfied_symmetry_has_no_conflict() -> None:
    context = _context(
        ("10", "10"),
        constraints=ValidationConstraints(symmetry=SymmetryMode.HORIZONTAL),
    )
    report = validate_context(context, registry=ONLY_CON)
    assert report.status == ValidationStatus.VALID
    assert report.findings == ()


def test_repeat_tiling_conflict_reports_diagnostics() -> None:
    context = _context(
        ("1010", "0101", "1011", "0101"),
        repeat=(2, 2),
    )
    report = validate_context(context, registry=ONLY_CON)
    assert report.status == ValidationStatus.INVALID
    (finding,) = report.findings
    assert finding.evidence["class"] == "repeat-tiling"
    assert finding.evidence["constraint"] == "declared_repeat"
    assert finding.evidence["declared_repeat"] == {"warp": 2, "weft": 2}
    assert finding.evidence["dimensions"] == {"warp": 4, "weft": 4}
    assert finding.evidence["fundamental_repeat"] == {"warp": 4, "weft": 4}
    diagnostics = finding.evidence["diagnostics"]
    assert isinstance(diagnostics, tuple)
    assert any("does not exactly tile" in str(item) for item in diagnostics)
    assert any("does not divide" in str(item) for item in diagnostics)
    assert finding.evidence["decision_bound"] == {"max_coordinates": 64}


def test_repeat_dimension_multiple_conflict() -> None:
    context = _context(
        ("1010", "0101", "1010", "0101"),
        repeat=(3, 3),
    )
    report = validate_context(context, registry=ONLY_CON)
    (finding,) = report.findings
    assert finding.evidence["class"] == "repeat-tiling"
    assert "whole multiples" in str(finding.evidence["diagnostics"][0])


def test_shaft_and_treadle_caps_compare_distinct_signatures_and_lift_sets() -> None:
    rows = ("1100", "0110", "0011", "1001")
    context = _context(
        rows,
        constraints=ValidationConstraints(max_shafts=2, max_treadles=2),
    )
    report = validate_context(context, registry=ONLY_CON)
    assert report.status == ValidationStatus.INVALID
    assert len(report.findings) == 2
    classes = {str(finding.evidence["class"]) for finding in report.findings}
    assert classes == {"shaft-cap", "treadle-cap"}
    for finding in report.findings:
        assert finding.evidence["required"] == 4
        assert finding.evidence["limit"] == 2
        assert finding.expected == (">= 4",)
        assert finding.evidence["decision_bound"] == {"max_coordinates": 64}


def test_shaft_and_treadle_caps_at_exact_requirement_pass() -> None:
    rows = ("1100", "0110", "0011", "1001")
    context = _context(
        rows,
        constraints=ValidationConstraints(max_shafts=4, max_treadles=4),
    )
    report = validate_context(context, registry=ONLY_CON)
    assert report.status == ValidationStatus.VALID
    assert report.findings == ()


def test_zero_max_treadles_disables_treadle_cap() -> None:
    rows = ("1100", "0110", "0011", "1001")
    context = _context(
        rows,
        constraints=ValidationConstraints(max_shafts=4, max_treadles=0),
    )
    report = validate_context(context, registry=ONLY_CON)
    assert report.status == ValidationStatus.VALID
    assert report.findings == ()


def test_plain_shaft_cap_failure() -> None:
    context = _context(
        ("10", "01"),
        constraints=ValidationConstraints(max_shafts=1),
    )
    report = validate_context(context, registry=ONLY_CON)
    (finding,) = report.findings
    assert finding.evidence["class"] == "shaft-cap"
    assert finding.evidence["required"] == 2


def test_yarn_sequence_length_incompatibility() -> None:
    context = _context(
        ("1010", "0101", "1010", "0101"),
        repeat=(2, 2),
        yarn_systems=(
            YarnMetadata(
                system="warp",
                colours=("blue", "white"),
                colour_repeat=("blue", "white", "red"),
            ),
            YarnMetadata(
                system="weft",
                repeat_sequence=("a", "b", "c"),
            ),
        ),
    )
    report = validate_context(context, registry=ONLY_CON)
    assert report.status == ValidationStatus.INVALID
    classes = {str(finding.evidence["class"]) for finding in report.findings}
    assert classes == {"colour-sequence-membership", "yarn-sequence-length"}
    length_finding = next(
        finding
        for finding in report.findings
        if finding.evidence["class"] == "yarn-sequence-length"
    )
    # warp colour_repeat has length 3 against declared warp axis 2.
    assert length_finding.evidence["constraint"] == "warp.colour_repeat"
    assert length_finding.evidence["length"] == 3
    assert length_finding.evidence["axis"] == 2
    assert length_finding.evidence["decision_bound"] == {"max_coordinates": 64}


def test_yarn_sequence_composability_accepts_divisor_and_multiple_lengths() -> None:
    context = _context(
        ("1010", "0101", "1010", "0101"),
        repeat=(2, 2),
        yarn_systems=(
            YarnMetadata(
                system="warp",
                colours=("blue", "white"),
                colour_repeat=("blue", "white"),
                repeat_sequence=("a", "b", "c", "d"),
            ),
            YarnMetadata(
                system="weft",
                repeat_sequence=("x",),
            ),
        ),
    )
    report = validate_context(context, registry=ONLY_CON)
    assert report.status == ValidationStatus.VALID
    assert report.findings == ()


def test_colour_sequence_membership_conflict() -> None:
    context = _context(
        ("1010", "0101", "1010", "0101"),
        repeat=(2, 2),
        yarn_systems=(
            YarnMetadata(
                system="warp",
                colours=("blue", "white"),
                colour_repeat=("blue", "red"),
            ),
        ),
    )
    report = validate_context(context, registry=ONLY_CON)
    (finding,) = report.findings
    assert finding.evidence["class"] == "colour-sequence-membership"
    assert finding.evidence["constraint"] == "warp.colour_repeat"
    assert finding.evidence["missing_colours"] == ("red",)
    assert finding.evidence["listed_colours"] == ("blue", "white")
    assert finding.actual == "red"


def test_yarn_membership_skipped_when_colour_palette_is_empty() -> None:
    context = _context(
        ("1010", "0101", "1010", "0101"),
        repeat=(2, 2),
        yarn_systems=(
            YarnMetadata(system="warp", colour_repeat=("blue",)),
        ),
    )
    report = validate_context(context, registry=ONLY_CON)
    assert report.status == ValidationStatus.VALID
    assert report.findings == ()


@pytest.mark.parametrize("boundary", [Boundary.LINEAR, Boundary.CYCLIC, Boundary.BOTH])
def test_conflict_rule_is_independent_of_boundary_option(boundary: Boundary) -> None:
    context = _context(
        ("1100", "0110", "0011", "1001"),
        constraints=ValidationConstraints(max_shafts=2),
        options=ValidationOptions(boundary=boundary),
    )
    report = validate_context(context, registry=ONLY_CON)
    assert report.status == ValidationStatus.INVALID
    (finding,) = report.findings
    assert finding.evidence["class"] == "shaft-cap"


def test_combined_conflict_classes_are_all_reported_and_ordered(
    raw_context: Callable[..., ValidationContext],
) -> None:
    matrix = Matrix.from_rows(("1010", "0101", "1011", "0101"))
    context = ValidationContext.from_raw(
        matrix,
        Repeat(warp=2, weft=2),
        constraints=ValidationConstraints(
            max_shafts=1,
            max_treadles=1,
            symmetry=SymmetryMode.HORIZONTAL,
        ),
        constraint_conflicts=("max_shafts contradiction",),
    )
    report = validate_context(context, registry=ONLY_CON)
    assert report.status == ValidationStatus.INVALID
    classes = [finding.evidence["class"] for finding in report.findings]
    assert classes == [
        "symmetry-incompatibility",
        "contradictory-constraints",
        "repeat-tiling",
        "shaft-cap",
        "treadle-cap",
    ]
