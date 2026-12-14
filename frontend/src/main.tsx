import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import App from "./App";
import { ErrorBoundary } from "./components/ErrorBoundary";
import { getLang } from "./lib/i18n";
import "./styles/base.css";
import "./styles/overrides.css";
import "./styles/objects.css";
import "./styles/workspace.css";
import "./styles/app.css";
import "./styles/project.css";
import "./styles/landing.css";
import "./styles/glass.css";
import "./styles/documents.css";
import "./styles/experience.css";
import "./styles/agro.css";

if (!window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
  document.documentElement.classList.add("js-motion");
}

window.addEventListener(
  "error",
  () => document.documentElement.classList.remove("js-motion"),
  { once: true },
);

document.addEventListener("visibilitychange", () => {
  document.documentElement.classList.toggle("is-page-hidden", document.hidden);
});

const isDesktopShell =
  window.location.hostname === "tauri.localhost" || "__TAURI_INTERNALS__" in window;
if (!isDesktopShell && "serviceWorker" in navigator && /^https?:$/.test(window.location.protocol)) {
  window.addEventListener("load", () => {
    navigator.serviceWorker.register("/sw.js").catch(() => undefined);
  });
}

const root = document.getElementById("root");
if (!root) throw new Error("KARDON root element is missing");
document.documentElement.lang = getLang();
createRoot(root).render(
  <StrictMode>
    <ErrorBoundary>
      <App />
    </ErrorBoundary>
  </StrictMode>,
);
