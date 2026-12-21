"""Deterministic canonical DesignSpec → WEAVE DSL emitter (P6 T6.2)."""

from __future__ import annotations

import json
from collections.abc import Mapping, Sequence

from weave_domain.registry import COLOUR_PALETTE

from weave_language.design_spec import (
    ColourwaySpec,
    ConstraintsSpec,
    DesignSpec,
    DesignSpecStatus,
    LoomTargetSpec,
    MotifSpec,
    PanelSpec,
    TransformationSpec,
    YarnSystemSpec,
)
from weave_language.errors import EmitterError


def _quote(value: str) -> str:
    return json.dumps(value, ensure_ascii=False)


def _colour_token(value: str) -> str:
    lowered = value.lower()
    if lowered in COLOUR_PALETTE:
        return lowered
    return lowered


def _value_token(value: object) -> str:
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, int):
        return str(value)
    if isinstance(value, str):
        return _quote(value)
    if isinstance(value, Mapping):
        entries = ", ".join(
            f"{key}: {_value_token(item)}" for key, item in value.items()
        )
        return "{" + entries + "}"
    if isinstance(value, Sequence) and not isinstance(value, (str, bytes)):
        return "[" + ", ".join(_value_token(item) for item in value) + "]"
    raise EmitterError(f"unsupported DSL value type {type(value).__name__}")


def _yarn_block(system: str, yarn: YarnSystemSpec | None) -> list[str]:
    lines = [f"  yarn {system} {{"]
    if yarn is not None:
        if yarn.material is not None:
            lines.append(f"    material: {_quote(yarn.material)}")
        if yarn.colours:
            colours = ", ".join(_colour_token(item) for item in yarn.colours)
            lines.append(f"    colours: [{colours}]")
        if yarn.colour_repeat:
            colours = ", ".join(_colour_token(item) for item in yarn.colour_repeat)
            lines.append(f"    colour_repeat: [{colours}]")
        if yarn.repeat_sequence:
            seq = ", ".join(_colour_token(item) for item in yarn.repeat_sequence)
            lines.append(f"    repeat_sequence: [{seq}]")
        if yarn.density is not None:
            lines.append(
                f"    density: {yarn.density.amount} {yarn.density.unit}"
            )
    lines.append("  }")
    return lines


def _constraints_block(constraints: ConstraintsSpec) -> list[str]:
    lines = ["  constraints {"]
    if constraints.max_float_warp is not None:
        lines.append(
            f"    max_float_warp: {constraints.max_float_warp} crossings"
        )
    if constraints.max_float_weft is not None:
        lines.append(
            f"    max_float_weft: {constraints.max_float_weft} crossings"
        )
    if constraints.symmetry is not None:
        lines.append(f"    symmetry: {constraints.symmetry}")
    if constraints.require_periodic_repeat is not None:
        lines.append(
            "    require_periodic_repeat: "
            + ("true" if constraints.require_periodic_repeat else "false")
        )
    if constraints.max_shafts is not None:
        lines.append(f"    max_shafts: {constraints.max_shafts}")
    if constraints.max_treadles is not None:
        lines.append(f"    max_treadles: {constraints.max_treadles}")
    lines.append("  }")
    return lines


def _loom_block(loom: LoomTargetSpec) -> list[str]:
    lines = ["  loom dobby {"]
    if loom.profile is not None:
        lines.append(
            f"    profile: {loom.profile if loom.profile == 'auto' else _quote(loom.profile)}"
        )
    if loom.shafts is not None:
        lines.append(f"    shafts: {loom.shafts}")
    if loom.treadles is not None:
        lines.append(f"    treadles: {loom.treadles}")
    if loom.heddle_capacity is not None:
        lines.append(f"    heddle_capacity: {loom.heddle_capacity}")
    if loom.reed_width_cm is not None:
        lines.append(f"    reed_width: {loom.reed_width_cm} cm")
    if loom.max_picks is not None:
        lines.append(f"    max_picks: {loom.max_picks}")
    if loom.max_repeat is not None:
        lines.append(
            f"    max_repeat: {loom.max_repeat.warp}x{loom.max_repeat.weft}"
        )
    if loom.supports_direct_lift_plan is not None:
        lines.append(
            "    supports_direct_lift_plan: "
            + ("true" if loom.supports_direct_lift_plan else "false")
        )
    if loom.supports_treadle_tie_up is not None:
        lines.append(
            "    supports_treadle_tie_up: "
            + ("true" if loom.supports_treadle_tie_up else "false")
        )
    lines.append("  }")
    return lines


