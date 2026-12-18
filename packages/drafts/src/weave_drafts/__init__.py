"""WEAVE deterministic draft generation, loom profiles and verification (P4)."""

from __future__ import annotations

from weave_drafts.artifact import (
    DOMAIN_REVIEW_STATUS,
    DRAFT_ALGORITHM,
    DRAFT_ALGORITHM_VERSION,
    DRAFT_COMPILER_VERSION,
    DRAFT_SCHEMA_VERSION,
    DraftArtifact,
)
from weave_drafts.errors import (
    DraftArtifactError,
    DraftCapabilityError,
    DraftConfigError,
    DraftError,
    DraftProfileError,
    DraftVerificationError,
)
from weave_drafts.generation import (
    DraftResult,
    ProfileLike,
    build_draft,
    generate_draft,
)
from weave_drafts.lift_plan import LiftPlan, build_lift_plan
from weave_drafts.options import (
    PICK_PROGRESSION,
    REALIZATION_AUTO,
    REALIZATION_CHOICES,
    REALIZATION_COMBINED,
    REALIZATION_DIRECT,
    REALIZATION_OUTPUTS,
    REALIZATION_TREADLE,
    DraftOptions,
    ReedMetadata,
)
from weave_drafts.profiles import (
    AUTO_PROFILE,
    DEFAULT_PROFILE_ID,
    PROFILE_VERSION,
    SEEDED_PROFILE_IDS,
    SEEDED_PROFILES,
    auto_select_profile,
    get_profile,
    parse_profile_document,
    resolve_explicit_profile,
    resolve_profile,
)
from weave_drafts.threading import ShaftGroup, ShaftGrouping, group_by_column_signature
from weave_drafts.treadles import (
    TieUpMap,
    TreadleRealization,
    canonical_lift_set,
    distinct_lift_sets,
    realize_treadles,
)
from weave_drafts.verification import (
    build_draft_context,
    draft_context_document,
    ensure_draft_valid,
    profile_payload,
    verify_draft,
)

__all__ = [
    "AUTO_PROFILE",
    "DEFAULT_PROFILE_ID",
    "DOMAIN_REVIEW_STATUS",
    "DRAFT_ALGORITHM",
    "DRAFT_ALGORITHM_VERSION",
    "DRAFT_COMPILER_VERSION",
    "DRAFT_SCHEMA_VERSION",
    "PICK_PROGRESSION",
    "PROFILE_VERSION",
    "REALIZATION_AUTO",
    "REALIZATION_CHOICES",
    "REALIZATION_COMBINED",
    "REALIZATION_DIRECT",
    "REALIZATION_OUTPUTS",
    "REALIZATION_TREADLE",
    "SEEDED_PROFILES",
    "SEEDED_PROFILE_IDS",
    "DraftArtifact",
    "DraftArtifactError",
    "DraftCapabilityError",
    "DraftConfigError",
    "DraftError",
    "DraftOptions",
    "DraftProfileError",
    "DraftResult",
    "DraftVerificationError",
    "LiftPlan",
    "ProfileLike",
    "ReedMetadata",
    "ShaftGroup",
    "ShaftGrouping",
    "TieUpMap",
    "TreadleRealization",
    "auto_select_profile",
    "build_draft",
    "build_draft_context",
    "build_lift_plan",
    "canonical_lift_set",
    "distinct_lift_sets",
    "draft_context_document",
    "ensure_draft_valid",
    "generate_draft",
    "get_profile",
    "group_by_column_signature",
    "parse_profile_document",
    "profile_payload",
    "realize_treadles",
    "resolve_explicit_profile",
    "resolve_profile",
    "verify_draft",
]
