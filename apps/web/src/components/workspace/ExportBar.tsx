import clsx from "clsx";
import { Download } from "lucide-react";
import { memo, useMemo } from "react";

import { api, EXPORT_FORMATS } from "../../api";
import type { DesignRun, ExportFormat } from "../../types";
import { resolveCssColour } from "../../lib/colour";
import { downloadDataUrl, downloadTextFile } from "../../lib/hooks";
import { normalizeFinalMatrix, type MatrixData } from "../../lib/matrix";

const FORMAT_LABEL: Record<ExportFormat, string> = {
  weave: ".weave",
  json: "JSON",
  svg: "SVG",
  png: "PNG",
};

function safeName(value: string): string {
  return value.replace(/[^a-zA-Z0-9._-]+/g, "-").replace(/^-+|-+$/g, "") || "design";
}

function renderPreviewPng(run: DesignRun, matrix: MatrixData | null, designId: string): string | null {
  if (typeof document === "undefined") return null;
  const preview = run.preview;
  const width = preview?.width ?? matrix?.columns ?? 0;
  const height = preview?.height ?? matrix?.rows ?? 0;
  if (!width || !height || width > 512 || height > 512) return null;
  const cell = Math.max(8, Math.min(32, Math.floor(640 / Math.max(width, height))));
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
  const sampleRun = useMemo(() => run, [run]);
  const hasRun = Boolean(run);

  if (mode === "live") {
    return (
      <div className="export-bar" data-testid="export-bar" role="group" aria-label="Export design">
        <span className="export-bar__label">
          <Download size={14} aria-hidden="true" /> Export
        </span>
        {EXPORT_FORMATS.map((format) => {
          const href = designId ? api.exportUrl(designId, format) : undefined;
          return (
            <a
              key={format}
              className={clsx("btn btn--ghost btn--sm export-bar__link", !href && "is-disabled")}
              href={href}
              download
              aria-disabled={!href}
              onClick={(event) => {
                if (!href) {
                  event.preventDefault();
                  return;
                }
                onToast(`Requested the ${FORMAT_LABEL[format]} export from the server.`);
              }}
            >
              {FORMAT_LABEL[format]}
            </a>
          );
        })}
      </div>
    );
  }

  const downloadSample = (format: ExportFormat) => {
    if (!sampleRun) return;
    const base = safeName(`${designId ?? "sample"}-sample`);
    if (format === "weave") {
      if (!sampleRun.dsl_source) {
        onToast("This sample has no DSL source — the pipeline stopped before DSL generation.");
        return;
      }
      downloadTextFile(`${base}.weave`, sampleRun.dsl_source, "text/plain;charset=utf-8");
      onToast("Sample .weave file downloaded — built from the frozen fixture, not a server export.");
      return;
    }
    if (format === "json") {
      const { design: _design, ...payload } = sampleRun;
      downloadTextFile(`${base}.json`, JSON.stringify(payload, null, 2), "application/json");
      onToast("Sample JSON downloaded — frozen fixture data, not a server bundle.");
      return;
    }
    if (format === "svg") {
      if (!sampleRun.preview_svg) {
        onToast("This sample has no preview SVG — the preview stage didn't run.");
        return;
      }
      downloadTextFile(`${base}.svg`, sampleRun.preview_svg, "image/svg+xml");
      onToast("Sample SVG downloaded — deterministic preview rendered by the core.");
      return;
    }
    if (format === "png") {
      const dataUrl = renderPreviewPng(sampleRun, matrix, designId ?? "sample");
      if (!dataUrl) {
        onToast("This sample has no preview raster — the preview stage didn't run.");
        return;
      }
      downloadDataUrl(`${base}.png`, dataUrl);
      onToast("Sample PNG downloaded — rasterised in your browser from the frozen preview cells.");
    }
  };

  const availability: Record<ExportFormat, boolean> = {
    weave: Boolean(run?.dsl_source),
    json: hasRun,
    svg: Boolean(run?.preview_svg),
    png: Boolean(run?.preview || matrix),
  };

  return (
    <div className="export-bar" data-testid="export-bar" role="group" aria-label="Export sample data">
      <span className="export-bar__label">
        <Download size={14} aria-hidden="true" /> Sample exports
      </span>
      {EXPORT_FORMATS.map((format) => (
        <button
          key={format}
          type="button"
          className={clsx("btn btn--ghost btn--sm", !availability[format] && "is-muted")}
          onClick={() => downloadSample(format)}
          title={
            availability[format]
              ? `Download ${FORMAT_LABEL[format]} built from this frozen fixture`
              : `This sample has no ${FORMAT_LABEL[format]} output`
          }
        >
          {FORMAT_LABEL[format]}
        </button>
      ))}
    </div>
  );
}

export { normalizeFinalMatrix };
export const ExportBar = memo(ExportBarView);
