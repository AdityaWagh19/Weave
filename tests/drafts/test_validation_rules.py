from __future__ import annotations

import copy
from collections.abc import Mapping
from typing import Any

import pytest
from _helpers import make_profile, synthetic_pattern, twill_pattern
from weave_domain import Matrix, Repeat
from weave_domain.diagnostics import ValidationStatus
from weave_drafts import generate_draft
from weave_validation import (
    DEFAULT_DRAFT_REGISTRY,
    DEFAULT_REGISTRY,
    DRAFT_RULE_CONTRACTS,
    DRAFT_RULE_IDS,
    DraftLiftSetRule,
    DraftReconstructionRule,
    DraftShaftReferenceRule,
    DraftThreadingRule,
    DraftTreadleReferenceRule,
    LoomLimitsRule,
    LoomMechanismRule,
    LoomShaftCapacityRule,
    LoomTreadleCapacityRule,
    RuleCategory,
    RuleRegistry,
    RuleScope,
    ValidationContext,
    ValidationOptions,
    default_draft_rules,
    validate_context,
)


def _base_payload() -> dict[str, Any]:
    pattern = twill_pattern()
    draft = generate_draft(pattern, "dobby-4").draft
    return copy.deepcopy(draft.to_document())


def _context(
    matrix: Matrix,
    payload: Mapping[str, Any] | None,
    *,
    options: ValidationOptions | None = None,
) -> ValidationContext:
    return ValidationContext.from_raw(
        matrix,
        Repeat(warp=matrix.columns, weft=matrix.rows),
        scope=RuleScope.DRAFT,
        draft=payload,
        options=options,
    )


def _run(
    rule: object,
    matrix: Matrix,
    payload: Mapping[str, Any] | None,
    *,
    options: ValidationOptions | None = None,
):
    registry = RuleRegistry([rule])  # type: ignore[list-item]
    return validate_context(
        _context(matrix, payload, options=options),
        registry=registry,
    )


def _findings_by_rule(report: Any, rule_id: str) -> list[Any]:
    return [finding for finding in report.findings if finding.rule_id == rule_id]


def test_default_draft_rule_metadata_matches_frozen_contracts() -> None:
    rules = default_draft_rules()
    assert tuple(rule.rule_id for rule in rules) == DRAFT_RULE_IDS
    for rule in rules:
        contract = DRAFT_RULE_CONTRACTS[rule.rule_id]
        assert rule.scope == RuleScope.DRAFT
        assert rule.category == contract.category
        assert rule.severity.value == "error"
        assert dict(rule.parameters) == {}
        assert rule.scope == contract.scope


def test_default_draft_registry_validates_generated_drafts_only_in_draft_scope() -> None:
    pattern = twill_pattern()
    result = generate_draft(pattern, "dobby-4")
    document = result.draft.to_document()
    context = _context(pattern.matrix, document)
    report = validate_context(context, registry=DEFAULT_DRAFT_REGISTRY)
    assert report.status == ValidationStatus.VALID
    assert report.findings == ()
    assert report.rules_evaluated == tuple(sorted(DRAFT_RULE_IDS))
    assert DEFAULT_DRAFT_REGISTRY.rule_ids(RuleScope.PATTERN) == ()
    assert DEFAULT_REGISTRY.rule_ids(RuleScope.DRAFT) == ()

    # P3's default pattern-only registry still yields inconclusive for draft scope.
    legacy_report = validate_context(context)
    assert legacy_report.status == ValidationStatus.INCONCLUSIVE
    assert legacy_report.rules_evaluated == ()


