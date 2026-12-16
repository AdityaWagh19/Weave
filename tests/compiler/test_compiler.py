from __future__ import annotations

import json
import time
from dataclasses import FrozenInstanceError, replace
from pathlib import Path
from types import MappingProxyType

import pytest
from weave_compiler import (
    IRError,
    RepeatIR,
    compile_file,
    compile_source,
    is_supported_grammar_version,
    is_supported_ir_version,
)
from weave_compiler.ir import freeze_value
from weave_domain.diagnostics import ErrorCode, Severity, ValidationStatus
from weave_dsl import MAX_LIST_ITEMS, MAX_MAP_ENTRIES, MAX_SOURCE_CHARS

GOLDEN = Path(__file__).resolve().parents[1] / "golden"
INVALID_CASES = {
    "invalid-unknown-field.weave": ErrorCode.DSL_SEMANTIC_UNKNOWN_FIELD,
    "invalid-version.weave": ErrorCode.DSL_VERSION_UNSUPPORTED,
    "invalid-twill-repeat.weave": ErrorCode.DSL_SEMANTIC_INVALID_REPEAT,
    "invalid-satin-move.weave": ErrorCode.DSL_SEMANTIC_INVALID_VALUE,
    "invalid-diamond-missing-base.weave": ErrorCode.DSL_SEMANTIC_MISSING_FIELD,
}


