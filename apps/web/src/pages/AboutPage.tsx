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
    title: "Read the brief",
    body: "Pull the details out of the brief. Anything that comes from a rule rather than your words is marked as inferred or defaulted, with the reason why.",
  },
  {
    n: "02",
    title: "Ask when something is missing",
    body: "If a key detail such as the structure is missing, WEAVE stops and asks a specific question with choices. If you ask for a structure it does not support, it says so and lists what it does support.",
  },
  {
    n: "03",
    title: "Write the design",
    body: "Write the design as a .weave source file. WEAVE reads the file, runs basic consistency checks, and compiles it into a linked record with a hash you can verify.",
  },
  {
    n: "04",
    title: "Check the pattern",
    body: "Build the 2D pattern grid (ends across, picks down) and check its shape, repeat, floats, and your constraints. Every finding carries a rule ID, a plain message, and exact end and pick coordinates.",
  },
  {
    n: "05",
    title: "Draft the loom plan",
    body: "Group the checked pattern into shafts and treadles: threading, tie-up, treadling, and a lift plan that fits the loom profile.",
  },
  {
    n: "06",
    title: "Simulate the picks",
    body: "Step through each pick in order: open the shed, pass the weft, beat it in, and advance the warp. The recorded events can be replayed or scrubbed.",
  },
  {
    n: "07",
    title: "Inspect and export",
    body: "Look at the 2D pattern, draft, cloth preview, and simplified 3D loom. Then save the work as .weave, JSON, SVG, or PNG.",
  },
];

const REFUSALS = [
  {
    title: "No silent assumptions.",
    body: "Missing details become questions. Anything inferred or filled in by default is marked that way, with the rule used to fill it.",
  },
  {
    title: "No made-up structures.",
    body: "If you ask for a structure outside the supported list, such as waffle weave, WEAVE says so and lists what it does support. It never quietly swaps in something else.",
  },
  {
    title: "No physical loom control.",
    body: "WEAVE drafts and simulates in software. It does not drive loom hardware, and the 3D loom is a simplified view, not a claim of physical accuracy.",
  },
];

const PRINCIPLES = [
  {
    tone: "powder",
    title: "Repeatable",
    body: "Same brief, same inputs, same result. No randomness and no hidden model on the main path.",
  },
  {
    tone: "lavender",
    title: "Inspectable",
    body: "Every step leaves something you can open and check: the design spec, source file, 2D pattern, findings, draft, simulation log, and cloth preview.",
  },
  {
    tone: "mint",
    title: "Honest",
    body: "Labels mean what they say. Inconclusive is never treated as a pass, and limits are stated up front, not buried.",
  },
  {
    tone: "solar",
    title: "Local-first",
    body: "Runs on your machine. Your designs and files stay there. No account, no uploads, no external AI service.",
  },
];

const STATUS_ROWS: Array<{ tag: string; tone: "ok" | "warn" | "neutral"; text: ReactNode }> = [
  {
    tag: "Shipped",
    tone: "ok",
    text: (
      <>
        <strong>Local release candidate 0.1.0</strong>: rule-based brief reading, checked designs,
        2D pattern, draft, 3D loom simulation, cloth preview, and exports in the browser workspace.
      </>
    ),
  },
  {
    tag: "In use",
    tone: "ok",
    text: (
      <>
        <strong>The rule-based brief reader</strong> handles briefs. It follows fixed rules and
        records where every value came from.
      </>
    ),
  },
  {
    tag: "Not used",
    tone: "neutral",
    text: (
      <>
        <strong>The small language model path</strong> is kept for testing and comparison only.
        Briefs do not use it.
      </>
    ),
  },
  {
    tag: "Not claimed",
    tone: "warn",
    text: (
      <>
        <strong>Formal human acceptance testing</strong> has not been done, and{" "}
        <strong>expert weaving review</strong> is still provisional. Treat the output as an
        inspectable draft, not a certified production pattern.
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
        <strong>Interactive draft editing</strong>, loom hardware control, and physical-accuracy
        claims for the 3D loom are not part of this release.
      </>
    ),
  },
];

const TECH_ROWS = [
  { label: "Brief reader", value: "BaselineAdapter: fixed rules, with the source recorded for every value." },
  { label: "Compiler", value: ".weave source goes through a parser, consistency checks, and a hash-linked compiled record." },
  { label: "Pattern engine", value: "Six structure families, fixed variants, and a 2D pattern grid for each." },
  { label: "Checks", value: "Rule IDs, severities, expected vs actual values, and end and pick coordinates." },
  { label: "Draft & simulation", value: "Threading, tie-up, treadling, lift plan, and a recorded pick-by-pick simulation." },
  { label: "Stack", value: "React and Vite workspace, a local Python engine, and files stored on your machine." },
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
              “A navy 2/2 twill scarf, 16 cm by 150 cm, with a fringed finish” is a good start. But a
              loom, a checking tool, or a colleague cannot verify it yet. WEAVE exists to close that
              gap, and to be open about what it can and cannot check.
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
              A brief is a wish. A specification is something you can check.
            </h2>
          </div>
          <div className="about-why__body">
            <p>
              Most weaving tools ask you to think like a loom before you can think like a designer.
              Or they hide how they read your words: you type a sentence, something comes out, and
              you have to guess what was understood, what was assumed, and what was quietly
              ignored.
            </p>
            <p>
              WEAVE takes the opposite route. It reads the brief in the open, lays out the design
              field by field, asks when something essential is missing, says no when it cannot
              support a request, and leaves something inspectable at every step. The result is
              still yours to judge, but you can see exactly what you are judging.
            </p>
            <blockquote className="about-pullquote">
              &ldquo;Bring the intent. WEAVE makes it structured, checkable, and visible, and tells
              you where the limits are.&rdquo;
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
              Seven steps, each with something to show for it.
            </h2>
            <p className="about-section-head__lede">
              Nothing is checked or fixed in the browser. Each step takes the checked result of the
              step before and returns clear evidence.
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
                <span>who know the object, the mood, and the colors before they know the draft.</span>
              </li>
              <li>
                <strong>Weavers</strong>
                <span>who want a fast, checkable draft and a clear list of what was assumed.</span>
              </li>
              <li>
                <strong>Engineers and researchers</strong>
                <span>who want a repeatable pipeline they can inspect, test, and extend.</span>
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
              for you to discover.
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
            <p className="eyebrow">Under the hood, briefly</p>
            <h2 id="about-tech-title" className="about-section-head__title">
              Small pieces, each doing one visible job.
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
              Bring a brief. See what WEAVE does with it.
            </h2>
            <p className="about-cta__lede">
              Open the studio to try a real brief, or browse the samples first. No account or setup
              is needed.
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
