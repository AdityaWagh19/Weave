import * as Tabs from "@radix-ui/react-tabs";
import { AnimatePresence, motion } from "motion/react";
import {
  ArrowRight,
  ArrowUpRight,
  CheckCircle2,
  ChevronDown,
  CircleStop,
  FastForward,
  Grid3X3,
  Image as ImageIcon,
  MoreHorizontal,
  Pause,
  Play,
  PlayCircle,
  RotateCcw,
  SkipForward,
} from "lucide-react";
import {
  memo,
  useCallback,
  useEffect,
  useId,
  useLayoutEffect,
  useMemo,
  useRef,
  useState,
  type CSSProperties,
  type ReactNode,
} from "react";

import { api, makeIdempotencyKey, toErrorInfo, type ErrorInfo } from "../../api";
import type { Design, DesignRun, SimulationCommand } from "../../types";
import { buildMatrixData, normalizeDraft, normalizeFinalMatrix } from "../../lib/matrix";
import {
  ALL_FILTERS,
  applyFindingFilters,
  normalizeValidation,
  type FindingFilters,
  type NormalizedFinding,
} from "../../lib/findings";
import { loadDemoRunByDesignId, loadDemoRunByKey } from "../../lib/demo";
import {
  SHOWCASE_DEMO_ENTRIES,
  demoEntryByDesignId,
  demoEntryByKey,
  type DemoEntry,
} from "../../lib/demoMeta";
import { designDisplayName } from "../../lib/designDisplayName";
import { classifyRunOutcome, initialResultTab, type ResultTab } from "../../lib/runOutcome";
import { usePrefersReducedMotion } from "../../lib/hooks";
import {
  dedupeSortEvents,
  stateAtTraceIndex,
  transportCapabilities,
  type SimulationUiState,
} from "../../lib/simulation";
import { initialFromRun, useSimulation } from "../../state/useSimulation";
import { buildLoomModel, type LoomVisualModel } from "../loom/loomModel";
import { LoomView } from "../loom/LoomView";
import { EmptyState, ErrorCard, LoadingPanel, Skeleton } from "../ui";
import { ExportBar } from "./ExportBar";
import { ArtifactInspector } from "./ArtifactInspector";
import { BriefDrawer } from "./BriefDrawer";
import { CellInspector } from "./CellInspector";
import { DraftPanels } from "./DraftPanels";
import { MatrixPanel, type MatrixHighlight } from "./MatrixPanel";
import { OutcomePanel } from "./OutcomePanel";
import { PromptComposer } from "./PromptComposer";
import { RunAlerts, RunErrorDetails, RunLimitsDetails } from "./RunAlerts";
import { SpecSummary } from "./SpecSummary";
import { ValidationInspector } from "./ValidationInspector";
import { DemoTraceScrubber, SimulationLog } from "./SimulationPanel";
import { Collapsible } from "./WorkspacePrimitives";
import {
  initialPromptFromLocation,
  initialStartFromLocation,
  stripStartFromLocation,
  traceStatusLabel,
} from "./workspaceUtils";

export interface StudioPageProps {
  mode: "live" | "demo";
  designId?: string | null;
  demoKey?: string | null;
  navigate: (to: string, options?: { replace?: boolean }) => void;
}

type ClothView = "loom" | "matrix" | "preview";
type ChatTone = "ok" | "warn" | "error" | "info";

interface ChatMessage {
  id: string;
  role: "user" | "weave";
  body: string;
  title?: string;
  tone?: ChatTone;
  meta?: string;
  action?: { label: string; tab: ResultTab; anchor?: string };
}

const TAB_LABELS: Record<ResultTab, string> = {
  cloth: "Cloth",
  draft: "Draft",
  checks: "Checks",
  details: "Details",
};

const CLOTH_VIEW_LABELS: Record<ClothView, string> = {
  loom: "3D loom",
  matrix: "2D pattern",
  preview: "Preview",
};

function friendlySubmitError(info: ErrorInfo): ErrorInfo {
  if (info.code === "NETWORK_ERROR") {
    return { ...info, message: "Could not reach the local WEAVE service. Start it and try again." };
  }
  if (info.code === "TIMEOUT") {
    return { ...info, message: "The local WEAVE service did not respond in time. Try again." };
  }
  return info;
}

function friendlyLoadError(info: ErrorInfo): ErrorInfo {
  if (info.code === "NETWORK_ERROR" || info.code === "TIMEOUT") {
    return { ...info, message: "Could not reach the local WEAVE service. Start it and try again." };
  }
  return { ...info, message: "Could not load this design. Try again in a moment." };
}

function summarizeRun(run: DesignRun, saved: boolean): Omit<ChatMessage, "id" | "role"> {
  const info = classifyRunOutcome(run);
  const matrix = buildMatrixData(run);
  const draft = normalizeDraft(run, matrix);
  const findings = info.findingCount;
  const meta = saved ? "Sample" : undefined;

  if (info.outcome === "needs-detail") {
    return {
      tone: "warn",
      title: "I need one more detail",
      body: "Nothing was guessed and no pattern was made. Add the missing detail to your brief and weave it again.",
      meta,
    };
  }
  if (info.outcome === "unsupported") {
    return {
      tone: "warn",
      title: "That is outside what I can weave yet",
      body: "Nothing was replaced. This release supports plain, twill, basket, satin, diamond and herringbone.",
      meta,
    };
  }
  if (info.outcome === "invalid") {
    return {
      tone: "error",
      title: "A check stopped this design",
      body: matrix
        ? `${findings || "Some"} finding${findings === 1 ? "" : "s"} on the ${matrix.rows} × ${matrix.columns} grid. No draft or simulation was made.`
        : "The run stopped before a pattern was made. Open Checks for the details.",
      meta,
      action: { label: "See what failed", tab: "checks" },
    };
  }
  if (info.outcome === "error") {
    return {
      tone: "error",
      title: "This design didn't finish",
      body: "No pattern was made. Try again, or start a new brief.",
      meta,
    };
  }
  if (!matrix) {
    return {
      tone: "warn",
      title: "No pattern was made",
      body: "The run finished without a 2D pattern. Open Details to see what was recorded.",
      meta,
      action: { label: "Open details", tab: "details" },
    };
  }

  const parts: string[] = [`${matrix.rows} picks across ${matrix.columns} ends.`];
  if (draft.present) parts.push(`${draft.shaftCount} shafts and ${draft.treadleCount} treadles.`);
  parts.push(
    findings > 0 ? `${findings} finding${findings === 1 ? "" : "s"} to review.` : "No blocking findings.",
  );
  if (run.simulation) parts.push("Draft and simulation are ready.");
  return {
    tone: findings > 0 ? "warn" : "ok",
    title: "Pattern ready",
    body: parts.join(" "),
    meta,
    action: { label: "Open cloth", tab: "cloth" },
  };
}

