import { lazy, Suspense, useEffect, useRef, useState } from "react";
import { flushSync } from "react-dom";
import gsap from "gsap";
import { ScrollTrigger } from "gsap/ScrollTrigger";
import { ScrollToPlugin } from "gsap/ScrollToPlugin";
import { Header } from "./components/Header";
import { LandingPage } from "./components/LandingPage";
import { ExperienceLayer } from "./components/ExperienceLayer";
const WorkspacePage = lazy(() =>
  import("./components/WorkspacePage").then((module) => ({ default: module.WorkspacePage })),
);
const AnalyzerPage = lazy(() =>
  import("./components/AnalyzerPage").then((module) => ({ default: module.AnalyzerPage })),
);
const DocumentsPage = lazy(() =>
  import("./components/DocumentsPage").then((module) => ({ default: module.DocumentsPage })),
);
const ConsolePage = lazy(() =>
  import("./components/ConsolePage").then((module) => ({ default: module.ConsolePage })),
);
const AgroPage = lazy(() =>
  import("./components/AgroPage").then((module) => ({ default: module.AgroPage })),
);
import type { LayerMode } from "./lib/layers";

gsap.registerPlugin(ScrollTrigger, ScrollToPlugin);

function readPath(): string {
  const value = window.location.pathname.replace(/\/+$/, "");
  if (value === "/app") return "/app";
  if (value === "/console") return "/console";
  if (value === "/workspace") return "/workspace";
  if (value === "/documents") return "/documents";
  if (value === "/agro") return "/agro";
  return "/";
}

