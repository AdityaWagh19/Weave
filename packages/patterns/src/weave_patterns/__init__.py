"""WEAVE deterministic pattern generators, transformations and artifacts (P2)."""

from __future__ import annotations

from weave_patterns.artifact import (
    DOMAIN_REVIEW_STATUS,
    ENCODING,
    PATTERN_GENERATOR_VERSION,
    PATTERN_SCHEMA_VERSION,
    Frozen,
    GeneratorInfo,
    PatternArtifact,
    TransformationStep,
    YarnMetadata,
    create_artifact,
)
from weave_patterns.errors import PatternArtifactError, PatternError
from weave_patterns.generators import (
    SATIN_DEFINITIONS,
    TWILL_DEFINITIONS,
    BasketGenerator,
    DiamondGenerator,
    HerringboneGenerator,
    PatternGenerator,
    PlainGenerator,
    SatinGenerator,
    TwillGenerator,
)
from weave_patterns.limits import DEFAULT_LIMITS, PatternLimits
from weave_patterns.metrics import CONVENTION_NOTES, build_metadata
from weave_patterns.registry import (
    DEFAULT_REGISTRY,
    GeneratorRegistry,
    default_registry,
    generate_pattern,
    resolve_generator,
)
from weave_patterns.transforms import (
    MIRROR_AXES,
    REVERSE_AXES,
    ROTATIONS,
    apply_transform,
    apply_transformations,
    validate_transform,
)
from weave_patterns.types import StructureMetadata, SupportResult

__all__ = [
    "CONVENTION_NOTES",
    "DEFAULT_LIMITS",
    "DEFAULT_REGISTRY",
    "DOMAIN_REVIEW_STATUS",
    "ENCODING",
    "MIRROR_AXES",
    "PATTERN_GENERATOR_VERSION",
    "PATTERN_SCHEMA_VERSION",
    "REVERSE_AXES",
    "ROTATIONS",
    "SATIN_DEFINITIONS",
    "TWILL_DEFINITIONS",
    "BasketGenerator",
    "DiamondGenerator",
    "Frozen",
    "GeneratorInfo",
    "GeneratorRegistry",
    "HerringboneGenerator",
    "PatternArtifact",
    "PatternArtifactError",
    "PatternError",
    "PatternGenerator",
    "PatternLimits",
    "PlainGenerator",
    "SatinGenerator",
    "StructureMetadata",
    "SupportResult",
    "TransformationStep",
    "TwillGenerator",
    "YarnMetadata",
    "apply_transform",
    "apply_transformations",
    "build_metadata",
    "create_artifact",
    "default_registry",
    "generate_pattern",
    "resolve_generator",
    "validate_transform",
]
