from __future__ import annotations

import copy
from collections.abc import Mapping
from typing import Any, cast

from _sim_helpers import twill_draft
from weave_domain import Matrix, Repeat
from weave_domain.diagnostics import ValidationStatus
from weave_drafts import generate_draft
from weave_patterns import resolve_generator
from weave_patterns.artifact import Frozen, thaw_data
from weave_simulator import simulate_draft
from weave_validation import (
    DEFAULT_DRAFT_REGISTRY,
    DEFAULT_REGISTRY,
    DEFAULT_SIMULATION_REGISTRY,
    SIMULATION_RULE_CONTRACTS,
    SIMULATION_RULE_IDS,
    RuleRegistry,
    RuleScope,
    SimulationFinalMatrixRule,
    SimulationPhaseTransitionRule,
    SimulationPickSequenceRule,
    ValidationContext,
    ValidationOptions,
    default_simulation_rules,
    validate_context,
)


def _valid_context():
    pattern = resolve_generator("twill", "2/2").generate({}, Repeat(warp=4, weft=4))
    draft = generate_draft(pattern).draft
    result = simulate_draft(draft)
    return _context_for(result.identity_document(), draft.to_document()), draft


def _context_for(
    simulation: Mapping[str, Any] | None,
    draft: Mapping[str, Any] | None,
    *,
    matrix: Matrix | None = None,
    options: ValidationOptions | None = None,
) -> ValidationContext:
    expected = matrix or Matrix.from_rows(
        ("1100", "0110", "0011", "1001")
    )
    repeat = Repeat(warp=expected.columns, weft=expected.rows)
    return ValidationContext.from_raw(
        expected,
        repeat,
        fundamental_repeat_value=repeat,
        scope=RuleScope.SIMULATION,
        draft=draft,
        simulation=simulation,
        options=options,
    )


def _run(rule: object, context: ValidationContext):
    registry = RuleRegistry([rule])  # type: ignore[list-item]
    return validate_context(context, registry=registry)


def test_simulation_rules_metadata_and_separate_registry() -> None:
    rules = default_simulation_rules()
    assert tuple(rule.rule_id for rule in rules) == SIMULATION_RULE_IDS
    for rule in rules:
        contract = SIMULATION_RULE_CONTRACTS[rule.rule_id]
        assert rule.scope == RuleScope.SIMULATION
        assert rule.category == contract.category
        assert rule.severity.value == "error"
        assert dict(rule.parameters) == {}
    assert DEFAULT_SIMULATION_REGISTRY.rule_ids() == (
        "VAL-SIM-001",
        "VAL-SIM-002",
        "VAL-SIM-003",
    )
    assert DEFAULT_REGISTRY.rule_ids(RuleScope.SIMULATION) == ()
    assert DEFAULT_DRAFT_REGISTRY.rule_ids() == (
        "VAL-DRF-001",
        "VAL-DRF-002",
        "VAL-DRF-003",
        "VAL-DRF-004",
        "VAL-DRF-005",
        "VAL-LOOM-001",
        "VAL-LOOM-002",
        "VAL-LOOM-003",
        "VAL-LOOM-004",
    )
    context = _context_for({}, {})
    legacy = validate_context(context)
    assert legacy.status == ValidationStatus.INCONCLUSIVE
    assert legacy.rules_evaluated == ()


def test_valid_simulation_result_produces_valid_simulation_report() -> None:
    context, _ = _valid_context()
    report = validate_context(context, registry=DEFAULT_SIMULATION_REGISTRY)
    assert report.scope == RuleScope.SIMULATION
    assert report.status == ValidationStatus.VALID
    assert report.findings == ()
    assert report.rules_evaluated == tuple(sorted(SIMULATION_RULE_IDS))
    assert report.rule_set_hash == DEFAULT_SIMULATION_REGISTRY.rule_set_hash()
    assert report.verify() is True
    assert report.artifact_hash == context.artifact_hash

    draft = twill_draft()
    result = simulate_draft(draft)
    assert result.verification.scope == RuleScope.SIMULATION
    assert result.verification.status == ValidationStatus.VALID
    assert result.verification.artifact_hash == result.simulation_hash


