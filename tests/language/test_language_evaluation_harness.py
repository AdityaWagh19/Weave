from __future__ import annotations

import json
import sys
from pathlib import Path
from types import SimpleNamespace

from weave_domain.canonical import sha256_hex
from weave_language import DesignSpecStatus, emit_dsl, normalize_design_spec, semantic_projection
from weave_language.model_contract import model_target_from_spec

REPO_ROOT = Path(__file__).resolve().parents[2]
EVALUATION_DIR = str(REPO_ROOT / "ml" / "evaluation")
if EVALUATION_DIR not in sys.path:
    sys.path.insert(0, EVALUATION_DIR)

from evaluate import evaluate  # noqa: E402


def test_evaluation_harness_marks_synthetic_results_as_diagnostic_only(tmp_path: Path) -> None:
    spec = normalize_design_spec(
        {"status": "ok", "structure": "plain", "repeat": {"warp": 2, "weft": 2}}
    )
    assert spec.status == DesignSpecStatus.OK
    prompt = "A plain weave, 2x2."
    row = {
        "record_id": "case-1",
        "schema_version": "1.0",
        "dataset_version": "test-v1",
        "prompt": prompt,
        "expected_design_spec": spec.to_document(),
        "model_target": model_target_from_spec(spec),
        "target_dsl": emit_dsl(spec),
        "grammar_version": "1.0",
        "vocabulary_version": "d11-r1-1.0",
        "source": "synthetic",
        "provenance": {"synthetic": True, "human_authored": False},
        "split": "validation",
        "group_id": "grp_test",
        "category": "plain",
        "intent": "test",
        "template_family": "test",
        "prompt_hash": sha256_hex({"prompt": prompt}),
    }
    assert semantic_projection(spec)["structure"] == "plain"
    dataset_path = tmp_path / "cases.jsonl"
    dataset_path.write_text(json.dumps(row) + "\n", encoding="utf-8")
    args = SimpleNamespace(
        adapter="baseline",
        dataset=str(dataset_path),
        output=tmp_path / "report.json",
        model="Qwen/Qwen2.5-0.5B-Instruct",
        adapter_path=None,
        adapter_version=None,
        device="auto",
        dtype="float16",
        load_in_4bit=False,
        max_new_tokens=192,
        limit=0,
    )
    report = evaluate(args)
    assert report["dataset"]["acceptance_eligible_human_heldout"] is False
    assert report["gates"]["a1_acceptance_status"] == "diagnostic_only_not_human_heldout"
    assert report["deterministic_emitter"]["rate"] == 1.0
    assert report["metrics"]["supported_cases"] == 1
    assert report["cases"][0]["exact_match"] is True
    assert "prompt" not in report["cases"][0]
