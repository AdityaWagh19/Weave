import clsx from "clsx";

import { useSvgId } from "./useSvgId";

/**
 * Soft sculpted cloth / roving hills used as low-contrast backdrop drifts.
 * Two smooth clay mounds with a few shallow warp pleats — deliberately not a
 * wireframe grid.
 */
export function ClayPuff({ className, width = 420 }: { className?: string; width?: number }) {
  const id = useSvgId("drift");
  const back = `back-${id}`;
  const front = `front-${id}`;
  const shade = `shade-${id}`;

  return (
    <svg
      className={clsx("clay-asset", className)}
      width={width}
      viewBox="0 0 420 180"
      role="presentation"
      aria-hidden="true"
    >
      <defs>
        <linearGradient id={back} gradientUnits="userSpaceOnUse" x1="210" y1="48" x2="210" y2="180">
          <stop offset="0" stopColor="#fcfdff" />
          <stop offset="0.6" stopColor="#f1f9ff" />
          <stop offset="1" stopColor="#e0f1ff" />
        </linearGradient>
        <linearGradient id={front} gradientUnits="userSpaceOnUse" x1="210" y1="122" x2="210" y2="180">
          <stop offset="0" stopColor="#ffffff" />
          <stop offset="1" stopColor="#eaf6ff" />
        </linearGradient>
        <linearGradient id={shade} gradientUnits="userSpaceOnUse" x1="0" y1="0" x2="1" y2="0">
          <stop offset="0" stopColor="#c7e1f6" stopOpacity="0" />
          <stop offset="0.5" stopColor="#c7e1f6" stopOpacity="0.75" />
          <stop offset="1" stopColor="#c7e1f6" stopOpacity="0" />
        </linearGradient>
      </defs>

      {/* back drift */}
      <path
        d="M0 180 L0 128 C30 116 62 112 92 122 C112 82 154 54 200 66 C230 44 274 42 306 70 C336 50 378 58 400 86 C408 82 415 84 420 88 L420 180 Z"
        fill={`url(#${back})`}
      />

      {/* soft light rolling across the back mound */}
      <path
        d="M84 118 C102 88 138 66 178 66 C210 50 250 48 280 68"
        fill="none"
        stroke="#ffffff"
        strokeWidth="3"
        strokeLinecap="round"
        opacity="0.8"
      />

      {/* front drift */}
      <path
        d="M0 180 L0 152 C44 132 94 130 134 146 C172 122 228 122 262 142 C302 124 352 130 380 150 C396 144 410 146 420 152 L420 180 Z"
        fill={`url(#${front})`}
      />
      <path
        d="M0 152 C44 132 94 130 134 146 C172 122 228 122 262 142 C302 124 352 130 380 150"
        fill="none"
        stroke="#ffffff"
        strokeWidth="3.2"
        strokeLinecap="round"
        opacity="0.95"
      />
      {/* two shallow pinch folds — short, soft arcs rather than lines */}
      <g fill="none" strokeLinecap="round">
        <path d="M72 154 C84 160 96 160 110 154" stroke="#d3e8fa" strokeWidth="2.6" opacity="0.55" />
        <path d="M190 138 C204 146 222 146 238 136" stroke="#d3e8fa" strokeWidth="2.6" opacity="0.5" />
        <path d="M312 140 C326 148 342 148 356 142" stroke="#d3e8fa" strokeWidth="2.4" opacity="0.45" />
        <path d="M78 157 C88 162 98 162 108 157" stroke="#ffffff" strokeWidth="2.2" opacity="0.9" />
        <path d="M196 141 C208 148 224 148 236 139" stroke="#ffffff" strokeWidth="2.2" opacity="0.85" />
      </g>
    </svg>
  );
}
