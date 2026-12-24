import clsx from "clsx";
import { Braces, Palette, Ruler, Shapes } from "lucide-react";
import type { ReactNode } from "react";

import type { DesignRun } from "../../types";
import { resolveCssColour } from "../../lib/colour";
import { isRecord, toFiniteInt } from "../../lib/matrix";
import { titleCase } from "../../lib/hooks";
import { EmptyState } from "../ui";

export function ColourSwatch({ value, label }: { value: unknown; label?: string }) {
  const text = typeof value === "string" ? value : String(value ?? "—");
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
  if (values.length === 0) return <span className="muted">—</span>;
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
    .replace(/_([a-z]+)$/i, (match, unit: string) => (units[unit.toLowerCase()] ? ` (${units[unit.toLowerCase()]})` : match))
    .replace(/_/g, " ")
    .replace(/^./, (char) => char.toUpperCase());
}

function scalarText(value: unknown): string {
  if (value == null) return "—";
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
  if (entries.length === 0) return <p className="muted">None reported</p>;
  return (
    <dl className="kv-grid">
      {entries.map(([key, value]) => {
        const displayKey = key === "products" || key === "product" ? "Product" : humanKey(key);
        return (
          <div key={key} className="kv-grid__row">
            <dt>{displayKey}</dt>
            <dd>
              {Array.isArray(value) && value.every((item) => typeof item === "string" && resolveCssColour(item) && /^#|^[a-z]+$/i.test(item)) && key.toLowerCase().includes("colour") && key.toLowerCase() !== "colourway" ? (
                <ColourList values={value} />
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

function Pair({ label, value }: { label: string; value: ReactNode }) {
  return (
    <div className="pair">
      <span className="pair__label">{label}</span>
      <span className="pair__value">{value}</span>
    </div>
  );
}

function SpecBlock({ icon, title, children, className }: { icon: ReactNode; title: string; children: ReactNode; className?: string }) {
  return (
    <section className={clsx("spec-block", className)}>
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

const PROVENANCE_META: Record<string, { symbol: string; label: string; tone: string }> = {
  explicit: { symbol: "●", label: "Explicit", tone: "ok" },
  inferred: { symbol: "≈", label: "Inferred", tone: "info" },
  defaulted: { symbol: "○", label: "Defaulted", tone: "warn" },
};

export function SpecSummary({ run }: { run: DesignRun }) {
  const spec = isRecord(run.design_spec) ? run.design_spec : null;
  if (!spec) {
    return (
      <section id="design-spec" className="ws-card" aria-labelledby="spec-title">
        <h2 id="spec-title" className="card-title">
          Normalized DesignSpec
        </h2>
        <EmptyState tone="mist" title="No DesignSpec in this result">
          The interpreter did not return a normalized spec, so there is no structure or intent to summarize.
        </EmptyState>
      </section>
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

  const densityText = (system: Record<string, unknown> | null): ReactNode => {
    if (!system) return "—";
    const density = isRecord(system.density) ? system.density : null;
    if (!density) return "—";
    return `${scalarText(density.amount)} ${scalarText(density.unit)}`;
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
            <span>Colour repeat: {system.colour_repeat.length}</span>
          ) : null}
        </div>
      </div>
    );
  };

  return (
    <section id="design-spec" className="ws-card spec-card" aria-labelledby="spec-title">
      <div className="ws-card__head">
        <div>
          <p className="eyebrow">DesignSpec</p>
          <h2 id="spec-title" className="card-title">
            Normalized intent
          </h2>
        </div>
        <div className="ws-card__chips">
          <span className="meta-chip">schema {scalarText(spec.schema_version ?? "1.0")}</span>
          {specId ? <span className="meta-chip">{specId}</span> : null}
        </div>
      </div>

      <div className="spec-grid">
        <SpecBlock icon={<Braces size={18} />} title="Structure">
          <div className="structure-headline">
            <span className="structure-headline__family">{structure ? titleCase(structure) : "Unspecified"}</span>
            {variant && variant !== structure ? (
              <span className="structure-headline__variant">{variant}</span>
            ) : null}
          </div>
          <div className="pair-row">
            <Pair
              label="Repeat (warp × weft)"
              value={repeat ? `${scalarText(repeat.warp)} × ${scalarText(repeat.weft)}` : "Not specified"}
            />
            <Pair
              label="Dimensions (warp × weft)"
              value={
                dimensions
                  ? `${scalarText(dimensions.warp ?? dimensions.columns)} × ${scalarText(dimensions.weft ?? dimensions.rows)}`
                  : "Generated from repeat"
              }
            />
          </div>
          {Object.keys(parameters).length > 0 ? (
            <div className="spec-sub">
              <h4>Parameters</h4>
              <KeyValueList data={parameters} />
            </div>
          ) : null}
          <div className="spec-sub">
            <h4>Constraints</h4>
            <KeyValueList data={constraints} />
          </div>
          {loomTarget ? (
            <div className="spec-sub">
              <h4>Loom target</h4>
              <KeyValueList data={loomTarget} />
            </div>
          ) : null}
          {transformations.length > 0 ? (
            <div className="spec-sub">
              <h4>Transformations</h4>
              <div className="tag-row">
                {transformations.map((transform, index) => (
                  <span key={index} className="pill pill--soft pill--sm">
                    {isRecord(transform) ? scalarText(transform.type ?? transform.kind ?? transform) : scalarText(transform)}
                    {isRecord(transform) && transform.angle != null ? ` ${scalarText(transform.angle)}°` : ""}
                    {isRecord(transform) && transform.direction != null ? ` ${scalarText(transform.direction)}` : ""}
                  </span>
                ))}
              </div>
            </div>
          ) : null}
        </SpecBlock>

        <SpecBlock icon={<Palette size={18} />} title="Yarn systems">
          {warp || weft ? (
            <div className="yarn-systems">
              {yarnSummary("Warp", warp)}
              {yarnSummary("Weft", weft)}
            </div>
          ) : (
            <p className="muted">No yarn systems reported.</p>
          )}
          {run.preview && Array.isArray(run.preview.colourways) && run.preview.colourways.length > 0 ? (
            <div className="spec-sub">
              <h4>Preview colourways</h4>
              <div className="tag-row">
                {run.preview.colourways.map((item, index) => (
                  <span key={index} className="pill pill--soft pill--sm">
                    {isRecord(item) ? scalarText(item.id ?? item.name ?? item) : scalarText(item)}
                  </span>
                ))}
              </div>
            </div>
          ) : null}
        </SpecBlock>

        <SpecBlock icon={<Ruler size={18} />} title="Application & making">
          {application || physical || construction ? (
            <div className="spec-stack">
              {application ? (
                <div>
                  <h4>Application</h4>
                  <KeyValueList data={application} />
                </div>
              ) : null}
              {physical ? (
                <div>
                  <h4>Physical dimensions</h4>
                  <KeyValueList data={physical} />
                </div>
              ) : null}
              {construction ? (
                <div>
                  <h4>Construction</h4>
                  <KeyValueList data={construction} />
                </div>
              ) : null}
            </div>
          ) : (
            <p className="muted">
              No application, physical dimensions or construction were requested for this design.
            </p>
          )}
          {colourways.length > 0 ? (
            <div className="spec-sub">
              <h4>Colourways ({colourways.length})</h4>
              <ul className="mini-list">
                {colourways.map((item, index) => {
                  if (!isRecord(item)) return null;
                  const warpCols = Array.isArray(item.warp) ? item.warp : [];
                  const weftCols = Array.isArray(item.weft) ? item.weft : [];
                  return (
                    <li key={index} className="colourway">
                      <span className="colourway__id">{scalarText(item.id ?? `colourway ${index + 1}`)}</span>
                      <div className="colourway__row">
                        <span className="meta-text">warp</span>
                        <ColourList values={warpCols} />
                      </div>
                      <div className="colourway__row">
                        <span className="meta-text">weft</span>
                        <ColourList values={weftCols} />
                      </div>
                    </li>
                  );
                })}
              </ul>
            </div>
          ) : null}
        </SpecBlock>

        <SpecBlock icon={<Shapes size={18} />} title="Motifs & panels">
          {motifs.length === 0 && panels.length === 0 ? (
            <p className="muted">No motifs or panels in this DesignSpec — the base structure matrix is used as-is.</p>
          ) : (
            <div className="spec-stack">
              {motifs.length > 0 ? (
                <div>
                  <h4>Motifs ({motifs.length})</h4>
                  <ul className="mini-list">
                    {motifs.map((item, index) => {
                      if (!isRecord(item)) return null;
                      const palette = isRecord(item.palette) ? item.palette : {};
                      return (
                        <li key={index} className="motif-item">
                          <div className="motif-item__head">
                            <span className="code-pill">{scalarText(item.id ?? `motif ${index + 1}`)}</span>
                            <span className="meta-text">
                              {scalarText(item.kind)} · {scalarText(item.width)}×{scalarText(item.height)}
                              {item.effect ? ` · ${scalarText(item.effect)}` : ""}
                            </span>
                          </div>
                          {Object.keys(palette).length > 0 ? (
                            <div className="tag-row">
                              {Object.entries(palette).map(([symbol, colour]) => (
                                <ColourSwatch key={symbol} value={colour} label={`${symbol} → ${scalarText(colour)}`} />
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
                <div>
                  <h4>Panels ({panels.length})</h4>
                  <ul className="mini-list">
                    {panels.map((item, index) => {
                      if (!isRecord(item)) return null;
                      const region = isRecord(item.region) ? item.region : null;
                      return (
                        <li key={index} className="panel-item">
                          <div className="motif-item__head">
                            <span className="code-pill">{scalarText(item.id ?? `panel ${index + 1}`)}</span>
                            {item.label ? <span className="meta-text">“{scalarText(item.label)}”</span> : null}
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
        </SpecBlock>
      </div>

      <div className="spec-bottom">
        <div className="provenance-block">
          <h3 className="spec-block__title">Field provenance</h3>
          {provenanceEntries.length === 0 ? (
            <p className="muted">No per-field provenance was reported.</p>
          ) : (
            <ul className="provenance-list">
              {provenanceEntries.map(([field, raw]) => {
                const entry = raw as Record<string, unknown>;
                const source = String(entry.source ?? "").toLowerCase();
                const meta = PROVENANCE_META[source] ?? { symbol: "•", label: source || "Reported", tone: "neutral" };
                return (
                  <li key={field} className="provenance-item">
                    <span className="provenance-item__field">{field}</span>
                    <span className={clsx("provenance-item__source", `tone-${meta.tone}`)}>
                      <span aria-hidden="true">{meta.symbol}</span> {meta.label}
                    </span>
                    {typeof entry.rationale === "string" && entry.rationale ? (
                      <span className="provenance-item__rationale">{entry.rationale}</span>
                    ) : null}
                  </li>
                );
              })}
            </ul>
          )}
        </div>

        <div className="notes-stack">
          {assumptions.length > 0 ? (
            <div>
              <h3 className="spec-block__title">Assumptions ({assumptions.length})</h3>
              <ul className="plain-list">
                {assumptions.map((item, index) => (
                  <li key={index}>
                    {isRecord(item)
                      ? `${scalarText(item.field ?? item.statement ?? item.message)}${
                          item.rationale ? ` — ${scalarText(item.rationale)}` : ""
                        }`
                      : scalarText(item)}
                  </li>
                ))}
              </ul>
            </div>
          ) : null}
          {clarifications.length > 0 ? (
            <div>
              <h3 className="spec-block__title">Open clarifications ({clarifications.length})</h3>
              <ul className="plain-list">
                {clarifications.map((item, index) => (
                  <li key={index}>
                    {isRecord(item)
                      ? `${scalarText(item.question ?? item.message)}${item.field ? ` (${scalarText(item.field)})` : ""}`
                      : scalarText(item)}
                  </li>
                ))}
              </ul>
            </div>
          ) : null}
          {unsupported.length > 0 ? (
            <div>
              <h3 className="spec-block__title">Unsupported items ({unsupported.length})</h3>
              <ul className="plain-list">
                {unsupported.map((item, index) => (
                  <li key={index}>
                    {isRecord(item)
                      ? `${scalarText(item.item ?? item.name)} — ${scalarText(item.reason)}`
                      : scalarText(item)}
                  </li>
                ))}
              </ul>
            </div>
          ) : null}
          {notes ? (
            <div>
              <h3 className="spec-block__title">Notes</h3>
              <p className="spec-notes">{notes}</p>
            </div>
          ) : null}
          {assumptions.length === 0 && clarifications.length === 0 && unsupported.length === 0 && !notes ? (
            <p className="muted">No assumptions, open clarifications or unsupported items were recorded.</p>
          ) : null}
        </div>
      </div>
    </section>
  );
}
