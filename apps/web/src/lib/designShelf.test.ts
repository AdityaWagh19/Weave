import { describe, expect, it } from "vitest";

import type { Design } from "../types";
import { curateDesigns } from "./designShelf";

function design(id: string, name: string, status: string | null, updated: string): Design {
  return {
    id,
    name,
    display_name: name,
    latest_status: status,
    updated_at: updated,
    created_at: updated,
  };
}

describe("curateDesigns", () => {
  it("keeps only completed designs, newest first, unique names, capped at six", () => {
    const list = [
      design("d1", "Scarf A", "ok", "2027-01-01T10:00:00Z"),
      design("d2", "Scarf A", "ok", "2027-01-01T11:00:00Z"),
      design("d3", "Failed weave", "invalid", "2027-01-01T12:00:00Z"),
      design("d4", "Needs answers", "clarify", "2027-01-01T12:00:00Z"),
      design("d5", "No status", null, "2027-01-01T12:00:00Z"),
      design("d6", "Cushion", "ok", "2027-01-01T09:00:00Z"),
      design("d7", "Throw", "ok", "2027-01-01T08:00:00Z"),
      design("d8", "Placemat", "ok", "2027-01-01T07:00:00Z"),
      design("d9", "Runner", "ok", "2027-01-01T06:00:00Z"),
      design("d10", "Blanket", "ok", "2027-01-01T05:00:00Z"),
      design("d11", "Towel", "ok", "2027-01-01T04:00:00Z"),
    ];
    const curated = curateDesigns(list);
    expect(curated.map((item) => item.id)).toEqual(["d2", "d6", "d7", "d8", "d9", "d10"]);
    expect(new Set(curated.map((item) => item.display_name)).size).toBe(6);
  });
});
