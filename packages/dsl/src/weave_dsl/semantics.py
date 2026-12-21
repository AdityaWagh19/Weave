"""Semantic checks for WEAVE grammar v1.0.

The checker resolves registry names, rejects unknown fields, validates typed values
and collects deterministic diagnostics. It does not generate matrices or compile IR.
"""

from __future__ import annotations

import re

from weave_domain.diagnostics import (
    Diagnostic,
    ErrorCode,
    Severity,
    Span,
    Stage,
)
from weave_domain.registry import (
    COLOUR_PALETTE,
    STRUCTURE_SPECS,
    SUPPORTED_DIRECTIONS,
    SUPPORTED_FACES,
    SUPPORTED_SYMMETRY,
    SUPPORTED_TRANSFORMS,
)

from weave_dsl.ast import (
    BooleanValue,
    ColourValue,
    ColourwayDecl,
    ConstraintsDecl,
    ConstructionDecl,
    Declaration,
    DesignDecl,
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
    QuantityValue,
    StringValue,
    StructureDecl,
    TransformDecl,
    TransformOp,
    Value,
    YarnDecl,
    field_map,
)

_VERSION_RE = re.compile(r"^(?P<major>[0-9]+)\.(?P<minor>[0-9]+)$")

YARN_FIELDS = ("material", "colours", "colour_repeat", "repeat_sequence", "density")
CONSTRAINT_FIELDS = (
    "max_float_warp",
    "max_float_weft",
    "symmetry",
    "require_periodic_repeat",
    "max_shafts",
    "max_treadles",
)
LOOM_FIELDS = (
    "profile",
    "shafts",
    "treadles",
    "heddle_capacity",
    "reed_width",
    "max_picks",
    "max_repeat",
    "supports_direct_lift_plan",
    "supports_treadle_tie_up",
)
METADATA_FIELDS = ("notes", "author", "source", "description", "tags")
DESIGN_FIELDS = ("product", "use", "style")
PHYSICAL_FIELDS = ("width_cm", "length_cm")
COLOURWAY_FIELDS = ("warp", "weft")
MOTIF_FIELDS = (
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
)
PANEL_FIELDS = ("x", "y", "width", "height", "motif", "colourway", "tile", "label")
CONSTRUCTION_FIELDS = ("finish", "join", "layers", "notes")
CREATIVE_MOTIF_KINDS = ("grid", "stripes", "checker", "diamond", "border")
MOTIF_EFFECTS = ("invert", "warp_over", "weft_over", "keep")
MAX_MOTIF_DIMENSION = 256
_MOTIF_SYMBOL_RE = re.compile(r"^[A-Za-z0-9._#-]$")
TRANSFORM_AXES = ("vertical", "horizontal", "both", "point")
REVERSE_AXES = ("warp", "weft", "both")
REQUIRED_STRUCTURE_FIELDS: dict[str, tuple[str, ...]] = {
    "plain": ("repeat",),
    "basket": ("repeat",),
    "twill": ("repeat", "warp_over", "weft_over"),
    "satin": ("repeat", "move"),
    "diamond": ("repeat", "base"),
    "herringbone": ("repeat", "base"),
}
TWILL_VARIANTS = {
    (2, 2): "2/2",
    (2, 1): "2/1",
    (3, 1): "3/1",
}
TWILL_REPEAT = {"2/2": 4, "2/1": 3, "3/1": 4}
SATIN_MOVE = {"5-end": 2, "8-end": 3}
SATIN_REPEAT = {"5-end": 5, "8-end": 8}


def _error(
    code: ErrorCode,
    stage: Stage,
    message: str,
    span: Span | None,
    *,
    expected: tuple[str, ...] = (),
    actual: str | None = None,
) -> Diagnostic:
    return Diagnostic(
        code=code,
        severity=Severity.ERROR,
        message=message,
        stage=stage,
        span=span,
        expected=expected,
        actual=actual,
    )


def _type_error(field: Field, expected: str) -> Diagnostic:
    return _error(
        ErrorCode.DSL_TYPE_EXPECTED_IDENTIFIER,
        Stage.TYPE,
        f"Field {field.name!r} expects {expected}.",
        field.span,
        expected=(expected,),
        actual=field.value.kind.value,
    )


def _check_fields(
    fields: tuple[Field, ...],
    allowed: tuple[str, ...],
    declaration: str,
) -> list[Diagnostic]:
    diagnostics: list[Diagnostic] = []
    seen: set[str] = set()
    for field in fields:
        if field.name not in allowed:
            diagnostics.append(
                _error(
                    ErrorCode.DSL_SEMANTIC_UNKNOWN_FIELD,
                    Stage.SEMANTIC,
                    f"Unknown {declaration} field {field.name!r}.",
                    field.span,
                    expected=tuple(sorted(allowed)),
                    actual=field.name,
                )
            )
        if field.name in seen:
            diagnostics.append(
                _error(
                    ErrorCode.DSL_SEMANTIC_DUPLICATE_FIELD,
                    Stage.SEMANTIC,
                    f"Duplicate field {field.name!r} in {declaration}.",
                    field.span,
                    actual=field.name,
                )
            )
        seen.add(field.name)
    return diagnostics


def _check_positive_dimension(field: Field) -> Diagnostic | None:
    if not isinstance(field.value, DimensionValue):
        return _type_error(field, "a WxH dimension such as 4x4")
    if field.value.dimension.warp <= 0 or field.value.dimension.weft <= 0:
        return _error(
            ErrorCode.DSL_SEMANTIC_INVALID_REPEAT,
            Stage.SEMANTIC,
            "Repeat/dimension values must be positive.",
            field.span,
            actual=f"{field.value.dimension.warp}x{field.value.dimension.weft}",
        )
    return None


def _check_integer(
    field: Field,
    *,
    positive: bool = True,
    expected: str = "a positive integer",
) -> Diagnostic | None:
    if not isinstance(field.value, IntegerValue):
        return _type_error(field, expected)
    if positive and field.value.number <= 0:
        return _error(
            ErrorCode.DSL_SEMANTIC_INVALID_VALUE,
            Stage.SEMANTIC,
            f"Field {field.name!r} must be a positive integer.",
            field.span,
            actual=str(field.value.number),
        )
    return None


def _check_integer_bounds(
    field: Field,
    *,
    minimum: int,
    maximum: int,
    expected: str,
) -> Diagnostic | None:
    if not isinstance(field.value, IntegerValue):
        return _type_error(field, expected)
    if not minimum <= field.value.number <= maximum:
        return _error(
            ErrorCode.DSL_SEMANTIC_INVALID_VALUE,
            Stage.SEMANTIC,
            f"Field {field.name!r} must be in {minimum}..{maximum}.",
            field.span,
            expected=(f"{minimum}..{maximum}",),
            actual=str(field.value.number),
        )
    return None


