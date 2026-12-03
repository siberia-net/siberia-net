import { useEffect, useMemo, useRef, useState, type CSSProperties } from "react";
import type { Analysis, ReviewDecision, Reviews } from "../lib/api";
import {
  OBJECT_CLASS_COLOR,
  OBJECT_CLASS_RU,
  percent,
  shortDate,
} from "../lib/format";

type ObjectsComponent = {
  model_id?: string;
  classes?: string[];
  threshold?: number;
  latency_ms?: number;
  counts?: Record<string, number>;
};

type Finding = {
  id: string;
  index: number;
  class_name: string;
  confidence: number;
  x1: number;
  y1: number;
  x2: number;
  y2: number;
};

const REVIEW_LABEL: Record<ReviewDecision, string> = {
  confirm: "Подтверждено",
  error: "Ошибка",
  defer: "Отложено",
};

const CLASS_ORDER = ["person", "car", "truck", "bus", "motorcycle", "bicycle"];

function classLabel(name: string): string {
  return OBJECT_CLASS_RU[name] || name;
}

export function ObjectWorkspace({
  analysis,
  source,
  onReset,
  reviews,
  onReview,
  initialIndex,
}: {
  analysis: Analysis;
  source: string;
  onReset: () => void;
  reviews?: Reviews;
  onReview?: (index: number, decision: ReviewDecision) => void;
  initialIndex?: number | null;
}) {
  const objects = (analysis.components?.objects || {}) as ObjectsComponent;
  const findings = useMemo<Finding[]>(
    () =>
      analysis.detections.map((detection, index) => ({
        id: `f${index + 1}`,
        index,
        ...detection,
      })),
    [analysis.detections],
  );
  const counts = useMemo(() => {
    const next: Record<string, number> = {};
    for (const finding of findings) {
      next[finding.class_name] = (next[finding.class_name] || 0) + 1;
    }
    return next;
  }, [findings]);
  const classes = CLASS_ORDER.filter((name) => counts[name]);
  const [filter, setFilter] = useState<string>("all");
  const [frames, setFrames] = useState(true);
  const [activeId, setActiveId] = useState<string | null>(null);
  const rowRefs = useRef(new Map<string, HTMLButtonElement>());
  const prepared = analysis.warnings.some((warning) =>
    warning.startsWith("Подготовленный пример"),
  );

  const visible = filter === "all"
    ? findings
    : findings.filter((finding) => finding.class_name === filter);
  const active = findings.find((finding) => finding.id === activeId) || null;
  const visibleIndex = active ? visible.findIndex((finding) => finding.id === active.id) : -1;

  const select = (finding: Finding) => {
    setActiveId(finding.id);
    setFrames(true);
    if (filter !== "all" && filter !== finding.class_name) setFilter("all");
  };

  const move = (delta: number) => {
    if (visible.length === 0) return;
    const nextIndex =
      visibleIndex < 0
        ? 0
        : Math.min(visible.length - 1, Math.max(0, visibleIndex + delta));
    const next = visible[nextIndex];
    if (!next) return;
    select(next);
    rowRefs.current.get(next.id)?.focus({ preventScroll: true });
    rowRefs.current.get(next.id)?.scrollIntoView({ block: "nearest" });
  };

  useEffect(() => {
    if (initialIndex === null || initialIndex === undefined) return;
    const finding = findings[initialIndex];
    if (!finding) return;
    setActiveId(finding.id);
    setFrames(true);
    setFilter("all");
    window.requestAnimationFrame(() => {
      rowRefs.current.get(finding.id)?.scrollIntoView({ block: "nearest" });
    });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [initialIndex, analysis.analysis_id]);

  const ratio = analysis.width > 0 && analysis.height > 0
    ? analysis.width / analysis.height
    : 4 / 3;

  return (
    <article className="objects-view" aria-live="polite">
      <header className="objects-head">
        <div>
          <p className="mono objects-kicker">
            Объекты · отдельное фото
            {prepared && <span className="objects-badge">Подготовленный пример</span>}
          </p>
          <h1 tabIndex={-1}>Люди и транспорт</h1>
          <p className="objects-status">
            <span className="objects-status-dot" aria-hidden="true" />
            Анализ завершён · {findings.length === 0 ? "находок нет" : `находок: ${findings.length}`}
            {objects.latency_ms ? ` · ${Math.round(objects.latency_ms)} мс` : ""}
          </p>
        </div>
        <div className="result-score">
          <b>{findings.length}</b>
          <span>Рамок детектора</span>
        </div>
      </header>

      <div className="objects-toolbar">
        <div className="objects-filter" role="group" aria-label="Слой изображения">
          <button
            type="button"
            className={frames ? "is-active" : ""}
            aria-pressed={frames}
            onClick={() => setFrames(true)}
            disabled={findings.length === 0}
          >
            Рамки
          </button>
          <button
            type="button"
            className={!frames ? "is-active" : ""}
            aria-pressed={!frames}
            onClick={() => setFrames(false)}
          >
            Оригинал
          </button>
        </div>

        <div className="objects-classes" role="group" aria-label="Фильтр по классам">
          <button
            type="button"
            className={filter === "all" ? "is-active" : ""}
            aria-pressed={filter === "all"}
            onClick={() => setFilter("all")}
          >
            Все <span>{findings.length}</span>
          </button>
          {classes.map((name) => (
            <button
              type="button"
              key={name}
              className={filter === name ? "is-active" : ""}
              aria-pressed={filter === name}
              onClick={() => setFilter(name)}
            >
              <i style={{ background: OBJECT_CLASS_COLOR[name] }} aria-hidden="true" />
              {classLabel(name)} <span>{counts[name]}</span>
            </button>
          ))}
        </div>
      </div>

      <div className="objects-work">
        <figure className="objects-stage">
          <div
            className="objects-frame"
            style={{ "--objects-ratio": ratio } as CSSProperties}
          >
            <img
              src={analysis.image_url}
              alt={frames ? "Фотография с рамками найденных людей и транспорта" : "Исходная фотография"}
            />
            {frames && visible.map((finding) => {
              const left = (finding.x1 / analysis.width) * 100;
              const top = (finding.y1 / analysis.height) * 100;
              const width = ((finding.x2 - finding.x1) / analysis.width) * 100;
              const height = ((finding.y2 - finding.y1) / analysis.height) * 100;
              const isActive = finding.id === activeId;
              return (
                <button
                  type="button"
                  key={finding.id}
                  className={`objects-box${isActive ? " is-active" : ""}`}
                  style={{
                    left: `${left}%`,
                    top: `${top}%`,
                    width: `${width}%`,
                    height: `${height}%`,
                    "--box-color": OBJECT_CLASS_COLOR[finding.class_name] || "#a8c39a",
                  } as CSSProperties}
                  aria-label={`${classLabel(finding.class_name)}, уверенность ${percent(finding.confidence, 1)}`}
                  aria-pressed={isActive}
                  onClick={() => select(finding)}
                  onFocus={() => select(finding)}
                >
                  <span className="objects-box-label">
                    {classLabel(finding.class_name)} · {percent(finding.confidence, 0)}
                  </span>
                </button>
              );
            })}
          </div>
          <figcaption className="objects-caption mono">
            <span>{source || analysis.source_id || "фото"}</span>
            <span>{analysis.width} × {analysis.height} · порог {objects.threshold?.toFixed(2) ?? analysis.model.threshold?.toFixed(2) ?? "0,50"}</span>
          </figcaption>
        </figure>

        <section className="objects-panel" aria-label="Список находок">
          <div className="objects-panel-head">
            <div>
              <h2>Находки</h2>
              <p className="mono">
                {filter === "all" ? "все классы" : classLabel(filter)} · {visible.length}
              </p>
            </div>
            {visible.length > 0 && (
              <button
                type="button"
                className="objects-next"
                onClick={() => move(visibleIndex >= visible.length - 1 ? -visibleIndex : 1)}
              >
                Следующая <span aria-hidden="true">↓</span>
              </button>
            )}
          </div>

          {findings.length === 0 ? (
            <div className="objects-empty">
              <h3>Находок нет</h3>
              <p>
                Детектор не нашёл людей и транспорта уверенностью выше порога.
                Это не доказывает, что их нет в сцене: проверьте оригинал.
                Порог указан в подписи кадра и в паспорте результата.
              </p>
              <a className="btn" href={analysis.json_url} download>Скачать JSON</a>
            </div>
          ) : (
            <div
              className="objects-list"
              role="listbox"
              aria-label="Найденные объекты"
              aria-activedescendant={active ? `finding-${active.id}` : undefined}
              onKeyDown={(event) => {
                if (event.key === "ArrowDown" || event.key === "ArrowRight") {
                  event.preventDefault();
                  move(1);
                } else if (event.key === "ArrowUp" || event.key === "ArrowLeft") {
                  event.preventDefault();
                  move(-1);
                } else if (event.key === "Home") {
                  event.preventDefault();
                  move(-visible.length);
                } else if (event.key === "End") {
                  event.preventDefault();
                  move(visible.length);
                }
              }}
            >
              {visible.map((finding, index) => (
                <button
                  type="button"
                  key={finding.id}
                  id={`finding-${finding.id}`}
                  ref={(node) => {
                    if (node) rowRefs.current.set(finding.id, node);
                    else rowRefs.current.delete(finding.id);
                  }}
                  role="option"
                  aria-selected={finding.id === activeId}
                  aria-label={`${classLabel(finding.class_name)}, уверенность детектора ${percent(finding.confidence, 1)}`}
                  className={`objects-row${finding.id === activeId ? " is-active" : ""}`}
                  onClick={() => select(finding)}
                  onFocus={() => setActiveId(finding.id)}
                >
                  <span className="objects-row-index mono">{String(index + 1).padStart(2, "0")}</span>
                  <i
                    className="objects-row-dot"
                    style={{ background: OBJECT_CLASS_COLOR[finding.class_name] }}
                    aria-hidden="true"
                  />
                  <span className="objects-row-class">
                    <b>{classLabel(finding.class_name)}</b>
                    <small className="mono">рамка {Math.round(finding.x1)}:{Math.round(finding.y1)}</small>
                  </span>
                  <span className="objects-row-score">
                    <b>{percent(finding.confidence, 1)}</b>
                    <small>уверенность</small>
                  </span>
                  {reviews?.[String(finding.index)] && (
                    <span className={`objects-review is-${reviews[String(finding.index)].decision}`}>
                      {REVIEW_LABEL[reviews[String(finding.index)].decision]}
                    </span>
                  )}
                </button>
              ))}
            </div>
          )}

          <div className="objects-selection" aria-live="polite">
            {active ? (
              <>
                <span className="mono">Выбрано</span>
                <b>{classLabel(active.class_name)}</b>
                <span>{percent(active.confidence, 1)}</span>
                <span className="mono">
                  {Math.round(active.x1)}, {Math.round(active.y1)} → {Math.round(active.x2)}, {Math.round(active.y2)}
                </span>
                {onReview && (
                  <span className="objects-review-actions" role="group" aria-label="Проверка находки">
                    {(["confirm", "error", "defer"] as ReviewDecision[]).map((decision) => (
                      <button
                        type="button"
                        key={decision}
                        className={reviews?.[String(active.index)]?.decision === decision ? "is-active" : ""}
                        onClick={() => onReview(active.index, decision)}
                      >
                        {REVIEW_LABEL[decision]}
                      </button>
                    ))}
                  </span>
                )}
              </>
            ) : (
              <span className="mono">Выберите строку или рамку на снимке</span>
            )}
          </div>
        </section>
      </div>

      <div className="result-photo-footer objects-footer">
        <span className="result-photo-source" title={source}>
          {shortDate(analysis.created_at)} · {analysis.model.architecture || "YOLOS-tiny"} · {analysis.model.license}
        </span>
        <div className="result-actions" aria-label="Действия с результатом" role="group">
          {analysis.pdf_url && (
            <a className="btn btn-primary" href={analysis.pdf_url} download aria-label="Скачать PDF">PDF</a>
          )}
          {analysis.json_url && (
            <a className="btn" href={analysis.json_url} download aria-label="Скачать JSON">JSON</a>
          )}
          <button type="button" className="btn" onClick={onReset}>Новый кадр</button>
        </div>
      </div>

      <div className="limits result-reading-note">
        <p>
          Уверенность указана для каждой рамки отдельно. Детектор различает
          только шесть классов COCO и не идентифицирует людей.
        </p>
        <p>Обработка локальная. Геометки, трекинг и видео не используются.</p>
      </div>

      <details className="result-dossier">
        <summary>Подробности и ограничения</summary>
        <dl className="result-grid">
          <div className="fact">
            <dt>Модель объектов</dt>
            <dd>{objects.model_id || analysis.model.model_id}<small>{analysis.model.architecture}</small></dd>
          </div>
          <div className="fact">
            <dt>Порог</dt>
            <dd>{objects.threshold?.toFixed(2) ?? analysis.model.threshold?.toFixed(2) ?? "0,50"}<small>ниже порога рамки не показываются</small></dd>
          </div>
          <div className="fact">
            <dt>Классы</dt>
            <dd>{(objects.classes || CLASS_ORDER).map(classLabel).join(", ")}<small>словарь COCO</small></dd>
          </div>
        </dl>
        <ul className="warnings">
          {Array.from(new Set([...analysis.warnings, ...analysis.limitations])).map(
            (warning) => <li key={warning}>{warning}</li>,
          )}
        </ul>
        <div className="result-source">
          {analysis.analysis_id} · sha256 {analysis.image_sha256.slice(0, 24)} ·{" "}
          {analysis.model.runtime} · изображение не отправлялось в облако
        </div>
      </details>
    </article>
  );
}
