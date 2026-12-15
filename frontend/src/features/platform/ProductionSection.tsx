import { lazy, Suspense, useEffect, useRef, useState } from "react";
import { HBarChart, LineChart } from "../../charts/core";
import { friendlyError, formatDate } from "../../lib/format";
import { pl, type Department, type Field, type Observation, type PlantModelInfo, type ProductionRecord } from "../../lib/platformApi";
import { EmptyState, LoadingBlock, Notice, PageHeader } from "../shared";
import { FieldLabel, KindPill, useLoad, type PlatformCtx } from "./common";

const BioLab = lazy(() => import("../BioLab").then((module) => ({ default: module.BioLab })));

const DEMO_PHOTOS = [
  { path: "plants/plant_field_tomato_early_blight.jpg", label: "Томат · ранняя пятнистость (поле)" },
  { path: "plants/plant_field_potato_late_blight.jpg", label: "Картофель · фитофиоз (поле)" },
  { path: "plants/plant_field_corn_rust.jpg", label: "Кукуруза · ржавчина (поле)" },
  { path: "plants/plant_field_tomato_bacterial_wrong.jpg", label: "Томат · бактериальная пятнистость (сложный случай)" },
  { path: "plants/plant_lab_tomato_healthy.jpg", label: "Томат · здоровый лист (лаборатория)" },
];

function recordsChart(records: ProductionRecord[], kind: string) {
  return records.filter((r) => r.kind === kind).slice().sort((a, b) => a.record_date.localeCompare(b.record_date)).map((r) => ({ x: new Date(r.record_date).getTime(), y: Number(r.quantity), meta: `${r.record_date} · ${r.unit}` }));
}

