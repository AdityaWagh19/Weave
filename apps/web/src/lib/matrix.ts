import type {
  DesignRun,
  DraftArtifact,
  FindingCoordinate,
  LoomState,
  PreviewArtifact,
  PreviewCell,
  SimulationEvent,
} from "../types";

export function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

export function toFiniteInt(value: unknown, fallback = 0): number {
  if (typeof value === "number" && Number.isFinite(value)) return Math.trunc(value);
  if (typeof value === "string" && value.trim() !== "") {
    const parsed = Number(value);
    if (Number.isFinite(parsed)) return Math.trunc(parsed);
  }
  return fallback;
}

export function clamp(value: number, min: number, max: number): number {
  return Math.min(max, Math.max(min, value));
}

/** Parse one matrix row: "1100", [1, 1, 0, 0] or [true, false, ...]. */
export function parseBinaryRow(row: unknown): number[] | null {
  if (typeof row === "string") {
    const chars = Array.from(row.trim());
    if (chars.length === 0) return null;
    const parsed = chars.map((char) => (char === "1" || char.toLowerCase() === "w" ? 1 : 0));
    return parsed;
  }
  if (Array.isArray(row)) {
    if (row.length === 0) return null;
    return row.map((cell) => {
      if (typeof cell === "boolean") return cell ? 1 : 0;
      if (typeof cell === "number") return cell ? 1 : 0;
      if (typeof cell === "string") return cell === "1" || cell.toLowerCase() === "warp_over" ? 1 : 0;
      if (isRecord(cell)) {
        const interlacement = cell.interlacement;
        if (typeof interlacement === "number") return interlacement ? 1 : 0;
      }
      return 0;
    });
  }
  return null;
}

/** Coerce a backend pattern matrix into a rectangular rows×columns 0/1 grid. */
export function normalizeBinaryMatrix(raw: unknown): number[][] | null {
  if (!Array.isArray(raw) || raw.length === 0) return null;
  const rows: number[][] = [];
  for (const row of raw) {
    const parsed = parseBinaryRow(row);
    if (parsed === null) return null;
    rows.push(parsed);
  }
  if (rows.length === 0 || rows[0].length === 0) return null;
  const width = Math.max(...rows.map((row) => row.length));
  return rows.map((row) => {
    if (row.length === width) return row;
    const padded = row.slice();
    while (padded.length < width) padded.push(0);
    return padded;
  });
}

function readPreviewCell(raw: unknown, fallbackInterlacement: number): PreviewCell {
  if (typeof raw === "string") {
    return { colour: raw, interlacement: fallbackInterlacement };
  }
  if (!isRecord(raw)) {
    return { interlacement: fallbackInterlacement };
  }
  const interlacement =
    typeof raw.interlacement === "number" ? (raw.interlacement ? 1 : 0) : fallbackInterlacement;
  return { ...(raw as PreviewCell), interlacement };
}

/**
 * Preview cells may be flat (row-major, length height*width) or 2D [y][x].
 * Always return [y][x]; return null when the shape cannot be trusted.
 */
export function normalizePreviewCells(
  preview: PreviewArtifact | null | undefined,
  columns: number,
  rows: number,
): { cells: PreviewCell[][] | null; aligned: boolean } {
  if (!preview || preview.cells == null) return { cells: null, aligned: false };
  const raw = preview.cells;
  if (!Array.isArray(raw) || raw.length === 0) return { cells: null, aligned: false };
  const width = toFiniteInt(preview.width, columns);
  const height = toFiniteInt(preview.height, rows);
  const aligned = width === columns && height === rows;
  let grid: unknown[][];
  if (Array.isArray(raw[0])) {
    grid = raw as unknown[][];
  } else {
    const flat = raw as unknown[];
    if (flat.length !== width * height && flat.length !== columns * rows) {
      return { cells: null, aligned: false };
    }
    const useWidth = flat.length === width * height ? width : columns;
    grid = [];
    for (let i = 0; i < flat.length; i += useWidth) {
      grid.push(flat.slice(i, i + useWidth));
    }
  }
  const cells: PreviewCell[][] = grid.map((row, y) =>
    row.map((cell, x) => readPreviewCell(cell, 0)),
  );
  const gridWidth = cells[0]?.length ?? 0;
  if (cells.length !== rows || gridWidth !== columns) {
    // Shape does not match the pattern topology. Keep the cells only when
    // aligned by declared preview dimensions; otherwise do not render them.
    if (!aligned || cells.length !== height || gridWidth !== width) {
      return { cells: null, aligned: false };
    }
  }
  return { cells, aligned: aligned && cells.length === rows && gridWidth === columns };
}

