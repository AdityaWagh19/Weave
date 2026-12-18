"""Concrete draft/loom validation rules VAL-DRF-001..005, VAL-LOOM-001..004.

The rules consume the frozen draft payload documented in
``validation-and-drafting.md``: a JSON-shaped mapping stored on
``ValidationContext.draft`` together with the source pattern matrix. They are
defensive by construction: missing or malformed fields produce findings, never
exceptions, so a failed verification cannot be reported as valid.
"""

from __future__ import annotations

import itertools
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from types import MappingProxyType

from weave_domain.diagnostics import Severity

from weave_validation.rules._draft_util import (
    Reconstruction,
    draft_document,
    empty_lift_picks,
    lift_plan_from_draft,
    profile_from_draft,
    reconstruct,
    resolved_lift_plan,
    shaft_count_from_draft,
    threading_from_draft,
    tie_up_from_draft,
    tie_up_value,
    treadle_count_from_draft,
    treadle_realization_used,
    treadling_from_draft,
)
from weave_validation.types import (
    Coordinate,
    Finding,
    Frozen,
    RuleCategory,
    RuleScope,
    ValidationContext,
    freeze_evidence,
)


def _empty_parameters() -> Mapping[str, Frozen]:
    return MappingProxyType({})


def _finding(
    *,
    rule_id: str,
    category: RuleCategory,
    message: str,
    expected: tuple[str, ...] = (),
    actual: str | None = None,
    coordinates: tuple[Coordinate, ...] = (),
    evidence: Mapping[str, object] | None = None,
    total_occurrences: int = 1,
    suggested_action: str | None = None,
) -> Finding:
    return Finding(
        rule_id=rule_id,
        category=category,
        severity=Severity.ERROR,
        message=message,
        expected=expected,
        actual=actual,
        coordinates=coordinates,
        evidence=freeze_evidence(evidence or {}),
        total_occurrences=max(1, total_occurrences),
        suggested_action=suggested_action,
    )


def _sample[T](values: Sequence[T], limit: int) -> list[T]:
    return list(values[:limit])


def _missing_draft(rule_id: str, category: RuleCategory) -> Finding:
    return _finding(
        rule_id=rule_id,
        category=category,
        message="Draft validation requires a draft payload.",
        expected=("draft payload",),
        actual="missing",
        evidence={"failure": "missing-draft"},
    )


def _canonical_set(shafts: Sequence[int]) -> tuple[int, ...]:
    return tuple(sorted(set(shafts)))


@dataclass(frozen=True, slots=True)
class DraftShaftReferenceRule:
    """VAL-DRF-001: every shaft reference exists."""

    rule_id: str = "VAL-DRF-001"
    category: RuleCategory = RuleCategory.DRAFT
    scope: RuleScope = RuleScope.DRAFT
    severity: Severity = Severity.ERROR
    parameters: Mapping[str, Frozen] = field(default_factory=_empty_parameters)

    def evaluate(self, context: ValidationContext) -> tuple[Finding, ...]:
        draft = draft_document(context)
        if draft is None:
            return (_missing_draft(self.rule_id, self.category),)
        findings: list[Finding] = []
        limit = context.options.max_coordinates
        threading, _ = threading_from_draft(draft)
        plan, _ = lift_plan_from_draft(draft)
        tie_up_raw = draft.get("tie_up")
        tie_up = tie_up_value(tie_up_raw) if tie_up_raw is not None else None
        shaft_count, shaft_error = shaft_count_from_draft(
            draft, threading, plan, tie_up
        )
        if "shaft_count" in draft and draft["shaft_count"] is not None and shaft_error:
            findings.append(
                _finding(
                    rule_id=self.rule_id,
                    category=self.category,
                    message=(shaft_error or "unknown error") + ".",
                    expected=("positive integer shaft_count",),
                    actual="invalid",
                    evidence={"failure": "invalid-shaft-count"},
                )
            )
        if shaft_count is None:
            return tuple(findings)
        expected = (f"shaft IDs within 1..{shaft_count}",)
        if threading is not None:
            invalid = [
                {"end": end, "shaft": shaft}
                for end, shaft in enumerate(threading)
                if shaft < 1 or shaft > shaft_count
            ]
            if invalid:
                findings.append(
                    _finding(
                        rule_id=self.rule_id,
                        category=self.category,
                        message=(
                            "Threading references shaft ID(s) outside the draft "
                            f"shaft range 1..{shaft_count}."
                        ),
                        expected=expected,
                        actual=f"{len(invalid)} invalid threading reference(s)",
                        evidence={
                            "section": "threading",
                            "shaft_count": shaft_count,
                            "invalid": _sample(invalid, limit),
                            "invalid_count": len(invalid),
                            "omitted_coordinates": max(0, len(invalid) - limit),
                        },
                        total_occurrences=len(invalid),
                    )
                )
        if plan is not None:
            invalid = [
                {"pick": pick, "shaft": shaft}
                for pick, shafts in enumerate(plan)
                for shaft in shafts
                if shaft < 1 or shaft > shaft_count
            ]
            if invalid:
                findings.append(
                    _finding(
                        rule_id=self.rule_id,
                        category=self.category,
                        message=(
                            "Lift plan references shaft ID(s) outside the draft "
                            f"shaft range 1..{shaft_count}."
                        ),
                        expected=expected,
                        actual=f"{len(invalid)} invalid lift reference(s)",
                        evidence={
                            "section": "lift_plan",
                            "shaft_count": shaft_count,
                            "invalid": _sample(invalid, limit),
                            "invalid_count": len(invalid),
                            "omitted_coordinates": max(0, len(invalid) - limit),
                        },
                        total_occurrences=len(invalid),
                    )
                )
        if tie_up is not None:
            invalid = [
                {"treadle": treadle, "shaft": shaft}
                for treadle, shafts in sorted(tie_up.items())
                for shaft in shafts
                if shaft < 1 or shaft > shaft_count
            ]
            if invalid:
                findings.append(
                    _finding(
                        rule_id=self.rule_id,
                        category=self.category,
                        message=(
                            "Tie-up references shaft ID(s) outside the draft "
                            f"shaft range 1..{shaft_count}."
                        ),
                        expected=expected,
                        actual=f"{len(invalid)} invalid tie-up reference(s)",
                        evidence={
                            "section": "tie_up",
                            "shaft_count": shaft_count,
                            "invalid": _sample(invalid, limit),
                            "invalid_count": len(invalid),
                            "omitted_coordinates": max(0, len(invalid) - limit),
                        },
                        total_occurrences=len(invalid),
                    )
                )
        return tuple(findings)


