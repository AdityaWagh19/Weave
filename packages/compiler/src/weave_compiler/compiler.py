"""Compiler orchestration: parse, check and build the canonical IR."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from weave_domain.diagnostics import (
    Diagnostic,
    DiagnosticReport,
    ErrorCode,
    Severity,
    Stage,
    ValidationStatus,
)
from weave_dsl import DslResult, Program, validate_source

from weave_compiler.builder import build_ir
from weave_compiler.ir import IRError, WeaveIR


@dataclass(frozen=True, slots=True)
class CompileResult:
    ir: WeaveIR | None
    report: DiagnosticReport

    @property
    def ok(self) -> bool:
        return self.ir is not None and self.report.ok


def compile_source(source: str) -> CompileResult:
    """Compile DSL source without raising for user errors."""
    dsl = validate_source(source)
    if not dsl.ok or dsl.program is None:
        return CompileResult(
            ir=None,
            report=DiagnosticReport(
                status=dsl.report.status,
                diagnostics=dsl.report.diagnostics,
                scope="compile",
            ),
        )
    return _build(dsl.program, source, dsl)


def compile_file(path: Path) -> CompileResult:
    try:
        source = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as error:
        diagnostic = Diagnostic(
            code=ErrorCode.DSL_IO_ERROR,
            severity=Severity.ERROR,
            message=f"cannot read UTF-8 source file: {error}",
            stage=Stage.LEXICAL,
        )
        return CompileResult(
            ir=None,
            report=DiagnosticReport(
                status=ValidationStatus.INVALID,
                diagnostics=(diagnostic,),
                scope="compile",
            ),
        )
    return compile_source(source)


def _build(program: Program, source: str, dsl: DslResult) -> CompileResult:
    try:
        ir = build_ir(program, source)
    except IRError as error:
        diagnostic = Diagnostic(
            code=ErrorCode.DSL_SEMANTIC_INVALID_VALUE,
            severity=Severity.ERROR,
            message=f"IR invariant failed: {error}",
            stage=Stage.SEMANTIC,
            span=program.span,
        )
        return CompileResult(
            ir=None,
            report=DiagnosticReport(
                status=ValidationStatus.INVALID,
                diagnostics=(*dsl.report.diagnostics, diagnostic),
                scope="compile",
            ),
        )
    return CompileResult(
        ir=ir,
        report=DiagnosticReport(
            status=ValidationStatus.VALID,
            diagnostics=dsl.report.diagnostics,
            scope="compile",
        ),
    )
