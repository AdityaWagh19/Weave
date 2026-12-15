from __future__ import annotations

import pytest
from weave_domain import (
    STRUCTURE_SPECS,
    LoomProfile,
    Registry,
    structure_spec,
)


def test_frozen_registry_matches_d11() -> None:
    assert tuple(sorted(STRUCTURE_SPECS)) == (
        "basket",
        "diamond",
        "herringbone",
        "plain",
        "satin",
        "twill",
    )
    assert STRUCTURE_SPECS["twill"].variants == ("2/2", "2/1", "3/1")
    assert STRUCTURE_SPECS["satin"].variants == ("5-end", "8-end")
    assert STRUCTURE_SPECS["basket"].supports("2/2")
    assert not STRUCTURE_SPECS["basket"].supports("3/3")
    assert structure_spec("rib") is None


def test_loom_profile_defaults_match_q09() -> None:
    profile = LoomProfile()
    assert profile.min_shafts == 2
    assert profile.max_shafts == 24
    assert profile.min_treadles == 0
    assert profile.max_treadles == 24
    assert profile.max_picks == 4096
    assert profile.max_repeat_warp == 256
    assert profile.max_repeat_weft == 256
    assert profile.supports_direct_lift_plan
    assert profile.supports_treadle_tie_up
    assert profile.accepts_shafts(4)
    assert not profile.accepts_shafts(25)
    assert profile.accepts_treadles(0)
    assert not profile.accepts_repeat(257, 2)


def test_loom_profile_rejects_impossible_capabilities() -> None:
    with pytest.raises(ValueError):
        LoomProfile(min_shafts=8, max_shafts=4)
    with pytest.raises(ValueError):
        LoomProfile(heddle_capacity=0)
    with pytest.raises(ValueError):
        LoomProfile(reed_width_mm=0)
    with pytest.raises(ValueError):
        LoomProfile(supports_direct_lift_plan=False, supports_treadle_tie_up=False)


def test_registry_rejects_duplicates_and_unknown_names() -> None:
    registry: Registry[tuple[str, ...]] = Registry("generator")
    registry.register("plain", ("plain",))
    assert registry.names() == ("plain",)
    assert "plain" in registry
    assert registry.get("plain") == ("plain",)
    with pytest.raises(ValueError):
        registry.register("plain", ("plain",))
    with pytest.raises(KeyError):
        registry.get("twill")