@dataclass(frozen=True, slots=True)
class DraftTreadleReferenceRule:
    """VAL-DRF-002: every treadle reference exists."""

    rule_id: str = "VAL-DRF-002"
    category: RuleCategory = RuleCategory.DRAFT
    scope: RuleScope = RuleScope.DRAFT
    severity: Severity = Severity.ERROR
    parameters: Mapping[str, Frozen] = field(default_factory=_empty_parameters)

    def evaluate(self, context: ValidationContext) -> tuple[Finding, ...]:
        draft = draft_document(context)
        if draft is None:
            return (_missing_draft(self.rule_id, self.category),)
        tie_up_present = draft.get("tie_up") is not None
        treadling_present = draft.get("treadling") is not None
        if not tie_up_present and not treadling_present:
            return ()
        findings: list[Finding] = []
        limit = context.options.max_coordinates
        if tie_up_present != treadling_present:
            findings.append(
                _finding(
                    rule_id=self.rule_id,
                    category=self.category,
                    message="Tie-up and treadling must be provided together.",
                    expected=("both tie_up and treadling, or neither",),
                    actual=(
                        "tie_up only" if tie_up_present else "treadling only"
                    ),
                    evidence={"failure": "incomplete-treadle-realization"},
                )
            )
            return tuple(findings)
        tie_up, tie_up_error = tie_up_from_draft(draft)
        if tie_up is None:
            findings.append(
                _finding(
                    rule_id=self.rule_id,
                    category=self.category,
                    message=(tie_up_error or "unknown error") + ".",
                    expected=("canonical tie-up mapping",),
                    actual="malformed",
                    evidence={"failure": "malformed-tie-up"},
                )
            )
            return tuple(findings)
        treadling, treadling_error = treadling_from_draft(draft)
        if treadling is None:
            findings.append(
                _finding(
                    rule_id=self.rule_id,
                    category=self.category,
                    message=(treadling_error or "unknown error") + ".",
                    expected=("sequence of treadle IDs",),
                    actual="malformed",
                    evidence={"failure": "malformed-treadling"},
                )
            )
            return tuple(findings)
        if not tie_up:
            findings.append(
                _finding(
                    rule_id=self.rule_id,
                    category=self.category,
                    message="Treadle realization requires at least one tie-up treadle.",
                    expected=("tie_up with at least one treadle",),
                    actual="empty",
                    evidence={"failure": "empty-tie-up"},
                )
            )
            return tuple(findings)
        ids = sorted(tie_up)
        expected_ids = list(range(1, len(ids) + 1))
        if ids != expected_ids:
            findings.append(
                _finding(
                    rule_id=self.rule_id,
                    category=self.category,
                    message="Tie-up treadle IDs must be contiguous 1..treadle_count.",
                    expected=("contiguous 1-based treadle IDs",),
                    actual="non-contiguous",
                    evidence={
                        "treadle_ids": _sample(ids, limit),
                        "treadle_count": len(ids),
                    },
                )
            )
        unknown = [
            {"pick": pick, "treadle": treadle}
            for pick, treadle in enumerate(treadling)
            if treadle not in tie_up
        ]
        if unknown:
            findings.append(
                _finding(
                    rule_id=self.rule_id,
                    category=self.category,
                    message="Treadling references unknown treadle ID(s).",
                    expected=(
                        "treadle IDs present in tie_up: "
                        + ", ".join(str(item) for item in ids),
                    ),
                    actual=f"{len(unknown)} unknown reference(s)",
                    evidence={
                        "invalid": _sample(unknown, limit),
                        "invalid_count": len(unknown),
                        "omitted_coordinates": max(0, len(unknown) - limit),
                    },
                    total_occurrences=len(unknown),
                )
            )
        unused = sorted(set(tie_up) - set(treadling))
        if unused:
            findings.append(
                _finding(
                    rule_id=self.rule_id,
                    category=self.category,
                    message="Tie-up contains treadle(s) not used by the treadling.",
                    expected=("every tie-up treadle referenced by the treadling",),
                    actual=f"{len(unused)} unused treadle(s)",
                    evidence={"unused_treadles": _sample(unused, limit)},
                    total_occurrences=len(unused),
                )
            )
        return tuple(findings)


