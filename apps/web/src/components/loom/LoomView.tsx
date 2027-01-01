import clsx from "clsx";
import { Box, Minus, Plus, RefreshCw, RotateCcw, VideoOff } from "lucide-react";
import {
  Component,
  Suspense,
  lazy,
  useCallback,
  useEffect,
  useMemo,
  useState,
  type KeyboardEvent as ReactKeyboardEvent,
  type ReactNode,
} from "react";

import type { MatrixData } from "../../lib/matrix";
import { Hint } from "../ui";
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
}: LoomViewProps) {
  const webglAvailable = useMemo(() => (forceFallback ? false : detectWebGL()), [forceFallback]);
  const [sceneFailure, setSceneFailure] = useState<string | null>(null);
  const [viewRequest, setViewRequest] = useState<LoomViewRequest>({ id: 0, preset: "default" });
  const [autoRotate, setAutoRotate] = useState(false);
  const use3d = webglAvailable && sceneFailure === null;

  useEffect(() => {
    if (reducedMotion) setAutoRotate(false);
  }, [reducedMotion]);

  const requestView = useCallback((preset: CameraPreset) => {
    setViewRequest((previous) => ({ id: previous.id + 1, preset }));
  }, []);

  const handleCanvasKeyDown = useCallback(
    (event: ReactKeyboardEvent<HTMLDivElement>) => {
      if (event.altKey || event.ctrlKey || event.metaKey) return;
      const key = event.key;
      let preset: CameraPreset | null = null;
      if (key === "ArrowLeft") preset = "orbit-left";
      else if (key === "ArrowRight") preset = "orbit-right";
      else if (key === "ArrowUp") preset = "orbit-up";
      else if (key === "ArrowDown") preset = "orbit-down";
      else if (key === "+" || key === "=") preset = "zoom-in";
      else if (key === "-" || key === "_") preset = "zoom-out";
      else if (key === "r" || key === "R") preset = "default";
      else if (key === "f" || key === "F") preset = "front";
      else if (key === "t" || key === "T") preset = "top";
      else if (key === "s" || key === "S") preset = "side";
      else if (key === "c" || key === "C") preset = "cloth";
      if (!preset) return;
      event.preventDefault();
      requestView(preset);
    },
    [requestView],
  );

  const handleSceneError = useCallback((error: unknown) => {
    const message = error instanceof Error ? error.message : "The 3D loom could not start.";
    setSceneFailure(message);
  }, []);

  const handleContextLost = useCallback(() => {
    setSceneFailure("The WebGL context was lost");
  }, []);

  const fallbackReason = forceFallback
    ? "3D view disabled"
    : !webglAvailable
      ? "WebGL is unavailable in this browser"
      : sceneFailure
        ? `3D loom unavailable: ${sceneFailure}`
        : "WebGL unavailable";

  const raisedText =
    model.raisedShafts.length > 0 ? model.raisedShafts.map((shaft) => `S${shaft}`).join(", ") : "none";
  const statusSummary = `Phase ${model.phaseLabel}${model.isPaused ? " (paused)" : ""}. Pick ${model.pickDisplay} of ${model.totalPicks}. Raised shafts: ${raisedText}. Fabric: ${model.fabricLabel}.`;

  const fabricTone =
    model.fabricStatus === "complete" ? "ok" : model.fabricStatus === "failed" ? "error" : "neutral";

  return (
    <div className="loom-view" data-testid="loom-view" data-renderer={use3d ? "webgl" : "fallback"}>
      <div className="loom-stage">
        <div className="loom-bar">
          <span className="loom-bar__phase">
            {model.phaseLabel}
            {model.isPaused ? " · paused" : ""}
          </span>
          <span className="loom-pick" data-testid="loom-pick">
            <span className="loom-pick__label">Pick</span>
            <strong>{model.totalPicks > 0 ? model.pickDisplay : "–"}</strong>
            <span className="loom-pick__total">/ {model.totalPicks || "–"}</span>
          </span>
          <div
            className="loom-progress"
            role="progressbar"
            aria-label="Pick progress"
            aria-valuemin={0}
            aria-valuemax={model.totalPicks || 1}
            aria-valuenow={model.pickDisplay}
            aria-valuetext={`${model.pickDisplay} of ${model.totalPicks || 0} picks committed`}
          >
            <span className="loom-progress__fill" style={{ width: `${Math.round(model.progress * 100)}%` }} />
          </div>
        </div>

        <div className="loom-canvas-area">
          {use3d ? (
            <div
              className="loom-canvas-host"
              data-testid="loom-canvas-host"
              tabIndex={0}
              role="group"
              aria-label="Interactive 3D loom. Drag to orbit, scroll to zoom, right-drag to pan. Arrow keys orbit, plus and minus zoom, F front, T top, S side, C cloth, R reset, double-click to reset."
              title="Drag to orbit · scroll to zoom · right-drag to pan · arrow keys orbit"
              onKeyDown={handleCanvasKeyDown}
              onDoubleClick={() => requestView("default")}
              onPointerDown={(event) => {
                if (event.currentTarget === event.target || event.target instanceof HTMLCanvasElement) {
                  event.currentTarget.focus({ preventScroll: true });
                }
              }}
            >
              <SceneBoundary onError={handleSceneError}>
                <Suspense
                  fallback={
                    <div className="loom-loading" role="status">
                      <span className="spinner" aria-hidden="true" />
                      Loading the 3D loom…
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
                    autoRotate={autoRotate && !reducedMotion}
                    onContextLost={handleContextLost}
                  />
                </Suspense>
              </SceneBoundary>
              <p className="loom-canvas-hint" aria-hidden="true">
                Drag to orbit · scroll to zoom · double-click to reset
              </p>
            </div>
          ) : (
            <LoomFallback model={model} matrix={matrix} rows={rows} columns={columns} reason={fallbackReason} />
          )}
        </div>
      </div>

      <div className="loom-toolbar" role="toolbar" aria-label="Loom camera and view controls">
        <div className="loom-toolbar__group">
          <span className="loom-toolbar__label">
            {use3d ? (
              <>
                <Box size={14} aria-hidden="true" /> 3D loom
              </>
            ) : (
              <>
                <VideoOff size={14} aria-hidden="true" /> 2D loom
              </>
            )}
          </span>
          <span className={clsx("loom-fabric", `is-${fabricTone}`)}>{model.fabricLabel}</span>
        </div>
        {use3d ? (
          <div className="loom-toolbar__group" role="group" aria-label="Camera views">
            <button type="button" className="loom-tool" onClick={() => requestView("front")}>
              Front
            </button>
            <button type="button" className="loom-tool" onClick={() => requestView("top")}>
              Top
            </button>
            <button type="button" className="loom-tool" onClick={() => requestView("side")}>
              Side
            </button>
            <button
              type="button"
              className="loom-tool"
              aria-label="Cloth close-up view"
              onClick={() => requestView("cloth")}
            >
              Cloth
            </button>
            <span className="loom-toolbar__divider" aria-hidden="true" />
            <button
              type="button"
              className={clsx("loom-tool", autoRotate && "is-active")}
              aria-label="Auto-rotate 3D view"
              aria-pressed={autoRotate}
              disabled={reducedMotion}
              title={
                reducedMotion
                  ? "Auto-rotate is off while reduced motion is enabled"
                  : "Turn the loom slowly like a turntable"
              }
              onClick={() => setAutoRotate((value) => !value)}
            >
              <RefreshCw size={13} aria-hidden="true" />
              Spin
            </button>
            <span className="loom-toolbar__divider" aria-hidden="true" />
            <Hint label="Zoom out">
              <button
                type="button"
                className="loom-tool loom-tool--icon"
                aria-label="Zoom 3D view out"
                onClick={() => requestView("zoom-out")}
              >
                <Minus size={14} aria-hidden="true" />
              </button>
            </Hint>
            <Hint label="Zoom in">
              <button
                type="button"
                className="loom-tool loom-tool--icon"
                aria-label="Zoom 3D view in"
                onClick={() => requestView("zoom-in")}
              >
                <Plus size={14} aria-hidden="true" />
              </button>
            </Hint>
            <button
              type="button"
              className="loom-tool"
              aria-label="Reset 3D camera to default view"
              onClick={() => requestView("default")}
            >
              <RotateCcw size={13} aria-hidden="true" /> Reset
            </button>
          </div>
        ) : null}
      </div>

      {model.phase === "faulted" || model.fabricStatus === "failed" ? (
        <div className="loom-fault" role="alert" data-testid="loom-fault">
          <span aria-hidden="true">✕</span>
          <div>
            <strong>Simulation failed. This cloth is not a verified result.</strong>
            <p>
              {model.matches === false
                ? "The final pattern did not match what the draft expected."
                : model.faultReason ?? "The simulator reported a fault."}
              {model.committedCount > 0
                ? ` The last committed cloth state is kept (${model.committedCount} of ${model.totalPicks} picks).`
                : " No picks were committed."}
            </p>
          </div>
        </div>
      ) : null}

      <p className="sr-only" aria-live="polite" data-testid="loom-status-text">
        {statusSummary}
      </p>
    </div>
  );
}