def _check_boolean(field: Field) -> Diagnostic | None:
    if not isinstance(field.value, BooleanValue):
        return _type_error(field, "true or false")
    return None


def _check_identifier(field: Field, allowed: tuple[str, ...]) -> Diagnostic | None:
    if not isinstance(field.value, IdentifierValue):
        return _type_error(field, "one of: " + ", ".join(allowed))
    if field.value.name not in allowed:
        return _error(
            ErrorCode.DSL_SEMANTIC_INVALID_VALUE,
            Stage.SEMANTIC,
            f"Invalid value {field.value.name!r} for {field.name!r}.",
            field.span,
            expected=allowed,
            actual=field.value.name,
        )
    return None


def _check_string_or_identifier(field: Field) -> Diagnostic | None:
    if not isinstance(field.value, (StringValue, IdentifierValue)):
        return _type_error(field, "a string or identifier")
    return None


def _check_colour_list(field: Field) -> Diagnostic | None:
    if not isinstance(field.value, ListValue):
        return _type_error(field, "a list of colours")
    for item in field.value.items:
        diagnostic = _check_colour_value(item, field.name)
        if diagnostic is not None:
            return diagnostic
    return None


def _check_colour_value(value: Value, name: str) -> Diagnostic | None:
    if isinstance(value, ColourValue):
        return None
    if not isinstance(value, IdentifierValue):
        return _error(
            ErrorCode.DSL_TYPE_EXPECTED_IDENTIFIER,
            Stage.TYPE,
            f"Field {name!r} expects palette names or #RRGGBB colours.",
            value.span,
            expected=("palette name or #RRGGBB",),
            actual=value.kind.value,
        )
    if value.name not in COLOUR_PALETTE:
        return _error(
            ErrorCode.DSL_SEMANTIC_INVALID_VALUE,
            Stage.SEMANTIC,
            f"Unknown colour palette key {value.name!r}.",
            value.span,
            expected=tuple(sorted(COLOUR_PALETTE)),
            actual=value.name,
        )
    return None


def _check_yarn(declaration: YarnDecl) -> list[Diagnostic]:
    diagnostics = _check_fields(declaration.fields, YARN_FIELDS, "yarn")
    for field in declaration.fields:
        if field.name == "density":
            if not isinstance(field.value, QuantityValue):
                diagnostics.append(_type_error(field, "a quantity such as 24 ends_per_cm"))
                continue
            quantity = field.value.quantity
            if quantity.amount <= 0:
                diagnostics.append(
                    _error(
                        ErrorCode.DSL_SEMANTIC_INVALID_VALUE,
                        Stage.SEMANTIC,
                        "Density must be positive.",
                        field.span,
                    )
                )
            expected_units = (
                ("ends_per_cm",)
                if declaration.system == "warp"
                else ("picks_per_cm",)
            )
            if quantity.unit not in expected_units:
                diagnostics.append(
                    _error(
                        ErrorCode.DSL_SEMANTIC_INVALID_VALUE,
                        Stage.SEMANTIC,
                        f"Density unit {quantity.unit!r} does not match {declaration.system}.",
                        field.span,
                        expected=expected_units,
                        actual=quantity.unit,
                    )
                )
        elif field.name in ("colours", "colour_repeat", "repeat_sequence"):
            diagnostic = _check_colour_list(field)
            if diagnostic is not None:
                diagnostics.append(diagnostic)
        elif field.name == "material" and not isinstance(
            field.value, (StringValue, IdentifierValue)
        ):
            diagnostics.append(_type_error(field, "a material name"))
    diagnostics.extend(_check_yarn_colour_sequences(declaration))
    return diagnostics


def _check_yarn_colour_sequences(declaration: YarnDecl) -> list[Diagnostic]:
    fields = field_map(declaration.fields)
    colours = fields.get("colours")
    declared: set[str] = set()
    if colours is not None and isinstance(colours.value, ListValue):
        for item in colours.value.items:
            if isinstance(item, ColourValue):
                declared.add(item.literal.lower())
            elif isinstance(item, IdentifierValue):
                declared.add(item.name)
    diagnostics: list[Diagnostic] = []
    for name in ("colour_repeat", "repeat_sequence"):
        field = fields.get(name)
        if field is None or not isinstance(field.value, ListValue):
            continue
        for item in field.value.items:
            if isinstance(item, ColourValue):
                reference = item.literal.lower()
            elif isinstance(item, IdentifierValue):
                reference = item.name
            else:
                continue
            if reference not in declared:
                diagnostics.append(
                    _error(
                        ErrorCode.DSL_SEMANTIC_INVALID_VALUE,
                        Stage.SEMANTIC,
                        f"{name} references colour {reference!r} not listed in colours.",
                        item.span,
                        expected=tuple(sorted(declared)),
                        actual=reference,
                    )
                )
    return diagnostics


def _check_structure(declaration: StructureDecl) -> list[Diagnostic]:
    spec = STRUCTURE_SPECS.get(declaration.family)
    if spec is None:
        return [
            _error(
                ErrorCode.DSL_SEMANTIC_UNKNOWN_STRUCTURE,
                Stage.SEMANTIC,
                f"Unknown structure family {declaration.family!r}.",
                declaration.span,
                expected=tuple(sorted(STRUCTURE_SPECS)),
                actual=declaration.family,
            )
        ]

    diagnostics = _check_fields(declaration.fields, spec.allowed_fields, "structure")
    seen = {field.name for field in declaration.fields}
    required = REQUIRED_STRUCTURE_FIELDS[declaration.family]
    missing = tuple(name for name in required if name not in seen)
    if missing:
        diagnostics.append(
            _error(
                ErrorCode.DSL_SEMANTIC_MISSING_FIELD,
                Stage.SEMANTIC,
                f"Structure {declaration.family!r} is missing required fields.",
                declaration.span,
                expected=required,
                actual=", ".join(missing),
            )
        )
    for field in declaration.fields:
        if field.name in ("repeat", "dimensions"):
            diagnostic = _check_positive_dimension(field)
            if diagnostic is not None:
                diagnostics.append(diagnostic)
        elif field.name == "variant":
            if not isinstance(field.value, (StringValue, IdentifierValue)):
                diagnostics.append(_type_error(field, "a variant string"))
                continue
            variant = (
                field.value.text
                if isinstance(field.value, StringValue)
                else field.value.name
            )
            if not spec.supports(variant):
                diagnostics.append(
                    _error(
                        ErrorCode.DSL_SEMANTIC_INVALID_VALUE,
                        Stage.SEMANTIC,
                        f"Unsupported {declaration.family} variant {variant!r}.",
                        field.span,
                        expected=spec.variants,
                        actual=variant,
                    )
                )
        elif field.name in ("step", "warp_over", "weft_over", "move", "block"):
            diagnostic = _check_integer(field)
            if diagnostic is not None:
                diagnostics.append(diagnostic)
        elif field.name == "direction":
            diagnostic = _check_identifier(field, SUPPORTED_DIRECTIONS)
            if diagnostic is not None:
                diagnostics.append(diagnostic)
        elif field.name == "face":
            diagnostic = _check_identifier(field, SUPPORTED_FACES)
            if diagnostic is not None:
                diagnostics.append(diagnostic)
        elif field.name == "base":
            diagnostic = _check_identifier(field, ("twill",))
            if diagnostic is not None:
                diagnostics.append(diagnostic)
        elif field.name in ("colour_sequence", "colour_repeat"):
            diagnostic = _check_colour_list(field)
            if diagnostic is not None:
                diagnostics.append(diagnostic)
    diagnostics.extend(_check_structure_parameters(declaration))
    return diagnostics


