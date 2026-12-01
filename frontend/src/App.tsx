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
  const [wide, setWide] = useState(() => window.matchMedia("(min-width: 821px)").matches);
  const [layersWide, setLayersWide] = useState(() => window.matchMedia("(min-width: 1200px)").matches);
  const [activeLayer, setActiveLayer] = useState<LayerMode>("original");
  const [handoffComplete, setHandoffComplete] = useState(false);
  const [layersPast, setLayersPast] = useState(false);
  const { setting, setSetting, level, webgl, onSlowFrame } = useGraphicsQuality();
  const progress = useRef(0);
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
    if (path !== "/" || reduced || !wide || level === "low") return;
    const start = () => setSceneEnabled(true);
    const idle = window.requestIdleCallback
      ? window.requestIdleCallback(start, { timeout: 900 })
      : window.setTimeout(start, 250);
    return () => {
      if (window.cancelIdleCallback) window.cancelIdleCallback(idle);
      else window.clearTimeout(idle);
    };
  }, [path, reduced, wide, level]);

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

    const ctx = gsap.context(() => {
      const intro = gsap.timeline({ defaults: { ease: "power4.out" } });
      intro
        .from(".hero-new h1", { y: 34, opacity: 0, duration: 1, ease: "power3.out" })
        .from(".hero-new-cta", { y: 16, opacity: 0, duration: 0.75 }, 0.3)
        .from(".hero-new-controls", { y: 12, opacity: 0, duration: 0.7 }, 0.45);

      const depth = gsap.timeline({
        defaults: { ease: "none" },
        scrollTrigger: {
          trigger: ".hero-new",
          start: "top top",
          end: "bottom 55%",
          scrub: 0.7,
        },
      });
      depth
        .to(".hero-new-copy", { yPercent: -8, opacity: 0, ease: "none" }, 0)
        .to(".hero-new-controls", { opacity: 0, ease: "none" }, 0)
        .to(".hero-new-shade", { opacity: 0.8, ease: "none" }, 0);

      const flight = document.getElementById("hero-flight");
        const heroMedia = document.querySelector<HTMLElement>(".hero-new-media");
        const layersSection = document.getElementById("layers");
        const layersFrame = document.querySelector<HTMLElement>("#layers .layers-frame");
        const flightTarget = document.querySelector<HTMLElement>("#layers .layers-print");
      if (
          flight &&
          heroMedia &&
          layersSection &&
          layersFrame &&
          flightTarget &&
        window.matchMedia("(min-width: 821px)").matches
      ) {
        let startRect: DOMRect | null = null;
        const setFlight = (progress: number) => {
          const heroCopy = document.querySelector<HTMLElement>(".hero-new-copy");
          const heroControls = document.querySelector<HTMLElement>(".hero-new-controls");
          const layerHead = document.querySelector<HTMLElement>(".layers-head");
          const layerToolbar = document.querySelector<HTMLElement>(".layers-toolbar");
          if (progress < 0.015) {
            flight.style.display = "none";
            heroMedia.style.visibility = "visible";
            layersFrame.style.visibility = "hidden";
            flightTarget.style.visibility = "visible";
            if (heroCopy) heroCopy.style.opacity = "";
            if (heroControls) {
              heroControls.style.opacity = "";
              heroControls.style.pointerEvents = "";
            }
            startRect = heroMedia.getBoundingClientRect();
            if (layerHead) layerHead.style.opacity = "";
            if (layerToolbar) layerToolbar.style.opacity = "";
            if (layerToolbar) layerToolbar.style.pointerEvents = "";
            return;
          }
          const rect = flightTarget.getBoundingClientRect();
          heroMedia.style.visibility = "hidden";
          if (heroControls) {
            heroControls.style.opacity = "0";
            heroControls.style.pointerEvents = "none";
          }
          if (progress > 0.985) {
            flight.style.display = "none";
            layersFrame.style.visibility = "visible";
            flightTarget.style.visibility = "visible";
            if (heroCopy) heroCopy.style.opacity = "0";
            if (layerHead) layerHead.style.opacity = "1";
            if (layerToolbar) layerToolbar.style.opacity = "1";
            if (layerToolbar) layerToolbar.style.pointerEvents = "";
            return;
          }
          flightTarget.style.visibility = "hidden";
          // Keep the destination UI out of the way until the traveling image
          // has landed; otherwise its controls sit dimly behind the clone.
          layersFrame.style.visibility = progress > 0.88 ? "visible" : "hidden";
          flight.style.display = "block";
          if (heroCopy) {
            heroCopy.style.opacity = String(1 - gsap.parseEase("power2.inOut")(Math.min(1, progress / 0.18)));
            heroCopy.style.pointerEvents = progress > 0.12 ? "none" : "";
          }
          const controlsIn = gsap.parseEase("power2.inOut")(Math.max(0, Math.min(1, (progress - 0.88) / 0.09)));
          if (layerHead) layerHead.style.opacity = String(controlsIn);
          if (layerToolbar) {
            layerToolbar.style.opacity = String(controlsIn);
            layerToolbar.style.pointerEvents = progress > 0.985 ? "" : "none";
          }
          const shade = flight.querySelector<HTMLElement>(".hero-flight-shade");
          if (shade) shade.style.opacity = String(0.12 * (1 - progress));
          // Hold the photo in its initial viewport position, then carry that
          // rectangle to the viewer. Using the live hero rect makes the image
          // scroll away before it starts moving.
          const eased = gsap.parseEase("power2.inOut")(progress);
          const sectionRect = layersSection.getBoundingClientRect();
          const targetTop = rect.top - sectionRect.top + window.innerHeight * 0.2;
          const from = startRect ?? heroMedia.getBoundingClientRect();
          gsap.set(flight, {
            top: from.top + (targetTop - from.top) * eased,
            left: from.left + (rect.left - from.left) * eased,
            width: from.width + (rect.width - from.width) * eased,
            height: from.height + (rect.height - from.height) * eased,
          });
        };
        setFlight(0);
        ScrollTrigger.create({
          trigger: "#layers",
          start: "top bottom",
          end: "top 20%",
          onUpdate: (self) => setFlight(self.progress),
          onRefresh: (self) => setFlight(self.progress),
        });
      }

      gsap.fromTo(
        ".specimen",
        { y: 62, scale: 1.055 },
        {
          y: 0,
          scale: 1,
          ease: "none",
          scrollTrigger: {
            trigger: "#matter",
            start: "top 94%",
            end: "top 34%",
            scrub: 0.8,
          },
        },
      );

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

      ScrollTrigger.create({
        trigger: root,
        start: "top top",
        end: "bottom bottom",
        scrub: true,
        onUpdate: (self) => {
          progress.current = self.progress;
        },
      });
    }, root);

    const refresh = () => ScrollTrigger.refresh();
    document.fonts.ready.then(refresh).catch(() => undefined);
    window.addEventListener("resize", refresh, { passive: true });

    return () => {
      window.removeEventListener("resize", refresh);
      ctx.revert();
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
    progress.current = 0;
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

  return (
    <>
      <a
        className="skip-link"
        href={isConsole ? "#main" : isLanding ? "#matter" : "#result-panel"}
      >
        Перейти к содержимому
      </a>
      {isLanding && !(sceneEnabled && wide && !reduced && !sceneFailed && level !== "low") && (
        <div className="scene-canvas">
          <SceneFallback />
        </div>
      )}
      {isLanding && sceneEnabled && wide && !reduced && !sceneFailed && level !== "low" && (
        <Suspense fallback={<div className="scene-canvas" aria-hidden="true" />}>
          <SceneCanvas
            progress={progress}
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
      )}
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
