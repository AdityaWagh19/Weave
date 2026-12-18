from __future__ import annotations

from collections.abc import Mapping

import pytest
from _helpers import (
    basket_pattern,
    diamond_pattern,
    herringbone_pattern,
    make_profile,
    plain_pattern,
    satin5_pattern,
    synthetic_pattern,
    twill_pattern,
)
from weave_domain.diagnostics import ErrorCode, Stage
from weave_drafts import (
    DRAFT_ALGORITHM,
    DraftArtifact,
    DraftCapabilityError,
    DraftConfigError,
    DraftError,
    DraftOptions,
    DraftProfileError,
    ReedMetadata,
    build_draft,
    generate_draft,
)


def _reconstruct(draft: DraftArtifact) -> tuple[str, ...]:
    threading = draft.threading
    rows = []
    for lift_set in draft.lift_plan:
        raised = set(lift_set)
        rows.append(
            "".join("1" if shaft in raised else "0" for shaft in threading)
        )
    return tuple(rows)


def test_golden_structure_drafts_are_deterministic_and_reconstruct() -> None:
    plain = generate_draft(plain_pattern(), "dobby-4")
    assert plain.ok
    assert plain.draft.profile_id == "dobby-4"
    assert plain.draft.profile_selection == "explicit"
    assert plain.draft.shaft_count == 2
    assert plain.draft.treadle_count == 2
    assert plain.draft.threading == (1, 2)
    assert plain.draft.lift_plan == ((1,), (2,))
    assert dict(plain.draft.tie_up or {}) == {"1": (1,), "2": (2,)}
    assert plain.draft.treadling == (1, 2)
    assert plain.draft.realization == "direct_lift_plan+treadle_tie_up"
    assert _reconstruct(plain.draft) == plain_pattern().matrix.to_rows()

    twill = generate_draft(twill_pattern(), "dobby-4")
    assert twill.ok
    assert twill.draft.shaft_count == 4
    assert twill.draft.treadle_count == 4
    assert twill.draft.threading == (1, 2, 3, 4)
    assert twill.draft.lift_plan == ((1, 2), (2, 3), (3, 4), (1, 4))
    assert dict(twill.draft.tie_up or {}) == {
        "1": (1, 2),
        "2": (2, 3),
        "3": (3, 4),
        "4": (1, 4),
    }
    assert twill.draft.treadling == (1, 2, 3, 4)
    assert _reconstruct(twill.draft) == (
        "1100",
        "0110",
        "0011",
        "1001",
    )

    basket = generate_draft(basket_pattern(), "dobby-4")
    assert basket.ok
    assert basket.draft.shaft_count == 2
    assert basket.draft.treadle_count == 2
    assert basket.draft.threading == (1, 1, 2, 2)
    assert basket.draft.lift_plan == ((1,), (1,), (2,), (2,))
    assert dict(basket.draft.tie_up or {}) == {"1": (1,), "2": (2,)}
    assert basket.draft.treadling == (1, 1, 2, 2)
    assert _reconstruct(basket.draft) == ("1100", "1100", "0011", "0011")

    satin = generate_draft(satin5_pattern(), "dobby-8")
    assert satin.ok
    assert satin.draft.shaft_count == 5
    assert satin.draft.treadle_count == 5
    assert satin.draft.threading == (1, 2, 3, 4, 5)
    assert satin.draft.lift_plan == (
        (2, 3, 4, 5),
        (1, 2, 4, 5),
        (1, 2, 3, 4),
        (1, 3, 4, 5),
        (1, 2, 3, 5),
    )
    assert satin.draft.treadling == (1, 2, 3, 4, 5)
    assert _reconstruct(satin.draft) == satin5_pattern().matrix.to_rows()


def test_twill_8x8_expansion_uses_same_shafts_and_treadles() -> None:
    expanded = generate_draft(twill_pattern(8, 8))
    assert expanded.ok
    assert expanded.draft.profile_id == "dobby-4"
    assert expanded.draft.profile_selection == "auto"
    assert expanded.draft.shaft_count == 4
    assert expanded.draft.treadle_count == 4
    assert expanded.draft.threading == (1, 2, 3, 4, 1, 2, 3, 4)
    assert expanded.draft.treadling == (1, 2, 3, 4, 1, 2, 3, 4)
    assert expanded.draft.lift_plan == (
        (1, 2),
        (2, 3),
        (3, 4),
        (1, 4),
        (1, 2),
        (2, 3),
        (3, 4),
        (1, 4),
    )
    assert _reconstruct(expanded.draft) == twill_pattern(8, 8).matrix.to_rows()