@dataclass(frozen=True, slots=True)
class DraftThreadingRule:
    """VAL-DRF-003: every warp end has exactly one threading."""

    rule_id: str = "VAL-DRF-003"
    category: RuleCategory = RuleCategory.DRAFT
    scope: RuleScope = RuleScope.DRAFT
    severity: Severity = Severity.ERROR
    parameters: Mapping[str, Frozen] = field(default_factory=_empty_parameters)

    def evaluate(self, context: ValidationContext) -> tuple[Finding, ...]:
        draft = draft_document(context)
        if draft is None:
            return (_missing_draft(self.rule_id, self.category),)
        threading, error = threading_from_draft(draft)
        if threading is None:
            return (
                _finding(
                    rule_id=self.rule_id,
                    category=self.category,
                    message=(error or "unknown error") + ".",
                    expected=("one threading entry per warp end",),
                    actual="malformed",
                    evidence={"failure": "malformed-threading"},
                ),
            )
        columns = context.matrix.columns
        if len(threading) == columns:
            return ()
        limit = context.options.max_coordinates
        missing = list(range(len(threading), columns)) if len(threading) < columns else []
        extra = (
            list(range(columns, len(threading))) if len(threading) > columns else []
        )
        return (
            _finding(
                rule_id=self.rule_id,
                category=self.category,
                message=(
                    "Threading must contain exactly one shaft assignment per warp "
                    f"end; expected {columns}, found {len(threading)}."
                ),
                expected=(f"exactly {columns} threading entries",),
                actual=f"{len(threading)} entries",
                evidence={
                    "columns": columns,
                    "threading_entries": len(threading),
                    "missing_ends": _sample(missing, limit),
                    "missing_count": len(missing),
                    "extra_ends": _sample(extra, limit),
                    "extra_count": len(extra),
                },
                total_occurrences=max(1, len(missing) + len(extra)),
            ),
        )


