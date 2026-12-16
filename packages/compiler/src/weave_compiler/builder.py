"""Build the canonical IR from a semantically valid AST."""

from __future__ import annotations

import hashlib
from collections.abc import Mapping
from decimal import Decimal
from types import MappingProxyType

from weave_dsl import (
    BooleanValue,
    ColourValue,
    ConstraintsDecl,
    DecimalValue,
    DimensionValue,
    Field,
    IdentifierValue,
    IntegerValue,
    ListValue,
    LoomDecl,
    MapValue,
    Program,
    QuantityValue,
    StringValue,
    StructureDecl,
    TransformDecl,
    Value,
    YarnDecl,
    field_map,
)

from weave_compiler.ir import (
    COMPILER_VERSION,
    DOMAIN_CONVENTION,
    ENCODING,
    IR_VERSION,
    ConstraintIR,
    FrozenValue,
    InterlacementSpec,
    IRError,
    LoomTarget,
    Provenance,
    RepeatIR,
    SourceInfo,
    StructureIR,
    TransformationIR,
    WeaveIR,
    YarnSystemIR,
    freeze_value,
)

ASSUMPTIONS = (
    "declared repeat only; the fundamental period belongs to PatternArtifact",
    "unstated optional parameters are not inferred at compile time",
    "the generated matrix is not part of the IR hash",
)


def stable_source_hash(source: str) -> str:
    """Hash UTF-8 source with CRLF/CR normalized to LF (D-10)."""
    normalized = source.replace("\r\n", "\n").replace("\r", "\n")
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def build_ir(program: Program, source: str) -> WeaveIR:
    structure_decl = program.structure()
    if structure_decl is None:
        raise IRError("a structure declaration is required to build the IR")

    repeat, dimensions = _repeat_and_dimensions(structure_decl)
    structure = StructureIR(
        family=structure_decl.family,
        variant=_variant(structure_decl, repeat),
        parameters=_parameters(structure_decl),
        repeat=repeat,
        transformations=_transformations(program.transforms()),
    )
    return WeaveIR(
        ir_version=IR_VERSION,
        design_id=program.design_id,
        source=SourceInfo(
            grammar_version=program.grammar_version,
            source_hash=stable_source_hash(source),
        ),
        yarn_systems=MappingProxyType(
            {
                "warp": _yarn(_required_yarn(program, "warp")),
                "weft": _yarn(_required_yarn(program, "weft")),
            }
        ),
        structure=structure,
        interlacement_spec=InterlacementSpec(
            rows=dimensions.weft if dimensions is not None else repeat.weft,
            columns=dimensions.warp if dimensions is not None else repeat.warp,
            encoding=ENCODING,
        ),
        constraints=_constraints(program.constraints()),
        loom_target=_loom(program.loom()),
        provenance=Provenance(
            compiler_version=COMPILER_VERSION,
            grammar_version=program.grammar_version,
            assumptions=ASSUMPTIONS,
            domain_convention=DOMAIN_CONVENTION,
        ),
    )


def _required_yarn(program: Program, system: str) -> YarnDecl:
    yarn = program.yarn(system)
    if yarn is None:
        raise IRError(f"the {system} yarn system is required")
    return yarn


def _yarn(declaration: YarnDecl) -> YarnSystemIR:
    fields = field_map(declaration.fields)
    density_field = fields.get("density")
    density: Mapping[str, FrozenValue] | None = None
    if density_field is not None:
        density = _quantity(density_field)
    return YarnSystemIR(
        system=declaration.system,
        material=_entry_value(fields.get("material")),
        colours=_text_tuple(fields.get("colours")),
        colour_repeat=_text_tuple(fields.get("colour_repeat")),
        repeat_sequence=_text_tuple(fields.get("repeat_sequence")),
        density=density,
    )


def _entry_value(field: Field | None) -> str | None:
    if field is None:
        return None
    value = field.value
    if isinstance(value, StringValue):
        return value.text
    if isinstance(value, IdentifierValue):
        return value.name
    raise IRError(f"field {field.name!r} must be a name")


def _text_tuple(field: Field | None) -> tuple[str, ...]:
    if field is None:
        return ()
    value = field.value
    if not isinstance(value, ListValue):
        raise IRError(f"field {field.name!r} must be a list")
    result: list[str] = []
    for item in value.items:
        if isinstance(item, StringValue):
            result.append(item.text)
        elif isinstance(item, IdentifierValue):
            result.append(item.name)
        elif isinstance(item, ColourValue):
            result.append(item.literal.lower())
        else:
            raise IRError(f"field {field.name!r} contains a non-text value")
    return tuple(result)


