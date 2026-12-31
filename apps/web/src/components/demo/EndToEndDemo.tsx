import * as Tabs from "@radix-ui/react-tabs";
import clsx from "clsx";
import {
  ArrowLeft,
  ArrowRight,
  ArrowUpRight,
  Check,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  Copy,
  FileCode2,
  Grid3X3,
  Minus,
  Palette,
  Plus,
  Ruler,
  Shirt,
} from "lucide-react";
import { useEffect, useMemo, useRef, useState, type ReactNode } from "react";

import { loadDemoData } from "../../lib/demo";
import { demoEntryByKey } from "../../lib/demoMeta";
import type { DesignRun } from "../../types";
import { twillMatrix } from "../landing/structures";
import { ErrorCard, LoadingPanel } from "../ui";

type Dict = Record<string, unknown>;

interface DemoBundle {
  scarf: DesignRun;
  clarify: DesignRun;
  invalid: DesignRun;
  unsupported: DesignRun;
}

const STEPS = [
  {
    key: "brief",
    label: "Brief",
    eyebrow: "The brief",
    title: "Start with a plain sentence.",
    lede: "This brief names an object, a structure, a repeat, colors, densities, a size, and a finish, enough for WEAVE to check every detail.",
  },
  {
    key: "interpretation",
    label: "Interpretation",
    eyebrow: "Interpretation",
    title: "Your sentence becomes a design spec.",
    lede: "A rule-based reader turns the brief into a design spec. Every value shows where it came from. Nothing is invented and nothing is hidden.",
  },
  {
    key: "clarify",
    label: "Clarify",
    eyebrow: "Clarify",
    title: "When a brief is missing something, WEAVE asks.",
    lede: "A vague brief gets a concrete question instead of a guess. Try the vague sample and see how a follow-up answer becomes a valid design.",
  },
  {
    key: "source",
    label: "Source",
    eyebrow: "Structured source",
    title: "A plain source file you can read and check.",
    lede: "The design is written as a .weave source file, then compiled into a linked record. Here is the source from this sample, line for line.",
  },
  {
    key: "validation",
    label: "Checks",
    eyebrow: "Checks",
    title: "Rules run before the loom does.",
    lede: "The checks compare the 2D pattern against explicit rules. Passing is specific, and so is failing: every finding carries a plain message and exact coordinates.",
  },
  {
    key: "result",
    label: "Result",
    eyebrow: "Result",
    title: "A checked design, simulated and ready to export.",
    lede: "Everything lines up: the checked 2D pattern, the 4-shaft draft, a finished simulation that matches the pattern, and a cloth preview you can export.",
  },
] as const;

type StepKey = (typeof STEPS)[number]["key"];

/* -------------------------------------------------------------------------- */
/* Small value readers: the sample data is real JSON, read defensively        */
/* -------------------------------------------------------------------------- */

function asDict(value: unknown): Dict {
  return value && typeof value === "object" && !Array.isArray(value) ? (value as Dict) : {};
}

function asArray(value: unknown): unknown[] {
  return Array.isArray(value) ? value : [];
}

function asString(value: unknown): string | null {
  return typeof value === "string" && value.length > 0 ? value : null;
}

function text(value: unknown, fallback = "n/a"): string {
  if (typeof value === "string" && value.length > 0) return value;
  if (typeof value === "number" || typeof value === "boolean") return String(value);
  if (Array.isArray(value)) return value.map((item) => text(item, "")).filter(Boolean).join("; ");
  return fallback;
}

function titleWord(value: string | null): string {
  if (!value) return "Not stated";
  return value.charAt(0).toUpperCase() + value.slice(1);
}

function listJoin(value: unknown): string {
  const items = asArray(value).map((item) => text(item, "")).filter(Boolean);
  return items.length > 0 ? items.join(", ") : "n/a";
}

/* -------------------------------------------------------------------------- */
/* Step 1: the brief                                                          */
/* -------------------------------------------------------------------------- */

function BriefStep({ run }: { run: DesignRun }) {
  const prompt = run.prompt ?? "";
  return (
    <div className="e2e-brief">
      <div className="e2e-brief__box">
        <div className="e2e-brief__label-row">
          <label htmlFor="e2e-brief-prompt" className="field-label">
            The brief, as written
          </label>
        </div>
        <textarea
          id="e2e-brief-prompt"
          className="e2e-brief__prompt"
          value={prompt}
          readOnly
          rows={4}
          spellCheck={false}
          aria-describedby="e2e-brief-hint"
        />
        <div className="e2e-brief__foot">
          <span id="e2e-brief-hint">Navy &amp; cream twill scarf</span>
        </div>
      </div>
      <div className="e2e-brief__side">
        <p className="e2e-kicker">What the brief already gives us</p>
        <ul className="e2e-check-list">
          <li>
            <Check size={15} aria-hidden="true" />
            <span>
              Object: <strong>scarf</strong>
            </span>
          </li>
          <li>
            <Check size={15} aria-hidden="true" />
            <span>
              Structure: <strong>2/2 twill</strong>, 8 × 8 repeat
            </span>
          </li>
          <li>
            <Check size={15} aria-hidden="true" />
            <span>
              Yarns: <strong>navy &amp; cream</strong>, 24 ends/cm warp, 22 picks/cm weft
            </span>
          </li>
          <li>
            <Check size={15} aria-hidden="true" />
            <span>
              Size &amp; finish: <strong>16 × 150 cm</strong>, fringed
            </span>
          </li>
        </ul>
        <p className="e2e-honest-note">
          In the studio, a fixed rule-based reader handles the brief on your machine.
        </p>
      </div>
    </div>
  );
}

