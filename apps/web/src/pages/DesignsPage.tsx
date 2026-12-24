import { ArrowUpRight, RefreshCw, Server } from "lucide-react";
import { useCallback, useEffect, useState } from "react";

import { api, toErrorInfo, type ErrorInfo } from "../api";
import type { Design } from "../types";
import { ClayBlob } from "../components/Brand";
import { EmptyState, ErrorCard, LoadingPanel } from "../components/ui";
import { formatTimestamp } from "../lib/hooks";

export function DesignsPage() {
  const [designs, setDesigns] = useState<Design[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<ErrorInfo | null>(null);
  const [reload, setReload] = useState(0);

  const load = useCallback(() => setReload((value) => value + 1), []);

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    setError(null);
    api
      .listDesigns()
      .then((list) => {
        if (cancelled) return;
        setDesigns(list);
      })
      .catch((err) => {
        if (cancelled) return;
        setError(toErrorInfo(err));
        setDesigns([]);
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [reload]);

  return (
    <div className="designs-page" data-testid="designs-page">
      <div className="page-inner">
        <header className="designs-hero">
          <div>
            <p className="eyebrow">
              <span className="eyebrow__index">◈</span>Saved designs
            </p>
            <h1 className="page-hero-title">
              Your studio
              <br />
              shelf.
            </h1>
            <p className="section-lede">
              Designs persisted by the WEAVE API (<code>GET {api.baseUrl}/designs</code>). Open one to load
              its latest result and artifacts. R1 has no accounts; this list is the local API&apos;s store.
            </p>
            <div className="hero-actions">
              <a href="#/studio" className="btn btn--primary btn--lg">
                New design <ArrowUpRight size={17} aria-hidden="true" />
              </a>
              <button type="button" className="btn btn--ghost btn--lg" onClick={load} disabled={loading}>
                <RefreshCw size={16} aria-hidden="true" className={loading ? "spin" : undefined} /> Refresh
              </button>
            </div>
          </div>
          <div className="designs-hero__art" aria-hidden="true">
            <ClayBlob width={92} palette="sky" className="float-a" />
            <ClayBlob width={56} palette="iris" className="float-c" />
          </div>
        </header>

        {loading ? (
          <div className="ws-card">
            <LoadingPanel label="Loading designs from the API…" lines={4} />
          </div>
        ) : error ? (
          <div className="ws-card">
            <ErrorCard
              title="Could not load saved designs"
              error={error}
              onRetry={load}
            />
            <div className="inline-actions">
              <a href="#/demo" className="btn btn--ghost btn--sm">
                Explore sample designs instead
              </a>
              <span className="meta-text">
                <Server size={13} aria-hidden="true" /> Expected API base: <code>{api.baseUrl}</code>{" "}
                (override with <code>VITE_API_BASE</code>)
              </span>
            </div>
          </div>
        ) : designs.length === 0 ? (
          <div className="ws-card">
            <EmptyState
              tone="powder"
              title="No saved designs yet"
              action={
                <a href="#/studio" className="btn btn--primary btn--sm">
                  Write your first brief <ArrowUpRight size={14} aria-hidden="true" />
                </a>
              }
            >
              Designs appear here once you submit a prompt in the live studio. No API running? The sample
              gallery works entirely offline.
            </EmptyState>
          </div>
        ) : (
          <ul className="designs-list" aria-label="Saved designs">
            {designs.map((design) => (
              <li key={design.id}>
                <a href={`#/studio/${encodeURIComponent(design.id)}`} className="design-row">
                  <div className="design-row__main">
                    <span className="design-row__name">{design.name}</span>
                    <code className="code-pill">{design.id}</code>
                  </div>
                  <div className="design-row__meta">
                    <span className="meta-text">
                      updated {formatTimestamp(design.updated_at ?? design.created_at)}
                    </span>
                    <span className="design-row__arrow" aria-hidden="true">
                      <ArrowUpRight size={17} />
                    </span>
                  </div>
                </a>
              </li>
            ))}
          </ul>
        )}
      </div>
    </div>
  );
}
