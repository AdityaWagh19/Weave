import { ClayImage } from "./ClayImage";

/**
 * A little woven blue-and-cream cloth tile used as the inline clay glyph
 * inside the landing headline.
 */
export function ClayWeaveTile({ className, size = 58 }: { className?: string; size?: number }) {
  return <ClayImage sprite="clay-weave-tile" className={className} width={size} />;
}
