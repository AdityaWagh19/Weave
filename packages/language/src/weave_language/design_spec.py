"""Versioned, provenance-aware WEAVE DesignSpec schema and normalization (P6).

DesignSpec is the authoritative record of interpreted intent, not an IR or a
matrix. It distinguishes explicit values, inferred domain derivations and
documented defaults, requests clarification for unresolved/conflicting fields,
records unsupported items, and never invents a structure or unsupported feature.
"""

from __future__ import annotations

import copy
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from enum import StrEnum
from types import MappingProxyType
from typing import Any, cast

from weave_domain.canonical import canonical_json, sha256_hex
from weave_domain.registry import (
    COLOUR_PALETTE,
    STRUCTURE_SPECS,
    SUPPORTED_DIRECTIONS,
    SUPPORTED_FACES,
    SUPPORTED_SYMMETRY,
    SUPPORTED_TRANSFORMS,
)

from weave_language.errors import DesignSpecError

DESIGN_SPEC_SCHEMA_VERSION = "1.0"
DESIGN_SPEC_SCHEMA_ID = "https://weave.local/schema/design-spec-1.0.json"
MAX_REPEAT = 256
_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")
_CREATIVE_ID_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
_HEX_COLOUR_RE = re.compile(r"^#[0-9a-f]{6}$")

SUPPORTED_STRUCTURES: tuple[str, ...] = tuple(sorted(STRUCTURE_SPECS))
TWILL_VARIANTS: Mapping[str, tuple[int, int, int]] = MappingProxyType(
    {"2/2": (4, 2, 2), "2/1": (3, 2, 1), "3/1": (4, 3, 1)}
)
SATIN_VARIANTS: Mapping[str, tuple[int, int]] = MappingProxyType(
    {"5-end": (5, 2), "8-end": (8, 3)}
)
_SUPPORTED_DIRECTIONS = tuple(SUPPORTED_DIRECTIONS)
_SUPPORTED_FACES = tuple(SUPPORTED_FACES)
_SUPPORTED_SYMMETRY = tuple(SUPPORTED_SYMMETRY)
_STRUCTURE_PARAMETER_FIELDS: Mapping[str, tuple[str, ...]] = MappingProxyType(
    {
        "plain": ("colour_sequence", "colour_repeat"),
        "basket": ("colour_sequence",),
        "twill": ("step", "warp_over", "weft_over", "direction"),
        "satin": ("move", "face"),
        "diamond": ("base", "block", "step", "warp_over", "weft_over", "direction"),
        "herringbone": (
            "base",
            "block",
            "step",
            "warp_over",
            "weft_over",
            "direction",
        ),
    }
)
_SCALAR_TYPES = (str, int, bool, type(None))
CREATIVE_MOTIF_KINDS: tuple[str, ...] = (
    "grid",
    "stripes",
    "checker",
    "diamond",
    "border",
)
MOTIF_EFFECTS: tuple[str, ...] = ("invert", "warp_over", "weft_over", "keep")
MAX_MOTIF_DIMENSION = 256
_MOTIF_SYMBOL_RE = re.compile(r"^[A-Za-z0-9._#-]$")
_PALETTE_KEY_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
_BASE_INPUT_FIELDS = frozenset(
    {
        "schema_version",
        "design_id",
        "status",
        "structure",
        "variant",
        "repeat",
        "dimensions",
        "parameters",
        "yarn_systems",
        "constraints",
        "loom_target",
        "transformations",
        "assumptions",
        "clarifications",
        "unsupported",
        "provenance",
        "notes",
    }
)
_CREATIVE_INPUT_FIELDS = frozenset(
    {
        "application",
        "physical_dimensions",
        "colourways",
        "motifs",
        "panels",
        "construction",
    }
)
_INPUT_FIELDS = _BASE_INPUT_FIELDS | _CREATIVE_INPUT_FIELDS
_SPEC_DOCUMENT_FIELDS = _INPUT_FIELDS | {"design_spec_id"}
_CONSTRAINT_FIELDS = frozenset(
    {
        "max_float_warp",
        "max_float_weft",
        "symmetry",
        "require_periodic_repeat",
        "max_shafts",
        "max_treadles",
    }
)
_LOOM_FIELDS = frozenset(
    {
        "profile",
        "shafts",
        "treadles",
        "heddle_capacity",
        "reed_width_cm",
        "max_picks",
        "max_repeat",
        "supports_direct_lift_plan",
        "supports_treadle_tie_up",
    }
)


class DesignSpecStatus(StrEnum):
    OK = "ok"
    CLARIFY = "clarify"
    UNSUPPORTED = "unsupported"


class ProvenanceSource(StrEnum):
    EXPLICIT = "explicit"
    INFERRED = "inferred"
    DEFAULTED = "defaulted"


def _freeze(value: object) -> object:
    if value is None or isinstance(value, (str, int, bool)):
        return value
    if isinstance(value, float):
        raise DesignSpecError("floating-point values are not canonical in DesignSpec")
    if isinstance(value, Mapping):
        result: dict[str, object] = {}
        for key, item in value.items():
            if not isinstance(key, str):
                raise DesignSpecError("DesignSpec mapping keys must be strings")
            result[key] = _freeze(item)
        return MappingProxyType(result)
    if isinstance(value, (list, tuple)):
        return tuple(_freeze(item) for item in value)
    raise DesignSpecError(f"unsupported DesignSpec value type {type(value).__name__}")


def _thaw(value: object) -> object:
    if isinstance(value, Mapping):
        return {key: _thaw(item) for key, item in value.items()}
    if isinstance(value, tuple):
        return [_thaw(item) for item in value]
    return value


def _require_mapping(value: object, name: str) -> Mapping[str, object]:
    if not isinstance(value, Mapping):
        raise DesignSpecError(f"{name} must be an object")
    return cast("Mapping[str, object]", value)


def _require_str(value: object, name: str) -> str:
    if not isinstance(value, str):
        raise DesignSpecError(f"{name} must be a string")
    return value


def _require_int(
    value: object, name: str, minimum: int = 1, maximum: int | None = None
) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise DesignSpecError(f"{name} must be an integer")
    if value < minimum or (maximum is not None and value > maximum):
        upper = f"..{maximum}" if maximum is not None else "+"
        raise DesignSpecError(f"{name} must be in {minimum}{upper}")
    return value


def _normalize_colour(value: object, name: str) -> str:
    if not isinstance(value, str):
        raise DesignSpecError(f"{name} must be a colour string")
    lowered = value.lower()
    if lowered in COLOUR_PALETTE or _HEX_COLOUR_RE.fullmatch(lowered):
        return lowered
    raise DesignSpecError(f"unknown colour {value!r} in {name}")


@dataclass(frozen=True, slots=True)
class FieldProvenance:
    source: ProvenanceSource
    rationale: str | None = None

    def __post_init__(self) -> None:
        if isinstance(self.source, str) and not isinstance(
            self.source, ProvenanceSource
        ):
            try:
                object.__setattr__(self, "source", ProvenanceSource(self.source))
            except ValueError as error:
                raise DesignSpecError(
                    f"unsupported provenance source {self.source!r}"
                ) from error
        if not isinstance(self.source, ProvenanceSource):
            raise DesignSpecError("provenance source must be explicit|inferred|defaulted")
        if self.rationale is not None and not isinstance(self.rationale, str):
            raise DesignSpecError("provenance rationale must be a string or null")

    def to_document(self) -> dict[str, object]:
        return {"source": self.source.value, "rationale": self.rationale}

    @classmethod
    def from_document(cls, value: object) -> FieldProvenance:
        document = _require_mapping(value, "provenance entry")
        if set(document) - {"source", "rationale"}:
            raise DesignSpecError("unknown provenance field")
        return cls(
            source=cast("ProvenanceSource", document.get("source")),
            rationale=(
                None
                if document.get("rationale") is None
                else _require_str(document.get("rationale"), "rationale")
            ),
        )


@dataclass(frozen=True, slots=True)
class RepeatSpec:
    warp: int
    weft: int

    def __post_init__(self) -> None:
        object.__setattr__(
            self, "warp", _require_int(self.warp, "repeat.warp", 1, MAX_REPEAT)
        )
        object.__setattr__(
            self, "weft", _require_int(self.weft, "repeat.weft", 1, MAX_REPEAT)
        )

    def to_document(self) -> dict[str, int]:
        return {"warp": self.warp, "weft": self.weft}

    @classmethod
    def from_document(cls, value: object) -> RepeatSpec:
        document = _require_mapping(value, "repeat")
        if set(document) != {"warp", "weft"}:
            raise DesignSpecError("repeat must contain exactly warp and weft")
        return cls(warp=cast('int', document['warp']), weft=cast('int', document['weft']))


@dataclass(frozen=True, slots=True)
class DensitySpec:
    amount: int
    unit: str

    def __post_init__(self) -> None:
        object.__setattr__(
            self, "amount", _require_int(self.amount, "density.amount", 1)
        )
        if self.unit not in ("ends_per_cm", "picks_per_cm"):
            raise DesignSpecError(
                "density.unit must be ends_per_cm or picks_per_cm"
            )

    def to_document(self) -> dict[str, object]:
        return {"amount": self.amount, "unit": self.unit}

    @classmethod
    def from_document(cls, value: object) -> DensitySpec:
        document = _require_mapping(value, "density")
        if set(document) != {"amount", "unit"}:
            raise DesignSpecError("density must contain exactly amount and unit")
        return cls(
            amount=document["amount"],  # type: ignore[arg-type]
            unit=_require_str(document["unit"], "density.unit"),
        )


@dataclass(frozen=True, slots=True)
class YarnSystemSpec:
    system: str
    material: str | None = None
    colours: Sequence[str] = ()
    colour_repeat: Sequence[str] = ()
    repeat_sequence: Sequence[str] = ()
    density: DensitySpec | None = None

    def __post_init__(self) -> None:
        if self.system not in ("warp", "weft"):
            raise DesignSpecError("yarn system must be 'warp' or 'weft'")
        if self.material is not None and (
            not isinstance(self.material, str) or not self.material
        ):
            raise DesignSpecError("yarn material must be a non-empty string or None")
        colours = tuple(
            _normalize_colour(item, "yarn.colours") for item in self.colours
        )
        colour_repeat = tuple(
            _normalize_colour(item, "yarn.colour_repeat") for item in self.colour_repeat
        )
        repeat_sequence = tuple(
            _normalize_colour(item, "yarn.repeat_sequence")
            for item in self.repeat_sequence
        )
        if colours and colour_repeat and any(
            item not in colours for item in colour_repeat
        ):
            raise DesignSpecError(
                "yarn colour_repeat references colours absent from yarn colours"
            )
        if colours and repeat_sequence and any(
            item not in colours for item in repeat_sequence
        ):
            raise DesignSpecError(
                "yarn repeat_sequence references colours absent from yarn colours"
            )
        if (colour_repeat or repeat_sequence) and not colours:
            raise DesignSpecError(
                "yarn colour_repeat/repeat_sequence requires declared colours"
            )
        if self.density is not None:
            expected_unit = (
                "ends_per_cm" if self.system == "warp" else "picks_per_cm"
            )
            if self.density.unit != expected_unit:
                raise DesignSpecError(
                    f"yarn {self.system} density unit must be {expected_unit}"
                )
        object.__setattr__(self, "colours", colours)
        object.__setattr__(self, "colour_repeat", colour_repeat)
        object.__setattr__(self, "repeat_sequence", repeat_sequence)

    def to_document(self) -> dict[str, object]:
        return {
            "system": self.system,
            "material": self.material,
            "colours": list(self.colours),
            "colour_repeat": list(self.colour_repeat),
            "repeat_sequence": list(self.repeat_sequence),
            "density": self.density.to_document() if self.density is not None else None,
        }

    @classmethod
    def from_document(cls, value: object) -> YarnSystemSpec:
        document = _require_mapping(value, "yarn_systems entry")
        unknown = set(document) - {
            "system",
            "material",
            "colours",
            "colour_repeat",
            "repeat_sequence",
            "density",
        }
        if unknown:
            raise DesignSpecError(
                "unknown yarn field(s): " + ", ".join(sorted(str(k) for k in unknown))
            )
        raw_colours = document.get("colours", [])
        raw_repeat = document.get("colour_repeat", [])
        raw_seq = document.get("repeat_sequence", [])
        if not isinstance(raw_colours, list) or not isinstance(raw_repeat, list):
            raise DesignSpecError("yarn colours/colour_repeat must be lists")
        if not isinstance(raw_seq, list):
            raise DesignSpecError("yarn repeat_sequence must be a list")
        raw_density = document.get("density")
        return cls(
            system=_require_str(document.get("system"), "yarn.system"),
            material=(
                None
                if document.get("material") is None
                else _require_str(document.get("material"), "yarn.material")
            ),
            colours=tuple(cast('list[str]', raw_colours)),
            colour_repeat=tuple(cast('list[str]', raw_repeat)),
            repeat_sequence=tuple(cast('list[str]', raw_seq)),
            density=(
                None if raw_density is None else DensitySpec.from_document(raw_density)
            ),
        )


