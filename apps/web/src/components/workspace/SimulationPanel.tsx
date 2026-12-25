import clsx from "clsx";
import {
  ChevronLeft,
  ChevronRight,
  CircleStop,
  FastForward,
  Pause,
  Play,
  PlayCircle,
  RotateCcw,
  SkipForward,
  Wifi,
  WifiOff,
  X,
} from "lucide-react";
import { useId, useMemo, useState } from "react";

import type { ErrorInfo } from "../../api";
import type { SimulationCommand, SimulationEvent } from "../../types";
import { eventTypeOf, isRecord } from "../../lib/matrix";
import type { SimulationUiState } from "../../lib/simulation";
import type { LoomVisualModel } from "../loom/loomModel";
import { EmptyState, Hint, StatusChip } from "../ui";
import { Tag } from "./WorkspacePrimitives";

const CONNECTION_META: Record<
  SimulationUiState["connection"],
  { label: string; tone: "ok" | "warn" | "error" | "info" | "neutral"; symbol: string }
> = {
  idle: { label: "Stream idle", tone: "neutral", symbol: "○" },
  connecting: { label: "Connecting…", tone: "info", symbol: "◌" },
  open: { label: "Live stream", tone: "ok", symbol: "●" },
  reconnecting: { label: "Reconnecting…", tone: "warn", symbol: "↻" },
  closed: { label: "Stream closed", tone: "warn", symbol: "○" },
  error: { label: "Stream error", tone: "error", symbol: "✕" },
};

export interface SimulationControlsProps {
  ui: SimulationUiState;
  model: LoomVisualModel;
  mode: "live" | "demo";
  simulationId: string | null;
  onCommand: (command: SimulationCommand, count?: number) => void | Promise<boolean>;
  onReconnect: () => void;
  onClearCommandError?: () => void;
}