function readRepeatPair(raw: unknown): { warp: number; weft: number } | null {
  if (!isRecord(raw)) return null;
  const warp = toFiniteInt(raw.warp ?? raw.columns ?? raw.x, 0);
  const weft = toFiniteInt(raw.weft ?? raw.rows ?? raw.y, 0);
  if (warp > 0 && weft > 0) return { warp, weft };
  return null;
}

export interface RepeatInfo {
  /** Repeat unit used for the "Repeat unit" view (capped to matrix size). */
  unitWarp: number;
  unitWeft: number;
  declared: { warp: number; weft: number } | null;
  fundamental: { warp: number; weft: number } | null;
  warpTiles: number;
  weftTiles: number;
}

export interface MatrixData {
  rows: number;
  columns: number;
  /** [y][x] 0/1, row = pick (weft), column = end (warp). */
  cells: number[][];
  /** Preview cells [y][x] only when aligned with the pattern matrix. */
  previewCells: PreviewCell[][] | null;
  previewAligned: boolean;
  repeat: RepeatInfo;
  patternId: string | null;
  patternHash: string | null;
}

export function buildMatrixData(run: DesignRun): MatrixData | null {
  const pattern = run.pattern;
  if (!pattern) return null;
  const cells = normalizeBinaryMatrix(pattern.matrix);
  if (!cells) return null;
  const rows = cells.length;
  const columns = cells[0]?.length ?? 0;
  if (rows === 0 || columns === 0) return null;

  const previewRaw = run.preview ?? null;
  const { cells: previewCells, aligned } = normalizePreviewCells(previewRaw, columns, rows);

  const declared = readRepeatPair(pattern.declared_repeat) ?? readRepeatPair(pattern.repeat);
  const fundamental =
    readRepeatPair(pattern.fundamental_repeat) ?? readRepeatPair(pattern.fundamental_repeat);
  // The pattern's repeat object is the declared repeat when no explicit
  // declared_repeat field exists; use it as the unit fallback.
  const declaredOrRepeat = declared ?? readRepeatPair(pattern.repeat);
  const unitSource = fundamental ?? declaredOrRepeat ?? { warp: columns, weft: rows };
  const unitWarp = clamp(unitSource.warp, 1, columns);
  const unitWeft = clamp(unitSource.weft, 1, rows);

  return {
    rows,
    columns,
    cells,
    previewCells: aligned ? previewCells : null,
    previewAligned: aligned,
    repeat: {
      unitWarp,
      unitWeft,
      declared: declaredOrRepeat,
      fundamental,
      warpTiles: Math.ceil(columns / unitWarp),
      weftTiles: Math.ceil(rows / unitWeft),
    },
    patternId: typeof pattern.pattern_id === "string" ? pattern.pattern_id : null,
    patternHash: typeof pattern.artifact_hash === "string" ? pattern.artifact_hash : null,
  };
}

/* ------------------------------------------------------------------------- */
/* Draft normalization                                                       */
/* ------------------------------------------------------------------------- */

export interface NormalizedTieUp {
  /** treadle id (1-based) -> set of shaft ids (1-based) */
  byTreadle: Map<number, Set<number>>;
  treadleIds: number[];
  shaftIds: number[];
  /** true when tie-up data was available */
  present: boolean;
}

export interface NormalizedDraft {
  present: boolean;
  draftId: string | null;
  draftHash: string | null;
  patternHash: string | null;
  realization: string | null;
  verificationStatus: string | null;
  threading: number[] | null;
  treadling: number[] | null;
  tieUp: NormalizedTieUp;
  /** lift plan as [pick][shaftId] set, keyed by 0-based pick index */
  liftPlan: Map<number, Set<number>>;
  liftPlanSource: "lift_plan" | "derived" | "none";
  shaftCount: number;
  treadleCount: number;
  maxShafts: number | null;
  maxTreadles: number | null;
  profileId: string | null;
  profileVersion: string | null;
  heddleCapacity: number | null;
  reedWidthMm: number | null;
  rows: number | null;
  columns: number | null;
  loomProfile: Record<string, unknown> | null;
}

