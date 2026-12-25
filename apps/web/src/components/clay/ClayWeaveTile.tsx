import clsx from "clsx";

import { useSvgId } from "./useSvgId";

/**
 * A little woven heart: two chunky clay strands (brand blue + warm coral)
 * looping into a heart, crossing over-under at the tip and cleft. Used as the
 * inline clay glyph inside the landing headline.
 */
export function ClayWeaveTile({ className, size = 58 }: { className?: string; size?: number }) {
  const id = useSvgId("weaveheart");
  const blue = `blue-${id}`;
  const coral = `coral-${id}`;
  const shadow = `shadow-${id}`;

  return (
    <svg
      className={clsx("clay-asset", className)}
      width={size}
      height={size}
      viewBox="0 0 80 80"
      role="presentation"
      aria-hidden="true"
    >
      <defs>
        <linearGradient id={blue} gradientUnits="userSpaceOnUse" x1="12" y1="18" x2="48" y2="70">
          <stop offset="0" stopColor="#d5eeff" />
          <stop offset="0.4" stopColor="#7cc2ff" />
          <stop offset="0.8" stopColor="#2f8af4" />
          <stop offset="1" stopColor="#0f63d6" />
        </linearGradient>
        <linearGradient id={coral} gradientUnits="userSpaceOnUse" x1="66" y1="16" x2="34" y2="70">
          <stop offset="0" stopColor="#fff2e4" />
          <stop offset="0.42" stopColor="#ffc19b" />
          <stop offset="0.82" stopColor="#f59672" />
          <stop offset="1" stopColor="#d97756" />
        </linearGradient>
        <radialGradient id={shadow} cx="0.5" cy="0.5" r="0.5">
          <stop offset="0" stopColor="#0b3f8a" stopOpacity="0.24" />
          <stop offset="0.65" stopColor="#0b3f8a" stopOpacity="0.09" />
          <stop offset="1" stopColor="#0b3f8a" stopOpacity="0" />
        </radialGradient>
      </defs>

      <ellipse cx="41" cy="72" rx="24" ry="5" fill={`url(#${shadow})`} />

      {/* right coral strand (goes under at the tip) */}
      <g fill="none" strokeLinecap="round" strokeLinejoin="round">
        <path
          d="M40 68 C58 57 69 44 67 31 C65 19 52 15 42 22 C40 24 39 27 40 31"
          stroke="#b9654c"
          strokeOpacity="0.26"
          strokeWidth="14"
          transform="translate(1 2.5)"
        />
        <path
          d="M40 68 C58 57 69 44 67 31 C65 19 52 15 42 22 C40 24 39 27 40 31"
          stroke={`url(#${coral})`}
          strokeWidth="13"
        />
        <path
          d="M62 28 C60 21 53 19 47 22"
          stroke="#ffffff"
          strokeOpacity="0.55"
          strokeWidth="2.8"
        />
      </g>

      {/* left blue strand (passes over at the bottom tip) */}
      <g fill="none" strokeLinecap="round" strokeLinejoin="round">
        <path
          d="M40 68 C22 57 11 44 13 31 C15 19 28 15 38 22 C40 24 41 27 40 31"
          stroke="#0b4ba8"
          strokeOpacity="0.28"
          strokeWidth="14"
          transform="translate(1 2.5)"
        />
        <path
          d="M40 68 C22 57 11 44 13 31 C15 19 28 15 38 22 C40 24 41 27 40 31"
          stroke={`url(#${blue})`}
          strokeWidth="13"
        />
        <path
          d="M19 28 C21 22 27 19 33 21"
          stroke="#ffffff"
          strokeOpacity="0.55"
          strokeWidth="2.8"
        />
      </g>

      {/* weave crossing: coral tucks over the blue at the top cleft */}
      <path
        d="M42 23 C40 25 39 28 40 32"
        fill="none"
        stroke={`url(#${coral})`}
        strokeWidth="12.6"
        strokeLinecap="round"
      />
      <path
        d="M42.5 24 C41 26 40.2 28 40 30.5"
        fill="none"
        stroke="#ffe6d6"
        strokeOpacity="0.5"
        strokeWidth="2"
        strokeLinecap="round"
      />
      {/* soft shadow cast by the top fold onto the blue strand */}
      <path
        d="M35 29 C37 33 42 35 47 33"
        fill="none"
        stroke="#0b4ba8"
        strokeOpacity="0.22"
        strokeWidth="3"
        strokeLinecap="round"
      />
    </svg>
  );
}