def test_drf_001_shaft_references_exist() -> None:
    matrix = twill_pattern().matrix
    rule = DraftShaftReferenceRule()
    valid = _base_payload()
    assert _run(rule, matrix, valid).status == ValidationStatus.VALID
    assert _run(rule, matrix, valid).findings == ()

    bad_threading = copy.deepcopy(valid)
    bad_threading["threading"] = [1, 2, 3, 9]
    report = _run(rule, matrix, bad_threading)
    assert report.status == ValidationStatus.INVALID
    finding = report.findings[0]
    assert finding.rule_id == "VAL-DRF-001"
    assert finding.evidence["section"] == "threading"  # type: ignore[index]
    assert finding.evidence["invalid_count"] == 1  # type: ignore[index]
    assert finding.evidence["invalid"][0] == {"end": 3, "shaft": 9}  # type: ignore[index]
    assert "1..4" in finding.expected[0]

    bad_lift = copy.deepcopy(valid)
    bad_lift["lift_plan"] = [[1, 2], [2, 3], [3, 4], [1, 9]]
    report = _run(rule, matrix, bad_lift)
    assert report.status == ValidationStatus.INVALID
    assert report.findings[0].evidence["section"] == "lift_plan"  # type: ignore[index]

    bad_tie = copy.deepcopy(valid)
    bad_tie["tie_up"]["4"] = [1, 9]
    report = _run(rule, matrix, bad_tie)
    assert report.status == ValidationStatus.INVALID
    assert report.findings[0].evidence["section"] == "tie_up"  # type: ignore[index]

    bad_count = copy.deepcopy(valid)
    bad_count["shaft_count"] = "four"
    report = _run(rule, matrix, bad_count)
    assert report.status == ValidationStatus.INVALID
    assert report.findings[0].evidence["failure"] == "invalid-shaft-count"  # type: ignore[index]

    derived = copy.deepcopy(valid)
    del derived["shaft_count"]
    derived["threading"] = [1, 2, 3, 4]
    assert _run(rule, matrix, derived).status == ValidationStatus.VALID

    report = _run(rule, matrix, None)
    assert report.status == ValidationStatus.INVALID
    assert report.findings[0].evidence["failure"] == "missing-draft"  # type: ignore[index]


def test_drf_002_treadle_references_exist() -> None:
    matrix = twill_pattern().matrix
    rule = DraftTreadleReferenceRule()
    valid = _base_payload()
    assert _run(rule, matrix, valid).status == ValidationStatus.VALID

    direct = copy.deepcopy(valid)
    direct["tie_up"] = None
    direct["treadling"] = None
    direct["treadle_count"] = 0
    assert _run(rule, matrix, direct).status == ValidationStatus.VALID

    only_tie = copy.deepcopy(valid)
    only_tie["treadling"] = None
    report = _run(rule, matrix, only_tie)
    assert report.status == ValidationStatus.INVALID
    assert report.findings[0].evidence["failure"] == "incomplete-treadle-realization"  # type: ignore[index]

    only_tread = copy.deepcopy(valid)
    only_tread["tie_up"] = None
    assert _run(rule, matrix, only_tread).status == ValidationStatus.INVALID

    bad_ref = copy.deepcopy(valid)
    bad_ref["treadling"] = [1, 2, 3, 9]
    report = _run(rule, matrix, bad_ref)
    assert report.status == ValidationStatus.INVALID
    assert any("unknown treadle" in finding.message for finding in report.findings)

    noncontiguous = copy.deepcopy(valid)
    noncontiguous["tie_up"] = {
        "2": [1, 2],
        "3": [2, 3],
        "4": [3, 4],
        "5": [1, 4],
    }
    noncontiguous["treadling"] = [2, 3, 4, 5]
    noncontiguous["treadle_count"] = 4
    report = _run(rule, matrix, noncontiguous)
    assert report.status == ValidationStatus.INVALID
    assert any("contiguous" in finding.message for finding in report.findings)

    unused = copy.deepcopy(valid)
    unused["treadling"] = [1, 2, 3, 3]
    report = _run(rule, matrix, unused)
    assert report.status == ValidationStatus.INVALID
    assert any("not used" in finding.message for finding in report.findings)

    empty_tie = copy.deepcopy(valid)
    empty_tie["tie_up"] = {}
    empty_tie["treadling"] = []
    report = _run(rule, matrix, empty_tie)
    assert report.status == ValidationStatus.INVALID
    assert report.findings[0].evidence["failure"] == "empty-tie-up"  # type: ignore[index]

    malformed_tie = copy.deepcopy(valid)
    malformed_tie["tie_up"] = "not-a-mapping"
    report = _run(rule, matrix, malformed_tie)
    assert report.status == ValidationStatus.INVALID
    assert report.findings[0].evidence["failure"] == "malformed-tie-up"  # type: ignore[index]

    malformed_treadling = copy.deepcopy(valid)
    malformed_treadling["treadling"] = "1,2,3,4"
    report = _run(rule, matrix, malformed_treadling)
    assert report.status == ValidationStatus.INVALID
    assert report.findings[0].evidence["failure"] == "malformed-treadling"  # type: ignore[index]

    assert _run(rule, matrix, None).status == ValidationStatus.INVALID


