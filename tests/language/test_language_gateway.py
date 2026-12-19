from __future__ import annotations

import copy

import pytest
from weave_language import (
    AdapterInfo,
    BaselineAdapter,
    DesignSpec,
    DesignSpecStatus,
    FakeAdapter,
    GatewayError,
    GatewayOptions,
    LanguageGateway,
    ModelRunProvenance,
    ProvenanceSource,
    emit_dsl,
    normalize_design_spec,
)


def _valid_candidate() -> dict[str, object]:
    return {
        "schema_version": "1.0",
        "status": "ok",
        "structure": "twill",
        "variant": "2/2",
        "repeat": {"warp": 4, "weft": 4},
        "parameters": {"step": 1, "direction": "right"},
        "yarn_systems": {},
        "constraints": {},
        "loom_target": None,
        "transformations": [],
        "assumptions": [],
        "clarifications": [],
        "unsupported": [],
        "provenance": {
            "structure": {"source": "explicit", "rationale": "from prompt"},
            "variant": {"source": "explicit", "rationale": "from prompt"},
            "repeat": {"source": "explicit", "rationale": "from prompt"},
            "parameters.step": {"source": "explicit", "rationale": "from prompt"},
            "parameters.direction": {"source": "explicit", "rationale": "from prompt"},
        },
        "notes": None,
        "design_id": "twill-test",
    }


def test_baseline_adapter_extracts_supported_requests_with_provenance() -> None:
    adapter = BaselineAdapter()
    captured: list[DesignSpec] = []
    gateway = LanguageGateway()

    for prompt, family, variant in [
        ("A plain weave, 4 by 4.", "plain", "plain"),
        ("A 2/2 twill, 4 by 4, with a step of 1.", "twill", "2/2"),
        ("Two-up two-down twill, 4x4.", "twill", "2/2"),
        ("A left-leaning 2/1 twill, 3x3.", "twill", "2/1"),
        ("A 3/1 twill, 4 by 4, direction right.", "twill", "3/1"),
        ("A 5-end warp satin, move 2.", "satin", "5-end"),
        ("A sateen 8-end, move 3.", "satin", "8-end"),
        ("A 2/2 basket weave, 4 by 4.", "basket", "2/2"),
        ("A 2/2 diamond weave, 8x8.", "diamond", "2/2"),
        ("A herringbone 2/2, 8 by 4, block 4.", "herringbone", "2/2"),
    ]:
        result = gateway.interpret(prompt, adapter)
        assert result.ok is False
        assert result.status == "ok"
        assert result.design_spec is not None
        assert result.design_spec.status == DesignSpecStatus.OK
        assert result.design_spec.structure == family
        assert result.design_spec.variant == variant
        assert result.model_run is not None
        assert result.model_run.model_id == "weave-baseline"
        assert result.model_run.prompt_template_version == "baseline-rules-1.0"
        captured.append(result.design_spec)
    assert len(captured) == 10


def test_baseline_clarifies_missing_and_conflicting_requests() -> None:
    gateway = LanguageGateway()
    adapter = BaselineAdapter()
    for prompt in [
        "Make me something nice.",
        "A twill.",
        "A plain or twill weave.",
        "A satin weave.",
        "A 5-end satin with move 4.",
    ]:
        result = gateway.interpret(prompt, adapter)
        assert result.design_spec is not None
        assert result.design_spec.status == DesignSpecStatus.CLARIFY
        assert result.design_spec.clarifications
        assert result.dsl_source is None
        assert result.compile_result is None
        assert result.status == "clarify"


def test_baseline_rejects_unsupported_requests_without_hallucinating_support() -> None:
    gateway = LanguageGateway()
    adapter = BaselineAdapter()
    for prompt in [
        "Waffle weave.",
        "A jacquard design.",
        "A 12/4 twill.",
        "A 3/3 basket weave.",
        "A 12-end satin.",
        "A double cloth.",
    ]:
        result = gateway.interpret(prompt, adapter)
        assert result.design_spec is not None
        assert result.design_spec.status == DesignSpecStatus.UNSUPPORTED
        assert result.design_spec.unsupported
        assert result.dsl_source is None
        assert result.status == "unsupported"


