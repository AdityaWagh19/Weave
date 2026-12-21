from __future__ import annotations

import json

import pytest
from weave_design import (
    LIMITATION_DRAFT_CAPABILITY,
    LIMITATION_PANEL_CLIPPED,
    CapabilityLimitation,
    DesignSession,
    SessionError,
    SessionEvent,
    SessionResult,
    SessionState,
)
from weave_language import (
    AdapterInfo,
    BaselineAdapter,
    DesignSpecStatus,
    FakeAdapter,
)


def _creative_info() -> AdapterInfo:
    return AdapterInfo(
        model_id="creative-fake",
        model_version="1.0",
        adapter_version="1.0",
        prompt_template_version="creative-test-1.0",
        decoding_config={"temperature": 0},
        provider="test",
    )


def _clean_candidate(**overrides: object) -> dict[str, object]:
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


def _rich_candidate() -> dict[str, object]:
    return _clean_candidate(
        application={
            "product": "sash",
            "use": "ceremonial",
            "style": "geometric",
        },
        physical_dimensions={"width_cm": 18, "length_cm": 60},
        construction={
            "finish": "fringe",
            "join": "seamed",
            "layers": 2,
            "notes": "lined",
        },
        colourways=[
            {"id": "harbour", "warp": ["navy", "white"], "weft": ["cream"]},
            {"id": "sunset", "warp": ["red", "gold"], "weft": ["#112233"]},
        ],
        notes="initial notes",
    )


def _limited_candidate() -> dict[str, object]:
    return _clean_candidate(
        panels=[
            {
                "id": "clip",
                "region": {"x": 2, "y": 2, "width": 4, "height": 4},
                "motif": "dots",
                "tile": True,
            }
        ]
    )


