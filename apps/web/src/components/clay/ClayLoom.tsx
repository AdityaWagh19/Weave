import { ClayImage } from "./ClayImage";

/**
 * Loomi at the loom — the little wooden loom weaving blue-and-cream cloth.
 * Used as the landing hero centerpiece.
 */
export function ClayLoom({ className, width = 220 }: { className?: string; width?: number }) {
  return <ClayImage sprite="clay-loom" className={className} width={width} />;
}
