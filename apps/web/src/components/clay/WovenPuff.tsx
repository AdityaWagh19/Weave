import { ClayImage } from "./ClayImage";

/**
 * A drifting roving puff cloud from the supplied clay icon set.
 */
export function WovenPuff({
  className,
  width = 160,
  tone = "white",
}: {
  className?: string;
  width?: number;
  tone?: "white" | "blue";
}) {
  void tone;
  return <ClayImage sprite="woven-puff" className={className} width={width} />;
}