function normalizeThreading(raw: unknown): number[] | null {
  if (Array.isArray(raw)) {
    if (raw.length === 0) return null;
    return raw.map((value) => toFiniteInt(value, 0));
  }
  if (isRecord(raw)) {
    const entries = Object.entries(raw)
      .map(([key, value]) => [toFiniteInt(key, Number.NaN), toFiniteInt(value, 0)] as const)
      .filter(([index]) => Number.isFinite(index))
      .sort((a, b) => a[0] - b[0]);
    if (entries.length === 0) return null;
    // Object keys may be 0- or 1-based. Fill by index offset when keys look 0-based.
    const start = entries[0][0];
    const offset = start === 0 ? 0 : 0;
    const result: number[] = [];
    for (const [index, value] of entries) {
      const target = index - offset;
      while (result.length < target) result.push(0);
      result[target] = value;
      void offset;
    }
    return result.length > 0 ? result : null;
  }
  return null;
}

function normalizeTreadling(raw: unknown): number[] | null {
  return normalizeThreading(raw);
}

function tieUpFromArray(raw: unknown[]): NormalizedTieUp {
  const byTreadle = new Map<number, Set<number>>();
  const shaftIds = new Set<number>();
  raw.forEach((row, rowIndex) => {
    const treadle = rowIndex + 1;
    const set = new Set<number>();
    if (Array.isArray(row)) {
      const numeric = row.map((v) => (typeof v === "boolean" ? (v ? 1 : 0) : toFiniteInt(v, 0)));
      const isBinaryRow = numeric.every((v) => v === 0 || v === 1) && row.length > 0;
      // Treat a 0/1 row as a boolean shaft vector when it is long enough to be
      // a shaft vector; otherwise treat entries as shaft ids (e.g. [1, 2]).
      const looksLikeIdList = !isBinaryRow || row.some((v) => typeof v === "number" && v > 1);
      if (looksLikeIdList) {
        for (const v of numeric) {
          if (v > 0) {
            set.add(v);
            shaftIds.add(v);
          }
        }
      } else {
        numeric.forEach((v, colIndex) => {
          if (v) {
            set.add(colIndex + 1);
            shaftIds.add(colIndex + 1);
          }
        });
      }
    }
    byTreadle.set(treadle, set);
  });
  return {
    byTreadle,
    treadleIds: [...byTreadle.keys()].sort((a, b) => a - b),
    shaftIds: [...shaftIds].sort((a, b) => a - b),
    present: byTreadle.size > 0,
  };
}

function normalizeTieUp(raw: unknown): NormalizedTieUp {
  if (Array.isArray(raw)) {
    return tieUpFromArray(raw);
  }
  const byTreadle = new Map<number, Set<number>>();
  const shaftIds = new Set<number>();
  if (isRecord(raw)) {
    for (const [key, value] of Object.entries(raw)) {
      const treadle = toFiniteInt(key, Number.NaN);
      if (!Number.isFinite(treadle)) continue;
      const set = new Set<number>();
      if (Array.isArray(value)) {
        for (const item of value) {
          const shaft = toFiniteInt(item, 0);
          if (shaft > 0) {
            set.add(shaft);
            shaftIds.add(shaft);
          }
        }
      }
      byTreadle.set(treadle, set);
    }
  }
  return {
    byTreadle,
    treadleIds: [...byTreadle.keys()].sort((a, b) => a - b),
    shaftIds: [...shaftIds].sort((a, b) => a - b),
    present: byTreadle.size > 0,
  };
}

