import type {
  Design,
  DesignDocumentResponse,
  DesignRun,
  ErrorEnvelope,
  ExportFormat,
  LoomState,
  RawFinding,
  SimulationCommandBody,
  SimulationEvent,
  SimulationStateResponse,
} from "./types";
import { isRecord, normalizeEvent, normalizeFinalMatrix, toFiniteInt } from "./lib/matrix";

export const DEFAULT_API_BASE = "/api/v1";
export const EXPORT_FORMATS: ExportFormat[] = ["weave", "json", "svg", "png"];

export function resolveApiBase(raw?: string | null): string {
  const value = (raw ?? "").trim();
  const base = value || DEFAULT_API_BASE;
  const trimmed = base.replace(/\/+$/, "");
  return trimmed || DEFAULT_API_BASE;
}

function envValue(key: "VITE_API_BASE" | "VITE_WS_BASE"): string | undefined {
  try {
    return import.meta.env?.[key];
  } catch {
    return undefined;
  }
}

export class ApiError extends Error {
  readonly code: string;
  readonly status: number | null;
  readonly stage: string | null;
  readonly details: Record<string, unknown> | null;
  readonly findings: RawFinding[];
  readonly correlationId: string | null;
  readonly retryable: boolean;
  readonly url: string | null;

  constructor(init: {
    message: string;
    code: string;
    status?: number | null;
    stage?: string | null;
    details?: Record<string, unknown> | null;
    findings?: RawFinding[];
    correlationId?: string | null;
    retryable?: boolean;
    url?: string | null;
    cause?: unknown;
  }) {
    super(init.message);
    this.name = "ApiError";
    this.code = init.code;
    this.status = init.status ?? null;
    this.stage = init.stage ?? null;
    this.details = init.details ?? null;
    this.findings = init.findings ?? [];
    this.correlationId = init.correlationId ?? null;
    this.retryable = init.retryable ?? false;
    this.url = init.url ?? null;
    if (init.cause !== undefined) (this as { cause?: unknown }).cause = init.cause;
  }
}

export function isApiError(error: unknown): error is ApiError {
  return error instanceof ApiError;
}

export interface RequestOptions {
  signal?: AbortSignal;
  timeoutMs?: number;
}

export interface ApiClientOptions {
  baseUrl?: string;
  wsBaseUrl?: string;
  fetchImpl?: typeof fetch;
  timeoutMs?: number;
}

type FetchLike = (input: string, init?: RequestInit) => Promise<Response>;

function parseErrorPayload(
  payload: unknown,
  status: number,
  statusText: string,
  url: string,
  correlationHeader: string | null,
): ApiError {
  const envelope: Partial<ErrorEnvelope> = {};
  let code = `HTTP_${status}`;
  let message = "";
  if (isRecord(payload)) {
    const nested = isRecord(payload.error) ? payload.error : payload;
    if (typeof nested.code === "string") code = nested.code;
    if (typeof nested.message === "string") message = nested.message;
    else if (typeof nested.detail === "string") message = nested.detail;
    if (typeof nested.stage === "string") envelope.stage = nested.stage;
    if (isRecord(nested.details)) envelope.details = nested.details as Record<string, unknown>;
    if (Array.isArray(nested.findings)) envelope.findings = nested.findings as RawFinding[];
    if (typeof nested.correlation_id === "string") envelope.correlation_id = nested.correlation_id;
  } else if (typeof payload === "string" && payload.trim() !== "") {
    message = payload.trim().slice(0, 400);
  }
  if (!message) message = statusText || `Request failed with HTTP ${status}`;
  const retryable = status === 429 || status >= 500 || status === 408;
  return new ApiError({
    message,
    code,
    status,
    stage: envelope.stage ?? null,
    details: envelope.details ?? null,
    findings: envelope.findings ?? [],
    correlationId: envelope.correlation_id ?? correlationHeader,
    retryable,
    url,
  });
}

/* ------------------------------------------------------------------------- */
/* Response normalization (tolerant of wrapper shapes)                       */
/* ------------------------------------------------------------------------- */

function unwrapData(payload: unknown): unknown {
  if (isRecord(payload) && isRecord(payload.data) && Object.keys(payload).length <= 3) {
    return payload.data;
  }
  return payload;
}

