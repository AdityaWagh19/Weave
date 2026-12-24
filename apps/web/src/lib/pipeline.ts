import type { DesignRun } from "../types";
import { isRecord, toFiniteInt } from "./matrix";

export type StageKey =
  | "interpret"
  | "compile"
  | "pattern"
  | "validation"
  | "draft"
  | "simulation"
  | "preview";

export type StageState =
  | "done"
  | "warning"
  | "attention"
  | "failed"
  | "inconclusive"
  | "limited"
  | "running"
  | "blocked"
  | "pending";

export interface PipelineStage {
  key: StageKey;
  label: string;
  state: StageState;
  symbol: string;
  detail: string;
  target?: string;
}

export const STAGE_STATE_META: Record<StageState, { symbol: string; label: string; tone: string }> = {
  done: { symbol: "✓", label: "Complete", tone: "ok" },
  warning: { symbol: "!", label: "Complete with warnings", tone: "warn" },
  attention: { symbol: "!", label: "Needs input", tone: "warn" },
  failed: { symbol: "✕", label: "Failed", tone: "error" },
  inconclusive: { symbol: "?", label: "Inconclusive", tone: "inconclusive" },
  limited: { symbol: "◐", label: "Limited", tone: "warn" },
  running: { symbol: "◔", label: "In progress", tone: "info" },
  blocked: { symbol: "–", label: "Not run", tone: "neutral" },
  pending: { symbol: "◌", label: "Pending", tone: "neutral" },
};

const STAGE_LABELS: Record<StageKey, string> = {
  interpret: "Interpret",
  compile: "Compile",
  pattern: "Pattern",
  validation: "Validation",
  draft: "Draft",
  simulation: "Simulation",
  preview: "Preview",
};

function errorStage(run: DesignRun): string {
  const stage = run.error?.stage;
  return typeof stage === "string" ? stage.toLowerCase() : "";
}

function stageFromError(run: DesignRun, ...names: string[]): boolean {
  const stage = errorStage(run);
  if (!stage) return false;
  return names.some((name) => stage.includes(name));
}

function normalizeStatus(value: string | undefined | null): string {
  return (value ?? "").toLowerCase();
}

/**
 * Presentational pipeline status derived strictly from which artifacts the
 * backend returned and the statuses it reported. Nothing here is a validation
 * or simulation decision.
 */
