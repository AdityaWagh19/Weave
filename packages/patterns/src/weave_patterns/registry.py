"""Generator registry and IR-to-pattern orchestration (P2 T2.1)."""

from __future__ import annotations

from collections.abc import Mapping

from weave_compiler import WeaveIR
from weave_domain.diagnostics import ErrorCode
from weave_domain.repeat import Repeat

from weave_patterns.artifact import (
    PatternArtifact,
    TransformationStep,
    YarnMetadata,
)
from weave_patterns.errors import PatternError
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
from weave_patterns.transforms import apply_transformations

_MOVE_TO_SATIN_VARIANT = {move: variant for variant, (_, move) in SATIN_DEFINITIONS.items()}


def _thaw(value: object) -> object:
    if isinstance(value, Mapping):
        return {str(key): _thaw(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_thaw(item) for item in value]
    return value


class GeneratorRegistry:
    """Deterministic family/variant registry for R1 pattern generators."""

    def __init__(self) -> None:
        self._generators: dict[tuple[str, str], PatternGenerator] = {}
        self._variants: dict[str, list[str]] = {}

    def register(self, generator: PatternGenerator) -> None:
        family = generator.family
        variant = generator.variant
        key = (family, variant)
        if key in self._generators:
            raise ValueError(
                f"pattern generator {family!r}/{variant!r} is already registered"
            )
        self._generators[key] = generator
        self._variants.setdefault(family, []).append(variant)

    def families(self) -> tuple[str, ...]:
        return tuple(sorted(self._variants))

    def variants(self, family: str) -> tuple[str, ...]:
        return tuple(sorted(self._variants.get(family, ())))

    def _canonical_variant(
        self,
        family: str,
        variant: str | None,
        params: Mapping[str, object],
    ) -> str:
        registered = self.variants(family)
        if variant is not None:
            if variant not in registered:
                raise PatternError(
                    ErrorCode.PATTERN_UNKNOWN_VARIANT,
                    f"Unsupported {family} variant {variant!r}.",
                    expected=registered,
                    actual=variant,
                )
            return variant
        if len(registered) == 1:
            return registered[0]
        warp_over = params.get("warp_over")
        weft_over = params.get("weft_over")
        if (
            family in ("twill", "diamond", "herringbone")
            and isinstance(warp_over, int)
            and not isinstance(warp_over, bool)
            and isinstance(weft_over, int)
            and not isinstance(weft_over, bool)
        ):
            derived = f"{warp_over}/{weft_over}"
            if derived in registered:
                return derived
        if family == "satin":
            move = params.get("move")
            if isinstance(move, int) and not isinstance(move, bool):
                derived_satin = _MOVE_TO_SATIN_VARIANT.get(move)
                if derived_satin in registered:
                    return derived_satin
        raise PatternError(
            ErrorCode.PATTERN_UNKNOWN_VARIANT,
            f"{family} requires an explicit supported variant.",
            expected=registered,
            actual="missing",
        )

    def resolve(
        self,
        family: str,
        variant: str | None = None,
        params: Mapping[str, object] | None = None,
    ) -> PatternGenerator:
        if family not in self._variants:
            raise PatternError(
                ErrorCode.PATTERN_UNKNOWN_FAMILY,
                f"Unknown structure family {family!r}.",
                expected=tuple(sorted(self._variants)),
                actual=family,
            )
        values = params or {}
        canonical = self._canonical_variant(family, variant, values)
        return self._generators[(family, canonical)]


def default_registry() -> GeneratorRegistry:
    """Build the frozen R1 registry from D-11; unsupported names are absent."""
    registry = GeneratorRegistry()
    registry.register(PlainGenerator())
    registry.register(BasketGenerator())
    for variant in TWILL_DEFINITIONS:
        registry.register(TwillGenerator(variant=variant))
    for variant in SATIN_DEFINITIONS:
        registry.register(SatinGenerator(variant=variant))
    for variant in TWILL_DEFINITIONS:
        registry.register(DiamondGenerator(variant=variant))
    for variant in TWILL_DEFINITIONS:
        registry.register(HerringboneGenerator(variant=variant))
    return registry


DEFAULT_REGISTRY = default_registry()


def resolve_generator(
    family: str,
    variant: str | None = None,
    params: Mapping[str, object] | None = None,
    *,
    registry: GeneratorRegistry = DEFAULT_REGISTRY,
) -> PatternGenerator:
    return registry.resolve(family, variant, params)


def _yarn_metadata(ir: WeaveIR) -> tuple[YarnMetadata, ...]:
    output: list[YarnMetadata] = []
    for system in ("warp", "weft"):
        yarn = ir.yarn_systems[system]
        density = _thaw(yarn.density) if yarn.density is not None else None
        output.append(
            YarnMetadata(
                system=system,
                material=yarn.material,
                colours=yarn.colours,
                colour_repeat=yarn.colour_repeat,
                repeat_sequence=yarn.repeat_sequence,
                density=density,  # type: ignore[arg-type]
            )
        )
    return tuple(output)


def generate_pattern(
    ir: WeaveIR,
    *,
    limits: PatternLimits = DEFAULT_LIMITS,
    registry: GeneratorRegistry = DEFAULT_REGISTRY,
) -> PatternArtifact:
    """Generate a PatternArtifact from a canonical WeaveIR.

    The IR structure parameters select the generator; declared repeat and
    requested generated dimensions are passed separately so the generator never
    infers structural parameters from the region. Ordered IR transformations are
    applied afterwards and recorded in the artifact.
    """
    structure = ir.structure
    raw_params = _thaw(structure.parameters)
    if not isinstance(raw_params, Mapping):
        raise PatternError(
            ErrorCode.PATTERN_INVALID_PARAMETER,
            "IR structure parameters must be an object.",
        )
    params: dict[str, object] = {str(key): value for key, value in raw_params.items()}
    generator = registry.resolve(structure.family, structure.variant, params)
    repeat = Repeat(warp=structure.repeat.warp, weft=structure.repeat.weft)
    dimensions = Repeat(
        warp=ir.interlacement_spec.columns,
        weft=ir.interlacement_spec.rows,
    )
    artifact = generator.generate(
        params,
        repeat,
        dimensions,
        ir_hash=ir.content_hash(),
        yarn_systems=_yarn_metadata(ir),
        limits=limits,
    )
    steps = tuple(
        TransformationStep(
            operation=transformation.operation,
            value=transformation.value,
        )
        for transformation in structure.transformations
    )
    if steps:
        artifact = apply_transformations(artifact, steps, limits=limits)
    return artifact


__all__ = [
    "DEFAULT_REGISTRY",
    "GeneratorRegistry",
    "default_registry",
    "generate_pattern",
    "resolve_generator",
]
