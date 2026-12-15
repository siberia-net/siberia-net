import { useMemo, useRef, useState, type CSSProperties, type KeyboardEvent } from "react";
import objectsData from "../data/objects.json";
import reviewedObjects from "../data/objects-reviewed.json";
import { percent } from "../lib/format";
import { useTaskSequence } from "./useTaskSequence";
import {
  copyDemoProject,
  getAnalysis,
  saveReview,
  type Project,
} from "../lib/api";

type ObjectsJson = typeof objectsData;
type Detection = Omit<ObjectsJson["detections"][number], "confidence"> & { confidence: number | null };

const CLASS_ORDER = ["person", "car", "truck", "bus", "motorcycle", "bicycle"];

const CLASS_RU: Record<string, string> = {
  person: "Человек",
  car: "Автомобиль",
  truck: "Грузовик",
  bus: "Автобус",
  motorcycle: "Мотоцикл",
  bicycle: "Велосипед",
};

const CLASS_COLOR: Record<string, string> = {
  person: "#a8c39a",
  car: "#e0b563",
  truck: "#d98a75",
  bus: "#8fb3cb",
  motorcycle: "#c9a46a",
  bicycle: "#b79cc9",
};

function ObjectBoxes({
  detections,
  width,
  height,
  activeId,
  onSelect,
  limit,
}: {
  detections: Detection[];
  width: number;
  height: number;
  activeId?: string | null;
  onSelect?: (finding: Detection) => void;
  limit?: number;
}) {
  const shown = limit ? [...detections].sort((a, b) => (b.confidence ?? 0) - (a.confidence ?? 0)).slice(0, limit) : detections;
  return (
    <>
      {shown.map((finding) => {
        const name = CLASS_RU[finding.class_name];
        const score = finding.confidence;
        return (
          <button
            type="button"
            key={finding.id}
            className={`task-box${activeId === finding.id ? " is-active" : ""}`}
            style={{
              left: `${(finding.x1 / width) * 100}%`,
              top: `${(finding.y1 / height) * 100}%`,
              width: `${((finding.x2 - finding.x1) / width) * 100}%`,
              height: `${((finding.y2 - finding.y1) / height) * 100}%`,
              "--box-color": CLASS_COLOR[finding.class_name] || "#a8c39a",
            } as CSSProperties}
            aria-label={score === null ? `${name}, ручная разметка` : `${name}, уверенность ${percent(score, 1)}`}
            aria-pressed={activeId === finding.id}
            tabIndex={onSelect ? 0 : -1}
            onClick={onSelect ? () => onSelect(finding) : undefined}
          >
            <span>{name}{score === null ? "" : ` · ${percent(score, 0)}`}</span>
          </button>
        );
      })}
    </>
  );
}

const TASKS = [
  {
    id: "fire",
    label: "Дым и огонь",
    kicker: "Пожарная безопасность",
    title: "Рамка детектора",
    copy: "Классификатор оценивает кадр целиком, детектор обводит область дыма. Рамка не является границей распространения.",
    image: "/media/sample-smoke.webp",
    overlay: "/media/sample-smoke-annotated.webp",
    width: 1280,
    height: 960,
    alt: "Подготовленный кадр с дымом на склоне",
    facts: [
      ["Дым · оценка кадра", "59,1%"],
      ["Уверенность рамки", "92,4%"],
      ["Огонь · оценка кадра", "7,7%"],
    ],
    link: "/app?example=smoke",
    source: "D-Fire PublicDataset01276 · CC0",
  },
  {
    id: "vegetation",
    label: "Растительность",
    kicker: "RGB-анализ",
    title: "Маска растительности",
    copy: "Маска строится по цветовым индексам ExG, VARI и GLI. Это не NDVI и не агродиагноз: результат показывает, какую часть кадра занимает зелёный покров.",
    image: "/media/sample-smoke.webp",
    overlay: "/media/sample-smoke-mask.webp",
    width: 1280,
    height: 960,
    alt: "Кадр с маской растительности по RGB-индексам",
    facts: [
      ["Растительность", "33,3% кадра"],
      ["Метод", "ExG · VARI · GLI"],
    ],
    link: "/app?example=vegetation",
    source: "Тот же кадр · RGB-индексы",
  },
  {
    id: "objects",
    label: "Объекты",
    kicker: "Люди и транспорт",
    title: "Найденные объекты",
    copy: "Локальный детектор COCO показывает рамки, класс и уверенность каждой находки. Классов шесть: человек, автомобиль, грузовик, автобус, мотоцикл, велосипед.",
    image: "/media/objects-street.webp",
    overlay: null,
    width: 1600,
    height: 929,
    alt: "Улица с людьми и транспортом, подготовленный пример",
    facts: [
      ["Человек", "10"],
      ["Автомобиль", "2"],
      ["Мотоцикл", "1"],
    ],
    link: "/app?example=objects",
    source: "Porlamar, Venezuela · Wikimedia CC0",
  },
] as const;

