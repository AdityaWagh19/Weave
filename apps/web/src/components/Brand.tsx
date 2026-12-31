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
export { ClayLoom } from "./clay/ClayLoom";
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
      aria-label="WEAVE home"
    >
      <img
        className="wordmark__logo"
        src="/brand/weave-lockup.png"
        alt=""
        width={1492}
        height={610}
        draggable={false}
      />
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
