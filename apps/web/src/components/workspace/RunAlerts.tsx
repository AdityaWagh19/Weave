import clsx from "clsx";
import { CircleHelp, OctagonAlert, ShieldAlert, TriangleAlert } from "lucide-react";

import type { DesignRun } from "../../types";
import { isRecord } from "../../lib/matrix";
import { ErrorCard } from "../ui";

function textOf(value: unknown, fallback = ""): string {
  if (typeof value === "string") return value;
  if (typeof value === "number" || typeof value === "boolean") return String(value);
  return fallback;
}

function ClarificationList({ items }: { items: unknown[] }) {
  return (
    <ul className="alert-list">
      {items.map((item, index) => {
        if (typeof item === "string") {
          return (
            <li key={index} className="alert-list__item">
              <span className="alert-list__mark" aria-hidden="true">
                ?
              </span>
              <span>{item}</span>
            </li>
          );
        }
        if (!isRecord(item)) return null;
        const question = textOf(item.question ?? item.message ?? item.prompt, "More detail is needed.");
        const field = textOf(item.field);
        const reason = textOf(item.reason ?? item.detail);
        const candidates = Array.isArray(item.candidates)
          ? item.candidates.filter((candidate): candidate is string => typeof candidate === "string")
          : [];
        return (
          <li key={index} className="alert-list__item">
            <span className="alert-list__mark" aria-hidden="true">
              ?
            </span>
            <div>
              <p className="alert-list__title">{question}</p>
              <div className="alert-list__meta">
                {field ? <code className="code-pill">{field}</code> : null}
                {reason ? <span>{reason}</span> : null}
              </div>
              {candidates.length > 0 ? (
                <div className="alert-list__chips">
                  <span className="meta-text">Candidates:</span>
                  {candidates.map((candidate) => (
                    <span key={candidate} className="pill pill--soft pill--sm">
                      {candidate}
                    </span>
                  ))}
                </div>
              ) : null}
            </div>
          </li>
        );
      })}
    </ul>
  );
}

function UnsupportedList({ items }: { items: unknown[] }) {
  return (
    <ul className="alert-list">
      {items.map((item, index) => {
        if (typeof item === "string") {
          return (
            <li key={index} className="alert-list__item">
              <span className="alert-list__mark" aria-hidden="true">
                ⊘
              </span>
              <span>{item}</span>
            </li>
          );
        }
        if (!isRecord(item)) return null;
        const name = textOf(item.item ?? item.name ?? item.feature, "Requested feature");
        const reason = textOf(item.reason ?? item.message);
        const supported = Array.isArray(item.supported)
          ? item.supported.filter((candidate): candidate is string => typeof candidate === "string")
          : [];
        return (
          <li key={index} className="alert-list__item">
            <span className="alert-list__mark" aria-hidden="true">
              ⊘
            </span>
            <div>
              <p className="alert-list__title">
                <strong>{name}</strong> is not supported in R1
              </p>
              {reason ? <p className="alert-list__body">{reason}</p> : null}
              {supported.length > 0 ? (
                <div className="alert-list__chips">
                  <span className="meta-text">Supported here:</span>
                  {supported.map((candidate) => (
                    <span key={candidate} className="pill pill--soft pill--sm">
                      {candidate}
                    </span>
                  ))}
                </div>
              ) : null}
            </div>
          </li>
        );
      })}
    </ul>
  );
}

function LimitationsList({ items }: { items: unknown[] }) {
  return (
    <ul className="limitation-list">
      {items.map((item, index) => {
        if (typeof item === "string") {
          return (
            <li key={index} className="limitation-list__item">
              <span className="limitation-list__code code-pill">NOTE</span>
              <span>{item}</span>
            </li>
          );
        }
        if (!isRecord(item)) return null;
        const code = textOf(item.code ?? item.kind, "LIMITATION");
        const message = textOf(item.message ?? item.detail, "Capability limitation reported.");
        const alternative = textOf(item.alternative ?? item.suggestion);
        const severity = textOf(item.severity);
        return (
          <li key={index} className="limitation-list__item">
            <span className="limitation-list__code code-pill">{code}</span>
            <div>
              <p>{message}</p>
              {alternative ? <p className="limitation-list__alt">Alternative: {alternative}</p> : null}
              {severity ? <span className="meta-text">severity: {severity}</span> : null}
            </div>
          </li>
        );
      })}
    </ul>
  );
}

