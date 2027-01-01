import clsx from "clsx";
import { CornerDownLeft } from "lucide-react";
import { useId } from "react";

import { STUDIO_EXAMPLES } from "../../lib/demoMeta";
import { useMediaQuery } from "../../lib/hooks";
import { ErrorCard } from "../ui";
import type { ErrorInfo } from "../../api";

export interface PromptComposerProps {
  mode?: "live" | "demo";
  prompt: string;
  onPromptChange: (value: string) => void;
  /** Submit the brief. An explicit text is used by instant example tiles. */
  onSubmit: (promptOverride?: string) => void;
  submitting?: boolean;
  progressLabel?: string | null;
  error?: ErrorInfo | null;
  onRetry?: () => void;
  /** Tighter composer used inside the brief drawer. */
  compact?: boolean;
}

const PLACEHOLDER =
  "Design a scarf in 2/2 twill 8x8, colors navy and cream, 24 ends per cm, 22 picks per cm, 16 cm wide and 150 cm long, with a fringed finish.";

function BriefForm({
  prompt,
  onPromptChange,
  onSubmit,
  submitting,
  progressLabel,
  error,
  onRetry,
  compact,
}: Pick<
  PromptComposerProps,
  "prompt" | "onPromptChange" | "onSubmit" | "submitting" | "progressLabel" | "error" | "onRetry" | "compact"
>) {
  const inputId = useId();
  const hintId = useId();
  const narrow = useMediaQuery("(max-width: 640px)");
  const trimmedLength = prompt.trim().length;
  const canSubmit = trimmedLength >= 3 && !submitting;
  const weaveExamples = STUDIO_EXAMPLES.filter((example) => example.kind === "weave");
  const edgeExamples = STUDIO_EXAMPLES.filter((example) => example.kind === "edge");

  const runExample = (examplePrompt: string) => {
    if (submitting) return;
    onPromptChange(examplePrompt);
    onSubmit(examplePrompt);
  };

  const examples = (
    <div className="composer__examples">
      <div className="example-group">
        <span className="example-group__label">Try a weave</span>
        <div className="example-list">
          {weaveExamples.map((example) => (
            <button
              key={example.id}
              type="button"
              className="example-btn"
              onClick={() => runExample(example.prompt)}
              disabled={submitting}
              aria-label={`${example.label}: ${example.hint}`}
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
              onClick={() => runExample(example.prompt)}
              disabled={submitting}
              aria-label={`${example.label}: ${example.hint}`}
            >
              <span className="example-btn__label">{example.label}</span>
              <span className="example-btn__hint">{example.hint}</span>
            </button>
          ))}
        </div>
      </div>
    </div>
  );

  const collapsedExamples = compact || narrow;

  return (
    <div
      className={clsx(
        "composer-panel ws-panel",
        compact && "composer-panel--compact",
        submitting && "is-busy",
      )}
    >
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
        </div>

        <textarea
          id={inputId}
          className="composer__textarea"
          value={prompt}
          onChange={(event) => onPromptChange(event.target.value)}
          rows={compact ? 3 : 5}
          placeholder={PLACEHOLDER}
          aria-describedby={hintId}
          disabled={submitting}
          spellCheck
        />
        <p id={hintId} className="composer__hint">
          Name the object, weave, repeat, colors, density, size and finish. If a key detail is
          missing, WEAVE asks for it.
        </p>

        {error ? (
          <ErrorCard
            error={error}
            title="That request did not finish"
            onRetry={onRetry}
            showMeta={false}
          />
        ) : null}

        <div className="composer__actions">
          <button
            type="submit"
            className={clsx("btn btn--primary", compact ? "btn--sm composer__submit" : "btn--lg")}
            disabled={!canSubmit}
          >
            {submitting ? (
              <>
                <span className="spinner" aria-hidden="true" />
                {progressLabel ?? "Weaving…"}
              </>
            ) : (
              <>
                Weave this design
                <CornerDownLeft size={compact ? 14 : 16} aria-hidden="true" />
              </>
            )}
          </button>
          <button
            type="button"
            className={clsx(compact ? "btn btn--quiet btn--sm" : "btn btn--secondary btn--lg")}
            onClick={() => onPromptChange("")}
            disabled={submitting || prompt.length === 0}
          >
            Clear
          </button>
        </div>

        {collapsedExamples ? (
          <details className="composer__examples-details">
            <summary>Try an example</summary>
            {examples}
          </details>
        ) : (
          examples
        )}
      </form>
    </div>
  );
}

export function PromptComposer({
  prompt,
  onPromptChange,
  onSubmit,
  submitting = false,
  progressLabel,
  error,
  onRetry,
  compact = false,
}: PromptComposerProps) {
  return (
    <BriefForm
      prompt={prompt}
      onPromptChange={onPromptChange}
      onSubmit={onSubmit}
      submitting={submitting}
      progressLabel={progressLabel}
      error={error}
      onRetry={onRetry}
      compact={compact}
    />
  );
}
