"""Built-in P3 pattern validation rules and P4/P5 contracts."""

from __future__ import annotations

from weave_validation.rules.base import RuleExecutionError, ValidationRule, options_for
from weave_validation.rules.conflicts import ConstraintConflictRule
from weave_validation.rules.draft import (
    DRAFT_RULE_CONTRACTS,
    DRAFT_RULE_IDS,
    LOOM_RULE_IDS,
    SIMULATION_RULE_CONTRACTS,
    SIMULATION_RULE_IDS,
    DraftArtifactView,
    RuleContract,
)
from weave_validation.rules.floats import CyclicFloatRule, WarpFloatRule, WeftFloatRule
from weave_validation.rules.matrix import (
    MatrixDimensionsRule,
    MatrixEncodingRule,
    MatrixValuesRule,
)
from weave_validation.rules.repeat import (
    FundamentalRepeatRule,
    RepeatCompatibilityRule,
    RepeatTilingRule,
)
from weave_validation.rules.symmetry import (
    CombinedSymmetryRule,
    HorizontalSymmetryRule,
    PointSymmetryRule,
    VerticalSymmetryRule,
)


def default_pattern_rules() -> tuple[ValidationRule, ...]:
    """Return fresh, stateless instances of every built-in pattern rule."""
    return (
        MatrixDimensionsRule(),
        MatrixValuesRule(),
        MatrixEncodingRule(),
        RepeatTilingRule(),
        FundamentalRepeatRule(),
        RepeatCompatibilityRule(),
        WarpFloatRule(),
        WeftFloatRule(),
        CyclicFloatRule(),
        HorizontalSymmetryRule(),
        VerticalSymmetryRule(),
        PointSymmetryRule(),
        CombinedSymmetryRule(),
        ConstraintConflictRule(),
    )


__all__ = [
    "DRAFT_RULE_CONTRACTS",
    "DRAFT_RULE_IDS",
    "LOOM_RULE_IDS",
    "SIMULATION_RULE_CONTRACTS",
    "SIMULATION_RULE_IDS",
    "CombinedSymmetryRule",
    "ConstraintConflictRule",
    "CyclicFloatRule",
    "DraftArtifactView",
    "FundamentalRepeatRule",
    "HorizontalSymmetryRule",
    "MatrixDimensionsRule",
    "MatrixEncodingRule",
    "MatrixValuesRule",
    "PointSymmetryRule",
    "RepeatCompatibilityRule",
    "RepeatTilingRule",
    "RuleContract",
    "RuleExecutionError",
    "ValidationRule",
    "VerticalSymmetryRule",
    "WarpFloatRule",
    "WeftFloatRule",
    "default_pattern_rules",
    "options_for",
]
