"""Immutable canonical PatternArtifact (D-04/D-10, P2).

The pattern artifact owns the generated interlacement matrix and everything
needed to reproduce it: declared repeat, generated dimensions, computed
fundamental repeat, effective generator parameters, ordered transformation
history, transformed yarn metadata, warnings and deterministic hashes.

The artifact never claims textile validity; validation is a separate P3 stage.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from types import MappingProxyType
from typing import Any

from weave_domain.canonical import canonical_json, sha256_hex
from weave_domain.matrix import Matrix
from weave_domain.registry import SUPPORTED_TRANSFORMS
from weave_domain.repeat import Repeat, analyze_repeat

from weave_patterns.errors import PatternArtifactError

PATTERN_SCHEMA_VERSION = "1.0"
PATTERN_GENERATOR_VERSION = "1.0"
ENCODING = "warp_over=1"
DOMAIN_REVIEW_STATUS = "domain-review-pending"

_HASH_RE = re.compile(r"^[0-9a-f]{64}$")
_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")

type Scalar = str | int | bool | None
type Frozen = Scalar | tuple["Frozen", ...] | Mapping[str, "Frozen"]


def freeze_data(value: object) -> Frozen:
    """Deep-freeze JSON-shaped data; floats and unsupported types are rejected."""
    if value is None or isinstance(value, (str, int, bool)):
        return value
    if isinstance(value, Mapping):
        frozen: dict[str, Frozen] = {}
        for key, item in value.items():
            if not isinstance(key, str):
                raise PatternArtifactError("mapping keys must be strings")
            frozen[key] = freeze_data(item)
        return MappingProxyType(frozen)
    if isinstance(value, (list, tuple)):
        return tuple(freeze_data(item) for item in value)
    raise PatternArtifactError(f"unsupported pattern data type {type(value).__name__}")


def thaw_data(value: Frozen) -> object:
    """Return fresh JSON-compatible data for serialization/hashing."""
    if isinstance(value, Mapping):
        return {key: thaw_data(item) for key, item in value.items()}
    if isinstance(value, tuple):
        return [thaw_data(item) for item in value]
    return value


def _string_sequence(value: object, name: str) -> tuple[str, ...]:
    if isinstance(value, (str, bytes)) or not isinstance(value, Iterable):
        raise PatternArtifactError(f"{name} must be a sequence of strings")
    items = tuple(value)
    if any(not isinstance(item, str) for item in items):
        raise PatternArtifactError(f"{name} must contain only strings")
    return items


@dataclass(frozen=True, slots=True)
class GeneratorInfo:
    family: str
    variant: str | None
    version: str = PATTERN_GENERATOR_VERSION

    def __post_init__(self) -> None:
        if not isinstance(self.family, str) or not self.family:
            raise PatternArtifactError("generator family must be a non-empty string")
        if self.variant is not None and (
            not isinstance(self.variant, str) or not self.variant
        ):
            raise PatternArtifactError(
                "generator variant must be a non-empty string or None"
            )
        if not isinstance(self.version, str) or not self.version:
            raise PatternArtifactError("generator version must be a non-empty string")

    def to_document(self) -> dict[str, object]:
        return {
            "family": self.family,
            "variant": self.variant,
            "version": self.version,
        }


@dataclass(frozen=True, slots=True)
class TransformationStep:
    operation: str
    value: Frozen = None

    def __post_init__(self) -> None:
        if self.operation not in SUPPORTED_TRANSFORMS:
            raise PatternArtifactError(
                f"unsupported transformation {self.operation!r}; "
                f"expected one of {SUPPORTED_TRANSFORMS}"
            )
        object.__setattr__(self, "value", freeze_data(self.value))

    def to_document(self) -> dict[str, object]:
        return {"operation": self.operation, "value": thaw_data(self.value)}


@dataclass(frozen=True, slots=True)
class YarnMetadata:
    system: str
    material: str | None = None
    colours: tuple[str, ...] = ()
    colour_repeat: tuple[str, ...] = ()
    repeat_sequence: tuple[str, ...] = ()
    density: Frozen | None = None

    def __post_init__(self) -> None:
        if self.system not in ("warp", "weft"):
            raise PatternArtifactError("yarn system must be 'warp' or 'weft'")
        if self.material is not None and not isinstance(self.material, str):
            raise PatternArtifactError("yarn material must be a string or None")
        object.__setattr__(
            self, "colours", _string_sequence(self.colours, "yarn colours")
        )
        object.__setattr__(
            self,
            "colour_repeat",
            _string_sequence(self.colour_repeat, "yarn colour_repeat"),
        )
        object.__setattr__(
            self,
            "repeat_sequence",
            _string_sequence(self.repeat_sequence, "yarn repeat_sequence"),
        )
        if self.density is not None:
            if not isinstance(self.density, Mapping):
                raise PatternArtifactError("yarn density must be an object or None")
            if set(self.density) != {"amount", "unit"}:
                raise PatternArtifactError(
                    "yarn density must contain exactly 'amount' and 'unit'"
                )
            amount = self.density["amount"]
            unit = self.density["unit"]
            if isinstance(amount, bool) or not isinstance(amount, int) or amount <= 0:
                raise PatternArtifactError(
                    "yarn density amount must be a positive integer"
                )
            expected_unit = "ends_per_cm" if self.system == "warp" else "picks_per_cm"
            if unit != expected_unit:
                raise PatternArtifactError(
                    f"yarn density unit for {self.system} must be {expected_unit!r}"
                )
            object.__setattr__(self, "density", freeze_data(self.density))

    def to_document(self) -> dict[str, object]:
        return {
            "material": self.material,
            "colours": list(self.colours),
            "colour_repeat": list(self.colour_repeat),
            "repeat_sequence": list(self.repeat_sequence),
            "density": thaw_data(self.density) if self.density is not None else None,
        }


def _pattern_id(identity: dict[str, Any]) -> str:
    return "pat_" + sha256_hex(identity)[:24]


def _identity_document(
    *,
    schema_version: str,
    ir_hash: str | None,
    matrix: Matrix,
    declared_repeat: Repeat,
    fundamental_repeat: Repeat,
    generator: GeneratorInfo,
    parameters: Mapping[str, Frozen],
    transformations: tuple[TransformationStep, ...],
    yarn_systems: tuple[YarnMetadata, ...],
    warnings: tuple[str, ...],
) -> dict[str, Any]:
    return {
        "artifact_type": "pattern",
        "schema_version": schema_version,
        "ir_hash": ir_hash,
        "rows": matrix.rows,
        "columns": matrix.columns,
        "dimensions": {"warp": matrix.columns, "weft": matrix.rows},
        "encoding": matrix.encoding,
        "repeat": declared_repeat.as_dict(),
        "fundamental_repeat": fundamental_repeat.as_dict(),
        "matrix": list(matrix.to_rows()),
        "generator": generator.to_document(),
        "parameters": thaw_data(parameters),
        "transformations": [step.to_document() for step in transformations],
        "yarn_systems": {
            yarn.system: yarn.to_document()
            for yarn in sorted(yarn_systems, key=lambda item: item.system)
        },
        "warnings": list(warnings),
    }


@dataclass(frozen=True, slots=True)
class PatternArtifact:
    """Immutable generated pattern with canonical repeat and hash metadata."""

    pattern_id: str
    ir_hash: str | None
    matrix: Matrix
    declared_repeat: Repeat
    fundamental_repeat: Repeat
    generator: GeneratorInfo
    parameters: Mapping[str, Frozen]
    transformations: tuple[TransformationStep, ...] = ()
    yarn_systems: tuple[YarnMetadata, ...] = ()
    warnings: tuple[str, ...] = ()
    schema_version: str = PATTERN_SCHEMA_VERSION

    def __post_init__(self) -> None:
        if self.schema_version != PATTERN_SCHEMA_VERSION:
            raise PatternArtifactError(
                f"unsupported pattern schema version {self.schema_version!r}; "
                f"expected {PATTERN_SCHEMA_VERSION!r}"
            )
        if not isinstance(self.pattern_id, str) or not _ID_RE.fullmatch(self.pattern_id):
            raise PatternArtifactError("pattern_id is not a valid stable identifier")
        if self.ir_hash is not None and (
            not isinstance(self.ir_hash, str) or not _HASH_RE.fullmatch(self.ir_hash)
        ):
            raise PatternArtifactError("ir_hash must be a lowercase SHA-256 hex digest")
        if not isinstance(self.matrix, Matrix):
            raise PatternArtifactError("matrix must be a weave_domain.Matrix")
        if not isinstance(self.declared_repeat, Repeat):
            raise PatternArtifactError("declared_repeat must be a Repeat")
        if not isinstance(self.fundamental_repeat, Repeat):
            raise PatternArtifactError("fundamental_repeat must be a Repeat")
        if not isinstance(self.generator, GeneratorInfo):
            raise PatternArtifactError("generator must be a GeneratorInfo")

        if not isinstance(self.parameters, Mapping):
            raise PatternArtifactError("parameters must be a mapping")
        frozen_parameters = freeze_data(dict(self.parameters))
        if not isinstance(frozen_parameters, Mapping):
            raise PatternArtifactError("parameters must be a mapping")
        object.__setattr__(self, "parameters", frozen_parameters)

        if isinstance(self.transformations, (str, bytes)):
            raise PatternArtifactError(
                "transformations must be a sequence of TransformationStep"
            )
        try:
            raw_steps = tuple(self.transformations)
        except TypeError as error:
            raise PatternArtifactError(
                "transformations must be a sequence of TransformationStep"
            ) from error
        if any(not isinstance(step, TransformationStep) for step in raw_steps):
            raise PatternArtifactError(
                "transformations must contain TransformationStep values"
            )
        object.__setattr__(self, "transformations", raw_steps)

        if isinstance(self.yarn_systems, (str, bytes)):
            raise PatternArtifactError(
                "yarn_systems must be a sequence of YarnMetadata"
            )
        try:
            yarns = tuple(self.yarn_systems)
        except TypeError as error:
            raise PatternArtifactError(
                "yarn_systems must be a sequence of YarnMetadata"
            ) from error
        if any(not isinstance(yarn, YarnMetadata) for yarn in yarns):
            raise PatternArtifactError("yarn_systems must contain YarnMetadata")
        systems = [yarn.system for yarn in yarns]
        if len(set(systems)) != len(systems):
            raise PatternArtifactError("yarn_systems contains duplicate systems")
        for yarn in yarns:
            axis = (
                self.declared_repeat.warp
                if yarn.system == "warp"
                else self.declared_repeat.weft
            )
            for name, sequence in (
                ("colour_repeat", yarn.colour_repeat),
                ("repeat_sequence", yarn.repeat_sequence),
            ):
                if sequence and axis % len(sequence) != 0 and len(sequence) % axis != 0:
                    raise PatternArtifactError(
                        f"{yarn.system} {name} length must compose with the declared repeat axis"
                    )
        object.__setattr__(self, "yarn_systems", yarns)

        if isinstance(self.warnings, (str, bytes)):
            raise PatternArtifactError("warnings must be a sequence of strings")
        try:
            raw_warnings = tuple(self.warnings)
        except TypeError as error:
            raise PatternArtifactError("warnings must be a sequence of strings") from error
        if any(not isinstance(item, str) for item in raw_warnings):
            raise PatternArtifactError("warnings must contain only strings")
        object.__setattr__(self, "warnings", raw_warnings)

        analysis = analyze_repeat(self.matrix, self.declared_repeat)
        if not analysis.ok:
            raise PatternArtifactError(
                "matrix/repeat contract failed: " + "; ".join(analysis.diagnostics)
            )
        if analysis.fundamental != self.fundamental_repeat:
            raise PatternArtifactError(
                "fundamental_repeat does not match the computed smallest period"
            )
        expected_id = _pattern_id(self._identity_document())
        if self.pattern_id != expected_id:
            raise PatternArtifactError(
                f"pattern_id {self.pattern_id!r} does not match the artifact identity "
                f"({expected_id!r})"
            )

    @property
    def rows(self) -> int:
        return self.matrix.rows

    @property
    def columns(self) -> int:
        return self.matrix.columns

    @property
    def encoding(self) -> str:
        return self.matrix.encoding

    @property
    def dimensions(self) -> Repeat:
        return Repeat(warp=self.matrix.columns, weft=self.matrix.rows)

    def _identity_document(self) -> dict[str, Any]:
        return _identity_document(
            schema_version=self.schema_version,
            ir_hash=self.ir_hash,
            matrix=self.matrix,
            declared_repeat=self.declared_repeat,
            fundamental_repeat=self.fundamental_repeat,
            generator=self.generator,
            parameters=self.parameters,
            transformations=self.transformations,
            yarn_systems=self.yarn_systems,
            warnings=self.warnings,
        )

    def hashed_document(self) -> dict[str, Any]:
        """Deterministic artifact document without the derived hashes."""
        return self._identity_document()

    def content_hash(self) -> str:
        return sha256_hex(self.hashed_document())

    def artifact_hash(self) -> str:
        return self.content_hash()

    def to_document(self) -> dict[str, Any]:
        document = self.hashed_document()
        document["pattern_id"] = self.pattern_id
        document["artifact_hash"] = self.content_hash()
        return document

    def canonical_json(self) -> str:
        return canonical_json(self.to_document())

    def verify(self) -> bool:
        try:
            PatternArtifact(
                pattern_id=self.pattern_id,
                ir_hash=self.ir_hash,
                matrix=self.matrix,
                declared_repeat=self.declared_repeat,
                fundamental_repeat=self.fundamental_repeat,
                generator=self.generator,
                parameters=self.parameters,
                transformations=self.transformations,
                yarn_systems=self.yarn_systems,
                warnings=self.warnings,
                schema_version=self.schema_version,
            )
        except PatternArtifactError:
            return False
        return True

    @classmethod
    def from_document(cls, document: Mapping[str, Any]) -> PatternArtifact:
        if not isinstance(document, Mapping):
            raise PatternArtifactError("pattern artifact document must be an object")
        unknown_top_level = set(document) - _DOCUMENT_FIELDS
        if unknown_top_level:
            raise PatternArtifactError(
                "unknown pattern artifact field(s): "
                + ", ".join(sorted(str(key) for key in unknown_top_level))
            )
        if "repeat" in document and "declared_repeat" in document:
            raise PatternArtifactError(
                "pattern artifact must not contain both repeat and declared_repeat"
            )
        try:
            artifact_hash = _require_string(
                document["artifact_hash"], "artifact_hash"
            )
            if not _HASH_RE.fullmatch(artifact_hash):
                raise PatternArtifactError(
                    "artifact_hash must be a lowercase SHA-256 hex digest"
                )
            artifact_type = document.get("artifact_type", "pattern")
            if artifact_type != "pattern":
                raise PatternArtifactError(
                    f"unsupported artifact_type {artifact_type!r}"
                )
            schema_version = _require_string(
                document.get("schema_version", PATTERN_SCHEMA_VERSION),
                "schema_version",
            )
            pattern_id = _require_string(document["pattern_id"], "pattern_id")
            raw_ir_hash = document.get("ir_hash")
            ir_hash = (
                _require_string(raw_ir_hash, "ir_hash")
                if raw_ir_hash is not None
                else None
            )
            raw_repeat = document.get("repeat", document.get("declared_repeat"))
            repeat = _repeat_from_document(raw_repeat)
            fundamental = _repeat_from_document(document["fundamental_repeat"])
            generator_doc = document["generator"]
            if not isinstance(generator_doc, Mapping):
                raise PatternArtifactError("generator must be an object")
            unknown_generator_fields = set(generator_doc) - {
                "family",
                "variant",
                "version",
            }
            if unknown_generator_fields:
                raise PatternArtifactError(
                    "unknown generator field(s): "
                    + ", ".join(sorted(str(key) for key in unknown_generator_fields))
                )
            generator = GeneratorInfo(
                family=_require_string(generator_doc["family"], "generator.family"),
                variant=(
                    _require_string(generator_doc["variant"], "generator.variant")
                    if generator_doc.get("variant") is not None
                    else None
                ),
                version=_require_string(
                    generator_doc.get("version", PATTERN_GENERATOR_VERSION),
                    "generator.version",
                ),
            )
            features = document["matrix"]
            if not isinstance(features, list) or any(
                not isinstance(row, str) for row in features
            ):
                raise PatternArtifactError("matrix must be a list of row strings")
            matrix = Matrix.from_rows(features)
            parameters = document["parameters"]
            if not isinstance(parameters, Mapping):
                raise PatternArtifactError("parameters must be an object")
            raw_steps = document.get("transformations", [])
            if not isinstance(raw_steps, list):
                raise PatternArtifactError("transformations must be a list")
            steps: list[TransformationStep] = []
            for index, step in enumerate(raw_steps):
                if not isinstance(step, Mapping):
                    raise PatternArtifactError(
                        f"transformations[{index}] must be an object"
                    )
                unknown_keys = set(step) - {"operation", "value"}
                if unknown_keys:
                    raise PatternArtifactError(
                        f"transformations[{index}] has unknown field(s): "
                        + ", ".join(sorted(str(key) for key in unknown_keys))
                    )
                if "operation" not in step:
                    raise PatternArtifactError(
                        f"transformations[{index}] is missing 'operation'"
                    )
                steps.append(
                    TransformationStep(
                        operation=_require_string(
                            step["operation"],
                            f"transformations[{index}].operation",
                        ),
                        value=step.get("value"),
                    )
                )
            yarns = _yarns_from_document(document.get("yarn_systems", {}))
            warnings = _string_list_from_document(
                document.get("warnings", []), "warnings"
            )
            artifact = cls(
                pattern_id=pattern_id,
                ir_hash=ir_hash,
                matrix=matrix,
                declared_repeat=repeat,
                fundamental_repeat=fundamental,
                generator=generator,
                parameters=parameters,
                transformations=tuple(steps),
                yarn_systems=yarns,
                warnings=warnings,
                schema_version=schema_version,
            )
        except PatternArtifactError:
            raise
        except (KeyError, TypeError, ValueError) as error:
            raise PatternArtifactError(f"malformed pattern artifact: {error}") from error
        if "rows" in document:
            recorded_rows = document["rows"]
            if (
                isinstance(recorded_rows, bool)
                or not isinstance(recorded_rows, int)
                or recorded_rows != artifact.rows
            ):
                raise PatternArtifactError("recorded rows do not match the matrix")
        if "columns" in document:
            recorded_columns = document["columns"]
            if (
                isinstance(recorded_columns, bool)
                or not isinstance(recorded_columns, int)
                or recorded_columns != artifact.columns
            ):
                raise PatternArtifactError("recorded columns do not match the matrix")
        if "dimensions" in document:
            recorded_dimensions = _repeat_from_document(document["dimensions"])
            if recorded_dimensions != artifact.dimensions:
                raise PatternArtifactError(
                    "recorded dimensions do not match the matrix"
                )
        if "encoding" in document and document["encoding"] != artifact.encoding:
            raise PatternArtifactError("recorded encoding does not match the matrix")
        if artifact.content_hash() != artifact_hash:
            raise PatternArtifactError("recorded artifact_hash does not match the artifact")
        return artifact


_DOCUMENT_FIELDS = frozenset(
    {
        "artifact_type",
        "schema_version",
        "pattern_id",
        "ir_hash",
        "rows",
        "columns",
        "dimensions",
        "encoding",
        "repeat",
        "declared_repeat",
        "fundamental_repeat",
        "matrix",
        "generator",
        "parameters",
        "transformations",
        "yarn_systems",
        "warnings",
        "artifact_hash",
    }
)


def _require_string(value: Any, name: str) -> str:
    if not isinstance(value, str):
        raise PatternArtifactError(f"{name} must be a string")
    return value


def _string_list_from_document(value: Any, name: str) -> tuple[str, ...]:
    if not isinstance(value, list) or any(not isinstance(item, str) for item in value):
        raise PatternArtifactError(f"{name} must be a list of strings")
    return tuple(value)


def _repeat_from_document(value: Any) -> Repeat:
    if not isinstance(value, Mapping):
        raise PatternArtifactError("repeat must be an object")
    if set(value) != {"warp", "weft"}:
        raise PatternArtifactError("repeat must contain exactly warp and weft")
    warp = value.get("warp")
    weft = value.get("weft")
    if not isinstance(warp, int) or isinstance(warp, bool):
        raise PatternArtifactError("repeat.warp must be an integer")
    if not isinstance(weft, int) or isinstance(weft, bool):
        raise PatternArtifactError("repeat.weft must be an integer")
    try:
        return Repeat(warp=warp, weft=weft)
    except ValueError as error:
        raise PatternArtifactError(f"invalid repeat: {error}") from error


def _yarns_from_document(value: Any) -> tuple[YarnMetadata, ...]:
    if not isinstance(value, Mapping):
        raise PatternArtifactError("yarn_systems must be an object")
    unknown_systems = set(value) - {"warp", "weft"}
    if unknown_systems:
        raise PatternArtifactError(
            "unknown yarn_systems field(s): "
            + ", ".join(sorted(str(key) for key in unknown_systems))
        )
    yarns: list[YarnMetadata] = []
    for system in ("warp", "weft"):
        if system not in value:
            continue
        raw = value[system]
        if not isinstance(raw, Mapping):
            raise PatternArtifactError(f"yarn_systems.{system} must be an object")
        unknown_fields = set(raw) - {
            "material",
            "colours",
            "colour_repeat",
            "repeat_sequence",
            "density",
        }
        if unknown_fields:
            raise PatternArtifactError(
                f"yarn_systems.{system} has unknown field(s): "
                + ", ".join(sorted(str(key) for key in unknown_fields))
            )
        material = raw.get("material")
        if material is not None and not isinstance(material, str):
            raise PatternArtifactError(
                f"yarn_systems.{system}.material must be a string or null"
            )
        density = raw.get("density")
        if density is not None and not isinstance(density, Mapping):
            raise PatternArtifactError(
                f"yarn_systems.{system}.density must be an object or null"
            )
        yarns.append(
            YarnMetadata(
                system=system,
                material=material,
                colours=_string_list_from_document(
                    raw.get("colours", []), f"yarn_systems.{system}.colours"
                ),
                colour_repeat=_string_list_from_document(
                    raw.get("colour_repeat", []),
                    f"yarn_systems.{system}.colour_repeat",
                ),
                repeat_sequence=_string_list_from_document(
                    raw.get("repeat_sequence", []),
                    f"yarn_systems.{system}.repeat_sequence",
                ),
                density=density,
            )
        )
    return tuple(yarns)


def create_artifact(
    *,
    matrix: Matrix,
    declared_repeat: Repeat,
    generator: GeneratorInfo,
    parameters: Mapping[str, object],
    ir_hash: str | None = None,
    transformations: tuple[TransformationStep, ...] = (),
    yarn_systems: tuple[YarnMetadata, ...] = (),
    warnings: tuple[str, ...] = (),
    schema_version: str = PATTERN_SCHEMA_VERSION,
) -> PatternArtifact:
    """Build an artifact with its deterministic ID, computed repeat and hash."""
    if not isinstance(matrix, Matrix):
        raise PatternArtifactError("matrix must be a weave_domain.Matrix")
    if not isinstance(declared_repeat, Repeat):
        raise PatternArtifactError("declared_repeat must be a Repeat")
    if not isinstance(generator, GeneratorInfo):
        raise PatternArtifactError("generator must be a GeneratorInfo")
    fundamental = analyze_repeat(matrix, declared_repeat)
    if not fundamental.ok:
        raise PatternArtifactError(
            "matrix/repeat contract failed: " + "; ".join(fundamental.diagnostics)
        )
    if not isinstance(parameters, Mapping):
        raise PatternArtifactError("parameters must be a mapping")
    frozen_parameters = freeze_data(dict(parameters))
    if not isinstance(frozen_parameters, Mapping):
        raise PatternArtifactError("parameters must be a mapping")
    if isinstance(transformations, (str, bytes)):
        raise PatternArtifactError(
            "transformations must be a sequence of TransformationStep"
        )
    try:
        step_tuple = tuple(transformations)
    except TypeError as error:
        raise PatternArtifactError(
            "transformations must be a sequence of TransformationStep"
        ) from error
    if any(not isinstance(step, TransformationStep) for step in step_tuple):
        raise PatternArtifactError(
            "transformations must contain TransformationStep values"
        )
    if isinstance(yarn_systems, (str, bytes)):
        raise PatternArtifactError(
            "yarn_systems must be a sequence of YarnMetadata"
        )
    try:
        yarn_tuple = tuple(yarn_systems)
    except TypeError as error:
        raise PatternArtifactError(
            "yarn_systems must be a sequence of YarnMetadata"
        ) from error
    if any(not isinstance(yarn, YarnMetadata) for yarn in yarn_tuple):
        raise PatternArtifactError("yarn_systems must contain YarnMetadata")
    if isinstance(warnings, (str, bytes)):
        raise PatternArtifactError("warnings must be a sequence of strings")
    try:
        warning_tuple = tuple(warnings)
    except TypeError as error:
        raise PatternArtifactError("warnings must be a sequence of strings") from error
    if any(not isinstance(item, str) for item in warning_tuple):
        raise PatternArtifactError("warnings must contain only strings")
    identity = _identity_document(
        schema_version=schema_version,
        ir_hash=ir_hash,
        matrix=matrix,
        declared_repeat=declared_repeat,
        fundamental_repeat=fundamental.fundamental,
        generator=generator,
        parameters=frozen_parameters,
        transformations=step_tuple,
        yarn_systems=yarn_tuple,
        warnings=warning_tuple,
    )
    return PatternArtifact(
        pattern_id=_pattern_id(identity),
        ir_hash=ir_hash,
        matrix=matrix,
        declared_repeat=declared_repeat,
        fundamental_repeat=fundamental.fundamental,
        generator=generator,
        parameters=frozen_parameters,
        transformations=step_tuple,
        yarn_systems=yarn_tuple,
        warnings=warning_tuple,
        schema_version=schema_version,
    )