def test_drf_003_every_warp_end_has_exactly_one_threading() -> None:
    matrix = twill_pattern().matrix
    rule = DraftThreadingRule()
    valid = _base_payload()
    assert _run(rule, matrix, valid).status == ValidationStatus.VALID

    short = copy.deepcopy(valid)
    short["threading"] = [1, 2, 3]
    report = _run(rule, matrix, short)
    assert report.status == ValidationStatus.INVALID
    finding = report.findings[0]
    assert finding.rule_id == "VAL-DRF-003"
    assert finding.evidence["missing_ends"] == (3,)  # type: ignore[index]
    assert finding.evidence["missing_count"] == 1  # type: ignore[index]
    assert finding.actual == "3 entries"

    long = copy.deepcopy(valid)
    long["threading"] = [1, 2, 3, 4, 1]
    report = _run(rule, matrix, long)
    assert report.status == ValidationStatus.INVALID
    assert report.findings[0].evidence["extra_ends"] == (4,)  # type: ignore[index]

    malformed = copy.deepcopy(valid)
    malformed["threading"] = ["1", "2", "3", "4"]
    report = _run(rule, matrix, malformed)
    assert report.status == ValidationStatus.INVALID
    assert report.findings[0].evidence["failure"] == "malformed-threading"  # type: ignore[index]

    assert _run(rule, matrix, None).status == ValidationStatus.INVALID


