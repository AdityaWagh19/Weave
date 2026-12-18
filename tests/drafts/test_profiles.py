from __future__ import annotations

from collections.abc import Mapping

import pytest
from _helpers import (
    make_pattern,
    make_profile,
    satin5_pattern,
    satin8_pattern,
    synthetic_pattern,
    twill_pattern,
)
from weave_domain import LoomProfile
from weave_domain.diagnostics import ErrorCode
from weave_drafts import (
    AUTO_PROFILE,
    DEFAULT_PROFILE_ID,
    DOMAIN_REVIEW_STATUS,
    DRAFT_ALGORITHM,
    DRAFT_ALGORITHM_VERSION,
    DRAFT_COMPILER_VERSION,
    DRAFT_SCHEMA_VERSION,
    PROFILE_VERSION,
    SEEDED_PROFILE_IDS,
    SEEDED_PROFILES,
    DraftCapabilityError,
    DraftOptions,
    DraftProfileError,
    ReedMetadata,
    auto_select_profile,
    get_profile,
    parse_profile_document,
    resolve_explicit_profile,
    resolve_profile,
)


def test_seeded_profiles_are_versioned_bounded_and_complete() -> None:
    assert SEEDED_PROFILE_IDS == ("dobby-16", "dobby-4", "dobby-8", "r1-default")
    assert DEFAULT_PROFILE_ID == "r1-default"
    assert PROFILE_VERSION == "1.0"
    assert set(SEEDED_PROFILES) == set(SEEDED_PROFILE_IDS)
    expected_bounds = {
        "r1-default": (2, 24, 0, 24),
        "dobby-4": (2, 4, 0, 4),
        "dobby-8": (2, 8, 0, 8),
        "dobby-16": (2, 16, 0, 16),
    }
    for profile_id, (min_s, max_s, min_t, max_t) in expected_bounds.items():
        profile = SEEDED_PROFILES[profile_id]
        assert profile.profile_id == profile_id
        assert profile.profile_version == "1.0"
        assert profile.loom_type == "dobby"
        assert (profile.min_shafts, profile.max_shafts) == (min_s, max_s)
        assert (profile.min_treadles, profile.max_treadles) == (min_t, max_t)
        assert profile.max_picks == 4096
        assert (profile.max_repeat_warp, profile.max_repeat_weft) == (256, 256)
        assert profile.supports_direct_lift_plan
        assert profile.supports_treadle_tie_up
        assert profile.supports_empty_lift_sets is False
        assert profile.heddle_capacity is None
        assert profile.reed_width_mm is None
        assert profile.supported_operations == (
            "direct_lift_plan",
            "treadle_tie_up",
        )
        document = profile.to_document()
        assert document["profile_id"] == profile_id
        assert document["supported_operations"] == [
            "direct_lift_plan",
            "treadle_tie_up",
        ]
        assert profile.content_hash() == profile.content_hash()
        assert len(profile.content_hash()) == 64
        restored = LoomProfile.from_document(document)
        assert restored == profile
        assert restored.content_hash() == profile.content_hash()


def test_get_profile_and_resolution_errors() -> None:
    assert get_profile("dobby-4") is SEEDED_PROFILES["dobby-4"]
    with pytest.raises(DraftProfileError) as excinfo:
        get_profile("dobby-99")
    error = excinfo.value
    assert error.code == ErrorCode.DRAFT_UNKNOWN_PROFILE
    assert error.actual == "dobby-99"
    assert "dobby-99" in error.message
    assert "r1-default" in error.expected

    with pytest.raises(DraftProfileError) as excinfo:
        resolve_explicit_profile(123)  # type: ignore[arg-type]
    assert excinfo.value.code == ErrorCode.DRAFT_INVALID_PROFILE

    with pytest.raises(DraftProfileError) as excinfo:
        resolve_explicit_profile("not-a-profile")
    assert excinfo.value.code == ErrorCode.DRAFT_UNKNOWN_PROFILE


def test_profile_document_parsing_rejects_malformed_and_mismatched_fields() -> None:
    base = SEEDED_PROFILES["dobby-4"].to_document()
    assert parse_profile_document(base) == SEEDED_PROFILES["dobby-4"]

    malformed = [
        {},
        {**base, "max_shafts": 0},
        {**base, "min_shafts": 5},
        {**base, "max_shafts": 25},
        {**base, "max_treadles": 25},
        {**base, "max_picks": 0},
        {**base, "max_picks": 4097},
        {**base, "max_repeat_warp": 0},
        {**base, "max_repeat_weft": 257},
        {**base, "heddle_capacity": 0},
        {**base, "reed_width_mm": -1},
        {**base, "loom_type": "jacqcard"},
        {**base, "supports_direct_lift_plan": False, "supports_treadle_tie_up": False},
        {**base, "supports_empty_lift_sets": "yes"},
        {**base, "unknown": 1},
        {**base, "profile_id": ""},
        {**base, "profile_version": ""},
        {**base, "supported_operations": ["direct_lift_plan"]},
        {key: value for key, value in base.items() if key != "profile_id"},
        ["not", "an", "object"],
    ]
    for document in malformed:
        with pytest.raises(DraftProfileError) as excinfo:
            parse_profile_document(document)  # type: ignore[arg-type]
        assert excinfo.value.code == ErrorCode.DRAFT_INVALID_PROFILE

    direct_only = LoomProfile(
        profile_id="direct-only",
        max_treadles=0,
        supports_treadle_tie_up=False,
        supports_empty_lift_sets=True,
        heddle_capacity=64,
        reed_width_mm=120,
    )
    assert direct_only.supported_operations == ("direct_lift_plan",)
    assert direct_only.supports_empty_lift_sets
    restored = LoomProfile.from_document(direct_only.to_document())
    assert restored == direct_only


