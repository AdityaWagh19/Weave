"""Deterministic validation execution engine (P3 T3.1)."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import replace

from weave_domain.diagnostics import Severity
from weave_domain.floats import Boundary
from weave_patterns.artifact import Frozen, PatternArtifact

from weave_validation.errors import ValidationConfigError
from weave_validation.registry import DEFAULT_REGISTRY, RuleRegistry
from weave_validation.report import ValidationReport, create_report
from weave_validation.rules.base import ValidationRule
from weave_validation.types import (
    RULE_SET_VERSION,
    SYSTEM_RULE_ID,
    VALIDATOR_VERSION,
    Finding,
    IRLike,
    RuleCategory,
    RuleScope,
    ValidationConstraints,
    ValidationContext,
    ValidationOptions,
)


def validate_pattern(
    artifact: PatternArtifact,
    *,
    constraints: ValidationConstraints | None = None,
    options: ValidationOptions | None = None,
    registry: RuleRegistry = DEFAULT_REGISTRY,
    created_at: str | None = None,
) -> ValidationReport:
    """Validate a generated pattern artifact in the pattern scope."""
    if not isinstance(artifact, PatternArtifact):
        raise ValidationConfigError("artifact must be a PatternArtifact")
    if not isinstance(registry, RuleRegistry):
        raise ValidationConfigError("registry must be a RuleRegistry")
    context = ValidationContext.from_artifact(
        artifact,
        constraints=constraints,
        options=options,
    )
    return validate_context(context, registry=registry, created_at=created_at)


def validate_pattern_from_ir(
    artifact: PatternArtifact,
    ir: IRLike,
    *,
    options: ValidationOptions | None = None,
    registry: RuleRegistry = DEFAULT_REGISTRY,
    created_at: str | None = None,
) -> ValidationReport:
    """Parse constraints from a compiled IR and validate the pattern artifact.

    A malformed/contradictory constraint document yields an invalid report with
    the internal system rule instead of raising or claiming validity.
    """
    effective_options = options or ValidationOptions()
    try:
        constraints = ValidationConstraints.from_ir(ir)
    except ValidationConfigError as error:
        if not isinstance(artifact, PatternArtifact):
            raise ValidationConfigError("artifact must be a PatternArtifact") from error
        if not isinstance(registry, RuleRegistry):
            raise ValidationConfigError("registry must be a RuleRegistry") from error
        finding = Finding(
            rule_id=SYSTEM_RULE_ID,
            category=RuleCategory.SYSTEM,
            severity=Severity.ERROR,
            message=f"Validation configuration is invalid: {error}.",
            expected=("valid constraints",),
            actual="invalid constraints",
            evidence={"failure": "configuration", "detail": str(error)},
            suggested_action="Fix the constraint declaration before validating.",
        )
        return create_report(
            artifact_hash=artifact.artifact_hash(),
            scope=RuleScope.PATTERN,
            findings=(finding,),
            rule_set_version=RULE_SET_VERSION,
            rule_set_hash=registry.rule_set_hash(),
            boundary=effective_options.boundary,
            constraints=ValidationConstraints(),
            options=effective_options,
            rules_evaluated=(),
            created_at=created_at,
        )
    return validate_pattern(
        artifact,
        constraints=constraints,
        options=options,
        registry=registry,
        created_at=created_at,
    )


def validate_context(
    context: ValidationContext,
    *,
    registry: RuleRegistry = DEFAULT_REGISTRY,
    created_at: str | None = None,
) -> ValidationReport:
    """Run all rules selected for the context's scope in rule-ID order."""
    if not isinstance(context, ValidationContext):
        raise ValidationConfigError("context must be a ValidationContext")
    if not isinstance(registry, RuleRegistry):
        raise ValidationConfigError("registry must be a RuleRegistry")

    effective_options = context.options
    if (
        context.constraints.require_periodic_repeat
        and effective_options.boundary == Boundary.LINEAR
    ):
        effective_options = replace(effective_options, boundary=Boundary.BOTH)
    if effective_options is not context.options:
        context = replace(context, options=effective_options)

    rules = registry.rules_for(context.scope)
    all_findings: list[Finding] = []
    rules_evaluated: list[str] = []

    for rule in rules:
        rules_evaluated.append(rule.rule_id)
        rule_findings = _evaluate_rule(rule, context)
        rule_findings = _bound_rule_findings(rule, rule_findings, context)
        all_findings.extend(rule_findings)

    artifact_hash = context.artifact_hash
    if artifact_hash is None:
        raise ValidationConfigError("context artifact_hash is missing")
    return create_report(
        artifact_hash=artifact_hash,
        scope=context.scope,
        findings=all_findings,
        validator_version=VALIDATOR_VERSION,
        rule_set_version=RULE_SET_VERSION,
        rule_set_hash=registry.rule_set_hash(),
        boundary=effective_options.boundary,
        constraints=context.constraints,
        options=effective_options,
        rules_evaluated=rules_evaluated,
        created_at=created_at,
    )


