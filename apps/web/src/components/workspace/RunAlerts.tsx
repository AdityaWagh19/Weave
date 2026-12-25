import { CircleHelp, FlaskConical, OctagonAlert, ShieldAlert, TriangleAlert } from "lucide-react";
import { memo } from "react";

import type { DesignRun } from "../../types";
import { isRecord } from "../../lib/matrix";
import { ErrorCard } from "../ui";
import { Callout, Tag } from "./WorkspacePrimitives";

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
              <span className="alert-list__mark" aria-hidden="true" />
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
            <span className="alert-list__mark" aria-hidden="true" />
            <div>
              <p className="alert-list__title">{question}</p>
              <div className="alert-list__meta">
                {field ? <Tag mono>{field}</Tag> : null}
                {reason ? <span>{reason}</span> : null}
              </div>
              {candidates.length > 0 ? (
                <div className="alert-list__chips">
                  <span className="meta-text">Examples:</span>
                  {candidates.map((candidate) => (
                    <Tag key={candidate}>{candidate}</Tag>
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
              <span className="alert-list__mark" aria-hidden="true" />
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
            <span className="alert-list__mark" aria-hidden="true" />
            <div>
              <p className="alert-list__title">
                <strong>{name}</strong> isn&apos;t supported yet
              </p>
              {reason ? <p className="alert-list__body">{reason}</p> : null}
              {supported.length > 0 ? (
                <div className="alert-list__chips">
                  <span className="meta-text">Supported instead:</span>
                  {supported.map((candidate) => (
                    <Tag key={candidate}>{candidate}</Tag>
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
              <Tag mono>Note</Tag>
              <span>{item}</span>
            </li>
          );
        }
        if (!isRecord(item)) return null;
        const code = textOf(item.code ?? item.kind, "Limitation");
        const message = textOf(item.message ?? item.detail, "A capability limitation was reported.");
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

function RunAlertsView({ run, isDemo = false }: { run: DesignRun; isDemo?: boolean }) {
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
  const failed =
    status === "failed" || (!run.ok && Boolean(error) && status !== "clarify" && status !== "unsupported");

  return (
    <div className="run-alerts">
      {isDemo ? (
        <Callout
          tone="info"
          className="sample-callout"
          icon={<FlaskConical size={17} />}
          title="You're viewing frozen sample data"
          action={
            <a href="#/studio" className="text-link">
              Open the live studio
            </a>
          }
        >
          <p>
            This result was generated once by the local WEAVE engine and bundled with the app — it
            isn&apos;t live backend state. Exports come from this fixture, and the trace scrubber replays
            recorded events only.
          </p>
        </Callout>
      ) : null}

      {status === "clarify" || (allClarifications.length > 0 && !run.pattern) ? (
        <Callout
          tone="warn"
          role="status"
          testId="clarify-panel"
          icon={<CircleHelp size={19} />}
          title="Clarification needed before weaving"
        >
          <p className="ws-callout__lead">
            The interpreter didn&apos;t guess at missing details, so no pattern, draft or simulation was
            generated. Add the details below to your brief and submit again.
          </p>
          <ClarificationList items={allClarifications} />
        </Callout>
      ) : null}

      {status === "unsupported" || (allUnsupported.length > 0 && !run.pattern) ? (
        <Callout
          tone="warn"
          role="status"
          testId="unsupported-panel"
          icon={<OctagonAlert size={19} />}
          title="Outside what WEAVE can weave today"
        >
          <p className="ws-callout__lead">
            WEAVE reported exactly what it can&apos;t do instead of quietly substituting another
            structure. Remove or change the item below and submit again.
          </p>
          <UnsupportedList items={allUnsupported} />
        </Callout>
      ) : null}

      {failed && error ? (
        <div data-testid="run-error">
          <ErrorCard
            title="The design run didn't finish"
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
        <Callout
          tone="note"
          icon={<TriangleAlert size={18} />}
          title={`Capability notes (${limitations.length})`}
        >
          <p className="ws-callout__lead">
            The result is usable, with the following limits reported by the server.
          </p>
          <LimitationsList items={limitations} />
        </Callout>
      ) : null}

      {status === "limited" && limitations.length === 0 ? (
        <Callout
          tone="note"
          icon={<ShieldAlert size={18} />}
          title="The server reported a limited result"
        >
          <p className="ws-callout__lead">
            The run completed with limitations, but no limitation details were attached to this response.
          </p>
        </Callout>
      ) : null}
    </div>
  );
}

export const RunAlerts = memo(RunAlertsView);