export function extractDesign(payload: unknown): Design {
  const data = unwrapData(payload);
  const candidate =
    isRecord(data) && isRecord(data.design)
      ? data.design
      : isRecord(data) && isRecord(data.project)
        ? data.project
        : data;
  if (isRecord(candidate) && typeof candidate.id === "string" && typeof candidate.name === "string") {
    const displayName =
      typeof candidate.display_name === "string"
        ? candidate.display_name
        : isRecord(data) && typeof data.display_name === "string"
          ? data.display_name
          : undefined;
    const latestStatus =
      typeof candidate.latest_status === "string"
        ? candidate.latest_status
        : isRecord(data) && typeof data.latest_status === "string"
          ? data.latest_status
          : undefined;
    return {
      id: candidate.id,
      name: candidate.name,
      display_name: displayName,
      latest_status: latestStatus ?? null,
      created_at: typeof candidate.created_at === "string" ? candidate.created_at : undefined,
      updated_at: typeof candidate.updated_at === "string" ? candidate.updated_at : undefined,
    };
  }
  throw new ApiError({
    message: "The API returned a design without an id/name.",
    code: "BAD_RESPONSE",
    status: null,
  });
}

export function extractDesignList(payload: unknown): Design[] {
  const data = unwrapData(payload);
  const list = Array.isArray(data)
    ? data
    : isRecord(data) && Array.isArray(data.designs)
      ? data.designs
      : isRecord(data) && Array.isArray(data.items)
        ? data.items
        : isRecord(data) && Array.isArray(data.results)
          ? data.results
          : null;
  if (!list) {
    throw new ApiError({
      message: "The API returned an unexpected designs list.",
      code: "BAD_RESPONSE",
    });
  }
  const designs: Design[] = [];
  for (const item of list) {
    if (isRecord(item) && typeof item.id === "string") {
      const summary = isRecord(item.latest_run_summary) ? item.latest_run_summary : null;
      const latestStatus =
        typeof item.latest_status === "string"
          ? item.latest_status
          : summary && typeof summary.status === "string"
            ? summary.status
            : isRecord(item.design) && typeof item.design.latest_status === "string"
              ? item.design.latest_status
              : undefined;
      designs.push({
        id: item.id,
        name: typeof item.name === "string" ? item.name : item.id,
        display_name:
          typeof item.display_name === "string"
            ? item.display_name
            : isRecord(item.design) && typeof item.design.display_name === "string"
              ? item.design.display_name
              : undefined,
        latest_status: latestStatus ?? null,
        created_at: typeof item.created_at === "string" ? item.created_at : undefined,
        updated_at: typeof item.updated_at === "string" ? item.updated_at : undefined,
      });
    }
  }
  return designs;
}

function looksLikeRun(value: Record<string, unknown>): boolean {
  const keys = [
    "design_id",
    "version_id",
    "prompt",
    "design_spec",
    "dsl_source",
    "ir",
    "pattern",
    "validation",
    "draft",
    "simulation",
    "preview",
    "status",
  ];
  return keys.some((key) => key in value);
}

export function extractDesignDocument(payload: unknown, fallbackDesignId?: string): DesignDocumentResponse {
  const data = unwrapData(payload);
  if (!isRecord(data)) {
    return { design: fallbackDesignId ? { id: fallbackDesignId, name: fallbackDesignId } : null, run: null };
  }
  const runKeys = ["run", "latest_run", "latestRun", "current_run", "currentRun", "latest", "result"];
  let run: DesignRun | null = null;
  for (const key of runKeys) {
    if (isRecord(data[key])) {
      run = data[key] as DesignRun;
      break;
    }
  }
  let design: Design | null = null;
  for (const key of ["design", "project"]) {
    const candidate = data[key];
    if (isRecord(candidate) && typeof candidate.id === "string") {
      design = {
        id: candidate.id,
        name: typeof candidate.name === "string" ? candidate.name : candidate.id,
        created_at: typeof candidate.created_at === "string" ? candidate.created_at : undefined,
        updated_at: typeof candidate.updated_at === "string" ? candidate.updated_at : undefined,
      };
      break;
    }
  }
  if (!run && looksLikeRun(data)) {
    if (isRecord(data.design) && typeof data.design.id === "string" && !("prompt" in data)) {
      // design-only wrapper – not a run
    } else {
      run = data as DesignRun;
    }
  }
  if (!design && run && isRecord(run.design) && typeof run.design.id === "string") {
    design = run.design as Design;
  }
  if (!design && typeof data.id === "string" && typeof data.name === "string" && !run) {
    design = {
      id: data.id,
      name: data.name,
      created_at: typeof data.created_at === "string" ? data.created_at : undefined,
      updated_at: typeof data.updated_at === "string" ? data.updated_at : undefined,
    };
  }
  if (!design && fallbackDesignId) {
    design = { id: fallbackDesignId, name: fallbackDesignId };
  }
  if (run && !run.design_id && design) run = { ...run, design_id: design.id };
  return { design, run };
}

