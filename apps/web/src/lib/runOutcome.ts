import type { DesignRun } from "../types";
import { normalizeValidation } from "./findings";
import { isRecord } from "./matrix";

export type RunOutcome = "complete" | "needs-detail" | "unsupported" | "invalid" | "error";

export type ResultTab = "cloth" | "draft" | "checks" | "details";

export interface RunOutcomeInfo {
  outcome: RunOutcome;
  hasFindings: boolean;
  findingCount: number;
  /** Clarify or unsupported outcomes replace the tabs with one panel. */
  isOutcomePanel: boolean;
  /** Checks is shown as a tab only when there is something to report. */
  showChecksTab: boolean;
}

function stringList(value: unknown): unknown[] {
  return Array.isArray(value) ? value : [];
}

/**
 * Classify a run from its own status, validation report and clarification /
 * unsupported lists. This is the single source of truth for the workspace
 * tabs, alerts and outcome panels.
 */
export function classifyRunOutcome(run: DesignRun | null | undefined): RunOutcomeInfo {
  if (!run) {
    return {
      outcome: "complete",
      hasFindings: false,
      findingCount: 0,
      isOutcomePanel: false,
      showChecksTab: false,
    };
  }

  const status = (run.status ?? "").toLowerCase();
  const spec = isRecord(run.design_spec) ? run.design_spec : null;
  const clarifications = stringList(run.clarifications);
  const specClarifications = spec ? stringList(spec.clarifications) : [];
  const hasClarifications = clarifications.length > 0 || specClarifications.length > 0;

  const unsupported = stringList(run.unsupported);
  const specUnsupported = spec ? stringList(spec.unsupported) : [];
  const hasUnsupported = unsupported.length > 0 || specUnsupported.length > 0;

  const validation = normalizeValidation(run.validation);
  const errorFindings = Array.isArray(run.error?.findings) ? run.error!.findings : [];
  const findingCount = validation.present ? validation.findings.length : errorFindings.length;
  const hasFindings = findingCount > 0;
  const validationInvalid = validation.statusKind === "invalid";

  let outcome: RunOutcome = "complete";
  if (status === "clarify" || (hasClarifications && !run.pattern)) {
    outcome = "needs-detail";
  } else if (status === "unsupported" || (hasUnsupported && !run.pattern)) {
    outcome = "unsupported";
  } else if (validationInvalid || status === "failed") {
    outcome = hasFindings ? "invalid" : "error";
  } else if (!run.ok && run.error && !hasFindings) {
    outcome = "error";
  }

  const isOutcomePanel = outcome === "needs-detail" || outcome === "unsupported";
  const isFailure = outcome === "invalid" || outcome === "error";

  return {
    outcome,
    hasFindings,
    findingCount,
    isOutcomePanel,
    showChecksTab: outcome !== "error" && (hasFindings || validationInvalid),
  };
}

/** Which primary tab opens first for a given run outcome. */
export function initialResultTab(info: RunOutcomeInfo): ResultTab {
  if (info.outcome === "invalid" || info.outcome === "error") return info.hasFindings ? "checks" : "details";
  return "cloth";
}
