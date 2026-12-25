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
import { ErrorCard, LoadingPanel, StatusChip } from "../ui";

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
    lede: "This is the exact brief from the frozen sample run. It names an object, a structure, a repeat, colours, densities, a size and a finish — enough for WEAVE to check every detail.",
  },
  {
    key: "interpretation",
    label: "Interpretation",
    eyebrow: "Interpretation",
    title: "The sentence becomes a structured spec.",
    lede: "The deterministic baseline interpreter reads the brief into a DesignSpec. Every value is shown with where it came from — nothing is invented and nothing is hidden.",
  },
  {
    key: "clarify",
    label: "Clarify",
    eyebrow: "Clarify",
    title: "When a brief is missing something, WEAVE asks.",
    lede: "A vague brief stops at a concrete question instead of guessing. Try the ambiguous sample and see how a follow-up answer becomes a valid spec.",
  },
  {
    key: "source",
    label: "DSL & schema",
    eyebrow: "Structured source",
    title: "A canonical source file and an inspectable schema.",
    lede: "The spec is emitted as .weave DSL, then compiled into a hash-linked representation. Here is the real source from the frozen run, line for line.",
  },
  {
    key: "validation",
    label: "Validation",
    eyebrow: "Validation",
    title: "Rules run before the loom does.",
    lede: "Pattern validation checks the generated matrix against explicit rules. Passing is specific — and so is failing: every finding carries a rule ID, a message and exact coordinates.",
  },
  {
    key: "result",
    label: "Result",
    eyebrow: "Result",
    title: "A validated, simulated, exportable design.",
    lede: "Everything lines up: the validated pattern, the 4-shaft draft, a completed simulation that matches the pattern, and a preview you can export.",
  },
] as const;

type StepKey = (typeof STEPS)[number]["key"];

/* -------------------------------------------------------------------------- */
/* Small value readers — the fixtures are real JSON, read defensively          */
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

function text(value: unknown, fallback = "—"): string {
  if (typeof value === "string" && value.length > 0) return value;
  if (typeof value === "number" || typeof value === "boolean") return String(value);
  if (Array.isArray(value)) return value.map((item) => text(item, "")).filter(Boolean).join("; ");
  return fallback;
}

function titleWord(value: string | null): string {
  if (!value) return "—";
  return value.charAt(0).toUpperCase() + value.slice(1);
}

function listJoin(value: unknown): string {
  const items = asArray(value).map((item) => text(item, "")).filter(Boolean);
  return items.length > 0 ? items.join(", ") : "—";
}

/* -------------------------------------------------------------------------- */
/* Step 1 — the brief                                                          */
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
          <StatusChip tone="ok" symbol="✓" size="sm">
            OK
          </StatusChip>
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
          <span id="e2e-brief-hint">Frozen run · dsg_demo_scarf · “Navy &amp; cream twill scarf”</span>
          <span>{prompt.length} characters</span>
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
              Yarns: <strong>navy &amp; cream</strong> — 24 ends/cm warp, 22 picks/cm weft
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
          On the live path the deterministic baseline interpreter reads the brief. No LLM, API key
          or network call is involved.
        </p>
      </div>
    </div>
  );
}

/* -------------------------------------------------------------------------- */
/* Step 2 — interpretation                                                     */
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
            Application · product: <code>{asString(application.product) ?? "—"}</code>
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
              : "Fibre material was not stated."}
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
              ? "none in this spec — the brief did not ask for one."
              : `${motifs.length} motif(s), ${panels.length} panel(s).`}
          </p>
        </SpecField>
      </div>

      <div className="e2e-prov">
        <div className="e2e-prov__summary">
          <p className="e2e-kicker">Where these values came from</p>
          <p>
            Provenance is recorded for <strong>{Object.keys(prov).length}</strong> fields:{" "}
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
            <dd>Derived from frozen R1 rules, e.g. 2/2 means two ends over, two under.</dd>
          </div>
          <div>
            <dt>
              <span className="prov prov--defaulted">defaulted</span>
            </dt>
            <dd>An R1 default, labelled rather than hidden.</dd>
          </div>
        </dl>
        <p className="e2e-honest-note">
          Source: <code>design_spec</code> and <code>provenance</code> in the frozen run. Fields that are
          absent from the spec are not shown as if they existed.
        </p>
      </div>
    </div>
  );
}