def test_diamond_and_herringbone_drafts_fit_auto_profile() -> None:
    diamond = generate_draft(diamond_pattern())
    assert diamond.ok
    assert diamond.draft.profile_id == "dobby-4"
    assert diamond.draft.shaft_count == 4
    assert diamond.draft.treadle_count == 4
    assert _reconstruct(diamond.draft) == diamond_pattern().matrix.to_rows()

    herringbone = generate_draft(herringbone_pattern())
    assert herringbone.ok
    assert herringbone.draft.profile_id == "dobby-4"
    assert herringbone.draft.shaft_count == 4
    assert herringbone.draft.treadle_count == 4
    assert _reconstruct(herringbone.draft) == herringbone_pattern().matrix.to_rows()


def test_draft_generation_is_deterministic_with_identical_bytes_and_hash() -> None:
    pattern = twill_pattern()
    first = generate_draft(pattern, "dobby-4")
    second = generate_draft(pattern, "dobby-4")
    assert first.draft.canonical_json() == second.draft.canonical_json()
    assert first.draft.artifact_hash() == second.draft.artifact_hash()
    assert first.draft.draft_id == second.draft.draft_id
    assert first.verification.report_id == second.verification.report_id
    assert first.verification.report_hash() == second.verification.report_hash()
    assert first.to_document() == second.to_document()

    rebuilt_pattern = twill_pattern()
    assert rebuilt_pattern.artifact_hash() == pattern.artifact_hash()
    third = generate_draft(rebuilt_pattern, "dobby-4")
    assert third.draft.canonical_json() == first.draft.canonical_json()


def test_explicit_profile_selection_and_profile_reference() -> None:
    result = generate_draft(twill_pattern(), "dobby-8")
    draft = result.draft
    assert draft.profile_selection == "explicit"
    assert draft.profile_id == "dobby-8"
    assert draft.profile_version == "1.0"
    document = draft.to_document()
    assert document["loom_profile_ref"] == {
        "profile_id": "dobby-8",
        "profile_version": "1.0",
        "profile_hash": draft.profile_hash,
    }
    assert document["loom_profile"]["max_shafts"] == 8
    assert document["loom_profile"]["max_treadles"] == 8
    assert (
        document["provenance"]["loom_profile_ref"]["profile_hash"]  # type: ignore[index]
        == draft.profile_hash
    )
    assert (
        document["provenance"]["loom_profile_ref"]["profile_id"]  # type: ignore[index]
        == "dobby-8"
    )


def test_provenance_links_groups_profile_and_pick_rows() -> None:
    pattern = twill_pattern()
    result = generate_draft(pattern)
    document = result.draft.to_document()
    provenance = document["provenance"]
    assert provenance["algorithm"] == DRAFT_ALGORITHM
    assert provenance["profile_selection"] == "auto"
    assert provenance["realization"] == "direct_lift_plan+treadle_tie_up"
    assert provenance["pattern"] == {
        "pattern_id": pattern.pattern_id,
        "pattern_hash": pattern.artifact_hash(),
    }
    assert provenance["loom_profile_ref"]["profile_id"] == "dobby-4"
    assert provenance["distinct_signatures"] == ["1001", "1100", "0110", "0011"]
    assert provenance["distinct_signature_count"] == 4
    assert provenance["group_count"] == 4
    assert provenance["shaft_count"] == 4
    assert provenance["treadle_count"] == 4
    assert provenance["heddle_splits"] == 0
    assert provenance["heddle_capacity"] is None
    assert provenance["domain_review_status"] == "domain-review-pending"
    assert provenance["warnings"] == []
    assert [group["shaft_id"] for group in provenance["groups"]] == [1, 2, 3, 4]
    assert [group["ends"] for group in provenance["groups"]] == [[0], [1], [2], [3]]
    picks = provenance["picks"]
    assert len(picks) == 4
    for pick, record in enumerate(picks):
        assert record["pick"] == pick
        assert record["source_pick"] == pick
        assert record["source_row"] == list(pattern.matrix.row(pick))
        assert record["lift_set"] == list(result.draft.lift_plan[pick])
        assert record["treadle"] == result.draft.treadling[pick]
    assert provenance["versions"] == {
        "compiler": "0.1.0",
        "schema": "1.0",
        "algorithm": "1.0",
    }


