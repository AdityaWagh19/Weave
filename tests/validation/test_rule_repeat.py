from __future__ import annotations

from collections.abc import Callable, Mapping
from typing import Any

import pytest
from weave_domain import Matrix, Repeat
from weave_domain.diagnostics import Severity, ValidationStatus
from weave_patterns import TransformationStep
from weave_validation import (
    FundamentalRepeatRule,
    RepeatCompatibilityRule,
    RepeatTilingRule,
    RuleRegistry,
    ValidationContext,
    ValidationOptions,
    validate_context,
)

ONLY_REP_001 = RuleRegistry([RepeatTilingRule()])
ONLY_REP_002 = RuleRegistry([FundamentalRepeatRule()])
ONLY_REP_003 = RuleRegistry([RepeatCompatibilityRule()])


def _context(rows: tuple[str, ...], **kwargs: Any) -> ValidationContext:
    matrix = Matrix.from_rows(rows)
    repeat = kwargs.pop("repeat", None) or (matrix.columns, matrix.rows)
    if isinstance(repeat, tuple):
        repeat = Repeat(warp=repeat[0], weft=repeat[1])
    if "fundamental_repeat_value" in kwargs and isinstance(
        kwargs["fundamental_repeat_value"], tuple
    ):
        value = kwargs["fundamental_repeat_value"]
        kwargs["fundamental_repeat_value"] = Repeat(warp=value[0], weft=value[1])
    return ValidationContext.from_raw(matrix, repeat, **kwargs)


def test_rep_001_accepts_exact_tiling() -> None:
    context = _context(("1010", "0101", "1010", "0101"), repeat=(2, 2))
    report = validate_context(context, registry=ONLY_REP_001)
    assert report.status == ValidationStatus.VALID
    assert report.findings == ()


def test_rep_001_rejects_non_multiple_dimensions() -> None:
    context = _context(("1010", "0101", "1010", "0101"), repeat=(3, 3))
    report = validate_context(context, registry=ONLY_REP_001)
    assert report.status == ValidationStatus.INVALID
    (finding,) = report.findings
    assert finding.rule_id == "VAL-REP-001"
    assert finding.expected == ("whole multiples of 3x3",)
    assert finding.actual == "4x4"
    assert finding.evidence["declared_repeat"] == {"warp": 3, "weft": 3}
    assert finding.evidence["dimensions"] == {"warp": 4, "weft": 4}


def test_rep_001_reports_first_mismatch_coordinate_and_evidence() -> None:
    rows = ("1010", "0101", "1011", "0101")
    context = _context(rows, repeat=(2, 2))
    report = validate_context(context, registry=ONLY_REP_001)
    assert report.status == ValidationStatus.INVALID
    (finding,) = report.findings
    assert finding.coordinates[0].to_document() == {"pick": 2, "end": 3}
    assert finding.total_occurrences == 1
    first = finding.evidence["first_mismatch"]
    assert isinstance(first, Mapping)
    assert first["coordinate"] == {"pick": 2, "end": 3}
    assert first["expected"] == 0
    assert first["actual"] == 1
    assert first["source"] == {"pick": 0, "end": 1}
    assert finding.evidence["mismatch_count"] == 1
    assert finding.evidence["omitted_coordinates"] == 0


def test_rep_001_bounds_coordinates_and_keeps_count() -> None:
    rows = tuple("10" * 5 for _ in range(10))
    matrix = Matrix.from_rows(rows)
    context = ValidationContext.from_raw(
        matrix,
        Repeat(warp=1, weft=1),
        options=ValidationOptions(max_coordinates=5),
    )
    report = validate_context(context, registry=ONLY_REP_001)
    (finding,) = report.findings
    assert len(finding.coordinates) == 5
    assert finding.total_occurrences == 50
    assert finding.evidence["mismatch_count"] == 50
    assert finding.evidence["omitted_coordinates"] == 45


def test_rep_002_ignores_matching_period() -> None:
    context = _context(("10", "01"), fundamental_repeat_value=(2, 2))
    report = validate_context(context, registry=ONLY_REP_002)
    assert report.status == ValidationStatus.VALID
    assert report.findings == ()


def test_rep_002_reports_non_minimal_recorded_period_as_info() -> None:
    rows = ("1010", "0101", "1010", "0101")
    context = _context(
        rows,
        repeat=(4, 4),
        fundamental_repeat_value=(4, 4),
    )
    report = validate_context(context, registry=ONLY_REP_002)
    assert report.status == ValidationStatus.VALID
    (finding,) = report.findings
    assert finding.rule_id == "VAL-REP-002"
    assert finding.severity == Severity.INFO
    assert finding.expected == ("2x2",)
    assert finding.actual == "4x4"
    assert finding.evidence["kind"] == "non-minimal-recorded-period"
    assert finding.inconclusive is False


