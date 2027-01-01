import type { LoomState, SimulationEvent } from "../../types";
import {
  clamp,
  deriveCommittedRows,
  eventTypeOf,
  isShaftRaised,
  type MatrixData,
  type NormalizedDraft,
} from "../../lib/matrix";

export type EffectivePhase =
  | "idle"
  | "shedding"
  | "weft_insertion"
  | "beat_up"
  | "take_up"
  | "completed"
  | "faulted";

export interface LoomVisualModel {
  phase: EffectivePhase;
  rawPhase: string;
  phaseLabel: string;
  phaseSymbol: string;
  executionStatus: string;
  runStatus: string | null;
  isPaused: boolean;
  activeOperation: string | null;
  currentPick: number;
  totalPicks: number;
  pickDisplay: number;
  progress: number;
  committedCount: number;
  fabricRows: number[][];
  fabricStatus: "empty" | "partial" | "complete" | "failed";
  fabricLabel: string;
  fabricSymbol: string;
  matches: boolean | null;
  shaftPositions: boolean[];
  raisedShafts: number[];
  shaftCount: number;
  threading: number[];
  weftInserted: boolean;
  reedPosition: number | null;
  treadleCount: number;
  activeTreadle: number | null;
  faultReason: string | null;
  lastEventType: string | null;
}

const PHASE_META: Record<EffectivePhase, { label: string; symbol: string }> = {
  idle: { label: "Idle", symbol: "○" },
  shedding: { label: "Shedding", symbol: "◐" },
  weft_insertion: { label: "Weft insertion", symbol: "→" },
  beat_up: { label: "Beat-up", symbol: "▣" },
  take_up: { label: "Take-up", symbol: "↻" },
  completed: { label: "Completed", symbol: "✓" },
  faulted: { label: "Faulted", symbol: "✕" },
};

const ACTIVE_PHASES = new Set<EffectivePhase>(["shedding", "weft_insertion", "beat_up", "take_up"]);

export function normalizePhase(raw: unknown): EffectivePhase {
  const value = String(raw ?? "").toLowerCase().replace(/[\s-]+/g, "_");
  if (value === "weft_insertion" || value === "insert_weft" || value === "weftinsertion") return "weft_insertion";
  if (value === "beat_up" || value === "beating" || value === "beating_up") return "beat_up";
  if (value === "take_up" || value === "takeup") return "take_up";
  if (value === "shedding" || value === "shed") return "shedding";
  if (value === "completed" || value === "complete") return "completed";
  if (value === "faulted" || value === "fault" || value === "error" || value === "failed") return "faulted";
  return "idle";
}

export function isFailedStatus(status: string | null | undefined): boolean {
  const value = String(status ?? "").toLowerCase();
  return value === "failed" || value === "faulted" || value === "error";
}