export function TaskSwitch() {
  const [active, setActive] = useState(0);
  const section = useRef<HTMLElement>(null);
  const selectTask = useTaskSequence(section, setActive);
  const task = TASKS[active];

  const onTabs = (event: KeyboardEvent<HTMLDivElement>) => {
    if (!["ArrowLeft", "ArrowRight", "Home", "End"].includes(event.key)) return;
    event.preventDefault();
    const next = event.key === "Home"
      ? 0
      : event.key === "End"
        ? TASKS.length - 1
        : (active + (event.key === "ArrowRight" ? 1 : -1) + TASKS.length) % TASKS.length;
    selectTask(next);
    document.getElementById(`task-tab-${TASKS[next].id}`)?.focus({ preventScroll: true });
  };

  return (
    <section className="task-switch shell" id="capabilities" ref={section}>
      <div className="task-switch-copy">
        <h2 className="display display-lg">Что видно <em>на снимке</em></h2>

        <div className="task-tabs" role="tablist" aria-label="Задачи анализа" onKeyDown={onTabs}>
          {TASKS.map((item, index) => (
            <button
              key={item.id}
              id={`task-tab-${item.id}`}
              type="button"
              role="tab"
              aria-selected={index === active}
              aria-controls="task-panel"
              tabIndex={index === active ? 0 : -1}
              className={index === active ? "is-active" : ""}
              onClick={() => selectTask(index)}
            >
              <b>{item.label}</b>
            </button>
          ))}
        </div>

        <div className="task-facts" aria-live="polite">
          {task.facts.map(([label, value]) => (
            <div key={label}>
              <span className="mono">{label}</span>
              <b>{value}</b>
            </div>
          ))}
        </div>

        <a className="task-link" href={task.link}>
          Открыть в анализаторе
          <span aria-hidden="true">↗</span>
        </a>
      </div>

      <figure className="task-figure" id="task-panel" role="tabpanel" aria-labelledby={`task-tab-${task.id}`}>
        <div className="task-sequence-frame">
          {TASKS.map((shot, index) => (
            <div className="task-sequence-shot" key={shot.id} aria-hidden={active !== index}>
              <div className="task-sequence-camera">
                <div className="task-print" style={{ "--task-ratio": `${shot.width} / ${shot.height}` } as CSSProperties}>
                  <img src={shot.image} alt={shot.alt} loading="lazy" decoding="async" />
                  {shot.overlay && (
                    <img className="task-overlay" src={shot.overlay} alt="" aria-hidden="true" loading="lazy" decoding="async" />
                  )}
                  {shot.id === "objects" && (
                    <ObjectBoxes
                      detections={objectsData.detections}
                      width={objectsData.width}
                      height={objectsData.height}
                    />
                  )}
                </div>
              </div>
            </div>
          ))}
          <span className="task-sequence-glint" aria-hidden="true" />
        </div>
        <figcaption className="task-caption mono">
          <span>{task.source}</span>
          <span>{task.title}</span>
        </figcaption>
      </figure>
    </section>
  );
}

