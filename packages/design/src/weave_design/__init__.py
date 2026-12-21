"""WEAVE creative design layer: motifs, lowering, previews and DesignSession."""

from __future__ import annotations

from weave_design.errors import DesignError, LoweringError, PreviewError, SessionError
from weave_design.lowering import (
    LIMITATION_MOTIF_CLIPPED,
    LIMITATION_PANEL_CLIPPED,
    LIMITATION_PANEL_OUT_OF_BOUNDS,
    LIMITATION_SEVERITIES,
    LOWERING_SCHEMA_VERSION,
    AppliedPlacement,
    CapabilityLimitation,
    CreativeIntent,
    LoweringResult,
    creative_intent_from_ir,
    creative_intent_from_spec,
    lower_pattern,
)
from weave_design.motifs import (
    MOTIF_SCHEMA_VERSION,
    MotifMask,
    build_motif_mask,
    resolve_colour,
)
from weave_design.preview import (
    DEFAULT_WARP_COLOUR,
    DEFAULT_WEFT_COLOUR,
    PREVIEW_SCHEMA_VERSION,
    DesignPreview,
    PreviewCell,
    build_design_preview,
    preview_summary,
    render_preview_svg,
)
from weave_design.realization import (
    LIMITATION_DRAFT_CAPABILITY,
    LIMITATION_DRAFT_FAILED,
    LIMITATION_SIMULATION_FAILED,
    LIMITATION_VALIDATION_FAILED,
    REALIZATION_SCHEMA_VERSION,
    RealizationResult,
    realize_design,
)
from weave_design.session import (
    SESSION_SCHEMA_VERSION,
    DesignSession,
    SessionEvent,
    SessionResult,
    SessionState,
)

__all__ = [
    "DEFAULT_WARP_COLOUR",
    "DEFAULT_WEFT_COLOUR",
    "LIMITATION_DRAFT_CAPABILITY",
    "LIMITATION_DRAFT_FAILED",
    "LIMITATION_MOTIF_CLIPPED",
    "LIMITATION_PANEL_CLIPPED",
    "LIMITATION_PANEL_OUT_OF_BOUNDS",
    "LIMITATION_SEVERITIES",
    "LIMITATION_SIMULATION_FAILED",
    "LIMITATION_VALIDATION_FAILED",
    "LOWERING_SCHEMA_VERSION",
    "MOTIF_SCHEMA_VERSION",
    "PREVIEW_SCHEMA_VERSION",
    "REALIZATION_SCHEMA_VERSION",
    "SESSION_SCHEMA_VERSION",
    "AppliedPlacement",
    "CapabilityLimitation",
    "CreativeIntent",
    "DesignError",
    "DesignPreview",
    "DesignSession",
    "LoweringError",
    "LoweringResult",
    "MotifMask",
    "PreviewCell",
    "PreviewError",
    "RealizationResult",
    "SessionError",
    "SessionEvent",
    "SessionResult",
    "SessionState",
    "build_design_preview",
    "build_motif_mask",
    "creative_intent_from_ir",
    "creative_intent_from_spec",
    "lower_pattern",
    "preview_summary",
    "realize_design",
    "render_preview_svg",
    "resolve_colour",
]
