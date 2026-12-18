"""Immutable, hash-linked validation reports (P3 T3.6)."""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from weave_domain.canonical import canonical_json, sha256_hex
from weave_domain.diagnostics import ValidationStatus
from weave_domain.floats import Boundary

from weave_validation.errors import ValidationConfigError, ValidationReportError
from weave_validation.types import (
    VALIDATION_SCHEMA_VERSION,
    VALIDATOR_VERSION,
    Finding,
    RuleScope,
    ValidationConstraints,
    ValidationOptions,
    ValidationSummary,
    aggregate_status,
    is_rule_id,
)

_REPORT_ID_RE = re.compile(r"^val_[0-9a-f]{24}$")
_HASH_RE = re.compile(r"^[0-9a-f]{64}$")


def _identity_document(
    *,
    schema_version: str,
    artifact_hash: str,
    scope: RuleScope,
    status: ValidationStatus,
    findings: Sequence[Finding],
    validator_version: str,
    rule_set_version: str,
    rule_set_hash: str,
    boundary: Boundary,
    constraints: ValidationConstraints,
    options: ValidationOptions,
    rules_evaluated: Sequence[str],
) -> dict[str, Any]:
    summary = ValidationSummary.from_findings(findings)
    return {
        "artifact_type": "validation_report",
        "schema_version": schema_version,
        "artifact_hash": artifact_hash,
        "scope": scope.value,
        "status": status.value,
        "summary": summary.to_document(),
        "findings": [finding.to_document() for finding in findings],
        "validator_version": validator_version,
        "rule_set_version": rule_set_version,
        "rule_set_hash": rule_set_hash,
        "boundary": boundary.value,
        "constraints": constraints.to_document(),
        "options": options.to_document(),
        "rules_evaluated": list(rules_evaluated),
    }


def _report_id(identity: Mapping[str, Any]) -> str:
    return "val_" + sha256_hex(identity)[:24]


