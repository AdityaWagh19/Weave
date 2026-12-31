import type { ErrorInfo } from "../api";
import type {
  LoomState,
  SimulationCommand,
  SimulationEvent,
  SimulationStateResponse,
} from "../types";
import {
  applyEventToLoomState,
  createIdleState,
  eventTypeOf,
  isRecord,
  normalizeEvent,
  normalizeFinalMatrix,
} from "./matrix";

export type ConnectionStatus =
  | "idle"
  | "connecting"
  | "open"
  | "reconnecting"
  | "closed"
  | "error";

export interface InitialSimulation {
  simulationId?: string | null;
  status?: string | null;
  state?: LoomState | null;
  events?: SimulationEvent[];
  finalMatrix?: number[][] | null;
  finalMatrixHash?: string | null;
  matches?: boolean | null;
  ok?: boolean | null;
  totalPicks?: number | null;
}

export interface SimulationUiState {
  simulationId: string | null;
  state: LoomState | null;
  events: SimulationEvent[];
  lastSeen: number;
  runStatus: string | null;
  matches: boolean | null;
  finalMatrix: number[][] | null;
  finalMatrixHash: string | null;
  connection: ConnectionStatus;
  connectionError: string | null;
  reconnectAttempt: number;
  duplicatesIgnored: number;
  staleSnapshotsIgnored: number;
  lastMessageAt: number | null;
  heartbeatAt: number | null;
  busyCommand: SimulationCommand | null;
  commandError: ErrorInfo | null;
  commandCount: number;
  protocolError: string | null;
  eventsOutOfOrderIgnored: number;
}

export function dedupeSortEvents(rawEvents: unknown[] | null | undefined): SimulationEvent[] {
  const normalized = (rawEvents ?? [])
    .map((item) => normalizeEvent(item))
    .filter((item): item is SimulationEvent => item !== null)
    .sort((a, b) => a.sequence_number - b.sequence_number);
  const seen = new Set<number>();
  const result: SimulationEvent[] = [];
  for (const event of normalized) {
    if (seen.has(event.sequence_number)) continue;
    seen.add(event.sequence_number);
    result.push(event);
  }
  return result;
}

function isTerminalRunStatus(
  status: string | null | undefined,
  state?: LoomState | null,
): boolean {
  const value = String(status ?? "").toLowerCase();
  const phase = String(state?.phase ?? "").toLowerCase();
  const execution = String(state?.execution_status ?? "").toLowerCase();
  return (
    value === "completed" ||
    value === "failed" ||
    value === "faulted" ||
    value === "error" ||
    phase === "completed" ||
    phase === "faulted" ||
    execution === "error"
  );
}

export function createInitialSimulationState(
  simulationId: string | null = null,
  initial?: InitialSimulation | null,
): SimulationUiState {
  const events = dedupeSortEvents(initial?.events);
  const eventMax = events.reduce((max, event) => Math.max(max, event.sequence_number), 0);
  const stateSeq = Math.max(0, Math.trunc(Number(initial?.state?.last_sequence_number) || 0));
  const initialStatus = initial?.status ?? null;
  const terminal = isTerminalRunStatus(initialStatus, initial?.state);
  const created = /^(created|idle)$/.test(String(initialStatus ?? "").toLowerCase());
  return {
    simulationId: initial?.simulationId ?? simulationId ?? null,
    state: initial?.state ? { ...initial.state } : null,
    events,
    lastSeen: Math.max(eventMax, stateSeq),
    runStatus: initialStatus,
    matches: terminal && typeof initial?.matches === "boolean" ? initial.matches : null,
    finalMatrix: created && !terminal ? null : initial?.finalMatrix ?? null,
    finalMatrixHash: created && !terminal ? null : initial?.finalMatrixHash ?? null,
    connection: "idle",
    connectionError: null,
    reconnectAttempt: 0,
    duplicatesIgnored: 0,
    staleSnapshotsIgnored: 0,
    lastMessageAt: null,
    heartbeatAt: null,
    busyCommand: null,
    commandError: null,
    commandCount: 0,
    protocolError: null,
    eventsOutOfOrderIgnored: 0,
  };
}

