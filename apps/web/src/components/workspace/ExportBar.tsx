import clsx from "clsx";
import { ChevronDown, Download } from "lucide-react";
import { memo, useEffect, useMemo, useRef, useState } from "react";

import { api, EXPORT_FORMATS } from "../../api";
import type { DesignRun, ExportFormat } from "../../types";
import { resolveCssColour } from "../../lib/colour";
import { downloadDataUrl, downloadTextFile } from "../../lib/hooks";
import { normalizeFinalMatrix, type MatrixData } from "../../lib/matrix";

const FORMAT_LABEL: Record<ExportFormat, string> = {
  weave: ".weave source",
  json: "JSON data",
  svg: "SVG preview",
  png: "PNG image",
};

const FORMAT_HINT: Record<ExportFormat, string> = {
  weave: "Plain source file",
  json: "Full result record",
  svg: "Vector cloth preview",
  png: "Raster cloth preview",
};

const FORMAT_TOAST: Record<ExportFormat, string> = {
  weave: "Source file downloaded.",
  json: "JSON downloaded.",
  svg: "SVG downloaded.",
  png: "PNG downloaded.",
};

const UNAVAILABLE_REASON: Record<ExportFormat, string> = {
  weave: "No source file was made for this run.",
  json: "No result data is available yet.",
  svg: "No cloth preview was made for this run.",
  png: "No cloth preview was made for this run.",
};

function safeName(value: string): string {
  return value.replace(/[^a-zA-Z0-9._-]+/g, "-").replace(/^-+|-+$/g, "") || "design";
}

function renderPreviewPng(run: DesignRun, matrix: MatrixData | null): string | null {
  if (typeof document === "undefined") return null;
  const preview = run.preview;
  const width = preview?.width ?? matrix?.columns ?? 0;
  const height = preview?.height ?? matrix?.rows ?? 0;
  if (!width || !height || width > 512 || height > 512) return null;
  const cell = Math.max(2, Math.min(32, Math.floor(640 / Math.max(width, height))));
  const canvas = document.createElement("canvas");
  const pad = 24;
  canvas.width = width * cell + pad * 2;
  canvas.height = height * cell + pad * 2;
  let ctx: CanvasRenderingContext2D | null = null;
  try {
    ctx = canvas.getContext("2d");
  } catch {
    ctx = null;
  }
  if (!ctx) return null;
  ctx.fillStyle = "#fafdff";
  ctx.fillRect(0, 0, canvas.width, canvas.height);
  const cells = matrix?.previewCells ?? null;
  for (let y = 0; y < height; y += 1) {
    for (let x = 0; x < width; x += 1) {
      const binary = matrix?.cells[y % (matrix?.rows || 1)]?.[x % (matrix?.columns || 1)] ?? 0;
      const previewCell = cells?.[y]?.[x] ?? null;
      const previewColour = previewCell ? resolveCssColour(previewCell.colour ?? previewCell.color) : null;
      ctx.fillStyle = previewColour ?? (binary ? "#181d27" : "#cce7ff");
      ctx.fillRect(pad + x * cell, pad + y * cell, cell + 0.5, cell + 0.5);
    }
  }
  ctx.strokeStyle = "rgba(10,13,18,0.12)";
  ctx.strokeRect(pad + 0.5, pad + 0.5, width * cell - 1, height * cell - 1);
  try {
    return canvas.toDataURL("image/png");
  } catch {
    return null;
  }
}

