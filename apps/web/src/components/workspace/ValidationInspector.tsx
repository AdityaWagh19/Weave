import clsx from "clsx";
import { ArrowUp, CircleHelp, Filter, MapPin, ShieldCheck, TriangleAlert, X } from "lucide-react";
import { memo, useId } from "react";

import {
  ALL_FILTERS,
  SEVERITY_META,
  type FindingFilters,
  type NormalizedFinding,
  type NormalizedValidation,
  type SeverityKey,
} from "../../lib/findings";
import { EmptyState } from "../ui";
import { Collapsible, Tag } from "./WorkspacePrimitives";

export interface ValidationInspectorProps {
  validation: NormalizedValidation;
  filters: FindingFilters;
  onFiltersChange: (filters: FindingFilters) => void;
  filteredFindings: NormalizedFinding[];
  activeFindingId: string | null;
  onActivate: (finding: NormalizedFinding) => void;
  onClearActive: () => void;
  onLocateActive?: () => void;
}

function summaryTone(kind: NormalizedValidation["statusKind"]): "ok" | "warn" | "error" | "inconclusive" | "neutral" {
  switch (kind) {
    case "valid":
      return "ok";
    case "valid_with_warnings":
      return "warn";
    case "invalid":
      return "error";
    case "inconclusive":
      return "inconclusive";
    default:
      return "neutral";
  }
}

