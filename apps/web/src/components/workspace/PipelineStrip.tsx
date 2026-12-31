import clsx from "clsx";
import { memo } from "react";

import { scrollToId } from "../../lib/dom";
import { STAGE_STATE_META, type PipelineStage } from "../../lib/pipeline";

function PipelineStripView({
  stages,
  onNavigate,
  compact = false,
}: {
  stages: PipelineStage[];
  onNavigate?: (stage: PipelineStage) => void;
  compact?: boolean;
}) {
  return (
    <section className={clsx("pipeline", compact && "pipeline--rail")} aria-label="Progress">
      {compact ? (
        <h2 className="sr-only">Progress</h2>
      ) : (
        <header className="pipeline__head">
          <h2 className="pipeline__title">Progress</h2>
          <p className="pipeline__note">
            Each step is done only when its output exists and the engine says it succeeded.
          </p>
        </header>
      )}
      <ol className="pipeline__track">
        {stages.map((stage, index) => {
          const meta = STAGE_STATE_META[stage.state];
          const interactive = Boolean(stage.target) || Boolean(onNavigate);
          return (
            <li key={stage.key} className={clsx("pipeline-step", `is-${stage.state}`)}>
              <button
                type="button"
                className="pipeline-step__btn"
                onClick={() => {
                  if (onNavigate) {
                    onNavigate(stage);
                    return;
                  }
                  if (stage.target) scrollToId(stage.target.replace(/^#/, ""));
                }}
                aria-label={`${stage.label}: ${meta.label}, ${stage.detail}`}
                title={stage.detail}
                disabled={!interactive}
              >
                <span className="pipeline-step__top">
                  <span className="pipeline-step__index">{String(index + 1).padStart(2, "0")}</span>
                  <span className={clsx("pipeline-step__state", `tone-${meta.tone}`)}>
                    <span className="pipeline-step__dot" aria-hidden="true" />
                    {meta.label}
                  </span>
                </span>
                <span className="pipeline-step__label">{stage.label}</span>
                {!compact ? <span className="pipeline-step__detail">{stage.detail}</span> : null}
              </button>
            </li>
          );
        })}
      </ol>
    </section>
  );
}

export const PipelineStrip = memo(PipelineStripView);
