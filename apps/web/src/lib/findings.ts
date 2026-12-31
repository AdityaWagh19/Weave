import type { FindingCoordinate, RawFinding, ValidationReport, ValidationSummary } from "../types";
import { expandFindingCoordinates, isRecord, normalizeCoordinate, toFiniteInt } from "./matrix";

export type SeverityKey = "error" | "warning" | "info" | "inconclusive";
export type Coord = { x: number; y: number };

export interface NormalizedFinding {
  id: string;
  index: number;
  ruleId: string;
  /** All rule IDs folded into this finding (more than one when related rules are merged). */
  ruleIds: string[];
  category: string | null;
  severityRaw: string;
  severity: SeverityKey;
  message: string;
  direction: string | null;
  directionInferred: boolean;
  expected: string[];
  actual: string | null;
  coordinates: Coord[];
  span: { start: Coord | null; end: Coord | null } | null;
  boundaryCrossing: boolean;
  evidence: Record<string, unknown>;
  suggestion: string | null;
  inconclusive: boolean;
  totalOccurrences: number;
}

export interface FindingFilters {
  severity: "all" | SeverityKey;
  direction: string; // "all" or a direction value
  rule: string; // "all" or a rule id
}

export const ALL_FILTERS: FindingFilters = { severity: "all", direction: "all", rule: "all" };

export function severityOf(raw: string | undefined, inconclusive?: boolean): SeverityKey {
  if (inconclusive) return "inconclusive";
  const value = (raw ?? "").toLowerCase();
  if (value.includes("inconclusive")) return "inconclusive";
  if (value === "error" || value === "critical" || value === "fatal" || value === "err") return "error";
  if (value === "warning" || value === "warn") return "warning";
  return "info";
}

function formatValue(value: unknown): string {
  if (value == null) return "";
  if (typeof value === "string") return value;
  if (typeof value === "number" || typeof value === "boolean") return String(value);
  if (Array.isArray(value)) return value.map((item) => formatValue(item)).filter(Boolean).join(", ");
  if (isRecord(value)) {
    const entries = Object.entries(value);
    if (entries.length === 0) return "{}";
    return entries.map(([key, item]) => `${key}: ${formatValue(item)}`).join("; ");
  }
  return String(value);
}

function inferDirection(finding: RawFinding, evidence: Record<string, unknown>): { direction: string | null; inferred: boolean } {
  const explicit = finding.direction;
  if (typeof explicit === "string" && explicit.trim() !== "") {
    return { direction: explicit.toLowerCase(), inferred: false };
  }
  for (const key of ["direction", "axis", "float_direction", "yarn_system"]) {
    const value = evidence[key];
    if (typeof value === "string" && value.trim() !== "") {
      return { direction: value.toLowerCase(), inferred: false };
    }
  }
  const message = (finding.message ?? "").toLowerCase();
  const hasWarp = /\bwarp\b/.test(message);
  const hasWeft = /\bweft\b/.test(message);
  if (hasWarp && !hasWeft) return { direction: "warp", inferred: true };
  if (hasWeft && !hasWarp) return { direction: "weft", inferred: true };
  const category = (finding.category ?? "").toLowerCase();
  if (category === "matrix" || category === "repeat" || category === "symmetry") {
    return { direction: "both", inferred: true };
  }
  return { direction: null, inferred: false };
}

export function normalizeFinding(raw: RawFinding, index: number): NormalizedFinding {
  const evidence = isRecord(raw.evidence) ? raw.evidence : {};
  const inconclusive = Boolean(raw.inconclusive) || severityOf(raw.severity) === "inconclusive";
  const severity = severityOf(raw.severity, inconclusive && !raw.severity ? true : undefined);
  const direction = inferDirection(raw, evidence);
  const ruleId = String(raw.rule_id ?? "UNKNOWN");
  const coordinates = expandFindingCoordinates(raw.coordinates, raw.span);
  const spanRaw = isRecord(raw.span) ? raw.span : null;
  const expected = Array.isArray(raw.expected)
    ? raw.expected.map((item) => formatValue(item)).filter((item) => item !== "")
    : raw.expected == null
      ? []
      : [formatValue(raw.expected)];
  const actual =
    raw.actual == null
      ? null
      : typeof raw.actual === "string"
        ? raw.actual
        : formatValue(raw.actual);
  return {
    id: `${ruleId}#${index}`,
    index,
    ruleId,
    ruleIds: [ruleId],
    category: typeof raw.category === "string" ? raw.category : null,
    severityRaw: raw.severity ?? (inconclusive ? "inconclusive" : "info"),
    severity,
    message: String(raw.message ?? ""),
    direction: direction.direction,
    directionInferred: direction.inferred,
    expected,
    actual,
    coordinates,
    span: spanRaw
      ? {
          start: normalizeCoordinate(spanRaw.start),
          end: normalizeCoordinate(spanRaw.end),
        }
      : null,
    boundaryCrossing: Boolean(raw.boundary_crossing ?? evidence.boundary_crossing),
    evidence,
    suggestion:
      (typeof raw.suggestion === "string" && raw.suggestion) ||
      (typeof raw.suggested_action === "string" && raw.suggested_action) ||
      (typeof evidence.suggested_action === "string" && evidence.suggested_action) ||
      null,
    inconclusive,
    totalOccurrences: Math.max(1, toFiniteInt(raw.total_occurrences, Math.max(1, coordinates.length)) || 1),
  };
}

