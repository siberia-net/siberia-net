import { useEffect, useMemo, useRef, useState } from "react";
import {
  apiUrl,
  diagnoseLeaf,
  getAgroModel,
  getPassport,
  type AgroDiagnosis,
  type Analysis as AnalysisType,
  type Passport,
} from "../lib/api";
import { friendlyError, formatDate, OBJECT_CLASS_RU, percent } from "../lib/format";
import { GroupedBarChart, HeatmapChart, ReliabilityChart } from "../charts/core";
import { BatchAnalysis } from "./BatchAnalysis";
import { FrameAnalyzer } from "./FrameAnalyzer";
import { QueueDetail } from "./QueueDetail";
import {
  Disclosure,
  EvidenceBadge,
  Icon,
  LoadingBlock,
  Notice,
  PageHeader,
  RiskCoverageChart,
  Spinner,
  Tabs,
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
  initialTab,
}: {
  go: GoFn;
  analysisId?: string;
  fieldId?: string;
  projectId?: string;
  initialTab?: string;
}) {
  if (analysisId) {
    return <FrameAnalysis go={go} analysisId={analysisId} projectId={projectId} />;
  }
  return <AnalysisHub go={go} fieldId={fieldId} initialTab={initialTab} />;
}

function AnalysisHub({ go, fieldId, initialTab }: { go: GoFn; fieldId?: string; initialTab?: string }) {
  const normalize = (value?: string) => (value === "batch" || value === "frame" ? value : "leaf");
  const [tab, setTab] = useState(() => normalize(initialTab));
  useEffect(() => {
    if (initialTab) setTab(normalize(initialTab));
  }, [initialTab]);
  return (
    <div className="k2-view">
      <PageHeader
        title="Анализ"
        description="Диагностика листа по одному фото, пакетная обработка до 20 снимков и анализ отдельного кадра. Результат модели — предположение до проверки специалистом."
      />
      <Tabs
        ariaLabel="Режимы анализа"
        active={tab}
        onChange={setTab}
        tabs={[
          { id: "leaf", label: "Лист растения" },
          { id: "batch", label: "Пакет фото" },
          { id: "frame", label: "Кадр: дым, растительность, объекты" },
        ]}
      />
      <div className="k2-tab-body">
        {tab === "leaf" ? <LeafDiagnosis go={go} initialFieldId={fieldId} /> : null}
        {tab === "batch" ? <BatchAnalysis go={go} initialFieldId={fieldId} /> : null}
        {tab === "frame" ? <FrameAnalyzer go={go} fieldId={fieldId} /> : null}
      </div>
    </div>
  );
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
  const perClass = modelInfo?.metrics?.per_class || {};
  const worstClasses = Object.entries(perClass)
    .sort((left, right) => left[1].f1 - right[1].f1)
    .slice(0, 8);
  const confusion = modelInfo?.metrics?.confusion || [];
  const classNames = modelInfo?.metrics?.class_names || [];
  const reliability = modelInfo?.calibration?.test?.reliability || [];
  const highBand = modelInfo?.calibration?.test?.band_accuracy?.find((band) => band.band === "high");
  const assessment = observation?.evidence?.assessment;

  return (
    <>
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
                  На независимом тесте ({modelInfo.calibration.test.test_images ?? "—"} фото) калиброванная уверенность даёт accuracy{" "}
                  {Math.round(Number(modelInfo.calibration.test.accuracy) * 100)}%
                  {modelInfo.calibration.test.accuracy_ci95
                    ? ` (95% ДИ ${Math.round(modelInfo.calibration.test.accuracy_ci95[0] * 100)}–${Math.round(modelInfo.calibration.test.accuracy_ci95[1] * 100)}%)`
                    : ""}
                  ; ECE {Math.round(Number(modelInfo.calibration.test.ece_before || 0) * 100)}% → {Math.round(Number(modelInfo.calibration.test.ece_after || 0) * 100)}%.
                </p>
              ) : null}
              {highBand && highBand.accuracy != null ? (
                <p className="k2-fine">
                  <b>Простое резюме:</b> при уверенности модели ≥ 70% верно {Math.round((highBand.accuracy as number) * 100)}% прогнозов
                  ({highBand.images - highBand.errors} из {highBand.images}); ошибок — {highBand.errors}. Это правило интерфейса, а не гарантия:
                  проверка специалистом нужна всегда.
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

      {modelInfo ? (
        <section className="k2-block k2-model-analytics" aria-labelledby="model-analytics-title">
          <div className="k2-block-head">
            <div>
              <h2 id="model-analytics-title">Научная аналитика модели</h2>
              <p>
                Эмпирические метрики на независимом очищенном тесте: риск–покрытие, надёжность калибровки, ошибки по классам.
                Это расширенный раздел для специалиста; для рабочего решения достаточно резюме выше. Проверка специалистом обязательна в любом случае.
              </p>
            </div>
          </div>
          {modelInfo?.calibration?.test?.risk_coverage?.length || reliability.length ? (
            <div className="kc-chart-grid">
                        {modelInfo?.calibration?.test?.risk_coverage?.length ? (
            <RiskCoverageChart rows={modelInfo.calibration.test.risk_coverage} />
          ) : null}

                            {reliability.length ? (
                <ReliabilityChart
                  bins={reliability}
                  title="Диаграмма надёжности калибровки"
                  subtitle="Наблюдаемая точность против уверенности модели на независимом тесте; пунктир — идеальная калибровка"
                  name="kardon-model-reliability"
                  footnote="Столбцы на фоне — число кадров в интервале уверенности. Точки показывают фактическую точность; идеальная калибровка лежит на диагонали."
                />
              ) : null}

            </div>
          ) : null}
          {modelInfo?.calibration?.test?.selective?.length || worstClasses.length || confusion.length ? (
            <Disclosure summary="Подробные таблицы, ошибки по классам и матрица ошибок">
                            {worstClasses.length ? (
                <GroupedBarChart
                  title="Худшие классы по F1"
                  subtitle="Precision и recall для 8 наиболее сложных классов на независимом тесте"
                  categories={worstClasses.map(([name]) => name)}
                  series={[
                    { id: "precision", name: "Precision", color: "steel", values: worstClasses.map(([, item]) => item.precision) },
                    { id: "recall", name: "Recall", color: "pollen", values: worstClasses.map(([, item]) => item.recall) },
                  ]}
                  formatY={(value) => `${Math.round(value * 100)}%`}
                  unit="Доля, %"
                  height={280}
                  name="kardon-model-worst-classes"
                  animateKey={modelInfo?.model}
                  footnote="Похожие болезни листьев различаются ненадёжно; низкий recall класса означает пропущенные случаи. Полная таблица — ниже."
                />
              ) : null}

                            {perClass && Object.keys(perClass).length ? (
                <Disclosure summary="Per-class precision, recall и F1">
                  <div className="kc-scroll-wrap">
                    <table className="k2-table">
                      <thead>
                        <tr>
                          <th>Класс</th>
                          <th className="is-num">Объектов</th>
                          <th className="is-num">Precision</th>
                          <th className="is-num">Recall</th>
                          <th className="is-num">F1</th>
                        </tr>
                      </thead>
                      <tbody>
                        {Object.entries(perClass)
                          .sort((left, right) => left[1].f1 - right[1].f1)
                          .map(([name, item]) => (
                            <tr key={name}>
                              <td>{name}</td>
                              <td className="is-num">{item.total}</td>
                              <td className="is-num">{Math.round(item.precision * 100)}%</td>
                              <td className="is-num">{Math.round(item.recall * 100)}%</td>
                              <td className="is-num"><b>{Math.round(item.f1 * 100)}%</b></td>
                            </tr>
                          ))}
                      </tbody>
                    </table>
                  </div>
                </Disclosure>
              ) : null}

                            {confusion.length && classNames.length ? (
                <Disclosure summary="Матрица ошибок (27 × 27)">
                  <HeatmapChart
                    title="Матрица ошибок"
                    subtitle={`Строки — истинный класс, столбцы — предсказанный; тест: ${modelInfo?.calibration?.test?.test_images ?? "—"} фото`}
                    xLabels={classNames}
                    yLabels={classNames}
                    matrix={confusion}
                    xTitle="Предсказанный класс"
                    yTitle="Истинный класс"
                    formatValue={(value) => String(Math.round(value))}
                    showValues={false}
                    name="kardon-model-confusion"
                    animateKey={modelInfo?.model}
                    footnote="Диагональ — верные ответы; вне диагонали — путаница между классами. Ячейки без ошибок могут быть пустыми."
                  />
                </Disclosure>
              ) : null}

                        {modelInfo?.calibration?.test?.selective?.length ? (
            <Disclosure summary="Порог уверенности и empirical-точность">
              <div className="k2-table-wrap">
                <table className="k2-table">
                  <thead>
                    <tr>
                      <th>Порог</th>
                      <th className="is-num">Покрытие</th>
                      <th className="is-num">Точность принятых</th>
                      <th className="is-num">Отклонено на проверку</th>
                    </tr>
                  </thead>
                  <tbody>
                    {(modelInfo.calibration.test.selective || []).map((row) => (
                      <tr key={row.threshold}>
                        <td className="is-num">≥ {Math.round(row.threshold * 100)}%</td>
                        <td className="is-num">{Math.round(row.coverage * 100)}%</td>
                        <td className="is-num">{row.accuracy != null ? `${Math.round(row.accuracy * 100)}%` : "—"}</td>
                        <td className="is-num">{row.abstained}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              {modelInfo.calibration.test.band_accuracy?.length ? (
                <div className="k2-table-wrap">
                  <table className="k2-table">
                    <thead>
                      <tr>
                        <th>Полоса уверенности</th>
                        <th className="is-num">Фото</th>
                        <th className="is-num">Точность</th>
                        <th className="is-num">Ошибок</th>
                      </tr>
                    </thead>
                    <tbody>
                      {modelInfo.calibration.test.band_accuracy.map((row) => (
                        <tr key={row.band}>
                          <td>{row.band === "low" ? "< 55%" : row.band === "medium" ? "55–70%" : "≥ 70%"}</td>
                          <td className="is-num">{row.images}</td>
                          <td className="is-num">{row.accuracy != null ? `${Math.round(row.accuracy * 100)}%` : "—"}</td>
                          <td className="is-num">{row.errors}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              ) : null}
            </Disclosure>
          ) : null}

                        {modelInfo?.calibration?.test?.risk_coverage?.length ? (
            <Disclosure summary="Таблица покрытия и риска">
              <p className="k2-fine">
                Доля кадров, которые модель обрабатывает при данном уровне риска ошибки на независимом тесте. Это не гарантия для вашего поля;
                проверка специалистом обязательна в любом случае.
              </p>
              <div className="k2-table-wrap">
                <table className="k2-table">
                  <thead>
                    <tr>
                      <th>Принято кадров</th>
                      <th className="is-num">Покрытие</th>
                      <th className="is-num">Точность принятых</th>
                      <th className="is-num">Риск ошибки</th>
                    </tr>
                  </thead>
                  <tbody>
                    {(modelInfo.calibration.test.risk_coverage || []).map((row) => (
                      <tr key={row.coverage}>
                        <td className="is-num">{row.accepted}</td>
                        <td className="is-num">{Math.round(row.coverage * 100)}%</td>
                        <td className="is-num">{row.accuracy != null ? `${Math.round(row.accuracy * 100)}%` : "—"}</td>
                        <td className="is-num">{row.risk != null ? `${Math.round(row.risk * 100)}%` : "—"}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </Disclosure>
          ) : null}

            </Disclosure>
          ) : null}
        </section>
      ) : null}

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
                  ? "Уверенность скорректирована температурной калибровкой, обученной только на валидации; класс прогноза не меняется. Порог 70% — правило интерфейса, а не гарантия: на независимом тесте в полосе ≥70% остаются ошибки, проверка специалиста обязательна."
                  : "Модель не калибрована: softmax-уверенность может быть завышена. Ориентируйтесь на проверку снимка специалистом."}
              </p>
            </Disclosure>
          ) : null}
          {assessment ? (
            <section className="k2-evidence-panel" aria-label="Доказательная карточка KARDON Evidence">
              <div className="k2-evidence-grid">
                <div>
                  <span className="k2-label">Качество снимка</span>
                  <b>{assessment.quality.usable === false ? "Недостаточно для вывода" : assessment.quality.status === "ok" ? "Пригоден" : "С оговорками"}</b>
                  <p>{assessment.quality.advice}</p>
                </div>
                <div>
                  <span className="k2-label">Применимость модели</span>
                  <b>{assessment.applicability.label}</b>
                  <p>{assessment.applicability.domain.intended}</p>
                </div>
                <div>
                  <span className="k2-label">Что дальше</span>
                  <b>Нужна проверка специалиста</b>
                  <p>{assessment.recommended_action}</p>
                </div>
              </div>
              <Disclosure summary="Происхождение, версия и история наблюдения">
                <dl className="k2-facts is-two">
                  <div><dt>Модель</dt><dd className="k2-mono">{assessment.provenance.model_id}</dd></div>
                  <div><dt>Набор и протокол</dt><dd>{assessment.provenance.dataset || "—"}{assessment.provenance.manifest ? ` · ${assessment.provenance.manifest}` : ""}</dd></div>
                  <div><dt>Версия алгоритма</dt><dd className="k2-mono">{assessment.provenance.algorithm_version}</dd></div>
                  <div><dt>SHA-256 исходника</dt><dd className="k2-mono k2-break">{assessment.provenance.image_sha256 ? `${assessment.provenance.image_sha256.slice(0, 16)}…` : "—"}</dd></div>
                  <div><dt>История проверок</dt><dd>{assessment.review.history_entries} {assessment.review.history_entries === 1 ? "запись" : "записей"}</dd></div>
                  <div><dt>Домен применения</dt><dd>{assessment.applicability.domain.not_intended}</dd></div>
                </dl>
                {assessment.applicability.reasons.length ? (
                  <ul className="k2-limits">
                    {assessment.applicability.reasons.map((reason) => <li key={reason}>{reason}</li>)}
                  </ul>
                ) : null}
                <p className="k2-fine">{assessment.confidence.threshold_note}</p>
              </Disclosure>
            </section>
          ) : null}
          <QueueDetail
            item={observationQueueItem(observation, fieldName)}
            onChanged={refreshObservation}
            onOpenField={observation.field_id ? (id) => go("fields", { field: id }) : undefined}
          />
        </section>
      ) : null}
    </>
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
        <button type="button" className="k2-back" onClick={() => (projectId ? go("surveys", { project: projectId }) : go("analysis", { tab: "frame" }))}>
          <Icon name="back" size={16} /> {projectId ? "К съёмкам" : "К анализу кадра"}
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
      <button type="button" className="k2-back" onClick={() => (projectId ? go("surveys", { project: projectId }) : go("analysis", { tab: "frame" }))}>
        <Icon name="back" size={16} /> {projectId ? "К съёмке" : "К анализу кадра"}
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
            <a className="k2-btn is-ghost is-small" href={apiUrl(`/api/analysis/${analysisId}/pdf`)} target="_blank" rel="noreferrer">PDF-паспорт кадра</a>
            <a className="k2-btn is-ghost is-small" href={apiUrl(`/api/analysis/${analysisId}/json`)} target="_blank" rel="noreferrer">JSON</a>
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
