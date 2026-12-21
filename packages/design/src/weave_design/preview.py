"""Higher-level deterministic creative design preview and SVG renderer.

This is separate from the loom simulation views: it renders the lowered woven
interlacement together with yarn/colourway colours, motif palette colours and
panel placement on the design's fabric/panel/garment context.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from types import MappingProxyType
from typing import cast
from xml.sax.saxutils import escape

from weave_compiler import WeaveIR
from weave_domain.canonical import canonical_json, sha256_hex
from weave_domain.matrix import Matrix
from weave_language import ColourwaySpec, DesignSpec, RegionSpec

from weave_design.errors import DesignError, PreviewError
from weave_design.lowering import (
    AppliedPlacement,
    CapabilityLimitation,
    CreativeIntent,
    LoweringResult,
    creative_intent_from_ir,
    creative_intent_from_spec,
    lower_pattern,
)
from weave_design.motifs import resolve_colour

PREVIEW_SCHEMA_VERSION = "1.0"
DEFAULT_WARP_COLOUR = "#808080"
DEFAULT_WEFT_COLOUR = "#ffffff"


def _freeze_mapping(value: Mapping[str, object]) -> Mapping[str, object]:
    return MappingProxyType(dict(value))


@dataclass(frozen=True, slots=True)
class PreviewCell:
    """One rendered cell of the creative design preview."""

    interlacement: int
    warp_colour: str
    weft_colour: str
    yarn_colour: str
    motif_colour: str | None
    colour: str
    panel_id: str | None = None
    motif_id: str | None = None
    colourway_id: str | None = None

    def __post_init__(self) -> None:
        if self.interlacement not in (0, 1):
            raise PreviewError("DESIGN_INVALID_PREVIEW", "interlacement must be 0 or 1")
        for name in ("warp_colour", "weft_colour", "yarn_colour", "colour"):
            value = getattr(self, name)
            try:
                resolve_colour(value)
            except DesignError as error:
                raise PreviewError("DESIGN_INVALID_PREVIEW", error.message) from error
        if self.motif_colour is not None:
            try:
                resolve_colour(self.motif_colour)
            except DesignError as error:
                raise PreviewError("DESIGN_INVALID_PREVIEW", error.message) from error

    def to_document(self) -> dict[str, object]:
        return {
            "interlacement": self.interlacement,
            "warp_colour": self.warp_colour,
            "weft_colour": self.weft_colour,
            "yarn_colour": self.yarn_colour,
            "motif_colour": self.motif_colour,
            "colour": self.colour,
            "panel_id": self.panel_id,
            "motif_id": self.motif_id,
            "colourway_id": self.colourway_id,
        }


@dataclass(frozen=True, slots=True)
class DesignPreview:
    """Hash-linked deterministic higher-level design preview artifact."""

    width: int
    height: int
    cells: tuple[tuple[PreviewCell, ...], ...]
    base_pattern_id: str
    base_pattern_hash: str
    pattern_id: str
    pattern_hash: str
    application: Mapping[str, object] | None = None
    physical_dimensions: Mapping[str, object] | None = None
    construction: Mapping[str, object] | None = None
    colourways: tuple[Mapping[str, object], ...] = ()
    motifs: tuple[Mapping[str, object], ...] = ()
    panels: tuple[Mapping[str, object], ...] = ()
    active_colourway: str | None = None
    limitations: tuple[Mapping[str, object], ...] = ()
    preview_id: str = ""
    schema_version: str = PREVIEW_SCHEMA_VERSION

    def __post_init__(self) -> None:
        if self.schema_version != PREVIEW_SCHEMA_VERSION:
            raise PreviewError(
                "DESIGN_INVALID_PREVIEW",
                f"unsupported preview schema version {self.schema_version!r}",
            )
        if self.width < 1 or self.height < 1:
            raise PreviewError("DESIGN_INVALID_PREVIEW", "preview dimensions must be positive")
        if len(self.cells) != self.height or any(
            len(row) != self.width for row in self.cells
        ):
            raise PreviewError("DESIGN_INVALID_PREVIEW", "preview cell shape mismatch")
        for value, name in (
            (self.application, "application"),
            (self.physical_dimensions, "physical_dimensions"),
            (self.construction, "construction"),
        ):
            if value is not None:
                object.__setattr__(self, name, _freeze_mapping(value))
        object.__setattr__(
            self, "colourways", tuple(_freeze_mapping(item) for item in self.colourways)
        )
        object.__setattr__(
            self, "motifs", tuple(_freeze_mapping(item) for item in self.motifs)
        )
        object.__setattr__(
            self, "panels", tuple(_freeze_mapping(item) for item in self.panels)
        )
        object.__setattr__(
            self,
            "limitations",
            tuple(_freeze_mapping(item) for item in self.limitations),
        )
        expected = "dp_" + sha256_hex(self.identity_document())[:24]
        if not self.preview_id:
            object.__setattr__(self, "preview_id", expected)
        elif self.preview_id != expected:
            raise PreviewError("DESIGN_INVALID_PREVIEW", "preview_id does not match preview")

    def identity_document(self) -> dict[str, object]:
        return {
            "artifact_type": "design_preview",
            "schema_version": self.schema_version,
            "width": self.width,
            "height": self.height,
            "cells": [[cell.to_document() for cell in row] for row in self.cells],
            "base_pattern_id": self.base_pattern_id,
            "base_pattern_hash": self.base_pattern_hash,
            "pattern_id": self.pattern_id,
            "pattern_hash": self.pattern_hash,
            "application": (
                dict(self.application) if self.application is not None else None
            ),
            "physical_dimensions": (
                dict(self.physical_dimensions)
                if self.physical_dimensions is not None
                else None
            ),
            "construction": (
                dict(self.construction) if self.construction is not None else None
            ),
            "colourways": [dict(item) for item in self.colourways],
            "motifs": [dict(item) for item in self.motifs],
            "panels": [dict(item) for item in self.panels],
            "active_colourway": self.active_colourway,
            "limitations": [dict(item) for item in self.limitations],
        }

    def to_document(self) -> dict[str, object]:
        document = self.identity_document()
        document["preview_id"] = self.preview_id
        document["content_hash"] = self.content_hash()
        return document

    def canonical_json(self) -> str:
        return canonical_json(self.to_document())

    def content_hash(self) -> str:
        return sha256_hex(self.identity_document())

    def cell(self, x: int, y: int) -> PreviewCell:
        return self.cells[y][x]


def _yarn_sequence(
    ir: WeaveIR, system: str, default: str
) -> tuple[str, ...]:
    yarn = ir.yarn_systems[system]
    raw: tuple[str, ...] = ()
    for candidate in (yarn.colour_repeat, yarn.repeat_sequence, yarn.colours):
        if candidate:
            raw = tuple(candidate)
            break
    if not raw:
        return (default,)
    try:
        return tuple(resolve_colour(item) for item in raw)
    except DesignError as error:
        raise PreviewError("DESIGN_INVALID_PREVIEW", error.message) from error


def _sequence_at(sequence: tuple[str, ...], index: int) -> str:
    return sequence[index % len(sequence)]


def _placement_cell(
    placement: AppliedPlacement, x: int, y: int
) -> tuple[str | None, str | None]:
    region = placement.region
    if not (
        region.x <= x < region.x + region.width
        and region.y <= y < region.y + region.height
    ):
        return None, None
    mask = placement.mask
    local_x = x - region.x
    local_y = y - region.y
    if placement.tile:
        motif_x = local_x % mask.width
        motif_y = local_y % mask.height
        return mask.motif_id, mask.colours[motif_y][motif_x]
    if local_x < mask.width and local_y < mask.height:
        return mask.motif_id, mask.colours[local_y][local_x]
    return None, None


def _colourways_documents(
    colourways: Sequence[ColourwaySpec],
) -> tuple[Mapping[str, object], ...]:
    return tuple(item.to_document() for item in colourways)


def _intent_documents(
    intent: CreativeIntent,
) -> tuple[
    Mapping[str, object] | None,
    Mapping[str, object] | None,
    Mapping[str, object] | None,
    tuple[Mapping[str, object], ...],
]:
    application = intent.application.to_document() if intent.application is not None else None
    physical = (
        intent.physical_dimensions.to_document()
        if intent.physical_dimensions is not None
        else None
    )
    construction = (
        intent.construction.to_document()
        if intent.construction is not None
        else None
    )
    return application, physical, construction, _colourways_documents(intent.colourways)


def build_design_preview(
    ir: WeaveIR,
    *,
    spec: DesignSpec | None = None,
    lowering: LoweringResult | None = None,
    limitations: Sequence[CapabilityLimitation] | None = None,
) -> DesignPreview:
    """Build a deterministic higher-level preview of the woven creative design."""
    if not isinstance(ir, WeaveIR):
        raise PreviewError("DESIGN_INVALID_IR", "ir must be a WeaveIR")
    try:
        intent = (
            creative_intent_from_spec(spec)
            if spec is not None
            else creative_intent_from_ir(ir)
        )
    except DesignError as error:
        raise PreviewError(error.code, error.message, details=error.details) from error
    effective_lowering = lowering or lower_pattern(ir, spec=spec)
    matrix: Matrix = effective_lowering.pattern.matrix
    base_warp = _yarn_sequence(ir, "warp", DEFAULT_WARP_COLOUR)
    base_weft = _yarn_sequence(ir, "weft", DEFAULT_WEFT_COLOUR)

    colourway_map = {item.id: item for item in intent.colourways}
    referenced_colourways = {
        panel.colourway
        for panel in intent.panels
        if panel.colourway is not None
    }
    active_colourway: str | None = None
    warp_sequence = base_warp
    weft_sequence = base_weft
    if intent.colourways and not referenced_colourways:
        chosen = intent.colourways[0]
        active_colourway = chosen.id
        if chosen.warp:
            warp_sequence = _resolved_sequence(chosen.warp)
        if chosen.weft:
            weft_sequence = _resolved_sequence(chosen.weft)

    # Panel placement/label/colourway assignments (later panels win).
    panel_assignments: dict[tuple[int, int], tuple[str, str | None]] = {}
    panel_labels: dict[str, str] = {}
    panel_documents: list[Mapping[str, object]] = []
    for panel in intent.panels:
        if panel.label is not None:
            panel_labels[panel.id] = panel.label
        x0 = min(panel.region.x, matrix.columns)
        y0 = min(panel.region.y, matrix.rows)
        x1 = min(panel.region.x + panel.region.width, matrix.columns)
        y1 = min(panel.region.y + panel.region.height, matrix.rows)
        effective_region = (
            RegionSpec(x=x0, y=y0, width=x1 - x0, height=y1 - y0)
            if x0 < x1 and y0 < y1
            else None
        )
        document = panel.to_document()
        document["effective_region"] = (
            effective_region.to_document() if effective_region is not None else None
        )
        panel_documents.append(document)
        if effective_region is not None:
            for y in range(effective_region.y, effective_region.y + effective_region.height):
                for x in range(effective_region.x, effective_region.x + effective_region.width):
                    panel_assignments[(x, y)] = (panel.id, panel.colourway)

    # Motif attribution/colour lookup from actual applied placements.
    motif_assignments: dict[tuple[int, int], tuple[str, str | None]] = {}
    for placement in effective_lowering.placements:
        region = placement.region
        for y in range(region.y, region.y + region.height):
            for x in range(region.x, region.x + region.width):
                motif_id, motif_colour = _placement_cell(placement, x, y)
                if motif_id is not None:
                    motif_assignments[(x, y)] = (motif_id, motif_colour)

    cells: list[tuple[PreviewCell, ...]] = []
    for y in range(matrix.rows):
        row: list[PreviewCell] = []
        for x in range(matrix.columns):
            interlacement = matrix.cell(y, x)
            panel_id: str | None = None
            colourway_id: str | None = active_colourway
            cell_warp = _sequence_at(warp_sequence, x)
            cell_weft = _sequence_at(weft_sequence, y)
            assignment = panel_assignments.get((x, y))
            if assignment is not None:
                panel_id, panel_colourway = assignment
                colourway_id = panel_colourway or active_colourway
                if panel_colourway is not None:
                    cw = colourway_map.get(panel_colourway)
                    if cw is not None:
                        if cw.warp:
                            cell_warp = _sequence_at(_resolved_sequence(cw.warp), x)
                        if cw.weft:
                            cell_weft = _sequence_at(_resolved_sequence(cw.weft), y)
            yarn_colour = cell_warp if interlacement == 1 else cell_weft
            cell_motif_id: str | None = None
            cell_motif_colour: str | None = None
            motif_assignment = motif_assignments.get((x, y))
            if motif_assignment is not None:
                cell_motif_id, cell_motif_colour = motif_assignment
            colour = cell_motif_colour or yarn_colour
            row.append(
                PreviewCell(
                    interlacement=interlacement,
                    warp_colour=cell_warp,
                    weft_colour=cell_weft,
                    yarn_colour=yarn_colour,
                    motif_colour=cell_motif_colour,
                    colour=colour,
                    panel_id=panel_id,
                    motif_id=cell_motif_id,
                    colourway_id=colourway_id,
                )
            )
        cells.append(tuple(row))

    application, physical, construction, colourways = _intent_documents(intent)
    effective_limitations = (
        tuple(limitations)
        if limitations is not None
        else effective_lowering.limitations
    )
    return DesignPreview(
        width=matrix.columns,
        height=matrix.rows,
        cells=tuple(cells),
        base_pattern_id=effective_lowering.base_pattern.pattern_id,
        base_pattern_hash=effective_lowering.base_pattern.artifact_hash(),
        pattern_id=effective_lowering.pattern.pattern_id,
        pattern_hash=effective_lowering.pattern.artifact_hash(),
        application=application,
        physical_dimensions=physical,
        construction=construction,
        colourways=colourways,
        motifs=tuple(item.to_document() for item in intent.motifs),
        panels=tuple(panel_documents),
        active_colourway=active_colourway,
        limitations=tuple(item.to_document() for item in effective_limitations),
    )


def _resolved_sequence(values: Sequence[str]) -> tuple[str, ...]:
    try:
        return tuple(resolve_colour(item) for item in values)
    except DesignError as error:
        raise PreviewError("DESIGN_INVALID_PREVIEW", error.message) from error


def render_preview_svg(
    preview: DesignPreview,
    *,
    cell_size: int = 12,
    show_labels: bool = True,
) -> str:
    """Render a deterministic SVG fabric preview with motif/panel colours."""
    if not isinstance(preview, DesignPreview):
        raise PreviewError("DESIGN_INVALID_PREVIEW", "preview must be a DesignPreview")
    if isinstance(cell_size, bool) or not isinstance(cell_size, int) or cell_size < 1:
        raise PreviewError("DESIGN_INVALID_PREVIEW", "cell_size must be a positive integer")
    width = preview.width * cell_size
    height = preview.height * cell_size
    lines = [
        '<svg xmlns="http://www.w3.org/2000/svg"',
        f' width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
        f'<rect x="0" y="0" width="{width}" height="{height}" fill="#111111"/>',
    ]
    half = cell_size // 2
    for y, row in enumerate(preview.cells):
        for x, cell in enumerate(row):
            px = x * cell_size
            py = y * cell_size
            lines.append(
                f'<rect x="{px}" y="{py}" width="{cell_size}" height="{cell_size}" '
                f'fill="{cell.colour}"/>'
            )
            if cell.interlacement == 1:
                lines.append(
                    f'<line x1="{px + half}" y1="{py}" x2="{px + half}" '
                    f'y2="{py + cell_size}" stroke="#000000" stroke-opacity="0.22" '
                    'stroke-width="1"/>'
                )
            else:
                lines.append(
                    f'<line x1="{px}" y1="{py + half}" x2="{px + cell_size}" '
                    f'y2="{py + half}" stroke="#000000" stroke-opacity="0.22" '
                    'stroke-width="1"/>'
                )
    if show_labels:
        for panel in preview.panels:
            label = panel.get("label")
            region = panel.get("effective_region")
            if not isinstance(label, str) or not label:
                continue
            if not isinstance(region, Mapping):
                continue
            region_map = cast("Mapping[str, object]", region)
            rx = cast("int", region_map.get("x", 0))
            ry = cast("int", region_map.get("y", 0))
            lines.append(
                f'<text x="{rx * cell_size + 2}" y="{ry * cell_size + cell_size - 2}" '
                f'font-family="sans-serif" font-size="{max(8, cell_size - 2)}" '
                f'fill="#111111">{escape(label)}</text>'
            )
    lines.append("</svg>")
    return "\n".join(lines) + "\n"


def preview_summary(preview: DesignPreview) -> dict[str, object]:
    """Compact preview summary useful for reports without full cell grid."""
    return {
        "preview_id": preview.preview_id,
        "schema_version": preview.schema_version,
        "width": preview.width,
        "height": preview.height,
        "base_pattern_id": preview.base_pattern_id,
        "pattern_id": preview.pattern_id,
        "pattern_hash": preview.pattern_hash,
        "preview_hash": preview.content_hash(),
        "active_colourway": preview.active_colourway,
        "application": (
            dict(preview.application) if preview.application is not None else None
        ),
        "physical_dimensions": (
            dict(preview.physical_dimensions)
            if preview.physical_dimensions is not None
            else None
        ),
        "panel_count": len(preview.panels),
        "motif_count": len(preview.motifs),
        "colourway_count": len(preview.colourways),
        "limitations": [dict(item) for item in preview.limitations],
    }


__all__ = [
    "DEFAULT_WARP_COLOUR",
    "DEFAULT_WEFT_COLOUR",
    "PREVIEW_SCHEMA_VERSION",
    "DesignPreview",
    "PreviewCell",
    "build_design_preview",
    "preview_summary",
    "render_preview_svg",
]