function threadFromRun(run: DesignRun, saved: boolean): ChatMessage[] {
  const list: ChatMessage[] = [];
  if (run.prompt?.trim()) {
    list.push({ id: "brief-0", role: "user", body: run.prompt.trim() });
  }
  list.push({ id: "reply-0", role: "weave", ...summarizeRun(run, saved) });
  return list;
}

/* -------------------------------------------------------------------------- */
/* Start screen                                                               */
/* -------------------------------------------------------------------------- */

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
        <h1 id="composer-title" className="studio-start__title">
          What shall we weave?
        </h1>
        <p className="studio-start__lede">
          Describe what you want to weave in plain words. Add the details you know and WEAVE will
          ask about the rest.
        </p>
      </header>
      <div className="studio-start__form">
        {existingDesignName ? (
          <p className="studio-start__existing" role="note">
            “{existingDesignName}” has no run yet. Send a brief below to weave it.
          </p>
        ) : null}
        {composer}
      </div>
      <nav className="studio-start__links" aria-label="Studio shortcuts">
        <a href="#/samples" className="text-link">
          Browse samples
        </a>
        <a href="#/designs" className="text-link">
          Saved designs
        </a>
      </nav>
    </div>
  );
}

/* -------------------------------------------------------------------------- */
/* Preview + live controls                                                    */
/* -------------------------------------------------------------------------- */

function ClothPreview({ run }: { run: DesignRun }) {
  const svg = run.preview_svg;
  const preview = run.preview;
  const src = useMemo(
    () => (svg ? `data:image/svg+xml;charset=utf-8,${encodeURIComponent(svg)}` : null),
    [svg],
  );
  if (!src) {
    return (
      <EmptyState tone="mist" icon={<ImageIcon size={20} />} title="No cloth preview yet">
        A preview is made after checks, drafting and simulation all finish.
      </EmptyState>
    );
  }
  const width = preview?.width ?? 0;
  const height = preview?.height ?? 0;
  return (
    <figure className="cloth-preview">
      <img
        src={src}
        alt={`Cloth preview${width && height ? `, ${height} by ${width} cells` : ""}${preview?.active_colourway ? `, colorway ${preview.active_colourway}` : ""}`}
        className="cloth-preview__image"
        draggable={false}
      />
      <figcaption className="cloth-preview__caption">
        {width && height ? `${height} × ${width} cells` : "Cloth preview"}
        {preview?.active_colourway ? ` · ${preview.active_colourway}` : ""}
      </figcaption>
    </figure>
  );
}