function findingCoordinateKey(finding: NormalizedFinding): string {
  if (finding.coordinates.length === 0) return "";
  return finding.coordinates
    .map((coord) => `${coord.x},${coord.y}`)
    .sort()
    .join(";");
}

function isConflictFinding(finding: NormalizedFinding): boolean {
  return finding.category === "conflict" || finding.ruleId.includes("CON");
}

function isRelatedRuleFinding(finding: NormalizedFinding): boolean {
  return finding.category === "symmetry" || finding.ruleId.includes("SYM");
}

function mergeRelatedFindings(findings: NormalizedFinding[]): {
  findings: NormalizedFinding[];
  mergedAway: number;
} {
  const merged: NormalizedFinding[] = [];
  let mergedAway = 0;
  for (const finding of findings) {
    const key = findingCoordinateKey(finding);
    const canMergeAsConflict = isConflictFinding(finding);
    const canMergeAsRule = isRelatedRuleFinding(finding);
    let matchIndex = -1;
    if (key && (canMergeAsConflict || canMergeAsRule)) {
      matchIndex = merged.findIndex((candidate) => {
        if (findingCoordinateKey(candidate) !== key) return false;
        if (canMergeAsConflict && isRelatedRuleFinding(candidate)) return true;
        if (canMergeAsRule && isConflictFinding(candidate)) return true;
        return false;
      });
    }
    if (matchIndex < 0) {
      merged.push(finding);
      continue;
    }
    const existing = merged[matchIndex];
    const primary = isConflictFinding(existing) ? existing : finding;
    const secondary = primary === existing ? finding : existing;
    const evidence: Record<string, unknown> = {
      ...primary.evidence,
      related_rule_id: secondary.ruleId,
    };
    if (Object.keys(secondary.evidence).length > 0) {
      evidence.related_evidence = secondary.evidence;
    }
    merged[matchIndex] = {
      ...primary,
      message: [primary.message.trim(), secondary.message.trim()].filter(Boolean).join(" "),
      ruleIds: [...new Set([...primary.ruleIds, ...secondary.ruleIds])],
      expected: [...new Set([...primary.expected, ...secondary.expected])],
      actual: primary.actual ?? secondary.actual,
      evidence,
      suggestion: primary.suggestion ?? secondary.suggestion,
      boundaryCrossing: primary.boundaryCrossing || secondary.boundaryCrossing,
      totalOccurrences: Math.max(primary.totalOccurrences, secondary.totalOccurrences),
    };
    mergedAway += 1;
  }
  return { findings: merged, mergedAway };
}

export interface NormalizedValidation {
  present: boolean;
  raw: ValidationReport | null;
  scope: string | null;
  statusRaw: string | null;
  ok: boolean | null;
  reportId: string | null;
  reportHash: string | null;
  artifactHash: string | null;
  findings: NormalizedFinding[];
  summary: ValidationSummary;
  counts: { errors: number; warnings: number; info: number; inconclusive: number; total: number };
  statusKind: ValidationStatusKind;
  statusLabel: string;
  statusSymbol: string;
  directionOptions: string[];
  ruleOptions: string[];
}

export type ValidationStatusKind =
  | "valid"
  | "valid_with_warnings"
  | "invalid"
  | "inconclusive"
  | "unknown";

export const VALIDATION_STATUS_META: Record<
  ValidationStatusKind,
  { label: string; symbol: string; tone: string }
> = {
  valid: { label: "Valid", symbol: "✓", tone: "ok" },
  valid_with_warnings: { label: "Valid with warnings", symbol: "!", tone: "warn" },
  invalid: { label: "Invalid", symbol: "✕", tone: "error" },
  inconclusive: { label: "Inconclusive", symbol: "?", tone: "inconclusive" },
  unknown: { label: "Not reported", symbol: "–", tone: "neutral" },
};