def test_deterministic_gateway_end_to_end_and_model_run_provenance() -> None:
    gateway = LanguageGateway()
    prompt = "A cotton 2/2 twill, 4 by 4, with max float warp 3 crossings."
    result = gateway.interpret_and_compile(prompt, BaselineAdapter())
    assert result.ok is True
    assert result.status == "ok"
    assert result.design_spec is not None
    assert result.design_spec.status == DesignSpecStatus.OK
    assert result.dsl_origin == "deterministic"
    assert result.dsl_source == emit_dsl(result.design_spec)
    assert result.compile_result is not None and result.compile_result.ir is not None
    assert result.compile_result.ir.structure.family == "twill"
    assert result.design_spec.provenance["parameters.warp_over"].source == ProvenanceSource.INFERRED
    assert (
        result.design_spec.provenance["parameters.direction"].source
        == ProvenanceSource.DEFAULTED
    )
    assert result.model_run is not None
    run = result.model_run
    assert run.model_id == "weave-baseline"
    assert run.model_version == "1.0"
    assert run.adapter_version == "1.0"
    assert run.prompt_template_version == "baseline-rules-1.0"
    assert run.decoding_config["deterministic"] is True
    assert len(run.input_hash) == 64 and len(run.output_hash) == 64
    assert run.run_id.startswith("mr_")
    assert run.attempt == 1
    assert result.repair_attempts == 0
    document = result.to_document()
    assert prompt not in str(document)
    assert document["artifact_type"] == "language_result"
    assert document["ok"] is True
    assert document["dsl_origin"] == "deterministic"
    assert document["model_run"]["run_id"] == run.run_id

    restored = ModelRunProvenance.from_document(copy.deepcopy(document["model_run"]))
    assert restored == run
    tampered = copy.deepcopy(document["model_run"])
    tampered["run_id"] = "mr_" + "0" * 24
    with pytest.raises(GatewayError):
        ModelRunProvenance.from_document(tampered)
    tampered = copy.deepcopy(document["model_run"])
    tampered["unknown"] = 1
    with pytest.raises(GatewayError):
        ModelRunProvenance.from_document(tampered)


def test_gateway_rejects_invalid_adapter_candidates_with_bounded_repair() -> None:
    bad = {"status": "ok", "structure": "waffle"}
    adapter = FakeAdapter({"bad prompt": bad})
    gateway = LanguageGateway(GatewayOptions(max_repair_attempts=1))
    result = gateway.interpret_and_compile("bad prompt", adapter)
    assert result.status == "error"
    assert result.ok is False
    assert result.design_spec is None
    assert result.repair_attempts == 1
    assert "NLP_SCHEMA_INVALID" in result.error_codes
    assert result.model_run is not None and result.model_run.attempt == 2
    assert result.dsl_source is None
    assert result.compile_result is None

    # Repair attempt sees previous diagnostics and returns a valid candidate.
    calls: list[dict[str, object] | None] = []

    def responder(prompt: str, context: dict[str, object] | None) -> object:
        del prompt
        calls.append(dict(context) if context is not None else None)
        if context is None or "previous_diagnostics" not in context:
            return bad
        return _valid_candidate()

    repaired = gateway.interpret_and_compile("repair prompt", FakeAdapter(responder))
    assert repaired.ok is True
    assert repaired.repair_attempts == 1
    assert repaired.model_run is not None and repaired.model_run.attempt == 2
    assert len(calls) == 2
    assert calls[0] == {}
    assert "previous_error" in (calls[1] or {})

    # An "ok" candidate that normalizes to clarification is rejected as invalid.
    incomplete = FakeAdapter({"incomplete": {"status": "ok", "structure": "twill"}})
    rejected = gateway.interpret_and_compile("incomplete", incomplete)
    assert rejected.status == "error"
    assert "NLP_SCHEMA_INVALID" in rejected.error_codes


