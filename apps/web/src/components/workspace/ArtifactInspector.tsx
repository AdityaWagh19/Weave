import * as Tabs from "@radix-ui/react-tabs";
import clsx from "clsx";
import { Check, Copy, FileJson, FileText, PenLine } from "lucide-react";
import { useMemo, useState } from "react";

import { formatBytes } from "../../api";
import type { DesignRun } from "../../types";
import { isRecord } from "../../lib/matrix";
import { shortHash } from "../../lib/hooks";
import { EmptyState, StatusChip } from "../ui";

export interface ArtifactEntry {
  hash: string;
  artifactType: string;
  mediaType: string | null;
  sizeBytes: number | null;
  uri: string | null;
  source: "backend" | "derived";
}

export function buildArtifactInventory(run: DesignRun): ArtifactEntry[] {
  if (Array.isArray(run.artifacts) && run.artifacts.length > 0) {
    return run.artifacts
      .filter((item) => item && typeof item.hash === "string")
      .map((item) => ({
        hash: item.hash,
        artifactType: item.artifact_type ?? "artifact",
        mediaType: item.media_type ?? null,
        sizeBytes: typeof item.size_bytes === "number" ? item.size_bytes : null,
        uri: item.uri ?? null,
        source: "backend" as const,
      }));
  }
  const derived: ArtifactEntry[] = [];
  const push = (hash: unknown, artifactType: string, mediaType?: string) => {
    if (typeof hash !== "string" || hash.length === 0) return;
    if (derived.some((entry) => entry.hash === hash && entry.artifactType === artifactType)) return;
    derived.push({ hash, artifactType, mediaType: mediaType ?? null, sizeBytes: null, uri: null, source: "derived" });
  };
  if (typeof run.ir_hash === "string") push(run.ir_hash, "weave_ir", "application/json");
  if (run.pattern?.artifact_hash) push(run.pattern.artifact_hash, "pattern", "application/json");
  if (run.validation?.report_hash) push(run.validation.report_hash, "validation_report", "application/json");
  if (run.draft?.draft_hash) push(run.draft.draft_hash, "draft", "application/json");
  if (run.simulation?.simulation_hash) push(run.simulation.simulation_hash, "simulation", "application/json");
  if (run.simulation?.final_matrix_hash) push(run.simulation.final_matrix_hash, "final_matrix", "application/json");
  if (run.preview?.content_hash) push(run.preview.content_hash, "design_preview", "application/json");
  return derived;
}

function patternView(run: DesignRun): string | null {
  const pattern = run.pattern;
  if (!pattern) return null;
  const { matrix, ...meta } = pattern;
  const lines: string[] = [JSON.stringify(meta, null, 2), ""];
  const rowStrings: string[] = [];
  if (Array.isArray(matrix)) {
    for (const row of matrix) {
      if (Array.isArray(row)) rowStrings.push(row.map((cell) => (cell ? "1" : "0")).join(""));
      else if (typeof row === "string") rowStrings.push(row);
    }
  }
  if (rowStrings.length > 0) {
    const limit = rowStrings.length <= 64 ? rowStrings.length : 32;
    lines.push(`matrix (rows = picks, columns = ends; 0/1 row strings):`, ...rowStrings.slice(0, limit));
    if (rowStrings.length > limit) lines.push(`… ${rowStrings.length - limit} more rows omitted for display (full matrix has ${rowStrings.length} rows).`);
  }
  return lines.join("\n");
}