def _complex_candidate() -> dict[str, object]:
    return _clean_candidate(
        structure="plain",
        variant="plain",
        repeat={"warp": 2, "weft": 2},
        dimensions={"warp": 8, "weft": 8},
        motifs=[
            {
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
        ],
        panels=[],
    )


def test_creative_submit_completes_with_artifacts_and_history() -> None:
    adapter = FakeAdapter(
        {"design a sash": _clean_candidate()}, info=_creative_info()
    )
    session = DesignSession()
    result = session.submit("design a sash", adapter)

    assert isinstance(result, SessionResult)
    assert result.state == SessionState.COMPLETED
    assert result.status == "ok"
    assert result.ok is True
    assert result.error is None
    assert result.error_code is None
    assert result.error_codes == ()
    assert result.design_spec is not None
    assert result.design_spec.status == DesignSpecStatus.OK
    assert result.dsl_source is not None and "panel p" in result.dsl_source
    assert result.ir is not None and result.ir.creative is not None
    assert result.gateway_result is not None and result.gateway_result.ok is True
    assert result.lowering is not None and result.lowering.status == "ok"
    assert result.realization is not None
    assert result.realization.status == "ok"
    assert result.realization.pipeline_complete is True
    assert result.preview is not None
    assert (result.preview.width, result.preview.height) == (4, 4)
    assert result.clarifications == ()
    assert result.unsupported == ()
    assert result.limitations == ()

    expected_history = [
        (1, SessionState.INTERPRETED, "interpret"),
        (2, SessionState.VALIDATED, "validate"),
        (3, SessionState.REALIZED, "realize"),
        (4, SessionState.REALIZED, "preview"),
        (5, SessionState.COMPLETED, "complete"),
    ]
    assert [
        (event.sequence, event.state, event.action) for event in result.history
    ] == expected_history
    assert all(isinstance(event, SessionEvent) for event in result.history)
    spec_id = result.design_spec.design_spec_id
    spec_hash = result.design_spec.content_hash()
    for event in result.history:
        assert event.design_spec_id == spec_id
        assert event.design_spec_hash == spec_hash
        assert event.message
    assert result.history[0].data["structure"] == "twill"
    assert result.history[1].data["validation_ok"] is True
    assert result.history[2].data["realization_status"] == "ok"
    assert result.history[3].data["preview_id"] == result.preview.preview_id
    assert result.history[4].data["status"] == "ok"
    assert result.history[4].data["limit_count"] == 0

    document = result.to_document()
    assert document["artifact_type"] == "design_session_result"
    assert document["state"] == "completed"
    assert document["status"] == "ok"
    assert document["ok"] is True
    assert document["design_spec"]["structure"] == "twill"
    assert document["dsl_source"] == result.dsl_source
    assert document["ir_hash"] == result.ir.content_hash()
    assert document["gateway"]["ok"] is True
    assert document["lowering"]["status"] == "ok"
    assert document["realization"]["status"] == "ok"
    assert document["preview"]["preview_id"] == result.preview.preview_id
    assert document["preview"]["preview_hash"] == result.preview.content_hash()
    assert document["limitations"] == []
    assert len(document["history"]) == 5
    assert document["error"] is None
    assert document["error_code"] is None
    assert json.loads(json.dumps(document)) == document
    assert json.loads(result.canonical_json()) == document
    assert session.snapshot().to_document() == document
    assert session.history == result.history


def test_repeat_submission_is_deterministic() -> None:
    def run() -> SessionResult:
        adapter = FakeAdapter(
            {"design a sash": _clean_candidate()}, info=_creative_info()
        )
        return DesignSession().submit("design a sash", adapter)

    first = run()
    second = run()
    assert first.state == second.state == SessionState.COMPLETED
    assert first.preview is not None and second.preview is not None
    assert first.preview.preview_id == second.preview.preview_id
    assert first.preview.content_hash() == second.preview.content_hash()
    assert [event.to_document() for event in first.history] == [
        event.to_document() for event in second.history
    ]
    assert first.canonical_json() == second.canonical_json()
    assert first.ir is not None and second.ir is not None
    assert first.ir.content_hash() == second.ir.content_hash()
    assert first.realization is not None and second.realization is not None
    assert (
        first.realization.simulation.simulation_id
        == second.realization.simulation.simulation_id
    )


def test_clarify_then_update_completes() -> None:
    session = DesignSession()
    first = session.submit("A twill.", BaselineAdapter())

    assert first.state == SessionState.AWAITING_CLARIFICATION
    assert first.status == "clarify"
    assert first.ok is False
    assert first.error is None and first.error_code is None
    assert first.design_spec is not None
    assert first.design_spec.status == DesignSpecStatus.CLARIFY
    assert first.design_spec.structure == "twill"
    assert first.dsl_source is None
    assert first.ir is None
    assert first.lowering is None
    assert first.realization is None
    assert first.preview is None
    assert len(first.clarifications) == 1
    assert first.clarifications[0].field == "variant"
    assert [
        (event.sequence, event.state, event.action) for event in first.history
    ] == [(1, SessionState.AWAITING_CLARIFICATION, "interpret")]
    assert first.history[0].data["questions"]

    second = session.update({"variant": "2/2"})

    assert second.state == SessionState.COMPLETED
    assert second.status == "ok"
    assert second.ok is True
    assert second.error is None and second.error_code is None
    assert second.design_spec is not None
    assert second.design_spec.status == DesignSpecStatus.OK
    assert second.design_spec.variant == "2/2"
    assert second.clarifications == ()
    assert second.unsupported == ()
    assert second.ir is not None
    assert second.preview is not None
    assert second.realization is not None
    assert second.realization.pipeline_complete is True
    assert [
        (event.sequence, event.state, event.action) for event in second.history
    ] == [
        (1, SessionState.AWAITING_CLARIFICATION, "interpret"),
        (2, SessionState.INTERPRETED, "update"),
        (3, SessionState.VALIDATED, "validate"),
        (4, SessionState.REALIZED, "realize"),
        (5, SessionState.REALIZED, "preview"),
        (6, SessionState.COMPLETED, "complete"),
    ]
    assert second.history[1].data["patch_keys"] == ["variant"]
    assert second.to_document()["status"] == "ok"


def test_unsupported_flow_and_update_clears_stale_unsupported() -> None:
    session = DesignSession()
    result = session.submit("Waffle weave.", BaselineAdapter())

    assert result.state == SessionState.UNSUPPORTED
    assert result.status == "unsupported"
    assert result.ok is False
    assert result.error is None and result.error_code is None
    assert result.design_spec is not None
    assert result.design_spec.status == DesignSpecStatus.UNSUPPORTED
    assert len(result.unsupported) >= 1
    assert any("waffle" in item.item.lower() for item in result.unsupported)
    assert result.dsl_source is None
    assert result.ir is None
    assert result.lowering is None
    assert result.realization is None
    assert result.preview is None
    assert result.limitations == ()
    assert result.gateway_result is not None
    assert result.gateway_result.status == "unsupported"
    assert [
        (event.sequence, event.state, event.action) for event in result.history
    ] == [(1, SessionState.UNSUPPORTED, "interpret")]
    assert result.history[0].data["unsupported"]

    updated = session.update(
        {
            "structure": "plain",
            "variant": "plain",
            "repeat": {"warp": 2, "weft": 2},
        }
    )
    assert updated.state == SessionState.COMPLETED
    assert updated.status == "ok"
    assert updated.ok is True
    assert updated.design_spec is not None
    assert updated.design_spec.status == DesignSpecStatus.OK
    assert updated.design_spec.structure == "plain"
    assert updated.unsupported == ()
    assert updated.clarifications == ()
    assert updated.ir is not None
    assert updated.preview is not None
    assert updated.realization is not None
    assert [event.action for event in updated.history] == [
        "interpret",
        "update",
        "validate",
        "realize",
        "preview",
        "complete",
    ]
    assert updated.to_document()["status"] == "ok"


def test_update_nested_merge_delete_list_replacement_and_status() -> None:
    session = DesignSession()
    initial = session.submit(
        "design a rich sash",
        FakeAdapter({"design a rich sash": _rich_candidate()}, info=_creative_info()),
    )
    assert initial.state == SessionState.COMPLETED
    assert initial.design_spec is not None
    assert initial.design_spec.notes == "initial notes"
    assert [item.id for item in initial.design_spec.colourways] == [
        "harbour",
        "sunset",
    ]

    patch = {
        "yarn_systems": {"warp": {"material": "silk"}},
        "notes": None,
        "colourways": [
            {"id": "ocean", "warp": ["blue"], "weft": ["white"]}
        ],
        "motifs": [
            {
                "id": "band",
                "kind": "stripes",
                "width": 4,
                "height": 4,
                "direction": "vertical",
                "cell": 1,
                "period": 2,
                "effect": "warp_over",
            }
        ],
        "panels": [
            {
                "id": "p",
                "region": {"x": 0, "y": 0, "width": 4, "height": 4},
                "motif": "band",
                "tile": True,
            }
        ],
    }
    updated = session.update(patch)
    assert updated.state == SessionState.COMPLETED
    assert updated.status == "ok"
    assert updated.error is None and updated.error_code is None
    assert updated.design_spec is not None
    spec = updated.design_spec
    # Nested maps merge instead of replacing sibling values.
    assert spec.yarn_warp is not None
    assert spec.yarn_warp.system == "warp"
    assert spec.yarn_warp.material == "silk"
    assert tuple(spec.yarn_warp.colours) == ("navy",)
    # None deletes keys.
    assert spec.notes is None
    # Lists replace whole lists.
    assert [item.id for item in spec.colourways] == ["ocean"]
    assert tuple(spec.colourways[0].warp) == ("blue",)
    assert tuple(spec.colourways[0].weft) == ("white",)
    assert [item.id for item in spec.motifs] == ["band"]
    assert [item.id for item in spec.panels] == ["p"]
    # Untouched nested creative documents are preserved.
    assert spec.application is not None
    assert spec.application.to_document() == {
        "product": "sash",
        "use": "ceremonial",
        "style": "geometric",
    }
    assert spec.physical_dimensions is not None
    assert spec.physical_dimensions.width_cm == 18
    assert spec.construction is not None
    assert spec.construction.finish == "fringe"
    assert spec.construction.layers == 2
    assert updated.preview is not None
    assert updated.preview.active_colourway == "ocean"
    assert updated.history[5].action == "update"
    assert updated.history[5].data["patch_keys"] == sorted(patch)
    assert [event.action for event in updated.history[5:]] == [
        "update",
        "validate",
        "realize",
        "preview",
        "complete",
    ]

    merged_delete = session.update(
        {
            "physical_dimensions": None,
            "application": {"style": None},
            "construction": {"notes": None},
        }
    )
    assert merged_delete.state == SessionState.COMPLETED
    assert merged_delete.status == "ok"
    assert merged_delete.design_spec is not None
    spec2 = merged_delete.design_spec
    assert spec2.physical_dimensions is None
    assert spec2.application is not None
    assert spec2.application.product == "sash"
    assert spec2.application.use == "ceremonial"
    assert spec2.application.style is None
    assert spec2.construction is not None
    assert spec2.construction.finish == "fringe"
    assert spec2.construction.layers == 2
    assert spec2.construction.notes is None

    # A patch-supplied status is respected instead of being forced back to ok.
    clarified = session.update({"status": "clarify"})
    assert clarified.state == SessionState.AWAITING_CLARIFICATION
    assert clarified.status == "clarify"
    assert clarified.ok is False
    assert clarified.design_spec is not None
    assert clarified.design_spec.status == DesignSpecStatus.CLARIFY
    assert clarified.preview is None
    assert clarified.history[-1].action == "update"
    assert clarified.history[-1].state == SessionState.AWAITING_CLARIFICATION


def test_update_invalid_patch_raises_session_error() -> None:
    with pytest.raises(SessionError) as excinfo:
        DesignSession().update({"notes": "no design yet"})
    assert excinfo.value.code == "SESSION_NO_DESIGN"

    with pytest.raises(SessionError) as excinfo:
        DesignSession(gateway="not-a-gateway")  # type: ignore[arg-type]
    assert excinfo.value.code == "SESSION_INVALID_CONFIGURATION"

    session = DesignSession()
    submitted = session.submit(
        "design a sash",
        FakeAdapter({"design a sash": _clean_candidate()}, info=_creative_info()),
    )
    assert submitted.state == SessionState.COMPLETED
    before = session.snapshot()
    assert before.preview is not None
    before_preview_id = before.preview.preview_id

    invalid_patches: list[object] = [
        ["not", "a", "mapping"],
        {"repeat": {"warp": 3.5}},
        {"repeat": {"warp": "bad"}},
        {"repeat": {"warp": 3, "weft": 4}},
        {"notes": object()},
        {"": "bad key"},
        {"status": "bogus"},
    ]
    for patch in invalid_patches:
        with pytest.raises(SessionError) as excinfo:
            session.update(patch)  # type: ignore[arg-type]
        assert excinfo.value.code == "DESIGN_PATCH_INVALID"
        assert excinfo.value.to_document()["status"] == "error"
        assert excinfo.value.to_document()["code"] == "DESIGN_PATCH_INVALID"

    after = session.snapshot()
    assert after.state == SessionState.COMPLETED
    assert after.preview is not None
    assert after.preview.preview_id == before_preview_id
    assert after.history == before.history
    assert after.design_spec is not None and before.design_spec is not None
    assert after.design_spec.canonical_json() == before.design_spec.canonical_json()


def test_answer_requires_awaiting_clarification_and_passes_previous_context() -> None:
    responder_adapter = FakeAdapter(
        {
            "design a sash": _clean_candidate(),
        },
        info=_creative_info(),
    )
    fresh = DesignSession()
    with pytest.raises(SessionError) as excinfo:
        fresh.answer("2/2", responder_adapter)
    assert excinfo.value.code == "SESSION_NOT_AWAITING_CLARIFICATION"

    completed = DesignSession()
    completed_result = completed.submit(
        "design a sash",
        FakeAdapter({"design a sash": _clean_candidate()}, info=_creative_info()),
    )
    assert completed_result.state == SessionState.COMPLETED
    with pytest.raises(SessionError) as excinfo:
        completed.answer("2/2", responder_adapter)
    assert excinfo.value.code == "SESSION_NOT_AWAITING_CLARIFICATION"

    session = DesignSession()
    waiting = session.submit("A twill.", BaselineAdapter())
    assert waiting.state == SessionState.AWAITING_CLARIFICATION
    assert waiting.design_spec is not None

    captured: dict[str, object] = {}

    def responder(
        prompt: str, context: dict[str, object] | None
    ) -> dict[str, object]:
        captured["prompt"] = prompt
        captured["context"] = context
        return {
            "status": "ok",
            "structure": "twill",
            "variant": "2/2",
            "repeat": {"warp": 4, "weft": 4},
        }

    caller_context: dict[str, object] = {"seed": 7}
    answered = session.answer(
        "2/2",
        FakeAdapter(responder, info=_creative_info()),
        context=caller_context,
    )
    assert answered.state == SessionState.COMPLETED
    assert answered.status == "ok"
    assert answered.ok is True
    assert answered.error is None and answered.error_code is None
    assert answered.design_spec is not None
    assert answered.design_spec.variant == "2/2"
    assert answered.clarifications == ()
    assert captured["prompt"] == "2/2"
    context = captured["context"]
    assert isinstance(context, dict)
    assert context["seed"] == 7
    previous = context["previous_design_spec"]
    assert isinstance(previous, dict)
    assert previous["structure"] == "twill"
    assert previous["status"] == "clarify"
    clarifications = context["clarifications"]
    assert isinstance(clarifications, list) and len(clarifications) == 1
    assert clarifications[0]["field"] == "variant"
    assert clarifications[0]["question"]
    # Caller context is not mutated by the session.
    assert caller_context == {"seed": 7}

    assert [
        (event.sequence, event.state, event.action) for event in answered.history
    ] == [
        (1, SessionState.AWAITING_CLARIFICATION, "interpret"),
        (2, SessionState.AWAITING_CLARIFICATION, "answer"),
        (3, SessionState.INTERPRETED, "interpret"),
        (4, SessionState.VALIDATED, "validate"),
        (5, SessionState.REALIZED, "realize"),
        (6, SessionState.REALIZED, "preview"),
        (7, SessionState.COMPLETED, "complete"),
    ]


def test_limited_design_completes_with_limited_status_and_limitations() -> None:
    session = DesignSession()
    result = session.submit(
        "limited design",
        FakeAdapter({"limited design": _limited_candidate()}, info=_creative_info()),
    )

    assert result.state == SessionState.COMPLETED
    assert result.status == "limited"
    assert result.ok is True
    assert result.error is None and result.error_code is None
    assert result.realization is not None
    assert result.realization.status == "limited"
    assert result.realization.pipeline_complete is True
    assert result.lowering is not None
    assert result.lowering.status == "limited"
    assert result.preview is not None
    assert len(result.limitations) == 1
    limitation = result.limitations[0]
    assert isinstance(limitation, CapabilityLimitation)
    assert limitation.code == LIMITATION_PANEL_CLIPPED
    assert result.preview.limitations[0]["code"] == "PANEL_CLIPPED_TO_DIMENSIONS"
    assert [
        (event.sequence, event.state, event.action) for event in result.history
    ] == [
        (1, SessionState.INTERPRETED, "interpret"),
        (2, SessionState.VALIDATED, "validate"),
        (3, SessionState.REALIZED, "realize"),
        (4, SessionState.REALIZED, "preview"),
        (5, SessionState.COMPLETED, "complete"),
    ]
    assert result.history[2].data["realization_status"] == "limited"
    assert result.history[2].data["limit_count"] == 1
    assert result.history[4].data["status"] == "limited"
    assert result.history[4].data["limit_count"] == 1

    document = result.to_document()
    assert document["state"] == "completed"
    assert document["status"] == "limited"
    assert document["ok"] is True
    assert document["limitations"][0]["code"] == "PANEL_CLIPPED_TO_DIMENSIONS"
    assert (
        document["preview"]["limitations"][0]["code"]
        == "PANEL_CLIPPED_TO_DIMENSIONS"
    )
    assert document["realization"]["status"] == "limited"
    json.loads(result.canonical_json())


def test_failed_realization_marks_session_failed() -> None:
    session = DesignSession(profile="dobby-4")
    result = session.submit(
        "dobby experiment",
        FakeAdapter(
            {"dobby experiment": _complex_candidate()}, info=_creative_info()
        ),
    )

    assert result.state == SessionState.FAILED
    assert result.status == "failed"
    assert result.ok is False
    assert result.error_code == "SESSION_REALIZATION_FAILED"
    assert result.error is not None and result.error
    assert result.error_codes == ("SESSION_REALIZATION_FAILED",)
    assert result.design_spec is not None and result.ir is not None
    assert result.lowering is not None
    assert result.realization is not None
    assert result.realization.pipeline_complete is False
    assert result.realization.status == "failed"
    assert result.preview is None
    assert result.limitations == result.realization.limitations
    assert any(
        limitation.code == LIMITATION_DRAFT_CAPABILITY
        for limitation in result.limitations
    )
    assert [
        (event.sequence, event.state, event.action) for event in result.history
    ] == [
        (1, SessionState.INTERPRETED, "interpret"),
        (2, SessionState.VALIDATED, "validate"),
        (3, SessionState.FAILED, "fail"),
    ]
    assert result.history[1].data["validation_ok"] is True
    failure_data = result.history[2].to_document()["data"]
    assert failure_data["error_code"] == "SESSION_REALIZATION_FAILED"
    assert failure_data["limitations"] == ["DRAFT_CAPABILITY"]

    document = result.to_document()
    assert document["state"] == "failed"
    assert document["status"] == "failed"
    assert document["ok"] is False
    assert document["error_code"] == "SESSION_REALIZATION_FAILED"
    assert document["preview"] is None
    assert document["limitations"][0]["code"] == "DRAFT_CAPABILITY"
    assert document["realization"]["status"] == "failed"
    assert document["realization"]["pipeline_complete"] is False
    json.loads(result.canonical_json())


def test_reset_returns_created_session() -> None:
    session = DesignSession()
    result = session.submit(
        "design a sash",
        FakeAdapter({"design a sash": _clean_candidate()}, info=_creative_info()),
    )
    assert result.state == SessionState.COMPLETED
    assert result.preview is not None

    reset_result = session.reset()

    assert reset_result.state == SessionState.CREATED
    assert reset_result.status == "in_progress"
    assert reset_result.ok is False
    assert reset_result.design_spec is None
    assert reset_result.dsl_source is None
    assert reset_result.ir is None
    assert reset_result.gateway_result is None
    assert reset_result.lowering is None
    assert reset_result.realization is None
    assert reset_result.preview is None
    assert reset_result.clarifications == ()
    assert reset_result.unsupported == ()
    assert reset_result.limitations == ()
    assert reset_result.error is None
    assert reset_result.error_code is None
    assert len(reset_result.history) == 1
    event = reset_result.history[0]
    assert event.sequence == 1
    assert event.state == SessionState.CREATED
    assert event.action == "reset"
    assert event.message
    assert event.design_spec_id is None
    assert event.design_spec_hash is None
    assert session.snapshot().state == SessionState.CREATED
    assert session.snapshot().to_document() == reset_result.to_document()
    assert json.loads(reset_result.canonical_json()) == reset_result.to_document()
