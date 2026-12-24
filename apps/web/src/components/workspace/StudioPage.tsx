import { AnimatePresence, motion } from "motion/react";
import {
  ArrowUpRight,
  CheckCircle2,
  Feather,
  FileStack,
  Grid3X3,
  Image as ImageIcon,
  Layers,
  PlayCircle,
  ShieldCheck,
  Sparkles,
} from "lucide-react";
import {
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
} from "react";

import {
  ApiError,
  api,
  isApiError,
  makeIdempotencyKey,
  toErrorInfo,
  type ErrorInfo,
} from "../../api";
import type { Design, DesignRun, ExportFormat } from "../../types";
import { buildMatrixData, normalizeFinalMatrix } from "../../lib/matrix";
import { normalizeDraft } from "../../lib/matrix";
import {
  ALL_FILTERS,
  applyFindingFilters,
  normalizeValidation,
  type FindingFilters,
  type NormalizedFinding,
} from "../../lib/findings";
import { derivePipeline, runStatusBadge } from "../../lib/pipeline";
import { loadDemoRunByDesignId, loadDemoRunByKey } from "../../lib/demo";
import { demoEntryByDesignId, demoEntryByKey, type DemoEntry } from "../../lib/demoMeta";
import { prefersReducedMotion, shortHash, usePrefersReducedMotion } from "../../lib/hooks";
import { scrollToId } from "../../lib/dom";
import {
  dedupeSortEvents,
  stateAtTraceIndex,
  type SimulationUiState,
} from "../../lib/simulation";
import { initialFromRun, useSimulation } from "../../state/useSimulation";
import { buildLoomModel } from "../loom/loomModel";
import { LoomView } from "../loom/LoomView";
import {
  ErrorCard,
  EmptyState,
  LoadingPanel,
  Skeleton,
  StatusChip,
} from "../ui";
import { ExportBar } from "./ExportBar";
import { ArtifactInspector } from "./ArtifactInspector";
import { CellInspector } from "./CellInspector";
import { DraftPanels } from "./DraftPanels";
import { MatrixPanel, type MatrixHighlight } from "./MatrixPanel";
import { PipelineStrip } from "./PipelineStrip";
import { PromptComposer } from "./PromptComposer";
import { RunAlerts } from "./RunAlerts";
import { SpecSummary } from "./SpecSummary";
import { ValidationInspector } from "./ValidationInspector";
import {
  DemoTraceScrubber,
  SimulationControls,
  SimulationLog,
} from "./SimulationPanel";

export interface StudioPageProps {
  mode: "live" | "demo";
  designId?: string | null;
  demoKey?: string | null;
  navigate: (to: string, options?: { replace?: boolean }) => void;
}

function nameFromPrompt(prompt: string): string {
  const clean = prompt.trim().replace(/\s+/g, " ");
  if (clean.length === 0) return "Untitled design";
  return clean.length > 52 ? `${clean.slice(0, 52).trimEnd()}…` : clean;
}

function syncUrlSilently(hash: string): void {
  try {
    const url = `${window.location.pathname}${window.location.search}#${hash}`;
    window.history.replaceState(null, "", url);
  } catch {
    /* ignore */
  }
}

function traceStatusLabel(state: ReturnType<typeof stateAtTraceIndex>): string {
  if (!state) return "no state";
  const phase = String(state.phase ?? "idle");
  const pick = Math.min(Number(state.total_picks) || 0, (Number(state.current_pick) || 0) + 1);
  const total = Number(state.total_picks) || 0;
  return `${phase} · pick ${total > 0 ? pick : "–"} / ${total || "–"} · committed ${Number(state.committed_row_count) || 0}`;
}