function FindingsList({
  validation,
  filteredFindings,
  activeFindingId,
  onActivate,
  onClearActive,
  onResetFilters,
}: {
  validation: NormalizedValidation;
  filteredFindings: NormalizedFinding[];
  activeFindingId: string | null;
  onActivate: (finding: NormalizedFinding) => void;
  onClearActive: () => void;
  onResetFilters: () => void;
}) {
  if (validation.findings.length === 0) {
    return (
      <div className="ws-panel validation-empty" role="status">
        {validation.statusKind === "valid" ? (
          <>
            <ShieldCheck size={20} aria-hidden="true" />
            <p>
              <strong>No findings.</strong> Every check passed.
            </p>
          </>
        ) : validation.statusKind === "inconclusive" ? (
          <>
            <CircleHelp size={20} aria-hidden="true" />
            <p>
              <strong>Inconclusive, not a pass.</strong> The report has no findings, but its status is
              inconclusive, so validity wasn&apos;t confirmed.
            </p>
          </>
        ) : (
          <>
            <span className="validation-empty__mark" aria-hidden="true">
              –
            </span>
            <p>
              The report didn&apos;t include any findings, and its status (
              {validation.statusRaw ?? "not reported"}) doesn&apos;t confirm validity.
            </p>
          </>
        )}
      </div>
    );
  }

  if (filteredFindings.length === 0) {
    return (
      <EmptyState
        tone="mist"
        icon={<Filter size={20} />}
        title="No findings match these filters"
        action={
          <button type="button" className="btn btn--ghost btn--sm" onClick={onResetFilters}>
            Reset filters
          </button>
        }
      >
        {validation.findings.length}{" "}
        {validation.findings.length === 1 ? "finding exists" : "findings exist"} in the report. Clear
        or widen the severity, direction or rule filter to see them.
      </EmptyState>
    );
  }

  return (
    <ul className="findings-list" aria-label="Validation findings">
      {filteredFindings.map((finding) => {
        const active = activeFindingId === finding.id;
        const meta = SEVERITY_META[finding.severity];
        const hasCoords = finding.coordinates.length > 0 || finding.span != null;
        const hasEvidence = Object.keys(finding.evidence).length > 0;
        const hasDetails =
          hasCoords ||
          finding.expected.length > 0 ||
          finding.actual != null ||
          finding.totalOccurrences > 1 ||
          Boolean(finding.suggestion) ||
          hasEvidence;
        const cellCount = finding.coordinates.length;
        return (
          <li key={finding.id}>
            <article
              className={clsx("finding", `finding--${finding.severity}`, active && "is-active")}
              data-testid={`finding-${finding.ruleId}`}
            >
              <button
                type="button"
                className="finding__main"
                aria-pressed={active}
                aria-label={`${meta.label} finding ${finding.ruleId}: ${finding.message}. ${
                  hasCoords
                    ? "Select to highlight its coordinates in the 2D pattern."
                    : "No coordinates reported."
                }`}
                onClick={() => (active ? onClearActive() : onActivate(finding))}
              >
                <span className="finding__tags">
                  <span className={clsx("finding__severity", meta.tone === "ok" ? "is-ok" : `is-${meta.tone}`)}>
                    {meta.label}
                  </span>
                  {finding.ruleIds.map((id) => (
                    <Tag key={id} mono>
                      {id}
                    </Tag>
                  ))}
                  {finding.category ? <Tag>{finding.category}</Tag> : null}
                  {finding.direction ? (
                    <Tag
                      title={
                        finding.directionInferred
                          ? "Direction inferred from the finding message"
                          : "Direction reported with the finding"
                      }
                    >
                      direction: {finding.direction}
                      {finding.directionInferred ? " (inferred)" : ""}
                    </Tag>
                  ) : null}
                  {finding.boundaryCrossing ? <Tag tone="warn">boundary crossing</Tag> : null}
                  {finding.inconclusive ? <Tag tone="inconclusive">inconclusive</Tag> : null}
                </span>
                <span className="finding__message">{finding.message}</span>
                <span className="finding__locate">
                  <MapPin size={13} aria-hidden="true" />
                  {active
                    ? "Highlighted in the 2D pattern. Select again to clear"
                    : hasCoords
                      ? `Select to highlight in the 2D pattern${
                          cellCount > 0
                            ? ` (${cellCount} ${cellCount === 1 ? "cell" : "cells"})`
                            : ""
                        }`
                      : "No coordinates in the 2D pattern"}
                </span>
              </button>
              {hasDetails ? (
                <Collapsible
                  className="finding__details"
                  summary="Evidence & coordinates"
                >
                  <dl className="finding__evidence">
                    <div className="finding__kv">
                      <dt>Rule</dt>
                      <dd>
                        <code>{finding.ruleIds.join(" · ")}</code>
                      </dd>
                    </div>
                    {finding.expected.length > 0 ? (
                      <div className="finding__kv">
                        <dt>Expected</dt>
                        <dd>{finding.expected.join(" · ")}</dd>
                      </div>
                    ) : null}
                    {finding.actual != null ? (
                      <div className="finding__kv">
                        <dt>Actual</dt>
                        <dd>{finding.actual}</dd>
                      </div>
                    ) : null}
                    {finding.coordinates.length > 0 ? (
                      <div className="finding__kv finding__kv--coords">
                        <dt>Coordinates</dt>
                        <dd className="finding__coords">
                          {finding.coordinates.slice(0, 8).map((coord, index) => (
                            <code key={`${coord.x},${coord.y},${index}`} className="coord-chip">
                              end {coord.x + 1}, pick {coord.y + 1}
                            </code>
                          ))}
                          {finding.coordinates.length > 8 ? (
                            <span className="meta-text">
                              +{finding.coordinates.length - 8} more
                            </span>
                          ) : null}
                        </dd>
                      </div>
                    ) : null}
                    {finding.span && (finding.span.start || finding.span.end) ? (
                      <div className="finding__kv">
                        <dt>Span</dt>
                        <dd>
                          {finding.span.start
                            ? `start: end ${finding.span.start.x + 1}, pick ${finding.span.start.y + 1}`
                            : "start: not set"}{" "}
                          →{" "}
                          {finding.span.end
                            ? `end: end ${finding.span.end.x + 1}, pick ${finding.span.end.y + 1}`
                            : "end: not set"}
                        </dd>
                      </div>
                    ) : null}
                    {finding.totalOccurrences > 1 ? (
                      <div className="finding__kv">
                        <dt>Total occurrences</dt>
                        <dd>{finding.totalOccurrences}</dd>
                      </div>
                    ) : null}
                    {finding.suggestion ? (
                      <div className="finding__kv">
                        <dt>Suggested action</dt>
                        <dd>{finding.suggestion}</dd>
                      </div>
                    ) : null}
                  </dl>
                  {hasEvidence ? (
                    <div className="finding__json">
                      <span className="finding__json-label">Raw evidence</span>
                      <pre>{JSON.stringify(finding.evidence, null, 2)}</pre>
                    </div>
                  ) : null}
                </Collapsible>
              ) : null}
            </article>
          </li>
        );
      })}
    </ul>
  );
}