export type SimulationAction =
  | { type: "init"; simulationId: string | null; initial?: InitialSimulation | null }
  | { type: "connect" }
  | { type: "ws_open" }
  | { type: "ws_message"; message: unknown; now?: number }
  | { type: "ws_error"; message: string }
  | { type: "ws_closed"; code?: number; reason?: string; willReconnect?: boolean }
  | { type: "command_started"; command: SimulationCommand }
  | { type: "command_succeeded"; response: SimulationStateResponse; now?: number }
  | { type: "command_failed"; error: ErrorInfo }
  | { type: "clear_command_error" }
  | { type: "reset_sync" };

function mergeState(previous: LoomState | null, incoming: LoomState): LoomState {
  return { ...(previous ?? {}), ...incoming };
}

export function deriveRunStatusFromState(
  state: LoomState | null | undefined,
  fallback: string | null = null,
): string | null {
  if (!state) return fallback;
  if (typeof state.status === "string" && state.status) return state.status;
  const phase = String(state.phase ?? "").toLowerCase();
  const execution = String(state.execution_status ?? "").toLowerCase();
  if (phase === "completed") return "completed";
  if (phase === "faulted" || execution === "error") return "failed";
  if (execution === "paused") return "paused";
  if (execution === "stopped" && phase === "idle") {
    return fallback === "paused" ? "paused" : "created";
  }
  if (execution === "stopped") return fallback ?? "stopped";
  if (execution === "running") return "running";
  return fallback;
}

function statusFromEnvelope(
  message: Record<string, unknown>,
): { status: string | null; matches: boolean | null; finalMatrix: number[][] | null; finalMatrixHash: string | null } {
  const status = [message.status, message.run_status, message.simulation_status].find(
    (value) => typeof value === "string" && value !== "",
  ) as string | undefined;
  return {
    status: status ?? null,
    matches: typeof message.matches === "boolean" ? message.matches : null,
    finalMatrix: normalizeFinalMatrix(message.final_matrix),
    finalMatrixHash: typeof message.final_matrix_hash === "string" ? message.final_matrix_hash : null,
  };
}

function applyIncomingEvent(
  state: SimulationUiState,
  rawEvent: unknown,
  now?: number,
): SimulationUiState {
  const event = normalizeEvent(rawEvent);
  if (!event) {
    return { ...state, protocolError: "Ignored a malformed simulation event." };
  }
  if (event.sequence_number <= state.lastSeen) {
    return { ...state, duplicatesIgnored: state.duplicatesIgnored + 1 };
  }
  const outOfOrder = event.sequence_number > state.lastSeen + 1 && state.lastSeen > 0;
  const nextLoomState = event.state
    ? mergeState(state.state, event.state)
    : applyEventToLoomState(state.state, event);
  const type = eventTypeOf(event);
  const payload = event.payload ?? {};
  let runStatus = state.runStatus;
  let matches = state.matches;
  let finalMatrix = state.finalMatrix;
  let finalMatrixHash = state.finalMatrixHash;

  if (typeof payload.to_status === "string" && payload.to_status) {
    runStatus = payload.to_status;
  }
  if (typeof payload.matches === "boolean") matches = payload.matches;
  if (typeof payload.final_matrix_hash === "string") finalMatrixHash = payload.final_matrix_hash;

  switch (type) {
    case "pause":
      runStatus = "paused";
      break;
    case "resume":
      runStatus = "running";
      break;
    case "stop":
      runStatus = "stopped";
      break;
    case "reset":
      runStatus = "created";
      matches = null;
      finalMatrix = null;
      finalMatrixHash = null;
      break;
    case "fault":
      runStatus = "failed";
      break;
    case "completion": {
      if (typeof payload.final_matrix_hash === "string") finalMatrixHash = payload.final_matrix_hash;
      runStatus = matches === false ? "failed" : "completed";
      break;
    }
    case "start":
    case "step":
    case "fast_forward":
      if (runStatus == null || runStatus === "created" || runStatus === "stopped") {
        runStatus = "running";
      }
      break;
    default:
      break;
  }
  if (type !== "completion" && type !== "fault" && typeof nextLoomState?.status === "string") {
    if (nextLoomState.phase === "completed") runStatus = "completed";
    else if (nextLoomState.phase === "faulted" || nextLoomState.execution_status === "error") {
      runStatus = "failed";
    }
  }
  if (type === "completion" && matches === false) runStatus = "failed";

  return {
    ...state,
    state: nextLoomState,
    events: [...state.events, event],
    lastSeen: event.sequence_number,
    runStatus,
    matches,
    finalMatrix,
    finalMatrixHash,
    lastMessageAt: now ?? state.lastMessageAt,
    eventsOutOfOrderIgnored: state.eventsOutOfOrderIgnored + (outOfOrder ? 1 : 0),
  };
}