@dataclass(frozen=True, slots=True)
class DraftLiftSetRule:
    """VAL-DRF-004: every pick resolves to a legal lift set."""

    rule_id: str = "VAL-DRF-004"
    category: RuleCategory = RuleCategory.DRAFT
    scope: RuleScope = RuleScope.DRAFT
    severity: Severity = Severity.ERROR
    parameters: Mapping[str, Frozen] = field(default_factory=_empty_parameters)

    def evaluate(self, context: ValidationContext) -> tuple[Finding, ...]:
        draft = draft_document(context)
        if draft is None:
            return (_missing_draft(self.rule_id, self.category),)
        plan, plan_error = lift_plan_from_draft(draft)
        if plan is None:
            return (
                _finding(
                    rule_id=self.rule_id,
                    category=self.category,
                    message=(plan_error or "unknown error") + ".",
                    expected=("one legal lift set per pick",),
                    actual="malformed",
                    evidence={"failure": "malformed-lift-plan"},
                ),
            )
        findings: list[Finding] = []
        limit = context.options.max_coordinates
        rows = context.matrix.rows
        if len(plan) != rows:
            missing = list(range(len(plan), rows)) if len(plan) < rows else []
            extra = list(range(rows, len(plan))) if len(plan) > rows else []
            findings.append(
                _finding(
                    rule_id=self.rule_id,
                    category=self.category,
                    message=(
                        "Lift plan must contain exactly one lift set per pick; "
                        f"expected {rows}, found {len(plan)}."
                    ),
                    expected=(f"exactly {rows} lift sets",),
                    actual=f"{len(plan)} lift sets",
                    evidence={
                        "rows": rows,
                        "lift_sets": len(plan),
                        "missing_picks": _sample(missing, limit),
                        "missing_count": len(missing),
                        "extra_picks": _sample(extra, limit),
                        "extra_count": len(extra),
                    },
                    total_occurrences=max(1, len(missing) + len(extra)),
                )
            )
        non_canonical = [
            {"pick": pick, "shafts": list(shafts)}
            for pick, shafts in enumerate(plan)
            if len(set(shafts)) != len(shafts)
            or any(right <= left for left, right in itertools.pairwise(shafts))
        ]
        if non_canonical:
            findings.append(
                _finding(
                    rule_id=self.rule_id,
                    category=self.category,
                    message=(
                        "Lift sets must contain unique shaft IDs in ascending "
                        "canonical order."
                    ),
                    expected=("unique ascending shaft IDs per lift set",),
                    actual=f"{len(non_canonical)} non-canonical lift set(s)",
                    evidence={
                        "picks": _sample(non_canonical, limit),
                        "invalid_count": len(non_canonical),
                        "omitted_coordinates": max(
                            0, len(non_canonical) - limit
                        ),
                    },
                    total_occurrences=len(non_canonical),
                )
            )
        profile, profile_error = profile_from_draft(draft)
        supports_empty = (
            profile.supports_empty_lift_sets if profile is not None else False
        )
        empty_picks = empty_lift_picks(plan)
        if empty_picks and not supports_empty:
            findings.append(
                _finding(
                    rule_id=self.rule_id,
                    category=self.category,
                    message=(
                        "Lift plan contains empty lift set(s), but the profile "
                        "does not support empty lifts."
                    ),
                    expected=("every pick raises at least one shaft",),
                    actual=f"{len(empty_picks)} empty lift pick(s)",
                    evidence={
                        "picks": _sample(list(empty_picks), limit),
                        "empty_pick_count": len(empty_picks),
                        "profile_error": profile_error,
                    },
                    total_occurrences=len(empty_picks),
                )
            )
        tie_present = draft.get("tie_up") is not None
        treadling_present = draft.get("treadling") is not None
        if tie_present != treadling_present:
            findings.append(
                _finding(
                    rule_id=self.rule_id,
                    category=self.category,
                    message=(
                        "Treadle realization is incomplete; tie_up and treadling "
                        "must be provided together."
                    ),
                    expected=("both tie_up and treadling, or neither",),
                    actual="tie_up only" if tie_present else "treadling only",
                    evidence={"failure": "incomplete-treadle-realization"},
                )
            )
        elif tie_present and treadling_present:
            tie_up, tie_error = tie_up_from_draft(draft)
            treadling, treadling_error = treadling_from_draft(draft)
            if tie_up is None or treadling is None:
                findings.append(
                    _finding(
                        rule_id=self.rule_id,
                        category=self.category,
                        message="Treadle realization cannot be resolved.",
                        expected=("valid tie_up and treadling",),
                        actual="malformed",
                        evidence={
                            "failure": "malformed-treadle-realization",
                            "tie_up_error": tie_error,
                            "treadling_error": treadling_error,
                        },
                    )
                )
            else:
                if len(treadling) != rows:
                    findings.append(
                        _finding(
                            rule_id=self.rule_id,
                            category=self.category,
                            message=(
                                "Treadling must contain exactly one treadle per "
                                f"pick; expected {rows}, found {len(treadling)}."
                            ),
                            expected=(f"exactly {rows} treadling entries",),
                            actual=f"{len(treadling)} entries",
                            evidence={
                                "rows": rows,
                                "treadling_entries": len(treadling),
                            },
                        )
                    )
                unknown = [
                    {"pick": pick, "treadle": treadle}
                    for pick, treadle in enumerate(treadling)
                    if treadle not in tie_up
                ]
                if unknown:
                    findings.append(
                        _finding(
                            rule_id=self.rule_id,
                            category=self.category,
                            message="Treadling references unknown treadle ID(s).",
                            expected=("treadle IDs present in tie_up",),
                            actual=f"{len(unknown)} unknown reference(s)",
                            evidence={
                                "invalid": _sample(unknown, limit),
                                "invalid_count": len(unknown),
                            },
                            total_occurrences=len(unknown),
                        )
                    )
                mismatches: list[dict[str, object]] = []
                for pick in range(min(len(plan), len(treadling))):
                    treadle = treadling[pick]
                    if treadle not in tie_up:
                        continue
                    if _canonical_set(tie_up[treadle]) != _canonical_set(plan[pick]):
                        mismatches.append(
                            {
                                "pick": pick,
                                "treadle": treadle,
                                "lift_plan": list(plan[pick]),
                                "tie_up": list(tie_up[treadle]),
                            }
                        )
                if mismatches:
                    findings.append(
                        _finding(
                            rule_id=self.rule_id,
                            category=self.category,
                            message=(
                                "Treadle realization does not reproduce the "
                                "canonical lift plan."
                            ),
                            expected=("lift_plan[pick] == tie_up[treadling[pick]]",),
                            actual=f"{len(mismatches)} mismatching pick(s)",
                            evidence={
                                "picks": _sample(mismatches, limit),
                                "mismatch_count": len(mismatches),
                                "omitted_coordinates": max(
                                    0, len(mismatches) - limit
                                ),
                            },
                            total_occurrences=len(mismatches),
                        )
                    )
        return tuple(findings)