def test_auto_profile_selection_is_deterministic_smallest_fit() -> None:
    plain = make_pattern("plain", "plain", {}, repeat_warp=2, repeat_weft=2)
    assert auto_select_profile(plain).profile_id == "dobby-4"
    assert auto_select_profile(plain) is SEEDED_PROFILES["dobby-4"]
    assert auto_select_profile(twill_pattern()).profile_id == "dobby-4"
    assert auto_select_profile(satin5_pattern()).profile_id == "dobby-8"
    assert auto_select_profile(satin8_pattern()).profile_id == "dobby-8"

    profile, selection = resolve_profile(None, twill_pattern())
    assert selection == "auto"
    assert profile.profile_id == "dobby-4"
    profile, selection = resolve_profile(AUTO_PROFILE, twill_pattern())
    assert selection == "auto"
    assert profile.profile_id == "dobby-4"
    explicit, selection = resolve_profile("dobby-8", twill_pattern())
    assert selection == "explicit"
    assert explicit.profile_id == "dobby-8"


def test_auto_profile_selection_finds_larger_seeded_capacity() -> None:
    # 12 distinct column signatures require a 16-shaft seeded profile.
    rows = tuple(
        "".join("1" if (end >> bit) & 1 else "0" for end in range(12))
        for bit in range(4)
    )
    pattern = synthetic_pattern(rows)
    assert len(pattern.matrix.distinct_column_signatures()) == 12
    profile = auto_select_profile(pattern)
    assert profile.profile_id == "dobby-16"


def test_auto_profile_selection_shaft_shortage_reports_minimum() -> None:
    # 25 distinct columns exceed the largest seeded profile (24 shafts).
    rows = tuple(
        "".join("1" if (end >> bit) & 1 else "0" for end in range(25))
        for bit in range(5)
    )
    pattern = synthetic_pattern(rows)
    assert len(pattern.matrix.distinct_column_signatures()) == 25
    with pytest.raises(DraftCapabilityError) as excinfo:
        auto_select_profile(pattern)
    error = excinfo.value
    document = error.to_document()
    assert error.code == ErrorCode.DRAFT_CAPABILITY_SHAFTS
    assert error.resource == "shafts"
    assert error.required == 25
    assert error.available == 24
    assert error.required_shafts == 25
    assert error.available_shafts == 24
    assert error.distinct_signatures == 25
    assert document["status"] == "capability_error"
    assert "25" in error.message and "24" in error.message

    single = synthetic_pattern(("1",))
    with pytest.raises(DraftCapabilityError) as excinfo:
        auto_select_profile(single)
    assert excinfo.value.code == ErrorCode.DRAFT_CAPABILITY_SHAFTS
    assert excinfo.value.required == 1
    assert excinfo.value.available == 2


def test_auto_profile_selection_rejects_empty_lifts_and_treadle_shortage() -> None:
    empty_lift = synthetic_pattern(("10", "00"))
    with pytest.raises(DraftCapabilityError) as excinfo:
        auto_select_profile(empty_lift)
    assert excinfo.value.code == ErrorCode.DRAFT_CAPABILITY_EMPTY_LIFT
    assert "empty" in excinfo.value.message.lower()

    # 25 distinct non-empty lift vectors over 5 columns exceed 24 seeded treadles.
    counter_rows = tuple(
        "".join("1" if (value >> bit) & 1 else "0" for bit in range(5))
        for value in range(1, 26)
    )
    counter = synthetic_pattern(counter_rows)
    assert len({counter.matrix.row(pick) for pick in range(25)}) == 25
    with pytest.raises(DraftCapabilityError) as excinfo:
        auto_select_profile(counter)
    assert excinfo.value.code == ErrorCode.DRAFT_CAPABILITY_TREADLES
    assert excinfo.value.required_treadles == 25
    assert excinfo.value.available_treadles == 24


def test_auto_profile_selection_uses_options_for_reed_and_realization() -> None:
    pattern = twill_pattern()
    profile = auto_select_profile(
        pattern,
        options=DraftOptions(
            realization="direct_lift_plan",
            reed=ReedMetadata(reed_width_mm=500),
        ),
    )
    assert isinstance(profile, LoomProfile)
    assert profile.profile_id == "dobby-4"


def test_draft_constants_and_profile_limits() -> None:
    assert DRAFT_SCHEMA_VERSION == "1.0"
    assert DRAFT_COMPILER_VERSION == "0.1.0"
    assert DRAFT_ALGORITHM == "signature-grouping"
    assert DRAFT_ALGORITHM_VERSION == "1.0"
    assert DOMAIN_REVIEW_STATUS == "domain-review-pending"
    profile = make_profile(
        min_shafts=1,
        max_shafts=1,
        max_treadles=0,
        supports_treadle_tie_up=False,
    )
    assert profile.accepts_shafts(1)
    assert not profile.accepts_shafts(2)
    assert profile.accepts_treadles(0)
    assert not profile.accepts_treadles(1)
    assert profile.accepts_repeat(1, 1)
    assert not profile.accepts_repeat(0, 1)
    assert isinstance(profile.to_document(), Mapping)
