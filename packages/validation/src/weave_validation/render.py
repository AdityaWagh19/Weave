"""Deterministic human-readable rendering of validation reports (P3 T3.6)."""

from __future__ import annotations

from weave_domain.canonical import canonical_json

from weave_validation.report import ValidationReport
from weave_validation.types import Finding


def _render_finding(finding: Finding) -> list[str]:
    lines = [
        f"[{finding.severity.value.upper()}] {finding.rule_id}: {finding.message}",
        f"  category: {finding.category.value}",
    ]
    if finding.expected:
        lines.append("  expected: " + "; ".join(finding.expected))
    if finding.actual is not None:
        lines.append(f"  actual: {finding.actual}")
    if finding.coordinates:
        coordinates = ", ".join(
            f"(pick={item.pick}, end={item.end})" for item in finding.coordinates
        )
        suffix = ""
        if finding.total_occurrences > len(finding.coordinates):
            suffix = (
                f" (showing {len(finding.coordinates)} of "
                f"{finding.total_occurrences})"
            )
        lines.append(f"  coordinates: {coordinates}{suffix}")
    if finding.span is not None:
        start = finding.span.start
        end = finding.span.end
        lines.append(
            f"  span: (pick={start.pick}, end={start.end}) -> "
            f"(pick={end.pick}, end={end.end})"
        )
    if finding.boundary_crossing:
        lines.append("  boundary_crossing: true")
    if finding.inconclusive:
        lines.append("  inconclusive: true")
    if finding.evidence:
        lines.append(f"  evidence: {canonical_json(finding.to_document()['evidence'])}")
    if finding.suggested_action is not None:
        lines.append(f"  suggested_action: {finding.suggested_action}")
    return lines


def render_human_summary(report: ValidationReport) -> str:
    """Render a report as stable plain text for people and CLI output."""
    summary = report.summary
    lines = [
        f"WEAVE validation report {report.report_id}",
        f"Status: {report.status.value}",
        f"Scope: {report.scope.value}",
        f"Artifact: {report.artifact_hash}",
        f"Report hash: {report.report_hash()}",
        f"Validator: {report.validator_version}",
        f"Rule set: {report.rule_set_version} ({report.rule_set_hash})",
        f"Boundary: {report.boundary.value}",
        (
            "Summary: "
            f"errors={summary.errors}, warnings={summary.warnings}, "
            f"info={summary.info}, inconclusive={summary.inconclusive}, "
            f"total={summary.total}"
        ),
    ]
    if report.rules_evaluated:
        lines.append("Rules evaluated: " + ", ".join(report.rules_evaluated))
    else:
        lines.append("Rules evaluated: (none)")
    if report.created_at is not None:
        lines.append(f"Created at: {report.created_at}")
    if report.findings:
        lines.append("Findings:")
        for finding in report.findings:
            lines.extend(_render_finding(finding))
    else:
        lines.append("Findings: (none)")
    if report.status.value == "inconclusive" and not report.findings:
        lines.append(
            "No error was recorded, but the evaluated rule set did not "
            "establish the requested properties."
        )
    return "\n".join(lines) + "\n"
