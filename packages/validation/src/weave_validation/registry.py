"""Deterministic validation rule registry and scope selection (P3 T3.1)."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any, cast

from weave_domain.canonical import sha256_hex
from weave_domain.diagnostics import Severity
from weave_patterns.artifact import Frozen, freeze_data, thaw_data

from weave_validation.errors import ValidationConfigError
from weave_validation.rules import (
    default_draft_rules,
    default_pattern_rules,
    default_simulation_rules,
)
from weave_validation.rules.base import ValidationRule
from weave_validation.types import (
    RULE_SET_VERSION,
    RuleCategory,
    RuleScope,
    is_rule_id,
)


class RuleRegistry:
    """Immutable rule set with explicit, stable scope selection."""

    def __init__(self, rules: Iterable[ValidationRule]) -> None:
        materialized = tuple(rules)
        seen: set[str] = set()
        validated: list[ValidationRule] = []
        for rule in materialized:
            rule_id = getattr(rule, "rule_id", None)
            if not is_rule_id(rule_id):
                raise ValidationConfigError(
                    f"rule_id {rule_id!r} is not a stable validation rule ID"
                )
            assert isinstance(rule_id, str)
            if rule_id in seen:
                raise ValidationConfigError(f"duplicate validation rule {rule_id!r}")
            seen.add(rule_id)
            category = getattr(rule, "category", None)
            scope = getattr(rule, "scope", None)
            severity = getattr(rule, "severity", None)
            parameters = getattr(rule, "parameters", None)
            if not isinstance(category, RuleCategory):
                raise ValidationConfigError(f"{rule_id}: category must be RuleCategory")
            if not isinstance(scope, RuleScope):
                raise ValidationConfigError(f"{rule_id}: scope must be RuleScope")
            if not isinstance(severity, Severity):
                raise ValidationConfigError(f"{rule_id}: severity must be Severity")
            if not isinstance(parameters, Mapping):
                raise ValidationConfigError(f"{rule_id}: parameters must be a mapping")
            try:
                freeze_data(dict(parameters))
            except ValueError as error:
                raise ValidationConfigError(
                    f"{rule_id}: parameters are not canonical: {error}"
                ) from error
            if not callable(getattr(rule, "evaluate", None)):
                raise ValidationConfigError(f"{rule_id}: evaluate() is required")
            validated.append(rule)
        self._rules: tuple[ValidationRule, ...] = tuple(
            sorted(validated, key=lambda item: item.rule_id)
        )
        snapshot = {
            "rule_set_version": RULE_SET_VERSION,
            "rules": [
                {
                    "rule_id": rule.rule_id,
                    "category": rule.category.value,
                    "scope": rule.scope.value,
                    "severity": rule.severity.value,
                    "parameters": _parameters_document(rule.parameters),
                }
                for rule in self._rules
            ],
        }
        frozen_snapshot = freeze_data(snapshot)
        if not isinstance(frozen_snapshot, Mapping):
            raise ValidationConfigError("rule set snapshot must be a mapping")
        self._rule_set_snapshot: Mapping[str, Frozen] = frozen_snapshot
        self._rule_set_hash = sha256_hex(snapshot)

    @property
    def rules(self) -> tuple[ValidationRule, ...]:
        return self._rules

    def rules_for(self, scope: RuleScope | str) -> tuple[ValidationRule, ...]:
        if isinstance(scope, str) and not isinstance(scope, RuleScope):
            try:
                scope = RuleScope(scope)
            except ValueError as error:
                raise ValidationConfigError(f"unsupported rule scope {scope!r}") from error
        if not isinstance(scope, RuleScope):
            raise ValidationConfigError("scope must be a RuleScope")
        return tuple(rule for rule in self._rules if rule.scope == scope)

    def rule_ids(self, scope: RuleScope | str | None = None) -> tuple[str, ...]:
        rules = self._rules if scope is None else self.rules_for(scope)
        return tuple(rule.rule_id for rule in rules)

    def rule_set_document(self) -> dict[str, object]:
        return cast("dict[str, object]", thaw_data(self._rule_set_snapshot))

    def rule_set_hash(self) -> str:
        return self._rule_set_hash


def _parameters_document(parameters: Mapping[str, Frozen]) -> dict[str, Any]:
    return {key: thaw_data(value) for key, value in parameters.items()}


DEFAULT_REGISTRY = RuleRegistry(default_pattern_rules())
DEFAULT_DRAFT_REGISTRY = RuleRegistry(default_draft_rules())
DEFAULT_SIMULATION_REGISTRY = RuleRegistry(default_simulation_rules())


def default_registry() -> RuleRegistry:
    return DEFAULT_REGISTRY


def default_draft_registry() -> RuleRegistry:
    return DEFAULT_DRAFT_REGISTRY


def default_simulation_registry() -> RuleRegistry:
    return DEFAULT_SIMULATION_REGISTRY
