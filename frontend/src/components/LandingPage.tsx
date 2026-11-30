import { SplitLetters } from "./SplitLetters";
import { CompareSlider } from "./CompareSlider";

type Props = {
  onOpenAnalyzer: () => void;
  onOpenConsole: () => void;
};

export function LandingPage({ onOpenAnalyzer, onOpenConsole }: Props) {
  const open = () => onOpenAnalyzer();

  return (
    <main id="experience">
      <section className="hero shell" id="top">
        <h1 className="hero-title" aria-label="KARDON">
          <SplitLetters text="KARDON" />
        </h1>
        <p className="hero-serif">
          материя кадра
          <span>живая материя / локальный анализ</span>
        </p>

        <div className="hero-bottom">
          <p className="hero-lead">
            <strong>KARDON</strong> читает обычную фотографию как полевой образец:
            ищет огонь, дым и растительность, показывает рамки и честно называет
            пределы моделей. Изображение остаётся на этом компьютере.
          </p>
          <div className="hero-actions">
            <button className="btn btn-primary" onClick={open}>
              Анализировать кадр <span aria-hidden="true">↗</span>
            </button>
            <a className="btn btn-ghost" href="#method">
              Как это работает
            </a>
          </div>
        </div>

        <div className="hero-meta mono">
          <span>Локальный анализ изображений</span>
          <span>Один кадр · PDF / JSON</span>
          <span>Без регистрации</span>
          <button className="hero-console-link" onClick={onOpenConsole}>
            Пульт наблюдения <span aria-hidden="true">↗</span>
          </button>
        </div>
        <a className="scroll-cue" href="#matter" aria-label="Прокрутить к разделу о материи">
          scroll / материя
        </a>
      </section>

      <section className="scene-section shell" id="matter">
        <div className="matter-grid">
          <div className="matter-copy">
            <h2 className="display display-xl reveal">
              Кадр — это <em>вещество</em>.
            </h2>
            <p className="body-copy reveal">
              Модель видит не «картинку пожара», а распределение яркости, цвета и
              фактуры. KARDON разделяет сигналы: классификатор оценивает сцену
              целиком, детектор ищет локальные области, индексный анализ читает
              растительность. Это разные ответы, и мы не смешиваем их в одну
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
              src="/media/specimen-forest.webp"
              alt="Зимний лес с признаками огня на демонстрационном кадре"
              loading="lazy"
            />
            <figcaption>
              <span>
                демонстрационный кадр / реальный прогон
                <br />
                <b>нужна проверка · 37.5%</b>
              </span>
              <span>1280 × 720</span>
            </figcaption>
            <span className="specimen-note" aria-hidden="true">
              specimen 01 / uncertain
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
              Один кадр, три выхода. Значения ниже — реальный прогон KARDON на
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
                Отдельный детектор локализует шлейф. Рамка — предположение модели,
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
                Низкий сигнал — тоже результат. KARDON не повышает его до «пожара»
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

      <section className="scene-section shell" id="evidence">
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
            beforeLabel="Кадр"
            afterLabel="Рамки модели"
            initial={56}
          />
        </div>
        <div className="compare-footer reveal" style={{ border: "1px solid var(--line)", borderTop: 0 }}>
          <span>Потяните разделитель. Рамки и confidence — реальный вывод модели.</span>
          <span>
            <b>Не операционное заключение.</b> Требуется проверка человеком.
          </span>
        </div>
      </section>

      <section className="open-section shell">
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
        <div className="marquee" aria-hidden="true">
          <div className="marquee-track">
            <span>локально</span>
            <span>без облака</span>
            <span>огонь</span>
            <span>дым</span>
            <span>растительность</span>
            <span>рамки</span>
            <span>PDF / JSON</span>
            <span>локально</span>
            <span>без облака</span>
            <span>огонь</span>
            <span>дым</span>
            <span>растительность</span>
            <span>рамки</span>
            <span>PDF / JSON</span>
          </div>
        </div>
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
