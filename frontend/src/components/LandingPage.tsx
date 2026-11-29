import { SplitLetters } from "./SplitLetters";
import { CompareSlider } from "./CompareSlider";
import { DemoStack } from "./DemoStack";
import { Gallery } from "./Gallery";
import { LayerToggle } from "./LayerToggle";
import { DEMO, DEMO_IMAGES, type LayerMode } from "../lib/layers";
import { percent } from "../lib/format";

type Props = {
  onOpenAnalyzer: () => void;
  active: LayerMode;
  onLayer: (value: LayerMode) => void;
  sceneLive: boolean;
  handoffComplete: boolean;
};

export function LandingPage({
  onOpenAnalyzer,
  active,
  onLayer,
  sceneLive,
  handoffComplete,
}: Props) {
  const open = () => onOpenAnalyzer();
  const floating = sceneLive && !handoffComplete;
  const classifier = percent(DEMO.confidence, 1);
  const detector = percent(Math.max(...DEMO.detections.map((item) => item.confidence)), 1);

  return (
    <main id="experience" className="landing-v2">
      <section className="hero-v2 shell" id="top">
        <div className="hero-copy">
          <h1 className="hero-title" aria-label="KARDON">
            <SplitLetters text="KARDON" />
          </h1>
          <p className="hero-lead">
            Найдите признаки огня, дыма и растительности на фото. Снимок остаётся
            на вашем компьютере.
          </p>
          <div className="hero-actions">
            <button className="btn btn-primary" onClick={open}>
              Анализировать фото <span aria-hidden="true">↗</span>
            </button>
          </div>
        </div>

        <div className={`hero-visual ${sceneLive ? "is-live" : ""}`}>
          <DemoStack active={active} sceneLive={sceneLive} />
          {sceneLive && <div className="hero-layer-spacer" aria-hidden="true" />}
          {!(sceneLive && handoffComplete) && (
            <div className={`hero-layer ${floating ? "is-floating" : ""}`}>
              <LayerToggle
                value={active}
                onChange={onLayer}
                label="Слои демонстрационного снимка"
              />
            </div>
          )}
        </div>
      </section>

      <section
        className={`example shell ${sceneLive && !handoffComplete ? "is-handoff" : ""}`}
        id="example"
      >
        <div className="section-head">
          <h2 className="display display-lg">Раскрытие снимка</h2>
          <p>
            Один реальный локальный прогон: оригинал, рамки и слой растительности
            из одного результата. Прокрутите — плоскости разойдутся в глубину и
            сойдутся в сравнение.
          </p>
        </div>

        <div className="example-grid">
          <div
            className={`example-media ${sceneLive && !handoffComplete ? "is-handoff" : ""}`}
          >
            {active === "vegetation" ? (
              <figure className="layer-figure">
                <img
                  src={DEMO_IMAGES.vegetation}
                  alt="Слой растительности по RGB-индексам для демонстрационного кадра"
                  loading="lazy"
                />
                <figcaption>Растительность · индексная оценка по одному RGB-кадру</figcaption>
              </figure>
            ) : (
              <CompareSlider
                before={DEMO_IMAGES.original}
                after={DEMO_IMAGES.frames}
                altBefore="Демонстрационный кадр лесного пожара с дымом"
                altAfter="Тот же кадр с рамкой дыма"
                beforeLabel="Оригинал"
                afterLabel="Рамки"
                initial={52}
              />
            )}
            <LayerToggle value={active} onChange={onLayer} label="Слои примера" />
          </div>

          <div className="example-copy">
            <p>
              Классификатор смотрит на весь кадр и отвечает, есть ли на нём
              признаки. Детектор работает отдельно и показывает, где именно он
              видит область. Это разные уверенности, их нельзя складывать в одну.
            </p>
            <dl className="confidence-pair">
              <div>
                <dt>Уверенность классификатора</dt>
                <dd>
                  {classifier}
                  <span>оценка всего кадра</span>
                </dd>
              </div>
              <div>
                <dt>Уверенность детектора</dt>
                <dd>
                  {detector}
                  <span>только для рамки дыма</span>
                </dd>
              </div>
            </dl>
            <p className="source-line">
              Источник: {DEMO.source} (CC0). Учебная модель, не операционное
              заключение.
            </p>
          </div>
        </div>
      </section>

      <Gallery />

      <section className="method shell" id="method">
        <div className="section-head">
          <h2 className="display display-lg">Как работает</h2>
          <p>
            Снимок проходит через локальные модели, результат сохраняется на
            компьютере и открывается в интерфейсе. Без облака и без отправки
            изображения.
          </p>
        </div>

        <div className="method-steps">
          <div>
            <span className="step-mark" aria-hidden="true" />
            <h3>Снимок</h3>
            <p>Проверяем формат, размер и качество кадра.</p>
          </div>
          <div>
            <span className="step-mark" aria-hidden="true" />
            <h3>Анализ</h3>
            <p>Сцена, огонь и дым, рамки и индексная растительность.</p>
          </div>
          <div>
            <span className="step-mark" aria-hidden="true" />
            <h3>Результат</h3>
            <p>Слои, уверенности, ограничения, PDF/JSON и локальный архив.</p>
          </div>
        </div>

        <details className="technical" id="technical">
          <summary>Технические детали</summary>
          <div>
            <p>
              PyroVision RexNet1.0x · ViT-B/16 fire/smoke · RetinaNet-R50-FPN ·
              RGB-индексы ExG/VARI/GLI. Интерфейс: React, Three/R3F, GSAP.
              Backend: Python, ONNX Runtime, FastAPI, SQLite, fpdf2.
            </p>
            <p>
              Классификатор оценивает весь кадр. Отдельный детектор рисует
              рамки. Отсутствие сигнала не доказывает отсутствие пожара.
            </p>
          </div>
        </details>

        <div className="method-cta">
          <p>
            Снимок не покидает компьютер. PDF и JSON сохраняются локально.
          </p>
          <button className="btn btn-primary" onClick={open}>
            Открыть анализатор <span aria-hidden="true">↗</span>
          </button>
        </div>
      </section>

      <footer className="footer-v2 shell">
        <span>
          <span className="brand-word">KARDON</span>
          <br />
          гражданский анализ изображений
        </span>
        <span>Локально · без облака · PDF / JSON</span>
      </footer>
    </main>
  );
}
