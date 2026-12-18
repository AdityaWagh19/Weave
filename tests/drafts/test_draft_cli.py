from __future__ import annotations

import json
from pathlib import Path

import pytest
from _helpers import make_profile, twill_pattern
from weave_drafts import DraftOptions, generate_draft
from weave_drafts.cli import main

GOLDEN = Path(__file__).resolve().parents[1] / "golden"


def test_cli_generates_draft_and_verification_report(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    source = GOLDEN / "dsl" / "twill-22.weave"
    out = tmp_path / "nested" / "result.json"
    assert main([str(source), "--profile", "dobby-4", "--out", str(out)]) == 0
    document = json.loads(capsys.readouterr().out)
    assert document["artifact_type"] == "draft_result"
    assert document["draft"]["artifact_type"] == "draft"
    assert document["draft"]["loom_profile"]["profile_id"] == "dobby-4"
    assert document["draft"]["profile_selection"] == "explicit"
    assert document["draft"]["realization"] == "direct_lift_plan+treadle_tie_up"
    assert document["draft"]["threading"] == [1, 2, 3, 4, 1, 2, 3, 4]
    assert document["draft"]["draft_id"].startswith("drf_")
    assert document["verification"]["status"] == "valid"
    assert document["verification"]["scope"] == "draft"
    assert document["verification"]["artifact_hash"] == document["draft"]["draft_hash"]
    assert out.is_file()
    content = out.read_text(encoding="utf-8")
    assert content.endswith("\n")
    assert json.loads(content) == document


def test_cli_accepts_pattern_json_direct_only_and_reed(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    pattern = twill_pattern()
    pattern_path = tmp_path / "pattern.json"
    pattern_path.write_text(json.dumps(pattern.to_document()), encoding="utf-8")
    assert (
        main(
            [
                "--pattern-json",
                str(pattern_path),
                "--profile",
                "r1-default",
                "--realization",
                "direct_lift_plan",
                "--reed-width-mm",
                "120",
            ]
        )
        == 0
    )
    document = json.loads(capsys.readouterr().out)
    draft = document["draft"]
    assert draft["loom_profile"]["profile_id"] == "r1-default"
    assert draft["realization"] == "direct_lift_plan"
    assert draft["tie_up"] is None
    assert draft["treadling"] is None
    assert draft["reed"]["reed_width_mm"] == 120
    assert document["verification"]["status"] == "valid"


def test_cli_profile_file_and_capability_failure(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    pattern = twill_pattern()
    pattern_path = tmp_path / "pattern.json"
    pattern_path.write_text(json.dumps(pattern.to_document()), encoding="utf-8")

    custom = make_profile(
        "two-shaft",
        min_shafts=2,
        max_shafts=2,
        min_treadles=0,
        max_treadles=2,
    )
    profile_path = tmp_path / "two-shaft.json"
    profile_path.write_text(json.dumps(custom.to_document()), encoding="utf-8")
    assert (
        main(
            [
                "--pattern-json",
                str(pattern_path),
                "--profile-file",
                str(profile_path),
            ]
        )
        == 1
    )
    document = json.loads(capsys.readouterr().out)
    assert document["status"] == "capability_error"
    assert document["code"] == "DRAFT_CAPABILITY_SHAFTS"
    assert document["required"] == 4
    assert document["available"] == 2
    assert document["profile_id"] == "two-shaft"
    assert "draft" not in document

    assert (
        main(
            [
                "--pattern-json",
                str(pattern_path),
                "--profile-file",
                str(profile_path),
                "--profile",
                "dobby-4",
            ]
        )
        == 2
    )
    assert "mutually exclusive" in capsys.readouterr().err


def test_cli_profile_file_success_and_malformed_errors(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    pattern = twill_pattern()
    pattern_path = tmp_path / "pattern.json"
    pattern_path.write_text(json.dumps(pattern.to_document()), encoding="utf-8")
    profile = make_profile(
        "custom-8",
        min_shafts=2,
        max_shafts=8,
        min_treadles=0,
        max_treadles=8,
        reed_width_mm=200,
    )
    profile_path = tmp_path / "profile.json"
    profile_path.write_text(json.dumps(profile.to_document()), encoding="utf-8")
    assert (
        main(
            [
                "--pattern-json",
                str(pattern_path),
                "--profile-file",
                str(profile_path),
                "--reed-width-mm",
                "150",
            ]
        )
        == 0
    )
    document = json.loads(capsys.readouterr().out)
    assert document["draft"]["loom_profile"]["profile_id"] == "custom-8"
    assert document["verification"]["status"] == "valid"

    bad_json = tmp_path / "bad.json"
    bad_json.write_text("{not json", encoding="utf-8")
    assert (
        main(["--pattern-json", str(pattern_path), "--profile-file", str(bad_json)])
        == 1
    )
    error = json.loads(capsys.readouterr().out)
    assert error["status"] == "profile_error"
    assert error["code"] == "DRAFT_INVALID_PROFILE"

    malformed_profile = tmp_path / "malformed.json"
    malformed_profile.write_text(json.dumps({"profile_id": "only-id"}), encoding="utf-8")
    assert (
        main(
            [
                "--pattern-json",
                str(pattern_path),
                "--profile-file",
                str(malformed_profile),
            ]
        )
        == 1
    )
    error = json.loads(capsys.readouterr().out)
    assert error["status"] == "draft_error"
    assert error["code"] == "DRAFT_INVALID_PROFILE"

    missing = tmp_path / "missing.json"
    assert (
        main(["--pattern-json", str(pattern_path), "--profile-file", str(missing)])
        == 2
    )
    assert "no such file" in capsys.readouterr().err


def test_cli_input_and_compile_errors(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert main([]) == 2
    assert "required" in capsys.readouterr().err

    assert main(["does-not-exist.weave"]) == 2
    assert "no such file" in capsys.readouterr().err

    assert main(["--pattern-json", "does-not-exist.json"]) == 2
    assert "no such file" in capsys.readouterr().err

    source = GOLDEN / "dsl" / "invalid-version.weave"
    assert main([str(source)]) == 1
    report = json.loads(capsys.readouterr().out)
    assert report["status"] == "invalid"

    bad_pattern = tmp_path / "bad-pattern.json"
    bad_pattern.write_text('{"artifact_type": "pattern"}', encoding="utf-8")
    assert main(["--pattern-json", str(bad_pattern)]) == 1
    error = json.loads(capsys.readouterr().out)
    assert error["status"] == "pattern_error"

    pattern = twill_pattern()
    pattern_path = tmp_path / "pattern.json"
    pattern_path.write_text(json.dumps(pattern.to_document()), encoding="utf-8")
    assert main([str(GOLDEN / "dsl" / "plain-2x2.weave"), "--pattern-json", str(pattern_path)]) == 2
    assert "not both" in capsys.readouterr().err


def test_cli_result_matches_core_api(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    pattern = twill_pattern()
    pattern_path = tmp_path / "pattern.json"
    pattern_path.write_text(json.dumps(pattern.to_document()), encoding="utf-8")
    assert (
        main(
            [
                "--pattern-json",
                str(pattern_path),
                "--profile",
                "dobby-4",
                "--realization",
                "treadle_tie_up",
            ]
        )
        == 0
    )
    document = json.loads(capsys.readouterr().out)
    core = generate_draft(
        pattern,
        "dobby-4",
        options=DraftOptions(realization="treadle_tie_up"),
    )
    assert document == core.to_document()