function liftSetsFromRaw(raw: unknown, shaftCountHint: number): Map<number, Set<number>> {
  const plan = new Map<number, Set<number>>();
  const pushSet = (pick: number, value: unknown) => {
    const set = new Set<number>();
    if (Array.isArray(value)) {
      const numeric = value.map((v) => (typeof v === "boolean" ? (v ? 1 : 0) : toFiniteInt(v, 0)));
      const looksLikeIds = numeric.some((v) => v > 1) || (numeric.length > 0 && shaftCountHint > 0 && numeric.length < shaftCountHint);
      if (looksLikeIds) {
        for (const v of numeric) if (v > 0) set.add(v);
      } else {
        numeric.forEach((v, index) => {
          if (v) set.add(index + 1);
        });
      }
    }
    plan.set(pick, set);
  };
  if (Array.isArray(raw)) {
    raw.forEach((row, index) => pushSet(index, row));
  } else if (isRecord(raw)) {
    for (const [key, value] of Object.entries(raw)) {
      const pick = toFiniteInt(key, Number.NaN);
      if (Number.isFinite(pick)) pushSet(pick, value);
    }
  }
  return plan;
}

function liftPlanFromTieUp(treadling: number[], tieUp: NormalizedTieUp): Map<number, Set<number>> {
  const plan = new Map<number, Set<number>>();
  treadling.forEach((treadle, pick) => {
    const set = tieUp.byTreadle.get(treadle);
    if (set) plan.set(pick, new Set(set));
  });
  return plan;
}

function maxOf(values: Iterable<number>): number {
  let max = 0;
  for (const value of values) if (Number.isFinite(value) && value > max) max = value;
  return max;
}

export function normalizeDraft(run: DesignRun, matrix: MatrixData | null): NormalizedDraft {
  const draft: DraftArtifact | null = run.draft ?? null;
  const profile = isRecord(draft?.loom_profile) ? draft.loom_profile : null;
  const emptyTieUp: NormalizedTieUp = {
    byTreadle: new Map(),
    treadleIds: [],
    shaftIds: [],
    present: false,
  };
  if (!draft) {
    return {
      present: false,
      draftId: null,
      draftHash: null,
      patternHash: null,
      realization: null,
      verificationStatus: null,
      threading: null,
      treadling: null,
      tieUp: emptyTieUp,
      liftPlan: new Map(),
      liftPlanSource: "none",
      shaftCount: 0,
      treadleCount: 0,
      maxShafts: null,
      maxTreadles: null,
      profileId: null,
      profileVersion: null,
      heddleCapacity: null,
      reedWidthMm: null,
      rows: matrix?.rows ?? null,
      columns: matrix?.columns ?? null,
      loomProfile: null,
    };
  }

  const threading = normalizeThreading(draft.threading);
  const treadling = normalizeTreadling(draft.treadling);
  const tieUp = normalizeTieUp(draft.tie_up);

  const declaredShafts = toFiniteInt(draft.shaft_count, 0);
  const declaredTreadles = toFiniteInt(draft.treadle_count, 0);
  const shaftCount =
    declaredShafts ||
    maxOf([
      ...(threading ?? []),
      ...tieUp.shaftIds,
      ...tieUp.treadleIds,
      ...(matrix ? [] : []),
    ]) ||
    Math.max(1, profile ? toFiniteInt(profile.max_shafts, 0) : 0, 1);
  const treadleCount =
    declaredTreadles || maxOf(tieUp.treadleIds) || maxOf(treadling ?? []) || 0;

  let liftPlan = liftSetsFromRaw(draft.lift_plan, shaftCount);
  let liftPlanSource: NormalizedDraft["liftPlanSource"] = liftPlan.size > 0 ? "lift_plan" : "none";
  if (liftPlan.size === 0 && treadling && tieUp.present) {
    liftPlan = liftPlanFromTieUp(treadling, tieUp);
    liftPlanSource = liftPlan.size > 0 ? "derived" : "none";
  }
  // Ensure every sticky lift id maps into the shaft range for display grids.
  if (shaftCount > 0) {
    for (const set of liftPlan.values()) {
      for (const shaft of [...set]) if (shaft > shaftCount) set.delete(shaft);
    }
    for (const set of tieUp.byTreadle.values()) {
      for (const shaft of [...set]) if (shaft > shaftCount) set.delete(shaft);
    }
  }

  return {
    present: true,
    draftId: draft.draft_id ?? null,
    draftHash: draft.draft_hash ?? null,
    patternHash: draft.pattern_hash ?? null,
    realization: draft.realization ?? null,
    verificationStatus: draft.verification_status ?? null,
    threading: threading && threading.length > 0 ? threading : null,
    treadling: treadling && treadling.length > 0 ? treadling : null,
    tieUp,
    liftPlan,
    liftPlanSource,
    shaftCount,
    treadleCount,
    maxShafts: profile && profile.max_shafts != null ? toFiniteInt(profile.max_shafts, 0) : null,
    maxTreadles: profile && profile.max_treadles != null ? toFiniteInt(profile.max_treadles, 0) : null,
    profileId:
      (profile && typeof profile.profile_id === "string" && profile.profile_id) ||
      (typeof draft.loom_profile === "object" && draft.loom_profile
        ? null
        : null) ||
      null,
    profileVersion:
      profile && typeof profile.profile_version === "string" ? profile.profile_version : null,
    heddleCapacity:
      profile && profile.heddle_capacity != null ? toFiniteInt(profile.heddle_capacity, 0) : null,
    reedWidthMm:
      profile && profile.reed_width_mm != null ? toFiniteInt(profile.reed_width_mm, 0) : null,
    rows: toFiniteInt(draft.rows, matrix?.rows ?? 0) || (matrix?.rows ?? null),
    columns: toFiniteInt(draft.columns, matrix?.columns ?? 0) || (matrix?.columns ?? null),
    loomProfile: profile,
  };
}

