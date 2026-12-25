import "@fontsource-variable/geist/index.css";
import "@fontsource-variable/geist-mono/index.css";
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";

import { App } from "./App";
import "./design/tokens.css";
import "./styles/base.css";
import "./styles/site.css";
import "./styles/landing.css";
import "./styles/workspace.css";
import "./styles/loom.css";

const container = document.getElementById("root");
if (container === null) {
  throw new Error("Root container is missing");
}

createRoot(container).render(
  <StrictMode>
    <App />
  </StrictMode>,
);