const INDUSTRIES = [
  {
    id: "ecology",
    label: "Экология",
    title: "Дым на склоне",
    task: "Проверить кадр с выезда и увидеть, где детектор отметил дым.",
    result: "Дым по классификатору — 56,9%. Уверенность рамки — 74,0%.",
    note: "Отсутствие сигнала не доказывает отсутствие пожара.",
    image: "/media/gallery-smoke.webp",
    overlay: "/media/gallery-smoke-annotated.webp",
    link: "/workspace?demo=vegetation",
    action: "Открыть кадр",
  },
  {
    id: "agro",
    label: "Агро",
    title: "Доля растительности",
    task: "Оценить, какую часть снимка занимает растительность.",
    result: "39,0% на примере пейзажа. Маска рассчитана по RGB-индексам.",
    note: "Подходит для оценки видимого зелёного покрова.",
    image: "/media/gallery-landscape.webp",
    overlay: "/media/gallery-landscape-mask.webp",
    link: "/workspace?demo=vegetation",
    action: "Открыть маску",
  },
  {
    id: "infrastructure",
    label: "Инфраструктура",
    title: "Осмотр площадки по фото",
    task: "Найти людей и технику на отдельном гражданском снимке.",
    result: "На этом уличном кадре детектор отметил 10 человек, 2 автомобиля и мотоцикл.",
    note: "Вывод можно проверить вручную в демонстрации.",
    image: "/media/objects-street.webp",
    overlay: null,
    link: "/workspace?demo=objects",
    action: "Открыть проект",
  },
] as const;

export function IndustrySpreads() {
  return (
    <section className="industries" id="industries">
      <div className="shell">
        <header className="industries-head">
          <h2 className="display display-lg">Задачи <em>по отраслям</em></h2>
        </header>

        <div className="industry-list">
          {INDUSTRIES.map((item, index) => (
            <article className={`industry-spread${index % 2 ? " is-reversed" : ""}`} key={item.id}>
              <figure className="industry-media">
                <div className="industry-camera">
                  <img src={item.image} alt={item.title} loading="lazy" decoding="async" />
                  {item.overlay && <img className="industry-overlay" src={item.overlay} alt="" aria-hidden="true" loading="lazy" decoding="async" />}
                  {item.id === "infrastructure" && (
                    <ObjectBoxes
                      detections={objectsData.detections}
                      width={objectsData.width}
                      height={objectsData.height}
                      limit={10}
                    />
                  )}
                </div>
              </figure>
              <div className="industry-copy">
                <p className="industry-meta">{item.label}</p>
                <h3>{item.title}</h3>
                <dl>
                  <div><dt>Задача</dt><dd>{item.task}</dd></div>
                  <div><dt>Результат</dt><dd>{item.result}</dd></div>
                </dl>
                <p className="industry-note">{item.note}</p>
                <a className="text-link" href={item.link}>{item.action} <span aria-hidden="true">↗</span></a>
              </div>
            </article>
          ))}
        </div>
      </div>
    </section>
  );
}

