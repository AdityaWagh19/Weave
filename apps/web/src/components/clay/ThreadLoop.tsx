import { ClayImage } from "./ClayImage";

/**
 * A sewing needle with a big blue yarn loop threaded through its eye.
 * (Exported as ThreadLoop for legacy imports.)
 */
export function ThreadLoop({ className, width = 150 }: { className?: string; width?: number }) {
  return <ClayImage sprite="thread-loop" className={className} width={width} />;
}
