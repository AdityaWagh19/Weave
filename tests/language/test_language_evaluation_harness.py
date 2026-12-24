from __future__ import annotations

import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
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


def test_evaluation_harness_reports_creative_diagnostics_and_update_handling(
    tmp_path: Path,
) -> None:
    creative_spec = normalize_design_spec(
        {
            "status": "ok",
            "structure": "plain",
            "repeat": {"warp": 4, "weft": 4},
            "dimensions": {"warp": 8, "weft": 8},
            "application": {
                "product": "scarf",
                "use": "winter wear",
                "style": "minimal",
            },
            "physical_dimensions": {"width_cm": 25, "length_cm": 160},
            "colourways": [
                {
                    "id": "harbour",
                    "warp": ["navy", "white"],
                    "weft": ["cream"],
                }
            ],
            "motifs": [
                {
                    "id": "stripe_grid",
                    "kind": "grid",
                    "width": 4,
                    "height": 2,
                    "rows": ["X.X.", "X.X."],
                    "palette": {"X": "gold"},
                    "effect": "invert",
                }
            ],
            "panels": [
                {
                    "id": "centre",
                    "region": {"x": 2, "y": 2, "width": 4, "height": 4},
                    "motif": "stripe_grid",
                    "colourway": "harbour",
                    "tile": True,
                    "label": "Centre field",
                }
            ],
            "construction": {
                "finish": "twisted fringe",
                "join": "seamed ends",
                "layers": 1,
                "notes": "lined with cotton",
            },
        }
    )
    clarify_spec = normalize_design_spec(
        {
            "status": "ok",
            "application": {"product": "scarf"},
            "colourways": [
                {"id": "harbour", "warp": ["navy"], "weft": ["cream"]}
            ],
            "motifs": [
                {
                    "id": "band",
                    "kind": "border",
                    "width": 4,
                    "height": 4,
                    "margin": 1,
                    "effect": "invert",
                    "palette": {"on": "gold"},
                }
            ],
        }
    )
    unsupported_spec = normalize_design_spec(
        {
            "status": "ok",
            "structure": "jacquard",
            "application": {"product": "tapestry"},
            "motifs": [
                {
                    "id": "motif_a",
                    "kind": "checker",
                    "width": 4,
                    "height": 4,
                    "cell": 2,
                    "effect": "invert",
                    "palette": {"on": "gold"},
                }
            ],
        }
    )
    update_spec = normalize_design_spec(
        {
            "status": "ok",
            "structure": "plain",
            "repeat": {"warp": 4, "weft": 4},
            "application": {"product": "scarf", "style": "minimal"},
            "physical_dimensions": {"width_cm": 25, "length_cm": 170},
            "colourways": [
                {"id": "harbour", "warp": ["navy"], "weft": ["cream"]}
            ],
        }
    )
    assert creative_spec.status == DesignSpecStatus.OK
    assert clarify_spec.status == DesignSpecStatus.CLARIFY
    assert unsupported_spec.status == DesignSpecStatus.UNSUPPORTED

    def make_row(
        record_id: str,
        prompt: str,
        spec: object,
        category: str,
        **extra: object,
    ) -> dict[str, object]:
        row: dict[str, object] = {
            "record_id": record_id,
            "schema_version": "1.0",
            "dataset_version": "test-creative-v1",
            "prompt": prompt,
            "expected_design_spec": spec.to_document(),
            "model_target": model_target_from_spec(spec),
            "target_dsl": emit_dsl(spec) if spec.status == DesignSpecStatus.OK else None,
            "grammar_version": "1.0",
            "vocabulary_version": "d11-r1-1.0",
            "source": "synthetic",
            "provenance": {"synthetic": True, "human_authored": False},
            "split": "validation",
            "group_id": f"grp_{record_id}",
            "category": category,
            "intent": "test",
            "template_family": "test",
            "prompt_hash": sha256_hex({"prompt": prompt}),
        }
        row.update(extra)
        return row

    rows = [
        make_row(
            "case-panel",
            "Design a plain weave 4x4 scarf 25 cm by 160 cm in harbour navy, "
            "white and cream with stripe_grid panel centre and twisted fringe.",
            creative_spec,
            "creative_panel",
        ),
        make_row(
            "case-clarify",
            "A scarf with harbour navy and cream and a border band motif, no structure chosen.",
            clarify_spec,
            "creative_ambiguous",
        ),
        make_row(
            "case-unsupported",
            "A jacquard tapestry with a checker motif motif_a.",
            unsupported_spec,
            "creative_unsupported",
        ),
        make_row(
            "case-update",
            "Refine the previous scarf design: keep the harbour colourway, use "
            "minimal style and extend length to 170 cm.",
            update_spec,
            "creative_update",
            previous_prompt="A plain weave scarf 25 cm wide and 160 cm long.",
            update_patch={
                "application.style": "minimal",
                "physical_dimensions.length_cm": 170,
            },
        ),
    ]
    dataset_path = tmp_path / "creative-cases.jsonl"
    dataset_path.write_text(
        "".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8"
    )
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
    assert report["gates"]["a1_acceptance_status"] != "pass"
    assert report["gates"]["thresholds"]["exact_match_min"] == 0.85
    assert report["gates"]["thresholds"]["schema_validity_min"] == 0.95
    assert report["gates"]["thresholds"]["unsupported_hallucinations_max"] == 0
    assert report["deterministic_emitter"]["rate"] == 1.0
    assert report["deterministic_emitter"]["ok_specs"] == 2
    assert report["metrics"]["supported_cases"] == 2
    assert report["metrics"]["creative_cases"] == 4
    assert report["metrics"]["update_cases"] == 1
    assert report["dataset"]["creative_records"] == 4

    diagnostics = report["creative_diagnostics"]
    assert diagnostics["creative_expected_cases"] == 4
    assert diagnostics["creative_fields"]["application"]["expected_cases"] == 4
    assert diagnostics["creative_fields"]["motifs"]["expected_cases"] == 3
    assert diagnostics["creative_fields"]["panels"]["expected_cases"] == 1
    assert diagnostics["creative_fields"]["construction"]["expected_cases"] == 1
    assert diagnostics["motif_kind_accuracy"]["cases"] == 3
    assert diagnostics["panel_reference_accuracy"]["cases"] == 1
    assert diagnostics["panel_reference_accuracy"]["expected_references"] == 2
    assert diagnostics["creative_status_handling"]["clarify"]["expected"] == 1
    assert diagnostics["creative_status_handling"]["unsupported"]["expected"] == 1
    assert diagnostics["updates"]["cases"] == 1
    assert diagnostics["updates"]["previous_prompt_context"] == 1
    assert diagnostics["updates"]["patch_field_distribution"] == {
        "application.style": 1,
        "physical_dimensions.length_cm": 1,
    }
    assert diagnostics["creative_cases_by_category"] == {
        "creative_ambiguous": 1,
        "creative_panel": 1,
        "creative_unsupported": 1,
        "creative_update": 1,
    }
    assert all("prompt" not in case for case in report["cases"])
    assert all("previous_prompt" not in case for case in report["cases"])
    update_case = next(
        case for case in report["cases"] if case["record_id"] == "case-update"
    )
    assert update_case["has_previous_prompt"] is True
    assert update_case["update_patch_fields"] == [
        "application.style",
        "physical_dimensions.length_cm",
    ]