def test_drf_004_every_pick_resolves_to_legal_lift_set() -> None:
    matrix = twill_pattern().matrix
    rule = DraftLiftSetRule()
    valid = _base_payload()
    assert _run(rule, matrix, valid).status == ValidationStatus.VALID

    direct = copy.deepcopy(valid)
    direct["tie_up"] = None
    direct["treadling"] = None
    direct["treadle_count"] = 0
    assert _run(rule, matrix, direct).status == ValidationStatus.VALID

    missing_pick = copy.deepcopy(valid)
    missing_pick["lift_plan"] = [[1, 2], [2, 3], [3, 4]]
    missing_pick["tie_up"] = None
    missing_pick["treadling"] = None
    missing_pick["treadle_count"] = 0
    report = _run(rule, matrix, missing_pick)
    assert report.status == ValidationStatus.INVALID
    assert report.findings[0].evidence["missing_picks"] == (3,)  # type: ignore[index]

    extra_pick = copy.deepcopy(missing_pick)
    extra_pick["lift_plan"] = [
        [1, 2],
        [2, 3],
        [3, 4],
        [1, 4],
        [1, 2],
    ]
    report = _run(rule, matrix, extra_pick)
    assert report.status == ValidationStatus.INVALID
    assert report.findings[0].evidence["extra_picks"] == (4,)  # type: ignore[index]

    noncanonical = copy.deepcopy(valid)
    noncanonical["lift_plan"] = [[2, 1], [2, 3], [3, 4], [1, 4]]
    report = _run(rule, matrix, noncanonical)
    assert report.status == ValidationStatus.INVALID
    assert any("ascending" in finding.message for finding in report.findings)

    empty_lift = copy.deepcopy(direct)
    empty_lift["lift_plan"] = [[1, 2], [], [3, 4], [1, 4]]
    report = _run(rule, matrix, empty_lift)
    assert report.status == ValidationStatus.INVALID
    assert any("empty lift" in finding.message for finding in report.findings)

    allows_empty = copy.deepcopy(empty_lift)
    allows_empty["loom_profile"] = make_profile(
        "empty-ok",
        min_shafts=2,
        max_shafts=4,
        min_treadles=0,
        max_treadles=4,
        supports_empty_lift_sets=True,
    ).to_document()
    assert _run(rule, matrix, allows_empty).status == ValidationStatus.VALID

    tie_mismatch = copy.deepcopy(valid)
    tie_mismatch["tie_up"]["1"] = [1]
    report = _run(rule, matrix, tie_mismatch)
    assert report.status == ValidationStatus.INVALID
    assert any(
        "reproduce the canonical lift plan" in finding.message
        for finding in report.findings
    )

    incomplete = copy.deepcopy(valid)
    incomplete["treadling"] = None
    report = _run(rule, matrix, incomplete)
    assert report.status == ValidationStatus.INVALID
    assert any("incomplete" in finding.message for finding in report.findings)

    treadling_len = copy.deepcopy(valid)
    treadling_len["treadling"] = [1, 2, 3]
    report = _run(rule, matrix, treadling_len)
    assert report.status == ValidationStatus.INVALID
    assert any("Treadling must contain" in finding.message for finding in report.findings)

    malformed = copy.deepcopy(valid)
    malformed["lift_plan"] = "not-a-plan"
    report = _run(rule, matrix, malformed)
    assert report.status == ValidationStatus.INVALID
    assert report.findings[0].evidence["failure"] == "malformed-lift-plan"  # type: ignore[index]

    assert _run(rule, matrix, None).status == ValidationStatus.INVALID


def test_drf_005_reconstructs_from_direct_and_treadle_realizations() -> None:
    pattern = twill_pattern()
    matrix = pattern.matrix
    rule = DraftReconstructionRule()
    valid = _base_payload()
    assert _run(rule, matrix, valid).status == ValidationStatus.VALID

    direct = copy.deepcopy(valid)
    direct["tie_up"] = None
    direct["treadling"] = None
    direct["treadle_count"] = 0
    assert _run(rule, matrix, direct).status == ValidationStatus.VALID

    # Raw lift_plan still equals the source, but tie-up/treadling derivation is
    # the priority source for reconstruction and must detect the mismatch.
    derived_mismatch = copy.deepcopy(valid)
    derived_mismatch["treadling"] = [2, 2, 3, 4]
    report = _run(rule, matrix, derived_mismatch)
    assert report.status == ValidationStatus.INVALID
    finding = report.findings[0]
    assert finding.rule_id == "VAL-DRF-005"
    assert finding.evidence["source"] == "treadle_tie_up"  # type: ignore[index]
    assert finding.coordinates
    assert finding.evidence["first_mismatch"]["pick"] == 0  # type: ignore[index]

    short_threading = copy.deepcopy(valid)
    short_threading["threading"] = [1, 2, 3]
    report = _run(rule, matrix, short_threading)
    assert report.status == ValidationStatus.INVALID
    assert report.findings[0].evidence["failure"] == "threading-dimension-mismatch"  # type: ignore[index]

    short_plan = copy.deepcopy(valid)
    short_plan["lift_plan"] = [[1, 2], [2, 3], [3, 4]]
    short_plan["tie_up"] = None
    short_plan["treadling"] = None
    short_plan["treadle_count"] = 0
    report = _run(rule, matrix, short_plan)
    assert report.status == ValidationStatus.INVALID
    assert report.findings[0].evidence["failure"] == "lift-plan-dimension-mismatch"  # type: ignore[index]

    malformed = copy.deepcopy(valid)
    malformed["tie_up"] = {"bad": [1]}
    report = _run(rule, matrix, malformed)
    assert report.status == ValidationStatus.INVALID
    assert report.findings[0].evidence["failure"] == "unresolvable-lift-plan"  # type: ignore[index]

    # Bounded mismatch evidence: 16x8 zeros with a thread-all-1 lift plan yields
    # 128 mismatches, but the finding retains only max_coordinates (64).
    large_matrix = Matrix.from_rows(tuple("0" * 8 for _ in range(16)))
    payload = {
        "threading": [1] * 8,
        "lift_plan": [[1] for _ in range(16)],
        "loom_profile": make_profile(
            "large", min_shafts=1, max_shafts=2, min_treadles=0, max_treadles=0,
            supports_treadle_tie_up=False,
        ).to_document(),
    }
    report = _run(
        rule,
        large_matrix,
        payload,
        options=ValidationOptions(max_coordinates=64),
    )
    assert report.status == ValidationStatus.INVALID
    finding = report.findings[0]
    assert finding.total_occurrences == 128
    assert len(finding.coordinates) == 64
    assert finding.evidence["omitted_coordinates"] == 64  # type: ignore[index]

    assert _run(rule, matrix, None).status == ValidationStatus.INVALID


