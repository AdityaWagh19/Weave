import clsx from "clsx";
import { ChevronDown, Copy, FileText } from "lucide-react";
import type { ReactNode } from "react";

/* ------------------------------------------------------------------------- */
/* Shared tones                                                              */
/* ------------------------------------------------------------------------- */

export type WsTone = "neutral" | "info" | "ok" | "warn" | "error" | "inconclusive" | "note";

/* ------------------------------------------------------------------------- */
/* WorkspaceSection — numbered editorial section header + content             */
/* ------------------------------------------------------------------------- */

export function WorkspaceSection({
  id,
  index,
  eyebrow,
  title,
  titleId,
  lede,
  meta,
  className,
  children,
}: {
  id: string;
  index?: string;
  eyebrow: ReactNode;
  title: ReactNode;
  titleId: string;
  lede?: ReactNode;
  meta?: ReactNode;
  className?: string;
  children: ReactNode;
}) {
  return (
    <section id={id} className={clsx("ws-section", className)} aria-labelledby={titleId}>
      <header className="ws-section__head">
        <div className="ws-section__heading">
          <p className="eyebrow">
            {index ? <span className="eyebrow__index">{index}</span> : null}
            {eyebrow}
          </p>
          <h2 id={titleId} className="section-title">
            {title}
          </h2>
          {lede ? <p className="section-lede section-lede--small">{lede}</p> : null}
        </div>
        {meta ? <div className="ws-section__meta">{meta}</div> : null}
      </header>
      {children}
    </section>
  );
}

/* ------------------------------------------------------------------------- */
/* Panel — flat bone surface with an optional header row                     */
/* ------------------------------------------------------------------------- */

export function Panel({
  as = "section",
  id,
  eyebrow,
  title,
  titleId,
  subtitle,
  aside,
  className,
  children,
}: {
  as?: "section" | "div" | "article";
  id?: string;
  eyebrow?: ReactNode;
  title?: ReactNode;
  titleId?: string;
  subtitle?: ReactNode;
  aside?: ReactNode;
  className?: string;
  children: ReactNode;
}) {
  const TagName = as;
  const hasHead = Boolean(eyebrow || title || subtitle || aside);
  return (
    <TagName id={id} className={clsx("ws-panel", className)} aria-labelledby={titleId}>
      {hasHead ? (
        <div className="ws-panel__head">
          <div className="ws-panel__heading">
            {eyebrow ? <p className="eyebrow">{eyebrow}</p> : null}
            {title ? (
              <h3 id={titleId} className="ws-panel__title">
                {title}
              </h3>
            ) : null}
            {subtitle ? <p className="ws-panel__subtitle">{subtitle}</p> : null}
          </div>
          {aside ? <div className="ws-panel__aside">{aside}</div> : null}
        </div>
      ) : null}
      {children}
    </TagName>
  );
}

/* ------------------------------------------------------------------------- */
/* Tag — restrained 4px metadata tag (never a pill)                          */
/* ------------------------------------------------------------------------- */

export function Tag({
  children,
  tone = "neutral",
  mono = false,
  title,
  className,
  testId,
}: {
  children: ReactNode;
  tone?: WsTone;
  mono?: boolean;
  title?: string;
  className?: string;
  testId?: string;
}) {
  return (
    <span
      className={clsx(
        "ws-tag",
        mono && "ws-tag--mono",
        tone !== "neutral" && `ws-tag--${tone}`,
        className,
      )}
      title={title}
      data-testid={testId}
    >
      {children}
    </span>
  );
}

/* ------------------------------------------------------------------------- */
/* Callout — flat status block with a soft wash and optional action          */
/* ------------------------------------------------------------------------- */

export function Callout({
  tone = "info",
  icon,
  title,
  children,
  action,
  role = "note",
  className,
  testId,
}: {
  tone?: WsTone;
  icon?: ReactNode;
  title?: ReactNode;
  children?: ReactNode;
  action?: ReactNode;
  role?: "note" | "status" | "alert" | "region";
  className?: string;
  testId?: string;
}) {
  return (
    <div
      className={clsx("ws-callout", tone !== "neutral" && `ws-callout--${tone}`, className)}
      role={role}
      data-testid={testId}
    >
      {icon ? (
        <span className="ws-callout__icon" aria-hidden="true">
          {icon}
        </span>
      ) : null}
      <div className="ws-callout__body">
        {title ? <p className="ws-callout__title">{title}</p> : null}
        {children}
      </div>
      {action ? <div className="ws-callout__action">{action}</div> : null}
    </div>
  );
}