@dataclass(frozen=True, slots=True)
class ConstraintsSpec:
    max_float_warp: int | None = None
    max_float_weft: int | None = None
    symmetry: str | None = None
    require_periodic_repeat: bool | None = None
    max_shafts: int | None = None
    max_treadles: int | None = None

    def __post_init__(self) -> None:
        for name in ("max_float_warp", "max_float_weft", "max_shafts"):
            value = getattr(self, name)
            if value is not None:
                object.__setattr__(self, name, _require_int(value, name, 1))
        if self.max_treadles is not None:
            object.__setattr__(
                self, "max_treadles", _require_int(self.max_treadles, "max_treadles", 0)
            )
        if self.symmetry is not None and self.symmetry not in _SUPPORTED_SYMMETRY:
            raise DesignSpecError(f"unsupported symmetry {self.symmetry!r}")
        if self.require_periodic_repeat is not None and not isinstance(
            self.require_periodic_repeat, bool
        ):
            raise DesignSpecError("require_periodic_repeat must be a boolean or None")

    def is_empty(self) -> bool:
        return all(
            getattr(self, name) is None
            for name in (
                "max_float_warp",
                "max_float_weft",
                "symmetry",
                "require_periodic_repeat",
                "max_shafts",
                "max_treadles",
            )
        )

    def to_document(self) -> dict[str, object]:
        return {
            "max_float_warp": self.max_float_warp,
            "max_float_weft": self.max_float_weft,
            "symmetry": self.symmetry,
            "require_periodic_repeat": self.require_periodic_repeat,
            "max_shafts": self.max_shafts,
            "max_treadles": self.max_treadles,
        }

    @classmethod
    def from_document(cls, value: object) -> ConstraintsSpec:
        document = _require_mapping(value, "constraints")
        unknown = set(document) - _CONSTRAINT_FIELDS
        if unknown:
            raise DesignSpecError(
                "unknown constraint field(s): "
                + ", ".join(sorted(str(k) for k in unknown))
            )
        symmetry = document.get("symmetry")
        if symmetry is not None and not isinstance(symmetry, str):
            raise DesignSpecError("constraints.symmetry must be a string or null")
        periodic = document.get("require_periodic_repeat")
        if periodic is not None and not isinstance(periodic, bool):
            raise DesignSpecError(
                "constraints.require_periodic_repeat must be a boolean or null"
            )
        return cls(
            max_float_warp=cast("int | None", document.get("max_float_warp")),
            max_float_weft=cast("int | None", document.get("max_float_weft")),
            symmetry=symmetry,
            require_periodic_repeat=periodic,
            max_shafts=cast("int | None", document.get("max_shafts")),
            max_treadles=cast("int | None", document.get("max_treadles")),
        )


@dataclass(frozen=True, slots=True)
class LoomTargetSpec:
    profile: str | None = None
    shafts: int | None = None
    treadles: int | None = None
    heddle_capacity: int | None = None
    reed_width_cm: int | None = None
    max_picks: int | None = None
    max_repeat: RepeatSpec | None = None
    supports_direct_lift_plan: bool | None = None
    supports_treadle_tie_up: bool | None = None

    def __post_init__(self) -> None:
        if self.profile is not None and self.profile not in ("auto", "r1-default"):
            raise DesignSpecError("loom profile must be 'auto' or 'r1-default'")
        if self.shafts is not None:
            object.__setattr__(self, "shafts", _require_int(self.shafts, "shafts", 2, 24))
        if self.treadles is not None:
            object.__setattr__(
                self, "treadles", _require_int(self.treadles, "treadles", 0, 24)
            )
        for name in ("heddle_capacity", "reed_width_cm", "max_picks"):
            value = getattr(self, name)
            if value is not None:
                object.__setattr__(self, name, _require_int(value, name, 1))
        for name in ("supports_direct_lift_plan", "supports_treadle_tie_up"):
            value = getattr(self, name)
            if value is not None and not isinstance(value, bool):
                raise DesignSpecError(f"{name} must be a boolean or None")

    def is_empty(self) -> bool:
        return all(
            getattr(self, name) is None
            for name in (
                "profile",
                "shafts",
                "treadles",
                "heddle_capacity",
                "reed_width_cm",
                "max_picks",
                "max_repeat",
                "supports_direct_lift_plan",
                "supports_treadle_tie_up",
            )
        )

    def to_document(self) -> dict[str, object]:
        return {
            "profile": self.profile,
            "shafts": self.shafts,
            "treadles": self.treadles,
            "heddle_capacity": self.heddle_capacity,
            "reed_width_cm": self.reed_width_cm,
            "max_picks": self.max_picks,
            "max_repeat": (
                self.max_repeat.to_document() if self.max_repeat is not None else None
            ),
            "supports_direct_lift_plan": self.supports_direct_lift_plan,
            "supports_treadle_tie_up": self.supports_treadle_tie_up,
        }

    @classmethod
    def from_document(cls, value: object) -> LoomTargetSpec:
        document = _require_mapping(value, "loom_target")
        unknown = set(document) - _LOOM_FIELDS
        if unknown:
            raise DesignSpecError(
                "unknown loom_target field(s): "
                + ", ".join(sorted(str(k) for k in unknown))
            )
        raw_repeat = document.get("max_repeat")
        if raw_repeat is not None and isinstance(raw_repeat, int) and not isinstance(
            raw_repeat, bool
        ):
            max_repeat = RepeatSpec(warp=raw_repeat, weft=raw_repeat)
        elif raw_repeat is not None:
            max_repeat = RepeatSpec.from_document(raw_repeat)
        else:
            max_repeat = None
        return cls(
            profile=cast("str | None", document.get("profile")),
            shafts=cast("int | None", document.get("shafts")),
            treadles=cast("int | None", document.get("treadles")),
            heddle_capacity=cast("int | None", document.get("heddle_capacity")),
            reed_width_cm=cast("int | None", document.get("reed_width_cm")),
            max_picks=cast("int | None", document.get("max_picks")),
            max_repeat=max_repeat,
            supports_direct_lift_plan=cast(
                "bool | None", document.get("supports_direct_lift_plan")
            ),
            supports_treadle_tie_up=cast(
                "bool | None", document.get("supports_treadle_tie_up")
            ),
        )


@dataclass(frozen=True, slots=True)
class TransformationSpec:
    operation: str
    value: object = None

    def __post_init__(self) -> None:
        if self.operation not in SUPPORTED_TRANSFORMS:
            raise DesignSpecError(
                f"unsupported transformation {self.operation!r}"
            )
        try:
            object.__setattr__(self, "value", _freeze(self.value))
        except DesignSpecError:
            raise
        if self.operation == "rotate" and self.value not in (90, 180, 270):
            raise DesignSpecError("rotate value must be 90, 180 or 270")
        if self.operation == "mirror" and self.value not in (
            "vertical",
            "horizontal",
            "both",
            "point",
        ):
            raise DesignSpecError("mirror value must be vertical|horizontal|both|point")
        if self.operation == "reverse" and self.value not in ("warp", "weft", "both"):
            raise DesignSpecError("reverse value must be warp|weft|both")

    def to_document(self) -> dict[str, object]:
        return {"operation": self.operation, "value": _thaw(self.value)}

    @classmethod
    def from_document(cls, value: object) -> TransformationSpec:
        document = _require_mapping(value, "transformation")
        if set(document) != {"operation", "value"}:
            raise DesignSpecError("transformation must contain exactly operation and value")
        return cls(
            operation=_require_str(document["operation"], "transformation.operation"),
            value=document["value"],
        )


@dataclass(frozen=True, slots=True)
class ApplicationSpec:
    """Creative product/application context for a weaving design."""

    product: str
    use: str | None = None
    style: str | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.product, str) or not self.product.strip():
            raise DesignSpecError("application.product must be a non-empty string")
        object.__setattr__(self, "product", self.product.strip())
        for name in ("use", "style"):
            value = getattr(self, name)
            if value is not None and (
                not isinstance(value, str) or not value.strip()
            ):
                raise DesignSpecError(
                    f"application.{name} must be a non-empty string or null"
                )
            if value is not None:
                object.__setattr__(self, name, value.strip())

    def to_document(self) -> dict[str, object]:
        return {"product": self.product, "use": self.use, "style": self.style}

    @classmethod
    def from_document(cls, value: object) -> ApplicationSpec:
        document = _require_mapping(value, "application")
        unknown = set(document) - {"product", "use", "style"}
        if unknown:
            raise DesignSpecError(
                "unknown application field(s): "
                + ", ".join(sorted(str(k) for k in unknown))
            )
        raw_use = document.get("use")
        raw_style = document.get("style")
        return cls(
            product=_require_str(document.get("product"), "application.product"),
            use=None if raw_use is None else _require_str(raw_use, "application.use"),
            style=(
                None if raw_style is None else _require_str(raw_style, "application.style")
            ),
        )


@dataclass(frozen=True, slots=True)
class PhysicalSizeSpec:
    """Intended physical size of the finished woven piece in centimetres."""

    width_cm: int
    length_cm: int

    def __post_init__(self) -> None:
        object.__setattr__(
            self,
            "width_cm",
            _require_int(self.width_cm, "physical_dimensions.width_cm", 1, 100_000),
        )
        object.__setattr__(
            self,
            "length_cm",
            _require_int(self.length_cm, "physical_dimensions.length_cm", 1, 100_000),
        )

    def to_document(self) -> dict[str, int]:
        return {"width_cm": self.width_cm, "length_cm": self.length_cm}

    @classmethod
    def from_document(cls, value: object) -> PhysicalSizeSpec:
        document = _require_mapping(value, "physical_dimensions")
        if set(document) != {"width_cm", "length_cm"}:
            raise DesignSpecError(
                "physical_dimensions must contain exactly width_cm and length_cm"
            )
        return cls(
            width_cm=cast("int", document["width_cm"]),
            length_cm=cast("int", document["length_cm"]),
        )


