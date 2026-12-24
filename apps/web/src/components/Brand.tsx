import clsx from "clsx";
import { useId } from "react";

export function Wordmark({ compact = false }: { compact?: boolean }) {
  return (
    <a href="#/" className={clsx("wordmark", compact && "wordmark--compact")} aria-label="WEAVE — home">
      <span className="wordmark__mark" aria-hidden="true">
        <svg viewBox="0 0 36 36" width="32" height="32" role="presentation">
          <defs>
            <linearGradient id="wm-iris" x1="0" y1="0" x2="1" y2="1">
              <stop offset="0.1" stopColor="#479dff" />
              <stop offset="0.8" stopColor="#0069e0" />
            </linearGradient>
          </defs>
          <rect x="2" y="2" width="32" height="32" rx="11" fill="#181d27" />
          <path
            d="M8 12c3.5 0 3.5 12 7 12s3.5-12 7-12 3.5 12 7 12"
            fill="none"
            stroke="#fafdff"
            strokeWidth="3"
            strokeLinecap="round"
          />
          <circle cx="27" cy="9.5" r="3.5" fill="url(#wm-iris)" />
        </svg>
      </span>
      <span className="wordmark__text">
        WEAVE<span className="wordmark__dot">.</span>
      </span>
      {!compact ? <span className="wordmark__tag">studio</span> : null}
    </a>
  );
}

export function ClayCloud({ className, width = 160 }: { className?: string; width?: number }) {
  return (
    <svg
      className={clsx("clay-asset", className)}
      width={width}
      viewBox="0 0 180 120"
      role="presentation"
      aria-hidden="true"
    >
      <defs>
        <linearGradient id="clay-cloud-fill" x1="0.2" y1="0" x2="0.8" y2="1">
          <stop offset="0" stopColor="#ffffff" />
          <stop offset="0.55" stopColor="#e3f2ff" />
          <stop offset="1" stopColor="#b9dcff" />
        </linearGradient>
        <radialGradient id="clay-cloud-shade" cx="0.5" cy="0.9" r="0.7">
          <stop offset="0" stopColor="#7fb7f5" stopOpacity="0.45" />
          <stop offset="1" stopColor="#7fb7f5" stopOpacity="0" />
        </radialGradient>
      </defs>
      <g>
        <ellipse cx="92" cy="99" rx="64" ry="10" fill="#0069e0" opacity="0.08" />
        <path
          d="M36 88c-15 0-25-10-25-23 0-12 9-21 21-23 2-19 18-33 38-33 17 0 32 10 38 25 4-2 9-3 14-3 17 0 31 13 32 30 13 2 22 12 22 24 0 14-12 23-28 23H36z"
          fill="url(#clay-cloud-fill)"
        />
        <path
          d="M36 88c-15 0-25-10-25-23 0-12 9-21 21-23 2-19 18-33 38-33 17 0 32 10 38 25"
          fill="none"
          stroke="#ffffff"
          strokeWidth="2.5"
          strokeLinecap="round"
          opacity="0.9"
        />
        <ellipse cx="96" cy="92" rx="58" ry="9" fill="url(#clay-cloud-shade)" />
        <ellipse cx="58" cy="52" rx="17" ry="8" fill="#ffffff" opacity="0.75" transform="rotate(-22 58 52)" />
        <circle cx="52" cy="64" r="3.2" fill="#535862" opacity="0.55" />
        <circle cx="72" cy="62" r="3.2" fill="#535862" opacity="0.55" />
        <path d="M56 70c4 4 10 4 14 0" fill="none" stroke="#535862" strokeWidth="2.4" strokeLinecap="round" opacity="0.55" />
        <circle cx="46" cy="71" r="4.5" fill="#ffd1b8" opacity="0.8" />
        <circle cx="80" cy="70" r="4.5" fill="#ffd1b8" opacity="0.8" />
      </g>
    </svg>
  );
}

