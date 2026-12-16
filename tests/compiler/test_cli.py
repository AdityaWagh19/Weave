from __future__ import annotations

import json
from pathlib import Path

from weave_compiler import IRError, compile_file
from weave_compiler.cli import main
from weave_domain.diagnostics import ErrorCode

GOLDEN = Path(__file__).resolve().parents[1] / "golden"


def test_cli_validate_print_ir_and_compile(tmp_path: Path, capsys: object) -> None:
    source = GOLDEN / "dsl" / "twill-22.weave"

    assert main(["validate", str(source)]) == 0
    report = json.loads(capsys.readouterr().out)  # type: ignore[attr-defined]
    assert report["status"] == "valid"
    assert report["diagnostics"] == []

    assert main(["print-ir", str(source)]) == 0
    document = json.loads(capsys.readouterr().out)  # type: ignore[attr-defined]
    assert document["design_id"] == "twill-22"
    assert document["interlacement_spec"]["encoding"] == "warp_over=1"

    out_dir = tmp_path / "compiled"
    assert main(["compile", str(source), "--out", str(out_dir)]) == 0
    captured = capsys.readouterr().out  # type: ignore[attr-defined]
    target = out_dir / "twill-22.ir.json"
    assert target.is_file()
    content = target.read_text(encoding="utf-8")
    assert content.endswith("\n")
    assert json.loads(content)["design_id"] == "twill-22"
    assert "ir_hash " in captured


def test_cli_invalid_program_reports_structured_diagnostics(capsys: object) -> None:
    source = GOLDEN / "dsl" / "invalid-version.weave"
    assert main(["validate", str(source)]) == 1
    report = json.loads(capsys.readouterr().out)  # type: ignore[attr-defined]
    assert report["status"] == "invalid"
    codes = {diagnostic["code"] for diagnostic in report["diagnostics"]}
    assert ErrorCode.DSL_VERSION_UNSUPPORTED.value in codes

    assert main(["compile", str(source), "--out", "unused"]) == 1
    report = json.loads(capsys.readouterr().out)  # type: ignore[attr-defined]
    assert report["status"] == "invalid"


def test_cli_missing_file_returns_usage_error(capsys: object) -> None:
    assert main(["validate", "does-not-exist.weave"]) == 2
    captured = capsys.readouterr()  # type: ignore[attr-defined]
    assert "no such file" in captured.err


def test_compile_file_read_error_is_structured() -> None:
    result = compile_file(Path("does-not-exist.weave"))
    assert not result.ok
    assert result.ir is None
    assert any(
        diagnostic.code == ErrorCode.DSL_IO_ERROR
        for diagnostic in result.report.diagnostics
    )


def test_compile_file_invalid_utf8_is_structured(tmp_path: Path) -> None:
    path = tmp_path / "bad.weave"
    path.write_bytes(b"\xff\xfe\x00weave")
    result = compile_file(path)
    assert not result.ok
    assert result.ir is None
    assert any(
        diagnostic.code == ErrorCode.DSL_IO_ERROR
        for diagnostic in result.report.diagnostics
    )


def test_ir_error_is_exported() -> None:
    assert issubclass(IRError, ValueError)