function LiveSimControls({
  ui,
  model,
  simulationId,
  onCommand,
  onReconnect,
  onClearCommandError,
}: {
  ui: SimulationUiState;
  model: LoomVisualModel;
  simulationId: string | null;
  onCommand: (command: SimulationCommand, count?: number) => void | Promise<boolean>;
  onReconnect: () => void;
  onClearCommandError: () => void;
}) {
  const countId = useId();
  const moreRootRef = useRef<HTMLDivElement>(null);
  const moreButtonRef = useRef<HTMLButtonElement>(null);
  const moreMenuRef = useRef<HTMLDivElement>(null);
  const [count, setCount] = useState(4);
  const [moreOpen, setMoreOpen] = useState(false);
  const [morePlacement, setMorePlacement] = useState<"bottom" | "top">("bottom");
  const busy = ui.busyCommand;
  const baseDisabled = !simulationId || busy != null;
  const effectiveStatus =
    ui.runStatus ?? model.runStatus ?? (model.phase === "idle" ? "created" : model.phase);
  const caps = transportCapabilities(effectiveStatus, ui.state);
  const primary = caps.primary;
  const primaryLabel =
    primary === "replay" ? "Replay" : primary === "resume" ? "Resume" : primary === "pause" ? "Pause" : "Run";
  const primaryBusy =
    primary === "replay" ? busy === "reset" || busy === "run" : busy === primary;
  const primaryAriaLabel =
    primary === "replay"
      ? "Replay simulation"
      : primary === "resume"
        ? "Resume simulation"
        : primary === "pause"
          ? "Pause simulation"
          : "Run simulation";
  const primaryDisabled =
    baseDisabled ||
    (primary === "replay"
      ? !caps.canReset
      : primary === "run"
        ? !caps.canRun
        : primary === "pause"
          ? !caps.canPause
          : !caps.canResume);

  useEffect(() => {
    if (!moreOpen) return undefined;
    const onPointerDown = (event: PointerEvent) => {
      if (moreRootRef.current && !moreRootRef.current.contains(event.target as Node)) {
        setMoreOpen(false);
      }
    };
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        setMoreOpen(false);
        moreButtonRef.current?.focus();
      }
    };
    document.addEventListener("pointerdown", onPointerDown);
    document.addEventListener("keydown", onKeyDown);
    return () => {
      document.removeEventListener("pointerdown", onPointerDown);
      document.removeEventListener("keydown", onKeyDown);
    };
  }, [moreOpen]);

  useLayoutEffect(() => {
    if (!moreOpen) return undefined;
    const place = () => {
      const button = moreButtonRef.current;
      const menu = moreMenuRef.current;
      if (!button || !menu) return;
      const rect = button.getBoundingClientRect();
      const menuHeight = menu.getBoundingClientRect().height || 104;
      const spaceBelow = window.innerHeight - rect.bottom;
      const spaceAbove = rect.top;
      setMorePlacement(spaceBelow < menuHeight + 12 && spaceAbove > spaceBelow ? "top" : "bottom");
    };
    place();
    window.addEventListener("resize", place);
    window.addEventListener("scroll", place, true);
    return () => {
      window.removeEventListener("resize", place);
      window.removeEventListener("scroll", place, true);
    };
  }, [moreOpen]);

  const fire = (command: SimulationCommand, withCount?: number) => {
    if (baseDisabled) return;
    setMoreOpen(false);
    void onCommand(command, withCount);
  };

  const handlePrimary = async () => {
    if (primaryDisabled) return;
    if (primary === "replay") {
      const ok = await onCommand("reset");
      if (ok !== false) await onCommand("run");
    } else if (primary === "resume") {
      // The backend has no background worker: resuming must also run the
      // remaining picks, otherwise the session would sit mid-run forever.
      const ok = await onCommand("resume");
      if (ok !== false) await onCommand("run");
    } else {
      void onCommand(primary);
    }
  };

  const connectionNotice =
    ui.connection === "reconnecting"
      ? `Reconnecting (try ${ui.reconnectAttempt})`
      : ui.connection === "connecting"
        ? "Connecting"
        : ui.connection === "closed" || ui.connection === "error"
          ? "Connection lost"
          : null;

  if (!simulationId) {
    return <p className="cloth-bar__note">No simulation session for this design.</p>;
  }

  return (
    <div className="sim-mini" data-testid="simulation-controls">
      <div className="sim-mini__buttons" role="group" aria-label="Simulation commands">
        <button
          type="button"
          className="sim-mini__btn sim-mini__btn--primary"
          disabled={primaryDisabled}
          onClick={() => void handlePrimary()}
          aria-label={primaryAriaLabel}
        >
          {primaryBusy ? (
            <span className="spinner" aria-hidden="true" />
          ) : primary === "replay" ? (
            <RotateCcw size={13} aria-hidden="true" />
          ) : primary === "resume" ? (
            <PlayCircle size={13} aria-hidden="true" />
          ) : primary === "pause" ? (
            <Pause size={13} aria-hidden="true" />
          ) : (
            <Play size={13} aria-hidden="true" />
          )}
          {primaryLabel}
        </button>
        <button
          type="button"
          className="sim-mini__btn"
          disabled={baseDisabled || !caps.canStep}
          onClick={() => fire("step")}
          aria-label="Step one pick"
        >
          {busy === "step" ? <span className="spinner" aria-hidden="true" /> : <SkipForward size={13} aria-hidden="true" />}
          Step
        </button>
        <button
          type="button"
          className="sim-mini__btn"
          disabled={baseDisabled || !caps.canReset}
          onClick={() => fire("reset")}
          aria-label="Reset simulation"
        >
          {busy === "reset" ? <span className="spinner" aria-hidden="true" /> : <RotateCcw size={13} aria-hidden="true" />}
          Reset
        </button>
        <div className="transport-more" ref={moreRootRef}>
          <button
            ref={moreButtonRef}
            type="button"
            className="sim-mini__btn transport-more__summary"
            aria-expanded={moreOpen}
            aria-haspopup="true"
            disabled={baseDisabled}
            onClick={() => setMoreOpen((value) => !value)}
          >
            <MoreHorizontal size={14} aria-hidden="true" />
            More
            <ChevronDown size={12} aria-hidden="true" className="transport-more__chevron" />
          </button>
          {moreOpen ? (
            <div
              ref={moreMenuRef}
              className="transport-more__menu"
              data-placement={morePlacement}
              role="group"
              aria-label="More simulation controls"
            >
              <div className="sim-mini__ff">
                <label htmlFor={countId} className="sr-only">
                  Picks to fast-forward
                </label>
                <input
                  id={countId}
                  type="number"
                  className="sim-mini__count"
                  min={1}
                  max={100}
                  step={1}
                  value={count}
                  onChange={(event) => {
                    const next = Number(event.target.value);
                    setCount(Number.isFinite(next) ? Math.min(100, Math.max(1, Math.trunc(next))) : 1);
                  }}
                  disabled={baseDisabled || !caps.canForward}
                />
                <button
                  type="button"
                  className="sim-mini__btn"
                  disabled={baseDisabled || !caps.canForward}
                  onClick={() => fire("fast_forward", count)}
                  aria-label={`Fast-forward up to ${count} picks`}
                >
                  {busy === "fast_forward" ? (
                    <span className="spinner" aria-hidden="true" />
                  ) : (
                    <FastForward size={13} aria-hidden="true" />
                  )}
                  Forward
                </button>
              </div>
              {caps.running ? (
                <button
                  type="button"
                  className="sim-mini__btn"
                  disabled={baseDisabled || !caps.canRun}
                  onClick={() => fire("run")}
                  aria-label="Run simulation to end"
                >
                  {busy === "run" ? (
                    <span className="spinner" aria-hidden="true" />
                  ) : (
                    <Play size={13} aria-hidden="true" />
                  )}
                  Run to end
                </button>
              ) : null}
              <button
                type="button"
                className="sim-mini__btn"
                disabled={baseDisabled || !caps.canStop}
                onClick={() => fire("stop")}
                aria-label="Stop simulation"
              >
                {busy === "stop" ? <span className="spinner" aria-hidden="true" /> : <CircleStop size={13} aria-hidden="true" />}
                Stop
              </button>
            </div>
          ) : null}
        </div>
      </div>
      {ui.commandError ? (
        <p className="sim-mini__notice sim-mini__notice--error" role="alert">
          <span>{ui.commandError.message}</span>
          <button type="button" className="link-btn" onClick={onClearCommandError}>
            Dismiss
          </button>
        </p>
      ) : null}
      {connectionNotice ? (
        <p className="sim-mini__notice" role="status">
          <span>{connectionNotice}</span>
          {ui.connection !== "connecting" ? (
            <button type="button" className="link-btn" onClick={onReconnect}>
              Reconnect
            </button>
          ) : null}
        </p>
      ) : null}
    </div>
  );
}

/* -------------------------------------------------------------------------- */
/* Brief thread + toast                                                       */
/* -------------------------------------------------------------------------- */

