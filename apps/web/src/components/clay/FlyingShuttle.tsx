import clsx from "clsx";

import { useSvgId } from "./useSvgId";

/**
 * A round little boat shuttle: warm clay hull with upswept ends, a golden
 * bobbin peeking out of the little open well, a blue weft thread trailing
 * behind and a tiny content face on the bow.
 */
export function FlyingShuttle({ className, width = 96 }: { className?: string; width?: number }) {
  const id = useSvgId("shuttle");
  const body = `body-${id}`;
  const cavity = `cavity-${id}`;
  const bobbin = `bobbin-${id}`;
  const thread = `thread-${id}`;
  const shadow = `shadow-${id}`;

  return (
    <svg
      className={clsx("clay-asset", className)}
      width={width}
      viewBox="0 0 150 116"
      role="presentation"
      aria-hidden="true"
    >
      <defs>
        <linearGradient id={body} gradientUnits="userSpaceOnUse" x1="24" y1="34" x2="126" y2="88">
          <stop offset="0" stopColor="#fff6ec" />
          <stop offset="0.36" stopColor="#ffd2b3" />
          <stop offset="0.76" stopColor="#f6a27f" />
          <stop offset="1" stopColor="#e38467" />
        </linearGradient>
        <linearGradient id={cavity} gradientUnits="userSpaceOnUse" x1="90" y1="42" x2="90" y2="62">
          <stop offset="0" stopColor="#d07c5d" />
          <stop offset="1" stopColor="#ab5a42" />
        </linearGradient>
        <linearGradient id={bobbin} gradientUnits="userSpaceOnUse" x1="72" y1="43" x2="110" y2="59">
          <stop offset="0" stopColor="#fff9df" />
          <stop offset="0.5" stopColor="#ffe487" />
          <stop offset="1" stopColor="#f2b636" />
        </linearGradient>
        <linearGradient id={thread} gradientUnits="userSpaceOnUse" x1="8" y1="28" x2="48" y2="56">
          <stop offset="0" stopColor="#8fd0ff" />
          <stop offset="0.55" stopColor="#3f97ff" />
          <stop offset="1" stopColor="#1167dd" />
        </linearGradient>
        <radialGradient id={shadow} cx="0.5" cy="0.5" r="0.5">
          <stop offset="0" stopColor="#0b3f8a" stopOpacity="0.24" />
          <stop offset="0.65" stopColor="#0b3f8a" stopOpacity="0.09" />
          <stop offset="1" stopColor="#0b3f8a" stopOpacity="0" />
        </radialGradient>
      </defs>

      <ellipse cx="76" cy="101" rx="56" ry="8.5" fill={`url(#${shadow})`} />

      <g transform="rotate(-12 76 60)">
        {/* trailing weft thread looping up behind the hull */}
        <g fill="none" strokeLinecap="round">
          <path
            d="M62 42 C56 20 32 8 16 20 C4 30 8 44 18 46 C25 47 29 40 23 37"
            stroke="#0b57c0"
            strokeOpacity="0.22"
            strokeWidth="6.8"
            transform="translate(1 1.6)"
          />
          <path
            d="M62 42 C56 20 32 8 16 20 C4 30 8 44 18 46 C25 47 29 40 23 37"
            stroke={`url(#${thread})`}
            strokeWidth="5.6"
          />
          <path
            d="M55 32 C49 20 34 13 23 16 C15 19 10 26 10 33"
            stroke="#ffffff"
            strokeOpacity="0.45"
            strokeWidth="1.6"
          />
        </g>

        {/* boat hull with upswept prow and stern */}
        <path
          d="M7 60 C5 51 16 44 30 40 C52 34 82 32 108 35 C126 37 140 43 145 50 C148 55 143 62 134 68 C112 82 78 90 50 86 C28 83 10 72 7 60 Z"
          fill={`url(#${body})`}
        />
        {/* soft under-shadow along the keel */}
        <path
          d="M20 74 C44 86 88 86 128 68 C116 82 88 88 58 86 C40 85 28 80 20 74 Z"
          fill="#b95641"
          opacity="0.25"
        />
        {/* little open well */}
        <path d="M68 48 C77 42 104 41 116 47 C112 58 80 61 68 48 Z" fill={`url(#${cavity})`} />
        <path
          d="M70 47 C80 42 102 42 114 46"
          fill="none"
          stroke="#ffe7d8"
          strokeOpacity="0.5"
          strokeWidth="2"
          strokeLinecap="round"
        />

        {/* short thread running from the bobbin over the rim into the trail */}
        <g fill="none" strokeLinecap="round">
          <path d="M74 49 C68 44 64 41 58 39" stroke={`url(#${thread})`} strokeWidth="5.4" />
          <path
            d="M71 46.5 C67 43.5 63.5 41.5 60 40"
            stroke="#ffffff"
            strokeOpacity="0.45"
            strokeWidth="1.4"
          />
        </g>

        {/* golden bobbin resting in the well */}
        <g transform="rotate(-4 91 50)">
          <ellipse cx="92" cy="61" rx="23" ry="3.8" fill="#7a3f2c" opacity="0.25" />
          <rect x="72" y="42" width="40" height="16" rx="8" fill={`url(#${bobbin})`} />
          <g fill="none" stroke="#e0a52a" strokeWidth="1.7" strokeLinecap="round" opacity="0.65">
            <path d="M88 44.5 C87 48 87 52 88 55.5" />
            <path d="M96 44 C95.2 48 95.2 52 96 55.8" />
          </g>
          <ellipse cx="88" cy="45.6" rx="9" ry="2.1" fill="#ffffff" opacity="0.55" />
          <rect x="68" y="40" width="8.5" height="20" rx="4.2" fill="#fff3d0" />
          <rect x="107.5" y="40" width="8.5" height="20" rx="4.2" fill="#fff3d0" />
          <path
            d="M70.5 44 C70 47 70 52 70.5 55"
            stroke="#e7b84c"
            strokeWidth="1.6"
            strokeLinecap="round"
            opacity="0.65"
          />
          <path
            d="M112 44 C111.5 47 111.5 52 112 55"
            stroke="#e7b84c"
            strokeWidth="1.6"
            strokeLinecap="round"
            opacity="0.65"
          />
          <circle cx="72.2" cy="44.2" r="2" fill="#ffffff" opacity="0.7" />
          <circle cx="111.7" cy="44.2" r="2" fill="#ffffff" opacity="0.7" />
        </g>

        {/* sheen */}
        <path
          d="M22 54 C36 44 62 38 92 36"
          fill="none"
          stroke="#ffffff"
          strokeOpacity="0.52"
          strokeWidth="4"
          strokeLinecap="round"
        />
        <ellipse cx="124" cy="56" rx="6.5" ry="2.8" fill="#ffffff" opacity="0.36" transform="rotate(-22 124 56)" />

        {/* little bow face */}
        <g>
          <path
            d="M37 58 C40 56 43 56 46 57.5"
            fill="none"
            stroke="#5a2a18"
            strokeWidth="2"
            strokeLinecap="round"
            opacity="0.5"
          />
          <path
            d="M56 57.5 C59 55.5 62 56 65 58"
            fill="none"
            stroke="#5a2a18"
            strokeWidth="2"
            strokeLinecap="round"
            opacity="0.5"
          />
          <ellipse cx="43" cy="66" rx="4" ry="4.8" fill="#5a2a18" />
          <ellipse cx="60" cy="66" rx="4" ry="4.8" fill="#5a2a18" />
          <circle cx="44.5" cy="64" r="1.6" fill="#ffffff" opacity="0.95" />
          <circle cx="61.5" cy="64" r="1.6" fill="#ffffff" opacity="0.95" />
          <ellipse cx="32" cy="72.5" rx="5.6" ry="3.4" fill="#ff8a8f" opacity="0.5" />
          <ellipse cx="70" cy="72.5" rx="5.6" ry="3.4" fill="#ff8a8f" opacity="0.5" />
          <path d="M47 72 C49.6 79.6 56 79.6 58.6 72 C55 75.2 50.6 75.2 47 72 Z" fill="#5a2a18" />
          <path d="M50.4 75.6 C52 73.5 54.4 73.5 56 76.2 C54 77.8 52 77.8 50.4 75.6 Z" fill="#ff8a8f" />
        </g>
      </g>
    </svg>
  );
}