/** Shaft raised at (pick, end) for a cell, if determinable. */
export function shaftForEnd(draft: NormalizedDraft, end: number): number | null {
  if (!draft.threading) return null;
  const shaft = draft.threading[end];
  return Number.isFinite(shaft) && shaft > 0 ? shaft : null;
}

export function isShaftRaised(draft: NormalizedDraft, pick: number, shaft: number): boolean {
  return draft.liftPlan.get(pick)?.has(shaft) ?? false;
}

export function treadleForPick(draft: NormalizedDraft, pick: number): number | null {
  if (!draft.treadling) return null;
  const treadle = draft.treadling[pick];
  return Number.isFinite(treadle) && treadle > 0 ? treadle : null;
}

/* ------------------------------------------------------------------------- */
/* Simulation helpers: loom state <-> events                                 */
/* ------------------------------------------------------------------------- */

export function normalizeEvent(raw: unknown): SimulationEvent | null {
  if (!isRecord(raw)) return null;
  const envelope = isRecord(raw.event) ? raw.event : raw;
  const seq = toFiniteInt(
    envelope.sequence_number ?? raw.sequence_number ?? envelope.sequence ?? raw.sequence,
    Number.NaN,
  );
  if (!Number.isFinite(seq)) return null;
  const type = String(envelope.event_type ?? raw.event_type ?? "event");
  const payload = isRecord(envelope.payload)
    ? (envelope.payload as Record<string, unknown>)
    : isRecord(raw.payload)
      ? (raw.payload as Record<string, unknown>)
      : null;
  const stateRaw = envelope.state ?? raw.state;
  const pickRaw = envelope.pick_index ?? raw.pick_index;
  return {
    sequence_number: seq,
    event_type: type,
    pick_index: pickRaw == null ? null : toFiniteInt(pickRaw, 0),
    phase:
      (typeof envelope.phase === "string" ? envelope.phase : null) ??
      (typeof raw.phase === "string" ? raw.phase : null) ??
      (payload && typeof payload.to_phase === "string" ? payload.to_phase : null),
    operation:
      (typeof envelope.operation === "string" ? envelope.operation : null) ??
      (typeof raw.operation === "string" ? raw.operation : null) ??
      (payload && typeof payload.operation === "string" ? payload.operation : null),
    payload,
    state: isRecord(stateRaw) ? (stateRaw as LoomState) : null,
    simulation_id:
      typeof (envelope.simulation_id ?? raw.simulation_id) === "string"
        ? ((envelope.simulation_id ?? raw.simulation_id) as string)
        : undefined,
    timestamp:
      typeof envelope.timestamp === "string" ? envelope.timestamp : null,
  };
}

export function eventTypeOf(event: SimulationEvent): string {
  return String(event.event_type ?? "").toLowerCase();
}