def test_val_sim_001_legal_and_illegal_phase_transitions() -> None:
    context, _ = _valid_context()
    rule = SimulationPhaseTransitionRule()
    assert _run(rule, context).status == ValidationStatus.VALID

    base = cast_payload(context.simulation)
    missing = copy.deepcopy(base)
    del missing["events"][1]
    report = _run(rule, _context_for(missing, context.draft))
    assert report.status == ValidationStatus.INVALID
    assert report.findings[0].rule_id == "VAL-SIM-001"

    malformed_payload = copy.deepcopy(base)
    malformed_payload["events"][0]["payload"] = "bad"
    report = _run(rule, _context_for(malformed_payload, context.draft))
    assert report.status == ValidationStatus.INVALID

    bad_phase = copy.deepcopy(base)
    bad_phase["events"][0]["payload"]["to_phase"] = "completed"
    report = _run(rule, _context_for(bad_phase, context.draft))
    assert report.status == ValidationStatus.INVALID
    assert any("to_phase" in finding.message for finding in report.findings)

    bad_from_phase = copy.deepcopy(base)
    bad_from_phase["events"][0]["payload"]["from_phase"] = "shedding"
    report = _run(rule, _context_for(bad_from_phase, context.draft))
    assert report.status == ValidationStatus.INVALID

    unknown_type = copy.deepcopy(base)
    unknown_type["events"][0]["event_type"] = "explode"
    report = _run(rule, _context_for(unknown_type, context.draft))
    assert report.status == ValidationStatus.INVALID
    assert any("Unknown simulation event_type" in f.message for f in report.findings)

    unknown_operation = copy.deepcopy(base)
    unknown_operation["events"][0]["operation"] = "jump"
    report = _run(rule, _context_for(unknown_operation, context.draft))
    assert report.status == ValidationStatus.INVALID

    after_completion = copy.deepcopy(base)
    extra = copy.deepcopy(base["events"][0])
    extra["sequence_number"] = len(after_completion["events"]) + 1
    extra["event_type"] = "phase_transition"
    extra["operation"] = "select_shed"
    extra["payload"] = {"from_phase": "completed", "to_phase": "shedding"}
    after_completion["events"].append(extra)
    report = _run(rule, _context_for(after_completion, context.draft))
    assert report.status == ValidationStatus.INVALID
    assert any("after completion" in finding.message for finding in report.findings)

    after_fault = copy.deepcopy(base)
    after_fault["events"] = [
        {
            "sequence_number": 1,
            "simulation_id": base["simulation_id"],
            "event_type": "fault",
            "pick_index": 0,
            "operation": None,
            "payload": {"reason": "test"},
            "snapshot_ref": None,
        },
        {
            "sequence_number": 2,
            "simulation_id": base["simulation_id"],
            "event_type": "phase_transition",
            "pick_index": 0,
            "operation": "select_shed",
            "payload": {"from_phase": "idle", "to_phase": "shedding"},
            "snapshot_ref": None,
        },
    ]
    report = _run(rule, _context_for(after_fault, context.draft))
    assert report.status == ValidationStatus.INVALID
    assert any("after a fault" in finding.message for finding in report.findings)

    empty_events = copy.deepcopy(base)
    empty_events["events"] = []
    assert _run(rule, _context_for(empty_events, context.draft)).status == ValidationStatus.VALID

    assert _run(rule, _context_for(None, context.draft)).status == ValidationStatus.INVALID
    malformed_events = copy.deepcopy(base)
    malformed_events["events"] = "not-events"
    assert (
        _run(rule, _context_for(malformed_events, context.draft)).status
        == ValidationStatus.INVALID
    )


def cast_payload(value: object) -> dict[str, Any]:
    assert isinstance(value, Mapping)
    thawed = thaw_data(cast("Frozen", value))
    assert isinstance(thawed, dict)
    return thawed


def test_val_sim_002_pick_count_and_sequence_consistency() -> None:
    context, _ = _valid_context()
    rule = SimulationPickSequenceRule()
    assert _run(rule, context).status == ValidationStatus.VALID
    base = cast_payload(context.simulation)
    draft = cast_payload(context.draft or {})

    duplicate = copy.deepcopy(base)
    duplicate["events"][1]["sequence_number"] = duplicate["events"][0]["sequence_number"]
    report = _run(rule, _context_for(duplicate, draft))
    assert report.status == ValidationStatus.INVALID
    assert any("consecutive" in finding.message for finding in report.findings)

    gap = copy.deepcopy(base)
    del gap["events"][2]
    report = _run(rule, _context_for(gap, draft))
    assert report.status == ValidationStatus.INVALID
    assert any("consecutive" in finding.message for finding in report.findings)

    bad_pick = copy.deepcopy(base)
    bad_pick["events"][0]["pick_index"] = 2
    report = _run(rule, _context_for(bad_pick, draft))
    assert report.status == ValidationStatus.INVALID
    assert any("pick_index" in finding.message for finding in report.findings)

    truncated = copy.deepcopy(base)
    truncated["events"] = truncated["events"][:12]
    report = _run(rule, _context_for(truncated, draft))
    assert report.status == ValidationStatus.INVALID
    assert any("requires 4 pick(s)" in finding.message for finding in report.findings)

    missing_draft = _context_for(base, None)
    assert _run(rule, missing_draft).status == ValidationStatus.INVALID

    malformed_draft = copy.deepcopy(draft)
    malformed_draft["lift_plan"] = "bad"
    assert _run(rule, _context_for(base, malformed_draft)).status == ValidationStatus.INVALID

    malformed_sim = copy.deepcopy(base)
    malformed_sim["events"] = "bad"
    assert _run(rule, _context_for(malformed_sim, draft)).status == ValidationStatus.INVALID
    assert _run(rule, _context_for(None, draft)).status == ValidationStatus.INVALID

    bad_sequence_type = copy.deepcopy(base)
    bad_sequence_type["events"][0]["sequence_number"] = True
    report = _run(rule, _context_for(bad_sequence_type, draft))
    assert report.status == ValidationStatus.INVALID


