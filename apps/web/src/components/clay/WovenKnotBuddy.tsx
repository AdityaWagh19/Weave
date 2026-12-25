import clsx from "clsx";

import { useSvgId } from "./useSvgId";

const TONES = {
  peach: { light: "#fff3e7", mid: "#ffc39f", deep: "#ff9271", ink: "#5b2b17", band: "#ffe2ce" },
  lavender: { light: "#faf3ff", mid: "#d9bdfb", deep: "#aa82f0", ink: "#3b2268", band: "#eedfff" },
  solar: { light: "#fffbe5", mid: "#ffe487", deep: "#ffc447", ink: "#5c3f06", band: "#fff2ba" },
  mint: { light: "#effdf6", mid: "#b1efd2", deep: "#70d4ab", ink: "#0f4a39", band: "#d7f9e9" },
  iris: { light: "#eaf5ff", mid: "#9ed4ff", deep: "#3f95f8", ink: "#082b62", band: "#cbe8ff" },
} as const;

export type KnotPalette = keyof typeof TONES;

/**
 * A squishy little knot buddy: one plump twisted blob, a thread-curl sprout,
 * a waving nub arm and a tiny open smile. No stripes or grids — just sculpted
 * clay softness so it still reads at 54px inside the headline.
 */
export function WovenKnotBuddy({
  className,
  width = 76,
  palette = "peach",
}: {
  className?: string;
  width?: number;
  palette?: KnotPalette;
}) {
  const id = useSvgId("knot");
  const body = `body-${id}`;
  const limb = `limb-${id}`;
  const sprout = `sprout-${id}`;
  const band = `band-${id}`;
  const shadow = `shadow-${id}`;
  const clip = `clip-${id}`;

  const tone = TONES[palette] ?? TONES.peach;
  const bodyPath =
    "M58 27 C80 27 95 44 94 67 C93 88 78 103 55 103 C33 103 17 88 18 66 C19 45 36 27 58 27 Z";

  return (
    <svg
      className={clsx("clay-asset", className)}
      width={width}
      viewBox="0 0 112 118"
      role="presentation"
      aria-hidden="true"
    >
      <defs>
        <linearGradient id={body} gradientUnits="userSpaceOnUse" x1="24" y1="22" x2="92" y2="108">
          <stop offset="0" stopColor={tone.light} />
          <stop offset="0.46" stopColor={tone.mid} />
          <stop offset="1" stopColor={tone.deep} />
        </linearGradient>
        <linearGradient id={limb} gradientUnits="userSpaceOnUse" x1="10" y1="30" x2="106" y2="104">
          <stop offset="0" stopColor={tone.mid} />
          <stop offset="1" stopColor={tone.deep} />
        </linearGradient>
        <linearGradient id={sprout} gradientUnits="userSpaceOnUse" x1="46" y1="6" x2="82" y2="34">
          <stop offset="0" stopColor={tone.light} />
          <stop offset="0.55" stopColor={tone.mid} />
          <stop offset="1" stopColor={tone.deep} />
        </linearGradient>
        <linearGradient id={band} gradientUnits="userSpaceOnUse" x1="14" y1="66" x2="60" y2="106">
          <stop offset="0" stopColor={tone.band} />
          <stop offset="1" stopColor={tone.mid} />
        </linearGradient>
        <radialGradient id={shadow} cx="0.5" cy="0.5" r="0.5">
          <stop offset="0" stopColor="#0b3f8a" stopOpacity="0.24" />
          <stop offset="0.65" stopColor="#0b3f8a" stopOpacity="0.1" />
          <stop offset="1" stopColor="#0b3f8a" stopOpacity="0" />
        </radialGradient>
        <clipPath id={clip}>
          <path d={bodyPath} />
        </clipPath>
      </defs>

      <ellipse cx="56" cy="109" rx="34" ry="6.5" fill={`url(#${shadow})`} />

      {/* loose thread tail */}
      <g fill="none" strokeLinecap="round">
        <path
          d="M86 82 C99 86 104 99 97 107 C92 112 85 108 88 101"
          stroke={tone.deep}
          strokeOpacity="0.22"
          strokeWidth="6.5"
          transform="translate(1 1.5)"
        />
        <path
          d="M86 82 C99 86 104 99 97 107 C92 112 85 108 88 101"
          stroke={`url(#${limb})`}
          strokeWidth="5.4"
        />
      </g>

      {/* little feet */}
      <ellipse cx="43" cy="104" rx="9.5" ry="6" fill={tone.deep} />
      <ellipse cx="70" cy="104" rx="9.5" ry="6" fill={tone.deep} />
      <ellipse cx="40" cy="102" rx="4.5" ry="2" fill="#ffffff" opacity="0.25" />
      <ellipse cx="67" cy="102" rx="4.5" ry="2" fill="#ffffff" opacity="0.25" />

      {/* waving + resting nub arms */}
      <g fill="none" strokeLinecap="round">
        <path
          d="M25 63 C17 59 12 51 13 42"
          stroke={tone.deep}
          strokeOpacity="0.2"
          strokeWidth="10"
          transform="translate(1 1.5)"
        />
        <path d="M25 63 C17 59 12 51 13 42" stroke={`url(#${limb})`} strokeWidth="8.4" />
        <path d="M89 77 C97 79 102 85 102 92" stroke={`url(#${limb})`} strokeWidth="8" />
      </g>
      <circle cx="13" cy="39" r="6.6" fill={tone.mid} />
      <circle cx="18.5" cy="42" r="3.4" fill={tone.mid} />
      <ellipse cx="11" cy="37" rx="2.6" ry="1.6" fill="#ffffff" opacity="0.5" transform="rotate(-30 11 37)" />
      <circle cx="103" cy="94" r="6.2" fill={tone.deep} />
      <ellipse cx="101" cy="92" rx="2.3" ry="1.4" fill="#ffffff" opacity="0.38" transform="rotate(-30 101 92)" />

      {/* body */}
      <path d={bodyPath} fill={`url(#${body})`} />
      <g clipPath={`url(#${clip})`}>
        <ellipse cx="58" cy="112" rx="48" ry="24" fill={tone.ink} opacity="0.13" />
        <g fill="none" strokeLinecap="round">
          <path
            d="M10 72 C18 90 34 102 56 104"
            stroke={tone.deep}
            strokeOpacity="0.26"
            strokeWidth="13"
            transform="translate(1 2)"
          />
          <path d="M10 72 C18 90 34 102 56 104" stroke={`url(#${band})`} strokeWidth="10" />
          <path d="M16 78 C24 90 36 96 48 99" stroke="#ffffff" strokeOpacity="0.38" strokeWidth="2" />
          <path
            d="M92 54 C94 62 94 72 90 82"
            stroke={tone.deep}
            strokeOpacity="0.22"
            strokeWidth="9"
            transform="translate(-1 1.5)"
          />
          <path d="M92 54 C94 62 94 72 90 82" stroke={`url(#${band})`} strokeWidth="6.6" />
        </g>
      </g>

      {/* thread-curl sprout */}
      <g fill="none" strokeLinecap="round">
        <path
          d="M52 31 C47 19 55 8 68 8 C79 8 85 18 79 26 C75 31 67 29 67 22"
          stroke={tone.deep}
          strokeOpacity="0.26"
          strokeWidth="8.5"
          transform="translate(1 2)"
        />
        <path
          d="M52 31 C47 19 55 8 68 8 C79 8 85 18 79 26 C75 31 67 29 67 22"
          stroke={`url(#${sprout})`}
          strokeWidth="6.8"
        />
        <path
          d="M55 18 C59 12 66 11 72 13"
          stroke="#ffffff"
          strokeOpacity="0.55"
          strokeWidth="1.8"
        />
      </g>

      {/* gloss */}
      <ellipse cx="36" cy="42" rx="13" ry="6.5" fill="#ffffff" opacity="0.5" transform="rotate(-28 36 42)" />
      <ellipse cx="74" cy="34" rx="5.5" ry="3" fill="#ffffff" opacity="0.34" transform="rotate(-18 74 34)" />
      <path
        d="M22 50 C26 44 32 40 39 38"
        fill="none"
        stroke="#ffffff"
        strokeOpacity="0.3"
        strokeWidth="2.4"
        strokeLinecap="round"
      />

      {/* face */}
      <g>
        <path
          d="M38 54 C42 51 47 51 51 53"
          fill="none"
          stroke={tone.ink}
          strokeWidth="2.3"
          strokeLinecap="round"
          opacity="0.55"
        />
        <path
          d="M61 53 C66 50 71 51 75 54"
          fill="none"
          stroke={tone.ink}
          strokeWidth="2.3"
          strokeLinecap="round"
          opacity="0.55"
        />
        <ellipse cx="44" cy="65" rx="4.5" ry="5.5" fill={tone.ink} />
        <ellipse cx="69" cy="64" rx="4.5" ry="5.5" fill={tone.ink} />
        <circle cx="45.7" cy="62.7" r="1.8" fill="#ffffff" opacity="0.95" />
        <circle cx="70.7" cy="61.7" r="1.8" fill="#ffffff" opacity="0.95" />
        <circle cx="42.5" cy="67.8" r="0.8" fill="#ffffff" opacity="0.65" />
        <circle cx="67.5" cy="66.8" r="0.8" fill="#ffffff" opacity="0.65" />
        <ellipse cx="30.5" cy="75.5" rx="8" ry="4.6" fill="#ff8fa6" opacity="0.46" />
        <ellipse cx="81.5" cy="74.5" rx="8" ry="4.6" fill="#ff8fa6" opacity="0.46" />
        <path d="M49 75 C52 85 62 85 65 75 C61 79 53 79 49 75 Z" fill={tone.ink} />
        <path d="M53 80 C55 77.5 59.5 77.5 61.5 81 C58.5 83.5 55.5 83.5 53 80 Z" fill="#ff8a9f" />
      </g>
    </svg>
  );
}
