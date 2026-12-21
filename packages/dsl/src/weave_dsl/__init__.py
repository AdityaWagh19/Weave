"""WEAVE DSL v1.0: parser and semantic checks."""

from __future__ import annotations

from dataclasses import dataclass

from weave_domain.diagnostics import (
    DiagnosticReport,
    Severity,
    ValidationStatus,
)

from weave_dsl.ast import (
    BooleanValue,
    ColourValue,
    ColourwayDecl,
    ConstraintsDecl,
    ConstructionDecl,
    DecimalValue,
    Declaration,
    DesignDecl,
    Dimension,
    DimensionValue,
    Field,
    IdentifierValue,
    IntegerValue,
    ListValue,
    LoomDecl,
    MapValue,
    MetadataDecl,
    MotifDecl,
    PanelDecl,
    PhysicalDecl,
    Program,
    Quantity,
    QuantityValue,
    StringValue,
    StructureDecl,
    TransformDecl,
    TransformOp,
    Value,
    ValueKind,
    YarnDecl,
    field_map,
)
from weave_dsl.parser import (
    MAX_LIST_ITEMS,
    MAX_MAP_ENTRIES,
    MAX_SOURCE_CHARS,
    MAX_VALUE_DEPTH,
    DslParseError,
    parse,
)
from weave_dsl.semantics import check

__all__ = [
    "MAX_LIST_ITEMS",
    "MAX_MAP_ENTRIES",
    "MAX_SOURCE_CHARS",
    "MAX_VALUE_DEPTH",
    "BooleanValue",
    "ColourValue",
    "ColourwayDecl",
    "ConstraintsDecl",
    "ConstructionDecl",
    "DecimalValue",
    "Declaration",
    "DesignDecl",
    "Dimension",
    "DimensionValue",
    "DslParseError",
    "DslResult",
    "Field",
    "IdentifierValue",
    "IntegerValue",
    "ListValue",
    "LoomDecl",
    "MapValue",
    "MetadataDecl",
    "MotifDecl",
    "PanelDecl",
    "PhysicalDecl",
    "Program",
    "Quantity",
    "QuantityValue",
    "StringValue",
    "StructureDecl",
    "TransformDecl",
    "TransformOp",
    "Value",
    "ValueKind",
    "YarnDecl",
    "check",
    "field_map",
    "parse",
    "validate_source",
]


@dataclass(frozen=True, slots=True)
class DslResult:
    program: Program | None
    report: DiagnosticReport

    @property
    def ok(self) -> bool:
        return self.report.status == ValidationStatus.VALID and self.report.ok


def validate_source(source: str) -> DslResult:
    """Parse and semantically check source without raising on user errors."""
    try:
        program = parse(source)
    except DslParseError as error:
        report = DiagnosticReport(
            status=ValidationStatus.INVALID,
            diagnostics=(error.diagnostic,),
            scope="dsl",
        )
        return DslResult(program=None, report=report)

    diagnostics = check(program)
    has_errors = any(diagnostic.severity == Severity.ERROR for diagnostic in diagnostics)
    report = DiagnosticReport(
        status=ValidationStatus.INVALID if has_errors else ValidationStatus.VALID,
        diagnostics=diagnostics,
        scope="dsl",
    )
    return DslResult(program=program, report=report)