def test_direct_lift_plan_realization_is_distinct_from_treadle_realization() -> None:
    result = generate_draft(
        twill_pattern(),
        "dobby-4",
        options=DraftOptions(realization="direct_lift_plan"),
    )
    draft = result.draft
    assert result.ok
    assert draft.realization == "direct_lift_plan"
    assert draft.tie_up is None
    assert draft.treadling is None
    assert draft.treadle_count == 0
    assert draft.to_document()["tie_up"] is None
    assert draft.to_document()["treadling"] is None
    assert draft.to_document()["realization"] == "direct_lift_plan"
    assert draft.lift_plan == ((1, 2), (2, 3), (3, 4), (1, 4))
    assert _reconstruct(draft) == twill_pattern().matrix.to_rows()


def test_auto_falls_back_to_direct_when_treadle_capacity_is_limited() -> None:
    profile = make_profile(
        "limited-treadles",
        min_shafts=2,
        max_shafts=8,
        min_treadles=0,
        max_treadles=2,
    )
    result = generate_draft(twill_pattern(), profile)
    draft = result.draft
    assert result.ok
    assert draft.profile_id == "limited-treadles"
    assert draft.realization == "direct_lift_plan"
    assert draft.tie_up is None
    assert draft.treadling is None
    assert draft.treadle_count == 0
    assert draft.warnings
    assert "direct_lift_plan" in draft.warnings[0]
    assert draft.to_document()["provenance"]["warnings"] == list(draft.warnings)
    assert _reconstruct(draft) == twill_pattern().matrix.to_rows()


def test_treadle_option_requires_one_treadle_per_distinct_lift_set() -> None:
    profile = make_profile(
        "limited-treadles",
        min_shafts=2,
        max_shafts=8,
        min_treadles=0,
        max_treadles=2,
    )
    with pytest.raises(DraftCapabilityError) as excinfo:
        generate_draft(
            twill_pattern(),
            profile,
            options=DraftOptions(realization="treadle_tie_up"),
        )
    error = excinfo.value
    assert error.code == ErrorCode.DRAFT_CAPABILITY_TREADLES
    assert error.resource == "treadles"
    assert error.required == 4
    assert error.available == 2
    assert error.required_treadles == 4
    assert error.available_treadles == 2
    assert error.profile_id == "limited-treadles"
    assert "one treadle per pick" in error.message


def test_heddle_capacity_splits_groups_and_is_enforced() -> None:
    profile = make_profile(
        "small-heddles",
        min_shafts=2,
        max_shafts=4,
        min_treadles=0,
        max_treadles=4,
        heddle_capacity=1,
    )
    result = generate_draft(basket_pattern(), profile)
    draft = result.draft
    assert result.ok
    assert draft.shaft_count == 4
    assert draft.treadle_count == 2
    assert draft.threading == (1, 2, 3, 4)
    assert draft.lift_plan == ((1, 2), (1, 2), (3, 4), (3, 4))
    assert dict(draft.tie_up or {}) == {"1": (1, 2), "2": (3, 4)}
    assert draft.treadling == (1, 1, 2, 2)
    assert _reconstruct(draft) == basket_pattern().matrix.to_rows()
    assert any("heddle capacity" in warning for warning in draft.warnings)
    assert draft.to_document()["provenance"]["heddle_splits"] == 2
    assert draft.to_document()["provenance"]["heddle_capacity"] == 1

    too_small = make_profile(
        "too-few-shafts",
        min_shafts=2,
        max_shafts=3,
        min_treadles=0,
        max_treadles=4,
        heddle_capacity=1,
    )
    with pytest.raises(DraftCapabilityError) as excinfo:
        generate_draft(basket_pattern(), too_small)
    error = excinfo.value
    assert error.code == ErrorCode.DRAFT_CAPABILITY_SHAFTS
    assert error.required_shafts == 4
    assert error.available_shafts == 3
    assert error.distinct_signatures == 2
    assert error.required == 4
    assert error.available == 3
    assert error.details["heddle_splits"] == 2  # type: ignore[index]
    assert "heddle" in error.message