@dataclass(frozen=True, slots=True)
class ColourwaySpec:
    """Named creative colourway mapping warp and weft colour sequences."""

    id: str
    warp: Sequence[str] = ()
    weft: Sequence[str] = ()

    def __post_init__(self) -> None:
        if not isinstance(self.id, str) or not _CREATIVE_ID_RE.fullmatch(self.id):
            raise DesignSpecError("colourway id must be a stable identifier")
        warp = tuple(_normalize_colour(item, "colourway.warp") for item in self.warp)
        weft = tuple(_normalize_colour(item, "colourway.weft") for item in self.weft)
        if not warp and not weft:
            raise DesignSpecError("colourway requires at least one warp or weft colour")
        object.__setattr__(self, "warp", warp)
        object.__setattr__(self, "weft", weft)

    def to_document(self) -> dict[str, object]:
        return {"id": self.id, "warp": list(self.warp), "weft": list(self.weft)}

    @classmethod
    def from_document(cls, value: object) -> ColourwaySpec:
        document = _require_mapping(value, "colourway")
        unknown = set(document) - {"id", "warp", "weft"}
        if unknown:
            raise DesignSpecError(
                "unknown colourway field(s): "
                + ", ".join(sorted(str(k) for k in unknown))
            )
        raw_warp = document.get("warp", [])
        raw_weft = document.get("weft", [])
        if not isinstance(raw_warp, list) or not isinstance(raw_weft, list):
            raise DesignSpecError("colourway warp/weft must be lists")
        return cls(
            id=_require_str(document.get("id"), "colourway.id"),
            warp=tuple(cast("list[str]", raw_warp)),
            weft=tuple(cast("list[str]", raw_weft)),
        )


@dataclass(frozen=True, slots=True)
class MotifSpec:
    """Structured motif definition: explicit grid or deterministic procedural mask."""

    id: str
    kind: str
    width: int
    height: int
    effect: str = "invert"
    rows: Sequence[str] = ()
    palette: Mapping[str, str] = field(
        default_factory=lambda: MappingProxyType({})
    )
    cell: int | None = None
    period: int | None = None
    direction: str | None = None
    margin: int | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.id, str) or not _CREATIVE_ID_RE.fullmatch(self.id):
            raise DesignSpecError("motif id must be a stable identifier")
        if self.kind not in CREATIVE_MOTIF_KINDS:
            raise DesignSpecError(
                f"unsupported motif kind {self.kind!r}; expected "
                + "|".join(CREATIVE_MOTIF_KINDS)
            )
        object.__setattr__(
            self,
            "width",
            _require_int(self.width, "motif.width", 1, MAX_MOTIF_DIMENSION),
        )
        object.__setattr__(
            self,
            "height",
            _require_int(self.height, "motif.height", 1, MAX_MOTIF_DIMENSION),
        )
        if self.effect not in MOTIF_EFFECTS:
            raise DesignSpecError(
                f"unsupported motif effect {self.effect!r}; expected "
                + "|".join(MOTIF_EFFECTS)
            )
        rows = tuple(self.rows)
        if any(not isinstance(row, str) for row in rows):
            raise DesignSpecError("motif rows must be strings")
        if self.kind == "grid":
            if len(rows) != self.height:
                raise DesignSpecError(
                    "grid motif rows must match declared height"
                )
            for row in rows:
                if len(row) != self.width:
                    raise DesignSpecError(
                        "grid motif row length must match declared width"
                    )
                if any(_MOTIF_SYMBOL_RE.fullmatch(char) is None for char in row):
                    raise DesignSpecError(
                        "grid motif rows contain an unsupported symbol"
                    )
        elif rows:
            raise DesignSpecError("rows are only valid for grid motifs")
        object.__setattr__(self, "rows", rows)
        palette = dict(self.palette)
        frozen_palette: dict[str, str] = {}
        for symbol, colour in palette.items():
            if not isinstance(symbol, str) or not _PALETTE_KEY_RE.fullmatch(symbol):
                raise DesignSpecError(
                    "motif palette keys must be identifier-like symbols"
                )
            frozen_palette[symbol] = _normalize_colour(
                colour, f"motif.palette[{symbol}]"
            )
        object.__setattr__(self, "palette", MappingProxyType(frozen_palette))
        for name in ("cell", "period", "margin"):
            value = getattr(self, name)
            if value is not None:
                object.__setattr__(
                    self, name, _require_int(value, f"motif.{name}", 1, MAX_MOTIF_DIMENSION)
                )
        if self.direction is not None and self.direction not in ("vertical", "horizontal"):
            raise DesignSpecError("motif.direction must be vertical or horizontal")
        if self.kind == "stripes" and self.direction is None:
            object.__setattr__(self, "direction", "vertical")

    def to_document(self) -> dict[str, object]:
        return {
            "id": self.id,
            "kind": self.kind,
            "width": self.width,
            "height": self.height,
            "effect": self.effect,
            "rows": list(self.rows),
            "palette": dict(sorted(self.palette.items())),
            "cell": self.cell,
            "period": self.period,
            "direction": self.direction,
            "margin": self.margin,
        }

    @classmethod
    def from_document(cls, value: object) -> MotifSpec:
        document = _require_mapping(value, "motif")
        unknown = set(document) - {
            "id",
            "kind",
            "width",
            "height",
            "effect",
            "rows",
            "palette",
            "cell",
            "period",
            "direction",
            "margin",
        }
        if unknown:
            raise DesignSpecError(
                "unknown motif field(s): "
                + ", ".join(sorted(str(k) for k in unknown))
            )
        raw_rows = document.get("rows", [])
        if not isinstance(raw_rows, list):
            raise DesignSpecError("motif rows must be a list")
        raw_palette = document.get("palette", {})
        if not isinstance(raw_palette, Mapping):
            raise DesignSpecError("motif palette must be an object")
        return cls(
            id=_require_str(document.get("id"), "motif.id"),
            kind=_require_str(document.get("kind"), "motif.kind"),
            width=cast("int", document.get("width")),
            height=cast("int", document.get("height")),
            effect=_require_str(document.get("effect", "invert"), "motif.effect"),
            rows=tuple(cast("list[str]", raw_rows)),
            palette={
                _require_str(key, "motif.palette key"): _require_str(
                    item, "motif.palette colour"
                )
                for key, item in raw_palette.items()
            },
            cell=cast("int | None", document.get("cell")),
            period=cast("int | None", document.get("period")),
            direction=cast("str | None", document.get("direction")),
            margin=cast("int | None", document.get("margin")),
        )


@dataclass(frozen=True, slots=True)
class RegionSpec:
    """Zero-based placement rectangle in cell coordinates."""

    x: int
    y: int
    width: int
    height: int

    def __post_init__(self) -> None:
        object.__setattr__(self, "x", _require_int(self.x, "region.x", 0, MAX_MOTIF_DIMENSION))
        object.__setattr__(self, "y", _require_int(self.y, "region.y", 0, MAX_MOTIF_DIMENSION))
        object.__setattr__(
            self,
            "width",
            _require_int(self.width, "region.width", 1, MAX_MOTIF_DIMENSION),
        )
        object.__setattr__(
            self,
            "height",
            _require_int(self.height, "region.height", 1, MAX_MOTIF_DIMENSION),
        )

    def to_document(self) -> dict[str, int]:
        return {"x": self.x, "y": self.y, "width": self.width, "height": self.height}

    @classmethod
    def from_document(cls, value: object) -> RegionSpec:
        document = _require_mapping(value, "region")
        if set(document) != {"x", "y", "width", "height"}:
            raise DesignSpecError("region must contain exactly x, y, width and height")
        return cls(
            x=cast("int", document["x"]),
            y=cast("int", document["y"]),
            width=cast("int", document["width"]),
            height=cast("int", document["height"]),
        )


@dataclass(frozen=True, slots=True)
class PanelSpec:
    """Named placement region with optional motif and colourway application."""

    id: str
    region: RegionSpec
    motif: str | None = None
    colourway: str | None = None
    tile: bool = True
    label: str | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.id, str) or not _CREATIVE_ID_RE.fullmatch(self.id):
            raise DesignSpecError("panel id must be a stable identifier")
        if not isinstance(self.region, RegionSpec):
            raise DesignSpecError("panel region must be a RegionSpec")
        for name in ("motif", "colourway"):
            value = getattr(self, name)
            if value is not None and (
                not isinstance(value, str) or not _CREATIVE_ID_RE.fullmatch(value)
            ):
                raise DesignSpecError(f"panel {name} must be a stable identifier or null")
        if not isinstance(self.tile, bool):
            raise DesignSpecError("panel tile must be a boolean")
        if self.label is not None and (
            not isinstance(self.label, str) or not self.label.strip()
        ):
            raise DesignSpecError("panel label must be a non-empty string or null")

    def to_document(self) -> dict[str, object]:
        return {
            "id": self.id,
            "region": self.region.to_document(),
            "motif": self.motif,
            "colourway": self.colourway,
            "tile": self.tile,
            "label": self.label,
        }

    @classmethod
    def from_document(cls, value: object) -> PanelSpec:
        document = _require_mapping(value, "panel")
        unknown = set(document) - {"id", "region", "motif", "colourway", "tile", "label"}
        if unknown:
            raise DesignSpecError(
                "unknown panel field(s): "
                + ", ".join(sorted(str(k) for k in unknown))
            )
        return cls(
            id=_require_str(document.get("id"), "panel.id"),
            region=RegionSpec.from_document(document.get("region")),
            motif=cast("str | None", document.get("motif")),
            colourway=cast("str | None", document.get("colourway")),
            tile=cast("bool", document.get("tile", True)),
            label=cast("str | None", document.get("label")),
        )


@dataclass(frozen=True, slots=True)
class ConstructionSpec:
    """Creative finishing/construction intent beyond the woven structure."""

    finish: str | None = None
    join: str | None = None
    layers: int = 1
    notes: str | None = None

    def __post_init__(self) -> None:
        for name in ("finish", "join", "notes"):
            value = getattr(self, name)
            if value is not None and (
                not isinstance(value, str) or not value.strip()
            ):
                raise DesignSpecError(
                    f"construction.{name} must be a non-empty string or null"
                )
        object.__setattr__(self, "layers", _require_int(self.layers, "construction.layers", 1, 8))

    def is_empty(self) -> bool:
        return (
            self.finish is None
            and self.join is None
            and self.layers == 1
            and self.notes is None
        )

    def to_document(self) -> dict[str, object]:
        return {
            "finish": self.finish,
            "join": self.join,
            "layers": self.layers,
            "notes": self.notes,
        }

    @classmethod
    def from_document(cls, value: object) -> ConstructionSpec:
        document = _require_mapping(value, "construction")
        unknown = set(document) - {"finish", "join", "layers", "notes"}
        if unknown:
            raise DesignSpecError(
                "unknown construction field(s): "
                + ", ".join(sorted(str(k) for k in unknown))
            )
        return cls(
            finish=cast("str | None", document.get("finish")),
            join=cast("str | None", document.get("join")),
            layers=cast("int", document.get("layers", 1)),
            notes=cast("str | None", document.get("notes")),
        )


