"""Ordered R1 matrix transformations plus axis/yarn metadata (P2 T2.6).

R1 operations are ``tile``, ``mirror``, ``rotate``, ``reverse`` and ``offset``.
Every operation records its ordered provenance in the artifact and updates the
declared repeat and yarn metadata with the matrix. Transformations never clip or
resize silently; incompatible or ambiguous requests produce a structured
pattern error instead.

Conventions (fixed by the R1 contract and golden tests):

- ``mirror`` uses the symmetry axes of ``docs/domain-model.md`` section 4.8:
  ``vertical`` reverses columns, ``horizontal`` reverses rows, ``both`` and
  ``point`` reverse both axes.
- ``rotate`` is clockwise in matrix coordinates: rows are picks, columns are
  ends. 90/270 degrees swap rows/columns, the declared repeat axes and the
  warp/weft yarn systems.
- ``reverse`` reverses axis progression: ``warp`` reverses columns, ``weft``
  reverses rows, ``both`` reverses both.
- ``offset`` shifts content right by ``warp`` ends and down by ``weft`` picks
  with wrap-around. A bare integer is shorthand for that value on both axes.
- Sequence metadata (``colour_repeat`` and ``repeat_sequence``) follows the
  matrix index mapping; ``colours`` is the available palette and is unchanged.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from weave_domain.diagnostics import Diagnostic, ErrorCode
from weave_domain.matrix import Matrix
from weave_domain.registry import SUPPORTED_TRANSFORMS
from weave_domain.repeat import Repeat, analyze_repeat

from weave_patterns.artifact import (
    Frozen,
    PatternArtifact,
    TransformationStep,
    YarnMetadata,
    create_artifact,
    freeze_data,
)
from weave_patterns.errors import PatternError
from weave_patterns.limits import DEFAULT_LIMITS, PatternLimits

MIRROR_AXES = ("vertical", "horizontal", "both", "point")
REVERSE_AXES = ("warp", "weft", "both")
ROTATIONS = (90, 180, 270)


@dataclass(frozen=True, slots=True)
class _TransformPlan:
    matrix: Matrix
    declared_repeat: Repeat
    yarn_systems: tuple[YarnMetadata, ...]


def _invalid(
    message: str,
    *,
    expected: tuple[str, ...] = (),
    actual: str | None = None,
) -> PatternError:
    return PatternError(
        ErrorCode.PATTERN_INVALID_TRANSFORM,
        message,
        expected=expected,
        actual=actual,
    )


def _expect_string(value: object, operation: str, allowed: tuple[str, ...]) -> str:
    if not isinstance(value, str) or value not in allowed:
        raise _invalid(
            f"Transform {operation!r} expects one of: {', '.join(allowed)}.",
            expected=allowed,
            actual=repr(value),
        )
    return value


def _expect_integer(value: object, name: str, *, minimum: int | None = None) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise _invalid(
            f"{name} must be an integer.",
            expected=("integer",),
            actual=type(value).__name__,
        )
    if minimum is not None and value < minimum:
        raise _invalid(
            f"{name} must be >= {minimum}.",
            expected=(f">= {minimum}",),
            actual=str(value),
        )
    return value


def _expect_pair(
    value: object,
    operation: str,
    *,
    minimum: int,
) -> tuple[int, int]:
    if not isinstance(value, Mapping):
        raise _invalid(
            f"Transform {operation!r} expects a WxH pair with warp and weft.",
            expected=("warp/weft pair",),
            actual=type(value).__name__,
        )
    keys = set(value)
    if keys != {"warp", "weft"}:
        raise _invalid(
            f"Transform {operation!r} pair must contain exactly warp and weft.",
            expected=("warp", "weft"),
            actual=", ".join(sorted(str(key) for key in keys)),
        )
    warp = _expect_integer(value["warp"], f"{operation}.warp", minimum=minimum)
    weft = _expect_integer(value["weft"], f"{operation}.weft", minimum=minimum)
    return warp, weft


def _reverse_columns(matrix: Matrix) -> Matrix:
    return Matrix.from_rows(tuple(row[::-1] for row in matrix.to_rows()))


def _reverse_rows(matrix: Matrix) -> Matrix:
    return Matrix.from_rows(tuple(reversed(matrix.to_rows())))


def _rotate_matrix(matrix: Matrix, degrees: int) -> Matrix:
    rows = matrix.rows
    columns = matrix.columns
    if degrees == 90:
        return Matrix(
            tuple(
                bytes(matrix.cell(rows - 1 - column, row_index) + 48 for column in range(rows))
                for row_index in range(columns)
            )
        )
    if degrees == 180:
        return Matrix(
            tuple(
                bytes(
                    matrix.cell(rows - 1 - row_index, columns - 1 - column) + 48
                    for column in range(columns)
                )
                for row_index in range(rows)
            )
        )
    if degrees == 270:
        return Matrix(
            tuple(
                bytes(
                    matrix.cell(column, columns - 1 - row_index) + 48
                    for column in range(rows)
                )
                for row_index in range(columns)
            )
        )
    raise AssertionError("rotation must be 90, 180 or 270")


def _offset_matrix(
    matrix: Matrix,
    warp_shift: int,
    weft_shift: int,
) -> Matrix:
    rows = matrix.rows
    columns = matrix.columns
    column_shift = warp_shift % columns
    row_shift = weft_shift % rows
    original = matrix.to_rows()
    output: list[str] = []
    for row_index in range(rows):
        row = original[(row_index - row_shift) % rows]
        if column_shift:
            row = row[-column_shift:] + row[:-column_shift]
        output.append(row)
    return Matrix.from_rows(output)


def _reverse_sequence(sequence: tuple[str, ...], old_length: int) -> tuple[str, ...]:
    if not sequence:
        return ()
    length = len(sequence)
    return tuple(sequence[(old_length - 1 - index) % length] for index in range(length))


def _shift_sequence(
    sequence: tuple[str, ...], shift: int, axis_length: int
) -> tuple[str, ...]:
    if not sequence:
        return ()
    length = len(sequence)
    # Offset wraps around the generated matrix axis. For the common case where
    # the sequence length divides the axis this is identical to a cyclic shift
    # of the sequence; otherwise the axis wrap is applied before the sequence
    # lookup so visible colours always match the shifted matrix.
    return tuple(
        sequence[((index - shift) % axis_length) % length] for index in range(length)
    )


def _converted_density(
    density: Frozen | None,
    target_system: str,
) -> dict[str, Frozen] | None:
    if not isinstance(density, Mapping):
        return None
    converted: dict[str, Frozen] = {
        str(key): value for key, value in density.items()
    }
    unit = converted.get("unit")
    if isinstance(unit, str):
        if target_system == "warp" and unit == "picks_per_cm":
            converted["unit"] = "ends_per_cm"
        elif target_system == "weft" and unit == "ends_per_cm":
            converted["unit"] = "picks_per_cm"
    return converted


def _rebuild_yarn(
    yarn: YarnMetadata,
    *,
    system: str,
    old_length: int | None = None,
    reverse: bool = False,
    shift: int = 0,
) -> YarnMetadata:
    colour_repeat = yarn.colour_repeat
    repeat_sequence = yarn.repeat_sequence
    if reverse and old_length is not None:
        colour_repeat = _reverse_sequence(colour_repeat, old_length)
        repeat_sequence = _reverse_sequence(repeat_sequence, old_length)
    if shift:
        axis_length = (
            old_length
            if old_length is not None
            else (len(colour_repeat) or len(repeat_sequence) or 1)
        )
        colour_repeat = _shift_sequence(colour_repeat, shift, axis_length)
        repeat_sequence = _shift_sequence(repeat_sequence, shift, axis_length)
    density = _converted_density(yarn.density, system)
    return YarnMetadata(
        system=system,
        material=yarn.material,
        colours=yarn.colours,
        colour_repeat=colour_repeat,
        repeat_sequence=repeat_sequence,
        density=density if density is not None else yarn.density,
    )


def _find_yarn(
    yarn_systems: tuple[YarnMetadata, ...],
    system: str,
) -> YarnMetadata | None:
    for yarn in yarn_systems:
        if yarn.system == system:
            return yarn
    return None


def _reverse_yarns(
    yarn_systems: tuple[YarnMetadata, ...],
    *,
    reverse_warp: bool,
    reverse_weft: bool,
    columns: int,
    rows: int,
) -> tuple[YarnMetadata, ...]:
    output: list[YarnMetadata] = []
    for yarn in yarn_systems:
        if yarn.system == "warp" and reverse_warp:
            output.append(_rebuild_yarn(yarn, system="warp", old_length=columns, reverse=True))
        elif yarn.system == "weft" and reverse_weft:
            output.append(_rebuild_yarn(yarn, system="weft", old_length=rows, reverse=True))
        else:
            output.append(yarn)
    return tuple(output)


def _offset_yarns(
    yarn_systems: tuple[YarnMetadata, ...],
    *,
    warp_shift: int,
    weft_shift: int,
    columns: int,
    rows: int,
) -> tuple[YarnMetadata, ...]:
    output: list[YarnMetadata] = []
    for yarn in yarn_systems:
        if yarn.system == "warp":
            output.append(
                _rebuild_yarn(
                    yarn, system="warp", old_length=columns, shift=warp_shift
                )
            )
        elif yarn.system == "weft":
            output.append(
                _rebuild_yarn(yarn, system="weft", old_length=rows, shift=weft_shift)
            )
        else:
            output.append(yarn)
    return tuple(output)


def _rotate_yarns(
    yarn_systems: tuple[YarnMetadata, ...],
    *,
    degrees: int,
    rows: int,
    columns: int,
) -> tuple[YarnMetadata, ...]:
    old_warp = _find_yarn(yarn_systems, "warp")
    old_weft = _find_yarn(yarn_systems, "weft")
    new_warp: YarnMetadata | None = None
    new_weft: YarnMetadata | None = None
    if degrees == 90:
        if old_weft is not None:
            new_warp = _rebuild_yarn(
                old_weft, system="warp", old_length=rows, reverse=True
            )
        if old_warp is not None:
            new_weft = _rebuild_yarn(old_warp, system="weft")
    elif degrees == 180:
        if old_warp is not None:
            new_warp = _rebuild_yarn(
                old_warp, system="warp", old_length=columns, reverse=True
            )
        if old_weft is not None:
            new_weft = _rebuild_yarn(
                old_weft, system="weft", old_length=rows, reverse=True
            )
    else:  # 270 degrees clockwise
        if old_weft is not None:
            new_warp = _rebuild_yarn(old_weft, system="warp")
        if old_warp is not None:
            new_weft = _rebuild_yarn(
                old_warp, system="weft", old_length=columns, reverse=True
            )
    output: list[YarnMetadata] = []
    if new_warp is not None:
        output.append(new_warp)
    if new_weft is not None:
        output.append(new_weft)
    return tuple(output)


def _plan_transform(
    artifact: PatternArtifact,
    operation: str,
    value: object,
    *,
    limits: PatternLimits,
) -> _TransformPlan:
    if operation not in SUPPORTED_TRANSFORMS:
        raise PatternError(
            ErrorCode.PATTERN_INVALID_TRANSFORM,
            f"Unknown transformation {operation!r}.",
            expected=SUPPORTED_TRANSFORMS,
            actual=operation,
        )
    if len(artifact.transformations) >= limits.max_transformations:
        raise PatternError(
            ErrorCode.PATTERN_LIMIT_EXCEEDED,
            f"Transformation count exceeds the configured limit {limits.max_transformations}.",
            expected=(f"<= {limits.max_transformations}",),
            actual=str(len(artifact.transformations) + 1),
        )

    matrix = artifact.matrix
    repeat = artifact.declared_repeat
    yarns = artifact.yarn_systems

    if operation == "tile":
        warp_factor, weft_factor = _expect_pair(value, "tile", minimum=1)
        new_columns = matrix.columns * warp_factor
        new_rows = matrix.rows * weft_factor
        limits.check_dimensions(Repeat(warp=new_columns, weft=new_rows))
        new_matrix = matrix.tile(warp_factor, weft_factor)
        new_repeat = repeat
        new_yarns = yarns
    elif operation == "mirror":
        axis = _expect_string(value, "mirror", MIRROR_AXES)
        reverse_warp = axis in ("vertical", "both", "point")
        reverse_weft = axis in ("horizontal", "both", "point")
        new_matrix = matrix
        if reverse_warp:
            new_matrix = _reverse_columns(new_matrix)
        if reverse_weft:
            new_matrix = _reverse_rows(new_matrix)
        new_repeat = repeat
        new_yarns = _reverse_yarns(
            yarns,
            reverse_warp=reverse_warp,
            reverse_weft=reverse_weft,
            columns=matrix.columns,
            rows=matrix.rows,
        )
    elif operation == "rotate":
        degrees = _expect_integer(value, "rotate")
        if degrees not in ROTATIONS:
            raise _invalid(
                "Transform 'rotate' expects 90, 180 or 270.",
                expected=tuple(str(item) for item in ROTATIONS),
                actual=str(degrees),
            )
        new_matrix = _rotate_matrix(matrix, degrees)
        limits.check_dimensions(
            Repeat(warp=new_matrix.columns, weft=new_matrix.rows)
        )
        new_repeat = (
            Repeat(warp=repeat.weft, weft=repeat.warp)
            if degrees in (90, 270)
            else repeat
        )
        new_yarns = _rotate_yarns(
            yarns,
            degrees=degrees,
            rows=matrix.rows,
            columns=matrix.columns,
        )
    elif operation == "reverse":
        axis = _expect_string(value, "reverse", REVERSE_AXES)
        reverse_warp = axis in ("warp", "both")
        reverse_weft = axis in ("weft", "both")
        new_matrix = matrix
        if reverse_warp:
            new_matrix = _reverse_columns(new_matrix)
        if reverse_weft:
            new_matrix = _reverse_rows(new_matrix)
        new_repeat = repeat
        new_yarns = _reverse_yarns(
            yarns,
            reverse_warp=reverse_warp,
            reverse_weft=reverse_weft,
            columns=matrix.columns,
            rows=matrix.rows,
        )
    else:  # offset
        if isinstance(value, Mapping):
            warp_shift, weft_shift = _expect_pair(value, "offset", minimum=0)
        elif isinstance(value, int) and not isinstance(value, bool):
            shift = _expect_integer(value, "offset", minimum=0)
            warp_shift, weft_shift = shift, shift
        else:
            raise _invalid(
                "Transform 'offset' expects a WxH pair or an integer.",
                expected=("warp/weft pair", "integer"),
                actual=type(value).__name__,
            )
        new_matrix = _offset_matrix(matrix, warp_shift, weft_shift)
        new_repeat = repeat
        new_yarns = _offset_yarns(
            yarns,
            warp_shift=warp_shift,
            weft_shift=weft_shift,
            columns=matrix.columns,
            rows=matrix.rows,
        )

    analysis = analyze_repeat(new_matrix, new_repeat)
    if not analysis.ok:
        raise PatternError(
            ErrorCode.PATTERN_INVALID_TRANSFORM,
            f"Transform {operation!r} produced a matrix incompatible with the "
            "declared repeat: " + "; ".join(analysis.diagnostics),
            expected=(
                f"exact tiling of {new_repeat.warp}x{new_repeat.weft}",
            ),
            actual=f"{new_matrix.columns}x{new_matrix.rows}",
        )
    return _TransformPlan(
        matrix=new_matrix,
        declared_repeat=new_repeat,
        yarn_systems=new_yarns,
    )


def validate_transform(
    artifact: PatternArtifact,
    operation: str,
    value: object = None,
    *,
    limits: PatternLimits = DEFAULT_LIMITS,
) -> list[Diagnostic]:
    """Return structured diagnostics without mutating the source artifact."""
    try:
        _plan_transform(artifact, operation, value, limits=limits)
    except PatternError as error:
        return [error.to_diagnostic()]
    return []


def apply_transform(
    artifact: PatternArtifact,
    operation: str,
    value: object = None,
    *,
    limits: PatternLimits = DEFAULT_LIMITS,
) -> PatternArtifact:
    """Apply one ordered transformation and return a new immutable artifact."""
    plan = _plan_transform(artifact, operation, value, limits=limits)
    step = TransformationStep(operation=operation, value=freeze_data(value))
    return create_artifact(
        matrix=plan.matrix,
        declared_repeat=plan.declared_repeat,
        generator=artifact.generator,
        parameters=artifact.parameters,
        ir_hash=artifact.ir_hash,
        transformations=(*artifact.transformations, step),
        yarn_systems=plan.yarn_systems,
        warnings=artifact.warnings,
        schema_version=artifact.schema_version,
    )


def apply_transformations(
    artifact: PatternArtifact,
    transformations: Sequence[TransformationStep],
    *,
    limits: PatternLimits = DEFAULT_LIMITS,
) -> PatternArtifact:
    """Apply an ordered transformation list and return the final artifact."""
    if len(artifact.transformations) + len(transformations) > limits.max_transformations:
        raise PatternError(
            ErrorCode.PATTERN_LIMIT_EXCEEDED,
            "Transformation count exceeds the configured limit "
            f"{limits.max_transformations}.",
            expected=(f"<= {limits.max_transformations}",),
            actual=str(len(artifact.transformations) + len(transformations)),
        )
    current = artifact
    for step in transformations:
        current = apply_transform(
            current, step.operation, step.value, limits=limits
        )
    return current


__all__ = [
    "MIRROR_AXES",
    "REVERSE_AXES",
    "ROTATIONS",
    "apply_transform",
    "apply_transformations",
    "validate_transform",
]
