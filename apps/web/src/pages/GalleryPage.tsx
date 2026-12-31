import { ArrowDown, ArrowUpRight } from "lucide-react";
import { useEffect, useMemo, useState } from "react";

import {
  WovenPuff,
  ClayMascot,
  StitchMark,
  YarnSpool,
  ThreadLoop,
  WovenKnotBuddy,
} from "../components/Brand";
import { EndToEndDemo } from "../components/demo/EndToEndDemo";
import { loadDemoData } from "../lib/demo";
import { DEMO_ENTRIES, type DemoEntry } from "../lib/demoMeta";
import { prefersReducedMotion } from "../lib/hooks";
import type { DesignRun } from "../types";

function previewDataUrl(svg: string): string {
  return `data:image/svg+xml;charset=utf-8,${encodeURIComponent(svg)}`;
}

function SampleClothTile({ run }: { run: DesignRun }) {
  const svg = run.preview_svg ?? "";
  const src = useMemo(() => (svg ? previewDataUrl(svg) : null), [svg]);
  if (!src) return null;
  const width = run.preview?.width ?? 8;
  const height = run.preview?.height ?? 8;
  const ratio = Math.min(2, Math.max(0.75, width / Math.max(1, height)));
  return (
    <span className="sample-card__tile" style={{ aspectRatio: `${ratio}` }}>
      <img
        className="sample-card__cloth"
        src={src}
        alt=""
        loading="lazy"
        decoding="async"
        draggable={false}
      />
    </span>
  );
}

function EdgeProp({ entry }: { entry: DemoEntry }) {
  if (entry.art === "loop") {
    return <ThreadLoop className="sample-card__prop" width={118} />;
  }
  if (entry.art === "knot") {
    return <WovenKnotBuddy className="sample-card__prop" width={112} palette="iris" />;
  }
  return <YarnSpool className="sample-card__prop" width={108} palette="peach" />;
}

function SampleTray({
  entry,
  run,
  loading,
}: {
  entry: DemoEntry;
  run?: DesignRun;
  loading: boolean;
}) {
  if (loading) {
    return (
      <div className="sample-card__tray sample-card__tray--loading" aria-hidden="true">
        <span className="sample-card__skeleton" />
      </div>
    );
  }
  if (run?.preview_svg) {
    return (
      <div className="sample-card__tray">
        <SampleClothTile run={run} />
      </div>
    );
  }
  return (
    <div className="sample-card__tray">
      <EdgeProp entry={entry} />
    </div>
  );
}

function jumpToWalkthrough() {
  const target = document.getElementById("guided-walkthrough");
  if (!target) return;
  target.scrollIntoView({
    behavior: prefersReducedMotion() ? "auto" : "smooth",
    block: "start",
  });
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
            <p className="eyebrow">Samples</p>
            <h1 className="page-hero__title">See how a brief becomes cloth.</h1>
            <p className="page-hero__lede">
              Open a finished sample to explore its pattern, draft, loom and checks.
            </p>
            <div className="page-hero__actions">
              <a href="#/demo/scarf" className="btn btn--primary btn--lg">
                Open the scarf sample
                <ArrowUpRight size={16} aria-hidden="true" />
              </a>
              <a
                href="#guided-walkthrough"
                className="btn btn--secondary btn--lg"
                onClick={(event) => {
                  event.preventDefault();
                  jumpToWalkthrough();
                }}
              >
                <ArrowDown size={16} aria-hidden="true" />
                Walk through the steps
              </a>
            </div>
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
        {failed ? (
          <p className="gallery-view__notice" role="status">
            Previews could not be loaded. The cards below still open each sample.
          </p>
        ) : null}

        <div className="gallery-grid">
          {DEMO_ENTRIES.map((entry) => (
            <a
              key={entry.key}
              href={`#/demo/${entry.key}`}
              className="gallery-card sample-card"
              data-testid={`gallery-card-${entry.key}`}
            >
              <SampleTray
                entry={entry}
                run={runs?.[entry.designId]}
                loading={runs === null && !failed}
              />
              <div className="sample-card__body">
                <div className="sample-card__title-row">
                  <h2 className="sample-card__name">{entry.name}</h2>
                  <ArrowUpRight className="sample-card__arrow" size={18} aria-hidden="true" />
                </div>
                <p className="sample-card__meta">{entry.meta}</p>
                <p className="sample-card__summary">{entry.summary}</p>
              </div>
            </a>
          ))}
        </div>
      </div>

      <section
        id="guided-walkthrough"
        className="gallery-walkthrough"
        data-testid="guided-demo-page"
        aria-labelledby="guided-walkthrough-title"
      >
        <div className="container">
          <header className="gallery-walkthrough__head">
            <p className="eyebrow">Guided walkthrough</p>
            <h2 id="guided-walkthrough-title" className="gallery-walkthrough__title">
              One brief, start to finish.
            </h2>
            <p className="gallery-walkthrough__lede">
              Follow the navy scarf from one sentence to checked cloth.
            </p>
          </header>
          <EndToEndDemo variant="full" />
        </div>
      </section>

      <div className="container gallery-view__tail">
        <section className="gallery-studio-cta" aria-labelledby="gallery-studio-title">
          <div className="gallery-studio-cta__copy">
            <h2 id="gallery-studio-title" className="gallery-studio-cta__title">
              Ready to weave your own?
            </h2>
            <p className="gallery-studio-cta__lede">
              Write a brief in the studio and watch it become checked cloth.
            </p>
          </div>
          <div className="gallery-studio-cta__actions">
            <a href="#/studio" className="btn btn--primary btn--lg">
              Open the studio
              <ArrowUpRight size={16} aria-hidden="true" />
            </a>
          </div>
        </section>
      </div>
    </div>
  );
}
