import { designDisplayName } from "./designDisplayName";
import type { Design } from "../types";

export const DESIGN_SHELF_LIMIT = 6;

function designTime(design: Design): number {
  const raw = design.updated_at ?? design.created_at;
  if (!raw) return 0;
  const parsed = Date.parse(raw);
  return Number.isFinite(parsed) ? parsed : 0;
}

/**
 * Pick the few finished designs worth showing on the shelf: completed runs
 * only, newest first, one row per human-friendly name, capped at six.
 */
export function curateDesigns(designs: Design[], limit = DESIGN_SHELF_LIMIT): Design[] {
  const seen = new Set<string>();
  const result: Design[] = [];
  const ordered = designs
    .filter((design) => design.latest_status === "ok")
    .slice()
    .sort((a, b) => designTime(b) - designTime(a));

  for (const design of ordered) {
    const label = designDisplayName({
      name: design.display_name ?? design.name,
      fallback: "Untitled design",
    })
      .trim()
      .toLowerCase();
    if (!label || seen.has(label)) continue;
    seen.add(label);
    result.push(design);
    if (result.length >= limit) break;
  }
  return result;
}