@dataclass(frozen=True, slots=True)
class DraftReconstructionRule:
    """VAL-DRF-005: reconstructed matrix equals the source pattern matrix."""

    rule_id: str = "VAL-DRF-005"
    category: RuleCategory = RuleCategory.DRAFT
    scope: RuleScope = RuleScope.DRAFT
    severity: Severity = Severity.ERROR
    parameters: Mapping[str, Frozen] = field(default_factory=_empty_parameters)

    def evaluate(self, context: ValidationContext) -> tuple[Finding, ...]:
        draft = draft_document(context)
        if draft is None:
            return (_missing_draft(self.rule_id, self.category),)
        threading, threading_error = threading_from_draft(draft)
        if threading is None:
            return (
                _finding(
                    rule_id=self.rule_id,
                    category=self.category,
                    message=(threading_error or "unknown error") + ".",
                    expected=("one threading entry per warp end",),
                    actual="malformed",
                    evidence={"failure": "malformed-threading"},
                ),
            )
        resolved, resolved_error = resolved_lift_plan(draft, context.matrix.rows)
        if resolved is None:
            return (
                _finding(
                    rule_id=self.rule_id,
                    category=self.category,
                    message="Cannot derive a lift plan for reconstruction: "
                    + (resolved_error or "unknown error")
                    + ".",
                    expected=("valid direct lift plan or treadle realization",),
                    actual="unresolvable",
                    evidence={
                        "failure": "unresolvable-lift-plan",
                        "detail": resolved_error,
                    },
                ),
            )
        columns = context.matrix.columns
        rows = context.matrix.rows
        if len(threading) != columns:
            return (
                _finding(
                    rule_id=self.rule_id,
                    category=self.category,
                    message=(
                        "Cannot reconstruct: threading does not cover every warp "
                        f"end (expected {columns}, found {len(threading)})."
                    ),
                    expected=(f"exactly {columns} threading entries",),
                    actual=f"{len(threading)} entries",
                    evidence={"failure": "threading-dimension-mismatch"},
                ),
            )
        if len(resolved.plan) != rows:
            return (
                _finding(
                    rule_id=self.rule_id,
                    category=self.category,
                    message=(
                        "Cannot reconstruct: lift plan does not cover every pick "
                        f"(expected {rows}, found {len(resolved.plan)})."
                    ),
                    expected=(f"exactly {rows} lift sets",),
                    actual=f"{len(resolved.plan)} lift sets",
                    evidence={"failure": "lift-plan-dimension-mismatch"},
                ),
            )
        result: Reconstruction = reconstruct(
            context.matrix,
            threading,
            resolved.plan,
            max_coordinates=context.options.max_coordinates,
        )
        if result.mismatch_count == 0:
            return ()
        first = result.first_mismatch
        evidence: dict[str, object] = {
            "source": resolved.source,
            "mismatch_count": result.mismatch_count,
            "omitted_coordinates": max(
                0, result.mismatch_count - len(result.coordinates)
            ),
        }
        if first is not None:
            evidence["first_mismatch"] = {
                "pick": first[0],
                "end": first[1],
                "expected": first[2],
                "actual": first[3],
            }
        return (
            _finding(
                rule_id=self.rule_id,
                category=self.category,
                message=(
                    "Reconstructed matrix does not equal the source pattern "
                    f"matrix ({result.mismatch_count} mismatch(es))."
                ),
                expected=("reconstructed cell == source cell",),
                actual=f"{result.mismatch_count} mismatch(es)",
                coordinates=result.coordinates,
                evidence=evidence,
                total_occurrences=result.mismatch_count,
                suggested_action=(
                    "Regenerate the draft from the source pattern and profile; "
                    "do not simulate a mismatching draft."
                ),
            ),
        )


def _profile_finding(
    rule_id: str,
    reason: str,
    *,
    evidence: Mapping[str, object] | None = None,
) -> Finding:
    payload: dict[str, object] = {"failure": "profile-unavailable"}
    if evidence:
        payload.update(evidence)
    return _finding(
        rule_id=rule_id,
        category=RuleCategory.CAPABILITY,
        message="Loom profile cannot be verified: " + reason + ".",
        expected=("valid loom_profile document",),
        actual="missing or malformed",
        evidence=payload,
    )


