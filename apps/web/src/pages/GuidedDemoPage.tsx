import { ArrowUpRight } from "lucide-react";

import { WovenPuff, ClayMascot, StitchMark, FlyingShuttle } from "../components/Brand";
import { EndToEndDemo } from "../components/demo/EndToEndDemo";
import { StatusChip } from "../components/ui";

const STATUS_LEGEND: Array<{
  tone: "ok" | "warn" | "error";
  symbol: string;
  label: string;
  title: string;
  text: string;
}> = [
  {
    tone: "ok",
    symbol: "✓",
    label: "OK",
    title: "Complete run",
    text: "Interpreted, validated, drafted and simulated. Preview, artifacts and exports are all available.",
  },
  {
    tone: "warn",
    symbol: "!",
    label: "Clarify",
    title: "Needs a clarification",
    text: "Something essential was missing. WEAVE stopped and asked a concrete question instead of guessing.",
  },
  {
    tone: "warn",
    symbol: "!",
    label: "Unsupported",
    title: "Outside the registry",
    text: "The requested structure or feature is not in R1. The run lists what is supported and invents nothing.",
  },
  {
    tone: "error",
    symbol: "✕",
    label: "Failed validation",
    title: "Rule violation",
    text: "A validation rule caught a real conflict. Findings carry coordinates; no draft or simulation is produced.",
  },
];

export function GuidedDemoPage() {
  return (
    <div className="guided-page" data-testid="guided-demo-page">
      <header className="guided-hero">
        <div className="container guided-hero__inner">
          <div className="guided-hero__copy">
            <p className="eyebrow">Guided demo</p>
            <h1 className="guided-hero__title">One brief, followed all the way through.</h1>
            <p className="guided-hero__lede">
              Follow a real frozen sample run — from a sentence about a navy twill scarf to a
              validated draft, simulation and preview. Every value on this page comes from the
              bundled deterministic fixture, not a live backend.
            </p>
            <div className="guided-hero__actions">
              <a href="#/demo/scarf" className="btn btn--primary btn--lg">
                Open this sample in the workspace
                <ArrowUpRight size={16} aria-hidden="true" />
              </a>
              <a href="#/samples" className="btn btn--secondary btn--lg">
                Browse the sample library
              </a>
            </div>
          </div>
          <div className="guided-hero__art" aria-hidden="true">
            <WovenPuff className="guided-hero__cloud float-a" width={128} />
            <FlyingShuttle className="guided-hero__plane float-c" width={84} />
            <StitchMark className="guided-hero__star float-b" width={24} tone="peach" />
            <ClayMascot width={186} mood="wave" />
          </div>
        </div>
      </header>

      <section className="guided-demo-section" aria-label="End-to-end guided demo">
        <div className="container">
          <EndToEndDemo variant="full" />
        </div>
      </section>

      <section className="guided-legend" aria-labelledby="legend-title">
        <div className="container">
          <header className="guided-legend__head">
            <p className="eyebrow">Reading sample statuses</p>
            <h2 id="legend-title" className="guided-legend__title">
              Every sample says exactly what happened.
            </h2>
            <p className="guided-legend__lede">
              A frozen run ends in one of four honest states. None of them is dressed up as
              something else.
            </p>
          </header>
          <ul className="guided-legend__grid">
            {STATUS_LEGEND.map((item) => (
              <li key={item.label} className="guided-legend__item">
                <StatusChip tone={item.tone} symbol={item.symbol} size="sm">
                  {item.label}
                </StatusChip>
                <h3>{item.title}</h3>
                <p>{item.text}</p>
              </li>
            ))}
          </ul>
          <div className="guided-legend__foot">
            <a href="#/samples" className="guided-legend__link">
              Browse the sample library <ArrowUpRight size={15} aria-hidden="true" />
            </a>
            <a href="#/studio" className="guided-legend__link">
              Start your own brief in the studio <ArrowUpRight size={15} aria-hidden="true" />
            </a>
          </div>
        </div>
      </section>
    </div>
  );
}