export function normalizeSimulationResponse(
  payload: unknown,
  fallbackSimulationId?: string,
): SimulationStateResponse {
  const data = unwrapData(payload);
  if (!isRecord(data)) {
    return { simulation_id: fallbackSimulationId ?? null, raw: payload };
  }
  const source = isRecord(data.simulation) ? { ...data, ...data.simulation } : data;
  const stateCandidate =
    source.state ??
    source.loom_state ??
    source.loomState ??
    source.current_state ??
    (typeof source.phase === "string" || typeof source.current_pick === "number" ? source : null);
  const state = isRecord(stateCandidate) ? (stateCandidate as LoomState) : null;

  const statusCandidate = [source.status, source.run_status, source.simulation_status, data.status].find(
    (value) => typeof value === "string",
  ) as string | undefined;

  const rawEvents: unknown[] = [];
  const pushEvents = (value: unknown) => {
    if (Array.isArray(value)) rawEvents.push(...value);
    else if (isRecord(value)) {
      for (const key of ["events", "new_events", "items"]) {
        if (Array.isArray(value[key])) rawEvents.push(...(value[key] as unknown[]));
      }
      if (isRecord(value.event)) rawEvents.push(value.event);
    }
  };
  pushEvents(source.events);
  pushEvents(source.new_events);
  if (isRecord(source.event)) pushEvents(source.event);
  pushEvents(data.events);
  const events = rawEvents
    .map((item) => normalizeEvent(item))
    .filter((item): item is SimulationEvent => item !== null);
  // De-duplicate + order events returned in a command response.
  const deduped: SimulationEvent[] = [];
  const seen = new Set<number>();
  for (const event of events.sort((a, b) => a.sequence_number - b.sequence_number)) {
    if (seen.has(event.sequence_number)) continue;
    seen.add(event.sequence_number);
    deduped.push(event);
  }

  const matches =
    typeof source.matches === "boolean"
      ? source.matches
      : state && typeof state.matches === "boolean"
        ? state.matches
        : null;
  const ok = typeof source.ok === "boolean" ? source.ok : null;

  return {
    simulation_id:
      (typeof source.simulation_id === "string" && source.simulation_id) ||
      (state && typeof state.simulation_id === "string" ? state.simulation_id : null) ||
      fallbackSimulationId ||
      null,
    status: statusCandidate ?? null,
    state,
    events: deduped,
    final_matrix: normalizeFinalMatrix(source.final_matrix),
    final_matrix_hash:
      (typeof source.final_matrix_hash === "string" ? source.final_matrix_hash : null) ??
      (typeof state?.final_matrix_hash === "string" ? state.final_matrix_hash : null) ??
      (typeof state?.fabric_matrix_hash === "string" ? state.fabric_matrix_hash : null),
    matches,
    ok,
    raw: payload,
  };
}

export function extractEvents(payload: unknown): SimulationEvent[] {
  const data = unwrapData(payload);
  const list = Array.isArray(data)
    ? data
    : isRecord(data) && Array.isArray(data.events)
      ? data.events
      : isRecord(data) && Array.isArray(data.items)
        ? data.items
        : [];
  const events = list
    .map((item) => normalizeEvent(item))
    .filter((item): item is SimulationEvent => item !== null)
    .sort((a, b) => a.sequence_number - b.sequence_number);
  const seen = new Set<number>();
  return events.filter((event) => {
    if (seen.has(event.sequence_number)) return false;
    seen.add(event.sequence_number);
    return true;
  });
}

/* ------------------------------------------------------------------------- */
/* WebSocket URL                                                             */
/* ------------------------------------------------------------------------- */

