"""Deterministic structured motif masks for creative weaving designs.

Motif grids and procedural motifs are resolved to an explicit boolean mask and
optional preview colours. Lowering applies the mask to a base interlacement
matrix; capability limits are reported separately by the lowering stage.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from weave_domain.registry import COLOUR_PALETTE
from weave_language import MOTIF_EFFECTS, MotifSpec

from weave_design.errors import DesignError

MOTIF_SCHEMA_VERSION = "1.0"
_HEX_COLOUR_RE = re.compile(r"^#[0-9a-f]{6}$")
_BACKGROUND_SYMBOLS = frozenset({".", "0", "_"})
_ON_KEYS = ("on", "foreground", "X", "x")
_OFF_KEYS = ("off", "background", "O", "o")


def resolve_colour(value: str) -> str:
    """Resolve a palette key or hex colour to a canonical lowercase hex value."""
    if not isinstance(value, str) or not value:
        raise DesignError("DESIGN_INVALID_COLOUR", "colour must be a non-empty string")
    lowered = value.lower()
    if lowered in COLOUR_PALETTE:
        return COLOUR_PALETTE[lowered]
    if _HEX_COLOUR_RE.fullmatch(lowered):
        return lowered
    raise DesignError(
        "DESIGN_INVALID_COLOUR",
        f"unknown colour {value!r}; expected a palette key or #RRGGBB",
    )


def _palette_colour(palette: dict[str, str], keys: tuple[str, ...]) -> str | None:
    for key in keys:
        if key in palette:
            return resolve_colour(palette[key])
    return None


@dataclass(frozen=True, slots=True)
class MotifMask:
    """Resolved motif mask plus optional per-cell preview colours."""

    motif_id: str
    kind: str
    width: int
    height: int
    effect: str
    cells: tuple[tuple[bool, ...], ...]
    colours: tuple[tuple[str | None, ...], ...]
    schema_version: str = MOTIF_SCHEMA_VERSION

    def __post_init__(self) -> None:
        if self.schema_version != MOTIF_SCHEMA_VERSION:
            raise DesignError(
                "DESIGN_INVALID_MOTIF",
                f"unsupported motif schema version {self.schema_version!r}",
            )
        if not isinstance(self.motif_id, str) or not self.motif_id:
            raise DesignError("DESIGN_INVALID_MOTIF", "motif id must be non-empty")
        if self.kind not in ("grid", "stripes", "checker", "diamond", "border"):
            raise DesignError("DESIGN_INVALID_MOTIF", f"unknown motif kind {self.kind!r}")
        if self.effect not in MOTIF_EFFECTS:
            raise DesignError("DESIGN_INVALID_MOTIF", f"unknown motif effect {self.effect!r}")
        if self.width < 1 or self.height < 1:
            raise DesignError("DESIGN_INVALID_MOTIF", "motif dimensions must be positive")
        if len(self.cells) != self.height or any(
            len(row) != self.width for row in self.cells
        ):
            raise DesignError("DESIGN_INVALID_MOTIF", "motif mask shape mismatch")
        if len(self.colours) != self.height or any(
            len(row) != self.width for row in self.colours
        ):
            raise DesignError("DESIGN_INVALID_MOTIF", "motif colour shape mismatch")

    def active(self, x: int, y: int) -> bool:
        """Return whether the cell at zero-based column ``x`` / row ``y`` is active."""
        return self.cells[y % self.height][x % self.width]

    def colour(self, x: int, y: int) -> str | None:
        return self.colours[y % self.height][x % self.width]

    @property
    def active_cells(self) -> int:
        return sum(1 for row in self.cells for cell in row if cell)

    def to_document(self) -> dict[str, object]:
        return {
            "motif_id": self.motif_id,
            "kind": self.kind,
            "width": self.width,
            "height": self.height,
            "effect": self.effect,
            "rows": [
                "".join("1" if cell else "0" for cell in row) for row in self.cells
            ],
            "colours": [list(row) for row in self.colours],
            "active_cells": self.active_cells,
        }


def _grid_mask(motif: MotifSpec, palette: dict[str, str]) -> tuple[
    tuple[tuple[bool, ...], ...], tuple[tuple[str | None, ...], ...]
]:
    cells: list[tuple[bool, ...]] = []
    colours: list[tuple[str | None, ...]] = []
    for row in motif.rows:
        mask_row: list[bool] = []
        colour_row: list[str | None] = []
        for symbol in row:
            mask_row.append(symbol not in _BACKGROUND_SYMBOLS)
            raw = palette.get(symbol)
            colour_row.append(resolve_colour(raw) if raw is not None else None)
        cells.append(tuple(mask_row))
        colours.append(tuple(colour_row))
    return tuple(cells), tuple(colours)


def _procedural_mask(
    motif: MotifSpec, palette: dict[str, str]
) -> tuple[tuple[tuple[bool, ...], ...], tuple[tuple[str | None, ...], ...]]:
    cell = motif.cell or 1
    on_colour = _palette_colour(palette, _ON_KEYS)
    off_colour = _palette_colour(palette, _OFF_KEYS)
    cells: list[tuple[bool, ...]] = []
    colours: list[tuple[str | None, ...]] = []
    if motif.kind == "stripes":
        direction = motif.direction or "vertical"
        period = motif.period or (2 * cell)
        thickness = min(cell, period)
        for y in range(motif.height):
            mask_row: list[bool] = []
            colour_row: list[str | None] = []
            for x in range(motif.width):
                index = y if direction == "horizontal" else x
                active = index % period < thickness
                mask_row.append(active)
                colour_row.append(on_colour if active else off_colour)
            cells.append(tuple(mask_row))
            colours.append(tuple(colour_row))
    elif motif.kind == "checker":
        for y in range(motif.height):
            mask_row = []
            colour_row = []
            for x in range(motif.width):
                active = ((x // cell) + (y // cell)) % 2 == 0
                mask_row.append(active)
                colour_row.append(on_colour if active else off_colour)
            cells.append(tuple(mask_row))
            colours.append(tuple(colour_row))
    elif motif.kind == "diamond":
        period = motif.period or (2 * cell + 1)
        center = period // 2
        for y in range(motif.height):
            mask_row = []
            colour_row = []
            for x in range(motif.width):
                dx = abs((x % period) - center)
                dy = abs((y % period) - center)
                active = dx + dy <= cell
                mask_row.append(active)
                colour_row.append(on_colour if active else off_colour)
            cells.append(tuple(mask_row))
            colours.append(tuple(colour_row))
    elif motif.kind == "border":
        margin = (motif.margin or 1) * cell
        for y in range(motif.height):
            mask_row = []
            colour_row = []
            for x in range(motif.width):
                active = (
                    x < margin
                    or x >= motif.width - margin
                    or y < margin
                    or y >= motif.height - margin
                )
                mask_row.append(active)
                colour_row.append(on_colour if active else off_colour)
            cells.append(tuple(mask_row))
            colours.append(tuple(colour_row))
    else:  # pragma: no cover - guarded by MotifSpec kind validation
        raise DesignError("DESIGN_INVALID_MOTIF", f"unknown motif kind {motif.kind!r}")
    return tuple(cells), tuple(colours)


def build_motif_mask(motif: MotifSpec) -> MotifMask:
    """Resolve a validated MotifSpec into a deterministic mask."""
    if not isinstance(motif, MotifSpec):
        raise DesignError("DESIGN_INVALID_MOTIF", "motif must be a MotifSpec")
    palette = dict(motif.palette)
    if motif.kind == "grid":
        cells, colours = _grid_mask(motif, palette)
    else:
        cells, colours = _procedural_mask(motif, palette)
    return MotifMask(
        motif_id=motif.id,
        kind=motif.kind,
        width=motif.width,
        height=motif.height,
        effect=motif.effect,
        cells=cells,
        colours=colours,
    )


__all__ = [
    "MOTIF_SCHEMA_VERSION",
    "MotifMask",
    "build_motif_mask",
    "resolve_colour",
]
