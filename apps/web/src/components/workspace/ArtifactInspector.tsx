import * as Tabs from "@radix-ui/react-tabs";
import clsx from "clsx";
import { ArrowUpRight, Check, Copy, FileJson, PenLine } from "lucide-react";
import { memo, useMemo, useState } from "react";

import { formatBytes } from "../../api";
import type { DesignRun } from "../../types";
import { isRecord } from "../../lib/matrix";
import { shortHash } from "../../lib/hooks";
import { EmptyState, StatusChip } from "../ui";
import {
  CodePanel,
  Panel,
  Tag,
  WorkspaceSection,
  copyTextToClipboard,
} from "./WorkspacePrimitives";

export interface ArtifactEntry {
  hash: string;
  artifactType: string;
  /** Distinct, human-readable row label (validation rows name their stage). */
  displayLabel: string;
  mediaType: string | null;
  sizeBytes: number | null;
  uri: string | null;
  source: "backend" | "derived";
}

const VALIDATION_STAGE_LABELS = ["Pattern validation", "Draft validation", "Simulation validation"];

export function buildArtifactInventory(run: DesignRun): ArtifactEntry[] {
  if (Array.isArray(run.artifacts) && run.artifacts.length > 0) {
    let validationIndex = 0;
    return run.artifacts
      .filter((item) => item && typeof item.hash === "string")
      .map((item) => {
        const artifactType = item.artifact_type ?? "artifact";
        let displayLabel = artifactType;
        if (artifactType === "validation_report") {
          displayLabel =
            VALIDATION_STAGE_LABELS[validationIndex] ?? `Validation report ${validationIndex + 1}`;
          validationIndex += 1;
        }
        return {
          hash: item.hash,
          artifactType,
          displayLabel,
          mediaType: item.media_type ?? null,
          sizeBytes: typeof item.size_bytes === "number" ? item.size_bytes : null,
          uri: item.uri ?? null,
          source: "backend" as const,
        };
      });
  }
  const derived: ArtifactEntry[] = [];
  const push = (hash: unknown, artifactType: string, mediaType?: string, displayLabel?: string) => {
    if (typeof hash !== "string" || hash.length === 0) return;
    if (derived.some((entry) => entry.hash === hash && entry.artifactType === artifactType)) return;
    derived.push({
      hash,
      artifactType,
      displayLabel: displayLabel ?? artifactType,
      mediaType: mediaType ?? null,
      sizeBytes: null,
      uri: null,
      source: "derived",
    });
  };
  if (typeof run.ir_hash === "string") push(run.ir_hash, "weave_ir", "application/json");
  if (run.pattern?.artifact_hash) push(run.pattern.artifact_hash, "pattern", "application/json");
  if (run.validation?.report_hash)
    push(run.validation.report_hash, "validation_report", "application/json", "Pattern validation");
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
    lines.push("matrix (rows = picks, columns = ends; 0/1 row strings):", ...rowStrings.slice(0, limit));
    if (rowStrings.length > limit)
      lines.push(
        `… ${rowStrings.length - limit} more rows omitted from this view (the full matrix has ${rowStrings.length} rows).`,
      );
  }
  return lines.join("\n");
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
          ? `${trimmed.split("\n").length} lines · ${trimmed.length} characters. Inspected as plain text only.`
          : "Paste DSL source to inspect it. The browser doesn't parse it as a weave program.",
      };
    }
    if (!trimmed) {
      return { ok: false, message: "Paste a DesignSpec JSON document to check its syntax." };
    }
    try {
      const parsed = JSON.parse(trimmed);
      if (!isRecord(parsed)) {
        return { ok: false, message: "The JSON is valid, but the top level should be a DesignSpec object." };
      }
      const keys = Object.keys(parsed);
      return {
        ok: true,
        message: `Valid JSON · ${keys.length} top-level ${keys.length === 1 ? "field" : "fields"}: ${keys
          .slice(0, 8)
          .join(", ")}${keys.length > 8 ? "…" : ""}`,
      };
    } catch (error) {
      const raw = error instanceof Error ? error.message : "";
      const lineColumn = raw.match(/line\s+(\d+)\s+column\s+(\d+)/i);
      const position = raw.match(/position\s+(\d+)/i);
      const detail = lineColumn
        ? ` Line ${lineColumn[1]}, column ${lineColumn[2]}.`
        : position
          ? ` Near character ${position[1]}.`
          : "";
      return {
        ok: false,
        message: `That JSON could not be read. Check the punctuation and try again.${detail}`,
      };
    }
  }, [kind, trimmed]);

  const loadFromRun = () => {
    if (kind === "dsl") {
      if (run.dsl_source) {
        setText(run.dsl_source);
        onToast("Loaded the current DSL source into the manual inspector.");
      } else {
        onToast("This result has no DSL source to load.");
      }
    } else if (run.design_spec) {
      setText(JSON.stringify(run.design_spec, null, 2));
      onToast("Loaded the current DesignSpec JSON into the manual inspector.");
    } else {
      onToast("This result has no DesignSpec to load.");
    }
  };

  return (
    <div className="manual-fallback" data-testid="manual-fallback">
      <div className="manual-fallback__head">
        <div>
          <h4 className="manual-fallback__title">
            <PenLine size={16} aria-hidden="true" /> Manual DSL / DesignSpec fallback
          </h4>
          <p className="manual-fallback__lead">
            For development and fallback. Text pasted here is inspected in your browser. It is never
            compiled, validated or sent.
          </p>
        </div>
        <div className="segmented" role="group" aria-label="Manual input type">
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
        <button type="button" className="btn btn--ghost btn--sm" onClick={loadFromRun}>
          Load current {kind === "dsl" ? "DSL" : "DesignSpec"}
        </button>
        <button
          type="button"
          className="btn btn--ghost btn--sm"
          onClick={() =>
            setText(kind === "dsl" ? DEFAULT_DSL_SAMPLE : JSON.stringify(run.design_spec ?? {}, null, 2))
          }
        >
          {kind === "dsl" ? "Insert DSL example" : "Insert JSON example"}
        </button>
        <button
          type="button"
          className="btn btn--quiet btn--sm"
          onClick={() => setText("")}
          disabled={!text}
        >
          Clear
        </button>
        <StatusChip
          tone={parseState.ok ? "info" : "neutral"}
          symbol={parseState.ok ? "●" : "–"}
          size="sm"
        >
          {parseState.ok ? "Inspectable" : "Awaiting input"}
        </StatusChip>
      </div>
      <label htmlFor="manual-fallback-input" className="manual-fallback__label">
        {kind === "dsl" ? "DSL source to inspect" : "DesignSpec JSON to inspect"}
      </label>
      <textarea
        id="manual-fallback-input"
        className="manual-fallback__textarea"
        rows={10}
        spellCheck={false}
        aria-describedby="manual-fallback-notice"
        value={text}
        onChange={(event) => setText(event.target.value)}
        placeholder={
          kind === "dsl"
            ? 'weave "scarf" version "1.0" {\n  structure twill { variant: "2/2" repeat: 4x4 }\n  ...\n}'
            : '{\n  "schema_version": "1.0",\n  "structure": "twill",\n  "variant": "2/2"\n}'
        }
      />
      <p
        className={clsx("manual-fallback__status", parseState.ok && "is-ok")}
        role="status"
        aria-live="polite"
      >
        <span aria-hidden="true">{parseState.ok ? "✓ " : "– "}</span>
        {parseState.message}
      </p>
      <div id="manual-fallback-notice" className="manual-fallback__notice" role="note">
        <FileJson size={16} aria-hidden="true" />
        <p>
          <strong>Inspection only. Nothing is compiled, validated or sent.</strong> Pasted text is
          checked in your browser only. Start from a brief in the studio to weave a real design.
        </p>
      </div>
    </div>
  );
}

