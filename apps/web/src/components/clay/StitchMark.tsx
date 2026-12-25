import clsx from "clsx";

import { useSvgId } from "./useSvgId";

const TONES = {
  iris: ["#c2e6ff", "#3e98ff", "#0b5fd2"],
  peach: ["#ffe5d2", "#ff9d73", "#e27249"],
  solar: ["#fff4bd", "#ffcb44", "#e0a11a"],
  lavender: ["#f2e5ff", "#b58df1", "#7a54ce"],
  mint: ["#dbf9ea", "#72d6ab", "#39a77e"],
} as const;

/**
 * A plump clay cross-stitch made of two curved, tapered thread strokes — one
 * tucked under the other, with a tiny loose tail so it reads as thread rather
 * than a rigid X icon.
 */
export function StitchMark({
  className,
  width = 26,
  tone = "iris",
}: {
  className?: string;
  width?: number;
  tone?: "iris" | "peach" | "solar" | "lavender" | "mint";
}) {
  const id = useSvgId("stitch");
  const under = `under-${id}`;
  const over = `over-${id}`;
  const tail = `tail-${id}`;

  const [light, mid, deep] = TONES[tone] ?? TONES.iris;

  return (
    <svg
      className={clsx("clay-asset", className)}
      width={width}
      viewBox="0 0 48 48"
      role="presentation"
      aria-hidden="true"
    >
      <defs>
        <linearGradient id={under} gradientUnits="userSpaceOnUse" x1="8" y1="12" x2="38" y2="38">
          <stop offset="0" stopColor={light} />
          <stop offset="0.55" stopColor={mid} />
          <stop offset="1" stopColor={deep} />
        </linearGradient>
        <linearGradient id={over} gradientUnits="userSpaceOnUse" x1="38" y1="10" x2="10" y2="38">
          <stop offset="0" stopColor={light} />
          <stop offset="0.5" stopColor={mid} />
          <stop offset="1" stopColor={deep} />
        </linearGradient>
        <linearGradient id={tail} gradientUnits="userSpaceOnUse" x1="36" y1="35" x2="44" y2="46">
          <stop offset="0" stopColor={mid} />
          <stop offset="1" stopColor={deep} />
        </linearGradient>
      </defs>

      {/* loose tail behind */}
      <path
        d="M36 36 C41 38 43 42 40 45"
        fill="none"
        stroke={`url(#${tail})`}
        strokeWidth="3.2"
        strokeLinecap="round"
      />

      {/* strand tucked underneath */}
      <path
        d="M10 15 C18 20 27 28 37 36"
        fill="none"
        stroke={deep}
        strokeOpacity="0.22"
        strokeWidth="9.6"
        strokeLinecap="round"
        transform="translate(1 2)"
      />
      <path d="M10 15 C18 20 27 28 37 36" fill="none" stroke={`url(#${under})`} strokeWidth="8.6" strokeLinecap="round" />
      <path
        d="M12.5 16.5 C19 21.5 26 28 32.5 33.5"
        fill="none"
        stroke="#ffffff"
        strokeOpacity="0.45"
        strokeWidth="2.1"
        strokeLinecap="round"
      />

      {/* strand passing over */}
      <path
        d="M36 12 C29 20 20 27 11 36"
        fill="none"
        stroke={deep}
        strokeOpacity="0.28"
        strokeWidth="9.8"
        strokeLinecap="round"
        transform="translate(1.2 1.8)"
      />
      <path d="M36 12 C29 20 20 27 11 36" fill="none" stroke={`url(#${over})`} strokeWidth="8.6" strokeLinecap="round" />
      <path
        d="M32.5 14 C27 20 21.5 25 15.5 30.5"
        fill="none"
        stroke="#ffffff"
        strokeOpacity="0.5"
        strokeWidth="2.1"
        strokeLinecap="round"
      />
      <circle cx="23.4" cy="24.2" r="1.7" fill="#ffffff" opacity="0.55" />
    </svg>
  );
}
