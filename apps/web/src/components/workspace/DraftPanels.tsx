import clsx from "clsx";
import { Eye, Layers, Lock, Play } from "lucide-react";
import { memo } from "react";

import type { LoomState } from "../../types";
import type { Coord } from "../../lib/findings";
import { clamp, type NormalizedDraft } from "../../lib/matrix";
import { EmptyState, StatusChip } from "../ui";
import { Tag, WorkspaceSection } from "./WorkspacePrimitives";

export interface DraftPanelsProps {
  draft: NormalizedDraft;
  rows: number;
  columns: number;
  selection: Coord | null;
  onSelect: (coord: Coord) => void;
  state?: LoomState | null;
}

const SHAFT_TONES = 5;

function shaftTone(shaft: number): string {
  const index = ((shaft - 1) % SHAFT_TONES + SHAFT_TONES) % SHAFT_TONES;
  return `shaft-tone-${index}`;
}

function DraftPanelsView({ draft, rows, columns, selection, onSelect, state }: DraftPanelsProps) {
  if (!draft.present) {
    return (
      <WorkspaceSection
        id="draft"
        index="02"
        eyebrow="Draft"
        title="Threading, tie-up & lift plan."
        titleId="draft-title"
      >
        <div className="ws-panel">
          <EmptyState tone="mist" icon={<Layers size={22} />} title="No draft in this result">
            A draft is only generated after a pattern passes validation. Without one there is no
            threading, lift plan or simulation.
          </EmptyState>
        </div>
      </WorkspaceSection>
    );
  }

  const shaftIds = Array.from({ length: Math.max(1, draft.shaftCount) }, (_, index) => index + 1);
  const treadleIds =
    draft.tieUp.treadleIds.length > 0
      ? draft.tieUp.treadleIds
      : Array.from({ length: Math.max(0, draft.treadleCount) }, (_, index) => index + 1);
  const pickCount = Math.max(rows, draft.rows ?? 0, draft.treadling?.length ?? 0);
  const endCount = Math.max(columns, draft.threading?.length ?? 0);
  const selectedPick = selection?.y ?? null;
  const selectedEnd = selection?.x ?? null;
  const liveShafts = state?.shaft_positions ?? [];
  const livePick = state?.current_pick ?? null;

  const verification = (draft.verificationStatus ?? "").toLowerCase();
  const verificationTone = /invalid|fail|error/.test(verification) ? "error" : verification ? "ok" : "neutral";
  const liveStateText = state
    ? `Live state: pick ${Math.min(state.total_picks ?? rows, (state.current_pick ?? 0) + 1)} · ${
        liveShafts.length > 0
          ? liveShafts.map((up, index) => `S${index + 1} ${up ? "raised" : "lowered"}`).join(", ")
          : "shaft positions not reported"
      }`
    : "Live shaft positions appear once a simulation state is available.";

  return (
    <WorkspaceSection
      id="draft"
      index="02"
      eyebrow="Draft"
      title="Threading, tie-up & lift plan."
      titleId="draft-title"
      lede="The loom plan exactly as the server generated it. A direct lift plan and tie-up + treadling describe the same cloth; the browser never rebuilds or edits the draft."
      meta={
        <>
          <Tag>
            <Lock size={12} aria-hidden="true" /> Read-only
          </Tag>
          {draft.draftId ? (
            <Tag mono title={draft.draftId}>
              {draft.draftId}
            </Tag>
          ) : null}
        </>
      }
    >
      <div className="ws-panel draft-card">
        <dl className="draft-facts" aria-label="Draft capability and profile">
          <div className="draft-fact">
            <dt>Shafts used</dt>
            <dd>
              {draft.shaftCount}
              {draft.maxShafts != null ? (
                <span className="draft-fact__meta"> / {draft.maxShafts} available</span>
              ) : null}
            </dd>
          </div>
          <div className="draft-fact">
            <dt>Treadles used</dt>
            <dd>
              {draft.treadleCount}
              {draft.maxTreadles != null ? (
                <span className="draft-fact__meta"> / {draft.maxTreadles} available</span>
              ) : null}
            </dd>
          </div>
          <div className="draft-fact">
            <dt>Loom profile</dt>
            <dd>
              {draft.profileId ?? "not reported"}
              {draft.profileVersion ? <span className="draft-fact__meta"> v{draft.profileVersion}</span> : null}
            </dd>
          </div>
          <div className="draft-fact">
            <dt>Realization</dt>
            <dd>{draft.realization ? draft.realization.replace(/_/g, " ").replace(/\+/g, " + ") : "not reported"}</dd>
          </div>
          <div className="draft-fact">
            <dt>Draft verification</dt>
            <dd>
              <StatusChip
                tone={verificationTone as "ok" | "error" | "neutral"}
                symbol={verificationTone === "ok" ? "✓" : verificationTone === "error" ? "✕" : "–"}
                size="sm"
              >
                {draft.verificationStatus ?? "Not reported"}
              </StatusChip>
            </dd>
          </div>
          {draft.heddleCapacity != null || draft.reedWidthMm != null ? (
            <div className="draft-fact">
              <dt>Heddle & reed limits</dt>
              <dd>
                {draft.heddleCapacity != null ? `${draft.heddleCapacity} heddles` : "heddles not reported"}
                <span className="draft-fact__meta"> · </span>
                {draft.reedWidthMm != null ? `${draft.reedWidthMm} mm reed` : "reed not reported"}
              </dd>
            </div>
          ) : null}
          {draft.liftPlanSource === "derived" ? (
            <div className="draft-fact draft-fact--note">
              <dt>Lift plan</dt>
              <dd>
                The server didn&apos;t return a lift plan, so this view derives it from the tie-up and
                treadling.
              </dd>
            </div>
          ) : null}
        </dl>

        <div className="draft-grid">
          {/* THREADING ------------------------------------------------------ */}
          <section className="draft-panel draft-panel--threading" aria-labelledby="threading-title">
            <div className="draft-panel__head">
              <h3 id="threading-title" className="draft-panel__title">
                <span className="draft-panel__letter">A</span> Threading
              </h3>
              <span className="meta-text">
                {draft.threading ? `${draft.threading.length} ends → shafts` : "not reported"}
              </span>
            </div>
            {draft.threading && draft.threading.length > 0 ? (
              <div className="threading-scroll" role="group" aria-label="Threading by end">
                {Array.from({ length: endCount }).map((_, endIndex) => {
                  const shaft = draft.threading?.[endIndex] ?? 0;
                  const selected = selectedEnd === endIndex;
                  return (
                    <button
                      key={endIndex}
                      type="button"
                      className={clsx(
                        "threading-cell",
                        shaft > 0 ? shaftTone(shaft) : "shaft-tone-empty",
                        selected && "is-selected",
                      )}
                      aria-label={`End ${endIndex + 1}: ${shaft > 0 ? `shaft ${shaft}` : "no shaft assigned"}${
                        selected ? ", selected" : ""
                      }`}
                      aria-pressed={selected}
                      onClick={() =>
                        onSelect({ x: endIndex, y: clamp(selection?.y ?? 0, 0, Math.max(0, rows - 1)) })
                      }
                    >
                      <span className="threading-cell__shaft">{shaft > 0 ? `S${shaft}` : "–"}</span>
                      <span className="threading-cell__end">{endIndex + 1}</span>
                    </button>
                  );
                })}
              </div>
            ) : (
              <p className="draft-panel__empty">Threading wasn&apos;t returned for this draft.</p>
            )}
            <p className="draft-panel__foot meta-text">
              One column per end (warp). Selected end{" "}
              {selectedEnd != null
                ? `${selectedEnd + 1} · shaft ${draft.threading?.[selectedEnd] ?? "—"}`
                : "—"}
              .
            </p>
          </section>

          {/* TREADLING ------------------------------------------------------ */}
          <section className="draft-panel draft-panel--treadling" aria-labelledby="treadling-title">
            <div className="draft-panel__head">
              <h3 id="treadling-title" className="draft-panel__title">
                <span className="draft-panel__letter">B</span> Treadling
              </h3>
              <span className="meta-text">
                {draft.treadling ? `${draft.treadling.length} picks → treadles` : "not reported"}
              </span>
            </div>
            {draft.treadling && draft.treadling.length > 0 ? (
              <div className="treadling-list" role="group" aria-label="Treadling by pick">
                {Array.from({ length: pickCount }).map((_, pickIndex) => {
                  const treadle = draft.treadling?.[pickIndex];
                  const selected = selectedPick === pickIndex;
                  const active = livePick === pickIndex;
                  return (
                    <button
                      key={pickIndex}
                      type="button"
                      className={clsx(
                        "treadling-row",
                        selected && "is-selected",
                        active && "is-active-pick",
                        treadle == null && "is-empty",
                      )}
                      aria-label={`Pick ${pickIndex + 1}: ${
                        treadle != null ? `treadle ${treadle}` : "no treadle"
                      }${selected ? ", selected" : ""}${active ? ", backend current pick" : ""}`}
                      aria-pressed={selected}
                      onClick={() =>
                        onSelect({
                          x: clamp(selection?.x ?? 0, 0, Math.max(0, columns - 1)),
                          y: pickIndex,
                        })
                      }
                    >
                      <span className="treadling-row__pick">
                        {active ? <Play size={10} aria-hidden="true" fill="currentColor" /> : null}P
                        {pickIndex + 1}
                      </span>
                      <span className="treadling-row__bar" aria-hidden="true" />
                      <span className="treadling-row__treadle">
                        {treadle != null ? `T${treadle}` : "—"}
                      </span>
                    </button>
                  );
                })}
              </div>
            ) : (
              <p className="draft-panel__empty">
                No treadle realization was reported — this draft uses a direct lift plan only.
              </p>
            )}
            <p className="draft-panel__foot meta-text">
              One row per pick (weft). Selected pick{" "}
              {selectedPick != null
                ? `${selectedPick + 1} · treadle ${draft.treadling?.[selectedPick] ?? "—"}`
                : "—"}
              .
            </p>
          </section>

          {/* TIE-UP --------------------------------------------------------- */}
          <section className="draft-panel draft-panel--tieup" aria-labelledby="tieup-title">
            <div className="draft-panel__head">
              <h3 id="tieup-title" className="draft-panel__title">
                <span className="draft-panel__letter">C</span> Tie-up
              </h3>
              <span className="meta-text">
                {draft.tieUp.present
                  ? `${treadleIds.length} treadles × ${shaftIds.length} shafts`
                  : "not reported"}
              </span>
            </div>
            {draft.tieUp.present ? (
              <div className="tieup-scroll" role="region" aria-label="Tie-up grid" tabIndex={0}>
                <table className="tieup-table">
                  <caption className="sr-only">
                    Tie-up: which shafts are raised by each treadle. Rows are treadles, columns are
                    shafts.
                  </caption>
                  <thead>
                    <tr>
                      <th scope="col">T \ S</th>
                      {shaftIds.map((shaft) => (
                        <th key={shaft} scope="col" className={shaftTone(shaft)}>
                          S{shaft}
                        </th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {treadleIds.map((treadle) => {
                      const selected = selectedPick != null && draft.treadling?.[selectedPick] === treadle;
                      return (
                        <tr key={treadle} className={clsx(selected && "is-selected")}>
                          <th scope="row">T{treadle}</th>
                          {shaftIds.map((shaft) => {
                            const tied = draft.tieUp.byTreadle.get(treadle)?.has(shaft) ?? false;
                            return (
                              <td key={shaft} className={clsx(tied && "is-tied")}>
                                <span
                                  className="tieup-mark"
                                  aria-label={`Treadle ${treadle}, shaft ${shaft}: ${tied ? "tied" : "not tied"}`}
                                >
                                  {tied ? "●" : "·"}
                                </span>
                              </td>
                            );
                          })}
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            ) : (
              <p className="draft-panel__empty">
                No tie-up was reported — the draft is realized with a direct lift plan only.
              </p>
            )}
            <p className="draft-panel__foot meta-text">
              Rows are treadles, columns are shafts. A filled mark means the treadle lifts that shaft.
            </p>
          </section>

          {/* LIFT PLAN ------------------------------------------------------ */}
          <section className="draft-panel draft-panel--liftplan" aria-labelledby="liftplan-title">
            <div className="draft-panel__head">
              <h3 id="liftplan-title" className="draft-panel__title">
                <span className="draft-panel__letter">D</span> Lift plan
              </h3>
              <span className="meta-text">
                {draft.liftPlan.size > 0
                  ? `${draft.liftPlan.size} picks × ${shaftIds.length} shafts`
                  : "not reported"}
              </span>
            </div>
            {draft.liftPlan.size > 0 ? (
              <div className="liftplan-scroll" role="region" aria-label="Lift plan grid" tabIndex={0}>
                <table className="liftplan-table">
                  <caption className="sr-only">
                    Lift plan: shafts raised for every pick. Rows are picks, columns are shafts.
                  </caption>
                  <thead>
                    <tr>
                      <th scope="col">Pick</th>
                      {shaftIds.map((shaft) => (
                        <th key={shaft} scope="col" className={shaftTone(shaft)}>
                          S{shaft}
                        </th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {Array.from({ length: pickCount }).map((_, pickIndex) => {
                      const lift = draft.liftPlan.get(pickIndex) ?? new Set<number>();
                      const selected = selectedPick === pickIndex;
                      const active = livePick === pickIndex;
                      const liveRow = active && liveShafts.length > 0;
                      return (
                        <tr
                          key={pickIndex}
                          className={clsx(selected && "is-selected", active && "is-active-pick")}
                        >
                          <th scope="row">
                            <button
                              type="button"
                              className="liftplan-pick"
                              aria-label={`Pick ${pickIndex + 1}: shafts ${
                                [...lift].sort((a, b) => a - b).join(", ") || "none"
                              }${selected ? ", selected" : ""}${active ? ", backend current pick" : ""}`}
                              aria-pressed={selected}
                              onClick={() =>
                                onSelect({
                                  x: clamp(selection?.x ?? 0, 0, Math.max(0, columns - 1)),
                                  y: pickIndex,
                                })
                              }
                            >
                              {active ? <Play size={9} aria-hidden="true" fill="currentColor" /> : null}
                              {pickIndex + 1}
                            </button>
                          </th>
                          {shaftIds.map((shaft, shaftIndex) => {
                            const up = lift.has(shaft);
                            const shownLive = liveRow ? Boolean(liveShafts[shaftIndex]) : null;
                            return (
                              <td
                                key={shaft}
                                className={clsx(
                                  "liftplan-cell",
                                  up && "is-up",
                                  shownLive === true && "is-live-up",
                                )}
                                title={`Pick ${pickIndex + 1}, shaft ${shaft}: ${up ? "raised" : "lowered"}`}
                              >
                                <span aria-hidden="true">{up ? "●" : "·"}</span>
                                <span className="sr-only">{up ? "raised" : "lowered"}</span>
                              </td>
                            );
                          })}
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            ) : (
              <p className="draft-panel__empty">
                No lift plan was returned, and none could be derived, for this draft.
              </p>
            )}
            <p className="draft-panel__foot meta-text">
              Rows are picks, columns are shafts; filled means raised. {liveStateText}
            </p>
          </section>
        </div>

        <div className="draft-legend" aria-label="Draft legend">
          <Eye size={14} aria-hidden="true" />
          <span>Selected pick and end stay highlighted across all four panels and the matrix.</span>
          <span className="draft-legend__spacer" />
          <span className="meta-text">
            {state
              ? `Backend shaft positions: ${
                  liveShafts.length > 0
                    ? liveShafts
                        .map((up, index) => `S${index + 1} ${up ? "raised" : "lowered"}`)
                        .join(", ")
                    : "not reported"
                }`
              : "Live shaft positions appear here once a simulation state is available."}
          </span>
        </div>
      </div>
    </WorkspaceSection>
  );
}

export const DraftPanels = memo(DraftPanelsView);
