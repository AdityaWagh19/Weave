import { useGSAP, gsap, ScrollTrigger } from "../lib/gsap";
import clsx from "clsx";
import {
  ArrowRight,
  ArrowUpRight,
  Boxes,
  FileCode2,
  Grid3X3,
  Image as ImageIcon,
  MessageSquareText,
  PlayCircle,
  Rows3,
  ShieldCheck,
  Sparkles,
  Waypoints,
} from "lucide-react";
import { motion, useInView } from "motion/react";
import { useEffect, useRef, useState, type PointerEvent, type ReactNode } from "react";

import { DEMO_ENTRIES } from "../lib/demoMeta";
import { usePrefersReducedMotion } from "../lib/hooks";
import { ClayBlob, ClayCloud, HeroArt, LoomShuttle, ThreadLoop, YarnSpool } from "../components/Brand";
import { StatusChip } from "../components/ui";

const MARQUEE_PILLS = [
  "plain weave",
  "2/2 twill",
  "herringbone",
  "diamond",
  "basket",
  "satin",
  "DesignSpec provenance",
  "validation findings",
  "dobby draft",
  "lift plan",
  "event-sourced simulation",
  "WebSocket resume",
  "2D matrix",
  "3D clay loom",
  "SVG / PNG export",
];

const PIPELINE_TILES: Array<{
  step: string;
  title: string;
  copy: string;
  wash: "mint" | "powder" | "lavender" | "solar" | "peach";
  icon: ReactNode;
  wide?: boolean;
}> = [
  {
    step: "01",
    title: "Interpret",
    copy: "A written brief becomes a provenance-aware DesignSpec. Ambiguity asks for clarification; unsupported structures are refused, never invented.",
    wash: "mint",
    icon: <MessageSquareText size={22} aria-hidden="true" />,
  },
  {
    step: "02",
    title: "Compile",
    copy: "Deterministic DSL emitter, parser, semantic checks and a canonical hash-linked IR.",
    wash: "powder",
    icon: <FileCode2 size={22} aria-hidden="true" />,
  },
  {
    step: "03",
    title: "Pattern",
    copy: "The structure generator builds the picks × ends interlacement matrix, with declared and fundamental repeat metadata.",
    wash: "lavender",
    icon: <Grid3X3 size={22} aria-hidden="true" />,
    wide: true,
  },
  {
    step: "04",
    title: "Validate",
    copy: "Rule IDs, severities, expected vs actual, exact end/pick coordinates. Inconclusive is shown as inconclusive — never styled as a pass.",
    wash: "solar",
    icon: <ShieldCheck size={22} aria-hidden="true" />,
  },
  {
    step: "05",
    title: "Draft",
    copy: "Signature grouping assigns shafts and derives threading, tie-up, treadling and lift plan within the loom profile.",
    wash: "peach",
    icon: <Rows3 size={22} aria-hidden="true" />,
  },
  {
    step: "06",
    title: "Simulate",
    copy: "Shed, insert, beat-up, take-up. Authoritative events stream over WebSocket; reconnect resumes after the last sequence.",
    wash: "mint",
    icon: <PlayCircle size={22} aria-hidden="true" />,
    wide: true,
  },
  {
    step: "07",
    title: "Preview",
    copy: "A deterministic creative preview and synchronized 2D/3D views, ready for .weave, JSON, SVG or PNG export.",
    wash: "powder",
    icon: <ImageIcon size={22} aria-hidden="true" />,
    wide: true,
  },
];