def test_shaft_shortage_reports_minimum_without_emitting_draft() -> None:
    two_shafts = make_profile(
        "two-shaft",
        min_shafts=2,
        max_shafts=2,
        min_treadles=0,
        max_treadles=2,
    )
    with pytest.raises(DraftCapabilityError) as excinfo:
        generate_draft(twill_pattern(), two_shafts)
    error = excinfo.value
    assert error.code == ErrorCode.DRAFT_CAPABILITY_SHAFTS
    assert error.resource == "shafts"
    assert error.required == 4
    assert error.available == 2
    assert error.required_shafts == 4
    assert error.available_shafts == 2
    assert error.distinct_signatures == 4
    assert error.signature_count == 4
    assert error.profile_id == "two-shaft"
    assert "4" in error.message and "2" in error.message
    diagnostic = error.to_diagnostic()
    assert diagnostic.code == ErrorCode.DRAFT_CAPABILITY_SHAFTS
    assert diagnostic.stage == Stage.CAPABILITY
    document = error.to_document()
    assert document["status"] == "capability_error"
    assert document["code"] == "DRAFT_CAPABILITY_SHAFTS"
    assert document["required"] == 4
    assert document["available"] == 2
    assert document["expected"] == ["2..2 shafts"]
    assert document["details"]["distinct_signatures"] == 4  # type: ignore[index]


def test_profile_mechanism_mismatches_return_capability_errors() -> None:
    direct_only = make_profile(
        "direct-only-loom",
        min_shafts=2,
        max_shafts=8,
        min_treadles=0,
        max_treadles=0,
        supports_direct_lift_plan=True,
        supports_treadle_tie_up=False,
    )
    with pytest.raises(DraftCapabilityError) as excinfo:
        generate_draft(
            twill_pattern(),
            direct_only,
            options=DraftOptions(realization="treadle_tie_up"),
        )
    error = excinfo.value
    assert error.code == ErrorCode.DRAFT_CAPABILITY_MECHANISM
    assert error.resource == "mechanism"
    assert "treadle_tie_up" in error.message

    treadle_only = make_profile(
        "treadle-only-loom",
        min_shafts=2,
        max_shafts=8,
        min_treadles=0,
        max_treadles=8,
        supports_direct_lift_plan=False,
        supports_treadle_tie_up=True,
    )
    with pytest.raises(DraftCapabilityError) as excinfo:
        generate_draft(
            twill_pattern(),
            treadle_only,
            options=DraftOptions(realization="direct_lift_plan"),
        )
    assert excinfo.value.code == ErrorCode.DRAFT_CAPABILITY_MECHANISM
    assert excinfo.value.resource == "mechanism"

    # Auto on a treadle-only profile realizes the treadles instead of failing.
    auto_result = generate_draft(twill_pattern(), treadle_only)
    assert auto_result.ok
    assert auto_result.draft.realization == "direct_lift_plan+treadle_tie_up"
    assert auto_result.draft.tie_up is not None


def test_reed_width_limits_and_metadata() -> None:
    limited = make_profile(
        "limited-reed",
        min_shafts=2,
        max_shafts=8,
        min_treadles=0,
        max_treadles=8,
        reed_width_mm=100,
    )
    with pytest.raises(DraftCapabilityError) as excinfo:
        generate_draft(
            twill_pattern(),
            limited,
            options=DraftOptions(reed=ReedMetadata(reed_width_mm=120)),
        )
    error = excinfo.value
    assert error.code == ErrorCode.DRAFT_CAPABILITY_REED_WIDTH
    assert error.resource == "reed_width_mm"
    assert error.required == 120
    assert error.available == 100
    assert "120" in error.message and "100" in error.message

    ok_result = generate_draft(
        twill_pattern(),
        limited,
        options=DraftOptions(reed={"reed_width_mm": 80, "beat_up_enabled": False}),
    )
    assert ok_result.ok
    assert ok_result.draft.to_document()["reed"] == {
        "beat_up_enabled": False,
        "pick_progression": "sequential",
        "reed_width_mm": 80,
    }
    assert ok_result.draft.to_document()["provenance"]["realization"] == (
        "direct_lift_plan+treadle_tie_up"
    )

    # The profile has no configured reed limit: any positive width is accepted.
    unrestricted = generate_draft(
        twill_pattern(),
        make_profile("unlimited-reed", min_shafts=2, max_shafts=8, max_treadles=8),
        options=DraftOptions(reed=ReedMetadata(reed_width_mm=5000)),
    )
    assert unrestricted.ok
    assert unrestricted.draft.to_document()["reed"]["reed_width_mm"] == 5000