def _field_text(field: Field | None) -> str | None:
    if field is None:
        return None
    if isinstance(field.value, StringValue):
        return field.value.text
    if isinstance(field.value, IdentifierValue):
        return field.value.name
    return None


def _check_structure_parameters(declaration: StructureDecl) -> list[Diagnostic]:
    fields = field_map(declaration.fields)
    variant_field = fields.get("variant")
    step = fields.get("step")
    repeat_field = fields.get("repeat")
    diagnostics: list[Diagnostic] = []

    if step is not None and isinstance(step.value, IntegerValue) and step.value.number != 1:
        diagnostics.append(
            _error(
                ErrorCode.DSL_SEMANTIC_INVALID_VALUE,
                Stage.SEMANTIC,
                "R1 twill-derived structures require step 1; step is recorded "
                "explicitly, not inferred.",
                step.span,
                expected=("1",),
                actual=str(step.value.number),
            )
        )

    if declaration.family in ("twill", "diamond", "herringbone"):
        diagnostics.extend(_check_twill_parameters(declaration, fields))
    elif declaration.family == "satin":
        diagnostics.extend(
            _check_satin_parameters(
                variant_field=variant_field,
                repeat_field=repeat_field,
                fields=fields,
            )
        )
    elif declaration.family in ("plain", "basket"):
        diagnostics.extend(
            _check_plain_basket_parameters(
                family=declaration.family,
                repeat_field=repeat_field,
            )
        )
    return diagnostics


def _check_plain_basket_parameters(
    *,
    family: str,
    repeat_field: Field | None,
) -> list[Diagnostic]:
    if repeat_field is None or not isinstance(repeat_field.value, DimensionValue):
        return []
    dimension = repeat_field.value.dimension
    if family == "plain":
        if (
            dimension.warp < 2
            or dimension.weft < 2
            or dimension.warp % 2
            or dimension.weft % 2
        ):
            return [
                _error(
                    ErrorCode.DSL_SEMANTIC_INVALID_REPEAT,
                    Stage.SEMANTIC,
                    "Plain weave requires a declared repeat of at least 2x2 with "
                    "even warp and weft dimensions.",
                    repeat_field.span,
                    expected=("even dimensions >= 2x2",),
                    actual=f"{dimension.warp}x{dimension.weft}",
                )
            ]
    elif (
        dimension.warp % 4
        or dimension.weft % 4
        or dimension.warp < 4
        or dimension.weft < 4
    ):
        return [
            _error(
                ErrorCode.DSL_SEMANTIC_INVALID_REPEAT,
                Stage.SEMANTIC,
                "2/2 basket weave requires a declared repeat that is a whole "
                "multiple of 4x4.",
                repeat_field.span,
                expected=("multiple of 4x4",),
                actual=f"{dimension.warp}x{dimension.weft}",
            )
        ]
    return []


def _check_twill_parameters(
    declaration: StructureDecl,
    fields: dict[str, Field],
) -> list[Diagnostic]:
    diagnostics: list[Diagnostic] = []
    warp_over = fields.get("warp_over")
    weft_over = fields.get("weft_over")
    variant_field = fields.get("variant")
    expected_variant: str | None = None

    if (
        warp_over is not None
        and weft_over is not None
        and isinstance(warp_over.value, IntegerValue)
        and isinstance(weft_over.value, IntegerValue)
    ):
        expected_variant = TWILL_VARIANTS.get(
            (warp_over.value.number, weft_over.value.number)
        )
        if expected_variant is None:
            diagnostics.append(
                _error(
                    ErrorCode.DSL_SEMANTIC_INVALID_VALUE,
                    Stage.SEMANTIC,
                    "The twill float counts do not form a supported R1 variant.",
                    warp_over.span,
                    expected=tuple(sorted(set(TWILL_VARIANTS.values()))),
                    actual=f"{warp_over.value.number}/{weft_over.value.number}",
                )
            )
        else:
            declared_variant = _field_text(variant_field)
            if declared_variant is not None and declared_variant != expected_variant:
                diagnostics.append(
                    _error(
                        ErrorCode.DSL_SEMANTIC_INVALID_VALUE,
                        Stage.SEMANTIC,
                        "The declared variant conflicts with the twill float counts.",
                        variant_field.span if variant_field is not None else warp_over.span,
                        expected=(expected_variant,),
                        actual=declared_variant,
                    )
                )

    if declaration.family == "twill":
        variant = _field_text(variant_field) or expected_variant
        if variant is None or variant not in TWILL_REPEAT:
            return diagnostics
        repeat_field = fields.get("repeat")
        if repeat_field is None or not isinstance(repeat_field.value, DimensionValue):
            return diagnostics
        expected_repeat = TWILL_REPEAT[variant]
        dimension = repeat_field.value.dimension
        if (
            dimension.warp % expected_repeat != 0
            or dimension.weft % expected_repeat != 0
        ):
            diagnostics.append(
                _error(
                    ErrorCode.DSL_SEMANTIC_INVALID_REPEAT,
                    Stage.SEMANTIC,
                    f"Twill {variant} requires a declared repeat that is a whole "
                    f"multiple of {expected_repeat}x{expected_repeat}.",
                    repeat_field.span,
                    expected=(
                        f"whole multiple of {expected_repeat}x{expected_repeat}",
                    ),
                    actual=f"{dimension.warp}x{dimension.weft}",
                )
            )
        return diagnostics

    if declaration.family in ("diamond", "herringbone"):
        variant = _field_text(variant_field) or expected_variant
        repeat_field = fields.get("repeat")
        if (
            variant is None
            or variant not in TWILL_REPEAT
            or repeat_field is None
            or not isinstance(repeat_field.value, DimensionValue)
        ):
            return diagnostics
        period = TWILL_REPEAT[variant]
        dimension = repeat_field.value.dimension
        block_field = fields.get("block")
        if declaration.family == "diamond":
            block = period
            if (
                block_field is not None
                and isinstance(block_field.value, IntegerValue)
                and block_field.value.number != period
            ):
                diagnostics.append(
                    _error(
                        ErrorCode.DSL_SEMANTIC_INVALID_VALUE,
                        Stage.SEMANTIC,
                        f"Diamond block must equal the base twill period {period}.",
                        block_field.span,
                        expected=(str(period),),
                        actual=str(block_field.value.number),
                    )
                )
            unit_warp = 2 * period
            unit_weft = 2 * period
            label = f"multiple of {unit_warp}x{unit_weft} (2n x 2n)"
        else:
            block = 4
            if (
                block_field is not None
                and isinstance(block_field.value, IntegerValue)
                and block_field.value.number > 0
            ):
                block = block_field.value.number
            unit_warp = 2 * block
            unit_weft = period
            label = f"multiple of {unit_warp}x{unit_weft} (2b x n)"
        if (
            dimension.warp % unit_warp != 0
            or dimension.weft % unit_weft != 0
        ):
            diagnostics.append(
                _error(
                    ErrorCode.DSL_SEMANTIC_INVALID_REPEAT,
                    Stage.SEMANTIC,
                    f"{declaration.family.capitalize()} {variant} requires a "
                    f"declared repeat that is a whole {label}.",
                    repeat_field.span,
                    expected=(f"whole {label}",),
                    actual=f"{dimension.warp}x{dimension.weft}",
                )
            )
    return diagnostics