def test_rep_002_can_be_disabled() -> None:
    rows = ("1010", "0101", "1010", "0101")
    context = _context(
        rows,
        repeat=(4, 4),
        fundamental_repeat_value=(4, 4),
        options=ValidationOptions(check_fundamental=False),
    )
    report = validate_context(context, registry=ONLY_REP_002)
    assert report.status == ValidationStatus.VALID
    assert report.findings == ()


def test_rep_002_reports_inconsistent_recorded_period_as_warning() -> None:
    context = _context(("10", "01"), fundamental_repeat_value=(3, 3))
    report = validate_context(context, registry=ONLY_REP_002)
    assert report.status == ValidationStatus.VALID
    (finding,) = report.findings
    assert finding.severity == Severity.WARNING
    assert finding.expected == ("2x2",)
    assert finding.actual == "3x3"
    assert finding.evidence["kind"] == "inconsistent-recorded-period"


def test_rep_002_unreadable_matrix_is_inconclusive_warning() -> None:
    class BrokenMatrix:
        @property
        def rows(self) -> int:
            raise ValueError("unreadable rows")

        @property
        def columns(self) -> int:
            return 2

    context = ValidationContext.from_raw(
        BrokenMatrix(),  # type: ignore[arg-type]
        Repeat(warp=2, weft=2),
        fundamental_repeat_value=Repeat(warp=2, weft=2),
        artifact_hash="0" * 64,
    )
    report = validate_context(context, registry=ONLY_REP_002)
    assert report.status == ValidationStatus.INCONCLUSIVE
    (finding,) = report.findings
    assert finding.severity == Severity.WARNING
    assert finding.inconclusive is True
    assert finding.evidence == {"exception": "ValueError"}


def test_rep_003_rejects_fundamental_not_dividing_declared_repeat() -> None:
    context = _context(("10", "01"), fundamental_repeat_value=(3, 3))
    report = validate_context(context, registry=ONLY_REP_003)
    assert report.status == ValidationStatus.INVALID
    (finding,) = report.findings
    assert finding.rule_id == "VAL-REP-003"
    assert finding.expected == ("fundamental divides 2x2",)
    assert finding.actual == "3x3"
    assert finding.evidence["fundamental_repeat"] == {"warp": 3, "weft": 3}


@pytest.mark.parametrize(
    ("family", "variant", "parameters", "repeat", "compatible"),
    [
        ("plain", "plain", {}, (2, 2), True),
        ("plain", "plain", {}, (4, 4), True),
        ("plain", "plain", {}, (3, 3), False),
        ("plain", "plain", {}, (4, 3), False),
        ("plain", "plain", {}, (4, 2), True),
        ("basket", "2/2", {}, (4, 4), True),
        ("basket", "2/2", {}, (8, 4), True),
        ("basket", "2/2", {}, (2, 2), False),
        ("twill", "2/2", {}, (4, 4), True),
        ("twill", "2/2", {}, (8, 8), True),
        ("twill", "2/2", {}, (4, 6), False),
        ("twill", "2/1", {}, (3, 3), True),
        ("twill", "2/1", {}, (4, 4), False),
        ("twill", "3/1", {}, (4, 4), True),
        ("twill", "3/1", {}, (3, 3), False),
    ],
)
def test_rep_003_structural_compatibility(
    family: str,
    variant: str,
    parameters: dict[str, Any],
    repeat: tuple[int, int],
    compatible: bool,
) -> None:
    context = _context(
        ("0",),
        repeat=repeat,
        fundamental_repeat_value=(1, 1),
        generator_family=family,
        generator_variant=variant,
        generator_parameters=parameters,
    )
    report = validate_context(context, registry=ONLY_REP_003)
    if compatible:
        assert report.status == ValidationStatus.VALID
        assert report.findings == ()
    else:
        assert report.status == ValidationStatus.INVALID
        (finding,) = report.findings
        assert finding.rule_id == "VAL-REP-003"
        assert finding.severity == Severity.ERROR
        assert finding.evidence["reason"]


@pytest.mark.parametrize(
    ("family", "variant", "parameters", "repeat", "compatible"),
    [
        ("satin", "5-end", {"face": "warp"}, (5, 5), True),
        ("satin", "5-end", {"face": "warp"}, (10, 10), False),
        ("satin", "8-end", {"move": 3, "face": "warp"}, (8, 8), True),
        ("satin", "8-end", {"move": 3, "face": "warp"}, (5, 5), False),
        (
            "diamond",
            "2/2",
            {"base": "twill", "block": 4},
            (8, 8),
            True,
        ),
        (
            "diamond",
            "2/2",
            {"base": "twill", "block": 4},
            (4, 4),
            False,
        ),
        (
            "diamond",
            "2/2",
            {"base": "twill", "block": 2},
            (8, 8),
            False,
        ),
        (
            "herringbone",
            "2/2",
            {"base": "twill", "block": 4},
            (8, 4),
            True,
        ),
        (
            "herringbone",
            "2/2",
            {"base": "twill", "block": 4},
            (4, 4),
            False,
        ),
        (
            "herringbone",
            "2/2",
            {"base": "twill", "block": 2},
            (4, 4),
            True,
        ),
    ],
)
def test_rep_003_satin_diamond_herringbone_compatibility(
    family: str,
    variant: str,
    parameters: dict[str, Any],
    repeat: tuple[int, int],
    compatible: bool,
) -> None:
    context = _context(
        ("0",),
        repeat=repeat,
        fundamental_repeat_value=(1, 1),
        generator_family=family,
        generator_variant=variant,
        generator_parameters=parameters,
    )
    report = validate_context(context, registry=ONLY_REP_003)
    assert (report.status == ValidationStatus.VALID) is compatible


