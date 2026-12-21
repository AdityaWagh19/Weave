"""Canonical immutable WEAVE IR (D-04/D-10).

The IR is the compiler's output. It contains the declared structure, repeat,
requested generated dimensions and provenance; it never contains a generated
matrix. The matrix belongs to a separate ``PatternArtifact``.

All mappings are deeply frozen. ``to_document`` returns fresh JSON-compatible
data and is the only input to canonical hashing.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType
from typing import cast

from weave_domain.canonical import canonical_json, sha256_hex
from weave_domain.registry import STRUCTURE_SPECS

IR_VERSION = "1.0"
SUPPORTED_IR_MAJOR = 1
COMPILER_VERSION = "0.1.0"
ENCODING = "warp_over=1"
DOMAIN_CONVENTION = "rows=picks; columns=ends; warp_over=1"

_IR_VERSION_RE = re.compile(r"^1\.[0-9]+$")
_GRAMMAR_VERSION_RE = re.compile(r"^1\.[0-9]+$")
_HASH_RE = re.compile(r"^[0-9a-f]{64}$")
_CREATIVE_IR_KEYS = frozenset(
    {
        "application",
        "physical_dimensions",
        "colourways",
        "motifs",
        "panels",
        "construction",
    }
)


def is_supported_ir_version(version: str) -> bool:
    """Return whether an IR version string is readable by this compiler."""
    return bool(_IR_VERSION_RE.fullmatch(version))


def is_supported_grammar_version(version: str) -> bool:
    """Return whether a grammar version string belongs to the frozen 1.x line."""
    return bool(_GRAMMAR_VERSION_RE.fullmatch(version))

type Scalar = str | int | bool | None
type FrozenValue = Scalar | tuple["FrozenValue", ...] | Mapping[str, "FrozenValue"]


class IRError(ValueError):
    """Raised when an IR invariant is violated."""


def freeze_value(value: object) -> FrozenValue:
    """Deep-freeze a JSON-shaped value; floats and unknown types are rejected."""
    if value is None or isinstance(value, (str, int, bool)):
        return value
    if isinstance(value, Mapping):
        return MappingProxyType(
            {str(key): freeze_value(item) for key, item in value.items()}
        )
    if isinstance(value, (list, tuple)):
        return tuple(freeze_value(item) for item in value)
    raise IRError(f"unsupported IR value type {type(value).__name__}")


def thaw_value(value: FrozenValue) -> object:
    """Return fresh JSON-compatible data for hashing/serialization."""
    if isinstance(value, Mapping):
        return {key: thaw_value(item) for key, item in value.items()}
    if isinstance(value, tuple):
        return [thaw_value(item) for item in value]
    return value


@dataclass(frozen=True, slots=True)
class SourceInfo:
    grammar_version: str
    source_hash: str
    prompt_reference: str | None = None


@dataclass(frozen=True, slots=True)
class YarnSystemIR:
    system: str
    material: str | None
    colours: tuple[str, ...]
    colour_repeat: tuple[str, ...]
    repeat_sequence: tuple[str, ...]
    density: Mapping[str, FrozenValue] | None


@dataclass(frozen=True, slots=True)
class RepeatIR:
    warp: int
    weft: int


@dataclass(frozen=True, slots=True)
class TransformationIR:
    operation: str
    value: FrozenValue = None


@dataclass(frozen=True, slots=True)
class StructureIR:
    family: str
    variant: str | None
    parameters: Mapping[str, FrozenValue]
    repeat: RepeatIR
    transformations: tuple[TransformationIR, ...]


@dataclass(frozen=True, slots=True)
class InterlacementSpec:
    rows: int
    columns: int
    encoding: str = ENCODING


@dataclass(frozen=True, slots=True)
class ConstraintIR:
    name: str
    value: FrozenValue


@dataclass(frozen=True, slots=True)
class LoomTarget:
    profile: str | None
    auto: bool
    fields: Mapping[str, FrozenValue]


@dataclass(frozen=True, slots=True)
class Provenance:
    compiler_version: str
    grammar_version: str
    assumptions: tuple[str, ...]
    domain_convention: str = DOMAIN_CONVENTION


@dataclass(frozen=True, slots=True)
class WeaveIR:
    ir_version: str
    design_id: str
    source: SourceInfo
    yarn_systems: Mapping[str, YarnSystemIR]
    structure: StructureIR
    interlacement_spec: InterlacementSpec
    constraints: tuple[ConstraintIR, ...]
    loom_target: LoomTarget
    provenance: Provenance
    creative: Mapping[str, FrozenValue] | None = None

    def __post_init__(self) -> None:
        if not is_supported_ir_version(self.ir_version):
            raise IRError(f"unsupported IR version {self.ir_version!r}")
        if (
            not self.design_id
            or len(self.design_id) > 128
            or self.design_id in {".", ".."}
            or any(ord(character) < 32 for character in self.design_id)
            or "/" in self.design_id
            or "\\" in self.design_id
        ):
            raise IRError("invalid design identifier")
        if not _HASH_RE.fullmatch(self.source.source_hash):
            raise IRError("source_hash must be a lowercase SHA-256 hex digest")
        if not is_supported_grammar_version(self.source.grammar_version):
            raise IRError(
                f"unsupported grammar version {self.source.grammar_version!r}"
            )
        spec = STRUCTURE_SPECS.get(self.structure.family)
        if spec is None:
            raise IRError(f"unknown structure family {self.structure.family!r}")
        if not spec.supports(self.structure.variant):
            raise IRError(f"unsupported structure variant {self.structure.variant!r}")
        if set(self.yarn_systems) != {"warp", "weft"}:
            raise IRError("the IR must declare exactly warp and weft yarn systems")
        for system, yarn in self.yarn_systems.items():
            if yarn.system != system:
                raise IRError(f"yarn system key {system!r} does not match its record")
        if self.structure.repeat.warp <= 0 or self.structure.repeat.weft <= 0:
            raise IRError("the declared repeat must be positive")
        if self.interlacement_spec.rows <= 0 or self.interlacement_spec.columns <= 0:
            raise IRError("generated dimensions must be positive")
        if self.interlacement_spec.encoding != ENCODING:
            raise IRError(f"unsupported matrix encoding {self.interlacement_spec.encoding!r}")
        if (
            self.interlacement_spec.columns % self.structure.repeat.warp != 0
            or self.interlacement_spec.rows % self.structure.repeat.weft != 0
        ):
            raise IRError("generated dimensions must be whole multiples of the declared repeat")
        if self.loom_target.auto and self.loom_target.profile is not None:
            raise IRError("a loom target cannot be both automatic and profile-bound")
        if not self.loom_target.auto and self.loom_target.profile is None:
            raise IRError("a profile-bound loom target requires a profile id")
        names = [constraint.name for constraint in self.constraints]
        if names != sorted(names) or len(names) != len(set(names)):
            raise IRError("constraints must be unique and sorted by name")
        if self.creative is not None:
            if not isinstance(self.creative, Mapping) or not self.creative:
                raise IRError("creative IR must be a non-empty mapping when present")
            unknown = set(self.creative) - _CREATIVE_IR_KEYS
            if unknown:
                raise IRError(
                    "unknown creative IR key(s): " + ", ".join(sorted(unknown))
                )
        self._freeze()

    def _freeze(self) -> None:
        """Deep-freeze all mappings/tuples so callers cannot mutate the IR."""
        yarn_systems = MappingProxyType(
            {
                system: _freeze_yarn(self.yarn_systems[system])
                for system in ("warp", "weft")
            }
        )
        object.__setattr__(self, "yarn_systems", yarn_systems)
        structure = StructureIR(
            family=self.structure.family,
            variant=self.structure.variant,
            parameters=_freeze_mapping(self.structure.parameters),
            repeat=self.structure.repeat,
            transformations=tuple(
                TransformationIR(
                    operation=item.operation,
                    value=freeze_value(thaw_value(item.value)),
                )
                for item in self.structure.transformations
            ),
        )
        object.__setattr__(self, "structure", structure)
        object.__setattr__(
            self,
            "constraints",
            tuple(
                ConstraintIR(name=item.name, value=freeze_value(thaw_value(item.value)))
                for item in self.constraints
            ),
        )
        object.__setattr__(
            self,
            "loom_target",
            LoomTarget(
                profile=self.loom_target.profile,
                auto=self.loom_target.auto,
                fields=_freeze_mapping(self.loom_target.fields),
            ),
        )
        object.__setattr__(
            self,
            "provenance",
            Provenance(
                compiler_version=self.provenance.compiler_version,
                grammar_version=self.provenance.grammar_version,
                assumptions=tuple(self.provenance.assumptions),
                domain_convention=self.provenance.domain_convention,
            ),
        )
        if self.creative is not None:
            object.__setattr__(
                self, "creative", _freeze_mapping(self.creative)
            )

    @property
    def repeat(self) -> RepeatIR:
        return self.structure.repeat

    def to_document(self) -> dict[str, object]:
        document: dict[str, object] = {
            "ir_version": self.ir_version,
            "design_id": self.design_id,
            "source": {
                "grammar_version": self.source.grammar_version,
                "source_hash": self.source.source_hash,
                "prompt_reference": self.source.prompt_reference,
            },
            "yarn_systems": {
                "warp": _yarn_document(self.yarn_systems["warp"]),
                "weft": _yarn_document(self.yarn_systems["weft"]),
            },
            "structure": {
                "family": self.structure.family,
                "variant": self.structure.variant,
                "parameters": thaw_value(self.structure.parameters),
                "repeat": {
                    "warp": self.structure.repeat.warp,
                    "weft": self.structure.repeat.weft,
                },
                "transformations": [
                    {
                        "operation": transformation.operation,
                        "value": thaw_value(transformation.value),
                    }
                    for transformation in self.structure.transformations
                ],
            },
            "interlacement_spec": {
                "rows": self.interlacement_spec.rows,
                "columns": self.interlacement_spec.columns,
                "encoding": self.interlacement_spec.encoding,
            },
            "constraints": [
                {"name": constraint.name, "value": thaw_value(constraint.value)}
                for constraint in self.constraints
            ],
            "loom_target": {
                "profile": self.loom_target.profile,
                "auto": self.loom_target.auto,
                **cast("dict[str, object]", thaw_value(self.loom_target.fields)),
            },
            "provenance": {
                "compiler_version": self.provenance.compiler_version,
                "grammar_version": self.provenance.grammar_version,
                "assumptions": list(self.provenance.assumptions),
                "domain_convention": self.provenance.domain_convention,
            },
        }
        # Creative IR is additive and optional: omitted when absent so existing
        # non-creative IR documents and hashes stay byte-identical.
        if self.creative is not None:
            document["creative"] = thaw_value(self.creative)
        return document

    def canonical_json(self) -> str:
        return canonical_json(self.to_document())

    def content_hash(self) -> str:
        return sha256_hex(self.to_document())


def _yarn_document(yarn: YarnSystemIR) -> dict[str, object]:
    return {
        "system": yarn.system,
        "material": yarn.material,
        "colours": list(yarn.colours),
        "colour_repeat": list(yarn.colour_repeat),
        "repeat_sequence": list(yarn.repeat_sequence),
        "density": thaw_value(yarn.density) if yarn.density is not None else None,
    }


def _freeze_mapping(value: Mapping[str, FrozenValue]) -> Mapping[str, FrozenValue]:
    return MappingProxyType(
        {str(key): freeze_value(thaw_value(item)) for key, item in value.items()}
    )


def _freeze_yarn(yarn: YarnSystemIR) -> YarnSystemIR:
    return YarnSystemIR(
        system=yarn.system,
        material=yarn.material,
        colours=tuple(yarn.colours),
        colour_repeat=tuple(yarn.colour_repeat),
        repeat_sequence=tuple(yarn.repeat_sequence),
        density=(
            _freeze_mapping(yarn.density) if yarn.density is not None else None
        ),
    )
