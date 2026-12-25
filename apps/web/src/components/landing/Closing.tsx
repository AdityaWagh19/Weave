import { ArrowRight, ArrowUpRight, Check } from "lucide-react";
import type { CSSProperties } from "react";

import { ClayMascot, StitchMark } from "../Brand";

/* -------------------------------------------------------------------------- */
/* Lavender full-bleed band                                                    */
/* -------------------------------------------------------------------------- */

const BAND_SQUARES: Array<{ x: string; y: string; size: number; rot: number; tone: string; radius: number }> = [
  { x: "6%", y: "14%", size: 64, rot: -14, tone: "sq--violet", radius: 14 },
  { x: "14%", y: "64%", size: 96, rot: 9, tone: "sq--mist", radius: 18 },
  { x: "23%", y: "20%", size: 38, rot: 18, tone: "sq--white", radius: 10 },
  { x: "31%", y: "78%", size: 58, rot: -8, tone: "sq--violet", radius: 12 },
  { x: "47%", y: "8%", size: 44, rot: 12, tone: "sq--white", radius: 10 },
  { x: "62%", y: "82%", size: 66, rot: -16, tone: "sq--mist", radius: 14 },
  { x: "72%", y: "12%", size: 54, rot: -10, tone: "sq--violet", radius: 12 },
  { x: "84%", y: "58%", size: 108, rot: 7, tone: "sq--violet", radius: 18 },
  { x: "92%", y: "20%", size: 40, rot: 22, tone: "sq--white", radius: 10 },
  { x: "3%", y: "84%", size: 46, rot: 16, tone: "sq--white", radius: 12 },
];

export function LavenderBand() {
  return (
    <section className="lav-band" aria-labelledby="lav-band-title">
      <div className="lav-band__shapes" aria-hidden="true">
        {BAND_SQUARES.map((square, index) => (
          <span
            key={index}
            className={`lav-band__square ${square.tone}`}
            style={
              {
                left: square.x,
                top: square.y,
                width: square.size,
                height: square.size,
                borderRadius: square.radius,
                "--rot": `${square.rot}deg`,
              } as CSSProperties
            }
          />
        ))}
        <svg className="lav-band__cloud lav-band__cloud--a" viewBox="0 0 120 70" width="120" aria-hidden="true">
          <g fill="#ffffff" opacity="0.82">
            <rect x="12" y="34" width="96" height="28" rx="14" />
            <circle cx="34" cy="36" r="18" />
            <circle cx="58" cy="26" r="22" />
            <circle cx="84" cy="36" r="17" />
          </g>
        </svg>
        <svg className="lav-band__cloud lav-band__cloud--b" viewBox="0 0 120 70" width="92" aria-hidden="true">
          <g fill="#ffffff" opacity="0.7">
            <rect x="12" y="34" width="96" height="28" rx="14" />
            <circle cx="34" cy="36" r="18" />
            <circle cx="58" cy="26" r="22" />
            <circle cx="84" cy="36" r="17" />
          </g>
        </svg>
      </div>

      <div className="container lav-band__inner" data-reveal>
        <h2 id="lav-band-title" className="lav-band__title">
          You can{" "}
          <a href="#/studio" className="lav-band__inline-btn">
            Start with a brief
            <ArrowUpRight size={17} aria-hidden="true" />
          </a>{" "}
          in one sentence.
        </h2>
        <p className="lav-band__lede">
          Say what you want to make and the details you already know. WEAVE&rsquo;s deterministic
          interpreter reads structure, yarns, repeat, size and finish — then shows you the spec it
          understood and where every field came from.
        </p>
      </div>
    </section>
  );
}

/* -------------------------------------------------------------------------- */
/* Built to run on your machine                                                */
/* -------------------------------------------------------------------------- */

const LOCAL_POINTS = [
  {
    strong: "A deterministic core.",
    rest: " The baseline interpreter follows fixed rules — same brief, same spec, same draft, every time.",
  },
  {
    strong: "Local-first by default.",
    rest: " The live studio runs beside you and stores designs in SQLite and artifact files on your machine.",
  },
  {
    strong: "Postgres-ready, not required.",
    rest: " The API can be pointed at Postgres for shared setups; the local release was not exercised against it.",
  },
  {
    strong: "Limits stated up front.",
    rest: " A1 human acceptance is not claimed and domain review is provisional. The 3D loom is a simplified visualization.",
  },
];

