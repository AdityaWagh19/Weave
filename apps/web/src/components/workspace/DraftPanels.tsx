import clsx from "clsx";
import { Layers, Play } from "lucide-react";
import { memo } from "react";

import type { LoomState } from "../../types";
import type { Coord } from "../../lib/findings";
import { clamp, type NormalizedDraft } from "../../lib/matrix";
import { EmptyState } from "../ui";
import { Collapsible } from "./WorkspacePrimitives";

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
      <section id="draft" className="studio-panel" aria-labelledby="draft-title">
        <header className="studio-panel__head">
          <h2 id="draft-title" className="studio-panel__title">
            Draft
          </h2>
        </header>
        <div className="ws-panel">
          <EmptyState tone="mist" icon={<Layers size={22} />} title="No draft for this design">
            WEAVE only makes a draft after a 2D pattern passes the checks. Without one there is no
            threading, lift plan or simulation.
          </EmptyState>
        </div>
      </section>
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
  const liveTotal = Math.max(1, state?.total_picks ?? rows);
  const liveStateText = state
    ? `Live state: pick ${Math.min(liveTotal, state.current_pick ?? 0)} of ${liveTotal} · ${
        liveShafts.length > 0
          ? liveShafts.map((up, index) => `S${index + 1} ${up ? "raised" : "lowered"}`).join(", ")
          : "shaft positions not reported"
      }`
    : "";

  return (
    <section id="draft" className="studio-panel" aria-labelledby="draft-title">
      <header className="studio-panel__head">
        <h2 id="draft-title" className="studio-panel__title">
          Draft
        </h2>
        <p className="studio-panel__meta">
          {draft.shaftCount} shafts · {draft.treadleCount} treadles ·{" "}
          {draft.verificationStatus ?? (/invalid|fail|error/.test(verification) ? "invalid" : "read-only")}
        </p>
      </header>
      <div className="ws-panel draft-card">
        <Collapsible className="draft-facts-details" summary="Draft facts">
          <dl className="draft-facts" aria-label="Draft details">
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
                {draft.profileVersion ? (
                  <span className="draft-fact__meta"> v{draft.profileVersion}</span>
                ) : null}
              </dd>
            </div>
            <div className="draft-fact">
              <dt>Realization</dt>
              <dd>
                {draft.realization
                  ? draft.realization.replace(/_/g, " ").replace(/\+/g, " + ")
                  : "not reported"}
              </dd>
            </div>
            <div className="draft-fact">
              <dt>Verification</dt>
              <dd>{draft.verificationStatus ?? "Not reported"}</dd>
            </div>
            {draft.heddleCapacity != null || draft.reedWidthMm != null ? (
              <div className="draft-fact">
                <dt>Heddle &amp; reed limits</dt>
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
                  No lift plan was returned, so this view derives one from the tie-up and treadling.
                </dd>
              </div>
            ) : null}
          </dl>
        </Collapsible>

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
                      }${selected ? ", selected" : ""}${active ? ", current pick" : ""}`}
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
                        {treadle != null ? `T${treadle}` : "–"}
                      </span>
                    </button>
                  );
                })}
              </div>
            ) : (
              <p className="draft-panel__empty">
                No treadling was reported. This draft uses a direct lift plan only.
              </p>
            )}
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
                No tie-up was reported. This draft uses a direct lift plan only.
              </p>
            )}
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
                              }${selected ? ", selected" : ""}${active ? ", current pick" : ""}`}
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
                No lift plan was returned or could be derived for this draft.
              </p>
            )}
            {liveStateText ? (
              <p className="draft-panel__foot meta-text">{liveStateText}</p>
            ) : null}
          </section>
        </div>
      </div>
    </section>
  );
}

export const DraftPanels = memo(DraftPanelsView);