def _check_satin_parameters(
    *,
    variant_field: Field | None,
    repeat_field: Field | None,
    fields: dict[str, Field],
) -> list[Diagnostic]:
    diagnostics: list[Diagnostic] = []
    dimension = (
        repeat_field.value.dimension
        if repeat_field is not None and isinstance(repeat_field.value, DimensionValue)
        else None
    )
    declared_variant = _field_text(variant_field)
    inferred_variant: str | None = None
    if dimension is not None:
        if dimension.warp != dimension.weft or dimension.warp not in (5, 8):
            diagnostics.append(
                _error(
                    ErrorCode.DSL_SEMANTIC_INVALID_REPEAT,
                    Stage.SEMANTIC,
                    "R1 satin requires a square 5x5 or 8x8 repeat.",
                    repeat_field.span if repeat_field is not None else None,
                    expected=("5x5", "8x8"),
                    actual=f"{dimension.warp}x{dimension.weft}",
                )
            )
        else:
            inferred_variant = "5-end" if dimension.warp == 5 else "8-end"

    variant = declared_variant or inferred_variant
    if (
        declared_variant is not None
        and inferred_variant is not None
        and declared_variant != inferred_variant
    ):
        diagnostics.append(
            _error(
                ErrorCode.DSL_SEMANTIC_INVALID_REPEAT,
                Stage.SEMANTIC,
                "The declared satin variant conflicts with the repeat size.",
                variant_field.span if variant_field is not None else None,
                expected=(inferred_variant,),
                actual=declared_variant,
            )
        )

    move_field = fields.get("move")
    if (
        move_field is not None
        and isinstance(move_field.value, IntegerValue)
        and variant in SATIN_MOVE
    ):
        expected_move = SATIN_MOVE[variant]
        if move_field.value.number != expected_move:
            diagnostics.append(
                _error(
                    ErrorCode.DSL_SEMANTIC_INVALID_VALUE,
                    Stage.SEMANTIC,
                    f"Satin {variant} requires move {expected_move}.",
                    move_field.span,
                    expected=(str(expected_move),),
                    actual=str(move_field.value.number),
                )
            )
    return diagnostics


def _check_constraints(declaration: ConstraintsDecl) -> list[Diagnostic]:
    diagnostics = _check_fields(declaration.fields, CONSTRAINT_FIELDS, "constraints")
    for field in declaration.fields:
        if field.name in ("max_float_warp", "max_float_weft"):
            if not isinstance(field.value, QuantityValue):
                diagnostics.append(_type_error(field, "a quantity in crossings"))
                continue
            if field.value.quantity.unit != "crossings":
                diagnostics.append(
                    _error(
                        ErrorCode.DSL_SEMANTIC_INVALID_VALUE,
                        Stage.SEMANTIC,
                        "Float limits require the 'crossings' unit.",
                        field.span,
                        expected=("crossings",),
                        actual=field.value.quantity.unit,
                    )
                )
            if field.value.quantity.amount <= 0:
                diagnostics.append(
                    _error(
                        ErrorCode.DSL_SEMANTIC_INVALID_VALUE,
                        Stage.SEMANTIC,
                        "Float limits must be positive.",
                        field.span,
                    )
                )
        elif field.name == "symmetry":
            diagnostic = _check_identifier(field, SUPPORTED_SYMMETRY)
            if diagnostic is not None:
                diagnostics.append(diagnostic)
        elif field.name == "require_periodic_repeat":
            diagnostic = _check_boolean(field)
            if diagnostic is not None:
                diagnostics.append(diagnostic)
        elif field.name == "max_shafts":
            diagnostic = _check_integer_bounds(
                field,
                minimum=2,
                maximum=24,
                expected="an integer from 2 to 24",
            )
            if diagnostic is not None:
                diagnostics.append(diagnostic)
        elif field.name == "max_treadles":
            diagnostic = _check_integer_bounds(
                field,
                minimum=0,
                maximum=24,
                expected="an integer from 0 to 24",
            )
            if diagnostic is not None:
                diagnostics.append(diagnostic)
    return diagnostics


