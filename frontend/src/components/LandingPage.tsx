import { useState, type CSSProperties, type ReactNode } from "react";
import { CompareSlider } from "./CompareSlider";
import { Gallery } from "./Gallery";
import { LayerToggle } from "./LayerToggle";
import { DEMO_IMAGES, type LayerMode } from "../lib/layers";

type Props = {
  onOpenAnalyzer: () => void;
  activeLayer: LayerMode;
  onLayerChange: (mode: LayerMode) => void;
  layers3d: boolean;
  handoffComplete: boolean;
  layersPast: boolean;
  planet: ReactNode;
};

export function LandingPage({
  onOpenAnalyzer,
  activeLayer,
  onLayerChange,
  planet,
}: Props) {
  const open = () => onOpenAnalyzer();
  const [zoom, setZoom] = useState(false);
  const [compare, setCompare] = useState(false);

  return (
    <main id="experience">
      <section className="hero-new" id="top">
        <div className="hero-new-copy">
          <h1>Анализ<br />фотографий</h1>
          <button className="hero-new-cta" onClick={open}>
            Открыть анализатор
          </button>
        </div>

        <div className="hero-new-media">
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
          <span className="hero-new-shade" aria-hidden="true" />
        </div>
        <div className="hero-new-controls">
          <LayerToggle value={activeLayer} onChange={onLayerChange} label="Слои кадра" />
        </div>

        <div className="hero-flight" id="hero-flight" aria-hidden="true">
          <img src={DEMO_IMAGES.original} alt="" />
          <img
            className={`hero-new-layer${activeLayer === "frames" ? " is-visible" : ""}`}
            src={DEMO_IMAGES.frames}
            alt=""
          />
          <img
            className={`hero-new-layer${activeLayer === "vegetation" ? " is-visible" : ""}`}
            src={DEMO_IMAGES.vegetation}
            alt=""
          />
          <span className="hero-flight-shade" />
        </div>
      </section>

      <section className="layers shell" id="layers">
        <div className="layers-head">
          <h2 className="display display-lg">
            Что увидела <em>модель.</em>
          </h2>
          <p className="body-copy">
            Один кадр и три ответа: оригинал, рамки детектора и маска
            растительности. Переключайте слой, приблизьте область и проведите
            границу сравнения, не теряя кадр из виду.
          </p>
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
            <span className="layers-corner tl" aria-hidden="true" />
            <span className="layers-corner tr" aria-hidden="true" />
            <span className="layers-corner bl" aria-hidden="true" />
            <span className="layers-corner br" aria-hidden="true" />
            <div className="layers-toolbar">
              {!compare && (
                <LayerToggle value={activeLayer} onChange={onLayerChange} label="Слои кадра" />
              )}
              <span className="layers-mode mono">{compare ? "Сравнение" : zoom ? "Рамка детектора · 92%" : ""}</span>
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
                  onClick={() => setCompare((v) => !v)}
                >
                  {compare ? "К кадру" : "Сравнить"}
                </button>
              </div>
            </div>
          </div>
          <div className="layers-caption mono">
            <span>D-Fire 01276 · smoke 0.591 · detector 0.924</span>
            <span>{compare ? "граница сравнения" : zoom ? "фрагмент детекции" : "весь кадр"}</span>
          </div>
          <p className="layers-status mono" aria-live="polite">
            {compare
              ? "Проведите границу между оригиналом и рамками."
              : zoom
                ? "Приближена фактическая область детекции."
                : "Выберите слой или приблизьте область."}
          </p>
        </div>
      </section>



      <Gallery />

      <section className="scene-section shell" id="matter">
        <div className="matter-grid">
          <div className="matter-copy">
            <h2 className="display display-xl reveal">
              Кадр — это <em>вещество</em>.
            </h2>
            <p className="body-copy reveal">
              Классификатор читает сцену целиком, детектор ищет локальную область,
              индексы читают растительность. KARDON не смешивает эти ответы в одну
              красивую цифру.
            </p>
            <dl className="spec-list reveal">
              <div>
                <dt>Сцена</dt>
                <dd>PyroVision RexNet1.0x</dd>
              </div>
              <div>
                <dt>Огонь / дым</dt>
                <dd>ViT-B/16 · 4 класса</dd>
              </div>
              <div>
                <dt>Локализация</dt>
                <dd>RetinaNet-R50-FPN</dd>
              </div>
              <div>
                <dt>Растительность</dt>
                <dd>ExG / VARI / GLI</dd>
              </div>
            </dl>
          </div>

          <figure className="matter-planet" id="matter-planet" role="img" aria-label="Вращающийся минерал KARDON">
            {planet}
          </figure>
        </div>
      </section>

      <section className="signal" id="signal">
        <div className="shell">
          <div className="signal-head">
            <h2 className="display display-xl reveal">
              Три ответа.
              <br />
              <em>Ни одного выдуманного.</em>
            </h2>
            <p className="signal-caption reveal">
              Один кадр, три выхода. Значения ниже: реальный прогон KARDON на
              D-Fire PublicDataset01276 (CC0). Это не точность модели и не
              операционное заключение, а то, что модели действительно вернули.
            </p>
          </div>

          <div className="signal-rows">
            <div className="signal-row smoke reveal">
              <span className="idx">SMOKE</span>
              <h3>Дым</h3>
              <span className="value">
                59.1%<small>class confidence</small>
              </span>
              <span className="note">
                Четырёхклассовая модель видит дым увереннее остальных классов, но
                не превращает его в пожар.
              </span>
            </div>
            <div className="signal-row box reveal">
              <span className="idx">BOX</span>
              <h3>Рамка дыма</h3>
              <span className="value">
                92.4%<small>detector confidence</small>
              </span>
              <span className="note">
                Отдельный детектор локализует шлейф. Рамка остаётся предположением модели,
                а не граница распространения.
              </span>
            </div>
            <div className="signal-row fire reveal">
              <span className="idx">FIRE</span>
              <h3>Огонь</h3>
              <span className="value">
                7.7%<small>class confidence</small>
              </span>
              <span className="note">
                Низкий сигнал тоже результат. KARDON не повышает его до «пожара»
                ради убедительного экрана.
              </span>
            </div>
          </div>
        </div>
      </section>

      <section className="shell method-summary" id="method">
        <h2 className="display display-lg">Снимок остаётся у вас</h2>
        <p className="body-copy">Анализ выполняется на вашем компьютере. Результат можно сохранить как отчёт PDF или JSON.</p>
        <details>
          <summary>Как устроен анализ</summary>
          <p>Классификатор оценивает весь снимок, детектор выделяет области огня и дыма, а индексы RGB оценивают растительность. Python запускает модели ONNX и сохраняет результаты локально в SQLite.</p>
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