/* -------------------------------------------------------------------------- */
/* Step 2: interpretation                                                     */
/* -------------------------------------------------------------------------- */

function ProvTag({ source }: { source?: string | null }) {
  if (!source) return null;
  const tone = source === "explicit" ? "explicit" : source === "inferred" ? "inferred" : "defaulted";
  return <span className={`prov prov--${tone}`}>{source}</span>;
}

function SpecField({
  icon,
  label,
  source,
  children,
}: {
  icon: ReactNode;
  label: string;
  source?: string | null;
  children: ReactNode;
}) {
  return (
    <section className="spec-field">
      <header className="spec-field__head">
        <span className="spec-field__icon" aria-hidden="true">
          {icon}
        </span>
        <h4 className="spec-field__label">{label}</h4>
        <ProvTag source={source} />
      </header>
      <div className="spec-field__body">{children}</div>
    </section>
  );
}

function InterpretationStep({ run }: { run: DesignRun }) {
  const spec = asDict(run.design_spec);
  const prov = asDict(spec.provenance);
  const provSource = (key: string): string | null => asString(asDict(prov[key]).source);

  const application = asDict(spec.application);
  const params = asDict(spec.parameters);
  const repeat = asDict(spec.repeat);
  const yarns = asDict(spec.yarn_systems);
  const warp = asDict(yarns.warp);
  const weft = asDict(yarns.weft);
  const warpDensity = asDict(warp.density);
  const weftDensity = asDict(weft.density);
  const dims = asDict(spec.physical_dimensions);
  const construction = asDict(spec.construction);
  const motifs = asArray(spec.motifs);
  const panels = asArray(spec.panels);

  const provenanceCounts = Object.values(prov).reduce<Record<string, number>>((acc, entry) => {
    const source = asString(asDict(entry).source);
    if (source) acc[source] = (acc[source] ?? 0) + 1;
    return acc;
  }, {});
  const explicitCount = provenanceCounts.explicit ?? 0;
  const inferredCount = provenanceCounts.inferred ?? 0;
  const defaultedCount = provenanceCounts.defaulted ?? 0;

  return (
    <div className="e2e-interpret">
      <div className="spec-fields">
        <SpecField icon={<Shirt size={16} />} label="Product & context" source={provSource("application")}>
          <p className="spec-field__value">{titleWord(asString(application.product))}</p>
          <p className="spec-field__line">
            Application · product: <code>{asString(application.product) ?? "n/a"}</code>
          </p>
          <p className="spec-field__muted">
            {asString(application.use) || asString(application.style)
              ? [asString(application.use), asString(application.style)].filter(Boolean).join(" · ")
              : "No use or style was stated in this brief."}
          </p>
        </SpecField>

        <SpecField icon={<Grid3X3 size={16} />} label="Structure & pattern" source={provSource("structure")}>
          <p className="spec-field__value">
            {titleWord(asString(spec.structure))} <span className="spec-field__variant">{asString(spec.variant) ?? ""}</span>
          </p>
          <p className="spec-field__line">
            Repeat: <strong>{text(repeat.warp)} ends × {text(repeat.weft)} picks</strong>
          </p>
          <ul className="spec-params">
            <li>
              <span>Warp over</span> <strong>{text(params.warp_over)}</strong> <ProvTag source={provSource("parameters.warp_over")} />
            </li>
            <li>
              <span>Weft over</span> <strong>{text(params.weft_over)}</strong> <ProvTag source={provSource("parameters.weft_over")} />
            </li>
            <li>
              <span>Step</span> <strong>{text(params.step)}</strong> <ProvTag source={provSource("parameters.step")} />
            </li>
            <li>
              <span>Direction</span> <strong>{text(params.direction)}</strong> <ProvTag source={provSource("parameters.direction")} />
            </li>
          </ul>
        </SpecField>

        <SpecField icon={<Palette size={16} />} label="Yarns & density" source={provSource("yarn_systems")}>
          <p className="spec-field__value">
            {listJoin(warp.colours)} <span className="spec-field__muted-inline">warp &amp; weft</span>
          </p>
          <p className="spec-field__line">
            Warp: {text(warpDensity.amount)} {text(warpDensity.unit).replace(/_/g, " ")}
          </p>
          <p className="spec-field__line">
            Weft: {text(weftDensity.amount)} {text(weftDensity.unit).replace(/_/g, " ")}
          </p>
          <p className="spec-field__muted">
            {asString(warp.material) || asString(weft.material)
              ? `Material: ${asString(warp.material) ?? asString(weft.material)}`
              : "Fiber material was not stated."}
          </p>
        </SpecField>

        <SpecField
          icon={<Ruler size={16} />}
          label="Size, finish & surface pattern"
          source={provSource("physical_dimensions") ?? provSource("construction")}
        >
          <p className="spec-field__value">
            {text(dims.width_cm)} × {text(dims.length_cm)} cm
          </p>
          <p className="spec-field__line">
            Construction: <strong>{text(construction.finish)} finish</strong> · {text(construction.layers)} layer
          </p>
          <p className="spec-field__muted">
            Motifs and panels:{" "}
            {motifs.length === 0 && panels.length === 0
              ? "none in this design. The brief did not ask for any."
              : `${motifs.length} motif(s), ${panels.length} panel(s).`}
          </p>
        </SpecField>
      </div>

      <div className="e2e-prov">
        <div className="e2e-prov__summary">
          <p className="e2e-kicker">Where these values came from</p>
          <p>
            Sources are recorded for <strong>{Object.keys(prov).length}</strong> fields:{" "}
            <strong>{explicitCount}</strong> explicit · <strong>{inferredCount}</strong> inferred ·{" "}
            <strong>{defaultedCount}</strong> defaulted.
          </p>
        </div>
        <dl className="e2e-prov__legend">
          <div>
            <dt>
              <span className="prov prov--explicit">explicit</span>
            </dt>
            <dd>Stated in the brief.</dd>
          </div>
          <div>
            <dt>
              <span className="prov prov--inferred">inferred</span>
            </dt>
            <dd>Worked out from the rules. For example, 2/2 means two ends over, two under.</dd>
          </div>
          <div>
            <dt>
              <span className="prov prov--defaulted">defaulted</span>
            </dt>
            <dd>Filled in from a default value and marked as such.</dd>
          </div>
        </dl>
        <p className="e2e-honest-note">
          Fields that are not part of the design are left out, not filled in.
        </p>
      </div>
    </div>
  );
}

