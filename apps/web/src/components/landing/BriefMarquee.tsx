import { ArrowUpRight } from "lucide-react";

import type { DemoEntry } from "../../lib/demoMeta";
import { DEMO_ENTRIES } from "../../lib/demoMeta";
import { StatusChip } from "../ui";

const ROW_A = ["scarf", "cushion", "throw", "apron"];
const ROW_B = ["placemat", "invalid-symmetry", "unsupported-waffle", "clarify"];

function entryFor(key: string): DemoEntry {
  const found = DEMO_ENTRIES.find((entry) => entry.key === key);
  if (!found) throw new Error(`Unknown demo entry: ${key}`);
  return found;
}

const ROWS: Array<{ entries: DemoEntry[]; direction: "left" | "right" }> = [
  { entries: ROW_A.map(entryFor), direction: "left" },
  { entries: ROW_B.map(entryFor), direction: "right" },
];

function statusLabel(entry: DemoEntry): string {
  return entry.key === "invalid-symmetry" ? "Failed validation" : entry.badge;
}

function statusSymbol(entry: DemoEntry): string {
  return entry.tone === "ok" ? "✓" : entry.tone === "error" ? "✕" : "!";
}

function BriefCard({ entry, duplicate = false }: { entry: DemoEntry; duplicate?: boolean }) {
  const label = statusLabel(entry);
  const symbol = statusSymbol(entry);
  return (
    <a
      className="brief-card"
      href={`#/demo/${entry.key}`}
      tabIndex={duplicate ? -1 : undefined}
      aria-label={duplicate ? undefined : `${entry.name} — ${label}. Open the frozen sample run.`}
    >
      <div className="brief-card__top">
        <StatusChip tone={entry.tone} symbol={symbol} size="sm">
          {label}
        </StatusChip>
        <span className="brief-card__kicker">{entry.kicker}</span>
      </div>
      <p className="brief-card__prompt">“{entry.prompt}”</p>
      <div className="brief-card__foot">
        <span className="brief-card__name">{entry.name}</span>
        <span className="brief-card__cta">
          Open sample <ArrowUpRight size={14} aria-hidden="true" />
        </span>
      </div>
    </a>
  );
}

function BriefRow({ entries, direction }: { entries: DemoEntry[]; direction: "left" | "right" }) {
  return (
    <div className="brief-marquee" data-direction={direction}>
      <div className="brief-marquee__track">
        {[0, 1].map((copy) => (
          <ul
            key={copy}
            className="brief-marquee__group"
            aria-hidden={copy === 1 ? "true" : undefined}
          >
            {entries.map((entry) => (
              <li key={`${copy}-${entry.key}`} className="brief-marquee__item">
                <BriefCard entry={entry} duplicate={copy === 1} />
              </li>
            ))}
          </ul>
        ))}
      </div>
    </div>
  );
}

export function BriefMarquee() {
  return (
    <section className="briefs" aria-labelledby="briefs-title">
      <header className="container briefs__head" data-reveal>
        <p className="eyebrow">Frozen sample runs</p>
        <h2 id="briefs-title" className="briefs__title">
          Real briefs, real deterministic outputs.
        </h2>
        <p className="briefs__lede">
          Frozen sample runs from the local core — not live backend state. Hover or focus to pause,
          and open any card to inspect every artifact.
        </p>
      </header>

      <div className="briefs__rows" data-reveal>
        {ROWS.map((row) => (
          <BriefRow key={row.direction} entries={row.entries} direction={row.direction} />
        ))}
      </div>

      <div className="container briefs__foot">
        <a href="#/samples" className="briefs__more">
          Browse the sample library <ArrowUpRight size={14} aria-hidden="true" />
        </a>
      </div>
    </section>
  );
}
