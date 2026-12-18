"""Draft generation options and minimal reed/beat-up metadata (P4 T4.1/T4.6)."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

from weave_drafts.errors import DraftConfigError

REALIZATION_AUTO = "auto"
REALIZATION_DIRECT = "direct_lift_plan"
REALIZATION_TREADLE = "treadle_tie_up"
REALIZATION_COMBINED = "direct_lift_plan+treadle_tie_up"
REALIZATION_CHOICES = (REALIZATION_AUTO, REALIZATION_DIRECT, REALIZATION_TREADLE)
REALIZATION_OUTPUTS = (REALIZATION_DIRECT, REALIZATION_COMBINED)

PICK_PROGRESSION = "sequential"
_REED_FIELDS = frozenset({"beat_up_enabled", "pick_progression", "reed_width_mm"})


@dataclass(frozen=True, slots=True)
class ReedMetadata:
    """Minimal simulator control metadata; not a physical reed/beat-up model.

    R1 only records whether the simulator performs the beat-up phase, the
    canonical sequential pick progression, and an optional reed width in
    millimetres (D-10 canonical unit). Widths are bounded only by being positive
    integers and by any configured ``LoomProfile.reed_width_mm``.
    """

    beat_up_enabled: bool = True
    pick_progression: str = PICK_PROGRESSION
    reed_width_mm: int | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.beat_up_enabled, bool):
            raise ValueError("beat_up_enabled must be a boolean")
        if self.pick_progression != PICK_PROGRESSION:
            raise ValueError(f"pick_progression must be {PICK_PROGRESSION!r} in R1")
        if self.reed_width_mm is not None and (
            isinstance(self.reed_width_mm, bool)
            or not isinstance(self.reed_width_mm, int)
            or self.reed_width_mm < 1
        ):
            raise ValueError("reed_width_mm must be a positive integer or None")

    def to_document(self) -> dict[str, object]:
        return {
            "beat_up_enabled": self.beat_up_enabled,
            "pick_progression": self.pick_progression,
            "reed_width_mm": self.reed_width_mm,
        }

    @classmethod
    def from_document(cls, value: object) -> ReedMetadata:
        if not isinstance(value, Mapping):
            raise ValueError("reed metadata must be an object")
        if any(not isinstance(key, str) for key in value):
            raise ValueError("reed metadata keys must be strings")
        raw: dict[str, object] = {str(key): item for key, item in value.items()}
        unknown = set(raw) - _REED_FIELDS
        if unknown:
            raise ValueError(
                "unknown reed metadata field(s): "
                + ", ".join(sorted(str(key) for key in unknown))
            )
        beat_up_raw = raw.get("beat_up_enabled", True)
        if not isinstance(beat_up_raw, bool):
            raise ValueError("reed.beat_up_enabled must be a boolean")
        progression_raw = raw.get("pick_progression", PICK_PROGRESSION)
        if not isinstance(progression_raw, str):
            raise ValueError("reed.pick_progression must be a string")
        width_raw = raw.get("reed_width_mm")
        if width_raw is not None and (
            isinstance(width_raw, bool)
            or not isinstance(width_raw, int)
            or width_raw < 1
        ):
            raise ValueError("reed.reed_width_mm must be a positive integer or None")
        return cls(
            beat_up_enabled=beat_up_raw,
            pick_progression=progression_raw,
            reed_width_mm=width_raw,
        )


@dataclass(frozen=True, slots=True)
class DraftOptions:
    """Generation options.

    ``realization`` is one of:

    - ``auto`` (default): produce tie-up/treadling when the profile supports
      treadles and has positive treadle capacity, otherwise fall back to the
      canonical direct lift plan when supported.
    - ``direct_lift_plan``: produce canonical direct lift only when the profile
      supports direct lift.
    - ``treadle_tie_up``: require one-treadle-per-pick tie-up/treadling.
    """

    realization: str = REALIZATION_AUTO
    reed: ReedMetadata | Mapping[str, object] | None = None

    def __post_init__(self) -> None:
        if self.realization not in REALIZATION_CHOICES:
            raise DraftConfigError(
                f"unsupported draft realization {self.realization!r}; "
                f"expected one of {REALIZATION_CHOICES}"
            )
        raw_reed = self.reed
        if raw_reed is None or isinstance(raw_reed, ReedMetadata):
            return
        if isinstance(raw_reed, Mapping):
            try:
                parsed = ReedMetadata.from_document(raw_reed)
            except ValueError as error:
                raise DraftConfigError(f"malformed reed metadata: {error}") from error
            object.__setattr__(self, "reed", parsed)
            return
        raise DraftConfigError("reed must be ReedMetadata, an object, or None")

    @property
    def require_treadle_realization(self) -> bool:
        return self.realization == REALIZATION_TREADLE

    def to_document(self) -> dict[str, object]:
        reed_document: object = None
        if isinstance(self.reed, ReedMetadata):
            reed_document = self.reed.to_document()
        return {
            "realization": self.realization,
            "reed": reed_document,
        }


__all__ = [
    "PICK_PROGRESSION",
    "REALIZATION_AUTO",
    "REALIZATION_CHOICES",
    "REALIZATION_COMBINED",
    "REALIZATION_DIRECT",
    "REALIZATION_OUTPUTS",
    "REALIZATION_TREADLE",
    "DraftOptions",
    "ReedMetadata",
]
