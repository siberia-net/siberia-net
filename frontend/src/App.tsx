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
import { useGraphicsQuality } from "./lib/quality";
import type { LayerMode } from "./lib/layers";

gsap.registerPlugin(ScrollTrigger);

function readPath(): string {
  const value = window.location.pathname.replace(/\/+$/, "");
  return value === "/app" ? "/app" : "/";
}

export default function App() {
  const [path, setPath] = useState(readPath);
  const [reduced, setReduced] = useState(
    () => window.matchMedia("(prefers-reduced-motion: reduce)").matches,
  );
  const [sceneFailed, setSceneFailed] = useState(false);
  const [sceneEnabled, setSceneEnabled] = useState(false);
  const [sceneReady, setSceneReady] = useState(false);
  const [handoffComplete, setHandoffComplete] = useState(false);
  const [activeLayer, setActiveLayer] = useState<LayerMode>("frames");
  const [wide, setWide] = useState(() => window.matchMedia("(min-width: 1200px)").matches);
  const { level, webgl, onSlowFrame } = useGraphicsQuality();
  const progress = useRef(0);
  const handoff = useRef<{ left: number; top: number; width: number; height: number } | null>(
    null,
  );
  const veil = useRef<HTMLDivElement>(null);
  const lastPointer = useRef({ x: window.innerWidth / 2, y: window.innerHeight * 0.6 });
  const transitioning = useRef(false);

  useEffect(() => {
    const media = window.matchMedia("(prefers-reduced-motion: reduce)");
    const update = () => setReduced(media.matches);
    media.addEventListener("change", update);
    const layout = window.matchMedia("(min-width: 1200px)");
    const updateLayout = () => setWide(layout.matches);
    layout.addEventListener("change", updateLayout);
    return () => {
      media.removeEventListener("change", update);
      layout.removeEventListener("change", updateLayout);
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
    setSceneReady(false);
    setSceneFailed(false);
    setHandoffComplete(false);
  }, [path, reduced, wide, level]);

  useEffect(() => {
    if (path !== "/") {
      handoff.current = null;
      return;
    }
    let frame = 0;
    const measure = () => {
      frame = 0;
      const element = document.querySelector(".example-media");
      if (!element) {
        handoff.current = null;
        return;
      }
      const rect = element.getBoundingClientRect();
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
    window.addEventListener("scroll", schedule, { passive: true });
    window.addEventListener("resize", schedule);
    return () => {
      if (frame) window.cancelAnimationFrame(frame);
      window.removeEventListener("scroll", schedule);
      window.removeEventListener("resize", schedule);
      handoff.current = null;
    };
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
          ".hero-lead, .hero-actions, .hero-visual",
          { y: 18, stagger: 0.06, duration: 0.75 },
          0.3,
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

      gsap.from(".method-steps > div", {
        y: 20,
        opacity: 0,
        stagger: 0.08,
        duration: 0.65,
        ease: "power3.out",
        scrollTrigger: { trigger: ".method-steps", start: "top 78%" },
      });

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

  const commit = (next: string) => {
    if (next !== readPath()) {
      window.history.pushState({}, "", next);
    }
    setPath(next);
    progress.current = 0;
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

  return (
    <>
      <a className="skip-link" href={isLanding ? "#top" : "#result-panel"}>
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
            active={activeLayer}
            handoff={handoff}
            onHandoff={setHandoffComplete}
            onReady={() => setSceneReady(true)}
          />
        </Suspense>
      )}
      <Header mode={isLanding ? "landing" : "analyzer"} onNavigate={navigate} />
      {isLanding ? (
        <LandingPage
          onOpenAnalyzer={() => navigate("/app")}
          active={activeLayer}
          onLayer={setActiveLayer}
          sceneLive={sceneEnabled && wide && !reduced && !sceneFailed && level !== "low" && sceneReady}
          handoffComplete={handoffComplete}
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