def _check_loom(declaration: LoomDecl) -> list[Diagnostic]:
    diagnostics = _check_fields(declaration.fields, LOOM_FIELDS, "loom")
    for field in declaration.fields:
        if field.name == "profile":
            diagnostic = _check_string_or_identifier(field)
            if diagnostic is not None:
                diagnostics.append(diagnostic)
            elif isinstance(field.value, (StringValue, IdentifierValue)):
                name = (
                    field.value.text
                    if isinstance(field.value, StringValue)
                    else field.value.name
                )
                if name not in ("auto", "r1-default"):
                    diagnostics.append(
                        _error(
                            ErrorCode.DSL_SEMANTIC_INVALID_VALUE,
                            Stage.SEMANTIC,
                            f"Unknown loom profile {name!r}.",
                            field.span,
                            expected=("auto", "r1-default"),
                            actual=name,
                        )
                    )
        elif field.name in ("shafts", "treadles"):
            if isinstance(field.value, IdentifierValue) and field.value.name == "auto":
                continue
            if field.name == "shafts":
                diagnostic = _check_integer_bounds(
                    field,
                    minimum=2,
                    maximum=24,
                    expected="an integer from 2 to 24, or auto",
                )
            else:
                diagnostic = _check_integer_bounds(
                    field,
                    minimum=0,
                    maximum=24,
                    expected="an integer from 0 to 24, or auto",
                )
            if diagnostic is not None:
                diagnostics.append(diagnostic)
        elif field.name in ("supports_direct_lift_plan", "supports_treadle_tie_up"):
            diagnostic = _check_boolean(field)
            if diagnostic is not None:
                diagnostics.append(diagnostic)
        elif field.name in ("heddle_capacity", "max_picks"):
            diagnostic = _check_integer(field)
            if diagnostic is not None:
                diagnostics.append(diagnostic)
        elif field.name == "max_repeat":
            if isinstance(field.value, DimensionValue):
                diagnostic = _check_positive_dimension(field)
            elif isinstance(field.value, IntegerValue):
                diagnostic = _check_integer(field)
            else:
                diagnostic = _type_error(field, "a WxH dimension or positive integer")
            if diagnostic is not None:
                diagnostics.append(diagnostic)
        elif field.name == "reed_width":
            if isinstance(field.value, QuantityValue):
                if field.value.quantity.unit != "cm":
                    diagnostics.append(
                        _error(
                            ErrorCode.DSL_SEMANTIC_INVALID_VALUE,
                            Stage.SEMANTIC,
                            "Reed width requires the 'cm' unit.",
                            field.span,
                            expected=("cm",),
                            actual=field.value.quantity.unit,
                        )
                    )
                elif field.value.quantity.amount <= 0:
                    diagnostics.append(
                        _error(
                            ErrorCode.DSL_SEMANTIC_INVALID_VALUE,
                            Stage.SEMANTIC,
                            "Reed width must be positive.",
                            field.span,
                        )
                    )
            else:
                diagnostics.append(_type_error(field, "a length quantity in cm"))
    return diagnostics


def _check_metadata(declaration: MetadataDecl) -> list[Diagnostic]:
    diagnostics = _check_fields(declaration.fields, METADATA_FIELDS, "metadata")
    for field in declaration.fields:
        if field.name in ("notes", "author", "source", "description"):
            if not isinstance(field.value, StringValue):
                diagnostics.append(_type_error(field, "a string"))
        elif field.name == "tags" and (
            not isinstance(field.value, ListValue)
            or any(
                not isinstance(item, (StringValue, IdentifierValue))
                for item in field.value.items
            )
        ):
            diagnostics.append(_type_error(field, "a list of strings"))
    return diagnostics


def _missing_field(
    declaration: str,
    field_name: str,
    span: Span,
) -> Diagnostic:
    return _error(
        ErrorCode.DSL_SEMANTIC_MISSING_FIELD,
        Stage.SEMANTIC,
        f"Missing required {declaration} field {field_name!r}.",
        span,
        expected=(field_name,),
    )


def _check_design(declaration: DesignDecl) -> list[Diagnostic]:
    diagnostics = _check_fields(declaration.fields, DESIGN_FIELDS, "design")
    fields = field_map(declaration.fields)
    product = fields.get("product")
    if product is None:
        diagnostics.append(_missing_field("design", "product", declaration.span))
    elif not isinstance(product.value, StringValue):
        diagnostics.append(_type_error(product, "a non-empty string"))
    elif not product.value.text.strip():
        diagnostics.append(
            _error(
                ErrorCode.DSL_SEMANTIC_INVALID_VALUE,
                Stage.SEMANTIC,
                "Field 'product' must not be empty.",
                product.span,
            )
        )
    for name in ("use", "style"):
        field = fields.get(name)
        if field is None:
            continue
        if not isinstance(field.value, StringValue):
            diagnostics.append(_type_error(field, "a non-empty string"))
        elif not field.value.text.strip():
            diagnostics.append(
                _error(
                    ErrorCode.DSL_SEMANTIC_INVALID_VALUE,
                    Stage.SEMANTIC,
                    f"Field {name!r} must not be empty.",
                    field.span,
                )
            )
    return diagnostics


def _check_physical(declaration: PhysicalDecl) -> list[Diagnostic]:
    diagnostics = _check_fields(declaration.fields, PHYSICAL_FIELDS, "physical")
    fields = field_map(declaration.fields)
    for name in PHYSICAL_FIELDS:
        field = fields.get(name)
        if field is None:
            diagnostics.append(_missing_field("physical", name, declaration.span))
            continue
        diagnostic = _check_integer_bounds(
            field,
            minimum=1,
            maximum=100_000,
            expected="a positive integer in centimetres",
        )
        if diagnostic is not None:
            diagnostics.append(diagnostic)
    return diagnostics


def _check_colourway(declaration: ColourwayDecl) -> list[Diagnostic]:
    diagnostics = _check_fields(declaration.fields, COLOURWAY_FIELDS, "colourway")
    fields = field_map(declaration.fields)
    list_fields = [
        field
        for field in (fields.get(name) for name in COLOURWAY_FIELDS)
        if field is not None
    ]
    has_colours = False
    all_valid_lists_empty = bool(list_fields)
    for field in list_fields:
        diagnostic = _check_colour_list(field)
        if diagnostic is not None:
            diagnostics.append(diagnostic)
            all_valid_lists_empty = False
            continue
        if isinstance(field.value, ListValue) and field.value.items:
            has_colours = True
    if not list_fields or (all_valid_lists_empty and not has_colours):
        diagnostics.append(
            _error(
                ErrorCode.DSL_SEMANTIC_INVALID_VALUE,
                Stage.SEMANTIC,
                "Colourway requires at least one warp or weft colour.",
                declaration.span,
            )
        )
    return diagnostics