export function RunAlerts({ run, isDemo = false }: { run: DesignRun; isDemo?: boolean }) {
  const status = (run.status ?? "").toLowerCase();
  const clarifications = Array.isArray(run.clarifications) ? run.clarifications : [];
  const specClarifications =
    isRecord(run.design_spec) && Array.isArray(run.design_spec.clarifications)
      ? (run.design_spec.clarifications as unknown[])
      : [];
  const allClarifications = clarifications.length > 0 ? clarifications : specClarifications;

  const unsupported = Array.isArray(run.unsupported) ? run.unsupported : [];
  const specUnsupported =
    isRecord(run.design_spec) && Array.isArray(run.design_spec.unsupported)
      ? (run.design_spec.unsupported as unknown[])
      : [];
  const allUnsupported = unsupported.length > 0 ? unsupported : specUnsupported;

  const limitations = [
    ...(Array.isArray(run.limitations) ? run.limitations : []),
    ...(run.preview && Array.isArray(run.preview.limitations) ? run.preview.limitations : []),
  ];
  const error = run.error ?? null;
  const failed = status === "failed" || (!run.ok && Boolean(error) && status !== "clarify" && status !== "unsupported");

  return (
    <div className="run-alerts">
      {isDemo ? (
        <div className="sample-banner" role="note">
          <span className="sample-banner__badge" aria-hidden="true">
            ✳
          </span>
          <p>
            <strong>Sample data.</strong> Deterministic output generated from the local WEAVE core and frozen
            into this bundle — not live backend state. Trace playback below revisits recorded events
            only.
          </p>
          <a href="#/studio" className="text-link">
            Open live studio
          </a>
        </div>
      ) : null}

      {status === "clarify" || (allClarifications.length > 0 && !run.pattern) ? (
        <div className="run-alert run-alert--clarify" role="status" data-testid="clarify-panel">
          <div className="run-alert__icon" aria-hidden="true">
            <CircleHelp size={22} />
          </div>
          <div className="run-alert__body">
            <h3 className="run-alert__title">
              <span aria-hidden="true">? </span>
              Clarification needed before weaving
            </h3>
            <p className="run-alert__lead">
              The interpreter did not invent missing structure. No DSL, pattern, draft or simulation was
              generated for this request — refine the brief and submit again.
            </p>
            <ClarificationList items={allClarifications} />
          </div>
        </div>
      ) : null}

      {status === "unsupported" || (allUnsupported.length > 0 && !run.pattern) ? (
        <div className="run-alert run-alert--unsupported" role="status" data-testid="unsupported-panel">
          <div className="run-alert__icon" aria-hidden="true">
            <OctagonAlert size={22} />
          </div>
          <div className="run-alert__body">
            <h3 className="run-alert__title">
              <span aria-hidden="true">⊘ </span>
              Outside the supported R1 registry
            </h3>
            <p className="run-alert__lead">
              Unsupported capability was reported explicitly. Nothing was fabricated or silently
              substituted.
            </p>
            <UnsupportedList items={allUnsupported} />
          </div>
        </div>
      ) : null}

      {failed && error ? (
        <div data-testid="run-error">
          <ErrorCard
            title="The pipeline did not complete this design"
            error={{
              code: error.code ?? "PIPELINE_FAILED",
              message: error.message ?? "The design request failed.",
              stage: error.stage ?? null,
              status: null,
              correlationId: error.correlation_id ?? null,
              findings: Array.isArray(error.findings) ? error.findings : [],
            }}
          />
        </div>
      ) : null}

      {limitations.length > 0 ? (
        <div className={clsx("run-alert run-alert--limitations")} role="note">
          <div className="run-alert__icon" aria-hidden="true">
            <TriangleAlert size={20} />
          </div>
          <div className="run-alert__body">
            <h3 className="run-alert__title">
              <span aria-hidden="true">◐ </span>
              Capability limitations ({limitations.length})
            </h3>
            <LimitationsList items={limitations} />
          </div>
        </div>
      ) : null}

      {status === "limited" && limitations.length === 0 ? (
        <div className="run-alert run-alert--limitations" role="note">
          <div className="run-alert__icon" aria-hidden="true">
            <ShieldAlert size={20} />
          </div>
          <div className="run-alert__body">
            <h3 className="run-alert__title">◐ Backend reported a limited result</h3>
            <p className="run-alert__lead">
              The run completed with limitations, but no limitation details were attached to this response.
            </p>
          </div>
        </div>
      ) : null}
    </div>
  );
}
