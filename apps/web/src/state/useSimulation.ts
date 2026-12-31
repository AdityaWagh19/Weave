import { useCallback, useEffect, useReducer, useRef, useState } from "react";

import { api, isApiError, toErrorInfo, type ErrorInfo, type WeaveApi } from "../api";
import type {
  DesignRun,
  LoomState,
  SimulationCommand,
  SimulationEvent,
} from "../types";
import { normalizeFinalMatrix } from "../lib/matrix";
import {
  createInitialSimulationState,
  dedupeSortEvents,
  simulationReducer,
  type InitialSimulation,
  type SimulationUiState,
} from "../lib/simulation";

export interface UseSimulationOptions {
  simulationId: string | null;
  initial?: InitialSimulation | null;
  mode: "live" | "demo";
  apiClient?: WeaveApi;
  autoConnect?: boolean;
  socketFactory?: (url: string) => WebSocket;
  reconnect?: boolean;
  maxReconnectAttempts?: number;
  baseReconnectDelayMs?: number;
  maxReconnectDelayMs?: number;
}

export interface UseSimulationResult {
  ui: SimulationUiState;
  sendCommand: (command: SimulationCommand, count?: number) => Promise<boolean>;
  reconnect: () => void;
  clearCommandError: () => void;
}

function friendlyCommandError(error: unknown, _command: SimulationCommand): ErrorInfo {
  const info = toErrorInfo(error);
  if (info.code === "NETWORK_ERROR" || info.code === "TIMEOUT") {
    return { ...info, message: "Could not reach the local WEAVE service. Try again." };
  }
  if (info.status === 409 || info.code === "STATE_CONFLICT") {
    return {
      ...info,
      code: "STATE_CONFLICT",
      message: "That action isn't available right now. The simulation has moved on.",
    };
  }
  if (info.status === 422 || info.code === "SIMULATION_COMMAND_INVALID") {
    return { ...info, message: "That action isn't available for this simulation." };
  }
  if (info.status === 404) {
    return { ...info, message: "This simulation session is no longer available." };
  }
  return { ...info, message: "That action could not be completed. Try again." };
}

const WS_CONNECTING = 0;
const WS_OPEN = 1;

export function initialFromRun(run: DesignRun | null | undefined): InitialSimulation | null {
  const sim = run?.simulation;
  if (!sim || typeof sim.simulation_id !== "string" || !sim.simulation_id) return null;
  const state = (sim.state ?? null) as LoomState | null;
  return {
    simulationId: sim.simulation_id,
    status: typeof sim.status === "string" ? sim.status : null,
    state,
    events: Array.isArray(sim.events) ? (sim.events as SimulationEvent[]) : [],
    finalMatrix: normalizeFinalMatrix(sim.final_matrix),
    finalMatrixHash: typeof sim.final_matrix_hash === "string" ? sim.final_matrix_hash : null,
    matches: typeof sim.matches === "boolean" ? sim.matches : null,
    ok: typeof sim.ok === "boolean" ? sim.ok : null,
  };
}

export function initialLastSeen(initial?: InitialSimulation | null): number {
  if (!initial) return 0;
  const events = dedupeSortEvents(initial.events);
  const eventMax = events.reduce((max, event) => Math.max(max, event.sequence_number), 0);
  const stateSeq = Math.max(0, Math.trunc(Number(initial.state?.last_sequence_number) || 0));
  return Math.max(eventMax, stateSeq);
}

/**
 * Live simulation synchronization hook.
 *
 * - Authoritative state comes from REST command responses and WebSocket
 *   snapshot/event messages only.
 * - Duplicate / out-of-order events (sequence <= lastSeen) are ignored.
 * - Reconnects request `after_sequence=<lastSeen>` and the subscribe message
 *   repeats the same cursor. Stale snapshots never roll state backwards.
 * - Demo mode never opens a socket and rejects commands (no fake backend).
 */
