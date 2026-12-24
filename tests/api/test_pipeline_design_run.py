"""Deterministic pipeline, DesignRun contract, version gating and manual slice."""

from __future__ import annotations

import hashlib
from typing import Any

from fastapi.testclient import TestClient
from sqlalchemy import select
from weave_api.db.models import SimulationRun, WeavingDraft
from weave_api.db.session import create_database

from tests.api.conftest import (
    CLARIFY_PROMPT,
    DEMO_PROMPT,
    FAIL_PROMPT,
    MANUAL_TWILL_PROMPT,
    UNSUPPORTED_PROMPT,
    create_design,
    submit_prompt,
)

REQUIRED_RUN_KEYS = {
    "design_id",
    "version_id",
    "prompt",
    "status",
    "ok",
    "design_spec",
    "dsl_source",
    "ir",
    "ir_hash",
    "pattern",
    "validation",
    "draft",
    "simulation",
    "preview",
    "preview_svg",
    "clarifications",
    "unsupported",
    "limitations",
    "history",
    "artifacts",
    "guardrails",
    "error",
}


def _assert_finding_shape(finding: dict[str, Any]) -> None:
    assert isinstance(finding["rule_id"], str)
    assert isinstance(finding["severity"], str)
    assert isinstance(finding["message"], str)
    for key in ("coordinates", "direction", "expected", "actual", "span", "suggestion"):
        assert key in finding


