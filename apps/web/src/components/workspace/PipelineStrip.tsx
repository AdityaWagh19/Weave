import clsx from "clsx";
import { memo } from "react";
import { motion } from "motion/react";

import { scrollToId } from "../../lib/dom";
import { STAGE_STATE_META, type PipelineStage } from "../../lib/pipeline";
import { usePrefersReducedMotion } from "../../lib/hooks";

function PipelineStripView({ stages }: { stages: PipelineStage[] }) {
  const reduced = usePrefersReducedMotion();
  return (
    <section className="pipeline" aria-label="Pipeline stage status">
      <header className="pipeline__head">
        <h2 className="pipeline__title">Pipeline</h2>
        <p className="pipeline__note">
          Each step counts as complete only when its artifact is present and the server&apos;s status
          agrees.
        </p>
      </header>
      <ol className="pipeline__track">
        {stages.map((stage, index) => {
          const meta = STAGE_STATE_META[stage.state];
          return (
            <motion.li
              key={stage.key}
              className={clsx("pipeline-step", `is-${stage.state}`)}
              initial={reduced ? false : { opacity: 0, y: 6 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{
                duration: reduced ? 0 : 0.35,
                delay: reduced ? 0 : index * 0.04,
                ease: [0.16, 1, 0.3, 1],
              }}
            >
              <button
                type="button"
                className="pipeline-step__btn"
                onClick={() => stage.target && scrollToId(stage.target.replace(/^#/, ""))}
                aria-label={`${stage.label}: ${meta.label} — ${stage.detail}`}
                disabled={!stage.target}
              >
                <span className="pipeline-step__top">
                  <span className="pipeline-step__index">{String(index + 1).padStart(2, "0")}</span>
                  <span className={clsx("pipeline-step__state", `tone-${meta.tone}`)}>
                    <span className="pipeline-step__dot" aria-hidden="true" />
                    <span className="sr-only">Status: </span>
                    {meta.label}
                  </span>
                </span>
                <span className="pipeline-step__label">{stage.label}</span>
                <span className="pipeline-step__detail">{stage.detail}</span>
              </button>
            </motion.li>
          );
        })}
      </ol>
    </section>
  );
}

export const PipelineStrip = memo(PipelineStripView);