@dataclass(frozen=True, slots=True)
class Clarification:
    question: str
    field: str
    reason: str
    candidates: Sequence[str] = ()

    def __post_init__(self) -> None:
        for name in ("question", "field", "reason"):
            value = getattr(self, name)
            if not isinstance(value, str) or not value:
                raise DesignSpecError(f"clarification {name} must be a non-empty string")
        candidates = tuple(self.candidates)
        if any(not isinstance(item, str) or not item for item in candidates):
            raise DesignSpecError("clarification candidates must be non-empty strings")
        object.__setattr__(self, "candidates", candidates)

    def to_document(self) -> dict[str, object]:
        return {
            "question": self.question,
            "field": self.field,
            "reason": self.reason,
            "candidates": list(self.candidates),
        }

    @classmethod
    def from_document(cls, value: object) -> Clarification:
        document = _require_mapping(value, "clarification")
        unknown = set(document) - {"question", "field", "reason", "candidates"}
        if unknown:
            raise DesignSpecError("unknown clarification field")
        candidates = document.get("candidates", [])
        if not isinstance(candidates, list):
            raise DesignSpecError("clarification candidates must be a list")
        return cls(
            question=_require_str(document.get("question"), "clarification.question"),
            field=_require_str(document.get("field"), "clarification.field"),
            reason=_require_str(document.get("reason"), "clarification.reason"),
            candidates=tuple(cast('list[str]', candidates))
        )


@dataclass(frozen=True, slots=True)
class UnsupportedItem:
    item: str
    reason: str
    supported: Sequence[str] = ()

    def __post_init__(self) -> None:
        if not isinstance(self.item, str) or not self.item:
            raise DesignSpecError("unsupported item must be a non-empty string")
        if not isinstance(self.reason, str) or not self.reason:
            raise DesignSpecError("unsupported reason must be a non-empty string")
        supported = tuple(self.supported)
        if any(not isinstance(value, str) or not value for value in supported):
            raise DesignSpecError("unsupported supported values must be strings")
        object.__setattr__(self, "supported", supported)

    def to_document(self) -> dict[str, object]:
        return {
            "item": self.item,
            "reason": self.reason,
            "supported": list(self.supported),
        }

    @classmethod
    def from_document(cls, value: object) -> UnsupportedItem:
        document = _require_mapping(value, "unsupported item")
        unknown = set(document) - {"item", "reason", "supported"}
        if unknown:
            raise DesignSpecError("unknown unsupported item field")
        supported = document.get("supported", [])
        if not isinstance(supported, list):
            raise DesignSpecError("unsupported.supported must be a list")
        return cls(
            item=_require_str(document.get("item"), "unsupported.item"),
            reason=_require_str(document.get("reason"), "unsupported.reason"),
            supported=tuple(cast('list[str]', supported))
        )


@dataclass(frozen=True, slots=True)
class Assumption:
    field: str
    rationale: str
    approved: bool = False

    def __post_init__(self) -> None:
        if not isinstance(self.field, str) or not self.field:
            raise DesignSpecError("assumption field must be a non-empty string")
        if not isinstance(self.rationale, str) or not self.rationale:
            raise DesignSpecError("assumption rationale must be a non-empty string")
        if not isinstance(self.approved, bool):
            raise DesignSpecError("assumption approved must be a boolean")

    def to_document(self) -> dict[str, object]:
        return {
            "field": self.field,
            "rationale": self.rationale,
            "approved": self.approved,
        }

    @classmethod
    def from_document(cls, value: object) -> Assumption:
        document = _require_mapping(value, "assumption")
        unknown = set(document) - {"field", "rationale", "approved"}
        if unknown:
            raise DesignSpecError("unknown assumption field")
        return cls(
            field=_require_str(document.get("field"), "assumption.field"),
            rationale=_require_str(document.get("rationale"), "assumption.rationale"),
            approved=document.get("approved", False),  # type: ignore[arg-type]
        )


def _parse_parameters(
    family: str | None, value: object
) -> dict[str, object]:
    if value is None:
        return {}
    raw = _require_mapping(value, "parameters")
    if family is None:
        if raw:
            raise DesignSpecError("parameters require a structure family")
        return {}
    allowed = _STRUCTURE_PARAMETER_FIELDS.get(family, ())
    unknown = set(raw) - set(allowed)
    if unknown:
        raise DesignSpecError(
            f"unknown {family} parameter(s): "
            + ", ".join(sorted(str(k) for k in unknown))
        )
    result: dict[str, object] = {}
    for key, item in raw.items():
        if item is None:
            continue
        if key in ("warp_over", "weft_over", "step", "move", "block"):
            result[key] = _require_int(item, f"parameters.{key}", 1)
        elif key == "direction":
            if item not in _SUPPORTED_DIRECTIONS:
                raise DesignSpecError(f"unsupported direction {item!r}")
            result[key] = item
        elif key == "face":
            if item not in _SUPPORTED_FACES:
                raise DesignSpecError(f"unsupported face {item!r}")
            result[key] = item
        elif key == "base":
            if item != "twill":
                raise DesignSpecError(f"unsupported base {item!r}; expected 'twill'")
            result[key] = item
        elif key in ("colour_sequence", "colour_repeat"):
            if not isinstance(item, list) or any(not isinstance(c, str) for c in item):
                raise DesignSpecError(f"parameters.{key} must be a list of colours")
            result[key] = [_normalize_colour(c, f"parameters.{key}") for c in item]
        else:  # pragma: no cover - guarded by allowed fields
            raise DesignSpecError(f"unsupported parameter {key!r}")
    return result