@dataclass(frozen=True, slots=True)
class LoomShaftCapacityRule:
    """VAL-LOOM-001: shaft count is within the loom profile."""

    rule_id: str = "VAL-LOOM-001"
    category: RuleCategory = RuleCategory.CAPABILITY
    scope: RuleScope = RuleScope.DRAFT
    severity: Severity = Severity.ERROR
    parameters: Mapping[str, Frozen] = field(default_factory=_empty_parameters)

    def evaluate(self, context: ValidationContext) -> tuple[Finding, ...]:
        draft = draft_document(context)
        if draft is None:
            return (_missing_draft(self.rule_id, self.category),)
        profile, profile_error = profile_from_draft(draft)
        if profile is None:
            return (_profile_finding(self.rule_id, profile_error or "unknown"),)
        threading, _ = threading_from_draft(draft)
        plan, _ = lift_plan_from_draft(draft)
        tie_up_raw = draft.get("tie_up")
        tie_up = tie_up_value(tie_up_raw) if tie_up_raw is not None else None
        shaft_count, shaft_error = shaft_count_from_draft(
            draft, threading, plan, tie_up
        )
        if shaft_count is None:
            return (
                _finding(
                    rule_id=self.rule_id,
                    category=self.category,
                    message="Shaft count cannot be determined: "
                    + (shaft_error or "unknown error")
                    + ".",
                    expected=("draft.shaft_count or shaft references",),
                    actual="unknown",
                    evidence={"failure": "unknown-shaft-count"},
                ),
            )
        if profile.accepts_shafts(shaft_count):
            return ()
        return (
            _finding(
                rule_id=self.rule_id,
                category=self.category,
                message=(
                    f"Draft shaft count {shaft_count} is outside loom profile "
                    f"{profile.profile_id} bounds "
                    f"{profile.min_shafts}..{profile.max_shafts}."
                ),
                expected=(f"{profile.min_shafts}..{profile.max_shafts} shafts",),
                actual=f"{shaft_count} shaft(s)",
                evidence={
                    "profile_id": profile.profile_id,
                    "profile_version": profile.profile_version,
                    "shaft_count": shaft_count,
                    "min_shafts": profile.min_shafts,
                    "max_shafts": profile.max_shafts,
                },
            ),
        )


@dataclass(frozen=True, slots=True)
class LoomTreadleCapacityRule:
    """VAL-LOOM-002: treadle count is within the loom profile when used."""

    rule_id: str = "VAL-LOOM-002"
    category: RuleCategory = RuleCategory.CAPABILITY
    scope: RuleScope = RuleScope.DRAFT
    severity: Severity = Severity.ERROR
    parameters: Mapping[str, Frozen] = field(default_factory=_empty_parameters)

    def evaluate(self, context: ValidationContext) -> tuple[Finding, ...]:
        draft = draft_document(context)
        if draft is None:
            return (_missing_draft(self.rule_id, self.category),)
        if not treadle_realization_used(draft):
            return ()
        profile, profile_error = profile_from_draft(draft)
        if profile is None:
            return (_profile_finding(self.rule_id, profile_error or "unknown"),)
        tie_up, tie_up_error = tie_up_from_draft(draft)
        if tie_up is None:
            return (
                _finding(
                    rule_id=self.rule_id,
                    category=self.category,
                    message="Treadle count cannot be determined: "
                    + (tie_up_error or "unknown error")
                    + ".",
                    expected=("valid tie_up",),
                    actual="malformed",
                    evidence={"failure": "unknown-treadle-count"},
                ),
            )
        treadle_count, count_error = treadle_count_from_draft(draft, tie_up)
        if treadle_count is None:
            return (
                _finding(
                    rule_id=self.rule_id,
                    category=self.category,
                    message="Treadle count cannot be determined: "
                    + (count_error or "unknown error")
                    + ".",
                    expected=("draft.treadle_count or tie_up",),
                    actual="unknown",
                    evidence={"failure": "unknown-treadle-count"},
                ),
            )
        if treadle_count == 0:
            return (
                _finding(
                    rule_id=self.rule_id,
                    category=self.category,
                    message="Treadle realization requires at least one treadle.",
                    expected=("at least 1 treadle",),
                    actual="0 treadles",
                    evidence={
                        "profile_id": profile.profile_id,
                        "treadle_count": 0,
                    },
                ),
            )
        if profile.max_treadles == 0:
            return (
                _finding(
                    rule_id=self.rule_id,
                    category=self.category,
                    message=(
                        f"Loom profile {profile.profile_id} supports no treadles, "
                        "but the draft uses a treadle realization."
                    ),
                    expected=("profile with treadle capacity",),
                    actual="max_treadles=0",
                    evidence={
                        "profile_id": profile.profile_id,
                        "treadle_count": treadle_count,
                        "max_treadles": 0,
                    },
                ),
            )
        if profile.accepts_treadles(treadle_count):
            return ()
        return (
            _finding(
                rule_id=self.rule_id,
                category=self.category,
                message=(
                    f"Draft treadle count {treadle_count} is outside loom profile "
                    f"{profile.profile_id} bounds "
                    f"{profile.min_treadles}..{profile.max_treadles}."
                ),
                expected=(
                    f"{profile.min_treadles}..{profile.max_treadles} treadles",
                ),
                actual=f"{treadle_count} treadle(s)",
                evidence={
                    "profile_id": profile.profile_id,
                    "profile_version": profile.profile_version,
                    "treadle_count": treadle_count,
                    "min_treadles": profile.min_treadles,
                    "max_treadles": profile.max_treadles,
                },
            ),
        )


