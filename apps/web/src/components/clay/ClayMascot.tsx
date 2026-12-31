import { ClayImage } from "./ClayImage";

/**
 * Loomi — the WEAVE mascot.
 *
 * `wave` is the yarn spool waving hello; `cheer` throws both arms up.
 * Both variants come from the supplied kawaii clay icon set.
 */
export function ClayMascot({
  className,
  width = 220,
  mood = "wave",
}: {
  className?: string;
  width?: number;
  mood?: "wave" | "cheer";
}) {
  return (
    <ClayImage
      sprite={mood === "cheer" ? "clay-mascot-cheer" : "clay-mascot-wave"}
      className={className}
      width={width}
    />
  );
}
