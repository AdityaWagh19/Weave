import clsx from "clsx";
import { Filter, ShieldCheck, X } from "lucide-react";
import { useId } from "react";

import {
  ALL_FILTERS,
  SEVERITY_META,
  type FindingFilters,
  type NormalizedFinding,
  type NormalizedValidation,
  type SeverityKey,
} from "../../lib/findings";
import { shortHash } from "../../lib/hooks";
import { EmptyState, StatusChip } from "../ui";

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
      <div className="validation-empty" role="status">
        {validation.statusKind === "valid" ? (
          <>
            <ShieldCheck size={20} aria-hidden="true" />
            <p>
              <strong>No findings.</strong> The backend report marked this validation{" "}
              <strong>valid ✓</strong> with zero findings. This panel only displays the returned report.
            </p>
          </>
        ) : validation.statusKind === "inconclusive" ? (
          <>
            <span className="validation-empty__mark" aria-hidden="true">
              ?
            </span>
            <p>
              <strong>Inconclusive — not a pass.</strong> The report contains no findings, but its status is
              inconclusive, so validity was not confirmed.
            </p>
          </>
        ) : (
          <>
            <span className="validation-empty__mark" aria-hidden="true">
              –
            </span>
            <p>
              The report did not include any findings and its status ({validation.statusRaw ?? "not reported"})
              does not confirm validity.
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
        {validation.findings.length} finding(s) exist in the report; widen the severity, direction or rule
        filter to see them.
      </EmptyState>
    );
  }

  return (
    <ul className="findings-list" aria-label="Validation findings">
      {filteredFindings.map((finding) => {
        const active = activeFindingId === finding.id;
        const meta = SEVERITY_META[finding.severity];
        const hasCoords = finding.coordinates.length > 0 || finding.span != null;
        return (
          <li key={finding.id}>
            <article
              className={clsx("finding", `finding--${finding.severity}`, active && "is-active")}
              role="button"
              tabIndex={0}
              aria-pressed={active}
              aria-label={`${meta.label} finding ${finding.ruleId}: ${finding.message}. ${
                hasCoords ? "Activate to highlight its coordinates in the matrix." : "No coordinates reported."
              }`}
              onClick={() => (active ? onClearActive() : onActivate(finding))}
              onKeyDown={(event) => {
                if (event.key === "Enter" || event.key === " ") {
                  event.preventDefault();
                  if (active) onClearActive();
                  else onActivate(finding);
                }
              }}
              data-testid={`finding-${finding.ruleId}`}
            >
              <div className="finding__head">
                <StatusChip tone={meta.tone as "error" | "warn" | "info" | "inconclusive"} symbol={meta.symbol} size="sm">
                  {meta.label}
                </StatusChip>
                <code className="code-pill finding__rule">{finding.ruleId}</code>
                {finding.category ? <span className="meta-chip">{finding.category}</span> : null}
                {finding.direction ? (
                  <span className="meta-chip" title={finding.directionInferred ? "Direction inferred from the finding message" : "Direction reported by the backend"}>
                    direction: {finding.direction}
                    {finding.directionInferred ? " (inferred)" : ""}
                  </span>
                ) : null}
                {finding.boundaryCrossing ? (
                  <span className="meta-chip meta-chip--warn">boundary-crossing</span>
                ) : null}
                {finding.inconclusive ? (
                  <span className="meta-chip meta-chip--inconclusive">inconclusive</span>
                ) : null}
                <span className="finding__linked" aria-hidden="true">
                  {active ? "Highlighted in matrix" : hasCoords ? "Select to locate" : ""}
                </span>
              </div>
              <p className="finding__message">{finding.message}</p>
              <div className="finding__evidence">
                {finding.expected.length > 0 ? (
                  <div className="finding__kv">
                    <span className="finding__k">Expected</span>
                    <span className="finding__v">{finding.expected.join(" · ")}</span>
                  </div>
                ) : null}
                {finding.actual != null ? (
                  <div className="finding__kv">
                    <span className="finding__k">Actual</span>
                    <span className="finding__v">{finding.actual}</span>
                  </div>
                ) : null}
                {finding.coordinates.length > 0 ? (
                  <div className="finding__kv finding__kv--coords">
                    <span className="finding__k">Coordinates</span>
                    <span className="finding__v finding__coords">
                      {finding.coordinates.slice(0, 8).map((coord, index) => (
                        <code key={`${coord.x},${coord.y},${index}`} className="coord-chip">
                          end {coord.x + 1}, pick {coord.y + 1}
                        </code>
                      ))}
                      {finding.coordinates.length > 8 ? (
                        <span className="meta-text">+{finding.coordinates.length - 8} more</span>
                      ) : null}
                    </span>
                  </div>
                ) : null}
                {finding.span && (finding.span.start || finding.span.end) ? (
                  <div className="finding__kv">
                    <span className="finding__k">Span</span>
                    <span className="finding__v">
                      {finding.span.start
                        ? `start end ${finding.span.start.x + 1}, pick ${finding.span.start.y + 1}`
                        : "start —"}{" "}
                      →{" "}
                      {finding.span.end
                        ? `end end ${finding.span.end.x + 1}, pick ${finding.span.end.y + 1}`
                        : "end —"}
                    </span>
                  </div>
                ) : null}
                {finding.totalOccurrences > 1 ? (
                  <div className="finding__kv">
                    <span className="finding__k">Total occurrences</span>
                    <span className="finding__v">{finding.totalOccurrences}</span>
                  </div>
                ) : null}
                {finding.suggestion ? (
                  <div className="finding__kv">
                    <span className="finding__k">Suggested action</span>
                    <span className="finding__v">{finding.suggestion}</span>
                  </div>
                ) : null}
              </div>
              {Object.keys(finding.evidence).length > 0 ? (
                <details className="finding__details" onClick={(event) => event.stopPropagation()}>
                  <summary>Evidence JSON</summary>
                  <pre>{JSON.stringify(finding.evidence, null, 2)}</pre>
                </details>
              ) : null}
            </article>
          </li>
        );
      })}
    </ul>
  );
}

