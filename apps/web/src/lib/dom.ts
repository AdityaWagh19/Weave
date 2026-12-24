import { prefersReducedMotion } from "./hooks";

/** Scroll to a workspace section without touching the hash router. */
export function scrollToId(id: string, focus = true): void {
  if (typeof document === "undefined") return;
  const target = document.getElementById(id);
  if (!target) return;
  try {
    target.scrollIntoView({ behavior: prefersReducedMotion() ? "auto" : "smooth", block: "start" });
  } catch {
    target.scrollIntoView();
  }
  if (focus) {
    if (!target.hasAttribute("tabindex")) target.setAttribute("tabindex", "-1");
    try {
      target.focus({ preventScroll: true });
    } catch {
      target.focus();
    }
  }
}