export default function App() {
  const [path, setPath] = useState(readPath);
  const [example, setExample] = useState<string | null>(
    () => new URLSearchParams(window.location.search).get("example"),
  );
  const [reduced, setReduced] = useState(
    () => window.matchMedia("(prefers-reduced-motion: reduce)").matches,
  );
  const [wide, setWide] = useState(() => window.matchMedia("(min-width: 821px)").matches);
  const [activeLayer, setActiveLayer] = useState<LayerMode>("original");
  const navigation = useRef<ViewTransition | null>(null);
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
    const onPop = () => {
      navigation.current?.skipTransition();
      navigation.current = null;
      setPath(readPath());
      setExample(new URLSearchParams(window.location.search).get("example"));
    };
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
      const title = root.querySelector<HTMLElement>(".hero-title");
      const copy = root.querySelector<HTMLElement>(".hero-new-copy");
      const controls = root.querySelector<HTMLElement>(".hero-new-controls");
      const bridge = root.querySelector<HTMLElement>(".hero-bridge");
      const comparison = root.querySelector<HTMLElement>("#layers");
      const frame = comparison?.querySelector<HTMLElement>(".layers-frame");
      const target = frame?.querySelector<HTMLElement>(".layers-print");
      if (flight && media && title && copy && controls && bridge && comparison && frame && target) {
        const ease = gsap.parseEase("sine.inOut");
        const pose = { yaw: -19, pitch: 10, roll: -7, scale: .9 };
        const drawHero = () => {
          media.style.setProperty("--plate-yaw", `${pose.yaw}deg`);
          media.style.setProperty("--plate-pitch", `${pose.pitch}deg`);
          media.style.setProperty("--plate-roll", `${pose.roll}deg`);
          media.style.setProperty("--plate-scale", String(pose.scale));
        };
        const introduction = gsap.timeline({ defaults: { ease: "sine.inOut" }, onUpdate: drawHero })
          .to(pose, { yaw: 30, pitch: -6, roll: 4, scale: 1.025, duration: 3.8 })
          .to(pose, { yaw: 12, pitch: 5, roll: 0, scale: 1, duration: 3.2 });
        drawHero();
        let departure = pose;
        let leftHero = false;
        const measureBox = (element: HTMLElement) => {
          const box = element.getBoundingClientRect();
          return { left: box.left, top: box.top + window.scrollY, width: box.width, height: box.height };
        };
        const measureFlight = () => {
          const from = measureBox(media);
          const plate = getComputedStyle(media);
          const lip = parseFloat(plate.getPropertyValue("--plate-lip"));
          flight.style.width = `${from.width}px`;
          flight.style.height = `${from.height}px`;
          flight.style.setProperty("--flight-inset-x", String(2 * lip / from.width));
          flight.style.setProperty("--flight-inset-y", String(2 * lip / from.height));
          flight.style.setProperty("--flight-base-depth", plate.getPropertyValue("--plate-depth"));
          return {
            from,
            to: measureBox(target),
            closeUp: bridge.offsetHeight > 0,
            viewportWidth: document.documentElement.clientWidth,
            viewportHeight: window.innerHeight,
          };
        };
        let geometry = measureFlight();
        const setFlight = ({ progress, start, end }: { progress: number; start: number; end: number }) => {
          if (progress > 0 && !leftHero) {
            leftHero = true;
            introduction.pause();
            const surface = getComputedStyle(media);
            departure = {
              ...pose,
              yaw: pose.yaw + (parseFloat(surface.getPropertyValue("--plate-y")) || 0),
              pitch: pose.pitch + (parseFloat(surface.getPropertyValue("--plate-x")) || 0),
            };
          } else if (progress === 0 && leftHero) {
            leftHero = false;
            introduction.resume();
          }
          const flying = progress > 0 && progress < 1;
          flight.style.display = flying ? "block" : "none";
          media.style.visibility = progress > 0 ? "hidden" : "";
          frame.style.visibility = flying ? "hidden" : "";
          controls.style.visibility = flying || progress === 1 ? "hidden" : "";
          const { from, to, closeUp, viewportWidth, viewportHeight } = geometry;
          root.toggleAttribute("data-large-shot", closeUp && progress > .22 && progress < .82);
          const segment = (first: number, last: number) => ease(gsap.utils.clamp(0, 1, (progress - first) / (last - first)));
          const copyFade = segment(.04, closeUp ? .36 : .58);
          copy.style.opacity = progress > 0 ? String(1 - copyFade) : "";
          title.style.opacity = copy.style.opacity;
          copy.inert = copyFade >= .99;

          if (!flying) return;
          const closeWidth = Math.max(viewportWidth, viewportHeight * 4 / 3) * (1.025 + .04 * segment(.27, .66));
          const closeHeight = closeWidth * .75;
          const t = ease(progress);
          const opening = closeUp ? segment(0, .43) : t;
          const settling = closeUp ? segment(.59, 1) : t;
          const arc = Math.sin(opening * Math.PI);
          const arrive = closeUp ? Math.sin(settling * Math.PI) : 0;
          const progressLight = Math.min(1, opening * .5 + settling * .5);
          const across = (first: number, middle: number, last: number) =>
            closeUp ? gsap.utils.interpolate(gsap.utils.interpolate(first, middle, opening), last, settling)
              : gsap.utils.interpolate(first, last, t);
          flight.style.setProperty("--flight-blend", String(settling));
          const split = flight.dataset.layer === "original" ? 1 - settling * .5 : settling * .5;
          flight.style.setProperty("--flight-divider-x", `${from.width * split}px`);
          flight.style.setProperty("--flight-edge", String(opening));
          flight.style.setProperty("--flight-arc", String(Math.max(arc, arrive)));
          flight.style.setProperty("--flight-light", `${15 + progressLight * 70}%`);
          const top = across(from.top - start, (viewportHeight - closeHeight) * .44, to.top - end) - (closeUp ? 42 : 112) * arc;
          const left = across(from.left, (viewportWidth - closeWidth) / 2, to.left) - Math.min(136, from.width * .18) * arc;
          const width = across(from.width, closeWidth, to.width) * (1 + .065 * arc);
          const height = across(from.height, closeHeight, to.height) * (1 + .065 * arc);
          const x = left + (width - from.width) / 2;
          const y = top + (height - from.height) / 2;
          const yaw = departure.yaw * (1 - opening) + 20 * arc - 6 * arrive;
          const pitch = departure.pitch * (1 - opening) + 18 * arc + 4 * arrive;
          const roll = departure.roll * (1 - opening) - 8 * arc;
          const scale = gsap.utils.interpolate(departure.scale, 1, opening);
          flight.style.transform = `perspective(1300px) translate3d(${x}px, ${y}px, 0)
            rotateZ(${roll}deg) rotateY(${yaw}deg) rotateX(${pitch}deg)
            scale(${scale * width / from.width}, ${scale * height / from.height})`;
        };
        resetFlight = () => {
          flight.style.display = "";
          flight.style.width = "";
          flight.style.height = "";
          flight.style.transform = "";
          media.style.visibility = "";
          frame.style.visibility = "";
          controls.style.visibility = "";
          copy.style.opacity = "";
          title.style.opacity = "";
          copy.inert = false;
          root.removeAttribute("data-large-shot");
          for (const property of ["yaw", "pitch", "roll", "scale"]) media.style.removeProperty(`--plate-${property}`);
        };
        ScrollTrigger.create({
          trigger: comparison,
          start: () => `top ${window.innerHeight * .97 + bridge.offsetHeight}px`,
          end: () => {
            const margin = parseFloat(getComputedStyle(comparison).scrollMarginTop) || 0;
            return `top top+=${Math.max(window.innerHeight * .12, margin + 4)}`;
          },
          onUpdate: setFlight,
          onRefresh: (trigger) => {
            geometry = measureFlight();
            setFlight(trigger);
          },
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
          : path === "/workspace"
            ? "KARDON — рабочее пространство"
            : path === "/documents"
              ? "KARDON — документы"
              : path === "/agro"
                ? "KARDON — агро"
                : "KARDON — материя кадра";
  }, [path]);

  const navigate = (next: string) => {
    if (next === path) {
      window.scrollTo({ top: 0, behavior: reduced ? "instant" : "smooth" });
      return;
    }
    const [rawPath, rawQuery = ""] = next.split("?");
    const nextPath = rawPath.replace(/\/+$/, "") || "/";
    const nextExample = new URLSearchParams(rawQuery).get("example");
    const enter = () => {
      window.history.pushState({}, "", next);
      setPath(nextPath);
      setExample(nextExample);
      window.scrollTo({ top: 0, behavior: "instant" });
    };
    navigation.current?.skipTransition();
    if (reduced || !document.startViewTransition) {
      navigation.current = null;
      enter();
      return;
    }

    const transition = document.startViewTransition(() => {
      if (navigation.current === transition) flushSync(enter);
    });
    navigation.current = transition;
    void transition.ready.catch(() => undefined);
    void transition.finished.finally(() => {
      if (navigation.current === transition) navigation.current = null;
    }).catch(() => undefined);
  };

  const isLanding = path === "/";
  const isConsole = path === "/console";
  const isWorkspace = path === "/workspace";
  const isDocuments = path === "/documents";
  const isAgro = path === "/agro";
  return (
    <>
      {isLanding && <ExperienceLayer />}
      {!isLanding && <div className="app-atmosphere" aria-hidden="true" />}
      <a
        className="skip-link"
        href={isConsole ? "#main" : isLanding ? "#experience" : isWorkspace ? "#workspace-main" : isAgro ? "#agro-main" : isDocuments ? "#documents-main" : "#result-panel"}
      >
        Перейти к содержимому
      </a>
      {!isConsole && !isWorkspace && (
        <Header
          mode={isLanding ? "landing" : isWorkspace ? "workspace" : "analyzer"}
          onNavigate={navigate}
        />
      )}
      {isConsole ? (
        <Suspense fallback={<p className="console-opening" role="status">Открываем пульт…</p>}>
          <ConsolePage onNavigate={navigate} />
        </Suspense>
      ) : isLanding ? (
        <LandingPage
          onOpenAnalyzer={() => navigate("/app")}
          onOpenAgro={() => navigate("/agro")}
          activeLayer={activeLayer}
          onLayerChange={setActiveLayer}
        />
      ) : isWorkspace ? (
        <Suspense fallback={<p className="route-opening" role="status">Открываем пространство…</p>}>
          <WorkspacePage onNavigate={navigate} />
        </Suspense>
      ) : isAgro ? (
        <Suspense fallback={<p className="route-opening" role="status">Открываем агро-план…</p>}>
          <AgroPage onNavigate={navigate} />
        </Suspense>
      ) : isDocuments ? (
        <Suspense fallback={<p className="route-opening" role="status">Открываем документы…</p>}>
          <DocumentsPage />
        </Suspense>
      ) : (
        <div className="analyzer">
          <Suspense fallback={<p className="route-opening" role="status">Открываем анализатор…</p>}>
            <AnalyzerPage initialExample={example} />
          </Suspense>
        </div>
      )}
    </>
  );
}
