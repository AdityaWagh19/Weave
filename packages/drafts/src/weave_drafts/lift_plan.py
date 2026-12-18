"""Canonical direct lift plan construction (P4 T4.3)."""

from __future__ import annotations

from dataclasses import dataclass

from weave_drafts.threading import ShaftGrouping


@dataclass(frozen=True, slots=True)
class LiftPlan:
    """Canonical per-pick lift sets and empty-lift diagnostics."""

    plan: tuple[tuple[int, ...], ...]
    empty_picks: tuple[int, ...]

    @property
    def pick_count(self) -> int:
        return len(self.plan)

    @property
    def has_empty_lift(self) -> bool:
        return bool(self.empty_picks)


def build_lift_plan(grouping: ShaftGrouping, rows: int) -> LiftPlan:
    """Build the direct lift plan from shaft signatures.

    For pick ``j``, every shaft (including every heddle-capacity split shaft)
    whose signature has ``1`` at ``j`` is raised. Shaft IDs are serialized in
    strictly ascending order as a canonical set representation.
    """
    if rows < 1:
        raise ValueError("rows must be a positive integer")
    for group in grouping.groups:
        if len(group.signature) != rows:
            raise ValueError(
                f"shaft {group.shaft_id} signature length {len(group.signature)} "
                f"does not match {rows} picks"
            )

    plan: list[tuple[int, ...]] = []
    empty: list[int] = []
    for pick in range(rows):
        raised = tuple(
            group.shaft_id
            for group in grouping.groups
            if group.signature[pick] == "1"
        )
        # group order is shaft ID order, but sort explicitly for contract clarity.
        canonical = tuple(sorted(raised))
        if not canonical:
            empty.append(pick)
        plan.append(canonical)
    return LiftPlan(plan=tuple(plan), empty_picks=tuple(empty))


__all__ = ["LiftPlan", "build_lift_plan"]