function asBoolArray(value: unknown): boolean[] | null {
  if (!Array.isArray(value)) return null;
  if (value.length === 0) return null;
  return value.map((item) => Boolean(item));
}

function shaftPositionsFromIds(
  ids: unknown,
  shaftCount: number,
  existing?: boolean[],
): boolean[] | null {
  if (!Array.isArray(ids)) return null;
  const count = Math.max(shaftCount, existing?.length ?? 0, maxOf(ids.map((v) => toFiniteInt(v, 0))));
  if (count <= 0) return null;
  const next = new Array<boolean>(count).fill(false);
  for (const id of ids) {
    const index = toFiniteInt(id, 0) - 1;
    if (index >= 0 && index < count) next[index] = true;
  }
  return next;
}

export function createIdleState(
  base: LoomState | null | undefined,
  totalPicks?: number,
): LoomState {
  const shaftCount = Math.max(
    base?.shaft_count ?? 0,
    base?.shaft_positions?.length ?? 0,
    base?.threading?.length ? Math.max(...base.threading) : 0,
    0,
  );
  return {
    ...(base ?? {}),
    phase: "idle",
    execution_status: "stopped",
    current_pick: 0,
    total_picks: totalPicks ?? base?.total_picks ?? 0,
    shaft_positions: new Array<boolean>(shaftCount).fill(false),
    shaft_count: shaftCount,
    selected_lift_set: null,
    next_operation: null,
    weft_inserted: false,
    reed_position: 0,
    fabric_length_picks: 0,
    committed_row_count: 0,
    fabric_matrix_hash: null,
    fault_reason: null,
    last_sequence_number: 0,
  };
}

/**
 * Apply one authoritative event to a LoomState. If the event itself carries a
 * full state snapshot, that snapshot wins. Otherwise only fields explicitly
 * present in the event payload are merged — no logical transitions are
 * invented in the browser.
 */
