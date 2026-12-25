import { ArrowUpRight } from "lucide-react";
import { useState, type CSSProperties } from "react";

import { SHOWCASE_STRUCTURES, studioPromptHref } from "./structures";
import { WeaveSwatch } from "./WeaveSwatch";

const ARC_RADIUS = 560;
const ARC_SPREAD_DEG = 68;
const ARC_TOP = 82;

const ARC_POSITIONS = SHOWCASE_STRUCTURES.map((_, index) => {
  const t = index / (SHOWCASE_STRUCTURES.length - 1);
  const angleDeg = -ARC_SPREAD_DEG + t * ARC_SPREAD_DEG * 2;
  const angle = (angleDeg * Math.PI) / 180;
  return {
    x: ARC_RADIUS * Math.sin(angle),
    y: ARC_TOP + ARC_RADIUS * (1 - Math.cos(angle)),
    rot: angleDeg * 0.52,
  };
});

export function StructureArc() {
  const [activeId, setActiveId] = useState<string | null>(null);
  const active = SHOWCASE_STRUCTURES.find((item) => item.id === activeId) ?? null;

  return (
    <section className="arc" aria-labelledby="arc-title">
      <div className="container arc__head">
        <p className="eyebrow" data-reveal>
          Structure library
        </p>
        <h2 id="arc-title" className="arc__title" data-reveal>
          Start from a structure,
          <br />
          or start from nothing.
        </h2>
        <p className="arc__lede" data-reveal>
          Nine real interlacements from the frozen R1 registry. Every swatch is computed from its
          canonical rule — pick one to carry a verified prompt straight into the studio.
        </p>
      </div>

      {/* Desktop: wide arch */}
      <div className="arc__stage-wrap" data-reveal>
        <div className="arc__stage">
          <ul className="arc__slots" aria-label="Structure library">
            {SHOWCASE_STRUCTURES.map((item, index) => {
              const pos = ARC_POSITIONS[index];
              const style = {
                left: `calc(50% + ${pos.x.toFixed(1)}px)`,
                top: `${pos.y.toFixed(1)}px`,
                "--rot": `${pos.rot.toFixed(2)}deg`,
                "--frame": item.palette.frame,
              } as CSSProperties;
              return (
                <li key={item.id} className="arc-slot" style={style}>
                  <a
                    className="arc-card"
                    href={studioPromptHref(item.prompt)}
                    aria-label={`${item.name} — ${item.hint}. Open a ready prompt in the studio.`}
                    onMouseEnter={() => setActiveId(item.id)}
                    onMouseLeave={() => setActiveId((current) => (current === item.id ? null : current))}
                    onFocus={() => setActiveId(item.id)}
                    onBlur={() => setActiveId((current) => (current === item.id ? null : current))}
                  >
                    <span className="arc-card__pattern">
                      <WeaveSwatch matrix={item.matrix} ink={item.palette.ink} light={item.palette.light} />
                    </span>
                    <span className="arc-card__label">{item.name}</span>
                    <span className="arc-card__go" aria-hidden="true">
                      <ArrowUpRight size={13} />
                    </span>
                  </a>
                </li>
              );
            })}
          </ul>

          <div className="arc__info">
            {active ? (
              <>
                <p className="arc__info-name">
                  {active.name} <span>{active.hint}</span>
                </p>
                <p className="arc__info-desc">{active.description}</p>
                <span className="arc__info-cta">
                  Click to open this prompt in the studio <ArrowUpRight size={13} aria-hidden="true" />
                </span>
              </>
            ) : (
              <p className="arc__info-hint">
                Hover or focus a swatch to see its pattern.
                <br />
                Click one to open it in the studio with a ready prompt.
              </p>
            )}
          </div>
        </div>
      </div>

      {/* Mobile / tablet: horizontal scroller */}
      <div className="arc__mobile">
        <p className="arc__mobile-hint">Swipe to browse structures</p>
        <ul className="arc__scroller" aria-label="Structure library, scrollable">
          {SHOWCASE_STRUCTURES.map((item) => (
            <li key={item.id} className="arc-mobile">
              <a
                className="arc-mobile__card"
                href={studioPromptHref(item.prompt)}
                style={{ "--frame": item.palette.frame } as CSSProperties}
                aria-label={`${item.name} — ${item.hint}. ${item.description} Open a ready prompt in the studio.`}
              >
                <span className="arc-mobile__swatch">
                  <WeaveSwatch matrix={item.matrix} ink={item.palette.ink} light={item.palette.light} />
                </span>
                <span className="arc-mobile__name">{item.name}</span>
                <span className="arc-mobile__hint">{item.hint}</span>
                <span className="arc-mobile__desc">{item.description}</span>
                <span className="arc-mobile__cta">
                  Open prompt in studio <ArrowUpRight size={13} aria-hidden="true" />
                </span>
              </a>
            </li>
          ))}
        </ul>
      </div>

      <div className="container arc__foot">
        <a href="#/samples" className="arc__more">
          Or inspect a finished sample first <ArrowUpRight size={14} aria-hidden="true" />
        </a>
      </div>
    </section>
  );
}