@dataclass(frozen=True, slots=True)
class ValidationReport:
    """Canonical report linked to the exact validated artifact hash."""

    report_id: str
    artifact_hash: str
    scope: RuleScope
    status: ValidationStatus
    findings: tuple[Finding, ...]
    validator_version: str
    rule_set_version: str
    rule_set_hash: str
    boundary: Boundary
    constraints: ValidationConstraints
    options: ValidationOptions
    rules_evaluated: tuple[str, ...]
    schema_version: str = VALIDATION_SCHEMA_VERSION
    created_at: str | None = None

    def __post_init__(self) -> None:
        if self.schema_version != VALIDATION_SCHEMA_VERSION:
            raise ValidationReportError(
                f"unsupported validation report schema version {self.schema_version!r}; "
                f"expected {VALIDATION_SCHEMA_VERSION!r}"
            )
        if not isinstance(self.report_id, str) or not _REPORT_ID_RE.fullmatch(self.report_id):
            raise ValidationReportError("report_id is not a valid stable report identifier")
        if not isinstance(self.artifact_hash, str) or not _HASH_RE.fullmatch(
            self.artifact_hash
        ):
            raise ValidationReportError("artifact_hash must be a lowercase SHA-256 hex digest")
        if isinstance(self.scope, str) and not isinstance(self.scope, RuleScope):
            try:
                object.__setattr__(self, "scope", RuleScope(self.scope))
            except ValueError as error:
                raise ValidationReportError(f"unsupported report scope {self.scope!r}") from error
        if not isinstance(self.scope, RuleScope):
            raise ValidationReportError("scope must be a RuleScope")
        if not isinstance(self.status, ValidationStatus):
            raise ValidationReportError("status must be a ValidationStatus")
        if isinstance(self.findings, (str, bytes)):
            raise ValidationReportError("findings must be a sequence of Finding")
        findings = tuple(self.findings)
        if any(not isinstance(finding, Finding) for finding in findings):
            raise ValidationReportError("findings must contain Finding values")
        findings = tuple(sorted(findings, key=lambda item: item.sort_key()))
        object.__setattr__(self, "findings", findings)

        for name in ("validator_version", "rule_set_version"):
            value = getattr(self, name)
            if not isinstance(value, str) or not value:
                raise ValidationReportError(f"{name} must be a non-empty string")
        if not isinstance(self.rule_set_hash, str) or not _HASH_RE.fullmatch(
            self.rule_set_hash
        ):
            raise ValidationReportError(
                "rule_set_hash must be a lowercase SHA-256 hex digest"
            )
        if isinstance(self.boundary, str) and not isinstance(self.boundary, Boundary):
            try:
                object.__setattr__(self, "boundary", Boundary(self.boundary))
            except ValueError as error:
                raise ValidationReportError(
                    f"unsupported report boundary {self.boundary!r}"
                ) from error
        if not isinstance(self.boundary, Boundary):
            raise ValidationReportError("boundary must be a Boundary")
        if not isinstance(self.constraints, ValidationConstraints):
            raise ValidationReportError("constraints must be ValidationConstraints")
        if not isinstance(self.options, ValidationOptions):
            raise ValidationReportError("options must be ValidationOptions")
        if isinstance(self.rules_evaluated, (str, bytes)):
            raise ValidationReportError("rules_evaluated must be a sequence of rule IDs")
        evaluated = tuple(self.rules_evaluated)
        if any(not is_rule_id(rule_id) for rule_id in evaluated):
            raise ValidationReportError("rules_evaluated contains an invalid rule ID")
        if len(set(evaluated)) != len(evaluated):
            raise ValidationReportError("rules_evaluated contains duplicate rule IDs")
        evaluated = tuple(sorted(evaluated))
        object.__setattr__(self, "rules_evaluated", evaluated)
        if self.created_at is not None and not isinstance(self.created_at, str):
            raise ValidationReportError("created_at must be a string or None")

        expected_status = aggregate_status(findings, evaluated)
        if self.status != expected_status:
            raise ValidationReportError(
                f"report status {self.status.value!r} does not match the findings "
                f"({expected_status.value!r})"
            )
        expected_id = _report_id(self.hashed_document())
        if self.report_id != expected_id:
            raise ValidationReportError(
                f"report_id {self.report_id!r} does not match the report identity "
                f"({expected_id!r})"
            )

    @property
    def summary(self) -> ValidationSummary:
        return ValidationSummary.from_findings(self.findings)

    @property
    def ok(self) -> bool:
        return self.status == ValidationStatus.VALID

    @property
    def rule_ids_fired(self) -> tuple[str, ...]:
        return tuple(sorted({finding.rule_id for finding in self.findings}))

    def hashed_document(self) -> dict[str, Any]:
        return _identity_document(
            schema_version=self.schema_version,
            artifact_hash=self.artifact_hash,
            scope=self.scope,
            status=self.status,
            findings=self.findings,
            validator_version=self.validator_version,
            rule_set_version=self.rule_set_version,
            rule_set_hash=self.rule_set_hash,
            boundary=self.boundary,
            constraints=self.constraints,
            options=self.options,
            rules_evaluated=self.rules_evaluated,
        )

    def report_hash(self) -> str:
        return sha256_hex(self.hashed_document())

    def to_document(self) -> dict[str, Any]:
        document = self.hashed_document()
        document["report_id"] = self.report_id
        document["report_hash"] = self.report_hash()
        document["created_at"] = self.created_at
        return document

    def canonical_json(self) -> str:
        return canonical_json(self.to_document())

    def human_summary(self) -> str:
        """Return the deterministic human-readable report rendering."""
        from weave_validation.render import render_human_summary

        return render_human_summary(self)

    def verify(self) -> bool:
        try:
            ValidationReport(
                report_id=self.report_id,
                artifact_hash=self.artifact_hash,
                scope=self.scope,
                status=self.status,
                findings=self.findings,
                validator_version=self.validator_version,
                rule_set_version=self.rule_set_version,
                rule_set_hash=self.rule_set_hash,
                boundary=self.boundary,
                constraints=self.constraints,
                options=self.options,
                rules_evaluated=self.rules_evaluated,
                schema_version=self.schema_version,
                created_at=self.created_at,
            )
        except ValidationReportError:
            return False
        return True

    @classmethod
    def from_document(cls, document: Mapping[str, Any]) -> ValidationReport:
        if not isinstance(document, Mapping):
            raise ValidationReportError("validation report document must be an object")
        unknown = set(document) - _REPORT_FIELDS
        if unknown:
            raise ValidationReportError(
                "unknown validation report field(s): "
                + ", ".join(sorted(str(key) for key in unknown))
            )
        try:
            artifact_type = document.get("artifact_type", "validation_report")
            if artifact_type != "validation_report":
                raise ValidationReportError(
                    f"unsupported artifact_type {artifact_type!r}"
                )
            schema_version = _require_string(
                document.get("schema_version", VALIDATION_SCHEMA_VERSION),
                "schema_version",
            )
            findings_doc = document.get("findings", [])
            if not isinstance(findings_doc, list):
                raise ValidationReportError("findings must be a list")
            findings = tuple(Finding.from_document(item) for item in findings_doc)
            rules_doc = document.get("rules_evaluated", [])
            if not isinstance(rules_doc, list) or any(
                not isinstance(item, str) for item in rules_doc
            ):
                raise ValidationReportError("rules_evaluated must be a list of strings")
            raw_scope = document.get("scope", "pattern")
            raw_status = document.get("status")
            report = cls(
                report_id=_require_string(document.get("report_id"), "report_id"),
                artifact_hash=_require_string(document.get("artifact_hash"), "artifact_hash"),
                scope=RuleScope(_require_string(raw_scope, "scope")),
                status=ValidationStatus(_require_string(raw_status, "status")),
                findings=findings,
                validator_version=_require_string(
                    document.get("validator_version"), "validator_version"
                ),
                rule_set_version=_require_string(
                    document.get("rule_set_version"), "rule_set_version"
                ),
                rule_set_hash=_require_string(
                    document.get("rule_set_hash"), "rule_set_hash"
                ),
                boundary=Boundary(
                    _require_string(document.get("boundary", "both"), "boundary")
                ),
                constraints=ValidationConstraints.from_document(
                    document.get("constraints", {})
                ),
                options=ValidationOptions.from_document(document.get("options", {})),
                rules_evaluated=tuple(rules_doc),
                schema_version=schema_version,
                created_at=_optional_string(document.get("created_at"), "created_at"),
            )
        except ValidationReportError:
            raise
        except (ValidationConfigError, ValueError, TypeError) as error:
            raise ValidationReportError(f"malformed validation report: {error}") from error
        recorded_hash = document.get("report_hash")
        if not isinstance(recorded_hash, str) or not _HASH_RE.fullmatch(recorded_hash):
            raise ValidationReportError("report_hash must be a lowercase SHA-256 hex digest")
        if report.report_hash() != recorded_hash:
            raise ValidationReportError("recorded report_hash does not match the report")
        summary_doc = document.get("summary")
        if summary_doc is not None:
            if not isinstance(summary_doc, Mapping):
                raise ValidationReportError("summary must be an object")
            if dict(summary_doc) != report.summary.to_document():
                raise ValidationReportError("recorded summary does not match findings")
        return report


