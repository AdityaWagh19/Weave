"""Lark-based parser for WEAVE grammar v1.0.

The parser builds the typed AST and converts lexer/parser failures into stable
diagnostics. Semantic checks (unknown fields, registry names, typed values) live in
``weave_dsl.semantics``.
"""

from __future__ import annotations

import json
import re
from decimal import Decimal, InvalidOperation
from functools import lru_cache
from importlib import resources
from typing import Any, cast

from lark import Lark, Token, Tree
from lark.exceptions import UnexpectedCharacters, UnexpectedInput, UnexpectedToken
from weave_domain.diagnostics import (
    Diagnostic,
    ErrorCode,
    Position,
    Severity,
    Span,
    Stage,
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
    YarnDecl,
)

_TOKEN_TYPES = {
    "STRING",
    "DIMENSION",
    "QUANTITY",
    "DECIMAL",
    "INTEGER",
    "BOOLEAN",
    "HEX",
    "IDENT",
}

_DIMENSION_RE = re.compile(r"^(?P<warp>[0-9]+)x(?P<weft>[0-9]+)$")
_QUANTITY_RE = re.compile(
    r"^(?P<amount>[0-9]+)\s*"
    r"(?P<unit>ends_per_cm|picks_per_cm|crossings|tex|denier|cm)$"
)

# Boundary limits (DR-SEC-001, T1.5). They bound untrusted DSL input without
# constraining any realistic R1 program (< 10 KB performance target).
MAX_SOURCE_CHARS = 65_536
MAX_VALUE_DEPTH = 8
MAX_LIST_ITEMS = 256
MAX_MAP_ENTRIES = 64


def _limit_error(
    message: str,
    span: Span | None,
    *,
    expected: str,
    actual: str,
) -> DslParseError:
    return DslParseError(
        Diagnostic(
            code=ErrorCode.DSL_LIMIT_EXCEEDED,
            severity=Severity.ERROR,
            message=message,
            stage=Stage.SYNTAX,
            span=span,
            expected=(expected,),
            actual=actual,
        )
    )


class DslParseError(ValueError):
    """A lexical or syntax failure carrying a stable diagnostic."""

    def __init__(self, diagnostic: Diagnostic) -> None:
        super().__init__(diagnostic.message)
        self.diagnostic = diagnostic


def _position(token_or_tree: Token | Tree[Any]) -> Position:
    if isinstance(token_or_tree, Token):
        return Position(
            line=token_or_tree.line or 1,
            column=token_or_tree.column or 1,
            offset=token_or_tree.start_pos or 0,
        )
    meta = token_or_tree.meta
    return Position(line=meta.line or 1, column=meta.column or 1, offset=meta.start_pos or 0)


def _end_position(token_or_tree: Token | Tree[Any]) -> Position:
    if isinstance(token_or_tree, Token):
        return Position(
            line=token_or_tree.end_line or token_or_tree.line or 1,
            column=token_or_tree.end_column or token_or_tree.column or 1,
            offset=token_or_tree.end_pos or token_or_tree.start_pos or 0,
        )
    meta = token_or_tree.meta
    return Position(
        line=meta.end_line or meta.line or 1,
        column=meta.end_column or meta.column or 1,
        offset=meta.end_pos or meta.start_pos or 0,
    )


def _span(token_or_tree: Token | Tree[Any]) -> Span:
    return Span(start=_position(token_or_tree), end=_end_position(token_or_tree))


@lru_cache(maxsize=1)
def _parser() -> Lark:
    grammar = resources.files("weave_dsl").joinpath("grammar.lark").read_text(encoding="utf-8")
    return Lark(
        grammar,
        parser="lalr",
        lexer="contextual",
        propagate_positions=True,
        maybe_placeholders=False,
        start="start",
    )


