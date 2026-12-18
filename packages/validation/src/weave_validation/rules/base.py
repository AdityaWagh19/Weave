"""Validation rule interface (P3 T3.1)."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Protocol

from weave_domain.diagnostics import Severity

from weave_validation.types import (
    Finding,
    Frozen,
    RuleCategory,
    RuleScope,
    ValidationContext,
    ValidationOptions,
)


class ValidationRule(Protocol):
    """Stateless rule with a stable ID, scope and deterministic evaluation."""

    @property
    def rule_id(self) -> str: ...

    @property
    def category(self) -> RuleCategory: ...

    @property
    def scope(self) -> RuleScope: ...

    @property
    def severity(self) -> Severity: ...

    @property
    def parameters(self) -> Mapping[str, Frozen]: ...

    def evaluate(self, context: ValidationContext) -> Sequence[Finding]: ...


class RuleExecutionError(RuntimeError):
    """Internal wrapper used to preserve a rule's identity on failure."""


def options_for(context: ValidationContext) -> ValidationOptions:
    return context.options
