import clsx from "clsx";
import { ArrowUpRight, FlaskConical, Sparkles } from "lucide-react";
import { useEffect, useMemo, useState } from "react";

import { WovenPuff, ClayMascot, StitchMark, YarnSpool } from "../components/Brand";
import { StatusChip } from "../components/ui";
import { loadDemoData } from "../lib/demo";
import { DEMO_ENTRIES, type DemoEntry } from "../lib/demoMeta";
import type { DesignRun } from "../types";

function PreviewSvg({ svg }: { svg: string }) {
  const src = useMemo(() => `data:image/svg+xml;charset=utf-8,${encodeURIComponent(svg)}`, [svg]);
  return (
    <img
      className="gallery-card__img"
      src={src}
      alt=""
      width={148}
      height={148}
      loading="lazy"
      decoding="async"
    />
  );
}

function statusLabel(entry: DemoEntry): string {
  return entry.key === "invalid-symmetry" ? "Failed validation" : entry.badge;
}

function statusSymbol(entry: DemoEntry): string {
  return entry.tone === "ok" ? "✓" : entry.tone === "error" ? "✕" : "!";
}

function emptyReason(key: string): string {
  if (key === "invalid-symmetry") return "Validation failed before any draft was made.";
  if (key === "clarify") return "The run stopped to ask a concrete question.";
  return "The requested structure is outside the R1 registry.";
}

function PreviewFrame({
  entry,
  run,
  loading,
}: {
  entry: DemoEntry;
  run?: DesignRun;
  loading: boolean;
}) {
  const svg = run?.preview_svg ?? "";
  if (loading) {
    return (
      <div className="gallery-card__preview gallery-card__preview--loading" aria-hidden="true">
        <span className="gallery-card__skeleton" />
      </div>
    );
  }
  if (svg) {
    return (
      <div className={clsx("gallery-card__preview", `wash-${entry.wash}`)}>
        <PreviewSvg svg={svg} />
      </div>
    );
  }
  return (
    <div className={clsx("gallery-card__preview gallery-card__preview--empty", `wash-${entry.wash}`)}>
      <div className="gallery-card__empty">
        <span className="gallery-card__empty-mark" aria-hidden="true">
          {entry.tone === "error" ? "✕" : "!"}
        </span>
        <span className="gallery-card__empty-title">No preview produced</span>
        <span className="gallery-card__empty-sub">{emptyReason(entry.key)}</span>
      </div>
    </div>
  );
}

export function GalleryPage() {
  const [runs, setRuns] = useState<Record<string, DesignRun> | null>(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    let cancelled = false;
    loadDemoData()
      .then((data) => {
        if (!cancelled) setRuns(data.runs);
      })
      .catch(() => {
        if (!cancelled) setFailed(true);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  return (
    <div className="gallery-view" data-testid="gallery-page">
      <header className="page-hero">
        <div className="container page-hero__inner">
          <div className="page-hero__copy">
            <p className="eyebrow">Sample gallery</p>
            <h1 className="page-hero__title">
              Real briefs, frozen
              <br />
              for exploring.
            </h1>
            <p className="page-hero__lede">
              Eight frozen fixtures produced by the local deterministic core — brief, spec, draft,
              simulation and preview — bundled as JSON. They load with no backend and are always
              labelled as sample data.
            </p>
            <div className="page-hero__actions">
              <a href="#/demo" className="btn btn--primary btn--lg">
                <Sparkles size={16} aria-hidden="true" />
                Open the guided demo
              </a>
              <a href="#/demo/scarf" className="btn btn--secondary btn--lg">
                Open the scarf sample
                <ArrowUpRight size={15} aria-hidden="true" />
              </a>
            </div>
            <p className="page-hero__meta">
              <FlaskConical size={14} aria-hidden="true" /> Deterministic fixtures · no live backend
              needed
            </p>
          </div>
          <div className="page-hero__art gallery-hero__art" aria-hidden="true">
            <WovenPuff className="gallery-hero__cloud float-a" width={136} />
            <YarnSpool className="gallery-hero__spool float-c" width={84} palette="lavender" />
            <StitchMark className="gallery-hero__star float-b" width={22} tone="solar" />
            <ClayMascot className="gallery-hero__mascot" width={176} mood="wave" />
          </div>
        </div>
      </header>

      <div className="container gallery-view__body">
        <div className="sample-banner" role="note">
          <span className="sample-banner__mark" aria-hidden="true">
            ✳
          </span>
          <p>
            <strong>Sample data, not live backend state.</strong> Simulation playback uses a
            recorded trace, and exports are generated from the frozen fixture in your browser. To
            weave a new brief, run the local API and open the live studio.
          </p>
          <a href="#/studio" className="sample-banner__link">
            Open the live studio <ArrowUpRight size={14} aria-hidden="true" />
          </a>
        </div>

        {failed ? (
          <p className="gallery-view__notice" role="status">
            Preview images could not be loaded from the bundled fixture. The sample cards below
            still open the frozen runs.
          </p>
        ) : null}

        <div className="gallery-grid">
          {DEMO_ENTRIES.map((entry, index) => (
            <a
              key={entry.key}
              href={`#/demo/${entry.key}`}
              className="gallery-card"
              data-testid={`gallery-card-${entry.key}`}
            >
              <PreviewFrame
                entry={entry}
                run={runs?.[entry.designId]}
                loading={runs === null && !failed}
              />
              <div className="gallery-card__body">
                <div className="gallery-card__top">
                  <span className="gallery-card__index">{String(index + 1).padStart(2, "0")}</span>
                  <span className="gallery-card__kicker">{entry.kicker}</span>
                  <StatusChip tone={entry.tone} symbol={statusSymbol(entry)} size="sm">
                    {statusLabel(entry)}
                  </StatusChip>
                </div>
                <h2 className="gallery-card__name">{entry.name}</h2>
                <p className="gallery-card__prompt">“{entry.prompt}”</p>
                <p className="gallery-card__blurb">{entry.blurb}</p>
                <span className="gallery-card__cta">
                  Inspect artifacts <ArrowUpRight size={16} aria-hidden="true" />
                </span>
              </div>
            </a>
          ))}
        </div>

        <section className="gallery-notes" aria-labelledby="gallery-notes-title">
          <h2 id="gallery-notes-title" className="gallery-notes__title">
            What the set covers
          </h2>
          <div className="gallery-notes__grid">
            <div className="gallery-note wash-mint">
              <h3>Complete runs</h3>
              <p>
                Scarf, cushion, throw, apron and placemat each carry a DesignSpec, canonical DSL,
                IR, matrix, validation report, draft, completed simulation, preview SVG and artifact
                hashes.
              </p>
            </div>
            <div className="gallery-note wash-peach">
              <h3>Checks with coordinates</h3>
              <p>
                The invalid-symmetry sample fails pattern validation with exact end and pick
                coordinates. No draft, simulation or preview is produced for it — and nothing is
                repaired silently.
              </p>
            </div>
            <div className="gallery-note wash-lavender">
              <h3>Refusals without invention</h3>
              <p>
                The waffle request is reported as unsupported with the supported family list, and
                the vague request stops for clarification. Neither fabricates a structure.
              </p>
            </div>
          </div>
        </section>
      </div>
    </div>
  );
}