def test_max_picks_repeat_and_empty_lift_capabilities() -> None:
    short = make_profile(
        "short-loom",
        min_shafts=2,
        max_shafts=8,
        min_treadles=0,
        max_treadles=8,
        max_picks=2,
    )
    with pytest.raises(DraftCapabilityError) as excinfo:
        generate_draft(twill_pattern(), short)
    error = excinfo.value
    assert error.code == ErrorCode.DRAFT_CAPABILITY_MAX_PICKS
    assert error.resource == "max_picks"
    assert error.required == 4
    assert error.available == 2

    narrow = make_profile(
        "narrow-loom",
        min_shafts=2,
        max_shafts=8,
        min_treadles=0,
        max_treadles=8,
        max_repeat_warp=2,
    )
    with pytest.raises(DraftCapabilityError) as excinfo:
        generate_draft(twill_pattern(), narrow)
    error = excinfo.value
    assert error.code == ErrorCode.DRAFT_CAPABILITY_REPEAT
    assert error.resource == "repeat"
    assert error.required == 4
    assert error.available == 2
    assert error.details["dimensions"] == {"warp": 4, "weft": 4}  # type: ignore[index]

    empty_pattern = synthetic_pattern(("10", "00"))
    no_empty = make_profile(
        "no-empty-lifts",
        min_shafts=2,
        max_shafts=4,
        min_treadles=0,
        max_treadles=4,
        supports_empty_lift_sets=False,
    )
    with pytest.raises(DraftCapabilityError) as excinfo:
        generate_draft(empty_pattern, no_empty)
    error = excinfo.value
    assert error.code == ErrorCode.DRAFT_CAPABILITY_EMPTY_LIFT
    assert error.resource == "empty_lift_sets"
    assert error.details["empty_picks"] == (1,)  # type: ignore[index]
    assert error.details["empty_pick_count"] == 1  # type: ignore[index]
    assert error.to_document()["details"]["empty_picks"] == [1]  # type: ignore[index]

    allows_empty = make_profile(
        "empty-lift-loom",
        min_shafts=2,
        max_shafts=4,
        min_treadles=0,
        max_treadles=4,
        supports_empty_lift_sets=True,
    )
    result = generate_draft(empty_pattern, allows_empty)
    assert result.ok
    assert result.draft.lift_plan == ((1,), ())
    assert result.draft.treadling == (1, 2)
    assert dict(result.draft.tie_up or {}) == {"1": (1,), "2": ()}
    assert _reconstruct(result.draft) == ("10", "00")


def test_auto_profile_failure_for_too_many_shafts() -> None:
    rows = tuple(
        "".join("1" if (end >> bit) & 1 else "0" for end in range(25))
        for bit in range(5)
    )
    pattern = synthetic_pattern(rows)
    with pytest.raises(DraftCapabilityError) as excinfo:
        generate_draft(pattern)
    error = excinfo.value
    assert error.code == ErrorCode.DRAFT_CAPABILITY_SHAFTS
    assert error.required == 25
    assert error.available == 24
    assert error.profile_id == "auto"


def test_profile_option_and_artifact_input_errors() -> None:
    with pytest.raises(DraftProfileError) as excinfo:
        generate_draft(twill_pattern(), "does-not-exist")
    assert excinfo.value.code == ErrorCode.DRAFT_UNKNOWN_PROFILE

    with pytest.raises(DraftConfigError):
        DraftOptions(realization="simultaneous_treadles")
    with pytest.raises(DraftConfigError):
        DraftOptions(reed={"unknown": 1})  # type: ignore[arg-type]
    with pytest.raises(DraftConfigError):
        DraftOptions(reed="not-reed")  # type: ignore[arg-type]
    with pytest.raises(DraftConfigError):
        generate_draft(twill_pattern(), "dobby-4", options="not-options")  # type: ignore[arg-type]
    with pytest.raises(DraftError) as excinfo:
        generate_draft("not-a-pattern", "dobby-4")  # type: ignore[arg-type]
    assert excinfo.value.code == ErrorCode.DRAFT_INVALID_ARTIFACT

    # A profile document (not just an object/ID) is accepted and parsed.
    document = make_profile(
        "document-profile",
        min_shafts=2,
        max_shafts=4,
        min_treadles=0,
        max_treadles=4,
    ).to_document()
    result = generate_draft(
        twill_pattern(),
        document,
        options=DraftOptions(realization="direct_lift_plan"),
    )
    assert result.draft.profile_id == "document-profile"
    assert result.draft.profile_selection == "explicit"


def test_build_draft_returns_verified_artifact() -> None:
    artifact = build_draft(twill_pattern(), "dobby-4")
    assert isinstance(artifact, DraftArtifact)
    assert artifact.verify() is True
    result = generate_draft(twill_pattern(), "dobby-4")
    assert artifact == result.draft
    assert isinstance(result.to_document(), Mapping)
