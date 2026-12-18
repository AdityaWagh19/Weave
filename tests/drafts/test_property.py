from __future__ import annotations

from hypothesis import given, settings
from hypothesis import strategies as st
from weave_domain import Matrix, Repeat
from weave_domain.registry import LoomProfile
from weave_drafts import (
    DraftOptions,
    build_lift_plan,
    distinct_lift_sets,
    generate_draft,
    group_by_column_signature,
    realize_treadles,
)
from weave_patterns import GeneratorInfo, create_artifact


@st.composite
def small_matrices(draw: st.DrawFn) -> Matrix:
    rows = draw(st.integers(min_value=1, max_value=6))
    columns = draw(st.integers(min_value=1, max_value=6))
    cells = draw(
        st.lists(
            st.integers(min_value=0, max_value=1),
            min_size=rows * columns,
            max_size=rows * columns,
        )
    )
    row_strings = tuple(
        "".join(str(value) for value in cells[offset : offset + columns])
        for offset in range(0, rows * columns, columns)
    )
    return Matrix.from_rows(row_strings)


@given(
    matrix=small_matrices(),
    heddle_capacity=st.one_of(st.none(), st.integers(min_value=1, max_value=3)),
)
@settings(max_examples=60, deadline=None)
def test_grouping_lift_and_treadle_invariants(
    matrix: Matrix,
    heddle_capacity: int | None,
) -> None:
    grouping = group_by_column_signature(matrix, heddle_capacity=heddle_capacity)
    assert len(grouping.threading) == matrix.columns
    assert grouping.shaft_count == len(grouping.groups)
    assert grouping.shaft_count == len(
        {group.shaft_id for group in grouping.groups}
    )
    assert len(grouping.distinct_signatures) == len(
        matrix.distinct_column_signatures()
    )
    if heddle_capacity is None:
        assert grouping.shaft_count == len(grouping.distinct_signatures)
        assert grouping.heddle_splits == 0
    else:
        expected_splits = 0
        for signature in matrix.distinct_column_signatures():
            count = sum(
                1
                for end in range(matrix.columns)
                if matrix.column_signature(end) == signature
            )
            expected_splits += (count + heddle_capacity - 1) // heddle_capacity
        assert grouping.shaft_count == expected_splits
        assert grouping.heddle_splits == expected_splits - len(
            grouping.distinct_signatures
        )
    lifted = build_lift_plan(grouping, matrix.rows)
    assert lifted.pick_count == matrix.rows
    assert all(list(lift_set) == sorted(lift_set) for lift_set in lifted.plan)
    reconstructed = tuple(
        "".join(
            "1" if shaft in raise_set else "0"
            for shaft in grouping.threading
        )
        for raise_set in lifted.plan
    )
    assert reconstructed == matrix.to_rows()
    assert len(distinct_lift_sets(lifted.plan)) == len(
        {matrix.row(pick) for pick in range(matrix.rows)}
    )
    realization = realize_treadles(lifted.plan)
    assert realization.treadle_count == len(distinct_lift_sets(lifted.plan))
    assert len(realization.treadling) == matrix.rows
    derived = tuple(
        realization.tie_up[str(treadle)] for treadle in realization.treadling
    )
    assert tuple(tuple(item) for item in derived) == lifted.plan


@given(matrix=small_matrices())
@settings(max_examples=40, deadline=None)
def test_generated_draft_reconstructs_and_hits_count_invariants(
    matrix: Matrix,
) -> None:
    distinct_signatures = len(matrix.distinct_column_signatures())
    distinct_lifts = len({matrix.row(pick) for pick in range(matrix.rows)})
    profile = LoomProfile(
        profile_id="property-profile",
        profile_version="1.0",
        min_shafts=1,
        max_shafts=max(1, distinct_signatures),
        min_treadles=0,
        max_treadles=max(1, distinct_lifts),
        max_picks=max(1, matrix.rows),
        max_repeat_warp=max(1, matrix.columns),
        max_repeat_weft=max(1, matrix.rows),
        supports_direct_lift_plan=True,
        supports_treadle_tie_up=True,
        supports_empty_lift_sets=True,
    )
    pattern = create_artifact(
        matrix=matrix,
        declared_repeat=Repeat(warp=matrix.columns, weft=matrix.rows),
        generator=GeneratorInfo("manual", None),
        parameters={},
    )
    result = generate_draft(pattern, profile, options=DraftOptions(realization="auto"))
    assert result.ok
    draft = result.draft
    assert draft.threading == group_by_column_signature(matrix).threading
    assert draft.shaft_count == distinct_signatures
    assert draft.treadle_count == distinct_lifts
    assert draft.rows == matrix.rows
    assert draft.columns == matrix.columns
    assert draft.lift_plan == build_lift_plan(
        group_by_column_signature(matrix), matrix.rows
    ).plan
    reconstructed = tuple(
        "".join(
            "1" if shaft in set(lift_set) else "0"
            for shaft in draft.threading
        )
        for lift_set in draft.lift_plan
    )
    assert reconstructed == matrix.to_rows()
    assert draft.verify() is True