export function buildSimulationWebSocketUrl(options: {
  simulationId: string;
  afterSequence: number;
  baseUrl?: string | null;
  wsBaseUrl?: string | null;
  location?: { protocol: string; host: string };
}): string {
  const base = resolveApiBase(options.baseUrl ?? envValue("VITE_API_BASE"));
  const seq = Math.max(0, Math.trunc(options.afterSequence || 0));
  const path = `/simulations/${encodeURIComponent(options.simulationId)}/events?after_sequence=${seq}`;
  const wsBase = options.wsBaseUrl ?? envValue("VITE_WS_BASE");
  if (wsBase && wsBase.trim() !== "") {
    const normalized = wsBase.trim().replace(/\/+$/, "");
    return `${normalized}${path}`;
  }
  if (/^https?:\/\//i.test(base)) {
    return `${base.replace(/^http/i, "ws")}${path}`;
  }
  const loc = options.location ?? (typeof window !== "undefined" ? window.location : undefined);
  const protocol = loc?.protocol === "https:" ? "wss:" : "ws:";
  const host = loc?.host ?? "localhost";
  const normalizedBase = base.startsWith("/") ? base : `/${base}`;
  return `${protocol}//${host}${normalizedBase}${path}`;
}

export function buildExportUrl(baseUrl: string, designId: string, format: ExportFormat): string {
  const base = resolveApiBase(baseUrl);
  return `${base}/designs/${encodeURIComponent(designId)}/export?format=${encodeURIComponent(format)}`;
}

/* ------------------------------------------------------------------------- */
/* Client                                                                    */
/* ------------------------------------------------------------------------- */

export class WeaveApi {
  readonly baseUrl: string;
  readonly wsBaseUrl: string | undefined;
  private readonly fetchImpl: FetchLike | undefined;
  private readonly timeoutMs: number;

  constructor(options: ApiClientOptions = {}) {
    this.baseUrl = resolveApiBase(options.baseUrl ?? envValue("VITE_API_BASE"));
    this.wsBaseUrl = options.wsBaseUrl ?? envValue("VITE_WS_BASE");
    this.fetchImpl = options.fetchImpl;
    this.timeoutMs = options.timeoutMs ?? 90_000;
  }

  private getFetch(): FetchLike {
    if (this.fetchImpl) return this.fetchImpl;
    if (typeof fetch !== "function") {
      throw new ApiError({
        message: "This environment does not provide fetch().",
        code: "NETWORK_ERROR",
        retryable: false,
      });
    }
    return (input, init) => fetch(input, init);
  }

  private async request(
    method: string,
    path: string,
    options: RequestOptions & { body?: unknown } = {},
  ): Promise<{ payload: unknown; response: Response }> {
    const url = `${this.baseUrl}${path}`;
    const timeoutMs = options.timeoutMs ?? this.timeoutMs;
    const controller = new AbortController();
    let timedOut = false;
    let timer: ReturnType<typeof setTimeout> | undefined;
    const onExternalAbort = () => controller.abort();
    if (options.signal) {
      if (options.signal.aborted) controller.abort();
      else options.signal.addEventListener("abort", onExternalAbort, { once: true });
    }
    if (timeoutMs > 0) {
      timer = setTimeout(() => {
        timedOut = true;
        controller.abort();
      }, timeoutMs);
    }
    let response: Response;
    try {
      const init: RequestInit = {
        method,
        headers: {
          Accept: "application/json",
          ...(options.body !== undefined ? { "Content-Type": "application/json" } : {}),
        },
        signal: controller.signal,
      };
      if (options.body !== undefined) init.body = JSON.stringify(options.body);
      response = await this.getFetch()(url, init);
    } catch (error) {
      if (timedOut) {
        throw new ApiError({
          message: "The local WEAVE service did not respond in time. Try again.",
          code: "TIMEOUT",
          retryable: true,
          url,
          cause: error,
        });
      }
      if (options.signal?.aborted) {
        throw new ApiError({
          message: "Request cancelled.",
          code: "ABORTED",
          retryable: false,
          url,
          cause: error,
        });
      }
      throw new ApiError({
        message: "Could not reach the local WEAVE service. Start it and try again.",
        code: "NETWORK_ERROR",
        retryable: true,
        url,
        cause: error,
      });
    } finally {
      if (timer) clearTimeout(timer);
      options.signal?.removeEventListener("abort", onExternalAbort);
    }

    let text = "";
    try {
      text = await response.text();
    } catch {
      text = "";
    }
    let payload: unknown = null;
    if (text.trim() !== "") {
      try {
        payload = JSON.parse(text);
      } catch {
        payload = text;
      }
    }
    if (!response.ok) {
      const correlation = response.headers?.get?.("x-request-id") ?? null;
      throw parseErrorPayload(payload, response.status, response.statusText ?? "", url, correlation);
    }
    return { payload, response };
  }

