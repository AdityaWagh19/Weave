import clsx from "clsx";
import { ArrowUpRight, CornerDownLeft, Feather, Sparkles } from "lucide-react";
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
}: PromptComposerProps) {
  const inputId = useId();
  const hintId = useId();
  const canSubmit = prompt.trim().length >= 3 && !submitting;

  if (mode === "demo") {
    return (
      <section className="composer composer--demo" aria-labelledby="composer-title">
        <div className="composer__head">
          <div>
            <p className="eyebrow">Sample fixture</p>
            <h1 id="composer-title" className="page-title">
              Design workspace
            </h1>
          </div>
          <a href={liveHref} className="btn btn--primary btn--sm">
            Weave your own <ArrowUpRight size={15} aria-hidden="true" />
          </a>
        </div>
        <blockquote className="demo-prompt">
          <Feather size={18} aria-hidden="true" />
          <p>“{prompt}”</p>
        </blockquote>
        <div className="demo-switcher" aria-label="Sample designs">
          <span className="field-label">Switch sample</span>
          <div className="example-row">
            {DEMO_ENTRIES.map((entry) => (
              <a
                key={entry.key}
                href={`#/demo/${entry.key}`}
                className={clsx("example-pill", currentDemoKey === entry.key && "is-active")}
                aria-current={currentDemoKey === entry.key ? "page" : undefined}
              >
                <span className="example-pill__label">{entry.name.replace(" example", "")}</span>
                <span className="example-pill__hint">{entry.kicker}</span>
              </a>
            ))}
          </div>
        </div>
        <p className="composer__note">
          <span aria-hidden="true">✳</span> This sample is deterministic output generated from the local
          WEAVE core and frozen into the app bundle. It is not live backend state; simulation commands
          are replaced by a recorded-trace scrubber.
        </p>
      </section>
    );
  }

  return (
    <section className="composer" aria-labelledby="composer-title">
      <div className="composer__head">
        <div>
          <p className="eyebrow">Design workspace</p>
          <h1 id="composer-title" className="page-title">
            What shall we weave?
          </h1>
          <p className="composer__lede">
            Describe a woven object in plain words. The backend interprets it into a DesignSpec,
            compiles, validates and drafts it, then runs the loom simulation.
          </p>
        </div>
        <div className="composer__clay" aria-hidden="true">
          <Sparkles size={18} />
        </div>
      </div>

      <form
        className="composer__form"
        onSubmit={(event) => {
          event.preventDefault();
          if (canSubmit) onSubmit();
        }}
      >
        <label htmlFor={inputId} className="field-label">
          Your brief
        </label>
        <div className="composer__field">
          <textarea
            id={inputId}
            className="composer__textarea"
            value={prompt}
            onChange={(event) => onPromptChange(event.target.value)}
            rows={3}
            placeholder="Design a scarf in 2/2 twill 8x8, colours navy and cream, 24 ends per cm, 22 picks per cm, 16 cm wide and 150 cm long, with a fringed finish."
            aria-describedby={hintId}
            disabled={submitting}
            spellCheck
          />
          <div className="composer__field-foot">
            <span id={hintId} className="composer__hint">
              Include structure, repeat (warp × weft), colours, density and object dimensions.
            </span>
            <span className="composer__count" aria-live="off">
              {prompt.trim().length} chars
            </span>
          </div>
        </div>

        <div className="composer__examples">
          <div className="example-group">
            <span className="field-label">Try a weave</span>
            <div className="example-row">
              {STUDIO_EXAMPLES.filter((example) => example.kind === "weave").map((example) => (
                <button
                  key={example.id}
                  type="button"
                  className="example-pill"
                  onClick={() => onPromptChange(example.prompt)}
                  disabled={submitting}
                >
                  <span className="example-pill__label">{example.label}</span>
                  <span className="example-pill__hint">{example.hint}</span>
                </button>
              ))}
            </div>
          </div>
          <div className="example-group">
            <span className="field-label">Edge cases</span>
            <div className="example-row">
              {STUDIO_EXAMPLES.filter((example) => example.kind === "edge").map((example) => (
                <button
                  key={example.id}
                  type="button"
                  className="example-pill example-pill--edge"
                  onClick={() => onPromptChange(example.prompt)}
                  disabled={submitting}
                >
                  <span className="example-pill__label">{example.label}</span>
                  <span className="example-pill__hint">{example.hint}</span>
                </button>
              ))}
            </div>
          </div>
        </div>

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
                <CornerDownLeft size={17} aria-hidden="true" />
              </>
            )}
          </button>
          <p className="composer__live-note" role="status" aria-live="polite">
            {submitting
              ? progressLabel ?? "Waiting for the backend pipeline…"
              : "Calls POST /designs then POST /designs/{id}/requests. Nothing is validated in the browser."}
          </p>
        </div>
      </form>

      {error ? <ErrorCard error={error} title="The design request did not complete" onRetry={onRetry} /> : null}
    </section>
  );
}

export type { DemoKey };
