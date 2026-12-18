"""Defensive parsing helpers shared by the P4 draft/capability rules.

Draft rule evaluation must never raise on a malformed context: a failed check is
an error finding, not an exception-as-valid result. These helpers therefore
return ``None`` plus a reason for malformed values instead of propagating
``TypeError``/``ValueError``.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import cast

from weave_domain.matrix import Matrix
from weave_domain.registry import LoomProfile

from weave_validation.types import Coordinate, ValidationContext


def draft_document(context: ValidationContext) -> Mapping[str, object] | None:
    """Return the frozen draft payload as an object mapping, if present."""
    value = context.draft
    if value is None:
        return None
    return cast("Mapping[str, object]", value)


def int_sequence(value: object) -> tuple[int, ...] | None:
    """Parse a sequence of integers; reject strings, bools and non-sequences."""
    if isinstance(value, (str, bytes)) or not isinstance(value, Sequence):
        return None
    parsed: list[int] = []
    for item in value:
        if isinstance(item, bool) or not isinstance(item, int):
            return None
        parsed.append(item)
    return tuple(parsed)


def lift_plan_value(value: object) -> tuple[tuple[int, ...], ...] | None:
    """Parse ``pick -> shaft IDs`` as nested integer sequences."""
    if isinstance(value, (str, bytes)) or not isinstance(value, Sequence):
        return None
    parsed: list[tuple[int, ...]] = []
    for item in value:
        shafts = int_sequence(item)
        if shafts is None:
            return None
        parsed.append(shafts)
    return tuple(parsed)


def tie_up_value(value: object) -> dict[int, tuple[int, ...]] | None:
    """Parse a tie-up mapping with canonical positive decimal string keys."""
    if not isinstance(value, Mapping):
        return None
    parsed: dict[int, tuple[int, ...]] = {}
    for key, raw_shafts in value.items():
        if not isinstance(key, str) or not key.isdigit():
            return None
        treadle = int(key)
        if treadle < 1 or str(treadle) != key:
            return None
        shafts = int_sequence(raw_shafts)
        if shafts is None:
            return None
        parsed[treadle] = shafts
    return parsed


def positive_int(value: object) -> int | None:
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        return None
    return value


def non_negative_int(value: object) -> int | None:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        return None
    return value


def profile_from_draft(
    draft: Mapping[str, object] | None,
) -> tuple[LoomProfile | None, str | None]:
    """Parse ``draft.loom_profile`` without raising on malformed input."""
    if draft is None:
        return None, "draft payload is missing"
    if "loom_profile" not in draft or draft["loom_profile"] is None:
        return None, "draft.loom_profile is missing"
    raw = draft["loom_profile"]
    if not isinstance(raw, Mapping):
        return None, "draft.loom_profile must be an object"
    try:
        return LoomProfile.from_document(raw), None
    except (TypeError, ValueError) as error:
        return None, f"draft.loom_profile is malformed: {error}"


def threading_from_draft(
    draft: Mapping[str, object] | None,
) -> tuple[tuple[int, ...] | None, str | None]:
    if draft is None:
        return None, "draft payload is missing"
    if "threading" not in draft or draft["threading"] is None:
        return None, "draft.threading is missing"
    threading = int_sequence(draft["threading"])
    if threading is None:
        return None, "draft.threading must be a sequence of integers"
    return threading, None


def lift_plan_from_draft(
    draft: Mapping[str, object] | None,
) -> tuple[tuple[tuple[int, ...], ...] | None, str | None]:
    if draft is None:
        return None, "draft payload is missing"
    if "lift_plan" not in draft or draft["lift_plan"] is None:
        return None, "draft.lift_plan is missing"
    plan = lift_plan_value(draft["lift_plan"])
    if plan is None:
        return None, "draft.lift_plan must be a sequence of integer shaft sets"
    return plan, None


def tie_up_from_draft(
    draft: Mapping[str, object] | None,
) -> tuple[dict[int, tuple[int, ...]] | None, str | None]:
    if draft is None:
        return None, "draft payload is missing"
    if "tie_up" not in draft or draft["tie_up"] is None:
        return None, "draft.tie_up is missing"
    tie_up = tie_up_value(draft["tie_up"])
    if tie_up is None:
        return None, "draft.tie_up must map canonical treadle IDs to shaft sets"
    return tie_up, None


def treadling_from_draft(
    draft: Mapping[str, object] | None,
) -> tuple[tuple[int, ...] | None, str | None]:
    if draft is None:
        return None, "draft payload is missing"
    if "treadling" not in draft or draft["treadling"] is None:
        return None, "draft.treadling is missing"
    treadling = int_sequence(draft["treadling"])
    if treadling is None:
        return None, "draft.treadling must be a sequence of integers"
    return treadling, None


def treadle_realization_used(draft: Mapping[str, object] | None) -> bool:
    if draft is None:
        return False
    return draft.get("tie_up") is not None or draft.get("treadling") is not None


def shaft_count_from_draft(
    draft: Mapping[str, object] | None,
    threading: tuple[int, ...] | None,
    plan: tuple[tuple[int, ...], ...] | None,
    tie_up: dict[int, tuple[int, ...]] | None,
) -> tuple[int | None, str | None]:
    """Return the declared shaft count, or derive it from draft references."""
    if draft is None:
        return None, "draft payload is missing"
    if "shaft_count" in draft and draft["shaft_count"] is not None:
        declared = positive_int(draft["shaft_count"])
        if declared is None:
            return None, "draft.shaft_count must be a positive integer"
        return declared, None
    referenced: list[int] = []
    if threading is not None:
        referenced.extend(threading)
    if plan is not None:
        referenced.extend(shaft for shafts in plan for shaft in shafts)
    if tie_up is not None:
        referenced.extend(shaft for shafts in tie_up.values() for shaft in shafts)
    positive = [shaft for shaft in referenced if shaft >= 1]
    if not positive:
        return None, "draft.shaft_count is missing and no shaft references are present"
    return max(positive), None


def treadle_count_from_draft(
    draft: Mapping[str, object] | None,
    tie_up: dict[int, tuple[int, ...]] | None,
) -> tuple[int | None, str | None]:
    """Return the treadle count, preferring the parsed tie-up size."""
    if draft is None:
        return None, "draft payload is missing"
    declared: int | None = None
    if "treadle_count" in draft and draft["treadle_count"] is not None:
        declared = non_negative_int(draft["treadle_count"])
        if declared is None:
            return None, "draft.treadle_count must be a non-negative integer"
    if tie_up is not None:
        derived = len(tie_up)
        if declared is not None and declared != derived:
            return None, (
                f"draft.treadle_count {declared} does not match the tie-up size "
                f"{derived}"
            )
        return derived, None
    if declared is not None:
        return declared, None
    return None, "draft.treadle_count is missing"


@dataclass(frozen=True, slots=True)
class Reconstruction:
    """Cell-by-cell comparison result with a bounded coordinate sample."""

    coordinates: tuple[Coordinate, ...]
    mismatch_count: int
    first_mismatch: tuple[int, int, int, int] | None


def reconstruct(
    matrix: Matrix,
    threading: Sequence[int],
    plan: Sequence[Sequence[int]],
    *,
    max_coordinates: int,
) -> Reconstruction:
    """Compare ``R[j,i] = threading[i] in plan[j]`` with the source matrix."""
    coordinates: list[Coordinate] = []
    mismatch_count = 0
    first: tuple[int, int, int, int] | None = None
    for pick, raw_shafts in enumerate(plan):
        lift_set = set(raw_shafts)
        for end, shaft in enumerate(threading):
            expected = matrix.cell(pick, end)
            actual = 1 if shaft in lift_set else 0
            if actual == expected:
                continue
            mismatch_count += 1
            if first is None:
                first = (pick, end, expected, actual)
            if len(coordinates) < max_coordinates:
                coordinates.append(Coordinate(pick=pick, end=end))
    return Reconstruction(
        coordinates=tuple(coordinates),
        mismatch_count=mismatch_count,
        first_mismatch=first,
    )


@dataclass(frozen=True, slots=True)
class ResolvedLiftPlan:
    """Lift plan used for reconstruction and the realization it came from."""

    plan: tuple[tuple[int, ...], ...]
    source: str


def resolved_lift_plan(
    draft: Mapping[str, object] | None,
    rows: int,
) -> tuple[ResolvedLiftPlan | None, str | None]:
    """Derive the reconstruction lift plan from tie-up/treadling first."""
    if draft is None:
        return None, "draft payload is missing"
    tie_up_present = draft.get("tie_up") is not None
    treadling_present = draft.get("treadling") is not None
    if tie_up_present != treadling_present:
        return None, "draft.tie_up and draft.treadling must be provided together"
    if tie_up_present:
        tie_up, tie_up_error = tie_up_from_draft(draft)
        if tie_up is None:
            return None, tie_up_error
        treadling, treadling_error = treadling_from_draft(draft)
        if treadling is None:
            return None, treadling_error
        if len(treadling) != rows:
            return None, (
                f"draft.treadling has {len(treadling)} entries; expected {rows} picks"
            )
        derived: list[tuple[int, ...]] = []
        for pick, treadle in enumerate(treadling):
            if treadle not in tie_up:
                return None, (
                    f"draft.treadling[{pick}] references unknown treadle {treadle}"
                )
            derived.append(tie_up[treadle])
        return ResolvedLiftPlan(tuple(derived), "treadle_tie_up"), None
    plan, plan_error = lift_plan_from_draft(draft)
    if plan is None:
        return None, plan_error
    return ResolvedLiftPlan(plan, "direct_lift_plan"), None


def empty_lift_picks(plan: Sequence[Sequence[int]]) -> tuple[int, ...]:
    return tuple(pick for pick, shafts in enumerate(plan) if not shafts)


__all__ = [
    "Reconstruction",
    "ResolvedLiftPlan",
    "draft_document",
    "empty_lift_picks",
    "int_sequence",
    "lift_plan_from_draft",
    "lift_plan_value",
    "non_negative_int",
    "positive_int",
    "profile_from_draft",
    "reconstruct",
    "resolved_lift_plan",
    "shaft_count_from_draft",
    "threading_from_draft",
    "tie_up_from_draft",
    "tie_up_value",
    "treadle_count_from_draft",
    "treadle_realization_used",
    "treadling_from_draft",
]
