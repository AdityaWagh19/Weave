from __future__ import annotations

import json

from weave_compiler import compile_source
from weave_design import (
    LIMITATION_DRAFT_CAPABILITY,
    LIMITATION_DRAFT_FAILED,
    LIMITATION_PANEL_CLIPPED,
    LIMITATION_SIMULATION_FAILED,
    LIMITATION_VALIDATION_FAILED,
    RealizationResult,
    realize_design,
)
from weave_drafts import SEEDED_PROFILE_IDS
from weave_language import DesignSpec, emit_dsl, normalize_design_spec


def _creative_candidate(**overrides: object) -> dict[str, object]:
    candidate: dict[str, object] = {
        "status": "ok",
        "structure": "twill",
        "variant": "2/2",
        "repeat": {"warp": 4, "weft": 4},
        "dimensions": {"warp": 4, "weft": 4},
        "yarn_systems": {
            "warp": {"system": "warp", "colours": ["navy"]},
            "weft": {"system": "weft", "colours": ["cream"]},
        },
        "motifs": [
            {
                "id": "dots",
                "kind": "grid",
                "width": 2,
                "height": 2,
                "rows": ["X.", ".X"],
                "palette": {"X": "gold"},
                "effect": "invert",
            }
        ],
        "panels": [
            {
                "id": "p",
                "region": {"x": 0, "y": 0, "width": 2, "height": 2},
                "motif": "dots",
                "tile": True,
                "label": "Patch",
            }
        ],
    }
    candidate.update(overrides)
    return candidate


def _compile(candidate: dict[str, object]) -> tuple[DesignSpec, object]:
    spec = normalize_design_spec(candidate)
    compiled = compile_source(emit_dsl(spec))
    assert compiled.ok, [item.to_dict() for item in compiled.report.diagnostics]
    assert compiled.ir is not None
    return spec, compiled.ir


def test_realize_clean_creative_design_full_pipeline_ok() -> None:
    spec, ir = _compile(_creative_candidate())
    result = realize_design(ir, spec=spec)  # type: ignore[arg-type]

    assert isinstance(result, RealizationResult)
    assert result.status == "ok"
    assert result.ok is True
    assert result.pipeline_complete is True
    assert result.limitations == ()
    assert result.lowering.status == "ok"
    assert result.lowering.pattern_changed is True
    assert result.validation is not None and result.validation.ok is True
    assert result.validation.status.value == "valid"
    assert result.draft_result is not None
    assert result.draft_result.ok is True
    assert result.draft_result.draft.loom_profile.profile_id in SEEDED_PROFILE_IDS
    assert result.simulation is not None
    assert result.simulation.ok is True
    assert result.simulation.matches is True
    assert result.simulation.verification.status.value == "valid"
    assert result.simulation.final_matrix == result.lowering.pattern.matrix.to_rows()

    document = result.to_document()
    assert document["artifact_type"] == "creative_realization"
    assert document["status"] == "ok"
    assert document["ok"] is True
    assert document["pipeline_complete"] is True
    assert document["limitations"] == []
    assert document["validation"]["ok"] is True
    assert document["draft"]["verification_status"] == "valid"
    assert document["simulation"]["matches"] is True
    assert document["simulation"]["ok"] is True
    json.loads(json.dumps(document))

    # Deterministic repeat and reuse of an explicit lowering result.
    repeated = realize_design(ir, spec=spec)  # type: ignore[arg-type]
    assert repeated.to_document() == document
    assert repeated.simulation.simulation_id == result.simulation.simulation_id
    explicit = realize_design(ir, spec=spec, lowering=result.lowering)  # type: ignore[arg-type]
    assert explicit.lowering is result.lowering
    assert explicit.to_document() == document


def test_realize_draft_capability_failure_reported() -> None:
    wild = {
        "id": "wild",
        "kind": "grid",
        "width": 8,
        "height": 8,
        "rows": [
            "X.......",
            ".X......",
            "..X.....",
            "...X....",
            "....X...",
            ".....X..",
            "......X.",
            ".......X",
        ],
        "effect": "invert",
    }
    spec, ir = _compile(
        _creative_candidate(
            structure="plain",
            variant="plain",
            repeat={"warp": 2, "weft": 2},
            dimensions={"warp": 8, "weft": 8},
            motifs=[wild],
            panels=[],
        )
    )
    result = realize_design(ir, spec=spec, profile="dobby-4")  # type: ignore[arg-type]

    assert result.status == "failed"
    assert result.ok is False
    assert result.pipeline_complete is False
    assert result.validation is not None and result.validation.ok is True
    assert result.draft_result is None
    assert result.simulation is None
    assert len(result.limitations) == 1
    limitation = result.limitations[0]
    assert limitation.code == LIMITATION_DRAFT_CAPABILITY == "DRAFT_CAPABILITY"
    assert limitation.scope == "draft"
    assert limitation.severity == "error"
    assert limitation.alternative
    assert "shaft" in limitation.alternative.lower()
    assert dict(limitation.details).get("resource") == "shafts"
    document = result.to_document()
    assert document["status"] == "failed"
    assert document["ok"] is False
    assert document["pipeline_complete"] is False
    assert document["draft"] is None
    assert document["simulation"] is None
    assert document["limitations"][0]["code"] == "DRAFT_CAPABILITY"

    # A profile with enough capacity realizes the same design cleanly.
    capable = realize_design(ir, spec=spec, profile="dobby-8")  # type: ignore[arg-type]
    assert capable.status == "ok"
    assert capable.pipeline_complete is True
    assert capable.draft_result is not None
    assert capable.draft_result.draft.loom_profile.profile_id == "dobby-8"