def test_loom_001_shaft_count_within_profile() -> None:
    matrix = twill_pattern().matrix
    rule = LoomShaftCapacityRule()
    valid = _base_payload()
    assert _run(rule, matrix, valid).status == ValidationStatus.VALID

    too_many = copy.deepcopy(valid)
    too_many["shaft_count"] = 5
    report = _run(rule, matrix, too_many)
    assert report.status == ValidationStatus.INVALID
    assert report.findings[0].evidence["max_shafts"] == 4  # type: ignore[index]

    too_few = copy.deepcopy(valid)
    too_few["shaft_count"] = 2
    profile = make_profile(
        "min-three",
        min_shafts=3,
        max_shafts=4,
        min_treadles=0,
        max_treadles=4,
    )
    too_few["loom_profile"] = profile.to_document()
    report = _run(rule, matrix, too_few)
    assert report.status == ValidationStatus.INVALID
    assert report.findings[0].evidence["min_shafts"] == 3  # type: ignore[index]

    derived = copy.deepcopy(valid)
    del derived["shaft_count"]
    assert _run(rule, matrix, derived).status == ValidationStatus.VALID

    derived["threading"] = [1, 2, 3, 4, 5]
    # The derived count comes from the max referenced shaft ID.
    assert _run(rule, matrix, derived).status == ValidationStatus.INVALID

    malformed_count = copy.deepcopy(valid)
    malformed_count["shaft_count"] = 0
    assert _run(rule, matrix, malformed_count).status == ValidationStatus.INVALID

    malformed_profile = copy.deepcopy(valid)
    malformed_profile["loom_profile"] = {"profile_id": "missing-fields"}
    report = _run(rule, matrix, malformed_profile)
    assert report.status == ValidationStatus.INVALID
    assert report.findings[0].evidence["failure"] == "profile-unavailable"  # type: ignore[index]

    missing_profile = copy.deepcopy(valid)
    del missing_profile["loom_profile"]
    assert _run(rule, matrix, missing_profile).status == ValidationStatus.INVALID
    assert _run(rule, matrix, None).status == ValidationStatus.INVALID


