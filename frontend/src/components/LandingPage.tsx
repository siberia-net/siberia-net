import { useEffect, useRef, useState, type CSSProperties, type MouseEvent, type PointerEvent, lazy, Suspense } from "react";
import { gsap } from "gsap";
import { CompareSlider } from "./CompareSlider";
import { Gallery } from "./Gallery";
import { LayerToggle } from "./LayerToggle";
import { ResultStudy } from "./ResultStudy";
import { PhotoInspection } from "./PhotoInspection";
import { useLandingScroll } from "./useLandingScroll";
import { useMagnetic } from "./ExperienceLayer";
import { Deliverables, IndustrySpreads, ObjectsDemo, ReviewDemo, TaskSwitch, TwoVisits } from "./LandingSections";
import { DEMO_IMAGES, type LayerMode } from "../lib/layers";

const LivingField = lazy(() =>
  import("./LivingField").then((module) => ({ default: module.LivingField })),
);

type Props = {
  onOpenAnalyzer: () => void;
  onOpenAgro: () => void;
  activeLayer: LayerMode;
  onLayerChange: (mode: LayerMode) => void;
};

export function LandingPage({ onOpenAnalyzer: open, onOpenAgro, activeLayer, onLayerChange }: Props) {
  const page = useRef<HTMLElement>(null);
  useLandingScroll(page);
  const primaryCta = useMagnetic<HTMLAnchorElement>(0.16);
  const [zoom, setZoom] = useState(false);
  const [compareOverride, setCompare] = useState<boolean | null>(null);
  const comparisonScroll = useRef<gsap.core.Tween | null>(null);
  const [filmOpened, setFilmOpened] = useState(false);
  const film = useRef<HTMLVideoElement>(null);
  const compare = compareOverride ?? activeLayer !== "vegetation";

  useEffect(() => () => { comparisonScroll.current?.kill(); }, []);
  useEffect(() => {
    const target = document.getElementById(window.location.hash.slice(1));
    if (target?.closest("#experience")) target.scrollIntoView({ block: "start", behavior: "instant" });
  }, []);

  const selectHeroLayer = (next: LayerMode) => {
    onLayerChange(next);
    setCompare(null);
    setZoom(false);
  };

  const openComparison = (event: MouseEvent<HTMLAnchorElement>) => {
    setZoom(false);
    setCompare(true);
    if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey ||
      !window.matchMedia("(min-width: 821px) and (prefers-reduced-motion: no-preference)").matches) return;
    const target = document.getElementById("layers");
    if (!target) return;
    event.preventDefault();
    if (window.location.hash !== "#layers") window.history.pushState(null, "", "#layers");
    target.focus({ preventScroll: true });
    const scrollMargin = parseFloat(getComputedStyle(target).scrollMarginTop) || 0;
    comparisonScroll.current?.kill();
    comparisonScroll.current = gsap.to(window, {
      scrollTo: { y: target, offsetY: scrollMargin, autoKill: true },
      duration: document.querySelector<HTMLElement>(".hero-bridge")?.offsetHeight ? 4.1 : 2.2,
      ease: "sine.inOut",
    });
  };

  const movePhoto = (event: PointerEvent<HTMLDivElement>) => {
    if (event.pointerType !== "mouse" || !window.matchMedia("(prefers-reduced-motion: no-preference)").matches) return;
    const plate = event.currentTarget;
    const rect = plate.getBoundingClientRect();
    const x = (event.clientX - rect.left) / rect.width;
    const y = (event.clientY - rect.top) / rect.height;
    plate.style.setProperty("--plate-x", `${(0.5 - y) * 7}deg`);
    plate.style.setProperty("--plate-y", `${(x - 0.5) * 9}deg`);
    plate.style.setProperty("--plate-light", `${x * 100}%`);
  };

  const moveHero = (event: PointerEvent<HTMLElement>) => {
    if (event.pointerType !== "mouse" || !window.matchMedia("(prefers-reduced-motion: no-preference)").matches) return;
    const rect = event.currentTarget.getBoundingClientRect();
    const x = (event.clientX - rect.left) / rect.width - 0.5;
    const y = (event.clientY - rect.top) / rect.height - 0.5;
    event.currentTarget.style.setProperty("--hero-x", x.toFixed(3));
    event.currentTarget.style.setProperty("--hero-y", y.toFixed(3));
  };

  const resetHero = (event: PointerEvent<HTMLElement>) => {
    event.currentTarget.style.setProperty("--hero-x", "0");
    event.currentTarget.style.setProperty("--hero-y", "0");
  };

  const goReport = () => {
    const behavior = window.matchMedia("(prefers-reduced-motion: reduce)").matches ? "instant" : "smooth";
    document.getElementById("deliverables")?.scrollIntoView({ behavior });
  };

  return (
    <main id="experience" ref={page}>
      <div className="landing-scroll-progress" aria-hidden="true" />
      <section className="hero-new" id="top" onPointerMove={moveHero} onPointerLeave={resetHero}>
        <Suspense fallback={null}>
          <LivingField />
        </Suspense>
        <h1 className="hero-title">Снимки <em>с БПЛА</em></h1>
        <div className="hero-new-copy">
          <p>Разберите снимки, проверьте находки и соберите отчёт по осмотру на своём компьютере.</p>
          <div className="hero-actions">
            <a className="hero-new-cta" href="/workspace?demo=1" ref={primaryCta}>
              Открыть демопроект
              <svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor"><path d="M4 12h15m-6-6 6 6-6 6" /></svg>
            </a>
            <button className="hero-secondary" onClick={goReport}>Пример отчёта</button>
            <button className="hero-secondary" onClick={onOpenAgro}>Агро-планировщик</button>
          </div>
        </div>

        <div className="hero-figure">
          <div
            className="hero-new-media"
            onPointerMove={movePhoto}
            onPointerLeave={({ currentTarget }) => {
              currentTarget.style.removeProperty("--plate-x");
              currentTarget.style.removeProperty("--plate-y");
              currentTarget.style.removeProperty("--plate-light");
            }}
          >
            <div className="hero-photo-surface">
              <span className="optical-glass" aria-hidden="true" />
              <div className="optical-photo">
                <img
                  className="hero-new-base"
                  src={DEMO_IMAGES.original}
                  alt="Демонстрационный кадр с дымом на склоне"
                  width={1280}
                  height={960}
                  loading="eager"
                  fetchPriority="high"
                />
                <img
                  className={`hero-new-layer${activeLayer === "frames" ? " is-visible" : ""}`}
                  src={DEMO_IMAGES.frames}
                  alt=""
                  aria-hidden="true"
                />
                <img
                  className={`hero-new-layer${activeLayer === "vegetation" ? " is-visible" : ""}`}
                  src={DEMO_IMAGES.vegetation}
                  alt=""
                  aria-hidden="true"
                />
              </div>
            </div>
          </div>
          <div className="hero-new-controls optical-controls">
            <LayerToggle value={activeLayer} onChange={selectHeroLayer} label="Слои на первом экране" />
            <a className="optical-jump" href="#layers" onClick={openComparison}>Сравнить кадр <span aria-hidden="true">↓</span></a>
          </div>
        </div>

        <div className="hero-flight" data-compare={compare} data-layer={activeLayer} aria-hidden="true">
          <span className="optical-glass" />
          <div className="optical-photo">
            <img src={DEMO_IMAGES.original} alt="" />
            <img
              className={`hero-new-layer flight-frames${activeLayer === "frames" ? " is-visible" : ""}`}
              src={DEMO_IMAGES.frames}
              alt=""
            />
            <img
              className={`hero-new-layer${activeLayer === "vegetation" ? " is-visible" : ""}`}
              src={DEMO_IMAGES.vegetation}
              alt=""
            />
            <span className="compare-handle flight-divider" />
          </div>
        </div>
      </section>

      <div className="hero-bridge" aria-hidden="true" />

      <section className="layers shell" id="layers" tabIndex={-1}>
        <div className="layers-head">
          <h2 className="display display-lg">
            Оригинал <em>и разметка</em>
          </h2>
          <p className="body-copy">
            Сравните оригинал с разметкой и приблизьте область, где детектор нашёл дым.
          </p>
          <dl className="layers-evidence">
            <div><dt>Дым · оценка кадра</dt><dd>59,1%</dd></div>
            <div><dt>Уверенность в рамке</dt><dd>92,4%</dd></div>
            <div><dt>Огонь · оценка кадра</dt><dd>7,7%</dd></div>
          </dl>
        </div>

        <div className="layers-work">
          <div className="layers-frame">
            <div
              className={`layers-print${zoom && !compare ? " is-zoomed" : ""}${compare ? " is-compare" : ""}`}
              style={
                {
                  "--zoom": zoom && !compare ? 1.5 : 1,
                  "--origin-x": "58%",
                  "--origin-y": "0%",
                } as CSSProperties
              }
            >
              {compare ? (
                <CompareSlider
                  before="/media/sample-smoke.webp"
                  after="/media/sample-smoke-annotated.webp"
                  altBefore="Демонстрационный кадр с дымом на склоне"
                  altAfter="Кадр с рамками детектора дыма"
                  beforeLabel="Оригинал"
                  afterLabel="Рамки"
                  initial={50}
                />
              ) : (
                <>
                  <img
                    className="layers-layer is-base"
                    src={DEMO_IMAGES.original}
                    alt="Демонстрационный кадр с дымом"
                  />
                  <img
                    className={`layers-layer${activeLayer === "frames" ? " is-visible" : ""}`}
                    src={DEMO_IMAGES.frames}
                    alt=""
                    aria-hidden="true"
                  />
                  <img
                    className={`layers-layer${activeLayer === "vegetation" ? " is-visible" : ""}`}
                    src={DEMO_IMAGES.vegetation}
                    alt=""
                    aria-hidden="true"
                  />
                </>
              )}
            </div>
            <div className="layers-toolbar optical-controls">
              <LayerToggle value={activeLayer} onChange={(next) => {
                onLayerChange(next);
                setCompare(false);
                setZoom(false);
              }} label="Слои в просмотрщике" />

              <div className="layers-actions">
                {!compare && (
                  <button
                    className="btn"
                    type="button"
                    onClick={() => {
                      setZoom((v) => !v);
                      if (!zoom) onLayerChange("frames");
                    }}
                  >
                    {zoom ? "Вернуться к кадру" : "Рассмотреть рамку"}
                  </button>
                )}
                <button
                  className="btn btn-primary"
                  type="button"
                  aria-pressed={compare}
                  onClick={() => { setZoom(false); setCompare(!compare); }}
                >
                  {compare ? "К кадру" : "Сравнить"}
                </button>
              </div>
            </div>
          </div>
          <div className="layers-caption mono">
            <span>D-Fire PublicDataset01276 · CC0</span>
            <span>{compare ? "граница сравнения" : zoom ? "фрагмент детекции" : "весь кадр"}</span>
          </div>
        </div>
      </section>

      <TaskSwitch />

      <IndustrySpreads />

      <PhotoInspection />

      <ReviewDemo />

      <ObjectsDemo />

      <Gallery />

      <TwoVisits />

      <ResultStudy />

      <Deliverables />

      <section className="method-summary" id="method">
        <div className="shell method-grid">
          <div className="method-content">
            <h2 className="display display-lg">Снимок остаётся <em>у вас</em></h2>
            <p className="body-copy">Анализ выполняется на вашем компьютере. Отчёт можно сохранить в PDF или JSON.</p>
            <button type="button" className="hero-new-cta" onClick={open}>Анализировать фото <span aria-hidden="true">↗</span></button>
            <details>
              <summary>Модели и технические детали</summary>
              <p>Классификатор оценивает весь снимок, детектор выделяет области огня и дыма, а индексы RGB оценивают растительность. Python запускает модели ONNX и сохраняет результаты локально в SQLite.</p>
              <dl className="spec-list">
                <div><dt>Сцена</dt><dd>PyroVision RexNet1.0x</dd></div>
                <div><dt>Огонь и дым</dt><dd>ViT-B/16</dd></div>
                <div><dt>Локализация</dt><dd>RetinaNet-R50-FPN</dd></div>
                <div><dt>Растительность</dt><dd>ExG / VARI / GLI</dd></div>
              </dl>
              <p>Модели учебные. Отсутствие сигнала не доказывает отсутствие пожара.</p>
            </details>
          </div>
          <figure className="method-film">
            <div className="method-film-player">
              <video
                ref={film}
                controls={filmOpened}
                tabIndex={filmOpened ? 0 : -1}
                playsInline
                preload="none"
                width={720}
                height={590}
                poster="/media/analysis-film-poster.webp"
                aria-label="Демонстрация сравнения и слоёв в анализаторе"
              >
                <source src="/media/analysis-film.mp4" type="video/mp4" />
              </video>
              {!filmOpened && (
                <button type="button" className="method-film-play" aria-label="Воспроизвести демонстрацию" onClick={() => {
                  const player = film.current;
                  if (!player) return;
                  setFilmOpened(true);
                  void player.play().catch(() => undefined);
                  requestAnimationFrame(() => player.focus({ preventScroll: true }));
                }}>
                  <svg aria-hidden="true" viewBox="0 0 24 24" fill="currentColor"><path d="M8 5v14l11-7z" /></svg>
                </button>
              )}
            </div>
            <figcaption>Сравнение и слои в анализаторе · 7 с</figcaption>
          </figure>
        </div>
      </section>

      <section className="landing-final">
        <div className="shell">
          <p className="mono">Кабинет KARDON</p>
          <h2 className="display display-xl">От первого кадра <em>до отчёта</em></h2>
          <p className="body-copy">
            Проект, серия, очередь проверки, сравнение и выгрузка — в одном
            локальном рабочем пространстве.
          </p>
          <div className="landing-final-actions">
            <a className="hero-new-cta" href="/workspace?demo=1">Открыть демопроект</a>
            <a className="hero-secondary" href="/workspace?section=analysis&tab=frame">Загрузить свой снимок</a>
          </div>
        </div>
      </section>

      <footer className="footer shell">
        <span className="brand-word">KARDON</span>
      </footer>
    </main>
  );
}
