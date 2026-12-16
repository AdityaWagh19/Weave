"""WEAVE canonical compiler and IR."""

from __future__ import annotations

from weave_compiler.builder import build_ir, stable_source_hash
from weave_compiler.compiler import CompileResult, compile_file, compile_source
from weave_compiler.ir import (
    COMPILER_VERSION,
    DOMAIN_CONVENTION,
    ENCODING,
    IR_VERSION,
    ConstraintIR,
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
    is_supported_grammar_version,
    is_supported_ir_version,
)

__all__ = [
    "COMPILER_VERSION",
    "DOMAIN_CONVENTION",
    "ENCODING",
    "IR_VERSION",
    "CompileResult",
    "ConstraintIR",
    "IRError",
    "InterlacementSpec",
    "LoomTarget",
    "Provenance",
    "RepeatIR",
    "SourceInfo",
    "StructureIR",
    "TransformationIR",
    "WeaveIR",
    "YarnSystemIR",
    "build_ir",
    "compile_file",
    "compile_source",
    "is_supported_grammar_version",
    "is_supported_ir_version",
    "stable_source_hash",
]
