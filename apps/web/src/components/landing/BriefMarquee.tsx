import { ArrowUpRight } from "lucide-react";

import type { DemoEntry } from "../../lib/demoMeta";
import { DEMO_ENTRIES } from "../../lib/demoMeta";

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

function BriefCard({ entry, duplicate = false }: { entry: DemoEntry; duplicate?: boolean }) {
  return (
    <a
      className="brief-card"
      href={`#/demo/${entry.key}`}
      tabIndex={duplicate ? -1 : undefined}
      aria-label={duplicate ? undefined : `${entry.name}: open this sample`}
    >
      <span className="brief-card__head">
        <span className="brief-card__name">{entry.name}</span>
        <span className="brief-card__arrow" aria-hidden="true">
          <ArrowUpRight size={15} />
        </span>
      </span>
      <span className="brief-card__meta">{entry.meta}</span>
      <span className="brief-card__summary">{entry.summary}</span>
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
        <p className="eyebrow">Samples</p>
        <h2 id="briefs-title" className="briefs__title">
          Real briefs, saved results you can inspect.
        </h2>
        <p className="briefs__lede">Open any card to see the full run.</p>
      </header>

      <div className="briefs__rows" data-reveal>
        {ROWS.map((row) => (
          <BriefRow key={row.direction} entries={row.entries} direction={row.direction} />
        ))}
      </div>

      <div className="container briefs__foot">
        <a href="#/samples" className="briefs__more">
          Browse samples <ArrowUpRight size={14} aria-hidden="true" />
        </a>
      </div>
    </section>
  );
}