def _unexpected(error: UnexpectedInput) -> DslParseError:
    if isinstance(error, UnexpectedCharacters):
        line = error.line
        column = error.column
        offset = error.pos_in_stream or 0
        span = Span(
            start=Position(line=line, column=column, offset=offset),
            end=Position(line=line, column=column + 1, offset=offset + 1),
        )
        allowed = tuple(sorted(error.allowed)) if error.allowed else ()
        return DslParseError(
            Diagnostic(
                code=ErrorCode.DSL_LEXICAL_INVALID_CHARACTER,
                severity=Severity.ERROR,
                message="Invalid character or malformed token.",
                stage=Stage.LEXICAL,
                span=span,
                expected=allowed,
            )
        )
    if isinstance(error, UnexpectedToken):
        token = error.token
        span = _span(token)
        expected = tuple(sorted(str(item) for item in error.expected))
        return DslParseError(
            Diagnostic(
                code=ErrorCode.DSL_SYNTAX_UNEXPECTED_TOKEN,
                severity=Severity.ERROR,
                message=f"Unexpected token {str(token)!r}.",
                stage=Stage.SYNTAX,
                span=span,
                expected=expected,
                actual=str(token),
            )
        )
    return DslParseError(
        Diagnostic(
            code=ErrorCode.DSL_SYNTAX_UNEXPECTED_TOKEN,
            severity=Severity.ERROR,
            message=f"Invalid WEAVE source: {error}",
            stage=Stage.SYNTAX,
        )
    )


def _token(node: object, expected: str) -> Token:
    if not isinstance(node, Token) or node.type != expected:
        raise DslParseError(
            Diagnostic(
                code=ErrorCode.DSL_SYNTAX_UNEXPECTED_TOKEN,
                severity=Severity.ERROR,
                message=f"Expected {expected}.",
                stage=Stage.SYNTAX,
            )
        )
    return node


def _decode_string(token: Token) -> str:
    try:
        decoded = json.loads(str(token))
    except json.JSONDecodeError as error:
        raise DslParseError(
            Diagnostic(
                code=ErrorCode.DSL_SYNTAX_UNEXPECTED_TOKEN,
                severity=Severity.ERROR,
                message=f"Invalid string escape: {error.msg}.",
                stage=Stage.SYNTAX,
                span=_span(token),
            )
        ) from error
    if not isinstance(decoded, str):
        raise DslParseError(
            Diagnostic(
                code=ErrorCode.DSL_SYNTAX_UNEXPECTED_TOKEN,
                severity=Severity.ERROR,
                message="String token did not decode to text.",
                stage=Stage.SYNTAX,
                span=_span(token),
            )
        )
    return decoded


