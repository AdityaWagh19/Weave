import clsx from "clsx";
import { Box, Eye, Minus, Plus, RotateCcw, VideoOff } from "lucide-react";
import {
  Component,
  Suspense,
  lazy,
  useCallback,
  useMemo,
  useState,
  type ReactNode,
} from "react";

import type { MatrixData } from "../../lib/matrix";
import { Hint, StatusChip } from "../ui";
import { LoomFallback } from "./LoomFallback";
import type { LoomViewRequest, CameraPreset } from "./Loom3DScene";
import type { LoomVisualModel } from "./loomModel";

const Loom3DScene = lazy(() => import("./Loom3DScene"));

export function detectWebGL(): boolean {
  if (typeof document === "undefined") return false;
  try {
    const canvas = document.createElement("canvas");
    const context = canvas.getContext("webgl2") || canvas.getContext("webgl");
    if (!context) return false;
    const lose = (context as WebGLRenderingContext).getExtension?.("WEBGL_lose_context");
    lose?.loseContext?.();
    return true;
  } catch {
    return false;
  }
}

class SceneBoundary extends Component<
  { children: ReactNode; onError: (error: unknown) => void },
  { failed: boolean }
> {
  state = { failed: false };

  static getDerivedStateFromError() {
    return { failed: true };
  }

  componentDidCatch(error: unknown) {
    this.props.onError(error);
  }

  render() {
    return this.state.failed ? null : this.props.children;
  }
}

export interface LoomViewProps {
  model: LoomVisualModel;
  matrix: MatrixData | null;
  rows: number;
  columns: number;
  reducedMotion: boolean;
  /** Test / forced-fallback hook. */
  forceFallback?: boolean;
  runStatus?: string | null;
  connectionLabel?: string;
  connectionTone?: "ok" | "warn" | "error" | "info" | "neutral";
}

