import clsx from "clsx";

import { useSvgId } from "./useSvgId";

/**
 * Loomi — the WEAVE mascot.
 *
 * A hand-formed blue yarn buddy with a thread-curl tuft, one chunky wave arm,
 * a loose thread tail and two sculpted yarn wraps (no flat stripe texture).
 * `wave` says hello; `cheer` throws both arms up with happy closed eyes.
 */
export function ClayMascot({
  className,
  width = 220,
  mood = "wave",
}: {
  className?: string;
  width?: number;
  mood?: "wave" | "cheer";
}) {
  const id = useSvgId("loomi");
  const body = `body-${id}`;
  const limb = `limb-${id}`;
  const tuft = `tuft-${id}`;
  const band = `band-${id}`;
  const shadow = `shadow-${id}`;
  const cheek = `cheek-${id}`;
  const tag = `tag-${id}`;
  const clip = `clip-${id}`;

  const cheer = mood === "cheer";
  const bodyPath =
    "M136 46 C172 44 201 58 211 88 C221 114 209 144 185 168 C166 187 142 199 116 199 C80 199 47 176 39 142 C31 108 47 76 78 60 C96 51 116 46 136 46 Z";
  const leftArm = cheer ? "M76 118 C56 101 40 79 36 55" : "M78 122 C56 113 38 98 31 77";
  const rightArm = cheer ? "M198 114 C218 99 232 77 236 53" : "M196 134 C218 142 232 153 238 166";
  const tuftPath =
    "M126 58 C111 43 114 22 133 14 C151 6 169 16 169 30 C169 41 158 47 151 42 C147 39 147 33 152 31";
  const tailPath =
    "M188 158 C214 160 234 172 242 188 C247 200 238 212 227 209 C218 207 216 196 225 193 C230 191 235 196 233 200";

  return (
    <svg
      className={clsx("clay-asset", className)}
      width={width}
      viewBox="0 0 272 250"
      role="presentation"
      aria-hidden="true"
    >
      <defs>
        <linearGradient id={body} gradientUnits="userSpaceOnUse" x1="66" y1="42" x2="192" y2="214">
          <stop offset="0" stopColor="#c8ecff" />
          <stop offset="0.24" stopColor="#86cbff" />
          <stop offset="0.54" stopColor="#409cf7" />
          <stop offset="0.82" stopColor="#1971e3" />
          <stop offset="1" stopColor="#0c53c0" />
        </linearGradient>
        <linearGradient id={limb} gradientUnits="userSpaceOnUse" x1="18" y1="36" x2="242" y2="226">
          <stop offset="0" stopColor="#bde6ff" />
          <stop offset="0.4" stopColor="#65b6ff" />
          <stop offset="0.78" stopColor="#2582ef" />
          <stop offset="1" stopColor="#105bcd" />
        </linearGradient>
        <linearGradient id={tuft} gradientUnits="userSpaceOnUse" x1="120" y1="10" x2="176" y2="60">
          <stop offset="0" stopColor="#ddf4ff" />
          <stop offset="0.45" stopColor="#86caff" />
          <stop offset="1" stopColor="#1f7be9" />
        </linearGradient>
        <linearGradient id={band} gradientUnits="userSpaceOnUse" x1="48" y1="150" x2="208" y2="188">
          <stop offset="0" stopColor="#e2f4ff" />
          <stop offset="0.5" stopColor="#a2d8ff" />
          <stop offset="1" stopColor="#5fb4ff" />
        </linearGradient>
        <radialGradient id={shadow} cx="0.5" cy="0.5" r="0.5">
          <stop offset="0" stopColor="#0b3f8a" stopOpacity="0.3" />
          <stop offset="0.62" stopColor="#0b3f8a" stopOpacity="0.12" />
          <stop offset="1" stopColor="#0b3f8a" stopOpacity="0" />
        </radialGradient>
        <radialGradient id={cheek} cx="0.5" cy="0.5" r="0.5">
          <stop offset="0" stopColor="#ff86a8" stopOpacity="0.62" />
          <stop offset="0.68" stopColor="#ff9bb8" stopOpacity="0.26" />
          <stop offset="1" stopColor="#ff9bb8" stopOpacity="0" />
        </radialGradient>
        <linearGradient id={tag} x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" stopColor="#fffaf0" />
          <stop offset="1" stopColor="#efdcbd" />
        </linearGradient>
        <clipPath id={clip}>
          <path d={bodyPath} />
        </clipPath>
      </defs>

      {/* soft ground shadow */}
      <ellipse cx="138" cy="234" rx="88" ry="10" fill={`url(#${shadow})`} />

      {/* loose thread tail */}
      <g fill="none" strokeLinecap="round">
        <path d={tailPath} stroke="#0b4aa8" strokeOpacity="0.24" strokeWidth="10" transform="translate(1.5 3)" />
        <path d={tailPath} stroke={`url(#${limb})`} strokeWidth="8.6" />
        <path
          d="M198 162 C216 163 230 170 238 180"
          stroke="#ffffff"
          strokeOpacity="0.42"
          strokeWidth="2.2"
        />
      </g>

      {/* chunky clay feet */}
      <path
        d="M88 199 C76 201 64 207 64 216 C64 225 80 229 96 226 C104 224 107 214 101 206 C98 201 93 199 88 199 Z"
        fill={`url(#${limb})`}
      />
      <ellipse cx="83" cy="211" rx="9" ry="4" fill="#ffffff" opacity="0.34" transform="rotate(-16 83 211)" />
      <path
        d="M160 200 C175 200 190 206 190 215 C190 224 174 228 158 225 C150 223 148 214 154 206 C156 202 158 200 160 200 Z"
        fill={`url(#${limb})`}
      />
      <ellipse cx="172" cy="211" rx="9" ry="4" fill="#ffffff" opacity="0.3" transform="rotate(14 172 211)" />

      {/* arms (behind body so shoulders tuck in; wave pose keeps the tail clear) */}
      <g fill="none" strokeLinecap="round">
        <path d={leftArm} stroke="#0b4aa8" strokeOpacity="0.22" strokeWidth="16" transform="translate(1.5 3)" />
        <path d={leftArm} stroke={`url(#${limb})`} strokeWidth="15" />
        {cheer ? (
          <>
            <path d={rightArm} stroke="#0b4aa8" strokeOpacity="0.22" strokeWidth="16" transform="translate(1.5 3)" />
            <path d={rightArm} stroke={`url(#${limb})`} strokeWidth="15" />
          </>
        ) : null}
      </g>

      {/* chunky mitten hands */}
      <g transform={cheer ? "translate(34 42) rotate(-8)" : "translate(24 64) rotate(-20)"}>
        <path
          d="M-13 10 C-19 -2 -12 -15 0 -16 C12 -17 19 -7 17 3 C15 13 5 18 -3 17 C-8 16 -11 14 -13 10 Z"
          fill={`url(#${limb})`}
        />
        <path d="M13 -4 C19 -10 25 -6 23 0 C21 5 15 5 11 2 Z" fill={`url(#${limb})`} />
        <ellipse cx="-4" cy="-6" rx="5.5" ry="3" fill="#ffffff" opacity="0.55" transform="rotate(-30 -4 -6)" />
      </g>
      {cheer ? (
        <g transform="translate(238 40) scale(-1 1) rotate(10)">
          <path
            d="M-13 10 C-19 -2 -12 -15 0 -16 C12 -17 19 -7 17 3 C15 13 5 18 -3 17 C-8 16 -11 14 -13 10 Z"
            fill={`url(#${limb})`}
          />
          <path d="M13 -4 C19 -10 25 -6 23 0 C21 5 15 5 11 2 Z" fill={`url(#${limb})`} />
          <ellipse cx="-4" cy="-6" rx="5.5" ry="3" fill="#ffffff" opacity="0.5" transform="rotate(-30 -4 -6)" />
        </g>
      ) : null}

      {/* yarn-ball body */}
      <path d={bodyPath} fill={`url(#${body})`} />

      {/* sculpted yarn wraps, clipped to the body */}
      <g clipPath={`url(#${clip})`}>
        <ellipse cx="142" cy="212" rx="112" ry="54" fill="#06357f" opacity="0.2" />
        <g fill="none" strokeLinecap="round">
          <path
            d="M36 158 C68 180 110 193 154 191 C178 190 198 183 214 168"
            stroke="#0a45a2"
            strokeOpacity="0.38"
            strokeWidth="15"
            transform="translate(1.5 3)"
          />
          <path
            d="M36 158 C68 180 110 193 154 191 C178 190 198 183 214 168"
            stroke={`url(#${band})`}
            strokeWidth="12"
          />
          <path
            d="M48 164 C76 180 110 186 146 186"
            stroke="#ffffff"
            strokeOpacity="0.5"
            strokeWidth="2.4"
          />
          <path
            d="M190 64 C209 80 219 102 218 128"
            stroke="#0a45a2"
            strokeOpacity="0.34"
            strokeWidth="12"
            transform="translate(1.5 3)"
          />
          <path d="M190 64 C209 80 219 102 218 128" stroke={`url(#${band})`} strokeWidth="9.5" />
          <path
            d="M194 68 C208 82 214 98 215 114"
            stroke="#ffffff"
            strokeOpacity="0.45"
            strokeWidth="2"
          />
        </g>
        <path
          d="M48 142 C56 166 78 184 106 192"
          fill="none"
          stroke="#bfe6ff"
          strokeOpacity="0.26"
          strokeWidth="4"
          strokeLinecap="round"
        />
      </g>

      {/* thread-curl tuft */}
      <g fill="none" strokeLinecap="round">
        <path d={tuftPath} stroke="#0b48a8" strokeOpacity="0.26" strokeWidth="14.5" transform="translate(1.5 2.5)" />
        <path d={tuftPath} stroke={`url(#${tuft})`} strokeWidth="13" />
        <path
          d="M128 30 C124 23 126 16 134 12 C144 8 155 10 161 17"
          stroke="#ffffff"
          strokeOpacity="0.55"
          strokeWidth="2.6"
        />
      </g>

      {/* body sheen */}
      <ellipse cx="82" cy="88" rx="27" ry="12" fill="#ffffff" opacity="0.42" transform="rotate(-37 82 88)" />
      <ellipse cx="150" cy="62" rx="15" ry="6.5" fill="#ffffff" opacity="0.32" transform="rotate(-18 150 62)" />
      <ellipse cx="52" cy="118" rx="6.5" ry="3.6" fill="#ffffff" opacity="0.3" transform="rotate(-52 52 118)" />
      <path
        d="M176 55 C196 67 208 87 211 112"
        fill="none"
        stroke="#d7efff"
        strokeOpacity="0.3"
        strokeWidth="4"
        strokeLinecap="round"
      />

      {/* hand-sewn label */}
      <g transform="rotate(-9 84 177)">
        <path d="M82 164 C80 166 78 168 76 170" fill="none" stroke="#f2e2c6" strokeWidth="2" strokeLinecap="round" />
        <rect x="68" y="168" width="31" height="20" rx="5" fill={`url(#${tag})`} />
        <path
          d="M74 174 h18 M74 179 h12"
          stroke="#9b825d"
          strokeWidth="1.8"
          strokeLinecap="round"
          opacity="0.62"
        />
        <circle cx="91" cy="183" r="2.1" fill="#5eb4ff" />
      </g>

      {/* face */}
      <g>
        {cheer ? (
          <>
            <path
              d="M99 124 C104 112 113 112 118 124"
              fill="none"
              stroke="#072b62"
              strokeWidth="5.8"
              strokeLinecap="round"
            />
            <path
              d="M143 123 C148 111 157 111 162 123"
              fill="none"
              stroke="#072b62"
              strokeWidth="5.8"
              strokeLinecap="round"
            />
          </>
        ) : (
          <>
            <path
              d="M99 107 C104 102 112 102 117 106"
              fill="none"
              stroke="#0a3a80"
              strokeWidth="3.4"
              strokeLinecap="round"
              opacity="0.72"
            />
            <path
              d="M144 105 C150 100 158 101 164 105"
              fill="none"
              stroke="#0a3a80"
              strokeWidth="3.4"
              strokeLinecap="round"
              opacity="0.72"
            />
            <ellipse cx="108" cy="123" rx="7" ry="9" fill="#072b62" />
            <ellipse cx="153" cy="122" rx="7" ry="9" fill="#072b62" />
            <circle cx="110.5" cy="119.4" r="2.8" fill="#ffffff" opacity="0.95" />
            <circle cx="155.5" cy="118.4" r="2.8" fill="#ffffff" opacity="0.95" />
            <circle cx="105.6" cy="126.6" r="1.2" fill="#ffffff" opacity="0.65" />
            <circle cx="150.6" cy="125.6" r="1.2" fill="#ffffff" opacity="0.65" />
          </>
        )}
        <ellipse cx="85" cy="141" rx="13" ry="8.5" fill={`url(#${cheek})`} />
        <ellipse cx="174" cy="139" rx="13" ry="8.5" fill={`url(#${cheek})`} />
        {cheer ? (
          <>
            <path
              d="M108 139 C114 167 152 167 158 139 C146 147 120 147 108 139 Z"
              fill="#072b62"
            />
            <path d="M122 153 C128 146 140 147 145 155 C138 162 128 162 122 153 Z" fill="#ff8fa8" />
          </>
        ) : (
          <>
            <path
              d="M113 143 C118 163 147 164 153 143 C144 151 122 151 113 143 Z"
              fill="#072b62"
            />
            <path d="M125 153 C129 148 138 149 142 155 C137 160 129 160 125 153 Z" fill="#ff8fa8" />
          </>
        )}
      </g>
    </svg>
  );
}
