"""Deterministic structure metadata and resource hints (P2 T2.7)."""

from __future__ import annotations

from weave_domain.floats import check_floats

from weave_patterns.artifact import (
    DOMAIN_REVIEW_STATUS,
    PatternArtifact,
)
from weave_patterns.types import StructureMetadata

CONVENTION_NOTES = (
    "rows are weft picks (j), columns are warp ends (i), 1 means warp over weft",
    "declared repeat is the design tile; generated dimensions tile it exactly",
    "estimated shafts = distinct column signatures; estimated treadles = distinct lift sets",
)


def build_metadata(
    artifact: PatternArtifact,
    *,
    limitations: tuple[str, ...] = (),
    convention_notes: tuple[str, ...] = CONVENTION_NOTES,
) -> StructureMetadata:
    """Compute deterministic metrics without asserting textile validity."""
    matrix = artifact.matrix
    floats = check_floats(matrix)
    signatures = len(matrix.distinct_column_signatures())
    lift_sets = len({matrix.row(pick) for pick in range(matrix.rows)})
    return StructureMetadata(
        family=artifact.generator.family,
        variant=artifact.generator.variant,
        generator_version=artifact.generator.version,
        parameters=artifact.parameters,
        declared_repeat=artifact.declared_repeat,
        dimensions=artifact.dimensions,
        fundamental_repeat=artifact.fundamental_repeat,
        distinct_column_signatures=signatures,
        distinct_lift_sets=lift_sets,
        estimated_shafts=signatures,
        estimated_treadles=lift_sets,
        max_linear=floats.max_linear,
        max_cyclic=floats.max_cyclic,
        warnings=artifact.warnings,
        limitations=limitations,
        convention_notes=convention_notes,
        domain_review_status=DOMAIN_REVIEW_STATUS,
    )
