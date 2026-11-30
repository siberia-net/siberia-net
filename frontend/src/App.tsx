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
        .from(".hero-title .letter", {
          yPercent: 110,
          rotate: 2,
          stagger: 0.045,
          duration: 1.05,
        })
        .from(
          ".hero-sub, .hero-cta",
          { y: 18, stagger: 0.08, duration: 0.75 },
          0.3,
        )
        .from(
          ".hero-object",
          { x: 26, opacity: 0, duration: 1.1, ease: "power3.out" },
          0.18,
        );

      gsap.to(".hero-title", {
        yPercent: -14,
        ease: "none",
        scrollTrigger: {
          trigger: ".hero",
          start: "top top",
          end: "bottom top",
          scrub: true,
        },
      });

      const depth = gsap.timeline({
        defaults: { ease: "none" },
        scrollTrigger: {
          trigger: ".hero",
          start: "top top",
          end: "bottom 12%",
          scrub: 0.7,
        },
      });
      depth
        .to(
          ".hero-object",
          { yPercent: 7, scale: 1.07, ease: "none" },
          0,
        )
        .to(
          ".hero-plate",
          {
            rotateY: 0,
            rotateX: 0,
            rotateZ: 0,
            scale: 1.015,
            ease: "none",
          },
          0,
        )
        .fromTo(
          ".hero-plate-light i",
          { xPercent: -20, opacity: 0 },
          { xPercent: 420, opacity: 1, ease: "none" },
          0,
        )
        .to(".hero-plate-light i", { opacity: 0, duration: 0.22 }, 0.78)
        .to(".hero-object", { opacity: 0, duration: 0.16 }, 0.84);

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
  }, [path, reduced]);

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
            layers3d={layers3d}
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
