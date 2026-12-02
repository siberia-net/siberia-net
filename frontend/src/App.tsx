import { lazy, Suspense, useEffect, useRef, useState } from "react";
import { flushSync } from "react-dom";
import gsap from "gsap";
import { ScrollTrigger } from "gsap/ScrollTrigger";
import { ScrollToPlugin } from "gsap/ScrollToPlugin";
import { AnalyzerPage } from "./components/AnalyzerPage";
import { Header } from "./components/Header";
import { LandingPage } from "./components/LandingPage";
const ConsolePage = lazy(() =>
  import("./components/ConsolePage").then((module) => ({ default: module.ConsolePage })),
);
import type { LayerMode } from "./lib/layers";

gsap.registerPlugin(ScrollTrigger, ScrollToPlugin);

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
      const comparison = root.querySelector<HTMLElement>("#layers");
      const frame = comparison?.querySelector<HTMLElement>(".layers-frame");
      const target = frame?.querySelector<HTMLElement>(".layers-print");
      if (flight && media && title && copy && controls && comparison && frame && target) {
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
          const copyFade = ease(gsap.utils.clamp(0, 1, (progress - .06) / .52));
          copy.style.opacity = progress > 0 ? String(1 - copyFade) : "";
          title.style.opacity = copy.style.opacity;
          copy.inert = progress >= .58;

          if (!flying) return;
          const from = media.getBoundingClientRect();
          const to = target.getBoundingClientRect();
          const t = ease(progress);
          const interpolate = (first: number, last: number) => first + (last - first) * t;
          const arc = Math.sin(t * Math.PI);
          const turn = Math.sin(t * 2 * Math.PI);
          flight.style.setProperty("--flight-blend", String(t));
          flight.style.setProperty("--flight-arc", String(arc));
          flight.style.setProperty("--flight-light", `${15 + t * 70}%`);
          gsap.set(flight, {
            top: interpolate(from.top + window.scrollY - start, to.top + window.scrollY - end) - 112 * arc,
            left: interpolate(from.left, to.left) - Math.min(136, from.width * .18) * arc,
            width: interpolate(from.width, to.width) * (1 + .105 * arc),
            height: interpolate(from.height, to.height) * (1 + .105 * arc),
            transformPerspective: 1300,
            rotationY: departure.yaw * (1 - t) + 21 * arc + 12 * turn,
            rotationX: departure.pitch * (1 - t) + 21 * arc,
            rotationZ: departure.roll * (1 - t) - 9 * arc,
            scale: interpolate(departure.scale, 1),
          });
        };
        resetFlight = () => {
          flight.style.display = "";
          media.style.visibility = "";
          frame.style.visibility = "";
          controls.style.visibility = "";
          copy.style.opacity = "";
          title.style.opacity = "";
          copy.inert = false;
          for (const property of ["yaw", "pitch", "roll", "scale"]) media.style.removeProperty(`--plate-${property}`);
        };
        ScrollTrigger.create({
          trigger: comparison,
          start: "top 97%",
          end: () => {
            const margin = parseFloat(getComputedStyle(comparison).scrollMarginTop) || 0;
            return `top top+=${Math.max(window.innerHeight * .12, margin + 4)}`;
          },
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
    const enter = () => {
      window.history.pushState({}, "", next);
      setPath(next);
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
        <Suspense fallback={<p className="console-opening" role="status">Открываем пульт…</p>}>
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
