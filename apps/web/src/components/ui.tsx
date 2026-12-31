import * as Tooltip from "@radix-ui/react-tooltip";
import clsx from "clsx";
import { AlertCircle, RefreshCw } from "lucide-react";
import type { ButtonHTMLAttributes, ReactNode } from "react";

import type { ErrorInfo } from "../api";

export type ChipTone = "ok" | "warn" | "error" | "info" | "neutral" | "inconclusive";

export function StatusChip({
  tone,
  symbol,
  children,
  size = "md",
  pulse = false,
  className,
  title,
}: {
  tone: ChipTone;
  symbol?: string;
  children: ReactNode;
  size?: "sm" | "md";
  pulse?: boolean;
  className?: string;
  title?: string;
}) {
  return (
    <span
      className={clsx("chip", `chip--${tone}`, size === "sm" && "chip--sm", pulse && "chip--pulse", className)}
      title={title}
    >
      {symbol ? (
        <span className="chip__symbol" aria-hidden="true">
          {symbol}
        </span>
      ) : pulse ? (
        <span className="chip__dot" aria-hidden="true" />
      ) : null}
      <span className="chip__label">{children}</span>
    </span>
  );
}

export function Hint({
  label,
  children,
  side = "top",
}: {
  label: string;
  children: ReactNode;
  side?: "top" | "bottom" | "left" | "right";
}) {
  return (
    <Tooltip.Root>
      <Tooltip.Trigger asChild>{children}</Tooltip.Trigger>
      <Tooltip.Portal>
        <Tooltip.Content className="tooltip" side={side} sideOffset={8} collisionPadding={12}>
          {label}
          <Tooltip.Arrow className="tooltip__arrow" />
        </Tooltip.Content>
      </Tooltip.Portal>
    </Tooltip.Root>
  );
}

export interface IconButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  label: string;
  hint?: string;
  active?: boolean;
  children: ReactNode;
}

export function IconButton({ label, hint, active, children, className, ...rest }: IconButtonProps) {
  const button = (
    <button
      type="button"
      aria-label={label}
      aria-pressed={active === undefined ? undefined : active}
      className={clsx("icon-btn", active && "is-active", className)}
      {...rest}
    >
      {children}
    </button>
  );
  return hint ? <Hint label={hint}>{button}</Hint> : button;
}

export function Skeleton({ lines = 3, className }: { lines?: number; className?: string }) {
  return (
    <div className={clsx("skeleton", className)} aria-hidden="true">
      {Array.from({ length: lines }).map((_, index) => (
        <span key={index} className="skeleton__line" style={{ width: `${88 - ((index * 17) % 42)}%` }} />
      ))}
    </div>
  );
}

export function LoadingPanel({ label, lines = 4 }: { label: string; lines?: number }) {
  return (
    <div className="loading-panel" role="status" aria-live="polite">
      <div className="loading-panel__pulse" aria-hidden="true">
        <span />
        <span />
        <span />
      </div>
      <p className="loading-panel__label">{label}</p>
      <Skeleton lines={lines} />
    </div>
  );
}

export function EmptyState({
  icon,
  title,
  children,
  action,
  tone = "bone",
}: {
  icon?: ReactNode;
  title: string;
  children?: ReactNode;
  action?: ReactNode;
  tone?: "bone" | "mist" | "powder" | "lavender" | "mint" | "solar";
}) {
  return (
    <div className={clsx("empty-state", tone !== "bone" && `empty-state--${tone}`)}>
      {icon ? (
        <div className="empty-state__icon" aria-hidden="true">
          {icon}
        </div>
      ) : null}
      <h3 className="empty-state__title">{title}</h3>
      {children ? <div className="empty-state__body">{children}</div> : null}
      {action ? <div className="empty-state__action">{action}</div> : null}
    </div>
  );
}

export function ErrorCard({
  error,
  onRetry,
  title = "Something went wrong",
  compact = false,
  showMeta = true,
}: {
  error: ErrorInfo | string;
  onRetry?: () => void;
  title?: string;
  compact?: boolean;
  showMeta?: boolean;
}) {
  const info: ErrorInfo =
    typeof error === "string"
      ? {
          code: "ERROR",
          message: error,
          stage: null,
          status: null,
          correlationId: null,
          findings: [],
        }
      : error;
  return (
    <div className={clsx("error-card", compact && "error-card--compact")} role="alert">
      <div className="error-card__icon" aria-hidden="true">
        <AlertCircle size={20} strokeWidth={2} />
      </div>
      <div className="error-card__body">
        <p className="error-card__title">
          <span aria-hidden="true">✕ </span>
          {title}
        </p>
        <p className="error-card__message">{info.message}</p>
        {showMeta ? (
          <div className="error-card__meta">
            <code className="code-pill">{info.code}</code>
            {info.status != null ? <span className="meta-text">HTTP {info.status}</span> : null}
            {info.stage ? <span className="meta-text">stage: {info.stage}</span> : null}
            {info.correlationId ? (
              <span className="meta-text">correlation: {info.correlationId}</span>
            ) : null}
            {info.findings.length > 0 ? (
              <span className="meta-text">{info.findings.length} finding(s) attached</span>
            ) : null}
          </div>
        ) : null}
        {onRetry ? (
          <button type="button" className="btn btn--ghost btn--sm" onClick={onRetry}>
            <RefreshCw size={14} aria-hidden="true" /> Retry
          </button>
        ) : null}
      </div>
    </div>
  );
}

export function SectionIntro({
  index,
  eyebrow,
  title,
  children,
  aside,
}: {
  index?: string;
  eyebrow?: string;
  title: string;
  children?: ReactNode;
  aside?: ReactNode;
}) {
  return (
    <div className="section-intro">
      <div className="section-intro__main">
        {(index || eyebrow) && (
          <p className="eyebrow">
            {index ? <span className="eyebrow__index">{index}</span> : null}
            {eyebrow}
          </p>
        )}
        <h2 className="section-intro__title">{title}</h2>
        {children ? <div className="section-intro__body">{children}</div> : null}
      </div>
      {aside ? <div className="section-intro__aside">{aside}</div> : null}
    </div>
  );
}

export function DataRow({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="data-row">
      <dt>{label}</dt>
      <dd>{children}</dd>
    </div>
  );
}