def _quantity(field: Field) -> Mapping[str, FrozenValue]:
    value = field.value
    if not isinstance(value, QuantityValue):
        raise IRError(f"field {field.name!r} must be a quantity")
    return MappingProxyType(
        {"amount": value.quantity.amount, "unit": value.quantity.unit}
    )


def _repeat_and_dimensions(
    declaration: StructureDecl,
) -> tuple[RepeatIR, RepeatIR | None]:
    fields = field_map(declaration.fields)
    repeat_field = fields.get("repeat")
    if repeat_field is None or not isinstance(repeat_field.value, DimensionValue):
        raise IRError("a positive WxH repeat is required")
    repeat = _repeat(repeat_field)
    dimensions_field = fields.get("dimensions")
    dimensions = None
    if dimensions_field is not None:
        if not isinstance(dimensions_field.value, DimensionValue):
            raise IRError("dimensions must be a WxH token")
        dimensions = _repeat(dimensions_field)
    return repeat, dimensions


def _repeat(field: Field) -> RepeatIR:
    value = field.value
    if not isinstance(value, DimensionValue):
        raise IRError(f"field {field.name!r} must be a WxH dimension")
    return RepeatIR(warp=value.dimension.warp, weft=value.dimension.weft)


def _variant(declaration: StructureDecl, repeat: RepeatIR) -> str | None:
    fields = field_map(declaration.fields)
    explicit = fields.get("variant")
    if explicit is not None:
        return _entry_value(explicit)
    if declaration.family == "plain":
        return "plain"
    if declaration.family == "basket":
        return "2/2"
    if declaration.family in {"twill", "diamond", "herringbone"}:
        warp_over = _optional_integer(fields.get("warp_over"))
        weft_over = _optional_integer(fields.get("weft_over"))
        if warp_over is not None and weft_over is not None:
            return f"{warp_over}/{weft_over}"
    if declaration.family == "satin":
        ends = repeat.warp
        if ends in (5, 8):
            return f"{ends}-end"
    return None


def _optional_integer(field: Field | None) -> int | None:
    if field is None:
        return None
    value = field.value
    if isinstance(value, IntegerValue):
        return value.number
    return None


def _parameters(declaration: StructureDecl) -> Mapping[str, FrozenValue]:
    parameters: dict[str, FrozenValue] = {}
    for field in declaration.fields:
        if field.name in {"repeat", "dimensions", "variant"}:
            continue
        parameters[field.name] = _value(field.value)
    return MappingProxyType(parameters)


def _transformations(declaration: TransformDecl | None) -> tuple[TransformationIR, ...]:
    if declaration is None:
        return ()
    return tuple(
        TransformationIR(
            operation=operation.name,
            value=_value(operation.value) if operation.value is not None else None,
        )
        for operation in declaration.operations
    )


def _constraints(declaration: ConstraintsDecl | None) -> tuple[ConstraintIR, ...]:
    if declaration is None:
        return ()
    constraints = [
        ConstraintIR(name=field.name, value=_value(field.value))
        for field in declaration.fields
    ]
    return tuple(sorted(constraints, key=lambda constraint: constraint.name))


def _loom(declaration: LoomDecl | None) -> LoomTarget:
    if declaration is None:
        return LoomTarget(
            profile=None,
            auto=True,
            fields=MappingProxyType({}),
        )
    fields = field_map(declaration.fields)
    profile = _entry_value(fields.get("profile"))
    auto = profile is None or profile == "auto"
    overrides: dict[str, FrozenValue] = {}
    for field in declaration.fields:
        if field.name == "profile":
            continue
        overrides[field.name] = _value(field.value)
    return LoomTarget(
        profile=None if auto else profile,
        auto=auto,
        fields=MappingProxyType(overrides),
    )


def _value(value: Value) -> FrozenValue:
    if isinstance(value, StringValue):
        frozen: object = value.text
    elif isinstance(value, IntegerValue):
        frozen = value.number
    elif isinstance(value, DecimalValue):
        frozen = _decimal(value.number)
    elif isinstance(value, BooleanValue):
        frozen = value.flag
    elif isinstance(value, DimensionValue):
        frozen = {"warp": value.dimension.warp, "weft": value.dimension.weft}
    elif isinstance(value, QuantityValue):
        frozen = {
            "amount": value.quantity.amount,
            "unit": value.quantity.unit,
        }
    elif isinstance(value, IdentifierValue):
        frozen = value.name
    elif isinstance(value, ColourValue):
        frozen = value.literal.lower()
    elif isinstance(value, ListValue):
        frozen = [_value(item) for item in value.items]
    elif isinstance(value, MapValue):
        frozen = {name: _value(item) for name, item in value.entries}
    else:
        raise IRError(f"unsupported AST value {type(value).__name__}")
    return freeze_value(frozen)


def _decimal(value: Decimal) -> str:
    text = format(value, "f")
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return text or "0"