function ValidationInspectorView({
  validation,
  filters,
  onFiltersChange,
  filteredFindings,
  activeFindingId,
  onActivate,
  onClearActive,
  onLocateActive,
}: ValidationInspectorProps) {
  const severityId = useId();
  const directionId = useId();
  const ruleId = useId();
  const filtersActive =
    filters.severity !== "all" || filters.direction !== "all" || filters.rule !== "all";
  const showFilters = validation.findings.length > 3;

  const directionOptions = [...validation.directionOptions];
  if (filters.direction !== "all" && !directionOptions.includes(filters.direction)) {
    directionOptions.push(filters.direction);
  }
  const ruleOptions = [...validation.ruleOptions];
  if (filters.rule !== "all" && !ruleOptions.includes(filters.rule)) {
    ruleOptions.push(filters.rule);
  }

  return (
    <section id="validation" className="studio-panel" aria-labelledby="validation-title">
      <header className="studio-panel__head">
        <h2 id="validation-title" className="studio-panel__title">
          Checks
        </h2>
        {validation.present ? (
          <p className="studio-panel__meta">
            {validation.findings.length === 0
              ? validation.statusKind === "valid"
                ? "No findings"
                : validation.statusLabel
              : `${validation.counts.total} ${validation.counts.total === 1 ? "finding" : "findings"}`}
          </p>
        ) : null}
      </header>

      {!validation.present ? (
        <div className="ws-panel">
          <EmptyState tone="mist" title="No checks report in this result">
            Checks only run once a 2D pattern exists. Briefs that need more detail or fall outside
            the supported range never reach this stage.
          </EmptyState>
        </div>
      ) : validation.findings.length === 0 ? (
        <div className="ws-panel checks-clean" role="status">
          {validation.statusKind === "valid" ? (
            <>
              <ShieldCheck size={20} aria-hidden="true" />
              <p className="checks-clean__title">Every check passed.</p>
            </>
          ) : validation.statusKind === "inconclusive" ? (
            <>
              <CircleHelp size={20} aria-hidden="true" />
              <div>
                <p className="checks-clean__title">Inconclusive, not a pass.</p>
                <p className="meta-text">
                  The report has no findings, but its status does not confirm validity.
                </p>
              </div>
            </>
          ) : (
            <>
              <TriangleAlert size={20} aria-hidden="true" />
              <div>
                <p className="checks-clean__title">No findings reported.</p>
                <p className="meta-text">
                  The report status ({validation.statusRaw ?? "not reported"}) does not confirm
                  validity.
                </p>
              </div>
            </>
          )}
        </div>
      ) : (
        <div className="validation-body validation-body--studio">
          {showFilters ? (
          <div className="filter-bar filter-bar--studio" role="search" aria-label="Filter findings">
            <div className="filter-bar__field">
              <label htmlFor={severityId} className="field-label">
                Severity
              </label>
              <select
                id={severityId}
                className="select"
                value={filters.severity}
                onChange={(event) =>
                  onFiltersChange({
                    ...filters,
                    severity: event.target.value as FindingFilters["severity"],
                  })
                }
              >
                <option value="all">All severities</option>
                <option value="error">Error</option>
                <option value="warning">Warning</option>
                <option value="info">Info</option>
                <option value="inconclusive">Inconclusive</option>
              </select>
            </div>
            <div className="filter-bar__field">
              <label htmlFor={directionId} className="field-label">
                Direction
              </label>
              <select
                id={directionId}
                className="select"
                value={filters.direction}
                onChange={(event) => onFiltersChange({ ...filters, direction: event.target.value })}
              >
                <option value="all">All directions</option>
                {directionOptions.map((direction) => (
                  <option key={direction} value={direction}>
                    {direction}
                  </option>
                ))}
              </select>
            </div>
            <div className="filter-bar__field">
              <label htmlFor={ruleId} className="field-label">
                Rule
              </label>
              <select
                id={ruleId}
                className="select"
                value={filters.rule}
                onChange={(event) => onFiltersChange({ ...filters, rule: event.target.value })}
              >
                <option value="all">All rules</option>
                {ruleOptions.map((rule) => (
                  <option key={rule} value={rule}>
                    {rule}
                  </option>
                ))}
              </select>
            </div>
            <div className="filter-bar__meta">
              <span role="status" aria-live="polite">
                Showing {filteredFindings.length} of {validation.findings.length}{" "}
                {validation.findings.length === 1 ? "finding" : "findings"}
              </span>
              {filtersActive ? (
                <button
                  type="button"
                  className="link-btn"
                  onClick={() => onFiltersChange({ ...ALL_FILTERS })}
                >
                  <X size={13} aria-hidden="true" /> Clear filters
                </button>
              ) : null}
              {activeFindingId && onLocateActive ? (
                <button
                  type="button"
                  className="btn btn--primary btn--sm filter-bar__locate"
                  onClick={onLocateActive}
                >
                  <ArrowUp size={14} aria-hidden="true" /> Show in 2D pattern
                </button>
              ) : null}
            </div>
          </div>
          ) : null}

          {validation.statusKind === "valid_with_warnings" ? (
            <p className="studio-note">
              Valid with {validation.counts.warnings}{" "}
              {validation.counts.warnings === 1 ? "warning" : "warnings"} to review.
            </p>
          ) : null}
          {validation.statusKind === "inconclusive" || validation.counts.inconclusive > 0 ? (
            <p className="studio-note">Inconclusive findings do not count as a pass.</p>
          ) : null}

          <FindingsList
            validation={validation}
            filteredFindings={showFilters ? filteredFindings : validation.findings}
            activeFindingId={activeFindingId}
            onActivate={onActivate}
            onClearActive={onClearActive}
            onResetFilters={() => onFiltersChange({ ...ALL_FILTERS })}
          />
        </div>
      )}
    </section>
  );
}

export const ValidationInspector = memo(ValidationInspectorView);
