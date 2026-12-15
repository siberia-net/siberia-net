import { useEffect, useMemo, useRef, useState } from "react";
import {
  diagnoseLeaf,
  getAgroModel,
  getPassport,
  type AgroDiagnosis,
  type Analysis as AnalysisType,
  type Passport,
} from "../lib/api";
import { friendlyError, formatDate, OBJECT_CLASS_RU, percent } from "../lib/format";
import { QueueDetail } from "./QueueDetail";
import {
  Disclosure,
  EvidenceBadge,
  Icon,
  LoadingBlock,
  Notice,
  PageHeader,
  Spinner,
  type GoFn,
} from "./shared";
import {
  agroModelLabel,
  getAnalysisById,
  getAnalysisEvidence,
  getFieldCards,
  getObservationDetail,
  observationQueueItem,
  type Evidence,
  type FieldCard,
  type ObservationDetail,
} from "./workApi";

const CATEGORY_TITLE: Record<string, string> = {
  vegetation: "Анализ растительности",
  wildfire: "Признаки огня или дыма",
  fire: "Признаки огня",
  smoke: "Признаки дыма",
  fire_and_smoke: "Признаки огня и дыма",
  uncertain: "Результат неопределённый",
  clear: "Признаков не обнаружено",
  unavailable: "Анализ недоступен",
  objects: "Находки в кадре",
};

function categorySummary(analysis: AnalysisType): string {
  const comps = (analysis.components || {}) as Record<string, Record<string, unknown>>;
  const vegetation = (comps.vegetation?.vegetation_fraction ?? (analysis.vegetation as Record<string, unknown> | undefined)?.vegetation_fraction) as number | undefined;
  if (analysis.category === "vegetation") {
    if (typeof vegetation === "number") return `Видимая доля растительности в кадре: ${Math.round(vegetation * 100)}%.`;
    return "Кадр обработан локально. Проверьте результат и исходный снимок.";
  }
  if (analysis.category === "objects") {
    const counts = new Map<string, number>();
    for (const det of analysis.detections || []) {
      const label = OBJECT_CLASS_RU[det.class_name] || det.class_name;
      counts.set(label, (counts.get(label) || 0) + 1);
    }
    if (!counts.size) return "Модель не выделила находок в кадре.";
    return `Найдено ${analysis.detections.length}: ${[...counts.entries()].map(([label, count]) => `${label} — ${count}`).join(", ")}.`;
  }
  if (typeof analysis.confidence === "number") {
    return `${CATEGORY_TITLE[analysis.category] || analysis.category}. Уверенность модели: ${Math.round(analysis.confidence * 100)}%.`;
  }
  return CATEGORY_TITLE[analysis.category] || "Результат анализа кадра.";
}

export function Analysis({
  go,
  analysisId,
  fieldId,
  projectId,
}: {
  go: GoFn;
  analysisId?: string;
  fieldId?: string;
  projectId?: string;
}) {
  if (analysisId) {
    return <FrameAnalysis go={go} analysisId={analysisId} projectId={projectId} />;
  }
  return <LeafDiagnosis go={go} initialFieldId={fieldId} />;
}