export function applyEventToLoomState(
  previous: LoomState | null,
  event: SimulationEvent,
): LoomState | null {
  if (event.state) {
    return { ...(previous ?? {}), ...event.state };
  }
  const payload = event.payload ?? {};
  if (!previous && Object.keys(payload).length === 0) return previous;
  let next: LoomState = { ...(previous ?? {}) };
  const type = eventTypeOf(event);

  if (type === "reset") {
    next = createIdleState(previous, toFiniteInt(previous?.total_picks, 0));
    if (typeof payload.to_status === "string") {
      next.execution_status = payload.to_status === "created" ? "stopped" : payload.to_status;
    }
    next.last_sequence_number = event.sequence_number;
    return next;
  }

  if (event.pick_index != null) next.current_pick = event.pick_index;
  if (typeof payload.pick_index === "number") next.current_pick = payload.pick_index;

  if (typeof payload.to_phase === "string") next.phase = payload.to_phase;
  if (event.phase && typeof payload.to_phase !== "string" && type === "phase_transition") {
    next.phase = event.phase;
  }
  if (typeof payload.next_operation === "string" || payload.next_operation === null) {
    next.next_operation = (payload.next_operation as string | null) ?? null;
  }
  if (typeof payload.current_pick === "number") {
    next.current_pick = payload.current_pick;
  } else if (
    typeof payload.completed_pick === "number" &&
    typeof payload.current_pick !== "number" &&
    type === "phase_transition" &&
    String(event.operation ?? "").toLowerCase() === "advance"
  ) {
    next.current_pick = payload.completed_pick + 1;
  }
  if (typeof payload.committed_row_count === "number") {
    next.committed_row_count = payload.committed_row_count;
  }
  if (typeof payload.fabric_length_picks === "number") {
    next.fabric_length_picks = payload.fabric_length_picks;
  }
  if (typeof payload.weft_inserted === "boolean") next.weft_inserted = payload.weft_inserted;
  if (typeof payload.fabric_matrix_hash === "string" || payload.fabric_matrix_hash === null) {
    if ("fabric_matrix_hash" in payload) {
      next.fabric_matrix_hash = (payload.fabric_matrix_hash as string | null) ?? null;
    }
  }
  if (typeof payload.reed_position === "number") next.reed_position = payload.reed_position;
  if (typeof payload.lift_set !== "undefined") {
    next.selected_lift_set = Array.isArray(payload.lift_set)
      ? (payload.lift_set as unknown[]).map((v) => toFiniteInt(v, 0))
      : null;
    const shaftCount = toFiniteInt(payload.shaft_count, next.shaft_count ?? 0);
    if (shaftCount > 0) next.shaft_count = shaftCount;
  }
  const shed = asBoolArray(payload.current_shed);
  if (shed) next.current_shed = shed;
  const raised = shaftPositionsFromIds(
    payload.raised_shafts ?? payload.lift_set,
    toFiniteInt(payload.shaft_count, next.shaft_count ?? 0),
    next.shaft_positions,
  );
  if (raised) {
    next.shaft_positions = raised;
    next.shaft_count = raised.length;
  }
  if (type === "pick_commit") {
    if (typeof payload.committed_row_count === "number") {
      next.committed_row_count = payload.committed_row_count;
    }
  }

  if (type === "pause") {
    next.execution_status = "paused";
    if (typeof payload.to_status === "string") next.status = payload.to_status;
  } else if (type === "resume") {
    next.execution_status = "running";
    if (typeof payload.to_status === "string") next.status = payload.to_status;
  } else if (type === "stop") {
    next.execution_status = "stopped";
    if (typeof payload.to_status === "string") next.status = payload.to_status;
  } else if (type === "fault") {
    next.phase = "faulted";
    next.execution_status = "error";
    next.status = "failed";
    const reason =
      payload.reason ?? payload.message ?? payload.fault_kind ?? payload.code ?? "Simulation fault";
    next.fault_reason = String(reason);
    if (typeof payload.to_phase !== "string") next.phase = "faulted";
  } else if (type === "completion") {
    const total = toFiniteInt(next.total_picks, toFiniteInt(payload.completed_picks, 0));
    next.phase = "completed";
    next.execution_status = "stopped";
    next.status = "completed";
    next.current_pick = total;
    next.committed_row_count = Math.max(
      toFiniteInt(next.committed_row_count, 0),
      toFiniteInt(payload.completed_picks, total),
    );
    next.fabric_length_picks = Math.max(
      toFiniteInt(next.fabric_length_picks, 0),
      toFiniteInt(payload.completed_picks, total),
    );
    next.weft_inserted = false;
    next.next_operation = null;
    if (typeof payload.final_matrix_hash === "string") {
      next.fabric_matrix_hash = payload.final_matrix_hash;
    }
    if (typeof payload.matches === "boolean") next.matches = payload.matches;
    if (next.shaft_positions?.length) {
      next.shaft_positions = new Array<boolean>(next.shaft_positions.length).fill(false);
    }
    if (payload.matches === false) {
      next.status = "failed";
      next.execution_status = "error";
    }
  } else if (type === "start" || type === "step" || type === "fast_forward") {
    if (typeof payload.to_status === "string") next.status = payload.to_status;
    if (next.execution_status === "stopped" && next.phase !== "completed" && next.phase !== "faulted") {
      next.execution_status = "running";
    }
  }
  if (type === "reset") {
    next.status = "created";
  }

  next.last_sequence_number = event.sequence_number;
  return next;
}

/** Extract a committed pick row from a pick_commit event payload. */
export function parseEventRow(event: SimulationEvent): { pick: number; row: number[] } | null {
  if (eventTypeOf(event) !== "pick_commit") return null;
  const payload = event.payload ?? {};
  const row = parseBinaryRow(payload.row ?? payload.matrix_row ?? payload.cells);
  if (!row) return null;
  const pick = event.pick_index ?? toFiniteInt(payload.pick_index, Number.NaN);
  if (!Number.isFinite(pick)) return null;
  return { pick, row };
}

export function normalizeFinalMatrix(raw: unknown): number[][] | null {
  return normalizeBinaryMatrix(raw);
}

/**
 * Fabric rows committed so far, derived from ordered events (and the final
 * matrix when the run is complete). Rows are full-width 0/1 arrays, newest
 * picks last; y=0 is the first pick.
 */
