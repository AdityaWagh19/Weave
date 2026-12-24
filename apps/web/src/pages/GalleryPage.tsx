import clsx from "clsx";
import { ArrowUpRight, FlaskConical, Sparkles } from "lucide-react";
import { motion } from "motion/react";

import { ClayCloud, YarnSpool } from "../components/Brand";
import { StatusChip } from "../components/ui";
import { DEMO_ENTRIES } from "../lib/demoMeta";
import { usePrefersReducedMotion } from "../lib/hooks";

export function GalleryPage() {
  const reduced = usePrefersReducedMotion();
  return (
    <div className="gallery-page" data-testid="gallery-page">
      <div className="page-inner">
        <header className="gallery-hero">
          <div>
            <p className="eyebrow">
              <span className="eyebrow__index">✳</span>Sample gallery
            </p>
            <h1 className="page-hero-title">
              Real outputs,
              <br />
              frozen for exploring.
            </h1>
            <p className="section-lede">
              These eight fixtures were produced by the local deterministic core —
              <code>BaselineAdapter</code> → <code>DesignSession</code> → pattern, validation, draft,
              simulation and creative preview — then frozen as JSON matching the <code>DesignRun</code>{" "}
              contract. They load with no backend and are always labelled as sample data.
            </p>
            <div className="hero-actions">
              <a href="#/studio" className="btn btn--primary btn--lg">
                <Sparkles size={17} aria-hidden="true" /> Weave your own
              </a>
              <a href="#/demo/scarf" className="btn btn--ghost btn--lg">
                Open the scarf sample <ArrowUpRight size={16} aria-hidden="true" />
              </a>
            </div>
          </div>
          <div className="gallery-hero__art" aria-hidden="true">
            <ClayCloud width={200} className="float-a" />
            <YarnSpool width={104} palette="lavender" className="float-c" />
            <span className="gallery-hero__badge">
              <FlaskConical size={16} /> deterministic fixtures
            </span>
          </div>
        </header>

        <div className="sample-banner" role="note">
          <span className="sample-banner__badge" aria-hidden="true">
            ✳
          </span>
          <p>
            <strong>Sample data, not live backend state.</strong> Simulation controls are replaced by a
            recorded-trace scrubber; exports are generated from the frozen fixture in your browser. Open
            the live studio with the API running to weave a new brief.
          </p>
          <a href="#/studio" className="text-link">
            Open live studio
          </a>
        </div>

        <div className="gallery-grid">
          {DEMO_ENTRIES.map((entry, index) => (
            <motion.a
              key={entry.key}
              href={`#/demo/${entry.key}`}
              className={clsx("gallery-card", `wash-${entry.wash}`)}
              data-testid={`gallery-card-${entry.key}`}
              initial={reduced ? false : { opacity: 0, y: 26 }}
              whileInView={{ opacity: 1, y: 0 }}
              viewport={{ once: true, margin: "-40px" }}
              transition={{ duration: reduced ? 0 : 0.55, delay: reduced ? 0 : (index % 4) * 0.06, ease: [0.16, 1, 0.3, 1] }}
              whileHover={reduced ? undefined : { y: -5 }}
            >
              <div className="gallery-card__top">
                <span className="gallery-card__index">{String(index + 1).padStart(2, "0")}</span>
                <StatusChip tone={entry.tone} symbol={entry.tone === "ok" ? "✓" : entry.tone === "error" ? "✕" : "!"} size="sm">
                  {entry.badge}
                </StatusChip>
              </div>
              <span className="gallery-card__kicker">{entry.kicker}</span>
              <h2 className="gallery-card__name">{entry.name}</h2>
              <p className="gallery-card__prompt">“{entry.prompt}”</p>
              <p className="gallery-card__blurb">{entry.blurb}</p>
              <span className="gallery-card__cta">
                Inspect artifacts <ArrowUpRight size={16} aria-hidden="true" />
              </span>
            </motion.a>
          ))}
        </div>

        <section className="gallery-notes">
          <h2 className="section-title">What the set covers</h2>
          <div className="gallery-notes__grid">
            <div className="gallery-note wash-mint">
              <h3>Full pipeline runs</h3>
              <p>
                Scarf, cushion, throw, apron and placemat each carry a DesignSpec, DSL, IR, matrix,
                validation report, draft, completed simulation, preview SVG and artifact hashes.
              </p>
            </div>
            <div className="gallery-note wash-peach">
              <h3>Validation with coordinates</h3>
              <p>
                The invalid-symmetry sample fails pattern validation with exact end/pick coordinates.
                Click a finding to highlight it in the matrix — no draft or simulation is produced.
              </p>
            </div>
            <div className="gallery-note wash-lavender">
              <h3>Refusals without invention</h3>
              <p>
                The waffle request is reported as unsupported with the supported family list, and the
                vague request stops for clarification. Neither fabricates a structure.
              </p>
            </div>
          </div>
        </section>
      </div>
    </div>
  );
}