function applySnapshot(
  state: SimulationUiState,
  message: Record<string, unknown>,
  now?: number,
): SimulationUiState {
  const seqRaw =
    typeof message.sequence_number === "number"
      ? Math.trunc(message.sequence_number)
      : typeof message.sequence_number === "string" && message.sequence_number.trim() !== ""
        ? Number(message.sequence_number)
        : Number.NaN;
  const hasSeq = Number.isFinite(seqRaw);
  const seq = hasSeq ? seqRaw : state.lastSeen;
  let next: SimulationUiState = { ...state, lastMessageAt: now ?? state.lastMessageAt };

  if (hasSeq && seq < state.lastSeen) {
    // A reconnect snapshot older than events already applied must not roll
    // authoritative state backwards.
    return { ...next, staleSnapshotsIgnored: state.staleSnapshotsIgnored + 1 };
  }

  const incomingState = isRecord(message.state)
    ? (message.state as LoomState)
    : isRecord(message.loom_state)
      ? (message.loom_state as LoomState)
      : null;
  const envelope = statusFromEnvelope(message);
  const mergedState = incomingState ? mergeState(state.state, incomingState) : state.state;
  const stateSeq =
    mergedState && typeof mergedState.last_sequence_number === "number"
      ? Math.trunc(mergedState.last_sequence_number)
      : 0;
  const snapshotStatus = envelope.status ?? deriveRunStatusFromState(mergedState, state.runStatus);
  const terminal = isTerminalRunStatus(snapshotStatus, mergedState);
  const resetToCreated = !terminal && /^(created|idle)$/.test(String(snapshotStatus ?? "").toLowerCase());
  next = {
    ...next,
    state: mergedState,
    lastSeen: Math.max(state.lastSeen, hasSeq ? seq : 0, stateSeq),
    runStatus: snapshotStatus,
    matches: terminal ? envelope.matches ?? state.matches : resetToCreated ? null : state.matches,
    finalMatrix: resetToCreated ? null : envelope.finalMatrix ?? state.finalMatrix,
    finalMatrixHash: resetToCreated ? null : envelope.finalMatrixHash ?? state.finalMatrixHash,
    connectionError: null,
  };
  // Some servers bundle replayed events with the snapshot.
  if (Array.isArray(message.events)) {
    for (const event of dedupeSortEvents(message.events)) {
      next = applyIncomingEvent(next, event, now);
    }
  }
  return next;
}

