import { ClayImage } from "./ClayImage";

/**
 * A plump hand-wound yarn bead on a little wooden base.
 * The replacement set includes iris and sky; older palette names fall back to iris.
 */
export function WrappedYarnBead({
  className,
  width = 90,
  palette = "iris",
}: {
  className?: string;
  width?: number;
  palette?: "peach" | "sky" | "solar" | "iris" | "lavender" | "mint";
}) {
  const sprite = palette === "sky" ? "wrapped-yarn-bead-sky" : "wrapped-yarn-bead-iris";
  return <ClayImage sprite={sprite} className={className} width={width} />;
}
