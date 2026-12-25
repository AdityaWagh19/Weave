import type { LoomState } from "../../types";

/**
 * Read an initial prompt from a studio URL: `#/studio?prompt=<encoded>` or
 * `?prompt=<encoded>` on the page query string. The hash value wins.
 */
export function readPromptFromLocation(hash: string, search: string): string {
  const rawHash = hash.startsWith("#") ? hash.slice(1) : hash;
  const queryIndex = rawHash.indexOf("?");
  if (queryIndex >= 0) {
    const fromHash = new URLSearchParams(rawHash.slice(queryIndex + 1)).get("prompt");
    if (fromHash && fromHash.trim().length > 0) return fromHash;
  }
  const rawSearch = search.startsWith("?") ? search.slice(1) : search;
  const fromSearch = new URLSearchParams(rawSearch).get("prompt");
  return fromSearch ?? "";
}

/** Browser wrapper around {@link readPromptFromLocation}; safe in SSR/tests. */
export function initialPromptFromLocation(): string {
  if (typeof window === "undefined") return "";
  try {
    return readPromptFromLocation(window.location.hash || "", window.location.search || "");
  } catch {
    return "";
  }
}

/** Human-readable summary of a reconstructed demo-trace state. */
export function traceStatusLabel(state: LoomState | null): string {
  if (!state) return "no state";
  const phase = String(state.phase ?? "idle");
  const total = Number(state.total_picks) || 0;
  const pick = Math.min(total || Number.MAX_SAFE_INTEGER, (Number(state.current_pick) || 0) + 1);
  return `${phase} · pick ${total > 0 ? pick : "–"} / ${total || "–"} · committed ${Number(state.committed_row_count) || 0}`;
}