export function normalizeValidation(validation: ValidationReport | null | undefined): NormalizedValidation {
  const raw = validation ?? null;
  if (!raw) {
    return {
      present: false,
      raw: null,
      scope: null,
      statusRaw: null,
      ok: null,
      reportId: null,
      reportHash: null,
      artifactHash: null,
      findings: [],
      summary: {},
      counts: { errors: 0, warnings: 0, info: 0, inconclusive: 0, total: 0 },
      statusKind: "unknown",
      statusLabel: VALIDATION_STATUS_META.unknown.label,
      statusSymbol: VALIDATION_STATUS_META.unknown.symbol,
      directionOptions: [],
      ruleOptions: [],
    };
  }
  const rawFindings = Array.isArray(raw.findings) ? raw.findings : [];
  const normalizedRaw = rawFindings.map((finding, index) => normalizeFinding(finding, index));
  const { findings, mergedAway } = mergeRelatedFindings(normalizedRaw);
  const summary: ValidationSummary = isRecord(raw.summary) ? raw.summary : {};
  const counted = {
    errors: findings.filter((f) => f.severity === "error").length,
    warnings: findings.filter((f) => f.severity === "warning").length,
    info: findings.filter((f) => f.severity === "info").length,
    inconclusive: findings.filter((f) => f.severity === "inconclusive").length,
  };
  const errors = Math.max(counted.errors, Math.max(0, toFiniteInt(summary.errors, 0) - mergedAway));
  const warnings = Math.max(toFiniteInt(summary.warnings, 0), counted.warnings);
  const info = Math.max(toFiniteInt(summary.info ?? summary.infos, 0), counted.info);
  const inconclusive = Math.max(toFiniteInt(summary.inconclusive, 0), counted.inconclusive);
  const total = Math.max(
    findings.length,
    Math.max(0, toFiniteInt(summary.total, 0) - mergedAway),
    errors + warnings + info + inconclusive,
  );

  const statusRaw = typeof raw.status === "string" ? raw.status.toLowerCase() : null;
  const ok = typeof raw.ok === "boolean" ? raw.ok : null;

  let statusKind: ValidationStatusKind;
  if (statusRaw && statusRaw.includes("inconclusive")) {
    statusKind = "inconclusive";
  } else if (ok === false || (statusRaw && /invalid|fail|error/.test(statusRaw))) {
    statusKind = errors > 0 || inconclusive === 0 ? "invalid" : "inconclusive";
    if (errors === 0 && warnings === 0 && info === 0 && inconclusive > 0) statusKind = "inconclusive";
  } else if (ok === true || (statusRaw && /(^valid$|^ok$|^pass|warning)/.test(statusRaw))) {
    statusKind = warnings > 0 || statusRaw?.includes("warning") ? "valid_with_warnings" : "valid";
    if (statusRaw === "inconclusive") statusKind = "inconclusive";
  } else if (errors > 0) {
    statusKind = "invalid";
  } else if (inconclusive > 0) {
    statusKind = "inconclusive";
  } else if (warnings > 0) {
    statusKind = "valid_with_warnings";
  } else {
    statusKind = "unknown";
  }

  const meta = VALIDATION_STATUS_META[statusKind];
  const directionOptions = [...new Set(findings.map((f) => f.direction).filter((d): d is string => Boolean(d)))].sort();
  const ruleOptions = [...new Set(findings.flatMap((f) => f.ruleIds))].sort();

  return {
    present: true,
    raw,
    scope: typeof raw.scope === "string" ? raw.scope : null,
    statusRaw: typeof raw.status === "string" ? raw.status : null,
    ok,
    reportId: raw.report_id ?? null,
    reportHash: raw.report_hash ?? null,
    artifactHash: raw.artifact_hash ?? null,
    findings,
    summary,
    counts: { errors, warnings, info, inconclusive, total },
    statusKind,
    statusLabel: meta.label,
    statusSymbol: meta.symbol,
    directionOptions,
    ruleOptions,
  };
}

export function applyFindingFilters(
  findings: NormalizedFinding[],
  filters: FindingFilters,
): NormalizedFinding[] {
  return findings.filter((finding) => {
    if (filters.severity !== "all" && finding.severity !== filters.severity) return false;
    if (filters.direction !== "all" && finding.direction !== filters.direction) return false;
    if (filters.rule !== "all" && finding.ruleId !== filters.rule) return false;
    return true;
  });
}

export function formatCoord(coord: FindingCoordinate | Coord): string {
  const normalized = "pick" in coord || "end" in coord ? normalizeCoordinate(coord) : (coord as Coord);
  if (!normalized) return "–";
  return `end ${normalized.x + 1}, pick ${normalized.y + 1}`;
}

export const SEVERITY_META: Record<SeverityKey, { label: string; symbol: string; tone: string }> = {
  error: { label: "Error", symbol: "✕", tone: "error" },
  warning: { label: "Warning", symbol: "!", tone: "warn" },
  info: { label: "Info", symbol: "i", tone: "info" },
  inconclusive: { label: "Inconclusive", symbol: "?", tone: "inconclusive" },
};
