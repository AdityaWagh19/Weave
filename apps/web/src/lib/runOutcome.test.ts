import { describe, expect, it } from "vitest";

import type { DesignRun } from "../types";
import { classifyRunOutcome, initialResultTab } from "./runOutcome";

function run(overrides: Partial<DesignRun>): DesignRun {
  return {
    design_id: "dsg_test",
    status: "ok",
    ok: true,
    ...overrides,
  } as DesignRun;
}

describe("classifyRunOutcome", () => {
  it("classifies a clean run as complete with no Checks tab", () => {
    const info = classifyRunOutcome(
      run({
        validation: {
          status: "valid",
          findings: [],
          summary: { total: 0, errors: 0, warnings: 0 },
        } as unknown as DesignRun["validation"],
      }),
    );
    expect(info.outcome).toBe("complete");
    expect(info.hasFindings).toBe(false);
    expect(info.showChecksTab).toBe(false);
    expect(info.isOutcomePanel).toBe(false);
    expect(initialResultTab(info)).toBe("cloth");
  });

  it("classifies a validation failure with findings as invalid and opens Checks", () => {
    const info = classifyRunOutcome(
      run({
        status: "failed",
        ok: false,
        error: {
          code: "SESSION_REALIZATION_FAILED",
          message: "creative realization did not complete the draft/simulation pipeline",
          findings: [
            { id: "VAL-CON-001", message: "first" },
            { id: "VAL-SYM-002", message: "second" },
          ],
        } as unknown as DesignRun["error"],
        validation: {
          status: "invalid",
          findings: [
            { id: "VAL-CON-001", message: "first" },
            { id: "VAL-SYM-002", message: "second" },
          ],
          summary: { total: 2, errors: 2, warnings: 0 },
        } as unknown as DesignRun["validation"],
      }),
    );
    expect(info.outcome).toBe("invalid");
    expect(info.hasFindings).toBe(true);
    expect(info.findingCount).toBe(2);
    expect(info.showChecksTab).toBe(true);
    expect(initialResultTab(info)).toBe("checks");
  });

  it("classifies a failed run with no findings as a friendly error", () => {
    const info = classifyRunOutcome(
      run({
        status: "failed",
        ok: false,
        error: {
          code: "SESSION_REALIZATION_FAILED",
          message: "pipeline failed",
          findings: [],
        } as unknown as DesignRun["error"],
      }),
    );
    expect(info.outcome).toBe("error");
    expect(info.showChecksTab).toBe(false);
    expect(initialResultTab(info)).toBe("details");
  });

  it("shows a single outcome panel for a vague brief", () => {
    const info = classifyRunOutcome(
      run({
        status: "clarify",
        ok: false,
        clarifications: [
          { question: "Which structure would you like to weave?", candidates: ["plain", "twill"] },
        ],
      }),
    );
    expect(info.outcome).toBe("needs-detail");
    expect(info.isOutcomePanel).toBe(true);
    expect(info.showChecksTab).toBe(false);
  });

  it("shows a single outcome panel for an unsupported structure", () => {
    const info = classifyRunOutcome(
      run({
        status: "unsupported",
        ok: false,
        unsupported: [{ item: "waffle", supported: ["plain", "twill"] }],
      }),
    );
    expect(info.outcome).toBe("unsupported");
    expect(info.isOutcomePanel).toBe(true);
    expect(info.showChecksTab).toBe(false);
  });

  it("falls back safely for a missing run", () => {
    const info = classifyRunOutcome(null);
    expect(info.outcome).toBe("complete");
    expect(info.findingCount).toBe(0);
    expect(info.showChecksTab).toBe(false);
  });
});
