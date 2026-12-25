import clsx from "clsx";

import { useSvgId } from "./useSvgId";

const PALETTES = {
  mint: { light: "#ecfff7", mid: "#a3ecd1", deep: "#54c99d", ink: "#0f4a39" },
  lavender: { light: "#fbf5ff", mid: "#dcc4fc", deep: "#a982f0", ink: "#3b2268" },
  peach: { light: "#fff6ed", mid: "#ffd1b4", deep: "#f79c79", ink: "#5b2b18" },
  solar: { light: "#fffbe8", mid: "#ffe58c", deep: "#f6c241", ink: "#5b3e06" },
} as const;

/**
 * Bobbin the yarn spool — a plump wooden spool wound with soft clay yarn,
 * a friendly face on the thread belly and a loose thread curling up like a
 * little scarf. Wraps are two sculpted raised arcs, not flat ring stripes.
 */
export function YarnSpool({
  className,
  width = 120,
  palette = "mint",
}: {
  className?: string;
  width?: number;
  palette?: "mint" | "lavender" | "peach" | "solar";
}) {
  const id = useSvgId("spool");
  const yarnFill = `yarn-${id}`;
  const band = `band-${id}`;
  const woodTop = `woodtop-${id}`;
  const woodSide = `woodside-${id}`;
  const shadow = `shadow-${id}`;
  const clip = `clip-${id}`;

  const c = PALETTES[palette] ?? PALETTES.mint;
  const barrelPath =
    "M40 42 C33 66 32 106 40 130 C52 139 84 139 97 130 C105 106 104 66 97 42 C82 34 55 34 40 42 Z";

  return (
    <svg
      className={clsx("clay-asset", className)}
      width={width}
      viewBox="0 0 136 172"
      role="presentation"
      aria-hidden="true"
    >
      <defs>
        <linearGradient id={yarnFill} gradientUnits="userSpaceOnUse" x1="42" y1="38" x2="96" y2="138">
          <stop offset="0" stopColor={c.light} />
          <stop offset="0.42" stopColor={c.mid} />
          <stop offset="1" stopColor={c.deep} />
        </linearGradient>
        <linearGradient id={band} gradientUnits="userSpaceOnUse" x1="34" y1="52" x2="102" y2="122">
          <stop offset="0" stopColor="#ffffff" />
          <stop offset="0.5" stopColor={c.light} />
          <stop offset="1" stopColor={c.mid} />
        </linearGradient>
        <linearGradient id={woodTop} gradientUnits="userSpaceOnUse" x1="30" y1="12" x2="108" y2="144">
          <stop offset="0" stopColor="#fcf2e0" />
          <stop offset="0.55" stopColor="#edd5b0" />
          <stop offset="1" stopColor="#d3af7f" />
        </linearGradient>
        <linearGradient id={woodSide} gradientUnits="userSpaceOnUse" x1="24" y1="0" x2="114" y2="0">
          <stop offset="0" stopColor="#e2c094" />
          <stop offset="0.35" stopColor="#f6e5ca" />
          <stop offset="0.72" stopColor="#d9b586" />
          <stop offset="1" stopColor="#bd9463" />
        </linearGradient>
        <radialGradient id={shadow} cx="0.5" cy="0.5" r="0.5">
          <stop offset="0" stopColor="#0b3f8a" stopOpacity="0.26" />
          <stop offset="0.65" stopColor="#0b3f8a" stopOpacity="0.1" />
          <stop offset="1" stopColor="#0b3f8a" stopOpacity="0" />
        </radialGradient>
        <clipPath id={clip}>
          <path d={barrelPath} />
        </clipPath>
      </defs>

      <ellipse cx="68" cy="156" rx="50" ry="9" fill={`url(#${shadow})`} />

      {/* loose thread curling up from the yarn */}
      <g fill="none" strokeLinecap="round">
        <path
          d="M92 94 C112 88 126 72 120 54 C115 39 96 39 94 53 C93 63 104 67 108 59"
          stroke={c.deep}
          strokeOpacity="0.24"
          strokeWidth="10"
          transform="translate(1.5 2.5)"
        />
        <path
          d="M92 94 C112 88 126 72 120 54 C115 39 96 39 94 53 C93 63 104 67 108 59"
          stroke={`url(#${yarnFill})`}
          strokeWidth="8.6"
        />
        <path
          d="M99 85 C112 78 121 65 117 52 C115 46 111 43 106 42"
          stroke="#ffffff"
          strokeOpacity="0.45"
          strokeWidth="2"
        />
      </g>

      {/* bottom wooden flange */}
      <path
        d="M22 132 L22 139 C22 148 42 155 68 155 C94 155 114 148 114 139 L114 132 Z"
        fill={`url(#${woodSide})`}
      />
      <ellipse cx="68" cy="132" rx="46" ry="13.5" fill={`url(#${woodTop})`} />
      <ellipse cx="68" cy="132.5" rx="35" ry="9.5" fill="#c9a171" opacity="0.32" />
      <path
        d="M27 133 C32 126 48 121 64 121"
        fill="none"
        stroke="#ffffff"
        strokeOpacity="0.62"
        strokeWidth="2.6"
        strokeLinecap="round"
      />

      {/* yarn barrel */}
      <path d={barrelPath} fill={`url(#${yarnFill})`} />
      <g clipPath={`url(#${clip})`}>
        <ellipse cx="68" cy="144" rx="48" ry="24" fill={c.ink} opacity="0.15" />
        <g fill="none" strokeLinecap="round">
          {/* upper sculpted wrap */}
          <path
            d="M24 60 C52 77 86 77 112 59"
            stroke={c.ink}
            strokeOpacity="0.26"
            strokeWidth="13"
            transform="translate(1 2.5)"
          />
          <path d="M24 60 C52 77 86 77 112 59" stroke={`url(#${band})`} strokeWidth="10.5" />
          <path
            d="M34 62 C56 73 80 73 102 62"
            stroke="#ffffff"
            strokeOpacity="0.58"
            strokeWidth="2.2"
          />
          {/* lower sculpted wrap */}
          <path
            d="M26 116 C54 128 86 128 110 113"
            stroke={c.ink}
            strokeOpacity="0.24"
            strokeWidth="13"
            transform="translate(1 2)"
          />
          <path d="M26 116 C54 128 86 128 110 113" stroke={`url(#${band})`} strokeWidth="10.5" />
          <path
            d="M36 116 C58 124 82 123 100 114"
            stroke="#ffffff"
            strokeOpacity="0.5"
            strokeWidth="2.2"
          />
        </g>
        <ellipse cx="46" cy="88" rx="6.5" ry="20" fill="#ffffff" opacity="0.28" transform="rotate(-3 46 88)" />
        <ellipse cx="48" cy="66" rx="3.6" ry="6" fill="#ffffff" opacity="0.25" transform="rotate(-8 48 66)" />
      </g>

      {/* face on the thread belly */}
      <g>
        <path
          d="M51 73 C54 70 58 70 61 72"
          fill="none"
          stroke={c.ink}
          strokeWidth="2.2"
          strokeLinecap="round"
          opacity="0.5"
        />
        <path
          d="M75 72 C79 69 83 70 86 73"
          fill="none"
          stroke={c.ink}
          strokeWidth="2.2"
          strokeLinecap="round"
          opacity="0.5"
        />
        <ellipse cx="56" cy="85" rx="4.2" ry="5.2" fill={c.ink} />
        <ellipse cx="80" cy="85" rx="4.2" ry="5.2" fill={c.ink} />
        <circle cx="57.6" cy="82.8" r="1.7" fill="#ffffff" opacity="0.95" />
        <circle cx="81.6" cy="82.8" r="1.7" fill="#ffffff" opacity="0.95" />
        <ellipse cx="45" cy="94" rx="6" ry="3.6" fill="#ff8fa6" opacity="0.42" />
        <ellipse cx="91" cy="94" rx="6" ry="3.6" fill="#ff8fa6" opacity="0.42" />
        <path d="M61 94 C64 105 72 105 75 94 C71 98 65 98 61 94 Z" fill={c.ink} />
        <path d="M65 99 C67 96.5 70.5 96.5 72.5 100 C69.5 102.2 66.8 102.2 65 99 Z" fill="#ff8a9f" />
      </g>

      {/* top wooden flange */}
      <path
        d="M28 22 L28 29 C28 37 46 42 68 42 C90 42 108 37 108 29 L108 22 Z"
        fill={`url(#${woodSide})`}
      />
      <ellipse cx="68" cy="22" rx="40" ry="11" fill={`url(#${woodTop})`} />
      <path
        d="M34 29 C42 35 56 39 72 39"
        fill="none"
        stroke="#ffffff"
        strokeOpacity="0.36"
        strokeWidth="2.2"
        strokeLinecap="round"
      />
      <ellipse cx="68" cy="21.5" rx="9.5" ry="3.6" fill="#7c5a37" opacity="0.8" />
      <ellipse cx="68" cy="21" rx="6.4" ry="2.2" fill="#5c4128" opacity="0.72" />
      <ellipse cx="48" cy="18" rx="15" ry="4" fill="#ffffff" opacity="0.55" transform="rotate(-4 48 18)" />
    </svg>
  );
}