/* -------------------------------------------------------------------------- */
/* Step 3 — clarify                                                            */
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
  const field = asString(first.field) ?? "structure";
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
            <span>Colours, densities, size and finish read as stated</span>
          </li>
        </ul>
        <p className="e2e-checks__note">
          Nothing was missing or conflicting in this brief. Four parameter values were not written
          out, so they were filled by rule and labelled: <strong>direction</strong> and{" "}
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
          {showAmbiguous ? "Hide the ambiguous brief" : "Try the ambiguous brief"}
        </button>
        <span className="e2e-clarify__hint">
          “{clarify.prompt}” · frozen run <code>dsg_demo_clarify</code>
        </span>
      </div>

      {showAmbiguous ? (
        <div id="e2e-ambiguous-panel" className="e2e-clarify__flow" data-testid="e2e-ambiguous-panel">
          <article className="clarify-card">
            <header className="clarify-card__head">
              <span className="clarify-card__step">1 · The vague brief</span>
              <StatusChip tone="warn" symbol="!" size="sm">
                Clarify
              </StatusChip>
            </header>
            <blockquote className="clarify-quote">“{clarify.prompt}”</blockquote>
            <p className="clarify-card__meta">
              Status <code>clarify</code> — no matrix, draft or simulation is produced.
            </p>
          </article>

          <ArrowRight className="clarify-arrow" size={18} aria-hidden="true" />

          <article className="clarify-card clarify-card--question">
            <header className="clarify-card__head">
              <span className="clarify-card__step">2 · WEAVE asks</span>
              <span className="clarify-card__field">field: {field}</span>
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
              <StatusChip tone="ok" symbol="✓" size="sm">
                OK
              </StatusChip>
            </header>
            <blockquote className="clarify-quote clarify-quote--sm">“{scarf.prompt}”</blockquote>
            <p className="clarify-resolved">
              Resolves to <strong>2/2 twill · 8 × 8 · navy &amp; cream · 16 × 150 cm · fringed finish</strong>{" "}
              — a valid spec.
            </p>
          </article>
        </div>
      ) : null}

      {showAmbiguous ? (
        <p className="e2e-honest-note">
          The clarify fixture records only the question. The follow-up answer shown here is this
          walkthrough&apos;s scarf brief — a separate real frozen run (<code>dsg_demo_scarf</code>) that
          supplies the missing structure and resolves to a valid spec.
        </p>
      ) : null}

      <details className="e2e-details">
        <summary>What if a structure is outside the registry?</summary>
        <div className="e2e-details__body">
          <p className="e2e-detail-quote">“{unsupported.prompt}”</p>
          <p className="e2e-detail-row">
            <StatusChip tone="warn" symbol="!" size="sm">
              Unsupported
            </StatusChip>
            <span>
              <strong>{text(unsupportedFirst.item, "waffle")}</strong> — {text(unsupportedFirst.reason, "outside the frozen R1 registry")}.
              No substitute structure is guessed.
            </span>
          </p>
          <p className="e2e-detail-label">Supported families in R1</p>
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
/* Step 4 — DSL source + schema table                                          */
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
      label: "Yarn systems",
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
      value: (
        <>
          <code>{text(spec.status)}</code> · schema <code>{text(spec.schema_version)}</code>
        </>
      ),
    },
    {
      label: "DesignSpec ID",
      value: <code className="e2e-table__id">{text(spec.design_spec_id)}</code>,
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
          <h4>DesignSpec · key fields</h4>
          <span className="meta-chip">schema {text(spec.schema_version)}</span>
        </div>
        <table className="e2e-table">
          <caption className="sr-only">Key fields of the DesignSpec from frozen run dsg_demo_scarf</caption>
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
        The source above is reproduced verbatim from <code>dsl_source</code>. The DSL is parsed and
        compiled into a canonical, hash-linked intermediate representation (
        <code>ir_hash</code> <code>{text(run.ir_hash).slice(0, 26)}…</code>).
      </p>
    </div>
  );
}

