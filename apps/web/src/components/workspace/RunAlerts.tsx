import { CircleAlert, OctagonAlert, ShieldAlert } from "lucide-react";
import { memo } from "react";

import type { DesignRun } from "../../types";
import { isRecord } from "../../lib/matrix";
import { classifyRunOutcome } from "../../lib/runOutcome";
import { Callout, Collapsible, Tag } from "./WorkspacePrimitives";

function textOf(value: unknown, fallback = ""): string {
  if (typeof value === "string") return value;
  if (typeof value === "number" || typeof value === "boolean") return String(value);
  return fallback;
}

export function limitationsOf(run: DesignRun): unknown[] {
  return [
    ...(Array.isArray(run.limitations) ? run.limitations : []),
    ...(run.preview && Array.isArray(run.preview.limitations) ? run.preview.limitations : []),
  ];
}

function limitSummary(items: unknown[]): string {
  for (const item of items) {
    if (typeof item === "string" && item.trim()) return item.trim();
    if (isRecord(item)) {
      const message = textOf(item.message ?? item.detail).trim();
      if (message) return message;
    }
  }
  return "Some details were simplified for this result.";
}

function LimitationsList({ items }: { items: unknown[] }) {
  return (
    <ul className="limitation-list">
      {items.map((item, index) => {
        if (typeof item === "string") {
          return (
            <li key={index} className="limitation-list__item">
              <Tag mono>Note</Tag>
              <span>{item}</span>
            </li>
          );
        }
        if (!isRecord(item)) return null;
        const code = textOf(item.code ?? item.kind, "Limitation");
        const message = textOf(item.message ?? item.detail, "A limit was reported for this run.");
        const alternative = textOf(item.alternative ?? item.suggestion);
        const severity = textOf(item.severity);
        return (
          <li key={index} className="limitation-list__item">
            <Tag mono>{code}</Tag>
            <div>
              <p>{message}</p>
              {alternative ? <p className="limitation-list__alt">Alternative: {alternative}</p> : null}
              {severity ? <span className="meta-text">Severity: {severity}</span> : null}
            </div>
          </li>
        );
      })}
    </ul>
  );
}

/** Limits prose lives under Details only. */
export function RunLimitsDetails({ run }: { run: DesignRun }) {
  const info = classifyRunOutcome(run);
  const limitations = limitationsOf(run);
  if (info.outcome === "invalid" || info.outcome === "needs-detail" || info.outcome === "unsupported") {
    return null;
  }
  if (limitations.length === 0) return null;
  return (
    <section className="ws-panel run-limits-detail" aria-labelledby="run-limits-title">
      <h2 id="run-limits-title" className="run-limits-detail__title">
        Limits on this result
      </h2>
      <LimitationsList items={limitations} />
    </section>
  );
}

/** Technical error fields stay under Details. */
export function RunErrorDetails({ run }: { run: DesignRun }) {
  const info = classifyRunOutcome(run);
  if (info.outcome !== "error" || !run.error) return null;
  return (
    <Collapsible className="run-error-detail" summary="Technical details">
      <dl className="kv-grid">
        <div className="kv-grid__row">
          <dt>Code</dt>
          <dd>
            <code className="inline-code">{textOf(run.error.code, "PIPELINE_FAILED")}</code>
          </dd>
        </div>
        {run.error.stage ? (
          <div className="kv-grid__row">
            <dt>Stage</dt>
            <dd>{run.error.stage}</dd>
          </div>
        ) : null}
        {run.error.message ? (
          <div className="kv-grid__row">
            <dt>Message</dt>
            <dd>{run.error.message}</dd>
          </div>
        ) : null}
        {run.error.correlation_id ? (
          <div className="kv-grid__row">
            <dt>Reference</dt>
            <dd>
              <code className="inline-code">{run.error.correlation_id}</code>
            </dd>
          </div>
        ) : null}
      </dl>
    </Collapsible>
  );
}

function RunAlertsView({ run, onRetry }: { run: DesignRun; onRetry?: () => void }) {
  const info = classifyRunOutcome(run);
  if (info.outcome === "needs-detail" || info.outcome === "unsupported") return null;

  const limitations = limitationsOf(run);
  const status = (run.status ?? "").toLowerCase();

  return (
    <div className="run-alerts">
      {info.outcome === "invalid" ? (
        <Callout
          tone="error"
          role="status"
          testId="validation-failed"
          icon={<OctagonAlert size={18} />}
          title={`${info.findingCount} ${info.findingCount === 1 ? "finding" : "findings"} stopped this design`}
        >
          <p className="ws-callout__lead">
            No draft or cloth was made. Checks lists what failed and where.
          </p>
        </Callout>
      ) : null}

      {info.outcome === "error" ? (
        <div className="ws-panel run-error-panel" data-testid="run-error" role="alert">
          <span className="run-error-panel__icon" aria-hidden="true">
            <CircleAlert size={22} />
          </span>
          <div className="run-error-panel__body">
            <h2 className="run-error-panel__title">This design didn&apos;t finish</h2>
            <p className="run-error-panel__lede">
              No pattern was made. Try again, or start a new brief.
            </p>
            <div className="inline-actions">
              {onRetry ? (
                <button type="button" className="btn btn--primary btn--sm" onClick={onRetry}>
                  Try again
                </button>
              ) : null}
              <a href="#/studio" className="btn btn--secondary btn--sm">
                Start a new brief
              </a>
            </div>
            <RunErrorDetails run={run} />
          </div>
        </div>
      ) : null}

      {info.outcome === "complete" && (status === "limited" || limitations.length > 0) ? (
        <Callout
          tone="note"
          icon={<ShieldAlert size={18} />}
          title="A few limits on this result"
        >
          <p className="ws-callout__lead">{limitSummary(limitations)} Details lists every limit.</p>
        </Callout>
      ) : null}
    </div>
  );
}

export const RunAlerts = memo(RunAlertsView);
