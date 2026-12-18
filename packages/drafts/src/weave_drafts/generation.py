"""Deterministic draft generation orchestration (P4 T4.2-T4.8)."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, cast

from weave_domain.canonical import canonical_json
from weave_domain.diagnostics import ErrorCode, ValidationStatus
from weave_domain.registry import LoomProfile
from weave_patterns.artifact import Frozen, PatternArtifact, freeze_data
from weave_validation import ValidationOptions, ValidationReport

from weave_drafts.artifact import (
    DOMAIN_REVIEW_STATUS,
    DRAFT_ALGORITHM,
    DRAFT_ALGORITHM_VERSION,
    DRAFT_COMPILER_VERSION,
    DRAFT_SCHEMA_VERSION,
    DraftArtifact,
)
from weave_drafts.errors import (
    DraftCapabilityError,
    DraftConfigError,
    DraftError,
    DraftVerificationError,
)
from weave_drafts.lift_plan import LiftPlan, build_lift_plan
from weave_drafts.options import (
    REALIZATION_AUTO,
    REALIZATION_COMBINED,
    REALIZATION_DIRECT,
    REALIZATION_TREADLE,
    DraftOptions,
    ReedMetadata,
)
from weave_drafts.profiles import resolve_profile
from weave_drafts.threading import ShaftGrouping, group_by_column_signature
from weave_drafts.treadles import (
    TreadleRealization,
    distinct_lift_sets,
    realize_treadles,
)
from weave_drafts.verification import verify_draft

_RESULT_SCHEMA_VERSION = "1.0"
_VALID = ValidationStatus.VALID

ProfileLike = LoomProfile | str | Mapping[str, object] | None


@dataclass(frozen=True, slots=True)
class DraftResult:
    """Draft plus its hash-linked verification report."""

    draft: DraftArtifact
    verification: ValidationReport

    def __post_init__(self) -> None:
        if not isinstance(self.draft, DraftArtifact):
            raise DraftConfigError("draft must be a DraftArtifact")
        if not isinstance(self.verification, ValidationReport):
            raise DraftConfigError("verification must be a ValidationReport")

    @property
    def ok(self) -> bool:
        return self.verification.status == _VALID

    @property
    def artifact(self) -> DraftArtifact:
        """Alias for ``draft`` for callers using artifact terminology."""
        return self.draft

    @property
    def report(self) -> ValidationReport:
        """Alias for ``verification``."""
        return self.verification

    def __getattr__(self, name: str) -> Any:
        # Convenience: a result also exposes the draft artifact's fields/methods
        # (shaft_count, threading, artifact_hash(), ...) without duplicating state.
        return getattr(self.draft, name)

    def to_document(self) -> dict[str, Any]:
        return {
            "artifact_type": "draft_result",
            "schema_version": _RESULT_SCHEMA_VERSION,
            "draft": self.draft.to_document(),
            "verification": self.verification.to_document(),
        }

    def canonical_json(self) -> str:
        return canonical_json(self.to_document())


def _require_pattern(pattern: object) -> PatternArtifact:
    if not isinstance(pattern, PatternArtifact):
        raise DraftError(
            ErrorCode.DRAFT_INVALID_ARTIFACT,
            "pattern must be a PatternArtifact.",
            expected=("PatternArtifact",),
            actual=type(pattern).__name__,
        )
    return pattern


def _require_options(options: object) -> DraftOptions:
    if options is None:
        return DraftOptions()
    if not isinstance(options, DraftOptions):
        raise DraftConfigError("options must be DraftOptions or None")
    return options


def _shaft_error(
    profile_id: str,
    profile_min: int,
    profile_max: int,
    grouping: ShaftGrouping,
    profile_heddle_capacity: int | None,
) -> DraftCapabilityError:
    required = grouping.shaft_count
    distinct = len(grouping.distinct_signatures)
    details: dict[str, object] = {
        "profile_id": profile_id,
        "required_shafts": required,
        "min_shafts": profile_min,
        "max_shafts": profile_max,
        "distinct_signatures": distinct,
        "signature_count": distinct,
        "heddle_capacity": profile_heddle_capacity,
        "heddle_splits": grouping.heddle_splits,
        "group_count": len(grouping.groups),
    }
    if required > profile_max:
        message = (
            f"Draft requires {required} shaft(s) ({distinct} distinct column "
            f"signature(s), {grouping.heddle_splits} heddle split(s)); profile "
            f"{profile_id} supports at most {profile_max} shafts."
        )
        actual = f"{required} shaft(s) required"
    elif required < profile_min:
        message = (
            f"Draft requires {required} shaft(s); profile {profile_id} accepts "
            f"{profile_min}..{profile_max} shafts."
        )
        actual = f"{required} shaft(s) required"
    else:  # pragma: no cover - defensive; caller checks accepts_shafts first
        message = f"Draft shaft requirement {required} is incompatible with profile {profile_id}."
        actual = f"{required} shaft(s)"
    return DraftCapabilityError(
        ErrorCode.DRAFT_CAPABILITY_SHAFTS,
        message,
        resource="shafts",
        required=required,
        available=profile_max,
        required_shafts=required,
        available_shafts=profile_max,
        distinct_signatures=distinct,
        signature_count=distinct,
        profile_id=profile_id,
        details=details,
        expected=(f"{profile_min}..{profile_max} shafts",),
        actual=actual,
    )


def _treadle_error(
    profile_id: str,
    profile_min: int,
    profile_max: int,
    required: int,
    distinct_signatures: int,
) -> DraftCapabilityError:
    if profile_max == 0:
        available = 0
        message = (
            f"Treadle realization requires {required} distinct lift set(s) "
            f"(one treadle per pick), but profile {profile_id} supports no treadles."
        )
        expected: tuple[str, ...] = ("profile with treadle capacity >= 1",)
    elif required > profile_max:
        available = profile_max
        message = (
            f"Treadle realization requires {required} distinct lift sets "
            f"(one treadle per pick); profile {profile_id} supports at most "
            f"{profile_max} treadles."
        )
        expected = (f"<= {profile_max} treadles",)
    else:
        available = profile_min
        message = (
            f"Treadle realization requires {required} treadle(s); profile "
            f"{profile_id} accepts {profile_min}..{profile_max} treadles."
        )
        expected = (f"{profile_min}..{profile_max} treadles",)
    return DraftCapabilityError(
        ErrorCode.DRAFT_CAPABILITY_TREADLES,
        message,
        resource="treadles",
        required=required,
        available=available,
        required_treadles=required,
        available_treadles=profile_max,
        distinct_signatures=distinct_signatures,
        signature_count=distinct_signatures,
        profile_id=profile_id,
        details={
            "profile_id": profile_id,
            "required_treadles": required,
            "available_treadles": profile_max,
            "min_treadles": profile_min,
            "max_treadles": profile_max,
            "distinct_lift_sets": required,
            "distinct_signatures": distinct_signatures,
        },
        expected=expected,
        actual=f"{required} distinct lift set(s)",
    )


def _mechanism_error(
    profile_id: str,
    requested: str,
    *,
    supports_direct: bool,
    supports_treadle: bool,
    max_treadles: int,
) -> DraftCapabilityError:
    return DraftCapabilityError(
        ErrorCode.DRAFT_CAPABILITY_MECHANISM,
        f"Profile {profile_id} does not support the requested realization "
        f"{requested!r} (direct_lift_plan={supports_direct}, "
        f"treadle_tie_up={supports_treadle}, max_treadles={max_treadles}).",
        resource="mechanism",
        profile_id=profile_id,
        details={
            "profile_id": profile_id,
            "requested": requested,
            "supports_direct_lift_plan": supports_direct,
            "supports_treadle_tie_up": supports_treadle,
            "max_treadles": max_treadles,
        },
        expected=(f"profile supports {requested} realization",),
        actual=(
            f"direct_lift_plan={supports_direct}, "
            f"treadle_tie_up={supports_treadle}"
        ),
    )


def _repeat_error(
    profile_id: str,
    max_repeat_warp: int,
    max_repeat_weft: int,
    columns: int,
    rows: int,
) -> DraftCapabilityError:
    if columns > max_repeat_warp:
        required, available = columns, max_repeat_warp
    else:
        required, available = rows, max_repeat_weft
    return DraftCapabilityError(
        ErrorCode.DRAFT_CAPABILITY_REPEAT,
        f"Pattern dimensions {columns}x{rows} exceed profile {profile_id} repeat "
        f"bounds {max_repeat_warp}x{max_repeat_weft}.",
        resource="repeat",
        required=required,
        available=available,
        profile_id=profile_id,
        details={
            "profile_id": profile_id,
            "dimensions": {"warp": columns, "weft": rows},
            "max_repeat_warp": max_repeat_warp,
            "max_repeat_weft": max_repeat_weft,
        },
        expected=(f"<= {max_repeat_warp}x{max_repeat_weft}",),
        actual=f"{columns}x{rows}",
    )


def _max_picks_error(
    profile_id: str, max_picks: int, rows: int
) -> DraftCapabilityError:
    return DraftCapabilityError(
        ErrorCode.DRAFT_CAPABILITY_MAX_PICKS,
        f"Pattern requires {rows} picks; profile {profile_id} supports at most "
        f"{max_picks} picks.",
        resource="max_picks",
        required=rows,
        available=max_picks,
        profile_id=profile_id,
        details={
            "profile_id": profile_id,
            "required_picks": rows,
            "max_picks": max_picks,
        },
        expected=(f"<= {max_picks} picks",),
        actual=f"{rows} picks",
    )


def _empty_lift_error(
    profile_id: str, plan: LiftPlan, *, supports_empty: bool
) -> DraftCapabilityError:
    sample = list(plan.empty_picks[:64])
    return DraftCapabilityError(
        ErrorCode.DRAFT_CAPABILITY_EMPTY_LIFT,
        f"Pattern contains {len(plan.empty_picks)} pick(s) with an empty lift "
        f"set, but profile {profile_id} does not support empty lift sets "
        f"(supports_empty_lift_sets={supports_empty}).",
        resource="empty_lift_sets",
        profile_id=profile_id,
        details={
            "profile_id": profile_id,
            "empty_picks": sample,
            "empty_pick_count": len(plan.empty_picks),
            "supports_empty_lift_sets": supports_empty,
        },
        expected=("every pick raises at least one shaft",),
        actual=f"{len(plan.empty_picks)} empty lift pick(s)",
    )


def _reed_width_error(
    profile_id: str, profile_width_mm: int, requested_width_mm: int
) -> DraftCapabilityError:
    return DraftCapabilityError(
        ErrorCode.DRAFT_CAPABILITY_REED_WIDTH,
        f"Requested reed width {requested_width_mm} mm exceeds profile "
        f"{profile_id} limit {profile_width_mm} mm.",
        resource="reed_width_mm",
        required=requested_width_mm,
        available=profile_width_mm,
        profile_id=profile_id,
        details={
            "profile_id": profile_id,
            "requested_reed_width_mm": requested_width_mm,
            "max_reed_width_mm": profile_width_mm,
        },
        expected=(f"<= {profile_width_mm} mm",),
        actual=f"{requested_width_mm} mm",
    )


def _choose_realization(
    options: DraftOptions,
    profile_id: str,
    profile_min_treadles: int,
    profile_max_treadles: int,
    supports_direct: bool,
    supports_treadle: bool,
    distinct_lifts: int,
    distinct_signatures: int,
) -> tuple[bool, list[str]]:
    """Return (produce_treadles, warnings) or raise a capability error."""
    realization = options.realization
    if realization == REALIZATION_DIRECT:
        if not supports_direct:
            raise _mechanism_error(
                profile_id,
                REALIZATION_DIRECT,
                supports_direct=supports_direct,
                supports_treadle=supports_treadle,
                max_treadles=profile_max_treadles,
            )
        return False, []
    if realization == REALIZATION_TREADLE:
        if not supports_treadle:
            raise _mechanism_error(
                profile_id,
                REALIZATION_TREADLE,
                supports_direct=supports_direct,
                supports_treadle=supports_treadle,
                max_treadles=profile_max_treadles,
            )
        if (
            profile_max_treadles == 0
            or not (profile_min_treadles <= distinct_lifts <= profile_max_treadles)
        ):
            raise _treadle_error(
                profile_id,
                profile_min_treadles,
                profile_max_treadles,
                distinct_lifts,
                distinct_signatures,
            )
        return True, []
    # auto
    if supports_treadle and profile_max_treadles > 0:
        if profile_min_treadles <= distinct_lifts <= profile_max_treadles:
            return True, []
        if supports_direct:
            warning = (
                "auto realization selected direct_lift_plan: required "
                f"{distinct_lifts} treadle(s) are outside profile {profile_id} "
                f"bounds {profile_min_treadles}..{profile_max_treadles}."
            )
            return False, [warning]
        raise _treadle_error(
            profile_id,
            profile_min_treadles,
            profile_max_treadles,
            distinct_lifts,
            distinct_signatures,
        )
    if supports_direct:
        return False, []
    if supports_treadle:
        raise _treadle_error(
            profile_id,
            profile_min_treadles,
            profile_max_treadles,
            distinct_lifts,
            distinct_signatures,
        )
    raise _mechanism_error(
        profile_id,
        REALIZATION_AUTO,
        supports_direct=supports_direct,
        supports_treadle=supports_treadle,
        max_treadles=profile_max_treadles,
    )


def _build_provenance(
    *,
    pattern: PatternArtifact,
    profile_id: str,
    profile_version: str,
    profile_hash: str,
    profile_selection: str,
    realization: str,
    grouping: ShaftGrouping,
    matrix_rows: list[list[int]],
    lift_sets: list[list[int]],
    treadling: tuple[int, ...] | None,
    heddle_capacity: int | None,
    warnings: list[str],
) -> dict[str, object]:
    picks: list[dict[str, object]] = []
    for pick, lift_set in enumerate(lift_sets):
        picks.append(
            {
                "pick": pick,
                "source_pick": pick,
                "source_row": matrix_rows[pick],
                "lift_set": lift_set,
                "treadle": treadling[pick] if treadling is not None else None,
            }
        )
    return {
        "algorithm": DRAFT_ALGORITHM,
        "algorithm_version": DRAFT_ALGORITHM_VERSION,
        "profile_selection": profile_selection,
        "realization": realization,
        "pattern": {
            "pattern_id": pattern.pattern_id,
            "pattern_hash": pattern.artifact_hash(),
        },
        "loom_profile_ref": {
            "profile_id": profile_id,
            "profile_version": profile_version,
            "profile_hash": profile_hash,
        },
        "distinct_signatures": list(grouping.distinct_signatures),
        "distinct_signature_count": len(grouping.distinct_signatures),
        "shaft_count": grouping.shaft_count,
        "treadle_count": len(set(treadling)) if treadling is not None else 0,
        "heddle_capacity": heddle_capacity,
        "group_count": len(grouping.groups),
        "heddle_splits": grouping.heddle_splits,
        "groups": grouping.group_documents(),
        "warnings": warnings,
        "picks": picks,
        "versions": {
            "compiler": DRAFT_COMPILER_VERSION,
            "schema": DRAFT_SCHEMA_VERSION,
            "algorithm": DRAFT_ALGORITHM_VERSION,
        },
        "domain_review_status": DOMAIN_REVIEW_STATUS,
    }


def _build_draft(
    pattern: PatternArtifact,
    profile: ProfileLike,
    options: DraftOptions,
) -> DraftArtifact:
    matrix = pattern.matrix
    rows = matrix.rows
    columns = matrix.columns
    resolved, selection = resolve_profile(
        profile,
        pattern,
        options=options,
    )

    if rows > resolved.max_picks:
        raise _max_picks_error(resolved.profile_id, resolved.max_picks, rows)
    if not resolved.accepts_repeat(columns, rows):
        raise _repeat_error(
            resolved.profile_id,
            resolved.max_repeat_warp,
            resolved.max_repeat_weft,
            columns,
            rows,
        )

    grouping = group_by_column_signature(
        matrix,
        heddle_capacity=resolved.heddle_capacity,
    )
    if not resolved.accepts_shafts(grouping.shaft_count):
        raise _shaft_error(
            resolved.profile_id,
            resolved.min_shafts,
            resolved.max_shafts,
            grouping,
            resolved.heddle_capacity,
        )
    lift = build_lift_plan(grouping, rows)
    if lift.has_empty_lift and not resolved.supports_empty_lift_sets:
        raise _empty_lift_error(
            resolved.profile_id,
            lift,
            supports_empty=resolved.supports_empty_lift_sets,
        )
    distinct = distinct_lift_sets(lift.plan)
    reed = options.reed if isinstance(options.reed, ReedMetadata) else ReedMetadata()
    if (
        reed.reed_width_mm is not None
        and resolved.reed_width_mm is not None
        and reed.reed_width_mm > resolved.reed_width_mm
    ):
        raise _reed_width_error(
            resolved.profile_id,
            resolved.reed_width_mm,
            reed.reed_width_mm,
        )
    produce_treadles, auto_warnings = _choose_realization(
        options,
        resolved.profile_id,
        resolved.min_treadles,
        resolved.max_treadles,
        resolved.supports_direct_lift_plan,
        resolved.supports_treadle_tie_up,
        len(distinct),
        len(grouping.distinct_signatures),
    )
    warnings: list[str] = []
    if grouping.heddle_splits:
        warnings.append(
            f"heddle capacity {resolved.heddle_capacity} split "
            f"{grouping.heddle_splits} signature group(s) into additional shaft(s)"
        )
    warnings.extend(auto_warnings)

    treadle_realization: TreadleRealization | None = None
    tie_up: Mapping[str, tuple[int, ...]] | None = None
    treadling: tuple[int, ...] | None = None
    if produce_treadles:
        treadle_realization = realize_treadles(lift.plan)
        tie_up = treadle_realization.tie_up
        treadling = treadle_realization.treadling
    realization = (
        REALIZATION_COMBINED if produce_treadles else REALIZATION_DIRECT
    )
    matrix_rows = [list(matrix.row(pick)) for pick in range(rows)]
    raw_provenance = _build_provenance(
        pattern=pattern,
        profile_id=resolved.profile_id,
        profile_version=resolved.profile_version,
        profile_hash=resolved.content_hash(),
        profile_selection=selection,
        realization=realization,
        grouping=grouping,
        matrix_rows=matrix_rows,
        lift_sets=[list(shafts) for shafts in lift.plan],
        treadling=treadling,
        heddle_capacity=resolved.heddle_capacity,
        warnings=warnings,
    )
    provenance = cast("Mapping[str, Frozen]", freeze_data(raw_provenance))
    return DraftArtifact(
        pattern_hash=pattern.artifact_hash(),
        pattern_id=pattern.pattern_id,
        loom_profile=resolved,
        threading=grouping.threading,
        lift_plan=lift.plan,
        tie_up=tie_up,
        treadling=treadling,
        reed=reed,
        profile_selection=selection,
        warnings=tuple(warnings),
        provenance=provenance,
    )


def build_draft(
    pattern: PatternArtifact,
    profile: ProfileLike = None,
    *,
    options: DraftOptions | None = None,
    validation_options: ValidationOptions | None = None,
    created_at: str | None = None,
) -> DraftArtifact:
    """Build and verify a draft; return it only when verification is ``valid``."""
    artifact = pattern
    _require_pattern(artifact)
    effective_options = _require_options(options)
    draft = _build_draft(artifact, profile, effective_options)
    report = verify_draft(
        draft,
        artifact,
        options=validation_options,
        created_at=created_at,
    )
    if report.status != _VALID:
        raise DraftVerificationError(
            f"Generated draft failed verification with status "
            f"{report.status.value!r} ({len(report.findings)} finding(s)).",
            report=report,
        )
    return draft


def generate_draft(
    pattern: PatternArtifact,
    profile: ProfileLike = None,
    *,
    options: DraftOptions | None = None,
    validation_options: ValidationOptions | None = None,
    created_at: str | None = None,
) -> DraftResult:
    """Core P4 surface: pattern + profile/options -> draft + verification report."""
    artifact = pattern
    _require_pattern(artifact)
    effective_options = _require_options(options)
    draft = _build_draft(artifact, profile, effective_options)
    report = verify_draft(
        draft,
        artifact,
        options=validation_options,
        created_at=created_at,
    )
    if report.status != _VALID:
        raise DraftVerificationError(
            f"Generated draft failed verification with status "
            f"{report.status.value!r} ({len(report.findings)} finding(s)).",
            report=report,
        )
    return DraftResult(draft=draft, verification=report)



__all__ = [
    "DraftResult",
    "build_draft",
    "generate_draft",
]
