import { describe, expect, it } from "vitest";

import {
  DEMO_ENTRIES,
  SHOWCASE_DEMO_ENTRIES,
  STUDIO_EXAMPLES,
  demoEntryByDesignId,
  demoEntryByKey,
} from "./demoMeta";
import { SHOWCASE_STRUCTURES, STRUCTURE_PROMPTS, studioPromptHref } from "../components/landing/structures";

describe("demo metadata", () => {
  it("keeps 8 samples for direct routes with unique keys and design ids", () => {
    expect(DEMO_ENTRIES).toHaveLength(8);
    expect(new Set(DEMO_ENTRIES.map((entry) => entry.key)).size).toBe(8);
    expect(new Set(DEMO_ENTRIES.map((entry) => entry.designId)).size).toBe(8);
    expect(new Set(DEMO_ENTRIES.map((entry) => entry.kind))).toEqual(
      new Set(["complete", "needs-detail", "unsupported", "invalid"]),
    );
  });

  it("shows only the four complete showcase samples in the curated picker and gallery", () => {
    expect(SHOWCASE_DEMO_ENTRIES.map((entry) => entry.key)).toEqual([
      "scarf",
      "cushion",
      "throw",
      "placemat",
    ]);
    expect(SHOWCASE_DEMO_ENTRIES.every((entry) => entry.kind === "complete")).toBe(true);
  });

  it("gives every sample a name, meta line, summary and US-spelled prompt", () => {
    for (const entry of DEMO_ENTRIES) {
      expect(entry.name.trim()).not.toBe("");
      expect(entry.meta.trim()).not.toBe("");
      expect(entry.summary.trim()).not.toBe("");
      expect(entry.prompt.trim().length).toBeGreaterThan(3);
      expect(entry.prompt).not.toMatch(/colours?/i);
    }
  });

  it("looks samples up by key and by design id", () => {
    expect(demoEntryByKey("scarf")?.designId).toBe("dsg_demo_scarf");
    expect(demoEntryByDesignId("dsg_demo_clarify")?.key).toBe("clarify");
    expect(demoEntryByKey("missing")).toBeUndefined();
  });

  it("wires every sample into the studio example tiles", () => {
    expect(STUDIO_EXAMPLES).toHaveLength(8);
    for (const entry of DEMO_ENTRIES) {
      expect(STUDIO_EXAMPLES.some((example) => example.prompt === entry.prompt)).toBe(true);
    }
  });
});

describe("landing structure prompts", () => {
  it("use US spelling and start the studio in one click", () => {
    for (const prompt of Object.values(STRUCTURE_PROMPTS)) {
      expect(prompt).not.toMatch(/colours?/i);
      const href = studioPromptHref(prompt);
      expect(href.startsWith("#/studio?prompt=")).toBe(true);
      expect(href.endsWith("&start=1")).toBe(true);
    }
  });

  it("covers all nine showcase structures", () => {
    expect(SHOWCASE_STRUCTURES).toHaveLength(9);
    for (const structure of SHOWCASE_STRUCTURES) {
      expect(structure.prompt.trim().length).toBeGreaterThan(3);
      expect(structure.hint.trim().length).toBeGreaterThan(0);
    }
  });
});
