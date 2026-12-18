"""Versioned seeded loom profiles and deterministic profile selection (P4 T4.1)."""

from __future__ import annotations

from collections.abc import Mapping
from types import MappingProxyType

from weave_domain.diagnostics import ErrorCode
from weave_domain.matrix import Matrix
from weave_domain.registry import LoomProfile
from weave_patterns.artifact import PatternArtifact

from weave_drafts.errors import DraftCapabilityError, DraftProfileError
from weave_drafts.options import (
    REALIZATION_AUTO,
    REALIZATION_DIRECT,
    REALIZATION_TREADLE,
    DraftOptions,
    ReedMetadata,
)

PROFILE_VERSION = "1.0"
DEFAULT_PROFILE_ID = "r1-default"
AUTO_PROFILE = "auto"


def _seed_profiles() -> dict[str, LoomProfile]:
    profiles = {
        DEFAULT_PROFILE_ID: LoomProfile(
            profile_id=DEFAULT_PROFILE_ID,
            profile_version=PROFILE_VERSION,
        ),
        "dobby-4": LoomProfile(
            profile_id="dobby-4",
            profile_version=PROFILE_VERSION,
            min_shafts=2,
            max_shafts=4,
            min_treadles=0,
            max_treadles=4,
        ),
        "dobby-8": LoomProfile(
            profile_id="dobby-8",
            profile_version=PROFILE_VERSION,
            min_shafts=2,
            max_shafts=8,
            min_treadles=0,
            max_treadles=8,
        ),
        "dobby-16": LoomProfile(
            profile_id="dobby-16",
            profile_version=PROFILE_VERSION,
            min_shafts=2,
            max_shafts=16,
            min_treadles=0,
            max_treadles=16,
        ),
    }
    return profiles


SEEDED_PROFILES: Mapping[str, LoomProfile] = MappingProxyType(_seed_profiles())
SEEDED_PROFILE_IDS = tuple(sorted(SEEDED_PROFILES))
_AUTO_ORDER = tuple(
    sorted(
        SEEDED_PROFILES.values(),
        key=lambda profile: (profile.max_shafts, profile.max_treadles, profile.profile_id),
    )
)


def get_profile(profile_id: str) -> LoomProfile:
    """Look up a seeded profile by stable ID, raising an actionable error."""
    try:
        return SEEDED_PROFILES[profile_id]
    except KeyError as error:
        raise DraftProfileError(
            f"Unknown loom profile {profile_id!r}.",
            code=ErrorCode.DRAFT_UNKNOWN_PROFILE,
            expected=(*SEEDED_PROFILE_IDS, AUTO_PROFILE),
            actual=profile_id,
        ) from error


def parse_profile_document(document: Mapping[str, object]) -> LoomProfile:
    """Parse a profile document with draft-stage error wrapping."""
    try:
        return LoomProfile.from_document(document)
    except (TypeError, ValueError) as error:
        raise DraftProfileError(
            f"Malformed loom profile: {error}",
            code=ErrorCode.DRAFT_INVALID_PROFILE,
            expected=("valid LoomProfile document",),
            actual=type(error).__name__,
        ) from error


def resolve_explicit_profile(
    profile: LoomProfile | str | Mapping[str, object],
) -> LoomProfile:
    """Resolve an explicit profile object, seeded ID or document."""
    if isinstance(profile, LoomProfile):
        return profile
    if isinstance(profile, str):
        return get_profile(profile)
    if isinstance(profile, Mapping):
        return parse_profile_document(profile)
    raise DraftProfileError(
        "Loom profile must be a LoomProfile, profile ID, profile document, or 'auto'.",
        code=ErrorCode.DRAFT_INVALID_PROFILE,
        expected=("LoomProfile", "profile_id", "profile document", AUTO_PROFILE),
        actual=type(profile).__name__,
    )


def _required_shaft_count(matrix: Matrix, heddle_capacity: int | None) -> int:
    counts: dict[bytes, int] = {}
    for end in range(matrix.columns):
        signature = matrix.column_signature(end)
        counts[signature] = counts.get(signature, 0) + 1
    if heddle_capacity is None:
        return len(counts)
    return sum(
        (count + heddle_capacity - 1) // heddle_capacity
        for count in counts.values()
    )


