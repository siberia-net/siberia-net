import { lazy, Suspense, useEffect, useRef, useState } from "react";
import { friendlyError, formatDate } from "../../lib/format";
import { pl, type Department, type Field, type Observation, type PlantModelInfo } from "../../lib/platformApi";
import { LoadingBlock, Notice } from "../shared";
import { FieldLabel, useLoad, type PlatformCtx } from "./common";

const BioLab = lazy(() => import("../BioLab").then((module) => ({ default: module.BioLab })));

const DEMO_PHOTOS = [
  { path: "plants/plant_field_tomato_early_blight.jpg", label: "Томат · ранняя пятнистость (поле)" },
  { path: "plants/plant_field_potato_late_blight.jpg", label: "Картофель · фитофтороз (поле)" },
  { path: "plants/plant_field_corn_rust.jpg", label: "Кукуруза · ржавчина (поле)" },
  { path: "plants/plant_field_tomato_bacterial_wrong.jpg", label: "Томат · бактериальная пятнистость (сложный случай)" },
  { path: "plants/plant_lab_tomato_healthy.jpg", label: "Томат · здоровый лист (лаборатория)" },
];

const reviewLabel = (status: string) => ({
  confirmed: "подтверждено", corrected: "исправлено", deferred: "отложено",
} as Record<string, string>)[status] || "ожидает проверки";

type BatchItem = { file: string; ok: boolean; observation?: Observation; error?: string; duplicate?: boolean };