def test_loom_002_treadle_count_within_profile_when_used() -> None:
    matrix = twill_pattern().matrix
    rule = LoomTreadleCapacityRule()
    valid = _base_payload()
    assert _run(rule, matrix, valid).status == ValidationStatus.VALID

    direct = copy.deepcopy(valid)
    direct["tie_up"] = None
    direct["treadling"] = None
    direct["treadle_count"] = 0
    direct["loom_profile"] = make_profile(
        "no-treadles",
        min_shafts=2,
        max_shafts=4,
        min_treadles=0,
        max_treadles=0,
        supports_treadle_tie_up=False,
    ).to_document()
    assert _run(rule, matrix, direct).status == ValidationStatus.VALID

    too_many = copy.deepcopy(valid)
    too_many["loom_profile"] = make_profile(
        "two-treadles",
        min_shafts=2,
        max_shafts=8,
        min_treadles=0,
        max_treadles=2,
    ).to_document()
    report = _run(rule, matrix, too_many)
    assert report.status == ValidationStatus.INVALID
    assert report.findings[0].evidence["max_treadles"] == 2  # type: ignore[index]

    zero_capacity = copy.deepcopy(valid)
    zero_capacity["loom_profile"] = make_profile(
        "no-treadles",
        min_shafts=2,
        max_shafts=4,
        min_treadles=0,
        max_treadles=0,
        supports_treadle_tie_up=False,
    ).to_document()
    report = _run(rule, matrix, zero_capacity)
    assert report.status == ValidationStatus.INVALID
    assert any("supports no treadles" in finding.message for finding in report.findings)

    under_min = copy.deepcopy(valid)
    under_min["loom_profile"] = make_profile(
        "min-treads",
        min_shafts=2,
        max_shafts=4,
        min_treadles=5,
        max_treadles=8,
    ).to_document()
    report = _run(rule, matrix, under_min)
    assert report.status == ValidationStatus.INVALID
    assert report.findings[0].evidence["min_treadles"] == 5  # type: ignore[index]

    mismatch = copy.deepcopy(valid)
    mismatch["treadle_count"] = 3
    report = _run(rule, matrix, mismatch)
    assert report.status == ValidationStatus.INVALID
    assert report.findings[0].evidence["failure"] == "unknown-treadle-count"  # type: ignore[index]

    malformed_tie = copy.deepcopy(valid)
    malformed_tie["tie_up"] = "bad"
    report = _run(rule, matrix, malformed_tie)
    assert report.status == ValidationStatus.INVALID

    missing_profile = copy.deepcopy(valid)
    del missing_profile["loom_profile"]
    assert _run(rule, matrix, missing_profile).status == ValidationStatus.INVALID
    assert _run(rule, matrix, None).status == ValidationStatus.INVALID


def test_loom_003_profile_supports_required_mechanism() -> None:
    matrix = twill_pattern().matrix
    rule = LoomMechanismRule()
    valid = _base_payload()
    assert _run(rule, matrix, valid).status == ValidationStatus.VALID

    direct = copy.deepcopy(valid)
    direct["tie_up"] = None
    direct["treadling"] = None
    direct["treadle_count"] = 0
    direct_only_profile = make_profile(
        "direct-only",
        min_shafts=2,
        max_shafts=4,
        min_treadles=0,
        max_treadles=0,
        supports_treadle_tie_up=False,
    )
    direct["loom_profile"] = direct_only_profile.to_document()
    assert _run(rule, matrix, direct).status == ValidationStatus.VALID

    no_direct = copy.deepcopy(direct)
    no_direct["loom_profile"] = make_profile(
        "treadle-only",
        min_shafts=2,
        max_shafts=4,
        min_treadles=0,
        max_treadles=4,
        supports_direct_lift_plan=False,
    ).to_document()
    report = _run(rule, matrix, no_direct)
    assert report.status == ValidationStatus.INVALID
    assert report.findings[0].evidence["required_operation"] == "direct_lift_plan"  # type: ignore[index]

    no_treadle = copy.deepcopy(valid)
    no_treadle["loom_profile"] = direct_only_profile.to_document()
    report = _run(rule, matrix, no_treadle)
    assert report.status == ValidationStatus.INVALID
    assert report.findings[0].evidence["required_operation"] == "treadle_tie_up"  # type: ignore[index]

    empty_lift = copy.deepcopy(direct)
    empty_lift["lift_plan"] = [[1, 2], [], [3, 4], [1, 4]]
    report = _run(rule, matrix, empty_lift)
    assert report.status == ValidationStatus.INVALID
    assert any("empty lift" in finding.message for finding in report.findings)

    empty_lift["loom_profile"] = make_profile(
        "empty-ok",
        min_shafts=2,
        max_shafts=4,
        min_treadles=0,
        max_treadles=0,
        supports_treadle_tie_up=False,
        supports_empty_lift_sets=True,
    ).to_document()
    assert _run(rule, matrix, empty_lift).status == ValidationStatus.VALID

    incomplete = copy.deepcopy(valid)
    incomplete["treadling"] = None
    report = _run(rule, matrix, incomplete)
    assert report.status == ValidationStatus.INVALID
    assert report.findings[0].evidence["failure"] == "incomplete-treadle-realization"  # type: ignore[index]

    missing_profile = copy.deepcopy(valid)
    del missing_profile["loom_profile"]
    assert _run(rule, matrix, missing_profile).status == ValidationStatus.INVALID
    assert _run(rule, matrix, None).status == ValidationStatus.INVALID