function Counter({ value, suffix = "" }: { value: number; suffix?: string }) {
  const ref = useRef<HTMLSpanElement>(null);
  const inView = useInView(ref, { once: true, margin: "-40px" });
  const reduced = usePrefersReducedMotion();
  const [display, setDisplay] = useState(reduced ? value : 0);

  useEffect(() => {
    if (reduced) {
      setDisplay(value);
      return;
    }
    if (!inView) return;
    let raf = 0;
    const start = performance.now();
    const duration = 900;
    const tick = (now: number) => {
      const progress = Math.min(1, (now - start) / duration);
      const eased = 1 - (1 - progress) ** 3;
      setDisplay(Math.round(eased * value));
      if (progress < 1) raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, [inView, reduced, value]);

  return (
    <span ref={ref} className="stat__value">
      {display}
      {suffix}
    </span>
  );
}

function SpotlightTile({
  children,
  className,
  wash,
  style,
}: {
  children: ReactNode;
  className?: string;
  wash?: string;
  style?: React.CSSProperties;
}) {
  const ref = useRef<HTMLElement>(null);
  const onPointerMove = (event: PointerEvent<HTMLElement>) => {
    const node = ref.current;
    if (!node) return;
    const rect = node.getBoundingClientRect();
    node.style.setProperty("--spot-x", `${event.clientX - rect.left}px`);
    node.style.setProperty("--spot-y", `${event.clientY - rect.top}px`);
  };
  return (
    <article
      ref={ref}
      className={clsx("spotlight-tile", wash && `wash-${wash}`, className)}
      onPointerMove={onPointerMove}
      style={style}
    >
      {children}
    </article>
  );
}

export function LandingPage() {
  const rootRef = useRef<HTMLDivElement>(null);
  const reduced = usePrefersReducedMotion();
  const [lenisActive, setLenisActive] = useState(false);

  // Smooth scrolling on the overview only — disabled for reduced motion and
  // never mounted in the workspace routes.
  useEffect(() => {
    if (reduced) {
      setLenisActive(false);
      return;
    }
    let lenis: { destroy: () => void } | null = null;
    let cancelled = false;
    import("lenis")
      .then(({ default: Lenis }) => {
        if (cancelled) return;
        try {
          const instance = new Lenis({ autoRaf: true, duration: 1.05, smoothWheel: true });
          lenis = instance;
          setLenisActive(true);
        } catch {
          setLenisActive(false);
        }
      })
      .catch(() => setLenisActive(false));
    return () => {
      cancelled = true;
      setLenisActive(false);
      try {
        lenis?.destroy();
      } catch {
        /* noop */
      }
    };
  }, [reduced]);

  useGSAP(
    () => {
      if (reduced) return;
      const root = rootRef.current;
      if (!root) return;
      const mm = gsap.matchMedia();
      mm.add("(prefers-reduced-motion: no-preference)", () => {
        const intro = gsap.timeline({ defaults: { ease: "power3.out" } });
        intro
          .from("[data-hero='eyebrow']", { y: 18, opacity: 0, duration: 0.6 })
          .from("[data-hero='title'] .hero-line", { yPercent: 30, opacity: 0, duration: 0.9, stagger: 0.09 }, "-=0.35")
          .from("[data-hero='lede']", { y: 18, opacity: 0, duration: 0.65 }, "-=0.5")
          .from("[data-hero='actions']", { y: 16, opacity: 0, duration: 0.6 }, "-=0.45")
          .from("[data-hero-art]", { y: 40, opacity: 0, scale: 0.96, duration: 1.1 }, "-=0.7")
          .from("[data-hero='pill']", { y: 12, opacity: 0, duration: 0.45, stagger: 0.04 }, "-=0.6");

        gsap.utils.toArray<HTMLElement>("[data-reveal]").forEach((element: HTMLElement) => {
          gsap.from(element, {
            y: 36,
            opacity: 0,
            duration: 0.85,
            ease: "power3.out",
            scrollTrigger: {
              trigger: element,
              start: "top 88%",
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
      data-lenis={lenisActive ? "active" : "off"}
    >
      {/* HERO ------------------------------------------------------------- */}
      <section className="landing-hero" aria-labelledby="landing-title">
        <div className="landing-hero__copy">
          <div className="hero-eyebrow" data-hero="eyebrow">
            <StatusChip tone="info" symbol="✳" size="sm">
              Deterministic textile design compiler
            </StatusChip>
            <span className="hero-eyebrow__note">R1 workspace · preview</span>
          </div>
          <h1 id="landing-title" className="hero-title" data-hero="title">
            <span className="hero-line">Weave an idea</span>
            <span className="hero-line hero-line--accent">
              into cloth<span className="hero-dot">.</span>
            </span>
          </h1>
          <p className="hero-lede" data-hero="lede">
            Write a woven design in plain words. WEAVE interprets it, compiles a canonical
            structure, validates every crossing and lets you watch the dobby loom run the picks —
            in a 2D matrix, a drafted plan and a soft clay 3D loom.
          </p>
          <div className="hero-actions" data-hero="actions">
            <a href="#/studio" className="btn btn--primary btn--lg">
              Open the studio
              <ArrowRight size={18} aria-hidden="true" />
            </a>
            <a href="#/demo" className="btn btn--ghost btn--lg">
              Explore sample designs
              <ArrowUpRight size={17} aria-hidden="true" />
            </a>
          </div>
          <ul className="hero-pills" aria-label="Highlights">
            {["No client-side validation", "Coordinate-accurate findings", "WebSocket resume", "Non-WebGL fallback"].map(
              (pill) => (
                <li key={pill} className="pill pill--soft" data-hero="pill">
                  {pill}
                </li>
              ),
            )}
          </ul>
        </div>
        <div className="landing-hero__art" data-hero-art>
          <HeroArt />
        </div>
      </section>

      {/* MARQUEE ---------------------------------------------------------- */}
      <section className="marquee-section" aria-label="Capabilities">
        <div className="marquee" data-paused={reduced ? "true" : "false"}>
          <div className="marquee__track">
            {[0, 1].map((copy) => (
              <ul className="marquee__group" key={copy} aria-hidden={copy === 1 ? "true" : undefined}>
                {MARQUEE_PILLS.map((pill) => (
                  <li key={`${copy}-${pill}`} className="marquee__pill">
                    <span className="marquee__star" aria-hidden="true">
                      ✳
                    </span>
                    {pill}
                  </li>
                ))}
              </ul>
            ))}
          </div>
        </div>
      </section>

      {/* STATS ------------------------------------------------------------ */}
      <section className="landing-stats" aria-label="At a glance" data-reveal>
        <div className="stat">
          <Counter value={7} />
          <span className="stat__label">gated pipeline stages, each with its own artifact</span>
        </div>
        <div className="stat">
          <Counter value={6} />
          <span className="stat__label">base weave families in the frozen R1 registry</span>
        </div>
        <div className="stat">
          <Counter value={2} />
          <span className="stat__label">synchronized views: Canvas 2D matrix + 3D dobby loom</span>
        </div>
        <div className="stat">
          <Counter value={4} />
          <span className="stat__label">export formats: .weave, JSON, SVG and PNG</span>
        </div>
      </section>

      {/* PIPELINE BENTO --------------------------------------------------- */}
      <section className="landing-section" aria-labelledby="pipeline-title">
        <div className="landing-section__head" data-reveal>
          <p className="eyebrow">
            <span className="eyebrow__index">01</span>Stage-gated, inspectable
          </p>
          <h2 id="pipeline-title" className="display-title">
            From a sentence
            <br />
            to a verified loom run.
          </h2>
          <p className="section-lede">
            Every stage consumes the previous validated artifact and returns explicit evidence.
            Nothing is silently repaired, and a failed stage never produces a downstream artifact.
          </p>
        </div>
        <div className="bento-grid">
          {PIPELINE_TILES.map((tile, index) => (
            <SpotlightTile
              key={tile.step}
              wash={tile.wash}
              className={clsx("pipeline-tile", tile.wide && "pipeline-tile--wide")}
              style={{ ["--tile-delay" as string]: `${index * 40}ms` }}
            >
              <div className="pipeline-tile__top" data-reveal>
                <span className="pipeline-tile__step">{tile.step}</span>
                <span className="pipeline-tile__icon">{tile.icon}</span>
              </div>
              <h3 className="pipeline-tile__title" data-reveal>
                {tile.title}
              </h3>
              <p className="pipeline-tile__copy" data-reveal>
                {tile.copy}
              </p>
            </SpotlightTile>
          ))}
          <SpotlightTile wash="mist" className="pipeline-tile pipeline-tile--cta">
            <div className="pipeline-tile__floating" aria-hidden="true">
              <ClayCloud width={130} />
              <ClayBlob width={42} palette="iris" />
            </div>
            <h3 className="pipeline-tile__title">Bring your own brief.</h3>
            <p className="pipeline-tile__copy">
              Try a scarf, throw, apron, cushion or placemat prompt — or load a sample to inspect
              every artifact first.
            </p>
            <a href="#/studio" className="btn btn--primary btn--sm">
              Start weaving <ArrowRight size={15} aria-hidden="true" />
            </a>
          </SpotlightTile>
        </div>
      </section>

      {/* TWO VIEWS -------------------------------------------------------- */}
      <section className="landing-section" aria-labelledby="views-title">
        <div className="views-panel" data-reveal>
          <div className="views-panel__copy">
            <p className="eyebrow">
              <span className="eyebrow__index">02</span>One authoritative state
            </p>
            <h2 id="views-title" className="display-title">
              Two views.
              <br />
              One truth.
            </h2>
            <p className="section-lede">
              The matrix, the draft panels, the validation highlights and the 3D loom all read the
              same backend artifacts and event stream. Animation interpolates between reported
              states — frame timing never advances the simulation.
            </p>
            <ul className="check-list">
              <li>
                <span className="check-list__mark" aria-hidden="true">
                  ✓
                </span>
                Rows = picks (weft), columns = ends (warp); 1 = warp over. No silent transpose.
              </li>
              <li>
                <span className="check-list__mark" aria-hidden="true">
                  ✓
                </span>
                Click a finding to jump to its exact end/pick coordinates in the matrix.
              </li>
              <li>
                <span className="check-list__mark" aria-hidden="true">
                  ✓
                </span>
                Selected pick and end stay highlighted across threading, tie-up, treadling and lift plan.
              </li>
              <li>
                <span className="check-list__mark" aria-hidden="true">
                  ✓
                </span>
                WebGL unavailable? The loom falls back to an SVG diagram, text status and the 2D table.
              </li>
            </ul>
            <a href="#/demo/scarf" className="btn btn--primary">
              Open a live sample <ArrowUpRight size={16} aria-hidden="true" />
            </a>
          </div>
          <div className="views-visual" aria-hidden="true">
            <div className="views-visual__card views-visual__card--matrix">
              <div className="views-visual__label">
                <Grid3X3 size={14} /> Matrix · 8 × 8 picks/ends
              </div>
              <div className="mini-matrix">
                {Array.from({ length: 64 }).map((_, index) => {
                  const x = index % 8;
                  const y = Math.floor(index / 8);
                  const on = (x + y) % 4 < 2;
                  const accent = index === 17 || index === 26;
                  return (
                    <span
                      key={index}
                      className={clsx("mini-matrix__cell", on ? "is-warp" : "is-weft", accent && "is-highlight")}
                    />
                  );
                })}
              </div>
              <div className="views-visual__legend">
                <span>
                  <i className="legend-swatch legend-swatch--warp" /> 1 · warp over
                </span>
                <span>
                  <i className="legend-swatch legend-swatch--weft" /> 0 · weft over
                </span>
              </div>
            </div>
            <div className="views-visual__card views-visual__card--loom">
              <div className="views-visual__label">
                <Boxes size={14} /> Clay dobby loom · pick 3 / 8
              </div>
              <svg viewBox="0 0 280 170" className="mini-loom">
                <defs>
                  <linearGradient id="mini-loom-cloth" x1="0" y1="0" x2="1" y2="1">
                    <stop offset="0" stopColor="#fff2be" />
                    <stop offset="1" stopColor="#ffd1b8" />
                  </linearGradient>
                </defs>
                <ellipse cx="140" cy="158" rx="110" ry="8" fill="#0069e0" opacity="0.08" />
                <rect x="34" y="22" width="14" height="128" rx="7" fill="#ffd1b8" />
                <rect x="232" y="22" width="14" height="128" rx="7" fill="#ffd1b8" />
                <rect x="22" y="18" width="236" height="16" rx="8" fill="#ffe3d2" />
                <rect x="46" y="54" width="188" height="9" rx="4.5" fill="#d9c6ff" />
                <rect x="46" y="70" width="188" height="9" rx="4.5" fill="#a7e8c8" transform="translate(0 -9)" />
                <rect x="46" y="86" width="188" height="9" rx="4.5" fill="#ffe28a" transform="translate(0 8)" />
                {Array.from({ length: 12 }).map((_, index) => (
                  <line
                    key={index}
                    x1={58 + index * 14.5}
                    y1="34"
                    x2={58 + index * 14.5}
                    y2="146"
                    stroke={index % 3 === 0 ? "#535862" : "#93979f"}
                    strokeWidth="1.6"
                    opacity="0.55"
                  />
                ))}
                <path d="M50 100c34-14 60 8 94-4 32-12 54 6 88-4v40c-36 8-58-8-90 2-34 10-58-8-92 4z" fill="url(#mini-loom-cloth)" />
                <rect x="74" y="58" width="130" height="7" rx="3.5" fill="#cce7ff" />
                <circle cx="216" cy="92" r="12" fill="#0069e0" />
                <ellipse cx="212" cy="88" rx="4" ry="3" fill="#fff" opacity="0.7" />
                <path d="M216 104c6 14 2 24-6 32" fill="none" stroke="#0069e0" strokeWidth="3.5" strokeLinecap="round" />
              </svg>
              <div className="views-visual__hud">
                <span className="hud-pill hud-pill--iris">◐ SHEDDING</span>
                <span className="hud-pill">pick 3 / 8</span>
                <span className="hud-pill">S1 ▲ · S2 ▼</span>
              </div>
            </div>
            <YarnSpool className="views-visual__spool" width={84} palette="solar" />
            <LoomShuttle className="views-visual__shuttle" width={120} />
            <ThreadLoop className="views-visual__loop" width={84} />
            <ClayBlob className="views-visual__blob" width={36} palette="iris" />
          </div>
        </div>
      </section>

      {/* SAMPLES ---------------------------------------------------------- */}
      <section className="landing-section" aria-labelledby="samples-title">
        <div className="landing-section__head landing-section__head--row" data-reveal>
          <div>
            <p className="eyebrow">
              <span className="eyebrow__index">03</span>Sample gallery
            </p>
            <h2 id="samples-title" className="display-title">
              Real outputs, frozen
              <br />
              for exploring.
            </h2>
          </div>
          <p className="landing-section__aside">
            Every sample below was generated by the local deterministic core pipeline, then frozen
            as a fixture. They load without a backend and are always labelled as sample data.
            <a href="#/demo" className="text-link">
              See all samples <ArrowUpRight size={14} aria-hidden="true" />
            </a>
          </p>
        </div>
        <div className="sample-grid">
          {DEMO_ENTRIES.map((entry, index) => (
            <motion.a
              key={entry.key}
              href={`#/demo/${entry.key}`}
              className={clsx("sample-card", `wash-${entry.wash}`)}
              data-reveal
              whileHover={reduced ? undefined : { y: -4 }}
              transition={{ duration: 0.35, ease: [0.16, 1, 0.3, 1] }}
              style={{ ["--card-rot" as string]: `${index % 2 === 0 ? -0.4 : 0.5}deg` }}
            >
              <div className="sample-card__top">
                <span className="sample-card__kicker">{entry.kicker}</span>
                <StatusChip
                  tone={entry.tone}
                  symbol={entry.tone === "ok" ? "✓" : entry.tone === "error" ? "✕" : "!"}
                  size="sm"
                >
                  {entry.badge}
                </StatusChip>
              </div>
              <h3 className="sample-card__name">{entry.name}</h3>
              <p className="sample-card__prompt">“{entry.prompt}”</p>
              <div className="sample-card__foot">
                <span>{entry.blurb}</span>
                <span className="sample-card__arrow" aria-hidden="true">
                  <ArrowUpRight size={16} />
                </span>
              </div>
            </motion.a>
          ))}
        </div>
      </section>

      {/* CLOSING CTA ------------------------------------------------------ */}
      <section className="landing-cta" data-reveal>
        <div className="landing-cta__inner">
          <div className="landing-cta__art" aria-hidden="true">
            <ClayCloud width={170} />
            <YarnSpool width={96} palette="lavender" />
            <ClayBlob width={44} palette="iris" />
          </div>
          <p className="eyebrow">Ready when you are</p>
          <h2 className="landing-cta__title">
            Your first pick
            <br />
            is one sentence away.
          </h2>
          <div className="landing-cta__actions">
            <a href="#/studio" className="btn btn--primary btn--lg">
              <Sparkles size={17} aria-hidden="true" />
              Open the studio
            </a>
            <a href="#/demo/scarf" className="btn btn--ghost btn--lg">
              <Waypoints size={17} aria-hidden="true" />
              Tour a sample result
            </a>
          </div>
          <p className="landing-cta__note">
            Live workspace needs the WEAVE API at <code>/api/v1</code>. No API running? Start with
            the sample gallery.
          </p>
        </div>
      </section>
    </div>
  );
}