export function SimulationControls({
  ui,
  model,
  mode,
  simulationId,
  onCommand,
  onReconnect,
  onClearCommandError,
}: SimulationControlsProps) {
  const countId = useId();
  const [count, setCount] = useState(4);
  const busy = ui.busyCommand;
  const conn = CONNECTION_META[ui.connection] ?? CONNECTION_META.idle;
  const hasSimulation = Boolean(simulationId);
  const disabled = !hasSimulation || busy != null;
  const effectiveStatus = ui.runStatus ?? model.runStatus ?? (model.phase === "idle" ? "created" : model.phase);
  const statusTone = /fail|fault|error/.test(effectiveStatus)
    ? "error"
    : effectiveStatus === "completed"
      ? "ok"
      : effectiveStatus === "paused"
        ? "warn"
        : "info";
  const statusSymbol = /fail|fault|error/.test(effectiveStatus)
    ? "✕"
    : effectiveStatus === "completed"
      ? "✓"
      : effectiveStatus === "paused"
        ? "⏸"
        : effectiveStatus === "created"
          ? "○"
          : "◐";

  const fire = (command: SimulationCommand, withCount?: number) => {
    if (disabled) return;
    void onCommand(command, withCount);
  };

  if (!hasSimulation) {
    return (
      <div className="sim-panel" data-testid="simulation-controls">
        <EmptyState tone="mist" icon={<PlayCircle size={22} />} title="No simulation session in this result">
          {mode === "demo"
            ? "This sample doesn't include a simulation."
            : "A simulation session is created once a draft passes validation. There's nothing to command yet."}
        </EmptyState>
      </div>
    );
  }

  return (
    <div className="sim-panel" data-testid="simulation-controls">
      <dl className="sim-status-grid" aria-label="Simulation status">
        <div className="sim-status">
          <dt>Run status</dt>
          <dd>
            <StatusChip tone={statusTone as "error" | "ok" | "warn" | "info"} symbol={statusSymbol} size="sm">
              {effectiveStatus}
            </StatusChip>
          </dd>
        </div>
        <div className="sim-status">
          <dt>Phase</dt>
          <dd>
            <StatusChip
              tone={model.phase === "faulted" ? "error" : model.phase === "completed" ? "ok" : "info"}
              symbol={model.phaseSymbol}
              size="sm"
            >
              {model.phaseLabel}
            </StatusChip>
          </dd>
        </div>
        <div className="sim-status">
          <dt>Pick</dt>
          <dd className="sim-status__value">
            {model.totalPicks > 0 ? `${model.pickDisplay} / ${model.totalPicks}` : "–"}
          </dd>
        </div>
        <div className="sim-status">
          <dt>Execution</dt>
          <dd className="sim-status__value">{model.executionStatus || "—"}</dd>
        </div>
        {mode === "live" ? (
          <div className="sim-status">
            <dt>Event stream</dt>
            <dd>
              <StatusChip tone={conn.tone} symbol={conn.symbol} size="sm" pulse={ui.connection === "open"}>
                {conn.label}
                {ui.connection === "reconnecting" ? ` (attempt ${ui.reconnectAttempt})` : ""}
              </StatusChip>
            </dd>
          </div>
        ) : (
          <div className="sim-status">
            <dt>Event source</dt>
            <dd>
              <StatusChip tone="info" symbol="●" size="sm">
                Recorded sample trace
              </StatusChip>
            </dd>
          </div>
        )}
        <div className="sim-status">
          <dt>Cursor</dt>
          <dd className="sim-status__value">sequence {ui.lastSeen}</dd>
        </div>
      </dl>

      <p className="sim-ids">
        <span className="sim-ids__label">Session</span>
        <code className="code-pill">{simulationId}</code>
        {ui.duplicatesIgnored > 0 ? (
          <span className="meta-text" data-testid="duplicates-ignored">
            {ui.duplicatesIgnored} duplicate or out-of-order{" "}
            {ui.duplicatesIgnored === 1 ? "event" : "events"} ignored
          </span>
        ) : null}
        {ui.staleSnapshotsIgnored > 0 ? (
          <span className="meta-text">{ui.staleSnapshotsIgnored} stale snapshots ignored</span>
        ) : null}
      </p>

      {mode === "live" ? (
        <>
          {ui.connectionError || ui.connection === "reconnecting" || ui.connection === "closed" || ui.connection === "error" ? (
            <div className="sim-connection-alert" role="status">
              <div className="sim-connection-alert__text">
                {ui.connection === "reconnecting" ? (
                  <WifiOff size={16} aria-hidden="true" />
                ) : (
                  <Wifi size={16} aria-hidden="true" />
                )}
                <div>
                  <p>
                    <strong>
                      {ui.connection === "reconnecting"
                        ? `Reconnecting after event ${ui.lastSeen}…`
                        : ui.connection === "closed"
                          ? "Event stream closed."
                          : ui.connection === "error"
                            ? "Event stream error."
                            : "Event stream notice."}
                    </strong>{" "}
                    {ui.connectionError ??
                      "Reconnecting replays from the last seen event; duplicates are ignored."}
                  </p>
                  {ui.connection === "reconnecting" ? (
                    <p className="meta-text">
                      Retries back off automatically. The last confirmed state stays on screen, and
                      commands still work over REST.
                    </p>
                  ) : null}
                </div>
              </div>
              <button type="button" className="btn btn--ghost btn--sm" onClick={onReconnect}>
                <RotateCcw size={14} aria-hidden="true" /> Reconnect now
              </button>
            </div>
          ) : null}

          <div className="sim-controls" role="group" aria-label="Simulation commands">
            <Hint label="Start the simulation session (run)">
              <button
                type="button"
                className="btn btn--primary btn--sm"
                disabled={disabled}
                onClick={() => fire("run")}
                aria-label="Run simulation"
              >
                {busy === "run" ? <span className="spinner" aria-hidden="true" /> : <Play size={15} aria-hidden="true" />}
                Run
              </button>
            </Hint>
            <Hint label="Advance one complete pick (step)">
              <button
                type="button"
                className="btn btn--ghost btn--sm"
                disabled={disabled}
                onClick={() => fire("step")}
                aria-label="Step one pick"
              >
                {busy === "step" ? <span className="spinner" aria-hidden="true" /> : <SkipForward size={15} aria-hidden="true" />}
                Step
              </button>
            </Hint>
            <div className="sim-ff">
              <label htmlFor={countId} className="sr-only">
                Picks to advance on fast-forward
              </label>
              <input
                id={countId}
                type="number"
                className="input input--count"
                min={1}
                max={100}
                step={1}
                value={count}
                onChange={(event) => {
                  const next = Number(event.target.value);
                  setCount(Number.isFinite(next) ? Math.min(100, Math.max(1, Math.trunc(next))) : 1);
                }}
                disabled={disabled}
              />
              <Hint label="Advance up to N picks (fast-forward)">
                <button
                  type="button"
                  className="btn btn--ghost btn--sm"
                  disabled={disabled}
                  onClick={() => fire("fast_forward", count)}
                  aria-label={`Fast-forward up to ${count} picks`}
                >
                  {busy === "fast_forward" ? (
                    <span className="spinner" aria-hidden="true" />
                  ) : (
                    <FastForward size={15} aria-hidden="true" />
                  )}
                  Fast-forward
                </button>
              </Hint>
            </div>
            <Hint label="Pause at a safe phase boundary (pause)">
              <button
                type="button"
                className="btn btn--ghost btn--sm"
                disabled={disabled}
                onClick={() => fire("pause")}
                aria-label="Pause simulation"
              >
                {busy === "pause" ? <span className="spinner" aria-hidden="true" /> : <Pause size={15} aria-hidden="true" />}
                Pause
              </button>
            </Hint>
            <Hint label="Resume a paused simulation (resume)">
              <button
                type="button"
                className="btn btn--ghost btn--sm"
                disabled={disabled}
                onClick={() => fire("resume")}
                aria-label="Resume simulation"
              >
                {busy === "resume" ? <span className="spinner" aria-hidden="true" /> : <PlayCircle size={15} aria-hidden="true" />}
                Resume
              </button>
            </Hint>
            <Hint label="Reset to the starting state for the same draft (reset)">
              <button
                type="button"
                className="btn btn--ghost btn--sm"
                disabled={disabled}
                onClick={() => fire("reset")}
                aria-label="Reset simulation"
              >
                {busy === "reset" ? <span className="spinner" aria-hidden="true" /> : <RotateCcw size={15} aria-hidden="true" />}
                Reset
              </button>
            </Hint>
            <Hint label="Stop the simulation (stop)">
              <button
                type="button"
                className="btn btn--ghost btn--sm"
                disabled={disabled}
                onClick={() => fire("stop")}
                aria-label="Stop simulation"
              >
                {busy === "stop" ? <span className="spinner" aria-hidden="true" /> : <CircleStop size={15} aria-hidden="true" />}
                Stop
              </button>
            </Hint>
          </div>

          {busy ? (
            <p className="sim-pending" role="status" aria-live="polite">
              <span className="spinner" aria-hidden="true" /> Sending <code className="code-pill">{busy}</code>{" "}
              to the server — waiting for the confirmed response…
            </p>
          ) : null}

          {ui.commandError ? (
            <div className="sim-command-error" role="alert">
              <div>
                <p>
                  <strong>Command rejected: {ui.commandError.code}</strong>
                </p>
                <p>{ui.commandError.message}</p>
                <p className="meta-text">
                  {ui.commandError.status != null ? `HTTP ${ui.commandError.status}` : ""}
                  {ui.commandError.stage ? ` · stage ${ui.commandError.stage}` : ""}
                  {ui.commandError.correlationId ? ` · correlation ${ui.commandError.correlationId}` : ""}
                </p>
              </div>
              {onClearCommandError ? (
                <button
                  type="button"
                  className="icon-btn"
                  aria-label="Dismiss command error"
                  onClick={onClearCommandError}
                >
                  <X size={15} aria-hidden="true" />
                </button>
              ) : null}
            </div>
          ) : null}

          <p className="sim-note">
            Commands go to the server, and this view updates only from its response and the event
            stream — nothing is assumed locally. A command the server disallows comes back as a reported
            fault.
          </p>
        </>
      ) : (
        <p className="sim-note sim-note--demo" role="note">
          Sample data is read-only: live commands are off because there&apos;s no server session behind
          this fixture. Use the recorded trace below to step through the saved events — nothing here
          runs the simulator.
        </p>
      )}
    </div>
  );
}

