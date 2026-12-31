import { describe, expect, it } from "vitest";

import runs from "../demo/data/runs.json";
import type { DesignRun } from "../types";
import { normalizeValidation } from "./findings";
import { buildMatrixData, normalizeDraft } from "./matrix";

const fixtures = runs as unknown as Record<string, DesignRun>;

describe("frozen deterministic demo fixtures", () => {
  it("normalizes matrix, draft and validation structures for every ok fixture", () => {
    const okKeys = [
      "dsg_demo_scarf",
      "dsg_demo_cushion",
      "dsg_demo_throw",
      "dsg_demo_apron",
      "dsg_demo_placemat",
    ];
    for (const key of okKeys) {
      const run = fixtures[key];
      expect(run, key).toBeTruthy();
      const matrix = buildMatrixData(run);
      expect(matrix, `${key} matrix`).not.toBeNull();
      expect(matrix?.rows).toBeGreaterThan(0);
      expect(matrix?.columns).toBeGreaterThan(0);
      expect(matrix?.cells).toHaveLength(matrix?.rows ?? 0);
      const draft = normalizeDraft(run, matrix);
      expect(draft.threading?.length, `${key} threading`).toBeGreaterThan(0);
      expect(draft.liftPlan.size, `${key} lift plan`).toBeGreaterThan(0);
      expect(draft.tieUp.present, `${key} tie-up`).toBe(true);
      expect(draft.tieUp.byTreadle.size, `${key} tie-up rows`).toBeGreaterThan(0);
      const validation = normalizeValidation(run.validation);
      expect(validation.statusKind).toMatch(/valid/i);
    }
  });

  it("preserves coordinate-level findings for the invalid symmetry fixture", () => {
    const run = fixtures["dsg_demo_invalid_symmetry"];
    const validation = normalizeValidation(run.validation);
    expect(validation.statusKind).toBe("invalid");
    expect(validation.findings).toHaveLength(1);
    const merged = validation.findings[0];
    expect(merged?.ruleId).toBe("VAL-CON-001");
    expect(merged?.ruleIds).toEqual(["VAL-CON-001", "VAL-SYM-002"]);
    expect(merged?.message).toContain("Requested symmetry 'vertical' is incompatible");
    expect(merged?.message).toContain("Matrix does not satisfy vertical symmetry");
    expect(merged?.coordinates.length).toBe(16);
    expect(validation.counts.total).toBe(1);
  });

  it("contains unsupported and clarification fixtures with no matrix output", () => {
    for (const key of ["dsg_demo_unsupported_waffle", "dsg_demo_clarify"]) {
      const run = fixtures[key];
      expect(run, key).toBeTruthy();
      expect(buildMatrixData(run), key).toBeNull();
      expect(run.pattern).toBeNull();
      expect(run.draft).toBeNull();
    }
  });
});
