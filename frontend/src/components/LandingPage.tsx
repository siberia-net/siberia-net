import { SplitLetters } from "./SplitLetters";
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
};

export function LandingPage({
  onOpenAnalyzer,
  activeLayer,
  onLayerChange,
  layers3d,
  handoffComplete,
  layersPast,
}: Props) {
  const open = () => onOpenAnalyzer();

  return (
    <main id="experience">
      <section className="hero shell" id="top">
        <div className="hero-copy">
          <h1 className="hero-title" aria-label="KARDON">
            <SplitLetters text="KARDON" />
          </h1>
          <p className="hero-sub">Локальный анализ фотографий</p>
          <button className="hero-cta" onClick={open}>
            Анализировать фото
          </button>
        </div>

        <div className="hero-object">
          <figure className="hero-plate" aria-label="Демонстрационный кадр D-Fire PublicDataset01276">
            <div className="hero-plate-inner">
              <img
                src={DEMO_IMAGES.original}
                alt="Лесной пожар и шлейф дыма на демонстрационном кадре"
                width={1280}
                height={960}
                loading="eager"
                fetchPriority="high"
              />
            </div>
            <span className="hero-plate-light" aria-hidden="true"><i /></span>
            <span className="hero-bolt hero-bolt-a" aria-hidden="true" />
            <span className="hero-bolt hero-bolt-b" aria-hidden="true" />
            <span className="hero-bolt hero-bolt-c" aria-hidden="true" />
            <span className="hero-bolt hero-bolt-d" aria-hidden="true" />
          </figure>
        </div>
      </section>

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

          <figure className="specimen reveal-clip">
            <img
              src={DEMO_IMAGES.original}
              alt="Демонстрационный кадр с лесным пожаром и шлейфом дыма"
              loading="lazy"
            />
            <figcaption>
              <span>
                D-Fire PublicDataset01276
                <br />
                <b>smoke 0.591 · detector 0.924</b>
              </span>
              <span>1280 × 960</span>
            </figcaption>
            <span className="specimen-note" aria-hidden="true">
              specimen 01 / smoke
            </span>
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

      <section className="scene-section shell" id="method">
        <div className="method-grid">
          <div className="method-intro">
            <h2 className="display display-xl reveal">
              Всё считается
              <br />
              <em>здесь.</em>
            </h2>
            <p className="body-copy reveal">
              Нет отправки снимка в облако и нет скрытого API. Python-пайплайн
              запускает ONNX-модели локально, сохраняет результат в SQLite и
              собирает отчёт. Сеть нужна только для загрузки интерфейса.
            </p>
            <p className="method-note reveal">
              Модели учебные и не заменяют наземную проверку. Мы показываем это
              рядом с результатом, а не в мелком тексте после красивой цифры.
            </p>
          </div>

          <div className="pipeline reveal">
            <span className="pipeline-line" aria-hidden="true" />
            <div className="pipeline-step">
              <span className="node" aria-hidden="true" />
              <div>
                <h3>Кадр</h3>
                <p>Проверка формата, размера и качества изображения до инференции.</p>
                <span className="tech">Pillow · RGB · quality heuristics</span>
              </div>
            </div>
            <div className="pipeline-step">
              <span className="node" aria-hidden="true" />
              <div>
                <h3>Классификаторы</h3>
                <p>
                  Сцена целиком и четыре класса fire/smoke. Результаты не
                  подменяют друг друга.
                </p>
                <span className="tech">PyroVision RexNet1.0x · ViT-B/16 · ONNX</span>
              </div>
            </div>
            <div className="pipeline-step">
              <span className="node" aria-hidden="true" />
              <div>
                <h3>Локализация</h3>
                <p>Отдельный детектор строит рамки огня и дыма, если они есть.</p>
                <span className="tech">RetinaNet-R50-FPN · AP50 public 0.68 / 0.80</span>
              </div>
            </div>
            <div className="pipeline-step">
              <span className="node" aria-hidden="true" />
              <div>
                <h3>Отчёт</h3>
                <p>
                  Аннотированный кадр, JSON и PDF с ограничениями и предупреждениями.
                </p>
                <span className="tech">SQLite · fpdf2 · локальные файлы</span>
              </div>
            </div>
          </div>
        </div>
      </section>

      <section
        className={`layers shell${layers3d ? " is-live" : ""}${
          layers3d && layersPast ? " is-handoff" : ""
        }`}
        id="layers"
      >
        <div className="layers-head reveal">
          <p className="mono layers-kicker">03 / слои кадра</p>
          <h2 className="display display-lg">
            Один кадр.
            <br />
            <em>Три плоскости.</em>
          </h2>
          <p className="body-copy">
            Оригинал, рамки детектора и маска растительности — это не три картинки, а
            три слоя одного снимка. Прокрутите: они разойдутся в глубину и снова
            соберутся в кадр сравнения.
          </p>
        </div>

        <div className="layers-stage">
          <div className="layers-side reveal">
            <p className="layers-note mono">
              D-Fire 01276 · smoke 0.591
              <br />
              detector 0.924 · vegetation 0.333
            </p>
            <LayerToggle value={activeLayer} onChange={onLayerChange} label="Слои кадра" />
            <p className="layers-hint mono" aria-live="polite">
              {handoffComplete
                ? "слои собраны · сравнение активно"
                : layers3d
                  ? "прокрутите · плоскости в глубине"
                  : "статичный кадр · переключайте слои"}
            </p>
          </div>

          <div className={`layers-window ${layers3d ? "is-3d" : "is-static"}`} aria-hidden={layers3d}>
            {!layers3d && (
              <img
                key={activeLayer}
                src={DEMO_IMAGES[activeLayer]}
                alt={
                  activeLayer === "original"
                    ? "Демонстрационный кадр с дымом"
                    : activeLayer === "frames"
                      ? "Тот же кадр с рамкой детектора"
                      : "Маска растительности на том же кадре"
                }
              />
            )}
            <span className="layers-corner tl" aria-hidden="true" />
            <span className="layers-corner tr" aria-hidden="true" />
            <span className="layers-corner bl" aria-hidden="true" />
            <span className="layers-corner br" aria-hidden="true" />
            <span className="layers-window-label mono" aria-hidden="true">
              {layers3d ? "3D / live layers" : "2D / layer plate"}
            </span>
          </div>
        </div>
      </section>

      <section
        className={`scene-section shell${layers3d && !handoffComplete ? " is-handoff" : ""}`}
        id="evidence"
      >
        <div className="handoff-note mono" aria-hidden="true">
          Слои собираются · сравнение ниже
        </div>
        <div className="evidence-head">
          <h2 className="display display-lg reveal">
            Смотрите не на <em>обещание</em>,
            <br />
            а на кадр.
          </h2>
          <div className="evidence-meta reveal">
            D-Fire / PublicDataset01276
            <br />
            demo · real inference
            <br />
            smoke 0.591 · box 0.924
          </div>
        </div>
        <div className="reveal-clip">
          <CompareSlider
            before="/media/sample-smoke.webp"
            after="/media/sample-smoke-annotated.webp"
            altBefore="Демонстрационный кадр с лесным пожаром и шлейфом дыма"
            altAfter="Тот же кадр с рамкой дыма"
            beforeLabel="Оригинал"
            afterLabel="Рамки"
            initial={56}
          />
        </div>
        <div className="compare-footer reveal" style={{ border: "1px solid var(--line)", borderTop: 0 }}>
          <span>Потяните разделитель. Рамки и confidence: реальный вывод модели.</span>
          <span>
            <b>Не операционное заключение.</b> Требуется проверка человеком.
          </span>
        </div>
      </section>

      <Gallery />

      <section className="open-section shell" id="finale">
        <div className="finale-steps mono reveal" aria-label="Путь анализа">
          <span>
            <b>01</b> Снимок
          </span>
          <i aria-hidden="true">→</i>
          <span>
            <b>02</b> Анализ
          </span>
          <i aria-hidden="true">→</i>
          <span>
            <b>03</b> Результат
          </span>
        </div>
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
        <div className="open-note mono reveal">
          <span>Один кадр</span>
          <span>Локально</span>
          <span>PDF / JSON</span>
          <span>Без регистрации</span>
        </div>
        <details className="finale-tech reveal">
          <summary>Технические детали</summary>
          <p>
            Python-пайплайн, ONNX-модели и SQLite работают на этом компьютере.
            Классификатор оценивает кадр целиком, детектор строит рамки, индексы
            читают растительность. Изображение не отправляется в облако.
          </p>
        </details>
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
        <button className="btn btn-ghost" onClick={open}>
          Начать анализ
        </button>
      </footer>
    </main>
  );
}
