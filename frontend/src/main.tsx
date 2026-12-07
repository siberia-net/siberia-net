import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import App from "./App";
import { ErrorBoundary } from "./components/ErrorBoundary";
import "./styles.css";
import "./styles-final.css";
import "./styles-objects.css";
import "./styles-workspace.css";
import "./styles-project.css";
import "./styles-landing-v3.css";
import "./styles-glass.css";

if (!window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
  document.documentElement.classList.add("js-motion");
}

window.addEventListener(
  "error",
  () => document.documentElement.classList.remove("js-motion"),
  { once: true },
);

const root = document.getElementById("root");
if (!root) throw new Error("KARDON root element is missing");
createRoot(root).render(
  <StrictMode>
    <ErrorBoundary>
      <App />
    </ErrorBoundary>
  </StrictMode>,
);