/* -------------------------------------------------------------------------- */
/* Step 3: clarify                                                            */
/* -------------------------------------------------------------------------- */

function ClarifyStep({ bundle }: { bundle: DemoBundle }) {
  const { scarf, clarify, unsupported } = bundle;
  const [showAmbiguous, setShowAmbiguous] = useState(false);

  const questions = asArray(clarify.clarifications).length
    ? asArray(clarify.clarifications).map(asDict)
    : asArray(asDict(clarify.design_spec).clarifications).map(asDict);
  const first = questions[0] ?? {};
  const question = asString(first.question) ?? "Which structure would you like to weave?";
  const reason = asString(first.reason) ?? "No supported structure was identified.";
  const candidates = asArray(first.candidates).map((item) => text(item));

  const unsupportedItems = asArray(unsupported.unsupported).map(asDict);
  const unsupportedFirst = unsupportedItems[0] ?? {};
  const supportedFamilies = asArray(unsupportedFirst.supported).map((item) => text(item));

  return (
    <div className="e2e-clarify">
      <div className="e2e-checks">
        <p className="e2e-kicker">Checks on this brief</p>
        <ul className="e2e-check-list">
          <li>
            <CheckCircle2 size={15} aria-hidden="true" />
            <span>
              Structure found: <strong>2/2 twill</strong>
            </span>
          </li>
          <li>
            <CheckCircle2 size={15} aria-hidden="true" />
            <span>
              Repeat found: <strong>8 × 8</strong>
            </span>
          </li>
          <li>
            <CheckCircle2 size={15} aria-hidden="true" />
            <span>Colors, densities, size, and finish read as stated</span>
          </li>
        </ul>
        <p className="e2e-checks__note">
          Nothing was missing or conflicting in this brief. Four values were not written out, so
          they were filled in by rule and marked: <strong>direction</strong> and{" "}
          <strong>step</strong> (defaulted), <strong>warp over</strong> and <strong>weft over</strong>{" "}
          (inferred from the 2/2 variant).
        </p>
      </div>

      <div className="e2e-clarify__bar">
        <button
          type="button"
          className="btn btn--secondary btn--sm"
          aria-expanded={showAmbiguous}
          aria-controls="e2e-ambiguous-panel"
          onClick={() => setShowAmbiguous((value) => !value)}
          data-testid="e2e-ambiguous-toggle"
        >
          {showAmbiguous ? <Minus size={14} aria-hidden="true" /> : <Plus size={14} aria-hidden="true" />}
          {showAmbiguous ? "Hide the vague brief" : "Try the vague brief"}
        </button>
        <span className="e2e-clarify__hint">“{clarify.prompt}”</span>
      </div>

      {showAmbiguous ? (
        <div id="e2e-ambiguous-panel" className="e2e-clarify__flow" data-testid="e2e-ambiguous-panel">
          <article className="clarify-card">
            <header className="clarify-card__head">
              <span className="clarify-card__step">1 · The vague brief</span>
            </header>
            <blockquote className="clarify-quote">“{clarify.prompt}”</blockquote>
            <p className="clarify-card__meta">
              No pattern, draft, or simulation is made until the question is answered.
            </p>
          </article>

          <ArrowRight className="clarify-arrow" size={18} aria-hidden="true" />

          <article className="clarify-card clarify-card--question">
            <header className="clarify-card__head">
              <span className="clarify-card__step">2 · WEAVE asks</span>
            </header>
            <p className="clarify-question">{question}</p>
            <p className="clarify-reason">{reason}</p>
            <div className="clarify-candidates" aria-label="Candidate structures">
              {candidates.map((candidate) => (
                <span key={candidate} className="clarify-candidate">
                  {candidate}
                </span>
              ))}
            </div>
          </article>

          <ArrowRight className="clarify-arrow" size={18} aria-hidden="true" />

          <article className="clarify-card clarify-card--resolved">
            <header className="clarify-card__head">
              <span className="clarify-card__step">3 · A follow-up answer</span>
            </header>
            <blockquote className="clarify-quote clarify-quote--sm">“{scarf.prompt}”</blockquote>
            <p className="clarify-resolved">
              Resolves to{" "}
              <strong>2/2 twill · 8 × 8 · navy &amp; cream · 16 × 150 cm · fringed finish</strong>, a
              valid design.
            </p>
          </article>
        </div>
      ) : null}

      {showAmbiguous ? (
        <p className="e2e-honest-note">
          This sample stops at the question. The follow-up answer shown here is the scarf brief
          from this walkthrough, a separate sample run that supplies the missing structure and
          resolves to a valid design.
        </p>
      ) : null}

      <details className="e2e-details">
        <summary>What if a structure is not supported?</summary>
        <div className="e2e-details__body">
          <p className="e2e-detail-quote">“{unsupported.prompt}”</p>
          <p className="e2e-detail-row">
            <span>
              <strong>{titleWord(text(unsupportedFirst.item, "waffle"))}</strong>: not in the
              supported list yet. No other structure is guessed in its place.
            </span>
          </p>
          <p className="e2e-detail-label">Supported structure families</p>
          <div className="clarify-candidates">
            {supportedFamilies.map((family) => (
              <span key={family} className="clarify-candidate">
                {family}
              </span>
            ))}
          </div>
        </div>
      </details>
    </div>
  );
}