export function derivePipeline(run: DesignRun | null): PipelineStage[] {
  const stage = (
    key: StageKey,
    state: StageState,
    detail: string,
    target?: string,
  ): PipelineStage => {
    const meta = STAGE_STATE_META[state];
    return { key, label: STAGE_LABELS[key], state, symbol: meta.symbol, detail, target };
  };

  if (!run) {
    return (Object.keys(STAGE_LABELS) as StageKey[]).map((key) =>
      stage(key, "pending", "Waiting for a request"),
    );
  }

  const status = normalizeStatus(run.status);
  const stages: PipelineStage[] = [];
  let upstreamBlocked = false;
  const blockReason = (label: string) => `Blocked by ${label}`;

  /* Interpret ------------------------------------------------------------- */
  const hasSpec = Boolean(run.design_spec);
  let interpretState: StageState;
  let interpretDetail: string;
  if (status === "clarify") {
    interpretState = "attention";
    interpretDetail = "Clarification needed before design";
  } else if (status === "unsupported") {
    interpretState = "attention";
    interpretDetail = "Request is outside the supported registry";
  } else if (hasSpec) {
    interpretState = "done";
    const structure = isRecord(run.design_spec) ? run.design_spec.structure : null;
    const variant = isRecord(run.design_spec) ? run.design_spec.variant : null;
    interpretDetail =
      typeof structure === "string"
        ? `DesignSpec · ${structure}${typeof variant === "string" && variant !== structure ? ` ${variant}` : ""}`
        : "DesignSpec normalized";
    if (status === "failed" && stageFromError(run, "interpret", "nlp", "language")) {
      interpretState = "failed";
      interpretDetail = "Interpretation failed";
    }
  } else if (status === "failed" && stageFromError(run, "interpret", "nlp", "language")) {
    interpretState = "failed";
    interpretDetail = "Interpretation failed";
  } else {
    interpretState = "failed";
    interpretDetail = "No DesignSpec was returned";
  }
  stages.push(stage("interpret", interpretState, interpretDetail, "#design-spec"));
  upstreamBlocked = interpretState !== "done";

  /* Compile --------------------------------------------------------------- */
  const hasDsl = typeof run.dsl_source === "string" && run.dsl_source.length > 0;
  const hasIr = Boolean(run.ir) || Boolean(run.ir_hash);
  let compileState: StageState;
  let compileDetail: string;
  if (hasDsl && hasIr) {
    compileState = "done";
    compileDetail = "DSL parsed → canonical IR";
  } else if (status === "failed" && stageFromError(run, "compile", "dsl", "parse", "semantic")) {
    compileState = "failed";
    compileDetail = "DSL / compiler error";
  } else {
    compileState = "blocked";
    compileDetail = upstreamBlocked
      ? "Waiting for a valid DesignSpec"
      : "No compiled IR was returned";
  }
  stages.push(stage("compile", compileState, compileDetail, "#artifacts"));
  const compileBlocked = compileState !== "done";

  /* Pattern --------------------------------------------------------------- */
  const pattern = run.pattern;
  let patternState: StageState;
  let patternDetail: string;
  if (pattern) {
    const rows = toFiniteInt(pattern.rows, 0);
    const columns = toFiniteInt(pattern.columns, 0);
    patternState = "done";
    patternDetail = rows && columns ? `${rows} picks × ${columns} ends` : "Pattern artifact generated";
  } else if (status === "failed" && stageFromError(run, "pattern")) {
    patternState = "failed";
    patternDetail = "Pattern generation failed";
  } else {
    patternState = "blocked";
    patternDetail = compileBlocked ? "Waiting for compiled IR" : "No pattern artifact was generated";
  }
  stages.push(stage("pattern", patternState, patternDetail, "#matrix"));
  const patternBlocked = patternState !== "done";

  /* Validation ------------------------------------------------------------ */
  const validation = run.validation;
  let validationState: StageState;
  let validationDetail: string;
  if (validation) {
    const rawStatus = normalizeStatus(validation.status);
    const summary = isRecord(validation.summary) ? validation.summary : {};
    const errors = toFiniteInt(summary.errors, 0);
    const warnings = toFiniteInt(summary.warnings, 0);
    const inconclusive = toFiniteInt(summary.inconclusive, 0);
    const findings = Array.isArray(validation.findings) ? validation.findings.length : 0;
    const ok = validation.ok;
    if (rawStatus.includes("inconclusive") || (ok !== true && errors === 0 && inconclusive > 0)) {
      validationState = "inconclusive";
      validationDetail = `${Math.max(inconclusive, findings)} inconclusive finding(s)`;
    } else if (ok === false || /invalid|fail|error/.test(rawStatus)) {
      validationState = "failed";
      validationDetail = `${Math.max(errors, findings)} finding(s) · not valid`;
    } else if (warnings > 0 || rawStatus.includes("warning")) {
      validationState = "warning";
      validationDetail = `Valid with ${warnings} warning(s)`;
    } else if (ok === true || /^valid$|^ok$|^pass/.test(rawStatus)) {
      validationState = "done";
      validationDetail = "Valid · no blocking findings";
    } else {
      validationState = "inconclusive";
      validationDetail = "Status not conclusive";
    }
    if (status === "limited" && validationState === "done") {
      validationState = "limited";
      validationDetail = "Valid · capability limitations reported";
    }
  } else if (status === "failed" && stageFromError(run, "validation")) {
    validationState = "failed";
    validationDetail = "Validation failed";
  } else {
    validationState = "blocked";
    validationDetail = patternBlocked ? "Waiting for pattern artifact" : "No validation report was returned";
  }
  stages.push(stage("validation", validationState, validationDetail, "#validation"));
  const validationBlocked = !(validationState === "done" || validationState === "warning" || validationState === "limited");

  /* Draft ---------------------------------------------------------------- */
  const draft = run.draft;
  let draftState: StageState;
  let draftDetail: string;
  if (draft) {
    const shafts = toFiniteInt(draft.shaft_count, 0);
    const treadles = toFiniteInt(draft.treadle_count, 0);
    const verify = normalizeStatus(draft.verification_status);
    if (/invalid|fail|error/.test(verify)) {
      draftState = "failed";
      draftDetail = "Draft verification reported invalid";
    } else {
      draftState = "done";
      draftDetail = `${shafts || "?"} shafts · ${treadles || "–"} treadles${
        verify ? ` · ${verify}` : ""
      }`;
    }
  } else if (status === "failed" && stageFromError(run, "draft", "capability")) {
    draftState = "failed";
    draftDetail = "Draft generation / capability error";
  } else {
    draftState = "blocked";
    draftDetail = validationBlocked ? "Validation did not pass" : "No draft artifact was returned";
  }
  stages.push(stage("draft", draftState, draftDetail, "#draft"));
  const draftBlocked = draftState !== "done";

  /* Simulation ------------------------------------------------------------ */
  const simulation = run.simulation;
  let simulationState: StageState;
  let simulationDetail: string;
  if (simulation) {
    const simStatus = normalizeStatus(simulation.status);
    const matches = simulation.matches;
    if (simStatus === "completed" && matches !== false && simulation.ok !== false) {
      simulationState = "done";
      simulationDetail = matches === true ? "Completed · final matrix matches draft" : "Completed";
    } else if (/fail|fault|error/.test(simStatus) || matches === false || simulation.ok === false) {
      simulationState = "failed";
      simulationDetail =
        matches === false ? "Failed · final matrix mismatch" : "Failed / faulted simulation";
    } else if (simStatus === "paused" || simStatus === "running" || simStatus === "created") {
      simulationState = "running";
      simulationDetail = `Simulation ${simStatus}`;
    } else {
      simulationState = "pending";
      simulationDetail = simStatus ? `Simulation ${simStatus}` : "Simulation status not reported";
    }
  } else if (status === "failed" && stageFromError(run, "simulation", "sim")) {
    simulationState = "failed";
    simulationDetail = "Simulation error";
  } else {
    simulationState = "blocked";
    simulationDetail = draftBlocked ? "Waiting for a verified draft" : "No simulation was run";
  }
  stages.push(stage("simulation", simulationState, simulationDetail, "#loom"));

  /* Preview --------------------------------------------------------------- */
  const hasPreview = Boolean(run.preview) || Boolean(run.preview_svg);
  let previewState: StageState;
  let previewDetail: string;
  if (hasPreview) {
    const width = run.preview ? toFiniteInt(run.preview.width, 0) : 0;
    const height = run.preview ? toFiniteInt(run.preview.height, 0) : 0;
    previewState = "done";
    previewDetail = width && height ? `Creative preview ${typeof width === "number" ? `${height} × ${width}` : ""}` : "Preview generated";
  } else if (status === "failed" && stageFromError(run, "preview", "render")) {
    previewState = "failed";
    previewDetail = "Preview generation failed";
  } else {
    previewState = "blocked";
    previewDetail = simulationState === "failed" ? "Preview withheld after failure" : "No preview artifact was returned";
  }
  stages.push(stage("preview", previewState, previewDetail, "#preview"));

  return stages;
}

export interface RunStatusBadge {
  label: string;
  symbol: string;
  tone: "ok" | "warn" | "error" | "info" | "neutral" | "inconclusive";
}

export function runStatusBadge(run: DesignRun | null): RunStatusBadge {
  if (!run) return { label: "No result yet", symbol: "○", tone: "neutral" };
  const status = normalizeStatus(run.status);
  switch (status) {
    case "ok":
      return { label: "OK", symbol: "✓", tone: "ok" };
    case "limited":
      return { label: "Limited", symbol: "◐", tone: "warn" };
    case "clarify":
      return { label: "Needs clarification", symbol: "?", tone: "warn" };
    case "unsupported":
      return { label: "Unsupported", symbol: "⊘", tone: "warn" };
    case "failed":
      return { label: "Failed", symbol: "✕", tone: "error" };
    default:
      return { label: status || "Unknown", symbol: "•", tone: "neutral" };
  }
}
