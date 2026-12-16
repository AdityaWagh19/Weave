"""Small development CLI for the WEAVE compiler (P1 contract)."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from weave_compiler.compiler import CompileResult, compile_file, compile_source


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="weave", description="WEAVE compiler CLI")
    subcommands = parser.add_subparsers(dest="command", required=True)

    compile_parser = subcommands.add_parser("compile", help="compile a .weave file")
    compile_parser.add_argument("source", type=Path)
    compile_parser.add_argument("--out", type=Path, help="output file or directory")

    validate_parser = subcommands.add_parser("validate", help="validate a .weave file")
    validate_parser.add_argument("source", type=Path)

    print_parser = subcommands.add_parser("print-ir", help="print canonical IR JSON")
    print_parser.add_argument("source", type=Path)
    return parser


def _print_report(result: CompileResult) -> None:
    print(json.dumps(result.report.to_dict(), indent=2))


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    source = args.source
    if not source.is_file():
        print(f"error: no such file: {source}", file=sys.stderr)
        return 2

    if args.command == "validate":
        result = compile_file(source)
        _print_report(result)
        return 0 if result.ok else 1

    if args.command == "print-ir":
        result = compile_file(source)
        if not result.ok or result.ir is None:
            _print_report(result)
            return 1
        print(result.ir.canonical_json())
        return 0

    result = compile_file(source)
    if not result.ok or result.ir is None:
        _print_report(result)
        return 1
    out = args.out
    if out is None:
        out = source.with_suffix(".ir.json")
    elif out.is_dir() or not out.suffix:
        out = out / f"{result.ir.design_id}.ir.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(result.ir.canonical_json() + "\n", encoding="utf-8")
    print(f"wrote {out}")
    print(f"ir_hash {result.ir.content_hash()}")
    return 0


def compile_text(source: str) -> int:
    """Compile in-memory source for tests/tools; prints canonical JSON."""
    result = compile_source(source)
    _print_report(result)
    if not result.ok or result.ir is None:
        return 1
    print(result.ir.canonical_json())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
