import clsx from "clsx";

import { useSvgId } from "./useSvgId";

const TONES = {
  white: {
    light: "#ffffff",
    mid: "#edf7ff",
    deep: "#c9e4fa",
    deepest: "#96c4ec",
    ink: "#2c4a6e",
    groove: "#aed1ee",
  },
  blue: {
    light: "#dbf2ff",
    mid: "#8fcdff",
    deep: "#409af7",
    deepest: "#1568de",
    ink: "#062a60",
    groove: "#2075e3",
  },
} as const;

/**
 * A drifting roving puff — a soft wool-tuft pal with a content little face,
 * two tucked nub feet and a loose thread curl. The silhouette is deliberately
 * lumpy and hand-pinched rather than a flat-bottomed cloud.
 */
export function WovenPuff({
  className,
  width = 160,
  tone = "white",
}: {
  className?: string;
  width?: number;
  tone?: "white" | "blue";
}) {
  const id = useSvgId("puff");
  const body = `body-${id}`;
  const curl = `curl-${id}`;
  const shadow = `shadow-${id}`;
  const clip = `clip-${id}`;

  const c = TONES[tone] ?? TONES.white;
  const bodyPath =
    "M28 102 C12 96 8 78 20 66 C16 48 32 34 50 38 C58 20 86 12 104 26 C122 14 150 22 156 42 C174 42 188 56 184 74 C194 88 184 102 166 104 C154 114 128 116 112 110 C94 118 64 118 48 110 C40 108 32 106 28 102 Z";

  return (
    <svg
      className={clsx("clay-asset", className)}
      width={width}
      viewBox="0 0 200 140"
      role="presentation"
      aria-hidden="true"
    >
      <defs>
        <linearGradient id={body} gradientUnits="userSpaceOnUse" x1="34" y1="20" x2="158" y2="120">
          <stop offset="0" stopColor={c.light} />
          <stop offset="0.36" stopColor={c.mid} />
          <stop offset="0.76" stopColor={c.deep} />
          <stop offset="1" stopColor={c.deepest} />
        </linearGradient>
        <linearGradient id={curl} gradientUnits="userSpaceOnUse" x1="166" y1="92" x2="198" y2="122">
          <stop offset="0" stopColor={c.mid} />
          <stop offset="1" stopColor={c.deepest} />
        </linearGradient>
        <radialGradient id={shadow} cx="0.5" cy="0.5" r="0.5">
          <stop offset="0" stopColor="#0b3f8a" stopOpacity={tone === "blue" ? 0.24 : 0.16} />
          <stop offset="0.65" stopColor="#0b3f8a" stopOpacity="0.07" />
          <stop offset="1" stopColor="#0b3f8a" stopOpacity="0" />
        </radialGradient>
        <clipPath id={clip}>
          <path d={bodyPath} />
        </clipPath>
      </defs>

      <ellipse cx="102" cy="128" rx="72" ry="8.5" fill={`url(#${shadow})`} />

      {/* loose thread curl */}
      <g fill="none" strokeLinecap="round">
        <path
          d="M164 91 C184 90 198 101 194 115 C191 126 177 126 175 116 C174 110 180 107 185 111"
          stroke={c.deepest}
          strokeOpacity="0.24"
          strokeWidth="7"
          transform="translate(1 1.8)"
        />
        <path
          d="M164 91 C184 90 198 101 194 115 C191 126 177 126 175 116 C174 110 180 107 185 111"
          stroke={`url(#${curl})`}
          strokeWidth="5.8"
        />
        <path
          d="M170 92 C183 93 192 100 192 109"
          stroke="#ffffff"
          strokeOpacity="0.45"
          strokeWidth="1.6"
        />
      </g>

      {/* tucked feet */}
      <ellipse cx="80" cy="113" rx="11" ry="7.5" fill={c.deep} />
      <ellipse cx="123" cy="113" rx="11" ry="7.5" fill={c.deep} />
      <ellipse cx="77" cy="111" rx="5" ry="2.4" fill="#ffffff" opacity="0.3" />
      <ellipse cx="120" cy="111" rx="5" ry="2.4" fill="#ffffff" opacity="0.3" />

      {/* fluffy body */}
      <path d={bodyPath} fill={`url(#${body})`} />
      <g clipPath={`url(#${clip})`}>
        <ellipse cx="104" cy="128" rx="100" ry="36" fill={c.deepest} opacity={tone === "blue" ? 0.3 : 0.24} />
        <g fill="none" strokeLinecap="round">
          <path
            d="M47 51 C36 57 32 69 37 81 C41 89 51 91 57 85"
            stroke={c.groove}
            strokeWidth="4.2"
            opacity={tone === "blue" ? 0.45 : 0.55}
          />
          <path
            d="M40 58 C34 64 33 72 36 79"
            stroke="#ffffff"
            strokeOpacity={tone === "blue" ? 0.35 : 0.8}
            strokeWidth="2"
          />
          <path
            d="M156 58 C168 60 175 70 171 81"
            stroke={c.groove}
            strokeWidth="3.6"
            opacity={tone === "blue" ? 0.4 : 0.5}
          />
          <path
            d="M84 33 C92 29 101 29 109 33"
            stroke="#ffffff"
            strokeOpacity={tone === "blue" ? 0.35 : 0.85}
            strokeWidth="3.4"
          />
        </g>
      </g>

      {/* sheen */}
      <ellipse cx="72" cy="48" rx="22" ry="10" fill="#ffffff" opacity={tone === "blue" ? 0.42 : 0.8} transform="rotate(-20 72 48)" />
      <ellipse cx="132" cy="37" rx="10" ry="4.6" fill="#ffffff" opacity={tone === "blue" ? 0.3 : 0.6} transform="rotate(-10 132 37)" />
      <ellipse cx="41" cy="73" rx="5.5" ry="3.2" fill="#ffffff" opacity={tone === "blue" ? 0.24 : 0.5} transform="rotate(-42 41 73)" />

      {/* face */}
      <g>
        <path
          d="M78 67 C82 64 87 64 91 66"
          fill="none"
          stroke={c.ink}
          strokeWidth="2.4"
          strokeLinecap="round"
          opacity="0.5"
        />
        <path
          d="M112 66 C117 63 122 64 126 67"
          fill="none"
          stroke={c.ink}
          strokeWidth="2.4"
          strokeLinecap="round"
          opacity="0.5"
        />
        <ellipse cx="87" cy="77" rx="4.6" ry="5.5" fill={c.ink} />
        <ellipse cx="117" cy="76" rx="4.6" ry="5.5" fill={c.ink} />
        <circle cx="88.8" cy="74.8" r="1.9" fill="#ffffff" opacity="0.95" />
        <circle cx="118.8" cy="73.8" r="1.9" fill="#ffffff" opacity="0.95" />
        <ellipse cx="72" cy="89" rx="9.5" ry="5" fill="#ff9db4" opacity={tone === "blue" ? 0.5 : 0.42} />
        <ellipse cx="132" cy="88" rx="9.5" ry="5" fill="#ff9db4" opacity={tone === "blue" ? 0.5 : 0.42} />
        <path d="M95 87 C98 98 109 98 112 87 C107 92 100 92 95 87 Z" fill={c.ink} />
        <path d="M99 93 C101.5 90 105.5 90 107.5 94 C104.5 96.5 101.5 96.5 99 93 Z" fill="#ff8ba1" />
      </g>
    </svg>
  );
}
