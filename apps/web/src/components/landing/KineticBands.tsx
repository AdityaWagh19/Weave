import clsx from "clsx";
import { useRef } from "react";

import { usePrefersReducedMotion } from "../../lib/hooks";
import { ScrollTrigger, gsap, useGSAP } from "../../lib/gsap";
import { WovenKnotBuddy } from "../Brand";

const WAVES = [
  "M0 96 C 130 48 250 34 420 66 C 540 88 640 18 820 34 C 1000 50 1120 116 1280 100 C 1350 93 1402 72 1440 62 L1440 336 C 1320 366 1180 398 1000 378 C 840 360 700 404 520 386 C 360 370 220 338 0 356 Z",
  "M0 84 C 150 36 300 36 470 68 C 630 98 740 22 900 28 C 1070 34 1210 110 1440 58 L1440 356 C 1290 390 1130 380 980 372 C 820 364 700 402 540 384 C 380 366 200 326 0 348 Z",
  "M0 70 C 110 34 220 40 350 66 C 500 96 610 24 780 26 C 950 28 1060 104 1210 94 C 1320 86 1394 54 1440 76 L1440 356 C 1270 330 1120 388 960 378 C 790 368 690 404 520 384 C 360 366 190 332 0 352 Z",
];

const BANDS = [
  {
    word: "Brief.",
    caption: "01 · Say what you want to make, in plain words.",
    tone: "white",
    align: "left",
    mascot: "peach",
    drift: -1,
    wave: 0,
  },
  {
    word: "Structure.",
    caption: "02 · See the design, the checks, and where each value came from.",
    tone: "sky",
    align: "right",
    mascot: "lavender",
    drift: 1,
    wave: 1,
  },
  {
    word: "Cloth.",
    caption: "03 · Follow every pick before anything touches a loom.",
    tone: "white",
    align: "left",
    mascot: "solar",
    drift: -1,
    wave: 2,
  },
] as const;

export function KineticBands() {
  const rootRef = useRef<HTMLDivElement>(null);
  const reduced = usePrefersReducedMotion();

  useGSAP(
    () => {
      if (reduced) return;
      const mm = gsap.matchMedia();
      mm.add("(prefers-reduced-motion: no-preference)", () => {
        gsap.utils.toArray<HTMLElement>("[data-kinetic-word]").forEach((word) => {
          const drift = Number(word.dataset.drift ?? "1");
          const band = word.closest(".kinetic");
          gsap.fromTo(
            word,
            { xPercent: -5 * drift },
            {
              xPercent: 5 * drift,
              ease: "none",
              scrollTrigger: {
                trigger: band ?? word,
                start: "top bottom",
                end: "bottom top",
                scrub: 0.6,
              },
            },
          );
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
      className="kinetic-stack"
      aria-label="How WEAVE works, in three words"
      data-motion={reduced ? "reduced" : "full"}
    >
      {BANDS.map((band) => (
        <section
          key={band.word}
          className={clsx("kinetic", `kinetic--${band.tone}`, `kinetic--align-${band.align}`)}
          aria-label={`${band.word} ${band.caption}`}
        >
          {band.tone === "white" ? (
            <svg
              className="kinetic__bg"
              viewBox="0 0 1440 420"
              preserveAspectRatio="none"
              aria-hidden="true"
              focusable="false"
            >
              <path d={WAVES[band.wave]} fill="#ffffff" />
            </svg>
          ) : null}
          <div className="kinetic__inner">
            <div className="kinetic__pair">
              <span className="kinetic__mascot" aria-hidden="true">
                <WovenKnotBuddy palette={band.mascot} width={84} />
              </span>
              <span className="kinetic__word" data-kinetic-word data-drift={band.drift}>
                {band.word}
              </span>
            </div>
            <p className="kinetic__caption">{band.caption}</p>
          </div>
        </section>
      ))}
    </div>
  );
}
