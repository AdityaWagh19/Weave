from __future__ import annotations

import pytest
from _helpers import basket_pattern, satin5_pattern, twill_pattern
from weave_drafts import LiftPlan, build_lift_plan, group_by_column_signature


def test_twill_lift_plan_is_ascending_and_matches_signatures() -> None:
    grouping = group_by_column_signature(twill_pattern().matrix)
    plan = build_lift_plan(grouping, 4)
    assert isinstance(plan, LiftPlan)
    assert plan.plan == ((1, 2), (2, 3), (3, 4), (1, 4))
    assert plan.pick_count == 4
    assert plan.empty_picks == ()
    assert not plan.has_empty_lift
    assert all(list(row) == sorted(row) for row in plan.plan)


def test_lift_plan_basket_satin_and_heddle_splits() -> None:
    basket = build_lift_plan(group_by_column_signature(basket_pattern().matrix), 4)
    assert basket.plan == ((1,), (1,), (2,), (2,))
    assert basket.empty_picks == ()

    satin = build_lift_plan(group_by_column_signature(satin5_pattern().matrix), 5)
    assert satin.plan == (
        (2, 3, 4, 5),
        (1, 2, 4, 5),
        (1, 2, 3, 4),
        (1, 3, 4, 5),
        (1, 2, 3, 5),
    )

    split_grouping = group_by_column_signature(
        basket_pattern().matrix, heddle_capacity=1
    )
    split_plan = build_lift_plan(split_grouping, 4)
    # Every split shaft with the same signature is raised together.
    assert split_plan.plan == ((1, 2), (1, 2), (3, 4), (3, 4))
    assert split_plan.empty_picks == ()


def test_lift_plan_detects_empty_picks_and_validates_rows() -> None:
    from _helpers import synthetic_pattern

    pattern = synthetic_pattern(("10", "00", "01"))
    grouping = group_by_column_signature(pattern.matrix)
    plan = build_lift_plan(grouping, 3)
    assert plan.plan == ((1,), (), (2,))
    assert plan.empty_picks == (1,)
    assert plan.has_empty_lift

    with pytest.raises(ValueError):
        build_lift_plan(grouping, 0)
    with pytest.raises(ValueError):
        build_lift_plan(grouping, 2)