export function YarnSpool({
  className,
  width = 120,
  palette = "mint",
}: {
  className?: string;
  width?: number;
  palette?: "mint" | "lavender" | "peach" | "solar";
}) {
  const fills: Record<string, [string, string, string]> = {
    mint: ["#d3f6e3", "#8fe0b4", "#f6fffa"],
    lavender: ["#f1e6ff", "#c9a9f5", "#fdf9ff"],
    peach: ["#ffd1b8", "#ffab84", "#fff5ef"],
    solar: ["#fff2be", "#ffd866", "#fffbea"],
  };
  const [light, mid, hi] = fills[palette] ?? fills.mint;
  return (
    <svg className={clsx("clay-asset", className)} width={width} viewBox="0 0 120 150" role="presentation" aria-hidden="true">
      <defs>
        <linearGradient id={`spool-${palette}`} x1="0" y1="0" x2="1" y2="0">
          <stop offset="0" stopColor={mid} />
          <stop offset="0.45" stopColor={light} />
          <stop offset="1" stopColor={mid} />
        </linearGradient>
      </defs>
      <ellipse cx="62" cy="138" rx="38" ry="7" fill="#0069e0" opacity="0.08" />
      {/* top flange */}
      <ellipse cx="60" cy="30" rx="42" ry="15" fill={hi} />
      <ellipse cx="60" cy="33" rx="42" ry="14" fill={light} />
      <ellipse cx="60" cy="31" rx="27" ry="8" fill={mid} opacity="0.45" />
      {/* yarn body */}
      <path d="M20 34v74c0 11 18 19 40 19s40-8 40-19V34c0 11-18 19-40 19S20 45 20 34z" fill={`url(#spool-${palette})`} />
      {[46, 58, 70, 82, 94, 106].map((y, index) => (
        <path
          key={y}
          d={`M20 ${y}c6 9 74 9 80 0`}
          fill="none"
          stroke={index % 2 === 0 ? hi : mid}
          strokeOpacity={index % 2 === 0 ? 0.7 : 0.55}
          strokeWidth="3"
          strokeLinecap="round"
        />
      ))}
      <path d="M32 46c2 20 2 44 0 64" fill="none" stroke="#ffffff" strokeOpacity="0.55" strokeWidth="5" strokeLinecap="round" />
      {/* bottom flange */}
      <ellipse cx="60" cy="124" rx="42" ry="15" fill={mid} />
      <ellipse cx="60" cy="121" rx="42" ry="14" fill={light} />
      <ellipse cx="60" cy="121" rx="27" ry="8" fill={hi} opacity="0.7" />
      {/* loose thread */}
      <path d="M86 96c18-2 26 8 22 20-3 9-14 11-18 4-3-6 3-11 9-8" fill="none" stroke={mid} strokeWidth="4" strokeLinecap="round" />
    </svg>
  );
}

export function LoomShuttle({ className, width = 220 }: { className?: string; width?: number }) {
  return (
    <svg className={clsx("clay-asset", className)} width={width} viewBox="0 0 240 130" role="presentation" aria-hidden="true">
      <defs>
        <linearGradient id="shuttle-body" x1="0" y1="0" x2="0.8" y2="1">
          <stop offset="0" stopColor="#3b4354" />
          <stop offset="0.5" stopColor="#181d27" />
          <stop offset="1" stopColor="#0a0d12" />
        </linearGradient>
        <linearGradient id="shuttle-iris" x1="0" y1="0" x2="1" y2="0">
          <stop offset="0" stopColor="#479dff" />
          <stop offset="1" stopColor="#0069e0" />
        </linearGradient>
        <linearGradient id="shuttle-bobbin" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stopColor="#fff2be" />
          <stop offset="1" stopColor="#ffd866" />
        </linearGradient>
      </defs>
      <ellipse cx="120" cy="112" rx="88" ry="9" fill="#0069e0" opacity="0.1" />
      {/* iris thread trail */}
      <path
        d="M28 92c-12-10-16-24-8-36 7-10 22-10 26 0 3 8-4 15-11 11"
        fill="none"
        stroke="url(#shuttle-iris)"
        strokeWidth="7"
        strokeLinecap="round"
      />
      {/* body */}
      <path
        d="M32 74c0-17 22-34 56-38h64c34 4 56 21 56 38s-22 30-56 34h-64c-34-4-56-17-56-34z"
        fill="url(#shuttle-body)"
      />
      <path
        d="M48 62c16-14 36-20 60-22h34c26 3 44 11 54 24"
        fill="none"
        stroke="#ffffff"
        strokeOpacity="0.2"
        strokeWidth="6"
        strokeLinecap="round"
      />
      {/* bobbin cavity */}
      <rect x="78" y="52" width="84" height="40" rx="20" fill="#0a0d12" opacity="0.7" />
      <rect x="88" y="58" width="64" height="28" rx="14" fill="url(#shuttle-bobbin)" />
      {[100, 112, 124, 136, 146].map((x) => (
        <path key={x} d={`M${x} 60v24`} stroke="#fff7db" strokeWidth="2.4" strokeLinecap="round" opacity="0.8" />
      ))}
      {/* ends */}
      <circle cx="40" cy="74" r="6" fill="#ffd1b8" />
      <circle cx="200" cy="74" r="6" fill="#ffd1b8" />
      {/* iris bead */}
      <circle cx="170" cy="40" r="12" fill="url(#shuttle-iris)" />
      <ellipse cx="166" cy="36" rx="4" ry="3" fill="#ffffff" opacity="0.7" />
    </svg>
  );
}