export function buildLoomModel(options: {
  matrix: MatrixData | null;
  draft: NormalizedDraft;
  state: LoomState | null | undefined;
  events: SimulationEvent[];
  runStatus: string | null | undefined;
  finalMatrix: number[][] | null;
  matches: boolean | null | undefined;
  ok?: boolean | null;
}): LoomVisualModel {
  const { matrix, draft, state, events, finalMatrix } = options;
  const rawPhase = String(state?.phase ?? "idle").toLowerCase();
  let phase = normalizePhase(state?.phase);
  const executionStatus = String(state?.execution_status ?? "stopped").toLowerCase();
  const runStatus = options.runStatus ? String(options.runStatus).toLowerCase() : null;
  const matches = typeof options.matches === "boolean" ? options.matches : null;
  const faultReason =
    typeof state?.fault_reason === "string" && state.fault_reason
      ? state.fault_reason
      : null;

  const terminal =
    phase === "completed" ||
    phase === "faulted" ||
    executionStatus === "error" ||
    runStatus === "completed" ||
    isFailedStatus(runStatus);
  // The backend reports `matches: false` for fresh/created runs too, so a
  // mismatch only counts as a failure once the run has actually finished or
  // faulted.
  const failed =
    phase === "faulted" ||
    executionStatus === "error" ||
    isFailedStatus(runStatus) ||
    (matches === false && terminal && runStatus !== "created" && runStatus !== "running" && runStatus !== "paused") ||
    (options.ok === false && terminal);
  if (failed) phase = "faulted";
  else if (phase === "completed" && runStatus && /(running|paused|created)/.test(runStatus)) {
    // Trust an explicit non-completed run status if the state is stale.
    if (!ACTIVE_PHASES.has(phase)) phase = normalizePhase(runStatus);
  }
  if (!options.state && !options.runStatus && !isFailedStatus(runStatus)) phase = "idle";

  const totalPicks = Math.max(
    0,
    Math.trunc(
      Number(state?.total_picks) ||
        matrix?.rows ||
        draft.rows ||
        finalMatrix?.length ||
        0,
    ),
  );
  const currentPick = clamp(Math.trunc(Number(state?.current_pick) || 0), 0, totalPicks);
  const isPaused = executionStatus === "paused" || runStatus === "paused";

  let fabricRows = deriveCommittedRows({
    events,
    state,
    finalMatrix,
    expectedRows: matrix?.rows ?? totalPicks,
  });
  const committedCount = clamp(
    typeof state?.committed_row_count === "number"
      ? state.committed_row_count
      : fabricRows.length,
    0,
    Math.max(totalPicks, fabricRows.length),
  );
  if (fabricRows.length > committedCount) fabricRows = fabricRows.slice(0, committedCount);

  let fabricStatus: LoomVisualModel["fabricStatus"];
  if (failed) fabricStatus = "failed";
  else if (
    totalPicks > 0 &&
    committedCount >= totalPicks &&
    (phase === "completed" || runStatus === "completed" || (matches === true && committedCount >= totalPicks))
  ) {
    fabricStatus = "complete";
  } else if (committedCount > 0) fabricStatus = "partial";
  else fabricStatus = "empty";

  const fabricLabel =
    fabricStatus === "complete"
      ? matches === true
        ? "Cloth complete · final matrix matches the draft"
        : "Cloth complete"
      : fabricStatus === "failed"
        ? matches === false
          ? "FAILED · final matrix mismatch; cloth not verified"
          : faultReason
            ? `FAILED · ${faultReason}`
            : "FAILED · simulation faulted; cloth not verified"
        : fabricStatus === "partial"
          ? `${committedCount} of ${totalPicks} picks committed`
          : "No picks committed yet · warp sheet only";
  const fabricSymbol =
    fabricStatus === "complete" ? "✓" : fabricStatus === "failed" ? "✕" : fabricStatus === "partial" ? "◐" : "○";

  const shaftCount = Math.max(
    1,
    draft.shaftCount,
    state?.shaft_positions?.length ?? 0,
    state?.shaft_count ?? 0,
    draft.threading ? Math.max(0, ...draft.threading) : 0,
  );
  let shaftPositions: boolean[] = new Array<boolean>(shaftCount).fill(false);
  if (Array.isArray(state?.shaft_positions) && state.shaft_positions.length > 0) {
    shaftPositions = Array.from({ length: shaftCount }, (_, index) => Boolean(state.shaft_positions?.[index]));
  } else if (Array.isArray(state?.current_shed) && state.current_shed.length > 0 && state.current_shed.length <= 64) {
    // A current_shed vector over ends is not a shaft vector; only use it when
    // its length matches the shaft count.
    if (state.current_shed.length === shaftCount) {
      shaftPositions = Array.from({ length: shaftCount }, (_, index) => Boolean(state?.current_shed?.[index]));
    }
  } else if (Array.isArray(state?.selected_lift_set) && state.selected_lift_set.length > 0) {
    for (const id of state.selected_lift_set) {
      const index = Math.trunc(Number(id)) - 1;
      if (index >= 0 && index < shaftCount) shaftPositions[index] = true;
    }
  } else if (draft.liftPlan.size > 0 && ACTIVE_PHASES.has(phase)) {
    for (let shaft = 1; shaft <= shaftCount; shaft += 1) {
      shaftPositions[shaft - 1] = isShaftRaised(draft, currentPick, shaft);
    }
  }
  if (phase === "completed" || phase === "faulted") {
    // Shafts come to rest outside an active pick.
    if (phase === "completed") shaftPositions = shaftPositions.map(() => false);
  }
  const raisedShafts = shaftPositions
    .map((up, index) => (up ? index + 1 : null))
    .filter((value): value is number => value !== null);

  const threading =
    draft.threading && draft.threading.length > 0
      ? draft.threading
      : Array.isArray(state?.threading)
        ? state.threading.map((value) => Math.trunc(Number(value) || 0))
        : [];

  const lastEvent = events.length > 0 ? events[events.length - 1] : null;
  const lastEventType = lastEvent
    ? eventTypeOf(lastEvent) === "phase_transition"
      ? (lastEvent.operation ?? "phase_transition")
      : eventTypeOf(lastEvent)
    : null;

  const treadleCount = Math.max(
    0,
    Math.trunc(Number(draft.treadleCount) || 0),
    draft.tieUp.treadleIds.length,
  );
  let activeTreadle: number | null = null;
  if (ACTIVE_PHASES.has(phase) && draft.treadling && draft.treadling.length > 0) {
    const rawTreadle = Math.trunc(Number(draft.treadling[currentPick % draft.treadling.length]));
    if (
      Number.isFinite(rawTreadle) &&
      rawTreadle >= 1 &&
      (treadleCount === 0 || rawTreadle <= treadleCount)
    ) {
      activeTreadle = rawTreadle - 1;
    }
  }

  const activePhase = ACTIVE_PHASES.has(phase);
  // Show picks completed/committed so one Step advances the label, progress
  // bar and fabric by exactly one.
  const pickDisplay =
    phase === "completed" ? totalPicks : Math.min(totalPicks, currentPick);
  const progress =
    totalPicks > 0
      ? phase === "completed"
        ? 1
        : clamp(Math.max(pickDisplay, committedCount) / totalPicks, 0, 1)
      : 0;

  return {
    phase,
    rawPhase,
    phaseLabel: PHASE_META[phase].label,
    phaseSymbol: PHASE_META[phase].symbol,
    executionStatus,
    runStatus,
    isPaused,
    activeOperation: activePhase ? (lastEvent?.operation ?? null) : null,
    currentPick,
    totalPicks,
    pickDisplay,
    progress,
    committedCount,
    fabricRows,
    fabricStatus,
    fabricLabel,
    fabricSymbol,
    matches,
    shaftPositions,
    raisedShafts,
    shaftCount,
    threading,
    weftInserted: Boolean(state?.weft_inserted),
    reedPosition:
      typeof state?.reed_position === "number" ? Math.trunc(state.reed_position) : null,
    treadleCount,
    activeTreadle,
    faultReason,
    lastEventType,
  };
}

/** Capped sampling of indices across a range for LOD geometry. */
export function sampleIndices(count: number, cap: number): number[] {
  if (count <= 0) return [];
  if (count <= cap) return Array.from({ length: count }, (_, index) => index);
  const result: number[] = [];
  for (let i = 0; i < cap; i += 1) {
    result.push(Math.min(count - 1, Math.round((i * (count - 1)) / (cap - 1))));
  }
  return result;
}

/** Map a fabric row pick index to a texture row (oldest cloth at the cloth beam). */
export function fabricRowColour(
  matrix: MatrixData | null,
  rows: number[][],
  rowIndex: number,
  columnIndex: number,
): string | null {
  const styleRow = rowIndex;
  const styleCol = columnIndex;
  const preview = matrix?.previewCells?.[styleRow]?.[styleCol];
  const colour = preview?.colour ?? preview?.color ?? null;
  const binary = rows[rowIndex]?.[columnIndex] ?? 0;
  if (colour) return colour;
  return binary ? "#181d27" : "#cce7ff";
}
