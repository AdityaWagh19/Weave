import { AnimatePresence, motion } from "motion/react";
import {
  ArrowUpRight,
  CheckCircle2,
  Feather,
  Grid3X3,
  Image as ImageIcon,
  PlayCircle,
} from "lucide-react";
import {
  memo,
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
  type CSSProperties,
  type ReactNode,
} from "react";

import {
  ApiError,
  api,
  isApiError,
  makeIdempotencyKey,
  toErrorInfo,
  type ErrorInfo,
} from "../../api";
import type { Design, DesignRun } from "../../types";
import { buildMatrixData, normalizeDraft, normalizeFinalMatrix } from "../../lib/matrix";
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
import { shortHash, usePrefersReducedMotion } from "../../lib/hooks";
import { scrollToId } from "../../lib/dom";
import {
  dedupeSortEvents,
  stateAtTraceIndex,
  type SimulationUiState,
} from "../../lib/simulation";
import { initialFromRun, useSimulation } from "../../state/useSimulation";
import { buildLoomModel } from "../loom/loomModel";
import { LoomView } from "../loom/LoomView";
import { ErrorCard, EmptyState, LoadingPanel, Skeleton, StatusChip } from "../ui";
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
import { Collapsible, Panel, Tag, WorkspaceSection } from "./WorkspacePrimitives";
import { initialPromptFromLocation, traceStatusLabel } from "./workspaceUtils";

export interface StudioPageProps {
  mode: "live" | "demo";
  designId?: string | null;
  demoKey?: string | null;
  navigate: (to: string, options?: { replace?: boolean }) => void;
}

const SECTION_IDS = ["design-spec", "matrix", "draft", "validation", "loom", "artifacts"] as const;

const NAV_ITEMS: Array<{ id: (typeof SECTION_IDS)[number]; label: string }> = [
  { id: "design-spec", label: "Summary" },
  { id: "matrix", label: "Matrix" },
  { id: "draft", label: "Draft" },
  { id: "validation", label: "Validation" },
  { id: "loom", label: "Loom" },
  { id: "artifacts", label: "Artifacts" },
];

const START_STEPS: Array<{ title: string; body: string }> = [
  {
    title: "Interpret",
    body: "Your brief is read on the server and turned into a structured design spec: structure, repeat, yarns and size. Missing details are flagged, never guessed.",
  },
  {
    title: "Specify",
    body: "The spec compiles into a precise weave program and an interlacement matrix — one row per pick, one column per end.",
  },
  {
    title: "Check",
    body: "A rule checker tests floats, symmetry, density and more, reporting exact end and pick coordinates for anything it finds.",
  },
  {
    title: "Draft & run",
    body: "Threading, tie-up and treadling are generated, then a dobby loom simulation commits each pick in a clay 3D view.",
  },
];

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

function measureStickyHeader(): number {
  if (typeof document === "undefined") return 0;
  const header = document.querySelector<HTMLElement>(".site-header");
  if (!header) return 0;
  try {
    const position = window.getComputedStyle(header).position;
    if (position === "sticky" || position === "fixed") {
      return Math.round(header.getBoundingClientRect().height);
    }
  } catch {
    /* ignore */
  }
  return 0;
}

/** Keeps the workspace section nav tucked just below a sticky site header. */
function useStickyHeaderOffset(): number {
  const [offset, setOffset] = useState(0);
  useEffect(() => {
    const update = () => {
      const next = measureStickyHeader();
      setOffset((previous) => (previous === next ? previous : next));
    };
    update();
    window.addEventListener("resize", update);
    return () => window.removeEventListener("resize", update);
  }, []);
  return offset;
}

/** Tracks which section the reader is currently looking at. */
function useActiveSection(enabled: boolean): string {
  const [active, setActive] = useState<string>(SECTION_IDS[0]);
  useEffect(() => {
    if (!enabled) {
      setActive(SECTION_IDS[0]);
      return;
    }
    let raf: number | null = null;
    const compute = () => {
      raf = null;
      const offset = measureStickyHeader() + 140;
      let current: string = SECTION_IDS[0];
      for (const id of SECTION_IDS) {
        const element = document.getElementById(id);
        if (!element) continue;
        if (element.getBoundingClientRect().top <= offset) current = id;
      }
      const doc = document.documentElement;
      if (window.innerHeight + window.scrollY >= doc.scrollHeight - 4) {
        current = SECTION_IDS[SECTION_IDS.length - 1];
      }
      setActive((previous) => (previous === current ? previous : current));
    };
    const onScroll = () => {
      if (raf == null) raf = requestAnimationFrame(compute);
    };
    compute();
    window.addEventListener("scroll", onScroll, { passive: true });
    window.addEventListener("resize", onScroll);
    return () => {
      window.removeEventListener("scroll", onScroll);
      window.removeEventListener("resize", onScroll);
      if (raf != null) cancelAnimationFrame(raf);
    };
  }, [enabled]);
  return active;
}

