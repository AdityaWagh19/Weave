import clsx from "clsx";
import { Braces, Palette, Ruler, Shapes } from "lucide-react";
import { memo, type ReactNode } from "react";

import type { DesignRun } from "../../types";
import { resolveCssColour } from "../../lib/colour";
import { isRecord, toFiniteInt } from "../../lib/matrix";
import { titleCase } from "../../lib/hooks";
import { EmptyState } from "../ui";
import { Collapsible, Tag, WorkspaceSection, type WsTone } from "./WorkspacePrimitives";

export function ColourSwatch({ value, label }: { value: unknown; label?: string }) {
  const text = typeof value === "string" ? value : String(value ?? "–");
  const css = resolveCssColour(text);
  return (
    <span className="colour-chip" title={text}>
      <span
        className={clsx("colour-chip__swatch", !css && "colour-chip__swatch--unknown")}
        style={css ? { background: css } : undefined}
        aria-hidden="true"
      />
      <span className="colour-chip__label">{label ?? text}</span>
    </span>
  );
}

function ColourList({ values }: { values: unknown[] }) {
  if (values.length === 0) return <span className="muted">–</span>;
  return (
    <span className="colour-list">
      {values.map((value, index) => (
        <ColourSwatch key={`${String(value)}-${index}`} value={value} />
      ))}
    </span>
  );
}

function humanKey(key: string): string {
  const units: Record<string, string> = { cm: "cm", mm: "mm", m: "m", pct: "%", gsm: "g/m²" };
  return key
    .replace(/_([a-z]+)$/i, (match, unit: string) =>
      units[unit.toLowerCase()] ? ` (${units[unit.toLowerCase()]})` : match,
    )
    .replace(/_/g, " ")
    .replace(/^./, (char) => char.toUpperCase());
}

function scalarText(value: unknown): string {
  if (value == null) return "–";
  if (typeof value === "boolean") return value ? "Yes" : "No";
  if (typeof value === "number") return String(value);
  if (typeof value === "string") return value;
  if (Array.isArray(value)) return value.map((item) => scalarText(item)).join(", ");
  return JSON.stringify(value);
}

function KeyValueList({ data, skip = [] }: { data: Record<string, unknown>; skip?: string[] }) {
  const entries = Object.entries(data).filter(([key, value]) => {
    if (skip.includes(key)) return false;
    if (value == null) return false;
    if (typeof value === "string" && value.trim() === "") return false;
    if (Array.isArray(value) && value.length === 0) return false;
    if (isRecord(value) && Object.keys(value).length === 0) return false;
    return true;
  });
  if (entries.length === 0) return <p className="spec-muted">Not reported</p>;
  return (
    <dl className="kv-grid">
      {entries.map(([key, value]) => {
        const displayKey = key === "products" || key === "product" ? "Product" : humanKey(key);
        const isColourList =
          Array.isArray(value) &&
          value.every(
            (item) => typeof item === "string" && resolveCssColour(item) && /^#|^[a-z]+$/i.test(item),
          ) &&
          key.toLowerCase().includes("colour") &&
          key.toLowerCase() !== "colourway";
        return (
          <div key={key} className="kv-grid__row">
            <dt>{displayKey}</dt>
            <dd>
              {isColourList ? (
                <ColourList values={value as unknown[]} />
              ) : isRecord(value) ? (
                <code className="inline-code">{JSON.stringify(value)}</code>
              ) : typeof value === "boolean" ? (
                value ? (
                  "Yes"
                ) : (
                  "No"
                )
              ) : (
                scalarText(value)
              )}
            </dd>
          </div>
        );
      })}
    </dl>
  );
}

function SpecColumn({
  icon,
  title,
  children,
}: {
  icon: ReactNode;
  title: string;
  children: ReactNode;
}) {
  return (
    <section className="spec-block">
      <h3 className="spec-block__title">
        <span className="spec-block__icon" aria-hidden="true">
          {icon}
        </span>
        {title}
      </h3>
      <div className="spec-block__body">{children}</div>
    </section>
  );
}

