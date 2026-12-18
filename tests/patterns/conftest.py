from __future__ import annotations

import pytest
from weave_domain import Repeat
from weave_patterns import PatternArtifact, YarnMetadata, resolve_generator


@pytest.fixture
def plain_artifact() -> PatternArtifact:
    return resolve_generator("plain").generate({}, Repeat(warp=2, weft=2))


@pytest.fixture
def twill_artifact() -> PatternArtifact:
    yarns = (
        YarnMetadata(
            system="warp",
            material="cotton",
            colours=("blue", "white", "red", "green"),
            colour_repeat=("blue", "white", "red", "green"),
            repeat_sequence=("warp-a", "warp-b", "warp-c", "warp-d"),
            density={"amount": 24, "unit": "ends_per_cm"},
        ),
        YarnMetadata(
            system="weft",
            material="linen",
            colours=("navy", "gold", "grey", "black"),
            colour_repeat=("navy", "gold", "grey", "black"),
            repeat_sequence=("weft-a", "weft-b", "weft-c", "weft-d"),
            density={"amount": 20, "unit": "picks_per_cm"},
        ),
    )
    return resolve_generator("twill", "2/2").generate(
        {}, Repeat(warp=4, weft=4), yarn_systems=yarns
    )
