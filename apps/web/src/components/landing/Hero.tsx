import { ArrowRight, ArrowUpRight } from "lucide-react";

import {
  WovenPuff,
  WovenKnotBuddy,
  PatternSwatchCard,
  ClayLoom,
  ClayPuff,
  StitchMark,
  ClayWeaveTile,
  FlyingShuttle,
  ThreadLoop,
  YarnSpool,
} from "../Brand";

export function Hero() {
  return (
    <section className="hero" aria-labelledby="hero-title" data-testid="hero">
      <div className="hero__decor" aria-hidden="true">
        <ClayPuff className="hero__puff hero__puff--left" width={620} />
        <ClayPuff className="hero__puff hero__puff--right" width={680} />

        <WovenPuff className="hero__obj hero__obj--cloud float-a" width={128} />
        <YarnSpool className="hero__obj hero__obj--spool float-b" width={92} palette="peach" />
        <FlyingShuttle className="hero__obj hero__obj--plane float-c" width={86} />
        <PatternSwatchCard className="hero__obj hero__obj--envelope float-d" width={114} />
        <ThreadLoop className="hero__obj hero__obj--loop float-c" width={72} />

        <StitchMark className="hero__obj hero__obj--star-a float-b" width={28} tone="iris" />
        <StitchMark className="hero__obj hero__obj--star-b float-a" width={20} tone="peach" />
        <StitchMark className="hero__obj hero__obj--star-c float-d" width={18} tone="solar" />
        <StitchMark className="hero__obj hero__obj--star-d float-b" width={16} tone="lavender" />
        <StitchMark className="hero__obj hero__obj--star-e float-c" width={22} tone="mint" />
      </div>

      <div className="hero__copy">
        <h1 id="hero-title" className="hero__title" data-hero="title">
          <span className="hero__line">
            A plain brief{" "}
            <span className="hero__glyph hero__glyph--tile" aria-hidden="true">
              <ClayWeaveTile size={58} />
            </span>{" "}
            <span className="hero__glyph hero__glyph--smile" aria-hidden="true">
              <WovenKnotBuddy width={54} palette="iris" />
            </span>{" "}
            <span className="hero__nowrap">becomes cloth</span>
          </span>
          <span className="hero__line">you can check.</span>
        </h1>
        <p className="hero__lede" data-hero="lede">
          Write what you want to weave in plain words. WEAVE turns it into a checked design, runs
          the rules, and drafts the picks for the loom, so you can see exactly why the cloth comes
          out the way it does.
        </p>
        <div className="hero__actions" data-hero="actions">
          <a href="#/studio" className="btn btn--primary btn--lg">
            Open the studio
            <ArrowUpRight size={16} aria-hidden="true" />
          </a>
          <a href="#/samples" className="hero__text-link">
            Explore the samples
            <ArrowRight size={15} aria-hidden="true" />
          </a>
        </div>
      </div>

      <div className="hero__mascot" data-hero="mascot">
        <ClayLoom width={240} />
      </div>
    </section>
  );
}