def _evaluate_rule(rule: ValidationRule, context: ValidationContext) -> tuple[Finding, ...]:
    try:
        raw = rule.evaluate(context)
    except Exception as error:
        return (
            Finding(
                rule_id=rule.rule_id,
                category=rule.category,
                severity=Severity.ERROR,
                message=f"Validation rule {rule.rule_id} failed: {type(error).__name__}.",
                expected=("rule completes without raising",),
                actual=type(error).__name__,
                evidence={"failure": "rule-exception", "exception": type(error).__name__},
            ),
        )
    if raw is None:
        return (
            Finding(
                rule_id=rule.rule_id,
                category=rule.category,
                severity=Severity.ERROR,
                message=f"Validation rule {rule.rule_id} returned no findings sequence.",
                expected=("sequence of Finding values",),
                actual="None",
                evidence={"failure": "rule-contract", "exception": "TypeError"},
            ),
        )
    try:
        findings = tuple(raw)
    except TypeError:
        return (
            Finding(
                rule_id=rule.rule_id,
                category=rule.category,
                severity=Severity.ERROR,
                message=f"Validation rule {rule.rule_id} returned a non-sequence result.",
                expected=("sequence of Finding values",),
                actual=type(raw).__name__,
                evidence={"failure": "rule-contract", "exception": "TypeError"},
            ),
        )
    if any(not isinstance(finding, Finding) for finding in findings):
        return (
            Finding(
                rule_id=rule.rule_id,
                category=rule.category,
                severity=Severity.ERROR,
                message=f"Validation rule {rule.rule_id} returned a non-Finding value.",
                expected=("sequence of Finding values",),
                actual="invalid finding value",
                evidence={"failure": "rule-contract", "exception": "TypeError"},
            ),
        )
    return tuple(sorted(findings, key=lambda item: item.sort_key()))


def _bound_rule_findings(
    rule: ValidationRule,
    findings: Sequence[Finding],
    context: ValidationContext,
) -> tuple[Finding, ...]:
    bounded: list[Finding] = []
    for finding in findings:
        limit = context.options.max_coordinates
        if len(finding.coordinates) > limit:
            kept = finding.coordinates[:limit]
            omitted = len(finding.coordinates) - len(kept)
            evidence: dict[str, Frozen] = {
                str(key): value for key, value in finding.evidence.items()
            }
            evidence["coordinates_omitted"] = omitted
            finding = replace(
                finding,
                coordinates=kept,
                total_occurrences=max(finding.total_occurrences, len(finding.coordinates)),
                evidence=evidence,
            )
        bounded.append(finding)
    ordered = tuple(sorted(bounded, key=lambda item: item.sort_key()))
    limit = context.options.max_findings_per_rule
    if len(ordered) <= limit:
        return ordered
    kept_findings = ordered[:limit]
    omitted_findings = ordered[limit:]
    severities = {finding.severity for finding in omitted_findings}
    if Severity.ERROR in severities:
        severity = Severity.ERROR
    elif Severity.WARNING in severities:
        severity = Severity.WARNING
    else:
        severity = Severity.INFO
    summary = Finding(
        rule_id=rule.rule_id,
        category=rule.category,
        severity=severity,
        message=(
            f"{len(omitted_findings)} additional finding(s) from {rule.rule_id} "
            f"omitted by the validation bound of {limit}."
        ),
        expected=(),
        actual=str(len(omitted_findings)),
        evidence={
            "failure": "finding-bound",
            "omitted": len(omitted_findings),
            "limit": limit,
            "rule_id": rule.rule_id,
        },
        inconclusive=any(finding.inconclusive for finding in omitted_findings),
        total_occurrences=len(omitted_findings),
    )
    return (*kept_findings, summary)


__all__ = [
    "validate_context",
    "validate_pattern",
    "validate_pattern_from_ir",
]