function applyResponse(
  state: SimulationUiState,
  response: SimulationStateResponse,
): SimulationUiState {
  let next: SimulationUiState = { ...state };
  if (Array.isArray(response.events) && response.events.length > 0) {
    for (const event of dedupeSortEvents(response.events)) {
      next = applyIncomingEvent(next, event);
    }
  }
  const mergedState = response.state ? mergeState(next.state ?? state.state, response.state) : next.state;
  const stateSeq =
    mergedState && typeof mergedState.last_sequence_number === "number"
      ? Math.trunc(mergedState.last_sequence_number)
      : 0;
  const lastSeen = Math.max(next.lastSeen, stateSeq);
  const responseStatus = response.status ?? deriveRunStatusFromState(mergedState, state.runStatus);
  const terminal = isTerminalRunStatus(responseStatus, mergedState);
  const resetToCreated = !terminal && /^(created|idle)$/.test(String(responseStatus ?? "").toLowerCase());
  const matches = terminal
    ? response.matches ??
      (typeof mergedState?.matches === "boolean" ? mergedState.matches : next.matches)
    : resetToCreated
      ? null
      : next.matches;
  return {
    ...next,
    state: mergedState,
    lastSeen,
    runStatus: responseStatus,
    matches,
    finalMatrix: resetToCreated ? null : response.final_matrix ?? next.finalMatrix,
    finalMatrixHash: resetToCreated
      ? null
      : response.final_matrix_hash ??
        (typeof mergedState?.final_matrix_hash === "string" ? mergedState.final_matrix_hash : null) ??
        next.finalMatrixHash,
    lastMessageAt: next.lastMessageAt,
  };
}

export function simulationReducer(
  state: SimulationUiState,
  action: SimulationAction,
): SimulationUiState {
  switch (action.type) {
    case "init":
      return createInitialSimulationState(action.simulationId, action.initial);
    case "connect":
      return {
        ...state,
        connection: "connecting",
        connectionError: null,
        protocolError: null,
      };
    case "ws_open":
      return {
        ...state,
        connection: "open",
        connectionError: null,
        reconnectAttempt: 0,
      };
    case "ws_error":
      return { ...state, connectionError: action.message };
    case "ws_closed":
      if (action.willReconnect) {
        return {
          ...state,
          connection: "reconnecting",
          reconnectAttempt: state.reconnectAttempt + 1,
          connectionError:
            action.reason ||
            (action.code != null ? `Connection closed (code ${action.code}). Reconnecting…` : "Connection lost. Reconnecting…"),
        };
      }
      return {
        ...state,
        connection: "closed",
        connectionError:
          action.reason ||
          (action.code != null ? `Connection closed (code ${action.code}).` : state.connectionError),
      };
    case "ws_message": {
      const message = action.message;
      if (!isRecord(message)) {
        return { ...state, protocolError: "Malformed WebSocket message (not an object)." };
      }
      const now = action.now;
      const base: SimulationUiState = {
        ...state,
        lastMessageAt: now ?? state.lastMessageAt,
        connection:
          state.connection === "connecting" || state.connection === "reconnecting"
            ? "open"
            : state.connection,
        reconnectAttempt:
          state.connection === "connecting" || state.connection === "reconnecting"
            ? 0
            : state.reconnectAttempt,
      };
      const rawType =
        typeof message.type === "string"
          ? message.type
          : typeof message.event_type === "string"
            ? "event"
            : "";
      const kind = rawType.toLowerCase();
      if (kind === "snapshot" || kind === "state" || kind === "subscribed_snapshot") {
        return applySnapshot(base, message, now);
      }
      if (kind === "event") {
        return applyIncomingEvent(base, message, now);
      }
      if (kind === "heartbeat" || kind === "ping" || kind === "pong") {
        return { ...base, heartbeatAt: now ?? base.lastMessageAt };
      }
      if (kind === "error") {
        const text = [message.message, message.error, message.code].find(
          (value) => typeof value === "string" && value,
        ) as string | undefined;
        return {
          ...base,
          connectionError: text ?? "The simulation stream reported an error.",
          protocolError: text ?? "The simulation stream reported an error.",
        };
      }
      if (kind === "subscribed" || kind === "ack") {
        return base;
      }
      return { ...base, protocolError: `Unknown WebSocket message type: ${rawType || "none"}` };
    }
    case "command_started":
      return {
        ...state,
        busyCommand: action.command,
        commandError: null,
        commandCount: state.commandCount + 1,
      };
    case "command_succeeded":
      return {
        ...applyResponse(state, action.response),
        busyCommand: null,
        commandError: null,
        lastMessageAt: action.now ?? state.lastMessageAt,
      };
    case "command_failed":
      return { ...state, busyCommand: null, commandError: action.error };
    case "clear_command_error":
      return { ...state, commandError: null };
    case "reset_sync":
      return {
        ...state,
        connection: "idle",
        connectionError: null,
        protocolError: null,
        reconnectAttempt: 0,
        busyCommand: null,
        commandError: null,
      };
    default:
      return state;
  }
}