export function ThreadLoop({ className, width = 150 }: { className?: string; width?: number }) {
  const id = useId().replace(/[^a-zA-Z0-9]/g, "");
  return (
    <svg className={clsx("clay-asset", className)} width={width} viewBox="0 0 160 160" role="presentation" aria-hidden="true">
      <defs>
        <linearGradient id={`loop-${id}`} x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" stopColor="#f1e6ff" />
          <stop offset="0.5" stopColor="#c9a9f5" />
          <stop offset="1" stopColor="#8f6fe0" />
        </linearGradient>
        <linearGradient id={`loop-iris-${id}`} x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" stopColor="#479dff" />
          <stop offset="1" stopColor="#0069e0" />
        </linearGradient>
      </defs>
      <path
        d="M30 92c0-34 22-62 54-62 28 0 46 20 46 44 0 22-15 36-34 36-16 0-27-11-27-24 0-11 8-19 19-19 9 0 15 6 15 13"
        fill="none"
        stroke={`url(#loop-${id})`}
        strokeWidth="15"
        strokeLinecap="round"
      />
      <path
        d="M30 92c0-34 22-62 54-62 28 0 46 20 46 44"
        fill="none"
        stroke="#ffffff"
        strokeOpacity="0.5"
        strokeWidth="4"
        strokeLinecap="round"
        transform="translate(-2 -5)"
      />
      <circle cx="116" cy="122" r="17" fill={`url(#loop-iris-${id})`} />
      <ellipse cx="111" cy="116" rx="5.5" ry="4" fill="#ffffff" opacity="0.7" />
    </svg>
  );
}

export function ClayBlob({ className, width = 90, palette = "peach" }: { className?: string; width?: number; palette?: "peach" | "sky" | "solar" | "iris" }) {
  const fills: Record<string, [string, string]> = {
    peach: ["#ffe6d8", "#ffd1b8"],
    sky: ["#e3f2ff", "#cce7ff"],
    solar: ["#fff8d9", "#ffe382"],
    iris: ["#479dff", "#0069e0"],
  };
  const [light, dark] = fills[palette] ?? fills.peach;
  const id = useId().replace(/[^a-zA-Z0-9]/g, "");
  return (
    <svg className={clsx("clay-asset", className)} width={width} viewBox="0 0 100 100" role="presentation" aria-hidden="true">
      <defs>
        <radialGradient id={`blob-${id}`} cx="0.35" cy="0.3" r="0.8">
          <stop offset="0" stopColor={light} />
          <stop offset="1" stopColor={dark} />
        </radialGradient>
      </defs>
      <ellipse cx="50" cy="90" rx="32" ry="6" fill="#0069e0" opacity="0.1" />
      <path
        d="M50 12c19 0 36 15 36 36 0 20-15 38-37 38S12 70 12 49 29 12 50 12z"
        fill={`url(#blob-${id})`}
      />
      <ellipse cx="38" cy="32" rx="12" ry="7" fill="#ffffff" opacity="0.55" transform="rotate(-24 38 32)" />
    </svg>
  );
}

/** Large decorative hero illustration: floating clay loom motifs. */
export function HeroArt() {
  return (
    <div className="hero-art" aria-hidden="true">
      <div className="hero-art__frame">
        <div className="hero-art__bg">
          <ClayCloud className="hero-art__cloud float-a" width={210} />
          <YarnSpool className="hero-art__spool hero-art__spool--a float-b" width={118} palette="mint" />
          <YarnSpool className="hero-art__spool hero-art__spool--b float-c" width={96} palette="lavender" />
          <LoomShuttle className="hero-art__shuttle float-d" width={290} />
          <ThreadLoop className="hero-art__loop float-b" width={128} />
          <ClayBlob className="hero-art__blob hero-art__blob--a float-c" width={54} palette="sky" />
          <ClayBlob className="hero-art__blob hero-art__blob--b float-a" width={40} palette="solar" />
          <ClayBlob className="hero-art__blob hero-art__blob--c float-d" width={30} palette="iris" />
          {/* woven thread band */}
          <svg className="hero-art__band" viewBox="0 0 520 90" role="presentation">
            <defs>
              <linearGradient id="hero-band-iris" x1="0" y1="0" x2="1" y2="0">
                <stop offset="0" stopColor="#479dff" />
                <stop offset="1" stopColor="#0069e0" />
              </linearGradient>
            </defs>
            {Array.from({ length: 34 }).map((_, index) => (
              <rect
                key={index}
                x={8 + index * 15}
                y={22 + (index % 4 === 0 ? 8 : 0)}
                width="9"
                height="44"
                rx="4.5"
                fill={index % 5 === 0 ? "url(#hero-band-iris)" : index % 3 === 0 ? "#f1e6ff" : index % 3 === 1 ? "#fff2be" : "#d3f6e3"}
                opacity={index % 5 === 0 ? 0.95 : 0.9}
              />
            ))}
            {Array.from({ length: 33 }).map((_, index) => (
              <rect
                key={`w${index}`}
                x={16 + index * 15}
                y={index % 2 === 0 ? 30 : 48}
                width="15"
                height="9"
                rx="4.5"
                fill={index % 4 === 0 ? "#fafdff" : "#cce7ff"}
                opacity="0.92"
              />
            ))}
          </svg>
        </div>
      </div>
    </div>
  );
}

export function GlowDots() {
  return (
    <div className="glow-dots" aria-hidden="true">
      <span />
      <span />
      <span />
    </div>
  );
}