def _value(node: Token | Tree[Any], depth: int = 0) -> Value:
    if isinstance(node, Tree):
        if node.data == "value":
            return _value(node.children[0], depth)
        if node.data == "list":
            if depth > MAX_VALUE_DEPTH:
                raise _limit_error(
                    "Value nesting exceeds the supported depth.",
                    _span(node),
                    expected=str(MAX_VALUE_DEPTH),
                    actual=str(depth),
                )
            children = node.children
            if len(children) > MAX_LIST_ITEMS:
                raise _limit_error(
                    "List exceeds the supported item count.",
                    _span(node),
                    expected=str(MAX_LIST_ITEMS),
                    actual=str(len(children)),
                )
            return ListValue(
                items=tuple(_value(child, depth + 1) for child in children),
                span=_span(node),
            )
        if node.data == "map":
            if depth > MAX_VALUE_DEPTH:
                raise _limit_error(
                    "Value nesting exceeds the supported depth.",
                    _span(node),
                    expected=str(MAX_VALUE_DEPTH),
                    actual=str(depth),
                )
            children = node.children
            if len(children) > MAX_MAP_ENTRIES:
                raise _limit_error(
                    "Map exceeds the supported entry count.",
                    _span(node),
                    expected=str(MAX_MAP_ENTRIES),
                    actual=str(len(children)),
                )
            entries: list[tuple[str, Value]] = []
            for entry in children:
                if not isinstance(entry, Tree) or entry.data != "map_entry":
                    raise DslParseError(
                        Diagnostic(
                            code=ErrorCode.DSL_SYNTAX_UNEXPECTED_TOKEN,
                            severity=Severity.ERROR,
                            message="Malformed map entry.",
                            stage=Stage.SYNTAX,
                            span=_span(node),
                        )
                    )
                key = _token(entry.children[0], "IDENT")
                entries.append((str(key), _value(entry.children[1], depth + 1)))
            return MapValue(entries=tuple(entries), span=_span(node))
        raise DslParseError(
            Diagnostic(
                code=ErrorCode.DSL_SYNTAX_UNEXPECTED_TOKEN,
                severity=Severity.ERROR,
                message=f"Malformed value node {getattr(node, 'data', '?')}.",
                stage=Stage.SYNTAX,
                span=_span(node),
            )
        )

    token_type = node.type
    text = str(node)
    span = _span(node)
    if token_type == "STRING":
        return StringValue(text=_decode_string(node), span=span)
    if token_type == "INTEGER":
        return IntegerValue(number=int(text), span=span)
    if token_type == "DECIMAL":
        try:
            return DecimalValue(number=Decimal(text), span=span)
        except InvalidOperation as error:
            raise DslParseError(
                Diagnostic(
                    code=ErrorCode.DSL_LEXICAL_MALFORMED_NUMBER,
                    severity=Severity.ERROR,
                    message=f"Invalid decimal {text!r}.",
                    stage=Stage.LEXICAL,
                    span=span,
                )
            ) from error
    if token_type == "BOOLEAN":
        return BooleanValue(flag=text == "true", span=span)
    if token_type == "DIMENSION":
        match = _DIMENSION_RE.fullmatch(text)
        if match is None:
            raise DslParseError(
                Diagnostic(
                    code=ErrorCode.DSL_LEXICAL_MALFORMED_DIMENSION,
                    severity=Severity.ERROR,
                    message=f"Invalid dimension {text!r}; expected WxH.",
                    stage=Stage.LEXICAL,
                    span=span,
                )
            )
        return DimensionValue(
            dimension=Dimension(warp=int(match.group("warp")), weft=int(match.group("weft"))),
            span=span,
        )
    if token_type == "QUANTITY":
        match = _QUANTITY_RE.fullmatch(text)
        if match is None:
            raise DslParseError(
                Diagnostic(
                    code=ErrorCode.DSL_LEXICAL_MALFORMED_NUMBER,
                    severity=Severity.ERROR,
                    message=f"Invalid quantity {text!r}.",
                    stage=Stage.LEXICAL,
                    span=span,
                )
            )
        return QuantityValue(
            quantity=Quantity(amount=int(match.group("amount")), unit=match.group("unit")),
            span=span,
        )
    if token_type == "HEX":
        return ColourValue(literal=text, span=span)
    if token_type == "IDENT":
        return IdentifierValue(name=text, span=span)
    raise DslParseError(
        Diagnostic(
            code=ErrorCode.DSL_SYNTAX_UNEXPECTED_TOKEN,
            severity=Severity.ERROR,
            message=f"Unsupported token {token_type}.",
            stage=Stage.SYNTAX,
            span=span,
        )
    )


def _field(tree: Tree[Any]) -> Field:
    name = _token(tree.children[0], "IDENT")
    return Field(name=str(name), value=_value(tree.children[1]), span=_span(tree))


def _fields(tree: Tree[Any], start: int = 0) -> tuple[Field, ...]:
    return tuple(_field(child) for child in tree.children[start:])