export function BuiltLocal() {
  return (
    <section className="local" aria-labelledby="local-title">
      <div className="container local__inner">
        <div className="local__copy" data-reveal>
          <p className="eyebrow">Local first, honest by design</p>
          <h2 id="local-title" className="local__title">
            No account.
            <br />
            No upload.
            <br />
            No hidden model.
          </h2>
          <p className="local__lede">
            WEAVE is a small, inspectable studio, not a hosted black box. Bring a brief, watch the
            spec take shape, question any field and keep the artifacts.
          </p>
          <ul className="local__list">
            {LOCAL_POINTS.map((point) => (
              <li key={point.strong}>
                <span className="local__check" aria-hidden="true">
                  <Check size={14} />
                </span>
                <span>
                  <strong>{point.strong}</strong>
                  {point.rest}
                </span>
              </li>
            ))}
          </ul>
        </div>

        <aside className="local__panel" data-reveal aria-label="Release facts">
          <div className="local__panel-head">
            <span className="local__status-dot" aria-hidden="true" />
            Local release candidate 0.1.0
          </div>
          <dl className="local__facts">
            <div>
              <dt>Runs on</dt>
              <dd>Your machine — local Python API and a browser workspace.</dd>
            </div>
            <div>
              <dt>Stores</dt>
              <dd>SQLite database and artifact files in your own project folder.</dd>
            </div>
            <div>
              <dt>Needs</dt>
              <dd>No account, no upload, no external AI service or API key.</dd>
            </div>
            <div>
              <dt>Samples</dt>
              <dd>Frozen deterministic runs bundled with the app, always labelled as fixtures.</dd>
            </div>
          </dl>
          <div className="local__panel-actions">
            <a href="#/studio" className="btn btn--primary">
              Open the studio
              <ArrowUpRight size={15} aria-hidden="true" />
            </a>
            <a href="#/about" className="btn btn--secondary">
              Read about WEAVE
            </a>
          </div>
        </aside>
      </div>
    </section>
  );
}

/* -------------------------------------------------------------------------- */
/* Final CTA — sky wash, giant clouds, blue clay character                     */
/* -------------------------------------------------------------------------- */

export function FinalCta() {
  return (
    <section className="finale" aria-labelledby="finale-title" data-testid="finale">
      <div className="finale__copy container" data-reveal>
        <StitchMark className="finale__star finale__star--a float-b" width={22} tone="iris" />
        <StitchMark className="finale__star finale__star--b float-c" width={16} tone="peach" />
        <StitchMark className="finale__star finale__star--c float-a" width={18} tone="solar" />
        <h2 id="finale-title" className="finale__title">
          Bring the brief.
          <br />
          WEAVE checks the rest.
        </h2>
        <p className="finale__lede">
          Write it in plain words. Inspect the spec, the checks and every pick — then export the
          artifacts and weave it.
        </p>
        <div className="finale__actions">
          <a href="#/studio" className="btn btn--primary btn--lg">
            Open the studio
            <ArrowUpRight size={16} aria-hidden="true" />
          </a>
          <a href="#/demo" className="finale__link">
            Explore the demo
            <ArrowRight size={15} aria-hidden="true" />
          </a>
        </div>
      </div>

      <div className="finale__scene" aria-hidden="true">
        <svg
          className="finale__clouds-back"
          viewBox="0 0 1440 360"
          preserveAspectRatio="xMidYMax slice"
          focusable="false"
        >
          <g fill="#d6ebff" opacity="0.8">
            <circle cx="40" cy="300" r="206" />
            <circle cx="1360" cy="288" r="216" />
          </g>
          <g fill="#ffffff">
            <circle cx="70" cy="334" r="205" />
            <circle cx="286" cy="376" r="152" />
            <circle cx="1330" cy="326" r="210" />
            <circle cx="1136" cy="372" r="158" />
            <ellipse cx="720" cy="398" rx="430" ry="112" />
            <rect x="0" y="304" width="1440" height="56" />
          </g>
        </svg>
        <div className="finale__mascot">
          <ClayMascot width={296} mood="cheer" />
        </div>
        <svg
          className="finale__clouds-front"
          viewBox="0 0 1440 120"
          preserveAspectRatio="none"
          focusable="false"
        >
          <g fill="#ffffff">
            <circle cx="650" cy="108" r="70" />
            <circle cx="720" cy="96" r="84" />
            <circle cx="796" cy="110" r="68" />
            <rect x="0" y="82" width="1440" height="40" />
          </g>
        </svg>
      </div>
    </section>
  );
}
