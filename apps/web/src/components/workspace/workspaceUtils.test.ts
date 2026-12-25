import { describe, expect, it } from "vitest";

import type { LoomState } from "../../types";
import { readPromptFromLocation, traceStatusLabel } from "./workspaceUtils";

describe("readPromptFromLocation", () => {
  it("reads an encoded prompt from the hash query", () => {
    expect(readPromptFromLocation("#/studio?prompt=Design%20a%20navy%20scarf", "")).toBe(
      "Design a navy scarf",
    );
  });

  it("reads the hash prompt alongside other params", () => {
    expect(readPromptFromLocation("#/studio?demo=1&prompt=plain+weave", "")).toBe("plain weave");
  });

  it("falls back to the page query string", () => {
    expect(readPromptFromLocation("#/studio", "?prompt=from%20search")).toBe("from search");
  });

  it("prefers the hash prompt over the page query string", () => {
    expect(readPromptFromLocation("#/studio?prompt=hash", "?prompt=search")).toBe("hash");
  });

  it("returns empty when no prompt is present", () => {
    expect(readPromptFromLocation("#/studio", "")).toBe("");
    expect(readPromptFromLocation("", "")).toBe("");
    expect(readPromptFromLocation("#/studio?prompt=", "")).toBe("");
  });
});

describe("traceStatusLabel", () => {
  it("describes an absent state", () => {
    expect(traceStatusLabel(null)).toBe("no state");
  });

  it("summarises phase, pick and committed rows", () => {
    const state = {
      phase: "weaving",
      current_pick: 2,
      total_picks: 8,
      committed_row_count: 3,
    } as unknown as LoomState;
    expect(traceStatusLabel(state)).toBe("weaving · pick 3 / 8 · committed 3");
  });

  it("uses a dash when total picks are unknown", () => {
    const state = {
      phase: "idle",
      current_pick: 0,
      total_picks: 0,
      committed_row_count: 0,
    } as unknown as LoomState;
    expect(traceStatusLabel(state)).toBe("idle · pick – / – · committed 0");
  });
});