def _check_motif(declaration: MotifDecl) -> list[Diagnostic]:
    diagnostics = _check_fields(declaration.fields, MOTIF_FIELDS, "motif")
    fields = field_map(declaration.fields)

    kind_field = fields.get("kind")
    kind: str | None = None
    if kind_field is None:
        diagnostics.append(_missing_field("motif", "kind", declaration.span))
    else:
        diagnostic = _check_identifier(kind_field, CREATIVE_MOTIF_KINDS)
        if diagnostic is not None:
            diagnostics.append(diagnostic)
        elif isinstance(kind_field.value, IdentifierValue):
            kind = kind_field.value.name

    for name in ("width", "height"):
        field = fields.get(name)
        if field is None:
            diagnostics.append(_missing_field("motif", name, declaration.span))
            continue
        diagnostic = _check_integer_bounds(
            field,
            minimum=1,
            maximum=MAX_MOTIF_DIMENSION,
            expected=f"an integer in 1..{MAX_MOTIF_DIMENSION}",
        )
        if diagnostic is not None:
            diagnostics.append(diagnostic)

    effect = fields.get("effect")
    if effect is not None:
        diagnostic = _check_identifier(effect, MOTIF_EFFECTS)
        if diagnostic is not None:
            diagnostics.append(diagnostic)

    direction = fields.get("direction")
    if direction is not None:
        diagnostic = _check_identifier(direction, ("vertical", "horizontal"))
        if diagnostic is not None:
            diagnostics.append(diagnostic)

    for name in ("cell", "period", "margin"):
        field = fields.get(name)
        if field is None:
            continue
        diagnostic = _check_integer_bounds(
            field,
            minimum=1,
            maximum=MAX_MOTIF_DIMENSION,
            expected=f"an integer in 1..{MAX_MOTIF_DIMENSION}",
        )
        if diagnostic is not None:
            diagnostics.append(diagnostic)

    width = _integer_value(fields.get("width"))
    height = _integer_value(fields.get("height"))
    rows_field = fields.get("rows")
    if kind == "grid":
        if rows_field is None:
            diagnostics.append(_missing_field("motif", "rows", declaration.span))
        else:
            diagnostics.extend(_check_motif_rows(rows_field, width, height))
    elif rows_field is not None:
        if not isinstance(rows_field.value, ListValue):
            diagnostics.append(_type_error(rows_field, "a list of row strings"))
        elif rows_field.value.items:
            diagnostics.append(
                _error(
                    ErrorCode.DSL_SEMANTIC_INVALID_VALUE,
                    Stage.SEMANTIC,
                    "Field 'rows' is only valid for grid motifs.",
                    rows_field.span,
                )
            )

    palette_field = fields.get("palette")
    if palette_field is not None:
        if not isinstance(palette_field.value, MapValue):
            diagnostics.append(_type_error(palette_field, "a map of symbol colours"))
        else:
            seen: set[str] = set()
            for symbol, item in palette_field.value.entries:
                if symbol in seen:
                    diagnostics.append(
                        _error(
                            ErrorCode.DSL_SEMANTIC_DUPLICATE_FIELD,
                            Stage.SEMANTIC,
                            f"Duplicate motif palette symbol {symbol!r}.",
                            item.span,
                            actual=symbol,
                        )
                    )
                seen.add(symbol)
                diagnostic = _check_colour_value(item, f"palette.{symbol}")
                if diagnostic is not None:
                    diagnostics.append(diagnostic)
    return diagnostics


def _integer_value(field: Field | None) -> int | None:
    if field is not None and isinstance(field.value, IntegerValue):
        return field.value.number
    return None


def _check_motif_rows(
    field: Field,
    width: int | None,
    height: int | None,
) -> list[Diagnostic]:
    if not isinstance(field.value, ListValue):
        return [_type_error(field, "a list of row strings")]
    diagnostics: list[Diagnostic] = []
    rows: list[tuple[str, Span]] = []
    for item in field.value.items:
        if not isinstance(item, StringValue):
            diagnostics.append(_type_error(field, "a list of row strings"))
            return diagnostics
        rows.append((item.text, item.span))
    if height is not None and len(rows) != height:
        diagnostics.append(
            _error(
                ErrorCode.DSL_SEMANTIC_INVALID_VALUE,
                Stage.SEMANTIC,
                "Grid motif rows must match the declared height.",
                field.span,
                expected=(str(height),),
                actual=str(len(rows)),
            )
        )
    for row, span in rows:
        if width is not None and len(row) != width:
            diagnostics.append(
                _error(
                    ErrorCode.DSL_SEMANTIC_INVALID_VALUE,
                    Stage.SEMANTIC,
                    "Grid motif row length must match the declared width.",
                    span,
                    expected=(str(width),),
                    actual=str(len(row)),
                )
            )
        if any(_MOTIF_SYMBOL_RE.fullmatch(character) is None for character in row):
            diagnostics.append(
                _error(
                    ErrorCode.DSL_SEMANTIC_INVALID_VALUE,
                    Stage.SEMANTIC,
                    "Grid motif rows contain an unsupported symbol.",
                    span,
                )
            )
    return diagnostics


def _check_panel(declaration: PanelDecl) -> list[Diagnostic]:
    diagnostics = _check_fields(declaration.fields, PANEL_FIELDS, "panel")
    fields = field_map(declaration.fields)
    for name in ("x", "y"):
        field = fields.get(name)
        if field is None:
            diagnostics.append(_missing_field("panel", name, declaration.span))
            continue
        diagnostic = _check_integer_bounds(
            field,
            minimum=0,
            maximum=MAX_MOTIF_DIMENSION,
            expected=f"an integer in 0..{MAX_MOTIF_DIMENSION}",
        )
        if diagnostic is not None:
            diagnostics.append(diagnostic)
    for name in ("width", "height"):
        field = fields.get(name)
        if field is None:
            diagnostics.append(_missing_field("panel", name, declaration.span))
            continue
        diagnostic = _check_integer_bounds(
            field,
            minimum=1,
            maximum=MAX_MOTIF_DIMENSION,
            expected=f"an integer in 1..{MAX_MOTIF_DIMENSION}",
        )
        if diagnostic is not None:
            diagnostics.append(diagnostic)
    for name in ("motif", "colourway"):
        field = fields.get(name)
        if field is not None and not isinstance(field.value, IdentifierValue):
            diagnostics.append(_type_error(field, "a motif/colourway identifier"))
    tile = fields.get("tile")
    if tile is not None:
        diagnostic = _check_boolean(tile)
        if diagnostic is not None:
            diagnostics.append(diagnostic)
    label = fields.get("label")
    if label is not None:
        if not isinstance(label.value, StringValue):
            diagnostics.append(_type_error(label, "a non-empty string"))
        elif not label.value.text.strip():
            diagnostics.append(
                _error(
                    ErrorCode.DSL_SEMANTIC_INVALID_VALUE,
                    Stage.SEMANTIC,
                    "Field 'label' must not be empty.",
                    label.span,
                )
            )
    return diagnostics


def _check_construction(declaration: ConstructionDecl) -> list[Diagnostic]:
    diagnostics = _check_fields(declaration.fields, CONSTRUCTION_FIELDS, "construction")
    fields = field_map(declaration.fields)
    for name in ("finish", "join", "notes"):
        field = fields.get(name)
        if field is None:
            continue
        if not isinstance(field.value, StringValue):
            diagnostics.append(_type_error(field, "a non-empty string"))
        elif not field.value.text.strip():
            diagnostics.append(
                _error(
                    ErrorCode.DSL_SEMANTIC_INVALID_VALUE,
                    Stage.SEMANTIC,
                    f"Field {name!r} must not be empty.",
                    field.span,
                )
            )
    layers = fields.get("layers")
    if layers is not None:
        diagnostic = _check_integer_bounds(
            layers,
            minimum=1,
            maximum=8,
            expected="an integer in 1..8",
        )
        if diagnostic is not None:
            diagnostics.append(diagnostic)
    return diagnostics


