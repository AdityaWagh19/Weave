import clsx from "clsx";
import { MousePointerClick } from "lucide-react";

import type { LoomState } from "../../types";
import { resolveCssColour } from "../../lib/colour";
import type { Coord } from "../../lib/findings";
import {
  isShaftRaised,
  shaftForEnd,
  treadleForPick,
  type MatrixData,
  type NormalizedDraft,
} from "../../lib/matrix";
import { ColourSwatch } from "./SpecSummary";

export function CellInspector({
  data,
  draft,
  selection,
  state,
}: {
  data: MatrixData;
  draft: NormalizedDraft;
  selection: Coord | null;
  state?: LoomState | null;
}) {
  if (!selection) {
    return (
      <div className="cell-inspector cell-inspector--empty" role="status">
        <MousePointerClick size={18} aria-hidden="true" />
        <p>
          <strong>No cell selected.</strong> Click a cell in the matrix (or use the arrow keys) to
          inspect its interlacement, yarn colours, panel/motif attribution and draft mapping.
        </p>
      </div>
    );
  }
  const { x, y } = selection;
  const inBounds = x >= 0 && y >= 0 && x < data.columns && y < data.rows;
  if (!inBounds) {
    return (
      <div className="cell-inspector cell-inspector--empty" role="status">
        <p>
          Selected coordinate end {x + 1}, pick {y + 1} is outside the {data.columns} × {data.rows}{" "}
          matrix.
        </p>
      </div>
    );
  }
  const binary = data.cells[y][x] ?? 0;
  const preview = data.previewCells?.[y]?.[x] ?? null;
  const previewColour = preview ? preview.colour ?? preview.color : null;
  const warpColour = preview?.warp_colour ?? preview?.warp_color ?? null;
  const weftColour = preview?.weft_colour ?? preview?.weft_color ?? null;
  const motifColour = preview?.motif_colour ?? preview?.motif_color ?? null;
  const shaft = shaftForEnd(draft, x);
  const treadle = treadleForPick(draft, y);
  const raised =
    shaft != null && draft.liftPlan.size > 0 ? isShaftRaised(draft, y, shaft) : null;
  const raisedShafts = draft.liftPlan.get(y);
  const unitX = data.repeat.unitWarp;
  const unitY = data.repeat.unitWeft;
  const simPick = state?.current_pick;
  const pickCommitted =
    state && typeof state.committed_row_count === "number" ? y < state.committed_row_count : null;

  return (
    <div className="cell-inspector" data-testid="cell-inspector" aria-live="polite">
      <div className="cell-inspector__grid">
        <div className="cell-inspector__primary">
          <div
            className={clsx("cell-inspector__swatch", binary ? "is-warp" : "is-weft")}
            style={previewColour && resolveCssColour(previewColour) ? { background: resolveCssColour(previewColour) ?? undefined } : undefined}
            aria-hidden="true"
          >
            <span>{binary ? "W" : "F"}</span>
          </div>
          <div>
            <p className="cell-inspector__coord">
              End {x + 1} <span aria-hidden="true">·</span> Pick {y + 1}
            </p>
            <p className="cell-inspector__interlace">
              {binary === 1 ? "Warp over weft (1)" : "Weft over warp (0)"}
              <span className="meta-text">
                {" "}
                · zero-based (x={x}, y={y}) · repeat offset ({x % unitX}, {y % unitY})
              </span>
            </p>
          </div>
        </div>
        <dl className="cell-inspector__facts">
          <div>
            <dt>Interlacement</dt>
            <dd>
              <code className="code-pill">{binary}</code> {binary ? "warp floats over" : "weft floats over"}
            </dd>
          </div>
          <div>
            <dt>Preview colour</dt>
            <dd>
              {previewColour ? <ColourSwatch value={previewColour} /> : <span className="muted">No preview cell colour</span>}
            </dd>
          </div>
          <div>
            <dt>Warp yarn</dt>
            <dd>{warpColour ? <ColourSwatch value={warpColour} /> : <span className="muted">—</span>}</dd>
          </div>
          <div>
            <dt>Weft yarn</dt>
            <dd>{weftColour ? <ColourSwatch value={weftColour} /> : <span className="muted">—</span>}</dd>
          </div>
          <div>
            <dt>Panel</dt>
            <dd>{preview?.panel_id ? <code className="code-pill">{preview.panel_id}</code> : <span className="muted">None</span>}</dd>
          </div>
          <div>
            <dt>Motif</dt>
            <dd>
              {preview?.motif_id ? (
                <span className="inline-pair">
                  <code className="code-pill">{preview.motif_id}</code>
                  {motifColour ? <ColourSwatch value={motifColour} /> : null}
                </span>
              ) : (
                <span className="muted">None</span>
              )}
            </dd>
          </div>
          <div>
            <dt>Colourway</dt>
            <dd>
              {preview?.colourway_id ? (
                <code className="code-pill">{preview.colourway_id}</code>
              ) : (
                <span className="muted">None</span>
              )}
            </dd>
          </div>
          <div>
            <dt>Draft mapping</dt>
            <dd>
              {draft.present ? (
                <span className="draft-map">
                  {shaft != null ? (
                    <span className="pill pill--soft pill--sm">
                      Threading · shaft {shaft}
                    </span>
                  ) : null}
                  {treadle != null ? (
                    <span className="pill pill--soft pill--sm">Treadling · treadle {treadle}</span>
                  ) : null}
                  {raised != null ? (
                    <span className={clsx("pill pill--sm", raised ? "pill--shaft-up" : "pill--soft")}>
                      {raised ? "▲ shaft raised on this pick" : "▼ shaft down on this pick"}
                    </span>
                  ) : null}
                  {!shaft && !treadle && raised == null ? <span className="muted">Not mapped in draft</span> : null}
                </span>
              ) : (
                <span className="muted">No draft artifact</span>
              )}
            </dd>
          </div>
          {raisedShafts && raisedShafts.size > 0 ? (
            <div>
              <dt>Lift set for pick {y + 1}</dt>
              <dd className="inline-pair">
                {[...raisedShafts]
                  .sort((a, b) => a - b)
                  .map((id) => (
                    <span key={id} className="pill pill--soft pill--sm">
                      S{id}
                    </span>
                  ))}
              </dd>
            </div>
          ) : null}
          {state ? (
            <div>
              <dt>Simulation</dt>
              <dd className="meta-text">
                {pickCommitted == null
                  ? "—"
                  : pickCommitted
                    ? "Pick row committed to fabric"
                    : "Pick row not yet committed"}
                {simPick != null
                  ? ` · backend current pick ${Math.min((state.total_picks ?? data.rows), simPick + 1)}`
                  : ""}
              </dd>
            </div>
          ) : null}
        </dl>
      </div>
      {!data.previewCells ? (
        <p className="cell-inspector__note meta-text">
          {data.previewAligned
            ? "No preview cells in this result — topology is shown with the default warp/weft palette."
            : "Preview cells are absent or a different size from the pattern matrix, so topology uses the pattern matrix and default palette."}
        </p>
      ) : null}
    </div>
  );
}
