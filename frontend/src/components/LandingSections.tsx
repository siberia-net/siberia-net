import { useMemo, useState, type CSSProperties, type KeyboardEvent } from "react";
import objectsData from "../data/objects.json";
import { percent } from "../lib/format";
import {
  copyDemoProject,
  getAnalysis,
  saveReview,
  type Project,
} from "../lib/api";

type ObjectsJson = typeof objectsData;
type Detection = ObjectsJson["detections"][number];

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
  const shown = limit ? [...detections].sort((a, b) => b.confidence - a.confidence).slice(0, limit) : detections;
  return (
    <>
      {shown.map((finding) => (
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
          aria-label={`${CLASS_RU[finding.class_name]}, уверенность ${percent(finding.confidence, 1)}`}
          aria-pressed={activeId === finding.id}
          tabIndex={onSelect ? 0 : -1}
          onClick={onSelect ? () => onSelect(finding) : undefined}
        >
          <span>{CLASS_RU[finding.class_name]} · {percent(finding.confidence, 0)}</span>
        </button>
      ))}
    </>
  );
}

const TASKS = [
  {
    id: "fire",
    label: "Дым и огонь",
    kicker: "Пожарная безопасность",
    title: "Дым виден раньше, чем очаг",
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
    title: "Доля растительности без лишних обещаний",
    copy: "Маска строится по цветовым индексам ExG, VARI и GLI. Это не NDVI и не агродиагноз: результат показывает, какую часть кадра занимает зелёный покров.",
    image: "/media/sample-smoke.webp",
    overlay: "/media/sample-smoke-mask.webp",
    width: 1280,
    height: 960,
    alt: "Кадр с маской растительности по RGB-индексам",
    facts: [
      ["Растительность", "33,3% кадра"],
      ["Метод", "ExG · VARI · GLI"],
      ["Спутниковые снимки", "не используются"],
    ],
    link: "/app?example=vegetation",
    source: "Тот же кадр · RGB-индексы",
  },
  {
    id: "objects",
    label: "Объекты",
    kicker: "Люди и транспорт",
    title: "Люди и техника на одном кадре",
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
  const task = TASKS[active];

  const onTabs = (event: KeyboardEvent<HTMLDivElement>) => {
    if (!["ArrowLeft", "ArrowRight", "Home", "End"].includes(event.key)) return;
    event.preventDefault();
    const next = event.key === "Home"
      ? 0
      : event.key === "End"
        ? TASKS.length - 1
        : (active + (event.key === "ArrowRight" ? 1 : -1) + TASKS.length) % TASKS.length;
    setActive(next);
    document.getElementById(`task-tab-${TASKS[next].id}`)?.focus();
  };

  return (
    <section className="task-switch shell" id="capabilities">
      <div className="task-switch-copy">
        <p className="mono task-kicker">Возможности</p>
        <h2 className="display display-lg">Выберите <em>задачу</em></h2>
        <p className="body-copy">
          Три режима одного анализатора. Переключите задачу — кадр, слой и
          фактический результат меняются на месте.
        </p>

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
              onClick={() => setActive(index)}
            >
              <span className="mono">0{index + 1}</span>
              <b>{item.label}</b>
              <small>{item.kicker}</small>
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
          Открыть этот пример в анализаторе
          <span aria-hidden="true">↗</span>
        </a>
      </div>

      <figure className="task-figure" id="task-panel" role="tabpanel" aria-labelledby={`task-tab-${task.id}`}>
        <div className="task-print task-enter" key={task.id} style={{ "--task-ratio": `${task.width} / ${task.height}` } as CSSProperties}>
          <img src={task.image} alt={task.alt} loading="lazy" decoding="async" />
          {task.overlay && <img className="task-overlay" src={task.overlay} alt="" aria-hidden="true" loading="lazy" decoding="async" />}
          {task.id === "objects" && (
            <ObjectBoxes
              detections={objectsData.detections}
              width={objectsData.width}
              height={objectsData.height}
              limit={14}
            />
          )}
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
    number: "01",
    label: "Экология",
    title: "Дым на склоне",
    task: "Проверить кадр с выезда и увидеть, где детектор отметил дым.",
    result: "Классификатор: дым 59,1%. Уверенность рамки: 92,4%.",
    note: "Отсутствие сигнала не доказывает отсутствие пожара.",
    image: "/media/sample-smoke.webp",
    overlay: "/media/sample-smoke-annotated.webp",
    link: "/app?example=smoke",
    status: "Работает",
  },
  {
    id: "agro",
    number: "02",
    label: "Агро",
    title: "Зелёный покров по RGB",
    task: "Оценить, какую часть снимка занимает растительность.",
    result: "33,3% кадра по ExG, VARI и GLI. Это RGB-анализ, не NDVI.",
    note: "Не заменяет агрономическую диагностику и съёмку в ИК.",
    image: "/media/sample-smoke.webp",
    overlay: "/media/sample-smoke-mask.webp",
    link: "/app?example=vegetation",
    status: "Работает",
  },
  {
    id: "infrastructure",
    number: "03",
    label: "Инфраструктура",
    title: "Осмотр площадки по фото",
    task: "Найти людей и технику на отдельном гражданском снимке.",
    result: "10 человек, 2 автомобиля, 1 мотоцикл. Порог 0.85 выбран по замеру precision и recall.",
    note: "Детектор COCO учебный. Отчёт по постоянным осмотрам — в разработке.",
    image: "/media/objects-street.webp",
    overlay: null,
    link: "/app?example=objects",
    status: "Детекция работает · отчёт в разработке",
  },
] as const;

export function IndustrySpreads() {
  return (
    <section className="industries" id="industries">
      <div className="shell">
        <header className="industries-head">
          <p className="mono task-kicker">Для отраслей</p>
          <h2 className="display display-lg">Один снимок, <em>разные решения</em></h2>
        </header>

        <div className="industry-list">
          {INDUSTRIES.map((item, index) => (
            <article className={`industry-spread${index % 2 ? " is-reversed" : ""}`} key={item.id}>
              <figure className="industry-media">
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
              </figure>
              <div className="industry-copy">
                <div className="industry-meta mono">
                  <span>{item.number}</span>
                  <span>{item.label}</span>
                  <span className={item.status.startsWith("Работает") ? "is-ready" : "is-wip"}>{item.status}</span>
                </div>
                <h3>{item.title}</h3>
                <dl>
                  <div><dt>Задача</dt><dd>{item.task}</dd></div>
                  <div><dt>Результат</dt><dd>{item.result}</dd></div>
                </dl>
                <p className="industry-note">{item.note}</p>
                <a className="text-link" href={item.link}>Открыть пример <span aria-hidden="true">↗</span></a>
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
  const [frames, setFrames] = useState(true);
  const [activeId, setActiveId] = useState<string | null>(null);
  const detections = objectsData.detections;
  const counts = objectsData.counts;
  const classes = CLASS_ORDER.filter((name) => counts[name as keyof typeof counts] > 0);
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
          <h2 className="display display-lg">Кадр и <em>список находок</em></h2>
        </div>
        <p className="body-copy">
          Нажмите строку — подсветится рамка. Нажмите рамку — выберется строка.
          Работает мышью, клавиатурой и при уменьшенном движении.
        </p>
      </header>

      <div className="live-demo-toolbar">
        <div className="objects-filter" role="group" aria-label="Слой демонстрационного кадра">
          <button type="button" className={frames ? "is-active" : ""} aria-pressed={frames} onClick={() => setFrames(true)}>Рамки</button>
          <button type="button" className={!frames ? "is-active" : ""} aria-pressed={!frames} onClick={() => setFrames(false)}>Оригинал</button>
        </div>
        <div className="objects-classes" role="group" aria-label="Фильтр демонстрации по классам">
          <button type="button" className={filter === "all" ? "is-active" : ""} aria-pressed={filter === "all"} onClick={() => setFilter("all")}>
            Все <span>{detections.length}</span>
          </button>
          {classes.map((name) => (
            <button type="button" key={name} className={filter === name ? "is-active" : ""} aria-pressed={filter === name} onClick={() => setFilter(name)}>
              <i style={{ background: CLASS_COLOR[name] }} aria-hidden="true" />
              {CLASS_RU[name]} <span>{counts[name as keyof typeof counts]}</span>
            </button>
          ))}
        </div>
      </div>

      <div className="live-demo-work">
        <figure className="live-demo-stage">
          <div className="task-print" style={{ "--task-ratio": `${objectsData.width} / ${objectsData.height}` } as CSSProperties}>
            <img src="/media/objects-street.webp" alt="Улица с людьми и транспортом" loading="lazy" decoding="async" />
            {frames && (
              <ObjectBoxes
                detections={visible}
                width={objectsData.width}
                height={objectsData.height}
                activeId={activeId}
                onSelect={(finding) => setActiveId(finding.id)}
              />
            )}
          </div>
          <figcaption className="task-caption mono">
            <span>Wilfredo Rodríguez · Wikimedia CC0</span>
            <span>{active ? `${CLASS_RU[active.class_name]} · ${percent(active.confidence, 1)}` : "подготовленный пример"}</span>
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
                  <small className="mono">рамка {Math.round(finding.x1)}:{Math.round(finding.y1)}</small>
                </span>
                <span className="objects-row-score">
                  <b>{percent(finding.confidence, 1)}</b>
                  <small>уверенность</small>
                </span>
              </button>
            ))}
          </div>
          <p className="live-demo-note mono">
            Рамки — фактический вывод YOLOS-tiny. Оценки не откалиброваны.
          </p>
        </div>
      </div>
    </section>
  );
}

export function ReviewDemo() {
  const ranked = useMemo(
    () => [...objectsData.detections].sort((a, b) => b.confidence - a.confidence).slice(0, 6),
    [],
  );
  const [activeId, setActiveId] = useState<string | null>(ranked[0]?.id || null);
  const [status, setStatus] = useState<"idle" | "working" | "saved" | "error">("idle");
  const [message, setMessage] = useState("");
  const [copy, setCopy] = useState<Project | null>(null);
  const active = ranked.find((entry) => entry.id === activeId) || ranked[0];

  const markForReview = async () => {
    if (!active) return;
    setStatus("working");
    setMessage("Создаём рабочую копию демопроекта…");
    try {
      const key = `kardon-demo-${new Date().toISOString().slice(0, 10)}`;
      const project = await copyDemoProject(key);
      const items = project.series.flatMap((series) => series.items);
      const item = items.find((entry) => entry.status === "ready" && entry.source_name.includes("objects-street"))
        || items.find((entry) => entry.status === "ready");
      if (!item?.analysis_id) throw new Error("В рабочей копии нет готового кадра.");
      const analysis = await getAnalysis(item.analysis_id);
      const index = analysis.detections.findIndex(
        (entry) => entry.class_name === active.class_name && Math.abs(entry.confidence - active.confidence) < 0.03,
      );
      if (index < 0) throw new Error("Находка не совпала с рабочей копией.");
      await saveReview(analysis.analysis_id, index, "defer", "Отмечено на главной: требует проверки");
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
            <p className="mono task-kicker">Проверьте находку</p>
            <h2 className="display display-lg">Рамка, строка, <em>решение</em></h2>
          </div>
          <p className="body-copy">
            Выберите рамку на снимке. Справа появится та же находка. Отметка
            «требует проверки» сохраняется в отдельной рабочей копии демопроекта,
            а не в общем примере.
          </p>
        </header>

        <div className="review-demo-work">
          <figure className="review-demo-stage">
            <div className="task-print" style={{ "--task-ratio": `${objectsData.width} / ${objectsData.height}` } as CSSProperties}>
              <img src="/media/objects-street.webp" alt="Улица с людьми и транспортом, подготовленный пример" loading="lazy" decoding="async" />
              <ObjectBoxes
                detections={ranked}
                width={objectsData.width}
                height={objectsData.height}
                activeId={activeId}
                onSelect={(finding) => {
                  setActiveId(finding.id);
                  setStatus("idle");
                }}
              />
            </div>
            <figcaption className="task-caption mono">
              <span>Porlamar, Venezuela · Wikimedia CC0</span>
              <span>6 самых уверенных рамок</span>
            </figcaption>
          </figure>

          <div className="review-demo-panel">
            <div className="review-demo-list" role="listbox" aria-label="Находки для проверки">
              {ranked.map((finding, index) => (
                <button
                  type="button"
                  key={finding.id}
                  role="option"
                  aria-selected={finding.id === activeId}
                  className={`objects-row${finding.id === activeId ? " is-active" : ""}`}
                  onClick={() => {
                    setActiveId(finding.id);
                    setStatus("idle");
                  }}
                  onFocus={() => setActiveId(finding.id)}
                >
                  <span className="objects-row-index mono">{String(index + 1).padStart(2, "0")}</span>
                  <i className="objects-row-dot" style={{ background: CLASS_COLOR[finding.class_name] }} aria-hidden="true" />
                  <span className="objects-row-class">
                    <b>{CLASS_RU[finding.class_name]}</b>
                    <small className="mono">рамка {Math.round(finding.x1)}:{Math.round(finding.y1)}</small>
                  </span>
                  <span className="objects-row-score">
                    <b>{percent(finding.confidence, 1)}</b>
                    <small>уверенность</small>
                  </span>
                </button>
              ))}
            </div>

            <div className="review-demo-action" aria-live="polite">
              {active && (
                <>
                  <p className="mono">ВЫБРАНО</p>
                  <h3>{CLASS_RU[active.class_name]} · {percent(active.confidence, 1)}</h3>
                  <p>Координаты рамки: {Math.round(active.x1)}, {Math.round(active.y1)} → {Math.round(active.x2)}, {Math.round(active.y2)}</p>
                  <button
                    type="button"
                    className="btn btn-primary"
                    onClick={() => void markForReview()}
                    disabled={status === "working"}
                  >
                    {status === "working" ? "Сохраняем…" : "Отметить: требует проверки"}
                  </button>
                </>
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
            <p className="mono task-kicker">Два выезда</p>
            <h2 className="display display-lg">Что изменилось <em>между съёмками</em></h2>
          </div>
          <p className="body-copy">
            Даты, источник и результат остаются рядом с каждым кадром. Это два
            разных места Порламара: ползунок здесь не применяется, потому что
            ракурсы не совпадают.
          </p>
        </header>

        <div className="two-visits-modes" role="group" aria-label="Режим сравнения">
          <button type="button" className="is-active" aria-pressed="true">Рядом</button>
          <button type="button" disabled aria-pressed="false" title="Ракурсы разные: наложение введёт в заблуждение">
            Ползунок · ракурсы не совпадают
          </button>
        </div>

        <div className="two-visits-grid">
          {VISITS.map((visit) => (
            <figure key={visit.label}>
              <img src={visit.image} alt={visit.alt} loading="lazy" decoding="async" />
              <figcaption>
                <span className="mono">{visit.label} · {visit.date}</span>
                <b>{visit.source}</b>
                <p>{visit.findings}</p>
                <a href="/app?example=objects">Открыть кадр в анализаторе ↗</a>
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
        <a className="hero-new-cta" href="/app">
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
