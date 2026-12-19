"""Development CLI: design/pattern/draft -> deterministic simulation result (P5)."""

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
from weave_drafts import DraftArtifact, DraftError, generate_draft
from weave_patterns import PatternError, generate_pattern
from weave_validation import validate_pattern

from weave_simulator.errors import SimulationError
from weave_simulator.options import FaultInjection, SimulatorOptions
from weave_simulator.session import simulate_draft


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
        prog="weave-simulate",
        description="Run the deterministic WEAVE dobby simulator for a design/draft",
    )
    parser.add_argument("source", type=Path, nargs="?", help=".weave design source")
    parser.add_argument(
        "--pattern-json", type=Path, help="pattern artifact JSON (generates a draft first)"
    )
    parser.add_argument("--draft-json", type=Path, help="verified draft artifact JSON")
    parser.add_argument("--max-picks", type=_positive_int, default=100)
    parser.add_argument("--snapshot-interval", type=_positive_int, default=50)
    parser.add_argument(
        "--fault-injection",
        help="test-only fault kind (invalid_phase, missing_shaft, missing_treadle, "
        "corrupt_ref, row_mismatch)",
    )
    parser.add_argument("--out", type=Path, help="write canonical result JSON")
    return parser


def _print_json(document: object) -> None:
    print(json.dumps(document, indent=2, sort_keys=True))


def _error(status: str, code: str, message: str) -> dict[str, object]:
    return {"status": status, "code": code, "message": message}


def _load_draft(args: argparse.Namespace) -> tuple[DraftArtifact | None, int | None]:
    modes = sum(
        1
        for value in (args.source, args.pattern_json, args.draft_json)
        if value is not None
    )
    if modes != 1:
        print(
            "error: supply exactly one of a .weave source, --pattern-json or "
            "--draft-json",
            file=sys.stderr,
        )
        return None, 2
    if args.draft_json is not None:
        path: Path = args.draft_json
        if not path.is_file():
            print(f"error: no such file: {path}", file=sys.stderr)
            return None, 2
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
            if not isinstance(raw, Mapping):
                raise ValueError("draft artifact document must be a JSON object")
            return DraftArtifact.from_document(raw), None
        except (OSError, json.JSONDecodeError, UnicodeDecodeError, ValueError, TypeError) as error:
            _print_json(_error("draft_error", "DRAFT_INVALID_ARTIFACT", str(error)))
            return None, 1
    if args.pattern_json is not None:
        path = args.pattern_json
        if not path.is_file():
            print(f"error: no such file: {path}", file=sys.stderr)
            return None, 2
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
            if not isinstance(raw, Mapping):
                raise ValueError("pattern artifact document must be a JSON object")
            from weave_patterns import PatternArtifact

            pattern = PatternArtifact.from_document(raw)
        except (OSError, json.JSONDecodeError, UnicodeDecodeError, ValueError, TypeError) as error:
            _print_json(_error("pattern_error", "PATTERN_INVALID_ARTIFACT", str(error)))
            return None, 1
        pattern_report = validate_pattern(pattern)
        if pattern_report.status != ValidationStatus.VALID:
            _print_json(pattern_report.to_document())
            return None, 1
        try:
            draft = generate_draft(pattern).draft
        except DraftError as error:
            _print_json(_error("draft_error", error.code.value, error.message))
            return None, 1
        return draft, None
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
    pattern_report = validate_pattern(pattern)
    if pattern_report.status != ValidationStatus.VALID:
        _print_json(pattern_report.to_document())
        return None, 1
    try:
        result = generate_draft(pattern)
    except DraftError as error:
        _print_json(_error("draft_error", error.code.value, error.message))
        return None, 1
    return result.draft, None


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    draft, error_code = _load_draft(args)
    if error_code is not None:
        return error_code
    assert draft is not None
    try:
        fault = (
            FaultInjection(kind=args.fault_injection)
            if args.fault_injection is not None
            else None
        )
        options = SimulatorOptions(
            max_picks=args.max_picks,
            snapshot_interval=args.snapshot_interval,
            fault_injection=fault,
        )
        result = simulate_draft(draft, options)
    except SimulationError as error:
        _print_json(error.to_document())
        return 1
    document: dict[str, Any] = result.to_document()
    if args.out is not None:
        out: Path = args.out
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(canonical_json(document) + "\n", encoding="utf-8")
    _print_json(document)
    return 0 if result.ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
