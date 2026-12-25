import { ArrowUpRight, RefreshCw, Server } from "lucide-react";
import { useCallback, useEffect, useState } from "react";

import { api, toErrorInfo, type ErrorInfo } from "../api";
import { WrappedYarnBead, WovenPuff, ClayMascot } from "../components/Brand";
import { EmptyState, ErrorCard, LoadingPanel } from "../components/ui";
import { formatTimestamp } from "../lib/hooks";
import type { Design } from "../types";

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
    <div className="designs-view" data-testid="designs-page">
      <header className="page-hero">
        <div className="container page-hero__inner">
          <div className="page-hero__copy">
            <p className="eyebrow">Saved designs</p>
            <h1 className="page-hero__title">Your studio shelf.</h1>
            <p className="page-hero__lede">
              Designs saved by the local WEAVE API (<code>GET {api.baseUrl}/designs</code>). Open
              one to load its latest run and artifacts. There are no accounts — this list is your
              own local store.
            </p>
            <div className="page-hero__actions">
              <a href="#/studio" className="btn btn--primary btn--lg">
                New design
                <ArrowUpRight size={16} aria-hidden="true" />
              </a>
              <button
                type="button"
                className="btn btn--secondary btn--lg"
                onClick={load}
                disabled={loading}
              >
                <RefreshCw size={15} aria-hidden="true" className={loading ? "spin" : undefined} />
                Refresh
              </button>
            </div>
          </div>
          <div className="page-hero__art designs-art" aria-hidden="true">
            <WovenPuff className="designs-hero__cloud float-a" width={124} />
            <WrappedYarnBead className="designs-hero__blob designs-hero__blob--a float-c" width={52} palette="sky" />
            <WrappedYarnBead className="designs-hero__blob designs-hero__blob--b float-b" width={32} palette="iris" />
            <ClayMascot className="designs-hero__mascot" width={152} mood="wave" />
          </div>
        </div>
      </header>

      <section className="container designs-view__body" aria-label="Saved designs">
        {loading ? (
          <div className="designs-state panel-flat">
            <LoadingPanel label="Loading designs from the local API…" lines={4} />
          </div>
        ) : error ? (
          <div className="designs-state designs-state--error panel-flat">
            <ErrorCard title="Could not load saved designs" error={error} onRetry={load} />
            <div className="designs-state__actions">
              <a href="#/samples" className="btn btn--secondary btn--sm">
                Explore frozen samples instead
              </a>
              <a href="#/studio" className="btn btn--primary btn--sm">
                Open the studio
              </a>
              <span className="designs-state__meta">
                <Server size={13} aria-hidden="true" /> Expected API base: <code>{api.baseUrl}</code>{" "}
                (override with <code>VITE_API_BASE</code>)
              </span>
            </div>
          </div>
        ) : designs.length === 0 ? (
          <EmptyState
            tone="powder"
            title="No saved designs yet"
            action={
              <a href="#/studio" className="btn btn--primary btn--sm">
                Write your first brief <ArrowUpRight size={14} aria-hidden="true" />
              </a>
            }
          >
            Designs appear here once you submit a brief in the live studio. No API running? The
            guided demo and the sample gallery work entirely offline.
          </EmptyState>
        ) : (
          <ul className="shelf-list" aria-label="Saved designs">
            {designs.map((design) => (
              <li key={design.id}>
                <a href={`#/studio/${encodeURIComponent(design.id)}`} className="shelf-row">
                  <div className="shelf-row__main">
                    <span className="shelf-row__name">{design.name}</span>
                    <code className="code-pill">{design.id}</code>
                  </div>
                  <div className="shelf-row__meta">
                    <span className="meta-text">
                      updated {formatTimestamp(design.updated_at ?? design.created_at)}
                    </span>
                    <span className="shelf-row__arrow" aria-hidden="true">
                      <ArrowUpRight size={16} />
                    </span>
                  </div>
                </a>
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  );
}
