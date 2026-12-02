import { lazy, Suspense, useEffect, useState } from "react";
import gsap from "gsap";
import { ScrollTrigger } from "gsap/ScrollTrigger";
import { AnalyzerPage } from "./components/AnalyzerPage";
import { Header } from "./components/Header";
import { LandingPage } from "./components/LandingPage";
const ConsolePage = lazy(() =>
  import("./components/ConsolePage").then((module) => ({ default: module.ConsolePage })),
);
import type { LayerMode } from "./lib/layers";

gsap.registerPlugin(ScrollTrigger);

function readPath(): string {
  const value = window.location.pathname.replace(/\/+$/, "");
  if (value === "/app") return "/app";
  if (value === "/console") return "/console";
  return "/";
}

export default function App() {
  const [path, setPath] = useState(readPath);
  const [reduced, setReduced] = useState(
    () => window.matchMedia("(prefers-reduced-motion: reduce)").matches,
  );
  const [wide, setWide] = useState(() => window.matchMedia("(min-width: 821px)").matches);
  const [activeLayer, setActiveLayer] = useState<LayerMode>("original");
  useEffect(() => {
    const media = window.matchMedia("(prefers-reduced-motion: reduce)");
    const update = () => setReduced(media.matches);
    media.addEventListener("change", update);
    const layout = window.matchMedia("(min-width: 821px)");
    const updateLayout = () => setWide(layout.matches);
    layout.addEventListener("change", updateLayout);
    return () => {
      media.removeEventListener("change", update);
      layout.removeEventListener("change", updateLayout);
    };
  }, []);

  useEffect(() => {
    const onPop = () => setPath(readPath());
    window.addEventListener("popstate", onPop);
    return () => window.removeEventListener("popstate", onPop);
  }, []);

  useEffect(() => {
    if (path !== "/" || reduced || !wide) return;

    const root = document.getElementById("experience");
    if (!root) return;

    let resetFlight: (() => void) | undefined;
    const ctx = gsap.context(() => {
      const flight = root.querySelector<HTMLElement>(".hero-flight");
      const media = root.querySelector<HTMLElement>(".hero-new-media");
      const copy = root.querySelector<HTMLElement>(".hero-new-copy");
      const controls = root.querySelector<HTMLElement>(".hero-new-controls");
      const frame = root.querySelector<HTMLElement>("#layers .layers-frame");
      const target = root.querySelector<HTMLElement>("#layers .layers-print");
      if (flight && media && copy && controls && frame && target) {
        const ease = gsap.parseEase("power2.inOut");
        const surface = getComputedStyle(media);
        const yaw = parseFloat(surface.getPropertyValue("--plate-yaw"));
        const pitch = parseFloat(surface.getPropertyValue("--plate-pitch"));
        const setFlight = ({ progress, start, end }: { progress: number; start: number; end: number }) => {
          const flying = progress > 0 && progress < 1;
          flight.style.display = flying ? "block" : "none";
          media.style.visibility = progress > 0 ? "hidden" : "";
          frame.style.visibility = flying ? "hidden" : "";
          controls.style.visibility = flying || progress === 1 ? "hidden" : "";
          copy.style.opacity = progress > 0 ? String(1 - ease(Math.min(1, progress * 2.5))) : "";
          copy.inert = progress >= 0.4;

          if (!flying) return;
          const from = media.getBoundingClientRect();
          const to = target.getBoundingClientRect();
          const t = ease(progress);
          const interpolate = (first: number, last: number) => first + (last - first) * t;
          const arc = Math.sin(progress * Math.PI);
          flight.style.setProperty("--flight-blend", String(t));
          flight.style.setProperty("--flight-arc", String(arc));
          flight.style.setProperty("--flight-light", `${15 + t * 70}%`);
          gsap.set(flight, {
            top: interpolate(from.top + window.scrollY - start, to.top + window.scrollY - end) - 62 * arc,
            left: interpolate(from.left, to.left) - Math.min(115, from.width * .15) * arc,
            width: interpolate(from.width, to.width) * (1 + .085 * arc),
            height: interpolate(from.height, to.height) * (1 + .085 * arc),
            transformPerspective: 1300,
            rotationY: yaw * (1 - t) + 18 * arc,
            rotationX: pitch * (1 - t) + 20 * arc,
            rotationZ: -8 * arc,
          });
        };
        resetFlight = () => {
          flight.style.display = "";
          media.style.visibility = "";
          frame.style.visibility = "";
          controls.style.visibility = "";
          copy.style.opacity = "";
          copy.inert = false;
        };
        ScrollTrigger.create({
          trigger: "#layers",
          start: "top 88%",
          end: "top 13%",
          onUpdate: setFlight,
          onRefresh: setFlight,
        });
      }

    }, root);

    const refresh = () => ScrollTrigger.refresh();
    document.fonts.ready.then(refresh).catch(() => undefined);
    window.addEventListener("resize", refresh, { passive: true });

    return () => {
      window.removeEventListener("resize", refresh);
      ctx.revert();
      resetFlight?.();
    };
  }, [path, reduced, wide]);

  useEffect(() => {
    document.title =
      path === "/console"
        ? "KARDON — пульт оператора"
        : path === "/app"
          ? "KARDON — анализатор"
          : "KARDON — материя кадра";
  }, [path]);

  const navigate = (next: string) => {
    if (next === path) {
      window.scrollTo({ top: 0, behavior: reduced ? "instant" : "smooth" });
      return;
    }
    window.history.pushState({}, "", next);
    setPath(next);
    window.scrollTo({ top: 0, behavior: "instant" });
  };

  const isLanding = path === "/";
  const isConsole = path === "/console";
  return (
    <>
      <a
        className="skip-link"
        href={isConsole ? "#main" : isLanding ? "#experience" : "#result-panel"}
      >
        Перейти к содержимому
      </a>
      {!isConsole && (
        <Header
          mode={isLanding ? "landing" : "analyzer"}
          onNavigate={navigate}
        />
      )}
      {isConsole ? (
        <Suspense fallback={null}>
          <ConsolePage onNavigate={navigate} />
        </Suspense>
      ) : isLanding ? (
        <LandingPage
          onOpenAnalyzer={() => navigate("/app")}
          activeLayer={activeLayer}
          onLayerChange={setActiveLayer}
        />
      ) : (
        <div className="analyzer">
          <AnalyzerPage />
        </div>
      )}
    </>
  );
}
