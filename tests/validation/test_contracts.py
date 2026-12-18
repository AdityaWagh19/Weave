from __future__ import annotations

import importlib
from dataclasses import FrozenInstanceError
from types import MappingProxyType
from typing import Any

import pytest
from conftest import SyntheticRule
from weave_domain import Matrix, Repeat
from weave_domain.diagnostics import Severity, ValidationStatus
from weave_domain.registry import LoomProfile
from weave_validation import (
    DRAFT_RULE_CONTRACTS,
    DRAFT_RULE_IDS,
    LOOM_RULE_IDS,
    SIMULATION_RULE_CONTRACTS,
    SIMULATION_RULE_IDS,
    DraftArtifactView,
    RuleCategory,
    RuleRegistry,
    RuleScope,
    ValidationContext,
    ValidationOptions,
    is_rule_id,
    validate_context,
)


def test_draft_and_loom_rule_contract_ids_are_frozen_and_valid() -> None:
    expected_draft = (
        "VAL-DRF-001",
        "VAL-DRF-002",
        "VAL-DRF-003",
        "VAL-DRF-004",
        "VAL-DRF-005",
    )
    expected_loom = (
        "VAL-LOOM-001",
        "VAL-LOOM-002",
        "VAL-LOOM-003",
        "VAL-LOOM-004",
    )
    assert expected_draft + expected_loom == DRAFT_RULE_IDS
    assert expected_loom == LOOM_RULE_IDS
    assert tuple(DRAFT_RULE_CONTRACTS) == DRAFT_RULE_IDS
    assert all(is_rule_id(rule_id) for rule_id in DRAFT_RULE_IDS)
    assert isinstance(DRAFT_RULE_CONTRACTS, MappingProxyType)


def test_draft_rule_contracts_declare_scope_category_and_inputs() -> None:
    for rule_id, contract in DRAFT_RULE_CONTRACTS.items():
        assert contract.rule_id == rule_id
        assert contract.scope == RuleScope.DRAFT
        expected_category = (
            RuleCategory.CAPABILITY
            if rule_id.startswith("VAL-LOOM-")
            else RuleCategory.DRAFT
        )
        assert contract.category == expected_category
        assert contract.description
        assert contract.inputs
        assert all(isinstance(item, str) and item for item in contract.inputs)
    with pytest.raises(FrozenInstanceError):
        contract = DRAFT_RULE_CONTRACTS["VAL-DRF-001"]
        contract.description = "mutated"  # type: ignore[misc]


def test_simulation_rule_contracts_are_frozen_and_valid() -> None:
    expected = ("VAL-SIM-001", "VAL-SIM-002", "VAL-SIM-003")
    assert tuple(SIMULATION_RULE_CONTRACTS) == expected
    assert expected == SIMULATION_RULE_IDS
    assert all(is_rule_id(rule_id) for rule_id in SIMULATION_RULE_IDS)
    assert isinstance(SIMULATION_RULE_CONTRACTS, MappingProxyType)
    for rule_id, contract in SIMULATION_RULE_CONTRACTS.items():
        assert contract.rule_id == rule_id
        assert contract.scope == RuleScope.SIMULATION
        assert contract.category == RuleCategory.SIMULATION
        assert contract.description
        assert contract.inputs


def test_draft_artifact_view_protocol_shape() -> None:
    annotations = DraftArtifactView.__annotations__
    assert set(annotations) == {
        "artifact_hash",
        "threading",
        "lift_plan",
        "loom_profile",
    }
    assert "LoomProfile" in str(annotations["loom_profile"]) or annotations[
        "loom_profile"
    ]


def test_registry_extension_point_runs_draft_scope_rules() -> None:
    def evaluate(context: ValidationContext) -> tuple[Any, ...]:
        assert context.draft is not None
        return ()

    rule = SyntheticRule(
        "VAL-LOOM-001",
        evaluate,
        category=RuleCategory.CAPABILITY,
        scope=RuleScope.DRAFT,
    )
    registry = RuleRegistry([rule])
    matrix = Matrix.from_rows(("10", "01"))
    context = ValidationContext.from_raw(
        matrix,
        Repeat(warp=2, weft=2),
        scope=RuleScope.DRAFT,
        draft={"threading": [1, 2], "lift_plan": [[1], [2]]},
    )
    report = validate_context(context, registry=registry)
    assert report.scope == RuleScope.DRAFT
    assert report.rules_evaluated == ("VAL-LOOM-001",)
    assert report.status == ValidationStatus.VALID
    assert report.findings == ()


def test_registry_extension_point_runs_simulation_scope_rules() -> None:
    rule = SyntheticRule(
        "VAL-SIM-001",
        lambda context: (),
        category=RuleCategory.SIMULATION,
        scope=RuleScope.SIMULATION,
        severity=Severity.ERROR,
    )
    registry = RuleRegistry([rule])
    matrix = Matrix.from_rows(("10", "01"))
    context = ValidationContext.from_raw(
        matrix,
        Repeat(warp=2, weft=2),
        scope=RuleScope.SIMULATION,
        simulation={"events": []},
    )
    report = validate_context(context, registry=registry)
    assert report.scope == RuleScope.SIMULATION
    assert report.rules_evaluated == ("VAL-SIM-001",)
    assert report.status == ValidationStatus.VALID


def test_default_registry_has_no_draft_or_simulation_implementations() -> None:
    from weave_validation import DEFAULT_REGISTRY

    assert DEFAULT_REGISTRY.rule_ids(RuleScope.DRAFT) == ()
    assert DEFAULT_REGISTRY.rule_ids(RuleScope.SIMULATION) == ()
    for scope in (RuleScope.DRAFT, RuleScope.SIMULATION):
        matrix = Matrix.from_rows(("10", "01"))
        context = ValidationContext.from_raw(
            matrix,
            Repeat(warp=2, weft=2),
            scope=scope,
            options=ValidationOptions(),
        )
        report = validate_context(context)
        assert report.status == ValidationStatus.INCONCLUSIVE
        assert report.rules_evaluated == ()


def test_draft_contract_metadata_does_not_duplicate_draft_artifacts() -> None:
    # The P3 package only fixes contracts and IDs; concrete draft generation is P4.
    module = importlib.import_module("weave_validation.rules.draft")
    assert not hasattr(module, "generate_draft")
    assert not hasattr(module, "build_draft")
    assert LoomProfile is not None


def test_correction_engine_is_absent_from_r1_scope() -> None:
    import weave_validation

    assert "correction" not in dir(weave_validation)
    with pytest.raises(ModuleNotFoundError):
        importlib.import_module("weave_validation.correction")
    for name in ("CorrectionEngine", "correct_pattern", "suggest_correction"):
        assert not hasattr(weave_validation, name)


def test_rule_contracts_are_read_only() -> None:
    contract = DRAFT_RULE_CONTRACTS["VAL-DRF-001"]
    assert contract is DRAFT_RULE_CONTRACTS["VAL-DRF-001"]
    with pytest.raises(TypeError):
        DRAFT_RULE_CONTRACTS["VAL-DRF-999"] = contract  # type: ignore[index]