@dataclass(frozen=True, slots=True)
class DesignSpec:
    status: DesignSpecStatus = DesignSpecStatus.CLARIFY
    structure: str | None = None
    variant: str | None = None
    repeat: RepeatSpec | None = None
    dimensions: RepeatSpec | None = None
    parameters: Mapping[str, object] = field(default_factory=lambda: MappingProxyType({}))
    yarn_warp: YarnSystemSpec | None = None
    yarn_weft: YarnSystemSpec | None = None
    constraints: ConstraintsSpec = field(default_factory=ConstraintsSpec)
    loom_target: LoomTargetSpec | None = None
    transformations: tuple[TransformationSpec, ...] = ()
    assumptions: tuple[Assumption, ...] = ()
    clarifications: tuple[Clarification, ...] = ()
    unsupported: tuple[UnsupportedItem, ...] = ()
    provenance: Mapping[str, FieldProvenance] = field(
        default_factory=lambda: MappingProxyType({})
    )
    notes: str | None = None
    design_id: str | None = None
    schema_version: str = DESIGN_SPEC_SCHEMA_VERSION
    application: ApplicationSpec | None = None
    physical_dimensions: PhysicalSizeSpec | None = None
    colourways: tuple[ColourwaySpec, ...] = ()
    motifs: tuple[MotifSpec, ...] = ()
    panels: tuple[PanelSpec, ...] = ()
    construction: ConstructionSpec | None = None

    def __post_init__(self) -> None:
        if self.schema_version != DESIGN_SPEC_SCHEMA_VERSION:
            raise DesignSpecError(
                f"unsupported DesignSpec schema version {self.schema_version!r}; "
                f"expected {DESIGN_SPEC_SCHEMA_VERSION!r}"
            )
        if isinstance(self.status, str) and not isinstance(self.status, DesignSpecStatus):
            try:
                object.__setattr__(self, "status", DesignSpecStatus(self.status))
            except ValueError as error:
                raise DesignSpecError(
                    f"unsupported DesignSpec status {self.status!r}"
                ) from error
        if not isinstance(self.status, DesignSpecStatus):
            raise DesignSpecError("status must be ok|clarify|unsupported")
        if self.design_id is not None and (
            not isinstance(self.design_id, str) or not _ID_RE.fullmatch(self.design_id)
        ):
            raise DesignSpecError("design_id must be a stable identifier or null")
        if self.structure is not None and self.structure not in STRUCTURE_SPECS:
            raise DesignSpecError(
                f"unknown structure family {self.structure!r}",
                actual=str(self.structure),
            )
        if self.structure is None:
            if self.variant is not None:
                raise DesignSpecError("variant requires a structure family")
            if self.parameters:
                raise DesignSpecError("parameters require a structure family")
        else:
            spec = STRUCTURE_SPECS[self.structure]
            if self.variant is not None and self.variant and (
                self.status == DesignSpecStatus.OK and not spec.supports(self.variant)
            ):
                raise DesignSpecError(
                    f"unsupported {self.structure} variant {self.variant!r}"
                )
        if self.repeat is not None and not isinstance(self.repeat, RepeatSpec):
            raise DesignSpecError("repeat must be a RepeatSpec or null")
        if self.dimensions is not None and not isinstance(self.dimensions, RepeatSpec):
            raise DesignSpecError("dimensions must be a RepeatSpec or null")
        if (
            self.repeat is not None
            and self.dimensions is not None
            and (
                self.dimensions.warp % self.repeat.warp != 0
                or self.dimensions.weft % self.repeat.weft != 0
            )
        ):
            raise DesignSpecError(
                "dimensions must be whole multiples of the declared repeat"
            )
        normalized_params = _parse_parameters(self.structure, self.parameters)
        frozen_params = _freeze(normalized_params)
        if not isinstance(frozen_params, Mapping):  # pragma: no cover
            raise DesignSpecError("parameters must be a mapping")
        object.__setattr__(self, "parameters", frozen_params)
        for yarn, system in ((self.yarn_warp, "warp"), (self.yarn_weft, "weft")):
            if yarn is not None and (
                not isinstance(yarn, YarnSystemSpec) or yarn.system != system
            ):
                raise DesignSpecError(
                    f"yarn_{system} must be a {system} YarnSystemSpec"
                )
        if not isinstance(self.constraints, ConstraintsSpec):
            raise DesignSpecError("constraints must be a ConstraintsSpec")
        if self.loom_target is not None and not isinstance(
            self.loom_target, LoomTargetSpec
        ):
            raise DesignSpecError("loom_target must be a LoomTargetSpec or null")
        for name, item_type in (
            ("transformations", TransformationSpec),
            ("assumptions", Assumption),
            ("clarifications", Clarification),
            ("unsupported", UnsupportedItem),
        ):
            values = tuple(getattr(self, name))
            if any(not isinstance(item, item_type) for item in values):
                raise DesignSpecError(f"{name} contains an invalid item")
            object.__setattr__(self, name, values)
        if self.notes is not None and not isinstance(self.notes, str):
            raise DesignSpecError("notes must be a string or null")
        if self.application is not None and not isinstance(
            self.application, ApplicationSpec
        ):
            raise DesignSpecError("application must be an ApplicationSpec or null")
        if self.physical_dimensions is not None and not isinstance(
            self.physical_dimensions, PhysicalSizeSpec
        ):
            raise DesignSpecError(
                "physical_dimensions must be a PhysicalSizeSpec or null"
            )
        for creative_name, creative_type in (
            ("colourways", ColourwaySpec),
            ("motifs", MotifSpec),
            ("panels", PanelSpec),
        ):
            values = tuple(getattr(self, creative_name))
            if any(not isinstance(item, creative_type) for item in values):
                raise DesignSpecError(f"{creative_name} contains an invalid item")
            ids = [item.id for item in values]
            if len(ids) != len(set(ids)):
                raise DesignSpecError(f"{creative_name} ids must be unique")
            object.__setattr__(self, creative_name, values)
        if self.construction is not None and not isinstance(
            self.construction, ConstructionSpec
        ):
            raise DesignSpecError("construction must be a ConstructionSpec or null")
        motif_ids = {item.id for item in self.motifs}
        colourway_ids = {item.id for item in self.colourways}
        for panel in self.panels:
            if panel.motif is not None and panel.motif not in motif_ids:
                raise DesignSpecError(
                    f"panel {panel.id!r} references unknown motif {panel.motif!r}"
                )
            if panel.colourway is not None and panel.colourway not in colourway_ids:
                raise DesignSpecError(
                    f"panel {panel.id!r} references unknown colourway {panel.colourway!r}"
                )

        if not isinstance(self.provenance, Mapping):
            raise DesignSpecError("provenance must be an object")
        frozen_provenance: dict[str, FieldProvenance] = {}
        for key, item in self.provenance.items():
            if not isinstance(key, str) or not key:
                raise DesignSpecError("provenance keys must be non-empty strings")
            if isinstance(item, Mapping):
                frozen_provenance[key] = FieldProvenance.from_document(item)
            elif isinstance(item, FieldProvenance):
                frozen_provenance[key] = item
            else:
                raise DesignSpecError(f"provenance[{key!r}] must be a FieldProvenance")
        object.__setattr__(
            self, "provenance", MappingProxyType(frozen_provenance)
        )

        if self.status == DesignSpecStatus.CLARIFY and not self.clarifications:
            raise DesignSpecError("clarify status requires at least one clarification")
        if self.status == DesignSpecStatus.UNSUPPORTED and not self.unsupported:
            raise DesignSpecError("unsupported status requires at least one unsupported item")
        if self.status == DesignSpecStatus.OK:
            if self.clarifications:
                raise DesignSpecError("ok status cannot contain clarifications")
            if self.unsupported:
                raise DesignSpecError("ok status cannot contain unsupported items")
            self._validate_ok_contract()

    def _validate_ok_contract(self) -> None:
        if self.structure is None or self.repeat is None:
            raise DesignSpecError("ok DesignSpec requires structure and repeat")
        family = self.structure
        params = self.parameters
        repeat = self.repeat
        required_provenance = {"structure", "repeat"}
        if self.variant is not None:
            required_provenance.add("variant")
        for key in params:
            required_provenance.add(f"parameters.{key}")
        if self.dimensions is not None:
            required_provenance.add("dimensions")
        if self.yarn_warp is not None or self.yarn_weft is not None:
            required_provenance.add("yarn_systems")
        if not self.constraints.is_empty():
            required_provenance.add("constraints")
        if self.loom_target is not None and not self.loom_target.is_empty():
            required_provenance.add("loom_target")
        if self.transformations:
            required_provenance.add("transformations")
        if self.notes is not None:
            required_provenance.add("notes")
        if self.application is not None:
            required_provenance.add("application")
        if self.physical_dimensions is not None:
            required_provenance.add("physical_dimensions")
        if self.colourways:
            required_provenance.add("colourways")
        if self.motifs:
            required_provenance.add("motifs")
        if self.panels:
            required_provenance.add("panels")
        if self.construction is not None and not self.construction.is_empty():
            required_provenance.add("construction")
        missing = sorted(required_provenance - set(self.provenance))
        if missing:
            raise DesignSpecError(
                "missing provenance entry for: " + ", ".join(missing)
            )

        if family == "plain":
            if repeat.warp < 2 or repeat.weft < 2 or repeat.warp % 2 or repeat.weft % 2:
                raise DesignSpecError("plain weave requires even repeat >= 2x2")
        elif family == "basket":
            if (
                repeat.warp < 4
                or repeat.weft < 4
                or repeat.warp % 4
                or repeat.weft % 4
            ):
                raise DesignSpecError("2/2 basket requires a repeat multiple of 4x4")
        elif family == "twill":
            variant = self.variant
            if variant is None or variant not in TWILL_VARIANTS:
                raise DesignSpecError("twill requires variant 2/2, 2/1 or 3/1")
            period, warp_over, weft_over = TWILL_VARIANTS[variant]
            if params.get("warp_over") != warp_over or params.get("weft_over") != weft_over:
                raise DesignSpecError("twill warp_over/weft_over must match variant")
            if params.get("step") != 1:
                raise DesignSpecError("R1 twill requires step 1")
            if repeat.warp % period or repeat.weft % period:
                raise DesignSpecError(
                    f"twill {variant} repeat must be a multiple of {period}x{period}"
                )
        elif family == "satin":
            variant = self.variant
            if variant is None or variant not in SATIN_VARIANTS:
                raise DesignSpecError("satin requires variant 5-end or 8-end")
            period, move = SATIN_VARIANTS[variant]
            if params.get("move") != move:
                raise DesignSpecError("satin move must match variant")
            if repeat.warp != period or repeat.weft != period:
                raise DesignSpecError(
                    f"satin {variant} requires exactly a {period}x{period} repeat"
                )
            if params.get("face") not in _SUPPORTED_FACES:
                raise DesignSpecError("satin face must be warp or weft")
        elif family in ("diamond", "herringbone"):
            variant = self.variant
            if variant is None or variant not in TWILL_VARIANTS:
                raise DesignSpecError(f"{family} requires a twill variant")
            if params.get("base") != "twill":
                raise DesignSpecError(f"{family} base must be twill")
            period = TWILL_VARIANTS[variant][0]
            if family == "diamond":
                unit_warp = unit_weft = 2 * period
                block = params.get("block")
                if block is not None and block != period:
                    raise DesignSpecError("diamond block must equal the twill period")
            else:
                block = params.get("block", 4)
                if not isinstance(block, int) or block < 1:
                    raise DesignSpecError("herringbone block must be a positive integer")
                unit_warp = 2 * block
                unit_weft = period
            if repeat.warp % unit_warp or repeat.weft % unit_weft:
                raise DesignSpecError(
                    f"{family} repeat must be a multiple of {unit_warp}x{unit_weft}"
                )

    @property
    def design_spec_id(self) -> str:
        return "ds_" + sha256_hex(self.identity_document())[:24]

    @property
    def is_emittable(self) -> bool:
        return (
            self.status == DesignSpecStatus.OK
            and self.structure is not None
            and self.repeat is not None
            and not self.clarifications
            and not self.unsupported
        )

    def identity_document(self) -> dict[str, Any]:
        document: dict[str, Any] = {
            "schema_version": self.schema_version,
            "design_id": self.design_id,
            "status": self.status.value,
            "structure": self.structure,
            "variant": self.variant,
            "repeat": self.repeat.to_document() if self.repeat is not None else None,
            "dimensions": (
                self.dimensions.to_document() if self.dimensions is not None else None
            ),
            "parameters": _thaw(self.parameters),
            "yarn_systems": {
                "warp": (
                    self.yarn_warp.to_document()
                    if self.yarn_warp is not None
                    else None
                ),
                "weft": (
                    self.yarn_weft.to_document()
                    if self.yarn_weft is not None
                    else None
                ),
            },
            "constraints": self.constraints.to_document(),
            "loom_target": (
                self.loom_target.to_document() if self.loom_target is not None else None
            ),
            "transformations": [item.to_document() for item in self.transformations],
            "assumptions": [item.to_document() for item in self.assumptions],
            "clarifications": [item.to_document() for item in self.clarifications],
            "unsupported": [item.to_document() for item in self.unsupported],
            "provenance": {
                key: value.to_document()
                for key, value in sorted(self.provenance.items())
            },
            "notes": self.notes,
        }
        # Creative fields are additive and optional: omit them when absent so
        # canonical documents/hashes of non-creative P6 specs are unchanged.
        if self.application is not None:
            document["application"] = self.application.to_document()
        if self.physical_dimensions is not None:
            document["physical_dimensions"] = self.physical_dimensions.to_document()
        if self.colourways:
            document["colourways"] = [item.to_document() for item in self.colourways]
        if self.motifs:
            document["motifs"] = [item.to_document() for item in self.motifs]
        if self.panels:
            document["panels"] = [item.to_document() for item in self.panels]
        if self.construction is not None:
            document["construction"] = self.construction.to_document()
        return document

    def to_document(self) -> dict[str, Any]:
        document = self.identity_document()
        document["design_spec_id"] = self.design_spec_id
        return document

    def canonical_json(self) -> str:
        return canonical_json(self.to_document())

    def content_hash(self) -> str:
        return sha256_hex(self.identity_document())

    def verify(self) -> bool:
        try:
            DesignSpec.from_document(self.to_document())
        except (DesignSpecError, TypeError, ValueError):
            return False
        return True

    @classmethod
    def from_document(cls, document: Mapping[str, Any]) -> DesignSpec:
        if not isinstance(document, Mapping):
            raise DesignSpecError("DesignSpec document must be an object")
        unknown = set(document) - _SPEC_DOCUMENT_FIELDS
        if unknown:
            raise DesignSpecError(
                "unknown DesignSpec field(s): "
                + ", ".join(sorted(str(k) for k in unknown))
            )
        try:
            schema_version = document.get("schema_version", DESIGN_SPEC_SCHEMA_VERSION)
            if not isinstance(schema_version, str):
                raise DesignSpecError("schema_version must be a string")
            raw_status = document.get("status")
            if not isinstance(raw_status, str):
                raise DesignSpecError("status must be a string")
            raw_structure = document.get("structure")
            if raw_structure is not None and not isinstance(raw_structure, str):
                raise DesignSpecError("structure must be a string or null")
            raw_variant = document.get("variant")
            if raw_variant is not None and not isinstance(raw_variant, str):
                raise DesignSpecError("variant must be a string or null")
            raw_repeat = document.get("repeat")
            repeat = None if raw_repeat is None else RepeatSpec.from_document(raw_repeat)
            raw_dimensions = document.get("dimensions")
            dimensions = (
                None
                if raw_dimensions is None
                else RepeatSpec.from_document(raw_dimensions)
            )
            raw_params = document.get("parameters", {})
            if not isinstance(raw_params, Mapping):
                raise DesignSpecError("parameters must be an object")
            raw_yarns = document.get("yarn_systems", {})
            if not isinstance(raw_yarns, Mapping):
                raise DesignSpecError("yarn_systems must be an object")
            unknown_yarns = set(raw_yarns) - {"warp", "weft"}
            if unknown_yarns:
                raise DesignSpecError("yarn_systems may contain only warp and weft")
            raw_warp = raw_yarns.get("warp")
            raw_weft = raw_yarns.get("weft")
            warp = (
                None
                if raw_warp is None
                else YarnSystemSpec.from_document(raw_warp)
            )
            weft = (
                None
                if raw_weft is None
                else YarnSystemSpec.from_document(raw_weft)
            )
            raw_constraints = document.get("constraints", {})
            constraints = (
                ConstraintsSpec()
                if not raw_constraints
                else ConstraintsSpec.from_document(raw_constraints)
            )
            raw_loom = document.get("loom_target")
            loom_target = (
                None if raw_loom is None else LoomTargetSpec.from_document(raw_loom)
            )
            raw_transforms = document.get("transformations", [])
            if not isinstance(raw_transforms, list):
                raise DesignSpecError("transformations must be a list")
            transformations = tuple(
                TransformationSpec.from_document(item) for item in raw_transforms
            )
            raw_assumptions = document.get("assumptions", [])
            if not isinstance(raw_assumptions, list):
                raise DesignSpecError("assumptions must be a list")
            assumptions = tuple(
                Assumption.from_document(item) for item in raw_assumptions
            )
            raw_clarifications = document.get("clarifications", [])
            if not isinstance(raw_clarifications, list):
                raise DesignSpecError("clarifications must be a list")
            clarifications = tuple(
                Clarification.from_document(item) for item in raw_clarifications
            )
            raw_unsupported = document.get("unsupported", [])
            if not isinstance(raw_unsupported, list):
                raise DesignSpecError("unsupported must be a list")
            unsupported = tuple(
                UnsupportedItem.from_document(item) for item in raw_unsupported
            )
            raw_provenance = document.get("provenance", {})
            provenance = {
                str(key): FieldProvenance.from_document(item)
                for key, item in _require_mapping(
                    raw_provenance, "provenance"
                ).items()
            }
            raw_notes = document.get("notes")
            if raw_notes is not None and not isinstance(raw_notes, str):
                raise DesignSpecError("notes must be a string or null")
            raw_design_id = document.get("design_id")
            if raw_design_id is not None and not isinstance(raw_design_id, str):
                raise DesignSpecError("design_id must be a string or null")
            raw_application = document.get("application")
            application = (
                None
                if raw_application is None
                else ApplicationSpec.from_document(raw_application)
            )
            raw_physical = document.get("physical_dimensions")
            physical_dimensions = (
                None
                if raw_physical is None
                else PhysicalSizeSpec.from_document(raw_physical)
            )
            raw_colourways = document.get("colourways", [])
            if not isinstance(raw_colourways, list):
                raise DesignSpecError("colourways must be a list")
            colourways = tuple(
                ColourwaySpec.from_document(item) for item in raw_colourways
            )
            raw_motifs = document.get("motifs", [])
            if not isinstance(raw_motifs, list):
                raise DesignSpecError("motifs must be a list")
            motifs = tuple(MotifSpec.from_document(item) for item in raw_motifs)
            raw_panels = document.get("panels", [])
            if not isinstance(raw_panels, list):
                raise DesignSpecError("panels must be a list")
            panels = tuple(PanelSpec.from_document(item) for item in raw_panels)
            raw_construction = document.get("construction")
            construction = (
                None
                if raw_construction is None
                else ConstructionSpec.from_document(raw_construction)
            )
            spec = cls(
                status=DesignSpecStatus(raw_status),
                structure=raw_structure,
                variant=raw_variant,
                repeat=repeat,
                dimensions=dimensions,
                parameters=cast("Mapping[str, object]", raw_params),
                yarn_warp=warp,
                yarn_weft=weft,
                constraints=constraints,
                loom_target=loom_target,
                transformations=transformations,
                assumptions=assumptions,
                clarifications=clarifications,
                unsupported=unsupported,
                provenance=provenance,
                notes=raw_notes,
                design_id=raw_design_id,
                schema_version=schema_version,
                application=application,
                physical_dimensions=physical_dimensions,
                colourways=colourways,
                motifs=motifs,
                panels=panels,
                construction=construction,
            )
        except DesignSpecError:
            raise
        except (KeyError, TypeError, ValueError) as error:
            raise DesignSpecError(f"malformed DesignSpec: {error}") from error
        recorded_id = document.get("design_spec_id")
        if recorded_id is not None and recorded_id != spec.design_spec_id:
            raise DesignSpecError("recorded design_spec_id does not match DesignSpec")
        return spec