export function deriveCommittedRows(options: {
  events: SimulationEvent[];
  state: LoomState | null | undefined;
  finalMatrix: number[][] | null;
  expectedRows?: number;
}): number[][] {
  const { events, state, finalMatrix } = options;
  const committed = state?.committed_row_count;
  const total = state?.total_picks ?? finalMatrix?.length ?? options.expectedRows ?? 0;

  const rows: Array<number[] | undefined> = [];
  for (const event of events) {
    const type = eventTypeOf(event);
    if (type === "reset") {
      rows.length = 0;
      continue;
    }
    const parsed = parseEventRow(event);
    if (parsed) {
      while (rows.length < parsed.pick) rows.push(undefined);
      rows[parsed.pick] = parsed.row;
    }
  }

  const fromEvents = rows.filter((row): row is number[] => Array.isArray(row)).length;
  const want = committed != null ? Math.max(0, committed) : fromEvents;

  if (
    finalMatrix &&
    finalMatrix.length > 0 &&
    want >= finalMatrix.length &&
    (finalMatrix.length === 0 || want === 0 || total === 0 || want >= Math.min(total, finalMatrix.length)) &&
    fromEvents < want
  ) {
    // Completed/snapshotted run where per-pick events are not all present.
    const count = Math.min(want, finalMatrix.length);
    return finalMatrix.slice(0, count).map((row) => row.slice());
  }

  const result: number[][] = [];
  for (let y = 0; y < want; y += 1) {
    const row = rows[y] ?? (finalMatrix && y < finalMatrix.length ? finalMatrix[y] : undefined);
    if (!row) break;
    result.push(row.slice());
  }
  return result;
}

/* ------------------------------------------------------------------------- */
/* Finding coordinates                                                       */
/* ------------------------------------------------------------------------- */

/** Convert any backend coordinate shape into {x: end/column, y: pick/row}. */
export function normalizeCoordinate(raw: unknown): { x: number; y: number } | null {
  if (!isRecord(raw)) return null;
  const coord = raw as FindingCoordinate;
  const yRaw = coord.pick ?? coord.y ?? coord.row ?? coord.pick_index;
  const xRaw = coord.end ?? coord.x ?? coord.col ?? coord.column ?? coord.end_index;
  if (yRaw == null || xRaw == null) return null;
  const y = toFiniteInt(yRaw, Number.NaN);
  const x = toFiniteInt(xRaw, Number.NaN);
  if (!Number.isFinite(x) || !Number.isFinite(y) || x < 0 || y < 0) return null;
  return { x, y };
}

/** Expand a finding's coordinates (array or span corners) into points. */
export function expandFindingCoordinates(
  raw: unknown,
  span?: unknown,
  limit = 512,
): Array<{ x: number; y: number }> {
  const out: Array<{ x: number; y: number }> = [];
  const seen = new Set<string>();
  const push = (coord: { x: number; y: number } | null) => {
    if (!coord || out.length >= limit) return;
    const key = `${coord.x},${coord.y}`;
    if (seen.has(key)) return;
    seen.add(key);
    out.push(coord);
  };
  if (Array.isArray(raw)) {
    for (const item of raw) {
      if (isRecord(item) && ("start" in item || "end" in item) && !("pick" in item) && !("x" in item)) {
        push(normalizeCoordinate(item.start));
        push(normalizeCoordinate(item.end));
      } else {
        push(normalizeCoordinate(item));
      }
    }
  } else if (isRecord(raw)) {
    const direct = normalizeCoordinate(raw);
    if (direct) {
      push(direct);
    } else {
      for (const key of ["coordinates", "cells", "points", "matches"]) {
        if (Array.isArray(raw[key])) {
          for (const item of raw[key] as unknown[]) push(normalizeCoordinate(item));
        }
      }
      if (raw.start || raw.end) {
        push(normalizeCoordinate(raw.start));
        push(normalizeCoordinate(raw.end));
      }
    }
  }
  if (isRecord(span)) {
    push(normalizeCoordinate(span.start));
    push(normalizeCoordinate(span.end));
  }
  return out;
}

export function chunk<T>(items: T[], size: number): T[][] {
  const result: T[][] = [];
  for (let i = 0; i < items.length; i += size) result.push(items.slice(i, i + size));
  return result;
}
