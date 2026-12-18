"""Draft verification through the frozen P3 validation framework (P4 T4.5)."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, cast

from weave_domain.diagnostics import Severity, ValidationStatus
from weave_domain.registry import LoomProfile
from weave_patterns.artifact import PatternArtifact
from weave_validation import (
    DEFAULT_DRAFT_REGISTRY,
    RULE_SET_VERSION,
    SYSTEM_RULE_ID,
    RuleRegistry,
    RuleScope,
    ValidationConstraints,
    ValidationContext,
    ValidationOptions,
    ValidationReport,
    create_report,
    validate_context,
)

from weave_drafts.artifact import DraftArtifact
from weave_drafts.errors import DraftConfigError, DraftVerificationError

_VALIDATION_STATUS_VALID = ValidationStatus.VALID


def draft_context_document(draft: DraftArtifact) -> Mapping[str, Any]:
    """Return the JSON-shaped draft payload consumed by draft rules."""
    if not isinstance(draft, DraftArtifact):
        raise DraftConfigError("draft must be a DraftArtifact")
    return cast("Mapping[str, Any]", draft.to_document())


def _parent_hash_report(
    draft: DraftArtifact,
    pattern: PatternArtifact,
    *,
    registry: RuleRegistry,
    options: ValidationOptions,
    created_at: str | None,
) -> ValidationReport:
    from weave_validation.types import Finding, RuleCategory

    finding = Finding(
        rule_id=SYSTEM_RULE_ID,
        category=RuleCategory.SYSTEM,
        severity=Severity.ERROR,
        message=(
            "Draft pattern_hash does not match the source PatternArtifact hash; "
            "the draft cannot be verified against this pattern."
        ),
        expected=("draft.pattern_hash == pattern.artifact_hash()",),
        actual=draft.pattern_hash,
        evidence={
            "failure": "parent-hash-mismatch",
            "draft_pattern_hash": draft.pattern_hash,
            "pattern_hash": pattern.artifact_hash(),
        },
        suggested_action="Regenerate the draft from the intended pattern artifact.",
    )
    return create_report(
        artifact_hash=draft.artifact_hash(),
        scope=RuleScope.DRAFT,
        findings=(finding,),
        rule_set_version=RULE_SET_VERSION,
        rule_set_hash=registry.rule_set_hash(),
        boundary=options.boundary,
        constraints=ValidationConstraints(),
        options=options,
        rules_evaluated=(SYSTEM_RULE_ID,),
        created_at=created_at,
    )


def build_draft_context(
    draft: DraftArtifact,
    pattern: PatternArtifact,
    *,
    options: ValidationOptions | None = None,
) -> ValidationContext:
    """Build the immutable draft-scope validation context for a draft/pattern pair."""
    if not isinstance(draft, DraftArtifact):
        raise DraftConfigError("draft must be a DraftArtifact")
    if not isinstance(pattern, PatternArtifact):
        raise DraftConfigError("pattern must be a PatternArtifact")
    effective_options = options or ValidationOptions()
    if not isinstance(effective_options, ValidationOptions):
        raise DraftConfigError("options must be ValidationOptions or None")
    return ValidationContext.from_raw(
        pattern.matrix,
        pattern.declared_repeat,
        fundamental_repeat_value=pattern.fundamental_repeat,
        artifact_hash=draft.artifact_hash(),
        scope=RuleScope.DRAFT,
        draft=draft_context_document(draft),
        options=effective_options,
    )


def verify_draft(
    draft: DraftArtifact,
    pattern: PatternArtifact,
    *,
    registry: RuleRegistry = DEFAULT_DRAFT_REGISTRY,
    options: ValidationOptions | None = None,
    created_at: str | None = None,
) -> ValidationReport:
    """Verify a draft against its source pattern and profile.

    The report is a canonical P3 ``ValidationReport`` in the ``draft`` scope,
    linked to the draft artifact hash. A parent-hash mismatch returns an invalid
    report under ``VAL-SYS-001`` instead of raising or claiming validity.
    """
    if not isinstance(draft, DraftArtifact):
        raise DraftConfigError("draft must be a DraftArtifact")
    if not isinstance(pattern, PatternArtifact):
        raise DraftConfigError("pattern must be a PatternArtifact")
    if not isinstance(registry, RuleRegistry):
        raise DraftConfigError("registry must be a RuleRegistry")
    effective_options = options or ValidationOptions()
    if not isinstance(effective_options, ValidationOptions):
        raise DraftConfigError("options must be ValidationOptions or None")
    if draft.pattern_hash != pattern.artifact_hash():
        return _parent_hash_report(
            draft,
            pattern,
            registry=registry,
            options=effective_options,
            created_at=created_at,
        )
    context = build_draft_context(draft, pattern, options=effective_options)
    return validate_context(context, registry=registry, created_at=created_at)


def ensure_draft_valid(
    draft: DraftArtifact,
    pattern: PatternArtifact,
    *,
    registry: RuleRegistry = DEFAULT_DRAFT_REGISTRY,
    options: ValidationOptions | None = None,
    created_at: str | None = None,
) -> ValidationReport:
    """Verify a draft and raise when the result is not ``valid``."""
    report = verify_draft(
        draft,
        pattern,
        registry=registry,
        options=options,
        created_at=created_at,
    )
    if report.status != _VALIDATION_STATUS_VALID:
        raise DraftVerificationError(
            f"Draft verification failed with status {report.status.value!r} "
            f"({len(report.findings)} finding(s)).",
            report=report,
        )
    return report


def profile_payload(profile: LoomProfile) -> dict[str, object]:
    """Helper for callers constructing synthetic draft validation payloads."""
    if not isinstance(profile, LoomProfile):
        raise DraftConfigError("profile must be a LoomProfile")
    return profile.to_document()


__all__ = [
    "build_draft_context",
    "draft_context_document",
    "ensure_draft_valid",
    "profile_payload",
    "verify_draft",
]
