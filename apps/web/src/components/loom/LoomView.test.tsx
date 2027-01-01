import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";

import runs from "../../demo/data/runs.json";
import type { DesignRun } from "../../types";
import { buildLoomModel } from "./loomModel";
import { LoomView } from "./LoomView";
import { buildMatrixData, normalizeDraft, normalizeFinalMatrix } from "../../lib/matrix";

function demoRun(): DesignRun {
  const fixture = runs as unknown as Record<string, DesignRun>;
  const run = fixture["dsg_demo_scarf"];
  if (!run) throw new Error("scarf demo fixture missing");
  return run;
}

describe("loom view without WebGL", () => {
  it("renders the accessible SVG/text fallback and keeps authoritative status", () => {
    const run = demoRun();
    const matrix = buildMatrixData(run);
    const draft = normalizeDraft(run, matrix);
    const simulation = run.simulation;
    const model = buildLoomModel({
      matrix,
      draft,
      state: simulation?.state ?? null,
      events: simulation?.events ?? [],
      runStatus: simulation?.status ?? null,
      finalMatrix: normalizeFinalMatrix(simulation?.final_matrix),
      matches: simulation?.matches ?? null,
      ok: simulation?.ok ?? null,
    });

    const html = renderToStaticMarkup(
      <LoomView
        model={model}
        matrix={matrix}
        rows={matrix?.rows ?? 0}
        columns={matrix?.columns ?? 0}
        reducedMotion
        runStatus={simulation?.status ?? null}
      />,
    );

    expect(html).toContain('data-renderer="fallback"');
    expect(html).toContain('data-testid="loom-fallback"');
    expect(html).toContain("Schematic of a dobby loom");
    expect(html).toContain("Pick");
  });
});

describe("loom model pick display", () => {
  it("counts committed picks during active phases so Step advances by one", () => {
    const run = demoRun();
    const matrix = buildMatrixData(run);
    const draft = normalizeDraft(run, matrix);
    const state = {
      ...(run.simulation?.state ?? {}),
      phase: "shedding",
      current_pick: 2,
      committed_row_count: 2,
      total_picks: 12,
    };
    const model = buildLoomModel({
      matrix,
      draft,
      state,
      events: run.simulation?.events ?? [],
      runStatus: "running",
      finalMatrix: null,
      matches: null,
    });
    expect(model.pickDisplay).toBe(2);
    expect(model.committedCount).toBe(2);
  });

  it("shows full progress when the run is completed", () => {
    const run = demoRun();
    const matrix = buildMatrixData(run);
    const draft = normalizeDraft(run, matrix);
    const model = buildLoomModel({
      matrix,
      draft,
      state: run.simulation?.state ?? null,
      events: run.simulation?.events ?? [],
      runStatus: run.simulation?.status ?? null,
      finalMatrix: normalizeFinalMatrix(run.simulation?.final_matrix),
      matches: run.simulation?.matches ?? null,
      ok: run.simulation?.ok ?? null,
    });
    expect(model.pickDisplay).toBe(model.totalPicks);
  });
});