def test_natural_demo_prompt_full_design_run_contract(client: TestClient) -> None:
    design_id = create_design(client, "Demo Scarf")
    response = client.post(
        f"/api/v1/designs/{design_id}/requests", json={"prompt": DEMO_PROMPT}
    )
    assert response.status_code == 200, response.text
    run = response.json()
    assert set(run) >= REQUIRED_RUN_KEYS
    assert run["design_id"] == design_id
    assert run["version_id"].startswith("ver_")
    assert run["prompt"] == DEMO_PROMPT
    assert run["status"] == "ok"
    assert run["ok"] is True
    assert run["error"] is None
    assert run["clarifications"] == []
    assert run["unsupported"] == []
    assert run["limitations"] == []
    assert run["guardrails"]["deterministic"] is True
    assert run["guardrails"]["slm_used"] is False
    assert run["history"]

    # DesignSpec + DSL + IR.
    spec = run["design_spec"]
    assert spec["structure"] == "plain"
    assert "design_id" in spec
    assert isinstance(run["dsl_source"], str) and "structure plain" in run["dsl_source"]
    assert isinstance(run["ir"], dict)
    assert run["ir"]["structure"]["family"] == "plain"
    assert run["ir_hash"] == hashlib.sha256(
        __import__("weave_domain.canonical", fromlist=["canonical_json"]).canonical_json(
            run["ir"]
        ).encode()
    ).hexdigest()

    # Pattern contract: numeric matrix, dimensions, repeat/fundamental/generator.
    pattern = run["pattern"]
    assert pattern["rows"] == 16 and pattern["columns"] == 16
    assert isinstance(pattern["matrix"], list) and len(pattern["matrix"]) == 16
    assert all(isinstance(row, list) and len(row) == 16 for row in pattern["matrix"])
    assert all(cell in (0, 1) for row in pattern["matrix"] for cell in row)
    assert pattern["pattern_id"].startswith("pat_")
    assert len(pattern["artifact_hash"]) == 64
    assert pattern["repeat"] == {"warp": 4, "weft": 4}
    assert pattern["declared_repeat"] == {"warp": 4, "weft": 4}
    assert pattern["fundamental_repeat"] == {"warp": 2, "weft": 1}
    assert pattern["generator"]["family"] == "plain"
    assert "warp" in pattern["yarn_systems"] and "weft" in pattern["yarn_systems"]
    # Creative mode added generated creative lowering markers.
    assert pattern["parameters"]["creative_lowering"]["base_pattern_id"].startswith("pat_")

    # Validation contract.
    validation = run["validation"]
    assert validation["scope"] == "pattern"
    assert validation["status"] == "valid"
    assert validation["ok"] is True
    assert validation["report_id"].startswith("val_")
    assert len(validation["report_hash"]) == 64
    assert validation["findings"] == []
    assert validation["summary"]["errors"] == 0

    # Draft contract.
    draft = run["draft"]
    assert draft["draft_id"].startswith("drf_")
    assert len(draft["draft_hash"]) == 64
    assert draft["pattern_hash"] == pattern["artifact_hash"]
    assert isinstance(draft["threading"], list) and len(draft["threading"]) == 16
    assert isinstance(draft["lift_plan"], list) and len(draft["lift_plan"]) == 16
    assert isinstance(draft["treadling"], list) and len(draft["treadling"]) == 16
    assert isinstance(draft["tie_up"], dict)
    assert draft["shaft_count"] >= 2
    assert draft["treadle_count"] >= 1
    assert draft["loom_profile"]["profile_id"]
    assert draft["verification_status"] == "valid"

    # Simulation contract.
    simulation = run["simulation"]
    assert simulation["simulation_id"].startswith("sim_")
    assert simulation["status"] == "completed"
    assert simulation["ok"] is True
    assert simulation["matches"] is True
    assert simulation["final_matrix"] == pattern["matrix"]
    assert simulation["final_matrix_hash"]
    assert simulation["simulation_hash"]
    assert simulation["state"]["phase"] == "completed"
    assert isinstance(simulation["events"], list) and len(simulation["events"]) > 0
    sequences = [event["sequence_number"] for event in simulation["events"]]
    assert sequences == sorted(sequences)
    first_event = simulation["events"][0]
    assert {"sequence_number", "event_type", "pick_index", "phase", "payload"} <= set(
        first_event
    )
    assert first_event["event_type"] == "phase_transition"

    # Preview contract.
    preview = run["preview"]
    assert preview["preview_id"].startswith("dp_")
    assert preview["width"] == 16 and preview["height"] == 16
    assert isinstance(preview["cells"], list) and len(preview["cells"]) == 16
    assert len(preview["cells"][0]) == 16
    cell = preview["cells"][0][0]
    assert {"interlacement", "colour", "warp_colour", "weft_colour"} <= set(cell)
    assert preview["application"]["product"] == "scarf"
    assert preview["physical_dimensions"] == {"width_cm": 18, "length_cm": 160}
    assert preview["construction"]["finish"] == "fringe"
    assert isinstance(preview["motifs"], list) and preview["motifs"]
    assert preview["content_hash"]
    assert isinstance(run["preview_svg"], str)
    assert run["preview_svg"].lstrip().startswith("<svg")
    assert "<image" not in run["preview_svg"]

    # Artifacts: every expected type stored immutably and downloadable.
    artifact_types = {item["artifact_type"] for item in run["artifacts"]}
    assert {
        "design_spec",
        "dsl_source",
        "ir",
        "pattern_base",
        "pattern",
        "validation_report",
        "draft",
        "simulation",
        "simulation_state",
        "simulation_events",
        "simulation_snapshot",
        "preview",
        "preview_svg",
    } <= artifact_types
    assert run["artifacts"]
    for artifact in run["artifacts"]:
        assert set(artifact) >= {"hash", "artifact_type", "media_type", "size_bytes"}
        assert len(artifact["hash"]) == 64
        downloaded = client.get(f"/api/v1/artifacts/{artifact['hash']}")
        assert downloaded.status_code == 200
        assert hashlib.sha256(downloaded.content).hexdigest() == artifact["hash"]
        assert len(downloaded.content) == artifact["size_bytes"]
        assert downloaded.headers["x-artifact-hash"] == artifact["hash"]

    # Design detail, artifact listing, metrics.
    detail = client.get(f"/api/v1/designs/{design_id}")
    assert detail.status_code == 200
    assert detail.json()["latest_run"]["version_id"] == run["version_id"]
    assert detail.json()["design"]["id"] == design_id
    assert detail.json()["design"]["name"] == "Demo Scarf"
    listing = client.get("/api/v1/designs")
    assert listing.status_code == 200
    assert any(d["design_id"] == design_id for d in listing.json()["designs"])
    artifacts_list = client.get(f"/api/v1/designs/{design_id}/artifacts")
    assert artifacts_list.status_code == 200
    listed = artifacts_list.json()
    assert listed["count"] == len(listed["artifacts"])
    assert listed["versions"][0]["version_id"] == run["version_id"]
    assert {a["hash"] for a in run["artifacts"]} <= {a["hash"] for a in listed["artifacts"]}
    metrics = client.get("/api/v1/metrics").json()
    assert metrics["counters"]["design_requests_total"] >= 1