def _provenance_for(
    raw_provenance: Mapping[str, object],
    field_name: str,
    *,
    default_source: ProvenanceSource,
    default_rationale: str,
) -> FieldProvenance:
    if field_name in raw_provenance:
        return FieldProvenance.from_document(raw_provenance[field_name])
    return FieldProvenance(default_source, default_rationale)


def normalize_design_spec(raw: Mapping[str, object]) -> DesignSpec:
    """Validate/normalize an extraction candidate into a canonical DesignSpec.

    Explicit values supplied by the caller keep explicit provenance; domain
    derivations (e.g. variant -> float counts) are marked inferred; supported
    documented defaults are marked defaulted. Missing/conflicting required
    fields become clarification requests; out-of-registry requests become
    unsupported items. Malformed schema/types raise ``DesignSpecError``.
    """
    if isinstance(raw, DesignSpec):
        return raw
    if not isinstance(raw, Mapping):
        raise DesignSpecError("DesignSpec candidate must be an object")
    unknown = set(raw) - _INPUT_FIELDS
    if unknown:
        raise DesignSpecError(
            "unknown DesignSpec candidate field(s): "
            + ", ".join(sorted(str(k) for k in unknown))
        )
    if "schema_version" in raw and raw["schema_version"] != DESIGN_SPEC_SCHEMA_VERSION:
        raise DesignSpecError(
            f"unsupported DesignSpec schema version {raw['schema_version']!r}"
        )
    raw_prov = raw.get("provenance", {})
    prov_mapping = _require_mapping(raw_prov, "provenance")
    provenance: dict[str, FieldProvenance] = {}

    def prov(
        field_name: str,
        source: ProvenanceSource = ProvenanceSource.EXPLICIT,
        rationale: str = "stated in input",
    ) -> None:
        if field_name in prov_mapping:
            provenance[field_name] = FieldProvenance.from_document(
                prov_mapping[field_name]
            )
        else:
            provenance[field_name] = FieldProvenance(source, rationale)

    def explicit_set(field_name: str) -> bool:
        return field_name in raw and raw[field_name] is not None

    for key, item in prov_mapping.items():
        if not isinstance(key, str):
            raise DesignSpecError("provenance keys must be strings")
        provenance[key] = FieldProvenance.from_document(item)

    design_id = raw.get("design_id")
    if design_id is not None:
        if not isinstance(design_id, str):
            raise DesignSpecError("design_id must be a string or null")
        prov("design_id")
    status_raw = raw.get("status")
    if status_raw is not None and not isinstance(status_raw, str):
        raise DesignSpecError("status must be a string")
    if status_raw is not None:
        try:
            status = DesignSpecStatus(status_raw)
        except ValueError as error:
            raise DesignSpecError(f"unsupported status {status_raw!r}") from error
    else:
        status = DesignSpecStatus.OK

    structure_raw = raw.get("structure")
    structure: str | None
    if structure_raw is None:
        structure = None
    elif not isinstance(structure_raw, str):
        raise DesignSpecError("structure must be a string or null")
    else:
        structure_raw = structure_raw.strip().lower()
        structure = structure_raw if structure_raw in STRUCTURE_SPECS else None
        if structure is None and status == DesignSpecStatus.OK:
            status = DesignSpecStatus.UNSUPPORTED
    if structure is not None:
        prov("structure")

    variant_raw = raw.get("variant")
    variant: str | None = None
    if variant_raw is not None:
        if not isinstance(variant_raw, str):
            raise DesignSpecError("variant must be a string or null")
        variant = variant_raw.strip()
        if structure is not None and not STRUCTURE_SPECS[structure].supports(variant):
            status = DesignSpecStatus.UNSUPPORTED

    repeat_raw = raw.get("repeat")
    repeat = None if repeat_raw is None else RepeatSpec.from_document(repeat_raw)
    if repeat is not None:
        prov("repeat")
    dimensions_raw = raw.get("dimensions")
    dimensions = (
        None if dimensions_raw is None else RepeatSpec.from_document(dimensions_raw)
    )
    if dimensions is not None:
        prov("dimensions")

    params_raw = raw.get("parameters", {})
    if params_raw is None:
        params_raw = {}
    params_map = _require_mapping(params_raw, "parameters")
    params = _parse_parameters(structure, params_map)

    def set_param(
        key: str,
        value: object,
        source: ProvenanceSource,
        rationale: str,
    ) -> None:
        params[key] = value
        provenance[f"parameters.{key}"] = FieldProvenance(source, rationale)

    clarifications = [
        Clarification.from_document(item)
        for item in cast("Sequence[object]", raw.get("clarifications", []) or [])
    ]
    unsupported = [
        UnsupportedItem.from_document(item)
        for item in cast("Sequence[object]", raw.get("unsupported", []) or [])
    ]
    assumptions = tuple(
        Assumption.from_document(item)
        for item in cast("Sequence[object]", raw.get("assumptions", []) or [])
    )
    transformations = tuple(
        TransformationSpec.from_document(item)
        for item in cast("Sequence[object]", raw.get("transformations", []) or [])
    )
    if transformations:
        prov("transformations")
    raw_notes = raw.get("notes")
    if raw_notes is not None and not isinstance(raw_notes, str):
        raise DesignSpecError("notes must be a string or null")
    if raw_notes is not None:
        prov("notes")
    raw_yarns = raw.get("yarn_systems")
    yarn_warp = yarn_weft = None
    if raw_yarns is not None:
        yarn_map = _require_mapping(raw_yarns, "yarn_systems")
        if set(yarn_map) - {"warp", "weft"}:
            raise DesignSpecError("yarn_systems may contain only warp and weft")
        if yarn_map.get("warp") is not None:
            yarn_warp = YarnSystemSpec.from_document(yarn_map["warp"])
        if yarn_map.get("weft") is not None:
            yarn_weft = YarnSystemSpec.from_document(yarn_map["weft"])
        if yarn_warp is not None or yarn_weft is not None:
            prov("yarn_systems")
    raw_constraints = raw.get("constraints")
    constraints = ConstraintsSpec()
    if raw_constraints is not None:
        constraints = ConstraintsSpec.from_document(raw_constraints)
        if not constraints.is_empty():
            prov("constraints")
    raw_loom = raw.get("loom_target")
    loom_target = None
    if raw_loom is not None:
        loom_target = LoomTargetSpec.from_document(raw_loom)
        if not loom_target.is_empty():
            prov("loom_target")
    raw_application = raw.get("application")
    application = None
    if raw_application is not None:
        application = ApplicationSpec.from_document(raw_application)
        prov("application")
    raw_physical = raw.get("physical_dimensions")
    physical_dimensions = None
    if raw_physical is not None:
        physical_dimensions = PhysicalSizeSpec.from_document(raw_physical)
        prov("physical_dimensions")
    raw_colourways = raw.get("colourways")
    colourways: tuple[ColourwaySpec, ...] = ()
    if raw_colourways is not None:
        if not isinstance(raw_colourways, list):
            raise DesignSpecError("colourways must be a list")
        colourways = tuple(
            ColourwaySpec.from_document(item) for item in raw_colourways
        )
        if colourways:
            prov("colourways")
    raw_motifs = raw.get("motifs")
    motifs: tuple[MotifSpec, ...] = ()
    if raw_motifs is not None:
        if not isinstance(raw_motifs, list):
            raise DesignSpecError("motifs must be a list")
        motifs = tuple(MotifSpec.from_document(item) for item in raw_motifs)
        if motifs:
            prov("motifs")
    raw_panels = raw.get("panels")
    panels: tuple[PanelSpec, ...] = ()
    if raw_panels is not None:
        if not isinstance(raw_panels, list):
            raise DesignSpecError("panels must be a list")
        panels = tuple(PanelSpec.from_document(item) for item in raw_panels)
        if panels:
            prov("panels")
    raw_construction = raw.get("construction")
    construction = None
    if raw_construction is not None:
        construction = ConstructionSpec.from_document(raw_construction)
        if not construction.is_empty():
            prov("construction")

    # Unsupported structure / variant handling.
    if structure_raw is not None and structure is None and structure_raw not in STRUCTURE_SPECS:
        status = DesignSpecStatus.UNSUPPORTED
        if not any(item.item == structure_raw for item in unsupported):
            unsupported.append(
                UnsupportedItem(
                    item=structure_raw,
                    reason="structure family is outside the frozen R1 registry",
                    supported=SUPPORTED_STRUCTURES,
                )
            )
    if (
        structure is not None
        and variant_raw is not None
        and variant is not None
        and not STRUCTURE_SPECS[structure].supports(variant)
    ):
        status = DesignSpecStatus.UNSUPPORTED
        if not any(item.item == f"{structure} {variant}" for item in unsupported):
            unsupported.append(
                UnsupportedItem(
                    item=f"{structure} {variant}",
                    reason="variant is outside the frozen R1 structure registry",
                    supported=tuple(STRUCTURE_SPECS[structure].variants),
                )
            )
        variant = None
    if status == DesignSpecStatus.OK and structure is None:
        status = DesignSpecStatus.CLARIFY
        clarifications.append(
            Clarification(
                question="Which structure would you like to weave?",
                field="structure",
                reason="No supported structure was identified.",
                candidates=SUPPORTED_STRUCTURES,
            )
        )

    if status == DesignSpecStatus.OK and structure is not None:
        assert structure in STRUCTURE_SPECS
        if structure in ("plain", "basket"):
            expected_variant = "plain" if structure == "plain" else "2/2"
            if variant is None:
                variant = expected_variant
                prov(
                    "variant",
                    ProvenanceSource.DEFAULTED,
                    f"single R1 variant for {structure}",
                )
            elif variant != expected_variant:
                status = DesignSpecStatus.UNSUPPORTED
                unsupported.append(
                    UnsupportedItem(
                        item=f"{structure} {variant}",
                        reason="variant is outside the frozen R1 structure registry",
                        supported=(expected_variant,),
                    )
                )
            if repeat is None:
                repeat = (
                    RepeatSpec(warp=2, weft=2)
                    if structure == "plain"
                    else RepeatSpec(warp=4, weft=4)
                )
                prov(
                    "repeat",
                    ProvenanceSource.DEFAULTED,
                    f"documented minimum structural repeat for {structure}",
                )
        elif structure == "twill":
            if variant is None:
                wo = params.get("warp_over")
                fo = params.get("weft_over")
                if isinstance(wo, int) and isinstance(fo, int):
                    matched = [
                        name
                        for name in TWILL_VARIANTS
                        if TWILL_VARIANTS[name][1] == wo
                        and TWILL_VARIANTS[name][2] == fo
                    ]
                    if not matched:
                        status = DesignSpecStatus.UNSUPPORTED
                        unsupported.append(
                            UnsupportedItem(
                                item=f"twill {wo}/{fo}",
                                reason="twill float counts are outside the frozen R1 variants",
                                supported=tuple(TWILL_VARIANTS),
                            )
                        )
                    else:
                        variant = matched[0]
                        prov(
                            "variant",
                            ProvenanceSource.INFERRED,
                            "derived from warp_over/weft_over and frozen D-11 variant mapping",
                        )
                else:
                    status = DesignSpecStatus.CLARIFY
                    clarifications.append(
                        Clarification(
                            question="Which twill variant would you like (2/2, 2/1, or 3/1)?",
                            field="variant",
                            reason="Twill requires a supported variant or float counts.",
                            candidates=tuple(TWILL_VARIANTS),
                        )
                    )
            elif variant not in TWILL_VARIANTS:
                status = DesignSpecStatus.UNSUPPORTED
                unsupported.append(
                    UnsupportedItem(
                        item=f"twill {variant}",
                        reason="variant is outside the frozen R1 registry",
                        supported=tuple(TWILL_VARIANTS),
                    )
                )
            if (
                status == DesignSpecStatus.OK
                and variant is not None
                and variant in TWILL_VARIANTS
            ):
                period, wo, fo = TWILL_VARIANTS[variant]
                for key, expected, rationale in (
                    ("warp_over", wo, f"inferred from frozen D-11 twill variant {variant}"),
                    ("weft_over", fo, f"inferred from frozen D-11 twill variant {variant}"),
                ):
                    current = params.get(key)
                    if current is None:
                        set_param(
                            key,
                            expected,
                            ProvenanceSource.INFERRED,
                            rationale,
                        )
                    elif current != expected:
                        status = DesignSpecStatus.CLARIFY
                        clarifications.append(
                            Clarification(
                                question=f"Should {key} be {expected} for twill {variant}?",
                                field=f"parameters.{key}",
                                reason=f"{key}={current} conflicts with twill {variant}.",
                                candidates=(str(expected),),
                            )
                        )
                step = params.get("step")
                if step is None:
                    set_param(
                        "step",
                        1,
                        ProvenanceSource.DEFAULTED,
                        "R1 twill step is fixed at 1 (D-11)",
                    )
                elif step != 1:
                    status = DesignSpecStatus.UNSUPPORTED
                    unsupported.append(
                        UnsupportedItem(
                            item=f"twill step={step}",
                            reason="R1 twill supports only step 1",
                            supported=("1",),
                        )
                    )
                if params.get("direction") is None:
                    set_param(
                        "direction",
                        "right",
                        ProvenanceSource.DEFAULTED,
                        "R1 twill default direction is right",
                    )
                if repeat is None:
                    repeat = RepeatSpec(warp=period, weft=period)
                    prov(
                        "repeat",
                        ProvenanceSource.DEFAULTED,
                        f"structural repeat period for twill {variant}",
                    )
                elif repeat.warp % period or repeat.weft % period:
                    status = DesignSpecStatus.CLARIFY
                    clarifications.append(
                        Clarification(
                            question=f"Should the repeat be a multiple of {period}x{period}?",
                            field="repeat",
                            reason=(
                                f"Twill {variant} repeat must be a whole multiple of "
                                f"{period}x{period}."
                            ),
                            candidates=(f"{period}x{period}",),
                        )
                    )
        elif structure == "satin":
            if variant is None:
                move = params.get("move")
                if isinstance(move, int):
                    matched_variants = [
                        name
                        for name, (_, expected_move) in SATIN_VARIANTS.items()
                        if expected_move == move
                    ]
                    if len(matched_variants) == 1:
                        variant = matched_variants[0]
                        prov(
                            "variant",
                            ProvenanceSource.INFERRED,
                            "derived from move and frozen D-11 satin variants",
                        )
                    else:
                        status = DesignSpecStatus.UNSUPPORTED
                        unsupported.append(
                            UnsupportedItem(
                                item=f"satin move={move}",
                                reason="satin move is outside the frozen R1 variants",
                                supported=tuple(
                                    str(m) for _, m in SATIN_VARIANTS.values()
                                ),
                            )
                        )
                else:
                    status = DesignSpecStatus.CLARIFY
                    clarifications.append(
                        Clarification(
                            question=(
                                "Which satin variant or move would you like "
                                "(5-end move 2 or 8-end move 3)?"
                            ),
                            field="variant",
                            reason="Satin requires a supported variant or move.",
                            candidates=tuple(SATIN_VARIANTS),
                        )
                    )
            elif variant not in SATIN_VARIANTS:
                status = DesignSpecStatus.UNSUPPORTED
                unsupported.append(
                    UnsupportedItem(
                        item=f"satin {variant}",
                        reason="variant is outside the frozen R1 registry",
                        supported=tuple(SATIN_VARIANTS),
                    )
                )
            if (
                status == DesignSpecStatus.OK
                and variant is not None
                and variant in SATIN_VARIANTS
            ):
                period, move = SATIN_VARIANTS[variant]
                current_move = params.get("move")
                if current_move is None:
                    set_param(
                        "move",
                        move,
                        ProvenanceSource.INFERRED,
                        f"inferred from frozen D-11 satin variant {variant}",
                    )
                elif current_move != move:
                    status = DesignSpecStatus.CLARIFY
                    clarifications.append(
                        Clarification(
                            question=f"Should move be {move} for satin {variant}?",
                            field="parameters.move",
                            reason=f"move={current_move} conflicts with satin {variant}.",
                            candidates=(str(move),),
                        )
                    )
                if params.get("face") is None:
                    set_param(
                        "face",
                        "warp",
                        ProvenanceSource.DEFAULTED,
                        "R1 satin default face is warp",
                    )
                if repeat is None:
                    repeat = RepeatSpec(warp=period, weft=period)
                    prov(
                        "repeat",
                        ProvenanceSource.DEFAULTED,
                        f"satin {variant} requires exactly {period}x{period}",
                    )
                elif repeat.warp != period or repeat.weft != period:
                    status = DesignSpecStatus.CLARIFY
                    clarifications.append(
                        Clarification(
                            question=f"Should the repeat be {period}x{period} for satin {variant}?",
                            field="repeat",
                            reason=f"Satin {variant} requires exactly {period}x{period}.",
                            candidates=(f"{period}x{period}",),
                        )
                    )
        elif structure in ("diamond", "herringbone"):
            if params.get("base") is None:
                set_param(
                    "base",
                    "twill",
                    ProvenanceSource.DEFAULTED,
                    f"{structure} base is twill in D-11",
                )
            elif params.get("base") != "twill":
                raise DesignSpecError(f"{structure} base must be 'twill'")
            if variant is None:
                status = DesignSpecStatus.CLARIFY
                clarifications.append(
                    Clarification(
                        question=(
                            f"Which twill base variant should {structure} use "
                            "(2/2, 2/1, or 3/1)?"
                        ),
                        field="variant",
                        reason=f"{structure} requires a supported base twill variant.",
                        candidates=tuple(TWILL_VARIANTS),
                    )
                )
            elif variant not in TWILL_VARIANTS:
                status = DesignSpecStatus.UNSUPPORTED
                unsupported.append(
                    UnsupportedItem(
                        item=f"{structure} {variant}",
                        reason="base twill variant is outside the frozen R1 registry",
                        supported=tuple(TWILL_VARIANTS),
                    )
                )
            if status == DesignSpecStatus.OK:
                assert variant is not None and variant in TWILL_VARIANTS
                period = TWILL_VARIANTS[variant][0]
                if structure == "diamond":
                    block = params.get("block")
                    if block is not None and block != period:
                        status = DesignSpecStatus.CLARIFY
                        clarifications.append(
                            Clarification(
                                question=f"Should the diamond block be {period}?",
                                field="parameters.block",
                                reason=f"Diamond block must equal base twill period {period}.",
                                candidates=(str(period),),
                            )
                        )
                    unit_warp = unit_weft = 2 * period
                else:
                    block = params.get("block")
                    if block is None:
                        set_param(
                            "block",
                            4,
                            ProvenanceSource.DEFAULTED,
                            "R1 herringbone default block is 4 (D-11)",
                        )
                        block = 4
                    unit_warp = 2 * cast("int", block)
                    unit_weft = period
                if repeat is None:
                    repeat = RepeatSpec(warp=unit_warp, weft=unit_weft)
                    prov(
                        "repeat",
                        ProvenanceSource.DEFAULTED,
                        f"{structure} {variant} structural repeat unit",
                    )
                elif repeat.warp % unit_warp or repeat.weft % unit_weft:
                    status = DesignSpecStatus.CLARIFY
                    clarifications.append(
                        Clarification(
                            question=f"Should the repeat be a multiple of {unit_warp}x{unit_weft}?",
                            field="repeat",
                            reason=(
                                f"{structure.capitalize()} {variant} repeat must be a whole "
                                f"multiple of {unit_warp}x{unit_weft}."
                            ),
                            candidates=(f"{unit_warp}x{unit_weft}",),
                        )
                    )

    if status == DesignSpecStatus.OK and repeat is None:
        status = DesignSpecStatus.CLARIFY
        clarifications.append(
            Clarification(
                question="What repeat size should be used?",
                field="repeat",
                reason="No explicit or documented default repeat is available.",
                candidates=("2x2", "4x4"),
            )
        )
    if (
        status == DesignSpecStatus.OK
        and dimensions is not None
        and repeat is not None
        and (dimensions.warp % repeat.warp or dimensions.weft % repeat.weft)
    ):
        status = DesignSpecStatus.CLARIFY
        clarifications.append(
            Clarification(
                question="Should dimensions be whole multiples of the declared repeat?",
                field="dimensions",
                reason=(
                    "Generated dimensions must be whole multiples of the declared "
                    "repeat."
                ),
                candidates=(f"multiples of {repeat.warp}x{repeat.weft}",),
            )
        )
        # The conflicting value is not part of the accepted partial spec; the
        # clarification carries the conflict so the DesignSpec invariant holds.
        dimensions = None
        provenance.pop("dimensions", None)

    if status == DesignSpecStatus.CLARIFY and not clarifications:
        clarifications.append(
            Clarification(
                question="Which structure would you like to weave?",
                field="structure",
                reason="No supported structure was identified.",
                candidates=SUPPORTED_STRUCTURES,
            )
        )
    if status == DesignSpecStatus.UNSUPPORTED and not unsupported:
        unsupported.append(
            UnsupportedItem(
                item=str(raw.get("structure") or "request"),
                reason="requested feature is outside the frozen R1 registry",
                supported=SUPPORTED_STRUCTURES,
            )
        )
    # Keep only provenance entries belonging to meaningful set fields and params.
    allowed_prov_keys = {
        "design_id",
        "structure",
        "variant",
        "repeat",
        "dimensions",
        "yarn_systems",
        "constraints",
        "loom_target",
        "transformations",
        "notes",
        "application",
        "physical_dimensions",
        "colourways",
        "motifs",
        "panels",
        "construction",
        *{f"parameters.{key}" for key in params},
    }
    provenance = {
        key: value for key, value in provenance.items() if key in allowed_prov_keys
    }
    if structure is not None:
        provenance.setdefault(
            "structure", FieldProvenance(ProvenanceSource.EXPLICIT, "stated in input")
        )
    if repeat is not None:
        provenance.setdefault(
            "repeat", FieldProvenance(ProvenanceSource.EXPLICIT, "stated in input")
        )
    if variant is not None:
        provenance.setdefault(
            "variant", FieldProvenance(ProvenanceSource.EXPLICIT, "stated in input")
        )
    for key in params:
        provenance.setdefault(
            f"parameters.{key}", FieldProvenance(ProvenanceSource.EXPLICIT, "stated in input")
        )
    return DesignSpec(
        status=status,
        structure=structure,
        variant=variant,
        repeat=repeat,
        dimensions=dimensions,
        parameters=params,
        yarn_warp=yarn_warp,
        yarn_weft=yarn_weft,
        constraints=constraints,
        loom_target=loom_target,
        transformations=transformations,
        assumptions=assumptions,
        clarifications=tuple(clarifications),
        unsupported=tuple(unsupported),
        provenance=provenance,
        notes=raw_notes,
        design_id=design_id,
        schema_version=DESIGN_SPEC_SCHEMA_VERSION,
        application=application,
        physical_dimensions=physical_dimensions,
        colourways=colourways,
        motifs=motifs,
        panels=panels,
        construction=construction,
    )


