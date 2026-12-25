import clsx from "clsx";
import {
  Crosshair,
  Grid2x2,
  Minus,
  Plus,
  RotateCcw,
  Table2,
} from "lucide-react";
import { useCallback, useEffect, useMemo, useRef, useState, memo } from "react";

import type { SeverityKey } from "../../lib/findings";
import { inkFor, resolveCssColour } from "../../lib/colour";
import { clamp, type MatrixData } from "../../lib/matrix";
import type { Coord } from "../../lib/findings";
import { IconButton, Hint } from "../ui";
import { Toolbar } from "./WorkspacePrimitives";

export interface MatrixHighlight {
  x: number;
  y: number;
  severity: SeverityKey;
  ruleId?: string;
  findingId?: string;
  active?: boolean;
}

export interface MatrixPanelProps {
  data: MatrixData;
  selection: Coord | null;
  onSelect: (coord: Coord) => void;
  highlights: MatrixHighlight[];
  committedRowCount?: number | null;
  currentPick?: number | null;
  simActive?: boolean;
  simStatus?: string | null;
}

const GUTTER_L = 46;
const GUTTER_T = 34;
const GUTTER_R = 10;
const GUTTER_B = 10;
const TABLE_LIMIT = 36;

const SEVERITY_COLOURS: Record<SeverityKey, string> = {
  error: "#b42318",
  warning: "#9a5b00",
  info: "#0069e0",
  inconclusive: "#6d3fc0",
};
const SEVERITY_RANK: Record<SeverityKey, number> = {
  error: 4,
  warning: 3,
  inconclusive: 2,
  info: 1,
};
const SEVERITY_SYMBOL: Record<SeverityKey, string> = {
  error: "!",
  warning: "!",
  inconclusive: "?",
  info: "i",
};