def _transform_block(transforms: Sequence[TransformationSpec]) -> list[str]:
    lines = ["  transform {"]
    for step in transforms:
        value = step.value
        if value is None:
            lines.append(f"    {step.operation}")
        elif step.operation in ("mirror", "reverse"):
            lines.append(f"    {step.operation}: {value}")
        elif step.operation in ("tile", "offset") and isinstance(value, Mapping):
            lines.append(
                f"    {step.operation}: {value['warp']}x{value['weft']}"
            )
        else:
            lines.append(f"    {step.operation}: {_value_token(value)}")
    lines.append("  }")
    return lines


def _colourway_block(colourway: ColourwaySpec) -> list[str]:
    lines = [f"  colourway {colourway.id} {{"]
    if colourway.warp:
        tokens = ", ".join(_colour_token(item) for item in colourway.warp)
        lines.append(f"    warp: [{tokens}]")
    if colourway.weft:
        tokens = ", ".join(_colour_token(item) for item in colourway.weft)
        lines.append(f"    weft: [{tokens}]")
    lines.append("  }")
    return lines


def _motif_block(motif: MotifSpec) -> list[str]:
    lines = [f"  motif {motif.id} {{"]
    lines.append(f"    kind: {motif.kind}")
    lines.append(f"    width: {motif.width}")
    lines.append(f"    height: {motif.height}")
    if motif.effect != "invert":
        lines.append(f"    effect: {motif.effect}")
    if motif.rows:
        lines.append(f"    rows: {_value_token(list(motif.rows))}")
    if motif.palette:
        entries = ", ".join(
            f"{symbol}: {_colour_token(colour)}"
            for symbol, colour in sorted(motif.palette.items())
        )
        lines.append(f"    palette: {{{entries}}}")
    for name in ("cell", "period", "margin"):
        value = getattr(motif, name)
        if value is not None:
            lines.append(f"    {name}: {value}")
    if motif.direction is not None and (
        motif.kind != "stripes" or motif.direction != "vertical"
    ):
        lines.append(f"    direction: {motif.direction}")
    lines.append("  }")
    return lines


def _panel_block(panel: PanelSpec) -> list[str]:
    lines = [f"  panel {panel.id} {{"]
    lines.append(f"    x: {panel.region.x}")
    lines.append(f"    y: {panel.region.y}")
    lines.append(f"    width: {panel.region.width}")
    lines.append(f"    height: {panel.region.height}")
    if panel.motif is not None:
        lines.append(f"    motif: {panel.motif}")
    if panel.colourway is not None:
        lines.append(f"    colourway: {panel.colourway}")
    if not panel.tile:
        lines.append("    tile: false")
    if panel.label is not None:
        lines.append(f"    label: {_quote(panel.label)}")
    lines.append("  }")
    return lines


