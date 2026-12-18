from __future__ import annotations

import pytest
from _helpers import basket_pattern, plain_pattern, satin5_pattern, twill_pattern
from weave_domain import Matrix
from weave_drafts import (
    DraftConfigError,
    ShaftGroup,
    ShaftGrouping,
    group_by_column_signature,
)


def test_plain_and_twill_grouping_matches_d05() -> None:
    plain = group_by_column_signature(plain_pattern().matrix)
    assert isinstance(plain, ShaftGrouping)
    assert plain.distinct_signatures == ("10", "01")
    assert plain.threading == (1, 2)
    assert plain.shaft_count == 2
    assert plain.heddle_splits == 0
    assert [group.ends for group in plain.groups] == [(0,), (1,)]
    assert all(isinstance(group, ShaftGroup) for group in plain.groups)
    assert [group.shaft_id for group in plain.groups] == [1, 2]
    assert [group.signature_index for group in plain.groups] == [1, 2]
    assert [group.split_index for group in plain.groups] == [1, 1]
    assert [group.split_count for group in plain.groups] == [1, 1]

    twill = group_by_column_signature(twill_pattern().matrix)
    assert twill.distinct_signatures == ("1001", "1100", "0110", "0011")
    assert twill.threading == (1, 2, 3, 4)
    assert twill.shaft_count == 4
    assert [group.to_document() for group in twill.groups] == [
        {
            "shaft_id": 1,
            "signature": "1001",
            "signature_index": 1,
            "ends": [0],
            "split_index": 1,
            "split_count": 1,
        },
        {
            "shaft_id": 2,
            "signature": "1100",
            "signature_index": 2,
            "ends": [1],
            "split_index": 1,
            "split_count": 1,
        },
        {
            "shaft_id": 3,
            "signature": "0110",
            "signature_index": 3,
            "ends": [2],
            "split_index": 1,
            "split_count": 1,
        },
        {
            "shaft_id": 4,
            "signature": "0011",
            "signature_index": 4,
            "ends": [3],
            "split_index": 1,
            "split_count": 1,
        },
    ]
    assert len(twill.group_documents()) == 4


def test_basket_and_satin_grouping() -> None:
    basket = group_by_column_signature(basket_pattern().matrix)
    assert basket.distinct_signatures == ("1100", "0011")
    assert basket.threading == (1, 1, 2, 2)
    assert basket.shaft_count == 2
    assert [group.ends for group in basket.groups] == [(0, 1), (2, 3)]

    satin = group_by_column_signature(satin5_pattern().matrix)
    assert satin.shaft_count == 5
    assert satin.threading == (1, 2, 3, 4, 5)
    assert len(satin.distinct_signatures) == 5
    assert satin.heddle_splits == 0


def test_grouping_preserves_first_occurrence_order_not_sorted_signature() -> None:
    matrix = Matrix.from_rows(("0110", "0101"))
    grouping = group_by_column_signature(matrix)
    # Signatures by first end occurrence:
    # end0: 00, end1: 11, end2: 10, end3: 01
    assert grouping.distinct_signatures == ("00", "11", "10", "01")
    assert grouping.threading == (1, 2, 3, 4)


def test_heddle_capacity_splits_groups_deterministically() -> None:
    basket = group_by_column_signature(basket_pattern().matrix, heddle_capacity=1)
    assert basket.distinct_signatures == ("1100", "0011")
    assert basket.shaft_count == 4
    assert basket.heddle_splits == 2
    assert basket.threading == (1, 2, 3, 4)
    assert [group.ends for group in basket.groups] == [(0,), (1,), (2,), (3,)]
    assert [group.signature for group in basket.groups] == [
        "1100",
        "1100",
        "0011",
        "0011",
    ]
    assert [group.shaft_id for group in basket.groups] == [1, 2, 3, 4]
    assert [group.split_index for group in basket.groups] == [1, 2, 1, 2]
    assert [group.split_count for group in basket.groups] == [2, 2, 2, 2]

    # Chunks of capacity 3 over a 4-member group: 3 + 1.
    split = group_by_column_signature(basket_pattern().matrix, heddle_capacity=3)
    assert split.shaft_count == 2
    assert split.threading == (1, 1, 2, 2)
    assert split.heddle_splits == 0


def test_heddle_capacity_chunks_multiple_groups_in_end_order() -> None:
    matrix = Matrix.from_rows(("10101", "10101"))
    grouping = group_by_column_signature(matrix, heddle_capacity=2)
    # signatures: end0 "11", end1 "00", end2 "11", end3 "00", end4 "11"
    # group "11" ends [0,2,4] -> chunks [0,2], [4]; group "00" ends [1,3] -> [1,3]
    assert grouping.distinct_signatures == ("11", "00")
    assert [group.ends for group in grouping.groups] == [(0, 2), (4,), (1, 3)]
    assert grouping.threading == (1, 3, 1, 3, 2)
    assert grouping.shaft_count == 3
    assert grouping.heddle_splits == 1


def test_invalid_heddle_capacity_rejected() -> None:
    matrix = plain_pattern().matrix
    for invalid in (0, -1, True, 1.5):
        with pytest.raises(DraftConfigError):
            group_by_column_signature(matrix, heddle_capacity=invalid)  # type: ignore[arg-type]
