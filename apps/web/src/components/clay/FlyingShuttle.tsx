import { ClayImage } from "./ClayImage";

/**
 * A round little boat shuttle with blue weft thread trailing behind.
 */
export function FlyingShuttle({ className, width = 96 }: { className?: string; width?: number }) {
  return <ClayImage sprite="flying-shuttle" className={className} width={width} />;
}