def test_gateway_timeouts_inputs_and_adapter_exceptions_are_contained() -> None:
    gateway = LanguageGateway(GatewayOptions(timeout_seconds=0.05))
    adapter = FakeAdapter({"slow": _valid_candidate()}, delay_seconds=0.2)
    result = gateway.interpret("slow", adapter)
    assert result.status == "error"
    assert "NLP_MODEL_TIMEOUT" in result.error_codes
    assert result.design_spec is None
    assert result.prompt_hash is not None

    gateway = LanguageGateway(GatewayOptions(max_input_chars=20))
    assert gateway.interpret("", BaselineAdapter()).error_codes == ("NLP_INVALID_INPUT",)
    assert gateway.interpret(123, BaselineAdapter()).error_codes == ("NLP_INVALID_INPUT",)  # type: ignore[arg-type]
    assert gateway.interpret("x" * 21, BaselineAdapter()).error_codes == ("NLP_INVALID_INPUT",)

    failing = FakeAdapter({"boom": RuntimeError("model crashed")})
    result = gateway.interpret("boom", failing)
    assert result.status == "error"
    assert "NLP_PROVIDER_UNAVAILABLE" in result.error_codes
    assert result.model_run is None


def test_model_authored_dsl_is_gated_with_bounded_repair() -> None:
    spec = normalize_design_spec(_valid_candidate())
    good_source = emit_dsl(spec)
    invalid_source = "weave broken"
    prompts = {"prompt": _valid_candidate()}
    calls: list[int] = []

    def dsl_provider(spec: DesignSpec, context: object) -> str:
        del spec
        calls.append(1)
        if len(calls) == 1:
            assert isinstance(context, dict)
            return invalid_source
        return good_source

    adapter = FakeAdapter(prompts, dsl_responses=dsl_provider)
    gateway = LanguageGateway(GatewayOptions(max_repair_attempts=1))
    result = gateway.interpret_and_compile("prompt", adapter, model_dsl=True)
    assert result.ok is True
    assert result.dsl_origin == "model"
    assert result.dsl_source == good_source
    assert result.repair_attempts == 1
    assert len(calls) == 2
    assert result.model_run is not None

    exhausted = FakeAdapter(
        prompts,
        dsl_responses=lambda spec, context: "garbage",
    )
    failed = gateway.interpret_and_compile("prompt", exhausted, model_dsl=True)
    assert failed.status == "error"
    assert failed.ok is False
    assert any(
        code == "NLP_DSL_INVALID" or code.startswith("DSL_") for code in failed.error_codes
    )
    assert failed.dsl_source is None
    assert failed.repair_attempts == 1

    missing = FakeAdapter(prompts)
    unavailable = gateway.interpret_and_compile("prompt", missing, model_dsl=True)
    assert unavailable.status == "error"
    assert "NLP_PROVIDER_UNAVAILABLE" in unavailable.error_codes


def test_approve_assumption_records_provenance_before_compile() -> None:
    spec = normalize_design_spec(
        {
            "status": "ok",
            "structure": "plain",
            "assumptions": [
                {
                    "field": "repeat",
                    "rationale": "use the default 2x2 plain repeat",
                    "approved": False,
                }
            ],
        }
    )
    assert spec.assumptions[0].approved is False
    gateway = LanguageGateway()
    approved = gateway.approve_assumption(
        spec, "repeat", rationale="owner approved 2x2 repeat"
    )
    assert approved.assumptions[0].approved is True
    assert approved.provenance["repeat"].source == ProvenanceSource.INFERRED
    assert approved.provenance["repeat"].rationale == "owner approved 2x2 repeat"
    assert approved.verify() is True
    with pytest.raises(GatewayError):
        gateway.approve_assumption(spec, "structure")
    with pytest.raises(GatewayError):
        gateway.approve_assumption("not-spec", "repeat")  # type: ignore[arg-type]
    with pytest.raises(GatewayError):
        GatewayOptions(timeout_seconds=0)
    with pytest.raises(GatewayError):
        GatewayOptions(max_repair_attempts=9)
    with pytest.raises(GatewayError):
        LanguageGateway("not-options")  # type: ignore[arg-type]
    assert isinstance(AdapterInfo("m", "1", "a", "t", {}), AdapterInfo)