def test_clarify_and_unsupported_have_no_downstream_artifacts(
    client: TestClient, settings: Any
) -> None:
    design_id = create_design(client)
    clarify = submit_prompt(client, design_id, CLARIFY_PROMPT)
    assert clarify["status"] == "clarify"
    assert clarify["ok"] is False
    assert clarify["design_spec"] is not None
    assert clarify["design_spec"]["status"] == "clarify"
    assert clarify["dsl_source"] is None
    assert clarify["ir"] is None and clarify["ir_hash"] is None
    assert clarify["pattern"] is None
    assert clarify["validation"] is None
    assert clarify["draft"] is None
    assert clarify["simulation"] is None
    assert clarify["preview"] is None and clarify["preview_svg"] is None
    assert clarify["clarifications"]
    assert clarify["error"] is None
    assert clarify["artifacts"]
    assert {a["artifact_type"] for a in clarify["artifacts"]} == {"design_spec"}

    unsupported = submit_prompt(client, design_id, UNSUPPORTED_PROMPT)
    assert unsupported["status"] == "unsupported"
    assert unsupported["ok"] is False
    assert unsupported["design_spec"] is not None
    assert unsupported["dsl_source"] is None
    assert unsupported["pattern"] is None and unsupported["draft"] is None
    assert unsupported["simulation"] is None and unsupported["preview"] is None
    assert unsupported["unsupported"]
    assert {a["artifact_type"] for a in unsupported["artifacts"]} == {"design_spec"}

    # Manual DSL generation refuses a clarify/unsupported DesignSpec.
    interpret = client.post("/api/v1/nlp/interpret", json={"prompt": CLARIFY_PROMPT})
    assert interpret.status_code == 200
    assert interpret.json()["status"] == "clarify"
    refused = client.post(
        "/api/v1/dsl/generate", json={"design_spec": interpret.json()["design_spec"]}
    )
    assert refused.status_code == 422
    assert refused.json()["error"]["code"] == "DESIGN_SPEC_NOT_READY"

    database = create_database(settings, create_schema=False)
    try:
        with database.read_session() as session:
            # Neither vague prompt created draft or simulation rows.
            assert session.scalars(select(WeavingDraft)).all() == []
            assert session.scalars(select(SimulationRun)).all() == []
    finally:
        database.dispose()