async function copyToClipboard(text: string): Promise<boolean> {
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

function CodePanel({
  text,
  emptyLabel,
  onToast,
  label,
}: {
  text: string | null;
  emptyLabel: string;
  onToast: (message: string) => void;
  label: string;
}) {
  if (!text) {
    return (
      <div className="code-empty" role="status">
        <FileText size={18} aria-hidden="true" />
        <p>{emptyLabel}</p>
      </div>
    );
  }
  return (
    <div className="code-panel">
      <div className="code-panel__bar">
        <span className="meta-text">
          {label} · {text.split("\n").length} lines · {text.length.toLocaleString()} chars
        </span>
        <button
          type="button"
          className="btn btn--quiet btn--sm"
          onClick={async () => {
            const ok = await copyToClipboard(text);
            onToast(ok ? `${label} copied to clipboard.` : "Clipboard is unavailable — select the text and copy manually.");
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

const DEFAULT_DSL_SAMPLE = `weave "sample-placeholder" version "1.0" {
  yarn warp { colours: [#112233, #445566] }
  yarn weft { colours: [#778899] }
  structure twill { variant: "2/2" repeat: 4x4 }
}`;

function ManualFallback({
  run,
  onToast,
}: {
  run: DesignRun;
  onToast: (message: string) => void;
}) {
  const [kind, setKind] = useState<"dsl" | "design_spec">("dsl");
  const [text, setText] = useState("");
  const trimmed = text.trim();

  const parseState = useMemo(() => {
    if (kind === "dsl") {
      return {
        ok: trimmed.length > 0,
        message: trimmed
          ? `${trimmed.split("\n").length} line(s) · ${trimmed.length} chars — inspected as plain text only.`
          : "Paste DSL source to inspect it. Nothing is parsed as a weave program by the client.",
      };
    }
    if (!trimmed) {
      return { ok: false, message: "Paste a DesignSpec JSON document to check its JSON syntax." };
    }
    try {
      const parsed = JSON.parse(trimmed);
      if (!isRecord(parsed)) {
        return { ok: false, message: "JSON is valid but the top level should be a DesignSpec object." };
      }
      return {
        ok: true,
        message: `Valid JSON · ${Object.keys(parsed).length} top-level field(s): ${Object.keys(parsed).slice(0, 8).join(", ")}${
          Object.keys(parsed).length > 8 ? "…" : ""
        }`,
      };
    } catch (error) {
      return {
        ok: false,
        message: `JSON syntax error: ${error instanceof Error ? error.message : "could not parse"}`,
      };
    }
  }, [kind, trimmed]);

  const loadFromRun = () => {
    if (kind === "dsl") {
      if (run.dsl_source) {
        setText(run.dsl_source);
        onToast("Loaded the current DSL source into the manual fallback editor.");
      } else {
        onToast("This result has no DSL source to load.");
      }
    } else if (run.design_spec) {
      setText(JSON.stringify(run.design_spec, null, 2));
      onToast("Loaded the current DesignSpec JSON into the manual fallback editor.");
    } else {
      onToast("This result has no DesignSpec to load.");
    }
  };

  return (
    <div className="manual-fallback" data-testid="manual-fallback">
      <div className="manual-fallback__head">
        <div>
          <h3 className="manual-fallback__title">
            <PenLine size={16} aria-hidden="true" /> Manual DSL / DesignSpec fallback
          </h3>
          <p className="meta-text">
            Development and fallback entry (SRS §20.4). Clearly labelled and inspection-only in this
            client.
          </p>
        </div>
        <div className="segmented" role="group" aria-label="Manual input kind">
          <button
            type="button"
            className={clsx("segmented__btn", kind === "dsl" && "is-active")}
            aria-pressed={kind === "dsl"}
            onClick={() => setKind("dsl")}
          >
            DSL
          </button>
          <button
            type="button"
            className={clsx("segmented__btn", kind === "design_spec" && "is-active")}
            aria-pressed={kind === "design_spec"}
            onClick={() => setKind("design_spec")}
          >
            DesignSpec JSON
          </button>
        </div>
      </div>
      <div className="manual-fallback__actions">
        <button type="button" className="btn btn--quiet btn--sm" onClick={loadFromRun}>
          Load current {kind === "dsl" ? "DSL" : "DesignSpec"}
        </button>
        <button
          type="button"
          className="btn btn--quiet btn--sm"
          onClick={() => setText(kind === "dsl" ? DEFAULT_DSL_SAMPLE : JSON.stringify(run.design_spec ?? {}, null, 2))}
        >
          {kind === "dsl" ? "Insert DSL example" : "Insert shape example"}
        </button>
        <button type="button" className="btn btn--quiet btn--sm" onClick={() => setText("")} disabled={!text}>
          Clear
        </button>
        <StatusChip tone={parseState.ok ? "info" : "neutral"} symbol={parseState.ok ? "i" : "–"} size="sm">
          {parseState.ok ? "Inspectable" : "Awaiting input"}
        </StatusChip>
      </div>
      <label htmlFor="manual-fallback-input" className="sr-only">
        {kind === "dsl" ? "DSL source for inspection" : "DesignSpec JSON for inspection"}
      </label>
      <textarea
        id="manual-fallback-input"
        className="manual-fallback__textarea"
        rows={10}
        spellCheck={false}
        value={text}
        onChange={(event) => setText(event.target.value)}
        placeholder={
          kind === "dsl"
            ? 'weave "scarf" version "1.0" {\n  structure twill { variant: "2/2" repeat: 4x4 }\n  ...\n}'
            : '{\n  "schema_version": "1.0",\n  "structure": "twill",\n  "variant": "2/2"\n}'
        }
      />
      <p className={clsx("manual-fallback__status", parseState.ok ? "is-ok" : "")} role="status" aria-live="polite">
        <span aria-hidden="true">{parseState.ok ? "✓ " : "– "}</span>
        {parseState.message}
      </p>
      <div className="manual-fallback__notice" role="note">
        <FileJson size={16} aria-hidden="true" />
        <p>
          <strong>Not compiled, validated or sent.</strong> The P7 client contract has no manual
          compile/validate endpoint, so the browser never runs the pipeline on pasted text. Manual
          submission would require a backend route (for example a request carrying an explicit DSL or
          DesignSpec payload) and the deterministic core behind it. Use the brief composer for
          authoritative live results.
        </p>
      </div>
    </div>
  );
}

export function ArtifactInspector({
  run,
  mode,
  onToast,
  defaultTab = "spec",
}: {
  run: DesignRun;
  mode: "live" | "demo";
  onToast: (message: string) => void;
  defaultTab?: string;
}) {
  const inventory = useMemo(() => buildArtifactInventory(run), [run]);
  const derivedOnly = inventory.length > 0 && inventory.every((entry) => entry.source === "derived");
  const [copiedHash, setCopiedHash] = useState<string | null>(null);

  const specText = run.design_spec ? JSON.stringify(run.design_spec, null, 2) : null;
  const irText = run.ir ? JSON.stringify(run.ir, null, 2) : null;
  const draftText = run.draft ? JSON.stringify(run.draft, null, 2) : null;
  const rawText = useMemo(() => {
    const { design: _design, ...rest } = run;
    return JSON.stringify(rest, null, 2);
  }, [run]);
  const patternText = useMemo(() => patternView(run), [run]);

  return (
    <div className="artifact-inspector" id="artifacts">
      <div className="artifact-grid">
        <section className="ws-card artifact-list-card" aria-labelledby="artifact-list-title">
          <div className="ws-card__head">
            <div>
              <p className="eyebrow">Artifacts</p>
              <h2 id="artifact-list-title" className="card-title">
                Hashes & files
              </h2>
            </div>
            <StatusChip tone={inventory.length > 0 ? "info" : "neutral"} symbol="◈" size="sm">
              {inventory.length} artifact{inventory.length === 1 ? "" : "s"}
            </StatusChip>
          </div>
          {inventory.length === 0 ? (
            <EmptyState tone="mist" title="No artifacts in this result">
              No artifact hashes were reported and none could be derived from the result fields.
            </EmptyState>
          ) : (
            <>
              {derivedOnly ? (
                <p className="meta-text artifact-list-card__note" role="note">
                  The backend did not include an artifact list; these entries were derived from the
                  result fields (hashes / report IDs) for inspection.
                </p>
              ) : null}
              <ul className="artifact-list">
                {inventory.map((entry, index) => (
                  <li key={`${entry.artifactType}-${entry.hash}-${index}`} className="artifact-row">
                    <div className="artifact-row__top">
                      <span className="artifact-row__type">{entry.artifactType}</span>
                      {entry.mediaType ? <span className="meta-chip">{entry.mediaType.split(";")[0]}</span> : null}
                      {entry.sizeBytes != null ? <span className="meta-text">{formatBytes(entry.sizeBytes)}</span> : null}
                      {entry.source === "derived" ? <span className="meta-chip">derived</span> : null}
                    </div>
                    <div className="artifact-row__hash">
                      <code title={entry.hash}>{shortHash(entry.hash, 28)}</code>
                      <button
                        type="button"
                        className="icon-btn icon-btn--sm"
                        aria-label={`Copy full ${entry.artifactType} hash`}
                        onClick={async () => {
                          const ok = await copyToClipboard(entry.hash);
                          if (ok) {
                            setCopiedHash(entry.hash);
                            setTimeout(() => setCopiedHash((current) => (current === entry.hash ? null : current)), 1500);
                            onToast(`${entry.artifactType} hash copied.`);
                          } else {
                            onToast("Clipboard unavailable — select the hash and copy manually.");
                          }
                        }}
                      >
                        {copiedHash === entry.hash ? (
                          <Check size={14} aria-hidden="true" />
                        ) : (
                          <Copy size={14} aria-hidden="true" />
                        )}
                      </button>
                    </div>
                    {mode === "live" && entry.uri ? (
                      <a
                        className="text-link artifact-row__link"
                        href={entry.uri}
                        target="_blank"
                        rel="noreferrer noopener"
                      >
                        Open artifact URI ↗
                      </a>
                    ) : null}
                  </li>
                ))}
              </ul>
            </>
          )}
          <dl className="artifact-facts">
            {run.version_id ? (
              <div>
                <dt>version</dt>
                <dd>
                  <code className="code-pill">{run.version_id}</code>
                </dd>
              </div>
            ) : null}
            {run.ir_hash ? (
              <div>
                <dt>IR hash</dt>
                <dd title={run.ir_hash}>
                  <code className="code-pill">{shortHash(run.ir_hash, 20)}</code>
                </dd>
              </div>
            ) : null}
            {run.pattern?.artifact_hash ? (
              <div>
                <dt>Pattern hash</dt>
                <dd title={run.pattern.artifact_hash}>
                  <code className="code-pill">{shortHash(run.pattern.artifact_hash, 20)}</code>
                </dd>
              </div>
            ) : null}
            {run.pattern?.pattern_id ? (
              <div>
                <dt>pattern id</dt>
                <dd>
                  <code className="code-pill">{run.pattern.pattern_id}</code>
                </dd>
              </div>
            ) : null}
          </dl>
        </section>

        <section className="ws-card inspector-card" aria-labelledby="inspector-title">
          <div className="ws-card__head">
            <div>
              <p className="eyebrow">Inspector</p>
              <h2 id="inspector-title" className="card-title">
                DSL, IR & JSON
              </h2>
            </div>
          </div>
          <Tabs.Root defaultValue={defaultTab} className="tabs">
            <Tabs.List className="tabs__list" aria-label="Artifact inspectors">
              <Tabs.Trigger className="tabs__trigger" value="spec">
                DesignSpec
              </Tabs.Trigger>
              <Tabs.Trigger className="tabs__trigger" value="dsl">
                DSL
              </Tabs.Trigger>
              <Tabs.Trigger className="tabs__trigger" value="ir">
                IR
              </Tabs.Trigger>
              <Tabs.Trigger className="tabs__trigger" value="pattern">
                Pattern
              </Tabs.Trigger>
              <Tabs.Trigger className="tabs__trigger" value="draft">
                Draft
              </Tabs.Trigger>
              <Tabs.Trigger className="tabs__trigger" value="raw">
                Raw result
              </Tabs.Trigger>
              <Tabs.Trigger className="tabs__trigger tabs__trigger--manual" value="manual">
                <PenLine size={13} aria-hidden="true" /> Manual fallback
              </Tabs.Trigger>
            </Tabs.List>
            <Tabs.Content className="tabs__content" value="spec">
              <CodePanel
                text={specText}
                label="DesignSpec JSON"
                emptyLabel="No DesignSpec in this result (the interpreter returned clarifications or refused the request)."
                onToast={onToast}
              />
            </Tabs.Content>
            <Tabs.Content className="tabs__content" value="dsl">
              <CodePanel
                text={run.dsl_source ?? null}
                label="DSL source"
                emptyLabel="No DSL source in this result — the DSL emitter only runs after a validated DesignSpec."
                onToast={onToast}
              />
            </Tabs.Content>
            <Tabs.Content className="tabs__content" value="ir">
              <CodePanel
                text={irText}
                label="Canonical IR JSON"
                emptyLabel={
                  run.ir_hash
                    ? `The IR body was not included in this response; only its hash is present (${shortHash(run.ir_hash, 20)}).`
                    : "No canonical IR in this result."
                }
                onToast={onToast}
              />
            </Tabs.Content>
            <Tabs.Content className="tabs__content" value="pattern">
              <CodePanel
                text={patternText}
                label="Pattern metadata"
                emptyLabel="No pattern artifact in this result."
                onToast={onToast}
              />
            </Tabs.Content>
            <Tabs.Content className="tabs__content" value="draft">
              <CodePanel
                text={draftText}
                label="Draft JSON"
                emptyLabel="No draft artifact in this result."
                onToast={onToast}
              />
            </Tabs.Content>
            <Tabs.Content className="tabs__content" value="raw">
              <CodePanel
                text={rawText}
                label="Raw DesignRun JSON"
                emptyLabel="No result payload."
                onToast={onToast}
              />
            </Tabs.Content>
            <Tabs.Content className="tabs__content" value="manual">
              <ManualFallback run={run} onToast={onToast} />
            </Tabs.Content>
          </Tabs.Root>
        </section>
      </div>
    </div>
  );
}
