"""Shared deterministic helpers for P3 validation rules."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from weave_domain.diagnostics import Severity
from weave_domain.floats import Boundary, Direction, FloatRun
from weave_domain.matrix import Matrix
from weave_domain.repeat import Repeat
from weave_patterns.artifact import TransformationStep

from weave_validation.types import (
    Coordinate,
    Finding,
    FindingSpan,
    RuleCategory,
)

_TWILL_PERIODS = {"2/2": 4, "2/1": 3, "3/1": 4}
_SATIN_PERIODS = {"5-end": 5, "8-end": 8}
_TWILL_MINIMA = {"2/2": (2, 2), "2/1": (2, 1), "3/1": (3, 1)}


@dataclass(frozen=True, slots=True)
class RepeatCompatibility:
    """Result of comparing a declared repeat with generator metadata."""

    compatible: bool | None
    reason: str


def swaps_repeat_axes(transformations: Sequence[TransformationStep]) -> bool:
    """Return whether ordered transforms swap the warp/weft repeat axes."""
    swaps = 0
    for step in transformations:
        if step.operation == "rotate" and step.value in (90, 270):
            swaps += 1
    return swaps % 2 == 1


def structural_repeat_compatibility(
    family: str | None,
    variant: str | None,
    parameters: Mapping[str, object],
    repeat: Repeat,
    *,
    axes_swapped: bool = False,
) -> RepeatCompatibility | None:
    """Check the frozen R1 structural repeat rules without guessing.

    Generator metadata describes the pre-transform structure. A 90/270 degree
    rotation swaps the declared repeat axes, so the family check is applied in
    the generator's original orientation.
    """
    if family is None:
        return None
    effective = (
        Repeat(warp=repeat.weft, weft=repeat.warp) if axes_swapped else repeat
    )
    if family == "plain":
        ok = (
            effective.warp >= 2
            and effective.weft >= 2
            and effective.warp % 2 == 0
            and effective.weft % 2 == 0
        )
        return RepeatCompatibility(ok, "plain requires even dimensions >= 2x2")
    if family == "basket":
        ok = (
            effective.warp >= 4
            and effective.weft >= 4
            and effective.warp % 4 == 0
            and effective.weft % 4 == 0
        )
        return RepeatCompatibility(ok, "2/2 basket requires a multiple of 4x4")
    if family in ("twill", "diamond", "herringbone"):
        if variant not in _TWILL_PERIODS:
            return RepeatCompatibility(None, f"unknown {family} variant {variant!r}")
        period = _TWILL_PERIODS[variant]
        if family == "twill":
            ok = effective.warp % period == 0 and effective.weft % period == 0
            return RepeatCompatibility(
                ok, f"twill {variant} requires a multiple of {period}x{period}"
            )
        if family == "diamond":
            block = parameters.get("block", period)
            if isinstance(block, bool) or not isinstance(block, int) or block < 1:
                return RepeatCompatibility(False, "diamond block must be a positive integer")
            if block != period:
                return RepeatCompatibility(
                    False, f"diamond block must equal the base twill period {period}"
                )
            unit = 2 * period
            ok = effective.warp % unit == 0 and effective.weft % unit == 0
            return RepeatCompatibility(
                ok, f"diamond {variant} requires a multiple of {unit}x{unit}"
            )
        block_width = parameters.get("block", 4)
        if (
            isinstance(block_width, bool)
            or not isinstance(block_width, int)
            or block_width < 1
        ):
            return RepeatCompatibility(
                False, "herringbone block must be a positive integer"
            )
        ok = (
            effective.warp % (2 * block_width) == 0
            and effective.weft % period == 0
        )
        return RepeatCompatibility(
            ok,
            f"herringbone {variant} requires a multiple of {2 * block_width}x{period}",
        )
    if family == "satin":
        if variant not in _SATIN_PERIODS:
            return RepeatCompatibility(None, f"unknown satin variant {variant!r}")
        period = _SATIN_PERIODS[variant]
        ok = effective.warp == period and effective.weft == period
        return RepeatCompatibility(ok, f"satin {variant} requires exactly {period}x{period}")
    return RepeatCompatibility(None, f"unknown generator family {family!r}")


def structural_float_minima(
    family: str | None,
    variant: str | None,
    parameters: Mapping[str, object],
) -> tuple[int, int] | None:
    """Return proven minimum warp/weft max-float values for known families.

    ``None`` means the minimum is not proven by the frozen definitions; no
    conflict is claimed in that case.
    """
    if family == "plain":
        return (1, 1)
    if family == "basket":
        return (2, 2)
    if family == "twill":
        definition = _TWILL_MINIMA.get(variant or "")
        if definition is not None:
            return definition
        warp_over = parameters.get("warp_over")
        weft_over = parameters.get("weft_over")
        if (
            isinstance(warp_over, int)
            and not isinstance(warp_over, bool)
            and isinstance(weft_over, int)
            and not isinstance(weft_over, bool)
        ):
            return (warp_over, weft_over)
        return None
    if family == "satin":
        if variant == "5-end":
            period = 5
        elif variant == "8-end":
            period = 8
        else:
            return None
        face = parameters.get("face", "warp")
        if face == "weft":
            return (1, period - 1)
        return (period - 1, 1)
    return None


def required_shafts_and_treadles(matrix: Matrix) -> tuple[int, int]:
    signatures = matrix.distinct_column_signatures()
    lift_sets = {matrix.row(pick) for pick in range(matrix.rows)}
    return (len(signatures), len(lift_sets))


def bounded_coordinates(
    coordinates: Sequence[Coordinate], limit: int
) -> tuple[tuple[Coordinate, ...], int]:
    sample = tuple(coordinates[:limit])
    return sample, max(0, len(coordinates) - len(sample))


def symmetry_mismatches(
    matrix: Matrix, mode: str
) -> list[tuple[Coordinate, Coordinate]]:
    """Return unique mismatching ``(coordinate, counterpart)`` pairs."""
    rows = matrix.rows
    columns = matrix.columns
    mismatches: list[tuple[Coordinate, Coordinate]] = []
    if mode in ("horizontal", "mirror_warp"):
        for pick in range(rows // 2):
            mirror_pick = rows - 1 - pick
            for end in range(columns):
                if matrix.cell(pick, end) != matrix.cell(mirror_pick, end):
                    mismatches.append(
                        (
                            Coordinate(pick, end),
                            Coordinate(mirror_pick, end),
                        )
                    )
        return _ordered_pairs(mismatches)
    if mode in ("vertical", "mirror_weft"):
        for end in range(columns // 2):
            mirror_end = columns - 1 - end
            for pick in range(rows):
                if matrix.cell(pick, end) != matrix.cell(pick, mirror_end):
                    mismatches.append(
                        (
                            Coordinate(pick, end),
                            Coordinate(pick, mirror_end),
                        )
                    )
        return _ordered_pairs(mismatches)
    if mode in ("point", "rotate_180"):
        for pick in range(rows):
            mirror_pick = rows - 1 - pick
            for end in range(columns):
                mirror_end = columns - 1 - end
                if (pick, end) > (mirror_pick, mirror_end):
                    continue
                if matrix.cell(pick, end) != matrix.cell(mirror_pick, mirror_end):
                    mismatches.append(
                        (
                            Coordinate(pick, end),
                            Coordinate(mirror_pick, mirror_end),
                        )
                    )
        return _ordered_pairs(mismatches)
    if mode == "both":
        pairs: dict[Coordinate, Coordinate] = {}
        for axis in ("horizontal", "vertical"):
            for coordinate, counterpart in symmetry_mismatches(matrix, axis):
                pairs.setdefault(coordinate, counterpart)
        return sorted(
            pairs.items(),
            key=lambda item: (
                item[0].pick,
                item[0].end,
                item[1].pick,
                item[1].end,
            ),
        )
    raise ValueError(f"unsupported symmetry mode {mode!r}")


def _ordered_pairs(
    pairs: Sequence[tuple[Coordinate, Coordinate]],
) -> list[tuple[Coordinate, Coordinate]]:
    return sorted(
        pairs,
        key=lambda item: (
            item[0].pick,
            item[0].end,
            item[1].pick,
            item[1].end,
        ),
    )


def float_violation_finding(
    *,
    rule_id: str,
    boundary: Boundary,
    run: FloatRun,
    limit: int,
    rows: int,
    columns: int,
) -> Finding:
    direction = run.direction
    length = run.length
    violating_index = limit  # zero-based offset of the (K+1)-th crossing
    if direction == Direction.WARP:
        pick = (run.start[0] + violating_index) % rows if run.wraps else (
            run.start[0] + violating_index
        )
        first_violation = Coordinate(pick=pick, end=run.start[1])
        label = "Warp"
        rule_limit = "max_float_warp"
    else:
        end = (run.start[1] + violating_index) % columns if run.wraps else (
            run.start[1] + violating_index
        )
        first_violation = Coordinate(pick=run.start[0], end=end)
        label = "Weft"
        rule_limit = "max_float_weft"
    start = Coordinate(pick=run.start[0], end=run.start[1])
    finish = Coordinate(pick=run.end[0], end=run.end[1])
    return Finding(
        rule_id=rule_id,
        category=RuleCategory.FLOAT,
        severity=Severity.ERROR,
        message=(
            f"{label} float of {length} crossings exceeds {rule_limit}={limit} "
            f"in {boundary.value} scope."
        ),
        expected=(f"<= {limit}",),
        actual=str(length),
        coordinates=(first_violation,),
        span=FindingSpan(start=start, end=finish),
        boundary_crossing=run.wraps,
        evidence={
            "constraint": rule_limit,
            "direction": direction.value,
            "boundary": boundary.value,
            "length": length,
            "limit": limit,
            "wraps": run.wraps,
            "first_violating_coordinate": first_violation.to_document(),
            "span_start": start.to_document(),
            "span_end": finish.to_document(),
        },
        suggested_action=(
            f"Reduce the {direction.value} float to at most {limit} crossings or "
            "relax the constraint."
        ),
    )
