from __future__ import annotations

from collections.abc import Mapping

from weave_domain import Repeat
from weave_drafts import DraftArtifact, DraftOptions, ReedMetadata, generate_draft
from weave_patterns import PatternArtifact, resolve_generator


def make_pattern(
    family: str = "twill",
    variant: str | None = "2/2",
    params: Mapping[str, object] | None = None,
    *,
    repeat: tuple[int, int] = (4, 4),
    dimensions: tuple[int, int] | None = None,
) -> PatternArtifact:
    values = dict(params or {})
    generator = resolve_generator(family, variant, values)
    declared = Repeat(warp=repeat[0], weft=repeat[1])
    dims = dimensions or repeat
    generated = Repeat(warp=dims[0], weft=dims[1])
    return generator.generate(values, declared, generated)


def make_draft(
    family: str = "twill",
    variant: str | None = "2/2",
    params: Mapping[str, object] | None = None,
    *,
    repeat: tuple[int, int] = (4, 4),
    dimensions: tuple[int, int] | None = None,
    realization: str = "auto",
    reed: ReedMetadata | None = None,
) -> DraftArtifact:
    pattern = make_pattern(
        family, variant, params, repeat=repeat, dimensions=dimensions
    )
    options = DraftOptions(
        realization=realization,
        reed=reed,
    )
    return generate_draft(pattern, options=options).draft


def twill_draft() -> DraftArtifact:
    return make_draft()


def plain_draft() -> DraftArtifact:
    return make_draft("plain", "plain", repeat=(2, 2))


def long_twill_draft(picks: int = 100) -> DraftArtifact:
    return make_draft(
        "twill",
        "2/2",
        repeat=(4, 4),
        dimensions=(picks, picks),
    )
