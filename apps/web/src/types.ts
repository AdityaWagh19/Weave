/**
 * Shared API / DesignRun contracts for the WEAVE visualization workspace.
 *
 * These types mirror the backend DesignRun contract (P8) but every nested
 * field is optional so the client tolerates partial or older responses. The
 * browser never re-implements validation, pattern generation or simulation
 * semantics: it renders whatever authoritative artifacts the API returns.
 */

export interface Design {
  id: string;
  name: string;
  /** Human-friendly name derived from the latest run (falls back to name). */
  display_name?: string;
  /** Outcome of the latest run, when the API includes it in a list row. */
  latest_status?: string | null;
  created_at?: string;
  updated_at?: string;
}

export interface PatternArtifact {
  matrix?: number[][] | number[][][] | unknown;
  rows?: number;
  columns?: number;
  pattern_id?: string;
  artifact_hash?: string;
  repeat?: { warp?: number; weft?: number } | null;
  declared_repeat?: Record<string, unknown> | { warp?: number; weft?: number } | null;
  fundamental_repeat?: Record<string, unknown> | { warp?: number; weft?: number } | null;
  generator?: Record<string, unknown> | null;
  yarn_systems?: Record<string, unknown> | null;
  parameters?: Record<string, unknown> | null;
  [key: string]: unknown;
}

export interface FindingCoordinate {
  pick?: number;
  end?: number;
  x?: number;
  y?: number;
  row?: number;
  col?: number;
  column?: number;
  [key: string]: unknown;
}

export interface FindingSpan {
  start?: FindingCoordinate;
  end?: FindingCoordinate;
  [key: string]: unknown;
}

export interface RawFinding {
  rule_id: string;
  category?: string;
  severity?: string;
  message: string;
  direction?: string | null;
  expected?: unknown;
  actual?: unknown;
  coordinates?: FindingCoordinate[] | Record<string, unknown> | null;
  span?: FindingSpan | null;
  boundary_crossing?: boolean;
  evidence?: Record<string, unknown>;
  suggestion?: string | null;
  suggested_action?: string | null;
  inconclusive?: boolean;
  total_occurrences?: number;
  [key: string]: unknown;
}

export interface ValidationSummary {
  errors?: number;
  warnings?: number;
  info?: number;
  infos?: number;
  inconclusive?: number;
  total?: number;
  [key: string]: unknown;
}

export interface ValidationReport {
  scope?: string;
  status?: string;
  ok?: boolean;
  report_id?: string;
  report_hash?: string;
  artifact_hash?: string;
  rule_set_hash?: string;
  rules_evaluated?: string[];
  findings?: RawFinding[];
  summary?: ValidationSummary;
  [key: string]: unknown;
}

export interface DraftArtifact {
  draft_id?: string;
  draft_hash?: string;
  pattern_hash?: string;
  threading?: number[] | Record<string, number> | unknown;
  tie_up?: number[][] | Record<string, number[]> | unknown;
  treadling?: number[] | Record<string, number> | unknown;
  lift_plan?: number[][] | Record<string, number[]> | unknown;
  shaft_count?: number;
  treadle_count?: number;
  rows?: number;
  columns?: number;
  realization?: string;
  loom_profile?: Record<string, unknown> | null;
  verification_status?: string;
  reed?: Record<string, unknown> | null;
  [key: string]: unknown;
}

export interface SimulationEvent {
  sequence_number: number;
  event_type: string;
  pick_index?: number | null;
  phase?: string | null;
  operation?: string | null;
  payload?: Record<string, unknown> | null;
  state?: LoomState | Record<string, unknown> | null;
  simulation_id?: string;
  timestamp?: string | null;
  [key: string]: unknown;
}