_REPORT_FIELDS = frozenset(
    {
        "artifact_type",
        "schema_version",
        "report_id",
        "report_hash",
        "artifact_hash",
        "scope",
        "status",
        "summary",
        "findings",
        "validator_version",
        "rule_set_version",
        "rule_set_hash",
        "boundary",
        "constraints",
        "options",
        "rules_evaluated",
        "created_at",
    }
)


def create_report(
    *,
    artifact_hash: str,
    scope: RuleScope,
    findings: Sequence[Finding],
    validator_version: str = VALIDATOR_VERSION,
    rule_set_version: str,
    rule_set_hash: str,
    boundary: Boundary,
    constraints: ValidationConstraints,
    options: ValidationOptions,
    rules_evaluated: Sequence[str],
    schema_version: str = VALIDATION_SCHEMA_VERSION,
    created_at: str | None = None,
) -> ValidationReport:
    """Build a report with its deterministic ID and status aggregation."""
    ordered_findings = tuple(sorted(findings, key=lambda item: item.sort_key()))
    ordered_rules = tuple(sorted(set(rules_evaluated)))
    status = aggregate_status(ordered_findings, ordered_rules)
    identity = _identity_document(
        schema_version=schema_version,
        artifact_hash=artifact_hash,
        scope=scope,
        status=status,
        findings=ordered_findings,
        validator_version=validator_version,
        rule_set_version=rule_set_version,
        rule_set_hash=rule_set_hash,
        boundary=boundary,
        constraints=constraints,
        options=options,
        rules_evaluated=ordered_rules,
    )
    return ValidationReport(
        report_id=_report_id(identity),
        artifact_hash=artifact_hash,
        scope=scope,
        status=status,
        findings=ordered_findings,
        validator_version=validator_version,
        rule_set_version=rule_set_version,
        rule_set_hash=rule_set_hash,
        boundary=boundary,
        constraints=constraints,
        options=options,
        rules_evaluated=ordered_rules,
        schema_version=schema_version,
        created_at=created_at,
    )


def _require_string(value: object, name: str) -> str:
    if not isinstance(value, str):
        raise ValidationReportError(f"{name} must be a string")
    return value


def _optional_string(value: object, name: str) -> str | None:
    if value is None:
        return None
    if not isinstance(value, str):
        raise ValidationReportError(f"{name} must be a string or null")
    return value