export function PlantDiagnosisPanel({ ctx, fields, cropDepartment }: { ctx: PlatformCtx; fields: Field[]; cropDepartment?: Department }) {
  const modelLoad = useLoad<PlantModelInfo>(() => pl.plantModel(), [ctx.version]);
  const initialField = fields.find((item) => item.id === ctx.item)?.id || (ctx.enterprise?.is_demo && fields.find((item) => item.crop?.toLowerCase().includes("томат"))?.id) || fields[0]?.id || "";
  const demo = Boolean(ctx.enterprise?.is_demo);
  const [fieldId, setFieldId] = useState(initialField);
  const [demoPath, setDemoPath] = useState(demo ? DEMO_PHOTOS[0].path : "");
  const [files, setFiles] = useState<File[]>([]);
  const [preview, setPreview] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [result, setResult] = useState<Observation | null>(null);
  const [results, setResults] = useState<BatchItem[]>([]);
  const [obsVersion, setObsVersion] = useState(0);
  const [correctOpen, setCorrectOpen] = useState(false);
  const [correctCrop, setCorrectCrop] = useState("");
  const [correctDisease, setCorrectDisease] = useState("");
  const [showLab, setShowLab] = useState(false);
  const inputRef = useRef<HTMLInputElement>(null);
  const lastContextItem = useRef("");
  const obsLoad = useLoad<{ items: Observation[] }>(() => pl.observations(ctx.enterpriseId, { kind: "plant_diagnosis", field_id: fieldId }), [fieldId, ctx.enterpriseId, ctx.version, obsVersion]);
  useEffect(() => {
    setResults([]);
    setResult(null);
    setCorrectOpen(false);
    setNotice("");
    setError("");
  }, [fieldId]);
  const observations = obsLoad.data?.items || [];

  useEffect(() => {
    if (ctx.item && lastContextItem.current !== ctx.item) {
      const match = fields.find((item) => item.id === ctx.item);
      if (match) {
        lastContextItem.current = ctx.item;
        setFieldId(match.id);
        return;
      }
    }
    if (!fieldId && fields[0]) setFieldId(initialField);
  }, [ctx.item, fields, fieldId, initialField]);
  useEffect(() => {
    if (!files.length) {
      setPreview(demoPath ? pl.demoAssetUrl(demoPath) : "");
      return;
    }
    const url = URL.createObjectURL(files[0]);
    setPreview(url);
    return () => URL.revokeObjectURL(url);
  }, [files, demoPath]);

  const run = async (sampleBatch = false) => {
    if (!files.length && !demoPath) { setError("Загрузите фотографии."); return; }
    setBusy(true); setError(""); setNotice("");
    try {
      const paths = sampleBatch ? DEMO_PHOTOS.filter((photo) => photo.path.includes("tomato")).map((photo) => photo.path) : [demoPath];
      const payloadFiles = !sampleBatch && files.length ? files : await Promise.all(paths.map(async (path) => {
        const response = await fetch(pl.demoAssetUrl(path));
        if (!response.ok) throw new Error("Не удалось открыть учебное фото.");
        const blob = await response.blob();
        return new File([blob], path.split("/").pop() || "leaf.jpg", { type: blob.type });
      }));
      if (sampleBatch) { setFiles([]); setDemoPath(paths[0]); }
      const batch = await pl.diagnosePlantBatch(ctx.enterpriseId, payloadFiles, {
        field_id: fieldId,
        department_id: cropDepartment?.id,
        observed_at: new Date().toISOString().slice(0, 10),
        author: "Специалист предприятия",
      });
      setResults(batch.items);
      const first = batch.items.find((item) => item.ok && item.observation)?.observation || null;
      setResult(first);
      setObsVersion((value) => value + 1);
      ctx.bump();
      setNotice(`Проверено файлов: ${batch.total}. Создано: ${batch.created}. Повторов: ${batch.duplicates}. Ошибок: ${batch.errors}. Результат — предположение модели, требуется проверка специалистом.`);
      setCorrectOpen(false);
    } catch (exc) { setError(friendlyError(exc)); } finally { setBusy(false); }
  };

  const review = async (action: "confirm" | "correct" | "defer") => {
    if (!result) return;
    setBusy(true); setError(""); setNotice("");
    try {
      const payload: Record<string, string> = { action, reviewer: "Специалист предприятия", note: "Проверка в рабочем пространстве KARDON" };
      if (action === "correct") { payload.crop = correctCrop; payload.disease = correctDisease; }
      const updated = await pl.reviewObservation(result.id, payload);
      setResult(updated);
      setResults((items) => items.map((item) => item.observation?.id === updated.id ? { ...item, observation: updated } : item));
      setObsVersion((value) => value + 1); setCorrectOpen(false); ctx.bump();
      const memoryNote = updated.memory_id ? " Запись добавлена в память хозяйства." : "";
      setNotice(action === "confirm" ? `Наблюдение подтверждено.${memoryNote}` : action === "correct" ? `Исправление сохранено вместе с исходным прогнозом.${memoryNote}` : "Наблюдение отложено до дополнительной проверки.");
    } catch (exc) { setError(friendlyError(exc)); } finally { setBusy(false); }
  };

  const payload = result?.payload || {};
  const quality = payload.quality || {};
  return (
    <section className="pf-panel" id="plant-diagnosis">
      <div className="pf-panel-head">
        <div><h2>Диагностика растений</h2><p className="pf-muted">Выберите поле и загрузите снимки листьев. Специалист проверяет каждое предположение модели.</p></div>
      </div>
      {modelLoad.data?.metrics ? (
        <details className="pf-details">
          <summary>Модель и ограничения</summary>
          <p className="pf-muted pf-small">{String(modelLoad.data.metrics.dataset || "")} · {String(modelLoad.data.metrics.architecture || "")} · accuracy {typeof modelLoad.data.metrics.test_accuracy === "number" ? `${(Number(modelLoad.data.metrics.test_accuracy) * 100).toFixed(1)}%` : "—"} · macro-F1 {typeof modelLoad.data.metrics.test_macro_f1 === "number" ? `${(Number(modelLoad.data.metrics.test_macro_f1) * 100).toFixed(1)}%` : "—"}. Тест PlantDoc уже использовался при разработке; результат не является диагнозом.</p>
        </details>
      ) : null}
      {error ? <Notice tone="error" onClose={() => setError("")}>{error}</Notice> : null}
      {notice ? <Notice tone="ok" onClose={() => setNotice("")}>{notice}</Notice> : null}
      <div className="pf-diagnosis-grid">
        <div className="pf-diagnosis-media">
          {result?.image_url || preview ? <img src={result?.image_url || preview} alt="Фото растения для диагностики" /> : <p>Добавьте фото листьев в формате JPEG, PNG или WebP.</p>}
          {demo && <div className="pf-photo-picker">
            {DEMO_PHOTOS.map((item) => (
              <button key={item.path} disabled={busy} type="button" className={!files.length && demoPath === item.path ? "is-active" : ""} onClick={() => { setNotice(""); setError(""); setFiles([]); setDemoPath(item.path); setResult(null); setResults([]); }} title={item.label}>
                <img src={pl.demoAssetUrl(item.path)} alt="" loading="lazy" />
              </button>
            ))}
          </div>}
          {demo && <button type="button" className="pf-btn is-ghost is-small" disabled={busy} onClick={() => void run(true)}>Проверить 3 учебных фото томата</button>}
          <input ref={inputRef} type="file" hidden multiple accept="image/jpeg,image/png,image/webp" onChange={(event) => { const picked = Array.from(event.target.files || []); event.target.value = ""; if (!picked.length) return; setNotice(""); setError(""); setFiles(picked); setResult(null); setResults([]); }} />
          <button type="button" className="pf-btn is-ghost is-small" disabled={busy} onClick={() => inputRef.current?.click()}>{files.length > 1 ? `Загружено фотографий: ${files.length} — выбрать другие` : "Загрузить свои фотографии"}</button>
          {files.length ? <p className="pf-muted pf-small">Выбрано: {files.map((item) => item.name).slice(0, 4).join(", ")}{files.length > 4 ? ` и ещё ${files.length - 4}` : ""}</p> : null}
        </div>
        <div className="pf-diagnosis-controls">
          <div>
            <FieldLabel label="Поле"><select disabled={busy} value={fieldId} onChange={(event) => setFieldId(event.target.value)}>{!fields.length && <option value="">Без привязки к полю</option>}{fields.map((item) => <option key={item.id} value={item.id}>{item.name} · {item.crop}</option>)}</select></FieldLabel>
          </div>
          <button type="button" className="pf-btn is-primary" disabled={busy || (!files.length && !demoPath)} onClick={() => void run()}>{busy ? "Анализируем…" : files.length > 1 ? `Проверить фотографии (${files.length})` : "Выполнить диагностику"}</button>
          {results.length ? (
            <div className="pf-diagnosis-results" aria-label="Результаты пакетной проверки">
              {results.map((item, index) => item.ok && item.observation ? (
                <button key={`${item.file}-${index}`} type="button" disabled={busy} className={`pf-observation-row is-selectable ${result?.id === item.observation.id ? "is-active" : ""}`} onClick={() => { setResult(item.observation || null); setCorrectOpen(false); }}>
                  {item.observation.image_url ? <img src={item.observation.image_url} alt="" loading="lazy" /> : <span className="pf-obs-placeholder" />}
                  <div><b>{item.observation.title}</b><small>{item.file}{item.duplicate ? " · уже обработано" : ""} · {reviewLabel(item.observation.review_status)}</small></div>
                </button>
              ) : (
                <div key={`${item.file}-${index}`} className="pf-observation-row"><span className="pf-obs-placeholder" /><div><b>{item.file}</b><small>Ошибка: {item.error || "не удалось обработать файл"}</small></div></div>
              ))}
            </div>
          ) : null}
          {result ? (
            <div className="pf-diagnosis-result">
              <div className="pf-panel-head"><span className="pf-eyebrow mono">результат локальной модели</span><span className="pf-kind is-observation">{reviewLabel(result.review_status)}</span></div>
              <h3>{String(payload.crop || result.title)}<br />{String(payload.disease || "")}</h3>
              <p>Калиброванная уверенность: <b>{payload.confidence ? `${(Number(payload.confidence) * 100).toFixed(1)}%` : "—"}</b>{payload.raw_confidence ? ` · до калибровки ${(Number(payload.raw_confidence) * 100).toFixed(1)}%` : ""}</p>
              {Array.isArray(payload.alternatives) && payload.alternatives.length ? <ul className="pf-reasons">{payload.alternatives.map((alt: any) => <li key={alt.label}>{alt.label} — {(Number(alt.confidence) * 100).toFixed(1)}%</li>)}</ul> : null}
              <p className="pf-muted pf-small">Качество кадра: {quality.advice || quality.status || "не оценено"}{typeof quality.score === "number" ? ` · оценка ${quality.score}` : ""}. Модель {payload.model || "—"}. Результат — не диагноз.</p>
              {result.review_status === "corrected" && payload.review?.corrected ? <Notice tone="ok">Исправлено специалистом: {payload.review.corrected.crop} · {payload.review.corrected.disease}</Notice> : null}
              <div className="pf-actions">
                <button type="button" className="pf-btn is-small" disabled={busy} onClick={() => void review("confirm")}>Подтвердить</button>
                <button type="button" className="pf-btn is-small" disabled={busy} onClick={() => { setCorrectOpen((value) => !value); setCorrectCrop(String(payload.review?.corrected?.crop || payload.crop || "")); setCorrectDisease(String(payload.review?.corrected?.disease || payload.disease || "")); }}>Исправить</button>
                <button type="button" className="pf-btn is-ghost is-small" disabled={busy} onClick={() => void review("defer")}>Отложить</button>
              </div>
              {correctOpen ? (
                <div className="pf-correct-form">
                  <FieldLabel label="Культура"><input value={correctCrop} onChange={(event) => setCorrectCrop(event.target.value)} /></FieldLabel>
                  <FieldLabel label="Болезнь / состояние"><input value={correctDisease} onChange={(event) => setCorrectDisease(event.target.value)} /></FieldLabel>
                  <button type="button" className="pf-btn is-primary is-small" disabled={busy} onClick={() => void review("correct")}>Сохранить исправление</button>
                </div>
              ) : null}
            </div>
          ) : <p className="pf-muted">Загрузите до 20 снимков по 10 МБ. Проверьте результат для каждого листа.{demo && " Учебные примеры включают сложные случаи и не служат независимым тестом."}</p>}
          <details className="pf-details" open={observations.length > 0 && observations.length <= 6}>
            <summary>История наблюдений растений ({observations.length})</summary>
            {observations.length ? observations.map((obs) => (
              <button key={obs.id} type="button" disabled={busy} className={`pf-observation-row is-selectable ${result?.id === obs.id ? "is-active" : ""}`} onClick={() => { setResult(obs); setCorrectOpen(false); }}>
                {obs.image_url ? <img src={obs.image_url} alt="" loading="lazy" /> : <span className="pf-obs-placeholder" />}
                <div><b>{obs.title}</b><small>{formatDate(obs.observed_at)} · {obs.author} · {reviewLabel(obs.review_status)}</small><span className="pf-muted">уверенность: {obs.payload?.confidence ? `${Math.round(Number(obs.payload.confidence) * 100)}%` : "—"}</span></div>
              </button>
            )) : <p className="pf-muted">Наблюдений пока нет.</p>}
          </details>
        </div>
      </div>
      <details className="pf-details pf-lab-extra" open={showLab} onToggle={(event) => setShowLab((event.target as HTMLDetailsElement).open)}>
        <summary>BioLab — дополнительный научный инструмент (цифровые измерения растений)</summary>
        {showLab ? <div className="pf-lab-embed"><Suspense fallback={<LoadingBlock label="Загружаем BioLab…" />}><BioLab go={() => undefined} /></Suspense></div> : null}
      </details>
    </section>
  );
}
