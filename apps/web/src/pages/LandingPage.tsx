import { useRef } from "react";

import { EndToEndDemo } from "../components/demo/EndToEndDemo";
import { Bento } from "../components/landing/Bento";
import { BriefMarquee } from "../components/landing/BriefMarquee";
import { BuiltLocal, FinalCta, LavenderBand } from "../components/landing/Closing";
import { Faq } from "../components/landing/Faq";
import { Hero } from "../components/landing/Hero";
import { KineticBands } from "../components/landing/KineticBands";
import { StartSpec } from "../components/landing/StartSpec";
import { StructureArc } from "../components/landing/StructureArc";
import { ScrollTrigger, gsap, useGSAP } from "../lib/gsap";
import { usePrefersReducedMotion } from "../lib/hooks";

export function LandingPage() {
  const rootRef = useRef<HTMLDivElement>(null);
  const reduced = usePrefersReducedMotion();

  useGSAP(
    () => {
      if (reduced) return;
      const root = rootRef.current;
      if (!root) return;
      const mm = gsap.matchMedia();
      mm.add("(prefers-reduced-motion: no-preference)", () => {
        const root = rootRef.current;
        const actions = root?.querySelector<HTMLElement>("[data-hero='actions']") ?? null;
        const actionsRect = actions?.getBoundingClientRect() ?? null;
        const originX = actionsRect
          ? actionsRect.left + actionsRect.width / 2
          : window.innerWidth / 2;
        const originY = actionsRect
          ? actionsRect.top + actionsRect.height / 2
          : window.innerHeight / 2;

        const intro = gsap.timeline({ defaults: { ease: "power3.out" } });
        intro
          .from("[data-hero='title'] .hero__line", { yPercent: 26, opacity: 0, duration: 0.8, stagger: 0.09 })
          .from("[data-hero='lede']", { y: 16, opacity: 0, duration: 0.55 }, "-=0.45")
          .from("[data-hero='actions']", { y: 14, opacity: 0, duration: 0.5 }, "-=0.38")
          .from("[data-hero='note']", { y: 8, opacity: 0, duration: 0.4 }, "-=0.3")
          .from("[data-hero='mascot']", { y: 28, opacity: 0, duration: 0.8 }, "-=0.45");

        // The clay characters burst out from behind the primary CTA, then
        // settle into their gentle floating loops.
        const heroProps = gsap.utils.toArray<HTMLElement>(".hero__obj", root ?? undefined);
        if (heroProps.length > 0 && actionsRect) {
          const burst = gsap.timeline();
          heroProps.forEach((element, index) => {
            const rect = element.getBoundingClientRect();
            const dx = originX - (rect.left + rect.width / 2);
            const dy = originY - (rect.top + rect.height / 2);
            const spin = index % 2 === 0 ? -38 : 38;
            burst.fromTo(
              element,
              {
                x: dx,
                y: dy,
                scale: 0.12,
                rotation: spin,
                opacity: 0,
                transformOrigin: "50% 50%",
              },
              {
                x: 0,
                y: 0,
                scale: 1,
                rotation: 0,
                opacity: 1,
                duration: 0.95,
                ease: "back.out(1.45)",
              },
              index * 0.04,
            );
          });
          intro.add(burst, "-=0.95");
        } else if (heroProps.length > 0) {
          intro.from(heroProps, { opacity: 0, duration: 0.9, stagger: 0.05 }, "-=0.9");
        }

        // `immediateRender: false` keeps off-screen sections visible until they
        // scroll into view, so full-page captures and no-scroll readers never
        // see blank blocks.
        gsap.utils.toArray<HTMLElement>("[data-reveal]").forEach((element) => {
          gsap.from(element, {
            y: 26,
            opacity: 0,
            duration: 0.7,
            ease: "power3.out",
            immediateRender: false,
            scrollTrigger: {
              trigger: element,
              start: "top 92%",
              once: true,
            },
          });
        });
        ScrollTrigger.refresh();
      });
      return () => mm.revert();
    },
    { scope: rootRef, dependencies: [reduced], revertOnUpdate: true },
  );

  return (
    <div
      ref={rootRef}
      className="landing"
      data-testid="landing"
      data-motion={reduced ? "reduced" : "full"}
    >
      <Hero />
      <StartSpec />
      <LavenderBand />

      <section id="how-it-works" className="landing-demo" aria-labelledby="how-title">
        <div className="container">
          <header className="landing-demo__head" data-reveal>
            <p className="eyebrow">How it works</p>
            <h2 id="how-title" className="landing-demo__title">
              See one brief become cloth, step by step.
            </h2>
            <p className="landing-demo__lede">
              Follow a single sentence through WEAVE: what it understood, when it asks a question,
              the checks it runs, and the cloth that comes out the other side.
            </p>
          </header>
          <EndToEndDemo variant="compact" />
        </div>
      </section>

      <KineticBands />
      <StructureArc />
      <Bento />
      <BriefMarquee />
      <BuiltLocal />
      <Faq />
      <FinalCta />
    </div>
  );
}