def test_loom_004_configured_heddle_reed_max_pick_and_repeat_limits() -> None:
    matrix = twill_pattern().matrix
    rule = LoomLimitsRule()
    valid = _base_payload()
    assert _run(rule, matrix, valid).status == ValidationStatus.VALID

    heddle = copy.deepcopy(valid)
    heddle["threading"] = [1, 1, 2, 3]
    heddle["loom_profile"] = make_profile(
        "heddle-one",
        min_shafts=2,
        max_shafts=4,
        min_treadles=0,
        max_treadles=4,
        heddle_capacity=1,
    ).to_document()
    report = _run(rule, matrix, heddle)
    assert report.status == ValidationStatus.INVALID
    finding = report.findings[0]
    assert finding.evidence["heddle_capacity"] == 1  # type: ignore[index]
    assert finding.evidence["shafts"][0] == {"shaft": 1, "ends": 2}  # type: ignore[index]

    # Heddle capacity is enforced only when configured.
    heddle["loom_profile"] = make_profile(
        "no-heddle-limit",
        min_shafts=2,
        max_shafts=4,
        min_treadles=0,
        max_treadles=4,
    ).to_document()
    assert _run(rule, matrix, heddle).status == ValidationStatus.VALID

    reed = copy.deepcopy(valid)
    reed["reed"] = {
        "beat_up_enabled": True,
        "pick_progression": "sequential",
        "reed_width_mm": 150,
    }
    reed["loom_profile"] = make_profile(
        "reed-100",
        min_shafts=2,
        max_shafts=4,
        min_treadles=0,
        max_treadles=4,
        reed_width_mm=100,
    ).to_document()
    report = _run(rule, matrix, reed)
    assert report.status == ValidationStatus.INVALID
    assert report.findings[0].evidence["reed_width_mm"] == 150  # type: ignore[index]
    json_reed = copy.deepcopy(reed)
    json_reed["reed"] = "bad"
    assert _run(rule, matrix, json_reed).status == ValidationStatus.INVALID
    json_reed["reed"] = {"reed_width_mm": 0}
    assert _run(rule, matrix, json_reed).status == ValidationStatus.INVALID
    # No profile reed limit configured: no finding even for a huge width.
    json_reed["reed"] = {"reed_width_mm": 5000}
    json_reed["loom_profile"] = make_profile(
        "no-reed-limit",
        min_shafts=2,
        max_shafts=4,
        min_treadles=0,
        max_treadles=4,
    ).to_document()
    assert _run(rule, matrix, json_reed).status == ValidationStatus.VALID

    picks = copy.deepcopy(valid)
    picks["loom_profile"] = make_profile(
        "short-max-picks",
        min_shafts=2,
        max_shafts=4,
        min_treadles=0,
        max_treadles=4,
        max_picks=2,
    ).to_document()
    report = _run(rule, matrix, picks)
    assert report.status == ValidationStatus.INVALID
    assert any(
        "max_picks" in finding.message or "picks" in finding.message
        for finding in report.findings
    )
    assert report.findings[0].evidence["max_picks"] == 2  # type: ignore[index]

    repeat = copy.deepcopy(valid)
    repeat["loom_profile"] = make_profile(
        "short-repeat",
        min_shafts=2,
        max_shafts=4,
        min_treadles=0,
        max_treadles=4,
        max_repeat_warp=2,
    ).to_document()
    report = _run(rule, matrix, repeat)
    assert report.status == ValidationStatus.INVALID
    assert report.findings[0].evidence["max_repeat_warp"] == 2  # type: ignore[index]

    missing_profile = copy.deepcopy(valid)
    del missing_profile["loom_profile"]
    assert _run(rule, matrix, missing_profile).status == ValidationStatus.INVALID
    assert _run(rule, matrix, None).status == ValidationStatus.INVALID