def test_failed_pipeline_does_not_create_executable_simulation(
    client: TestClient, settings: Any
) -> None:
    design_id = create_design(client)
    run = submit_prompt(client, design_id, FAIL_PROMPT)
    assert run["status"] == "failed"
    assert run["ok"] is False
    assert run["pattern"] is not None
    assert run["validation"] is not None
    assert run["validation"]["status"] == "invalid"
    assert run["validation"]["ok"] is False
    assert run["validation"]["findings"]
    for finding in run["validation"]["findings"]:
        _assert_finding_shape(finding)
    assert run["draft"] is None
    assert run["simulation"] is None
    assert run["preview"] is None and run["preview_svg"] is None
    assert run["error"] is not None
    error = run["error"]
    assert set(error) >= {
        "code",
        "message",
        "stage",
        "details",
        "findings",
        "correlation_id",
    }
    assert error["code"]
    assert error["stage"] == "validation"
    assert error["findings"]
    assert all(a["artifact_type"] != "simulation" for a in run["artifacts"])
    assert all(a["artifact_type"] != "draft" for a in run["artifacts"])

    database = create_database(settings, create_schema=False)
    try:
        with database.read_session() as session:
            assert session.scalars(select(SimulationRun)).all() == []
    finally:
        database.dispose()

    # Version listing reflects failed status and cannot be exported.
    versions = client.get(f"/api/v1/designs/{design_id}/versions").json()
    assert versions["versions"][0]["status"] == "failed"
    assert versions["latest_accepted_version_id"] is None
    export = client.get(f"/api/v1/designs/{design_id}/export?format=weave")
    assert export.status_code == 422


def test_manual_dsl_vertical_slice_and_validation_routes(client: TestClient) -> None:
    interpret = client.post(
        "/api/v1/nlp/interpret", json={"prompt": MANUAL_TWILL_PROMPT}
    )
    assert interpret.status_code == 200
    body = interpret.json()
    assert body["status"] == "ok" and body["ok"] is True
    assert body["design_spec"]["structure"] == "twill"
    assert body["artifact"]["artifact_type"] == "design_spec"

    dsl_response = client.post(
        "/api/v1/dsl/generate", json={"design_spec": body["design_spec"]}
    )
    assert dsl_response.status_code == 200
    dsl = dsl_response.json()["dsl_source"]
    assert "structure twill" in dsl

    # Fallback lookup by stored DesignSpec id also resolves the artifact.
    by_spec_id = client.post(
        "/api/v1/dsl/generate",
        json={"design_spec_id": body["design_spec"]["design_spec_id"]},
    )
    assert by_spec_id.status_code == 200
    assert by_spec_id.json()["dsl_source"] == dsl

    compile_response = client.post("/api/v1/compiler/compile", json={"dsl_source": dsl})
    assert compile_response.status_code == 200
    compiled = compile_response.json()
    assert compiled["ok"] is True
    assert compiled["ir"]["structure"]["variant"] == "2/2"

    pattern_response = client.post(
        "/api/v1/patterns/generate", json={"ir": compiled["ir"]}
    )
    assert pattern_response.status_code == 200
    pattern_payload = pattern_response.json()
    pattern_doc = pattern_payload["pattern"]
    assert pattern_payload["rows"] == 4 and pattern_payload["columns"] == 4
    assert all(isinstance(row, list) for row in pattern_doc["matrix"])
    assert pattern_doc["repeat"] == {"warp": 4, "weft": 4}

    validate_response = client.post(
        "/api/v1/validate", json={"scope": "pattern", "pattern": pattern_doc}
    )
    assert validate_response.status_code == 200
    validated = validate_response.json()
    assert validated["ok"] is True and validated["status"] == "valid"
    assert validated["scope"] == "pattern"
    assert validated["report"]["findings"] == []

    # Also accept validation by stored pattern hash.
    by_hash = client.post(
        "/api/v1/validate",
        json={"scope": "pattern", "pattern_hash": pattern_payload["pattern_hash"]},
    )
    assert by_hash.status_code == 200
    assert by_hash.json()["ok"] is True

    draft_response = client.post(
        "/api/v1/drafts/generate", json={"pattern": pattern_doc}
    )
    assert draft_response.status_code == 200
    draft_payload = draft_response.json()
    draft = draft_payload["draft"]
    assert draft_payload["verification_status"] == "valid"
    assert draft["draft_id"].startswith("drf_")
    assert draft["threading"] and draft["lift_plan"]

    draft_validation = client.post(
        "/api/v1/validate",
        json={"scope": "draft", "pattern": pattern_doc, "draft": draft},
    )
    assert draft_validation.status_code == 200
    assert draft_validation.json()["ok"] is True
    assert draft_validation.json()["scope"] == "draft"

    sim_create = client.post("/api/v1/simulations", json={"draft": draft})
    assert sim_create.status_code == 201
    simulation = sim_create.json()
    simulation_id = simulation["simulation_id"]
    assert simulation["status"] == "created"
    assert simulation["latest_sequence"] == 0

    run = client.post(
        f"/api/v1/simulations/{simulation_id}/commands", json={"command": "run"}
    )
    assert run.status_code == 200
    result = run.json()
    assert result["status"] == "completed"
    assert result["ok"] is True
    simulation_detail = client.get(f"/api/v1/simulations/{simulation_id}").json()
    assert simulation_detail["status"] == "completed"
    assert simulation_detail["ok"] is True
    assert simulation_detail["matches"] is True
    assert simulation_detail["final_matrix"] == pattern_doc["matrix"]
    assert simulation_detail["verification"]["status"] == "valid"

    sim_validation = client.post(
        "/api/v1/validate",
        json={"scope": "simulation", "simulation": simulation_detail},
    )
    assert sim_validation.status_code == 200, sim_validation.text
    assert sim_validation.json()["ok"] is True
    assert sim_validation.json()["scope"] == "simulation"

    state = client.get(f"/api/v1/simulations/{simulation_id}/state").json()
    assert state["status"] == "completed"
    assert state["state"]["phase"] == "completed"
    assert state["current_pick"] == 4

    events = client.get(f"/api/v1/simulations/{simulation_id}/events?after=0").json()
    sequences = [event["sequence_number"] for event in events["events"]]
    assert sequences == sorted(sequences)
    assert sequences[0] == 1
    assert events["event_count"] == len(sequences)
    assert client.get("/api/v1/simulations").json()["count"] >= 1


