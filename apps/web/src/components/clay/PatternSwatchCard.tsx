import clsx from "clsx";

import { useSvgId } from "./useSvgId";

/**
 * Swatch — a plush little folded cloth friend. Soft wavy coral cloth, two
 * sculpted woven bands (no checker grid), cream fringe tassels, one folded
 * corner and a loose blue thread waving on the right.
 */
export function PatternSwatchCard({ className, width = 116 }: { className?: string; width?: number }) {
  const id = useSvgId("swatch");
  const cloth = `cloth-${id}`;
  const cream = `cream-${id}`;
  const blue = `blue-${id}`;
  const fringe = `fringe-${id}`;
  const fold = `fold-${id}`;
  const shadow = `shadow-${id}`;
  const clip = `clip-${id}`;

  const bodyPath =
    "M24 28 C42 18 86 16 112 22 C126 25 132 36 130 52 C128 66 132 80 124 90 C108 99 56 101 30 93 C17 89 12 79 14 65 C16 53 10 43 15 35 C17 31 20 29 24 28 Z";

  return (
    <svg
      className={clsx("clay-asset", className)}
      width={width}
      viewBox="0 0 144 114"
      role="presentation"
      aria-hidden="true"
    >
      <defs>
        <linearGradient id={cloth} gradientUnits="userSpaceOnUse" x1="26" y1="18" x2="108" y2="100">
          <stop offset="0" stopColor="#fff3e6" />
          <stop offset="0.42" stopColor="#ffceb1" />
          <stop offset="0.82" stopColor="#f8a07e" />
          <stop offset="1" stopColor="#e88866" />
        </linearGradient>
        <linearGradient id={cream} gradientUnits="userSpaceOnUse" x1="20" y1="30" x2="120" y2="90">
          <stop offset="0" stopColor="#fffaf2" />
          <stop offset="0.55" stopColor="#fdeedb" />
          <stop offset="1" stopColor="#efd9bd" />
        </linearGradient>
        <linearGradient id={blue} gradientUnits="userSpaceOnUse" x1="16" y1="86" x2="128" y2="78">
          <stop offset="0" stopColor="#c3e4ff" />
          <stop offset="0.55" stopColor="#82c3ff" />
          <stop offset="1" stopColor="#57a8fb" />
        </linearGradient>
        <linearGradient id={fringe} gradientUnits="userSpaceOnUse" x1="40" y1="80" x2="60" y2="105">
          <stop offset="0" stopColor="#fff7e8" />
          <stop offset="1" stopColor="#e3c59c" />
        </linearGradient>
        <linearGradient id={fold} gradientUnits="userSpaceOnUse" x1="102" y1="18" x2="130" y2="48">
          <stop offset="0" stopColor="#fffaf2" />
          <stop offset="0.55" stopColor="#ffe7cf" />
          <stop offset="1" stopColor="#f1c3a2" />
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

      <ellipse cx="72" cy="103" rx="50" ry="8" fill={`url(#${shadow})`} />

      {/* waving blue thread on the right */}
      <g fill="none" strokeLinecap="round">
        <path
          d="M122 64 C135 66 140 76 134 84 C130 89 123 85 126 78"
          stroke="#0b5fc4"
          strokeOpacity="0.22"
          strokeWidth="5.6"
          transform="translate(1 1.5)"
        />
        <path
          d="M122 64 C135 66 140 76 134 84 C130 89 123 85 126 78"
          stroke={`url(#${blue})`}
          strokeWidth="4.6"
        />
        <path d="M127 67 C134 70 136 75 134 79" stroke="#ffffff" strokeOpacity="0.45" strokeWidth="1.4" />
      </g>

      {/* cream fringe tassels behind the hem */}
      {[
        { x: 25, r: -7 },
        { x: 40.5, r: 4 },
        { x: 56, r: -3 },
        { x: 71.5, r: 5 },
        { x: 87, r: -4 },
        { x: 102.5, r: 5 },
      ].map(({ x, r }) => (
        <g key={x} transform={`rotate(${r} ${x + 5.2} 86)`}>
          <rect x={x} y="80" width="10.4" height="25" rx="5.2" fill={`url(#${fringe})`} />
          <path
            d={`M${x + 2.6} 86 L${x + 2.6} 97`}
            stroke="#ffffff"
            strokeOpacity="0.62"
            strokeWidth="1.7"
            strokeLinecap="round"
          />
        </g>
      ))}

      {/* cloth body */}
      <path d={bodyPath} fill={`url(#${cloth})`} />
      <g clipPath={`url(#${clip})`}>
        <ellipse cx="74" cy="112" rx="70" ry="30" fill="#a94e3c" opacity="0.17" />

        {/* sculpted soft folds */}
        <path
          d="M38 20 C34 44 34 72 40 98"
          fill="none"
          stroke="#d67b60"
          strokeOpacity="0.22"
          strokeWidth="5"
          strokeLinecap="round"
        />
        <path
          d="M110 22 C114 46 114 70 108 94"
          fill="none"
          stroke="#d67b60"
          strokeOpacity="0.18"
          strokeWidth="5"
          strokeLinecap="round"
        />

        {/* upper cream woven band */}
        <g fill="none" strokeLinecap="round">
          <path
            d="M4 38 C40 34 90 32 140 36"
            stroke="#c26f54"
            strokeOpacity="0.3"
            strokeWidth="15"
            transform="translate(1 2.5)"
          />
          <path d="M4 38 C40 34 90 32 140 36" stroke={`url(#${cream})`} strokeWidth="12" />
          <path
            d="M18 34 C48 31 84 30 116 32"
            stroke="#ffffff"
            strokeOpacity="0.75"
            strokeWidth="2.6"
          />
        </g>

        {/* lower blue woven band */}
        <g fill="none" strokeLinecap="round">
          <path
            d="M4 85 C42 88 96 88 140 82"
            stroke="#b65f46"
            strokeOpacity="0.28"
            strokeWidth="13"
            transform="translate(1 2.2)"
          />
          <path d="M4 85 C42 88 96 88 140 82" stroke={`url(#${blue})`} strokeWidth="10" />
          <path
            d="M22 85 C50 87 84 86 112 83"
            stroke="#ffffff"
            strokeOpacity="0.45"
            strokeWidth="2"
          />
        </g>

        {/* folded corner */}
        <path
          d="M102 18 C116 19 127 23 131 30 C130 40 123 47 112 48 C106 40 103 29 102 18 Z"
          fill={`url(#${fold})`}
        />
        <path
          d="M103 20 C105 30 109 39 115 46"
          fill="none"
          stroke="#b96548"
          strokeOpacity="0.3"
          strokeWidth="2.6"
          strokeLinecap="round"
        />
        <path
          d="M106 22.5 C115 23 123 25 127 29"
          fill="none"
          stroke="#ffffff"
          strokeOpacity="0.65"
          strokeWidth="2"
          strokeLinecap="round"
        />
      </g>

      {/* gloss */}
      <ellipse cx="38" cy="54" rx="14" ry="6" fill="#ffffff" opacity="0.34" transform="rotate(-22 38 54)" />
      <ellipse cx="112" cy="76" rx="7" ry="3.4" fill="#ffffff" opacity="0.26" transform="rotate(18 112 76)" />

      {/* face */}
      <g>
        <path
          d="M49 49 C53 46 58 46 62 48.5"
          fill="none"
          stroke="#4d2a1d"
          strokeWidth="2.3"
          strokeLinecap="round"
          opacity="0.55"
        />
        <path
          d="M74 48 C79 45.5 84 46 88 49"
          fill="none"
          stroke="#4d2a1d"
          strokeWidth="2.3"
          strokeLinecap="round"
          opacity="0.55"
        />
        <ellipse cx="55" cy="61" rx="4.8" ry="5.8" fill="#4d2a1d" />
        <ellipse cx="82" cy="61" rx="4.8" ry="5.8" fill="#4d2a1d" />
        <circle cx="56.8" cy="58.8" r="2" fill="#ffffff" opacity="0.95" />
        <circle cx="83.8" cy="58.8" r="2" fill="#ffffff" opacity="0.95" />
        <circle cx="53.2" cy="63.8" r="0.9" fill="#ffffff" opacity="0.65" />
        <circle cx="80.2" cy="63.8" r="0.9" fill="#ffffff" opacity="0.65" />
        <ellipse cx="41" cy="70" rx="8" ry="4.6" fill="#ff8b99" opacity="0.46" />
        <ellipse cx="96" cy="69.5" rx="8" ry="4.6" fill="#ff8b99" opacity="0.46" />
        <path d="M61 70 C64 81 74 81 77 70 C72 75 66 75 61 70 Z" fill="#4d2a1d" />
        <path d="M66 75.5 C68 73 71.2 73 73.2 76.6 C70.5 79 67.5 79 66 75.5 Z" fill="#ff8a9f" />
      </g>
    </svg>
  );
}
