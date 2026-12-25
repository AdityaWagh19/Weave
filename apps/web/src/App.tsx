import * as Tooltip from "@radix-ui/react-tooltip";
import { MotionConfig } from "motion/react";
import { useEffect, type ReactNode } from "react";

import { AppShell } from "./components/AppShell";
import { StudioPage } from "./components/workspace/StudioPage";
import { useHashRoute } from "./lib/hooks";
import { AboutPage } from "./pages/AboutPage";
import { DesignsPage } from "./pages/DesignsPage";
import { GalleryPage } from "./pages/GalleryPage";
import { GuidedDemoPage } from "./pages/GuidedDemoPage";
import { LandingPage } from "./pages/LandingPage";
import { NotFoundPage } from "./pages/NotFoundPage";
import "./styles/demo.css";
import "./styles/about.css";

export function App() {
  const route = useHashRoute();
  const { path, segments, query, navigate } = route;

  const demoFlag = query.get("demo") === "1";
  const studioDesignId = segments[0] === "studio" ? segments[1] ?? null : null;
  const demoKeyParam = segments[0] === "demo" ? segments[1] ?? query.get("key") : query.get("key");
  const isDemo = segments[0] === "demo" || (segments[0] === "studio" && demoFlag);
  const isGuidedDemo = segments[0] === "demo" && !segments[1];

  useEffect(() => {
    let title = "WEAVE — a plain brief becomes cloth you can check";
    if (isGuidedDemo) title = "Guided demo · WEAVE";
    else if (segments[0] === "demo" && segments[1]) title = "Sample workspace · WEAVE";
    else if (segments[0] === "studio" && isDemo) title = "Sample workspace · WEAVE";
    else if (segments[0] === "studio") title = "Studio · WEAVE";
    else if (segments[0] === "samples") title = "Sample gallery · WEAVE";
    else if (segments[0] === "about") title = "About · WEAVE";
    else if (segments[0] === "designs") title = "Saved designs · WEAVE";
    else if (path !== "/") title = "Not found · WEAVE";
    document.title = title;
  }, [path, segments, isDemo, isGuidedDemo]);

  let content: ReactNode;
  if (path === "/") {
    content = <LandingPage />;
  } else if (isGuidedDemo) {
    content = <GuidedDemoPage />;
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
  } else if (segments[0] === "samples") {
    content = <GalleryPage />;
  } else if (segments[0] === "about") {
    content = <AboutPage />;
  } else if (segments[0] === "designs") {
    content = <DesignsPage />;
  } else {
    content = <NotFoundPage />;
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
        <AppShell route={route} compact={compact} navigate={navigate}>
          {content}
        </AppShell>
      </Tooltip.Provider>
    </MotionConfig>
  );
}