def test_manual_compile_error_envelope_and_no_downstream_rows(
    client: TestClient,
) -> None:
    response = client.post(
        "/api/v1/compiler/compile", json={"dsl_source": "weave bad version 1.0 {"}
    )
    assert response.status_code == 422
    error = response.json()["error"]
    assert error["code"].startswith("DSL_")
    assert error["stage"] == "compiler"
    assert error["findings"]
    assert error["correlation_id"] == response.headers["x-request-id"]
    _assert_finding_shape(error["findings"][0])

    # Pattern generation from invalid IR document is rejected cleanly.
    bad = client.post(
        "/api/v1/patterns/generate",
        json={"ir": {"ir_version": "9.9", "design_id": "x"}},
    )
    assert bad.status_code == 422
    assert bad.json()["error"]["code"] == "DSL_INVALID_IR"


def test_manual_draft_capability_shortage_422(client: TestClient) -> None:
    interpret = client.post(
        "/api/v1/nlp/interpret",
        json={"prompt": "A 5-end warp satin, move 2."},
    ).json()
    dsl = client.post(
        "/api/v1/dsl/generate", json={"design_spec": interpret["design_spec"]}
    ).json()["dsl_source"]
    compiled = client.post("/api/v1/compiler/compile", json={"dsl_source": dsl}).json()
    pattern = client.post(
        "/api/v1/patterns/generate", json={"ir": compiled["ir"]}
    ).json()["pattern"]
    response = client.post(
        "/api/v1/drafts/generate",
        json={"pattern": pattern, "profile": "dobby-4"},
    )
    assert response.status_code == 422
    error = response.json()["error"]
    assert error["code"] == "CAPABILITY_SHORTAGE"
    assert error["stage"] == "draft"
    assert error["details"]["required_shafts"] > 4
    assert error["details"]["available_shafts"] == 4
    assert error["findings"]
    _assert_finding_shape(error["findings"][0])