function parseHexRgb(value: string | null): [number, number, number] | null {
  if (!value) return null;
  const raw = value.trim().replace(/^#/, "");
  if (/^[0-9a-fA-F]{3}$/.test(raw)) {
    return [
      parseInt(raw[0] + raw[0], 16),
      parseInt(raw[1] + raw[1], 16),
      parseInt(raw[2] + raw[2], 16),
    ];
  }
  if (/^[0-9a-fA-F]{6}$/.test(raw)) {
    return [
      parseInt(raw.slice(0, 2), 16),
      parseInt(raw.slice(2, 4), 16),
      parseInt(raw.slice(4, 6), 16),
    ];
  }
  return null;
}

function packAbgr(rgb: [number, number, number]): number {
  return (255 << 24) | (rgb[2] << 16) | (rgb[1] << 8) | rgb[0];
}

const PACKED_WARP = packAbgr([24, 29, 39]);
const PACKED_WEFT = packAbgr([204, 231, 255]);

interface Transform {
  cell: number;
  ox: number;
  oy: number;
}

function plotSize(width: number, height: number) {
  return {
    w: Math.max(40, width - GUTTER_L - GUTTER_R),
    h: Math.max(40, height - GUTTER_T - GUTTER_B),
  };
}

function fitTransform(
  vw: number,
  vh: number,
  width: number,
  height: number,
): Transform {
  const { w, h } = plotSize(width, height);
  const cell = clamp(Math.min(w / Math.max(1, vw), h / Math.max(1, vh), 64), 0.35, 64);
  return {
    cell,
    ox: (w - vw * cell) / 2,
    oy: (h - vh * cell) / 2,
  };
}

function clampTransform(t: Transform, vw: number, vh: number, width: number, height: number): Transform {
  const { w, h } = plotSize(width, height);
  const clampOffset = (offset: number, content: number, area: number) => {
    if (content <= area) return clamp(offset, -24, area - content + 24);
    return clamp(offset, area - content - 24, 24);
  };
  return {
    cell: clamp(t.cell, 0.35, 96),
    ox: clampOffset(t.ox, vw * t.cell, w),
    oy: clampOffset(t.oy, vh * t.cell, h),
  };
}

function scheduleFrame(fn: () => void): number {
  if (typeof requestAnimationFrame === "function") {
    return requestAnimationFrame(() => fn());
  }
  return window.setTimeout(fn, 16);
}

function cancelFrame(id: number): void {
  if (typeof cancelAnimationFrame === "function") cancelAnimationFrame(id);
  else window.clearTimeout(id);
}

function MatrixPanelView({
  data,
  selection,
  onSelect,
  highlights,
  committedRowCount = null,
  currentPick = null,
  simActive = false,
}: MatrixPanelProps) {
  const [view, setView] = useState<"expanded" | "repeat">("expanded");
  const [tableOpen, setTableOpen] = useState(false);
  const [canvasAvailable, setCanvasAvailable] = useState(true);
  const [zoomLabel, setZoomLabel] = useState(100);
  const [hover, setHover] = useState<Coord | null>(null);
  const [size, setSize] = useState({ w: 760, h: 480 });

  const containerRef = useRef<HTMLDivElement>(null);
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const transformRef = useRef<Transform>({ cell: 24, ox: 0, oy: 0 });
  const rafRef = useRef<number | null>(null);
  const dragRef = useRef<{
    pointerId: number;
    startX: number;
    startY: number;
    ox: number;
    oy: number;
    moved: boolean;
  } | null>(null);
  const lastRevealedRef = useRef<string>("");

  const vw = view === "expanded" ? data.columns : data.repeat.unitWarp;
  const vh = view === "expanded" ? data.rows : data.repeat.unitWeft;

  const stats = useMemo(() => {
    let warpOver = 0;
    for (const row of data.cells) for (const value of row) if (value) warpOver += 1;
    const total = data.rows * data.columns;
    return { warpOver, weftOver: total - warpOver, total };
  }, [data]);

  const toViewCoord = useCallback(
    (coord: Coord): Coord =>
      view === "expanded"
        ? coord
        : { x: ((coord.x % vw) + vw) % vw, y: ((coord.y % vh) + vh) % vh },
    [view, vw, vh],
  );

  const cellCache = useMemo(() => {
    const grid: Array<Array<{ binary: number; colour: string | null; packed: number | null }>> = [];
    let fastColoursOk = true;
    for (let y = 0; y < data.rows; y += 1) {
      const row: Array<{ binary: number; colour: string | null; packed: number | null }> = [];
      for (let x = 0; x < data.columns; x += 1) {
        const binary = data.cells[y]?.[x] ?? 0;
        const preview = data.previewCells?.[y]?.[x] ?? null;
        const colour = preview ? resolveCssColour(preview.colour ?? preview.color) : null;
        let packed: number | null = null;
        if (colour) {
          const rgb = parseHexRgb(colour);
          if (rgb) packed = packAbgr(rgb);
          else fastColoursOk = false;
        } else {
          packed = binary ? PACKED_WARP : PACKED_WEFT;
        }
        row.push({ binary, colour, packed });
      }
      grid.push(row);
    }
    return { grid, fastColoursOk };
  }, [data]);

  const cellAt = useCallback(
    (x: number, y: number): { binary: number; colour: string | null; full: Coord } => {
      const cached = cellCache.grid[y % data.rows]?.[x % data.columns];
      return { binary: cached?.binary ?? 0, colour: cached?.colour ?? null, full: { x, y } };
    },
    [cellCache, data.rows, data.columns],
  );

  /* ----------------------------------------------------------------------- */
  /* Layout measurement                                                        */
  /* ----------------------------------------------------------------------- */
  useEffect(() => {
    const element = containerRef.current;
    if (!element) return;
    const measure = () => {
      const rect = element.getBoundingClientRect();
      const w = Math.round(rect.width) || element.clientWidth || 760;
      const h = Math.round(rect.height) || element.clientHeight || 480;
      setSize((previous) => (previous.w === w && previous.h === h ? previous : { w, h }));
    };
    measure();
    if (typeof ResizeObserver === "undefined") {
      window.addEventListener("resize", measure);
      return () => window.removeEventListener("resize", measure);
    }
    const observer = new ResizeObserver(measure);
    observer.observe(element);
    return () => observer.disconnect();
  }, []);

  const drawRef = useRef<() => void>(() => {});

  const requestDraw = useCallback(() => {
    if (rafRef.current != null) return;
    rafRef.current = scheduleFrame(() => {
      rafRef.current = null;
      drawRef.current();
    });
  }, []);

  const baseCell = useMemo(() => {
    const { w, h } = plotSize(size.w, size.h);
    return Math.max(0.35, Math.min(w / Math.max(1, vw), h / Math.max(1, vh), 64));
  }, [size.w, size.h, vw, vh]);

  const syncZoomLabel = useCallback(() => {
    setZoomLabel(Math.max(1, Math.round((transformRef.current.cell / baseCell) * 100)));
  }, [baseCell]);

  const fit = useCallback(() => {
    transformRef.current = fitTransform(vw, vh, size.w, size.h);
    syncZoomLabel();
    requestDraw();
  }, [vw, vh, size.w, size.h, syncZoomLabel, requestDraw]);

  const zoomBy = useCallback(
    (factor: number, anchor?: { x: number; y: number }) => {
      const { w, h } = plotSize(size.w, size.h);
      const t = transformRef.current;
      const ax = anchor?.x ?? w / 2;
      const ay = anchor?.y ?? h / 2;
      const next = clamp(t.cell * factor, 0.35, 96);
      if (next === t.cell) return;
      const ratio = next / t.cell;
      transformRef.current = clampTransform(
        { cell: next, ox: ax - (ax - t.ox) * ratio, oy: ay - (ay - t.oy) * ratio },
        vw,
        vh,
        size.w,
        size.h,
      );
      syncZoomLabel();
      requestDraw();
    },
    [size.w, size.h, vw, vh, syncZoomLabel, requestDraw],
  );

  /* Fit whenever the view, data or stage size changes. */
  useEffect(() => {
    transformRef.current = fitTransform(vw, vh, size.w, size.h);
    syncZoomLabel();
    requestDraw();
  }, [view, vw, vh, size.w, size.h, data, syncZoomLabel, requestDraw]);

  /* Bring an externally selected cell (e.g. from a finding) into view. */
  useEffect(() => {
    if (!selection) return;
    const key = `${selection.x},${selection.y},${view},${size.w},${size.h}`;
    if (lastRevealedRef.current === key) return;
    lastRevealedRef.current = key;
    const target = toViewCoord(selection);
    const { w, h } = plotSize(size.w, size.h);
    let t = transformRef.current;
    const px = t.ox + target.x * t.cell;
    const py = t.oy + target.y * t.cell;
    const visible = px >= -t.cell && py >= -t.cell && px <= w && py <= h;
    if (visible && t.cell >= 8) return;
    if (!visible) {
      let cell = t.cell;
      if (cell < 14) cell = 16;
      const ox = w / 2 - (target.x + 0.5) * cell;
      const oy = h / 2 - (target.y + 0.5) * cell;
      t = clampTransform({ cell, ox, oy }, vw, vh, size.w, size.h);
      transformRef.current = t;
      syncZoomLabel();
      requestDraw();
    }
  }, [selection, view, size.w, size.h, vw, vh, toViewCoord, syncZoomLabel, requestDraw]);

  /* ----------------------------------------------------------------------- */
  /* Canvas drawing                                                            */
  /* ----------------------------------------------------------------------- */
  const draw = useCallback(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    let ctx: CanvasRenderingContext2D | null = null;
    try {
      ctx = canvas.getContext("2d");
    } catch {
      ctx = null;
    }
    if (!ctx) {
      if (canvasAvailable) setCanvasAvailable(false);
      return;
    }
    const dpr = Math.min(2, Math.max(1, window.devicePixelRatio || 1));
    const pixelW = Math.max(1, Math.round(size.w * dpr));
    const pixelH = Math.max(1, Math.round(size.h * dpr));
    if (canvas.width !== pixelW || canvas.height !== pixelH) {
      canvas.width = pixelW;
      canvas.height = pixelH;
    }
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, size.w, size.h);

    const { w: areaW, h: areaH } = plotSize(size.w, size.h);
    const originX = GUTTER_L;
    const originY = GUTTER_T;
    // Stage background
    ctx.fillStyle = "#ffffff";
    ctx.fillRect(0, 0, size.w, size.h);
    ctx.fillStyle = "#f6f7f8";
    ctx.fillRect(originX, originY, areaW, areaH);
    ctx.strokeStyle = "#d8e2ec";
    ctx.lineWidth = 1;
    ctx.strokeRect(originX + 0.5, originY + 0.5, areaW - 1, areaH - 1);

    const t = transformRef.current;
    const { cell } = t;
    const matrixX = originX + t.ox;
    const matrixY = originY + t.oy;

    const c0 = clamp(Math.floor((originX - matrixX) / cell), 0, vw - 1);
    const c1 = clamp(Math.ceil((originX + areaW - matrixX) / cell), 0, vw);
    const r0 = clamp(Math.floor((originY - matrixY) / cell), 0, vh - 1);
    const r1 = clamp(Math.ceil((originY + areaH - matrixY) / cell), 0, vh);

    /* highlight map for visible cells */
    const highlightMap = new Map<string, { severity: SeverityKey; active: boolean; count: number }>();
    for (const highlight of highlights) {
      const projected = view === "expanded" ? highlight : { x: highlight.x % vw, y: highlight.y % vh };
      if (projected.x < 0 || projected.y < 0 || projected.x >= vw || projected.y >= vh) continue;
      const key = `${projected.x},${projected.y}`;
      const existing = highlightMap.get(key);
      const rank = SEVERITY_RANK[highlight.severity] + (highlight.active ? 10 : 0);
      if (!existing) {
        highlightMap.set(key, { severity: highlight.severity, active: Boolean(highlight.active), count: 1 });
      } else {
        const existingRank = SEVERITY_RANK[existing.severity] + (existing.active ? 10 : 0);
        if (rank > existingRank) {
          existing.severity = highlight.severity;
          existing.active = Boolean(existing.active) || existing.active;
        }
        existing.count += 1;
      }
    }

    ctx.save();
    ctx.beginPath();
    ctx.rect(originX, originY, areaW, areaH);
    ctx.clip();

    const showGlyph = cell >= 7;
    const glyphLine = Math.max(1, Math.min(3, cell * 0.09));
    const visibleCells = (c1 - c0) * (r1 - r0);
    const useFastRaster =
      cell <= 4 && visibleCells > 8000 && cellCache.fastColoursOk && typeof document !== "undefined";
    if (useFastRaster) {
      const dprScale = Math.min(2, Math.max(1, window.devicePixelRatio || 1));
      const aw = Math.max(1, Math.ceil(areaW * dprScale));
      const ah = Math.max(1, Math.ceil(areaH * dprScale));
      const off = document.createElement("canvas");
      off.width = aw;
      off.height = ah;
      const octx = off.getContext("2d");
      if (octx) {
        const image = octx.createImageData(aw, ah);
        const pixels = new Uint32Array(image.data.buffer);
        const bg = packAbgr([246, 247, 248]);
        pixels.fill(bg);
        const cols = data.columns;
        const rows = data.rows;
        const grid = cellCache.grid;
        for (let py = 0; py < ah; py += 1) {
          const cssY = py / dprScale;
          const fy = Math.floor((cssY - t.oy) / cell);
          if (fy < r0 || fy >= r1) continue;
          const rowCells = grid[fy % rows];
          if (!rowCells) continue;
          const base = py * aw;
          for (let px = 0; px < aw; px += 1) {
            const cssX = px / dprScale;
            const fx = Math.floor((cssX - t.ox) / cell);
            if (fx < c0 || fx >= c1) continue;
            const cached = rowCells[fx % cols];
            if (cached?.packed != null) pixels[base + px] = cached.packed;
          }
        }
        octx.putImageData(image, 0, 0);
        ctx.imageSmoothingEnabled = false;
        ctx.drawImage(off, originX, originY, areaW, areaH);
        ctx.imageSmoothingEnabled = true;
      }
    } else {
      for (let y = r0; y < r1; y += 1) {
        const py = matrixY + y * cell;
        for (let x = c0; x < c1; x += 1) {
          const px = matrixX + x * cell;
          const { binary, colour } = cellAt(x, y);
          const fill = colour ?? (binary ? "#181d27" : "#cce7ff");
          ctx.fillStyle = fill;
          const gap = cell >= 3 ? 0.5 : 0;
          ctx.fillRect(px, py, cell + gap, cell + gap);
          if (showGlyph) {
            const ink = colour ? inkFor(fill) : binary ? "#ffffff" : "#0b3f7a";
            ctx.globalAlpha = colour ? 0.72 : 0.9;
            ctx.strokeStyle = ink;
            ctx.lineWidth = glyphLine;
            ctx.lineCap = "round";
            ctx.beginPath();
            if (binary) {
              ctx.moveTo(px + cell / 2, py + cell * 0.24);
              ctx.lineTo(px + cell / 2, py + cell * 0.76);
            } else {
              ctx.moveTo(px + cell * 0.24, py + cell / 2);
              ctx.lineTo(px + cell * 0.76, py + cell / 2);
            }
            ctx.stroke();
            ctx.globalAlpha = 1;
          }
        }
      }
    }

    /* fine cell grid when cells are large enough */
    if (cell >= 7) {
      ctx.strokeStyle = "rgba(10, 13, 18, 0.08)";
      ctx.lineWidth = 1;
      ctx.beginPath();
      for (let x = c0; x <= c1; x += 1) {
        const px = Math.round(matrixX + x * cell) + 0.5;
        ctx.moveTo(px, Math.max(originY, matrixY + r0 * cell));
        ctx.lineTo(px, Math.min(originY + areaH, matrixY + r1 * cell));
      }
      for (let y = r0; y <= r1; y += 1) {
        const py = Math.round(matrixY + y * cell) + 0.5;
        ctx.moveTo(Math.max(originX, matrixX + c0 * cell), py);
        ctx.lineTo(Math.min(originX + areaW, matrixX + c1 * cell), py);
      }
      ctx.stroke();
    }

    /* repeat-unit boundaries (expanded view) */
    if (view === "expanded") {
      const unitW = data.repeat.unitWarp;
      const unitH = data.repeat.unitWeft;
      if (unitW < vw || unitH < vh) {
        ctx.save();
        ctx.strokeStyle = "rgba(0, 105, 224, 0.6)";
        ctx.lineWidth = 1.5;
        ctx.setLineDash([5, 4]);
        ctx.beginPath();
        const xLines = Math.floor(vw / unitW);
        const yLines = Math.floor(vh / unitH);
        if (xLines <= 256) {
          for (let k = 1; k <= xLines; k += 1) {
            const xPos = k * unitW;
            if (xPos >= vw) continue;
            const px = matrixX + xPos * cell;
            if (px < originX || px > originX + areaW) continue;
            ctx.moveTo(Math.round(px) + 0.5, Math.max(originY, matrixY));
            ctx.lineTo(Math.round(px) + 0.5, Math.min(originY + areaH, matrixY + vh * cell));
          }
        }
        if (yLines <= 256) {
          for (let k = 1; k <= yLines; k += 1) {
            const yPos = k * unitH;
            if (yPos >= vh) continue;
            const py = matrixY + yPos * cell;
            if (py < originY || py > originY + areaH) continue;
            ctx.moveTo(Math.max(originX, matrixX), Math.round(py) + 0.5);
            ctx.lineTo(Math.min(originX + areaW, matrixX + vw * cell), Math.round(py) + 0.5);
          }
        }
        ctx.stroke();
        ctx.restore();
      }
    }

    /* simulation committed / uncommitted veil (expanded view only) */
    if (view === "expanded" && (simActive || committedRowCount != null)) {
      const committed = committedRowCount == null ? vh : clamp(committedRowCount, 0, vh);
      if (committed < vh) {
        const veilY = matrixY + committed * cell;
        ctx.fillStyle = "rgba(250, 253, 255, 0.7)";
        ctx.fillRect(originX, veilY, areaW, Math.max(0, matrixY + vh * cell - veilY));
        ctx.strokeStyle = "rgba(0, 105, 224, 0.75)";
        ctx.lineWidth = 1.5;
        ctx.setLineDash([3, 3]);
        ctx.beginPath();
        ctx.moveTo(originX, Math.round(veilY) + 0.5);
        ctx.lineTo(originX + areaW, Math.round(veilY) + 0.5);
        ctx.stroke();
        ctx.setLineDash([]);
      }
    }

    /* validation highlights */
    for (const [key, info] of highlightMap) {
      const [hx, hy] = key.split(",").map((value) => Number(value));
      if (hx < c0 - 1 || hx > c1 || hy < r0 - 1 || hy > r1) continue;
      const px = matrixX + hx * cell;
      const py = matrixY + hy * cell;
      const colour = SEVERITY_COLOURS[info.severity];
      const inset = Math.max(0.5, Math.min(2.5, cell * 0.08));
      if (info.active) {
        ctx.strokeStyle = "rgba(0, 105, 224, 0.95)";
        ctx.lineWidth = 3;
        ctx.strokeRect(px - 3, py - 3, cell + 6, cell + 6);
      }
      ctx.strokeStyle = "#ffffff";
      ctx.lineWidth = 4;
      ctx.strokeRect(px + inset, py + inset, cell - inset * 2, cell - inset * 2);
      ctx.strokeStyle = colour;
      ctx.lineWidth = info.active ? 3 : 2;
      ctx.setLineDash(info.severity === "inconclusive" ? [3, 2] : info.severity === "warning" ? [5, 2] : []);
      ctx.strokeRect(px + inset, py + inset, cell - inset * 2, cell - inset * 2);
      ctx.setLineDash([]);
      if (cell >= 12) {
        const badge = clamp(cell * 0.42, 9, 16);
        const bx = px + cell - badge * 0.85;
        const by = py + badge * 0.15;
        ctx.fillStyle = colour;
        ctx.beginPath();
        ctx.arc(bx, by, badge / 2, 0, Math.PI * 2);
        ctx.fill();
        ctx.fillStyle = "#ffffff";
        ctx.font = `600 ${Math.round(badge * 0.68)}px "Geist", "Inter", system-ui, sans-serif`;
        ctx.textAlign = "center";
        ctx.textBaseline = "middle";
        ctx.fillText(SEVERITY_SYMBOL[info.severity], bx, by + 0.5);
      }
    }

    /* selection */
    if (selection) {
      const target = toViewCoord(selection);
      if (target.x >= 0 && target.y >= 0 && target.x < vw && target.y < vh) {
        const px = matrixX + target.x * cell;
        const py = matrixY + target.y * cell;
        ctx.strokeStyle = "#ffffff";
        ctx.lineWidth = 5;
        ctx.strokeRect(px - 1.5, py - 1.5, cell + 3, cell + 3);
        ctx.strokeStyle = "#0069e0";
        ctx.lineWidth = 2.5;
        ctx.strokeRect(px - 1.5, py - 1.5, cell + 3, cell + 3);
      }
    }

    /* axis arrow along top of plot */
    if (view === "repeat") {
      ctx.strokeStyle = "rgba(0, 105, 224, 0.85)";
      ctx.lineWidth = 2;
      ctx.strokeRect(matrixX - 1, matrixY - 1, vw * cell + 2, vh * cell + 2);
    }
    ctx.restore();

    /* ---------- gutters ---------- */
    ctx.fillStyle = "#fafdff";
    ctx.fillRect(0, 0, size.w, GUTTER_T);
    ctx.fillRect(0, 0, GUTTER_L, size.h);
    ctx.fillStyle = "#4d5561";
    ctx.font = '500 9px "Geist", "Inter", system-ui, sans-serif';
    ctx.textBaseline = "middle";
    ctx.textAlign = "left";
    ctx.fillText("picks ↓", 5, 10);
    ctx.fillText("ends →", 5, 24);

    /* column numbers */
    const colStep = cell >= 20 ? 1 : cell >= 11 ? 2 : cell >= 6 ? 5 : cell >= 3 ? 10 : 20;
    ctx.font = '500 10px "Geist", "Inter", system-ui, sans-serif';
    ctx.textAlign = "center";
    ctx.fillStyle = "#4d5561";
    if (cell >= 6) {
      for (let x = c0; x < c1; x += 1) {
        if (x % colStep !== 0 && x !== vw - 1) continue;
        const px = matrixX + (x + 0.5) * cell;
        if (px < originX + 4 || px > originX + areaW - 2) continue;
        if (x === vw - 1 && x % colStep !== 0 && colStep > 1 && (x - c0) % colStep < 3) continue;
        ctx.fillText(String(x + 1), px, GUTTER_T / 2 + 4);
      }
    }
    /* row numbers */
    ctx.textAlign = "right";
    if (cell >= 8) {
      const rowStep = cell >= 20 ? 1 : cell >= 12 ? 2 : 4;
      for (let y = r0; y < r1; y += 1) {
        if (y % rowStep !== 0 && y !== vh - 1) continue;
        const py = matrixY + (y + 0.5) * cell;
        if (py < originY + 4 || py > originY + areaH - 2) continue;
        if (y === vh - 1 && y % rowStep !== 0 && rowStep > 1) continue;
        ctx.fillText(String(y + 1), GUTTER_L - 10, py);
      }
    }

    /* committed progress rail in the gutter */
    if (view === "expanded" && (simActive || committedRowCount != null)) {
      const committed = clamp(committedRowCount ?? 0, 0, vh);
      const railX = 4;
      const railW = 4;
      ctx.fillStyle = "#e2e9f0";
      ctx.beginPath();
      ctx.roundRect?.(railX, originY, railW, areaH, 2);
      if (typeof ctx.roundRect === "function") ctx.fill();
      else ctx.fillRect(railX, originY, railW, areaH);
      if (committed > 0) {
        const frac = committed / vh;
        const barH = Math.max(2, areaH * frac);
        ctx.fillStyle = "#0069e0";
        ctx.beginPath();
        if (typeof ctx.roundRect === "function") {
          ctx.roundRect(railX, originY, railW, barH, 2);
          ctx.fill();
        } else {
          ctx.fillRect(railX, originY, railW, barH);
        }
      }
      if (currentPick != null && currentPick >= 0 && currentPick < vh) {
        const py = originY + (currentPick / vh) * areaH;
        ctx.fillStyle = "#0069e0";
        ctx.beginPath();
        ctx.moveTo(12, py - 5);
        ctx.lineTo(18, py);
        ctx.lineTo(12, py + 5);
        ctx.closePath();
        ctx.fill();
      }
    }
  }, [
    size,
    vw,
    vh,
    cellAt,
    view,
    highlights,
    selection,
    cellCache,
    toViewCoord,
    committedRowCount,
    currentPick,
    simActive,
    canvasAvailable,
  ]);

  drawRef.current = draw;

  useEffect(() => {
    if (!canvasAvailable) return;
    requestDraw();
    return () => {
      if (rafRef.current != null) {
        cancelFrame(rafRef.current);
        rafRef.current = null;
      }
    };
  }, [draw, canvasAvailable, requestDraw]);

  /* wheel zoom (Ctrl/⌘ + wheel only, so the page remains scrollable) */
  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const handler = (event: WheelEvent) => {
      if (!(event.ctrlKey || event.metaKey)) return;
      event.preventDefault();
      const rect = canvas.getBoundingClientRect();
      const ax = event.clientX - rect.left - GUTTER_L;
      const ay = event.clientY - rect.top - GUTTER_T;
      zoomBy(event.deltaY < 0 ? 1.14 : 1 / 1.14, { x: ax, y: ay });
    };
    canvas.addEventListener("wheel", handler, { passive: false });
    return () => canvas.removeEventListener("wheel", handler);
  }, [zoomBy]);

  /* ----------------------------------------------------------------------- */
  /* Pointer + keyboard interaction                                            */
  /* ----------------------------------------------------------------------- */
  const pointToCell = useCallback(
    (clientX: number, clientY: number): Coord | null => {
      const canvas = canvasRef.current;
      if (!canvas) return null;
      const rect = canvas.getBoundingClientRect();
      const mx = clientX - rect.left;
      const my = clientY - rect.top;
      if (mx < GUTTER_L || my < GUTTER_T) return null;
      const t = transformRef.current;
      const cx = Math.floor((mx - GUTTER_L - t.ox) / t.cell);
      const cy = Math.floor((my - GUTTER_T - t.oy) / t.cell);
      if (cx < 0 || cy < 0 || cx >= vw || cy >= vh) return null;
      return { x: cx, y: cy };
    },
    [vw, vh],
  );

  const handlePointerDown = (event: React.PointerEvent<HTMLCanvasElement>) => {
    if (event.button !== 0) return;
    const t = transformRef.current;
    dragRef.current = {
      pointerId: event.pointerId,
      startX: event.clientX,
      startY: event.clientY,
      ox: t.ox,
      oy: t.oy,
      moved: false,
    };
    try {
      event.currentTarget.setPointerCapture(event.pointerId);
    } catch {
      /* ignore */
    }
  };

  const handlePointerMove = (event: React.PointerEvent<HTMLCanvasElement>) => {
    const drag = dragRef.current;
    if (drag) {
      const dx = event.clientX - drag.startX;
      const dy = event.clientY - drag.startY;
      if (!drag.moved && Math.hypot(dx, dy) > 3) drag.moved = true;
      if (drag.moved) {
        transformRef.current = clampTransform(
          { cell: transformRef.current.cell, ox: drag.ox + dx, oy: drag.oy + dy },
          vw,
          vh,
          size.w,
          size.h,
        );
        setHover(null);
        requestDraw();
      }
      return;
    }
    const coord = pointToCell(event.clientX, event.clientY);
    setHover((previous) => {
      if (previous?.x === coord?.x && previous?.y === coord?.y) return previous;
      return coord;
    });
  };

  const endDrag = (event: React.PointerEvent<HTMLCanvasElement>, cancelled: boolean) => {
    const drag = dragRef.current;
    if (!drag) return;
    dragRef.current = null;
    try {
      event.currentTarget.releasePointerCapture(drag.pointerId);
    } catch {
      /* ignore */
    }
    if (cancelled) return;
    if (!drag.moved) {
      const coord = pointToCell(event.clientX, event.clientY);
      if (coord) onSelect(coord);
    }
  };

  const handleKeyDown = (event: React.KeyboardEvent<HTMLCanvasElement>) => {
    const { key, shiftKey } = event;
    const panBy = (dx: number, dy: number) => {
      const t = transformRef.current;
      transformRef.current = clampTransform(
        { cell: t.cell, ox: t.ox + dx, oy: t.oy + dy },
        vw,
        vh,
        size.w,
        size.h,
      );
      requestDraw();
    };
    if (key === "+" || key === "=") {
      event.preventDefault();
      zoomBy(1.2);
      return;
    }
    if (key === "-" || key === "_") {
      event.preventDefault();
      zoomBy(1 / 1.2);
      return;
    }
    if (key === "0" || key === "f" || key === "F") {
      event.preventDefault();
      fit();
      return;
    }
    if (key === "t" || key === "T") {
      event.preventDefault();
      setTableOpen((value) => !value);
      return;
    }
    const deltas: Record<string, [number, number]> = {
      ArrowLeft: [-1, 0],
      ArrowRight: [1, 0],
      ArrowUp: [0, -1],
      ArrowDown: [0, 1],
    };
    const delta = deltas[key];
    if (!delta) return;
    event.preventDefault();
    if (shiftKey) {
      panBy(-delta[0] * 44, -delta[1] * 44);
      return;
    }
    const current = selection ? toViewCoord(selection) : { x: 0, y: 0 };
    const nextX = clamp(current.x + delta[0], 0, vw - 1);
    const nextY = clamp(current.y + delta[1], 0, vh - 1);
    onSelect({ x: nextX, y: nextY });
  };

  /* ----------------------------------------------------------------------- */
  /* Accessible table                                                          */
  /* ----------------------------------------------------------------------- */
  const tableCols = Math.min(vw, TABLE_LIMIT);
  const tableRows = Math.min(vh, TABLE_LIMIT);
  const truncated = vw > TABLE_LIMIT || vh > TABLE_LIMIT;

  /* Only build the large accessible table element when it is actually shown:
     rebuilding 36×36 cell buttons on every zoom/selection render is wasteful. */
  const showTable = tableOpen || !canvasAvailable;
  const table = !showTable ? null : (
    <div className="matrix-table-wrap">
      {truncated ? (
        <p className="matrix-table-note" role="note">
          Accessible table shows the first {TABLE_LIMIT} × {TABLE_LIMIT} cells of this{" "}
          {vh} × {vw} view. Switch to the repeat unit for a smaller grid, or use the selection readout
          for exact coordinates.
        </p>
      ) : null}
      <div className="matrix-table-scroll" tabIndex={0} role="region" aria-label="Interlacement matrix table">
        <table className="matrix-table">
          <caption>
            Interlacement matrix ({view === "expanded" ? "full pattern" : "repeat unit"}): {vh} picks
            (rows) × {vw} ends (columns). W = warp over (1), F = weft over (0).
          </caption>
          <thead>
            <tr>
              <th scope="col">Pick \ End</th>
              {Array.from({ length: tableCols }).map((_, x) => (
                <th key={x} scope="col">
                  {x + 1}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {Array.from({ length: tableRows }).map((_, y) => (
              <tr key={y}>
                <th scope="row">{y + 1}</th>
                {Array.from({ length: tableCols }).map((__, x) => {
                  const { binary } = cellAt(x, y);
                  const isSelected =
                    selection != null &&
                    (view === "expanded"
                      ? selection.x === x && selection.y === y
                      : selection.x % vw === x && selection.y % vh === y);
                  const hasHighlight = highlights.some((highlight) => {
                    const px = view === "expanded" ? highlight.x : highlight.x % vw;
                    const py = view === "expanded" ? highlight.y : highlight.y % vh;
                    return px === x && py === y;
                  });
                  return (
                    <td key={x}>
                      <button
                        type="button"
                        className={clsx("matrix-table__cell", binary ? "is-warp" : "is-weft")}
                        onClick={() => onSelect({ x, y })}
                        aria-label={`End ${x + 1}, pick ${y + 1}: ${binary ? "warp over (1)" : "weft over (0)"}${
                          isSelected ? ", selected" : ""
                        }${hasHighlight ? ", has validation finding" : ""}`}
                        aria-pressed={isSelected}
                        data-highlight={hasHighlight ? "true" : undefined}
                      >
                        {binary ? "W" : "F"}
                      </button>
                    </td>
                  );
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );

  const hoverCoord = hover;
  const hoverBinary = hoverCoord ? cellAt(hoverCoord.x, hoverCoord.y).binary : null;
  const ariaLabel = `Interlacement matrix, ${data.rows} picks by ${data.columns} ends. Rows are picks (weft), columns are ends (warp). 1 means warp over weft, 0 means weft over warp. ${
    selection ? `Selected end ${selection.x + 1}, pick ${selection.y + 1}.` : "No cell selected."
  } ${highlights.length > 0 ? `${highlights.length} validation highlight(s).` : "No validation highlights."} Use arrow keys to move the selection, plus and minus to zoom, zero to fit, and T for the table view.`;

  return (
    <div className="matrix-panel" data-testid="matrix-panel">
      <Toolbar label="Matrix view controls" className="matrix-toolbar">
        <div className="segmented" role="group" aria-label="Matrix view mode">
          <button
            type="button"
            className={clsx("segmented__btn", view === "expanded" && "is-active")}
            aria-pressed={view === "expanded"}
            onClick={() => setView("expanded")}
          >
            Expanded <span className="segmented__meta">{data.rows}×{data.columns}</span>
          </button>
          <button
            type="button"
            className={clsx("segmented__btn", view === "repeat" && "is-active")}
            aria-pressed={view === "repeat"}
            onClick={() => setView("repeat")}
            disabled={data.repeat.unitWarp === data.columns && data.repeat.unitWeft === data.rows}
            title={
              data.repeat.unitWarp === data.columns && data.repeat.unitWeft === data.rows
                ? "The repeat unit equals the full pattern"
                : "Show only one repeat unit"
            }
          >
            Repeat unit <span className="segmented__meta">{data.repeat.unitWeft}×{data.repeat.unitWarp}</span>
          </button>
        </div>
        <div className="matrix-toolbar__group" role="group" aria-label="Zoom and pan">
          <Hint label="Zoom out (−)">
            <button type="button" className="icon-btn" aria-label="Zoom out" onClick={() => zoomBy(1 / 1.25)}>
              <Minus size={16} aria-hidden="true" />
            </button>
          </Hint>
          <span className="zoom-readout" aria-live="polite" title="Zoom relative to fit">
            {zoomLabel}%
          </span>
          <Hint label="Zoom in (+)">
            <button type="button" className="icon-btn" aria-label="Zoom in" onClick={() => zoomBy(1.25)}>
              <Plus size={16} aria-hidden="true" />
            </button>
          </Hint>
          <Hint label="Fit to view (0)">
            <button type="button" className="btn btn--quiet btn--sm" aria-label="Fit matrix to view" onClick={fit}>
              <Crosshair size={14} aria-hidden="true" /> Fit
            </button>
          </Hint>
          <Hint label="Refit and clear zoom">
            <button
              type="button"
              className="icon-btn"
              aria-label="Reset view"
              onClick={() => {
                setView("expanded");
                transformRef.current = fitTransform(data.columns, data.rows, size.w, size.h);
                syncZoomLabel();
                requestDraw();
              }}
            >
              <RotateCcw size={15} aria-hidden="true" />
            </button>
          </Hint>
          <span className="matrix-toolbar__divider" aria-hidden="true" />
          <Hint label="Accessible table alternative (T)">
            <button
              type="button"
              className={clsx("btn btn--quiet btn--sm", (tableOpen || !canvasAvailable) && "is-active")}
              aria-pressed={tableOpen || !canvasAvailable}
              aria-controls="matrix-table-region"
              onClick={() => setTableOpen((value) => !value)}
            >
              <Table2 size={14} aria-hidden="true" /> Table
            </button>
          </Hint>
        </div>
      </Toolbar>

      <div className="matrix-stage-wrap">
        {canvasAvailable ? (
          <div className="matrix-canvas-shell" ref={containerRef}>
            <canvas
              ref={canvasRef}
              className="matrix-canvas"
              data-testid="matrix-canvas"
              tabIndex={0}
              role="application"
              aria-label={ariaLabel}
              aria-describedby="matrix-help"
              onPointerDown={handlePointerDown}
              onPointerMove={handlePointerMove}
              onPointerUp={(event) => endDrag(event, false)}
              onPointerCancel={(event) => endDrag(event, true)}
              onPointerLeave={() => setHover(null)}
              onKeyDown={handleKeyDown}
            />
          </div>
        ) : (
          <div className="matrix-canvas-unavailable" role="status">
            <Grid2x2 size={20} aria-hidden="true" />
            <div>
              <p>
                <strong>Canvas 2D is unavailable here.</strong> The accessible table below is the full
                equivalent for inspecting and selecting cells.
              </p>
              <p className="meta-text">
                Matrix {data.rows} picks × {data.columns} ends · {stats.warpOver} warp-over ·{" "}
                {stats.weftOver} weft-over.
              </p>
            </div>
          </div>
        )}
      </div>

      <div id="matrix-help" className="sr-only">
        Rows are picks (weft), columns are ends (warp). 1 means warp over weft, 0 means weft over warp.
        Drag to pan, hold Control or Command while scrolling to zoom, click a cell to inspect it. Arrow
        keys move the selected cell, Shift plus arrow keys pan, plus and minus zoom, 0 fits, T toggles
        the table.
      </div>

      <div className="matrix-readout" aria-live="polite">
        <div className="matrix-readout__coords">
          {selection ? (
            <>
              <span className="matrix-readout__selected">
                <span className="matrix-readout__dot" aria-hidden="true" />
                Selected: end {selection.x + 1} · pick {selection.y + 1}
              </span>
              <span className="meta-text">
                {view === "expanded"
                  ? "full pattern coordinate"
                  : `shown at repeat-unit position ${(selection.x % vw) + 1}, ${(selection.y % vh) + 1} (repeats every ${vw} ends / ${vh} picks)`}
              </span>
            </>
          ) : (
            <span className="meta-text">Click a cell or use the arrow keys to inspect it.</span>
          )}
        </div>
        <div className="matrix-readout__hover">
          {hoverCoord && hoverBinary != null ? (
            <span className="meta-text">
              Hover: end {hoverCoord.x + 1}, pick {hoverCoord.y + 1} ·{" "}
              {hoverBinary ? "warp over (1)" : "weft over (0)"}
            </span>
          ) : (
            <span className="meta-text">Drag to pan · Ctrl/⌘ + scroll to zoom</span>
          )}
        </div>
      </div>

      <div className="matrix-legend" aria-label="Legend">
        <span className="matrix-legend__item">
          <span className="matrix-legend__axis" aria-hidden="true">↓</span> Rows = picks (weft)
        </span>
        <span className="matrix-legend__item">
          <span className="matrix-legend__axis" aria-hidden="true">→</span> Columns = ends (warp)
        </span>
        <span className="matrix-legend__item">
          <svg width="14" height="14" viewBox="0 0 14 14" aria-hidden="true">
            <rect width="14" height="14" rx="2" fill="#181d27" />
            <line x1="7" y1="3.5" x2="7" y2="10.5" stroke="#fff" strokeWidth="2" strokeLinecap="round" />
          </svg>
          1 = warp over
        </span>
        <span className="matrix-legend__item">
          <svg width="14" height="14" viewBox="0 0 14 14" aria-hidden="true">
            <rect width="14" height="14" rx="2" fill="#cce7ff" />
            <line x1="3.5" y1="7" x2="10.5" y2="7" stroke="#0b3f7a" strokeWidth="2" strokeLinecap="round" />
          </svg>
          0 = weft over
        </span>
        <span className="matrix-legend__item">
          <span className="legend-dash" aria-hidden="true" /> Repeat boundary ({data.repeat.unitWarp}×
          {data.repeat.unitWeft})
        </span>
        {data.previewCells ? (
          <span className="matrix-legend__item">
            <span className="legend-swatch" aria-hidden="true" /> Yarn colour from preview
          </span>
        ) : null}
        <span className="matrix-legend__item">
          <span className="legend-finding" aria-hidden="true">!</span> Validation coordinate
        </span>
        {simActive || committedRowCount != null ? (
          <span className="matrix-legend__item">
            <span className="legend-rail" aria-hidden="true" /> Committed {committedRowCount ?? 0} /{" "}
            {data.rows} picks
            {currentPick != null ? ` · next pick ${Math.min(data.rows, currentPick + 1)}` : ""}
          </span>
        ) : null}
      </div>

      <div id="matrix-table-region">
        {showTable && table ? (
          table
        ) : (
          <p className="matrix-table-hint">
            <Table2 size={13} aria-hidden="true" /> Need a text version? Toggle{" "}
            <button type="button" className="link-btn" onClick={() => setTableOpen(true)}>
              Table view
            </button>{" "}
            for a grid you can read with a screen reader. Summary: {data.rows} picks × {data.columns} ends,{" "}
            {stats.warpOver} warp-over cells, {stats.weftOver} weft-over cells.
          </p>
        )}
      </div>

      <p className="sr-only" data-testid="matrix-summary">
        Matrix: {data.rows} picks by {data.columns} ends. {stats.warpOver} warp-over cells and{" "}
        {stats.weftOver} weft-over cells. Repeat unit {data.repeat.unitWeft} picks by{" "}
        {data.repeat.unitWarp} ends. Selected:{" "}
        {selection ? `end ${selection.x + 1}, pick ${selection.y + 1}` : "none"}.
      </p>
    </div>
  );
}

export { IconButton };
export const MatrixPanel = memo(MatrixPanelView);