function PlantDiagnosisPanel({ ctx, fields, cropDepartment }: { ctx: PlatformCtx; fields: Field[]; cropDepartment?: Department }) {
  const modelLoad = useLoad<PlantModelInfo>(() => pl.plantModel(), [ctx.version]);
  const [model, setModel] = useState("");
  const [fieldId, setFieldId] = useState(fields[0]?.id || "");
  const [demoPath, setDemoPath] = useState(DEMO_PHOTOS[0].path);
  const [file, setFile] = useState<File | null>(null);
  const [preview, setPreview] = useState(pl.demoAssetUrl(DEMO_PHOTOS[0].path));
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [result, setResult] = useState<Observation | null>(null);
  const [obsVersion, setObsVersion] = useState(0);
  const [correctOpen, setCorrectOpen] = useState(false);
  const [correctCrop, setCorrectCrop] = useState("");
  const [correctDisease, setCorrectDisease] = useState("");
  const [showLab, setShowLab] = useState(false);
  const inputRef = useRef<HTMLInputElement>(null);
  const obsLoad = useLoad<{ items: Observation[] }>(() => pl.observations(ctx.enterpriseId, { kind: "plant_diagnosis" }), [ctx.enterpriseId, ctx.version, obsVersion]);
  const activeModel = model || modelLoad.data?.active || "";
  const observations = obsLoad.data?.items || [];

  useEffect(() => { if (!fieldId && fields[0]) setFieldId(fields[0].id); }, [fields, fieldId]);
  useEffect(() => { setPreview(file ? URL.createObjectURL(file) : pl.demoAssetUrl(demoPath)); return () => { if (file) URL.revokeObjectURL(preview); }; }, [file, demoPath]);

  const run = async () => {
    setBusy(true); setError(""); setNotice("");
    try {
      if (model && model !== modelLoad.data?.active) await pl.selectPlantModel(model);
      const blob: Blob = file || await (await fetch(pl.demoAssetUrl(demoPath))).blob();
      const filename = file?.name || demoPath.split("/").pop() || "leaf.jpg";
      const obs = await pl.diagnosePlant(ctx.enterpriseId, blob, filename, { field_id: fieldId, department_id: cropDepartment?.id, observed_at: new Date().toISOString().slice(0, 10), author: "Специалист предприятия", model });
      setResult(obs); setObsVersion((v) => v + 1); ctx.bump();
      setNotice("Реальный локальный инференс выполнен. Результат — предположение модели, требуется проверка специалистом.");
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
      setResult(updated); setObsVersion((v) => v + 1); setCorrectOpen(false); ctx.bump();
      setNotice(action === "confirm" ? "Наблюдение подтверждено; Evidence обновлён." : action === "correct" ? "Наблюдение исправлено; исходный прогноз сохранён в Evidence." : "Наблюдение отложено до дополнительной проверки.");
    } catch (exc) { setError(friendlyError(exc)); } finally { setBusy(false); }
  };

  const payload = result?.payload || {};
  const quality = payload.quality || {};
  return (
    <section className="pf-panel">
      <div className="pf-panel-head">
        <div><h2>Диагностика растений по фотографии</h2><p className="pf-muted">Встроенный инструмент хозяйства: реальная локальная модель, Evidence и проверка специалистом.</p></div>
        {modelLoad.data ? <span className="pf-kind is-observation">{activeModel}</span> : null}
      </div>
      {modelLoad.data?.metrics ? <p className="pf-muted pf-small">{String(modelLoad.data.metrics.dataset || "")} · {String(modelLoad.data.metrics.architecture || "")} · accuracy {typeof modelLoad.data.metrics.test_accuracy === "number" ? `${(Number(modelLoad.data.metrics.test_accuracy) * 100).toFixed(1)}%` : "—"} · macro-F1 {typeof modelLoad.data.metrics.test_macro_f1 === "number" ? `${(Number(modelLoad.data.metrics.test_macro_f1) * 100).toFixed(1)}%` : "—"}. PlantDoc clean-тест уже использовался при разработке; проверка специалистом обязательна.</p> : null}
      {error ? <Notice tone="error" onClose={() => setError("")}>{error}</Notice> : null}
      {notice ? <Notice tone="ok" onClose={() => setNotice("")}>{notice}</Notice> : null}
      <div className="pf-diagnosis-grid">
        <div className="pf-diagnosis-media">
          <img src={preview} alt="Фото растения для диагностики" />
          <div className="pf-photo-picker">
            {DEMO_PHOTOS.map((item) => (
              <button key={item.path} type="button" className={!file && demoPath === item.path ? "is-active" : ""} onClick={() => { setFile(null); setDemoPath(item.path); setResult(null); }} title={item.label}>
                <img src={pl.demoAssetUrl(item.path)} alt="" loading="lazy" />
              </button>
            ))}
          </div>
          <input ref={inputRef} type="file" hidden accept="image/jpeg,image/png,image/webp" onChange={(e) => { const picked = e.target.files?.[0] || null; setFile(picked); setResult(null); }} />
          <button type="button" className="pf-btn is-ghost is-small" onClick={() => inputRef.current?.click()}>Загрузить свою фотографию</button>
        </div>
        <div className="pf-diagnosis-controls">
          <div className="pf-form-grid">
            <FieldLabel label="Поле"><select value={fieldId} onChange={(e) => setFieldId(e.target.value)}><option value="">Без привязки к полю</option>{fields.map((f) => <option key={f.id} value={f.id}>{f.name} · {f.crop}</option>)}</select></FieldLabel>
            <FieldLabel label="Модель"><select value={activeModel} onChange={(e) => setModel(e.target.value)}>{(modelLoad.data?.models || []).map((m) => <option key={m.id} value={m.id}>{m.id} · {m.classes} классов</option>)}</select></FieldLabel>
          </div>
          <button type="button" className="pf-btn is-primary" disabled={busy} onClick={() => void run()}>{busy ? "Анализируем…" : "Выполнить диагностику"}</button>
          {result ? (
            <div className="pf-diagnosis-result">
              <div className="pf-panel-head"><span className="pf-eyebrow mono">результат локальной модели</span><span className="pf-kind is-observation">{result.review_status === "confirmed" ? "подтверждено" : result.review_status === "corrected" ? "исправлено" : "ожидает проверки"}</span></div>
              <h3>{String(payload.crop || result.title)}<br />{String(payload.disease || "")}</h3>
              <p>Калиброванная уверенность: <b>{payload.confidence ? `${(Number(payload.confidence) * 100).toFixed(1)}%` : "—"}</b>{payload.raw_confidence ? ` · до калибровки ${(Number(payload.raw_confidence) * 100).toFixed(1)}%` : ""}</p>
              {Array.isArray(payload.alternatives) && payload.alternatives.length ? <ul className="pf-reasons">{payload.alternatives.map((alt: any) => <li key={alt.label}>{alt.label} — {(Number(alt.confidence) * 100).toFixed(1)}%</li>)}</ul> : null}
              <p className="pf-muted pf-small">Качество кадра: {quality.advice || quality.status || "не оценено"}{typeof quality.score === "number" ? ` · оценка ${quality.score}` : ""}. Evidence: внутренний механизм происхождения и проверки. Результат — не диагноз.</p>
              {result.review_status === "corrected" && payload.review?.corrected ? <Notice tone="ok">Исправлено специалистом: {payload.review.corrected.crop} · {payload.review.corrected.disease}</Notice> : null}
              <div className="pf-actions">
                <button type="button" className="pf-btn is-small" disabled={busy} onClick={() => void review("confirm")}>Подтвердить</button>
                <button type="button" className="pf-btn is-small" disabled={busy} onClick={() => { setCorrectOpen((v) => !v); setCorrectCrop(String(payload.review?.corrected?.crop || payload.crop || "")); setCorrectDisease(String(payload.review?.corrected?.disease || payload.disease || "")); }}>Исправить</button>
                <button type="button" className="pf-btn is-ghost is-small" disabled={busy} onClick={() => void review("defer")}>Отложить</button>
              </div>
              {correctOpen ? (
                <div className="pf-correct-form">
                  <FieldLabel label="Культура"><input value={correctCrop} onChange={(e) => setCorrectCrop(e.target.value)} /></FieldLabel>
                  <FieldLabel label="Болезнь / состояние"><input value={correctDisease} onChange={(e) => setCorrectDisease(e.target.value)} /></FieldLabel>
                  <button type="button" className="pf-btn is-primary is-small" disabled={busy} onClick={() => void review("correct")}>Сохранить исправление</button>
                </div>
              ) : null}
            </div>
          ) : <p className="pf-muted">Выберите учебное фото или загрузите свой снимок и нажмите «Выполнить диагностику». Учебная подборка намеренно содержит сложные случаи и не является независимым научным тестом.</p>}
          <details className="pf-details" open={observations.length > 0 && observations.length <= 6}>
            <summary>История наблюдений растений ({observations.length})</summary>
            {observations.length ? observations.map((obs) => (
              <div key={obs.id} className="pf-observation-row">
                {obs.image_url ? <img src={obs.image_url} alt="" loading="lazy" /> : <span className="pf-obs-placeholder" />}
                <div><b>{obs.title}</b><small>{formatDate(obs.observed_at)} · {obs.author} · {obs.review_status}</small><span className="pf-muted">уверенность: {obs.payload?.confidence ? `${Math.round(Number(obs.payload.confidence) * 100)}%` : "—"}</span></div>
              </div>
            )) : <p className="pf-muted">Наблюдений пока нет.</p>}
          </details>
        </div>
      </div>
      <details className="pf-details pf-lab-extra" open={showLab} onToggle={(e) => setShowLab((e.target as HTMLDetailsElement).open)}>
        <summary>BioLab — дополнительный научный инструмент (цифровые измерения растений)</summary>
        {showLab ? <div className="pf-lab-embed"><Suspense fallback={<LoadingBlock label="Загружаем BioLab…" />}><BioLab go={() => undefined} /></Suspense></div> : null}
      </details>
    </section>
  );
}

