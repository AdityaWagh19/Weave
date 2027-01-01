import { ArrowRight, ArrowUpRight, CircleCheck, CircleMinus } from "lucide-react";
import type { ReactNode } from "react";

import {
  WovenPuff,
  ClayMascot,
  ClayPuff,
  StitchMark,
  ThreadLoop,
  YarnSpool,
} from "../components/Brand";

interface PipelineStep {
  n: string;
  title: string;
  body: string;
}

const PIPELINE: PipelineStep[] = [
  {
    n: "01",
    title: "Read your brief",
    body: "WEAVE picks out the details you gave it: object, structure, colors, size and finish. Anything filled in from a rule is labelled inferred or defaulted, with the reason why.",
  },
  {
    n: "02",
    title: "Ask when something is missing",
    body: "If a key detail such as the weave structure is missing, WEAVE stops and asks a clear question with choices. If you ask for a structure it cannot make, it says so and shows what it can make instead.",
  },
  {
    n: "03",
    title: "Write the design",
    body: "Your brief becomes a .weave design file. WEAVE reads it back, runs simple consistency checks, and links every value to where it came from, so you can trace any choice.",
  },
  {
    n: "04",
    title: "Check the pattern",
    body: "WEAVE draws the 2D pattern grid and checks its shape, repeat, floats and your constraints. Every finding gives a plain message and, where it applies, exact end and pick coordinates.",
  },
  {
    n: "05",
    title: "Plan the loom",
    body: "The checked pattern is grouped into shafts and treadles: threading, tie-up, treadling and a lift plan that fits the loom profile.",
  },
  {
    n: "06",
    title: "Simulate every pick",
    body: "WEAVE steps through the weave in order: open the shed, pass the weft, beat it in, advance the warp. You can replay the run or scrub through it event by event.",
  },
  {
    n: "07",
    title: "Inspect and export",
    body: "Review the 2D pattern, draft, cloth preview and 3D loom, then keep the files: .weave source, JSON data, SVG preview or PNG image.",
  },
];

const REFUSALS = [
  {
    title: "No silent guesses.",
    body: "Missing details become questions. Anything filled in by a rule is marked as inferred or defaulted, so you always know what came from you and what came from WEAVE.",
  },
  {
    title: "No made-up structures.",
    body: "Ask for something outside the supported list, like waffle weave, and WEAVE says so and shows what it can make instead. It never quietly swaps in a different structure.",
  },
  {
    title: "No loom hardware.",
    body: "WEAVE drafts and simulates cloth in software. It does not drive a physical loom, and the 3D loom is a simplified view, not a claim of physical accuracy.",
  },
];

const PRINCIPLES = [
  {
    tone: "powder",
    title: "Repeatable",
    body: "Same brief, same result. WEAVE follows fixed rules, so you can run the same words again and get the same design, draft and checks.",
  },
  {
    tone: "lavender",
    title: "Inspectable",
    body: "Every step leaves something you can open: the design spec, source file, 2D pattern, findings, draft, simulation log, cloth preview and exports.",
  },
  {
    tone: "mint",
    title: "Honest",
    body: "Labels mean what they say. Inconclusive is never shown as a pass, and limits are stated up front instead of buried.",
  },
  {
    tone: "solar",
    title: "Local-first",
    body: "Runs on your computer. Your designs and files stay there. No account, no uploads, no external AI service.",
  },
];

const STATUS_ROWS: Array<{ tag: string; tone: "ok" | "warn" | "neutral"; text: ReactNode }> = [
  {
    tag: "Shipped",
    tone: "ok",
    text: (
      <>
        <strong>Local release candidate 0.1.0</strong>: plain-language briefs, checked designs,
        2D pattern, draft, 3D loom simulation, cloth preview and exports in your browser.
      </>
    ),
  },
  {
    tag: "In use",
    tone: "ok",
    text: (
      <>
        <strong>The rule-based brief reader</strong> handles every brief. It follows fixed rules
        and records where each value came from.
      </>
    ),
  },
  {
    tag: "Not used",
    tone: "neutral",
    text: (
      <>
        <strong>An experimental alternative reader</strong> is kept for testing and comparison
        only. Your briefs never use it.
      </>
    ),
  },
  {
    tag: "Not claimed",
    tone: "warn",
    text: (
      <>
        <strong>Expert weaving review and formal user testing</strong> are still in progress.
        Treat the output as an inspectable draft to check yourself, not a certified production
        pattern.
      </>
    ),
  },
  {
    tag: "Not included",
    tone: "warn",
    text: (
      <>
        <strong>Shared libraries and online sync</strong> are not part of this release. Designs
        stay on the computer where you made them.
      </>
    ),
  },
  {
    tag: "Not yet",
    tone: "warn",
    text: (
      <>
        <strong>Editing the draft by hand, driving loom hardware, and physical-accuracy claims
        for the 3D loom</strong> are not in this release.
      </>
    ),
  },
];

