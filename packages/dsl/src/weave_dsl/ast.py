"""Typed AST for WEAVE grammar v1.0.

The AST preserves source spans and normalized values. It is not the canonical
design artifact; the IR is produced by later compiler stages.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from enum import StrEnum

from weave_domain.diagnostics import Span


class ValueKind(StrEnum):
    STRING = "string"
    INTEGER = "integer"
    DECIMAL = "decimal"
    BOOLEAN = "boolean"
    DIMENSION = "dimension"
    QUANTITY = "quantity"
    IDENTIFIER = "identifier"
    COLOUR = "colour"
    LIST = "list"
    MAP = "map"


@dataclass(frozen=True, slots=True)
class Dimension:
    warp: int
    weft: int


@dataclass(frozen=True, slots=True)
class Quantity:
    amount: int
    unit: str


@dataclass(frozen=True, slots=True)
class StringValue:
    text: str
    span: Span
    kind: ValueKind = field(default=ValueKind.STRING, init=False)


@dataclass(frozen=True, slots=True)
class IntegerValue:
    number: int
    span: Span
    kind: ValueKind = field(default=ValueKind.INTEGER, init=False)


@dataclass(frozen=True, slots=True)
class DecimalValue:
    number: Decimal
    span: Span
    kind: ValueKind = field(default=ValueKind.DECIMAL, init=False)


@dataclass(frozen=True, slots=True)
class BooleanValue:
    flag: bool
    span: Span
    kind: ValueKind = field(default=ValueKind.BOOLEAN, init=False)


@dataclass(frozen=True, slots=True)
class DimensionValue:
    dimension: Dimension
    span: Span
    kind: ValueKind = field(default=ValueKind.DIMENSION, init=False)


@dataclass(frozen=True, slots=True)
class QuantityValue:
    quantity: Quantity
    span: Span
    kind: ValueKind = field(default=ValueKind.QUANTITY, init=False)


@dataclass(frozen=True, slots=True)
class IdentifierValue:
    name: str
    span: Span
    kind: ValueKind = field(default=ValueKind.IDENTIFIER, init=False)


@dataclass(frozen=True, slots=True)
class ColourValue:
    literal: str
    span: Span
    kind: ValueKind = field(default=ValueKind.COLOUR, init=False)


@dataclass(frozen=True, slots=True)
class ListValue:
    items: tuple[Value, ...]
    span: Span
    kind: ValueKind = field(default=ValueKind.LIST, init=False)


@dataclass(frozen=True, slots=True)
class MapValue:
    entries: tuple[tuple[str, Value], ...]
    span: Span
    kind: ValueKind = field(default=ValueKind.MAP, init=False)


type Value = (
    StringValue
    | IntegerValue
    | DecimalValue
    | BooleanValue
    | DimensionValue
    | QuantityValue
    | IdentifierValue
    | ColourValue
    | ListValue
    | MapValue
)


@dataclass(frozen=True, slots=True)
class Field:
    name: str
    value: Value
    span: Span


@dataclass(frozen=True, slots=True)
class YarnDecl:
    system: str
    fields: tuple[Field, ...]
    span: Span


@dataclass(frozen=True, slots=True)
class StructureDecl:
    family: str
    fields: tuple[Field, ...]
    span: Span


@dataclass(frozen=True, slots=True)
class ConstraintsDecl:
    fields: tuple[Field, ...]
    span: Span


@dataclass(frozen=True, slots=True)
class TransformOp:
    name: str
    value: Value | None
    span: Span


@dataclass(frozen=True, slots=True)
class TransformDecl:
    operations: tuple[TransformOp, ...]
    span: Span


@dataclass(frozen=True, slots=True)
class LoomDecl:
    family: str
    fields: tuple[Field, ...]
    span: Span


@dataclass(frozen=True, slots=True)
class MetadataDecl:
    fields: tuple[Field, ...]
    span: Span


@dataclass(frozen=True, slots=True)
class DesignDecl:
    fields: tuple[Field, ...]
    span: Span


@dataclass(frozen=True, slots=True)
class PhysicalDecl:
    fields: tuple[Field, ...]
    span: Span


@dataclass(frozen=True, slots=True)
class ColourwayDecl:
    identifier: str
    fields: tuple[Field, ...]
    span: Span


@dataclass(frozen=True, slots=True)
class MotifDecl:
    identifier: str
    fields: tuple[Field, ...]
    span: Span


@dataclass(frozen=True, slots=True)
class PanelDecl:
    identifier: str
    fields: tuple[Field, ...]
    span: Span


@dataclass(frozen=True, slots=True)
class ConstructionDecl:
    fields: tuple[Field, ...]
    span: Span


type Declaration = (
    YarnDecl
    | StructureDecl
    | ConstraintsDecl
    | TransformDecl
    | LoomDecl
    | MetadataDecl
    | DesignDecl
    | PhysicalDecl
    | ColourwayDecl
    | MotifDecl
    | PanelDecl
    | ConstructionDecl
)


@dataclass(frozen=True, slots=True)
class Program:
    design_id: str
    grammar_version: str
    declarations: tuple[Declaration, ...]
    span: Span

    def yarn(self, system: str) -> YarnDecl | None:
        for declaration in self.declarations:
            if isinstance(declaration, YarnDecl) and declaration.system == system:
                return declaration
        return None

    def structure(self) -> StructureDecl | None:
        for declaration in self.declarations:
            if isinstance(declaration, StructureDecl):
                return declaration
        return None

    def constraints(self) -> ConstraintsDecl | None:
        for declaration in self.declarations:
            if isinstance(declaration, ConstraintsDecl):
                return declaration
        return None

    def transforms(self) -> TransformDecl | None:
        for declaration in self.declarations:
            if isinstance(declaration, TransformDecl):
                return declaration
        return None

    def loom(self) -> LoomDecl | None:
        for declaration in self.declarations:
            if isinstance(declaration, LoomDecl):
                return declaration
        return None

    def metadata(self) -> MetadataDecl | None:
        for declaration in self.declarations:
            if isinstance(declaration, MetadataDecl):
                return declaration
        return None

    def design(self) -> DesignDecl | None:
        for declaration in self.declarations:
            if isinstance(declaration, DesignDecl):
                return declaration
        return None

    def physical(self) -> PhysicalDecl | None:
        for declaration in self.declarations:
            if isinstance(declaration, PhysicalDecl):
                return declaration
        return None

    def colourways(self) -> tuple[ColourwayDecl, ...]:
        return tuple(
            declaration
            for declaration in self.declarations
            if isinstance(declaration, ColourwayDecl)
        )

    def motifs(self) -> tuple[MotifDecl, ...]:
        return tuple(
            declaration
            for declaration in self.declarations
            if isinstance(declaration, MotifDecl)
        )

    def panels(self) -> tuple[PanelDecl, ...]:
        return tuple(
            declaration
            for declaration in self.declarations
            if isinstance(declaration, PanelDecl)
        )

    def construction(self) -> ConstructionDecl | None:
        for declaration in self.declarations:
            if isinstance(declaration, ConstructionDecl):
                return declaration
        return None


def field_map(fields: tuple[Field, ...]) -> dict[str, Field]:
    """Return a name -> field mapping; duplicate names keep the first entry."""
    result: dict[str, Field] = {}
    for item in fields:
        result.setdefault(item.name, item)
    return result
