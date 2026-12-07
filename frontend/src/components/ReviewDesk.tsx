import { useEffect, useMemo, useState, type CSSProperties } from "react";
import type { Analysis, ReviewDecision, Reviews, SeriesItem } from "../lib/api";
import { OBJECT_CLASS_COLOR, OBJECT_CLASS_RU, percent, shortDate } from "../lib/format";

type Props = {
  items: (SeriesItem & { series_name: string })[];
  active: Analysis | null;
  reviews: Reviews;
  initialIndex: number | null;
  saveState: string;
  onOpen: (item: SeriesItem & { series_name: string }, index?: number) => void;
  onReview: (index: number, decision: ReviewDecision, note: string) => void;
  onUndo: () => void;
  canUndo: boolean;
};

const DECISIONS: { id: ReviewDecision; label: string }[] = [
  { id: "confirm", label: "Подтвердить" },
  { id: "error", label: "Ошибка" },
  { id: "defer", label: "Отложить" },
];

const DECISION_RU: Record<ReviewDecision, string> = {
  confirm: "подтверждено",
  error: "ошибка",
  defer: "отложено",
};

export function ReviewDesk({
  items,
  active,
  reviews,
  initialIndex,
  saveState,
  onOpen,
  onReview,
  onUndo,
  canUndo,
}: Props) {
  const [selected, setSelected] = useState<number>(initialIndex ?? 0);
  const [note, setNote] = useState("");
  useEffect(() => {
    setNote("");
  }, [selected, active?.analysis_id]);
  const findings = active?.detections || [];
  const finding = findings[selected] || null;
  const review = finding ? reviews[String(selected)] : undefined;

  const ratio = active && active.width > 0 && active.height > 0 ? active.width / active.height : 4 / 3;

  useEffect(() => {
    if (!active) return;
    const onKey = (event: KeyboardEvent) => {
      const target = event.target as HTMLElement | null;
      if (target && (target.tagName === "INPUT" || target.tagName === "TEXTAREA" || target.isContentEditable)) return;
      if (event.key === "ArrowRight") {
        event.preventDefault();
        setSelected((value) => Math.min(findings.length - 1, value + 1));
      } else if (event.key === "ArrowLeft") {
        event.preventDefault();
        setSelected((value) => Math.max(0, value - 1));
      } else if (event.key === "Enter" && finding) {
        event.preventDefault();
        onReview(selected, "confirm", note || review?.note || "");
      } else if (event.key === "Backspace" && finding) {
        event.preventDefault();
        onReview(selected, "error", note || review?.note || "");
      } else if (event.key === " " && finding) {
        event.preventDefault();
        onReview(selected, "defer", note || review?.note || "");
      }
    };
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [active, findings.length, finding, selected, note, review, onReview]);

  const progress = useMemo(
    () =>
      items.map((item) => {
        const total = item.summary?.findings || 0;
        const done = Object.keys(item.reviews || {}).length;
        return { id: item.id, total, done };
      }),
    [items],
  );

  return (
    <div className="review-desk">
      <aside className="review-queue" aria-label="Очередь кадров">
        <p className="mono">ОЧЕРЕДЬ КАДРОВ · {items.length}</p>
        {items.map((item) => {
          const state = progress.find((entry) => entry.id === item.id);
          const isActive = active?.analysis_id === item.analysis_id;
          return (
            <button
              key={item.id}
              className={isActive ? "is-active" : ""}
              onClick={() => {
                setSelected(0);
                setNote("");
                onOpen(item, 0);
              }}
            >
              {item.summary?.image_url ? <img src={item.summary.thumb_url || item.summary.image_url} alt="" loading="lazy" /> : null}
              <span>
                <b>{item.source_name}</b>
                <small className="mono">
                  {item.series_name} · {state ? `${state.done}/${state.total}` : "—"}
                </small>
              </span>
            </button>
          );
        })}
      </aside>

      <div className="review-stage">
        {active ? (
          <>
            <div className="review-stage-head">
              <div>
                <p className="mono">{active.source_id}</p>
                <h2>{shortDate(active.created_at)} · {findings.length} находок</h2>
              </div>
              <span className="mono">ПОРОГ {active.model.threshold?.toFixed(2) ?? "—"}</span>
            </div>
            <figure className="review-frame" style={{ "--review-ratio": ratio } as CSSProperties}>
              <img src={active.image_url} alt={`Снимок ${active.source_id}`} />
              {findings.map((detection, index) => (
                <button
                  type="button"
                  key={index}
                  className={`review-box${index === selected ? " is-active" : ""}${
                    reviews[String(index)] ? ` is-${reviews[String(index)].decision}` : ""
                  }`}
                  style={{
                    left: `${(detection.x1 / active.width) * 100}%`,
                    top: `${(detection.y1 / active.height) * 100}%`,
                    width: `${((detection.x2 - detection.x1) / active.width) * 100}%`,
                    height: `${((detection.y2 - detection.y1) / active.height) * 100}%`,
                    borderColor: OBJECT_CLASS_COLOR[detection.class_name],
                  }}
                  aria-label={`${OBJECT_CLASS_RU[detection.class_name] || detection.class_name}, уверенность ${percent(detection.confidence, 1)}`}
                  onClick={() => setSelected(index)}
                >
                  <span style={{ background: OBJECT_CLASS_COLOR[detection.class_name] }}>
                    {OBJECT_CLASS_RU[detection.class_name] || detection.class_name}
                  </span>
                </button>
              ))}
            </figure>
          </>
        ) : (
          <div className="review-placeholder">
            <h2>Выберите кадр в очереди</h2>
            <p>Крупный снимок, находки и решение по каждой рамке появятся здесь.</p>
          </div>
        )}
      </div>

      <aside className="review-panel" aria-label="Находки и проверка">
        {active && finding ? (
          <>
            <div className="review-finding">
              <p className="mono">НАХОДКА {String(selected + 1).padStart(2, "0")} / {findings.length}</p>
              <h3>{OBJECT_CLASS_RU[finding.class_name] || finding.class_name}</h3>
              <dl>
                <div><dt>Детектор</dt><dd>{percent(finding.confidence, 1)} уверенность</dd></div>
                <div><dt>Рамка</dt><dd className="mono">{Math.round(finding.x1)}:{Math.round(finding.y1)} → {Math.round(finding.x2)}:{Math.round(finding.y2)}</dd></div>
                <div><dt>Решение</dt><dd>{review ? DECISION_RU[review.decision] : "не принято"}</dd></div>
              </dl>
            </div>

            <div className="review-actions" role="group" aria-label="Решение по находке">
              {DECISIONS.map((entry) => (
                <button
                  key={entry.id}
                  type="button"
                  className={review?.decision === entry.id ? "is-active" : ""}
                  onClick={() => onReview(selected, entry.id, note || review?.note || "")}
                >
                  {entry.label}
                </button>
              ))}
            </div>

            <label className="review-note">
              Комментарий к находке
              <textarea
                value={note || review?.note || ""}
                onChange={(event) => setNote(event.target.value)}
                rows={3}
                placeholder="Например: человек у края кадра, проверить по оригиналу"
              />
            </label>

            <div className="review-nav">
              <button
                type="button"
                className="btn ghost small"
                onClick={() => setSelected((value) => Math.max(0, value - 1))}
                disabled={selected === 0}
              >
                ← Предыдущая
              </button>
              <button
                type="button"
                className="btn small"
                onClick={() => setSelected((value) => Math.min(findings.length - 1, value + 1))}
                disabled={selected >= findings.length - 1}
              >
                Следующая находка →
              </button>
            </div>

            <p className="review-saved" role="status">
              {saveState || "Изменения сохраняются на сервере"}
            </p>
            <button type="button" className="link" onClick={onUndo} disabled={!canUndo}>
              Отменить последнее решение
            </button>
            <button
              type="button"
              className="btn ghost small review-next-frame"
              onClick={() => {
                const current = items.findIndex((item) => item.analysis_id === active.analysis_id);
                const next = items[current + 1];
                if (next) {
                  setSelected(0);
                  setNote("");
                  onOpen(next, 0);
                }
              }}
            >
              Следующий кадр →
            </button>
          </>
        ) : (
          <p className="review-saved">Находки появятся после выбора кадра.</p>
        )}
      </aside>
    </div>
  );
}
