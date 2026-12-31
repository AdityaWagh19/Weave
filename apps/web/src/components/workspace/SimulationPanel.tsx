import clsx from "clsx";
import { Pause, Play } from "lucide-react";
import { useId, useMemo, useState } from "react";

import type { ErrorInfo } from "../../api";
import type { SimulationEvent } from "../../types";
import { eventTypeOf, isRecord } from "../../lib/matrix";
import { EmptyState } from "../ui";

/* ------------------------------------------------------------------------- */
/* Sample trace scrubber                                                     */
/* ------------------------------------------------------------------------- */

export function DemoTraceScrubber({
  events,
  traceIndex,
  onTraceChange,
  stateAtTrace,
  traceLabel,
  playback,
}: {
  events: SimulationEvent[];
  traceIndex: number;
  onTraceChange: (index: number) => void;
  stateAtTrace: string;
  traceLabel: string;
  playback?: { playing: boolean; onToggle: () => void };
}) {
  const sliderId = useId();
  if (events.length === 0) return null;
  const max = events.length;
  const clampedIndex = Math.min(max, Math.max(0, traceIndex));
  return (
    <div className="trace-scrubber" data-testid="trace-scrubber">
      <div className="trace-player">
        {playback ? (
          <button
            type="button"
            className="trace-player__play"
            onClick={playback.onToggle}
            aria-label={playback.playing ? "Pause simulation" : "Play simulation"}
          >
            {playback.playing ? (
              <Pause size={14} aria-hidden="true" />
            ) : (
              <Play size={14} aria-hidden="true" />
            )}
          </button>
        ) : null}
        <label htmlFor={sliderId} className="sr-only">
          Simulation position
        </label>
        <input
          id={sliderId}
          type="range"
          className="range trace-player__range"
          min={0}
          max={max}
          step={1}
          value={clampedIndex}
          onChange={(event_) => onTraceChange(Number(event_.target.value))}
          aria-valuetext={`Step ${clampedIndex} of ${max}: ${stateAtTrace}`}
        />
        <span className="trace-player__count" data-testid="trace-position">
          {clampedIndex} / {max}
        </span>
      </div>
      <p className="trace-player__label" aria-live="polite">
        {traceLabel}
      </p>
    </div>
  );
}

/* ------------------------------------------------------------------------- */
/* Simulation log (Details)                                                  */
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
  if (!payload || Object.keys(payload).length === 0) return "–";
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
          Events appear here as the simulation runs.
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
                    {event.pick_index != null ? `pick ${event.pick_index + 1}` : "–"}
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
