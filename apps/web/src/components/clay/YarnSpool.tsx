import { ClayImage } from "./ClayImage";

/**
 * Bobbin the yarn spool, now in peach and lavender clay versions.
 * Older palette names are kept for API compatibility and fall back to peach.
 */
export function YarnSpool({
  className,
  width = 120,
  palette = "peach",
}: {
  className?: string;
  width?: number;
  palette?: "mint" | "lavender" | "peach" | "solar";
}) {
  const sprite = palette === "lavender" ? "yarn-spool-lavender" : "yarn-spool-peach";
  return <ClayImage sprite={sprite} className={className} width={width} />;
}