/* ------------------------------------------------------------------------- */
/* Demo trace scrubber                                                       */
/* ------------------------------------------------------------------------- */

export function DemoTraceScrubber({
  events,
  traceIndex,
  onTraceChange,
  stateAtTrace,
  traceLabel,
}: {
  events: SimulationEvent[];
  traceIndex: number;
  onTraceChange: (index: number) => void;
  stateAtTrace: string;
  traceLabel: string;
}) {
  const sliderId = useId();
  if (events.length === 0) return null;
  const max = events.length;
  const clampedIndex = Math.min(max, Math.max(0, traceIndex));
  const event = clampedIndex > 0 ? events[clampedIndex - 1] : null;
  return (
    <div className="trace-scrubber" data-testid="trace-scrubber">
      <div className="trace-scrubber__head">
        <div>
          <p className="eyebrow">Recorded trace · sample only</p>
          <h4 className="trace-scrubber__title">{traceLabel}</h4>
        </div>
        <Tag mono testId="trace-position">
          {clampedIndex} / {max} events
        </Tag>
      </div>
      <label htmlFor={sliderId} className="sr-only">
        Trace position — recorded events applied
      </label>
      <input
        id={sliderId}
        type="range"
        className="range"
        min={0}
        max={max}
        step={1}
        value={clampedIndex}
        onChange={(event_) => onTraceChange(Number(event_.target.value))}
        aria-valuetext={`After ${clampedIndex} of ${max} recorded events: ${stateAtTrace}`}
      />
      <div className="trace-scrubber__controls">
        <button
          type="button"
          className="btn btn--ghost btn--sm"
          onClick={() => onTraceChange(Math.max(0, clampedIndex - 1))}
          disabled={clampedIndex <= 0}
        >
          <ChevronLeft size={14} aria-hidden="true" /> Prev event
        </button>
        <button
          type="button"
          className="btn btn--ghost btn--sm"
          onClick={() => onTraceChange(Math.min(max, clampedIndex + 1))}
          disabled={clampedIndex >= max}
        >
          Next event <ChevronRight size={14} aria-hidden="true" />
        </button>
        <button type="button" className="btn btn--quiet btn--sm" onClick={() => onTraceChange(max)}>
          Jump to end
        </button>
        <button type="button" className="btn btn--quiet btn--sm" onClick={() => onTraceChange(0)}>
          Back to start
        </button>
      </div>
      <p className="trace-scrubber__event" aria-live="polite">
        {event ? (
          <>
            <code className="code-pill">#{String(event.sequence_number).padStart(3, "0")}</code>{" "}
            <span className="event-chip">{event.event_type}</span>
            {event.pick_index != null ? (
              <span className="meta-text"> pick {event.pick_index + 1}</span>
            ) : null}
            {event.operation ? <span className="meta-text"> · {event.operation}</span> : null}
            <span className="meta-text"> — {stateAtTrace}</span>
          </>
        ) : (
          <span className="meta-text">
            Start of the recorded trace: idle state reconstructed from the fixture; no events applied.
          </span>
        )}
      </p>
      <p className="trace-scrubber__note">
        Applies the saved events in order for viewing only. It doesn&apos;t issue commands or run the
        simulator.
      </p>
    </div>
  );
}

