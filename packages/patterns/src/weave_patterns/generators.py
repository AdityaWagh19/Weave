"""Frozen R1 structure generators (D-11, P2 T2.1-T2.7).

Every generator produces an immutable, unvalidated PatternArtifact. Generators
consume declared structural parameters; they never infer structural dimensions
from the requested generated region.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Protocol

from weave_domain.diagnostics import Diagnostic, ErrorCode
from weave_domain.matrix import Matrix
from weave_domain.repeat import Repeat

from weave_patterns.artifact import (
    PATTERN_GENERATOR_VERSION,
    GeneratorInfo,
    PatternArtifact,
    YarnMetadata,
    create_artifact,
    freeze_data,
)
from weave_patterns.errors import PatternError, diagnostic
from weave_patterns.limits import DEFAULT_LIMITS, PatternLimits
from weave_patterns.metrics import CONVENTION_NOTES, build_metadata
from weave_patterns.types import StructureMetadata, SupportResult


class PatternGenerator(Protocol):
    @property
    def family(self) -> str: ...

    @property
    def variant(self) -> str: ...

    @property
    def version(self) -> str: ...

    @property
    def limitations(self) -> tuple[str, ...]: ...

    @property
    def convention_notes(self) -> tuple[str, ...]: ...

    def supports(
        self,
        family: str,
        variant: str | None,
        params: Mapping[str, object],
    ) -> SupportResult: ...

    def validate_parameters(
        self,
        params: Mapping[str, object],
        repeat: Repeat,
        dimensions: Repeat | None = None,
        *,
        limits: PatternLimits = DEFAULT_LIMITS,
    ) -> list[Diagnostic]: ...

    def generate(
        self,
        params: Mapping[str, object],
        repeat: Repeat,
        dimensions: Repeat | None = None,
        *,
        ir_hash: str | None = None,
        yarn_systems: tuple[YarnMetadata, ...] = (),
        limits: PatternLimits = DEFAULT_LIMITS,
    ) -> PatternArtifact: ...

    def describe(self, artifact: PatternArtifact) -> StructureMetadata: ...


TWILL_DEFINITIONS: Mapping[str, tuple[int, int, int]] = {
    "2/2": (4, 2, 2),
    "2/1": (3, 2, 1),
    "3/1": (4, 3, 1),
}
SATIN_DEFINITIONS: Mapping[str, tuple[int, int]] = {
    "5-end": (5, 2),
    "8-end": (8, 3),
}
DIRECTIONS = ("left", "right")
FACES = ("warp", "weft")


def _int_value(value: object, name: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise PatternError(
            ErrorCode.PATTERN_INVALID_PARAMETER,
            f"Parameter {name!r} must be an integer.",
            expected=("integer",),
            actual=type(value).__name__,
        )
    return value


def _str_value(value: object, name: str) -> str:
    if not isinstance(value, str):
        raise PatternError(
            ErrorCode.PATTERN_INVALID_PARAMETER,
            f"Parameter {name!r} must be a string.",
            expected=("string",),
            actual=type(value).__name__,
        )
    return value


def _reject_unknown(params: Mapping[str, object], allowed: tuple[str, ...]) -> None:
    unknown = sorted(set(params) - set(allowed))
    if unknown:
        raise PatternError(
            ErrorCode.PATTERN_INVALID_PARAMETER,
            f"Unknown pattern parameter(s): {', '.join(unknown)}.",
            expected=allowed,
            actual=", ".join(unknown),
        )


def _resolved_dimensions(repeat: Repeat, dimensions: Repeat | None) -> Repeat:
    requested = dimensions or repeat
    if (
        requested.warp % repeat.warp != 0
        or requested.weft % repeat.weft != 0
    ):
        raise PatternError(
            ErrorCode.PATTERN_INVALID_REPEAT,
            "Generated dimensions must be whole multiples of the declared repeat "
            f"({requested.warp}x{requested.weft} vs {repeat.warp}x{repeat.weft}).",
            expected=(f"multiples of {repeat.warp}x{repeat.weft}",),
            actual=f"{requested.warp}x{requested.weft}",
        )
    return requested


def _check_common(
    repeat: Repeat,
    dimensions: Repeat | None,
    limits: PatternLimits,
) -> tuple[Repeat, list[Diagnostic]]:
    diagnostics: list[Diagnostic] = []
    try:
        limits.check_repeat(repeat)
    except PatternError as error:
        diagnostics.append(error.to_diagnostic())
    requested = dimensions or repeat
    try:
        limits.check_dimensions(requested)
    except PatternError as error:
        diagnostics.append(error.to_diagnostic())
    if requested.warp % repeat.warp != 0 or requested.weft % repeat.weft != 0:
        diagnostics.append(
            diagnostic(
                ErrorCode.PATTERN_INVALID_REPEAT,
                "Generated dimensions must be whole multiples of the declared repeat "
                f"({requested.warp}x{requested.weft} vs {repeat.warp}x{repeat.weft}).",
                expected=(f"multiples of {repeat.warp}x{repeat.weft}",),
                actual=f"{requested.warp}x{requested.weft}",
            )
        )
    return requested, diagnostics


def _require_multiple(
    repeat: Repeat,
    unit_warp: int,
    unit_weft: int,
    name: str,
) -> None:
    if repeat.warp % unit_warp != 0 or repeat.weft % unit_weft != 0:
        raise PatternError(
            ErrorCode.PATTERN_INVALID_REPEAT,
            f"{name} requires a declared repeat that is a whole multiple of "
            f"{unit_warp}x{unit_weft}.",
            expected=(f"multiple of {unit_warp}x{unit_weft}",),
            actual=f"{repeat.warp}x{repeat.weft}",
        )


def _tile_to(block: Matrix, target: Repeat) -> Matrix:
    warp_factor = target.warp // block.columns
    weft_factor = target.weft // block.rows
    if warp_factor < 1 or weft_factor < 1:
        raise PatternError(
            ErrorCode.PATTERN_INVALID_REPEAT,
            "Requested dimensions are smaller than the structural repeat block.",
        )
    return block.tile(warp_factor, weft_factor)


def _fail_if_errors(diagnostics: list[Diagnostic]) -> None:
    if diagnostics:
        first = diagnostics[0]
        raise PatternError(
            first.code,
            first.message,
            expected=first.expected,
            actual=first.actual,
        )


def _twill_parameters(
    variant: str,
    params: Mapping[str, object],
    *,
    require_variant_definition: bool = True,
) -> tuple[int, int, int, int, str]:
    """Return (period, warp_over, weft_over, step, direction) for a twill variant."""
    if require_variant_definition and variant not in TWILL_DEFINITIONS:
        raise PatternError(
            ErrorCode.PATTERN_UNKNOWN_VARIANT,
            f"Unsupported twill variant {variant!r}.",
            expected=tuple(TWILL_DEFINITIONS),
            actual=variant,
        )
    allowed = ("warp_over", "weft_over", "step", "direction")
    _reject_unknown(params, allowed)
    definition = TWILL_DEFINITIONS[variant]
    period, expected_warp_over, expected_weft_over = definition
    warp_over = (
        _int_value(params["warp_over"], "warp_over")
        if "warp_over" in params
        else expected_warp_over
    )
    weft_over = (
        _int_value(params["weft_over"], "weft_over")
        if "weft_over" in params
        else expected_weft_over
    )
    step = _int_value(params["step"], "step") if "step" in params else 1
    direction = (
        _str_value(params["direction"], "direction")
        if "direction" in params
        else "right"
    )
    if (warp_over, weft_over) != (expected_warp_over, expected_weft_over):
        raise PatternError(
            ErrorCode.PATTERN_INVALID_PARAMETER,
            f"Twill {variant} requires warp_over={expected_warp_over} and "
            f"weft_over={expected_weft_over}.",
            expected=(f"{expected_warp_over}/{expected_weft_over}",),
            actual=f"{warp_over}/{weft_over}",
        )
    if step != 1:
        raise PatternError(
            ErrorCode.PATTERN_INVALID_PARAMETER,
            "R1 twill structures require step 1.",
            expected=("1",),
            actual=str(step),
        )
    if direction not in DIRECTIONS:
        raise PatternError(
            ErrorCode.PATTERN_INVALID_PARAMETER,
            f"Unknown twill direction {direction!r}.",
            expected=DIRECTIONS,
            actual=direction,
        )
    return period, warp_over, weft_over, step, direction


def _twill_block(
    period: int,
    warp_over: int,
    direction: str,
) -> Matrix:
    rows: list[str] = []
    for pick in range(period):
        row = []
        for end in range(period):
            offset = end - pick if direction == "right" else end + pick
            row.append("1" if offset % period < warp_over else "0")
        rows.append("".join(row))
    return Matrix.from_rows(rows)


def _reverse_columns(matrix: Matrix) -> Matrix:
    return Matrix.from_rows(tuple(row[::-1] for row in matrix.to_rows()))


def _reverse_rows(matrix: Matrix) -> Matrix:
    return Matrix.from_rows(tuple(reversed(matrix.to_rows())))


@dataclass(frozen=True, slots=True)
class PlainGenerator:
    family: str = "plain"
    variant: str = "plain"
    version: str = PATTERN_GENERATOR_VERSION
    limitations: tuple[str, ...] = (
        "plain derivatives (basket/rib) are separate families or deferred",
    )
    convention_notes: tuple[str, ...] = (
        *CONVENTION_NOTES,
        "M[j,i] = 1 iff (i + j) mod 2 == 0; declared repeat dimensions are even",
    )

    def supports(
        self,
        family: str,
        variant: str | None,
        params: Mapping[str, object],
    ) -> SupportResult:
        del params
        if family != self.family:
            return SupportResult(False, f"generator handles family {self.family!r}")
        if variant not in (None, self.variant):
            return SupportResult(False, f"unsupported plain variant {variant!r}")
        return SupportResult(True)

    def validate_parameters(
        self,
        params: Mapping[str, object],
        repeat: Repeat,
        dimensions: Repeat | None = None,
        *,
        limits: PatternLimits = DEFAULT_LIMITS,
    ) -> list[Diagnostic]:
        diagnostics: list[Diagnostic] = []
        try:
            _reject_unknown(params, ("colour_sequence", "colour_repeat"))
        except PatternError as error:
            diagnostics.append(error.to_diagnostic())
        _, common = _check_common(repeat, dimensions, limits)
        diagnostics.extend(common)
        if repeat.warp < 2 or repeat.weft < 2 or repeat.warp % 2 or repeat.weft % 2:
            diagnostics.append(
                diagnostic(
                    ErrorCode.PATTERN_INVALID_REPEAT,
                    "Plain weave requires a declared repeat of at least 2x2 with "
                    "even warp and weft dimensions.",
                    expected=("even dimensions >= 2x2",),
                    actual=f"{repeat.warp}x{repeat.weft}",
                )
            )
        return diagnostics

    def generate(
        self,
        params: Mapping[str, object],
        repeat: Repeat,
        dimensions: Repeat | None = None,
        *,
        ir_hash: str | None = None,
        yarn_systems: tuple[YarnMetadata, ...] = (),
        limits: PatternLimits = DEFAULT_LIMITS,
    ) -> PatternArtifact:
        _fail_if_errors(self.validate_parameters(params, repeat, dimensions, limits=limits))
        target = _resolved_dimensions(repeat, dimensions)
        _require_multiple(repeat, 2, 2, "Plain weave")
        block = Matrix.from_rows(("10", "01"))
        matrix = _tile_to(block, target)
        effective = {
            key: freeze_data(value)
            for key, value in sorted(params.items())
            if key in ("colour_sequence", "colour_repeat")
        }
        return create_artifact(
            matrix=matrix,
            declared_repeat=repeat,
            generator=GeneratorInfo(self.family, self.variant, self.version),
            parameters=effective,
            ir_hash=ir_hash,
            yarn_systems=yarn_systems,
            warnings=(),
        )

    def describe(self, artifact: PatternArtifact) -> StructureMetadata:
        return build_metadata(
            artifact,
            limitations=self.limitations,
            convention_notes=self.convention_notes,
        )


@dataclass(frozen=True, slots=True)
class BasketGenerator:
    family: str = "basket"
    variant: str = "2/2"
    version: str = PATTERN_GENERATOR_VERSION
    limitations: tuple[str, ...] = (
        "R1 fixes the basket block size at 2x2; rib and other block sizes are deferred",
    )
    convention_notes: tuple[str, ...] = (
        *CONVENTION_NOTES,
        "2/2 basket treats each 2x2 block as one plain-weave cell; "
        "M[j,i] = plain(floor(j/2), floor(i/2))",
    )

    def supports(
        self,
        family: str,
        variant: str | None,
        params: Mapping[str, object],
    ) -> SupportResult:
        del params
        if family != self.family:
            return SupportResult(False, f"generator handles family {self.family!r}")
        if variant not in (None, self.variant):
            return SupportResult(False, f"unsupported basket variant {variant!r}")
        return SupportResult(True)

    def validate_parameters(
        self,
        params: Mapping[str, object],
        repeat: Repeat,
        dimensions: Repeat | None = None,
        *,
        limits: PatternLimits = DEFAULT_LIMITS,
    ) -> list[Diagnostic]:
        diagnostics: list[Diagnostic] = []
        try:
            _reject_unknown(params, ("colour_sequence",))
        except PatternError as error:
            diagnostics.append(error.to_diagnostic())
        _, common = _check_common(repeat, dimensions, limits)
        diagnostics.extend(common)
        if repeat.warp % 4 or repeat.weft % 4 or repeat.warp < 4 or repeat.weft < 4:
            diagnostics.append(
                diagnostic(
                    ErrorCode.PATTERN_INVALID_REPEAT,
                    "2/2 basket weave requires a declared repeat that is a whole "
                    "multiple of 4x4.",
                    expected=("multiple of 4x4",),
                    actual=f"{repeat.warp}x{repeat.weft}",
                )
            )
        return diagnostics

    def generate(
        self,
        params: Mapping[str, object],
        repeat: Repeat,
        dimensions: Repeat | None = None,
        *,
        ir_hash: str | None = None,
        yarn_systems: tuple[YarnMetadata, ...] = (),
        limits: PatternLimits = DEFAULT_LIMITS,
    ) -> PatternArtifact:
        _fail_if_errors(self.validate_parameters(params, repeat, dimensions, limits=limits))
        target = _resolved_dimensions(repeat, dimensions)
        _require_multiple(repeat, 4, 4, "2/2 basket weave")
        block = Matrix.from_rows(("1100", "1100", "0011", "0011"))
        matrix = _tile_to(block, target)
        effective = {
            key: freeze_data(value)
            for key, value in sorted(params.items())
            if key == "colour_sequence"
        }
        return create_artifact(
            matrix=matrix,
            declared_repeat=repeat,
            generator=GeneratorInfo(self.family, self.variant, self.version),
            parameters=effective,
            ir_hash=ir_hash,
            yarn_systems=yarn_systems,
            warnings=(),
        )

    def describe(self, artifact: PatternArtifact) -> StructureMetadata:
        return build_metadata(
            artifact,
            limitations=self.limitations,
            convention_notes=self.convention_notes,
        )


@dataclass(frozen=True, slots=True)
class TwillGenerator:
    variant: str
    family: str = "twill"
    version: str = PATTERN_GENERATOR_VERSION
    limitations: tuple[str, ...] = (
        "arbitrary step values, broken twill, 1/3, 3/3 and the SRS 8x8 step-2 "
        "example are not R1 twills",
    )
    convention_notes: tuple[str, ...] = (
        *CONVENTION_NOTES,
        "right twill: M[j,i] = 1 iff ((i - s*j) mod n) < k; "
        "left twill uses ((i + s*j) mod n) < k",
    )

    def __post_init__(self) -> None:
        if self.variant not in TWILL_DEFINITIONS:
            raise ValueError(f"unknown twill variant {self.variant!r}")

    def supports(
        self,
        family: str,
        variant: str | None,
        params: Mapping[str, object],
    ) -> SupportResult:
        del params
        if family != self.family:
            return SupportResult(False, f"generator handles family {self.family!r}")
        if variant not in (None, self.variant):
            return SupportResult(False, f"unsupported twill variant {variant!r}")
        return SupportResult(True)

    def validate_parameters(
        self,
        params: Mapping[str, object],
        repeat: Repeat,
        dimensions: Repeat | None = None,
        *,
        limits: PatternLimits = DEFAULT_LIMITS,
    ) -> list[Diagnostic]:
        diagnostics: list[Diagnostic] = []
        try:
            period, _, _, _, _ = _twill_parameters(self.variant, params)
        except PatternError as error:
            diagnostics.append(error.to_diagnostic())
            period = TWILL_DEFINITIONS[self.variant][0]
        _, common = _check_common(repeat, dimensions, limits)
        diagnostics.extend(common)
        if repeat.warp % period != 0 or repeat.weft % period != 0:
            diagnostics.append(
                diagnostic(
                    ErrorCode.PATTERN_INVALID_REPEAT,
                    f"Twill {self.variant} requires a declared repeat that is a "
                    f"whole multiple of {period}x{period}.",
                    expected=(f"whole multiple of {period}x{period}",),
                    actual=f"{repeat.warp}x{repeat.weft}",
                )
            )
        return diagnostics

    def generate(
        self,
        params: Mapping[str, object],
        repeat: Repeat,
        dimensions: Repeat | None = None,
        *,
        ir_hash: str | None = None,
        yarn_systems: tuple[YarnMetadata, ...] = (),
        limits: PatternLimits = DEFAULT_LIMITS,
    ) -> PatternArtifact:
        _fail_if_errors(self.validate_parameters(params, repeat, dimensions, limits=limits))
        period, warp_over, weft_over, step, direction = _twill_parameters(
            self.variant, params
        )
        target = _resolved_dimensions(repeat, dimensions)
        _require_multiple(repeat, period, period, "Twill weave")
        block = _twill_block(period, warp_over, direction)
        matrix = _tile_to(block, target)
        effective = {
            "direction": direction,
            "step": step,
            "warp_over": warp_over,
            "weft_over": weft_over,
        }
        return create_artifact(
            matrix=matrix,
            declared_repeat=repeat,
            generator=GeneratorInfo(self.family, self.variant, self.version),
            parameters=effective,
            ir_hash=ir_hash,
            yarn_systems=yarn_systems,
            warnings=(),
        )

    def describe(self, artifact: PatternArtifact) -> StructureMetadata:
        return build_metadata(
            artifact,
            limitations=self.limitations,
            convention_notes=self.convention_notes,
        )


@dataclass(frozen=True, slots=True)
class SatinGenerator:
    variant: str
    family: str = "satin"
    version: str = PATTERN_GENERATOR_VERSION
    limitations: tuple[str, ...] = (
        "only named 5-end move 2 and 8-end move 3 variants are R1; "
        "arbitrary satin moves are unsupported",
        "long floats are intrinsic; domain review of face/binding convention is pending",
    )
    convention_notes: tuple[str, ...] = (
        *CONVENTION_NOTES,
        "warp satin: M[j,i] = 0 iff (i - s*j) mod n == 0 else 1; "
        "weft sateen is the complement",
    )

    def __post_init__(self) -> None:
        if self.variant not in SATIN_DEFINITIONS:
            raise ValueError(f"unknown satin variant {self.variant!r}")

    def supports(
        self,
        family: str,
        variant: str | None,
        params: Mapping[str, object],
    ) -> SupportResult:
        del params
        if family != self.family:
            return SupportResult(False, f"generator handles family {self.family!r}")
        if variant not in (None, self.variant):
            return SupportResult(False, f"unsupported satin variant {variant!r}")
        return SupportResult(True)

    def _effective(
        self, params: Mapping[str, object]
    ) -> tuple[int, int, str]:
        _reject_unknown(params, ("move", "face"))
        period, expected_move = SATIN_DEFINITIONS[self.variant]
        move = _int_value(params["move"], "move") if "move" in params else expected_move
        face = _str_value(params["face"], "face") if "face" in params else "warp"
        if move != expected_move:
            raise PatternError(
                ErrorCode.PATTERN_INVALID_PARAMETER,
                f"Satin {self.variant} requires move {expected_move}.",
                expected=(str(expected_move),),
                actual=str(move),
            )
        if face not in FACES:
            raise PatternError(
                ErrorCode.PATTERN_INVALID_PARAMETER,
                f"Unknown satin face {face!r}.",
                expected=FACES,
                actual=face,
            )
        return period, move, face

    def validate_parameters(
        self,
        params: Mapping[str, object],
        repeat: Repeat,
        dimensions: Repeat | None = None,
        *,
        limits: PatternLimits = DEFAULT_LIMITS,
    ) -> list[Diagnostic]:
        diagnostics: list[Diagnostic] = []
        try:
            period, _, _ = self._effective(params)
        except PatternError as error:
            diagnostics.append(error.to_diagnostic())
            period = SATIN_DEFINITIONS[self.variant][0]
        _, common = _check_common(repeat, dimensions, limits)
        diagnostics.extend(common)
        if repeat.warp != period or repeat.weft != period:
            diagnostics.append(
                diagnostic(
                    ErrorCode.PATTERN_INVALID_REPEAT,
                    f"Satin {self.variant} requires a {period}x{period} declared repeat.",
                    expected=(f"{period}x{period}",),
                    actual=f"{repeat.warp}x{repeat.weft}",
                )
            )
        return diagnostics

    def generate(
        self,
        params: Mapping[str, object],
        repeat: Repeat,
        dimensions: Repeat | None = None,
        *,
        ir_hash: str | None = None,
        yarn_systems: tuple[YarnMetadata, ...] = (),
        limits: PatternLimits = DEFAULT_LIMITS,
    ) -> PatternArtifact:
        _fail_if_errors(self.validate_parameters(params, repeat, dimensions, limits=limits))
        period, move, face = self._effective(params)
        target = _resolved_dimensions(repeat, dimensions)
        rows: list[str] = []
        for pick in range(period):
            row = []
            for end in range(period):
                binding = (end - move * pick) % period == 0
                value = binding if face == "weft" else not binding
                row.append("1" if value else "0")
            rows.append("".join(row))
        matrix = _tile_to(Matrix.from_rows(rows), target)
        effective = {"face": face, "move": move}
        return create_artifact(
            matrix=matrix,
            declared_repeat=repeat,
            generator=GeneratorInfo(self.family, self.variant, self.version),
            parameters=effective,
            ir_hash=ir_hash,
            yarn_systems=yarn_systems,
            warnings=(),
        )

    def describe(self, artifact: PatternArtifact) -> StructureMetadata:
        return build_metadata(
            artifact,
            limitations=self.limitations,
            convention_notes=self.convention_notes,
        )


@dataclass(frozen=True, slots=True)
class DiamondGenerator:
    variant: str
    family: str = "diamond"
    version: str = PATTERN_GENERATOR_VERSION
    limitations: tuple[str, ...] = (
        "diamond is a derived 2n x 2n block mirror of a base twill; seam review is pending",
    )
    convention_notes: tuple[str, ...] = (
        *CONVENTION_NOTES,
        "diamond block = [[T, mirror_cols(T)], [mirror_rows(T), mirror_both(T)]]",
    )

    def __post_init__(self) -> None:
        if self.variant not in TWILL_DEFINITIONS:
            raise ValueError(f"unknown diamond variant {self.variant!r}")

    def supports(
        self,
        family: str,
        variant: str | None,
        params: Mapping[str, object],
    ) -> SupportResult:
        del params
        if family != self.family:
            return SupportResult(False, f"generator handles family {self.family!r}")
        if variant not in (None, self.variant):
            return SupportResult(False, f"unsupported diamond variant {variant!r}")
        return SupportResult(True)

    def _effective(
        self, params: Mapping[str, object]
    ) -> tuple[int, int, int, int, str, int]:
        if "base" not in params:
            raise PatternError(
                ErrorCode.PATTERN_INVALID_PARAMETER,
                "Diamond requires base: twill.",
                expected=("twill",),
                actual="missing",
            )
        if _str_value(params["base"], "base") != "twill":
            raise PatternError(
                ErrorCode.PATTERN_INVALID_PARAMETER,
                "Diamond base must be 'twill'.",
                expected=("twill",),
                actual=_str_value(params["base"], "base"),
            )
        allowed = ("base", "warp_over", "weft_over", "step", "direction", "block")
        _reject_unknown(params, allowed)
        twill_params = {
            key: params[key]
            for key in ("warp_over", "weft_over", "step", "direction")
            if key in params
        }
        period, warp_over, weft_over, step, direction = _twill_parameters(
            self.variant, twill_params
        )
        block = (
            _int_value(params["block"], "block") if "block" in params else period
        )
        if block != period:
            raise PatternError(
                ErrorCode.PATTERN_INVALID_PARAMETER,
                f"Diamond block must equal the base twill period {period}.",
                expected=(str(period),),
                actual=str(block),
            )
        return period, warp_over, weft_over, step, direction, block

    def _block(self, period: int, warp_over: int, direction: str) -> Matrix:
        twill = _twill_block(period, warp_over, direction)
        top = tuple(
            left + right
            for left, right in zip(
                twill.to_rows(), _reverse_columns(twill).to_rows(), strict=True
            )
        )
        bottom = tuple(
            left + right
            for left, right in zip(
                _reverse_rows(twill).to_rows(),
                _reverse_columns(_reverse_rows(twill)).to_rows(),
                strict=True,
            )
        )
        return Matrix.from_rows(top + bottom)

    def validate_parameters(
        self,
        params: Mapping[str, object],
        repeat: Repeat,
        dimensions: Repeat | None = None,
        *,
        limits: PatternLimits = DEFAULT_LIMITS,
    ) -> list[Diagnostic]:
        diagnostics: list[Diagnostic] = []
        try:
            period, _, _, _, _, _ = self._effective(params)
        except PatternError as error:
            diagnostics.append(error.to_diagnostic())
            period = TWILL_DEFINITIONS[self.variant][0]
        _, common = _check_common(repeat, dimensions, limits)
        diagnostics.extend(common)
        unit = 2 * period
        if repeat.warp % unit or repeat.weft % unit or repeat.warp < unit or repeat.weft < unit:
            diagnostics.append(
                diagnostic(
                    ErrorCode.PATTERN_INVALID_REPEAT,
                    f"Diamond {self.variant} requires a declared repeat that is a "
                    f"whole multiple of {unit}x{unit} (2n x 2n).",
                    expected=(f"multiple of {unit}x{unit}",),
                    actual=f"{repeat.warp}x{repeat.weft}",
                )
            )
        return diagnostics

    def generate(
        self,
        params: Mapping[str, object],
        repeat: Repeat,
        dimensions: Repeat | None = None,
        *,
        ir_hash: str | None = None,
        yarn_systems: tuple[YarnMetadata, ...] = (),
        limits: PatternLimits = DEFAULT_LIMITS,
    ) -> PatternArtifact:
        _fail_if_errors(self.validate_parameters(params, repeat, dimensions, limits=limits))
        period, warp_over, weft_over, step, direction, block = self._effective(params)
        target = _resolved_dimensions(repeat, dimensions)
        _require_multiple(repeat, 2 * period, 2 * period, "Diamond weave")
        matrix = _tile_to(self._block(period, warp_over, direction), target)
        effective = {
            "base": "twill",
            "block": block,
            "direction": direction,
            "step": step,
            "warp_over": warp_over,
            "weft_over": weft_over,
        }
        return create_artifact(
            matrix=matrix,
            declared_repeat=repeat,
            generator=GeneratorInfo(self.family, self.variant, self.version),
            parameters=effective,
            ir_hash=ir_hash,
            yarn_systems=yarn_systems,
            warnings=(),
        )

    def describe(self, artifact: PatternArtifact) -> StructureMetadata:
        return build_metadata(
            artifact,
            limitations=self.limitations,
            convention_notes=self.convention_notes,
        )


@dataclass(frozen=True, slots=True)
class HerringboneGenerator:
    variant: str
    family: str = "herringbone"
    version: str = PATTERN_GENERATOR_VERSION
    limitations: tuple[str, ...] = (
        "herringbone alternates right/left base twill across block_width b; "
        "seam review is pending",
    )
    convention_notes: tuple[str, ...] = (
        *CONVENTION_NOTES,
        "herringbone repeat width 2b and height n; even blocks use right twill, "
        "odd blocks use left twill with i_local = i mod b",
    )

    def __post_init__(self) -> None:
        if self.variant not in TWILL_DEFINITIONS:
            raise ValueError(f"unknown herringbone variant {self.variant!r}")

    def supports(
        self,
        family: str,
        variant: str | None,
        params: Mapping[str, object],
    ) -> SupportResult:
        del params
        if family != self.family:
            return SupportResult(False, f"generator handles family {self.family!r}")
        if variant not in (None, self.variant):
            return SupportResult(False, f"unsupported herringbone variant {variant!r}")
        return SupportResult(True)

    def _effective(
        self, params: Mapping[str, object]
    ) -> tuple[int, int, int, int, str, int]:
        if "base" not in params:
            raise PatternError(
                ErrorCode.PATTERN_INVALID_PARAMETER,
                "Herringbone requires base: twill.",
                expected=("twill",),
                actual="missing",
            )
        if _str_value(params["base"], "base") != "twill":
            raise PatternError(
                ErrorCode.PATTERN_INVALID_PARAMETER,
                "Herringbone base must be 'twill'.",
                expected=("twill",),
                actual=_str_value(params["base"], "base"),
            )
        allowed = ("base", "warp_over", "weft_over", "step", "direction", "block")
        _reject_unknown(params, allowed)
        twill_params = {
            key: params[key]
            for key in ("warp_over", "weft_over", "step", "direction")
            if key in params
        }
        period, warp_over, weft_over, step, direction = _twill_parameters(
            self.variant, twill_params
        )
        block = _int_value(params["block"], "block") if "block" in params else 4
        if block < 1:
            raise PatternError(
                ErrorCode.PATTERN_INVALID_PARAMETER,
                "Herringbone block width must be positive.",
                expected=("positive integer",),
                actual=str(block),
            )
        return period, warp_over, weft_over, step, direction, block

    def _block(
        self,
        period: int,
        warp_over: int,
        block: int,
        direction: str,
    ) -> Matrix:
        rows: list[str] = []
        for pick in range(period):
            row: list[str] = []
            for end in range(2 * block):
                block_index = end // block
                local = end % block
                even_direction = direction
                odd_direction = "left" if direction == "right" else "right"
                block_direction = (
                    even_direction if block_index % 2 == 0 else odd_direction
                )
                offset = local - pick if block_direction == "right" else local + pick
                row.append("1" if offset % period < warp_over else "0")
            rows.append("".join(row))
        return Matrix.from_rows(rows)

    def validate_parameters(
        self,
        params: Mapping[str, object],
        repeat: Repeat,
        dimensions: Repeat | None = None,
        *,
        limits: PatternLimits = DEFAULT_LIMITS,
    ) -> list[Diagnostic]:
        diagnostics: list[Diagnostic] = []
        try:
            period, _, _, _, _, block = self._effective(params)
        except PatternError as error:
            diagnostics.append(error.to_diagnostic())
            period = TWILL_DEFINITIONS[self.variant][0]
            block = 4
        _, common = _check_common(repeat, dimensions, limits)
        diagnostics.extend(common)
        unit_warp = 2 * block
        unit_weft = period
        if (
            repeat.warp % unit_warp
            or repeat.weft % unit_weft
            or repeat.warp < unit_warp
            or repeat.weft < unit_weft
        ):
            diagnostics.append(
                diagnostic(
                    ErrorCode.PATTERN_INVALID_REPEAT,
                    f"Herringbone {self.variant} requires a declared repeat that is "
                    f"a whole multiple of {unit_warp}x{unit_weft} (2b x n).",
                    expected=(f"multiple of {unit_warp}x{unit_weft}",),
                    actual=f"{repeat.warp}x{repeat.weft}",
                )
            )
        return diagnostics

    def generate(
        self,
        params: Mapping[str, object],
        repeat: Repeat,
        dimensions: Repeat | None = None,
        *,
        ir_hash: str | None = None,
        yarn_systems: tuple[YarnMetadata, ...] = (),
        limits: PatternLimits = DEFAULT_LIMITS,
    ) -> PatternArtifact:
        _fail_if_errors(self.validate_parameters(params, repeat, dimensions, limits=limits))
        period, warp_over, weft_over, step, direction, block = self._effective(params)
        target = _resolved_dimensions(repeat, dimensions)
        _require_multiple(repeat, 2 * block, period, "Herringbone weave")
        matrix = _tile_to(self._block(period, warp_over, block, direction), target)
        effective = {
            "base": "twill",
            "block": block,
            "direction": direction,
            "step": step,
            "warp_over": warp_over,
            "weft_over": weft_over,
        }
        return create_artifact(
            matrix=matrix,
            declared_repeat=repeat,
            generator=GeneratorInfo(self.family, self.variant, self.version),
            parameters=effective,
            ir_hash=ir_hash,
            yarn_systems=yarn_systems,
            warnings=(),
        )

    def describe(self, artifact: PatternArtifact) -> StructureMetadata:
        return build_metadata(
            artifact,
            limitations=self.limitations,
            convention_notes=self.convention_notes,
        )