function WorkspaceNav() {
  const items = [
    { id: "design-spec", label: "DesignSpec", icon: <Feather size={14} aria-hidden="true" /> },
    { id: "matrix", label: "Matrix & preview", icon: <Grid3X3 size={14} aria-hidden="true" /> },
    { id: "draft", label: "Draft", icon: <Layers size={14} aria-hidden="true" /> },
    { id: "validation", label: "Validation", icon: <ShieldCheck size={14} aria-hidden="true" /> },
    { id: "loom", label: "Loom & simulation", icon: <PlayCircle size={14} aria-hidden="true" /> },
    { id: "artifacts", label: "Artifacts", icon: <FileStack size={14} aria-hidden="true" /> },
  ];
  return (
    <nav className="workspace-nav" aria-label="Workspace sections">
      <span className="workspace-nav__label">Jump to</span>
      <div className="workspace-nav__items">
        {items.map((item) => (
          <button
            key={item.id}
            type="button"
            className="workspace-nav__item"
            onClick={() => scrollToId(item.id)}
          >
            {item.icon}
            {item.label}
          </button>
        ))}
      </div>
    </nav>
  );
}

function CreativePreviewCard({ run }: { run: DesignRun }) {
  const preview = run.preview;
  const svg = run.preview_svg;
  const previewSrc = useMemo(() => {
    if (!svg) return null;
    return `data:image/svg+xml;charset=utf-8,${encodeURIComponent(svg)}`;
  }, [svg]);
  const width = preview?.width ?? 0;
  const height = preview?.height ?? 0;
  const hasPreview = Boolean(previewSrc) || Boolean(preview && width > 0 && height > 0);
  const panels = preview && Array.isArray(preview.panels) ? preview.panels : [];
  const limitations = preview && Array.isArray(preview.limitations) ? preview.limitations : [];

  return (
    <section id="preview" className="ws-card preview-card" aria-labelledby="preview-title">
      <div className="ws-card__head">
        <div>
          <p className="eyebrow">Creative preview</p>
          <h2 id="preview-title" className="card-title">
            Cloth preview
          </h2>
        </div>
        {preview?.preview_id ? <span className="meta-chip">{preview.preview_id}</span> : null}
      </div>
      {!hasPreview ? (
        <EmptyState
          tone="mist"
          icon={<ImageIcon size={20} />}
          title="No creative preview"
        >
          The preview stage did not run for this result. It is only produced after validation, drafting
          and simulation succeed.
        </EmptyState>
      ) : (
        <>
          <div className="preview-frame">
            {previewSrc ? (
              <img
                src={previewSrc}
                alt={`Deterministic creative preview${width && height ? `, ${height} by ${width} interlacement cells` : ""}${preview?.active_colourway ? `, colourway ${preview.active_colourway}` : ""}`}
                className="preview-image"
                draggable={false}
              />
            ) : (
              <div className="preview-fallback-grid" aria-label="Preview cells unavailable as SVG">
                <p className="meta-text">SVG rendering not included; preview cells are shown in the matrix.</p>
              </div>
            )}
          </div>
          <div className="preview-facts">
            <div>
              <span className="meta-text">Preview size</span>
              <span>
                {width && height ? `${height} picks × ${width} ends` : "not reported"}
              </span>
            </div>
            <div>
              <span className="meta-text">Active colourway</span>
              <span>{preview?.active_colourway ?? "base yarn colours"}</span>
            </div>
            <div>
              <span className="meta-text">Panels</span>
              <span>
                {panels.length === 0
                  ? "none"
                  : panels
                      .map((panel) =>
                        typeof panel === "object" && panel && "id" in panel
                          ? String((panel as { id?: unknown }).id)
                          : "panel",
                      )
                      .join(", ")}
              </span>
            </div>
            <div>
              <span className="meta-text">Limitations</span>
              <span>{limitations.length === 0 ? "none reported" : `${limitations.length} reported`}</span>
            </div>
            {preview?.content_hash ? (
              <div>
                <span className="meta-text">Preview hash</span>
                <code className="code-pill" title={preview.content_hash}>
                  {shortHash(preview.content_hash, 14)}
                </code>
              </div>
            ) : null}
          </div>
          <p className="preview-caption meta-text">
            Deterministic DesignPreview produced by the backend. It is separate from the loom simulation
            view; both are shown side by side without conflating them.
          </p>
        </>
      )}
    </section>
  );
}