@dataclass(frozen=True, slots=True)
class LoomMechanismRule:
    """VAL-LOOM-003: profile supports the required draft mechanism."""

    rule_id: str = "VAL-LOOM-003"
    category: RuleCategory = RuleCategory.CAPABILITY
    scope: RuleScope = RuleScope.DRAFT
    severity: Severity = Severity.ERROR
    parameters: Mapping[str, Frozen] = field(default_factory=_empty_parameters)

    def evaluate(self, context: ValidationContext) -> tuple[Finding, ...]:
        draft = draft_document(context)
        if draft is None:
            return (_missing_draft(self.rule_id, self.category),)
        profile, profile_error = profile_from_draft(draft)
        if profile is None:
            return (_profile_finding(self.rule_id, profile_error or "unknown"),)
        findings: list[Finding] = []
        tie_present = draft.get("tie_up") is not None
        treadling_present = draft.get("treadling") is not None
        used = tie_present or treadling_present
        if tie_present != treadling_present:
            findings.append(
                _finding(
                    rule_id=self.rule_id,
                    category=self.category,
                    message=(
                        "Required draft mechanism cannot be verified because the "
                        "treadle realization is incomplete."
                    ),
                    expected=("both tie_up and treadling, or neither",),
                    actual="incomplete",
                    evidence={"failure": "incomplete-treadle-realization"},
                )
            )
        elif used and not profile.supports_treadle_tie_up:
            findings.append(
                _finding(
                    rule_id=self.rule_id,
                    category=self.category,
                    message=(
                        f"Loom profile {profile.profile_id} does not support the "
                        "treadle tie-up realization used by this draft."
                    ),
                    expected=("supports_treadle_tie_up=true",),
                    actual="supports_treadle_tie_up=false",
                    evidence={
                        "profile_id": profile.profile_id,
                        "required_operation": "treadle_tie_up",
                    },
                )
            )
        elif not used and not profile.supports_direct_lift_plan:
            findings.append(
                _finding(
                    rule_id=self.rule_id,
                    category=self.category,
                    message=(
                        f"Loom profile {profile.profile_id} does not support the "
                        "direct lift plan used by this draft."
                    ),
                    expected=("supports_direct_lift_plan=true",),
                    actual="supports_direct_lift_plan=false",
                    evidence={
                        "profile_id": profile.profile_id,
                        "required_operation": "direct_lift_plan",
                    },
                )
            )
        plan, _ = lift_plan_from_draft(draft)
        if plan is not None:
            empty_picks = empty_lift_picks(plan)
            if empty_picks and not profile.supports_empty_lift_sets:
                limit = context.options.max_coordinates
                findings.append(
                    _finding(
                        rule_id=self.rule_id,
                        category=self.category,
                        message=(
                            f"Loom profile {profile.profile_id} does not support "
                            "empty lift sets used by this draft."
                        ),
                        expected=("supports_empty_lift_sets=true",),
                        actual=f"{len(empty_picks)} empty lift pick(s)",
                        evidence={
                            "profile_id": profile.profile_id,
                            "picks": _sample(list(empty_picks), limit),
                            "empty_pick_count": len(empty_picks),
                        },
                        total_occurrences=len(empty_picks),
                    )
                )
        return tuple(findings)