def _check_transform(declaration: TransformDecl) -> list[Diagnostic]:
    # Operations form an ordered list: repeating an operation (for example
    # mirror twice or rotate four times) is valid and intentional. Duplicate
    # detection applies to named fields inside declarations, not list items.
    diagnostics: list[Diagnostic] = []
    for operation in declaration.operations:
        if operation.name not in SUPPORTED_TRANSFORMS:
            diagnostics.append(
                _error(
                    ErrorCode.DSL_SEMANTIC_UNKNOWN_TRANSFORM,
                    Stage.SEMANTIC,
                    f"Unknown transform {operation.name!r}.",
                    operation.span,
                    expected=SUPPORTED_TRANSFORMS,
                    actual=operation.name,
                )
            )
            continue
        diagnostics.extend(_check_transform_value(operation))
    return diagnostics


def _check_transform_value(operation: TransformOp) -> list[Diagnostic]:
    value = operation.value
    name = operation.name
    if name == "tile":
        if not isinstance(value, DimensionValue):
            return [_type_error_operation(operation, "a WxH tiling factor")]
    elif name == "mirror":
        if not isinstance(value, IdentifierValue) or value.name not in TRANSFORM_AXES:
            return [_type_error_operation(operation, "one of: " + ", ".join(TRANSFORM_AXES))]
    elif name == "rotate":
        if not isinstance(value, IntegerValue) or value.number not in (90, 180, 270):
            return [_type_error_operation(operation, "90, 180 or 270")]
    elif name == "reverse":
        if not isinstance(value, IdentifierValue) or value.name not in REVERSE_AXES:
            return [_type_error_operation(operation, "one of: " + ", ".join(REVERSE_AXES))]
    elif name == "offset" and not isinstance(value, (DimensionValue, IntegerValue)):
        return [_type_error_operation(operation, "a WxH offset or integer")]
    return []


def _type_error_operation(operation: TransformOp, expected: str) -> Diagnostic:
    return _error(
        ErrorCode.DSL_SEMANTIC_INVALID_VALUE,
        Stage.SEMANTIC,
        f"Transform {operation.name!r} expects {expected}.",
        operation.span,
        expected=(expected,),
    )


def _check_version(program: Program) -> list[Diagnostic]:
    match = _VERSION_RE.fullmatch(program.grammar_version)
    if match is None:
        return [
            _error(
                ErrorCode.DSL_VERSION_UNSUPPORTED,
                Stage.VERSION,
                f"Malformed grammar version {program.grammar_version!r}; expected major.minor.",
                program.span,
                expected=("1.0",),
                actual=program.grammar_version,
            )
        ]
    if int(match.group("major")) != 1:
        return [
            _error(
                ErrorCode.DSL_VERSION_UNSUPPORTED,
                Stage.VERSION,
                f"Unsupported grammar major version {match.group('major')}.",
                program.span,
                expected=("1.x",),
                actual=program.grammar_version,
            )
        ]
    return []


def _check_design_id(program: Program) -> list[Diagnostic]:
    design_id = program.design_id
    invalid = (
        not design_id
        or len(design_id) > 128
        or design_id in {".", ".."}
        or any(ord(character) < 32 for character in design_id)
        or "/" in design_id
        or "\\" in design_id
    )
    if not invalid:
        return []
    return [
        _error(
            ErrorCode.DSL_SEMANTIC_INVALID_VALUE,
            Stage.SEMANTIC,
            "The design identifier must be a non-empty, non-path string of at most 128 characters.",
            program.span,
            actual=design_id,
        )
    ]


def _declaration_name(declaration: Declaration) -> str:
    if isinstance(declaration, YarnDecl):
        return f"yarn {declaration.system}"
    if isinstance(declaration, StructureDecl):
        return "structure"
    if isinstance(declaration, ConstraintsDecl):
        return "constraints"
    if isinstance(declaration, TransformDecl):
        return "transform"
    if isinstance(declaration, LoomDecl):
        return "loom dobby"
    if isinstance(declaration, MetadataDecl):
        return "metadata"
    if isinstance(declaration, DesignDecl):
        return "design"
    if isinstance(declaration, PhysicalDecl):
        return "physical"
    if isinstance(declaration, ColourwayDecl):
        return f"colourway {declaration.identifier}"
    if isinstance(declaration, MotifDecl):
        return f"motif {declaration.identifier}"
    if isinstance(declaration, PanelDecl):
        return f"panel {declaration.identifier}"
    if isinstance(declaration, ConstructionDecl):
        return "construction"
    raise AssertionError(f"unhandled declaration {type(declaration).__name__}")


def _check_declarations(program: Program) -> list[Diagnostic]:
    diagnostics: list[Diagnostic] = []
    seen: dict[str, Declaration] = {}
    for declaration in program.declarations:
        name = _declaration_name(declaration)
        if name in seen:
            diagnostics.append(
                _error(
                    ErrorCode.DSL_SEMANTIC_DUPLICATE_DECLARATION,
                    Stage.SEMANTIC,
                    f"Duplicate {name} declaration.",
                    declaration.span,
                    actual=name,
                )
            )
        else:
            seen[name] = declaration

        if isinstance(declaration, YarnDecl):
            diagnostics.extend(_check_yarn(declaration))
        elif isinstance(declaration, StructureDecl):
            diagnostics.extend(_check_structure(declaration))
        elif isinstance(declaration, ConstraintsDecl):
            diagnostics.extend(_check_constraints(declaration))
        elif isinstance(declaration, TransformDecl):
            diagnostics.extend(_check_transform(declaration))
        elif isinstance(declaration, LoomDecl):
            diagnostics.extend(_check_loom(declaration))
        elif isinstance(declaration, MetadataDecl):
            diagnostics.extend(_check_metadata(declaration))
        elif isinstance(declaration, DesignDecl):
            diagnostics.extend(_check_design(declaration))
        elif isinstance(declaration, PhysicalDecl):
            diagnostics.extend(_check_physical(declaration))
        elif isinstance(declaration, ColourwayDecl):
            diagnostics.extend(_check_colourway(declaration))
        elif isinstance(declaration, MotifDecl):
            diagnostics.extend(_check_motif(declaration))
        elif isinstance(declaration, PanelDecl):
            diagnostics.extend(_check_panel(declaration))
        elif isinstance(declaration, ConstructionDecl):
            diagnostics.extend(_check_construction(declaration))

    if program.yarn("warp") is None:
        diagnostics.append(
            _error(
                ErrorCode.DSL_SEMANTIC_MISSING_DECLARATION,
                Stage.SEMANTIC,
                "Missing 'yarn warp' declaration.",
                program.span,
                expected=("yarn warp",),
            )
        )
    if program.yarn("weft") is None:
        diagnostics.append(
            _error(
                ErrorCode.DSL_SEMANTIC_MISSING_DECLARATION,
                Stage.SEMANTIC,
                "Missing 'yarn weft' declaration.",
                program.span,
                expected=("yarn weft",),
            )
        )
    if program.structure() is None:
        diagnostics.append(
            _error(
                ErrorCode.DSL_SEMANTIC_MISSING_DECLARATION,
                Stage.SEMANTIC,
                "Missing 'structure' declaration.",
                program.span,
                expected=("structure",),
            )
        )
    return diagnostics


