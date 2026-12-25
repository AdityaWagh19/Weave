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
  { ext: ".weave", label: "Canonical DSL source", icon: <FileCode2 size={16} aria-hidden="true" /> },
  { ext: "JSON", label: "Spec, artifacts and hashes", icon: <FileJson size={16} aria-hidden="true" /> },
  { ext: "SVG", label: "Vector preview rendering", icon: <FileImage size={16} aria-hidden="true" /> },
  { ext: "PNG", label: "Raster preview image", icon: <ArrowDownToLine size={16} aria-hidden="true" /> },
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
          <p className="eyebrow">Everything in between</p>
          <h2 id="bento-title" className="bento__title">
            Everything you need to move from intent to cloth.
          </h2>
          <p className="bento__lede">
            Four honest steps from a written brief to artifacts you can hold and check — with no
            black boxes in between.
          </p>
        </header>

        <div className="bento__grid">
          {/* 01 — Spec */}
          <article className="bento-tile bento-tile--spec" data-reveal>
            <div className="bento-tile__copy">
              <p className="bento-tile__eyebrow">
                <FileText size={14} aria-hidden="true" /> 01 · Spec
              </p>
              <h3 className="bento-tile__title">Turn a brief into a real spec</h3>
              <p className="bento-tile__text">
                Write the object, structure, yarns, repeat and finish in everyday words. WEAVE lays
                out the creative spec field by field — and marks what was stated, inferred or
                defaulted.
              </p>
            </div>
            <div className="bento-spec" aria-label="DesignSpec fields from the frozen scarf run">
              <div className="bento-spec__head">
                <span className="bento-spec__dot" aria-hidden="true" />
                DesignSpec · dsg_demo_scarf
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

          {/* 02 — Validation */}
          <article className="bento-tile bento-tile--checks" data-reveal>
            <div className="bento-tile__copy">
              <p className="bento-tile__eyebrow">
                <ShieldCheck size={14} aria-hidden="true" /> 02 · Validation
              </p>
              <h3 className="bento-tile__title">Catch constraints before the loom</h3>
              <p className="bento-tile__text">
                Rules run deterministically in the core. Every finding names the rule, explains the
                problem and points at exact end and pick coordinates — nothing is silently ignored.
              </p>
            </div>
            <div className="bento-finding" aria-label="A real validation finding from the invalid symmetry sample">
              <div className="bento-finding__head">
                <code>VAL-SYM-002</code>
                <span className="finding-card__sev">error</span>
                <span className="bento-finding__status">Failed validation</span>
              </div>
              <p className="bento-finding__msg">
                Matrix does not satisfy vertical symmetry (M[j,i] == M[j,E-1-i]); 16 mismatching
                cell(s).
              </p>
              <div className="bento-finding__body">
                <div className="bento-matrix" role="img" aria-label="8 by 8 twill matrix with 16 mismatching cells outlined in red">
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

          {/* 03 — Draft & simulation */}
          <article className="bento-tile bento-tile--draft" data-reveal>
            <div className="bento-tile__copy">
              <p className="bento-tile__eyebrow">
                <Layers size={14} aria-hidden="true" /> 03 · Draft &amp; simulation
              </p>
              <h3 className="bento-tile__title">See every pick commit</h3>
              <p className="bento-tile__text">
                A deterministic draft and simulation show what each pick does before any cloth
                exists. The 3D loom is a simplified visualization, not a physical-accuracy claim.
              </p>
            </div>
            <div className="bento-draft" aria-label="Draft panels and simulation summary from the frozen scarf run">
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
                Simulation completed · 48 events · matches pattern
              </div>
            </div>
            <p className="bento-tile__note">
              Draft shown from the frozen scarf run: 4 shafts, 4 treadles, 8 picks.
            </p>
          </article>

          {/* 04 — Artifacts */}
          <article className="bento-tile bento-tile--exports" data-reveal>
            <div className="bento-tile__copy">
              <p className="bento-tile__eyebrow">
                <Download size={14} aria-hidden="true" /> 04 · Artifacts
              </p>
              <h3 className="bento-tile__title">Keep artifacts you can inspect</h3>
              <p className="bento-tile__text">
                Take the brief away as .weave source, a JSON bundle, SVG or PNG. Designs and
                artifacts stay local — in SQLite and files on your machine.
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
              Every export comes from the same validated run — nothing is rewritten in the browser.
            </p>
          </article>
        </div>
      </div>
    </section>
  );
}