const ChatThread = memo(function ChatThread({
  messages,
  onAction,
  scrollRef,
}: {
  messages: ChatMessage[];
  onAction: (action: NonNullable<ChatMessage["action"]>) => void;
  scrollRef: React.RefObject<HTMLDivElement | null>;
}) {
  return (
    <div className="studio-thread" ref={scrollRef}>
      <ol className="chat-list" aria-label="Brief thread">
        {messages.map((message) =>
          message.role === "user" ? (
            <li key={message.id} className="chat-msg chat-msg--user">
              <span className="chat-msg__author">You</span>
              <p>{message.body}</p>
            </li>
          ) : (
            <li key={message.id} className={`chat-msg chat-msg--weave is-${message.tone ?? "info"}`}>
              <div className="chat-msg__head">
                <img className="chat-msg__mark" src="/brand/weave-mark.png" alt="" width={18} height={18} />
                <span className="chat-msg__name">WEAVE</span>
                {message.meta ? <span className="chat-msg__meta">{message.meta}</span> : null}
              </div>
              {message.title ? <p className="chat-msg__title">{message.title}</p> : null}
              <p className="chat-msg__body">{message.body}</p>
              {message.action ? (
                <button
                  type="button"
                  className="chat-msg__action"
                  onClick={() => onAction(message.action!)}
                >
                  {message.action.label}
                  <ArrowRight size={13} aria-hidden="true" />
                </button>
              ) : null}
            </li>
          ),
        )}
      </ol>
    </div>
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
            transition={{ duration: 0.26, ease: [0.16, 1, 0.3, 1] }}
          >
            <CheckCircle2 size={16} aria-hidden="true" />
            <span>{toast.message}</span>
          </motion.div>
        ) : null}
      </AnimatePresence>
    </div>
  );
}

/* -------------------------------------------------------------------------- */
/* Studio page                                                                */
/* -------------------------------------------------------------------------- */