function ExportBarView({
  designId,
  mode,
  run,
  matrix,
  onToast,
}: {
  designId: string | null;
  mode: "live" | "demo";
  run: DesignRun | null;
  matrix: MatrixData | null;
  onToast: (message: string) => void;
}) {
  const [open, setOpen] = useState(false);
  const [activeIndex, setActiveIndex] = useState(0);
  const rootRef = useRef<HTMLDivElement>(null);
  const toggleRef = useRef<HTMLButtonElement>(null);
  const menuRef = useRef<HTMLDivElement>(null);
  const pendingFocusRef = useRef<"first" | "last" | null>(null);

  const availability = useMemo<Record<ExportFormat, boolean>>(
    () => ({
      weave: mode === "demo" ? Boolean(run?.dsl_source) : Boolean(designId),
      json: Boolean(run),
      svg: Boolean(run?.preview_svg),
      png: Boolean(run?.preview || run?.preview_svg || matrix),
    }),
    [mode, designId, run, matrix],
  );

  const enabledRank = useMemo(() => {
    const ranks = new Map<ExportFormat, number>();
    let rank = 0;
    for (const format of EXPORT_FORMATS) {
      if (!availability[format]) continue;
      ranks.set(format, rank);
      rank += 1;
    }
    return ranks;
  }, [availability]);

  const menuItems = () =>
    Array.from(
      menuRef.current?.querySelectorAll<HTMLElement>(
        '[role="menuitem"]:not([aria-disabled="true"])',
      ) ?? [],
    );

  useEffect(() => {
    if (!open) return undefined;
    const onPointerDown = (event: PointerEvent) => {
      if (rootRef.current && !rootRef.current.contains(event.target as Node)) setOpen(false);
    };
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.defaultPrevented) return;
      if (event.key === "Escape") {
        setOpen(false);
        toggleRef.current?.focus();
      }
    };
    document.addEventListener("pointerdown", onPointerDown);
    document.addEventListener("keydown", onKeyDown);
    return () => {
      document.removeEventListener("pointerdown", onPointerDown);
      document.removeEventListener("keydown", onKeyDown);
    };
  }, [open]);

  useEffect(() => {
    if (!open) return;
    const pending = pendingFocusRef.current;
    if (!pending) return;
    pendingFocusRef.current = null;
    const items = menuItems();
    const index = pending === "first" ? 0 : items.length - 1;
    if (items[index]) {
      setActiveIndex(index);
      items[index].focus();
    }
  }, [open]);

  const downloadRunFormat = (format: ExportFormat) => {
    if (!run) return;
    const base = safeName(
      mode === "demo" ? `${designId ?? "sample"}-sample` : designId ?? "design",
    );
    if (format === "weave") {
      if (!run.dsl_source) {
        onToast(UNAVAILABLE_REASON.weave);
        return;
      }
      downloadTextFile(`${base}.weave`, run.dsl_source, "text/x-weave;charset=utf-8");
    } else if (format === "json") {
      const { design: _design, ...payload } = run;
      downloadTextFile(`${base}.json`, JSON.stringify(payload, null, 2), "application/json");
    } else if (format === "svg") {
      if (!run.preview_svg) {
        onToast(UNAVAILABLE_REASON.svg);
        return;
      }
      downloadTextFile(`${base}.svg`, run.preview_svg, "image/svg+xml");
    } else {
      const dataUrl = renderPreviewPng(run, matrix);
      if (!dataUrl) {
        onToast(UNAVAILABLE_REASON.png);
        return;
      }
      downloadDataUrl(`${base}.png`, dataUrl);
    }
    setOpen(false);
    onToast(FORMAT_TOAST[format]);
  };

  return (
    <div
      className="export-bar"
      data-testid="export-bar"
      ref={rootRef}
      onKeyDown={(event) => {
        if (event.key === "Escape" && open) {
          event.preventDefault();
          event.stopPropagation();
          setOpen(false);
          toggleRef.current?.focus();
          return;
        }
        const isArrow = event.key === "ArrowDown" || event.key === "ArrowUp";
        const isJump = event.key === "Home" || event.key === "End";
        if (!isArrow && !isJump) return;
        if (!open) {
          if (!isArrow) return;
          event.preventDefault();
          pendingFocusRef.current = event.key === "ArrowDown" ? "first" : "last";
          setOpen(true);
          return;
        }
        event.preventDefault();
        const items = menuItems();
        if (items.length === 0) return;
        const current = items.indexOf(document.activeElement as HTMLElement);
        let next = 0;
        if (event.key === "ArrowDown") next = current < 0 ? 0 : (current + 1) % items.length;
        else if (event.key === "ArrowUp")
          next = current < 0 ? items.length - 1 : (current - 1 + items.length) % items.length;
        else if (event.key === "End") next = items.length - 1;
        setActiveIndex(next);
        items[next]?.focus();
      }}
    >
      <button
        ref={toggleRef}
        type="button"
        className="btn btn--secondary btn--sm export-bar__toggle"
        aria-haspopup="menu"
        aria-expanded={open}
        onClick={(event) => {
          const next = !open;
          if (next) {
            setActiveIndex(0);
            if (event.detail === 0) pendingFocusRef.current = "first";
          }
          setOpen(next);
        }}
        data-testid="export-toggle"
      >
        <Download size={14} aria-hidden="true" />
        Export
        <ChevronDown size={14} aria-hidden="true" className={clsx("export-bar__chevron", open && "is-open")} />
      </button>
      {open ? (
        <div ref={menuRef} className="export-menu" role="menu" aria-label="Export design">
          {EXPORT_FORMATS.map((format) => {
            const available = availability[format];
            const label = FORMAT_LABEL[format];
            const hint = available ? FORMAT_HINT[format] : UNAVAILABLE_REASON[format];
            const rank = enabledRank.get(format);
            if (!available) {
              return (
                <button
                  key={format}
                  type="button"
                  role="menuitem"
                  className="export-menu__item is-disabled"
                  aria-disabled="true"
                  tabIndex={-1}
                  onClick={() => onToast(hint)}
                >
                  <span className="export-menu__label">{label}</span>
                  <span className="export-menu__hint">{hint}</span>
                </button>
              );
            }
            const handleMouseEnter = () => {
              if (rank != null) setActiveIndex(rank);
            };
            if (format === "weave" && mode === "live") {
              const href = designId ? api.exportUrl(designId, format) : undefined;
              return (
                <a
                  key={format}
                  role="menuitem"
                  className="export-menu__item"
                  href={href}
                  download
                  tabIndex={rank === activeIndex ? 0 : -1}
                  onMouseEnter={handleMouseEnter}
                  onClick={() => {
                    setOpen(false);
                    onToast(FORMAT_TOAST[format]);
                  }}
                >
                  <span className="export-menu__label">{label}</span>
                  <span className="export-menu__hint">{hint}</span>
                </a>
              );
            }
            return (
              <button
                key={format}
                type="button"
                role="menuitem"
                className="export-menu__item"
                tabIndex={rank === activeIndex ? 0 : -1}
                onMouseEnter={handleMouseEnter}
                onClick={() => downloadRunFormat(format)}
              >
                <span className="export-menu__label">{label}</span>
                <span className="export-menu__hint">{hint}</span>
              </button>
            );
          })}
        </div>
      ) : null}
    </div>
  );
}

export { normalizeFinalMatrix };
export const ExportBar = memo(ExportBarView);
