import { Info } from "lucide-react";

import { resolveCssColour } from "../../lib/colour";
import { clamp, type MatrixData } from "../../lib/matrix";
import { fabricRowColour, sampleIndices, type LoomVisualModel } from "./loomModel";

function rowCells(
  model: LoomVisualModel,
  matrix: MatrixData | null,
  rows: number,
  columns: number,
): Array<{ pick: number; cells: string[]; binary: number[] }> {
  const result: Array<{ pick: number; cells: string[]; binary: number[] }> = [];
  const committed = Math.min(model.fabricRows.length, clamp(model.committedCount, 0, rows || model.totalPicks || 0));
  const capRows = 24;
  const capCols = 24;
  const pickIndices: number[] = [];
  if (committed > 0) {
    const step = Math.max(1, Math.ceil(committed / capRows));
    for (let pick = 0; pick < committed; pick += step) pickIndices.push(pick);
    if (pickIndices[pickIndices.length - 1] !== committed - 1) pickIndices.push(committed - 1);
  }
  const colIndices = sampleIndices(Math.max(1, columns), Math.min(capCols, Math.max(1, columns)));
  for (const pick of pickIndices) {
    const cells: string[] = [];
    const binary: number[] = [];
    for (const col of colIndices) {
      const raw = fabricRowColour(matrix, model.fabricRows, pick, col);
      cells.push(resolveCssColour(raw) ?? "#cce7ff");
      binary.push(
        model.fabricRows[pick]?.[col] ?? matrix?.cells[pick % Math.max(1, rows)]?.[col % Math.max(1, columns)] ?? 0,
      );
    }
    result.push({ pick, cells, binary });
  }
  return result;
}

/**
 * Accessible no-WebGL fallback: a schematic SVG loom plus text/symbol status
 * and a committed-fabric strip rendered as DOM shapes from the same model that
 * drives the 3D scene.
 */
