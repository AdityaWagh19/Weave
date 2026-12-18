"""One-treadle-per-pick treadle realization (P4 T4.4, D-05)."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from types import MappingProxyType

type TieUpMap = Mapping[str, tuple[int, ...]]


@dataclass(frozen=True, slots=True)
class TreadleRealization:
    """Distinct lift sets mapped to treadles in first-occurrence order."""

    tie_up: TieUpMap
    treadling: tuple[int, ...]

    @property
    def treadle_count(self) -> int:
        return len(self.tie_up)

    @property
    def distinct_lift_sets(self) -> int:
        return len(self.tie_up)


def canonical_lift_set(shafts: Sequence[int]) -> tuple[int, ...]:
    """Return sorted unique shaft IDs for set comparison."""
    return tuple(sorted(set(shafts)))


def distinct_lift_sets(
    lift_plan: Sequence[Sequence[int]],
) -> tuple[tuple[int, ...], ...]:
    """Return distinct lift sets in first-occurrence pick order."""
    seen: dict[tuple[int, ...], None] = {}
    for lift_set in lift_plan:
        seen.setdefault(canonical_lift_set(lift_set), None)
    return tuple(seen)


def realize_treadles(lift_plan: Sequence[Sequence[int]]) -> TreadleRealization:
    """Assign one treadle per distinct lift set (first occurrence order).

    R1 assumes one treadle activation per pick. Distinct lift sets are never
    merged; each tie-up maps a treadle ID to the canonical sorted shaft set.
    """
    order: list[tuple[int, ...]] = []
    ids: dict[tuple[int, ...], int] = {}
    treadling: list[int] = []
    for lift_set in lift_plan:
        canonical = canonical_lift_set(lift_set)
        if canonical not in ids:
            treadle_id = len(order) + 1
            ids[canonical] = treadle_id
            order.append(canonical)
        treadling.append(ids[canonical])
    tie_up: dict[str, tuple[int, ...]] = {
        str(index + 1): lift_set for index, lift_set in enumerate(order)
    }
    return TreadleRealization(
        tie_up=MappingProxyType(tie_up),
        treadling=tuple(treadling),
    )


__all__ = [
    "TieUpMap",
    "TreadleRealization",
    "canonical_lift_set",
    "distinct_lift_sets",
    "realize_treadles",
]