function WorkspaceNav({ activeId }: { activeId: string }) {
  return (
    <nav className="ws-nav" aria-label="Workspace sections">
      <div className="ws-nav__inner">
        {NAV_ITEMS.map((item) => {
          const active = activeId === item.id;
          return (
            <button
              key={item.id}
              type="button"
              className={active ? "ws-nav__link is-active" : "ws-nav__link"}
              aria-current={active ? "location" : undefined}
              onClick={() => scrollToId(item.id)}
            >
              {item.label}
            </button>
          );
        })}
      </div>
    </nav>
  );
}

function StartGuide() {
  return (
    <aside className="start-guide" aria-labelledby="start-guide-title">
      <p className="eyebrow">What happens next</p>
      <h2 id="start-guide-title" className="start-guide__title">
        From a sentence to checked cloth.
      </h2>
      <ol className="start-steps">
        {START_STEPS.map((step, index) => (
          <li key={step.title} className="start-step">
            <span className="start-step__num" aria-hidden="true">
              {String(index + 1).padStart(2, "0")}
            </span>
            <div className="start-step__body">
              <h3 className="start-step__title">{step.title}</h3>
              <p>{step.body}</p>
            </div>
          </li>
        ))}
      </ol>
      <div className="start-guide__links">
        <a href="#/demo" className="btn btn--secondary btn--sm">
          See how it works <ArrowUpRight size={14} aria-hidden="true" />
        </a>
        <a href="#/samples" className="text-link">
          Browse the sample library
        </a>
      </div>
      <p className="start-guide__note">
        The deterministic interpreter runs server-side; nothing is validated in your browser.
      </p>
    </aside>
  );
}

function StudioStart({
  composer,
  existingDesignName,
}: {
  composer: ReactNode;
  existingDesignName?: string | null;
}) {
  return (
    <div className="studio-start">
      <header className="studio-start__intro">
        <p className="eyebrow">Design workspace</p>
        <h1 id="composer-title" className="studio-start__title">
          What shall we weave?
        </h1>
        <p className="studio-start__lede">
          Describe a woven object in plain words. WEAVE turns the brief into a checked design —
          interpreted, drafted and simulated on the server — so you can inspect every crossing before
          you make it.
        </p>
      </header>
      <div className="studio-start__grid">
        <div className="studio-start__form">
          {existingDesignName ? (
            <p className="studio-start__existing" role="note">
              <Tag tone="info">Saved design</Tag>
              <span>
                “{existingDesignName}” has no woven result yet. Submit a brief below to run it.
              </span>
            </p>
          ) : null}
          {composer}
        </div>
        <StartGuide />
      </div>
    </div>
  );
}

const CreativePreviewCard = memo(function CreativePreviewCard({ run }: { run: DesignRun }) {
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
    <Panel
      as="section"
      id="preview"
      className="preview-card"
      title="Cloth preview"
      titleId="preview-title"
    >
      {!hasPreview ? (
        <EmptyState tone="mist" icon={<ImageIcon size={20} />} title="No cloth preview">
          A cloth preview is only produced after validation, drafting and simulation all succeed.
        </EmptyState>
      ) : (
        <>
          <figure className="preview-frame">
            {previewSrc ? (
              <img
                src={previewSrc}
                alt={`Deterministic cloth preview${width && height ? `, ${height} by ${width} interlacement cells` : ""}${preview?.active_colourway ? `, colourway ${preview.active_colourway}` : ""}`}
                className="preview-image"
                draggable={false}
              />
            ) : (
              <div className="preview-fallback-grid" aria-label="Preview cells unavailable as SVG">
                <p className="meta-text">
                  SVG rendering isn&apos;t included in this result; the preview cells are visible in the
                  matrix.
                </p>
              </div>
            )}
          </figure>
          <dl className="preview-facts">
            {preview?.preview_id ? (
              <div>
                <dt>Preview id</dt>
                <dd>
                  <code className="code-pill" title={preview.preview_id}>
                    {preview.preview_id}
                  </code>
                </dd>
              </div>
            ) : null}
            <div>
              <dt>Preview size</dt>
              <dd>{width && height ? `${height} picks × ${width} ends` : "not reported"}</dd>
            </div>
            <div>
              <dt>Active colourway</dt>
              <dd>{preview?.active_colourway ?? "base yarn colours"}</dd>
            </div>
            <div>
              <dt>Panels</dt>
              <dd>
                {panels.length === 0
                  ? "none"
                  : panels
                      .map((panel) =>
                        typeof panel === "object" && panel && "id" in panel
                          ? String((panel as { id?: unknown }).id)
                          : "panel",
                      )
                      .join(", ")}
              </dd>
            </div>
            <div>
              <dt>Limitations</dt>
              <dd>{limitations.length === 0 ? "none reported" : `${limitations.length} reported`}</dd>
            </div>
            {preview?.content_hash ? (
              <div>
                <dt>Preview hash</dt>
                <dd>
                  <code className="code-pill" title={preview.content_hash}>
                    {shortHash(preview.content_hash, 14)}
                  </code>
                </dd>
              </div>
            ) : null}
          </dl>
          <p className="preview-caption">
            A deterministic preview rendered by the server from the design and its preview cells. It is
            a separate view from the clay loom simulation below.
          </p>
        </>
      )}
    </Panel>
  );
});

