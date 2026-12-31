import { ClayImage } from "./ClayImage";

export type KnotPalette = "peach" | "lavender" | "solar" | "mint" | "iris";

const SPRITES: Record<KnotPalette, string> = {
  iris: "woven-knot-iris",
  peach: "woven-knot-peach",
  lavender: "woven-knot-lavender",
  solar: "woven-knot-solar",
  // The replacement sheet has four knot colours; mint falls back to iris.
  mint: "woven-knot-iris",
};

/**
 * A squishy woven yarn knot buddy from the new clay icon set.
 */
export function WovenKnotBuddy({
  className,
  width = 76,
  palette = "peach",
}: {
  className?: string;
  width?: number;
  palette?: KnotPalette;
}) {
  return (
    <ClayImage
      sprite={SPRITES[palette] ?? SPRITES.peach}
      className={className}
      width={width}
    />
  );
}