def test_realize_validation_failure_reported() -> None:
    spec, ir = _compile(
        _creative_candidate(
            constraints={"max_float_warp": 1, "max_float_weft": 1}
        )
    )
    result = realize_design(ir, spec=spec)  # type: ignore[arg-type]

    assert result.status == "failed"
    assert result.ok is False
    assert result.pipeline_complete is False
    assert result.validation is not None
    assert result.validation.ok is False
    assert result.validation.findings
    assert result.draft_result is None
    assert result.simulation is None
    assert result.lowering.limitations == ()
    assert len(result.limitations) == 1
    limitation = result.limitations[0]
    assert (
        limitation.code
        == LIMITATION_VALIDATION_FAILED
        == "PATTERN_VALIDATION_FAILED"
    )
    assert limitation.scope == "validation"
    assert limitation.severity == "error"
    assert limitation.alternative
    assert dict(limitation.details)["report_id"] == result.validation.report_id
    document = result.to_document()
    assert document["status"] == "failed"
    assert document["validation"]["ok"] is False
    assert document["draft"] is None
    assert document["simulation"] is None
    assert document["limitations"][0]["code"] == "PATTERN_VALIDATION_FAILED"


def test_realize_limited_pipeline_reports_limited_status() -> None:
    spec, ir = _compile(
        _creative_candidate(
            panels=[
                {
                    "id": "clip",
                    "region": {"x": 2, "y": 2, "width": 4, "height": 4},
                    "motif": "dots",
                    "tile": True,
                }
            ]
        )
    )
    result = realize_design(ir, spec=spec)  # type: ignore[arg-type]

    assert result.status == "limited"
    assert result.ok is False
    assert result.pipeline_complete is True
    assert result.validation is not None and result.validation.ok is True
    assert result.draft_result is not None and result.draft_result.ok is True
    assert result.simulation is not None and result.simulation.ok is True
    assert len(result.limitations) == 1
    assert result.limitations[0].code == LIMITATION_PANEL_CLIPPED
    assert result.limitations[0].severity == "warning"
    document = result.to_document()
    assert document["status"] == "limited"
    assert document["ok"] is False
    assert document["pipeline_complete"] is True
    assert document["limitations"][0]["code"] == "PANEL_CLIPPED_TO_DIMENSIONS"


def test_realize_draft_and_simulation_error_limitations() -> None:
    spec, ir = _compile(_creative_candidate())

    draft_failed = realize_design(ir, spec=spec, profile="no-such-profile")  # type: ignore[arg-type]
    assert draft_failed.status == "failed"
    assert draft_failed.pipeline_complete is False
    assert draft_failed.validation is not None and draft_failed.validation.ok is True
    assert draft_failed.draft_result is None
    assert draft_failed.simulation is None
    assert len(draft_failed.limitations) == 1
    draft_limitation = draft_failed.limitations[0]
    assert draft_limitation.code == LIMITATION_DRAFT_FAILED == "DRAFT_FAILED"
    assert draft_limitation.scope == "draft"
    assert draft_limitation.severity == "error"
    assert dict(draft_limitation.details)["code"] == "DRAFT_UNKNOWN_PROFILE"

    simulation_failed = realize_design(
        ir,
        spec=spec,  # type: ignore[arg-type]
        simulation_options="not-options",  # type: ignore[arg-type]
    )
    assert simulation_failed.status == "failed"
    assert simulation_failed.pipeline_complete is False
    assert simulation_failed.validation is not None and simulation_failed.validation.ok
    assert simulation_failed.draft_result is not None
    assert simulation_failed.simulation is None
    assert len(simulation_failed.limitations) == 1
    simulation_limitation = simulation_failed.limitations[0]
    assert (
        simulation_limitation.code
        == LIMITATION_SIMULATION_FAILED
        == "SIMULATION_FAILED"
    )
    assert simulation_limitation.scope == "simulation"
    assert simulation_limitation.severity == "error"
    assert dict(simulation_limitation.details)["code"] == "SIM_INVALID_CONFIG"
