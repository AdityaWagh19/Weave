import { ArrowRight, ArrowUpRight } from "lucide-react";

import { ClayMascot, ThreadLoop } from "../components/Brand";

export function NotFoundPage() {
  return (
    <div className="not-found" data-testid="not-found">
      <div className="container not-found__inner">
        <div className="not-found__copy">
          <p className="eyebrow">404 · Loose thread</p>
          <h1 className="not-found__title">This thread leads nowhere.</h1>
          <p className="not-found__lede">
            The page you asked for is not part of the WEAVE studio. Try the overview, the guided
            demo, the sample library or the live studio.
          </p>
          <div className="not-found__actions">
            <a href="#/" className="btn btn--primary btn--lg">
              Back to overview
              <ArrowRight size={16} aria-hidden="true" />
            </a>
            <a href="#/demo" className="btn btn--secondary btn--lg">
              See the guided demo
            </a>
            <a href="#/studio" className="not-found__link">
              Open the studio <ArrowUpRight size={14} aria-hidden="true" />
            </a>
          </div>
        </div>
        <div className="not-found__art" aria-hidden="true">
          <ClayMascot width={210} mood="wave" />
          <ThreadLoop className="not-found__loop" width={84} />
        </div>
      </div>
    </div>
  );
}