function AddRecordForm({ ctx, department, fields, kinds, onDone }: { ctx: PlatformCtx; department?: Department; fields: Field[]; kinds: Array<{ id: string; label: string }>; onDone: () => void }) {
  const [open, setOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [form, setForm] = useState({ kind: kinds[0]?.id || "record", title: "", record_date: new Date().toISOString().slice(0, 10), field_id: "", quantity: "", unit: "", value_rub: "", description: "", category: "Прочее" });
  const submit = async () => {
    if (!form.title.trim()) { setError("Укажите название записи."); return; }
    setBusy(true); setError("");
    try {
      await pl.createProduction({ enterprise_id: ctx.enterpriseId, department_id: department?.id || "", field_id: form.field_id, kind: form.kind, title: form.title, record_date: form.record_date, quantity: Number(form.quantity) || 0, unit: form.unit, value_rub: Number(form.value_rub) || 0, description: form.description, responsible: "Специалист предприятия", meta: form.kind === "expense" ? { category: form.category } : {} });
      setForm({ ...form, title: "", quantity: "", value_rub: "", description: "" }); setOpen(false); onDone(); ctx.bump();
    } catch (exc) { setError(friendlyError(exc)); } finally { setBusy(false); }
  };
  return (
    <div className="pf-add-record">
      <button type="button" className="pf-btn is-small" onClick={() => setOpen((v) => !v)}>{open ? "Скрыть форму" : "+ Производственная запись"}</button>
      {open ? (
        <div className="pf-panel">
          {error ? <Notice tone="error" onClose={() => setError("")}>{error}</Notice> : null}
          <div className="pf-form-grid is-3">
            <FieldLabel label="Тип записи"><select value={form.kind} onChange={(e) => setForm({ ...form, kind: e.target.value })}>{kinds.map((k) => <option key={k.id} value={k.id}>{k.label}</option>)}</select></FieldLabel>
            <FieldLabel label="Название *"><input value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} /></FieldLabel>
            <FieldLabel label="Дата"><input type="date" value={form.record_date} onChange={(e) => setForm({ ...form, record_date: e.target.value })} /></FieldLabel>
            {fields.length ? <FieldLabel label="Поле"><select value={form.field_id} onChange={(e) => setForm({ ...form, field_id: e.target.value })}><option value="">—</option>{fields.map((f) => <option key={f.id} value={f.id}>{f.name}</option>)}</select></FieldLabel> : null}
            <FieldLabel label="Количество"><input type="number" value={form.quantity} onChange={(e) => setForm({ ...form, quantity: e.target.value })} /></FieldLabel>
            <FieldLabel label="Единица"><input value={form.unit} onChange={(e) => setForm({ ...form, unit: e.target.value })} placeholder="т, кг, шт" /></FieldLabel>
            <FieldLabel label="Сумма, ₽"><input type="number" value={form.value_rub} onChange={(e) => setForm({ ...form, value_rub: e.target.value })} /></FieldLabel>
            {form.kind === "expense" ? <FieldLabel label="Категория расходов"><input value={form.category} onChange={(e) => setForm({ ...form, category: e.target.value })} /></FieldLabel> : null}
            <FieldLabel label="Описание"><input value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} /></FieldLabel>
          </div>
          <div className="pf-actions"><button type="button" className="pf-btn is-primary is-small" disabled={busy} onClick={() => void submit()}>{busy ? "Сохраняем…" : "Сохранить запись"}</button></div>
        </div>
      ) : null}
    </div>
  );
}

