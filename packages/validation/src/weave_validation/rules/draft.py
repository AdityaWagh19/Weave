"""Draft/loom validation contracts reserved for P4 (P3 T3.7).

P3 fixes the stable IDs and the data each rule will consume. Draft artifacts and
loom profiles are produced in P4; this module deliberately does not duplicate
draft construction or reconstruction logic. The registry already selects rules
by ``RuleScope.DRAFT``, so P4 can add concrete rules without changing the
framework or report schema.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from types import MappingProxyType
from typing import Protocol

from weave_domain.registry import LoomProfile

from weave_validation.types import RuleCategory, RuleScope


@dataclass(frozen=True, slots=True)
class RuleContract:
    rule_id: str
    category: RuleCategory
    scope: RuleScope
    description: str
    inputs: tuple[str, ...]


DRAFT_RULE_CONTRACTS: Mapping[str, RuleContract] = MappingProxyType(
    {
        "VAL-DRF-001": RuleContract(
            rule_id="VAL-DRF-001",
            category=RuleCategory.DRAFT,
            scope=RuleScope.DRAFT,
            description="Every shaft reference exists.",
            inputs=("draft.threading", "draft.lift_plan", "draft.tie_up"),
        ),
        "VAL-DRF-002": RuleContract(
            rule_id="VAL-DRF-002",
            category=RuleCategory.DRAFT,
            scope=RuleScope.DRAFT,
            description="Every treadle reference exists.",
            inputs=("draft.treadling", "draft.tie_up"),
        ),
        "VAL-DRF-003": RuleContract(
            rule_id="VAL-DRF-003",
            category=RuleCategory.DRAFT,
            scope=RuleScope.DRAFT,
            description="Every warp end has exactly one threading.",
            inputs=("draft.threading", "pattern.columns"),
        ),
        "VAL-DRF-004": RuleContract(
            rule_id="VAL-DRF-004",
            category=RuleCategory.DRAFT,
            scope=RuleScope.DRAFT,
            description="Every pick resolves to a legal lift set.",
            inputs=("draft.lift_plan", "draft.treadling", "draft.tie_up"),
        ),
        "VAL-DRF-005": RuleContract(
            rule_id="VAL-DRF-005",
            category=RuleCategory.DRAFT,
            scope=RuleScope.DRAFT,
            description="Reconstructed matrix equals the source pattern matrix.",
            inputs=("draft.threading", "draft.lift_plan", "pattern.matrix"),
        ),
        "VAL-LOOM-001": RuleContract(
            rule_id="VAL-LOOM-001",
            category=RuleCategory.CAPABILITY,
            scope=RuleScope.DRAFT,
            description="Shaft count is within the loom profile.",
            inputs=("draft.shaft_count", "loom_profile.max_shafts"),
        ),
        "VAL-LOOM-002": RuleContract(
            rule_id="VAL-LOOM-002",
            category=RuleCategory.CAPABILITY,
            scope=RuleScope.DRAFT,
            description="Treadle count is within the loom profile when used.",
            inputs=("draft.treadle_count", "loom_profile.max_treadles"),
        ),
        "VAL-LOOM-003": RuleContract(
            rule_id="VAL-LOOM-003",
            category=RuleCategory.CAPABILITY,
            scope=RuleScope.DRAFT,
            description="Profile supports the required draft mechanism.",
            inputs=("draft.tie_up", "loom_profile"),
        ),
        "VAL-LOOM-004": RuleContract(
            rule_id="VAL-LOOM-004",
            category=RuleCategory.CAPABILITY,
            scope=RuleScope.DRAFT,
            description="Heddle/reed/max-pick limits hold when configured.",
            inputs=("draft", "loom_profile.heddle_capacity", "loom_profile.reed_width_mm"),
        ),
    }
)

SIMULATION_RULE_CONTRACTS: Mapping[str, RuleContract] = MappingProxyType(
    {
        "VAL-SIM-001": RuleContract(
            rule_id="VAL-SIM-001",
            category=RuleCategory.SIMULATION,
            scope=RuleScope.SIMULATION,
            description="Only legal simulator phase transitions occur.",
            inputs=("simulation.events",),
        ),
        "VAL-SIM-002": RuleContract(
            rule_id="VAL-SIM-002",
            category=RuleCategory.SIMULATION,
            scope=RuleScope.SIMULATION,
            description="Pick count/sequence is consistent.",
            inputs=("simulation.events", "draft.lift_plan"),
        ),
        "VAL-SIM-003": RuleContract(
            rule_id="VAL-SIM-003",
            category=RuleCategory.SIMULATION,
            scope=RuleScope.SIMULATION,
            description="Final simulated matrix equals the draft-expected matrix.",
            inputs=("simulation.final_matrix", "pattern.matrix"),
        ),
    }
)

DRAFT_RULE_IDS = tuple(DRAFT_RULE_CONTRACTS)
LOOM_RULE_IDS = tuple(item for item in DRAFT_RULE_CONTRACTS if item.startswith("VAL-LOOM-"))
SIMULATION_RULE_IDS = tuple(SIMULATION_RULE_CONTRACTS)


class DraftArtifactView(Protocol):
    """Shape P4 draft artifacts expose to draft/capability rules."""

    artifact_hash: str
    threading: Sequence[int]
    lift_plan: Sequence[Sequence[int]]
    loom_profile: LoomProfile


__all__ = [
    "DRAFT_RULE_CONTRACTS",
    "DRAFT_RULE_IDS",
    "LOOM_RULE_IDS",
    "SIMULATION_RULE_CONTRACTS",
    "SIMULATION_RULE_IDS",
    "DraftArtifactView",
    "RuleContract",
]
