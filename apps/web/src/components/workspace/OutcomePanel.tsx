import { CircleHelp, OctagonAlert } from "lucide-react";

import type { DesignRun } from "../../types";
import { isRecord } from "../../lib/matrix";
import { classifyRunOutcome } from "../../lib/runOutcome";

function textOf(value: unknown, fallback = ""): string {
  if (typeof value === "string") return value;
  if (typeof value === "number" || typeof value === "boolean") return String(value);
  return fallback;
}

function titleCase(value: string): string {
  return value.replace(/^./, (char) => char.toUpperCase());
}

interface ClarificationItem {
  question: string;
  reason: string;
  candidates: string[];
}

interface UnsupportedItem {
  name: string;
  supported: string[];
}

function readClarifications(run: DesignRun): ClarificationItem[] {
  const source =
    Array.isArray(run.clarifications) && run.clarifications.length > 0
      ? run.clarifications
      : isRecord(run.design_spec) && Array.isArray(run.design_spec.clarifications)
        ? (run.design_spec.clarifications as unknown[])
        : [];
  const items: ClarificationItem[] = [];
  for (const raw of source) {
    if (typeof raw === "string") {
      items.push({ question: raw, reason: "", candidates: [] });
      continue;
    }
    if (!isRecord(raw)) continue;
    const question = textOf(raw.question ?? raw.message ?? raw.prompt, "What would you like to weave?");
    const reason = textOf(raw.reason ?? raw.detail);
    const candidates = Array.isArray(raw.candidates)
      ? raw.candidates.filter((item): item is string => typeof item === "string")
      : [];
    items.push({ question, reason, candidates });
  }
  return items;
}

function readUnsupported(run: DesignRun): UnsupportedItem[] {
  const source =
    Array.isArray(run.unsupported) && run.unsupported.length > 0
      ? run.unsupported
      : isRecord(run.design_spec) && Array.isArray(run.design_spec.unsupported)
        ? (run.design_spec.unsupported as unknown[])
        : [];
  const items: UnsupportedItem[] = [];
  for (const raw of source) {
    if (typeof raw === "string") {
      items.push({ name: raw, supported: [] });
      continue;
    }
    if (!isRecord(raw)) continue;
    const name = textOf(raw.item ?? raw.name ?? raw.feature, "That structure");
    const supported = Array.isArray(raw.supported)
      ? raw.supported.filter((item): item is string => typeof item === "string")
      : [];
    items.push({ name, supported });
  }
  return items;
}

export function OutcomePanel({
  run,
  mode,
  onRevise,
}: {
  run: DesignRun;
  mode: "live" | "demo";
  onRevise?: () => void;
}) {
  const info = classifyRunOutcome(run);
  const isClarify = info.outcome === "needs-detail";
  const prompt = (run.prompt ?? "").trim();
  const ownBriefHref = prompt
    ? `#/studio?prompt=${encodeURIComponent(prompt)}`
    : "#/studio";

  const clarifications = isClarify ? readClarifications(run) : [];
  const unsupported = !isClarify ? readUnsupported(run) : [];
  const firstUnsupported = unsupported[0];
  const supportedFallback =
    clarifications.find((item) => item.candidates.length > 0)?.candidates ??
    firstUnsupported?.supported ??
    [];
  const unsupportedName = titleCase(firstUnsupported?.name ?? "That structure");
  const title = isClarify
    ? "A few details needed before weaving"
    : `${unsupportedName} isn't supported yet`;

  const primaryAction =
    mode === "live" && onRevise ? (
      <button type="button" className="btn btn--primary" onClick={onRevise}>
        Revise brief
      </button>
    ) : (
      <a href={ownBriefHref} className="btn btn--primary">
        Try your own brief
      </a>
    );

  return (
    <section
      className="outcome-panel ws-panel"
      data-testid={isClarify ? "clarify-panel" : "unsupported-panel"}
      aria-labelledby="outcome-title"
    >
      <span className="outcome-panel__icon" aria-hidden="true">
        {isClarify ? <CircleHelp size={24} /> : <OctagonAlert size={24} />}
      </span>
      <div className="outcome-panel__body">
        <h2 id="outcome-title" className="outcome-panel__title">
          {title}
        </h2>
        {isClarify ? (
          <>
            <p className="outcome-panel__lede">
              Nothing was guessed and no pattern was made yet. Add the missing detail to your brief
              and weave it again.
            </p>
            <ul className="outcome-panel__list">
              {clarifications.map((item, index) => (
                <li key={index} className="outcome-panel__item">
                  <p className="outcome-panel__question">{item.question}</p>
                  {item.reason ? <p className="outcome-panel__reason">{item.reason}</p> : null}
                  {item.candidates.length > 0 ? (
                    <p className="outcome-panel__options">
                      <span>Options:</span> {item.candidates.join(", ")}
                    </p>
                  ) : null}
                </li>
              ))}
            </ul>
          </>
        ) : (
          <>
            <p className="outcome-panel__lede">
              {unsupportedName} is outside the structures WEAVE supports today. Nothing was
              substituted in its place.
            </p>
            {supportedFallback.length > 0 ? (
              <p className="outcome-panel__options">
                <span>Supported structures:</span> {supportedFallback.join(", ")}
              </p>
            ) : null}
          </>
        )}
        <div className="outcome-panel__actions">
          {primaryAction}
          <a href="#/samples" className="btn btn--secondary">
            Browse samples
          </a>
        </div>
      </div>
    </section>
  );
}
