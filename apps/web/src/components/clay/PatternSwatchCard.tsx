import { ClayImage } from "./ClayImage";

/**
 * Interlocking blue and peach woven loops from the supplied icon set.
 * (Still exported as PatternSwatchCard for the landing hero prop.)
 */
export function PatternSwatchCard({ className, width = 116 }: { className?: string; width?: number }) {
  return <ClayImage sprite="woven-loop" className={className} width={width} />;
}
