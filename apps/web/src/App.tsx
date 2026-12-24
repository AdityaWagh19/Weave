import * as Tooltip from "@radix-ui/react-tooltip";
import { MotionConfig } from "motion/react";
import { useEffect } from "react";

import { AppShell } from "./components/AppShell";
import { useHashRoute } from "./lib/hooks";
import { DesignsPage } from "./pages/DesignsPage";
import { GalleryPage } from "./pages/GalleryPage";
import { LandingPage } from "./pages/LandingPage";
import { StudioPage } from "./components/workspace/StudioPage";

function NotFound() {
  return (
    <div className="not-found">
      <p className="eyebrow">404</p>
      <h1 className="page-hero-title">
        This thread
        <br />
        leads nowhere.
      </h1>
      <p className="section-lede">
        The page you asked for is not part of the WEAVE workspace. Try the studio, the sample gallery or
        the overview.
      </p>
      <div className="hero-actions">
        <a href="#/" className="btn btn--primary btn--lg">
          Back to overview
        </a>
        <a href="#/studio" className="btn btn--ghost btn--lg">
          Open the studio
        </a>
      </div>
    </div>
  );
}

export function App() {
  const route = useHashRoute();
  const { path, segments, query, navigate } = route;

  const demoFlag = query.get("demo") === "1";
  const studioDesignId = segments[0] === "studio" ? segments[1] ?? null : null;
  const demoKeyParam = segments[0] === "demo" ? segments[1] ?? null : query.get("key");
  const isDemo = segments[0] === "demo" || (segments[0] === "studio" && demoFlag);

  useEffect(() => {
    let title = "WEAVE — weave an idea into cloth";
    if (segments[0] === "studio" && isDemo) title = "Sample workspace · WEAVE";
    else if (segments[0] === "studio") title = "Studio · WEAVE";
    else if (segments[0] === "demo" && !segments[1]) title = "Sample gallery · WEAVE";
    else if (segments[0] === "demo") title = "Sample workspace · WEAVE";
    else if (segments[0] === "designs") title = "Saved designs · WEAVE";
    else if (path !== "/") title = "Not found · WEAVE";
    document.title = title;
  }, [path, segments, isDemo]);

  let content: React.ReactNode;
  if (path === "/") {
    content = <LandingPage />;
  } else if (segments[0] === "demo" && !segments[1]) {
    content = <GalleryPage />;
  } else if (segments[0] === "demo" && segments[1]) {
    content = (
      <StudioPage
        key={`demo-${segments[1]}`}
        mode="demo"
        demoKey={segments[1]}
        navigate={navigate}
      />
    );
  } else if (segments[0] === "studio") {
    if (demoFlag) {
      content = (
        <StudioPage
          key={`demo-query-${demoKeyParam ?? ""}-${studioDesignId ?? ""}`}
          mode="demo"
          demoKey={demoKeyParam}
          designId={studioDesignId}
          navigate={navigate}
        />
      );
    } else {
      content = (
        <StudioPage
          key={`live-${studioDesignId ?? "new"}`}
          mode="live"
          designId={studioDesignId}
          navigate={navigate}
        />
      );
    }
  } else if (segments[0] === "designs") {
    content = <DesignsPage />;
  } else {
    content = <NotFound />;
  }

  const compact = segments[0] === "studio" || (segments[0] === "demo" && Boolean(segments[1]));

  return (
    <MotionConfig reducedMotion="user">
      <Tooltip.Provider delayDuration={220} skipDelayDuration={150}>
        <a
          className="skip-link"
          href="#main"
          onClick={(event) => {
            event.preventDefault();
            const main = document.getElementById("main");
            if (main) {
              main.focus();
              main.scrollIntoView({ behavior: "auto" });
            }
          }}
        >
          Skip to content
        </a>
        <AppShell route={route} compact={compact}>
          {content}
        </AppShell>
      </Tooltip.Provider>
    </MotionConfig>
  );
}
