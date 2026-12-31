import clsx from "clsx";

import type { LoomState } from "../../types";
import { inkFor, resolveCssColour } from "../../lib/colour";
import type { Coord } from "../../lib/findings";
import {
  isShaftRaised,
  shaftForEnd,
  treadleForPick,
  type MatrixData,
  type NormalizedDraft,
} from "../../lib/matrix";
import { ColourSwatch } from "./SpecSummary";
import { Tag } from "./WorkspacePrimitives";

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
        <p>Select a cell in the 2D pattern, or use the arrow keys, to inspect it.</p>
      </div>
    );
  }
  const { x, y } = selection;
  const inBounds = x >= 0 && y >= 0 && x < data.columns && y < data.rows;
  if (!inBounds) {
    return (
      <div className="cell-inspector cell-inspector--empty" role="status">
        <p>
          This cell (end {x + 1}, pick {y + 1}) is outside the {data.columns} × {data.rows} pattern.
        </p>
      </div>
    );
  }
  const binary = data.cells[y][x] ?? 0;
  const preview = data.previewCells?.[y]?.[x] ?? null;
  const previewColour = preview ? preview.colour ?? preview.color : null;
  const previewCss = previewColour ? resolveCssColour(previewColour) : null;
  const warpColour = preview?.warp_colour ?? preview?.warp_color ?? null;
  const weftColour = preview?.weft_colour ?? preview?.weft_color ?? null;
  const motifColour = preview?.motif_colour ?? preview?.motif_color ?? null;
  const shaft = shaftForEnd(draft, x);
  const treadle = treadleForPick(draft, y);
  const raised = shaft != null && draft.liftPlan.size > 0 ? isShaftRaised(draft, y, shaft) : null;
  const raisedShafts = draft.liftPlan.get(y);
  const unitX = data.repeat.unitWarp;
  const unitY = data.repeat.unitWeft;
  const simPick = state?.current_pick;
  const pickCommitted =
    state && typeof state.committed_row_count === "number" ? y < state.committed_row_count : null;

  return (
    <div className="cell-inspector" data-testid="cell-inspector" aria-live="polite">
      <div className="cell-inspector__row">
        <div
          className={clsx("cell-inspector__swatch", binary ? "is-warp" : "is-weft")}
          style={previewCss ? { background: previewCss, color: inkFor(previewCss) } : undefined}
          aria-hidden="true"
        >
          <span>{binary ? "W" : "F"}</span>
        </div>
        <p className="cell-inspector__line">
          <strong>
            End {x + 1}, pick {y + 1}
          </strong>
          <span>
            {binary === 1 ? "warp over" : "weft over"}
            {shaft != null ? ` · shaft ${shaft}` : ""}
            {treadle != null ? ` · treadle ${treadle}` : ""}
            {raised != null ? (raised ? " · raised" : " · lowered") : ""}
          </span>
        </p>
      </div>
      <details className="cell-inspector__more">
        <summary>Cell details</summary>
        <dl className="cell-inspector__facts">
          <div>
            <dt>Interlacement</dt>
            <dd>
              <code className="code-pill">{binary}</code> {binary ? "warp over weft" : "weft over warp"}
            </dd>
          </div>
          <div>
            <dt>Preview</dt>
            <dd>
              {previewColour ? (
                <ColourSwatch value={previewColour} />
              ) : (
                <span className="muted">No preview color</span>
              )}
            </dd>
          </div>
          <div>
            <dt>Warp yarn</dt>
            <dd>{warpColour ? <ColourSwatch value={warpColour} /> : <span className="muted">–</span>}</dd>
          </div>
          <div>
            <dt>Weft yarn</dt>
            <dd>{weftColour ? <ColourSwatch value={weftColour} /> : <span className="muted">–</span>}</dd>
          </div>
          <div>
            <dt>Panel</dt>
            <dd>
              {preview?.panel_id ? (
                <code className="code-pill">{preview.panel_id}</code>
              ) : (
                <span className="muted">None</span>
              )}
            </dd>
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
            <dt>Repeat offset</dt>
            <dd className="meta-text">
              ({x % unitX}, {y % unitY}) in a {unitX} × {unitY} repeat
            </dd>
          </div>
          <div>
            <dt>Draft mapping</dt>
            <dd>
              {draft.present ? (
                <span className="draft-map">
                  {shaft != null ? <Tag mono>Threading · shaft {shaft}</Tag> : null}
                  {treadle != null ? <Tag mono>Treadling · treadle {treadle}</Tag> : null}
                  {raised != null ? (
                    <Tag tone={raised ? "info" : "neutral"}>
                      {raised ? "Shaft raised" : "Shaft lowered"}
                    </Tag>
                  ) : null}
                  {!shaft && !treadle && raised == null ? (
                    <span className="muted">Not mapped in draft</span>
                  ) : null}
                </span>
              ) : (
                <span className="muted">No draft</span>
              )}
            </dd>
          </div>
          {raisedShafts && raisedShafts.size > 0 ? (
            <div>
              <dt>Lift set</dt>
              <dd className="inline-pair">
                {[...raisedShafts]
                  .sort((a, b) => a - b)
                  .map((id) => (
                    <Tag key={id} mono>
                      S{id}
                    </Tag>
                  ))}
              </dd>
            </div>
          ) : null}
          {state ? (
            <div>
              <dt>Simulation</dt>
              <dd className="meta-text">
                {pickCommitted == null
                  ? "Not reported"
                  : pickCommitted
                    ? "Pick row committed"
                    : "Pick row not yet committed"}
                {simPick != null
                  ? ` · current pick ${Math.min(state.total_picks ?? data.rows, simPick + 1)}`
                  : ""}
              </dd>
            </div>
          ) : null}
        </dl>
        {!data.previewCells ? (
          <p className="cell-inspector__note meta-text">
            {data.previewAligned
              ? "No preview cells in this result. Topology uses the default warp and weft colors."
              : "Preview cells are missing or do not match the 2D pattern, so topology uses the default colors."}
          </p>
        ) : null}
      </details>
    </div>
  );
}