def design_spec_json_schema() -> dict[str, object]:
    """Return a copy of the versioned JSON Schema describing DesignSpec."""
    repeat_schema = {
        "type": "object",
        "additionalProperties": False,
        "required": ["warp", "weft"],
        "properties": {
            "warp": {"type": "integer", "minimum": 1, "maximum": MAX_REPEAT},
            "weft": {"type": "integer", "minimum": 1, "maximum": MAX_REPEAT},
        },
    }
    provenance_schema = {
        "type": "object",
        "additionalProperties": {
            "type": "object",
            "additionalProperties": False,
            "required": ["source"],
            "properties": {
                "source": {
                    "enum": [item.value for item in ProvenanceSource]
                },
                "rationale": {"type": ["string", "null"]},
            },
        },
    }
    yarn_schema = {
        "type": ["object", "null"],
        "additionalProperties": False,
        "required": [
            "system",
            "material",
            "colours",
            "colour_repeat",
            "repeat_sequence",
            "density",
        ],
        "properties": {
            "system": {"enum": ["warp", "weft"]},
            "material": {"type": ["string", "null"]},
            "colours": {"type": "array", "items": {"type": "string"}},
            "colour_repeat": {"type": "array", "items": {"type": "string"}},
            "repeat_sequence": {"type": "array", "items": {"type": "string"}},
            "density": {
                "oneOf": [
                    {"type": "null"},
                    {
                        "type": "object",
                        "additionalProperties": False,
                        "required": ["amount", "unit"],
                        "properties": {
                            "amount": {"type": "integer", "minimum": 1},
                            "unit": {"enum": ["ends_per_cm", "picks_per_cm"]},
                        },
                    },
                ]
            },
        },
    }
    schema: dict[str, object] = {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "$id": DESIGN_SPEC_SCHEMA_ID,
        "title": "WEAVE DesignSpec 1.0",
        "description": (
            "Versioned normalized interpretation contract with field provenance, "
            "clarifications, assumptions and explicit unsupported items. Optional "
            "creative fields (application, physical dimensions, colourways, motifs, "
            "panels and construction) are additive and omitted when absent."
        ),
        "type": "object",
        "additionalProperties": False,
        "required": sorted(_BASE_INPUT_FIELDS),
        "properties": {
            "schema_version": {"const": DESIGN_SPEC_SCHEMA_VERSION},
            "design_id": {"type": ["string", "null"]},
            "status": {"enum": [item.value for item in DesignSpecStatus]},
            "structure": {
                "enum": ["plain", "twill", "basket", "satin", "diamond", "herringbone", None]
            },
            "variant": {"type": ["string", "null"]},
            "repeat": {"oneOf": [{"type": "null"}, repeat_schema]},
            "dimensions": {"oneOf": [{"type": "null"}, repeat_schema]},
            "parameters": {"type": "object"},
            "yarn_systems": {
                "type": "object",
                "additionalProperties": False,
                "properties": {"warp": yarn_schema, "weft": yarn_schema},
            },
            "constraints": {
                "type": "object",
                "additionalProperties": False,
                "properties": {
                    "max_float_warp": {"type": ["integer", "null"], "minimum": 1},
                    "max_float_weft": {"type": ["integer", "null"], "minimum": 1},
                    "symmetry": {"enum": [*_SUPPORTED_SYMMETRY, None]},
                    "require_periodic_repeat": {"type": ["boolean", "null"]},
                    "max_shafts": {"type": ["integer", "null"], "minimum": 1},
                    "max_treadles": {"type": ["integer", "null"], "minimum": 0},
                },
            },
            "loom_target": {"type": ["object", "null"]},
            "transformations": {"type": "array", "items": {"type": "object"}},
            "assumptions": {"type": "array", "items": {"type": "object"}},
            "clarifications": {"type": "array", "items": {"type": "object"}},
            "unsupported": {"type": "array", "items": {"type": "object"}},
            "provenance": provenance_schema,
            "notes": {"type": ["string", "null"]},
            "design_spec_id": {"type": "string"},
            "application": {
                "oneOf": [
                    {"type": "null"},
                    {
                        "type": "object",
                        "additionalProperties": False,
                        "required": ["product"],
                        "properties": {
                            "product": {"type": "string", "minLength": 1},
                            "use": {"type": ["string", "null"]},
                            "style": {"type": ["string", "null"]},
                        },
                    },
                ]
            },
            "physical_dimensions": {
                "oneOf": [
                    {"type": "null"},
                    {
                        "type": "object",
                        "additionalProperties": False,
                        "required": ["width_cm", "length_cm"],
                        "properties": {
                            "width_cm": {"type": "integer", "minimum": 1},
                            "length_cm": {"type": "integer", "minimum": 1},
                        },
                    },
                ]
            },
            "colourways": {
                "type": "array",
                "items": {
                    "type": "object",
                    "additionalProperties": False,
                    "required": ["id"],
                    "properties": {
                        "id": {"type": "string"},
                        "warp": {"type": "array", "items": {"type": "string"}},
                        "weft": {"type": "array", "items": {"type": "string"}},
                    },
                },
            },
            "motifs": {
                "type": "array",
                "items": {
                    "type": "object",
                    "additionalProperties": False,
                    "required": ["id", "kind", "width", "height"],
                    "properties": {
                        "id": {"type": "string"},
                        "kind": {"enum": list(CREATIVE_MOTIF_KINDS)},
                        "width": {"type": "integer", "minimum": 1},
                        "height": {"type": "integer", "minimum": 1},
                        "effect": {"enum": list(MOTIF_EFFECTS)},
                        "rows": {"type": "array", "items": {"type": "string"}},
                        "palette": {
                            "type": "object",
                            "additionalProperties": {"type": "string"},
                        },
                        "cell": {"type": ["integer", "null"], "minimum": 1},
                        "period": {"type": ["integer", "null"], "minimum": 1},
                        "direction": {"enum": ["vertical", "horizontal", None]},
                        "margin": {"type": ["integer", "null"], "minimum": 1},
                    },
                },
            },
            "panels": {
                "type": "array",
                "items": {
                    "type": "object",
                    "additionalProperties": False,
                    "required": ["id", "region"],
                    "properties": {
                        "id": {"type": "string"},
                        "region": {
                            "type": "object",
                            "additionalProperties": False,
                            "required": ["x", "y", "width", "height"],
                            "properties": {
                                "x": {"type": "integer", "minimum": 0},
                                "y": {"type": "integer", "minimum": 0},
                                "width": {"type": "integer", "minimum": 1},
                                "height": {"type": "integer", "minimum": 1},
                            },
                        },
                        "motif": {"type": ["string", "null"]},
                        "colourway": {"type": ["string", "null"]},
                        "tile": {"type": "boolean"},
                        "label": {"type": ["string", "null"]},
                    },
                },
            },
            "construction": {
                "oneOf": [
                    {"type": "null"},
                    {
                        "type": "object",
                        "additionalProperties": False,
                        "properties": {
                            "finish": {"type": ["string", "null"]},
                            "join": {"type": ["string", "null"]},
                            "layers": {"type": "integer", "minimum": 1},
                            "notes": {"type": ["string", "null"]},
                        },
                    },
                ]
            },
        },
    }
    return copy.deepcopy(schema)


DESIGN_SPEC_SCHEMA: Mapping[str, object] = MappingProxyType(design_spec_json_schema())


__all__ = [
    "CREATIVE_MOTIF_KINDS",
    "DESIGN_SPEC_SCHEMA",
    "DESIGN_SPEC_SCHEMA_ID",
    "DESIGN_SPEC_SCHEMA_VERSION",
    "MAX_MOTIF_DIMENSION",
    "MOTIF_EFFECTS",
    "SATIN_VARIANTS",
    "SUPPORTED_STRUCTURES",
    "TWILL_VARIANTS",
    "ApplicationSpec",
    "Assumption",
    "Clarification",
    "ColourwaySpec",
    "ConstraintsSpec",
    "ConstructionSpec",
    "DensitySpec",
    "DesignSpec",
    "DesignSpecError",
    "DesignSpecStatus",
    "FieldProvenance",
    "LoomTargetSpec",
    "MotifSpec",
    "PanelSpec",
    "PhysicalSizeSpec",
    "ProvenanceSource",
    "RegionSpec",
    "RepeatSpec",
    "TransformationSpec",
    "UnsupportedItem",
    "YarnSystemSpec",
    "design_spec_json_schema",
    "normalize_design_spec",
]