  async createDesign(name: string, options: RequestOptions = {}): Promise<Design> {
    const { payload } = await this.request("POST", "/designs", {
      ...options,
      body: { name },
    });
    return extractDesign(payload);
  }

  async listDesigns(options: RequestOptions = {}): Promise<Design[]> {
    const { payload } = await this.request("GET", "/designs", options);
    return extractDesignList(payload);
  }

  async getDesign(designId: string, options: RequestOptions = {}): Promise<DesignDocumentResponse> {
    const { payload } = await this.request("GET", `/designs/${encodeURIComponent(designId)}`, options);
    return extractDesignDocument(payload, designId);
  }

  async submitDesignRequest(
    designId: string,
    body: { prompt: string; idempotency_key?: string },
    options: RequestOptions = {},
  ): Promise<DesignRun> {
    const { payload } = await this.request(
      "POST",
      `/designs/${encodeURIComponent(designId)}/requests`,
      { ...options, body, timeoutMs: options.timeoutMs ?? 180_000 },
    );
    const data = unwrapData(payload);
    if (isRecord(data)) {
      for (const key of ["run", "result", "latest_run"]) {
        if (isRecord(data[key])) return data[key] as DesignRun;
      }
      if (looksLikeRun(data)) return data as DesignRun;
    }
    throw new ApiError({
      message: "The API returned an unexpected request result.",
      code: "BAD_RESPONSE",
    });
  }

  async sendSimulationCommand(
    simulationId: string,
    body: SimulationCommandBody,
    options: RequestOptions = {},
  ): Promise<SimulationStateResponse> {
    const { payload } = await this.request(
      "POST",
      `/simulations/${encodeURIComponent(simulationId)}/commands`,
      { ...options, body, timeoutMs: options.timeoutMs ?? 120_000 },
    );
    return normalizeSimulationResponse(payload, simulationId);
  }

  async getSimulationState(
    simulationId: string,
    options: RequestOptions = {},
  ): Promise<SimulationStateResponse> {
    const { payload } = await this.request(
      "GET",
      `/simulations/${encodeURIComponent(simulationId)}/state`,
      options,
    );
    return normalizeSimulationResponse(payload, simulationId);
  }

  async getSimulationEvents(
    simulationId: string,
    after = 0,
    options: RequestOptions = {},
  ): Promise<SimulationEvent[]> {
    const seq = Math.max(0, Math.trunc(after || 0));
    const { payload } = await this.request(
      "GET",
      `/simulations/${encodeURIComponent(simulationId)}/events?after=${seq}`,
      options,
    );
    return extractEvents(payload);
  }

  exportUrl(designId: string, format: ExportFormat): string {
    return buildExportUrl(this.baseUrl, designId, format);
  }

  wsUrl(simulationId: string, afterSequence: number): string {
    return buildSimulationWebSocketUrl({
      simulationId,
      afterSequence,
      baseUrl: this.baseUrl,
      wsBaseUrl: this.wsBaseUrl,
    });
  }
}

export const api = new WeaveApi();

export interface ErrorInfo {
  code: string;
  message: string;
  stage: string | null;
  status: number | null;
  correlationId: string | null;
  findings: RawFinding[];
}

export function toErrorInfo(error: unknown): ErrorInfo {
  if (error instanceof ApiError) {
    return {
      code: error.code,
      message: error.message,
      stage: error.stage,
      status: error.status,
      correlationId: error.correlationId,
      findings: error.findings,
    };
  }
  if (error instanceof Error) {
    return {
      code: "CLIENT_ERROR",
      message: error.message,
      stage: null,
      status: null,
      correlationId: null,
      findings: [],
    };
  }
  return {
    code: "CLIENT_ERROR",
    message: "An unexpected error occurred.",
    stage: null,
    status: null,
    correlationId: null,
    findings: [],
  };
}

export function makeIdempotencyKey(): string {
  try {
    if (typeof crypto !== "undefined" && typeof crypto.randomUUID === "function") {
      return `web-${crypto.randomUUID()}`;
    }
  } catch {
    /* ignore */
  }
  return `web-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 10)}`;
}

/** Export helpers shared by live links and demo samples. */
export function formatBytes(bytes: number | undefined | null): string {
  const value = toFiniteInt(bytes, 0);
  if (value <= 0) return "–";
  if (value < 1024) return `${value} B`;
  if (value < 1024 * 1024) return `${(value / 1024).toFixed(1)} KB`;
  return `${(value / (1024 * 1024)).toFixed(1)} MB`;
}
