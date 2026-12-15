import { useEffect, useState } from "react";
import { friendlyError, formatDate } from "../lib/format";
import { Disclosure, EvidenceBadge, Icon, Notice, PriorityBadge, Spinner } from "./shared";
import { queueAction, type QueueItem } from "./workApi";

type Action = "confirm" | "correct" | "reject" | "defer" | "needs_survey" | "comment";

export function QueueDetail({
  item,
  onChanged,
  onClose,
  onOpenField,
  onOpenAnalysis,
}: {
  item: QueueItem;
  onChanged: () => void | Promise<void>;
  onClose?: () => void;
  onOpenField?: (fieldId: string) => void;
  onOpenAnalysis?: (analysisId: string) => void;
}) {
  const [mode, setMode] = useState<"idle" | "correct">("idle");
  const [note, setNote] = useState(item.review_note || "");
  const [reviewer, setReviewer] = useState(() => {
    try {
      return window.localStorage.getItem("kardon.reviewer") || "Агроном";
    } catch {
      return "Агроном";
    }
  });
  const [crop, setCrop] = useState(item.corrected?.crop || "");
  const [disease, setDisease] = useState(item.corrected?.disease || "");
  const [busy, setBusy] = useState<Action | "">("");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  useEffect(() => {
    setMode("idle");
    setNote(item.review_note || "");
    setCrop(item.corrected?.crop || "");
    setDisease(item.corrected?.disease || "");
    setError("");
    setNotice("");
  }, [item.id, item.review_note, item.corrected?.crop, item.corrected?.disease]);

  const run = async (action: Action) => {
    setError("");
    setNotice("");
    if (action === "comment" && !note.trim()) {
      setError("Напишите комментарий перед сохранением.");
      return;
    }
    if (action === "correct" && item.kind === "plant_observation" && !crop.trim() && !disease.trim()) {
      setError("Укажите исправленную культуру или признак.");
      return;
    }
    if (action === "reject" && item.kind === "frame_finding" && !note.trim()) {
      setError("Опишите причину отклонения — она попадёт в историю наблюдения.");
      return;
    }
    setBusy(action);
    try {
      if (reviewer.trim()) {
        try {
          window.localStorage.setItem("kardon.reviewer", reviewer.trim());
        } catch {
          // localStorage может быть недоступен
        }
      }
      await queueAction(item.id, {
        action,
        crop: action === "correct" ? crop : undefined,
        disease: action === "correct" ? disease : undefined,
        note: note.trim(),
        reviewer: reviewer.trim(),
      });
      const messages: Record<Action, string> = {
        confirm: "Подтверждено специалистом.",
        correct: item.kind === "plant_observation" ? "Исправление сохранено." : "Находка исправлена / отклонена, причина сохранена.",
        reject: "Отклонено специалистом.",
        defer: "Отложено; наблюдение останется в очереди.",
        needs_survey: "Запрошено дополнительное обследование — задача создана.",
        comment: "Комментарий сохранён.",
      };
      setNotice(messages[action]);
      await onChanged();
    } catch (exc) {
      setError(friendlyError(exc));
    } finally {
      setBusy("");
    }
  };

  const isObservation = item.kind === "plant_observation";
  const corrected = item.status === "corrected" && (item.corrected?.crop || item.corrected?.disease);
  const title = corrected
    ? `${item.corrected?.crop || "Культура не указана"} · ${item.corrected?.disease || item.title}`
    : item.title;
  return (
    <div className="k2-detail">
      <header className="k2-detail-head">
        <div>
          <div className="k2-detail-kicker">
            <EvidenceBadge evidence={item.evidence} short={false} />
            {item.is_demo ? <span className="k2-tag is-demo">Демо</span> : null}
          </div>
          <h2>{title}</h2>
          <p>{item.subtitle}</p>
        </div>
        {onClose ? (
          <button type="button" className="k2-icon-btn" onClick={onClose} aria-label="Закрыть наблюдение">
            <Icon name="close" size={18} />
          </button>
        ) : null}
      </header>

      {error ? <Notice tone="error" onClose={() => setError("")}>{error}</Notice> : null}
      {notice ? <Notice tone="ok" onClose={() => setNotice("")}>{notice}</Notice> : null}

      <div className="k2-detail-grid">
        <div className="k2-detail-media">
          {item.image_url ? (
            <img src={item.image_url} alt={item.title} loading="lazy" />
          ) : (
            <div className="k2-media-empty">Исходный снимок не сохранён</div>
          )}
          <div className="k2-link-row">
            {onOpenField && item.field_id ? (
              <button type="button" className="k2-btn is-ghost is-small" onClick={() => onOpenField(item.field_id)}>
                Открыть поле
              </button>
            ) : null}
            {onOpenAnalysis && item.analysis_id ? (
              <button type="button" className="k2-btn is-ghost is-small" onClick={() => onOpenAnalysis(item.analysis_id!)}>
                Открыть кадр
              </button>
            ) : null}
          </div>
        </div>

        <div className="k2-detail-info">
          <section className="k2-detail-section">
            <h3>Что это значит</h3>
            <ul className="k2-reasons">
              {item.evidence.reasons.map((line) => <li key={line}>{line}</li>)}
            </ul>
            <dl className="k2-facts is-two">
              <div><dt>Уверенность модели</dt><dd>{item.confidence != null ? `${Math.round(item.confidence * 100)}%` : "—"}</dd></div>
              <div><dt>Возраст</dt><dd>{item.age_days} дн.</dd></div>
              <div><dt>Качество исходника</dt><dd>{item.evidence.source_quality.level === "good" ? "пригоден" : item.evidence.source_quality.level === "fair" ? "с оговорками" : item.evidence.source_quality.level === "poor" ? "низкое" : "не оценено"}</dd></div>
              <div><dt>Создано</dt><dd>{formatDate(item.created_at, true)}</dd></div>
            </dl>
            <p className="k2-fine">{item.evidence.source_quality.note}</p>
          </section>

          {item.priority.factors.length ? (
            <section className="k2-detail-section">
              <div className="k2-inline-title">
                <h3>Почему в очереди</h3>
                <PriorityBadge priority={item.priority} />
              </div>
              <ul className="k2-priority-factors">
                {item.priority.factors.map((factor) => (
                  <li key={factor.label}>
                    <span>{factor.label}</span>
                    <b>+{factor.weight}</b>
                  </li>
                ))}
              </ul>
              <p className="k2-fine">{item.priority.explanation}</p>
            </section>
          ) : null}
        </div>
      </div>

      <section className="k2-detail-section k2-review-box">
        <h3>Решение специалиста</h3>
        <div className="k2-form-grid is-two">
          <label className="k2-field">
            <span>Кто проверяет</span>
            <input value={reviewer} onChange={(event) => setReviewer(event.target.value)} placeholder="Имя или должность" />
          </label>
          {mode === "correct" && isObservation ? (
            <>
              <label className="k2-field">
                <span>Исправленная культура</span>
                <input value={crop} onChange={(event) => setCrop(event.target.value)} placeholder="Например, пшеница" />
              </label>
              <label className="k2-field">
                <span>Исправленный признак</span>
                <input value={disease} onChange={(event) => setDisease(event.target.value)} placeholder="Например, пятнистость листьев" />
              </label>
            </>
          ) : null}
        </div>
        <label className="k2-field">
          <span>{mode === "correct" || isObservation ? "Комментарий к решению" : "Комментарий или причина исправления"}</span>
          <textarea
            rows={3}
            value={note}
            onChange={(event) => setNote(event.target.value)}
            placeholder={isObservation ? "Что видно на снимке, что проверить на месте…" : "Почему находку нужно исправить или отложить…"}
          />
        </label>
        <div className="k2-action-row">
          <button type="button" className="k2-btn is-primary" disabled={Boolean(busy)} onClick={() => void run("confirm")}>
            {busy === "confirm" ? <Spinner label="Сохраняем…" /> : "Подтвердить"}
          </button>
          {isObservation ? (
            <button
              type="button"
              className={`k2-btn${mode === "correct" ? " is-selected" : ""}`}
              disabled={Boolean(busy)}
              onClick={() => {
                setMode((value) => (value === "correct" ? "idle" : "correct"));
                setError("");
              }}
            >
              Исправить
            </button>
          ) : (
            <button type="button" className="k2-btn" disabled={Boolean(busy)} onClick={() => void run("reject")}>
              {busy === "reject" ? <Spinner label="Сохраняем…" /> : "Исправить / отклонить"}
            </button>
          )}
          <button type="button" className="k2-btn is-ghost" disabled={Boolean(busy)} onClick={() => void run("defer")}>
            {busy === "defer" ? <Spinner label="…" /> : "Отложить"}
          </button>
          <button type="button" className="k2-btn is-ghost" disabled={Boolean(busy)} onClick={() => void run("needs_survey")}>
            {busy === "needs_survey" ? <Spinner label="…" /> : "Запросить обследование"}
          </button>
          <button type="button" className="k2-btn is-quiet" disabled={Boolean(busy)} onClick={() => void run("comment")}>
            {busy === "comment" ? <Spinner label="…" /> : "Сохранить комментарий"}
          </button>
        </div>
        {mode === "correct" && isObservation ? (
          <div className="k2-action-row">
            <button type="button" className="k2-btn is-primary" disabled={Boolean(busy)} onClick={() => void run("correct")}>
              {busy === "correct" ? <Spinner label="Сохраняем…" /> : "Сохранить исправление"}
            </button>
            <span className="k2-fine">Исправление сохраняется отдельно от исходного предположения модели.</span>
          </div>
        ) : null}
      </section>

      {item.history && item.history.length ? (
        <section className="k2-detail-section">
          <h3>История проверок</h3>
          <ul className="k2-history">
            {item.history.map((entry) => (
              <li key={entry.id}>
                <b>{formatDate(entry.created_at, true)}</b>
                <span>
                  {entry.decision === "confirm" ? "Подтверждено" : entry.decision === "correct" ? "Исправлено" : entry.decision === "reject" ? "Отклонено" : entry.decision === "defer" ? "Отложено" : entry.decision === "needs_survey" ? "Запрошено обследование" : "Комментарий"}
                  {entry.crop || entry.disease ? ` → ${entry.crop || "—"} · ${entry.disease || "—"}` : ""}
                  {entry.reviewer ? ` · ${entry.reviewer}` : ""}
                </span>
                {entry.note ? <p>{entry.note}</p> : null}
              </li>
            ))}
          </ul>
        </section>
      ) : null}

      {item.comments.length ? (
        <section className="k2-detail-section">
          <h3>Комментарии</h3>
          <ul className="k2-comments">
            {item.comments.map((comment) => (
              <li key={comment.id}>
                <b>{comment.author || "Специалист"}</b>
                <span>{formatDate(comment.created_at, true)}</span>
                <p>{comment.note}</p>
              </li>
            ))}
          </ul>
        </section>
      ) : null}

      <Disclosure summary="Технические подробности и проверяемость">
        <dl className="k2-facts is-two">
          <div><dt>Модель</dt><dd>{item.evidence.model.id}</dd></div>
          <div><dt>Версия</dt><dd>{item.evidence.model.version || "—"}</dd></div>
          <div><dt>SHA-256 снимка</dt><dd className="k2-mono">{item.evidence.source.sha256 ? `${item.evidence.source.sha256.slice(0, 24)}…` : "—"}</dd></div>
          <div><dt>Источник</dt><dd>{item.evidence.source.source || "—"}</dd></div>
          <div><dt>Статус проверки</dt><dd>{item.status}</dd></div>
          <div><dt>Возраст</dt><dd>{item.evidence.age_days} дн.</dd></div>
        </dl>
        {item.evidence.assessment ? (
          <section className="k2-detail-section">
            <h3>KARDON Evidence</h3>
            <dl className="k2-facts is-two">
              <div><dt>Применимость</dt><dd>{item.evidence.assessment.applicability.label}</dd></div>
              <div><dt>Домен</dt><dd>{item.evidence.assessment.applicability.domain.label}</dd></div>
              <div><dt>Протокол данных</dt><dd>{item.evidence.assessment.provenance.manifest || item.evidence.assessment.provenance.dataset || "—"}</dd></div>
              <div><dt>История проверок</dt><dd>{item.evidence.assessment.review.history_entries} записей</dd></div>
            </dl>
            <p className="k2-fine">{item.evidence.assessment.recommended_action}</p>
            <p className="k2-fine">{item.evidence.assessment.confidence.threshold_note}</p>
          </section>
        ) : null}
        {item.evidence.model.alternatives && item.evidence.model.alternatives.length ? (
          <div className="k2-alternatives">
            <span className="k2-label">Альтернативные версии модели</span>
            <ul>
              {item.evidence.model.alternatives.map((alt) => (
                <li key={alt.label}><span>{alt.label}</span><b>{Math.round(alt.confidence * 100)}%</b></li>
              ))}
            </ul>
          </div>
        ) : null}
        <p className="k2-fine">{item.evidence.model.note}</p>
      </Disclosure>
    </div>
  );
}
