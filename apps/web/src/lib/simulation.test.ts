import { describe, expect, it } from "vitest";

import {
  createInitialSimulationState,
  dedupeSortEvents,
  simulationReducer,
  transportCapabilities,
} from "./simulation";

const event = (seq: number, fields: Record<string, unknown> = {}) => ({
  sequence_number: seq,
  event_type: "step",
  pick_index: seq,
  phase: "beat_up",
  payload: {},
  ...fields,
});

describe("simulation state synchronization", () => {
  it("sorts events and drops duplicate sequence numbers", () => {
    const result = dedupeSortEvents([
      event(3),
      event(1),
      event(3),
      event(2),
      { nonsense: true },
    ]);
    expect(result.map((item) => item.sequence_number)).toEqual([1, 2, 3]);
  });

  it("ignores duplicate and stale server events while advancing on new ones", () => {
    let state = createInitialSimulationState("sim_1", { status: "running" });
    state = simulationReducer(state, { type: "ws_open" });
    state = simulationReducer(state, {
      type: "ws_message",
      message: { type: "event", ...event(1) },
      now: 100,
    });
    state = simulationReducer(state, {
      type: "ws_message",
      message: { type: "event", ...event(1) },
      now: 101,
    });
    expect(state.lastSeen).toBe(1);
    expect(state.events).toHaveLength(1);
    expect(state.duplicatesIgnored).toBe(1);

    state = simulationReducer(state, {
      type: "ws_message",
      message: { type: "event", ...event(2) },
      now: 102,
    });
    expect(state.lastSeen).toBe(2);
    expect(state.events.map((item) => item.sequence_number)).toEqual([1, 2]);
    expect(state.connection).toBe("open");
  });

  it("does not roll authoritative state backwards on a stale reconnect snapshot", () => {
    let state = createInitialSimulationState("sim_2", { status: "running" });
    state = simulationReducer(state, {
      type: "ws_message",
      message: { type: "event", ...event(1) },
    });
    state = simulationReducer(state, {
      type: "ws_message",
      message: { type: "event", ...event(2) },
    });
    const before = state.lastSeen;
    state = simulationReducer(state, {
      type: "ws_message",
      message: {
        type: "snapshot",
        sequence_number: 1,
        state: { phase: "idle", last_sequence_number: 1 },
        status: "created",
      },
    });
    expect(state.lastSeen).toBe(before);
    expect(state.staleSnapshotsIgnored).toBe(1);
    expect(state.runStatus).toBe("running");
  });

  it("transitions connection state on reconnectable close and clears on open", () => {
    let state = createInitialSimulationState("sim_3");
    state = simulationReducer(state, { type: "connect" });
    expect(state.connection).toBe("connecting");
    state = simulationReducer(state, {
      type: "ws_closed",
      code: 1006,
      reason: "network lost",
      willReconnect: true,
    });
    expect(state.connection).toBe("reconnecting");
    expect(state.reconnectAttempt).toBe(1);
    state = simulationReducer(state, { type: "ws_open" });
    expect(state.connection).toBe("open");
    expect(state.reconnectAttempt).toBe(0);
  });

  it("clears cloth result fields when a reset response returns status created", () => {
    let state = createInitialSimulationState("sim_4", {
      status: "completed",
      state: { phase: "completed", execution_status: "stopped" } as never,
      matches: true,
      finalMatrix: [
        [1, 0],
        [0, 1],
      ],
      finalMatrixHash: "abc",
    });
    state = simulationReducer(state, {
      type: "command_succeeded",
      response: {
        simulation_id: "sim_4",
        status: "created",
        ok: false,
        matches: false,
        events: [],
        state: { phase: "idle", execution_status: "stopped", last_sequence_number: 0 } as never,
        final_matrix: null,
        final_matrix_hash: null,
      },
    });
    expect(state.runStatus).toBe("created");
    expect(state.matches).toBeNull();
    expect(state.finalMatrix).toBeNull();
    expect(state.finalMatrixHash).toBeNull();
  });

  it("does not treat a false matches flag on a running snapshot as a completed result", () => {
    const state = simulationReducer(createInitialSimulationState("sim_5", { status: "running" }), {
      type: "ws_message",
      message: {
        type: "snapshot",
        sequence_number: 1,
        status: "running",
        matches: false,
        state: { phase: "shedding", execution_status: "running", last_sequence_number: 1 },
      },
    });
    expect(state.matches).toBeNull();
    expect(state.runStatus).toBe("running");
  });

  it("maps backend simulation allowlists to transport capabilities", () => {
    const created = transportCapabilities("created", {
      phase: "idle",
      next_operation: null,
      current_pick: 0,
      total_picks: 16,
    });
    expect(created).toMatchObject({
      primary: "run",
      canRun: true,
      canStep: true,
      canForward: true,
      canPause: false,
      canResume: false,
      canStop: true,
      canReset: true,
    });

    const completed = transportCapabilities("completed", {
      phase: "completed",
      next_operation: null,
      current_pick: 16,
      total_picks: 16,
    });
    expect(completed).toMatchObject({
      primary: "replay",
      terminal: true,
      canRun: false,
      canStep: false,
      canForward: false,
      canPause: false,
      canResume: false,
      canStop: false,
      canReset: true,
    });

    const paused = transportCapabilities("paused", { phase: "idle", execution_status: "paused" });
    expect(paused).toMatchObject({
      primary: "resume",
      canRun: false,
      canStep: false,
      canForward: false,
      canResume: true,
      canPause: false,
      canStop: true,
      canReset: true,
    });

    const runningUnsafe = transportCapabilities("running", {
      phase: "shedding",
      next_operation: "insert_weft",
      current_pick: 2,
      total_picks: 8,
    });
    expect(runningUnsafe.canPause).toBe(false);
    expect(runningUnsafe.canStop).toBe(false);
    expect(runningUnsafe.canStep).toBe(true);
    expect(runningUnsafe.canForward).toBe(true);

    const interrupted = transportCapabilities("interrupted");
    expect(interrupted).toMatchObject({
      primary: "replay",
      canRun: false,
      canStep: false,
      canStop: false,
      canReset: true,
    });
  });

  it("rejects commands in demo mode without mutating backend state", () => {
    const state = createInitialSimulationState("sim_demo");
    const next = simulationReducer(state, {
      type: "command_failed",
      error: {
        code: "DEMO_MODE",
        message: "demo",
        stage: null,
        status: null,
        correlationId: null,
        findings: [],
      },
    });
    expect(next.commandError?.code).toBe("DEMO_MODE");
    expect(next.state).toBeNull();
  });
});