@pytest.mark.parametrize(
    ("family", "variant", "parameters", "repeat", "message_part"),
    [
        ("twill", "5/1", {}, (5, 5), "unknown twill variant"),
        ("satin", "12-end", {"face": "warp"}, (12, 12), "unknown satin variant"),
        ("jacquard", "plain", {}, (4, 4), "unknown generator family"),
    ],
)
def test_rep_003_unknown_metadata_is_inconclusive(
    family: str,
    variant: str,
    parameters: dict[str, Any],
    repeat: tuple[int, int],
    message_part: str,
) -> None:
    context = _context(
        ("0",),
        repeat=repeat,
        fundamental_repeat_value=(1, 1),
        generator_family=family,
        generator_variant=variant,
        generator_parameters=parameters,
    )
    report = validate_context(context, registry=ONLY_REP_003)
    assert report.status == ValidationStatus.INCONCLUSIVE
    (finding,) = report.findings
    assert finding.inconclusive is True
    assert finding.severity == Severity.INFO
    assert message_part in finding.evidence["reason"]


def test_rep_003_without_generator_metadata_is_valid() -> None:
    context = _context(("10", "01"))
    report = validate_context(context, registry=ONLY_REP_003)
    assert report.status == ValidationStatus.VALID
    assert report.findings == ()


def test_rep_003_rejects_invalid_diamond_and_herringbone_blocks() -> None:
    diamond = _context(
        ("0",),
        repeat=(8, 8),
        fundamental_repeat_value=(1, 1),
        generator_family="diamond",
        generator_variant="2/2",
        generator_parameters={"block": True},
    )
    report = validate_context(diamond, registry=ONLY_REP_003)
    (finding,) = report.findings
    assert finding.evidence["reason"] == "diamond block must be a positive integer"

    herringbone = _context(
        ("0",),
        repeat=(8, 4),
        fundamental_repeat_value=(1, 1),
        generator_family="herringbone",
        generator_variant="2/2",
        generator_parameters={"block": 0},
    )
    report = validate_context(herringbone, registry=ONLY_REP_003)
    (finding,) = report.findings
    assert finding.evidence["reason"] == "herringbone block must be a positive integer"


def test_rep_003_rotation_axis_swap_accepts_transposed_declared_repeat() -> None:
    context = _context(
        ("0",),
        repeat=(4, 8),
        fundamental_repeat_value=(1, 1),
        generator_family="herringbone",
        generator_variant="2/2",
        generator_parameters={"base": "twill", "block": 4},
    )
    report = validate_context(context, registry=ONLY_REP_003)
    assert report.status == ValidationStatus.INVALID

    rotated = _context(
        ("0",),
        repeat=(4, 8),
        fundamental_repeat_value=(1, 1),
        generator_family="herringbone",
        generator_variant="2/2",
        generator_parameters={"base": "twill", "block": 4},
        transformations=(TransformationStep("rotate", 90),),
    )
    report = validate_context(rotated, registry=ONLY_REP_003)
    assert report.status == ValidationStatus.VALID
    assert report.findings == ()


@pytest.mark.parametrize(
    ("steps", "expected"),
    [
        ((TransformationStep("rotate", 90),), True),
        ((TransformationStep("rotate", 270),), True),
        ((TransformationStep("rotate", 180),), False),
        ((TransformationStep("mirror", "vertical"),), False),
        (
            (
                TransformationStep("rotate", 90),
                TransformationStep("rotate", 270),
            ),
            False,
        ),
        (
            (
                TransformationStep("rotate", 90),
                TransformationStep("rotate", 90),
            ),
            False,
        ),
        (
            (
                TransformationStep("rotate", 90),
                TransformationStep("mirror", "vertical"),
            ),
            True,
        ),
    ],
)
def test_rotation_steps_swap_repeat_axes_only_in_odd_quarter_turns(
    steps: tuple[TransformationStep, ...], expected: bool
) -> None:
    from weave_validation.rules._util import swaps_repeat_axes

    assert swaps_repeat_axes(steps) is expected


def test_repeat_rules_are_independent(raw_context: Callable[..., ValidationContext]) -> None:
    report = validate_context(
        raw_context(rows=("10", "01")),
        registry=RuleRegistry([RepeatTilingRule(), RepeatCompatibilityRule()]),
    )
    assert report.rules_evaluated == ("VAL-REP-001", "VAL-REP-003")
    assert report.status == ValidationStatus.VALID