/* ------------------------------------------------------------------------- */
/* Simulation log                                                            */
/* ------------------------------------------------------------------------- */

const PAYLOAD_KEYS = [
  "row",
  "to_phase",
  "from_phase",
  "current_pick",
  "completed_pick",
  "committed_row_count",
  "fabric_length_picks",
  "raised_shafts",
  "lift_set",
  "weft_inserted",
  "to_status",
  "from_status",
  "matches",
  "final_matrix_hash",
  "fault_kind",
  "reason",
  "message",
  "next_operation",
];

export function summarizePayload(payload: Record<string, unknown> | null | undefined): string {
  if (!payload || Object.keys(payload).length === 0) return "—";
  const parts: string[] = [];
  for (const key of PAYLOAD_KEYS) {
    if (!(key in payload) || payload[key] == null) continue;
    const value = payload[key];
    if (Array.isArray(value)) parts.push(`${key}=[${value.join(",")}]`);
    else if (typeof value === "string" && value.length > 26 && /hash/.test(key))
      parts.push(`${key}=${value.slice(0, 10)}…`);
    else if (typeof value === "object") parts.push(`${key}=${JSON.stringify(value)}`);
    else parts.push(`${key}=${String(value)}`);
    if (parts.length >= 4) break;
  }
  if (parts.length === 0) {
    const [key, value] = Object.entries(payload)[0];
    parts.push(
      `${key}=${isRecord(value) || Array.isArray(value) ? JSON.stringify(value).slice(0, 40) : String(value)}`,
    );
  }
  return parts.join(" · ");
}