export function ObjectsDemo() {
  const [filter, setFilter] = useState("all");
  const [layer, setLayer] = useState<"reviewed" | "model" | "original">("reviewed");
  const [activeId, setActiveId] = useState<string | null>(null);
  const detections = layer === "model" ? objectsData.detections : reviewedObjects.street.detections;
  const counts = Object.fromEntries(CLASS_ORDER.map((name) => [
    name, detections.filter((finding) => finding.class_name === name).length,
  ]));
  const classes = CLASS_ORDER.filter((name) => counts[name] > 0);
  const chooseLayer = (next: typeof layer) => {
    setLayer(next);
    setFilter("all");
    setActiveId(null);
  };
  const visible = useMemo(
    () => filter === "all" ? detections : detections.filter((item) => item.class_name === filter),
    [filter, detections],
  );
  const active = detections.find((item) => item.id === activeId) || null;

  const move = (event: KeyboardEvent<HTMLDivElement>) => {
    if (!["ArrowDown", "ArrowUp", "Home", "End"].includes(event.key)) return;
    event.preventDefault();
    const index = active ? visible.findIndex((item) => item.id === active.id) : -1;
    const next = event.key === "Home"
      ? 0
      : event.key === "End"
        ? visible.length - 1
        : Math.min(visible.length - 1, Math.max(0, index + (event.key === "ArrowDown" ? 1 : -1)));
    const finding = visible[next];
    if (finding) {
      setActiveId(finding.id);
      document.getElementById(`demo-row-${finding.id}`)?.focus();
    }
  };

  return (
    <section className="live-demo shell" id="live-demo">
      <header className="live-demo-head">
        <div>
          <p className="mono task-kicker">Живое демо</p>
          <h2 className="display display-lg">Люди и <em>транспорт</em></h2>
        </div>
        <p className="body-copy">
          Выберите объект на фото или в списке. Во вкладке «Модель» видны исходные рамки детектора.
        </p>
      </header>

      <div className="live-demo-toolbar">
        <div className="objects-filter" role="group" aria-label="Слой демонстрационного кадра">
          <button type="button" className={layer === "reviewed" ? "is-active" : ""} aria-pressed={layer === "reviewed"} onClick={() => chooseLayer("reviewed")}>Ручная разметка</button>
          <button type="button" className={layer === "model" ? "is-active" : ""} aria-pressed={layer === "model"} onClick={() => chooseLayer("model")}>Модель</button>
          <button type="button" className={layer === "original" ? "is-active" : ""} aria-pressed={layer === "original"} onClick={() => chooseLayer("original")}>Оригинал</button>
        </div>
        <div className="objects-classes" role="group" aria-label="Фильтр демонстрации по классам">
          <button type="button" className={filter === "all" ? "is-active" : ""} aria-pressed={filter === "all"} onClick={() => setFilter("all")}>
            Все <span>{detections.length}</span>
          </button>
          {classes.map((name) => (
            <button type="button" key={name} className={filter === name ? "is-active" : ""} aria-pressed={filter === name} onClick={() => setFilter(name)}>
              <i style={{ background: CLASS_COLOR[name] }} aria-hidden="true" />
              {CLASS_RU[name]} <span>{counts[name]}</span>
            </button>
          ))}
        </div>
      </div>

      <div className="live-demo-work">
        <figure className="live-demo-stage">
          <div className="task-print" style={{ "--task-ratio": `${objectsData.width} / ${objectsData.height}` } as CSSProperties}>
            <img src="/media/objects-street.webp" alt="Улица с людьми и транспортом" loading="lazy" decoding="async" />
            {layer !== "original" && (
              <ObjectBoxes
                detections={visible}
                width={objectsData.width}
                height={objectsData.height}
                activeId={activeId}
                onSelect={(finding) => {
                  setActiveId(finding.id);
                  document.getElementById(`demo-row-${finding.id}`)?.scrollIntoView({ block: "nearest" });
                }}
              />
            )}
          </div>
          <figcaption className="task-caption mono">
            <span>Wilfredo Rodríguez · Wikimedia CC0</span>
            <span>{active ? CLASS_RU[active.class_name] : "Улица Веласкес"}</span>
          </figcaption>
        </figure>

        <div className="live-demo-panel">
          <div className="live-demo-panel-head">
            <h3>Находки <span className="mono">{visible.length}</span></h3>
            <a href="/app?example=objects">Открыть в анализаторе ↗</a>
          </div>
          <div
            className="objects-list live-demo-list"
            role="listbox"
            aria-label="Находки демонстрации"
            onKeyDown={move}
          >
            {visible.map((finding, index) => (
              <button
                type="button"
                key={finding.id}
                id={`demo-row-${finding.id}`}
                role="option"
                aria-selected={activeId === finding.id}
                className={`objects-row${activeId === finding.id ? " is-active" : ""}`}
                onClick={() => setActiveId(finding.id)}
                onFocus={() => setActiveId(finding.id)}
              >
                <span className="objects-row-index mono">{String(index + 1).padStart(2, "0")}</span>
                <i className="objects-row-dot" style={{ background: CLASS_COLOR[finding.class_name] }} aria-hidden="true" />
                <span className="objects-row-class">
                  <b>{CLASS_RU[finding.class_name]}</b>
                </span>
                {finding.confidence !== null && (
                  <span className="objects-row-score">
                    <b>{percent(finding.confidence, 1)}</b>
                    <small>оценка модели</small>
                  </span>
                )}
              </button>
            ))}
          </div>
          <p className="live-demo-note mono">
            {layer === "model" ? "Исходный вывод YOLOS-tiny" : "Ручная разметка демонстрационного кадра"}
          </p>
        </div>
      </div>
    </section>
  );
}

