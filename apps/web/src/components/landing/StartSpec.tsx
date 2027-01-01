import clsx from "clsx";

import { WovenPuff, ClayPuff } from "../Brand";
import { ORBIT_STRUCTURES, studioPromptHref } from "./structures";
import { WeaveSwatch } from "./WeaveSwatch";

export function StartSpec() {
  return (
    <section className="start-spec" aria-labelledby="start-spec-title">
      <div className="container start-spec__inner">
        <header className="start-spec__head" data-reveal>
          <h2 id="start-spec-title" className="start-spec__title">
            Start with a real structure, not a blank page.
          </h2>
          <p className="start-spec__lede">
            Pick plain weave, 2/2 twill, satin, diamond or herringbone. One click fills the studio
            with a ready-to-run brief and starts your design.
          </p>
        </header>

        <ul className="orbit-row" data-reveal aria-label="Start from a structure">
          {ORBIT_STRUCTURES.map((item) => (
            <li key={item.id} className="orbit-row__item">
              <a
                className="orbit-link"
                href={studioPromptHref(item.prompt)}
                aria-label={`${item.label}: start a design from this structure`}
              >
                <span className={clsx("orbit-orb", item.orbClass)}>
                  <WeaveSwatch matrix={item.matrix} ink={item.palette.ink} light={item.palette.light} />
                  <span className="orbit-orb__gloss" aria-hidden="true" />
                </span>
                <span className="orbit-link__label">{item.label}</span>
                <span className="orbit-link__hint">{item.hint}</span>
              </a>
            </li>
          ))}
        </ul>

        <p className="start-spec__note" data-reveal>
          Pick a swatch to start a design from that structure in the studio.
        </p>
      </div>

      <div className="start-spec__decor" aria-hidden="true">
        <ClayPuff className="start-spec__puff start-spec__puff--a" width={330} />
        <ClayPuff className="start-spec__puff start-spec__puff--b" width={260} />
        <WovenPuff className="start-spec__cloud float-b" width={72} />
      </div>
    </section>
  );
}
