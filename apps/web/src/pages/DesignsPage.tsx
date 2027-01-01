import { ArrowUpRight, RefreshCw } from "lucide-react";
import { useCallback, useEffect, useState } from "react";

import { api, toErrorInfo, type ErrorInfo } from "../api";
import { ClayMascot, ClayWeaveTile, WovenPuff, WrappedYarnBead } from "../components/Brand";
import { EmptyState, ErrorCard, LoadingPanel } from "../components/ui";
import { designDisplayName } from "../lib/designDisplayName";
import { curateDesigns } from "../lib/designShelf";
import { formatTimestamp } from "../lib/hooks";
import type { Design } from "../types";

function friendlyLoadError(info: ErrorInfo): ErrorInfo {
  if (info.code === "NETWORK_ERROR" || info.code === "TIMEOUT") {
    return { ...info, message: "Could not reach the local WEAVE service. Start it and try again." };
  }
  return { ...info, message: "Could not load your saved designs. Try again in a moment." };
}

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

  const shelfDesigns = curateDesigns(designs);

  return (
    <div className="designs-view" data-testid="designs-page">
      <header className="page-hero">
        <div className="container page-hero__inner">
          <div className="page-hero__copy">
            <p className="eyebrow">Saved designs</p>
            <h1 className="page-hero__title">Your studio shelf.</h1>
            <p className="page-hero__lede">
              Every finished design stays on this computer. Open one to see its latest result, or
              start a new brief in the studio.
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
            <LoadingPanel label="Loading your designs…" lines={4} />
          </div>
        ) : error ? (
          <div className="designs-state designs-state--error panel-flat">
            <ErrorCard
              title="Could not load saved designs"
              error={friendlyLoadError(error)}
              onRetry={load}
              showMeta={false}
            />
            <div className="designs-state__actions">
              <a href="#/samples" className="btn btn--secondary btn--sm">
                Browse samples
              </a>
              <a href="#/studio" className="btn btn--primary btn--sm">
                New design
              </a>
            </div>
          </div>
        ) : shelfDesigns.length === 0 ? (
          <EmptyState
            tone="powder"
            title="No finished designs yet"
            action={
              <a href="#/studio" className="btn btn--primary btn--sm">
                Write your first brief <ArrowUpRight size={14} aria-hidden="true" />
              </a>
            }
          >
            Finish a brief in the studio and it will be saved here for next time.
          </EmptyState>
        ) : (
          <ul className="shelf-list" aria-label="Saved designs">
            {shelfDesigns.map((design) => (
              <li key={design.id}>
                <a href={`#/studio/${encodeURIComponent(design.id)}`} className="shelf-row">
                  <div className="shelf-row__main">
                    <span
                      aria-hidden="true"
                      style={{
                        display: "inline-grid",
                        placeItems: "center",
                        flex: "none",
                        width: 40,
                        height: 40,
                        borderRadius: 10,
                        background: "var(--color-bone-white)",
                        border: "1px solid var(--color-line)",
                      }}
                    >
                      <ClayWeaveTile size={34} />
                    </span>
                    <span className="shelf-row__name">
                      {designDisplayName({
                        name: design.display_name ?? design.name,
                        fallback: "Untitled design",
                      })}
                    </span>
                  </div>
                  <div className="shelf-row__meta">
                    <span className="meta-text">
                      Updated {formatTimestamp(design.updated_at ?? design.created_at)}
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
