import { useId } from "react";

/** Collision-free SVG id helper so gradients/clips can repeat on one page. */
export function useSvgId(prefix: string): string {
  return `${prefix}-${useId().replace(/[^a-zA-Z0-9]/g, "")}`;
}
