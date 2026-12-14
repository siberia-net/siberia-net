import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import App from "./App";
import { ErrorBoundary } from "./components/ErrorBoundary";
import { getLang } from "./lib/i18n";
import "@fontsource-variable/golos-text";
import "./styles/kardon/tokens.css";
import "./styles/kardon/base.css";
import "./styles/kardon/primitives.css";
import "./styles/kardon/shell.css";
import "./styles/kardon/landing.css";
import "./styles/kardon/analyzer.css";
import "./styles/kardon/workspace.css";
import "./styles/kardon/documents.css";
import "./styles/kardon/console.css";
import "./styles/kardon/agro.css";
import "./styles/kardon/onboarding.css";
import "./styles/kardon/stage.css";
import "./styles/kardon/work.css";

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

// Точечный свет следует за курсором на «инструментальных» панелях.
const SPOT_TARGETS = ".agro-head, .docs-head, .home-hero, .analyzer-idle, .studio-map";
document.addEventListener(
  "pointermove",
  (event) => {
    const target = (event.target as Element | null)?.closest?.(SPOT_TARGETS);
    if (!(target instanceof HTMLElement)) return;
    const rect = target.getBoundingClientRect();
    if (!rect.width || !rect.height) return;
    target.style.setProperty("--spot-x", `${((event.clientX - rect.left) / rect.width) * 100}%`);
    target.style.setProperty("--spot-y", `${((event.clientY - rect.top) / rect.height) * 100}%`);
  },
  { passive: true },
);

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
