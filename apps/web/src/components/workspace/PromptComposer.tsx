import clsx from "clsx";
import { ArrowUpRight, CornerDownLeft } from "lucide-react";
import { useId } from "react";

import { DEMO_ENTRIES, STUDIO_EXAMPLES, type DemoKey } from "../../lib/demoMeta";
import { ErrorCard } from "../ui";
import type { ErrorInfo } from "../../api";

export interface PromptComposerProps {
  mode: "live" | "demo";
  prompt: string;
  onPromptChange: (value: string) => void;
  onSubmit: () => void;
  submitting?: boolean;
  progressLabel?: string | null;
  error?: ErrorInfo | null;
  onRetry?: () => void;
  currentDemoKey?: string | null;
  liveHref?: string;
  /** Demo mode: true when a run is already displayed (its header owns the h1). */
  hasRun?: boolean;
}

function BriefForm({
  prompt,
  onPromptChange,
  onSubmit,
  submitting,
  progressLabel,
  error,
  onRetry,
}: Pick<
  PromptComposerProps,
  "prompt" | "onPromptChange" | "onSubmit" | "submitting" | "progressLabel" | "error" | "onRetry"
>) {
  const inputId = useId();
  const hintId = useId();
  const trimmedLength = prompt.trim().length;
  const canSubmit = trimmedLength >= 3 && !submitting;
  const weaveExamples = STUDIO_EXAMPLES.filter((example) => example.kind === "weave");
  const edgeExamples = STUDIO_EXAMPLES.filter((example) => example.kind === "edge");

  return (
    <div className={clsx("composer-panel ws-panel", submitting && "is-busy")}>
      <form
        className="composer__form"
        aria-label="Weave a design from a brief"
        onSubmit={(event) => {
          event.preventDefault();
          if (canSubmit) onSubmit();
        }}
      >
        <div className="composer__label-row">
          <label htmlFor={inputId} className="field-label">
            Your brief
          </label>
          <span className="composer__count" aria-live="off">
            {trimmedLength} {trimmedLength === 1 ? "character" : "characters"}
          </span>
        </div>

        <textarea
          id={inputId}
          className="composer__textarea"
          value={prompt}
          onChange={(event) => onPromptChange(event.target.value)}
          rows={5}
          placeholder="Design a scarf in 2/2 twill 8x8, colours navy and cream, 24 ends per cm, 22 picks per cm, 16 cm wide and 150 cm long, with a fringed finish."
          aria-describedby={hintId}
          disabled={submitting}
          spellCheck
        />
        <p id={hintId} className="composer__hint">
          A useful brief names the object, structure and repeat, colours, density and finished size.
        </p>

        <div className="composer__examples">
          <div className="example-group">
            <span className="example-group__label">Try a weave</span>
            <div className="example-list">
              {weaveExamples.map((example) => (
                <button
                  key={example.id}
                  type="button"
                  className="example-btn"
                  onClick={() => onPromptChange(example.prompt)}
                  disabled={submitting}
                >
                  <span className="example-btn__label">{example.label}</span>
                  <span className="example-btn__hint">{example.hint}</span>
                </button>
              ))}
            </div>
          </div>
          <div className="example-group">
            <span className="example-group__label">See how it handles edge cases</span>
            <div className="example-list">
              {edgeExamples.map((example) => (
                <button
                  key={example.id}
                  type="button"
                  className="example-btn example-btn--edge"
                  onClick={() => onPromptChange(example.prompt)}
                  disabled={submitting}
                >
                  <span className="example-btn__label">{example.label}</span>
                  <span className="example-btn__hint">{example.hint}</span>
                </button>
              ))}
            </div>
          </div>
        </div>

        {error ? (
          <ErrorCard error={error} title="The design request didn't complete" onRetry={onRetry} />
        ) : null}

        <div className="composer__actions">
          <button type="submit" className="btn btn--primary btn--lg" disabled={!canSubmit}>
            {submitting ? (
              <>
                <span className="spinner" aria-hidden="true" />
                {progressLabel ?? "Weaving…"}
              </>
            ) : (
              <>
                Weave this design
                <CornerDownLeft size={16} aria-hidden="true" />
              </>
            )}
          </button>
          <button
            type="button"
            className="btn btn--secondary btn--lg"
            onClick={() => onPromptChange("")}
            disabled={submitting || prompt.length === 0}
          >
            Clear
          </button>
          <p className="composer__status" role="status" aria-live="polite">
            {submitting
              ? "Interpreting, checking, drafting and simulating on the server."
              : "Runs on the server — nothing is validated in your browser."}
          </p>
        </div>
      </form>
    </div>
  );
}

function SampleBar({
  currentDemoKey,
  liveHref,
  hasRun,
}: {
  currentDemoKey?: string | null;
  liveHref: string;
  hasRun: boolean;
}) {
  return (
    <section className="sample-bar" aria-label="Sample fixture">
      <div className="sample-bar__top">
        <div className="sample-bar__intro">
          <p className="eyebrow">Sample fixture</p>
          {!hasRun ? <h1 className="sample-bar__title">Design workspace</h1> : null}
          <p className="sample-bar__note">
            Frozen output from the local WEAVE core — not live backend state. Exports are built in your
            browser from this bundle.
          </p>
        </div>
        <a href={liveHref} className="btn btn--primary btn--sm">
          Weave your own <ArrowUpRight size={15} aria-hidden="true" />
        </a>
      </div>
      <nav className="sample-tabs" aria-label="Sample designs">
        {DEMO_ENTRIES.map((entry) => {
          const active = currentDemoKey === entry.key;
          const label = entry.name.replace(/\s+example$/i, "");
          return (
            <a
              key={entry.key}
              href={`#/demo/${entry.key}`}
              className={clsx("sample-tab", active && "is-active")}
              aria-current={active ? "page" : undefined}
              title={entry.kicker}
            >
              {label}
            </a>
          );
        })}
      </nav>
    </section>
  );
}

export function PromptComposer({
  mode,
  prompt,
  onPromptChange,
  onSubmit,
  submitting = false,
  progressLabel,
  error,
  onRetry,
  currentDemoKey,
  liveHref = "#/studio",
  hasRun = false,
}: PromptComposerProps) {
  if (mode === "demo") {
    return <SampleBar currentDemoKey={currentDemoKey} liveHref={liveHref} hasRun={hasRun} />;
  }
  return (
    <BriefForm
      prompt={prompt}
      onPromptChange={onPromptChange}
      onSubmit={onSubmit}
      submitting={submitting}
      progressLabel={progressLabel}
      error={error}
      onRetry={onRetry}
    />
  );
}

export type { DemoKey };