const TECH_ROWS = [
  { label: "Brief reader", value: "Fixed rules read your words and record the source of every value." },
  { label: "Design file", value: ".weave source is checked for consistency and linked to a fingerprint you can verify." },
  { label: "Pattern engine", value: "Six structure families with fixed variants and a 2D pattern grid for each." },
  { label: "Checks", value: "Rule IDs, severities, expected and actual values, and exact end and pick coordinates." },
  { label: "Draft and simulation", value: "Threading, tie-up, treadling, lift plan and a recorded pick-by-pick run." },
  { label: "Built with", value: "A React and Vite workspace, a local Python engine, and files stored on your computer." },
];

export function AboutPage() {
  return (
    <div className="about-page" data-testid="about-page">
      <header className="about-hero">
        <div className="about-hero__decor" aria-hidden="true">
          <ClayPuff className="about-hero__puff about-hero__puff--a" width={460} />
        </div>
        <div className="container about-hero__inner">
          <div className="about-hero__copy">
            <p className="eyebrow">About WEAVE</p>
            <h1 className="about-hero__title">
              A brief is not
              <br />
              a specification.
            </h1>
            <p className="about-hero__lede">
              “A navy 2/2 twill scarf, 16 cm by 150 cm, with a fringed finish” is a clear idea. But
              a loom, a colleague or a checking tool cannot use it yet. WEAVE closes that gap: it
              turns your plain words into a checked weave draft you can inspect, replay and weave,
              and it is honest about what it can and cannot check.
            </p>
          </div>
          <div className="about-hero__art" aria-hidden="true">
            <WovenPuff className="about-hero__cloud float-a" width={124} />
            <YarnSpool className="about-hero__spool float-c" width={86} palette="lavender" />
            <ThreadLoop className="about-hero__loop float-b" width={72} />
            <StitchMark className="about-hero__star about-hero__star--a float-b" width={22} tone="iris" />
            <StitchMark className="about-hero__star about-hero__star--b float-d" width={16} tone="peach" />
            <ClayMascot className="about-hero__mascot" width={204} mood="wave" />
          </div>
        </div>
      </header>

      {/* Why WEAVE exists */}
      <section className="about-section about-why" aria-labelledby="about-why-title">
        <div className="container about-why__inner">
          <div className="about-why__lead">
            <p className="eyebrow">Why WEAVE exists</p>
            <h2 id="about-why-title" className="about-why__title">
              A brief is a wish. A checked draft is something you can weave.
            </h2>
          </div>
          <div className="about-why__body">
            <p>
              Most weaving tools make you think like a loom before you can think like a designer.
              Or they hide how they read your words: you type a sentence, something appears, and
              you are left guessing what was understood, what was assumed and what was ignored.
            </p>
            <p>
              WEAVE takes the opposite path. It reads your brief in the open, lays the design out
              field by field, asks when something essential is missing, and says no when a request
              is outside what it supports. Every step leaves something you can check.
            </p>
            <blockquote className="about-pullquote">
              &ldquo;Bring the idea. WEAVE turns it into a clear, checked draft and shows you where
              the limits are.&rdquo;
            </blockquote>
          </div>
        </div>
      </section>

      {/* What it does */}
      <section className="about-pipeline" aria-labelledby="about-pipeline-title">
        <div className="container">
          <header className="about-section-head">
            <p className="eyebrow">What it does</p>
            <h2 id="about-pipeline-title" className="about-section-head__title">
              Seven steps from sentence to cloth.
            </h2>
            <p className="about-section-head__lede">
              Every step builds on the checked result before it and gives you something concrete to
              inspect. Nothing is quietly corrected behind your back.
            </p>
          </header>
          <ol className="about-steps">
            {PIPELINE.map((step) => (
              <li key={step.n} className="about-step">
                <span className="about-step__n" aria-hidden="true">
                  {step.n}
                </span>
                <div className="about-step__body">
                  <h3 className="about-step__title">{step.title}</h3>
                  <p className="about-step__text">{step.body}</p>
                </div>
              </li>
            ))}
          </ol>
        </div>
      </section>

      {/* What it refuses to do */}
      <section className="about-section about-refuse" aria-labelledby="about-refuse-title">
        <div className="container">
          <header className="about-section-head about-section-head--left">
            <p className="eyebrow">What it refuses to do</p>
            <h2 id="about-refuse-title" className="about-section-head__title">
              What it won&rsquo;t do matters as much as what it does.
            </h2>
          </header>
          <ul className="about-refuse__grid">
            {REFUSALS.map((item, index) => (
              <li key={item.title} className="about-refuse__item">
                <span className="about-refuse__icon" aria-hidden="true">
                  <CircleMinus size={20} />
                </span>
                <span className="about-refuse__index">0{index + 1}</span>
                <h3>{item.title}</h3>
                <p>{item.body}</p>
              </li>
            ))}
          </ul>
        </div>
      </section>

      {/* Who it's for + principles */}
      <section className="about-section about-people" aria-label="Who it is for and design principles">
        <div className="container about-people__inner">
          <div className="about-audience">
            <p className="eyebrow">Who it&rsquo;s for</p>
            <h2 className="about-audience__title">Made for people who think in words first.</h2>
            <ul className="about-audience__list">
              <li>
                <strong>Designers and textile students</strong>
                <span>who can picture the object, the mood and the colors before they know the draft.</span>
              </li>
              <li>
                <strong>Weavers</strong>
                <span>who want a fast, checkable draft and a clear list of what was assumed.</span>
              </li>
              <li>
                <strong>Engineers and researchers</strong>
                <span>who want a repeatable process they can inspect, test and extend.</span>
              </li>
            </ul>
          </div>

          <div className="about-principles">
            <p className="eyebrow">Design principles</p>
            <ul className="about-principles__grid">
              {PRINCIPLES.map((item) => (
                <li key={item.title} className={`about-principle wash-${item.tone}`}>
                  <h3>{item.title}</h3>
                  <p>{item.body}</p>
                </li>
              ))}
            </ul>
          </div>
        </div>
      </section>

      {/* Status & limitations */}
      <section className="about-status" aria-labelledby="about-status-title">
        <div className="container about-status__inner">
          <div className="about-status__intro">
            <p className="eyebrow">Status &amp; limitations</p>
            <h2 id="about-status-title" className="about-status__title">
              Where it stands today.
            </h2>
            <p className="about-status__lede">
              WEAVE is a local release candidate. An honest answer to &ldquo;what works&rdquo;
              includes what has not been proven yet, so it is written down here instead of left
              for you to find out the hard way.
            </p>
            <a href="#/samples" className="about-status__link">
              Browse samples <ArrowUpRight size={14} aria-hidden="true" />
            </a>
          </div>
          <ul className="about-status__list">
            {STATUS_ROWS.map((row) => (
              <li key={row.tag + String(row.text).slice(0, 24)} className="about-status__row">
                <span className={`about-status__tag about-status__tag--${row.tone}`}>
                  {row.tone === "ok" ? <CircleCheck size={13} aria-hidden="true" /> : null}
                  {row.tag}
                </span>
                <p>{row.text}</p>
              </li>
            ))}
          </ul>
        </div>
      </section>

      {/* Tech overview */}
      <section className="about-section about-tech" aria-labelledby="about-tech-title">
        <div className="container">
          <header className="about-section-head about-section-head--left">
            <p className="eyebrow">How it is put together</p>
            <h2 id="about-tech-title" className="about-section-head__title">
              Small pieces, each with one clear job.
            </h2>
          </header>
          <dl className="about-tech__grid">
            {TECH_ROWS.map((row) => (
              <div key={row.label} className="about-tech__row">
                <dt>{row.label}</dt>
                <dd>{row.value}</dd>
              </div>
            ))}
          </dl>
        </div>
      </section>

      {/* CTA */}
      <section className="about-cta" aria-labelledby="about-cta-title">
        <div className="container about-cta__inner">
          <div className="about-cta__copy">
            <p className="eyebrow">Try it with a real brief</p>
            <h2 id="about-cta-title" className="about-cta__title">
              Bring a brief. See what WEAVE makes of it.
            </h2>
            <p className="about-cta__lede">
              Open the studio and write your own brief, or start with a sample first. No account
              or setup is needed.
            </p>
            <div className="about-cta__actions">
              <a href="#/studio" className="btn btn--primary btn--lg">
                Open the studio
                <ArrowUpRight size={16} aria-hidden="true" />
              </a>
              <a href="#/samples" className="about-cta__link">
                Browse samples <ArrowRight size={15} aria-hidden="true" />
              </a>
            </div>
          </div>
          <div className="about-cta__art" aria-hidden="true">
            <WovenPuff className="about-cta__cloud" width={130} />
            <ClayMascot width={186} mood="cheer" />
          </div>
        </div>
      </section>
    </div>
  );
}