def _declaration(tree: Tree[Any]) -> Declaration:
    child = tree.children[0]
    if not isinstance(child, Tree):
        raise DslParseError(
            Diagnostic(
                code=ErrorCode.DSL_SYNTAX_UNEXPECTED_TOKEN,
                severity=Severity.ERROR,
                message="Malformed declaration.",
                stage=Stage.SYNTAX,
                span=_span(tree),
            )
        )
    if child.data == "yarn_decl":
        system = _token(child.children[0], "YARN_SYSTEM")
        return YarnDecl(system=str(system), fields=_fields(child, 1), span=_span(child))
    if child.data == "structure_decl":
        family = _token(child.children[0], "IDENT")
        return StructureDecl(family=str(family), fields=_fields(child, 1), span=_span(child))
    if child.data == "constraints_decl":
        return ConstraintsDecl(fields=_fields(child), span=_span(child))
    if child.data == "transform_decl":
        operations: list[TransformOp] = []
        for operation in child.children:
            if not isinstance(operation, Tree) or operation.data != "transform_op":
                continue
            name = _token(operation.children[0], "IDENT")
            value = _value(operation.children[1]) if len(operation.children) > 1 else None
            operations.append(TransformOp(name=str(name), value=value, span=_span(operation)))
        return TransformDecl(operations=tuple(operations), span=_span(child))
    if child.data == "loom_decl":
        return LoomDecl(family="dobby", fields=_fields(child), span=_span(child))
    if child.data == "metadata_decl":
        return MetadataDecl(fields=_fields(child), span=_span(child))
    if child.data == "design_decl":
        return DesignDecl(fields=_fields(child), span=_span(child))
    if child.data == "physical_decl":
        return PhysicalDecl(fields=_fields(child), span=_span(child))
    if child.data == "colourway_decl":
        identifier = _token(child.children[0], "IDENT")
        return ColourwayDecl(
            identifier=str(identifier), fields=_fields(child, 1), span=_span(child)
        )
    if child.data == "motif_decl":
        identifier = _token(child.children[0], "IDENT")
        return MotifDecl(
            identifier=str(identifier), fields=_fields(child, 1), span=_span(child)
        )
    if child.data == "panel_decl":
        identifier = _token(child.children[0], "IDENT")
        return PanelDecl(
            identifier=str(identifier), fields=_fields(child, 1), span=_span(child)
        )
    if child.data == "construction_decl":
        return ConstructionDecl(fields=_fields(child), span=_span(child))
    raise DslParseError(
        Diagnostic(
            code=ErrorCode.DSL_SYNTAX_UNEXPECTED_TOKEN,
            severity=Severity.ERROR,
            message=f"Unknown declaration {getattr(child, 'data', '?')}.",
            stage=Stage.SYNTAX,
            span=_span(child),
        )
    )


def parse(source: str) -> Program:
    """Parse source into a typed AST or raise :class:`DslParseError`.

    This function checks syntax only. Call :func:`weave_dsl.semantics.check` for
    version, unknown-field and typed-value diagnostics.
    """
    if len(source) > MAX_SOURCE_CHARS:
        raise _limit_error(
            "DSL source exceeds the supported length.",
            None,
            expected=f"at most {MAX_SOURCE_CHARS} characters",
            actual=str(len(source)),
        )
    try:
        tree = _parser().parse(source)
    except UnexpectedInput as error:
        raise _unexpected(error) from error

    if not isinstance(tree, Tree) or tree.data != "start":
        raise DslParseError(
            Diagnostic(
                code=ErrorCode.DSL_SYNTAX_UNEXPECTED_TOKEN,
                severity=Severity.ERROR,
                message="Malformed program.",
                stage=Stage.SYNTAX,
            )
        )
    program = tree.children[0]
    if not isinstance(program, Tree) or program.data != "program":
        raise DslParseError(
            Diagnostic(
                code=ErrorCode.DSL_SYNTAX_UNEXPECTED_TOKEN,
                severity=Severity.ERROR,
                message="Malformed program header.",
                stage=Stage.SYNTAX,
            )
        )
    design_id = _decode_string(_token(program.children[0], "STRING"))
    version = _decode_string(_token(program.children[1], "STRING"))
    declarations = tuple(
        _declaration(cast("Tree[Any]", child)) for child in program.children[2:]
    )
    return Program(
        design_id=design_id,
        grammar_version=version,
        declarations=declarations,
        span=_span(program),
    )
