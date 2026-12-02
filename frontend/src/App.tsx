import { lazy, Suspense, useEffect, useRef, useState } from "react";
import gsap from "gsap";
import { ScrollTrigger } from "gsap/ScrollTrigger";
import Lenis from "lenis";
import { AnalyzerPage } from "./components/AnalyzerPage";
import { Header } from "./components/Header";
import { LandingPage } from "./components/LandingPage";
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
  const [wide, setWide] = useState(() => window.matchMedia("(min-width: 821px)").matches);
  const [activeLayer, setActiveLayer] = useState<LayerMode>("original");
  const { setting, setSetting } = useGraphicsQuality();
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
          const lift = Math.sin(progress * Math.PI);
          flight.style.setProperty("--flight-blend", String(t));
          gsap.set(flight, {
            top: interpolate(from.top + window.scrollY - start, to.top + window.scrollY - end),
            left: interpolate(from.left, to.left),
            width: interpolate(from.width, to.width),
            height: interpolate(from.height, to.height),
            transformPerspective: 1300,
            rotationY: yaw * (1 - t) + 7 * lift,
            rotationX: pitch * (1 - t) + 3 * lift,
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
