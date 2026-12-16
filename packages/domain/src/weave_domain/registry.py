"""Registry, capability and extension contracts (D-05/D-11/Q-09).

P0 defines the interfaces and the frozen R1 names. Generators, validators and
transforms are implemented in later phases; registering a name here is a contract,
not a claim that the generator exists.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from types import MappingProxyType
from typing import Protocol, TypeVar

from weave_domain.matrix import Matrix

SUPPORTED_SYMMETRY = ("none", "vertical", "horizontal", "both", "point")
SUPPORTED_DIRECTIONS = ("left", "right")
SUPPORTED_FACES = ("warp", "weft")
SUPPORTED_TRANSFORMS = ("tile", "mirror", "rotate", "reverse", "offset")

# Frozen R1 named colour palette (D-06/Q-08). Values are canonical lowercase
# sRGB hex; palette keys are the canonical identifiers accepted by the DSL.
COLOUR_PALETTE: Mapping[str, str] = MappingProxyType(
    {
        "black": "#000000",
        "white": "#ffffff",
        "grey": "#808080",
        "red": "#ff0000",
        "orange": "#ffa500",
        "yellow": "#ffff00",
        "green": "#008000",
        "blue": "#0000ff",
        "navy": "#000080",
        "purple": "#800080",
        "brown": "#8b4513",
        "gold": "#ffd700",
        "beige": "#f5f5dc",
        "cream": "#fffdd0",
    }
)


@dataclass(frozen=True, slots=True)
class StructureSpec:
    """Frozen R1 registry entry."""

    family: str
    variants: tuple[str, ...]
    allowed_fields: tuple[str, ...]
    parameterised: bool = False

    def supports(self, variant: str | None) -> bool:
        return variant is None or variant in self.variants


_COMMON = ("repeat", "dimensions", "variant")
_TWILL_FIELDS = (*_COMMON, "step", "warp_over", "weft_over", "direction")
_DERIVED_FIELDS = (*_TWILL_FIELDS, "base", "block")
_SATIN_FIELDS = (*_COMMON, "move", "face")

STRUCTURE_SPECS: Mapping[str, StructureSpec] = MappingProxyType(
    {
        "plain": StructureSpec(
            family="plain",
            variants=("plain",),
            allowed_fields=(*_COMMON, "colour_sequence", "colour_repeat"),
        ),
        "basket": StructureSpec(
            family="basket",
            variants=("2/2",),
            allowed_fields=(*_COMMON, "colour_sequence"),
        ),
        "twill": StructureSpec(
            family="twill",
            variants=("2/2", "2/1", "3/1"),
            allowed_fields=_TWILL_FIELDS,
            parameterised=True,
        ),
        "satin": StructureSpec(
            family="satin",
            variants=("5-end", "8-end"),
            allowed_fields=_SATIN_FIELDS,
            parameterised=True,
        ),
        "diamond": StructureSpec(
            family="diamond",
            variants=("2/2", "2/1", "3/1"),
            allowed_fields=_DERIVED_FIELDS,
            parameterised=True,
        ),
        "herringbone": StructureSpec(
            family="herringbone",
            variants=("2/2", "2/1", "3/1"),
            allowed_fields=_DERIVED_FIELDS,
            parameterised=True,
        ),
    }
)


def structure_spec(family: str) -> StructureSpec | None:
    return STRUCTURE_SPECS.get(family)


@dataclass(frozen=True, slots=True)
class LoomProfile:
    """Versioned capability set.

    Integer fields are canonical: lengths are millimetres, counts are integers.
    Optional limits are enforced only when configured; values outside a configured
    profile are capability errors, never silently clamped.
    """

    profile_id: str = "r1-default"
    profile_version: str = "1.0"
    min_shafts: int = 2
    max_shafts: int = 24
    min_treadles: int = 0
    max_treadles: int = 24
    heddle_capacity: int | None = None
    reed_width_mm: int | None = None
    max_picks: int = 4096
    max_repeat_warp: int = 256
    max_repeat_weft: int = 256
    supports_direct_lift_plan: bool = True
    supports_treadle_tie_up: bool = True

    def __post_init__(self) -> None:
        if self.min_shafts < 1 or self.max_shafts < self.min_shafts:
            raise ValueError("invalid shaft bounds")
        if self.min_treadles < 0 or self.max_treadles < self.min_treadles:
            raise ValueError("invalid treadle bounds")
        if self.heddle_capacity is not None and self.heddle_capacity < 1:
            raise ValueError("heddle_capacity must be positive when configured")
        if self.reed_width_mm is not None and self.reed_width_mm < 1:
            raise ValueError("reed_width_mm must be positive when configured")
        if self.max_picks < 1 or self.max_repeat_warp < 1 or self.max_repeat_weft < 1:
            raise ValueError("maximum picks/repeat must be positive")
        if not (self.supports_direct_lift_plan or self.supports_treadle_tie_up):
            raise ValueError("a profile must support at least one draft realization")

    def accepts_shafts(self, required: int) -> bool:
        return self.min_shafts <= required <= self.max_shafts

    def accepts_treadles(self, required: int) -> bool:
        return self.min_treadles <= required <= self.max_treadles

    def accepts_repeat(self, warp: int, weft: int) -> bool:
        return (
            1 <= warp <= self.max_repeat_warp
            and 1 <= weft <= self.max_repeat_weft
        )


class Generator(Protocol):
    """A structure generator; output is an unvalidated matrix."""

    family: str

    def generate(self, parameters: Mapping[str, object]) -> Matrix: ...


class Validator(Protocol):
    """A validation rule with a stable identifier."""

    rule_id: str

    def validate(self, matrix: Matrix, parameters: Mapping[str, object]) -> object: ...


class Transform(Protocol):
    """A named matrix transformation."""

    name: str

    def apply(self, matrix: Matrix, parameters: Mapping[str, object]) -> Matrix: ...


T = TypeVar("T")


class Registry[T]:
    """Small deterministic registry used by generators, validators and transforms."""

    def __init__(self, kind: str) -> None:
        self._kind = kind
        self._items: dict[str, T] = {}

    def register(self, name: str, item: T) -> None:
        if name in self._items:
            raise ValueError(f"{self._kind} {name!r} is already registered")
        self._items[name] = item

    def get(self, name: str) -> T:
        try:
            return self._items[name]
        except KeyError as error:
            raise KeyError(f"unknown {self._kind} {name!r}") from error

    def names(self) -> tuple[str, ...]:
        return tuple(sorted(self._items))

    def __contains__(self, name: object) -> bool:
        return name in self._items


def bind_generator(registry: Registry[Generator], generator: Generator) -> None:
    registry.register(generator.family, generator)


def bind_callable(
    registry: Registry[Callable[..., object]],
    name: str,
    item: Callable[..., object],
) -> None:
    registry.register(name, item)