export function ProductionSection({ ctx }: { ctx: PlatformCtx }) {
  const profile = ctx.enterprise?.profile || "mixed";
  const allowedTabs = profile === "crop" ? ["crop"] : profile === "livestock" ? ["livestock"] : profile === "poultry" ? ["poultry"] : ["crop", "livestock", "poultry"];
  const [tab, setTab] = useState<"crop" | "livestock" | "poultry">((allowedTabs.includes(ctx.tab) ? ctx.tab : allowedTabs[0]) as "crop" | "livestock" | "poultry");
  useEffect(() => { if (allowedTabs.includes(ctx.tab)) setTab(ctx.tab as "crop" | "livestock" | "poultry"); else if (!allowedTabs.includes(tab)) setTab(allowedTabs[0] as "crop" | "livestock" | "poultry"); }, [ctx.tab, profile]);
  const overviewLoad = useLoad(() => pl.overview(ctx.enterpriseId), [ctx.enterpriseId, ctx.version]);
  const departments = overviewLoad.data?.departments || [];
  const fields = overviewLoad.data?.fields || [];
  const records = overviewLoad.data?.production_records || [];
  const memory = overviewLoad.data?.memory || [];
  const dep = departments.find((d) => d.kind === tab);
  const deptRecords = records.filter((r) => !dep || !r.department_id || r.department_id === dep.id);
  const deptMemory = memory.filter((m) => m.category === tab || (tab === "livestock" && m.category === "livestock") || (tab === "poultry" && m.category === "poultry"));
  const cropRecords = records.filter((r) => r.kind === "harvest" || r.kind === "crop_work");
  const harvestRows = records.filter((r) => r.kind === "harvest").map((r) => ({ id: r.id, label: r.title.replace(" (учебный объём)", ""), value: Number(r.quantity), color: "chlorophyll" as const }));

  const kindMap: Record<string, Array<{ id: string; label: string }>> = {
    crop: [{ id: "crop_work", label: "Полевая работа" }, { id: "harvest", label: "Уборка / объём" }, { id: "observation", label: "Наблюдение" }, { id: "expense", label: "Расход" }],
    livestock: [{ id: "livestock_milk", label: "Надой молока" }, { id: "livestock_feed", label: "Расход корма" }, { id: "livestock_record", label: "Производственная запись" }, { id: "expense", label: "Расход" }],
    poultry: [{ id: "poultry_eggs", label: "Сбор яйца" }, { id: "poultry_gain", label: "Средний привес" }, { id: "poultry_record", label: "Производственная запись" }, { id: "expense", label: "Расход" }],
  };

  const reload = () => { overviewLoad.reload(); ctx.bump(); };

  return (
    <div className="pf-view">
      <PageHeader
        meta="Производство · общие сущности для растениеводства, животноводства и птицеводства"
        title="Производство"
        description="Производственные записи, наблюдения, диагностика растений и экономика в одном месте. Животноводство и птицеводство используют агрегированные учебные данные; ветеринарные модели и управление физическими процессами не подключены."
      />
      <div className="pf-tabs" role="tablist" aria-label="Направления производства">
        {allowedTabs.includes("crop") ? <button type="button" role="tab" aria-selected={tab === "crop"} className={tab === "crop" ? "is-active" : ""} onClick={() => setTab("crop")}>Растениеводство</button> : null}
        {allowedTabs.includes("livestock") ? <button type="button" role="tab" aria-selected={tab === "livestock"} className={tab === "livestock" ? "is-active" : ""} onClick={() => setTab("livestock")}>Животноводство</button> : null}
        {allowedTabs.includes("poultry") ? <button type="button" role="tab" aria-selected={tab === "poultry"} className={tab === "poultry" ? "is-active" : ""} onClick={() => setTab("poultry")}>Птицеводство</button> : null}
        <span className="pf-muted pf-tab-note">профиль: {profile === "crop" ? "растениеводство" : profile === "livestock" ? "животноводство" : profile === "poultry" ? "птицеводство" : "смешанное / учебное"}</span>
      </div>
      {overviewLoad.error ? <Notice tone="error">{overviewLoad.error}</Notice> : null}
      {overviewLoad.loading && !overviewLoad.data ? <LoadingBlock label="Загружаем производственные данные…" /> : null}

      {tab === "crop" ? (
        <>
          <PlantDiagnosisPanel ctx={ctx} fields={fields} cropDepartment={dep} />
          <div className="pf-grid-2">
            <section className="pf-panel">
              <div className="pf-panel-head"><h2>Производственные записи растениеводства</h2><AddRecordForm ctx={ctx} department={dep} fields={fields} kinds={kindMap.crop} onDone={reload} /></div>
              {harvestRows.length ? <HBarChart title="Учебные объёмы уборки" subtitle="По производственным записям" rows={harvestRows} formatValue={(value) => `${value.toLocaleString("ru-RU", { maximumFractionDigits: 1 })} т`} unit="т" name="pf-prod-harvest" /> : null}
              {cropRecords.length ? <table className="pf-table"><thead><tr><th>Дата</th><th>Запись</th><th>Поле</th><th>Объём</th></tr></thead><tbody>{cropRecords.slice(0, 12).map((r) => <tr key={r.id}><td>{formatDate(r.record_date)}</td><td>{r.title}</td><td>{r.field_name || "—"}</td><td>{r.quantity ? `${r.quantity} ${r.unit}` : "—"}</td></tr>)}</tbody></table> : <EmptyState icon="info" title="Записей растениеводства нет" text="Добавьте первую производственную запись или откройте демо-хозяйство." />}
            </section>
            <section className="pf-panel">
              <div className="pf-panel-head"><h2>Поля и экономика</h2><button type="button" className="pf-link" onClick={() => ctx.go("land")}>Открыть землю</button></div>
              {fields.length ? fields.map((f) => <div key={f.id} className="pf-field-row"><span><b>{f.name}</b><small>{f.crop} · {f.area_ha} га</small></span><button type="button" className="pf-link" onClick={() => ctx.go("land", { item: f.id, tab: "fields" })}>Карточка</button></div>) : <p className="pf-muted">Полей пока нет.</p>}
              <h3>Память и опыт</h3>
              {deptMemory.slice(0, 4).map((entry) => <div key={entry.id} className="pf-memory-card"><div className="pf-memory-card-top"><KindPill kind={entry.kind} label={entry.kind_label} /><span className="pf-muted">{entry.observed_at}</span></div><b>{entry.title}</b><p>{entry.body}</p></div>)}
              {!deptMemory.length ? <p className="pf-muted">Записей памяти по растениеводству пока нет.</p> : null}
            </section>
          </div>
        </>
      ) : null}

      {tab === "livestock" || tab === "poultry" ? (
        <>
          <Notice tone="warn">Учебные/агрегированные данные направления «{tab === "livestock" ? "Животноводство" : "Птицеводство"}». Это демонстрация информационной архитектуры, а не ветеринарная диагностика и не управление кормлением, доением или микроклиматом.</Notice>
          <div className="pf-grid-2">
            <section className="pf-panel">
              <div className="pf-panel-head"><h2>{dep?.name || (tab === "livestock" ? "Животноводческое подразделение" : "Птицеводческое подразделение")}</h2><span className="pf-muted">{dep?.head || "ответственный не указан"}</span></div>
              <p>{dep?.notes || "Производственные записи и динамика подразделения."}</p>
              {tab === "livestock" ? (
                recordsChart(records, "livestock_milk").length > 1 ? <LineChart title="Надой молока" subtitle="Агрегированный учебный показатель, кг/сутки" series={[{ id: "milk", name: "Надой, кг/сутки", color: "pollen", points: recordsChart(records, "livestock_milk") }]} formatX={(x) => formatDate(new Date(x).toISOString())} name="pf-livestock-milk" /> : <p className="pf-muted">Динамика появится после добавления записей надоя.</p>
              ) : (
                <>
                  {recordsChart(records, "poultry_eggs").length > 1 ? <LineChart title="Сбор яйца" subtitle="Агрегированный учебный показатель, шт/сутки" series={[{ id: "eggs", name: "Яйцо, шт/сутки", color: "steel", points: recordsChart(records, "poultry_eggs") }]} formatX={(x) => formatDate(new Date(x).toISOString())} name="pf-poultry-eggs" /> : null}
                  {recordsChart(records, "poultry_gain").length > 1 ? <LineChart title="Средний привес" subtitle="Учебный агрегированный показатель, г/сутки" series={[{ id: "gain", name: "Привес, г/сутки", color: "chlorophyll", points: recordsChart(records, "poultry_gain") }]} formatX={(x) => formatDate(new Date(x).toISOString())} name="pf-poultry-gain" /> : null}
                </>
              )}
              <div className="pf-mini-facts">
                <div><span>Записей подразделения</span><b>{deptRecords.length}</b></div>
                <div><span>Расходы (всего по предприятию)</span><b>{Math.round(overviewLoad.data?.expenses.total || 0).toLocaleString("ru-RU")} ₽</b></div>
              </div>
            </section>
            <section className="pf-panel">
              <div className="pf-panel-head"><h2>Производственные записи</h2><AddRecordForm ctx={ctx} department={dep} fields={[]} kinds={kindMap[tab]} onDone={reload} /></div>
              {deptRecords.length ? <table className="pf-table"><thead><tr><th>Дата</th><th>Запись</th><th>Значение</th><th className="is-num">Сумма</th></tr></thead><tbody>{deptRecords.slice(0, 15).map((r) => <tr key={r.id}><td>{formatDate(r.record_date)}</td><td>{r.title}</td><td>{r.quantity ? `${r.quantity} ${r.unit}` : "—"}</td><td className="is-num">{r.value_rub ? `${Number(r.value_rub).toLocaleString("ru-RU")} ₽` : "—"}</td></tr>)}</tbody></table> : <EmptyState icon="info" title="Записей нет" text="Добавьте агрегированную производственную запись или откройте демо-хозяйство." />}
              <h3>Наблюдения и память</h3>
              {deptMemory.slice(0, 4).map((entry) => <div key={entry.id} className="pf-memory-card"><div className="pf-memory-card-top"><KindPill kind={entry.kind} label={entry.kind_label} /><span className="pf-muted">{entry.observed_at}</span></div><b>{entry.title}</b><p>{entry.body}</p></div>)}
              {!deptMemory.length ? <p className="pf-muted">Записей памяти по направлению пока нет.</p> : null}
            </section>
          </div>
        </>
      ) : null}
    </div>
  );
}