export function ReviewDemo() {
  const scene = reviewedObjects.avenue;
  const [activeIndex, setActiveIndex] = useState(0);
  const [status, setStatus] = useState<"idle" | "working" | "saved" | "error">("idle");
  const [message, setMessage] = useState("");
  const [copy, setCopy] = useState<Project | null>(null);
  const active = scene.detections[activeIndex];
  const select = (index: number) => {
    if (status === "working" || index < 0 || index >= scene.detections.length) return;
    setActiveIndex(index);
    setStatus("idle");
    setMessage("");
  };

  const markForReview = async () => {
    const expected = active.model_box;
    if (!expected || status === "working") return;
    setStatus("working");
    setMessage("Создаём рабочую копию демопроекта…");
    try {
      const key = `kardon-demo-${new Date().toISOString().slice(0, 10)}`;
      const project = await copyDemoProject(key);
      const items = project.series.flatMap((series) => series.items);
      const item = items.find((entry) => entry.status === "ready" && entry.source_name === "objects-avenue.webp");
      if (!item?.analysis_id) throw new Error("В рабочей копии нет готового кадра.");
      const analysis = await getAnalysis(item.analysis_id);
      const points = ["x1", "y1", "x2", "y2"] as const;
      const matches = analysis.detections
        .map((entry, index) => ({ entry, index }))
        .filter(({ entry }) => entry.class_name === active.class_name
          && points.every((key) => Math.abs(entry[key] - expected[key]) < 3));
      if (matches.length !== 1) throw new Error("Эта рамка больше не совпадает с находкой в рабочей копии.");
      await saveReview(analysis.analysis_id, matches[0].index, "defer", "Отмечено на главной: требует проверки");
      setCopy(project);
      setStatus("saved");
      setMessage("Сохранено в рабочей копии: находка отложена до проверки.");
    } catch (exc) {
      setStatus("error");
      setMessage(exc instanceof Error ? exc.message : String(exc));
    }
  };

  return (
    <section className="review-demo" id="review-demo">
      <div className="shell">
        <header className="review-demo-head">
          <div>
            <h2 className="display display-lg">Проверьте <em>находку</em></h2>
          </div>
          <p className="body-copy">
            Выберите объект на проспекте Боливара. Находку модели можно отложить для проверки в своей копии проекта.
          </p>
        </header>

        <div className="review-demo-work">
          <figure className="review-demo-stage">
            <div className="task-print" style={{ "--task-ratio": `${scene.width} / ${scene.height}` } as CSSProperties}>
              <img src="/media/objects-avenue.webp" alt="Пешеходы и припаркованные машины на проспекте Боливара" loading="lazy" decoding="async" />
              <ObjectBoxes
                detections={scene.detections}
                width={scene.width}
                height={scene.height}
                activeId={active.id}
                onSelect={(finding) => select(scene.detections.findIndex((entry) => entry.id === finding.id))}
              />
            </div>
            <figcaption className="task-caption mono">
              <span>Avenida Bolívar · Wikimedia CC0</span>
              <span>Ручная разметка демоснимка</span>
            </figcaption>
          </figure>

          <div className="review-demo-panel">
            <div className="review-demo-action" aria-live="polite">
              <p className="mono">Объект {activeIndex + 1} из {scene.detections.length}</p>
              <h3>{CLASS_RU[active.class_name]}</h3>
              <p>{active.model_box ? "Есть соответствующая рамка детектора." : "Объект отмечен вручную."}</p>
              <div className="review-demo-controls">
                <button type="button" onClick={() => select(activeIndex - 1)} disabled={activeIndex === 0 || status === "working"}>
                  ← Предыдущий
                </button>
                <button type="button" onClick={() => select(activeIndex + 1)} disabled={activeIndex === scene.detections.length - 1 || status === "working"}>
                  Следующий →
                </button>
              </div>
              {active.model_box && (
                <button
                  type="button"
                  className="btn btn-primary"
                  onClick={() => void markForReview()}
                  disabled={status === "working" || status === "saved"}
                >
                  {status === "working" ? "Сохраняем…" : "Отметить: требует проверки"}
                </button>
              )}
              {message && <p className={`review-demo-status is-${status}`}>{message}</p>}
              {copy && status === "saved" && (
                <a className="text-link" href={`/workspace?project=${encodeURIComponent(copy.id)}`}>
                  Открыть рабочую копию <span aria-hidden="true">↗</span>
                </a>
              )}
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}

const VISITS = [
  {
    label: "Май",
    date: "14.05.2026",
    image: "/media/objects-street.webp",
    alt: "Улица Порламара в мае",
    source: "Calle Velásquez · Wikimedia CC0",
    findings: "10 человек · 2 автомобиля · 1 мотоцикл",
  },
  {
    label: "Июнь",
    date: "18.06.2026",
    image: "/media/objects-avenue.webp",
    alt: "Проспект Боливар в Порламаре в июне",
    source: "Avenida Bolívar · Wikimedia CC0",
    findings: "13 находок на другом ракурсе",
  },
] as const;

export function TwoVisits() {
  return (
    <section className="two-visits" id="two-visits">
      <div className="shell">
        <header className="two-visits-head">
          <div>
            <h2 className="display display-lg">Две съёмки <em>Порламара</em></h2>
          </div>
          <p className="body-copy">
            Две точки съёмки показаны рядом. Под каждым кадром — дата, источник и находки.
          </p>
        </header>

        <div className="two-visits-grid">
          {VISITS.map((visit) => (
            <figure key={visit.label}>
              <img src={visit.image} alt={visit.alt} loading="lazy" decoding="async" />
              <figcaption>
                <span className="mono">{visit.label} · {visit.date}</span>
                <b>{visit.source}</b>
                <p>{visit.findings}</p>
              </figcaption>
            </figure>
          ))}
        </div>

        <div className="two-visits-foot">
          <p>
            Разное число находок объясняется ракурсом, дистанцией и условиями
            съёмки. Оно не доказывает изменение на объекте.
          </p>
          <a className="btn" href="/workspace?demo=1">Открыть оба кадра в демопроекте</a>
        </div>
      </div>
    </section>
  );
}

export function Deliverables() {
  return (
    <section className="deliverables shell" id="deliverables">
      <div className="deliverables-copy">
        <p className="mono task-kicker">Что получает команда</p>
        <h2 className="display display-lg">Результат, который <em>можно передать</em></h2>
        <p className="body-copy">
          После анализа остаётся запись в архиве и файлы для передачи. Изображение
          обрабатывается на компьютере и не отправляется в облако.
        </p>
        <a className="hero-new-cta" href="/workspace?section=analysis&tab=frame">
          Открыть анализатор
          <span aria-hidden="true">↗</span>
        </a>
      </div>
      <div className="deliverables-proof">
        <figure className="deliverable-pdf">
          <img
            src="/media/objects-report-page1.webp"
            alt="Первая страница примера PDF-отчёта KARDON"
            loading="lazy"
            decoding="async"
          />
          <figcaption className="mono">
            <span>objects-report.pdf · страница 1</span>
            <a href="/media/objects-report.pdf" target="_blank" rel="noreferrer">Открыть PDF ↗</a>
          </figcaption>
        </figure>

        <div className="deliverable-table">
          <p className="mono">ФРАГМЕНТ ТАБЛИЦЫ НАХОДОК</p>
          <table>
            <thead>
              <tr><th>Класс</th><th>Уверенность</th><th>Проверка</th></tr>
            </thead>
            <tbody>
              {[...objectsData.detections]
                .sort((a, b) => b.confidence - a.confidence)
                .slice(0, 4)
                .map((finding, index) => (
                  <tr key={finding.id}>
                    <td>{CLASS_RU[finding.class_name]}</td>
                    <td className="mono">{percent(finding.confidence, 1)}</td>
                    <td>{index === 0 ? "подтверждено" : index === 1 ? "требует проверки" : "—"}</td>
                  </tr>
                ))}
            </tbody>
          </table>
          <p className="deliverable-table-note">
            Подготовленный пример: исходный вывод детектора и решение проверяющего
            хранятся отдельными полями.
          </p>
          <div className="deliverable-links">
            <a href="/media/objects-report.pdf" download>PDF для отправки</a>
            <a href="/media/objects-result.json" download>JSON с рамками</a>
            <a href="/workspace?demo=1">Демопроект с отчётом</a>
          </div>
        </div>
      </div>

      <div className="deliverables-list">
        <article>
          <span className="mono">PDF</span>
          <h3>Разворот для заказчика</h3>
          <p>Кадр, рамки, версия модели, оценки, ручные решения и ограничения.</p>
        </article>
        <article>
          <span className="mono">JSON · CSV</span>
          <h3>Данные для обработки</h3>
          <p>Все рамки, классы, уверенность, порог и идентификатор анализа.</p>
        </article>
        <article>
          <span className="mono">ZIP</span>
          <h3>Архив с оригиналами</h3>
          <p>PDF, таблица, JSON и исходные изображения выбранных кадров.</p>
        </article>
      </div>
    </section>
  );
}