const PROVENANCE_META: Record<string, { label: string; tone: WsTone }> = {
  explicit: { label: "Stated", tone: "ok" },
  inferred: { label: "Inferred", tone: "info" },
  defaulted: { label: "Defaulted", tone: "warn" },
};

function SpecSummaryView({ run }: { run: DesignRun }) {
  const spec = isRecord(run.design_spec) ? run.design_spec : null;
  if (!spec) {
    return (
      <WorkspaceSection
        id="design-spec"
        eyebrow="Design spec"
        title="What WEAVE understood."
        titleId="spec-title"
      >
        <div className="ws-panel">
          <EmptyState tone="mist" title="No design spec in this result">
            WEAVE didn&apos;t return a spec, so there is no structure or intent to summarize.
          </EmptyState>
        </div>
      </WorkspaceSection>
    );
  }

  const structure = typeof spec.structure === "string" ? spec.structure : null;
  const variant = typeof spec.variant === "string" ? spec.variant : null;
  const repeat = isRecord(spec.repeat) ? spec.repeat : null;
  const dimensions = isRecord(spec.dimensions) ? spec.dimensions : null;
  const parameters = isRecord(spec.parameters) ? spec.parameters : {};
  const yarns = isRecord(spec.yarn_systems) ? spec.yarn_systems : {};
  const warp = isRecord(yarns.warp) ? yarns.warp : null;
  const weft = isRecord(yarns.weft) ? yarns.weft : null;
  const constraints = isRecord(spec.constraints) ? spec.constraints : {};
  const loomTarget = isRecord(spec.loom_target) ? spec.loom_target : null;
  const transformations = Array.isArray(spec.transformations) ? spec.transformations : [];
  const application = isRecord(spec.application) ? spec.application : null;
  const physical = isRecord(spec.physical_dimensions) ? spec.physical_dimensions : null;
  const construction = isRecord(spec.construction) ? spec.construction : null;
  const colourways = Array.isArray(spec.colourways) ? spec.colourways : [];
  const motifs = Array.isArray(spec.motifs) ? spec.motifs : [];
  const panels = Array.isArray(spec.panels) ? spec.panels : [];
  const assumptions = Array.isArray(spec.assumptions) ? spec.assumptions : [];
  const clarifications = Array.isArray(spec.clarifications) ? spec.clarifications : [];
  const unsupported = Array.isArray(spec.unsupported) ? spec.unsupported : [];
  const provenance = isRecord(spec.provenance) ? spec.provenance : {};
  const provenanceEntries = Object.entries(provenance).filter(([, value]) => isRecord(value));
  const notes = typeof spec.notes === "string" ? spec.notes : null;
  const specId = typeof run.version_id === "string" ? run.version_id : null;

  const densityText = (system: Record<string, unknown> | null): string => {
    if (!system) return "–";
    const density = isRecord(system.density) ? system.density : null;
    if (!density) return "–";
    const unit =
      typeof density.unit === "string"
        ? density.unit.replace(/_/g, " ")
        : scalarText(density.unit);
    return `${scalarText(density.amount)} ${unit}`;
  };

  const yarnSummary = (label: string, system: Record<string, unknown> | null) => {
    if (!system) return null;
    const colours = Array.isArray(system.colours)
      ? system.colours
      : Array.isArray(system.colour_repeat)
        ? system.colour_repeat
        : [];
    return (
      <div className="yarn-row">
        <div className="yarn-row__head">
          <span className="yarn-row__name">{label}</span>
          <span className="yarn-row__density">{densityText(system)}</span>
        </div>
        <ColourList values={colours} />
        <div className="yarn-row__meta">
          {system.material ? <span>Material: {scalarText(system.material)}</span> : null}
          {Array.isArray(system.repeat_sequence) && system.repeat_sequence.length > 0 ? (
            <span>Repeat: {scalarText(system.repeat_sequence)}</span>
          ) : null}
          {Array.isArray(system.colour_repeat) && system.colour_repeat.length > 0 ? (
            <span>Color repeat: {system.colour_repeat.length}</span>
          ) : null}
        </div>
      </div>
    );
  };

  const hasNotes =
    assumptions.length > 0 || clarifications.length > 0 || unsupported.length > 0 || Boolean(notes);

  return (
    <WorkspaceSection
      id="design-spec"
      eyebrow="Design spec"
      title="What WEAVE understood."
      titleId="spec-title"
      lede="Structure, yarns, finished size and the choices made along the way."
    >
      <div className="ws-panel spec-panel">
        <div className="spec-hero">
          <div className="spec-hero__structure">
            <p className="spec-kicker">Structure</p>
            <div className="structure-headline">
              <span className="structure-headline__family">
                {structure ? titleCase(structure) : "Not specified"}
              </span>
              {variant && variant !== structure ? (
                <Tag mono tone="info" className="structure-headline__variant">
                  {variant}
                </Tag>
              ) : null}
            </div>
          </div>
          <dl className="spec-hero__facts">
            <div>
              <dt>Repeat (warp × weft)</dt>
              <dd>{repeat ? `${scalarText(repeat.warp)} × ${scalarText(repeat.weft)}` : "Not specified"}</dd>
            </div>
            <div>
              <dt>Dimensions (warp × weft)</dt>
              <dd>
                {dimensions
                  ? `${scalarText(dimensions.warp ?? dimensions.columns)} × ${scalarText(dimensions.weft ?? dimensions.rows)}`
                  : "Generated from the repeat"}
              </dd>
            </div>
          </dl>
        </div>

        <div className="spec-columns">
          <SpecColumn icon={<Braces size={16} />} title="Parameters & rules">
            {Object.keys(parameters).length > 0 ? (
              <div className="spec-sub">
                <h4 className="spec-subtitle">Parameters</h4>
                <KeyValueList data={parameters} />
              </div>
            ) : null}
            <div className="spec-sub">
              <h4 className="spec-subtitle">Constraints</h4>
              <KeyValueList data={constraints} />
            </div>
            {loomTarget ? (
              <div className="spec-sub">
                <h4 className="spec-subtitle">Loom target</h4>
                <KeyValueList data={loomTarget} />
              </div>
            ) : null}
            {transformations.length > 0 ? (
              <div className="spec-sub">
                <h4 className="spec-subtitle">Transformations</h4>
                <div className="tag-row">
                  {transformations.map((transform, index) => (
                    <Tag key={index}>
                      {isRecord(transform)
                        ? scalarText(transform.type ?? transform.kind ?? transform)
                        : scalarText(transform)}
                      {isRecord(transform) && transform.angle != null
                        ? ` ${scalarText(transform.angle)}°`
                        : ""}
                      {isRecord(transform) && transform.direction != null
                        ? ` ${scalarText(transform.direction)}`
                        : ""}
                    </Tag>
                  ))}
                </div>
              </div>
            ) : null}
          </SpecColumn>

          <SpecColumn icon={<Palette size={16} />} title="Yarns">
            {warp || weft ? (
              <div className="yarn-systems">
                {yarnSummary("Warp", warp)}
                {yarnSummary("Weft", weft)}
              </div>
            ) : (
              <p className="spec-muted">No yarns reported.</p>
            )}
            {run.preview && Array.isArray(run.preview.colourways) && run.preview.colourways.length > 0 ? (
              <div className="spec-sub">
                <h4 className="spec-subtitle">Preview colorways</h4>
                <div className="tag-row">
                  {run.preview.colourways.map((item, index) => (
                    <Tag key={index}>
                      {isRecord(item) ? scalarText(item.id ?? item.name ?? item) : scalarText(item)}
                    </Tag>
                  ))}
                </div>
              </div>
            ) : null}
          </SpecColumn>

          <SpecColumn icon={<Ruler size={16} />} title="Use & making">
            {application || physical || construction ? (
              <div className="spec-stack">
                {application ? (
                  <div className="spec-sub">
                    <h4 className="spec-subtitle">Application</h4>
                    <KeyValueList data={application} />
                  </div>
                ) : null}
                {physical ? (
                  <div className="spec-sub">
                    <h4 className="spec-subtitle">Physical dimensions</h4>
                    <KeyValueList data={physical} />
                  </div>
                ) : null}
                {construction ? (
                  <div className="spec-sub">
                    <h4 className="spec-subtitle">Construction</h4>
                    <KeyValueList data={construction} />
                  </div>
                ) : null}
              </div>
            ) : (
              <p className="spec-muted">
                No application, physical dimensions or construction were requested.
              </p>
            )}
            {colourways.length > 0 ? (
              <div className="spec-sub">
                <h4 className="spec-subtitle">Colorways ({colourways.length})</h4>
                <ul className="colourway-list">
                  {colourways.map((item, index) => {
                    if (!isRecord(item)) return null;
                    const warpCols = Array.isArray(item.warp) ? item.warp : [];
                    const weftCols = Array.isArray(item.weft) ? item.weft : [];
                    return (
                      <li key={index} className="colourway">
                        <span className="colourway__id">
                          {scalarText(item.id ?? `Colorway ${index + 1}`)}
                        </span>
                        <div className="colourway__row">
                          <span className="colourway__axis">Warp</span>
                          <ColourList values={warpCols} />
                        </div>
                        <div className="colourway__row">
                          <span className="colourway__axis">Weft</span>
                          <ColourList values={weftCols} />
                        </div>
                      </li>
                    );
                  })}
                </ul>
              </div>
            ) : null}
          </SpecColumn>

          <SpecColumn icon={<Shapes size={16} />} title="Motifs & panels">
            {motifs.length === 0 && panels.length === 0 ? (
              <p className="spec-muted">
                No motifs or panels. The base structure matrix is used as it is.
              </p>
            ) : (
              <div className="spec-stack">
                {motifs.length > 0 ? (
                  <div className="spec-sub">
                    <h4 className="spec-subtitle">Motifs ({motifs.length})</h4>
                    <ul className="mini-list">
                      {motifs.map((item, index) => {
                        if (!isRecord(item)) return null;
                        const palette = isRecord(item.palette) ? item.palette : {};
                        return (
                          <li key={index} className="motif-item">
                            <div className="motif-item__head">
                              <Tag mono>{scalarText(item.id ?? `Motif ${index + 1}`)}</Tag>
                              <span className="meta-text">
                                {scalarText(item.kind)} · {scalarText(item.width)}×{scalarText(item.height)}
                                {item.effect ? ` · ${scalarText(item.effect)}` : ""}
                              </span>
                            </div>
                            {Object.keys(palette).length > 0 ? (
                              <div className="tag-row">
                                {Object.entries(palette).map(([symbol, colour]) => (
                                  <ColourSwatch
                                    key={symbol}
                                    value={colour}
                                    label={`${symbol} → ${scalarText(colour)}`}
                                  />
                                ))}
                              </div>
                            ) : null}
                          </li>
                        );
                      })}
                    </ul>
                  </div>
                ) : null}
                {panels.length > 0 ? (
                  <div className="spec-sub">
                    <h4 className="spec-subtitle">Panels ({panels.length})</h4>
                    <ul className="mini-list">
                      {panels.map((item, index) => {
                        if (!isRecord(item)) return null;
                        const region = isRecord(item.region) ? item.region : null;
                        return (
                          <li key={index} className="panel-item">
                            <div className="motif-item__head">
                              <Tag mono>{scalarText(item.id ?? `Panel ${index + 1}`)}</Tag>
                              {item.label ? (
                                <span className="meta-text">“{scalarText(item.label)}”</span>
                              ) : null}
                            </div>
                            <p className="meta-text">
                              {region
                                ? `region x ${toFiniteInt(region.x, 0)}, y ${toFiniteInt(region.y, 0)}, ${toFiniteInt(region.width, 0)}×${toFiniteInt(region.height, 0)}`
                                : "region not reported"}
                              {item.motif ? ` · motif ${scalarText(item.motif)}` : ""}
                              {item.colourway ? ` · colourway ${scalarText(item.colourway)}` : ""}
                              {item.tile ? " · tiled" : ""}
                            </p>
                          </li>
                        );
                      })}
                    </ul>
                  </div>
                ) : null}
              </div>
            )}
          </SpecColumn>
        </div>

        <div className="spec-notes-area">
          {hasNotes ? (
            <div className="spec-notes-grid">
              {assumptions.length > 0 ? (
                <section className="spec-note">
                  <h3 className="spec-note__title">
                    Assumptions <span className="spec-note__count">{assumptions.length}</span>
                  </h3>
                  <ul className="plain-list">
                    {assumptions.map((item, index) => (
                      <li key={index}>
                        {isRecord(item)
                          ? `${scalarText(item.field ?? item.statement ?? item.message)}${
                              item.rationale ? ` (${scalarText(item.rationale)})` : ""
                            }`
                          : scalarText(item)}
                      </li>
                    ))}
                  </ul>
                </section>
              ) : null}
              {clarifications.length > 0 ? (
                <section className="spec-note">
                  <h3 className="spec-note__title">
                    Open questions <span className="spec-note__count">{clarifications.length}</span>
                  </h3>
                  <ul className="plain-list">
                    {clarifications.map((item, index) => (
                      <li key={index}>
                        {isRecord(item)
                          ? `${scalarText(item.question ?? item.message)}${
                              item.field ? ` (${scalarText(item.field)})` : ""
                            }`
                          : scalarText(item)}
                      </li>
                    ))}
                  </ul>
                </section>
              ) : null}
              {unsupported.length > 0 ? (
                <section className="spec-note">
                  <h3 className="spec-note__title">
                    Unsupported items <span className="spec-note__count">{unsupported.length}</span>
                  </h3>
                  <ul className="plain-list">
                    {unsupported.map((item, index) => (
                      <li key={index}>
                        {isRecord(item)
                          ? `${scalarText(item.item ?? item.name)}: ${scalarText(item.reason)}`
                          : scalarText(item)}
                      </li>
                    ))}
                  </ul>
                </section>
              ) : null}
              {notes ? (
                <section className="spec-note">
                  <h3 className="spec-note__title">Notes</h3>
                  <p className="spec-notes">{notes}</p>
                </section>
              ) : null}
            </div>
          ) : (
            <p className="spec-muted">
              No assumptions, open questions or unsupported items were recorded.
            </p>
          )}

          <Collapsible
            summary="Where each field came from"
            meta={`${provenanceEntries.length} ${provenanceEntries.length === 1 ? "field" : "fields"}`}
          >
            {provenanceEntries.length === 0 ? (
              <p className="spec-muted">No field sources were reported.</p>
            ) : (
              <ul className="provenance-list">
                {provenanceEntries.map(([field, raw]) => {
                  const entry = raw as Record<string, unknown>;
                  const source = String(entry.source ?? "").toLowerCase();
                  const meta = PROVENANCE_META[source] ?? {
                    label: source ? titleCase(source) : "Reported",
                    tone: "neutral" as WsTone,
                  };
                  return (
                    <li key={field} className="provenance-item">
                      <code className="provenance-item__field">{field}</code>
                      <Tag tone={meta.tone}>{meta.label}</Tag>
                      {typeof entry.rationale === "string" && entry.rationale ? (
                        <span className="provenance-item__rationale">{entry.rationale}</span>
                      ) : null}
                    </li>
                  );
                })}
              </ul>
            )}
          </Collapsible>

          <Collapsible summary="Technical details" meta="Spec record">
            <dl className="kv-grid">
              <div className="kv-grid__row">
                <dt>Schema version</dt>
                <dd>{scalarText(spec.schema_version ?? "1.0")}</dd>
              </div>
              {specId ? (
                <div className="kv-grid__row">
                  <dt>Version id</dt>
                  <dd>
                    <code className="inline-code">{specId}</code>
                  </dd>
                </div>
              ) : null}
              {typeof run.ir_hash === "string" && run.ir_hash ? (
                <div className="kv-grid__row">
                  <dt>Record hash</dt>
                  <dd>
                    <code className="inline-code">{run.ir_hash}</code>
                  </dd>
                </div>
              ) : null}
            </dl>
          </Collapsible>
        </div>
      </div>
    </WorkspaceSection>
  );
}

/* The spec only depends on the run payload; memo keeps simulation-stream
   re-renders from rebuilding this large editorial section. */
export const SpecSummary = memo(SpecSummaryView);