function eventCategory(type: string): "commit" | "phase" | "command" | "fault" | "snapshot" | "completion" | "other" {
  const value = type.toLowerCase();
  if (value === "pick_commit" || value === "pick_committed") return "commit";
  if (value === "phase_transition") return "phase";
  if (value === "completion") return "completion";
  if (value.includes("fault") || value.includes("error")) return "fault";
  if (value.includes("snapshot")) return "snapshot";
  if (["step", "fast_forward", "advance", "pause", "resume", "reset", "stop", "start", "run"].includes(value))
    return "command";
  return "other";
}

export function SimulationLog({
  events,
  lastSeen,
  maxRows = 200,
}: {
  events: SimulationEvent[];
  lastSeen: number;
  maxRows?: number;
}) {
  const [filter, setFilter] = useState<"all" | "commit" | "phase" | "command" | "fault">("all");
  const filterId = useId();
  const counts = useMemo(() => {
    const result = { commit: 0, phase: 0, command: 0, fault: 0 };
    for (const event of events) {
      const category = eventCategory(eventTypeOf(event));
      if (category in result) result[category as keyof typeof result] += 1;
    }
    return result;
  }, [events]);

  const filtered = useMemo(() => {
    const list =
      filter === "all"
        ? events
        : events.filter((event) => eventCategory(eventTypeOf(event)) === filter);
    return list.slice(-maxRows).reverse();
  }, [events, filter, maxRows]);

  const hidden = events.length - Math.min(events.length, filtered.length);

  return (
    <div className="sim-log" data-testid="simulation-log">
      <div className="sim-log__head">
        <div>
          <h4 className="sim-log__title">Simulation log</h4>
          <p className="meta-text">
            {events.length} {events.length === 1 ? "event" : "events"} · last seen sequence {lastSeen} ·
            newest first
          </p>
        </div>
        <div className="sim-log__filter">
          <label htmlFor={filterId} className="sr-only">
            Filter simulation events
          </label>
          <select
            id={filterId}
            className="select select--sm"
            value={filter}
            onChange={(event) => setFilter(event.target.value as typeof filter)}
          >
            <option value="all">All events ({events.length})</option>
            <option value="phase">Phase transitions ({counts.phase})</option>
            <option value="commit">Pick commits ({counts.commit})</option>
            <option value="command">Commands ({counts.command})</option>
            <option value="fault">Faults ({counts.fault})</option>
          </select>
        </div>
      </div>
      {events.length === 0 ? (
        <EmptyState tone="mist" title="No simulation events yet">
          Events appear here as the server streams them, or replays them after a reconnect.
        </EmptyState>
      ) : filtered.length === 0 ? (
        <p className="muted sim-log__empty">No events match this filter.</p>
      ) : (
        <>
          {hidden > 0 ? (
            <p className="meta-text sim-log__truncated">
              Showing the latest {Math.min(maxRows, filtered.length)} of{" "}
              {filter === "all" ? events.length : "matching"} events.
            </p>
          ) : null}
          <ol className="event-list" aria-label="Simulation events, newest first">
            {filtered.map((event) => {
              const type = eventTypeOf(event);
              const category = eventCategory(type);
              return (
                <li
                  key={`${event.sequence_number}-${type}`}
                  className="event-row"
                  data-sequence={event.sequence_number}
                >
                  <span className="event-row__seq">#{String(event.sequence_number).padStart(3, "0")}</span>
                  <span className="event-row__type">
                    <span className={clsx("event-chip", `event-chip--${category}`)}>{event.event_type}</span>
                  </span>
                  <span className="event-row__summary">{summarizePayload(event.payload)}</span>
                  <span className="event-row__meta">
                    {event.pick_index != null ? `pick ${event.pick_index + 1}` : "—"}
                    {event.operation ? ` · ${event.operation}` : ""}
                    {event.phase ? ` · ${event.phase}` : ""}
                  </span>
                </li>
              );
            })}
          </ol>
        </>
      )}
    </div>
  );
}

export type { ErrorInfo };