function Toast({ toast }: { toast: { id: number; message: string } | null }) {
  return (
    <div className="toast-host" aria-live="polite" aria-atomic="true">
      <AnimatePresence>
        {toast ? (
          <motion.div
            key={toast.id}
            className="toast"
            role="status"
            initial={{ opacity: 0, y: 16, scale: 0.96 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, y: 10, scale: 0.97 }}
            transition={{ duration: 0.35, ease: [0.16, 1, 0.3, 1] }}
          >
            <CheckCircle2 size={16} aria-hidden="true" />
            <span>{toast.message}</span>
          </motion.div>
        ) : null}
      </AnimatePresence>
    </div>
  );
}

export function StudioPage({ mode, designId = null, demoKey = null, navigate }: StudioPageProps) {
  const reducedMotion = usePrefersReducedMotion();

  /* ---------------- state ---------------- */
  const [design, setDesign] = useState<Design | null>(null);
  const [run, setRun] = useState<DesignRun | null>(null);
  const [prompt, setPrompt] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [progressLabel, setProgressLabel] = useState<string | null>(null);
  const [submitError, setSubmitError] = useState<ErrorInfo | null>(null);
  const [loadingDesign, setLoadingDesign] = useState(false);
  const [loadError, setLoadError] = useState<ErrorInfo | null>(null);
  const [reloadNonce, setReloadNonce] = useState(0);
  const [demoRun, setDemoRun] = useState<DesignRun | null>(null);
  const [demoLoading, setDemoLoading] = useState(mode === "demo");
  const [demoError, setDemoError] = useState<string | null>(null);

  const [selection, setSelection] = useState<{ x: number; y: number } | null>(null);
  const [filters, setFilters] = useState<FindingFilters>({ ...ALL_FILTERS });
  const [activeFindingId, setActiveFindingId] = useState<string | null>(null);
  const [traceIndex, setTraceIndex] = useState(0);
  const [toast, setToast] = useState<{ id: number; message: string } | null>(null);
  const toastTimer = useRef<ReturnType<typeof setTimeout> | null>(null);

  const showToast = useCallback((message: string) => {
    setToast({ id: Date.now() + Math.random(), message });
    if (toastTimer.current) clearTimeout(toastTimer.current);
    toastTimer.current = setTimeout(() => setToast(null), 3800);
  }, []);
  useEffect(
    () => () => {
      if (toastTimer.current) clearTimeout(toastTimer.current);
    },
    [],
  );

  const demoEntry: DemoEntry | undefined = useMemo(
    () => (mode === "demo" ? demoEntryByKey(demoKey) ?? demoEntryByDesignId(designId) : undefined),
    [mode, demoKey, designId],
  );

  /* ---------------- live: load design ---------------- */
  useEffect(() => {
    if (mode !== "live") return;
    if (!designId) {
      setDesign(null);
      setRun(null);
      setPrompt("");
      setSubmitError(null);
      setLoadError(null);
      setLoadingDesign(false);
      return;
    }
    let cancelled = false;
    setLoadingDesign(true);
    setLoadError(null);
    api
      .getDesign(designId)
      .then((doc) => {
        if (cancelled) return;
        setDesign(doc.design ?? { id: designId, name: designId });
        setRun(doc.run);
        setPrompt(doc.run?.prompt ?? "");
      })
      .catch((error) => {
        if (cancelled) return;
        setLoadError(toErrorInfo(error));
        setDesign(null);
        setRun(null);
      })
      .finally(() => {
        if (!cancelled) setLoadingDesign(false);
      });
    return () => {
      cancelled = true;
    };
  }, [mode, designId, reloadNonce]);

  /* ---------------- demo: load frozen fixture ---------------- */
  useEffect(() => {
    if (mode !== "demo") {
      setDemoRun(null);
      setDemoLoading(false);
      setDemoError(null);
      return;
    }
    let cancelled = false;
    setDemoLoading(true);
    setDemoError(null);
    const loader = demoKey
      ? loadDemoRunByKey(demoKey)
      : designId
        ? loadDemoRunByDesignId(designId)
        : loadDemoRunByKey("scarf");
    loader
      .then((result) => {
        if (cancelled) return;
        if (!result) {
          setDemoError(
            `Sample “${demoKey ?? designId ?? "scarf"}” was not found. Pick another sample from the gallery.`,
          );
          setDemoRun(null);
          setDesign(null);
          return;
        }
        setDemoRun(result.run);
        setDesign(result.design);
        setPrompt(result.run.prompt ?? "");
        const events = Array.isArray(result.run.simulation?.events) ? result.run.simulation!.events! : [];
        setTraceIndex(events.length);
      })
      .catch((error) => {
        if (cancelled) return;
        setDemoError(
          `Could not load the sample fixture: ${error instanceof Error ? error.message : "unknown error"}`,
        );
      })
      .finally(() => {
        if (!cancelled) setDemoLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [mode, demoKey, designId]);

  const activeRun = mode === "demo" ? demoRun : run;
  const activeDesign = mode === "demo" ? design : design;

  /* reset local view state whenever the shown result changes */
  useEffect(() => {
    setSelection(null);
    setFilters({ ...ALL_FILTERS });
    setActiveFindingId(null);
  }, [activeRun]);

  /* ---------------- derived artifacts ---------------- */
  const matrixData = useMemo(() => (activeRun ? buildMatrixData(activeRun) : null), [activeRun]);
  const draft = useMemo(() => normalizeDraft(activeRun ?? {}, matrixData), [activeRun, matrixData]);
  const validation = useMemo(() => normalizeValidation(activeRun?.validation), [activeRun]);
  const pipeline = useMemo(() => derivePipeline(activeRun), [activeRun]);
  const filteredFindings = useMemo(
    () => applyFindingFilters(validation.findings, filters),
    [validation, filters],
  );
  const runBadge = runStatusBadge(activeRun);

  useEffect(() => {
    if (activeFindingId && !filteredFindings.some((finding) => finding.id === activeFindingId)) {
      setActiveFindingId(null);
    }
  }, [filteredFindings, activeFindingId]);

  const highlights: MatrixHighlight[] = useMemo(() => {
    const list: MatrixHighlight[] = [];
    for (const finding of filteredFindings) {
      const active = finding.id === activeFindingId;
      for (const coord of finding.coordinates) {
        list.push({
          x: coord.x,
          y: coord.y,
          severity: finding.severity,
          ruleId: finding.ruleId,
          findingId: finding.id,
          active,
        });
      }
      if (finding.span?.start && !finding.coordinates.some((c) => c.x === finding.span!.start!.x && c.y === finding.span!.start!.y)) {
        list.push({
          x: finding.span.start.x,
          y: finding.span.start.y,
          severity: finding.severity,
          ruleId: finding.ruleId,
          findingId: finding.id,
          active,
        });
      }
      if (finding.span?.end && !finding.coordinates.some((c) => c.x === finding.span!.end!.x && c.y === finding.span!.end!.y)) {
        list.push({
          x: finding.span.end.x,
          y: finding.span.end.y,
          severity: finding.severity,
          ruleId: finding.ruleId,
          findingId: finding.id,
          active,
        });
      }
    }
    return list;
  }, [filteredFindings, activeFindingId]);

  /* ---------------- simulation sync ---------------- */
  const initialSimulation = useMemo(() => initialFromRun(activeRun), [activeRun]);
  const simulationId = initialSimulation?.simulationId ?? null;
  const { ui, sendCommand, reconnect, clearCommandError } = useSimulation({
    simulationId,
    initial: initialSimulation,
    mode,
    autoConnect: mode === "live",
  });

  const simEvents = useMemo(
    () => dedupeSortEvents(activeRun?.simulation?.events ?? []),
    [activeRun],
  );
  const simFinalMatrix = useMemo(
    () =>
      normalizeFinalMatrix(activeRun?.simulation?.final_matrix) ?? ui.finalMatrix ?? null,
    [activeRun, ui.finalMatrix],
  );

  /* demo: recorded trace position → reconstructed state + event prefix */
  const safeTraceIndex = mode === "demo" ? Math.min(simEvents.length, Math.max(0, traceIndex)) : simEvents.length;
  const traceState = useMemo(
    () =>
      mode === "demo"
        ? stateAtTraceIndex(activeRun?.simulation?.state ?? null, simEvents, safeTraceIndex)
        : null,
    [mode, activeRun, simEvents, safeTraceIndex],
  );
  const traceEvents = useMemo(
    () => (mode === "demo" ? simEvents.slice(0, safeTraceIndex) : simEvents),
    [mode, simEvents, safeTraceIndex],
  );
  const atTraceEnd = mode !== "demo" || safeTraceIndex >= simEvents.length;

  const loomState = mode === "demo" ? traceState : ui.state;
  const loomEvents = mode === "demo" ? traceEvents : ui.events;
  const loomRunStatus =
    mode === "demo"
      ? atTraceEnd
        ? activeRun?.simulation?.status ?? null
        : traceState?.phase === "faulted"
          ? "failed"
          : traceState?.phase === "completed"
            ? "completed"
            : safeTraceIndex === 0
              ? "created"
              : "running"
      : ui.runStatus ?? activeRun?.simulation?.status ?? null;
  const loomMatches =
    mode === "demo"
      ? atTraceEnd && typeof activeRun?.simulation?.matches === "boolean"
        ? activeRun.simulation.matches
        : null
      : ui.matches ?? (typeof activeRun?.simulation?.matches === "boolean" ? activeRun.simulation.matches : null);
  const liveFinalMatrix =
    mode === "demo" ? simFinalMatrix : ui.finalMatrix ?? normalizeFinalMatrix(activeRun?.simulation?.final_matrix);

  const loomModel = useMemo(
    () =>
      buildLoomModel({
        matrix: matrixData,
        draft,
        state: loomState,
        events: loomEvents,
        runStatus: loomRunStatus,
        finalMatrix: liveFinalMatrix,
        matches: loomMatches,
        ok: atTraceEnd ? activeRun?.simulation?.ok ?? null : null,
      }),
    [matrixData, draft, loomState, loomEvents, loomRunStatus, liveFinalMatrix, loomMatches, atTraceEnd, activeRun],
  );

  const simUiForPanel: SimulationUiState = useMemo(() => {
    if (mode !== "demo") return ui;
    const lastEvent = traceEvents.length > 0 ? traceEvents[traceEvents.length - 1] : null;
    const lastSeen = lastEvent ? lastEvent.sequence_number : 0;
    return {
      ...ui,
      state: traceState,
      events: traceEvents,
      lastSeen,
      runStatus: loomRunStatus,
      matches: loomMatches,
    };
  }, [mode, ui, traceEvents, traceState, loomRunStatus, loomMatches]);

  /* ---------------- handlers ---------------- */
  const submitLive = useCallback(async () => {
    const text = prompt.trim();
    if (text.length < 3 || submitting) return;
    setSubmitting(true);
    setSubmitError(null);
    let target = design;
    try {
      if (!target) {
        setProgressLabel("Creating design…");
        target = await api.createDesign(nameFromPrompt(text));
        setDesign(target);
      }
      setProgressLabel("Interpreting, compiling, drafting & simulating on the backend…");
      const result = await api.submitDesignRequest(target.id, {
        prompt: text,
        idempotency_key: makeIdempotencyKey(),
      });
      setRun(result);
      setDesign((previous) => previous ?? target);
      if (!designId) syncUrlSilently(`/studio/${encodeURIComponent(target.id)}`);
    } catch (error) {
      setSubmitError(toErrorInfo(error));
    } finally {
      setSubmitting(false);
      setProgressLabel(null);
    }
  }, [prompt, submitting, design, designId]);

  const handleSelect = useCallback((coord: { x: number; y: number }) => setSelection(coord), []);

  const handleActivateFinding = useCallback((finding: NormalizedFinding) => {
    setActiveFindingId(finding.id);
    const first = finding.coordinates[0] ?? finding.span?.start ?? null;
    if (first) setSelection({ x: first.x, y: first.y });
  }, []);

  const handleClearActiveFinding = useCallback(() => setActiveFindingId(null), []);

  const activeFinding =
    activeFindingId != null ? validation.findings.find((finding) => finding.id === activeFindingId) ?? null : null;

  /* ---------------- render ---------------- */
  const isDemo = mode === "demo";
  const loading = isDemo ? demoLoading : loadingDesign;
  const loadFailure = isDemo ? demoError : loadError;
  const errorInfo: ErrorInfo | null = loadError;

  const workspaceClass = "workspace";
  const demoModeKey = demoEntry?.key ?? null;

  return (
    <div className={workspaceClass} data-testid="studio-page" data-mode={mode}>
      <div className="workspace__inner">
        {isDemo ? (
          <PromptComposer
            mode="demo"
            prompt={activeRun?.prompt ?? ""}
            onPromptChange={() => undefined}
            onSubmit={() => undefined}
            currentDemoKey={demoModeKey}
            liveHref="#/studio"
          />
        ) : (
          <PromptComposer
            mode="live"
            prompt={prompt}
            onPromptChange={setPrompt}
            onSubmit={submitLive}
            submitting={submitting}
            progressLabel={progressLabel}
            error={submitError}
            onRetry={submitLive}
          />
        )}

        {loading ? (
          <div className="workspace-loading" aria-busy="true">
            <LoadingPanel
              label={isDemo ? "Loading the frozen sample fixture…" : "Loading design and latest result from the API…"}
              lines={5}
            />
          </div>
        ) : loadFailure ? (
          isDemo ? (
            <div className="ws-card">
              <ErrorCard
                title="Sample fixture unavailable"
                error={{ code: "SAMPLE_NOT_FOUND", message: demoError ?? "Unknown sample.", stage: null, status: null, correlationId: null, findings: [] }}
              />
              <div className="inline-actions">
                <a href="#/demo" className="btn btn--primary btn--sm">
                  Back to the sample gallery
                </a>
                <a href="#/studio" className="btn btn--ghost btn--sm">
                  Open live studio
                </a>
              </div>
            </div>
          ) : (
            <div className="ws-card">
              <ErrorCard
                title={`Could not load design ${designId ?? ""}`}
                error={errorInfo ?? { code: "LOAD_FAILED", message: "Unknown error", stage: null, status: null, correlationId: null, findings: [] }}
                onRetry={() => setReloadNonce((value) => value + 1)}
              />
              <div className="inline-actions">
                <a href="#/demo/scarf" className="btn btn--ghost btn--sm">
                  Explore sample data instead
                </a>
                {isApiError(loadError) && (loadError as ApiError).status === 404 ? (
                  <a href="#/studio" className="btn btn--ghost btn--sm">
                    Start a new design
                  </a>
                ) : null}
              </div>
            </div>
          )
        ) : !activeRun ? (
          <div className="ws-card studio-empty">
            <EmptyState
              tone="powder"
              icon={<Sparkles size={22} />}
              title={design ? "This design has no requests yet" : "Start with a brief above"}
            >
              <p>
                {design
                  ? `“${design.name}” exists but no prompt has been submitted. Write a brief or pick an example prompt above to run the backend pipeline.`
                  : "Submit a prompt to create a design and run the backend pipeline. You can also open a frozen sample from the gallery to explore every artifact without an API running."}
              </p>
            </EmptyState>
            <div className="inline-actions inline-actions--center">
              <a href="#/demo" className="btn btn--ghost btn--sm">
                Browse sample designs <ArrowUpRight size={14} aria-hidden="true" />
              </a>
            </div>
          </div>
        ) : (
          <>
            <header className="run-header">
              <div className="run-header__main">
                <p className="eyebrow">
                  {isDemo ? "Sample result" : "Design result"} ·{" "}
                  <span title={activeDesign?.updated_at}>{activeDesign?.id ?? activeRun.design_id ?? "—"}</span>
                </p>
                <div className="run-header__title-row">
                  <h2 className="run-title">{activeDesign?.name ?? nameFromPrompt(activeRun.prompt ?? "Design")}</h2>
                  <StatusChip tone={runBadge.tone as "ok" | "warn" | "error" | "info" | "neutral"} symbol={runBadge.symbol} size="md">
                    {runBadge.label}
                  </StatusChip>
                  {activeRun.version_id ? <span className="meta-chip">{activeRun.version_id}</span> : null}
                </div>
                {activeRun.prompt ? (
                  <blockquote className="run-prompt">
                    <Feather size={16} aria-hidden="true" />
                    <p>“{activeRun.prompt}”</p>
                  </blockquote>
                ) : null}
              </div>
              <ExportBar
                designId={activeDesign?.id ?? activeRun.design_id ?? null}
                mode={mode}
                run={activeRun}
                matrix={matrixData}
                onToast={showToast}
              />
            </header>

            <RunAlerts run={activeRun} isDemo={isDemo} />
            <PipelineStrip stages={pipeline} />
            <WorkspaceNav />

            <SpecSummary run={activeRun} />

            {/* MATRIX & PREVIEW ------------------------------------------------ */}
            <section id="matrix" className="ws-section" aria-labelledby="matrix-title">
              <div className="ws-section__head">
                <div>
                  <p className="eyebrow">
                    <span className="eyebrow__index">01</span>Interlacement
                  </p>
                  <h2 id="matrix-title" className="section-title">
                    Matrix, cell by cell.
                  </h2>
                </div>
                <div className="ws-section__meta">
                  {matrixData ? (
                    <>
                      <StatusChip tone="info" symbol="#" size="sm">
                        {matrixData.rows} picks × {matrixData.columns} ends
                      </StatusChip>
                      <span className="meta-chip">
                        repeat unit {matrixData.repeat.unitWeft}×{matrixData.repeat.unitWarp}
                      </span>
                      {matrixData.patternId ? <span className="meta-chip">{matrixData.patternId}</span> : null}
                    </>
                  ) : null}
                </div>
              </div>

              <div className="matrix-layout">
                <div className="ws-card matrix-card">
                  <div className="ws-card__head">
                    <div>
                      <h3 className="card-title">2D matrix</h3>
                      <p className="card-subtitle">
                        Rows = picks (weft) · columns = ends (warp) · 1 = warp over · 0 = weft over. Colours
                        come from the preview only when its cells align with the pattern topology.
                      </p>
                    </div>
                    {matrixData?.patternHash ? (
                      <span className="meta-chip" title={matrixData.patternHash}>
                        hash {shortHash(matrixData.patternHash, 10)}
                      </span>
                    ) : null}
                  </div>
                  {matrixData ? (
                    <>
                      <MatrixPanel
                        data={matrixData}
                        selection={selection}
                        onSelect={handleSelect}
                        highlights={highlights}
                        committedRowCount={simulationId ? loomModel.committedCount : null}
                        currentPick={simulationId ? loomModel.currentPick : null}
                        simActive={Boolean(simulationId)}
                      />
                      <CellInspector
                        data={matrixData}
                        draft={draft}
                        selection={selection}
                        state={simulationId ? loomState : null}
                      />
                    </>
                  ) : (
                    <EmptyState
                      tone="mist"
                      icon={<Grid3x3Icon />}
                      title="No interlacement matrix"
                    >
                      The pattern stage did not produce a matrix for this result. Clarify or unsupported
                      requests stop before pattern generation, and earlier failures leave no pattern artifact.
                    </EmptyState>
                  )}
                </div>
                <div className="matrix-side">
                  <CreativePreviewCard run={activeRun} />
                </div>
              </div>
            </section>

            <DraftPanels
              draft={draft}
              rows={matrixData?.rows ?? 0}
              columns={matrixData?.columns ?? 0}
              selection={selection}
              onSelect={handleSelect}
              state={simulationId ? loomState : null}
            />

            <ValidationInspector
              validation={validation}
              filters={filters}
              onFiltersChange={setFilters}
              filteredFindings={filteredFindings}
              activeFindingId={activeFindingId}
              onActivate={handleActivateFinding}
              onClearActive={handleClearActiveFinding}
              onLocateActive={activeFinding ? () => scrollToId("matrix") : undefined}
            />

            {/* LOOM & SIMULATION ---------------------------------------------- */}
            <section id="loom" className="ws-section" aria-labelledby="loom-title">
              <div className="ws-section__head">
                <div>
                  <p className="eyebrow">
                    <span className="eyebrow__index">02</span>Dobby loom
                  </p>
                  <h2 id="loom-title" className="section-title">
                    Watch the picks commit.
                  </h2>
                  <p className="section-lede section-lede--small">
                    A simplified clay loom driven only by authoritative simulation state and events. Orbit,
                    zoom and reset the camera; camera motion never advances the simulation.
                  </p>
                </div>
                <div className="ws-section__meta">
                  <StatusChip
                    tone={loomModel.fabricStatus === "complete" ? "ok" : loomModel.fabricStatus === "failed" ? "error" : "neutral"}
                    symbol={loomModel.fabricSymbol}
                    size="sm"
                  >
                    {loomModel.fabricStatus === "complete"
                      ? "Fabric verified"
                      : loomModel.fabricStatus === "failed"
                        ? "Fabric failed"
                        : loomModel.fabricStatus === "partial"
                          ? "Partial fabric"
                          : "Warp only"}
                  </StatusChip>
                  {simulationId ? <span className="meta-chip">{simulationId}</span> : null}
                </div>
              </div>

              <div className="loom-layout">
                <div className="ws-card loom-card">
                  {simulationId ? (
                    <LoomView
                      model={loomModel}
                      matrix={matrixData}
                      rows={matrixData?.rows ?? 0}
                      columns={matrixData?.columns ?? 0}
                      reducedMotion={reducedMotion}
                      runStatus={loomRunStatus}
                      connectionLabel={
                        isDemo
                          ? "Sample trace"
                          : ui.connection === "open"
                            ? "Stream live"
                            : ui.connection === "reconnecting"
                              ? "Reconnecting…"
                              : ui.connection === "connecting"
                                ? "Connecting…"
                                : "Stream offline"
                      }
                      connectionTone={
                        isDemo
                          ? "info"
                          : ui.connection === "open"
                            ? "ok"
                            : ui.connection === "reconnecting"
                              ? "warn"
                              : ui.connection === "connecting"
                                ? "info"
                                : "neutral"
                      }
                    />
                  ) : (
                    <EmptyState
                      tone="powder"
                      icon={<PlayCircle size={22} />}
                      title="No simulation to display"
                    >
                      {activeRun.simulation
                        ? "The simulation record in this result has no simulation id."
                        : "This result does not include a simulation session. The loom view appears once validation and drafting succeed and the backend creates a simulation."}
                    </EmptyState>
                  )}
                </div>

                <div className="ws-card sim-card">
                  <div className="ws-card__head">
                    <div>
                      <p className="eyebrow">Simulation</p>
                      <h2 className="card-title">Sync & controls</h2>
                    </div>
                    {!isDemo ? (
                      <span className={ui.connection === "open" ? "live-dot is-on" : "live-dot"} aria-hidden="true" />
                    ) : null}
                  </div>
                  <SimulationControls
                    ui={simUiForPanel}
                    model={loomModel}
                    mode={mode}
                    simulationId={simulationId}
                    onCommand={sendCommand}
                    onReconnect={reconnect}
                    onClearCommandError={clearCommandError}
                  />
                  {isDemo && simEvents.length > 0 ? (
                    <DemoTraceScrubber
                      events={simEvents}
                      traceIndex={safeTraceIndex}
                      onTraceChange={setTraceIndex}
                      stateAtTrace={traceStatusLabel(traceState)}
                      traceLabel={`${loomModel.phaseLabel} · pick ${loomModel.totalPicks > 0 ? loomModel.pickDisplay : "–"} / ${loomModel.totalPicks || "–"} · committed ${loomModel.committedCount}`}
                    />
                  ) : null}
                  <SimulationLog
                    events={mode === "demo" ? traceEvents : ui.events}
                    lastSeen={mode === "demo" ? simUiForPanel.lastSeen : ui.lastSeen}
                  />
                  {!isDemo && ui.connection === "open" && ui.heartbeatAt ? (
                    <p className="meta-text sim-heartbeat">
                      Last heartbeat at {new Date(ui.heartbeatAt).toLocaleTimeString()}.
                    </p>
                  ) : null}
                </div>
              </div>
            </section>

            <ArtifactInspector run={activeRun} mode={mode} onToast={showToast} />
          </>
        )}
      </div>
      <Toast toast={toast} />
    </div>
  );
}

function Grid3x3Icon() {
  return <Grid3X3 size={22} aria-hidden="true" />;
}

export { Skeleton };