def check(program: Program) -> tuple[Diagnostic, ...]:
    """Return all semantic diagnostics for a parsed program."""
    diagnostics = [
        *_check_design_id(program),
        *_check_version(program),
        *_check_declarations(program),
        *_check_pairs(program),
    ]
    return tuple(sorted(diagnostics, key=Diagnostic.sort_key))


def _check_yarn_sequence_repeat(
    program: Program,
    repeat: Field | None,
) -> list[Diagnostic]:
    if repeat is None or not isinstance(repeat.value, DimensionValue):
        return []
    dimension = repeat.value.dimension
    diagnostics: list[Diagnostic] = []
    for system in ("warp", "weft"):
        yarn = program.yarn(system)
        if yarn is None:
            continue
        axis = dimension.warp if system == "warp" else dimension.weft
        fields = field_map(yarn.fields)
        for name in ("colour_repeat", "repeat_sequence"):
            field = fields.get(name)
            if field is None or not isinstance(field.value, ListValue):
                continue
            length = len(field.value.items)
            if length == 0:
                diagnostics.append(
                    _error(
                        ErrorCode.DSL_SEMANTIC_INVALID_REPEAT,
                        Stage.SEMANTIC,
                        f"Yarn {name} must not be empty.",
                        field.span,
                        actual=system,
                    )
                )
            elif axis % length != 0 and length % axis != 0:
                diagnostics.append(
                    _error(
                        ErrorCode.DSL_SEMANTIC_INVALID_REPEAT,
                        Stage.SEMANTIC,
                        f"Yarn {name} length must compose with the {system} repeat.",
                        field.span,
                        actual=str(length),
                    )
                )
    return diagnostics


def _check_pairs(program: Program) -> list[Diagnostic]:
    """Cross-declaration checks that need more than one declaration."""
    diagnostics: list[Diagnostic] = []
    structure = program.structure()
    repeat = _field(structure, "repeat") if structure is not None else None
    if repeat is not None and isinstance(repeat.value, DimensionValue):
        if repeat.value.dimension.warp <= 0 or repeat.value.dimension.weft <= 0:
            return diagnostics
        dimensions = _field(structure, "dimensions")
        if (
            dimensions is not None
            and isinstance(dimensions.value, DimensionValue)
            and (
                dimensions.value.dimension.warp % repeat.value.dimension.warp != 0
                or dimensions.value.dimension.weft % repeat.value.dimension.weft != 0
            )
        ):
            diagnostics.append(
                _error(
                    ErrorCode.DSL_SEMANTIC_INVALID_REPEAT,
                    Stage.SEMANTIC,
                    "Generated dimensions must be whole multiples of the declared repeat.",
                    dimensions.span,
                    actual=(
                        f"{dimensions.value.dimension.warp}x"
                        f"{dimensions.value.dimension.weft}"
                    ),
                )
            )

    yarn_colour_repeat = _check_yarn_sequence_repeat(program, repeat)
    diagnostics.extend(yarn_colour_repeat)
    constraints = program.constraints()
    if constraints is not None:
        max_shafts = _field(constraints, "max_shafts")
        max_treadles = _field(constraints, "max_treadles")
        loom = program.loom()
        profile_shafts = _field(loom, "shafts") if loom is not None else None
        profile_treadles = _field(loom, "treadles") if loom is not None else None
        if (
            max_shafts is not None
            and isinstance(max_shafts.value, IntegerValue)
            and profile_shafts is not None
            and isinstance(profile_shafts.value, IntegerValue)
            and max_shafts.value.number > profile_shafts.value.number
        ):
            diagnostics.append(
                _error(
                    ErrorCode.DSL_CONFLICT_CONSTRAINTS,
                    Stage.CONFLICT,
                    "Constraint max_shafts exceeds the explicit loom shaft cap.",
                    max_shafts.span,
                    actual=str(max_shafts.value.number),
                )
            )
        if (
            max_treadles is not None
            and isinstance(max_treadles.value, IntegerValue)
            and profile_treadles is not None
            and isinstance(profile_treadles.value, IntegerValue)
            and max_treadles.value.number > profile_treadles.value.number
        ):
            diagnostics.append(
                _error(
                    ErrorCode.DSL_CONFLICT_CONSTRAINTS,
                    Stage.CONFLICT,
                    "Constraint max_treadles exceeds the explicit loom treadle cap.",
                    max_treadles.span,
                    actual=str(max_treadles.value.number),
                )
            )
    motif_ids = {declaration.identifier for declaration in program.motifs()}
    colourway_ids = {
        declaration.identifier for declaration in program.colourways()
    }
    for panel in program.panels():
        panel_fields = field_map(panel.fields)
        motif = panel_fields.get("motif")
        if (
            motif is not None
            and isinstance(motif.value, IdentifierValue)
            and motif.value.name not in motif_ids
        ):
            diagnostics.append(
                _error(
                    ErrorCode.DSL_SEMANTIC_INVALID_VALUE,
                    Stage.SEMANTIC,
                    f"Panel {panel.identifier!r} references unknown motif "
                    f"{motif.value.name!r}.",
                    motif.span,
                    expected=tuple(sorted(motif_ids)),
                    actual=motif.value.name,
                )
            )
        colourway = panel_fields.get("colourway")
        if (
            colourway is not None
            and isinstance(colourway.value, IdentifierValue)
            and colourway.value.name not in colourway_ids
        ):
            diagnostics.append(
                _error(
                    ErrorCode.DSL_SEMANTIC_INVALID_VALUE,
                    Stage.SEMANTIC,
                    f"Panel {panel.identifier!r} references unknown colourway "
                    f"{colourway.value.name!r}.",
                    colourway.span,
                    expected=tuple(sorted(colourway_ids)),
                    actual=colourway.value.name,
                )
            )
    return diagnostics


def _field(declaration: object, name: str) -> Field | None:
    if declaration is None:
        return None
    fields = getattr(declaration, "fields", ())
    for candidate in fields:
        if isinstance(candidate, Field) and candidate.name == name:
            return candidate
    return None
