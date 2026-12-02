import { useState, type CSSProperties, type MouseEvent, type PointerEvent } from "react";
import { CompareSlider } from "./CompareSlider";
import { Gallery } from "./Gallery";
import { LayerToggle } from "./LayerToggle";
import { GALLERY } from "../lib/gallery";
import { DEMO_IMAGES, type LayerMode } from "../lib/layers";

type Props = {
  onOpenAnalyzer: () => void;
  activeLayer: LayerMode;
  onLayerChange: (mode: LayerMode) => void;
};

const hazeExample = GALLERY.find((item) => item.id === "haze");

const EXPLANATIONS: Record<LayerMode, string> = {
  original: "Классификатор оценивает весь снимок.",
  frames: "Детектор отметил область как дым. Этот кадр требует проверки человеком.",
  vegetation: "Маска оценивает растительность по цвету RGB.",
};

export function LandingPage({ onOpenAnalyzer: open, activeLayer, onLayerChange }: Props) {
  const [zoom, setZoom] = useState(false);
  const [compareOverride, setCompare] = useState<boolean | null>(null);
  const [explanation, setExplanation] = useState<LayerMode>("original");
  const compare = compareOverride ?? activeLayer !== "vegetation";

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
    target.scrollIntoView({ behavior: "smooth" });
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

  return (
    <main id="experience">
      <section className="hero-new" id="top">
        <div className="hero-new-copy">
          <h1>Разбор <em>снимка</em></h1>
          <p>Дым, огонь и растительность. Анализ на вашем компьютере.</p>
          <button className="hero-new-cta" onClick={open}>
            Анализировать фото
            <svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor"><path d="M4 12h15m-6-6 6 6-6 6" /></svg>
          </button>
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



      <Gallery />

      {hazeExample && (
        <section className="scene-section shell" id="matter">
          <div className="matter-grid">
            <div className="matter-copy">
              <h2 className="display display-xl">
                Как читать <em>результат</em>
              </h2>
              <LayerToggle value={explanation} onChange={setExplanation} label="Как читать разметку" />
              <p className="body-copy optical-explanation" aria-live="polite">{EXPLANATIONS[explanation]}</p>
            </div>

            <figure className="study-example">
              <div className="study-print">
                <img src={hazeExample.images.original} alt={hazeExample.title} loading="lazy" decoding="async" />
                {hazeExample.images.frames && <img className={`hero-new-layer${explanation === "frames" ? " is-visible" : ""}`} src={hazeExample.images.frames} alt="" loading="lazy" decoding="async" />}
                {hazeExample.images.vegetation && <img className={`hero-new-layer${explanation === "vegetation" ? " is-visible" : ""}`} src={hazeExample.images.vegetation} alt="" loading="lazy" decoding="async" />}
              </div>
              <figcaption>{hazeExample.source.replace(" PublicDataset", " · ")}</figcaption>
            </figure>
          </div>
        </section>
      )}

      <section className="method-summary" id="method">
        <div className="shell method-grid">
          <h2 className="display display-lg">Снимок остаётся <em>у вас</em></h2>
          <div className="method-content">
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
        </div>
      </section>

      <footer className="footer shell">
        <span className="brand-word">KARDON</span>
      </footer>
    </main>
  );
}