@dataclass(frozen=True, slots=True)
class LoomLimitsRule:
    """VAL-LOOM-004: configured heddle/reed/max-pick/repeat limits hold."""

    rule_id: str = "VAL-LOOM-004"
    category: RuleCategory = RuleCategory.CAPABILITY
    scope: RuleScope = RuleScope.DRAFT
    severity: Severity = Severity.ERROR
    parameters: Mapping[str, Frozen] = field(default_factory=_empty_parameters)

    def evaluate(self, context: ValidationContext) -> tuple[Finding, ...]:
        draft = draft_document(context)
        if draft is None:
            return (_missing_draft(self.rule_id, self.category),)
        profile, profile_error = profile_from_draft(draft)
        if profile is None:
            return (_profile_finding(self.rule_id, profile_error or "unknown"),)
        findings: list[Finding] = []
        limit = context.options.max_coordinates
        plan, _ = lift_plan_from_draft(draft)
        picks = max(context.matrix.rows, len(plan) if plan is not None else 0)
        if picks > profile.max_picks:
            findings.append(
                _finding(
                    rule_id=self.rule_id,
                    category=self.category,
                    message=(
                        f"Draft uses {picks} picks; loom profile "
                        f"{profile.profile_id} supports at most "
                        f"{profile.max_picks}."
                    ),
                    expected=(f"<= {profile.max_picks} picks",),
                    actual=f"{picks} picks",
                    evidence={
                        "profile_id": profile.profile_id,
                        "picks": picks,
                        "max_picks": profile.max_picks,
                    },
                )
            )
        columns = context.matrix.columns
        rows = context.matrix.rows
        if not profile.accepts_repeat(columns, rows):
            findings.append(
                _finding(
                    rule_id=self.rule_id,
                    category=self.category,
                    message=(
                        f"Pattern dimensions {columns}x{rows} exceed loom profile "
                        f"{profile.profile_id} repeat bounds "
                        f"{profile.max_repeat_warp}x{profile.max_repeat_weft}."
                    ),
                    expected=(
                        f"<= {profile.max_repeat_warp}x{profile.max_repeat_weft}",
                    ),
                    actual=f"{columns}x{rows}",
                    evidence={
                        "profile_id": profile.profile_id,
                        "max_repeat_warp": profile.max_repeat_warp,
                        "max_repeat_weft": profile.max_repeat_weft,
                        "dimensions": {"warp": columns, "weft": rows},
                    },
                )
            )
        if profile.heddle_capacity is not None:
            threading, threading_error = threading_from_draft(draft)
            if threading is None:
                findings.append(
                    _finding(
                        rule_id=self.rule_id,
                        category=self.category,
                        message=(
                            "Heddle capacity cannot be checked: "
                            + (threading_error or "unknown error")
                            + "."
                        ),
                        expected=("valid threading",),
                        actual="malformed",
                        evidence={"failure": "unknown-heddle-load"},
                    )
                )
            else:
                counts: dict[int, int] = {}
                for shaft in threading:
                    if shaft >= 1:
                        counts[shaft] = counts.get(shaft, 0) + 1
                offending = [
                    {"shaft": shaft, "ends": count}
                    for shaft, count in sorted(counts.items())
                    if count > profile.heddle_capacity
                ]
                if offending:
                    findings.append(
                        _finding(
                            rule_id=self.rule_id,
                            category=self.category,
                            message=(
                                "Threading exceeds the configured heddle capacity "
                                f"of {profile.heddle_capacity} end(s) per shaft."
                            ),
                            expected=(
                                f"<= {profile.heddle_capacity} ends per shaft",
                            ),
                            actual=f"{len(offending)} overloaded shaft(s)",
                            evidence={
                                "profile_id": profile.profile_id,
                                "heddle_capacity": profile.heddle_capacity,
                                "shafts": _sample(offending, limit),
                                "overloaded_count": len(offending),
                            },
                            total_occurrences=len(offending),
                        )
                    )
        if profile.reed_width_mm is not None:
            raw_reed = draft.get("reed")
            if raw_reed is not None:
                if not isinstance(raw_reed, Mapping):
                    findings.append(
                        _finding(
                            rule_id=self.rule_id,
                            category=self.category,
                            message="Draft reed metadata must be an object or null.",
                            expected=("reed metadata object",),
                            actual=type(raw_reed).__name__,
                            evidence={"failure": "malformed-reed"},
                        )
                    )
                else:
                    width = raw_reed.get("reed_width_mm")
                    if width is not None:
                        if (
                            isinstance(width, bool)
                            or not isinstance(width, int)
                            or width < 1
                        ):
                            findings.append(
                                _finding(
                                    rule_id=self.rule_id,
                                    category=self.category,
                                    message=(
                                        "Draft reed_width_mm must be a positive "
                                        "integer when present."
                                    ),
                                    expected=("positive integer reed_width_mm",),
                                    actual="invalid",
                                    evidence={"failure": "malformed-reed-width"},
                                )
                            )
                        elif width > profile.reed_width_mm:
                            findings.append(
                                _finding(
                                    rule_id=self.rule_id,
                                    category=self.category,
                                    message=(
                                        f"Draft reed width {width} mm exceeds loom "
                                        f"profile {profile.profile_id} limit "
                                        f"{profile.reed_width_mm} mm."
                                    ),
                                    expected=(
                                        f"<= {profile.reed_width_mm} mm",
                                    ),
                                    actual=f"{width} mm",
                                    evidence={
                                        "profile_id": profile.profile_id,
                                        "reed_width_mm": width,
                                        "max_reed_width_mm": profile.reed_width_mm,
                                    },
                                )
                            )
        return tuple(findings)


__all__ = [
    "DraftLiftSetRule",
    "DraftReconstructionRule",
    "DraftShaftReferenceRule",
    "DraftThreadingRule",
    "DraftTreadleReferenceRule",
    "LoomLimitsRule",
    "LoomMechanismRule",
    "LoomShaftCapacityRule",
    "LoomTreadleCapacityRule",
]
