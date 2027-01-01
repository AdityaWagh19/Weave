import {
  ArrowDownToLine,
  CheckCircle2,
  Download,
  FileCode2,
  FileImage,
  FileJson,
  FileText,
  Layers,
  ShieldCheck,
} from "lucide-react";
import { useMemo } from "react";

import { twillMatrix } from "./structures";

const SPEC_ROWS: Array<{ key: string; value: string; prov?: "explicit" | "inferred" | "defaulted" }> = [
  { key: "Product", value: "Scarf", prov: "explicit" },
  { key: "Structure", value: "2/2 twill · 8 × 8", prov: "explicit" },
  { key: "Yarn", value: "Navy & cream · 24 ends/cm, 22 picks/cm", prov: "explicit" },
  { key: "Size & finish", value: "16 × 150 cm · fringed finish", prov: "explicit" },
  { key: "Direction & step", value: "Right · step 1", prov: "defaulted" },
];

const THREADING = [1, 2, 3, 4, 1, 2, 3, 4];
const TREADLING = [1, 2, 3, 4, 1, 2, 3, 4];
// Treadle 1 lifts shafts 2+3, treadle 2 lifts 3+4, treadle 3 lifts 1+4, treadle 4 lifts 1+2.
const TIE_UP = [
  [0, 1, 1, 0],
  [0, 0, 1, 1],
  [1, 0, 0, 1],
  [1, 1, 0, 0],
];

const EXPORTS = [
  { ext: ".weave", label: "Design source file", icon: <FileCode2 size={16} aria-hidden="true" /> },
  { ext: "JSON", label: "Design spec and files", icon: <FileJson size={16} aria-hidden="true" /> },
  { ext: "SVG", label: "Vector cloth preview", icon: <FileImage size={16} aria-hidden="true" /> },
  { ext: "PNG", label: "Cloth preview image", icon: <ArrowDownToLine size={16} aria-hidden="true" /> },
];

