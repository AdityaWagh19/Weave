import { ClayImage } from "./ClayImage";

const SPRITES = {
  iris: "stitch-mark-iris",
  peach: "stitch-mark-peach",
  solar: "stitch-mark-solar",
  lavender: "stitch-mark-lavender",
  mint: "stitch-mark-mint",
} as const;

/**
 * A plump clay cross-stitch with a loose thread tail, in five thread colours.
 */
export function StitchMark({
  className,
  width = 26,
  tone = "iris",
}: {
  className?: string;
  width?: number;
  tone?: "iris" | "peach" | "solar" | "lavender" | "mint";
}) {
  return <ClayImage sprite={SPRITES[tone] ?? SPRITES.iris} className={className} width={width} />;
}