export function ValidationInspector({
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

  const directionOptions = [...validation.directionOptions];
  if (filters.direction !== "all" && !directionOptions.includes(filters.direction)) {
    directionOptions.push(filters.direction);
  }
  const ruleOptions = [...validation.ruleOptions];
  if (filters.rule !== "all" && !ruleOptions.includes(filters.rule)) {
    ruleOptions.push(filters.rule);
  }

  return (
    <section id="validation" className="ws-card validation-card" aria-labelledby="validation-title">
      <div className="ws-card__head">
        <div>
          <p className="eyebrow">Validation</p>
          <h2 id="validation-title" className="card-title">
            Findings & evidence
          </h2>
          <p className="card-subtitle">
            Findings are reported by the backend validator. Inconclusive is shown separately and is never
            styled as a pass.
          </p>
        </div>
        <div className="ws-card__chips">
          {validation.present ? (
            <StatusChip
              tone={summaryTone(validation.statusKind)}
              symbol={validation.statusSymbol}
              size="md"
            >
              {validation.statusLabel}
              {validation.scope ? ` · ${validation.scope} scope` : ""}
            </StatusChip>
          ) : (
            <StatusChip tone="neutral" symbol="–" size="md">
              No report
            </StatusChip>
          )}
          {validation.reportId ? <span className="meta-chip">{validation.reportId}</span> : null}
        </div>
      </div>

      {!validation.present ? (
        <EmptyState
          tone="mist"
          icon={<span aria-hidden="true">◇</span>}
          title="No validation report in this result"
        >
          Validation only runs once an upstream artifact exists. Clarify or unsupported requests never
          reach it, and failed earlier stages produce no report.
        </EmptyState>
      ) : (
        <>
          <div className="validation-summary">
            <div className="validation-counts" role="group" aria-label="Finding counts">
              {(
                [
                  ["errors", "error", "Errors"],
                  ["warnings", "warning", "Warnings"],
                  ["info", "info", "Info"],
                  ["inconclusive", "inconclusive", "Inconclusive"],
                ] as Array<[keyof NormalizedValidation["counts"], SeverityKey, string]>
              ).map(([key, severity, label]) => {
                const meta = SEVERITY_META[severity];
                return (
                  <button
                    key={key}
                    type="button"
                    className={clsx(
                      "count-tile",
                      `count-tile--${meta.tone}`,
                      filters.severity === severity && "is-active",
                    )}
                    aria-pressed={filters.severity === severity}
                    onClick={() =>
                      onFiltersChange({
                        ...filters,
                        severity: filters.severity === severity ? "all" : severity,
                      })
                    }
                  >
                    <span className="count-tile__symbol" aria-hidden="true">
                      {meta.symbol}
                    </span>
                    <span className="count-tile__value">{validation.counts[key]}</span>
                    <span className="count-tile__label">{label}</span>
                  </button>
                );
              })}
              <div className="count-tile count-tile--total" aria-label={`Total findings: ${validation.counts.total}`}>
                <span className="count-tile__symbol" aria-hidden="true">
                  Σ
                </span>
                <span className="count-tile__value">{validation.counts.total}</span>
                <span className="count-tile__label">Total</span>
              </div>
            </div>
            <div className="validation-report-meta">
              <span>
                <span className="meta-text">report hash </span>
                <code className="code-pill" title={validation.reportHash ?? undefined}>
                  {shortHash(validation.reportHash, 14)}
                </code>
              </span>
              {validation.artifactHash ? (
                <span>
                  <span className="meta-text">artifact hash </span>
                  <code className="code-pill" title={validation.artifactHash}>
                    {shortHash(validation.artifactHash, 14)}
                  </code>
                </span>
              ) : null}
              {validation.statusRaw ? (
                <span className="meta-text">
                  backend status: <code className="inline-code">{validation.statusRaw}</code>
                  {validation.ok != null ? ` · ok=${String(validation.ok)}` : ""}
                </span>
              ) : null}
            </div>
          </div>

          {validation.statusKind === "inconclusive" || validation.counts.inconclusive > 0 ? (
            <div className="inconclusive-note" role="note">
              <span className="inconclusive-note__mark" aria-hidden="true">
                ?
              </span>
              <p>
                <strong>Inconclusive is not valid.</strong>{" "}
                {validation.counts.inconclusive} inconclusive finding(s) were reported; the checker could
                not decide them. Treat this result as unresolved until the backend reports a conclusive
                validation.
              </p>
            </div>
          ) : null}
          {validation.statusKind === "valid_with_warnings" ? (
            <div className="warning-note" role="note">
              <span aria-hidden="true">!</span>
              <p>
                <strong>Valid with warnings.</strong> The backend marked the artifact valid while reporting{" "}
                {validation.counts.warnings} warning(s). Review them below.
              </p>
            </div>
          ) : null}

          <div className="filter-bar" role="search" aria-label="Filter findings">
            <div className="filter-bar__field">
              <label htmlFor={severityId} className="field-label">
                Severity
              </label>
              <select
                id={severityId}
                className="select"
                value={filters.severity}
                onChange={(event) =>
                  onFiltersChange({ ...filters, severity: event.target.value as FindingFilters["severity"] })
                }
              >
                <option value="all">All severities</option>
                <option value="error">✕ Error</option>
                <option value="warning">! Warning</option>
                <option value="info">i Info</option>
                <option value="inconclusive">? Inconclusive</option>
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
                Showing {filteredFindings.length} of {validation.findings.length} findings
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
                <button type="button" className="btn btn--primary btn--sm" onClick={onLocateActive}>
                  Show active finding in matrix ↑
                </button>
              ) : null}
            </div>
          </div>

          <FindingsList
            validation={validation}
            filteredFindings={filteredFindings}
            activeFindingId={activeFindingId}
            onActivate={onActivate}
            onClearActive={onClearActive}
            onResetFilters={() => onFiltersChange({ ...ALL_FILTERS })}
          />
        </>
      )}
    </section>
  );
}