export interface TransportCapabilities {
  status: string;
  terminal: boolean;
  created: boolean;
  running: boolean;
  paused: boolean;
  canRun: boolean;
  canStep: boolean;
  canForward: boolean;
  canPause: boolean;
  canResume: boolean;
  canStop: boolean;
  canReset: boolean;
  primary: "replay" | "run" | "pause" | "resume";
}

const TERMINAL_TRANSPORT_STATUSES = new Set([
  "completed",
  "failed",
  "faulted",
  "error",
  "stopped",
  "interrupted",
]);

/**
 * Transport capabilities derived from the backend simulation allowlist.
 *
 * The backend runs `run` synchronously to completion, so live runs normally
 * move straight from created to completed. Paused/running states are still
 * honoured when the authoritative server state reports them, but no
 * unreachable control is advertised for terminal states.
 */
export function transportCapabilities(
  rawStatus: string | null | undefined,
  state?: LoomState | null,
): TransportCapabilities {
  const raw = String(rawStatus ?? "").trim().toLowerCase();
  const status =
    raw === "idle" || raw === ""
      ? "created"
      : raw === "faulted" || raw === "error"
        ? "failed"
        : raw;
  const terminal = TERMINAL_TRANSPORT_STATUSES.has(status);
  const created = status === "created";
  const running = status === "running";
  const paused = status === "paused";
  const phase = String(state?.phase ?? "").trim().toLowerCase();
  const phaseBlocked = phase === "completed" || phase === "faulted";
  const nextOperation = state?.next_operation ?? null;
  const safeBoundary = nextOperation == null || nextOperation === "";
  const currentPick = Math.max(0, Math.trunc(Number(state?.current_pick) || 0));
  const totalPicks = Math.max(0, Math.trunc(Number(state?.total_picks) || 0));
  const picksRemain = totalPicks <= 0 || currentPick < totalPicks;

  const canRun = (created || running) && !phaseBlocked;
  const canStep = (created || running) && !phaseBlocked && picksRemain;
  const canForward = (created || running) && !phaseBlocked;
  const canPause = running && safeBoundary && !phaseBlocked;
  const canResume = paused;
  const canStop = paused || ((created || running) && safeBoundary && !phaseBlocked);
  const canReset = true;

  let primary: TransportCapabilities["primary"] = "replay";
  if (paused) primary = "resume";
  else if (running && canPause) primary = "pause";
  else if ((created || running) && canRun) primary = "run";

  return {
    status,
    terminal,
    created,
    running,
    paused,
    canRun,
    canStep,
    canForward,
    canPause,
    canResume,
    canStop,
    canReset,
    primary,
  };
}

/** Initial state snapshot used by the demo trace scrubber (no live backend). */
export function makeTraceInitialState(finalState: LoomState | null): LoomState | null {
  if (!finalState) return null;
  return createIdleState(finalState, Math.trunc(Number(finalState.total_picks) || 0));
}

/** Build the authoritative state at trace position `index` (0 = idle start). */
export function stateAtTraceIndex(finalState: LoomState | null, events: SimulationEvent[], index: number): LoomState | null {
  let state = makeTraceInitialState(finalState);
  const limit = Math.max(0, Math.min(index, events.length));
  for (let i = 0; i < limit; i += 1) {
    state = applyEventToLoomState(state, events[i]);
  }
  return state;
}