/* -------------------------------------------------------------------------- */
/* Step 5 — validation                                                         */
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
            <p className="e2e-valid__sub">Pattern validation passed with no findings</p>
          </div>
          <StatusChip tone="ok" symbol="✓" size="sm">
            {text(validation.status)}
          </StatusChip>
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
          Scope: pattern · validator {text(asDict(main.validation).validator_version, "0.1.0")} · rule set{" "}
          {text(asDict(main.validation).rule_set_version, "1.0")}. Rules run in the core, not in your
          browser.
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
        <span className="e2e-clarify__hint">
          Frozen run <code>dsg_demo_invalid_symmetry</code>
        </span>
      </div>

      {showFail ? (
        <div id="e2e-fail-panel" className="e2e-fail" data-testid="e2e-fail-panel">
          <div className="e2e-fail__head">
            <div>
              <p className="e2e-fail__kicker">Frozen run · dsg_demo_invalid_symmetry</p>
              <blockquote className="e2e-fail__prompt">“{invalid.prompt}”</blockquote>
            </div>
            <div className="e2e-fail__head-tags">
              <StatusChip tone="error" symbol="✕" size="sm">
                {text(invalidValidation.status, "invalid")}
              </StatusChip>
              <span className="e2e-fail__tagline">
                {text(invalidSummary.total, String(findings.length))} findings · {text(invalidSummary.errors, String(findings.length))} errors
              </span>
            </div>
          </div>

          <div className="e2e-fail__grid">
            <div className="e2e-fail__matrix">
              <div className="e2e-fail__matrix-head">
                <span>Pattern matrix · 8 × 8</span>
                <span className="e2e-fail__mismatch-count">{coordinateCount} mismatching cells</span>
              </div>
              <div
                className="e2e-mini-matrix"
                role="img"
                aria-label={`8 by 8 twill pattern matrix with ${coordinateCount} mismatching symmetry cells outlined`}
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
                <span><i className="mm-key mm-key--bad" /> mismatching cell</span>
              </div>
            </div>

            <div className="e2e-fail__findings">
              {findings.map((finding, index) => {
                const ruleId = text(finding.rule_id, `FINDING-${index + 1}`);
                const coords = asArray(finding.coordinates).map(asDict);
                const expected = text(finding.expected, "—");
                const actual = text(finding.actual, "—");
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
              Mirrored columns disagree in {coordinateCount} cells — for example pick 0, end 0 mirrors to
              pick 0, end 7. Validation reports both the conflict with the requested constraint (
              <code>VAL-CON-001</code>) and the symmetry rule itself (<code>VAL-SYM-002</code>).
            </p>
            <p className="e2e-fail__stop">
              Because validation failed, nothing downstream was produced: no draft, no simulation, no
              preview. Rules run deterministically in the core — nothing is silently ignored or
              auto-repaired.
            </p>
          </div>
        </div>
      ) : null}
    </div>
  );
}

/* -------------------------------------------------------------------------- */
/* Step 6 — result                                                             */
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
            alt="Frozen preview of the navy and cream 2/2 twill scarf pattern, eight by eight interlacement"
            width={236}
            height={236}
          />
        ) : (
          <div className="e2e-result__preview-empty">Preview unavailable</div>
        )}
        <figcaption>Frozen preview SVG · 8 × 8 interlacement · 192 × 192 px</figcaption>
      </figure>

      <div className="e2e-result__summary">
        <div className="e2e-result__status-row">
          <StatusChip tone="ok" symbol="✓" size="sm">
            Valid
          </StatusChip>
          <StatusChip tone="ok" symbol="✓" size="sm">
            Simulation {text(simulation.status, "completed")}
          </StatusChip>
          {simulation.matches === true ? (
            <span className="e2e-result__match">
              <CheckCircle2 size={14} aria-hidden="true" /> Final matrix matches the expected pattern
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
              {events.length} recorded events · matches pattern ({String(simulation.matches ?? "—")})
            </dd>
          </div>
          <div>
            <dt>Artifacts</dt>
            <dd>
              {artifacts.length} bundled: {artifacts.map((artifact) => text(artifact.artifact_type)).join(", ")}
            </dd>
          </div>
        </dl>

        <div className="e2e-result__actions">
          <a href="#/demo/scarf" className="btn btn--primary">
            Open this sample in the workspace
            <ArrowUpRight size={15} aria-hidden="true" />
          </a>
          <a href="#/studio" className="btn btn--secondary">
            Start your own brief
          </a>
        </div>
        <p className="e2e-honest-note">
          In the workspace, the 3D loom is a simplified visualization of these reported picks — not a
          physical-accuracy claim.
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
      <div className="e2e-banner" role="note">
        <span className="e2e-banner__dot" aria-hidden="true" />
        <p>
          <strong>Verified deterministic sample run</strong> · frozen fixture, not live backend state.
          <span className="e2e-banner__source">
            {" "}
            Source: bundled <code>dsg_demo_scarf</code> from the local deterministic core.
          </span>
        </p>
      </div>

      {error ? (
        <ErrorCard
          title="Could not load the frozen sample run"
          error="The bundled run fixture failed to load."
          onRetry={() => setAttempt((value) => value + 1)}
        />
      ) : !bundle ? (
        <LoadingPanel label="Loading the frozen sample run…" lines={4} />
      ) : (
        <Tabs.Root
          value={step}
          onValueChange={(value) => setStep(value as StepKey)}
          className="e2e-tabs"
        >
          <div className="e2e-tabs__bar">
            <Tabs.List className="e2e-tabs__list" aria-label="Guided demo steps">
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
                Open the sample workspace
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
