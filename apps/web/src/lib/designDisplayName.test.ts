import { describe, expect, it } from "vitest";

import { designDisplayName } from "./designDisplayName";

describe("designDisplayName", () => {
  it("keeps a curated, human sample name", () => {
    expect(designDisplayName({ name: "Navy & cream twill scarf" })).toBe("Navy & cream twill scarf");
  });

  it("builds product and structure from the design spec", () => {
    expect(
      designDisplayName({
        prompt: "Design a scarf in 2/2 twill 8x8, colors navy and cream.",
        designSpec: { structure: "twill", variant: "2/2", application: { product: "scarf" } },
      }),
    ).toBe("Scarf · 2/2 twill");
  });

  it("calls plain weave by its full name even when the variant repeats the structure", () => {
    expect(
      designDisplayName({
        prompt: "Design a placemat in plain weave 8x8, colors beige and brown.",
        designSpec: { structure: "plain", variant: "plain", application: { product: "placemat" } },
      }),
    ).toBe("Placemat · Plain weave");
  });

  it("does not repeat a structure the product already names", () => {
    expect(
      designDisplayName({
        designSpec: { structure: "plain", application: { product: "plain weave cloth" } },
      }),
    ).toBe("Plain weave cloth");
  });

  it("uses the spec even when a prompt-like name was stored", () => {
    expect(
      designDisplayName({
        name: "Design a throw in 2/2 twill 16x16, colors rust and cream.",
        designSpec: { structure: "twill", variant: "2/2", application: { product: "throw" } },
      }),
    ).toBe("Throw · 2/2 twill");
  });

  it("never returns a structure-only fragment when the spec has no product", () => {
    expect(
      designDisplayName({
        prompt: "A cotton 2/2 twill, 8 by 8, with max float warp 2 crossings.",
        designSpec: { structure: "twill", variant: "2/2" },
        status: "failed",
      }),
    ).toBe("Needs changes");
  });

  it("cleans a prompt-like name that has no spec", () => {
    expect(designDisplayName({ name: "Design a scarf in plain weave, navy and cream." })).not.toMatch(
      /^Design a/i,
    );
    expect(designDisplayName({ name: "Design a scarf in plain weave 4x4." })).toBe(
      "Scarf · Plain weave",
    );
  });

  it("uses plain fallbacks for clarify, unsupported and failed outcomes", () => {
    expect(designDisplayName({ prompt: "Make me something nice.", status: "clarify" })).toBe(
      "Details needed",
    );
    expect(
      designDisplayName({ prompt: "Weave a soft table cloth in a warm color.", status: "clarify" }),
    ).toBe("Soft table cloth");
    expect(
      designDisplayName({
        prompt: "Weave a waffle weave bath towel in cream cotton.",
        status: "unsupported",
      }),
    ).toBe("Waffle weave bath towel");
    expect(
      designDisplayName({ prompt: "Make me something nice.", status: "unsupported" }),
    ).toBe("Unsupported brief");
    expect(designDisplayName({ name: "Design a very long...", fallback: "Untitled design" })).toBe(
      "Untitled design",
    );
  });

  it("does not echo a long prompt into the title", () => {
    const output = designDisplayName({
      prompt:
        "Make a very long woven wall hanging for the studio window with hand dyed indigo cotton and a braided fringe finish",
    });
    expect(output).toBe("Untitled design");
    expect(output.length).toBeLessThanOrEqual(53);
  });

  it("accepts a plain string and falls back when empty", () => {
    expect(designDisplayName("Navy scarf")).toBe("Navy scarf");
    expect(designDisplayName({ prompt: "", name: "", fallback: "Untitled design" })).toBe(
      "Untitled design",
    );
  });
});
