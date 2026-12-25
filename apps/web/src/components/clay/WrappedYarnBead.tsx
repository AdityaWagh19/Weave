import clsx from "clsx";

import { useSvgId } from "./useSvgId";

const PALETTES = {
  peach: ["#fff3e9", "#ffd0b4", "#f89a75"],
  sky: ["#f0f9ff", "#c6e6ff", "#7dbefc"],
  solar: ["#fffbe8", "#ffe486", "#f7c342"],
  iris: ["#a6d8ff", "#479dff", "#0b64d8"],
  lavender: ["#fbf5ff", "#e0c7ff", "#ae88f0"],
  mint: ["#f0fff8", "#b7f0d6", "#6fd4ab"],
} as const;

/**
 * A plump hand-rolled yarn bead with two sweeping sculpted wraps and a little
 * loose strand sprouting on top. Used as a tiny accent around the site.
 */
export function WrappedYarnBead({
  className,
  width = 90,
  palette = "peach",
}: {
  className?: string;
  width?: number;
  palette?: "peach" | "sky" | "solar" | "iris" | "lavender" | "mint";
}) {
  const id = useSvgId("bead");
  const fill = `fill-${id}`;
  const band = `band-${id}`;
  const shadow = `shadow-${id}`;
  const clip = `clip-${id}`;

  const [light, mid, deep] = PALETTES[palette] ?? PALETTES.peach;
  const bodyPath =
    "M50 15 C73 13 88 29 87 51 C86 73 71 88 49 87 C26 86 12 70 13 48 C14 28 29 16 50 15 Z";

  return (
    <svg
      className={clsx("clay-asset", className)}
      width={width}
      viewBox="0 0 100 100"
      role="presentation"
      aria-hidden="true"
    >
      <defs>
        <radialGradient id={fill} cx="0.32" cy="0.27" r="0.86">
          <stop offset="0" stopColor={light} />
          <stop offset="0.56" stopColor={mid} />
          <stop offset="1" stopColor={deep} />
        </radialGradient>
        <linearGradient id={band} gradientUnits="userSpaceOnUse" x1="14" y1="42" x2="88" y2="82">
          <stop offset="0" stopColor="#ffffff" />
          <stop offset="0.55" stopColor={light} />
          <stop offset="1" stopColor={mid} />
        </linearGradient>
        <radialGradient id={shadow} cx="0.5" cy="0.5" r="0.5">
          <stop offset="0" stopColor="#0b3f8a" stopOpacity="0.24" />
          <stop offset="0.65" stopColor="#0b3f8a" stopOpacity="0.09" />
          <stop offset="1" stopColor="#0b3f8a" stopOpacity="0" />
        </radialGradient>
        <clipPath id={clip}>
          <path d={bodyPath} />
        </clipPath>
      </defs>

      <ellipse cx="50" cy="92" rx="32" ry="6" fill={`url(#${shadow})`} />

      {/* loose strand */}
      <g fill="none" strokeLinecap="round">
        <path
          d="M76 66 C92 70 98 84 88 92 C82 96 75 91 79 85"
          stroke={deep}
          strokeOpacity="0.25"
          strokeWidth="6"
          transform="translate(1 1.5)"
        />
        <path d="M76 66 C92 70 98 84 88 92 C82 96 75 91 79 85" stroke={mid} strokeWidth="4.8" />
      </g>

      {/* top sprout */}
      <g fill="none" strokeLinecap="round">
        <path
          d="M46 17 C42 8 50 2 58 5 C63 7 64 12 60 15"
          stroke={deep}
          strokeOpacity="0.25"
          strokeWidth="6.5"
          transform="translate(1 1.5)"
        />
        <path d="M46 17 C42 8 50 2 58 5 C63 7 64 12 60 15" stroke={mid} strokeWidth="5.2" />
        <path d="M48 11 C51 7 55 6 58 8" stroke="#ffffff" strokeOpacity="0.5" strokeWidth="1.4" />
      </g>

      {/* body */}
      <path d={bodyPath} fill={`url(#${fill})`} />
      <g clipPath={`url(#${clip})`}>
        <ellipse cx="50" cy="96" rx="52" ry="26" fill={deep} opacity="0.2" />
        <g fill="none" strokeLinecap="round">
          <path
            d="M-4 44 C26 60 62 58 96 36"
            stroke={deep}
            strokeOpacity="0.3"
            strokeWidth="13"
            transform="translate(1 2.5)"
          />
          <path d="M-4 44 C26 60 62 58 96 36" stroke={`url(#${band})`} strokeWidth="10.5" />
          <path d="M6 47 C30 58 56 56 82 42" stroke="#ffffff" strokeOpacity="0.55" strokeWidth="2.2" />
          <path
            d="M2 70 C32 82 66 78 98 58"
            stroke={deep}
            strokeOpacity="0.28"
            strokeWidth="12"
            transform="translate(1 2.5)"
          />
          <path d="M2 70 C32 82 66 78 98 58" stroke={`url(#${band})`} strokeWidth="9.5" opacity="0.92" />
          <path d="M12 72 C34 80 56 77 78 65" stroke="#ffffff" strokeOpacity="0.45" strokeWidth="2" />
        </g>
      </g>

      {/* sheen */}
      <ellipse cx="36" cy="31" rx="14" ry="7" fill="#ffffff" opacity="0.58" transform="rotate(-27 36 31)" />
      <ellipse cx="65" cy="21" rx="5.5" ry="2.8" fill="#ffffff" opacity="0.36" transform="rotate(-15 65 21)" />
      <ellipse cx="23" cy="55" rx="4.5" ry="2.6" fill="#ffffff" opacity="0.3" transform="rotate(-55 23 55)" />
    </svg>
  );
}
