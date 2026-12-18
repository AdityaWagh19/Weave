from __future__ import annotations

import pytest
from weave_drafts import (
    TreadleRealization,
    canonical_lift_set,
    distinct_lift_sets,
    realize_treadles,
)


def test_distinct_lift_sets_preserves_first_occurrence() -> None:
    plan = [[2, 1], [1, 2], [3], [3, 3], [], [1, 2]]
    distinct = distinct_lift_sets(plan)
    assert distinct == ((1, 2), (3,), ())
    assert canonical_lift_set([3, 1, 3]) == (1, 3)
    assert canonical_lift_set(()) == ()


def test_realize_treadles_assumes_one_treadle_per_pick() -> None:
    plan = ((1, 2), (2, 3), (3, 4), (1, 4), (1, 2))
    realization = realize_treadles(plan)
    assert isinstance(realization, TreadleRealization)
    assert realization.tie_up == {
        "1": (1, 2),
        "2": (2, 3),
        "3": (3, 4),
        "4": (1, 4),
    }
    assert realization.treadling == (1, 2, 3, 4, 1)
    assert realization.treadle_count == 4
    assert realization.distinct_lift_sets == 4
    with pytest.raises(TypeError):
        realization.tie_up["5"] = (1,)  # type: ignore[index]


def test_realize_treadles_never_merges_distinct_sets() -> None:
    plan = [[1], [2], [1, 2], [1], [2]]
    realization = realize_treadles(plan)
    assert realization.tie_up == {"1": (1,), "2": (2,), "3": (1, 2)}
    assert realization.treadling == (1, 2, 3, 1, 2)
    assert realization.treadle_count == 3
