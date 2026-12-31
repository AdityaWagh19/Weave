import clsx from "clsx";

/**
 * Raster illustration asset from /public/illustrations.
 *
 * Every sprite is a 1024 x 1024 transparent image with the artwork centered in
 * an 840 x 840 safe box, so component props keep their existing meaning:
 * `width` sets the layout box and the image keeps its square aspect ratio.
 * The site serves WebP copies of docs/assets/spritesheet/sprites/*.png.
 */
export function ClayImage({
  sprite,
  className,
  width,
  height,
  alt = "",
}: {
  sprite: string;
  className?: string;
  width?: number;
  height?: number;
  alt?: string;
}) {
  const w = width ?? 120;
  const h = height ?? w;
  return (
    <img
      className={clsx("clay-asset", className)}
      src={`/illustrations/${sprite}.webp`}
      width={w}
      height={h}
      alt={alt}
      aria-hidden={alt ? undefined : true}
      draggable={false}
      decoding="async"
    />
  );
}
