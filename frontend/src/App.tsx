import { Suspense, lazy, useEffect, useRef, useState } from "react";
import { AnalyzerPage } from "./components/AnalyzerPage";
import { Header } from "./components/Header";
import { SceneFallback } from "./components/SceneFallback";
import { ShowcasePage } from "./components/ShowcasePage";
import { useGraphicsQuality } from "./lib/quality";

const ConsolePage = lazy(() =>
  import("./components/ConsolePage").then((module) => ({ default: module.ConsolePage })),
);
const SceneCanvas = lazy(() =>
  import("./components/SceneCanvas").then((module) => ({ default: module.SceneCanvas })),
);

type Screen = "/" | "/console" | "/app";

const titles: Record<Screen, string> = {
  "/": "KARDON — материя сектора",
  "/console": "KARDON — пульт оператора",
  "/app": "KARDON — анализатор кадра",
};

function readScreen(): Screen {
  const value = window.location.pathname.replace(/\/+$/, "") || "/";
  if (value === "/console" || value === "/app") return value;
  return "/";
}

export default function App() {
  const [screen, setScreen] = useState<Screen>(readScreen);
  const [reduced, setReduced] = useState(
    () => window.matchMedia("(prefers-reduced-motion: reduce)").matches,
  );
  const [wide, setWide] = useState(() => window.innerWidth >= 821);
  const [sceneReady, setSceneReady] = useState(false);
  const [sceneFailed, setSceneFailed] = useState(false);
  const { setting, setSetting, level, webgl, onSlowFrame } = useGraphicsQuality();
  const progress = useRef(0);

  useEffect(() => {
    const motion = window.matchMedia("(prefers-reduced-motion: reduce)");
    const viewport = window.matchMedia("(min-width: 821px)");
    const onMotion = () => setReduced(motion.matches);
    const onViewport = () => setWide(viewport.matches);
    motion.addEventListener("change", onMotion);
    viewport.addEventListener("change", onViewport);
    const onPop = () => setScreen(readScreen());
    window.addEventListener("popstate", onPop);
    return () => {
      motion.removeEventListener("change", onMotion);
      viewport.removeEventListener("change", onViewport);
      window.removeEventListener("popstate", onPop);
    };
  }, []);

  useEffect(() => {
    document.title = titles[screen];
  }, [screen]);

  useEffect(() => {
    if (screen !== "/") {
      setSceneReady(false);
      return;
    }
    if (reduced || !wide || level === "low" || !webgl) {
      setSceneReady(false);
      return;
    }
    const timer = window.setTimeout(() => setSceneReady(true), 450);
    return () => window.clearTimeout(timer);
  }, [screen, reduced, wide, level, webgl]);

  const navigate = (next: string) => {
    const target: Screen = next === "/console" || next === "/app" ? next : "/";
    if (target === screen) {
      window.scrollTo({ top: 0, behavior: "auto" });
      return;
    }
    window.history.pushState({}, "", target);
    setScreen(target);
    window.scrollTo({ top: 0, behavior: "auto" });
  };

  const showScene = screen === "/" && webgl;

  return (
    <>
      <a className="skip-link" href="#main">
        Перейти к содержанию
      </a>

      {showScene &&
        (sceneReady && !sceneFailed ? (
          <Suspense fallback={null}>
            <SceneCanvas
              progress={progress}
              quality={level}
              reduced={reduced}
              webgl={webgl}
              onSlowFrame={onSlowFrame}
              onFailure={() => setSceneFailed(true)}
              paused={false}
            />
          </Suspense>
        ) : (
          <SceneFallback />
        ))}

      {screen === "/" && (
        <>
          <Header
            mode="landing"
            onNavigate={navigate}
            quality={setting}
            onQuality={setSetting}
          />
          <ShowcasePage onNavigate={navigate} />
        </>
      )}

      {screen === "/console" && (
        <Suspense fallback={<div className="k2-boot">Сверка с сектором…</div>}>
          <ConsolePage onNavigate={navigate} />
        </Suspense>
      )}

      {screen === "/app" && (
        <main className="analyzer" id="main">
          <Suspense fallback={<div className="k2-boot">Загрузка анализатора…</div>}>
            <AnalyzerPage onNavigate={navigate} />
          </Suspense>
        </main>
      )}
    </>
  );
}