function LeafDiagnosis({ go, initialFieldId }: { go: GoFn; initialFieldId?: string }) {
  const [fields, setFields] = useState<FieldCard[]>([]);
  const [targetField, setTargetField] = useState(initialFieldId || "");
  const [file, setFile] = useState<File | null>(null);
  const [preview, setPreview] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [modelInfo, setModelInfo] = useState<Awaited<ReturnType<typeof getAgroModel>> | null>(null);
  const [diagnosis, setDiagnosis] = useState<AgroDiagnosis | null>(null);
  const [observation, setObservation] = useState<ObservationDetail | null>(null);
  const [modelError, setModelError] = useState("");
  const inputRef = useRef<HTMLInputElement>(null);
  const dropRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    getFieldCards()
      .then((data) => setFields(data.items.filter((card) => card.kind === "field" && !card.is_demo)))
      .catch(() => undefined);
    getAgroModel()
      .then(setModelInfo)
      .catch((exc) => setModelError(friendlyError(exc)));
    return () => {
      if (preview) URL.revokeObjectURL(preview);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    if (initialFieldId) setTargetField(initialFieldId);
  }, [initialFieldId]);

  const pickFile = (incoming: File | null | undefined) => {
    if (!incoming) return;
    if (!incoming.type.startsWith("image/")) {
      setError("Нужен файл изображения: JPG, PNG или WebP.");
      return;
    }
    if (incoming.size > 10 * 1024 * 1024) {
      setError("Файл больше 10 МБ. Уменьшите снимок или выберите другой.");
      return;
    }
    if (preview) URL.revokeObjectURL(preview);
    setFile(incoming);
    setPreview(URL.createObjectURL(incoming));
    setDiagnosis(null);
    setObservation(null);
    setError("");
  };

  const run = async () => {
    if (!file) {
      setError("Выберите снимок листа или растения.");
      return;
    }
    setBusy(true);
    setError("");
    try {
      const response = await diagnoseLeaf(file, targetField || undefined);
      setDiagnosis(response.diagnosis);
      if (response.observation_id) {
        const detail = await getObservationDetail(response.observation_id);
        setObservation(detail);
      }
    } catch (exc) {
      setError(friendlyError(exc));
    } finally {
      setBusy(false);
    }
  };

  const refreshObservation = async () => {
    if (!observation) return;
    try {
      setObservation(await getObservationDetail(observation.id));
    } catch {
      // оставляем прежнее состояние
    }
  };

  const fieldName = fields.find((card) => card.field_id === targetField)?.name || "Без привязки к полю";
  const activeModel = modelInfo?.items?.find((item) => item.id === modelInfo.model);

  return (
    <div className="k2-view">
      <PageHeader
        title="Анализ"
        description="Загрузите фото листа или растения. KARDON подскажет вероятный признак и сохранит результат как предположение модели до проверки специалистом."
      />

      <div className="k2-analysis-grid">
        <section className="k2-block">
          <div className="k2-block-head">
            <div>
              <h2>Диагностика растения по фото</h2>
              <p>Один снимок — один результат с доказательным статусом и возможностью подтвердить или исправить.</p>
            </div>
          </div>

          {modelError || (modelInfo && !modelInfo.available) ? (
            <Notice
              tone="warn"
              action={<button type="button" className="k2-btn is-small" onClick={() => go("settings", { tab: "models" })}>Настроить модель</button>}
            >
              Локальная модель диагностики растений не установлена или недоступна. Откройте настройки моделей и установите рекомендуемый комплект.
            </Notice>
          ) : null}

          <div className="k2-form-grid is-two">
            <label className="k2-field">
              <span>Поле (необязательно)</span>
              <select value={targetField} onChange={(event) => setTargetField(event.target.value)}>
                <option value="">Без привязки к полю</option>
                {fields.map((card) => (
                  <option key={card.field_id} value={card.field_id}>{card.name} · {card.crop || "культура не указана"}</option>
                ))}
              </select>
            </label>
            <div className="k2-field">
              <span>Активная модель</span>
              <div className="k2-model-line">
                <b>{agroModelLabel(modelInfo?.model)}</b>
                <button type="button" className="k2-link" onClick={() => go("settings", { tab: "models" })}>Сменить</button>
              </div>
            </div>
          </div>

          <div
            className={`k2-leaf-upload${preview ? " has-preview" : ""}`}
            ref={dropRef}
            onDragOver={(event) => {
              event.preventDefault();
              dropRef.current?.classList.add("is-over");
            }}
            onDragLeave={() => dropRef.current?.classList.remove("is-over")}
            onDrop={(event) => {
              event.preventDefault();
              dropRef.current?.classList.remove("is-over");
              pickFile(event.dataTransfer.files?.[0]);
            }}
          >
            {preview ? (
              <>
                <img src={preview} alt="Выбранный снимок растения" />
                <div className="k2-leaf-upload-side">
                  <b>{file?.name}</b>
                  <span>{file ? `${Math.round(file.size / 1024)} КБ` : ""}</span>
                  <div className="k2-link-row">
                    <button type="button" className="k2-btn is-primary" disabled={busy} onClick={() => void run()}>
                      {busy ? <Spinner label="Анализируем…" /> : "Проверить снимок"}
                    </button>
                    <button type="button" className="k2-btn is-ghost" disabled={busy} onClick={() => inputRef.current?.click()}>Другой файл</button>
                  </div>
                </div>
              </>
            ) : (
              <>
                <span className="k2-empty-icon"><Icon name="leaf" size={24} /></span>
                <div>
                  <b>Перетащите фото листа или растения</b>
                  <span>JPG, PNG или WebP до 10 МБ. Лучше — один лист на однородном фоне при хорошем освещении.</span>
                </div>
                <button type="button" className="k2-btn" onClick={() => inputRef.current?.click()}>Выбрать фото</button>
              </>
            )}
            <input
              ref={inputRef}
              type="file"
              accept="image/jpeg,image/png,image/webp"
              hidden
              onChange={(event) => {
                pickFile(event.target.files?.[0]);
                event.target.value = "";
              }}
            />
          </div>
          {error ? <Notice tone="error" onClose={() => setError("")}>{error}</Notice> : null}
        </section>

        <aside className="k2-block k2-about-model">
          <h2>Как читать результат</h2>
          <ul className="k2-limits">
            <li>Модель предлагает вероятный признак, а не ставит окончательный диагноз.</li>
            <li>Результат хранится как предположение модели, пока специалист не подтвердит или не исправит его.</li>
            <li>Подтверждённые и исправленные записи попадают в отчёты отдельно от исходных прогнозов.</li>
          </ul>
          {modelInfo?.metrics ? (
            <Disclosure summary="Сведения о модели">
              <dl className="k2-facts is-two">
                <div><dt>Датасет</dt><dd>{String(modelInfo.metrics.dataset || "—")}</dd></div>
                <div><dt>Архитектура</dt><dd>{String(modelInfo.metrics.architecture || "—")}</dd></div>
                <div><dt>Идентификатор</dt><dd className="k2-mono">{modelInfo.model}</dd></div>
                <div><dt>Классов</dt><dd>{String(modelInfo.metrics.classes ?? "—")}</dd></div>
                <div><dt>Тест accuracy</dt><dd>{modelInfo.metrics.test_accuracy != null ? `${Math.round(modelInfo.metrics.test_accuracy * 100)}%` : "—"}</dd></div>
                {modelInfo.calibration?.temperature ? (
                  <div><dt>Калибровка</dt><dd>T = {modelInfo.calibration.temperature}</dd></div>
                ) : null}
                {modelInfo.calibration?.test?.ece_after != null ? (
                  <div><dt>ECE после калибровки</dt><dd>{Math.round(Number(modelInfo.calibration.test.ece_after) * 100)}%</dd></div>
                ) : null}
              </dl>
              <p className="k2-fine">{modelInfo.note}</p>
              {modelInfo.calibration?.test?.accuracy != null ? (
                <p className="k2-fine">
                  На независимом тесте PlantDoc калиброванная уверенность даёт accuracy {Math.round(Number(modelInfo.calibration.test.accuracy) * 100)}%;
                  ECE {Math.round(Number(modelInfo.calibration.test.ece_before || 0) * 100)}% → {Math.round(Number(modelInfo.calibration.test.ece_after || 0) * 100)}%.
                </p>
              ) : null}
              {activeModel?.metrics?.license ? <p className="k2-fine">Лицензия: {activeModel.metrics.license}</p> : null}
            </Disclosure>
          ) : null}
          <div className="k2-link-row">
            <button type="button" className="k2-btn is-ghost is-small" onClick={() => go("tasks")}>Очередь проверки</button>
          </div>
        </aside>
      </div>

      {diagnosis && observation ? (
        <section className="k2-block k2-result-block" aria-live="polite">
          <div className="k2-result-head">
            <div>
              <span className="k2-label">Результат диагностики</span>
              <h2>
                {observation.review_status === "corrected"
                  ? `${observation.corrected_crop || observation.crop || "Культура не указана"} · ${observation.corrected_disease || observation.disease}`
                  : `${observation.crop || "Культура не указана"} · ${observation.disease}`}
              </h2>
              <p>
                {observation.review_status === "corrected" ? (
                  <>Специалист исправил предположение модели «{diagnosis.crop || "—"} · {diagnosis.disease}» (уверенность {percent(diagnosis.confidence)}). Исправление сохранено отдельно.</>
                ) : observation.review_status === "confirmed" ? (
                  <>Специалист подтвердил результат модели (уверенность {percent(diagnosis.confidence)}).</>
                ) : observation.review_status === "rejected" ? (
                  <>Специалист отклонил предположение модели «{diagnosis.crop || "—"} · {diagnosis.disease}».</>
                ) : (
                  <>Модель предполагает этот признак. Проверьте снимок и подтвердите или исправьте результат.</>
                )}
              </p>
              {diagnosis.guidance ? (
                <p className="k2-confidence-summary">{diagnosis.guidance.summary}</p>
              ) : null}
            </div>
            <div className={`k2-result-confidence is-${diagnosis.guidance?.band || "medium"}`}>
              <span>{diagnosis.guidance?.calibrated ? "Калиброванная уверенность" : "Уверенность модели"}</span>
              <b>{percent(observation.confidence)}</b>
              <div className="k2-bar"><i style={{ width: `${Math.round((observation.confidence || 0) * 100)}%` }} /></div>
              {diagnosis.guidance ? <small>{diagnosis.guidance.title}</small> : null}
            </div>
          </div>
          {diagnosis.guidance ? (
            <Disclosure summary="Как рассчитана уверенность">
              <dl className="k2-facts is-two">
                <div><dt>Уверенность модели</dt><dd>{percent(diagnosis.raw_confidence ?? diagnosis.confidence)}</dd></div>
                <div><dt>После калибровки</dt><dd>{percent(diagnosis.confidence)}</dd></div>
                {diagnosis.guidance.temperature ? (
                  <div><dt>Температура</dt><dd>{diagnosis.guidance.temperature}</dd></div>
                ) : null}
                {diagnosis.guidance.field_accuracy != null ? (
                  <div><dt>Accuracy на тесте</dt><dd>{Math.round(Number(diagnosis.guidance.field_accuracy) * 100)}%</dd></div>
                ) : null}
                {diagnosis.guidance.ece_after != null ? (
                  <div><dt>ECE</dt><dd>{Math.round(Number(diagnosis.guidance.ece_after) * 100)}%</dd></div>
                ) : null}
              </dl>
              <p className="k2-fine">
                {diagnosis.guidance.calibrated
                  ? "Уверенность скорректирована температурной калибровкой, обученной на валидационной части PlantDoc; класс прогноза при этом не меняется. Порог уверенного ответа — 70%."
                  : "Модель не калибрована: softmax-уверенность может быть завышена. Ориентируйтесь на проверку снимка специалистом."}
              </p>
            </Disclosure>
          ) : null}
          <QueueDetail
            item={observationQueueItem(observation, fieldName)}
            onChanged={refreshObservation}
            onOpenField={observation.field_id ? (id) => go("fields", { field: id }) : undefined}
          />
        </section>
      ) : null}
    </div>
  );
}