export function StudioPage({
  mode,
  designId = null,
  demoKey = null,
  navigate,
}: StudioPageProps) {
  const reducedMotion = usePrefersReducedMotion();
  const stageRef = useRef<HTMLDivElement>(null);
  const threadRef = useRef<HTMLDivElement>(null);
  const messageSeq = useRef(0);
  const submittingRef = useRef(false);
  const autoStartRef = useRef(false);
  const lastAttemptRef = useRef<{ text: string; idempotencyKey: string } | null>(null);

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
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [drawerOpen, setDrawerOpen] = useState(false);

  const [activeTab, setActiveTab] = useState<ResultTab>("cloth");
  const [clothView, setClothView] = useState<ClothView>("loom");
  const [selection, setSelection] = useState<{ x: number; y: number } | null>(null);
  const [filters, setFilters] = useState<FindingFilters>({ ...ALL_FILTERS });
  const [activeFindingId, setActiveFindingId] = useState<string | null>(null);
  const [traceIndex, setTraceIndex] = useState(0);
  const [tracePlaying, setTracePlaying] = useState(false);
  const [toast, setToast] = useState<{ id: number; message: string } | null>(null);
  const toastTimer = useRef<ReturnType<typeof setTimeout> | null>(null);

  const nextMessageId = useCallback((prefix: string) => {
    messageSeq.current += 1;
    return `${prefix}-${messageSeq.current}`;
  }, []);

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
      setLoadError(null);
      setLoadingDesign(false);
      setMessages([]);
      return;
    }
    let cancelled = false;
    setLoadingDesign(true);
    setLoadError(null);
    api
      .getDesign(designId)
      .then((doc) => {
        if (cancelled) return;
        setDesign(doc.design ?? { id: designId, name: "Untitled design" });
        setRun(doc.run);
        setPrompt(doc.run?.prompt ?? "");
        setSubmitError(null);
        setMessages(doc.run ? threadFromRun(doc.run, false) : []);
      })
      .catch((error) => {
        if (cancelled) return;
        setLoadError(toErrorInfo(error));
        setDesign(null);
        setRun(null);
        setMessages([]);
      })
      .finally(() => {
        if (!cancelled) setLoadingDesign(false);
      });
    return () => {
      cancelled = true;
    };
  }, [mode, designId, reloadNonce]);

  /* ---------------- demo: load sample ---------------- */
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
    setTracePlaying(false);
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
            `Sample “${demoKey ?? designId ?? "scarf"}” was not found. Pick another one from the samples page.`,
          );
          setDemoRun(null);
          setDesign(null);
          setMessages([]);
          return;
        }
        setDemoRun(result.run);
        setDesign(result.design);
        setPrompt(result.run.prompt ?? "");
        setMessages(threadFromRun(result.run, true));
        const events = Array.isArray(result.run.simulation?.events) ? result.run.simulation!.events! : [];
        setTraceIndex(events.length);
      })
      .catch((error) => {
        if (cancelled) return;
        setDemoError(
          `Could not load this sample: ${error instanceof Error ? error.message : "unknown error"}`,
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

  /* ---------------- live: submit ---------------- */
  const submitLive = useCallback(
    async (
      promptOverride?: string,
      options?: { idempotencyKey?: string; retry?: boolean },
    ): Promise<boolean> => {
      const text = (promptOverride ?? prompt).trim();
      if (text.length < 3 || submittingRef.current) return false;
      submittingRef.current = true;
      setSubmitting(true);
      setSubmitError(null);
      setProgressLabel("Starting…");
      const idempotencyKey = options?.idempotencyKey ?? makeIdempotencyKey();
      lastAttemptRef.current = { text, idempotencyKey };
      if (!options?.retry) {
        setMessages((list) => [...list, { id: nextMessageId("u"), role: "user", body: text }]);
      }

      let target = design;
      try {
        if (!target) {
          setProgressLabel("Creating the design…");
          target = await api.createDesign(designDisplayName({ prompt: text }));
          setDesign(target);
        }
        setProgressLabel("Weaving…");
        const result = await api.submitDesignRequest(target.id, {
          prompt: text,
          idempotency_key: idempotencyKey,
        });
        setRun(result);
        setDesign((previous) => previous ?? target);
        setSubmitError(null);
        setMessages((list) => [
          ...list,
          { id: nextMessageId("w"), role: "weave", ...summarizeRun(result, false) },
        ]);
        if (!designId) navigate(`/studio/${encodeURIComponent(target.id)}`, { replace: true });
        return true;
      } catch (error) {
        const info = friendlySubmitError(toErrorInfo(error));
        setSubmitError(info);
        setMessages((list) => [
          ...list,
          {
            id: nextMessageId("w"),
            role: "weave",
            tone: "error",
            title: "That request did not finish",
            body: info.message || "The request could not be completed. Try again.",
            meta: "WEAVE",
          },
        ]);
        return false;
      } finally {
        submittingRef.current = false;
        setSubmitting(false);
        setProgressLabel(null);
      }
    },
    [prompt, design, designId, nextMessageId, navigate],
  );

  const retrySubmit = useCallback(() => {
    const last = lastAttemptRef.current;
    if (!last) return;
    void submitLive(last.text, { idempotencyKey: last.idempotencyKey, retry: true });
  }, [submitLive]);

  const handleSubmit = useCallback(
    (override?: string) => {
      void submitLive(override);
    },
    [submitLive],
  );

  const handlePromptChange = useCallback((value: string) => {
    setPrompt(value);
    if (submitError) setSubmitError(null);
  }, [submitError]);

  /* ---------------- live: auto-start from `start=1` ---------------- */
  const maybeAutoStart = useCallback(() => {
    if (mode !== "live" || designId) return;
    if (!initialStartFromLocation()) return;
    if (autoStartRef.current) return;
    autoStartRef.current = true;
    const nextPrompt = initialPromptFromLocation().trim();
    stripStartFromLocation();
    if (nextPrompt.length < 3) {
      autoStartRef.current = false;
      return;
    }
    setPrompt(nextPrompt);
    const idempotencyKey = makeIdempotencyKey();
    void submitLive(nextPrompt, { idempotencyKey }).finally(() => {
      autoStartRef.current = false;
    });
  }, [mode, designId, submitLive]);

  useEffect(() => {
    if (mode !== "live") return;
    maybeAutoStart();
    const applyLocation = () => {
      if (designId) return;
      if (initialStartFromLocation()) {
        maybeAutoStart();
        return;
      }
      const next = initialPromptFromLocation();
      if (next) setPrompt(next);
    };
    window.addEventListener("hashchange", applyLocation);
    return () => window.removeEventListener("hashchange", applyLocation);
  }, [mode, designId, maybeAutoStart]);

  /* reset local view state whenever the shown result changes */
  useEffect(() => {
    setSelection(null);
    setFilters({ ...ALL_FILTERS });
    setActiveFindingId(null);
    setTracePlaying(false);
    if (!activeRun) {
      setActiveTab("cloth");
      setClothView("loom");
      return;
    }
    const info = classifyRunOutcome(activeRun);
    setActiveTab(initialResultTab(info));
    setClothView(!activeRun.simulation && activeRun.pattern ? "matrix" : "loom");
  }, [activeRun]);

  useEffect(() => {
    const el = threadRef.current;
    if (el) el.scrollTop = el.scrollHeight;
  }, [messages.length, submitting, drawerOpen]);

  /* ---------------- derived artifacts ---------------- */
  const outcomeInfo = useMemo(() => classifyRunOutcome(activeRun), [activeRun]);
  const matrixData = useMemo(() => (activeRun ? buildMatrixData(activeRun) : null), [activeRun]);
  const draft = useMemo(() => normalizeDraft(activeRun ?? {}, matrixData), [activeRun, matrixData]);
  const validation = useMemo(() => normalizeValidation(activeRun?.validation), [activeRun]);
  const filteredFindings = useMemo(
    () => applyFindingFilters(validation.findings, filters),
    [validation, filters],
  );
  const findingCount = Math.max(validation.findings.length, outcomeInfo.findingCount);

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

  /* demo: trace position -> reconstructed state + event prefix */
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

  useEffect(() => {
    if (mode !== "demo" || !tracePlaying) return undefined;
    if (safeTraceIndex >= simEvents.length) {
      setTracePlaying(false);
      return undefined;
    }
    const timer = window.setTimeout(() => {
      setTraceIndex((index) => Math.min(simEvents.length, index + 1));
    }, 620);
    return () => window.clearTimeout(timer);
  }, [mode, tracePlaying, safeTraceIndex, simEvents.length]);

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
      : ui.matches;
  const liveFinalMatrix = mode === "demo" ? simFinalMatrix : ui.finalMatrix;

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

  /* ---------------- navigation inside the workbench ---------------- */
  const scrollStageTo = useCallback(
    (targetId: string) => {
      const behavior: ScrollBehavior = reducedMotion ? "auto" : "smooth";
      const target = document.getElementById(targetId);
      if (target) {
        target.scrollIntoView({ behavior, block: "start" });
        return;
      }
      stageRef.current?.scrollTo({ top: 0, behavior });
    },
    [reducedMotion],
  );

  const scrollStageTop = useCallback(() => {
    stageRef.current?.scrollTo({ top: 0, behavior: "auto" });
  }, []);

  const handleTabChange = useCallback(
    (value: string) => {
      setActiveTab(value as ResultTab);
      scrollStageTop();
    },
    [scrollStageTop],
  );

  const handleChatAction = useCallback(
    (action: NonNullable<ChatMessage["action"]>) => {
      setActiveTab(action.tab);
      setDrawerOpen(false);
      if (action.tab === "cloth") {
        setClothView("loom");
        window.requestAnimationFrame(() => {
          window.requestAnimationFrame(() => scrollStageTo("loom"));
        });
      } else {
        window.requestAnimationFrame(scrollStageTop);
      }
    },
    [scrollStageTo, scrollStageTop],
  );

  const handleSelect = useCallback((coord: { x: number; y: number }) => setSelection(coord), []);

  const handleActivateFinding = useCallback(
    (finding: NormalizedFinding) => {
      setActiveFindingId(finding.id);
      const first = finding.coordinates[0] ?? finding.span?.start ?? null;
      if (first) setSelection({ x: first.x, y: first.y });
      setActiveTab("cloth");
      setClothView("matrix");
      window.requestAnimationFrame(() => {
        window.requestAnimationFrame(() => scrollStageTo("loom"));
      });
    },
    [scrollStageTo],
  );

  const handleClearActiveFinding = useCallback(() => setActiveFindingId(null), []);
  const handleLocateMatrix = useCallback(() => {
    setActiveTab("cloth");
    setClothView("matrix");
    window.requestAnimationFrame(() => {
      window.requestAnimationFrame(() => scrollStageTo("loom"));
    });
  }, [scrollStageTo]);

  const activeFinding =
    activeFindingId != null
      ? validation.findings.find((finding) => finding.id === activeFindingId) ?? null
      : null;

  const retryRun = useCallback(() => {
    if (mode !== "live") return;
    if (designId) setReloadNonce((value) => value + 1);
    else retrySubmit();
  }, [mode, designId, retrySubmit]);

  const handleDrawerSubmit = useCallback(
    async (override?: string) => {
      const ok = await submitLive(override);
      if (ok) setDrawerOpen(false);
    },
    [submitLive],
  );

  /* ---------------- render ---------------- */
  const isDemo = mode === "demo";
  const loading = isDemo ? demoLoading : loadingDesign;
  const loadFailure = isDemo ? demoError : loadError;
  const errorInfo: ErrorInfo | null = loadError;
  const demoModeKey = demoEntry?.key ?? null;
  const pickerEntries = useMemo(() => {
    if (!demoEntry || SHOWCASE_DEMO_ENTRIES.some((entry) => entry.key === demoEntry.key)) {
      return SHOWCASE_DEMO_ENTRIES;
    }
    return [...SHOWCASE_DEMO_ENTRIES, demoEntry];
  }, [demoEntry]);

  const displayName = activeRun
    ? isDemo
      ? demoEntry?.name ??
        designDisplayName({ name: design?.name, fallback: "Sample" })
      : typeof activeRun.display_name === "string" && activeRun.display_name.trim()
        ? activeRun.display_name.trim()
        : designDisplayName({
            prompt: activeRun.prompt ?? design?.name,
            designSpec: activeRun.design_spec,
            status: activeRun.status,
            fallback: "Untitled design",
          })
    : design
      ? design.display_name ?? designDisplayName({ name: design.name })
      : "New design";

  const liveComposer = (
    <PromptComposer
      prompt={prompt}
      onPromptChange={handlePromptChange}
      onSubmit={(override) => void handleDrawerSubmit(override)}
      submitting={submitting}
      progressLabel={progressLabel}
      error={submitError}
      onRetry={retrySubmit}
      compact
    />
  );

  const liveStartComposer = (
    <PromptComposer
      prompt={prompt}
      onPromptChange={handlePromptChange}
      onSubmit={handleSubmit}
      submitting={submitting}
      progressLabel={progressLabel}
      error={submitError}
      onRetry={retrySubmit}
    />
  );

  const workspaceStyle = { "--ws-sticky-top": "0px" } as CSSProperties;
  const showTabs =
    Boolean(activeRun) &&
    !outcomeInfo.isOutcomePanel &&
    !(outcomeInfo.outcome === "error" && !matrixData);
  const showExport = Boolean(activeRun) && outcomeInfo.outcome === "complete";
  const tabs: ResultTab[] = ["cloth", "draft", ...(outcomeInfo.showChecksTab ? (["checks"] as ResultTab[]) : []), "details"];
  const resolvedTab: ResultTab = tabs.includes(activeTab) ? activeTab : "cloth";
  const checkStatus =
    activeRun && !outcomeInfo.isOutcomePanel && outcomeInfo.outcome !== "error" ? (
      outcomeInfo.hasFindings ? (
        <button
          type="button"
          className="check-status check-status--findings"
          onClick={() => handleTabChange("checks")}
        >
          {findingCount} {findingCount === 1 ? "finding" : "findings"}
        </button>
      ) : (
        <span className="check-status check-status--ok">
          <CheckCircle2 size={14} aria-hidden="true" />
          All checks passed
        </span>
      )
    ) : null;
  const ownBriefHref =
    activeRun?.prompt?.trim()
      ? `#/studio?prompt=${encodeURIComponent(activeRun.prompt.trim())}`
      : "#/studio";
  const runHeader = activeRun ? (
    <header className="studio-run-header">
      <div className="studio-run-heading">
        <h1 className="studio-run-title">{displayName}</h1>
        {checkStatus}
      </div>
      <div className="studio-run-actions">
        {!outcomeInfo.isOutcomePanel ? (
          <button
            type="button"
            className="btn btn--secondary btn--sm"
            onClick={() => setDrawerOpen(true)}
            data-testid="brief-toggle"
          >
            {isDemo ? "Brief" : "Edit brief"}
          </button>
        ) : null}
        {showExport ? (
          <ExportBar
            designId={design?.id ?? activeRun.design_id ?? null}
            mode={mode}
            run={activeRun}
            matrix={matrixData}
            onToast={showToast}
          />
        ) : null}
      </div>
    </header>
  ) : null;
  const runAlertsNode =
    activeRun && !outcomeInfo.isOutcomePanel ? (
      <RunAlerts run={activeRun} onRetry={retryRun} />
    ) : null;

  return (
    <div
      className={activeRun ? "workspace workspace--studio" : "workspace"}
      data-testid="studio-page"
      data-mode={mode}
      style={workspaceStyle}
    >
      <div className="workspace__inner">
        {loading ? (
          <div className="workspace-loading" aria-busy="true">
            <LoadingPanel
              label={isDemo ? "Opening the sample…" : "Loading the design and its latest result…"}
              lines={5}
            />
          </div>
        ) : loadFailure ? (
          isDemo ? (
            <div className="ws-panel workspace-state-panel">
              <ErrorCard
                title="This sample could not be loaded"
                error={{
                  code: "SAMPLE_NOT_FOUND",
                  message: "This sample could not be loaded. Go back to samples and try again.",
                  stage: null,
                  status: null,
                  correlationId: null,
                  findings: [],
                }}
                showMeta={false}
              />
              <div className="inline-actions">
                <a href="#/samples" className="btn btn--primary btn--sm">
                  Back to samples
                </a>
                <a href="#/studio" className="btn btn--ghost btn--sm">
                  Open the studio
                </a>
              </div>
            </div>
          ) : (
            <div className="ws-panel workspace-state-panel">
              <ErrorCard
                title="Could not load this design"
                error={friendlyLoadError(
                  errorInfo ?? {
                    code: "LOAD_FAILED",
                    message: "Unknown error",
                    stage: null,
                    status: null,
                    correlationId: null,
                    findings: [],
                  },
                )}
                onRetry={() => setReloadNonce((value) => value + 1)}
                showMeta={false}
              />
              <div className="inline-actions">
                <a href="#/samples" className="btn btn--ghost btn--sm">
                  Browse samples
                </a>
                <a href="#/studio" className="btn btn--ghost btn--sm">
                  Start a new design
                </a>
              </div>
            </div>
          )
        ) : !activeRun ? (
          isDemo ? (
            <div className="ws-panel workspace-state-panel">
              <EmptyState tone="mist" icon={<PlayCircle size={22} />} title="No sample result to show">
                Pick another sample from the list, or open the studio to weave your own.
              </EmptyState>
            </div>
          ) : (
            <StudioStart
              existingDesignName={submitting ? null : design ? displayName : null}
              composer={liveStartComposer}
            />
          )
        ) : (
          <div className={`studio-shell${isDemo ? " studio-shell--demo" : ""}`}>
            <header className="studio-topbar">
              {isDemo ? (
                <>
                  <div className="studio-topbar__left">
                    <a href="#/samples" className="studio-topbar__crumb">
                      Samples
                    </a>
                    <span className="studio-topbar__sep" aria-hidden="true">
                      /
                    </span>
                    <label htmlFor="studio-sample-picker" className="sr-only">
                      Sample
                    </label>
                    <select
                      id="studio-sample-picker"
                      className="select select--sm studio-topbar__picker"
                      value={demoModeKey ?? SHOWCASE_DEMO_ENTRIES[0].key}
                      onChange={(event) => {
                        window.location.hash = `#/demo/${event.target.value}`;
                      }}
                    >
                      {pickerEntries.map((entry) => (
                        <option key={entry.key} value={entry.key}>
                          {entry.name}
                        </option>
                      ))}
                    </select>
                  </div>
                  <a href="#/studio" className="btn btn--primary btn--sm">
                    Weave your own
                  </a>
                </>
              ) : (
                <>
                  <div className="studio-topbar__left">
                    <span className="studio-topbar__crumb">Studio</span>
                    <span className="studio-topbar__sep" aria-hidden="true">
                      /
                    </span>
                    <span className="studio-topbar__name">{displayName}</span>
                  </div>
                  <nav className="studio-topbar__links" aria-label="Studio shortcuts">
                    <a href="#/designs" className="text-link">
                      Saved designs
                    </a>
                    <a href="#/studio" className="btn btn--secondary btn--sm">
                      New brief
                    </a>
                  </nav>
                </>
              )}
            </header>

            {outcomeInfo.isOutcomePanel || !showTabs ? (
              <div className="studio-layout studio-layout--solo">
                <aside className="studio-sidebar" aria-label="Studio controls">
                  {runHeader}
                  {runAlertsNode}
                </aside>
                <section
                  className="studio-stage"
                  ref={stageRef}
                  aria-label="Cloth workbench"
                  data-tab={resolvedTab}
                  data-view={clothView}
                >
                  {outcomeInfo.isOutcomePanel ? (
                    <OutcomePanel
                      run={activeRun}
                      mode={mode}
                      onRevise={() => setDrawerOpen(true)}
                    />
                  ) : null}
                </section>
              </div>
            ) : (
              <Tabs.Root
                value={resolvedTab}
                onValueChange={handleTabChange}
                className="tabs studio-tabs studio-layout"
              >
                <aside className="studio-sidebar" aria-label="Studio controls">
                  {runHeader}
                  {runAlertsNode}
                  <Tabs.List className="tabs__list studio-tablist" aria-label="Result views">
                    {tabs.map((tab) => (
                      <Tabs.Trigger key={tab} value={tab} className="tabs__trigger studio-tab">
                        {TAB_LABELS[tab]}
                        {tab === "checks" && findingCount > 0 ? (
                          <span
                            className={`studio-tab__count${outcomeInfo.outcome === "invalid" ? " is-error" : ""}`}
                            aria-label={`${findingCount} finding${findingCount === 1 ? "" : "s"}`}
                          >
                            {findingCount}
                          </span>
                        ) : null}
                      </Tabs.Trigger>
                    ))}
                  </Tabs.List>
                  <div className="studio-view-switch">
                    <span className="studio-sidebar__label" aria-hidden="true">
                      Cloth view
                    </span>
                    <div className="view-switch" role="group" aria-label="Cloth view">
                      {(Object.keys(CLOTH_VIEW_LABELS) as ClothView[]).map((view) => (
                        <button
                          key={view}
                          type="button"
                          className={`view-switch__btn${clothView === view ? " is-active" : ""}`}
                          aria-pressed={clothView === view}
                          onClick={() => {
                            setClothView(view);
                            if (resolvedTab !== "cloth") handleTabChange("cloth");
                          }}
                        >
                          {CLOTH_VIEW_LABELS[view]}
                        </button>
                      ))}
                    </div>
                  </div>
                </aside>

                <section
                  className="studio-stage"
                  ref={stageRef}
                  aria-label="Cloth workbench"
                  data-tab={resolvedTab}
                  data-view={clothView}
                >
                  {/* Cloth */}
                  <Tabs.Content value="cloth" className="tabs__content studio-tabpanel">
                    <div className="studio-cloth">
                      <section
                        id="loom"
                        className="ws-panel cloth-stage"
                        aria-label={CLOTH_VIEW_LABELS[clothView]}
                        data-view={clothView}
                      >
                        {clothView === "loom" ? (
                          simulationId ? (
                            <LoomView
                              model={loomModel}
                              matrix={matrixData}
                              rows={matrixData?.rows ?? 0}
                              columns={matrixData?.columns ?? 0}
                              reducedMotion={reducedMotion}
                              runStatus={loomRunStatus}
                            />
                          ) : (
                            <EmptyState tone="mist" icon={<PlayCircle size={22} />} title="No loom run yet">
                              {activeRun.simulation
                                ? "This result does not include a simulation session."
                                : "A loom run starts once the checks and draft pass."}
                            </EmptyState>
                          )
                        ) : clothView === "matrix" ? (
                          matrixData ? (
                            <MatrixPanel
                              data={matrixData}
                              selection={selection}
                              onSelect={handleSelect}
                              highlights={highlights}
                              committedRowCount={simulationId ? loomModel.committedCount : null}
                              currentPick={simulationId ? loomModel.currentPick : null}
                              simActive={Boolean(simulationId)}
                            />
                          ) : (
                            <EmptyState tone="mist" icon={<Grid3X3 size={22} />} title="No 2D pattern">
                              This run stopped before a pattern was made.
                            </EmptyState>
                          )
                        ) : (
                          <ClothPreview run={activeRun} />
                        )}
                      </section>

                      {clothView === "loom" && simulationId ? (
                        <div className="cloth-bar">
                          {isDemo ? (
                            simEvents.length > 0 ? (
                              <DemoTraceScrubber
                                events={simEvents}
                                traceIndex={safeTraceIndex}
                                onTraceChange={(next) => {
                                  setTracePlaying(false);
                                  setTraceIndex(next);
                                }}
                                stateAtTrace={traceStatusLabel(traceState)}
                                traceLabel={`Pick ${
                                  loomModel.totalPicks > 0 ? loomModel.pickDisplay : "–"
                                } of ${loomModel.totalPicks || "–"} · ${loomModel.phaseLabel}`}
                                playback={{
                                  playing: tracePlaying,
                                  onToggle: () => {
                                    if (safeTraceIndex >= simEvents.length) {
                                      setTraceIndex(0);
                                      setTracePlaying(true);
                                    } else {
                                      setTracePlaying((value) => !value);
                                    }
                                  },
                                }}
                              />
                            ) : (
                              <p className="cloth-bar__note">No simulation steps for this sample.</p>
                            )
                          ) : (
                            <LiveSimControls
                              ui={simUiForPanel}
                              model={loomModel}
                              simulationId={simulationId}
                              onCommand={sendCommand}
                              onReconnect={reconnect}
                              onClearCommandError={clearCommandError}
                            />
                          )}
                        </div>
                      ) : null}

                      {clothView === "matrix" && matrixData && selection ? (
                        <CellInspector
                          data={matrixData}
                          draft={draft}
                          selection={selection}
                          state={simulationId ? loomState : null}
                        />
                      ) : null}
                    </div>
                  </Tabs.Content>

                  {/* Draft */}
                  <Tabs.Content value="draft" className="tabs__content studio-tabpanel">
                    <DraftPanels
                      draft={draft}
                      rows={matrixData?.rows ?? 0}
                      columns={matrixData?.columns ?? 0}
                      selection={selection}
                      onSelect={handleSelect}
                      state={simulationId ? loomState : null}
                    />
                  </Tabs.Content>

                  {/* Checks: only present when there are findings */}
                  {outcomeInfo.showChecksTab ? (
                    <Tabs.Content value="checks" className="tabs__content studio-tabpanel">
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
                    </Tabs.Content>
                  ) : null}

                  {/* Details: checks summary, spec, files and logs on demand */}
                  <Tabs.Content value="details" className="tabs__content studio-tabpanel">
                    <div className="details-stack">
                      {!outcomeInfo.hasFindings && validation.present ? (
                        <section className="ws-panel checks-summary" data-testid="checks-summary">
                          <CheckCircle2 size={18} aria-hidden="true" />
                          <div>
                            <p className="checks-clean__title">
                              {validation.statusKind === "valid"
                                ? "Every check passed."
                                : validation.statusKind === "inconclusive"
                                  ? "Checks were inconclusive."
                                  : "No findings were reported."}
                            </p>
                            <p className="meta-text">
                              {validation.statusKind === "valid"
                                ? "The pattern passed its checks with no findings."
                                : validation.statusKind === "inconclusive"
                                  ? "The checks did not confirm validity."
                                  : `Check status: ${validation.statusLabel}.`}
                            </p>
                          </div>
                        </section>
                      ) : null}
                      <SpecSummary run={activeRun} />
                      <ArtifactInspector run={activeRun} mode={mode} onToast={showToast} />
                      <RunLimitsDetails run={activeRun} />
                      {outcomeInfo.outcome === "error" ? <RunErrorDetails run={activeRun} /> : null}
                      <section className="studio-panel">
                        <Collapsible
                          className="studio-event-log"
                          summary="Event log"
                          meta={`${(isDemo ? traceEvents : ui.events).length} events`}
                        >
                          <SimulationLog
                            events={isDemo ? traceEvents : ui.events}
                            lastSeen={isDemo ? simUiForPanel.lastSeen : ui.lastSeen}
                          />
                        </Collapsible>
                      </section>
                    </div>
                  </Tabs.Content>
                </section>
              </Tabs.Root>
            )}

            <BriefDrawer
              open={drawerOpen}
              onOpenChange={setDrawerOpen}
              eyebrow={isDemo ? "Sample" : "Studio"}
              title={isDemo ? "Sample brief" : "Edit brief"}
            >
              <ChatThread messages={messages} onAction={handleChatAction} scrollRef={threadRef} />
              {isDemo ? (
                <div className="brief-drawer__foot">
                  <a href={ownBriefHref} className="btn btn--primary btn--sm">
                    Try your own brief
                  </a>
                  <a href="#/samples" className="btn btn--ghost btn--sm">
                    All samples
                  </a>
                </div>
              ) : (
                <div className="brief-drawer__composer">{liveComposer}</div>
              )}
            </BriefDrawer>
          </div>
        )}
      </div>
      <Toast toast={toast} />
    </div>
  );
}

export { Skeleton };
