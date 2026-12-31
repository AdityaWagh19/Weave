import { afterEach, describe, expect, it, vi } from "vitest";

import type { LoomState } from "../../types";
import {
  initialStartFromLocation,
  readPromptFromLocation,
  readStartFromLocation,
  stripStartFromLocation,
  traceStatusLabel,
} from "./workspaceUtils";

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

function fakeBrowserWindow(initialUrl: string) {
  let url = new URL(initialUrl);
  return {
    get location() {
      return {
        hash: url.hash,
        search: url.search,
        pathname: url.pathname,
        href: url.href,
      };
    },
    history: {
      replaceState(_state: unknown, _title: string, next?: string | URL | null) {
        if (next != null) url = new URL(String(next), url);
      },
    },
  };
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("start query helpers", () => {
  it("reads start=1 from the hash query", () => {
    expect(readStartFromLocation("#/studio?prompt=plain&start=1", "")).toBe(true);
    expect(readStartFromLocation("#/studio?prompt=plain&start=0", "")).toBe(false);
    expect(readStartFromLocation("#/studio?prompt=plain", "")).toBe(false);
  });

  it("also reads start=1 from the page query string", () => {
    expect(readStartFromLocation("#/studio", "?start=1")).toBe(true);
  });

  it("reads start=1 from the browser location", () => {
    vi.stubGlobal("window", fakeBrowserWindow("http://localhost/#/studio?prompt=plain&start=1"));
    expect(initialStartFromLocation()).toBe(true);
    vi.stubGlobal("window", fakeBrowserWindow("http://localhost/#/studio?prompt=plain"));
    expect(initialStartFromLocation()).toBe(false);
  });

  it("strips only the start flag and keeps the prompt", () => {
    const fake = fakeBrowserWindow("http://localhost/#/studio?prompt=navy%20scarf&start=1");
    vi.stubGlobal("window", fake);
    stripStartFromLocation();
    const hash = fake.location.hash;
    expect(hash.startsWith("#/studio?")).toBe(true);
    expect(hash).not.toContain("start=");
    expect(readPromptFromLocation(hash, fake.location.search)).toBe("navy scarf");
  });
});

describe("traceStatusLabel", () => {
  it("starts at pick zero when there is no state", () => {
    expect(traceStatusLabel(null)).toBe("Pick 0");
  });

  it("shows the current pick out of the total", () => {
    const state = {
      phase: "weaving",
      current_pick: 2,
      total_picks: 8,
      committed_row_count: 3,
    } as unknown as LoomState;
    expect(traceStatusLabel(state)).toBe("Pick 3 of 8");
  });

  it("uses a dash when total picks are unknown", () => {
    const state = {
      phase: "idle",
      current_pick: 0,
      total_picks: 0,
      committed_row_count: 0,
    } as unknown as LoomState;
    expect(traceStatusLabel(state)).toBe("Pick – of –");
  });
});
