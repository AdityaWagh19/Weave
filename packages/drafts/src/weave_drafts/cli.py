"""Development CLI: pattern/design + profile -> draft + verification report (P4)."""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from weave_compiler import compile_file
from weave_domain.canonical import canonical_json
from weave_domain.diagnostics import ValidationStatus
from weave_patterns import PatternArtifact, PatternError, generate_pattern
from weave_validation import validate_pattern

from weave_drafts.errors import DraftCapabilityError, DraftError
from weave_drafts.generation import generate_draft
from weave_drafts.options import (
    REALIZATION_CHOICES,
    DraftOptions,
    ReedMetadata,
)


def _positive_int(value: str) -> int:
    try:
        parsed = int(value)
    except ValueError as error:
        raise argparse.ArgumentTypeError("must be a positive integer") from error
    if parsed < 1:
        raise argparse.ArgumentTypeError("must be a positive integer")
    return parsed


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="weave-draft",
        description="Generate and verify a WEAVE draft from a pattern and loom profile",
    )
    parser.add_argument("source", type=Path, nargs="?", help=".weave design source")
    parser.add_argument(
        "--pattern-json",
        type=Path,
        help="pattern artifact JSON instead of a .weave source",
    )
    parser.add_argument(
        "--profile",
        default="auto",
        help="seeded profile ID (r1-default, dobby-4, dobby-8, dobby-16) or 'auto'",
    )
    parser.add_argument(
        "--profile-file",
        type=Path,
        help="custom LoomProfile JSON document",
    )
    parser.add_argument(
        "--realization",
        choices=REALIZATION_CHOICES,
        default="auto",
        help="draft realization mode (default: auto)",
    )
    parser.add_argument(
        "--reed-width-mm",
        type=_positive_int,
        help="optional sim reed width in millimetres",
    )
    parser.add_argument("--out", type=Path, help="write canonical result JSON to this path")
    return parser


def _print_json(document: object) -> None:
    print(json.dumps(document, indent=2, sort_keys=True))


def _error_document(status: str, code: str, message: str) -> dict[str, object]:
    return {"status": status, "code": code, "message": message}


def _load_profile(args: argparse.Namespace) -> tuple[object, int | None]:
    if args.profile_file is not None:
        if args.profile != "auto":
            print(
                "error: --profile and --profile-file are mutually exclusive",
                file=sys.stderr,
            )
            return None, 2
        path: Path = args.profile_file
        if not path.is_file():
            print(f"error: no such file: {path}", file=sys.stderr)
            return None, 2
        try:
            document = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError, UnicodeDecodeError) as error:
            _print_json(_error_document("profile_error", "DRAFT_INVALID_PROFILE", str(error)))
            return None, 1
        if not isinstance(document, Mapping):
            _print_json(
                _error_document(
                    "profile_error",
                    "DRAFT_INVALID_PROFILE",
                    "profile document must be a JSON object",
                )
            )
            return None, 1
        return dict(document), None
    return args.profile, None


def _load_pattern(args: argparse.Namespace) -> tuple[PatternArtifact | None, int | None]:
    if args.pattern_json is not None and args.source is not None:
        print(
            "error: supply either a .weave source or --pattern-json, not both",
            file=sys.stderr,
        )
        return None, 2
    if args.pattern_json is None and args.source is None:
        print("error: a .weave source or --pattern-json is required", file=sys.stderr)
        return None, 2
    if args.pattern_json is not None:
        path: Path = args.pattern_json
        if not path.is_file():
            print(f"error: no such file: {path}", file=sys.stderr)
            return None, 2
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
            if not isinstance(raw, Mapping):
                raise ValueError("pattern artifact document must be a JSON object")
            pattern = PatternArtifact.from_document(raw)
        except (OSError, json.JSONDecodeError, UnicodeDecodeError, ValueError, TypeError) as error:
            _print_json(
                _error_document("pattern_error", "PATTERN_INVALID_ARTIFACT", str(error))
            )
            return None, 1
        validation = validate_pattern(pattern)
        if validation.status != ValidationStatus.VALID:
            _print_json(validation.to_document())
            return None, 1
        return pattern, None

    source: Path = args.source
    if not source.is_file():
        print(f"error: no such file: {source}", file=sys.stderr)
        return None, 2
    compiled = compile_file(source)
    if not compiled.ok or compiled.ir is None:
        _print_json(compiled.report.to_dict())
        return None, 1
    try:
        pattern = generate_pattern(compiled.ir)
    except PatternError as error:
        document = error.to_diagnostic().to_dict()
        document["status"] = "pattern_error"
        _print_json(document)
        return None, 1
    validation = validate_pattern(pattern)
    if validation.status != ValidationStatus.VALID:
        _print_json(validation.to_document())
        return None, 1
    return pattern, None


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    profile, error_code = _load_profile(args)
    if error_code is not None:
        return error_code
    pattern, error_code = _load_pattern(args)
    if error_code is not None:
        return error_code
    assert pattern is not None
    options = DraftOptions(
        realization=args.realization,
        reed=(
            ReedMetadata(reed_width_mm=args.reed_width_mm)
            if args.reed_width_mm is not None
            else None
        ),
    )
    try:
        result = generate_draft(pattern, profile, options=options)  # type: ignore[arg-type]
    except DraftCapabilityError as error:
        _print_json(error.to_document())
        return 1
    except DraftError as error:
        document: dict[str, Any] = {
            "status": "draft_error",
            "code": error.code.value,
            "message": error.message,
            "expected": list(error.expected),
            "actual": error.actual,
        }
        report = getattr(error, "report", None)
        if report is not None:
            document["verification"] = report.to_document()
        _print_json(document)
        return 1
    output = result.to_document()
    if args.out is not None:
        out: Path = args.out
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(canonical_json(output) + "\n", encoding="utf-8")
    _print_json(output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
