"""Small value types shared by pattern generators and the registry."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from weave_domain.floats import FloatStats
from weave_domain.repeat import Repeat

from weave_patterns.artifact import (
    DOMAIN_REVIEW_STATUS,
    PATTERN_GENERATOR_VERSION,
    Frozen,
    freeze_data,
    thaw_data,
)


@dataclass(frozen=True, slots=True)
class SupportResult:
    supported: bool
    reason: str | None = None


@dataclass(frozen=True, slots=True)
class StructureMetadata:
    family: str
    variant: str | None
    generator_version: str
    parameters: Mapping[str, Frozen]
    declared_repeat: Repeat
    dimensions: Repeat
    fundamental_repeat: Repeat
    distinct_column_signatures: int
    distinct_lift_sets: int
    estimated_shafts: int
    estimated_treadles: int
    max_linear: FloatStats
    max_cyclic: FloatStats
    warnings: tuple[str, ...]
    limitations: tuple[str, ...]
    convention_notes: tuple[str, ...]
    domain_review_status: str = DOMAIN_REVIEW_STATUS

    def __post_init__(self) -> None:
        frozen = freeze_data(self.parameters)
        if not isinstance(frozen, Mapping):
            raise TypeError("parameters must be a mapping")
        object.__setattr__(self, "parameters", frozen)
        object.__setattr__(self, "warnings", tuple(self.warnings))
        object.__setattr__(self, "limitations", tuple(self.limitations))
        object.__setattr__(
            self, "convention_notes", tuple(self.convention_notes)
        )

    def to_document(self) -> dict[str, Any]:
        return {
            "family": self.family,
            "variant": self.variant,
            "generator_version": self.generator_version,
            "parameters": thaw_data(self.parameters),
            "declared_repeat": self.declared_repeat.as_dict(),
            "dimensions": self.dimensions.as_dict(),
            "fundamental_repeat": self.fundamental_repeat.as_dict(),
            "distinct_column_signatures": self.distinct_column_signatures,
            "distinct_lift_sets": self.distinct_lift_sets,
            "estimated_shafts": self.estimated_shafts,
            "estimated_treadles": self.estimated_treadles,
            "max_linear": {
                "warp": self.max_linear.warp,
                "weft": self.max_linear.weft,
            },
            "max_cyclic": {
                "warp": self.max_cyclic.warp,
                "weft": self.max_cyclic.weft,
            },
            "warnings": list(self.warnings),
            "limitations": list(self.limitations),
            "convention_notes": list(self.convention_notes),
            "domain_review_status": self.domain_review_status,
        }


def parameters_document(parameters: dict[str, Frozen]) -> dict[str, Any]:
    return {key: thaw_data(value) for key, value in sorted(parameters.items())}


__all__ = [
    "PATTERN_GENERATOR_VERSION",
    "StructureMetadata",
    "SupportResult",
    "parameters_document",
]