def _golden_ir_records() -> list[dict[str, object]]:
    return json.loads((GOLDEN / "ir.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize("record", _golden_ir_records(), ids=lambda item: item["id"])
def test_golden_programs_compile_to_expected_ir_hash(record: dict[str, object]) -> None:
    source = GOLDEN / str(record["source"])
    result = compile_file(source)
    assert result.ok
    assert result.ir is not None
    ir = result.ir
    assert ir.content_hash() == record["ir_hash"]
    assert ir.source.source_hash == record["source_hash"]
    assert ir.ir_version == record["ir_version"]
    assert ir.source.grammar_version == record["grammar_version"]
    assert ir.interlacement_spec.rows == record["rows"]
    assert ir.interlacement_spec.columns == record["columns"]
    assert ir.structure.family == record["family"]
    assert ir.structure.variant == record["variant"]
    document = ir.to_document()
    assert "matrix" not in document
    assert "interlacement" not in document
    assert set(document["interlacement_spec"]) == {"rows", "columns", "encoding"}


@pytest.mark.parametrize("record", _golden_ir_records(), ids=lambda item: item["id"])
def test_golden_programs_compile_to_expected_canonical_bytes(
    record: dict[str, object],
) -> None:
    result = compile_file(GOLDEN / str(record["source"]))
    assert result.ok and result.ir is not None
    expected = (GOLDEN / "ir" / f"{record['id']}.ir.json").read_text(encoding="utf-8")
    assert result.ir.canonical_json() + "\n" == expected


@pytest.mark.parametrize("filename,code", INVALID_CASES.items())
def test_invalid_golden_programs_produce_structured_diagnostics(
    filename: str,
    code: ErrorCode,
) -> None:
    result = compile_file(GOLDEN / "dsl" / filename)
    assert not result.ok
    assert result.ir is None
    assert result.report.status == ValidationStatus.INVALID
    matching = [
        diagnostic for diagnostic in result.report.diagnostics if diagnostic.code == code
    ]
    assert matching, result.report.to_dict()
    diagnostic = matching[0]
    assert diagnostic.severity == Severity.ERROR
    assert diagnostic.span is not None
    assert diagnostic.span.start.line >= 1
    assert diagnostic.span.start.column >= 1


def test_compile_never_returns_an_ir_for_invalid_source() -> None:
    result = compile_source('weave "broken" version "1.0" {')
    assert not result.ok
    assert result.ir is None
    assert result.report.status == ValidationStatus.INVALID


def test_newline_normalization_keeps_ir_hash_stable() -> None:
    source = (GOLDEN / "dsl" / "twill-22.weave").read_text(encoding="utf-8")
    lf = compile_source(source)
    crlf = compile_source(source.replace("\n", "\r\n"))
    cr = compile_source(source.replace("\n", "\r"))
    assert lf.ok and crlf.ok and cr.ok
    assert lf.ir is not None and crlf.ir is not None and cr.ir is not None
    assert lf.ir.canonical_json() == crlf.ir.canonical_json() == cr.ir.canonical_json()
    assert lf.ir.content_hash() == crlf.ir.content_hash() == cr.ir.content_hash()


def test_repeated_compile_is_deterministic() -> None:
    source = (GOLDEN / "dsl" / "satin-5.weave").read_text(encoding="utf-8")
    first = compile_source(source)
    second = compile_source(source)
    assert first.ok and second.ok
    assert first.ir is not None and second.ir is not None
    assert first.ir.canonical_json() == second.ir.canonical_json()
    assert first.ir.content_hash() == second.ir.content_hash()


def test_design_identifier_with_path_is_rejected() -> None:
    source = '''weave "../escape" version "1.0" {
  yarn warp { material: cotton }
  yarn weft { material: cotton }
  structure plain { repeat: 2x2 }
}'''
    result = compile_source(source)
    assert not result.ok
    assert result.ir is None
    assert any(
        diagnostic.code == ErrorCode.DSL_SEMANTIC_INVALID_VALUE
        for diagnostic in result.report.diagnostics
    )


def test_code_like_strings_are_inert_data() -> None:
    payload = "$(Remove-Item -Recurse .); `id`; {{7*7}}; __import__('os').system('echo hi')"
    source = f'''weave "inert" version "1.0" {{
  yarn warp {{ material: cotton }}
  yarn weft {{ material: cotton }}
  structure plain {{ repeat: 2x2 }}
  metadata {{ notes: "{payload}" }}
}}'''
    result = compile_source(source)
    assert result.ok and result.ir is not None
    plain = compile_source(
        '''weave "inert" version "1.0" {
  yarn warp { material: cotton }
  yarn weft { material: cotton }
  structure plain { repeat: 2x2 }
}'''
    )
    assert plain.ok and plain.ir is not None
    with_metadata = result.ir.to_document()
    without_metadata = plain.ir.to_document()
    with_metadata.pop("source")
    without_metadata.pop("source")
    assert with_metadata == without_metadata
    assert result.ir.source.source_hash != plain.ir.source.source_hash
    from weave_dsl import validate_source

    dsl = validate_source(source)
    assert dsl.program is not None
    metadata = dsl.program.metadata()
    assert metadata is not None
    notes = metadata.fields[0].value
    from weave_dsl import StringValue

    assert isinstance(notes, StringValue)
    assert notes.text == payload


def test_ir_is_deeply_immutable() -> None:
    result = compile_source((GOLDEN / "dsl" / "twill-22.weave").read_text(encoding="utf-8"))
    assert result.ok and result.ir is not None
    ir = result.ir
    with pytest.raises(FrozenInstanceError):
        ir.design_id = "changed"  # type: ignore[misc]
    assert isinstance(ir.yarn_systems, MappingProxyType)
    assert isinstance(ir.structure.parameters, MappingProxyType)
    assert isinstance(ir.loom_target.fields, MappingProxyType)
    assert isinstance(ir.constraints, tuple)
    assert isinstance(ir.structure.transformations, tuple)
    density = ir.yarn_systems["warp"].density
    assert density is not None
    with pytest.raises(TypeError):
        density["amount"] = 1  # type: ignore[index]
    with pytest.raises(TypeError):
        ir.structure.parameters["step"] = 2  # type: ignore[index]
    document = ir.to_document()
    before = ir.content_hash()
    document["design_id"] = "mutated"
    assert ir.design_id == "twill-22"
    assert ir.content_hash() == before


def test_ir_rejects_invalid_invariants() -> None:
    result = compile_source((GOLDEN / "dsl" / "twill-22.weave").read_text(encoding="utf-8"))
    assert result.ok and result.ir is not None
    ir = result.ir

    with pytest.raises(IRError):
        replace(ir, ir_version="2.0")
    with pytest.raises(IRError):
        replace(ir, design_id="../escape")
    with pytest.raises(IRError):
        replace(ir, structure=replace(ir.structure, repeat=RepeatIR(0, 4)))
    with pytest.raises(IRError):
        replace(ir, structure=replace(ir.structure, repeat=RepeatIR(3, 3)))
    with pytest.raises(IRError):
        replace(ir, structure=replace(ir.structure, family="jacquard"))
    with pytest.raises(IRError):
        replace(ir, structure=replace(ir.structure, variant="3/3"))
    with pytest.raises(IRError):
        replace(
            ir,
            interlacement_spec=replace(ir.interlacement_spec, encoding="warp_over=1,weft_over=1"),
        )
    with pytest.raises(IRError):
        replace(
            ir,
            loom_target=replace(ir.loom_target, profile="r1-default", auto=True),
        )
    with pytest.raises(IRError):
        replace(ir, loom_target=replace(ir.loom_target, profile=None, auto=False))
    with pytest.raises(IRError):
        replace(ir, constraints=tuple(reversed(ir.constraints)))
    with pytest.raises(IRError):
        freeze_value(0.5)


def test_hex_colours_are_normalized_to_lowercase() -> None:
    source = '''weave "hex" version "1.0" {
  yarn warp { colours: [#AABBCC] }
  yarn weft { colours: [#DDEEFF] }
  structure plain { repeat: 2x2 }
}'''
    result = compile_source(source)
    assert result.ok and result.ir is not None
    assert result.ir.yarn_systems["warp"].colours == ("#aabbcc",)
    assert result.ir.yarn_systems["weft"].colours == ("#ddeeff",)


def test_version_helpers() -> None:
    assert is_supported_ir_version("1.0")
    assert is_supported_ir_version("1.9")
    assert not is_supported_ir_version("2.0")
    assert not is_supported_ir_version("1")
    assert is_supported_grammar_version("1.0")
    assert is_supported_grammar_version("1.7")
    assert not is_supported_grammar_version("2.0")


def test_input_size_limits_are_enforced() -> None:
    oversized = compile_source(" " * (MAX_SOURCE_CHARS + 1))
    assert not oversized.ok
    assert any(
        diagnostic.code == ErrorCode.DSL_LIMIT_EXCEEDED
        for diagnostic in oversized.report.diagnostics
    )

    long_list = ", ".join('"x"' for _ in range(MAX_LIST_ITEMS + 1))
    list_source = f'''weave "limit" version "1.0" {{
  yarn warp {{ material: cotton }}
  yarn weft {{ material: cotton }}
  structure plain {{ repeat: 2x2 }}
  metadata {{ tags: [{long_list}] }}
}}'''
    list_result = compile_source(list_source)
    assert not list_result.ok
    assert any(
        diagnostic.code == ErrorCode.DSL_LIMIT_EXCEEDED
        for diagnostic in list_result.report.diagnostics
    )

    map_entries = ", ".join(f"k{index}: 1" for index in range(MAX_MAP_ENTRIES + 1))
    map_source = f'''weave "limit" version "1.0" {{
  yarn warp {{ material: cotton }}
  yarn weft {{ material: cotton }}
  structure plain {{ repeat: 2x2 }}
  metadata {{ notes: {{{map_entries}}} }}
}}'''
    map_result = compile_source(map_source)
    assert not map_result.ok
    assert any(
        diagnostic.code == ErrorCode.DSL_LIMIT_EXCEEDED
        for diagnostic in map_result.report.diagnostics
    )

    nested = "[" * 10 + "1" + "]" * 10
    nested_source = f'''weave "limit" version "1.0" {{
  yarn warp {{ material: cotton }}
  yarn weft {{ material: cotton }}
  structure plain {{ repeat: 2x2 }}
  metadata {{ notes: {nested} }}
}}'''
    nested_result = compile_source(nested_source)
    assert not nested_result.ok
    assert any(
        diagnostic.code == ErrorCode.DSL_LIMIT_EXCEEDED
        for diagnostic in nested_result.report.diagnostics
    )


def test_ten_kilobyte_program_compiles_within_performance_budget() -> None:
    notes = "a" * 9_000
    source = f'''weave "large-notes" version "1.0" {{
  yarn warp {{ material: cotton }}
  yarn weft {{ material: cotton }}
  structure plain {{ repeat: 2x2 }}
  metadata {{ notes: "{notes}" }}
}}'''
    assert len(source.encode("utf-8")) < 10_000
    compile_source(source)  # warm the cached parser
    start = time.perf_counter()
    result = compile_source(source)
    elapsed = time.perf_counter() - start
    assert result.ok
    assert elapsed <= 0.5