def _profile_fits(
    profile: LoomProfile,
    *,
    required_shafts: int,
    required_treadles: int,
    has_empty_lift: bool,
    columns: int,
    rows: int,
    realization: str,
    reed_width_mm: int | None,
) -> bool:
    if not profile.accepts_repeat(columns, rows) or rows > profile.max_picks:
        return False
    if has_empty_lift and not profile.supports_empty_lift_sets:
        return False
    if not profile.accepts_shafts(required_shafts):
        return False
    if (
        reed_width_mm is not None
        and profile.reed_width_mm is not None
        and reed_width_mm > profile.reed_width_mm
    ):
        return False
    if realization == REALIZATION_DIRECT:
        return profile.supports_direct_lift_plan
    if realization == REALIZATION_TREADLE:
        return (
            profile.supports_treadle_tie_up
            and profile.max_treadles > 0
            and profile.accepts_treadles(required_treadles)
        )
    if profile.supports_treadle_tie_up and profile.max_treadles > 0:
        return profile.accepts_treadles(required_treadles)
    return profile.supports_direct_lift_plan


def auto_select_profile(
    pattern: PatternArtifact,
    *,
    options: DraftOptions | None = None,
) -> LoomProfile:
    """Select the smallest seeded bounded profile that satisfies the pattern.

    Candidate order is deterministic: ascending ``(max_shafts, max_treadles,
    profile_id)``. Selection is exact — no clamping or lossy fallback. If no
    seeded candidate fits, an actionable capability error states the minimum
    known requirement or that it is unknown within the search bound.
    """
    effective = options or DraftOptions()
    matrix = pattern.matrix
    rows = matrix.rows
    columns = matrix.columns
    distinct_signatures = len(matrix.distinct_column_signatures())
    distinct_lifts = len({matrix.row(pick) for pick in range(rows)})
    empty_picks = [
        pick for pick in range(rows) if not any(matrix.row(pick))
    ]
    reed_width_mm: int | None = None
    if isinstance(effective.reed, ReedMetadata):
        reed_width_mm = effective.reed.reed_width_mm

    for profile in _AUTO_ORDER:
        required_shafts = _required_shaft_count(matrix, profile.heddle_capacity)
        if _profile_fits(
            profile,
            required_shafts=required_shafts,
            required_treadles=distinct_lifts,
            has_empty_lift=bool(empty_picks),
            columns=columns,
            rows=rows,
            realization=effective.realization,
            reed_width_mm=reed_width_mm,
        ):
            return profile

    candidate_bounds = [
        {
            "profile_id": profile.profile_id,
            "max_shafts": profile.max_shafts,
            "max_treadles": profile.max_treadles,
            "max_picks": profile.max_picks,
            "max_repeat_warp": profile.max_repeat_warp,
            "max_repeat_weft": profile.max_repeat_weft,
        }
        for profile in _AUTO_ORDER
    ]
    search_details = {
        "search_bound": candidate_bounds,
        "realization": effective.realization,
        "distinct_signatures": distinct_signatures,
        "distinct_lift_sets": distinct_lifts,
        "dimensions": {"warp": columns, "weft": rows},
    }
    if empty_picks and not any(
        profile.supports_empty_lift_sets for profile in _AUTO_ORDER
    ):
        raise DraftCapabilityError(
            ErrorCode.DRAFT_CAPABILITY_EMPTY_LIFT,
            "Pattern contains pick(s) with an empty lift set; no seeded profile "
            "supports empty lift sets.",
            resource="empty_lift_sets",
            profile_id=AUTO_PROFILE,
            details={
                **search_details,
                "empty_picks": empty_picks[:64],
                "empty_pick_count": len(empty_picks),
            },
            expected=("every pick raises at least one shaft",),
            actual=f"{len(empty_picks)} empty lift pick(s)",
        )
    max_picks = max(profile.max_picks for profile in _AUTO_ORDER)
    if rows > max_picks:
        raise DraftCapabilityError(
            ErrorCode.DRAFT_CAPABILITY_MAX_PICKS,
            f"Pattern requires {rows} picks; the largest seeded profile supports "
            f"{max_picks} picks.",
            resource="max_picks",
            required=rows,
            available=max_picks,
            profile_id=AUTO_PROFILE,
            details=search_details,
            expected=(f"<= {max_picks} picks",),
            actual=f"{rows} picks",
        )
    max_warp = max(profile.max_repeat_warp for profile in _AUTO_ORDER)
    max_weft = max(profile.max_repeat_weft for profile in _AUTO_ORDER)
    if columns > max_warp or rows > max_weft:
        raise DraftCapabilityError(
            ErrorCode.DRAFT_CAPABILITY_REPEAT,
            f"Pattern dimensions {columns}x{rows} exceed the largest seeded profile "
            f"repeat bound {max_warp}x{max_weft}.",
            resource="repeat",
            profile_id=AUTO_PROFILE,
            details={
                **search_details,
                "max_repeat_warp": max_warp,
                "max_repeat_weft": max_weft,
            },
            expected=(f"<= {max_warp}x{max_weft}",),
            actual=f"{columns}x{rows}",
        )
    max_shafts = max(profile.max_shafts for profile in _AUTO_ORDER)
    min_shafts = min(profile.min_shafts for profile in _AUTO_ORDER)
    max_required_shafts = max(
        _required_shaft_count(matrix, profile.heddle_capacity)
        for profile in _AUTO_ORDER
    )
    if max_required_shafts < min_shafts:
        raise DraftCapabilityError(
            ErrorCode.DRAFT_CAPABILITY_SHAFTS,
            f"Pattern requires {max_required_shafts} shaft(s) "
            f"({distinct_signatures} distinct column signature(s)); the smallest "
            f"seeded profile accepts at least {min_shafts} shafts.",
            resource="shafts",
            required=max_required_shafts,
            available=min_shafts,
            required_shafts=max_required_shafts,
            available_shafts=min_shafts,
            distinct_signatures=distinct_signatures,
            signature_count=distinct_signatures,
            profile_id=AUTO_PROFILE,
            details={
                **search_details,
                "min_seeded_shafts": min_shafts,
                "max_seeded_shafts": max_shafts,
            },
            expected=(f"{min_shafts}..{max_shafts} shafts",),
            actual=f"{max_required_shafts} required shaft(s)",
        )
    if max_required_shafts > max_shafts:
        raise DraftCapabilityError(
            ErrorCode.DRAFT_CAPABILITY_SHAFTS,
            f"Pattern requires {max_required_shafts} shaft(s) "
            f"({distinct_signatures} distinct column signatures); the largest "
            f"seeded profile supports {max_shafts} shafts.",
            resource="shafts",
            required=max_required_shafts,
            available=max_shafts,
            required_shafts=max_required_shafts,
            available_shafts=max_shafts,
            distinct_signatures=distinct_signatures,
            signature_count=distinct_signatures,
            profile_id=AUTO_PROFILE,
            details=search_details,
            expected=(f"{min_shafts}..{max_shafts} shafts",),
            actual=f"{max_required_shafts} required shaft(s)",
        )
    max_treadles = max(profile.max_treadles for profile in _AUTO_ORDER)
    if (
        effective.realization in (REALIZATION_TREADLE, REALIZATION_AUTO)
        and distinct_lifts > max_treadles
    ):
        raise DraftCapabilityError(
            ErrorCode.DRAFT_CAPABILITY_TREADLES,
            f"Pattern requires {distinct_lifts} distinct lift sets (one treadle per "
            f"pick); the largest seeded profile supports {max_treadles} treadles.",
            resource="treadles",
            required=distinct_lifts,
            available=max_treadles,
            required_treadles=distinct_lifts,
            available_treadles=max_treadles,
            distinct_signatures=distinct_signatures,
            signature_count=distinct_signatures,
            profile_id=AUTO_PROFILE,
            details=search_details,
            expected=(f"<= {max_treadles} treadles",),
            actual=f"{distinct_lifts} distinct lift set(s)",
        )
    raise DraftCapabilityError(
        ErrorCode.DRAFT_CAPABILITY_UNKNOWN,
        "No seeded loom profile satisfies the pattern within the search bound "
        f"(required shafts={distinct_signatures}, distinct lift sets={distinct_lifts}, "
        f"realization={effective.realization}); minimum requirement is unknown "
        "within search bound.",
        resource="profile_selection",
        profile_id=AUTO_PROFILE,
        distinct_signatures=distinct_signatures,
        signature_count=distinct_signatures,
        required_shafts=distinct_signatures,
        required_treadles=distinct_lifts,
        details=search_details,
        expected=("a seeded profile compatible with the pattern",),
        actual="unknown within search bound",
    )


def resolve_profile(
    profile: LoomProfile | str | Mapping[str, object] | None,
    pattern: PatternArtifact,
    *,
    options: DraftOptions | None = None,
) -> tuple[LoomProfile, str]:
    """Resolve explicit/auto profile and report the selection mode."""
    if profile is None:
        return auto_select_profile(pattern, options=options), "auto"
    if isinstance(profile, str) and profile == AUTO_PROFILE:
        return auto_select_profile(pattern, options=options), "auto"
    return resolve_explicit_profile(profile), "explicit"


__all__ = [
    "AUTO_PROFILE",
    "DEFAULT_PROFILE_ID",
    "PROFILE_VERSION",
    "SEEDED_PROFILES",
    "SEEDED_PROFILE_IDS",
    "auto_select_profile",
    "get_profile",
    "parse_profile_document",
    "resolve_explicit_profile",
    "resolve_profile",
]