def _creative_blocks(spec: DesignSpec) -> list[str]:
    """Emit optional creative declarations; empty for non-creative specs."""
    blocks: list[str] = []
    if spec.application is not None:
        lines = ["  design {"]
        lines.append(f"    product: {_quote(spec.application.product)}")
        if spec.application.use is not None:
            lines.append(f"    use: {_quote(spec.application.use)}")
        if spec.application.style is not None:
            lines.append(f"    style: {_quote(spec.application.style)}")
        lines.append("  }")
        blocks.append("\n".join(lines))
    if spec.physical_dimensions is not None:
        lines = [
            "  physical {",
            f"    width_cm: {spec.physical_dimensions.width_cm}",
            f"    length_cm: {spec.physical_dimensions.length_cm}",
            "  }",
        ]
        blocks.append("\n".join(lines))
    for colourway in spec.colourways:
        blocks.append("\n".join(_colourway_block(colourway)))
    for motif in spec.motifs:
        blocks.append("\n".join(_motif_block(motif)))
    for panel in spec.panels:
        blocks.append("\n".join(_panel_block(panel)))
    if spec.construction is not None and not spec.construction.is_empty():
        lines = ["  construction {"]
        if spec.construction.finish is not None:
            lines.append(f"    finish: {_quote(spec.construction.finish)}")
        if spec.construction.join is not None:
            lines.append(f"    join: {_quote(spec.construction.join)}")
        if spec.construction.layers != 1:
            lines.append(f"    layers: {spec.construction.layers}")
        if spec.construction.notes is not None:
            lines.append(f"    notes: {_quote(spec.construction.notes)}")
        lines.append("  }")
        blocks.append("\n".join(lines))
    return blocks


def emit_dsl(spec: DesignSpec) -> str:
    """Emit canonical WEAVE DSL v1.0 from a validated, emittable DesignSpec."""
    if not isinstance(spec, DesignSpec):
        raise EmitterError("emit_dsl requires a DesignSpec")
    if spec.status != DesignSpecStatus.OK or not spec.is_emittable:
        raise EmitterError(
            "can only emit DSL from an ok DesignSpec without clarifications or unsupported items",
            expected=("status=ok emittable DesignSpec",),
            actual=spec.status.value,
        )
    assert spec.structure is not None
    assert spec.repeat is not None
    design_id = spec.design_id or "weave-design"
    lines = [f'weave {_quote(design_id)} version "1.0" {{']
    lines.extend(_yarn_block("warp", spec.yarn_warp))
    lines.append("")
    lines.extend(_yarn_block("weft", spec.yarn_weft))
    lines.append("")

    lines.append(f"  structure {spec.structure} {{")
    if spec.variant is not None:
        lines.append(f"    variant: {_quote(spec.variant)}")
    lines.append(f"    repeat: {spec.repeat.warp}x{spec.repeat.weft}")
    if spec.dimensions is not None:
        lines.append(f"    dimensions: {spec.dimensions.warp}x{spec.dimensions.weft}")
    for key in sorted(spec.parameters):
        value = spec.parameters[key]
        if value is None:
            continue
        if key in ("colour_sequence", "colour_repeat"):
            if isinstance(value, Sequence) and not isinstance(value, (str, bytes)):
                tokens = ", ".join(_colour_token(str(item)) for item in value)
            else:
                tokens = _colour_token(str(value))
            lines.append(f"    {key}: [{tokens}]")
        elif key in ("direction", "face", "base"):
            lines.append(f"    {key}: {value}")
        else:
            lines.append(f"    {key}: {_value_token(value)}")
    lines.append("  }")

    creative = _creative_blocks(spec)
    if creative:
        lines.append("")
        lines.append("\n\n".join(creative))

    if not spec.constraints.is_empty():
        lines.append("")
        lines.extend(_constraints_block(spec.constraints))
    if spec.transformations:
        lines.append("")
        lines.extend(_transform_block(spec.transformations))
    if spec.loom_target is not None and not spec.loom_target.is_empty():
        lines.append("")
        lines.extend(_loom_block(spec.loom_target))
    if spec.notes is not None:
        lines.append("")
        lines.append("  metadata {")
        lines.append(f"    notes: {_quote(spec.notes)}")
        lines.append("  }")
    lines.append("}")
    return "\n".join(lines) + "\n"


__all__ = ["emit_dsl"]