/* ------------------------------------------------------------------------- */
/* Collapsible — styled native <details> for secondary detail                */
/* ------------------------------------------------------------------------- */

export function Collapsible({
  summary,
  meta,
  className,
  children,
  testId,
}: {
  summary: ReactNode;
  meta?: ReactNode;
  className?: string;
  children: ReactNode;
  testId?: string;
}) {
  return (
    <details className={clsx("ws-details", className)} data-testid={testId}>
      <summary className="ws-details__summary">
        <span className="ws-details__label">{summary}</span>
        {meta ? <span className="ws-details__meta">{meta}</span> : null}
        <ChevronDown size={15} aria-hidden="true" className="ws-details__chevron" />
      </summary>
      <div className="ws-details__body">{children}</div>
    </details>
  );
}

/* ------------------------------------------------------------------------- */
/* StatTile — flat count tile, optionally a filter button                    */
/* ------------------------------------------------------------------------- */

export function StatTile({
  value,
  label,
  tone = "neutral",
  active = false,
  onClick,
  ariaPressed,
  ariaLabel,
}: {
  value: ReactNode;
  label: string;
  tone?: WsTone | "total";
  active?: boolean;
  onClick?: () => void;
  ariaPressed?: boolean;
  ariaLabel?: string;
}) {
  const className = clsx(
    "ws-stat",
    `ws-stat--${tone}`,
    onClick && "ws-stat--interactive",
    active && "is-active",
  );
  const content = (
    <>
      <span className="ws-stat__value">{value}</span>
      <span className="ws-stat__label">{label}</span>
    </>
  );
  if (onClick) {
    return (
      <button
        type="button"
        className={className}
        aria-pressed={ariaPressed ?? active}
        aria-label={ariaLabel}
        onClick={onClick}
      >
        {content}
      </button>
    );
  }
  return (
    <div className={className} aria-label={ariaLabel}>
      {content}
    </div>
  );
}

/* ------------------------------------------------------------------------- */
/* Toolbar — labelled role="toolbar" row                                     */
/* ------------------------------------------------------------------------- */

export function Toolbar({
  label,
  className,
  children,
}: {
  label: string;
  className?: string;
  children: ReactNode;
}) {
  return (
    <div className={clsx("ws-toolbar", className)} role="toolbar" aria-label={label}>
      {children}
    </div>
  );
}

/* ------------------------------------------------------------------------- */
/* CodePanel — read-only source viewer with copy action                      */
/* ------------------------------------------------------------------------- */

export async function copyTextToClipboard(text: string): Promise<boolean> {
  try {
    if (typeof navigator !== "undefined" && navigator.clipboard?.writeText) {
      await navigator.clipboard.writeText(text);
      return true;
    }
  } catch {
    /* fall through to legacy path */
  }
  try {
    if (typeof document === "undefined") return false;
    const area = document.createElement("textarea");
    area.value = text;
    area.setAttribute("readonly", "");
    area.style.position = "fixed";
    area.style.opacity = "0";
    document.body.appendChild(area);
    area.select();
    const ok = document.execCommand?.("copy") ?? false;
    area.remove();
    return ok;
  } catch {
    return false;
  }
}

export function CodePanel({
  text,
  label,
  emptyLabel,
  onToast,
}: {
  text: string | null;
  label: string;
  emptyLabel: string;
  onToast: (message: string) => void;
}) {
  if (!text) {
    return (
      <div className="code-empty" role="status">
        <FileText size={18} aria-hidden="true" />
        <p>{emptyLabel}</p>
      </div>
    );
  }
  const lines = text.split("\n").length;
  return (
    <div className="code-panel">
      <div className="code-panel__bar">
        <span className="code-panel__meta">
          {label} · {lines} {lines === 1 ? "line" : "lines"} · {text.length.toLocaleString()} characters
        </span>
        <button
          type="button"
          className="btn btn--quiet btn--sm code-panel__copy"
          onClick={async () => {
            const ok = await copyTextToClipboard(text);
            onToast(
              ok
                ? `${label} copied to clipboard.`
                : "Clipboard is unavailable — select the text and copy it manually.",
            );
          }}
        >
          <Copy size={13} aria-hidden="true" /> Copy
        </button>
      </div>
      <pre className="code-view" tabIndex={0} aria-label={`${label} source`}>
        <code>{text}</code>
      </pre>
    </div>
  );
}
