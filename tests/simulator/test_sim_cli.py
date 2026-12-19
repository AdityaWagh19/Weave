from __future__ import annotations

import json
from pathlib import Path

import pytest
from _sim_helpers import make_pattern, twill_draft
from weave_simulator import SimulatorOptions, simulate_draft
from weave_simulator.cli import main

GOLDEN = Path(__file__).resolve().parents[1] / "golden"


def test_cli_simulates_weave_source_and_writes_result(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    source = GOLDEN / "dsl" / "twill-22.weave"
    out = tmp_path / "nested" / "simulation.json"
    assert main([str(source), "--out", str(out), "--snapshot-interval", "10"]) == 0
    document = json.loads(capsys.readouterr().out)
    assert document["artifact_type"] == "simulation_result"
    assert document["status"] == "completed"
    assert document["state"]["phase"] == "completed"
    assert document["state"]["current_pick"] == document["state"]["total_picks"]
    assert document["matches"] is True
    assert document["final_matrix"] == document["expected_matrix"]
    assert document["verification"]["status"] == "valid"
    assert document["verification"]["scope"] == "simulation"
    assert document["verification"]["artifact_hash"] == document["simulation_hash"]
    assert out.is_file()
    content = out.read_text(encoding="utf-8")
    assert content.endswith("\n")
    assert json.loads(content) == document


def test_cli_accepts_pattern_json_and_draft_json(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    pattern = make_pattern()
    pattern_path = tmp_path / "pattern.json"
    pattern_path.write_text(json.dumps(pattern.to_document()), encoding="utf-8")
    assert main(["--pattern-json", str(pattern_path)]) == 0
    pattern_document = json.loads(capsys.readouterr().out)
    assert pattern_document["status"] == "completed"
    assert pattern_document["verification"]["status"] == "valid"

    draft = twill_draft()
    draft_path = tmp_path / "draft.json"
    draft_path.write_text(json.dumps(draft.to_document()), encoding="utf-8")
    assert main(["--draft-json", str(draft_path), "--max-picks", "2"]) == 0
    draft_document = json.loads(capsys.readouterr().out)
    core = simulate_draft(draft, SimulatorOptions(max_picks=2))
    assert draft_document["status"] == "completed"
    assert draft_document["final_matrix"] == list(core.final_matrix)
    assert draft_document["simulation_hash"] == core.simulation_hash
    assert draft_document["verification"]["report_hash"] == core.verification.report_hash()


def test_cli_fault_injection_returns_failed_result(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    draft = twill_draft()
    draft_path = tmp_path / "draft.json"
    draft_path.write_text(json.dumps(draft.to_document()), encoding="utf-8")
    assert main(["--draft-json", str(draft_path), "--fault-injection", "row_mismatch"]) == 1
    document = json.loads(capsys.readouterr().out)
    assert document["status"] == "failed"
    assert document["state"]["phase"] == "faulted"
    assert document["state"]["execution_status"] == "error"
    assert document["verification"]["status"] == "invalid"
    assert document["state"]["committed_row_count"] == 0
    assert document["matches"] is False


def test_cli_input_errors_and_usage_exit_codes(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main([]) == 2
    assert "exactly one" in capsys.readouterr().err
    assert main(["does-not-exist.weave"]) == 2
    assert "no such file" in capsys.readouterr().err
    assert main(["--draft-json", "does-not-exist.json"]) == 2
    assert "no such file" in capsys.readouterr().err

    source = GOLDEN / "dsl" / "invalid-version.weave"
    assert main([str(source)]) == 1
    report = json.loads(capsys.readouterr().out)
    assert report["status"] == "invalid"

    draft = twill_draft()
    draft_path = tmp_path / "draft.json"
    draft_path.write_text(json.dumps(draft.to_document()), encoding="utf-8")
    assert (
        main([str(GOLDEN / "dsl" / "plain-2x2.weave"), "--draft-json", str(draft_path)])
        == 2
    )
    assert "exactly one" in capsys.readouterr().err

    bad_draft = tmp_path / "bad-draft.json"
    bad_draft.write_text('{"bad": 1}', encoding="utf-8")
    assert main(["--draft-json", str(bad_draft)]) == 1
    error = json.loads(capsys.readouterr().out)
    assert error["status"] == "draft_error"
    assert error["code"] == "DRAFT_INVALID_ARTIFACT"

    bad_pattern = tmp_path / "bad-pattern.json"
    bad_pattern.write_text('{"bad": 1}', encoding="utf-8")
    assert main(["--pattern-json", str(bad_pattern)]) == 1
    error = json.loads(capsys.readouterr().out)
    assert error["status"] == "pattern_error"

    invalid_fault = tmp_path / "draft.json"
    assert (
        main(
            [
                "--draft-json",
                str(invalid_fault),
                "--fault-injection",
                "not-a-fault",
            ]
        )
        == 1
    )
    capsys.readouterr()
