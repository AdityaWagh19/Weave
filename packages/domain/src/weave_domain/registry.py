"""Registry, capability and extension contracts (D-05/D-11/Q-09).

P0 defines the interfaces and the frozen R1 names. Generators, validators and
transforms are implemented in later phases; registering a name here is a contract,
not a claim that the generator exists.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from types import MappingProxyType
from typing import Any, Protocol, TypeVar

from weave_domain.canonical import sha256_hex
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


_PROFILE_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")
_PROFILE_DOCUMENT_FIELDS = frozenset(
    {
        "profile_id",
        "profile_version",
        "loom_type",
        "min_shafts",
        "max_shafts",
        "min_treadles",
        "max_treadles",
        "heddle_capacity",
        "reed_width_mm",
        "max_picks",
        "max_repeat_warp",
        "max_repeat_weft",
        "supports_direct_lift_plan",
        "supports_treadle_tie_up",
        "supports_empty_lift_sets",
        "supported_operations",
    }
)
_PROFILE_REQUIRED_FIELDS = frozenset(
    {
        "profile_id",
        "profile_version",
        "min_shafts",
        "max_shafts",
        "min_treadles",
        "max_treadles",
        "max_picks",
        "max_repeat_warp",
        "max_repeat_weft",
        "supports_direct_lift_plan",
        "supports_treadle_tie_up",
    }
)


@dataclass(frozen=True, slots=True)
class LoomProfile:
    """Versioned capability set (D-05/Q-09, P4).

    Integer fields are canonical: lengths are millimetres, counts are integers.
    Optional limits are enforced only when configured; values outside a configured
    profile are capability errors, never silently clamped. The seeded R1 profiles
    are software bounds for tests/demo, not claims about specific hardware.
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
    loom_type: str = "dobby"
    supports_empty_lift_sets: bool = False

    def __post_init__(self) -> None:
        if not isinstance(self.profile_id, str) or not _PROFILE_ID_RE.fullmatch(
            self.profile_id
        ):
            raise ValueError("profile_id must be a stable identifier")
        if not isinstance(self.profile_version, str) or not self.profile_version:
            raise ValueError("profile_version must be a non-empty string")
        if self.loom_type != "dobby":
            raise ValueError("R1 supports only loom_type 'dobby'")
        for name in (
            "min_shafts",
            "max_shafts",
            "min_treadles",
            "max_treadles",
            "max_picks",
            "max_repeat_warp",
            "max_repeat_weft",
        ):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, int):
                raise ValueError(f"{name} must be an integer")
        if self.min_shafts < 1 or self.max_shafts < self.min_shafts:
            raise ValueError("invalid shaft bounds")
        if self.min_shafts > 24 or self.max_shafts > 24:
            raise ValueError("R1 shaft bounds are 2..24")
        if self.min_treadles < 0 or self.max_treadles < self.min_treadles:
            raise ValueError("invalid treadle bounds")
        if self.max_treadles > 24:
            raise ValueError("R1 treadle bounds are 0..24")
        if self.heddle_capacity is not None and (
            isinstance(self.heddle_capacity, bool)
            or not isinstance(self.heddle_capacity, int)
            or self.heddle_capacity < 1
        ):
            raise ValueError("heddle_capacity must be positive when configured")
        if self.reed_width_mm is not None and (
            isinstance(self.reed_width_mm, bool)
            or not isinstance(self.reed_width_mm, int)
            or self.reed_width_mm < 1
        ):
            raise ValueError("reed_width_mm must be positive when configured")
        if self.max_picks < 1 or self.max_picks > 4096:
            raise ValueError("max_picks must be in 1..4096")
        if (
            self.max_repeat_warp < 1
            or self.max_repeat_weft < 1
            or self.max_repeat_warp > 256
            or self.max_repeat_weft > 256
        ):
            raise ValueError("maximum repeat must be in 1..256 per axis")
        for name in (
            "supports_direct_lift_plan",
            "supports_treadle_tie_up",
            "supports_empty_lift_sets",
        ):
            if not isinstance(getattr(self, name), bool):
                raise ValueError(f"{name} must be a boolean")
        if not (self.supports_direct_lift_plan or self.supports_treadle_tie_up):
            raise ValueError("a profile must support at least one draft realization")

    @property
    def supported_operations(self) -> tuple[str, ...]:
        operations: list[str] = []
        if self.supports_direct_lift_plan:
            operations.append("direct_lift_plan")
        if self.supports_treadle_tie_up:
            operations.append("treadle_tie_up")
        return tuple(operations)

    def accepts_shafts(self, required: int) -> bool:
        return self.min_shafts <= required <= self.max_shafts

    def accepts_treadles(self, required: int) -> bool:
        return self.min_treadles <= required <= self.max_treadles

    def accepts_repeat(self, warp: int, weft: int) -> bool:
        return (
            1 <= warp <= self.max_repeat_warp
            and 1 <= weft <= self.max_repeat_weft
        )

    def to_document(self) -> dict[str, Any]:
        """Return the canonical profile document used in artifact hashes."""
        return {
            "profile_id": self.profile_id,
            "profile_version": self.profile_version,
            "loom_type": self.loom_type,
            "min_shafts": self.min_shafts,
            "max_shafts": self.max_shafts,
            "min_treadles": self.min_treadles,
            "max_treadles": self.max_treadles,
            "heddle_capacity": self.heddle_capacity,
            "reed_width_mm": self.reed_width_mm,
            "max_picks": self.max_picks,
            "max_repeat_warp": self.max_repeat_warp,
            "max_repeat_weft": self.max_repeat_weft,
            "supports_direct_lift_plan": self.supports_direct_lift_plan,
            "supports_treadle_tie_up": self.supports_treadle_tie_up,
            "supports_empty_lift_sets": self.supports_empty_lift_sets,
            "supported_operations": list(self.supported_operations),
        }

    def content_hash(self) -> str:
        return sha256_hex(self.to_document())

    @classmethod
    def from_document(cls, value: object) -> LoomProfile:
        if not isinstance(value, Mapping):
            raise ValueError("loom profile must be an object")
        unknown = set(value) - _PROFILE_DOCUMENT_FIELDS
        if unknown:
            raise ValueError(
                "unknown loom profile field(s): "
                + ", ".join(sorted(str(key) for key in unknown))
            )
        missing = _PROFILE_REQUIRED_FIELDS - set(value)
        if missing:
            raise ValueError(
                "missing loom profile field(s): "
                + ", ".join(sorted(str(key) for key in missing))
            )
        document = dict(value)
        profile_id = _require_profile_string(document["profile_id"], "profile_id")
        profile_version = _require_profile_string(
            document["profile_version"], "profile_version"
        )
        loom_type = document.get("loom_type", "dobby")
        if not isinstance(loom_type, str):
            raise ValueError("loom_type must be a string")
        min_shafts = _require_profile_int(document["min_shafts"], "min_shafts")
        max_shafts = _require_profile_int(document["max_shafts"], "max_shafts")
        min_treadles = _require_profile_int(document["min_treadles"], "min_treadles")
        max_treadles = _require_profile_int(document["max_treadles"], "max_treadles")
        heddle_capacity = _optional_profile_int(
            document.get("heddle_capacity"), "heddle_capacity"
        )
        reed_width_mm = _optional_profile_int(
            document.get("reed_width_mm"), "reed_width_mm"
        )
        max_picks = _require_profile_int(document["max_picks"], "max_picks")
        max_repeat_warp = _require_profile_int(
            document["max_repeat_warp"], "max_repeat_warp"
        )
        max_repeat_weft = _require_profile_int(
            document["max_repeat_weft"], "max_repeat_weft"
        )
        supports_direct = _require_profile_bool(
            document["supports_direct_lift_plan"], "supports_direct_lift_plan"
        )
        supports_treadle = _require_profile_bool(
            document["supports_treadle_tie_up"], "supports_treadle_tie_up"
        )
        supports_empty = _require_profile_bool(
            document.get("supports_empty_lift_sets", False),
            "supports_empty_lift_sets",
        )
        try:
            profile = cls(
                profile_id=profile_id,
                profile_version=profile_version,
                min_shafts=min_shafts,
                max_shafts=max_shafts,
                min_treadles=min_treadles,
                max_treadles=max_treadles,
                heddle_capacity=heddle_capacity,
                reed_width_mm=reed_width_mm,
                max_picks=max_picks,
                max_repeat_warp=max_repeat_warp,
                max_repeat_weft=max_repeat_weft,
                supports_direct_lift_plan=supports_direct,
                supports_treadle_tie_up=supports_treadle,
                loom_type=loom_type,
                supports_empty_lift_sets=supports_empty,
            )
        except ValueError as error:
            raise ValueError(f"malformed loom profile: {error}") from error
        if "supported_operations" in document:
            raw_ops = document["supported_operations"]
            if isinstance(raw_ops, (str, bytes)) or not isinstance(
                raw_ops, Sequence
            ):
                raise ValueError("supported_operations must be a sequence of strings")
            ops = tuple(raw_ops)
            if any(not isinstance(item, str) for item in ops):
                raise ValueError("supported_operations must contain only strings")
            if ops != profile.supported_operations:
                raise ValueError(
                    "supported_operations does not match the profile capability flags"
                )
        return profile


def _require_profile_string(value: object, name: str) -> str:
    if not isinstance(value, str):
        raise ValueError(f"{name} must be a string")
    return value


def _require_profile_int(value: object, name: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{name} must be an integer")
    return value


def _optional_profile_int(value: object, name: str) -> int | None:
    if value is None:
        return None
    return _require_profile_int(value, name)


def _require_profile_bool(value: object, name: str) -> bool:
    if not isinstance(value, bool):
        raise ValueError(f"{name} must be a boolean")
    return value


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