def test_malformed_contexts_never_raise_rule_exceptions() -> None:
    matrix = twill_pattern().matrix
    malformed_payloads: list[Mapping[str, Any] | None] = [
        None,
        {},
        {
            "threading": "1,2,3,4",
            "lift_plan": "not-a-plan",
            "tie_up": "bad",
            "treadling": "bad",
            "loom_profile": [1, 2],
            "shaft_count": "bad",
            "treadle_count": "bad",
            "reed": "bad",
        },
        {
            "threading": [0, -1, None, 4],
            "lift_plan": [[1, "x"], [], [True]],
            "tie_up": {"01": [1], "x": [2]},
            "treadling": [None, 0, -1],
            "loom_profile": {"profile_id": "broken"},
            "shaft_count": -1,
        },
    ]
    for payload in malformed_payloads:
        context = _context(matrix, payload)
        report = validate_context(context, registry=DEFAULT_DRAFT_REGISTRY)
        assert report.status == ValidationStatus.INVALID
        assert report.verify() is True
        assert report.rules_evaluated == tuple(sorted(DRAFT_RULE_IDS))
        for finding in report.findings:
            assert finding.evidence.get("failure") not in {
                "rule-exception",
                "rule-contract",
            }
            assert "failed:" not in finding.message


def test_targeted_rule_sets_can_isolate_each_rule() -> None:
    matrix = synthetic_pattern(("10", "00")).matrix
    payload = {
        "threading": [1, 2],
        "lift_plan": [[1], []],
        "loom_profile": make_profile(
            "empty-ok",
            min_shafts=2,
            max_shafts=2,
            min_treadles=0,
            max_treadles=0,
            supports_treadle_tie_up=False,
            supports_empty_lift_sets=True,
        ).to_document(),
    }
    context = _context(matrix, payload)
    report = validate_context(context, registry=DEFAULT_DRAFT_REGISTRY)
    assert report.status == ValidationStatus.VALID
    assert report.findings == ()


def test_validation_context_frozen_draft_mapping_is_accepted() -> None:
    pattern = twill_pattern()
    payload = generate_draft(pattern, "dobby-4").draft.to_document()
    context = _context(pattern.matrix, payload)
    assert isinstance(context.draft, Mapping)
    with pytest.raises(TypeError):
        context.draft["threading"] = [1]  # type: ignore[index]
    report = validate_context(context, registry=DEFAULT_DRAFT_REGISTRY)
    assert report.status == ValidationStatus.VALID
    assert all(
        rule.category in (RuleCategory.DRAFT, RuleCategory.CAPABILITY)
        for rule in DEFAULT_DRAFT_REGISTRY.rules_for(RuleScope.DRAFT)
    )
    assert _findings_by_rule(report, "VAL-DRF-001") == []