export function LoomView({
  model,
  matrix,
  rows,
  columns,
  reducedMotion,
  forceFallback = false,
  runStatus,
  connectionLabel,
  connectionTone = "neutral",
}: LoomViewProps) {
  const webglAvailable = useMemo(() => (forceFallback ? false : detectWebGL()), [forceFallback]);
  const [sceneFailure, setSceneFailure] = useState<string | null>(null);
  const [viewRequest, setViewRequest] = useState<LoomViewRequest>({ id: 0, preset: "default" });
  const use3d = webglAvailable && sceneFailure === null;

  const requestView = useCallback((preset: CameraPreset) => {
    setViewRequest((previous) => ({ id: previous.id + 1, preset }));
  }, []);

  const handleSceneError = useCallback((error: unknown) => {
    const message = error instanceof Error ? error.message : "The 3D scene could not start.";
    setSceneFailure(message);
  }, []);

  const handleContextLost = useCallback(() => {
    setSceneFailure("WebGL context was lost");
  }, []);

  const fallbackReason = forceFallback
    ? "3D view disabled"
    : !webglAvailable
      ? "WebGL is unavailable in this browser"
      : sceneFailure
        ? `3D scene unavailable: ${sceneFailure}`
        : "WebGL unavailable";

  const raisedText =
    model.raisedShafts.length > 0 ? model.raisedShafts.map((shaft) => `S${shaft}`).join(", ") : "none";
  const statusSummary = `Phase ${model.phaseLabel}${model.isPaused ? " (paused)" : ""}. Pick ${model.pickDisplay} of ${model.totalPicks}. Raised shafts: ${raisedText}. Fabric: ${model.fabricLabel}.`;

  const phaseTone =
    model.phase === "faulted"
      ? "error"
      : model.phase === "completed"
        ? "ok"
        : model.phase === "idle"
          ? "neutral"
          : "info";

  return (
    <div className="loom-view" data-testid="loom-view" data-renderer={use3d ? "webgl" : "fallback"}>
      <div className="loom-stage">
        <div className="loom-hud loom-hud--top">
          <div className="loom-hud__group">
            <StatusChip
              tone={phaseTone as "error" | "ok" | "neutral" | "info"}
              symbol={model.phaseSymbol}
              size="md"
              pulse={model.phase !== "idle" && model.phase !== "completed" && model.phase !== "faulted"}
            >
              {model.phaseLabel}
            </StatusChip>
            {model.isPaused ? (
              <StatusChip tone="warn" symbol="⏸" size="md">
                Paused
              </StatusChip>
            ) : null}
            {runStatus ? (
              <StatusChip
                tone={
                  /fail|fault|error/.test(runStatus)
                    ? "error"
                    : runStatus === "completed"
                      ? "ok"
                      : runStatus === "paused"
                        ? "warn"
                        : "neutral"
                }
                symbol={/fail|fault|error/.test(runStatus) ? "✕" : runStatus === "completed" ? "✓" : "●"}
                size="sm"
              >
                Run: {runStatus}
              </StatusChip>
            ) : null}
          </div>
          <div className="loom-hud__group loom-hud__group--right">
            <span className="loom-pick" data-testid="loom-pick">
              <span className="loom-pick__label">Pick</span>
              <strong>{model.totalPicks > 0 ? model.pickDisplay : "–"}</strong>
              <span className="loom-pick__total">/ {model.totalPicks || "–"}</span>
            </span>
            <div
              className="loom-progress"
              role="progressbar"
              aria-label="Pick progress reported by the backend"
              aria-valuemin={0}
              aria-valuemax={model.totalPicks || 1}
              aria-valuenow={Math.round(model.progress * (model.totalPicks || 1))}
              aria-valuetext={`${Math.round(model.progress * 100)}% — ${model.committedCount} of ${model.totalPicks || 0} picks committed`}
            >
              <span className="loom-progress__fill" style={{ width: `${Math.round(model.progress * 100)}%` }} />
            </div>
            {connectionLabel ? (
              <StatusChip
                tone={connectionTone as "ok" | "warn" | "error" | "info" | "neutral"}
                pulse={connectionTone === "ok"}
                size="sm"
              >
                {connectionLabel}
              </StatusChip>
            ) : null}
          </div>
        </div>

        <div className="loom-canvas-area">
          {use3d ? (
            <div className="loom-canvas-host" data-testid="loom-canvas-host">
              <SceneBoundary onError={handleSceneError}>
                <Suspense
                  fallback={
                    <div className="loom-loading" role="status">
                      <span className="spinner" aria-hidden="true" />
                      Loading the 3D clay loom…
                    </div>
                  }
                >
                  <Loom3DScene
                    model={model}
                    matrix={matrix}
                    rows={rows}
                    columns={columns}
                    reducedMotion={reducedMotion}
                    viewRequest={viewRequest}
                    onContextLost={handleContextLost}
                  />
                </Suspense>
              </SceneBoundary>
              <p className="loom-canvas-hint" aria-hidden="true">
                Drag to orbit · scroll to zoom · right-drag / two-finger drag to pan
              </p>
            </div>
          ) : (
            <LoomFallback model={model} matrix={matrix} rows={rows} columns={columns} reason={fallbackReason} />
          )}
        </div>

        <div className="loom-hud loom-hud--bottom">
          <div className="loom-hud__group loom-shafts" aria-label="Shaft positions">
            <span className="loom-hud__caption">Shafts</span>
            {Array.from({ length: Math.max(1, model.shaftCount) }).map((_, index) => {
              const up = Boolean(model.shaftPositions[index]);
              return (
                <span
                  key={index}
                  className={clsx("shaft-chip", up ? "is-up" : "is-down")}
                  title={`Shaft ${index + 1}: ${up ? "raised" : "lowered"}`}
                >
                  S{index + 1} {up ? "▲" : "▼"}
                  <span className="sr-only">{up ? " raised" : " lowered"}</span>
                </span>
              );
            })}
            {model.shaftCount > 16 ? (
              <span className="meta-text">+{model.shaftCount - 16} more</span>
            ) : null}
          </div>
          <StatusChip
            tone={model.fabricStatus === "complete" ? "ok" : model.fabricStatus === "failed" ? "error" : model.fabricStatus === "partial" ? "info" : "neutral"}
            symbol={model.fabricSymbol}
            size="sm"
          >
            {model.fabricLabel}
          </StatusChip>
        </div>
      </div>

      <div className="loom-toolbar" role="toolbar" aria-label="Loom camera and view controls">
        <div className="loom-toolbar__group">
          <span className="loom-toolbar__label">
            {use3d ? (
              <>
                <Box size={15} aria-hidden="true" /> Clay dobby loom
              </>
            ) : (
              <>
                <VideoOff size={15} aria-hidden="true" /> 2D/text loom fallback
              </>
            )}
          </span>
        </div>
        {use3d ? (
          <div className="loom-toolbar__group" role="group" aria-label="Camera views">
            <button type="button" className="btn btn--quiet btn--sm" onClick={() => requestView("front")}>
              Front
            </button>
            <button type="button" className="btn btn--quiet btn--sm" onClick={() => requestView("top")}>
              Top
            </button>
            <button type="button" className="btn btn--quiet btn--sm" onClick={() => requestView("side")}>
              Side
            </button>
            <span className="loom-toolbar__divider" aria-hidden="true" />
            <Hint label="Zoom out">
              <button
                type="button"
                className="icon-btn"
                aria-label="Zoom 3D view out"
                onClick={() => requestView("zoom-out")}
              >
                <Minus size={15} aria-hidden="true" />
              </button>
            </Hint>
            <Hint label="Zoom in">
              <button
                type="button"
                className="icon-btn"
                aria-label="Zoom 3D view in"
                onClick={() => requestView("zoom-in")}
              >
                <Plus size={15} aria-hidden="true" />
              </button>
            </Hint>
            <Hint label="Reset camera">
              <button
                type="button"
                className="btn btn--quiet btn--sm"
                aria-label="Reset 3D camera to default view"
                onClick={() => requestView("default")}
              >
                <RotateCcw size={14} aria-hidden="true" /> Reset
              </button>
            </Hint>
          </div>
        ) : (
          <span className="meta-text">
            Camera controls need WebGL. Phase, fabric strip and shaft positions update from the same
            server data.
          </span>
        )}
      </div>

      {model.phase === "faulted" || model.fabricStatus === "failed" ? (
        <div className="loom-fault" role="alert" data-testid="loom-fault">
          <span aria-hidden="true">✕</span>
          <div>
            <strong>Simulation failed — this fabric isn&apos;t a verified result.</strong>
            <p>
              {model.matches === false
                ? "The final matrix didn't match the draft-expected matrix."
                : model.faultReason ?? "The simulator reported a fault."}
              {model.committedCount > 0
                ? ` The last committed fabric state is preserved (${model.committedCount} of ${model.totalPicks} picks).`
                : " No picks were committed."}
            </p>
          </div>
        </div>
      ) : null}

      <p className="loom-caption">
        <Eye size={14} aria-hidden="true" />
        <span>
          Simplified mechanism view, not a physical-accuracy claim. Animation only interpolates the
          latest server state; frame timing never advances the simulation.
          {model.lastEventType ? ` Last event: ${model.lastEventType}.` : ""}
        </span>
      </p>

      <p className="sr-only" aria-live="polite" data-testid="loom-status-text">
        {statusSummary}
      </p>
    </div>
  );
}
