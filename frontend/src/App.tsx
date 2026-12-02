import { lazy, Suspense, useEffect, useRef, useState } from "react";
import gsap from "gsap";
import { ScrollTrigger } from "gsap/ScrollTrigger";
import Lenis from "lenis";
import { AnalyzerPage } from "./components/AnalyzerPage";
import { Header } from "./components/Header";
import { LandingPage } from "./components/LandingPage";
import { SceneFallback } from "./components/SceneFallback";
const SceneCanvas = lazy(() =>
  import("./components/SceneCanvas").then((module) => ({ default: module.SceneCanvas })),
);
const ConsolePage = lazy(() =>
  import("./components/ConsolePage").then((module) => ({ default: module.ConsolePage })),
);
import { useGraphicsQuality } from "./lib/quality";
import type { LayerMode } from "./lib/layers";

gsap.registerPlugin(ScrollTrigger);

const planetProgress = { current: 0.99 };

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
  const [sceneFailed, setSceneFailed] = useState(false);
  const [sceneEnabled, setSceneEnabled] = useState(false);
  const [planetSpinning, setPlanetSpinning] = useState(true);
  const [planetAngle, setPlanetAngle] = useState(0);
  const [wide, setWide] = useState(() => window.matchMedia("(min-width: 821px)").matches);
  const [layersWide, setLayersWide] = useState(() => window.matchMedia("(min-width: 1200px)").matches);
  const [activeLayer, setActiveLayer] = useState<LayerMode>("original");
  const [handoffComplete, setHandoffComplete] = useState(false);
  const [layersPast, setLayersPast] = useState(false);
  const { setting, setSetting, level, webgl, onSlowFrame } = useGraphicsQuality();
  const layerProgress = useRef(0);
  const handoff = useRef<{ left: number; top: number; width: number; height: number } | null>(null);
  const veil = useRef<HTMLDivElement>(null);
  const lastPointer = useRef({ x: window.innerWidth / 2, y: window.innerHeight * 0.6 });
  const transitioning = useRef(false);

  useEffect(() => {
    const media = window.matchMedia("(prefers-reduced-motion: reduce)");
    const update = () => setReduced(media.matches);
    media.addEventListener("change", update);
    const layout = window.matchMedia("(min-width: 821px)");
    const updateLayout = () => setWide(layout.matches);
    layout.addEventListener("change", updateLayout);
    const layers = window.matchMedia("(min-width: 1200px)");
    const updateLayers = () => setLayersWide(layers.matches);
    layers.addEventListener("change", updateLayers);
    return () => {
      media.removeEventListener("change", update);
      layout.removeEventListener("change", updateLayout);
      layers.removeEventListener("change", updateLayers);
    };
  }, []);

  useEffect(() => {
    const track = (event: PointerEvent) => {
      lastPointer.current = { x: event.clientX, y: event.clientY };
    };
    window.addEventListener("pointerdown", track, { passive: true });
    return () => window.removeEventListener("pointerdown", track);
  }, []);

  useEffect(() => {
    if (path !== "/") {
      handoff.current = null;
      return;
    }
    let frame = 0;
    const measure = () => {
      frame = 0;
      const media = document.querySelector<HTMLElement>("#evidence .compare");
      if (!media) {
        handoff.current = null;
        return;
      }
      const rect = media.getBoundingClientRect();
      handoff.current = {
        left: rect.left,
        top: rect.top,
        width: rect.width,
        height: rect.height,
      };
    };
    const schedule = () => {
      if (!frame) frame = window.requestAnimationFrame(measure);
    };
    measure();
    const media = document.querySelector<HTMLElement>("#evidence .compare");
    const observer = media ? new ResizeObserver(schedule) : null;
    if (media && observer) observer.observe(media);
    window.addEventListener("scroll", schedule, { passive: true });
    window.addEventListener("resize", schedule);
    document.fonts.ready.then(schedule).catch(() => undefined);
    return () => {
      if (frame) window.cancelAnimationFrame(frame);
      observer?.disconnect();
      window.removeEventListener("scroll", schedule);
      window.removeEventListener("resize", schedule);
    };
  }, [path]);

  useEffect(() => {
    if (path !== "/") {
      layerProgress.current = 0;
      setHandoffComplete(false);
      setLayersPast(false);
    }
  }, [path]);

  useEffect(() => {
    if (path !== "/") return;
    const evidence = document.getElementById("evidence");
    if (!evidence) return;
    const observer = new IntersectionObserver(
      ([entry]) => setLayersPast(entry.isIntersecting),
      { rootMargin: "0px 0px -18% 0px" },
    );
    observer.observe(evidence);
    return () => observer.disconnect();
  }, [path]);

  useEffect(() => {
    if (path !== "/" || reduced || !webgl) return;
    const planet = document.getElementById("matter-planet");
    if (!planet) return;
    const observer = new IntersectionObserver(([entry]) => setSceneEnabled(entry.isIntersecting));
    observer.observe(planet);
    return () => observer.disconnect();
  }, [path, reduced, webgl]);

  useEffect(() => {
    const onPop = () => setPath(readPath());
    window.addEventListener("popstate", onPop);
    return () => window.removeEventListener("popstate", onPop);
  }, []);

  useEffect(() => {
    if (path !== "/" || reduced) return;

    const root = document.getElementById("experience");
    if (!root) return;

    const lenis = new Lenis({
      duration: 1.05,
      smoothWheel: true,
      touchMultiplier: 1.15,
    });
    const tick = (time: number) => lenis.raf(time * 1000);
    lenis.on("scroll", ScrollTrigger.update);
    gsap.ticker.add(tick);
    gsap.ticker.lagSmoothing(0);

    let resetFlight: (() => void) | undefined;
    const ctx = gsap.context(() => {
      const flight = root.querySelector<HTMLElement>(".hero-flight");
      const media = root.querySelector<HTMLElement>(".hero-new-media");
      const copy = root.querySelector<HTMLElement>(".hero-new-copy");
      const controls = root.querySelector<HTMLElement>(".hero-new-controls");
      const frame = root.querySelector<HTMLElement>("#layers .layers-frame");
      const target = root.querySelector<HTMLElement>("#layers .layers-print");
      if (wide && flight && media && copy && controls && frame && target) {
        const ease = gsap.parseEase("power2.inOut");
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
          const lift = Math.sin(progress * Math.PI);
          gsap.set(flight, {
            top: interpolate(from.top + window.scrollY - start, to.top + window.scrollY - end),
            left: interpolate(from.left, to.left),
            width: interpolate(from.width, to.width),
            height: interpolate(from.height, to.height),
            transformPerspective: 1100,
            rotationY: -9 * lift,
            rotationX: 4 * lift,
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
          end: "top 20%",
          onUpdate: setFlight,
          onRefresh: setFlight,
        });
      }

      gsap.utils.toArray<HTMLElement>(".reveal").forEach((element) => {
        gsap.fromTo(
          element,
          { opacity: 0, y: 26 },
          {
            opacity: 1,
            y: 0,
            duration: 0.9,
            ease: "power3.out",
            scrollTrigger: { trigger: element, start: "top 84%" },
          },
        );
      });

      gsap.utils.toArray<HTMLElement>(".reveal-clip").forEach((element) => {
        gsap.fromTo(
          element,
          { clipPath: "inset(0 0 100% 0)" },
          {
            clipPath: "inset(0 0 0% 0)",
            duration: 1.1,
            ease: "power3.inOut",
            scrollTrigger: { trigger: element, start: "top 82%" },
          },
        );
      });

      gsap.from(".pipeline-step", {
        y: 18,
        opacity: 0,
        stagger: 0.09,
        duration: 0.65,
        ease: "power3.out",
        scrollTrigger: { trigger: ".pipeline", start: "top 76%" },
      });

      gsap.to(".marquee-track", {
        xPercent: -50,
        duration: 26,
        ease: "none",
        repeat: -1,
      });

      const layersRoot = document.getElementById("layers");
      const evidenceRoot = document.getElementById("evidence");
      if (layersRoot) {
        ScrollTrigger.create({
          trigger: layersRoot,
          start: "top 78%",
          endTrigger: evidenceRoot || layersRoot,
          end: evidenceRoot ? "top 58%" : "bottom 42%",
          scrub: true,
          onUpdate: (self) => {
            layerProgress.current = self.progress;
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
      lenis.destroy();
      gsap.ticker.remove(tick);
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

  const commit = (next: string) => {
    if (next !== readPath()) {
      window.history.pushState({}, "", next);
    }
    setPath(next);
    layerProgress.current = 0;
    setHandoffComplete(false);
    window.setTimeout(() => window.scrollTo(0, 0), 40);
  };

  const navigate = (next: string) => {
    if (next === path) {
      window.scrollTo({ top: 0, behavior: reduced ? "auto" : "smooth" });
      return;
    }
    if (reduced || !veil.current || transitioning.current) {
      commit(next);
      return;
    }

    transitioning.current = true;
    const { x, y } = lastPointer.current;
    const radius = Math.hypot(
      Math.max(x, window.innerWidth - x),
      Math.max(y, window.innerHeight - y),
    );
    const element = veil.current;
    gsap.set(element, {
      display: "block",
      opacity: 1,
      clipPath: `circle(0px at ${x}px ${y}px)`,
    });
    gsap
      .timeline({
        onComplete: () => {
          transitioning.current = false;
          gsap.set(element, { display: "none", opacity: 0 });
        },
      })
      .to(element, {
        clipPath: `circle(${radius}px at ${x}px ${y}px)`,
        duration: 0.58,
        ease: "power3.in",
      })
      .add(() => commit(next))
      .to(element, { opacity: 0, duration: 0.42, ease: "power2.out" }, "+=0.08");
  };

  const isLanding = path === "/";
  const isConsole = path === "/console";
  const layers3d =
    isLanding &&
    layersWide &&
    sceneEnabled &&
    wide &&
    !reduced &&
    !sceneFailed &&
    level !== "low";

  const planetLive = isLanding && sceneEnabled && webgl && !reduced && !sceneFailed;

  return (
    <>
      <a
        className="skip-link"
        href={isConsole ? "#main" : isLanding ? "#matter" : "#result-panel"}
      >
        Перейти к содержимому
      </a>
      {!isConsole && (
        <Header
          mode={isLanding ? "landing" : "analyzer"}
          onNavigate={navigate}
          quality={setting}
          onQuality={setSetting}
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
          layers3d={layers3d}
          handoffComplete={handoffComplete}
          layersPast={layersPast}
          planet={planetLive ? (
            <Suspense fallback={<SceneFallback />}>
              <SceneCanvas
                progress={planetProgress}
                spinning={planetSpinning}
                angle={planetAngle}
                quality={level}
                reduced={false}
                webgl={webgl}
                onSlowFrame={onSlowFrame}
                onFailure={() => setSceneFailed(true)}
                paused={false}
                layers3d={false}
                active={activeLayer}
                layerProgress={layerProgress}
                handoff={handoff}
                onHandoff={setHandoffComplete}
              />
            </Suspense>
          ) : <SceneFallback />}
          planetControls={planetLive && (
            <div className="planet-controls" role="group" aria-label="Вращение минерала">
              <button type="button" aria-label="Повернуть влево" onClick={() => { setPlanetSpinning(false); setPlanetAngle((value) => value - Math.PI / 3); }}>←</button>
              <button type="button" onClick={() => setPlanetSpinning((value) => !value)}>{planetSpinning ? "Пауза" : "Вращать"}</button>
              <button type="button" aria-label="Повернуть вправо" onClick={() => { setPlanetSpinning(false); setPlanetAngle((value) => value + Math.PI / 3); }}>→</button>
            </div>
          )}
        />
      ) : (
        <div className="analyzer">
          <AnalyzerPage />
        </div>
      )}
      <div className="veil" ref={veil} aria-hidden="true" />
    </>
  );
}