export function LoomFallback({
  model,
  matrix,
  rows,
  columns,
  reason = "WebGL unavailable",
}: {
  model: LoomVisualModel;
  matrix: MatrixData | null;
  rows: number;
  columns: number;
  reason?: string;
}) {
  const strip = rowCells(model, matrix, rows, columns);
  const shaftCount = Math.max(1, model.shaftCount);
  const displayShafts = Math.min(shaftCount, 8);
  const raisedSet = new Set(model.raisedShafts);
  const active = model.phase === "weft_insertion" || model.phase === "beat_up" || model.phase === "take_up";
  const failed = model.fabricStatus === "failed";
  const complete = model.fabricStatus === "complete";

  // Warp lines sampled for the schematic cross-section
  const warpLines = Array.from({ length: 9 }, (_, index) => index);
  const stripWidth = 190;
  const stripHeight = 96;
  const colCount = Math.max(1, strip[0]?.cells.length ?? 1);
  const rowCount = Math.max(1, strip.length);
  const cellW = stripWidth / colCount;
  const cellH = stripHeight / rowCount;

  return (
    <div className="loom-fallback" data-testid="loom-fallback">
      <div className="loom-fallback__svg-wrap">
        <svg
          viewBox="0 0 640 310"
          className="loom-fallback__svg"
          role="img"
          aria-label={`Schematic of a dobby loom: phase ${model.phaseLabel}, pick ${model.pickDisplay} of ${model.totalPicks}, raised shafts ${model.raisedShafts.join(", ") || "none"}, fabric ${model.fabricLabel}.`}
        >
          <defs>
            <linearGradient id="fallback-cloth" x1="0" y1="0" x2="1" y2="0">
              <stop offset="0" stopColor="#fff8e8" />
              <stop offset="1" stopColor="#ffe9d6" />
            </linearGradient>
            <pattern id="fallback-hatch" width="10" height="10" patternUnits="userSpaceOnUse" patternTransform="rotate(35)">
              <rect width="10" height="10" fill="transparent" />
              <line x1="0" y1="0" x2="0" y2="10" stroke="#b42318" strokeWidth="2.5" opacity="0.5" />
            </pattern>
          </defs>
          {/* sky stage */}
          <rect x="0" y="0" width="640" height="310" rx="28" fill="#f1f8ff" />
          <circle cx="552" cy="58" r="34" fill="#cce7ff" opacity="0.7" />
          <circle cx="80" cy="244" r="46" fill="#f1e6ff" opacity="0.7" />

          {/* loom frame */}
          <rect x="34" y="30" width="572" height="250" rx="26" fill="none" stroke="#ffd1b8" strokeWidth="10" />
          <rect x="52" y="46" width="14" height="218" rx="7" fill="#ffe3d2" />
          <rect x="574" y="46" width="14" height="218" rx="7" fill="#ffe3d2" />

          {/* warp beam + cloth beam */}
          <circle cx="86" cy="118" r="22" fill="#f4d9ae" />
          <circle cx="86" cy="118" r="8" fill="#ffd1b8" />
          <circle cx="548" cy="216" r="19" fill="#f4d9ae" />
          <circle cx="548" cy="216" r="7" fill="#ffd1b8" />

          {/* warp sheet cross-section */}
          {warpLines.map((index) => {
            const yOffset = (index - 4) * 3.6;
            const shaft = index % displayShafts;
            const raised = raisedSet.has(shaft + 1);
            const heddleY = raised ? 108 + yOffset * 0.4 : 150 + yOffset * 0.6;
            return (
              <g key={index}>
                <path
                  d={`M108 ${112 + yOffset * 0.2} L286 ${heddleY} L446 ${164 + yOffset * 0.4}`}
                  fill="none"
                  stroke={index % 3 === 0 ? "#b8a98f" : "#d9c9ae"}
                  strokeWidth="1.6"
                />
              </g>
            );
          })}

          {/* shafts as clay frames */}
          {Array.from({ length: displayShafts }).map((_, index) => {
            const raised = raisedSet.has(index + 1);
            const x = 286;
            const baseY = 84 + index * (118 / Math.max(1, displayShafts));
            const y = baseY - (raised ? 12 : 0);
            const palette = ["#c9b6ff", "#a7dcff", "#b1ecd0", "#ffe391", "#ffc7a8", "#bfe2ff"];
            return (
              <g key={index}>
                <rect
                  x={x - 20}
                  y={y}
                  width="40"
                  height="11"
                  rx="5.5"
                  fill={palette[index % palette.length]}
                  opacity={raised ? 1 : 0.55}
                />
                <text x={x} y={y - 4} textAnchor="middle" fontSize="9" fill="#535862" fontWeight="600">
                  S{index + 1}
                  {raised ? " ▲" : " ▼"}
                </text>
              </g>
            );
          })}
          {shaftCount > displayShafts ? (
            <text x="286" y="238" textAnchor="middle" fontSize="9" fill="#93979f">
              +{shaftCount - displayShafts} more shafts
            </text>
          ) : null}

          {/* reed */}
          <g transform={model.phase === "beat_up" ? "translate(14 0)" : undefined}>
            <rect x="416" y="104" width="6" height="108" rx="3" fill="#b7dcff" />
            {Array.from({ length: 7 }).map((_, index) => (
              <rect key={index} x={428 + index * 5} y="110" width="2.6" height="96" rx="1.3" fill="#9fd0ff" />
            ))}
            <rect x="428" y="104" width="38" height="6" rx="3" fill="#d9ecff" />
            <rect x="428" y="206" width="38" height="6" rx="3" fill="#d9ecff" />
          </g>

          {/* weft path / shuttle */}
          {model.phase === "weft_insertion" ? (
            <g>
              <line x1="170" y1="134" x2="392" y2="134" stroke="#0069e0" strokeWidth="5" strokeLinecap="round" />
              <rect x="368" y="122" width="52" height="22" rx="11" fill="#181d27" />
              <rect x="382" y="117" width="22" height="10" rx="5" fill="#fff2be" />
              <circle cx="410" cy="133" r="6" fill="#0069e0" />
            </g>
          ) : null}
          {model.phase === "beat_up" ? (
            <line x1="170" y1="162" x2="456" y2="162" stroke="#0069e0" strokeWidth="5" strokeLinecap="round" />
          ) : null}

          {/* committed cloth strip */}
          <g transform="translate(446 170)">
            <rect x="0" y="0" width={stripWidth} height={stripHeight} rx="10" fill="url(#fallback-cloth)" />
            {strip.map((row, rowIndex) =>
              row.cells.map((colour, colIndex) => (
                <rect
                  key={`${row.pick}-${colIndex}`}
                  x={colIndex * cellW}
                  y={rowIndex * cellH}
                  width={cellW + 0.6}
                  height={cellH + 0.6}
                  fill={colour}
                  opacity="0.95"
                />
              )),
            )}
            {strip.length === 0 ? (
              <g stroke="#c9bda9" strokeWidth="2" opacity="0.6">
                {Array.from({ length: 9 }).map((_, index) => (
                  <line key={index} x1={8 + index * 21} y1="6" x2={8 + index * 21} y2={stripHeight - 6} />
                ))}
              </g>
            ) : null}
            {failed ? (
              <>
                <rect x="0" y="0" width={stripWidth} height={stripHeight} rx="10" fill="url(#fallback-hatch)" />
                <rect x="1.5" y="1.5" width={stripWidth - 3} height={stripHeight - 3} rx="9" fill="none" stroke="#b42318" strokeWidth="3" />
              </>
            ) : null}
            <rect x="0" y="0" width={stripWidth} height={stripHeight} rx="10" fill="none" stroke={complete ? "#0b5130" : "#d9c9ae"} strokeWidth="2" />
          </g>

          {active ? <circle cx="150" cy="134" r="7" fill="#0069e0" opacity="0.25" /> : null}
        </svg>
      </div>

      <div className="loom-fallback__note" role="note">
        <span className="loom-fallback__badge" aria-hidden="true">
          <Info size={15} />
        </span>
        <p>
          <strong>{reason}.</strong> The 2D/text loom fallback is active — phase, pick, shaft positions
          and committed fabric all come from the same server state as the 3D view. The matrix, draft,
          validation and simulation log stay fully usable.
        </p>
      </div>

      <div className="loom-fallback__details">
        <div className="loom-fallback__detail">
          <span className="loom-fallback__label">Fabric</span>
          <p>
            {model.fabricSymbol} {model.fabricLabel}
          </p>
        </div>
        <div className="loom-fallback__detail">
          <span className="loom-fallback__label">Shafts ({model.shaftCount})</span>
          <p className="shaft-text">
            {Array.from({ length: Math.max(1, model.shaftCount) }).map((_, index) => {
              const up = Boolean(model.shaftPositions[index]);
              return (
                <span key={index} className={up ? "shaft-text__item is-up" : "shaft-text__item"}>
                  S{index + 1} {up ? "▲ raised" : "▼ lowered"}
                </span>
              );
            })}
          </p>
        </div>
        <div className="loom-fallback__detail">
          <span className="loom-fallback__label">Committed fabric strip</span>
          <p>
            {strip.length === 0
              ? "No committed picks yet — raw warp only."
              : `Showing ${strip.length} committed ${strip.length === 1 ? "pick" : "picks"} × ${colCount} sampled ${colCount === 1 ? "end" : "ends"}, oldest at the cloth beam.`}
          </p>
        </div>
      </div>
    </div>
  );
}