/* -------------------------------------------------------------------------- */
/* Step 4: source file + schema table                                         */
/* -------------------------------------------------------------------------- */

function legacyCopy(value: string): boolean {
  try {
    const area = document.createElement("textarea");
    area.value = value;
    area.setAttribute("readonly", "");
    area.style.position = "fixed";
    area.style.top = "-1000px";
    area.style.opacity = "0";
    document.body.appendChild(area);
    area.select();
    const ok = document.execCommand("copy");
    area.remove();
    return ok;
  } catch {
    return false;
  }
}

function SourceStep({ run }: { run: DesignRun }) {
  const source = run.dsl_source ?? "";
  const lines = source.replace(/\n+$/, "").split("\n");
  const [expanded, setExpanded] = useState(false);
  const [copied, setCopied] = useState<"idle" | "copied" | "failed">("idle");
  const timer = useRef<number | null>(null);

  useEffect(
    () => () => {
      if (timer.current) window.clearTimeout(timer.current);
    },
    [],
  );

  const onCopy = async () => {
    let ok = false;
    try {
      if (navigator.clipboard?.writeText) {
        await navigator.clipboard.writeText(source);
        ok = true;
      }
    } catch {
      ok = false;
    }
    if (!ok) ok = legacyCopy(source);
    setCopied(ok ? "copied" : "failed");
    if (timer.current) window.clearTimeout(timer.current);
    timer.current = window.setTimeout(() => setCopied("idle"), 2200);
  };

  const spec = asDict(run.design_spec);
  const repeat = asDict(spec.repeat);
  const params = asDict(spec.parameters);
  const yarns = asDict(spec.yarn_systems);
  const warp = asDict(yarns.warp);
  const weft = asDict(yarns.weft);
  const warpDensity = asDict(warp.density);
  const weftDensity = asDict(weft.density);
  const dims = asDict(spec.physical_dimensions);
  const construction = asDict(spec.construction);
  const application = asDict(spec.application);

  const rows: Array<{ label: string; value: ReactNode }> = [
    {
      label: "Structure",
      value: (
        <>
          <code>{text(spec.structure)}</code> · variant <code>{text(spec.variant)}</code>
        </>
      ),
    },
    {
      label: "Repeat",
      value: (
        <>
          {text(repeat.warp)} ends × {text(repeat.weft)} picks
        </>
      ),
    },
    {
      label: "Parameters",
      value: (
        <>
          <code>warp_over</code> {text(params.warp_over)} · <code>weft_over</code> {text(params.weft_over)} ·{" "}
          <code>step</code> {text(params.step)} · <code>direction</code> {text(params.direction)}
        </>
      ),
    },
    {
      label: "Yarns",
      value: (
        <>
          Warp: {listJoin(warp.colours)} · {text(warpDensity.amount)} {text(warpDensity.unit).replace(/_/g, " ")}
          <br />
          Weft: {listJoin(weft.colours)} · {text(weftDensity.amount)} {text(weftDensity.unit).replace(/_/g, " ")}
        </>
      ),
    },
    {
      label: "Physical dimensions",
      value: (
        <>
          {text(dims.width_cm)} cm wide × {text(dims.length_cm)} cm long
        </>
      ),
    },
    {
      label: "Construction",
      value: (
        <>
          <code>finish</code> {text(construction.finish)} · <code>layers</code> {text(construction.layers)}
        </>
      ),
    },
    {
      label: "Application",
      value: (
        <>
          <code>product</code> {text(application.product)}
        </>
      ),
    },
    {
      label: "Status",
      value: <>{text(spec.status)}</>,
    },
  ];

  return (
    <div className="e2e-source">
      <div className={clsx("e2e-code", !expanded && "is-collapsed")}>
        <div className="e2e-code__bar">
          <span className="e2e-code__file">
            <FileCode2 size={14} aria-hidden="true" /> weave-design.weave
          </span>
          <div className="e2e-code__actions">
            <button
              type="button"
              className="btn btn--quiet btn--sm e2e-code__btn"
              aria-expanded={expanded}
              aria-controls="e2e-code-lines"
              onClick={() => setExpanded((value) => !value)}
            >
              {expanded ? (
                <>
                  Collapse <ChevronUp size={14} aria-hidden="true" />
                </>
              ) : (
                <>
                  Expand all {lines.length} lines <ChevronDown size={14} aria-hidden="true" />
                </>
              )}
            </button>
            <button
              type="button"
              className="btn btn--quiet btn--sm e2e-code__btn"
              onClick={onCopy}
              data-testid="e2e-copy-dsl"
            >
              {copied === "copied" ? <Check size={14} aria-hidden="true" /> : <Copy size={14} aria-hidden="true" />}
              <span aria-live="polite">
                {copied === "copied" ? "Copied" : copied === "failed" ? "Copy failed" : "Copy source"}
              </span>
            </button>
          </div>
        </div>
        <ol id="e2e-code-lines" className="e2e-code__lines">
          {lines.map((line, index) => (
            <li
              key={index}
              className={clsx("e2e-code__line", !expanded && index >= 11 && "is-hidden")}
            >
              <span className="e2e-code__num" aria-hidden="true">
                {index + 1}
              </span>
              <code className="e2e-code__text">{line.length > 0 ? line : " "}</code>
            </li>
          ))}
        </ol>
        {!expanded ? <div className="e2e-code__fade" aria-hidden="true" /> : null}
      </div>

      <div className="e2e-schema">
        <div className="e2e-schema__head">
          <h4>Design spec · key fields</h4>
        </div>
        <table className="e2e-table">
          <caption className="sr-only">Key fields of the design spec</caption>
          <tbody>
            {rows.map((row) => (
              <tr key={row.label}>
                <th scope="row">{row.label}</th>
                <td>{row.value}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <p className="e2e-honest-note e2e-source__note">
        WEAVE parses the .weave file and compiles it into a linked design record.
      </p>
    </div>
  );
}

/* -------------------------------------------------------------------------- */
/* Step 5: checks                                                             */
/* -------------------------------------------------------------------------- */

function ValidationStep({ main, invalid }: { main: DesignRun; invalid: DesignRun }) {
  const [showFail, setShowFail] = useState(false);

  const validation = asDict(main.validation);
  const summary = asDict(validation.summary);
  const rules = asArray(validation.rules_evaluated).map((rule) => text(rule));

  const invalidValidation = asDict(invalid.validation);
  const invalidSummary = asDict(invalidValidation.summary);
  const findings = asArray(invalidValidation.findings).map(asDict);
  const firstCoords = asArray(findings[0]?.coordinates).map(asDict);
  const mismatchCells = new Set(firstCoords.map((coord) => `${Number(coord.pick)}-${Number(coord.end)}`));
  const matrix = twillMatrix(2, 2, 8, 8);
  const coordinateCount = findings.reduce((max, finding) => Math.max(max, asArray(finding.coordinates).length), 0);

  return (
    <div className="e2e-validation">
      <div className="e2e-valid">
        <div className="e2e-valid__lead">
          <span className="e2e-valid__icon" aria-hidden="true">
            <CheckCircle2 size={22} />
          </span>
          <div>
            <p className="e2e-valid__status">Valid</p>
            <p className="e2e-valid__sub">All pattern checks passed with no findings</p>
          </div>
        </div>
        <dl className="e2e-stats">
          <div>
            <dt>Rules evaluated</dt>
            <dd>{rules.length}</dd>
          </div>
          <div>
            <dt>Errors</dt>
            <dd>{text(summary.errors, "0")}</dd>
          </div>
          <div>
            <dt>Warnings</dt>
            <dd>{text(summary.warnings, "0")}</dd>
          </div>
          <div>
            <dt>Inconclusive</dt>
            <dd>{text(summary.inconclusive, "0")}</dd>
          </div>
          <div>
            <dt>Findings</dt>
            <dd>{text(summary.total, "0")}</dd>
          </div>
        </dl>
        <div className="e2e-rules">
          <span className="e2e-rules__label">Rules evaluated</span>
          <ul>
            {rules.map((rule) => (
              <li key={rule}>{rule}</li>
            ))}
          </ul>
        </div>
        <p className="e2e-honest-note">
          These checks cover the 2D pattern before anything is sent to the loom.
        </p>
      </div>

      <div className="e2e-validation__bar">
        <button
          type="button"
          className="btn btn--secondary btn--sm"
          aria-expanded={showFail}
          aria-controls="e2e-fail-panel"
          onClick={() => setShowFail((value) => !value)}
          data-testid="e2e-fail-toggle"
        >
          {showFail ? <Minus size={14} aria-hidden="true" /> : <Plus size={14} aria-hidden="true" />}
          {showFail ? "Hide the failing check" : "See a failing check"}
        </button>
        <span className="e2e-clarify__hint">“{invalid.prompt}”</span>
      </div>

      {showFail ? (
        <div id="e2e-fail-panel" className="e2e-fail" data-testid="e2e-fail-panel">
          <div className="e2e-fail__head">
            <div>
              <p className="e2e-fail__kicker">Failing check</p>
              <blockquote className="e2e-fail__prompt">“{invalid.prompt}”</blockquote>
            </div>
            <div className="e2e-fail__head-tags">
              <span className="e2e-fail__tagline">
                {text(invalidSummary.total, String(findings.length))} findings, {text(invalidSummary.errors, String(findings.length))} errors
              </span>
            </div>
          </div>

          <div className="e2e-fail__grid">
            <div className="e2e-fail__matrix">
              <div className="e2e-fail__matrix-head">
                <span>2D pattern · 8 × 8</span>
                <span className="e2e-fail__mismatch-count">{coordinateCount} mismatched cells</span>
              </div>
              <div
                className="e2e-mini-matrix"
                role="img"
                aria-label={`8 by 8 twill pattern with ${coordinateCount} mismatched symmetry cells outlined`}
              >
                {matrix.map((row, y) =>
                  row.map((cell, x) => (
                    <span
                      key={`${x}-${y}`}
                      className={clsx(
                        "e2e-mini-matrix__cell",
                        cell ? "is-warp" : "is-weft",
                        mismatchCells.has(`${y}-${x}`) && "is-mismatch",
                      )}
                    />
                  )),
                )}
              </div>
              <div className="e2e-mini-matrix__legend">
                <span><i className="mm-key mm-key--warp" /> warp over</span>
                <span><i className="mm-key mm-key--weft" /> weft over</span>
                <span><i className="mm-key mm-key--bad" /> mismatched cell</span>
              </div>
            </div>

            <div className="e2e-fail__findings">
              {findings.map((finding, index) => {
                const ruleId = text(finding.rule_id, `FINDING-${index + 1}`);
                const coords = asArray(finding.coordinates).map(asDict);
                const expected = text(finding.expected, "n/a");
                const actual = text(finding.actual, "n/a");
                const suggested = asString(finding.suggested_action);
                return (
                  <article key={`${ruleId}-${index}`} className="finding-card">
                    <header className="finding-card__head">
                      <code className="finding-card__rule">{ruleId}</code>
                      <span className="finding-card__sev">{text(finding.severity, "error")}</span>
                      <span className="finding-card__count">{coords.length} coordinates</span>
                    </header>
                    <p className="finding-card__msg">{text(finding.message)}</p>
                    <dl className="finding-card__meta">
                      <div>
                        <dt>Expected</dt>
                        <dd>{expected}</dd>
                      </div>
                      <div>
                        <dt>Actual</dt>
                        <dd>{actual}</dd>
                      </div>
                    </dl>
                    {coords.length > 0 ? (
                      <p className="finding-card__coords">
                        <span>Coordinates:</span>{" "}
                        {coords.slice(0, 4).map((coord, i) => (
                          <code key={i}>
                            pick {text(coord.pick)} · end {text(coord.end)}
                          </code>
                        ))}
                        {coords.length > 4 ? <span className="finding-card__more">+{coords.length - 4} more</span> : null}
                      </p>
                    ) : null}
                    {suggested ? (
                      <p className="finding-card__action">
                        <strong>Suggested action:</strong> {suggested}
                      </p>
                    ) : null}
                  </article>
                );
              })}
            </div>
          </div>

          <div className="e2e-fail__foot">
            <p>
              <strong>What this means:</strong> the brief asked for vertical symmetry on a 2/2 twill.
              Mirrored columns disagree in {coordinateCount} cells. For example, pick 0, end 0 should
              match pick 0, end 7. The checks report the conflict with your constraint (
              <code>VAL-CON-001</code>) and the symmetry rule itself (<code>VAL-SYM-002</code>).
            </p>
            <p className="e2e-fail__stop">
              Because the checks failed, nothing later in the pipeline was produced: no draft, no
              simulation, and no cloth preview. Rules run the same way every time, and nothing is
              silently ignored or auto-repaired.
            </p>
          </div>
        </div>
      ) : null}
    </div>
  );
}

/* -------------------------------------------------------------------------- */
/* Step 6: result                                                             */
/* -------------------------------------------------------------------------- */

function ResultStep({ run }: { run: DesignRun }) {
  const preview = run.preview_svg ?? "";
  const previewSrc = useMemo(
    () => (preview ? `data:image/svg+xml;charset=utf-8,${encodeURIComponent(preview)}` : null),
    [preview],
  );
  const spec = asDict(run.design_spec);
  const repeat = asDict(spec.repeat);
  const params = asDict(spec.parameters);
  const yarns = asDict(spec.yarn_systems);
  const warp = asDict(yarns.warp);
  const weft = asDict(yarns.weft);
  const warpDensity = asDict(warp.density);
  const weftDensity = asDict(weft.density);
  const dims = asDict(spec.physical_dimensions);
  const construction = asDict(spec.construction);
  const draft = asDict(run.draft);
  const simulation = asDict(run.simulation);
  const events = asArray(simulation.events);
  const artifacts = asArray(run.artifacts).map(asDict);
  const picks = asArray(draft.treadling).length;
  const entryName = demoEntryByKey("scarf")?.name ?? "Navy & cream twill scarf";

  return (
    <div className="e2e-result">
      <figure className="e2e-result__preview">
        {previewSrc ? (
          <img
            src={previewSrc}
            alt="Cloth preview of the navy and cream 2/2 twill scarf pattern, eight by eight pattern"
            width={236}
            height={236}
          />
        ) : (
          <div className="e2e-result__preview-empty">Preview unavailable</div>
        )}
        <figcaption>Cloth preview · 8 × 8 pattern</figcaption>
      </figure>

      <div className="e2e-result__summary">
        <div className="e2e-result__status-row">
          <span className="e2e-result__match">
            <CheckCircle2 size={14} aria-hidden="true" /> Checks passed. Simulation{" "}
            {text(simulation.status, "completed")}
          </span>
          {simulation.matches === true ? (
            <span className="e2e-result__match">
              <CheckCircle2 size={14} aria-hidden="true" /> Final pattern matches the expected design
            </span>
          ) : null}
        </div>

        <dl className="e2e-result__facts">
          <div>
            <dt>Design</dt>
            <dd>{entryName}</dd>
          </div>
          <div>
            <dt>Structure</dt>
            <dd>
              {titleWord(asString(spec.structure))} {asString(spec.variant) ?? ""} · {text(repeat.warp)} ×{" "}
              {text(repeat.weft)} repeat · over {text(params.warp_over)}/{text(params.weft_over)}, direction{" "}
              {text(params.direction)}
            </dd>
          </div>
          <div>
            <dt>Yarn</dt>
            <dd>
              Warp {listJoin(warp.colours)} · {text(warpDensity.amount)} {text(warpDensity.unit).replace(/_/g, " ")}
              <br />
              Weft {listJoin(weft.colours)} · {text(weftDensity.amount)} {text(weftDensity.unit).replace(/_/g, " ")}
            </dd>
          </div>
          <div>
            <dt>Size &amp; finish</dt>
            <dd>
              {text(dims.width_cm)} × {text(dims.length_cm)} cm · {text(construction.finish)} finish ·{" "}
              {text(construction.layers)} layer
            </dd>
          </div>
          <div>
            <dt>Draft</dt>
            <dd>
              {text(draft.shaft_count)} shafts · {text(draft.treadle_count)} treadles · {picks} picks ·{" "}
              {text(draft.verification_status, "valid")}
            </dd>
          </div>
          <div>
            <dt>Simulation</dt>
            <dd>
              {events.length} events · matches the pattern ({String(simulation.matches ?? "n/a")})
            </dd>
          </div>
          <div>
            <dt>Files</dt>
            <dd>
              {artifacts.length} included: {artifacts.map((artifact) => text(artifact.artifact_type)).join(", ")}
            </dd>
          </div>
        </dl>

        <div className="e2e-result__actions">
          <a href="#/demo/scarf" className="btn btn--primary">
            Open this sample
            <ArrowUpRight size={15} aria-hidden="true" />
          </a>
          <a href="#/studio" className="btn btn--secondary">
            Start your own brief
          </a>
        </div>
        <p className="e2e-honest-note">
          The 3D loom in the workspace is a simplified view of the simulated picks.
        </p>
      </div>
    </div>
  );
}

/* -------------------------------------------------------------------------- */
/* Main component                                                              */
/* -------------------------------------------------------------------------- */

export interface EndToEndDemoProps {
  variant?: "compact" | "full";
  className?: string;
}

export function EndToEndDemo({ variant = "full", className }: EndToEndDemoProps) {
  const [bundle, setBundle] = useState<DemoBundle | null>(null);
  const [error, setError] = useState(false);
  const [attempt, setAttempt] = useState(0);
  const [step, setStep] = useState<StepKey>("brief");

  useEffect(() => {
    let cancelled = false;
    setError(false);
    loadDemoData()
      .then((data) => {
        if (cancelled) return;
        const scarf = data.runs["dsg_demo_scarf"];
        const clarify = data.runs["dsg_demo_clarify"];
        const invalid = data.runs["dsg_demo_invalid_symmetry"];
        const unsupported = data.runs["dsg_demo_unsupported_waffle"];
        if (!scarf || !clarify || !invalid || !unsupported) {
          setError(true);
          setBundle(null);
          return;
        }
        setBundle({ scarf, clarify, invalid, unsupported });
      })
      .catch(() => {
        if (cancelled) return;
        setError(true);
        setBundle(null);
      });
    return () => {
      cancelled = true;
    };
  }, [attempt]);

  const stepIndex = Math.max(
    0,
    STEPS.findIndex((item) => item.key === step),
  );
  const current = STEPS[stepIndex] ?? STEPS[0];
  const prevStep = stepIndex > 0 ? STEPS[stepIndex - 1] : null;
  const nextStep = stepIndex < STEPS.length - 1 ? STEPS[stepIndex + 1] : null;

  return (
    <div
      className={clsx("e2e-demo", `e2e-demo--${variant}`, className)}
      data-testid="e2e-demo"
      data-variant={variant}
    >
      {error ? (
        <ErrorCard
          title="Could not load the sample"
          error="The sample could not be loaded."
          onRetry={() => setAttempt((value) => value + 1)}
          showMeta={false}
        />
      ) : !bundle ? (
        <LoadingPanel label="Loading the sample run…" lines={4} />
      ) : (
        <Tabs.Root
          value={step}
          onValueChange={(value) => setStep(value as StepKey)}
          className="e2e-tabs"
        >
          <div className="e2e-tabs__bar">
            <Tabs.List className="e2e-tabs__list" aria-label="Walkthrough steps">
              {STEPS.map((item, index) => (
                <Tabs.Trigger
                  key={item.key}
                  value={item.key}
                  className="e2e-tab"
                  data-testid={`e2e-tab-${item.key}`}
                >
                  <span className="e2e-tab__num" aria-hidden="true">
                    {index + 1}
                  </span>
                  <span className="e2e-tab__label">{item.label}</span>
                </Tabs.Trigger>
              ))}
            </Tabs.List>
            <div className="e2e-progress" aria-hidden="true">
              <span style={{ width: `${((stepIndex + 1) / STEPS.length) * 100}%` }} />
            </div>
          </div>

          {STEPS.map((item, index) => (
            <Tabs.Content
              key={item.key}
              value={item.key}
              className="e2e-step"
              data-testid={`e2e-panel-${item.key}`}
            >
              <header className="e2e-step__head">
                <div>
                  <p className="eyebrow">
                    Step {String(index + 1).padStart(2, "0")} / {String(STEPS.length).padStart(2, "0")} ·{" "}
                    {item.eyebrow}
                  </p>
                  <h3 className="e2e-step__title">{item.title}</h3>
                </div>
                <p className="e2e-step__lede">{item.lede}</p>
              </header>
              <div className="e2e-step__body">
                {item.key === "brief" ? <BriefStep run={bundle.scarf} /> : null}
                {item.key === "interpretation" ? <InterpretationStep run={bundle.scarf} /> : null}
                {item.key === "clarify" ? <ClarifyStep bundle={bundle} /> : null}
                {item.key === "source" ? <SourceStep run={bundle.scarf} /> : null}
                {item.key === "validation" ? (
                  <ValidationStep main={bundle.scarf} invalid={bundle.invalid} />
                ) : null}
                {item.key === "result" ? <ResultStep run={bundle.scarf} /> : null}
              </div>
            </Tabs.Content>
          ))}

          <div className="e2e-controls">
            <button
              type="button"
              className="btn btn--secondary btn--sm"
              onClick={() => prevStep && setStep(prevStep.key)}
              disabled={!prevStep}
              data-testid="e2e-prev"
            >
              <ArrowLeft size={14} aria-hidden="true" /> Previous
            </button>
            <p className="e2e-controls__status" aria-live="polite">
              Step {stepIndex + 1} of {STEPS.length} · <strong>{current.label}</strong>
            </p>
            {nextStep ? (
              <button
                type="button"
                className="btn btn--primary btn--sm"
                onClick={() => setStep(nextStep.key)}
                data-testid="e2e-next"
              >
                Next: {nextStep.label}
                <ArrowRight size={14} aria-hidden="true" />
              </button>
            ) : (
              <a href="#/demo/scarf" className="btn btn--primary btn--sm">
                Open this sample
                <ArrowUpRight size={14} aria-hidden="true" />
              </a>
            )}
          </div>
        </Tabs.Root>
      )}
    </div>
  );
}

export default EndToEndDemo;
