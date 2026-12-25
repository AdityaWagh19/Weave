import clsx from "clsx";

import type { WeaveMatrix } from "./structures";

/**
 * Flat, deterministic interlacement swatch rendered as crisp SVG rectangles.
 * Rows are picks, columns are ends; 1 = warp over (ink), 0 = weft over (light).
 */
export function WeaveSwatch({
  matrix,
  ink,
  light,
  className,
}: {
  matrix: WeaveMatrix;
  ink: string;
  light: string;
  className?: string;
}) {
  const rows = matrix.length;
  const cols = matrix[0]?.length ?? 0;
  return (
    <svg
      className={clsx("weave-swatch", className)}
      viewBox={`0 0 ${cols} ${rows}`}
      preserveAspectRatio="none"
      role="presentation"
      aria-hidden="true"
      focusable="false"
    >
      {matrix.map((row, y) =>
        row.map((cell, x) => (
          <rect
            key={`${x}-${y}`}
            x={x}
            y={y}
            width={1.02}
            height={1.02}
            fill={cell ? ink : light}
          />
        )),
      )}
    </svg>
  );
}