def test_evaluation_harness_resumes_from_saved_partial_state(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import evaluate as evaluate_harness

    spec = normalize_design_spec(
        {"status": "ok", "structure": "plain", "repeat": {"warp": 2, "weft": 2}}
    )
    rows = []
    for index, prompt in enumerate(
        ("A plain weave, 2x2.", "A plain weave, 2x2, second sample."), 1
    ):
        rows.append(
            {
                "record_id": f"resume-{index}",
                "schema_version": "1.0",
                "dataset_version": "test-resume-v1",
                "prompt": prompt,
                "expected_design_spec": spec.to_document(),
                "model_target": model_target_from_spec(spec),
                "target_dsl": emit_dsl(spec),
                "grammar_version": "1.0",
                "vocabulary_version": "d11-r1-1.0",
                "source": "synthetic",
                "provenance": {"synthetic": True, "human_authored": False},
                "split": "validation",
                "group_id": f"grp_resume_{index}",
                "category": "plain",
                "intent": "test",
                "template_family": "test",
                "prompt_hash": sha256_hex({"prompt": prompt}),
            }
        )
    dataset_path = tmp_path / "resume-cases.jsonl"
    dataset_path.write_text(
        "".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8"
    )
    partial_path = tmp_path / "partial-state.json"
    common = dict(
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
    original = evaluate_harness.LanguageGateway.interpret_and_compile
    calls = {"count": 0}

    class _Interrupt(BaseException):
        pass

    def flaky(self: object, prompt: str, adapter: object, context: object = None) -> object:
        calls["count"] += 1
        if calls["count"] == 2:
            raise _Interrupt()
        return original(self, prompt, adapter, context=context)

    monkeypatch.setattr(
        evaluate_harness.LanguageGateway, "interpret_and_compile", flaky
    )
    with pytest.raises(_Interrupt):
        evaluate_harness.evaluate(
            SimpleNamespace(
                **common,
                save_state=partial_path,
                resume_state=None,
                timeout_seconds=180.0,
            )
        )
    partial = json.loads(partial_path.read_text(encoding="utf-8"))
    assert partial["next_index"] == 1
    assert partial["total_rows"] == 2
    assert partial["timeout_seconds"] == 180.0
    assert len(partial["cases"]) == 1
    with pytest.raises(SystemExit, match="timeout_seconds does not match"):
        evaluate_harness.evaluate(
            SimpleNamespace(
                **common,
                save_state=partial_path,
                resume_state=partial_path,
                timeout_seconds=181.0,
            )
        )
    monkeypatch.setattr(
        evaluate_harness.LanguageGateway, "interpret_and_compile", original
    )
    report = evaluate_harness.evaluate(
        SimpleNamespace(
            **common,
            save_state=partial_path,
            resume_state=partial_path,
            timeout_seconds=180.0,
        )
    )
    assert [case["record_id"] for case in report["cases"]] == [
        "resume-1",
        "resume-2",
    ]
    assert report["metrics"]["cases"] == 2
    assert report["metrics"]["exact_match_supported"] == 1.0
    assert report["evaluation_controls"]["timeout_seconds"] == 180.0
    final_state = json.loads(partial_path.read_text(encoding="utf-8"))
    assert final_state["next_index"] == 2


def test_evaluation_harness_uses_frontend_prompts_and_records_latency(
    tmp_path: Path,
) -> None:
    spec = normalize_design_spec(
        {"status": "ok", "structure": "plain", "repeat": {"warp": 2, "weft": 2}}
    )
    prompt = "A plain weave, 2x2."
    row = {
        "record_id": "front-1",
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
        "group_id": "grp_front",
        "category": "plain",
        "intent": "test",
        "template_family": "test",
        "prompt_hash": sha256_hex({"prompt": prompt}),
    }
    dataset_path = tmp_path / "front_cases.jsonl"
    dataset_path.write_text(json.dumps(row) + "\n", encoding="utf-8")
    frontend_path = tmp_path / "frontend.json"
    frontend_path.write_text(
        json.dumps(
            {
                "schema_version": 1,
                "frontend_prompt_version": "test-frontend-1.0",
                "model": "test-groq-model",
                "records": [
                    {
                        "record_id": "front-1",
                        "normalized_prompt": (
                            "Weave brief fields: structure=plain; "
                            "repeat.warp=2; repeat.weft=2"
                        ),
                        "status_hint": "ok",
                        "guardrail_status": "ok",
                        "frontend_latency_s": 1.25,
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    report = evaluate(
        SimpleNamespace(
            adapter="baseline",
            dataset=str(dataset_path),
            output=tmp_path / "report.json",
            frontend_prompts=str(frontend_path),
            model="Qwen/Qwen2.5-0.5B-Instruct",
            adapter_path=None,
            adapter_version=None,
            device="auto",
            dtype="float16",
            load_in_4bit=False,
            max_new_tokens=192,
            limit=0,
            timeout_seconds=180.0,
        )
    )
    assert report["frontend"]["model"] == "test-groq-model"
    assert report["frontend"]["frontend_prompt_version"] == "test-frontend-1.0"
    assert report["frontend"]["guardrail_status_counts"] == {"ok": 1}
    assert report["frontend"]["used_original_prompt_cases"] == 0
    assert report["cases"][0]["frontend_guardrail_status"] == "ok"
    assert report["cases"][0]["frontend_status_hint"] == "ok"
    assert report["cases"][0]["frontend_latency_s"] == 1.25
    assert report["cases"][0]["latency_s"] >= 1.25
