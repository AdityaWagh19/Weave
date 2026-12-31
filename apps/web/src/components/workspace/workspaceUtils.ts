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

/** Whether the current URL asks the studio to start a run once (`start=1`). */
export function readStartFromLocation(hash: string, search: string): boolean {
  const rawHash = hash.startsWith("#") ? hash.slice(1) : hash;
  const queryIndex = rawHash.indexOf("?");
  if (queryIndex >= 0) {
    const fromHash = new URLSearchParams(rawHash.slice(queryIndex + 1)).get("start");
    if (fromHash !== null) return fromHash === "1";
  }
  const rawSearch = search.startsWith("?") ? search.slice(1) : search;
  return new URLSearchParams(rawSearch).get("start") === "1";
}

/** Browser wrapper around {@link readStartFromLocation}; safe in SSR/tests. */
export function initialStartFromLocation(): boolean {
  if (typeof window === "undefined") return false;
  try {
    return readStartFromLocation(window.location.hash || "", window.location.search || "");
  } catch {
    return false;
  }
}

/**
 * Remove `start` from the hash and page query while keeping the rest of the
 * current URL (including any `prompt`) intact.
 */
export function stripStartFromLocation(): void {
  if (typeof window === "undefined") return;
  try {
    const hash = window.location.hash || "";
    const rawHash = hash.startsWith("#") ? hash.slice(1) : hash;
    const queryIndex = rawHash.indexOf("?");
    let nextHash = hash;
    if (queryIndex >= 0) {
      const pathPart = rawHash.slice(0, queryIndex) || "/";
      const params = new URLSearchParams(rawHash.slice(queryIndex + 1));
      params.delete("start");
      const query = params.toString();
      nextHash = `#${pathPart}${query ? `?${query}` : ""}`;
    }
    const search = new URLSearchParams(window.location.search || "");
    search.delete("start");
    const queryString = search.toString();
    const url = `${window.location.pathname}${queryString ? `?${queryString}` : ""}${nextHash}`;
    window.history.replaceState(null, "", url);
  } catch {
    /* ignore */
  }
}

/** Plain summary of a reconstructed simulation position. */
export function traceStatusLabel(state: LoomState | null): string {
  if (!state) return "Pick 0";
  const total = Number(state.total_picks) || 0;
  const pick = Math.min(total || Number.MAX_SAFE_INTEGER, (Number(state.current_pick) || 0) + 1);
  return `Pick ${total > 0 ? pick : "–"} of ${total || "–"}`;
}