function FrameAnalysis({
  go,
  analysisId,
  projectId,
}: {
  go: GoFn;
  analysisId: string;
  projectId?: string;
}) {
  const [analysis, setAnalysis] = useState<AnalysisType | null>(null);
  const [evidence, setEvidence] = useState<Evidence | null>(null);
  const [reviews, setReviews] = useState<Record<string, { decision: string; note: string }>>({});
  const [passport, setPassport] = useState<Passport | null>(null);
  const [linkedField, setLinkedField] = useState<FieldCard | null>(null);
  const [layer, setLayer] = useState<"original" | "annotation" | "mask">("original");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    setError("");
    setAnalysis(null);
    setPassport(null);
    setLayer("original");
    (async () => {
      try {
        const [data, ev, pass] = await Promise.all([
          getAnalysisById(analysisId),
          getAnalysisEvidence(analysisId).catch(() => null),
          getPassport(analysisId).catch(() => null),
        ]);
        if (cancelled) return;
        setAnalysis(data);
        if (ev) {
          setEvidence(ev.evidence);
          setReviews(ev.reviews || {});
        }
        setPassport(pass);
        if (projectId) {
          const cards = await getFieldCards().catch(() => ({ items: [] as FieldCard[] }));
          if (!cancelled) setLinkedField(cards.items.find((card) => card.project_id === projectId) || null);
        }
      } catch (exc) {
        if (!cancelled) setError(friendlyError(exc));
      } finally {
        if (!cancelled) setLoading(false);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [analysisId, projectId]);

  const pendingIndices = useMemo(
    () => (analysis?.detections || []).map((_, index) => index).filter((index) => !reviews[String(index)]),
    [analysis, reviews],
  );

  if (loading) {
    return (
      <div className="k2-view">
        <LoadingBlock label="Открываем результат анализа…" />
      </div>
    );
  }
  if (error || !analysis) {
    return (
      <div className="k2-view">
        <button type="button" className="k2-back" onClick={() => go("surveys", projectId ? { project: projectId } : {})}>
          <Icon name="back" size={16} /> К съёмкам
        </button>
        <Notice tone="error" action={<button type="button" className="k2-btn is-small" onClick={() => window.location.reload()}>Повторить</button>}>
          {error || "Анализ не найден."}
        </Notice>
      </div>
    );
  }

  const detections = analysis.detections || [];
  const activeLayer = layer === "annotation" && !analysis.annotation_url ? "original" : layer === "mask" && !analysis.mask_url ? "original" : layer;
  const imageSrc =
    activeLayer === "annotation" ? analysis.annotation_url || analysis.image_url : activeLayer === "mask" ? analysis.mask_url || analysis.image_url : analysis.image_url;
  const passComps = (analysis.components || {}) as Record<string, Record<string, unknown>>;
  const quality = passComps.quality || {};
  const model = analysis.model || ({} as NonNullable<AnalysisType["model"]>);
  const targetItem = pendingIndices.length ? `finding:${analysisId}:${pendingIndices[0]}` : null;

  return (
    <div className="k2-view">
      <button type="button" className="k2-back" onClick={() => go("surveys", projectId ? { project: projectId } : {})}>
        <Icon name="back" size={16} /> {projectId ? "К съёмке" : "К съёмкам"}
      </button>

      <header className="k2-field-head">
        <div className="k2-field-title">
          <div className="k2-field-tags">
            {evidence ? <EvidenceBadge evidence={evidence} short={false} /> : null}
            <span className="k2-tag">{CATEGORY_TITLE[analysis.category] || analysis.category}</span>
            <span className="k2-tag">{formatDate(analysis.created_at, true)}</span>
          </div>
          <h1>{analysis.source_id || "Кадр съёмки"}</h1>
          <p>{categorySummary(analysis)}</p>
        </div>
        <div className="k2-page-actions">
          {targetItem ? (
            <button type="button" className="k2-btn is-primary" onClick={() => go("tasks", { item: targetItem, project: projectId || "" })}>
              Проверить находки ({pendingIndices.length})
            </button>
          ) : null}
          <button type="button" className="k2-btn" onClick={() => go("reports", { project: projectId || "", analysis: analysisId })}>
            <Icon name="reports" size={16} /> В отчёт
          </button>
          {linkedField?.field_id ? (
            <button type="button" className="k2-btn is-ghost" onClick={() => go("fields", { field: linkedField.field_id })}>
              Карточка поля
            </button>
          ) : null}
        </div>
      </header>

      <div className="k2-analysis-grid is-result">
        <section className="k2-block">
          <div className="k2-image-stage">
            {imageSrc ? <img src={imageSrc} alt={`Кадр ${analysis.source_id}`} /> : <div className="k2-media-empty">Изображение не сохранено</div>}
          </div>
          <div className="k2-layer-row" role="group" aria-label="Слои изображения">
            <button type="button" className={activeLayer === "original" ? "is-active" : ""} onClick={() => setLayer("original")}>Оригинал</button>
            {analysis.annotation_url ? (
              <button type="button" className={activeLayer === "annotation" ? "is-active" : ""} onClick={() => setLayer("annotation")}>Рамки</button>
            ) : null}
            {analysis.mask_url ? (
              <button type="button" className={activeLayer === "mask" ? "is-active" : ""} onClick={() => setLayer("mask")}>Маска растительности</button>
            ) : null}
          </div>
          {analysis.limitations?.length ? (
            <p className="k2-fine">{analysis.limitations[0]}</p>
          ) : null}
        </section>

        <aside className="k2-block">
          <h2>{analysis.category === "vegetation" ? "Что показал анализ" : "Что обнаружила модель"}</h2>
          {evidence ? (
            <ul className="k2-reasons">
              {evidence.reasons.map((line) => <li key={line}>{line}</li>)}
            </ul>
          ) : null}
          {analysis.category === "vegetation" ? (() => {
            const veg = (analysis.vegetation || {}) as Record<string, unknown>;
            const vegetablesQuality = (veg.quality || quality) as Record<string, unknown>;
            const number = (key: string) => {
              const value = veg[key];
              return typeof value === "number" && Number.isFinite(value) ? value : null;
            };
            const fraction = number("vegetation_fraction");
            const lowVigor = number("low_vigor_fraction");
            return (
              <dl className="k2-facts is-two">
                <div><dt>Доля растительности (ExG)</dt><dd>{fraction != null ? `${Math.round(fraction * 100)}%` : "—"}</dd></div>
                <div><dt>Средний ExG</dt><dd>{number("exg_mean")?.toFixed(3) ?? "—"}</dd></div>
                <div><dt>Средний VARI</dt><dd>{number("vari_mean")?.toFixed(3) ?? "—"}</dd></div>
                <div><dt>Средний GLI</dt><dd>{number("gli_mean")?.toFixed(3) ?? "—"}</dd></div>
                <div><dt>Низкая вегетация (VARI &lt; 0,10)</dt><dd>{lowVigor != null ? `${Math.round(lowVigor * 100)}%` : "—"}</dd></div>
                <div><dt>Качество кадра</dt><dd>{typeof vegetablesQuality.score === "number" ? `${Math.round(vegetablesQuality.score * 100)}%` : "—"}</dd></div>
              </dl>
            );
          })() : null}
          {detections.length ? (
            <ul className="k2-finding-list">
              {detections.map((det, index) => {
                const review = reviews[String(index)];
                return (
                  <li key={index}>
                    <div>
                      <b>{OBJECT_CLASS_RU[det.class_name] || det.class_name}</b>
                      <small>Уверенность {percent(det.confidence)}</small>
                    </div>
                    <span className={`k2-decision${review ? ` is-${review.decision}` : ""}`}>
                      {review
                        ? review.decision === "confirm"
                          ? "Подтверждено"
                          : review.decision === "error"
                            ? "Исправлено / отклонено"
                            : "Отложено"
                        : "Не проверено"}
                    </span>
                    {!review ? (
                      <button
                        type="button"
                        className="k2-link"
                        onClick={() => go("tasks", { item: `finding:${analysisId}:${index}`, project: projectId || "" })}
                      >
                        Проверить
                      </button>
                    ) : null}
                  </li>
                );
              })}
            </ul>
          ) : (
            <p className="k2-fine">Находок нет. Для аграрной съёмки это наблюдение, а не подтверждение отсутствия проблем на всём поле.</p>
          )}
          <div className="k2-link-row">
            <a className="k2-btn is-ghost is-small" href={`/api/analysis/${analysisId}/pdf`} target="_blank" rel="noreferrer">PDF-паспорт кадра</a>
            <a className="k2-btn is-ghost is-small" href={`/api/analysis/${analysisId}/json`} target="_blank" rel="noreferrer">JSON</a>
          </div>
        </aside>
      </div>

      <Disclosure summary="Технические подробности и проверяемость">
        <div className="k2-detail-grid">
          <div>
            <h3>Происхождение результата</h3>
            <dl className="k2-facts is-two">
              <div><dt>Модель</dt><dd>{model.model_id || "—"}</dd></div>
              <div><dt>Версия</dt><dd>{model.version || "—"}</dd></div>
              <div><dt>Задача</dt><dd>{model.task || "—"}</dd></div>
              <div><dt>Порог</dt><dd>{model.threshold ?? "—"}</dd></div>
              <div><dt>Размер</dt><dd>{analysis.width} × {analysis.height} px</dd></div>
              <div><dt>Статус</dt><dd>{analysis.status}</dd></div>
              <div><dt>SHA-256</dt><dd className="k2-mono">{analysis.image_sha256}</dd></div>
              <div><dt>Качество</dt><dd>{typeof quality.score === "number" ? `${Math.round(quality.score * 100)}% · ${String(quality.status || "—")}` : "—"}</dd></div>
              {passport?.audit_chain ? (
                <div><dt>Цепочка аудита</dt><dd>{passport.audit_chain.ok ? `целостна · ${passport.audit_chain.entries} записей` : "нарушена"}</dd></div>
              ) : null}
            </dl>
            {model.fingerprint ? <p className="k2-fine">Отпечаток модели: <span className="k2-mono">{model.fingerprint}</span></p> : null}
            {model.license ? <p className="k2-fine">Лицензия модели: {model.license}</p> : null}
          </div>
          <div>
            <h3>Ограничения</h3>
            <ul className="k2-limits">
              {(analysis.limitations || []).map((line) => <li key={line}>{line}</li>)}
              {(analysis.warnings || []).map((line) => <li key={line}>{line}</li>)}
              {!analysis.limitations?.length && !analysis.warnings?.length ? <li>Дополнительных предупреждений нет.</li> : null}
            </ul>
            {evidence ? <p className="k2-fine">{evidence.model.note}</p> : null}
          </div>
        </div>
      </Disclosure>
    </div>
  );
}
