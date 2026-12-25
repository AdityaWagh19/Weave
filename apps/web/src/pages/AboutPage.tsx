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
    title: "Interpret",
    body: "Read the natural-language brief with the deterministic baseline interpreter. Stated values become explicit fields; rule-derived values are labelled inferred or defaulted, with a reason.",
  },
  {
    n: "02",
    title: "Clarify",
    body: "If the structure or another essential detail is missing, stop and ask a concrete question with candidates. If a request is outside the registry, say so and list what is supported.",
  },
  {
    n: "03",
    title: "Structure",
    body: "Emit the DesignSpec as canonical .weave DSL, parse it, run semantic checks and compile a hash-linked intermediate representation.",
  },
  {
    n: "04",
    title: "Validate",
    body: "Generate the picks × ends interlacement matrix, then check shape, repeat, floats and constraints. Findings carry rule IDs, plain messages and exact coordinates.",
  },
  {
    n: "05",
    title: "Draft",
    body: "Group the validated pattern into shafts and treadles: threading, tie-up, treadling and a lift plan that fit the loom profile.",
  },
  {
    n: "06",
    title: "Simulate",
    body: "Walk the dobby picks deterministically — shed, insert, beat-up, take-up — recording event-sourced state that can be replayed or scrubbed.",
  },
  {
    n: "07",
    title: "Inspect & export",
    body: "Look at the matrix, draft, preview and simplified 3D loom, then take the work away as .weave, JSON, SVG or PNG.",
  },
];

const REFUSALS = [
  {
    title: "No silent assumptions.",
    body: "Missing details become clarification questions. Anything inferred or defaulted is labelled as such, with the rule that produced it.",
  },
  {
    title: "No unsupported fabrication.",
    body: "If a structure sits outside the frozen registry — waffle weave, for example — WEAVE says so and lists what is supported. It never substitutes a structure quietly.",
  },
  {
    title: "No physical loom control.",
    body: "WEAVE drafts and simulates in software. It does not drive hardware, and the 3D loom is a simplified visualization, not a physical-accuracy claim.",
  },
];

const PRINCIPLES = [
  {
    tone: "powder",
    title: "Deterministic",
    body: "Same brief, same inputs, same result. No randomness or hidden model on the core path.",
  },
  {
    tone: "lavender",
    title: "Inspectable",
    body: "Every stage leaves an artifact: spec, DSL, IR, matrix, findings, draft, trace, preview.",
  },
  {
    tone: "mint",
    title: "Honest",
    body: "Statuses mean what they say. Inconclusive is never a pass; limitations are named, not buried.",
  },
  {
    tone: "solar",
    title: "Local-first",
    body: "Runs beside your files with SQLite and local artifacts. No account, no upload, no external model.",
  },
];

const STATUS_ROWS: Array<{ tag: string; tone: "ok" | "warn" | "neutral"; text: ReactNode }> = [
  {
    tag: "Shipped",
    tone: "ok",
    text: (
      <>
        <strong>Local release candidate 0.1.0</strong> — deterministic interpretation, compiled DSL/IR,
        pattern generation, validation, drafting, simulation, preview artifacts and the browser
        workspace.
      </>
    ),
  },
  {
    tag: "Authoritative",
    tone: "ok",
    text: (
      <>
        <strong>The deterministic language path</strong> (BaselineAdapter) interprets live briefs. It is
        rule-based and provenance-aware by design.
      </>
    ),
  },
  {
    tag: "Not selected",
    tone: "neutral",
    text: (
      <>
        <strong>The small-language-model path</strong> exists for diagnostics and evaluation only; it is
        not selected for the live pipeline.
      </>
    ),
  },
  {
    tag: "Not claimed",
    tone: "warn",
    text: (
      <>
        <strong>A1 human acceptance</strong> has not been claimed, and <strong>domain review</strong>{" "}
        remains provisional. Treat structural output as inspectable draft work, not a certified
        production pattern.
      </>
    ),
  },
  {
    tag: "Not exercised",
    tone: "warn",
    text: (
      <>
        <strong>Postgres and Docker runtime</strong> are supported by configuration, but were not
        executed locally for this release candidate.
      </>
    ),
  },
  {
    tag: "Deferred",
    tone: "warn",
    text: (
      <>
        <strong>Interactive draft editing</strong>, hardware control and physical-accuracy claims for the
        3D loom are out of scope for this release.
      </>
    ),
  },
];

const TECH_ROWS = [
  { label: "Interpreter", value: "BaselineAdapter — deterministic, rule-based, provenance on every field." },
  { label: "Compiler", value: "Canonical .weave DSL → parser → semantic checks → hash-linked IR." },
  { label: "Pattern engine", value: "Six structure families with frozen R1 variants and canonical interlacement matrices." },
  { label: "Validation", value: "Explicit rule IDs, severities, expected vs actual and end/pick coordinates." },
  { label: "Draft & simulation", value: "Threading, tie-up, treadling, lift plan, event-sourced pick simulation." },
  { label: "Stack", value: "React + Vite workspace, FastAPI core, SQLite and filesystem artifacts." },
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
              “A navy 2/2 twill scarf, 16 cm by 150 cm, with a fringed finish” is a good start. But it
              is not yet something a loom, a validator or a colleague can check. WEAVE exists to
              close that gap — openly, and without pretending the gap isn&rsquo;t there.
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
              Weaving tools usually ask you to think like a loom before you can think like a
              designer. Or they hide the interpretation away: you type a sentence, something comes
              out, and you are left to guess which parts were understood, which were assumed and
              which were quietly ignored.
            </p>
            <p>
              WEAVE takes the opposite route. It reads the brief in the open, lays out the spec
              field by field, asks when something essential is missing, refuses what it cannot
              honestly support, and backs each stage with an artifact you can inspect. The result is
              still yours to judge — but at least you can see exactly what you are judging.
            </p>
            <blockquote className="about-pullquote">
              &ldquo;Bring the intent. WEAVE makes it structured, checkable and visible — and tells you
              where the limits are.&rdquo;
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
              Nothing is validated or repaired in the browser. Each stage consumes the previous
              validated artifact and returns explicit evidence.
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
              The refusals matter as much as the features.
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
                <span>who know the object, the mood and the colours before they know the draft.</span>
              </li>
              <li>
                <strong>Weavers</strong>
                <span>who want a fast, checkable draft and a clear list of what was assumed.</span>
              </li>
              <li>
                <strong>Engineers and researchers</strong>
                <span>who need a deterministic, inspectable pipeline with artifacts they can test and extend.</span>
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
              WEAVE is a local release candidate. The honest version of &ldquo;what works&rdquo; includes
              what has not been proven yet — so it is written down here, not left for you to
              discover.
            </p>
            <a href="#/demo" className="about-status__link">
              See a real frozen run <ArrowUpRight size={14} aria-hidden="true" />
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
              Open the studio with the local API running, or walk through the frozen demo first —
              no backend, no account, no setup.
            </p>
            <div className="about-cta__actions">
              <a href="#/studio" className="btn btn--primary btn--lg">
                Open the studio
                <ArrowUpRight size={16} aria-hidden="true" />
              </a>
              <a href="#/demo" className="about-cta__link">
                Walk through the guided demo <ArrowRight size={15} aria-hidden="true" />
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
