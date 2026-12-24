import clsx from "clsx";
import { motion } from "motion/react";

import { scrollToId } from "../../lib/dom";
import { STAGE_STATE_META, type PipelineStage } from "../../lib/pipeline";
import { usePrefersReducedMotion } from "../../lib/hooks";

export function PipelineStrip({ stages }: { stages: PipelineStage[] }) {
  const reduced = usePrefersReducedMotion();
  return (
    <section className="pipeline-card" aria-label="Pipeline stage status">
      <div className="pipeline-card__head">
        <h2 className="card-title">Pipeline</h2>
        <p className="card-subtitle">
          Derived from returned artifacts — a stage is only complete when its artifact is present and
          its reported status agrees.
        </p>
      </div>
      <ol className="pipeline">
        {stages.map((stage, index) => {
          const meta = STAGE_STATE_META[stage.state];
          return (
            <motion.li
              key={stage.key}
              className={clsx("pipeline__step", `is-${stage.state}`)}
              initial={reduced ? false : { opacity: 0, y: 10 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: reduced ? 0 : 0.4, delay: reduced ? 0 : index * 0.045, ease: [0.16, 1, 0.3, 1] }}
            >
              <button
                type="button"
                className="pipeline__button"
                onClick={() => stage.target && scrollToId(stage.target.replace(/^#/, ""))}
                aria-label={`${stage.label}: ${meta.label} — ${stage.detail}`}
                disabled={!stage.target}
              >
                <span className="pipeline__top">
                  <span className="pipeline__index">{String(index + 1).padStart(2, "0")}</span>
                  <span className={clsx("pipeline__symbol", `tone-${meta.tone}`)} aria-hidden="true">
                    {stage.symbol}
                  </span>
                </span>
                <span className="pipeline__label">{stage.label}</span>
                <span className="pipeline__detail">{stage.detail}</span>
                <span className="pipeline__state">
                  <span className="sr-only">Status: </span>
                  {meta.label}
                </span>
              </button>
            </motion.li>
          );
        })}
      </ol>
    </section>
  );
}