function Toast({ toast }: { toast: { id: number; message: string } | null }) {
  return (
    <div className="toast-host" aria-live="polite" aria-atomic="true">
      <AnimatePresence>
        {toast ? (
          <motion.div
            key={toast.id}
            className="toast"
            role="status"
            initial={{ opacity: 0, y: 12 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: 8 }}
            transition={{ duration: 0.28, ease: [0.16, 1, 0.3, 1] }}
          >
            <CheckCircle2 size={16} aria-hidden="true" />
            <span>{toast.message}</span>
          </motion.div>
        ) : null}
      </AnimatePresence>
    </div>
  );
}

export function StudioPage({ mode, designId = null, demoKey = null, navigate: _navigate }: StudioPageProps) {
  const reducedMotion = usePrefersReducedMotion();

  /* ---------------- state ---------------- */
  const [design, setDesign] = useState<Design | null>(null);
  const [run, setRun] = useState<DesignRun | null>(null);
  const [prompt, setPrompt] = useState(() => (mode === "live" ? initialPromptFromLocation() : ""));
  const [submitting, setSubmitting] = useState(false);
  const [progressLabel, setProgressLabel] = useState<string | null>(null);
  const [submitError, setSubmitError] = useState<ErrorInfo | null>(null);
  const [loadingDesign, setLoadingDesign] = useState(mode === "live" && Boolean(designId));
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

  /* pick up a prompt shared via #/studio?prompt=… if the studio is already open */
  useEffect(() => {
    if (mode !== "live") return;
    const applyPromptFromHash = () => {
      const next = initialPromptFromLocation();
      if (next) setPrompt(next);
    };
    window.addEventListener("hashchange", applyPromptFromHash);
    return () => window.removeEventListener("hashchange", applyPromptFromHash);
  }, [mode]);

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
            `Sample “${demoKey ?? designId ?? "scarf"}” wasn’t found. Pick another sample from the gallery.`,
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
  const activeDesign = design;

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
      if (
        finding.span?.start &&
        !finding.coordinates.some((c) => c.x === finding.span!.start!.x && c.y === finding.span!.start!.y)
      ) {
        list.push({
          x: finding.span.start.x,
          y: finding.span.start.y,
          severity: finding.severity,
          ruleId: finding.ruleId,
          findingId: finding.id,
          active,
        });
      }
      if (
        finding.span?.end &&
        !finding.coordinates.some((c) => c.x === finding.span!.end!.x && c.y === finding.span!.end!.y)
      ) {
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
    () => normalizeFinalMatrix(activeRun?.simulation?.final_matrix) ?? ui.finalMatrix ?? null,
    [activeRun, ui.finalMatrix],
  );

  /* demo: recorded trace position → reconstructed state + event prefix */
  const safeTraceIndex =
    mode === "demo" ? Math.min(simEvents.length, Math.max(0, traceIndex)) : simEvents.length;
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
      : ui.matches ??
        (typeof activeRun?.simulation?.matches === "boolean" ? activeRun.simulation.matches : null);
  const liveFinalMatrix =
    mode === "demo"
      ? simFinalMatrix
      : ui.finalMatrix ?? normalizeFinalMatrix(activeRun?.simulation?.final_matrix);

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
    [
      matrixData,
      draft,
      loomState,
      loomEvents,
      loomRunStatus,
      liveFinalMatrix,
      loomMatches,
      atTraceEnd,
      activeRun,
    ],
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
        setProgressLabel("Starting a new design…");
        target = await api.createDesign(nameFromPrompt(text));
        setDesign(target);
      }
      setProgressLabel("Weaving on the server…");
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
  const handleLocateMatrix = useCallback(() => scrollToId("matrix"), []);

  const activeFinding =
    activeFindingId != null
      ? validation.findings.find((finding) => finding.id === activeFindingId) ?? null
      : null;

  /* ---------------- render ---------------- */
  const isDemo = mode === "demo";
  const loading = isDemo ? demoLoading : loadingDesign;
  const loadFailure = isDemo ? demoError : loadError;
  const errorInfo: ErrorInfo | null = loadError;
  const demoModeKey = demoEntry?.key ?? null;

  const stickyHeaderOffset = useStickyHeaderOffset();
  const activeSection = useActiveSection(Boolean(activeRun));
  const workspaceStyle = { "--ws-sticky-top": `${stickyHeaderOffset}px` } as CSSProperties;
  const workspaceClass = "workspace";

  const liveComposer = (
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
  );

  return (
    <div
      className={workspaceClass}
      data-testid="studio-page"
      data-mode={mode}
      style={workspaceStyle}
    >
      <div className="workspace__inner">
        {isDemo ? (
          <PromptComposer
            mode="demo"
            prompt={activeRun?.prompt ?? ""}
            onPromptChange={() => undefined}
            onSubmit={() => undefined}
            currentDemoKey={demoModeKey}
            liveHref="#/studio"
            hasRun={Boolean(activeRun)}
          />
        ) : null}

        {loading ? (
          <div className="workspace-loading" aria-busy="true">
            <LoadingPanel
              label={
                isDemo
                  ? "Loading the frozen sample…"
                  : "Loading the design and its latest result…"
              }
              lines={5}
            />
          </div>
        ) : loadFailure ? (
          isDemo ? (
            <div className="ws-panel workspace-state-panel">
              <ErrorCard
                title="This sample couldn't be loaded"
                error={{
                  code: "SAMPLE_NOT_FOUND",
                  message: demoError ?? "Unknown sample.",
                  stage: null,
                  status: null,
                  correlationId: null,
                  findings: [],
                }}
              />
              <div className="inline-actions">
                <a href="#/samples" className="btn btn--primary btn--sm">
                  Back to the sample library
                </a>
                <a href="#/studio" className="btn btn--ghost btn--sm">
                  Open the live studio
                </a>
              </div>
            </div>
          ) : (
            <div className="ws-panel workspace-state-panel">
              <ErrorCard
                title={`Could not load design ${designId ?? ""}`}
                error={
                  errorInfo ?? {
                    code: "LOAD_FAILED",
                    message: "Unknown error",
                    stage: null,
                    status: null,
                    correlationId: null,
                    findings: [],
                  }
                }
                onRetry={() => setReloadNonce((value) => value + 1)}
              />
              <div className="inline-actions">
                <a href="#/samples" className="btn btn--ghost btn--sm">
                  Explore the sample library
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
          isDemo ? (
            <div className="ws-panel workspace-state-panel">
              <EmptyState tone="mist" icon={<PlayCircle size={22} />} title="No sample result to show">
                Pick another sample from the strip above, or open the live studio to weave your own.
              </EmptyState>
            </div>
          ) : (
            <StudioStart
              existingDesignName={submitting ? null : design?.name ?? null}
              composer={liveComposer}
            />
          )
        ) : (
          <>
            <header className="run-header">
              <div className="run-header__main">
                <p className="eyebrow">
                  {isDemo ? "Sample result" : "Design result"}
                  <span className="run-header__sep" aria-hidden="true">
                    ·
                  </span>
                  <span className="run-header__id" title={activeDesign?.updated_at}>
                    {activeDesign?.id ?? activeRun.design_id ?? "—"}
                  </span>
                </p>
                <div className="run-header__title-row">
                  <h1 className="run-title">
                    {activeDesign?.name ?? nameFromPrompt(activeRun.prompt ?? "Design")}
                  </h1>
                  <StatusChip
                    tone={runBadge.tone as "ok" | "warn" | "error" | "info" | "neutral"}
                    symbol={runBadge.symbol}
                    size="md"
                  >
                    {runBadge.label}
                  </StatusChip>
                  {activeRun.version_id ? (
                    <Tag mono title={activeRun.version_id}>
                      {activeRun.version_id}
                    </Tag>
                  ) : null}
                </div>
                {activeRun.prompt ? (
                  <blockquote className="run-prompt">
                    <Feather size={15} aria-hidden="true" />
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

            {!isDemo ? (
              <Collapsible
                className="refine-brief"
                summary={
                  <>
                    <span className="refine-brief__label">Brief</span>
                    <span className="refine-brief__text">
                      Refine this brief or weave another version
                    </span>
                  </>
                }
              >
                {liveComposer}
              </Collapsible>
            ) : null}

            <RunAlerts run={activeRun} isDemo={isDemo} />
            <PipelineStrip stages={pipeline} />
            <WorkspaceNav activeId={activeSection} />

            <SpecSummary run={activeRun} />

            {/* MATRIX & PREVIEW ------------------------------------------------ */}
            <WorkspaceSection
              id="matrix"
              index="01"
              eyebrow="Interlacement"
              title="Matrix, cell by cell."
              titleId="matrix-title"
              lede="Rows are picks (weft) and columns are ends (warp). Select any cell to read its interlacement, yarn colours and draft mapping."
              meta={
                matrixData ? (
                  <>
                    <Tag mono>
                      {matrixData.rows} picks × {matrixData.columns} ends
                    </Tag>
                    <Tag mono>
                      repeat unit {matrixData.repeat.unitWeft}×{matrixData.repeat.unitWarp}
                    </Tag>
                    {matrixData.patternId ? (
                      <Tag mono title={matrixData.patternId}>
                        {matrixData.patternId}
                      </Tag>
                    ) : null}
                  </>
                ) : null
              }
            >
              <div className="matrix-layout">
                <Panel
                  as="section"
                  className="matrix-card"
                  title="2D matrix"
                  titleId="matrix-panel-title"
                  subtitle="1 = warp over weft · 0 = weft over warp. Colours follow the preview only when its cells line up with the pattern."
                  aside={
                    matrixData?.patternHash ? (
                      <Tag mono title={matrixData.patternHash}>
                        hash {shortHash(matrixData.patternHash, 10)}
                      </Tag>
                    ) : undefined
                  }
                >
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
                    <EmptyState tone="mist" icon={<Grid3x3Icon />} title="No interlacement matrix">
                      Nothing reached the pattern stage for this result. Requests that stop for
                      clarification or fall outside the supported range never produce a matrix.
                    </EmptyState>
                  )}
                </Panel>
                <div className="matrix-side">
                  <CreativePreviewCard run={activeRun} />
                </div>
              </div>
            </WorkspaceSection>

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
              onLocateActive={activeFinding ? handleLocateMatrix : undefined}
            />

            {/* LOOM & SIMULATION ---------------------------------------------- */}
            <WorkspaceSection
              id="loom"
              index="04"
              eyebrow="Dobby loom"
              title="Watch the picks commit."
              titleId="loom-title"
              lede="A simplified clay loom that follows the server's simulation state and events. Orbit, zoom and reset the camera freely — moving the camera never advances the simulation."
              meta={
                <>
                  <StatusChip
                    tone={
                      loomModel.fabricStatus === "complete"
                        ? "ok"
                        : loomModel.fabricStatus === "failed"
                          ? "error"
                          : "neutral"
                    }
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
                  {simulationId ? (
                    <Tag mono title={simulationId}>
                      {simulationId}
                    </Tag>
                  ) : null}
                </>
              }
            >
              <div className="loom-layout">
                <Panel as="div" className="loom-card">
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
                    <EmptyState tone="mist" icon={<PlayCircle size={22} />} title="No simulation to show">
                      {activeRun.simulation
                        ? "The simulation record in this result has no session id."
                        : "This result has no simulation session. One is created once validation and drafting succeed."}
                    </EmptyState>
                  )}
                </Panel>

                <Panel
                  as="section"
                  className="sim-card"
                  eyebrow="Simulation"
                  title="Controls & trace"
                  titleId="sim-panel-title"
                  aside={
                    !isDemo ? (
                      <span
                        className={ui.connection === "open" ? "live-dot is-on" : "live-dot"}
                        aria-hidden="true"
                      />
                    ) : undefined
                  }
                >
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
                      traceLabel={`${loomModel.phaseLabel} · pick ${
                        loomModel.totalPicks > 0 ? loomModel.pickDisplay : "–"
                      } / ${loomModel.totalPicks || "–"} · committed ${loomModel.committedCount}`}
                    />
                  ) : null}
                  <SimulationLog
                    events={mode === "demo" ? traceEvents : ui.events}
                    lastSeen={mode === "demo" ? simUiForPanel.lastSeen : ui.lastSeen}
                  />
                  {!isDemo && ui.connection === "open" && ui.heartbeatAt ? (
                    <p className="meta-text sim-heartbeat">
                      Last heartbeat {new Date(ui.heartbeatAt).toLocaleTimeString()}.
                    </p>
                  ) : null}
                </Panel>
              </div>
            </WorkspaceSection>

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
