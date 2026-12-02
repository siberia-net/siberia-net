import { useState, type CSSProperties, type PointerEvent } from "react";
import { CompareSlider } from "./CompareSlider";
import { Gallery } from "./Gallery";
import { LayerToggle } from "./LayerToggle";
import { DEMO_IMAGES, type LayerMode } from "../lib/layers";

type Props = {
  onOpenAnalyzer: () => void;
  activeLayer: LayerMode;
  onLayerChange: (mode: LayerMode) => void;
};

const EXPLANATIONS: Record<LayerMode, string> = {
  original: "Классификатор оценивает весь снимок.",
  frames: "Детектор выделяет предполагаемую область дыма.",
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
          <h1>Анализ<br />фотографий</h1>
          <p>Дым, огонь и растительность на одном кадре.</p>
          <button className="hero-new-cta" onClick={open}>
            Открыть анализатор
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
            <a className="optical-jump" href="#layers" onClick={() => { setZoom(false); setCompare(true); }}>Сравнить кадр <span aria-hidden="true">↓</span></a>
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
          </div>
        </div>
      </section>

      <section className="layers shell" id="layers" tabIndex={-1}>
        <div className="layers-head">
          <h2 className="display display-lg">
            Что увидела <em>модель.</em>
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

      <section className="scene-section shell" id="matter">
        <div className="matter-grid">
          <div className="matter-copy">
            <h2 className="display display-xl reveal">
              Как читать <em>разметку</em>
            </h2>
            <LayerToggle value={explanation} onChange={setExplanation} label="Как читать разметку" />
            <p className="body-copy optical-explanation" aria-live="polite">{EXPLANATIONS[explanation]}</p>
          </div>

          <figure className="optical-study" data-layer={explanation}>
            <div className="optical-study-surface">
              <span className="optical-glass" aria-hidden="true" />
              <div className="optical-photo">
                <img src={DEMO_IMAGES.original} alt="Демонстрационный кадр с дымом на склоне" loading="lazy" />
                <img className={`hero-new-layer${explanation === "frames" ? " is-visible" : ""}`} src={DEMO_IMAGES.frames} alt="" loading="lazy" />
                <img className={`hero-new-layer${explanation === "vegetation" ? " is-visible" : ""}`} src={DEMO_IMAGES.vegetation} alt="" loading="lazy" />
              </div>
            </div>
          </figure>
        </div>
      </section>

      <section className="shell method-summary" id="method">
        <h2 className="display display-lg">Снимок остаётся у вас</h2>
        <p className="body-copy">Анализ выполняется на вашем компьютере. Результат можно сохранить как отчёт PDF или JSON.</p>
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
      </section>

      <section className="open-section shell" id="finale">
        <button className="open-cta" onClick={open} aria-label="Открыть анализатор KARDON">
          <span className="display display-xl reveal">
            Открыть
            <br />
            <em>анализатор</em>
          </span>
          <span className="open-arrow" aria-hidden="true">
            ↘
          </span>
          <span className="line" aria-hidden="true" />
        </button>
      </section>

      <footer className="footer shell">
        <span>
          <span className="brand-word">KARDON</span>
          <br />
          независимый анализ изображений
        </span>
        <span>
          Гражданский инструмент.
          <br />
          Не управление БПЛА и не наблюдение.
        </span>
      </footer>
    </main>
  );
}
