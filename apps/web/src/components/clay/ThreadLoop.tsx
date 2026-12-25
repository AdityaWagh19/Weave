import clsx from "clsx";

import { useSvgId } from "./useSvgId";

/**
 * Pam the sewing needle — a slim, softly tapered wooden needle with a
 * friendly face and a big lavender yarn loop threaded right through her eye.
 * A trailing thread tail curls down to a blue clay knot bead.
 * (Exported as ThreadLoop for legacy imports.)
 */
export function ThreadLoop({ className, width = 150 }: { className?: string; width?: number }) {
  const id = useSvgId("threadloop");
  const needle = `needle-${id}`;
  const loop = `loop-${id}`;
  const tail = `tail-${id}`;
  const through = `through-${id}`;
  const bead = `bead-${id}`;
  const shadow = `shadow-${id}`;

  const needlePath =
    "M68 14 C77 14 82 21 82 30 C82 38 81 46 80 54 C79 76 76 102 72 122 C70.5 131 69.5 137 68 137 C66.5 137 65.5 131 64 122 C60 102 57 76 56 54 C55 46 54 38 54 30 C54 21 59 14 68 14 Z";
  const loopPath =
    "M86 36 C94 12 122 6 136 20 C148 34 142 58 124 64 C110 70 98 61 98 51 C98 44 92 40 88 38";
  const tailPath =
    "M130 62 C138 84 128 108 110 120 C98 128 86 122 88 113 C90 107 98 107 101 113";

  return (
    <svg
      className={clsx("clay-asset", className)}
      width={width}
      viewBox="0 0 150 152"
      role="presentation"
      aria-hidden="true"
    >
      <defs>
        <linearGradient id={needle} gradientUnits="userSpaceOnUse" x1="54" y1="18" x2="82" y2="136">
          <stop offset="0" stopColor="#fff8e8" />
          <stop offset="0.4" stopColor="#f9dcaa" />
          <stop offset="0.78" stopColor="#e6b982" />
          <stop offset="1" stopColor="#cb9a60" />
        </linearGradient>
        <linearGradient id={loop} gradientUnits="userSpaceOnUse" x1="88" y1="10" x2="136" y2="72">
          <stop offset="0" stopColor="#fcf7ff" />
          <stop offset="0.42" stopColor="#ddc6fc" />
          <stop offset="1" stopColor="#a37cef" />
        </linearGradient>
        <linearGradient id={tail} gradientUnits="userSpaceOnUse" x1="130" y1="64" x2="86" y2="122">
          <stop offset="0" stopColor="#cdb0fa" />
          <stop offset="1" stopColor="#946be8" />
        </linearGradient>
        <linearGradient id={through} gradientUnits="userSpaceOnUse" x1="63" y1="26" x2="69" y2="47">
          <stop offset="0" stopColor="#f4e9ff" />
          <stop offset="0.5" stopColor="#cfb2fa" />
          <stop offset="1" stopColor="#a47dee" />
        </linearGradient>
        <linearGradient id={bead} gradientUnits="userSpaceOnUse" x1="95" y1="107" x2="108" y2="121">
          <stop offset="0" stopColor="#a9d9ff" />
          <stop offset="0.55" stopColor="#479dff" />
          <stop offset="1" stopColor="#0c63d5" />
        </linearGradient>
        <radialGradient id={shadow} cx="0.5" cy="0.5" r="0.5">
          <stop offset="0" stopColor="#0b3f8a" stopOpacity="0.22" />
          <stop offset="0.65" stopColor="#0b3f8a" stopOpacity="0.08" />
          <stop offset="1" stopColor="#0b3f8a" stopOpacity="0" />
        </radialGradient>
      </defs>

      <ellipse cx="72" cy="141" rx="44" ry="7" fill={`url(#${shadow})`} />

      {/* trailing yarn tail + blue knot bead */}
      <g fill="none" strokeLinecap="round">
        <path
          d={tailPath}
          stroke="#5d3bae"
          strokeOpacity="0.22"
          strokeWidth="10"
          transform="translate(1.2 2)"
        />
        <path d={tailPath} stroke={`url(#${tail})`} strokeWidth="8.4" />
        <path
          d="M134 76 C130 92 120 106 107 114"
          stroke="#ffffff"
          strokeOpacity="0.42"
          strokeWidth="1.8"
        />
      </g>
      <circle cx="102" cy="114" r="7" fill={`url(#${bead})`} />
      <ellipse
        cx="99.6"
        cy="111.4"
        rx="2.4"
        ry="1.5"
        fill="#ffffff"
        opacity="0.65"
        transform="rotate(-30 99.6 111.4)"
      />

      {/* big loop of yarn, both ends running into the needle eye */}
      <g fill="none" strokeLinecap="round">
        <path
          d={loopPath}
          stroke="#5d3bae"
          strokeOpacity="0.22"
          strokeWidth="12.5"
          transform="translate(1.2 2.4)"
        />
        <path d={loopPath} stroke={`url(#${loop})`} strokeWidth="10.5" />
        <path
          d="M92 32 C99 15 118 11 130 17 C139 22 142 32 141 41"
          stroke="#ffffff"
          strokeOpacity="0.58"
          strokeWidth="2.4"
        />
        <path
          d="M133 56 C126 62 116 64 108 61"
          stroke="#ffffff"
          strokeOpacity="0.35"
          strokeWidth="2"
        />
      </g>

      {/* wooden needle with a little face */}
      <g transform="rotate(26 72 80)">
        <path d={needlePath} fill={`url(#${needle})`} />
        <ellipse cx="60" cy="62" rx="2.8" ry="17" fill="#ffffff" opacity="0.4" transform="rotate(2 60 62)" />
        <ellipse cx="60.5" cy="24" rx="2.5" ry="4" fill="#ffffff" opacity="0.42" transform="rotate(10 60.5 24)" />

        {/* needle eye */}
        <ellipse cx="68" cy="34" rx="5.2" ry="8.6" fill="#7a5633" />
        <ellipse cx="68" cy="34.4" rx="3.4" ry="6.2" fill="#5f4226" opacity="0.84" />
        <path
          d="M63.8 30.8 C64.6 26.8 68.2 25 72.2 27"
          fill="none"
          stroke="#ffffff"
          strokeOpacity="0.36"
          strokeWidth="1.6"
          strokeLinecap="round"
        />

        {/* yarn passing through the eye */}
        <path d="M66 25 C64.3 31 64.3 38 67 46" fill="none" stroke={`url(#${through})`} strokeWidth="4.6" strokeLinecap="round" />
        <path
          d="M65.8 28 C64.8 32.5 64.8 37 66 41"
          fill="none"
          stroke="#ffffff"
          strokeOpacity="0.52"
          strokeWidth="1.3"
          strokeLinecap="round"
        />

        {/* face on the shaft */}
        <g>
          <path
            d="M54.5 77 C57 75 59.5 75 61.5 76.3"
            fill="none"
            stroke="#4a2f5c"
            strokeWidth="1.8"
            strokeLinecap="round"
            opacity="0.5"
          />
          <path
            d="M72.5 76.3 C74.8 74.8 77.4 75 80 77"
            fill="none"
            stroke="#4a2f5c"
            strokeWidth="1.8"
            strokeLinecap="round"
            opacity="0.5"
          />
          <ellipse cx="60.6" cy="84" rx="3.3" ry="4.2" fill="#4a2f5c" />
          <ellipse cx="75.4" cy="84" rx="3.3" ry="4.2" fill="#4a2f5c" />
          <circle cx="61.8" cy="82.2" r="1.3" fill="#ffffff" opacity="0.95" />
          <circle cx="76.6" cy="82.2" r="1.3" fill="#ffffff" opacity="0.95" />
          <ellipse cx="54.6" cy="91.5" rx="3.6" ry="2.4" fill="#ff8fa6" opacity="0.45" />
          <ellipse cx="81.4" cy="91.5" rx="3.6" ry="2.4" fill="#ff8fa6" opacity="0.45" />
          <path d="M63.8 92.6 C65.8 98.6 70.2 98.6 72.2 92.6 C69.4 95 66.6 95 63.8 92.6 Z" fill="#4a2f5c" />
          <path d="M66.2 95.2 C67.4 93.6 69.2 93.6 70.2 95.6 C68.8 96.8 67.4 96.8 66.2 95.2 Z" fill="#ff8a9f" />
        </g>

        {/* soft sheen along the taper */}
        <path
          d="M65.5 106 C64.8 114 63.8 121 62.8 127"
          fill="none"
          stroke="#fff8ea"
          strokeOpacity="0.35"
          strokeWidth="1.8"
          strokeLinecap="round"
        />
      </g>
    </svg>
  );
}