def test_val_sim_003_final_matrix_equality_and_bounds() -> None:
    context, _ = _valid_context()
    rule = SimulationFinalMatrixRule()
    assert _run(rule, context).status == ValidationStatus.VALID
    base = cast_payload(context.simulation)

    mismatch = copy.deepcopy(base)
    mismatch["final_matrix"][0] = "1110"
    report = _run(rule, _context_for(mismatch, context.draft))
    assert report.status == ValidationStatus.INVALID
    finding = report.findings[0]
    assert finding.rule_id == "VAL-SIM-003"
    assert finding.coordinates[0].pick == 0
    assert finding.coordinates[0].end == 2
    assert finding.total_occurrences == 1
    assert finding.evidence["mismatch_count"] == 1  # type: ignore[index]
    assert finding.evidence["first_mismatch"] == {  # type: ignore[index]
        "pick": 0,
        "end": 2,
        "expected": 0,
        "actual": 1,
    }

    malformed = copy.deepcopy(base)
    malformed["final_matrix"] = ["110", "0110", "0011", "1001"]
    assert _run(rule, _context_for(malformed, context.draft)).status == ValidationStatus.INVALID
    malformed = copy.deepcopy(base)
    malformed["final_matrix"] = "1100"
    assert _run(rule, _context_for(malformed, context.draft)).status == ValidationStatus.INVALID
    malformed = copy.deepcopy(base)
    del malformed["final_matrix"]
    assert _run(rule, _context_for(malformed, context.draft)).status == ValidationStatus.INVALID
    assert _run(rule, _context_for(None, context.draft)).status == ValidationStatus.INVALID

    wrong_shape = copy.deepcopy(base)
    wrong_shape["final_matrix"] = ["1100", "0110"]
    report = _run(rule, _context_for(wrong_shape, context.draft))
    assert report.status == ValidationStatus.INVALID
    assert any("row(s)" in finding.message for finding in report.findings)

    # Bounded coordinates for a large mismatch.
    zeros = Matrix.from_rows(tuple("0" * 8 for _ in range(16)))
    bounded_context = _context_for(
        {"final_matrix": ["1" * 8 for _ in range(16)]},
        None,
        matrix=zeros,
        options=ValidationOptions(max_coordinates=64),
    )
    report = _run(rule, bounded_context)
    assert report.status == ValidationStatus.INVALID
    finding = report.findings[0]
    assert finding.total_occurrences == 128
    assert len(finding.coordinates) == 64
    assert finding.evidence["omitted_coordinates"] == 64  # type: ignore[index]


def test_malformed_simulation_contexts_never_raise_rule_exceptions() -> None:
    draft = twill_draft().to_document()
    malformed_simulations: list[Mapping[str, Any] | None] = [
        None,
        {},
        {"events": "bad", "final_matrix": "bad"},
        {
            "events": [{"event_type": "phase_transition", "payload": "bad"}],
            "final_matrix": [["x"]],
        },
    ]
    for simulation in malformed_simulations:
        context = _context_for(simulation, draft)
        report = validate_context(context, registry=DEFAULT_SIMULATION_REGISTRY)
        assert report.status == ValidationStatus.INVALID
        assert report.verify() is True
        assert report.rules_evaluated == tuple(sorted(SIMULATION_RULE_IDS))
        for finding in report.findings:
            assert finding.evidence.get("failure") not in {
                "rule-exception",
                "rule-contract",
            }
            assert "failed:" not in finding.message