/** Persisted P5 LoomState (snake_case) with tolerant optional fields. */
export interface LoomState {
  schema_version?: string;
  simulator_version?: string;
  simulation_id?: string;
  draft_id?: string;
  draft_hash?: string;
  profile_id?: string;
  profile_version?: string;
  phase?: string;
  execution_status?: string;
  status?: string;
  current_pick?: number;
  total_picks?: number;
  threading?: number[];
  shaft_positions?: boolean[];
  shaft_count?: number;
  current_shed?: boolean[];
  selected_lift_set?: number[] | null;
  next_operation?: string | null;
  weft_inserted?: boolean;
  reed_position?: number;
  fabric_length_picks?: number;
  committed_row_count?: number;
  fabric_matrix_hash?: string | null;
  final_matrix_hash?: string | null;
  last_sequence_number?: number;
  fault_reason?: string | null;
  matches?: boolean | null;
  [key: string]: unknown;
}

export interface SimulationArtifact {
  simulation_id?: string;
  status?: string;
  ok?: boolean;
  matches?: boolean | null;
  final_matrix?: number[][] | number[][][] | unknown;
  final_matrix_hash?: string | null;
  expected_matrix_hash?: string | null;
  simulation_hash?: string;
  state?: LoomState | null;
  events?: SimulationEvent[];
  [key: string]: unknown;
}

export interface PreviewCell {
  interlacement?: number;
  colour?: string;
  color?: string;
  warp_colour?: string;
  weft_colour?: string;
  warp_color?: string;
  weft_color?: string;
  yarn_colour?: string;
  yarn_color?: string;
  motif_colour?: string | null;
  motif_color?: string | null;
  panel_id?: string | null;
  motif_id?: string | null;
  colourway_id?: string | null;
  colourway?: string | null;
  [key: string]: unknown;
}

export interface PreviewArtifact {
  preview_id?: string;
  width?: number;
  height?: number;
  cells?: PreviewCell[] | PreviewCell[][] | unknown;
  colourways?: unknown[];
  colorways?: unknown[];
  motifs?: unknown[];
  panels?: unknown[];
  application?: Record<string, unknown> | null;
  physical_dimensions?: Record<string, unknown> | null;
  construction?: Record<string, unknown> | null;
  limitations?: unknown[];
  active_colourway?: string | null;
  content_hash?: string;
  [key: string]: unknown;
}

export interface ErrorEnvelope {
  code?: string;
  message?: string;
  stage?: string | null;
  details?: Record<string, unknown> | null;
  findings?: RawFinding[];
  correlation_id?: string | null;
}

export interface ArtifactRecord {
  hash: string;
  artifact_type: string;
  media_type?: string;
  size_bytes?: number;
  uri?: string | null;
  created_at?: string;
}

export type DesignRunStatus = "ok" | "clarify" | "unsupported" | "failed" | "limited" | string;

export interface DesignRun {
  design_id?: string;
  version_id?: string;
  /** Friendly name derived from this run's spec, supplied by the live API. */
  display_name?: string;
  prompt?: string;
  status?: DesignRunStatus;
  ok?: boolean;
  design_spec?: Record<string, unknown> | null;
  dsl_source?: string | null;
  ir?: Record<string, unknown> | null;
  ir_hash?: string | null;
  pattern?: PatternArtifact | null;
  validation?: ValidationReport | null;
  draft?: DraftArtifact | null;
  simulation?: SimulationArtifact | null;
  preview?: PreviewArtifact | null;
  preview_svg?: string | null;
  clarifications?: unknown[];
  unsupported?: unknown[];
  limitations?: unknown[];
  history?: unknown[];
  artifacts?: ArtifactRecord[];
  guardrails?: Record<string, unknown> | null;
  error?: ErrorEnvelope | null;
  design?: Design | null;
  [key: string]: unknown;
}

export type SimulationCommand =
  | "step"
  | "resume"
  | "pause"
  | "reset"
  | "fast_forward"
  | "run"
  | "stop";

export type ExportFormat = "weave" | "json" | "svg" | "png";

export interface SimulationCommandBody {
  command: SimulationCommand;
  count?: number;
}

/** Normalized response shape for simulation commands and state reads. */
export interface SimulationStateResponse {
  simulation_id?: string | null;
  status?: string | null;
  state?: LoomState | null;
  events?: SimulationEvent[];
  final_matrix?: number[][] | null;
  final_matrix_hash?: string | null;
  matches?: boolean | null;
  ok?: boolean | null;
  raw?: unknown;
}

export interface DesignDocumentResponse {
  design: Design | null;
  run: DesignRun | null;
}