export function useSimulation(options: UseSimulationOptions): UseSimulationResult {
  const {
    simulationId,
    initial = null,
    mode,
    apiClient = api,
    autoConnect = true,
    socketFactory,
    reconnect: reconnectEnabled = true,
    maxReconnectAttempts = 8,
    baseReconnectDelayMs = 800,
    maxReconnectDelayMs = 10_000,
  } = options;

  const [ui, dispatch] = useReducer(simulationReducer, undefined, () =>
    createInitialSimulationState(simulationId, initial),
  );
  const [reconnectNonce, setReconnectNonce] = useState(0);
  const stateRef = useRef<SimulationUiState>(ui);
  stateRef.current = ui;
  const busyRef = useRef(false);
  const initialKeyRef = useRef<string>("");

  // Reset the store when the design/run changes.
  useEffect(() => {
    const key = `${simulationId ?? ""}|${initial?.status ?? ""}|${initialLastSeen(initial)}|${initial?.finalMatrixHash ?? ""}`;
    if (initialKeyRef.current === key) return;
    initialKeyRef.current = key;
    dispatch({ type: "init", simulationId: simulationId ?? null, initial });
  }, [simulationId, initial]);

  // Initialize the ref synchronously for the very first render so the first
  // socket open uses the run's cursor (effects run after paint).
  const initialCursorRef = useRef(initialLastSeen(initial));
  if (ui.simulationId !== simulationId && simulationId) {
    // handled by the init effect above; this branch is intentionally empty
  }
  void initialCursorRef;

  useEffect(() => {
    if (mode !== "live" || !simulationId || !autoConnect) return;
    if (typeof WebSocket === "undefined" && !socketFactory) {
      dispatch({
        type: "ws_error",
        message: "WebSocket isn't available here, so live updates are off. State refresh still works.",
      });
      dispatch({ type: "ws_closed", willReconnect: false, reason: "WebSocket unavailable" });
      return;
    }
    let disposed = false;
    let socket: WebSocket | null = null;
    let reconnectTimer: ReturnType<typeof setTimeout> | null = null;
    let attempts = 0;

    const cursor = (): number => {
      const current = stateRef.current;
      if (current.simulationId === simulationId) return current.lastSeen;
      return initialLastSeen(initial);
    };

    const open = () => {
      if (disposed) return;
      const after = cursor();
      let url: string;
      try {
        url = apiClient.wsUrl(simulationId, after);
      } catch (error) {
        dispatch({ type: "ws_error", message: toErrorInfo(error).message });
        dispatch({ type: "ws_closed", willReconnect: false, reason: "Invalid WebSocket URL" });
        return;
      }
      dispatch({ type: "connect" });
      let ws: WebSocket;
      try {
        ws = socketFactory ? socketFactory(url) : new WebSocket(url);
      } catch (error) {
        dispatch({
          type: "ws_error",
          message: error instanceof Error ? error.message : "Could not open the simulation stream.",
        });
        dispatch({
          type: "ws_closed",
          willReconnect: reconnectEnabled && attempts < maxReconnectAttempts,
          reason: "Could not open the simulation stream",
        });
        if (reconnectEnabled && attempts < maxReconnectAttempts) {
          attempts += 1;
          const delay = Math.min(baseReconnectDelayMs * 2 ** (attempts - 1), maxReconnectDelayMs);
          reconnectTimer = setTimeout(() => {
            reconnectTimer = null;
            open();
          }, delay);
        }
        return;
      }
      socket = ws;

      ws.onopen = () => {
        if (disposed || socket !== ws) return;
        dispatch({ type: "ws_open" });
        try {
          ws.send(JSON.stringify({ type: "subscribe", after_sequence: cursor() }));
        } catch (error) {
          dispatch({
            type: "ws_error",
            message: error instanceof Error ? error.message : "Couldn't subscribe to the simulation stream.",
          });
        }
      };

      ws.onmessage = (event: MessageEvent) => {
        if (disposed || socket !== ws) return;
        let data: unknown;
        try {
          data = typeof event.data === "string" ? JSON.parse(event.data) : event.data;
        } catch {
          dispatch({ type: "ws_error", message: "Received malformed data from the simulation stream." });
          return;
        }
        dispatch({ type: "ws_message", message: data, now: Date.now() });
      };

      ws.onerror = () => {
        if (disposed || socket !== ws) return;
        dispatch({ type: "ws_error", message: "Connection error on the simulation stream." });
      };

      ws.onclose = (event: CloseEvent) => {
        if (disposed || socket !== ws) return;
        socket = null;
        const canRetry = reconnectEnabled && attempts < maxReconnectAttempts;
        if (canRetry) {
          attempts += 1;
          dispatch({
            type: "ws_closed",
            code: event.code,
            reason: event.reason,
            willReconnect: true,
          });
          const delay = Math.min(baseReconnectDelayMs * 2 ** (attempts - 1), maxReconnectDelayMs);
          reconnectTimer = setTimeout(() => {
            reconnectTimer = null;
            open();
          }, delay);
        } else {
          dispatch({
            type: "ws_closed",
            code: event.code,
            reason: event.reason,
            willReconnect: false,
          });
        }
      };
    };

    open();

    return () => {
      disposed = true;
      if (reconnectTimer) clearTimeout(reconnectTimer);
      if (socket) {
        const closing = socket;
        socket = null;
        closing.onopen = null;
        closing.onmessage = null;
        closing.onerror = null;
        closing.onclose = null;
        try {
          if (closing.readyState === WS_CONNECTING || closing.readyState === WS_OPEN) {
            closing.close();
          }
        } catch {
          /* ignore close errors during cleanup */
        }
      }
    };
    // `initial` is intentionally read through cursor()/initialLastSeen only
    // when the store has not been initialised for this simulation.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [
    simulationId,
    mode,
    autoConnect,
    apiClient,
    socketFactory,
    reconnectEnabled,
    maxReconnectAttempts,
    baseReconnectDelayMs,
    maxReconnectDelayMs,
    reconnectNonce,
  ]);

  const sendCommand = useCallback(
    async (command: SimulationCommand, count?: number): Promise<boolean> => {
      const simId = stateRef.current.simulationId;
      if (mode !== "live") {
        dispatch({
          type: "command_failed",
          error: {
            code: "DEMO_MODE",
            message:
              "Simulation controls are off for samples. Write your own brief in the Studio to control a simulation.",
            stage: null,
            status: null,
            correlationId: null,
            findings: [],
          },
        });
        return false;
      }
      if (!simId) {
        dispatch({
          type: "command_failed",
          error: {
            code: "NO_SIMULATION",
            message: "This design has no simulation to control.",
            stage: null,
            status: null,
            correlationId: null,
            findings: [],
          },
        });
        return false;
      }
      if (busyRef.current) return false;
      busyRef.current = true;
      dispatch({ type: "command_started", command });
      try {
        const response = await apiClient.sendSimulationCommand(
          simId,
          command === "fast_forward" && count != null ? { command, count } : { command },
        );
        dispatch({ type: "command_succeeded", response, now: Date.now() });
        return true;
      } catch (error) {
        dispatch({ type: "command_failed", error: friendlyCommandError(error, command) });
        if (isApiError(error) && error.status === 409) {
          // State conflict: refresh authoritative state on the next poll/event.
        }
        return false;
      } finally {
        busyRef.current = false;
      }
    },
    [apiClient, mode],
  );

  const reconnect = useCallback(() => {
    if (mode !== "live" || !simulationId) return;
    setReconnectNonce((value) => value + 1);
  }, [mode, simulationId]);

  const clearCommandError = useCallback(() => dispatch({ type: "clear_command_error" }), []);

  return { ui, sendCommand, reconnect, clearCommandError };
}