export function Bento() {
  const matrix = useMemo(() => twillMatrix(2, 2, 8, 8), []);
  const mismatch = useMemo(() => {
    const cells = new Set<string>();
    for (const pick of [0, 2, 4, 6]) {
      for (const end of [0, 1, 2, 3]) cells.add(`${pick}-${end}`);
    }
    return cells;
  }, []);

  return (
    <section className="bento" aria-labelledby="bento-title">
      <div className="container">
        <header className="bento__head" data-reveal>
          <p className="eyebrow">What happens in between</p>
          <h2 id="bento-title" className="bento__title">
            From plain words to cloth you can check.
          </h2>
          <p className="bento__lede">
            Four parts of one run: the spec, the checks, the loom and the files you keep. Nothing
            hidden in between.
          </p>
        </header>

        <div className="bento__grid">
          {/* 01 · Spec */}
          <article className="bento-tile bento-tile--spec" data-reveal>
            <div className="bento-tile__copy">
              <p className="bento-tile__eyebrow">
                <FileText size={14} aria-hidden="true" /> 01 · Spec
              </p>
              <h3 className="bento-tile__title">Turn a brief into a real spec</h3>
              <p className="bento-tile__text">
                Write the object, structure, yarns, repeat and finish in everyday words. WEAVE
                lays out the design field by field and marks what you stated, what it inferred and
                what it filled in by default.
              </p>
            </div>
            <div className="bento-spec" aria-label="Design fields from the sample scarf run">
              <div className="bento-spec__head">
                <span className="bento-spec__dot" aria-hidden="true" />
                Design spec · Navy &amp; cream twill scarf
              </div>
              <ul className="bento-spec__rows">
                {SPEC_ROWS.map((row) => (
                  <li key={row.key}>
                    <span className="bento-spec__key">{row.key}</span>
                    <span className="bento-spec__val">{row.value}</span>
                    {row.prov ? <span className={`prov prov--${row.prov}`}>{row.prov}</span> : null}
                  </li>
                ))}
              </ul>
            </div>
          </article>

          {/* 02 · Checks */}
          <article className="bento-tile bento-tile--checks" data-reveal>
            <div className="bento-tile__copy">
              <p className="bento-tile__eyebrow">
                <ShieldCheck size={14} aria-hidden="true" /> 02 · Checks
              </p>
              <h3 className="bento-tile__title">Catch problems before the loom</h3>
              <p className="bento-tile__text">
                WEAVE checks every rule before any loom motion. Each finding names the rule,
                explains the problem, and points to exact end and pick coordinates. Nothing is
                silently ignored.
              </p>
            </div>
            <div className="bento-finding" aria-label="A real check finding from the failing symmetry sample">
              <div className="bento-finding__head">
                <code>VAL-SYM-002</code>
                <span className="finding-card__sev">error</span>
                <span className="bento-finding__status">Check failed</span>
              </div>
              <p className="bento-finding__msg">
                The pattern is not vertically symmetrical. 16 cells do not match their mirrored
                cell.
              </p>
              <div className="bento-finding__body">
                <div className="bento-matrix" role="img" aria-label="8 by 8 twill pattern with 16 mismatch cells outlined in red">
                  {matrix.map((row, y) =>
                    row.map((cell, x) => (
                      <span
                        key={`${x}-${y}`}
                        className={`bento-matrix__cell ${cell ? "is-warp" : "is-weft"} ${
                          mismatch.has(`${y}-${x}`) ? "is-mismatch" : ""
                        }`}
                      />
                    )),
                  )}
                </div>
                <div className="bento-finding__coords">
                  <span className="bento-finding__coords-label">Coordinates · 16</span>
                  <code>pick 0 · end 0</code>
                  <code>pick 0 · end 1</code>
                  <code>pick 0 · end 2</code>
                  <span className="bento-finding__more">+13 more</span>
                </div>
              </div>
            </div>
          </article>

          {/* 03 · Draft & simulation */}
          <article className="bento-tile bento-tile--draft" data-reveal>
            <div className="bento-tile__copy">
              <p className="bento-tile__eyebrow">
                <Layers size={14} aria-hidden="true" /> 03 · Draft &amp; simulation
              </p>
              <h3 className="bento-tile__title">Watch each pick run on the loom</h3>
              <p className="bento-tile__text">
                The draft and interactive 3D loom show what each pick does before any cloth exists.
                Orbit the loom, try a close-up, or play back the picks. It is a simplified view,
                not a claim of physical accuracy.
              </p>
            </div>
            <div className="bento-draft" aria-label="Draft panels and simulation summary from the sample scarf run">
              <div className="bento-draft__row">
                <span className="bento-draft__label">Threading</span>
                <div className="bento-draft__cells" aria-hidden="true">
                  {THREADING.map((value, index) => (
                    <span key={index}>{value}</span>
                  ))}
                </div>
              </div>
              <div className="bento-draft__row">
                <span className="bento-draft__label">Tie-up</span>
                <div className="bento-tieup" aria-hidden="true">
                  {TIE_UP.flatMap((row, r) =>
                    row.map((on, c) => <span key={`${r}-${c}`} className={on ? "is-on" : undefined} />),
                  )}
                </div>
              </div>
              <div className="bento-draft__row">
                <span className="bento-draft__label">Treadling</span>
                <div className="bento-draft__cells" aria-hidden="true">
                  {TREADLING.map((value, index) => (
                    <span key={index}>{value}</span>
                  ))}
                </div>
              </div>
              <div className="bento-draft__foot">
                <CheckCircle2 size={14} aria-hidden="true" />
                Simulation complete · 48 events · matches the pattern
              </div>
            </div>
            <p className="bento-tile__note">
              Draft from the sample scarf run: 4 shafts, 4 treadles, 8 picks.
            </p>
          </article>

          {/* 04 · Exports */}
          <article className="bento-tile bento-tile--exports" data-reveal>
            <div className="bento-tile__copy">
              <p className="bento-tile__eyebrow">
                <Download size={14} aria-hidden="true" /> 04 · Exports
              </p>
              <h3 className="bento-tile__title">Keep files you can inspect</h3>
              <p className="bento-tile__text">
                Save the design as .weave source, JSON data, an SVG preview or a PNG image. Your
                files stay on your computer.
              </p>
            </div>
            <ul className="bento-exports" aria-label="Export formats">
              {EXPORTS.map((item) => (
                <li key={item.ext} className="bento-export">
                  <span className="bento-export__icon" aria-hidden="true">
                    {item.icon}
                  </span>
                  <span className="bento-export__text">
                    <code>{item.ext}</code>
                    <span>{item.label}</span>
                  </span>
                </li>
              ))}
            </ul>
            <p className="bento-tile__note">
              Every export comes from the same checked run, so the files match what you see.
            </p>
          </article>
        </div>
      </div>
    </section>
  );
}
