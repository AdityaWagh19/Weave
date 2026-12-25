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
        const intro = gsap.timeline({ defaults: { ease: "power3.out" } });
        intro
          .from("[data-hero='title'] .hero__line", { yPercent: 26, opacity: 0, duration: 0.8, stagger: 0.09 })
          .from("[data-hero='lede']", { y: 16, opacity: 0, duration: 0.55 }, "-=0.45")
          .from("[data-hero='actions']", { y: 14, opacity: 0, duration: 0.5 }, "-=0.38")
          .from("[data-hero='mascot']", { y: 28, opacity: 0, duration: 0.8 }, "-=0.45")
          .from(".hero__obj", { opacity: 0, duration: 0.9, stagger: 0.05, ease: "power2.out" }, "-=0.9");

        gsap.utils.toArray<HTMLElement>("[data-reveal]").forEach((element) => {
          gsap.from(element, {
            y: 26,
            opacity: 0,
            duration: 0.7,
            ease: "power3.out",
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
              From a sentence to cloth, one honest step at a time.
            </h2>
            <p className="landing-demo__lede">
              Walk through a real frozen run — the brief, the interpretation, a clarification
              branch, the DSL, the rules and the result. Every value below comes from the bundled
              deterministic fixture.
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
