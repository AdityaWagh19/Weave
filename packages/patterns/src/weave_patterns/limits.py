"""Configurable bounds for pattern generation and transformations (Q-09)."""

from __future__ import annotations

from dataclasses import dataclass

from weave_domain.diagnostics import ErrorCode
from weave_domain.repeat import Repeat

from weave_patterns.errors import PatternError


@dataclass(frozen=True, slots=True)
class PatternLimits:
    max_repeat_warp: int = 256
    max_repeat_weft: int = 256
    max_dimension_warp: int = 256
    max_dimension_weft: int = 256
    max_transformations: int = 16

    def __post_init__(self) -> None:
        for name in (
            "max_repeat_warp",
            "max_repeat_weft",
            "max_dimension_warp",
            "max_dimension_weft",
            "max_transformations",
        ):
            if getattr(self, name) < 1:
                raise ValueError(f"{name} must be positive")

    def check_repeat(self, repeat: Repeat) -> None:
        if repeat.warp > self.max_repeat_warp or repeat.weft > self.max_repeat_weft:
            raise PatternError(
                ErrorCode.PATTERN_LIMIT_EXCEEDED,
                f"declared repeat {repeat.warp}x{repeat.weft} exceeds the configured "
                f"bounds {self.max_repeat_warp}x{self.max_repeat_weft}",
                expected=(f"<= {self.max_repeat_warp}x{self.max_repeat_weft}",),
                actual=f"{repeat.warp}x{repeat.weft}",
            )

    def check_dimensions(self, dimensions: Repeat) -> None:
        if (
            dimensions.warp > self.max_dimension_warp
            or dimensions.weft > self.max_dimension_weft
        ):
            raise PatternError(
                ErrorCode.PATTERN_LIMIT_EXCEEDED,
                f"generated dimensions {dimensions.warp}x{dimensions.weft} exceed the "
                f"configured bounds {self.max_dimension_warp}x{self.max_dimension_weft}",
                expected=(f"<= {self.max_dimension_warp}x{self.max_dimension_weft}",),
                actual=f"{dimensions.warp}x{dimensions.weft}",
            )


DEFAULT_LIMITS = PatternLimits()