function ArtifactInspectorView({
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
    <WorkspaceSection
      id="artifacts"
      index="05"
      eyebrow="Artifacts"
      title="Hashes, source & exports."
      titleId="artifacts-title"
      lede="The documents behind this result. Copy a hash, open the source, or inspect text manually."
      meta={
        <Tag mono>
          {inventory.length} {inventory.length === 1 ? "artifact" : "artifacts"}
        </Tag>
      }
    >
      <div className="artifact-grid">
        <Panel
          as="section"
          className="artifact-list-panel"
          eyebrow="Inventory"
          title="Hashes & files"
          titleId="artifact-list-title"
        >
          {inventory.length === 0 ? (
            <EmptyState tone="mist" title="No artifacts in this result">
              No artifact hashes were reported, and none could be derived from this result.
            </EmptyState>
          ) : (
            <>
              {derivedOnly ? (
                <p className="artifact-note" role="note">
                  This result has no artifact list, so these entries are built from its hashes and
                  report IDs.
                </p>
              ) : null}
              <ul className="artifact-list">
                {inventory.map((entry, index) => (
                  <li key={`${entry.artifactType}-${entry.hash}-${index}`} className="artifact-row">
                    <div className="artifact-row__top">
                      <span className="artifact-row__type">{entry.displayLabel}</span>
                      <span className="artifact-row__tags">
                        {entry.mediaType ? (
                          <Tag mono>{entry.mediaType.split(";")[0]}</Tag>
                        ) : null}
                        {entry.sizeBytes != null ? (
                          <span className="artifact-row__size">{formatBytes(entry.sizeBytes)}</span>
                        ) : null}
                        {entry.source === "derived" ? <Tag>derived</Tag> : null}
                      </span>
                    </div>
                    <div className="artifact-row__hash">
                      <code title={entry.hash}>{shortHash(entry.hash, 28)}</code>
                      <button
                        type="button"
                        className="icon-btn icon-btn--sm"
                        aria-label={`Copy full ${entry.displayLabel} hash`}
                        onClick={async () => {
                          const ok = await copyTextToClipboard(entry.hash);
                          if (ok) {
                            setCopiedHash(entry.hash);
                            setTimeout(
                              () =>
                                setCopiedHash((current) => (current === entry.hash ? null : current)),
                              1500,
                            );
                            onToast(`${entry.displayLabel} hash copied.`);
                          } else {
                            onToast("Clipboard is unavailable. Select the hash and copy it manually.");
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
                        Open artifact <ArrowUpRight size={12} aria-hidden="true" />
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
                <dt>Version</dt>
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
                <dt>Pattern id</dt>
                <dd>
                  <code className="code-pill">{run.pattern.pattern_id}</code>
                </dd>
              </div>
            ) : null}
          </dl>
        </Panel>

        <Panel
          as="section"
          className="inspector-panel"
          eyebrow="Inspector"
          title="DSL, IR & JSON"
          titleId="inspector-title"
        >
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
                emptyLabel="No DesignSpec in this result. WEAVE asked for more details or declined the request."
                onToast={onToast}
              />
            </Tabs.Content>
            <Tabs.Content className="tabs__content" value="dsl">
              <CodePanel
                text={run.dsl_source ?? null}
                label="DSL source"
                emptyLabel="No DSL source in this result. The DSL emitter only runs after a validated design spec."
                onToast={onToast}
              />
            </Tabs.Content>
            <Tabs.Content className="tabs__content" value="ir">
              <CodePanel
                text={irText}
                label="Canonical IR JSON"
                emptyLabel={
                  run.ir_hash
                    ? `The IR body wasn't included in this response; only its hash is present (${shortHash(run.ir_hash, 20)}).`
                    : "No IR in this result."
                }
                onToast={onToast}
              />
            </Tabs.Content>
            <Tabs.Content className="tabs__content" value="pattern">
              <CodePanel
                text={patternText}
                label="Pattern metadata"
                emptyLabel="No pattern in this result."
                onToast={onToast}
              />
            </Tabs.Content>
            <Tabs.Content className="tabs__content" value="draft">
              <CodePanel
                text={draftText}
                label="Draft JSON"
                emptyLabel="No draft in this result."
                onToast={onToast}
              />
            </Tabs.Content>
            <Tabs.Content className="tabs__content" value="raw">
              <CodePanel
                text={rawText}
                label="Raw result JSON"
                emptyLabel="No result data."
                onToast={onToast}
              />
            </Tabs.Content>
            <Tabs.Content className="tabs__content" value="manual">
              <ManualFallback run={run} onToast={onToast} />
            </Tabs.Content>
          </Tabs.Root>
        </Panel>
      </div>
    </WorkspaceSection>
  );
}

/* Artifacts are static for a given run; skip rebuilds caused by live stream ticks. */
export const ArtifactInspector = memo(ArtifactInspectorView);
