import clsx from "clsx";

/**
 * WEAVE brand + clay illustration entry point.
 *
 * "The WEAVE clay crew" is a soft-clay cast built around WEAVE's own subject —
 * yarn, bobbins, shuttles, swatches, heddle loops and stitch marks — rendered
 * with smooth gradients, sculpted folds, glossy highlights and expressive
 * faces (no flat pattern "textures"). Individual characters live in
 * `./clay/*`; this file keeps the public import surface stable.
 */

export { ClayMascot } from "./clay/ClayMascot";
export { WovenKnotBuddy, type KnotPalette } from "./clay/WovenKnotBuddy";
export { WovenPuff } from "./clay/WovenPuff";
export { ClayPuff } from "./clay/ClayPuff";
export { YarnSpool } from "./clay/YarnSpool";
export { ThreadLoop } from "./clay/ThreadLoop";
export { WrappedYarnBead } from "./clay/WrappedYarnBead";
export { FlyingShuttle } from "./clay/FlyingShuttle";
export { PatternSwatchCard } from "./clay/PatternSwatchCard";
export { StitchMark } from "./clay/StitchMark";
export { ClayWeaveTile } from "./clay/ClayWeaveTile";

import { ClayMascot } from "./clay/ClayMascot";
import { FlyingShuttle } from "./clay/FlyingShuttle";
import { PatternSwatchCard } from "./clay/PatternSwatchCard";
import { StitchMark } from "./clay/StitchMark";
import { WovenKnotBuddy } from "./clay/WovenKnotBuddy";
import { WovenPuff } from "./clay/WovenPuff";
import { WrappedYarnBead } from "./clay/WrappedYarnBead";

/* -------------------------------------------------------------------------- */
/* Wordmark                                                                    */
/* -------------------------------------------------------------------------- */

export function Wordmark({
  compact = false,
  className,
}: {
  compact?: boolean;
  className?: string;
}) {
  return (
    <a
      href="#/"
      className={clsx("wordmark", compact && "wordmark--compact", className)}
      aria-label="WEAVE — home"
    >
      <span className="wordmark__mark" aria-hidden="true">
        <svg viewBox="0 0 32 32" width="28" height="28" role="presentation">
          <rect x="1" y="1" width="30" height="30" rx="8.5" fill="#181d27" />
          <path
            d="M7 11.4c3.4 0 3.4 9.2 6.9 9.2s3.4-9.2 6.9-9.2 3.4 9.2 6.9 9.2"
            fill="none"
            stroke="#fafdff"
            strokeWidth="2.5"
            strokeLinecap="round"
          />
          <path
            d="M10.4 20.6c2.2 0 2.2-9.2 4.5-9.2s2.2 9.2 4.5 9.2"
            fill="none"
            stroke="#479dff"
            strokeOpacity="0.75"
            strokeWidth="1.4"
            strokeLinecap="round"
          />
          <circle cx="24.4" cy="8.2" r="3.1" fill="#479dff" />
        </svg>
      </span>
      <span className="wordmark__text">
        WEAVE<span className="wordmark__dot">.</span>
      </span>
    </a>
  );
}

/* -------------------------------------------------------------------------- */
/* Legacy aliases / composites                                                 */
/* -------------------------------------------------------------------------- */

// Old names remain as aliases so external imports keep compiling.
export const ClayCloud = WovenPuff;
export const ClayCloudSmile = WovenKnotBuddy;
export const ClayBlob = WrappedYarnBead;
export const PaperPlane = FlyingShuttle;
export const ClayEnvelope = PatternSwatchCard;
export const ClayStar = StitchMark;

/** Large shuttle alias — same clay character, usable at any size. */
export function LoomShuttle({ className, width = 220 }: { className?: string; width?: number }) {
  return <FlyingShuttle className={className} width={width} />;
}

export function HeroArt() {
  return (
    <div className="hero-art-legacy" aria-hidden="true">
      <WovenPuff width={180} />
      <ClayMascot width={190} />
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
