import { lazy, Suspense, useEffect, useMemo, useState } from "react";
import type { GeoFeature } from "../../components/GeoMap";
import { friendlyError } from "../../lib/format";
import { pl, type BootInfo, type ContextEvent, type Parcel } from "../../lib/platformApi";
import { Notice } from "../shared";
import type { PlatformCtx } from "./common";

const GeoMap = lazy(() => import("../../components/GeoMap").then((module) => ({ default: module.GeoMap })));
const TerrainViewer = lazy(() => import("../../components/TerrainViewer").then((module) => ({ default: module.TerrainViewer })));

function formatBytes(value: number): string {
  if (!value) return "0 Б";
  if (value > 1073741824) return `${(value / 1073741824).toFixed(1)} ГБ`;
  if (value > 1048576) return `${(value / 1048576).toFixed(1)} МБ`;
  if (value > 1024) return `${(value / 1024).toFixed(0)} КБ`;
  return `${value} Б`;
}

export function DemoScenarioBar({ ctx, onDone }: { ctx: PlatformCtx; onDone?: () => void }) {
  const [items, setItems] = useState<Array<{ id: string; label: string; description: string }>>([]);
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  useEffect(() => { pl.demoScenarios().then((res) => setItems(res.items)).catch(() => undefined); }, []);
  const seed = async (scenario: string) => {
    setBusy(scenario); setError(""); setNotice("");
    try {
      const res = await pl.seedDemo(scenario, true);
      await ctx.reloadBoot();
      ctx.setEnterpriseId(res.enterprise_id);
      setNotice("Учебный сценарий создан. Все данные синтетические и изолированы от реальных предприятий.");
      onDone?.();
    } catch (exc) { setError(friendlyError(exc)); } finally { setBusy(""); }
  };
  const remove = async () => {
    setBusy("remove");
    try {
      await pl.removeDemo();
      const info = await pl.boot();
      await ctx.reloadBoot();
      ctx.setEnterpriseId(info.default_enterprise_id);
      setNotice("Учебные данные удалены; реальные записи не затронуты.");
      onDone?.();
    } catch (exc) { setError(friendlyError(exc)); } finally { setBusy(""); }
  };
  return (
    <section className="pf-panel pf-demo-scenarios">
      <div className="pf-panel-head"><h2>Учебные сценарии предприятия</h2><span className="pf-muted">одно ядро — разные профили хозяйств; общие демо-материалы не дублируются</span></div>
      <div className="pf-scenario-grid">
        {items.map((item) => (
          <button key={item.id} type="button" className={`pf-scenario-card${ctx.enterprise?.is_demo && (ctx.enterprise.profile || "mixed") === item.id ? " is-active" : ""}`} disabled={!!busy} onClick={() => void seed(item.id)} title={item.description}>
            <b>{busy === item.id ? "Создаём…" : item.label}</b><small>{item.description}</small>
          </button>
        ))}
      </div>
      <div className="pf-actions">
        {ctx.enterprise?.is_demo ? <button type="button" className="pf-btn is-ghost is-small" disabled={!!busy} onClick={() => void remove()}>{busy === "remove" ? "Удаляем…" : "Скрыть и удалить учебные данные"}</button> : null}
        <span className="pf-muted">Сценарий заменяет только учебное демо-хозяйство; реальные предприятия и их документы не изменяются.</span>
      </div>
      {error ? <Notice tone="error" onClose={() => setError("")}>{error}</Notice> : null}
      {notice ? <Notice tone="ok" onClose={() => setNotice("")}>{notice}</Notice> : null}
    </section>
  );
}

export function LoginGate({ boot, onReady }: { boot: BootInfo; onReady: () => Promise<void> | void }) {
  const [enterpriseId, setEnterpriseId] = useState(boot.default_enterprise_id);
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const submit = async () => {
    setBusy(true); setError("");
    try {
      const res = await pl.authLogin(enterpriseId, username, password);
      window.localStorage.setItem("kardon:session", String(res.token || ""));
      window.localStorage.setItem("kardon:enterprise", enterpriseId);
      await onReady();
    } catch (exc) { setError(friendlyError(exc)); } finally { setBusy(false); }
  };
  return (
    <div className="setup-overlay" role="dialog" aria-modal="true" aria-label="Вход в корпоративном режиме">
      <div className="pf-panel pf-login-card">
        <span className="pf-eyebrow mono">KARDON · корпоративный режим</span>
        <h2>Вход пользователя</h2>
        <p className="pf-muted">Автономный режим desktop не требует входа. Здесь используется локальная учётная запись предприятия; пароль передаётся только локальному backend.</p>
        <div className="pf-form-grid">
          <label className="pf-field"><span>Предприятие</span><select value={enterpriseId} onChange={(event) => setEnterpriseId(event.target.value)}>{boot.enterprises.map((ent) => <option key={ent.id} value={ent.id}>{ent.name}</option>)}</select></label>
          <label className="pf-field"><span>Имя пользователя</span><input value={username} autoComplete="username" onChange={(event) => setUsername(event.target.value)} /></label>
          <label className="pf-field"><span>Пароль</span><input type="password" value={password} autoComplete="current-password" onChange={(event) => setPassword(event.target.value)} onKeyDown={(event) => { if (event.key === "Enter") void submit(); }} /></label>
        </div>
        <div className="pf-actions"><button type="button" className="pf-btn is-primary" disabled={busy} onClick={() => void submit()}>{busy ? "Проверяем…" : "Войти"}</button></div>
        {error ? <Notice tone="error">{error}</Notice> : null}
      </div>
    </div>
  );
}

export function ContextTimeline({ timeline, ctx, title = "Хронология объекта" }: { timeline?: ContextEvent[]; ctx: PlatformCtx; title?: string }) {
  if (!timeline || !timeline.length) return null;
  return (
    <section className="pf-panel pf-timeline-panel">
      <div className="pf-panel-head"><h2>{title}</h2><span className="pf-muted">{timeline.length} событий из памяти, документов и журналов</span></div>
      <ol className="pf-timeline">
        {timeline.slice(0, 30).map((event, index) => (
          <li key={`${event.kind}-${event.source_id}-${index}`} className={`pf-timeline-item is-${event.kind}`}>
            <span className="pf-timeline-date mono">{(event.date || "—").slice(0, 10)}</span>
            <span className={`pf-kind is-${event.kind}`}>{event.kind_label}</span>
            <div>
              <b>{event.title}</b>
              {event.detail ? <small>{event.detail}</small> : null}
            </div>
            {event.route ? <button type="button" className="pf-link" onClick={() => ctx.go(event.route!.section as any, { tab: event.route!.tab, item: event.route!.item || event.source_id })}>Источник →</button> : null}
          </li>
        ))}
      </ol>
    </section>
  );
}

export function HandoverPanel({ ctx }: { ctx: PlatformCtx }) {
  const [departments, setDepartments] = useState<Array<{ id: string; name: string }>>([]);
  const [departmentId, setDepartmentId] = useState("");
  const [data, setData] = useState<Record<string, any> | null>(null);
  const [dups, setDups] = useState<Record<string, any> | null>(null);
  const [links, setLinks] = useState<Record<string, any> | null>(null);
  const [error, setError] = useState("");
  useEffect(() => { pl.overview(ctx.enterpriseId).then((ov) => setDepartments(ov.departments)).catch(() => undefined); }, [ctx.enterpriseId]);
  useEffect(() => {
    let cancelled = false;
    setError("");
    Promise.all([pl.handover(ctx.enterpriseId, departmentId), pl.duplicates(ctx.enterpriseId), pl.entityLinks(ctx.enterpriseId)])
      .then(([pack, dupsRes, linksRes]) => { if (!cancelled) { setData(pack); setDups(dupsRes); setLinks(linksRes); } })
      .catch((exc) => { if (!cancelled) setError(friendlyError(exc)); });
    return () => { cancelled = true; };
  }, [ctx.enterpriseId, departmentId, ctx.version]);
  const confirmLink = async (item: Record<string, any>) => {
    try {
      await pl.confirmEntityLink({ enterprise_id: ctx.enterpriseId, source_type: item.source.type, source_id: item.source.id, target_type: item.target.type, target_id: item.target.id, note: item.reason });
      setLinks(await pl.entityLinks(ctx.enterpriseId));
      ctx.bump();
    } catch (exc) { setError(friendlyError(exc)); }
  };
  return (
    <div className="pf-handover">
      <section className="pf-panel">
        <div className="pf-panel-head">
          <h2>Передача опыта новому специалисту</h2>
          <span className="pf-muted">подборка строится только на сохранённых записях; рекомендации не генерируются</span>
        </div>
        <div className="pf-inline-form">
          <label className="pf-field"><span>Подразделение</span><select value={departmentId} onChange={(event) => setDepartmentId(event.target.value)}><option value="">Всё предприятие</option>{departments.map((dep) => <option key={dep.id} value={dep.id}>{dep.name}</option>)}</select></label>
          <a className="pf-btn is-primary" href={pl.handoverPdfUrl(ctx.enterpriseId, departmentId)} target="_blank" rel="noreferrer">Скачать подборку PDF</a>
        </div>
        {error ? <Notice tone="error">{error}</Notice> : null}
        {data ? (
          <>
            <p className="pf-muted">{data.note}</p>
            <div className="pf-handover-grid">
              <div><h3>Основные объекты</h3><p>Полей: {data.objects?.fields?.length || 0} · оборудования: {data.objects?.equipment?.length || 0}</p><ul>{(data.objects?.fields || []).slice(0, 5).map((f: any) => <li key={f.id}>{f.name} · {f.crop || "—"} · {f.area_ha} га</li>)}</ul></div>
              <div><h3>Важная история</h3><ul>{(data.important_history || []).slice(0, 6).map((m: any) => <li key={m.id}><b>{m.kind_label}: {m.title}</b><small>{(m.body || "").slice(0, 150)}</small></li>) || <li>Нет записей.</li>}</ul></div>
              <div><h3>Повторяющиеся проблемы</h3>{data.repeated_problems?.length ? <ul>{data.repeated_problems.map((p: any) => <li key={p.title}>{p.title} · {p.count} раз · {p.equipment}</li>)}</ul> : <p className="pf-muted">Не зарегистрировано.</p>}</div>
              <div><h3>Незавершённые вопросы</h3>{data.open_questions?.length ? <ul>{data.open_questions.slice(0, 6).map((q: any, i: number) => <li key={`${q.title}-${i}`}><b>{q.kind === "assumption" ? "Предположение" : "Наблюдение"}: {q.title}</b></li>)}</ul> : <p className="pf-muted">Открытых вопросов нет.</p>}</div>
              <div><h3>Подтверждённые рекомендации</h3>{data.confirmed_recommendations?.length ? <ul>{data.confirmed_recommendations.slice(0, 6).map((r: any, i: number) => <li key={i}><b>{r.title}</b><small>{r.author || "—"} · {r.observed_at || ""}</small></li>)}</ul> : <p className="pf-muted">Нет подтверждённых рекомендаций.</p>}</div>
              <div><h3>Ответственные специалисты</h3><ul>{(data.contacts || []).slice(0, 8).map((c: any, i: number) => <li key={i}>{c.name} · {c.role}</li>)}</ul></div>
            </div>
          </>
        ) : null}
      </section>
      <section className="pf-panel">
        <div className="pf-panel-head"><h2>Кандидаты в дубликаты знаний</h2><span className="pf-muted">показываются пользователю; автоматического удаления нет</span></div>
        {dups?.items?.length ? <ul className="pf-list">{dups.items.map((item: any, index: number) => <li key={index}><b>{item.kind === "documents" ? "Документы" : item.kind === "memory" ? "Записи памяти" : "Наблюдения"}</b><small>{item.reason}{item.score ? ` · ${Math.round(item.score * 100)}%` : ""} · {(item.items || []).map((x: any) => x.title).join(" / ")}</small></li>)}</ul> : <p className="pf-muted">Явных дубликатов по SHA-256 и совпадению текста не найдено.</p>}
      </section>
      <section className="pf-panel">
        <div className="pf-panel-head"><h2>Возможные совпадения исторических названий</h2><span className="pf-muted">KARDON предлагает, пользователь подтверждает; исходные названия не меняются</span></div>
        {links?.items?.length ? <ul className="pf-list">{links.items.slice(0, 12).map((item: any, index: number) => <li key={index}><b>{item.source.name} ↔ {item.target.name}</b><small>{item.reason} · сходство {Math.round((item.score || 0) * 100)}% · {item.source.type} / {item.target.type}</small>{item.already_confirmed ? <span className="pf-kind is-confirmed_fact">связь подтверждена</span> : <button type="button" className="pf-btn is-small is-ghost" onClick={() => void confirmLink(item)}>Подтвердить связь</button>}</li>)}</ul> : <p className="pf-muted">Возможных совпадений названий не найдено.</p>}
      </section>
    </div>
  );
}

export function BatchImportPanel({ ctx, onDone }: { ctx: PlatformCtx; onDone: () => void }) {
  const [files, setFiles] = useState<File[]>([]);
  const [mode, setMode] = useState("documents");
  const [ocr, setOcr] = useState(true);
  const [preview, setPreview] = useState<Record<string, any> | null>(null);
  const [result, setResult] = useState<Record<string, any> | null>(null);
  const [jobs, setJobs] = useState<Array<Record<string, any>>>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const loadJobs = () => pl.importJobs(ctx.enterpriseId).then((res) => setJobs(res.items)).catch(() => undefined);
  useEffect(() => { void loadJobs(); }, [ctx.enterpriseId, ctx.version]);
  const runPreview = async () => {
    if (!files.length) { setError("Выберите файлы или ZIP-архив."); return; }
    setBusy(true); setError(""); setResult(null);
    try { setPreview(await pl.batchPreview(ctx.enterpriseId, files, mode, ocr)); } catch (exc) { setError(friendlyError(exc)); } finally { setBusy(false); }
  };
  const runConfirm = async () => {
    if (!files.length) { setError("Выберите файлы или ZIP-архив."); return; }
    setBusy(true); setError("");
    try {
      const res = await pl.batchConfirm(ctx.enterpriseId, files, mode, ocr);
      setResult(res); setPreview(null); await loadJobs(); onDone();
    } catch (exc) { setError(friendlyError(exc)); } finally { setBusy(false); }
  };
  const cancelJob = async (jobId: string) => {
    setBusy(true); setError("");
    try { await pl.cancelImportJob(ctx.enterpriseId, jobId); await loadJobs(); onDone(); } catch (exc) { setError(friendlyError(exc)); } finally { setBusy(false); }
  };
  return (
    <section className="pf-panel">
      <div className="pf-panel-head"><h2>Пакетный импорт документов и таблиц</h2><span className="pf-muted">PDF, сканы, CSV, JSON, XLSX, ZIP · SHA-256 · предпросмотр · отмена без удаления исходников</span></div>
      <div className="pf-form-grid">
        <label className="pf-field"><span>Режим</span><select value={mode} onChange={(event) => setMode(event.target.value)}><option value="documents">Документы и сканы (OCR)</option><option value="equipment">Оборудование (таблицы)</option><option value="production">Производственные записи (таблицы)</option><option value="expense">Расходы (таблицы)</option></select></label>
        <label className="pf-field"><span>Файлы или ZIP</span><input type="file" multiple accept=".pdf,.png,.jpg,.jpeg,.webp,.txt,.csv,.json,.xlsx,.zip" onChange={(event) => { setFiles(Array.from(event.target.files || [])); setPreview(null); }} /></label>
        <label className="pf-check"><input type="checkbox" checked={ocr} onChange={(event) => setOcr(event.target.checked)} /><span>Распознавать текст (OCR) для PDF/сканов</span></label>
      </div>
      <div className="pf-actions">
        <button type="button" className="pf-btn" disabled={busy} onClick={() => void runPreview()}>{busy ? "Анализируем…" : "Проверить пакет"}</button>
        <button type="button" className="pf-btn is-primary" disabled={busy || !preview} onClick={() => void runConfirm()}>{busy ? "Импортируем…" : "Подтвердить импорт"}</button>
        <span className="pf-muted">Выбрано файлов: {files.length}</span>
      </div>
      {error ? <Notice tone="error" onClose={() => setError("")}>{error}</Notice> : null}
      {preview ? (
        <div className="pf-table-wrap">
          <p className="pf-muted">Новых: {preview.new} · дублей: {preview.duplicates} из {preview.files_total}. {(preview.warnings || []).join(" ")}</p>
          <table className="pf-table"><thead><tr><th>Файл</th><th>Размер</th><th>SHA-256</th><th>Статус</th><th>Структура</th></tr></thead><tbody>{(preview.items || []).map((item: any) => <tr key={item.sha256 + item.filename}><td>{item.filename}</td><td>{formatBytes(item.size)}</td><td className="mono">{String(item.sha256).slice(0, 12)}…</td><td>{item.duplicate ? `дубль: ${item.duplicate_reason}` : item.kind === "unsupported" ? "не поддерживается" : "новый"}</td><td>{item.structure?.columns ? `${item.structure.columns.length} колонок · ${item.structure.rows} строк` : item.structure?.type || "—"}</td></tr>)}</tbody></table>
        </div>
      ) : null}
      {result ? <Notice tone="ok">Импорт завершён: создано {result.created}, пропущено {result.skipped}. Пакет {result.job_id} можно отменить в журнале ниже.</Notice> : null}
      <h3>Журнал пакетов импорта</h3>
      {jobs.length ? <div className="pf-table-wrap"><table className="pf-table"><thead><tr><th>Дата</th><th>Режим</th><th>Файлы</th><th>Статус</th><th>Создано</th><th /></tr></thead><tbody>{jobs.slice(0, 12).map((job) => <tr key={job.id}><td>{String(job.created_at || "").slice(0, 16).replace("T", " ")}</td><td>{String(job.kind || "").replace("batch:", "")}</td><td>{job.filename}</td><td>{job.status === "cancelled" ? "отменён" : "применён"}</td><td>{job.report?.created ?? (job.created_ids || []).length}</td><td>{job.status !== "cancelled" ? <button type="button" className="pf-btn is-small is-ghost" disabled={busy} onClick={() => void cancelJob(job.id)}>Отменить пакет</button> : null}</td></tr>)}</tbody></table></div> : <p className="pf-muted">Пакетов импорта ещё нет.</p>}
    </section>
  );
}

function parcelFeatures(parcel: Parcel): { features: GeoFeature[]; bbox: number[] | null } {
  const geo = parcel.geo || {};
  const feature = (geo as any).feature;
  if (feature?.geometry) {
    const geometry = feature.geometry as GeoFeature["geometry"];
    let bbox: number[] | null = null;
    if (geometry.type === "Point" && Array.isArray(geometry.coordinates) && typeof geometry.coordinates[0] === "number") {
      const [lon, lat] = geometry.coordinates as number[];
      bbox = [lon - 0.05, lat - 0.05, lon + 0.05, lat + 0.05];
    } else if (Array.isArray(geometry.coordinates) && Array.isArray((geometry.coordinates as unknown[])[0])) {
      const ring = ((geometry.coordinates as unknown[])[0] as number[][]) || [];
      if (ring.length) {
        const lons = ring.map((p) => p[0]); const lats = ring.map((p) => p[1]);
        bbox = [Math.min(...lons), Math.min(...lats), Math.max(...lons), Math.max(...lats)];
      }
    }
    return { features: [{ type: "Feature", geometry, properties: { ...(feature.properties || {}), name: parcel.name, status: parcel.status, source: "Участок KARDON" } }], bbox };
  }
  const coords = (geo as any).coordinates_approx;
  if (Array.isArray(coords) && coords.length >= 2) {
    const [lon, lat] = coords.map(Number);
    if (Number.isFinite(lon) && Number.isFinite(lat)) {
      return { features: [{ type: "Feature", geometry: { type: "Point", coordinates: [lon, lat] }, properties: { name: parcel.name, status: parcel.status, source: "Приблизительные учебные координаты" } }], bbox: [lon - 0.08, lat - 0.06, lon + 0.08, lat + 0.06] };
    }
  }
  return { features: [], bbox: null };
}

export function LandGenesisPanel({ parcel, ctx, onChanged }: { parcel: Parcel; ctx: PlatformCtx; onChanged: () => void }) {
  const [result, setResult] = useState<Record<string, any> | null>(null);
  const [compare, setCompare] = useState<Record<string, any> | null>(null);
  const [econ, setEcon] = useState({ yield_t_ha: "", price_rub_t: "", production_cost_rub_ha: "", lease_rub_ha: "", purchase_rub: "", horizon_years: "5" });
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  useEffect(() => {
    const e = (parcel.economics || {}) as Record<string, unknown>;
    setEcon({ yield_t_ha: String(e.yield_t_ha ?? ""), price_rub_t: String(e.price_rub_t ?? ""), production_cost_rub_ha: String(e.production_cost_rub_ha ?? ""), lease_rub_ha: String(e.lease_rub_ha ?? ""), purchase_rub: String(e.purchase_rub ?? ""), horizon_years: String(e.horizon_years ?? 5) });
  }, [parcel.id, parcel.economics]);
  const load = () => {
    if (!parcel.id) return;
    Promise.all([pl.landEconomics(parcel.id), pl.landEconomicsCompare(ctx.enterpriseId)])
      .then(([res, cmp]) => { setResult(res); setCompare(cmp); }).catch((exc) => setError(friendlyError(exc)));
  };
  useEffect(load, [parcel.id, ctx.enterpriseId, ctx.version]);
  const save = async () => {
    setBusy(true); setError(""); setNotice("");
    try {
      await pl.updateParcel(parcel.id, { economics: econ });
      setNotice("Экономические допущения сохранены. Это предварительная оценка, не рыночная стоимость.");
      onChanged(); load();
    } catch (exc) { setError(friendlyError(exc)); } finally { setBusy(false); }
  };
  const map = useMemo(() => parcelFeatures(parcel), [parcel]);
  const plyAsset = (parcel.assets || []).find((asset) => String(asset).toLowerCase().endsWith(".ply"));
  return (
    <div className="pf-land-visuals">
      <section className="pf-panel">
        <div className="pf-panel-head"><h2>Пространственные материалы участка</h2><span className="pf-muted">карта GeoJSON/OpenStreetMap и 3D-облако точек; подложка карты необязательна для работы</span></div>
        <div className="pf-land-visual-grid">
          <div className="pf-map-frame">
            {map.features.length ? (
              <Suspense fallback={<div className="pf-map-fallback">Готовим карту…</div>}>
                <GeoMap provider="map" features={map.features} bbox={map.bbox} projectId={parcel.id} seriesNames={{}} overlays={[]} />
              </Suspense>
            ) : <div className="pf-map-fallback">Для участка не указаны координаты или GeoJSON-контур. Добавьте их в описании участка.</div>}
          </div>
          <div className="pf-terrain-frame">
            {plyAsset ? (
              <Suspense fallback={<div className="pf-map-fallback">Готовим 3D-просмотр…</div>}>
                <TerrainViewer model={{ id: `parcel-${parcel.id}`, name: "Облако точек участка", format: "ply", size: 0, kind: "points", points: 37400, imported_at: parcel.created_at || new Date().toISOString(), source: "platform_demo", is_demo: true, sha256: "demo" } as any} binaryPath={pl.demoAssetUrl(plyAsset)} />
              </Suspense>
            ) : <div className="pf-map-fallback">3D-материал (PLY/LAS/OBJ) не привязан к участку.</div>}
          </div>
        </div>
      </section>
      <section className="pf-panel">
        <div className="pf-panel-head"><h2>Экономическая оценка освоения</h2><span className="pf-muted">введённые допущения; не рыночная стоимость и не инвестиционная рекомендация</span></div>
        <div className="pf-form-grid pf-econ-form">
          <label className="pf-field"><span>Урожайность, т/га</span><input value={econ.yield_t_ha} onChange={(event) => setEcon({ ...econ, yield_t_ha: event.target.value })} /></label>
          <label className="pf-field"><span>Цена реализации, ₽/т</span><input value={econ.price_rub_t} onChange={(event) => setEcon({ ...econ, price_rub_t: event.target.value })} /></label>
          <label className="pf-field"><span>Производственные затраты, ₽/га</span><input value={econ.production_cost_rub_ha} onChange={(event) => setEcon({ ...econ, production_cost_rub_ha: event.target.value })} /></label>
          <label className="pf-field"><span>Аренда, ₽/га/год</span><input value={econ.lease_rub_ha} onChange={(event) => setEcon({ ...econ, lease_rub_ha: event.target.value })} /></label>
          <label className="pf-field"><span>Покупка участка, ₽</span><input value={econ.purchase_rub} onChange={(event) => setEcon({ ...econ, purchase_rub: event.target.value })} /></label>
          <label className="pf-field"><span>Горизонт, лет</span><input value={econ.horizon_years} onChange={(event) => setEcon({ ...econ, horizon_years: event.target.value })} /></label>
        </div>
        <div className="pf-actions"><button type="button" className="pf-btn is-primary" disabled={busy} onClick={() => void save()}>{busy ? "Сохраняем…" : "Сохранить допущения и пересчитать"}</button></div>
        {error ? <Notice tone="error" onClose={() => setError("")}>{error}</Notice> : null}
        {notice ? <Notice tone="ok" onClose={() => setNotice("")}>{notice}</Notice> : null}
        {result ? (
          <>
            <div className="pf-summary-strip pf-econ-summary">
              <div><span>Инвестиции всего</span><b>{Number(result.total_investment_rub || 0).toLocaleString("ru-RU")} ₽</b><small>включая смету освоения {Number(result.development_cost_rub || 0).toLocaleString("ru-RU")} ₽</small></div>
              <div><span>На гектар</span><b>{Number(result.investment_per_ha_rub || 0).toLocaleString("ru-RU")} ₽/га</b><small>площадь {result.area_ha} га</small></div>
              <div><span>Годовая маржа</span><b>{Number(result.annual?.margin_rub || 0).toLocaleString("ru-RU")} ₽</b><small>выручка {Number(result.annual?.gross_revenue_rub || 0).toLocaleString("ru-RU")} ₽</small></div>
              <div><span>Простая окупаемость</span><b>{result.simple_payback_years != null ? `${result.simple_payback_years} лет` : "—"}</b><small>по введённым допущениям</small></div>
            </div>
            <div className="pf-econ-grid">
              <div>
                <h3>Структура предварительных расходов</h3>
                {(result.cost_structure || []).length ? (result.cost_structure || []).map((row: any) => <div key={row.item} className="pf-bar-row"><span>{row.item}</span><div className="pf-bar-track"><i style={{ width: `${Math.max(2, row.share_percent)}%` }} /></div><b>{Number(row.amount_rub).toLocaleString("ru-RU")} ₽ · {row.share_percent}%</b></div>) : <p className="pf-muted">Смета освоения не заполнена.</p>}
              </div>
              <div>
                <h3>Чувствительность годовой маржи</h3>
                <table className="pf-table"><thead><tr><th>Сценарий</th><th className="is-num">Маржа, ₽</th><th className="is-num">Δ к базе</th></tr></thead><tbody>{Object.entries(result.sensitivity || {}).map(([key, value]: [string, any]) => <tr key={key}><td>{{ yield_minus20: "Урожайность −20%", yield_plus20: "Урожайность +20%", price_minus20: "Цена −20%", price_plus20: "Цена +20%", costs_plus20: "Затраты +20%", combined_minus20: "Урожайность и цена −20%, затраты +20%" }[key] || key}</td><td className="is-num">{Number(value.margin_rub).toLocaleString("ru-RU")}</td><td className={`is-num${value.margin_delta_rub < 0 ? " pf-negative" : " pf-positive"}`}>{Number(value.margin_delta_rub).toLocaleString("ru-RU")}</td></tr>)}</tbody></table>
                {(result.warnings || []).map((w: string, index: number) => <p key={index} className="pf-warning-line">{w}</p>)}
              </div>
            </div>
          </>
        ) : null}
      </section>
      {compare?.items?.length ? (
        <section className="pf-panel">
          <div className="pf-panel-head"><h2>Сравнение участков</h2><span className="pf-muted">разные допущения по каждому участку; проверяйте недостающие сведения</span></div>
          <div className="pf-compare-grid">{compare.items.map((item: any) => <div key={item.parcel_id} className={`pf-compare-card${item.parcel_id === parcel.id ? " is-active" : ""}`}><b>{item.name}</b><small>{item.area_ha} га · {item.status}</small><dl><div><dt>Инвестиции</dt><dd>{Number(item.total_investment_rub).toLocaleString("ru-RU")} ₽</dd></div><div><dt>На гектар</dt><dd>{Number(item.investment_per_ha_rub).toLocaleString("ru-RU")} ₽/га</dd></div><div><dt>Годовая маржа</dt><dd>{Number(item.annual.margin_rub).toLocaleString("ru-RU")} ₽</dd></div><div><dt>Окупаемость</dt><dd>{item.simple_payback_years != null ? `${item.simple_payback_years} лет` : "—"}</dd></div></dl></div>)}</div>
        </section>
      ) : null}
    </div>
  );
}

export function AdaptersPanel({ ctx }: { ctx: PlatformCtx }) {
  const [data, setData] = useState<Record<string, any> | null>(null);
  const [selected, setSelected] = useState("equipment-register");
  const [file, setFile] = useState<File | null>(null);
  const [preview, setPreview] = useState<Record<string, any> | null>(null);
  const [mapping, setMapping] = useState<Record<string, string>>({});
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");
  const [form, setForm] = useState({ id: "", title: "", entity: "equipment", mapping: '{"name": "Наименование"}' });
  const load = () => pl.adapters().then(setData).catch((exc) => setError(friendlyError(exc)));
  useEffect(() => { void load(); }, []);
  const runPreview = async () => {
    if (!file) { setError("Выберите файл."); return; }
    setBusyState(true); setError(""); setNotice("");
    try { const res = await pl.previewAdapter(selected, ctx.enterpriseId, file); setPreview(res); setMapping(res.suggested_mapping || {}); } catch (exc) { setError(friendlyError(exc)); } finally { setBusyState(false); }
  };
  const [busyState, setBusyState] = useState(false);
  const runApply = async () => {
    if (!file) { setError("Выберите файл."); return; }
    setBusyState(true); setError("");
    try { const res = await pl.applyAdapter(selected, ctx.enterpriseId, file, mapping); setNotice(`Адаптер «${res.adapter?.title || selected}»: импорт выполнен, создано ${res.result?.created ?? res.result?.rows ?? 0}.`); setPreview(null); void load(); ctx.bump(); } catch (exc) { setError(friendlyError(exc)); } finally { setBusyState(false); }
  };
  const register = async () => {
    setBusyState(true); setError("");
    try { const parsed = JSON.parse(form.mapping || "{}"); await pl.registerAdapter({ id: form.id, title: form.title || form.id, entity: form.entity, mapping: parsed }); setNotice("Пользовательский адаптер зарегистрирован."); void load(); } catch (exc) { setError(friendlyError(exc)); } finally { setBusyState(false); }
  };
  return (
    <div className="pf-adapters">
      <section className="pf-panel">
        <div className="pf-panel-head"><h2>Информационные адаптеры</h2><span className="pf-muted">версия схемы, обязательные поля, единицы измерения, нормализация и SHA-контроль импорта</span></div>
        <p className="pf-muted">{data?.boundary}</p>
        <div className="pf-actions">
          <a className="pf-btn is-small" href={pl.adaptersExportUrl(ctx.enterpriseId, "equipment")} target="_blank" rel="noreferrer">Экспорт оборудования JSON</a>
          <a className="pf-btn is-small" href={pl.adaptersExportUrl(ctx.enterpriseId, "production")} target="_blank" rel="noreferrer">Производство JSON</a>
          <a className="pf-btn is-small" href={pl.adaptersExportUrl(ctx.enterpriseId, "expense")} target="_blank" rel="noreferrer">Расходы JSON</a>
        </div>
        <div className="pf-scenario-grid">
          {(data?.items || []).map((item: any) => (
            <button key={item.id} type="button" className={`pf-scenario-card${selected === item.id ? " is-active" : ""}`} onClick={() => { setSelected(item.id); setPreview(null); }} title={item.description}>
              <b>{item.title}</b><small>{item.entity} · {item.custom ? "пользовательский" : "встроенный"} · {String(item.id)}</small>
            </button>
          ))}
        </div>
        <div className="pf-form-grid">
          <label className="pf-field"><span>Файл источника</span><input type="file" accept=".csv,.json,.xlsx" onChange={(event) => { setFile(event.target.files?.[0] || null); setPreview(null); }} /></label>
          <div className="pf-actions"><button type="button" className="pf-btn" disabled={busyState} onClick={() => void runPreview()}>Предпросмотр адаптера</button><button type="button" className="pf-btn is-primary" disabled={busyState || !preview} onClick={() => void runApply()}>Подтвердить импорт</button></div>
        </div>
        {preview ? <><p className="pf-muted">{preview.explanation} · строк: {preview.total_rows}{preview.validation ? ` · корректных: ${preview.validation.valid_rows} · ошибок: ${preview.validation.error_count} · дублей существующих: ${preview.validation.duplicates_existing}` : ""}</p>{preview.validation?.error_count ? <Notice tone="error">{(preview.validation.errors || []).slice(0, 3).map((e: any) => `строка ${e.row}: ${e.message}`).join("; ")}</Notice> : null}<div className="pf-table-wrap"><table className="pf-table"><thead><tr><th>Колонка источника</th><th>Поле KARDON</th><th>Пример</th></tr></thead><tbody>{preview.columns.map((col: string) => <tr key={col}><td>{col}</td><td><select value={mapping[col] || ""} onChange={(event) => setMapping({ ...mapping, [col]: event.target.value })}><option value="">—</option>{Object.keys(preview.field_labels || {}).map((field) => <option key={field} value={field}>{preview.field_labels[field]}</option>)}</select></td><td>{String(preview.preview?.[0]?.[col] ?? "")}</td></tr>)}</tbody></table></div></> : null}
        {notice ? <Notice tone="ok" onClose={() => setNotice("")}>{notice}</Notice> : null}
        {error ? <Notice tone="error" onClose={() => setError("")}>{error}</Notice> : null}
      </section>
      <section className="pf-panel">
        <div className="pf-panel-head"><h2>Зарегистрировать свой адаптер</h2><span className="pf-muted">JSON-контракт: id, entity, mapping «поле KARDON → колонка источника»; хранится как JSON без исполняемого кода</span></div>
        <div className="pf-form-grid">
          <label className="pf-field"><span>ID адаптера</span><input value={form.id} onChange={(event) => setForm({ ...form, id: event.target.value })} placeholder="lab-report-v1" /></label>
          <label className="pf-field"><span>Название</span><input value={form.title} onChange={(event) => setForm({ ...form, title: event.target.value })} placeholder="Отчёт лаборатории" /></label>
          <label className="pf-field"><span>Сущность</span><select value={form.entity} onChange={(event) => setForm({ ...form, entity: event.target.value })}><option value="equipment">Оборудование</option><option value="production">Производственные записи</option><option value="expense">Расходы</option></select></label>
          <label className="pf-field"><span>Сопоставление (JSON)</span><input value={form.mapping} onChange={(event) => setForm({ ...form, mapping: event.target.value })} /></label>
        </div>
        <div className="pf-actions"><button type="button" className="pf-btn" disabled={busyState} onClick={() => void register()}>Сохранить адаптер</button></div>
      </section>
    </div>
  );
}

export function OneCProfilesPanel({ ctx }: { ctx: PlatformCtx }) {
  const [profiles, setProfiles] = useState<Array<Record<string, any>>>([]);
  const [form, setForm] = useState({ name: "", direction: "import", entity: "equipment", mapping: '{"name": "Наименование"}' });
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");
  const load = () => pl.oneCStatus(ctx.enterpriseId).then((res) => setProfiles(res.profiles || [])).catch((exc) => setError(friendlyError(exc)));
  useEffect(() => { void load(); }, [ctx.enterpriseId, ctx.version]);
  const save = async () => {
    try { await pl.oneCProfileSave({ enterprise_id: ctx.enterpriseId, name: form.name, direction: form.direction, entity: form.entity, mapping: JSON.parse(form.mapping || "{}") }); setForm({ ...form, name: "" }); setNotice("Профиль обмена сохранён. Его можно выбрать при предпросмотре/выгрузке 1С."); void load(); } catch (exc) { setError(friendlyError(exc)); }
  };
  return (
    <section className="pf-panel">
      <div className="pf-panel-head"><h2>Профили обмена с 1С</h2><span className="pf-muted">сохраняемые сопоставления полей для пилотной конфигурации; учебный стенд остаётся отдельно помечен</span></div>
      {profiles.length ? <div className="pf-table-wrap"><table className="pf-table"><thead><tr><th>Профиль</th><th>Направление</th><th>Сущность</th><th>Сопоставление</th><th /></tr></thead><tbody>{profiles.map((p) => <tr key={p.id}><td><b>{p.name}</b></td><td>{p.direction === "export" ? "выгрузка" : "импорт"}</td><td>{p.entity}</td><td className="mono">{JSON.stringify(p.mapping || {})}</td><td><button type="button" className="pf-btn is-small is-ghost" onClick={() => { void pl.oneCProfileDelete(p.id, ctx.enterpriseId).then(load); }}>Удалить</button></td></tr>)}</tbody></table></div> : <p className="pf-muted">Сохранённых профилей пока нет; предпросмотр использует встроенные русские псевдонимы полей.</p>}
      <div className="pf-form-grid">
        <label className="pf-field"><span>Название профиля</span><input value={form.name} onChange={(event) => setForm({ ...form, name: event.target.value })} placeholder="1С:ERP · оборудование" /></label>
        <label className="pf-field"><span>Направление</span><select value={form.direction} onChange={(event) => setForm({ ...form, direction: event.target.value })}><option value="import">Импорт в KARDON</option><option value="export">Выгрузка из KARDON</option></select></label>
        <label className="pf-field"><span>Сущность</span><select value={form.entity} onChange={(event) => setForm({ ...form, entity: event.target.value })}><option value="equipment">Оборудование</option><option value="production_records">Производственные записи</option><option value="expenses">Расходы</option><option value="documents">Документы</option><option value="maintenance">Обслуживание</option><option value="directories">Справочники</option></select></label>
        <label className="pf-field"><span>Сопоставление JSON (поле KARDON → поле 1С)</span><input value={form.mapping} onChange={(event) => setForm({ ...form, mapping: event.target.value })} /></label>
      </div>
      <div className="pf-actions"><button type="button" className="pf-btn is-primary" onClick={() => void save()}>Сохранить профиль</button></div>
      {notice ? <Notice tone="ok" onClose={() => setNotice("")}>{notice}</Notice> : null}
      {error ? <Notice tone="error" onClose={() => setError("")}>{error}</Notice> : null}
    </section>
  );
}

export function UsersPanel({ ctx }: { ctx: PlatformCtx }) {
  const [users, setUsers] = useState<Array<Record<string, any>>>([]);
  const [roles, setRoles] = useState<Record<string, string>>({});
  const [enabled, setEnabled] = useState(false);
  const [form, setForm] = useState({ username: "", display_name: "", password: "", role: "observer" });
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");
  const load = () => {
    Promise.all([pl.users(ctx.enterpriseId), pl.boot()]).then(([res, boot]) => { setUsers(res.items); setRoles(res.roles || {}); setEnabled(Boolean(boot.auth?.enabled)); }).catch((exc) => setError(friendlyError(exc)));
  };
  useEffect(() => { void load(); }, [ctx.enterpriseId, ctx.version]);
  const create = async () => {
    try {
      await pl.createUser({ enterprise_id: ctx.enterpriseId, ...form });
      setForm({ username: "", display_name: "", password: "", role: "observer" });
      setNotice("Пользователь создан. Пароль хранится только в виде scrypt-хэша."); void load(); ctx.bump();
    } catch (exc) { setError(friendlyError(exc)); }
  };
  const toggleAuth = async () => {
    try { const res = await pl.authMode(!enabled); setEnabled(Boolean(res.enabled)); setNotice(res.enabled ? "Корпоративный вход включён. Для локальной автономной работы его можно отключить." : "Корпоративный вход отключён: автономный desktop-режим."); ctx.reloadBoot(); } catch (exc) { setError(friendlyError(exc)); }
  };
  return (
    <div className="pf-users">
      <section className="pf-panel">
        <div className="pf-panel-head"><h2>Корпоративный режим и пользователи</h2><span className="pf-muted">необязательный локальный вход; автономная desktop-редакция работает без пароля</span></div>
        <div className="pf-actions"><button type="button" className={`pf-btn${enabled ? " is-ghost" : " is-primary"}`} onClick={() => void toggleAuth()}>{enabled ? "Отключить обязательный вход" : "Включить корпоративный вход"}</button><span className={`pf-kind ${enabled ? "is-confirmed_fact" : "is-assumption"}`}>{enabled ? "вход включён" : "автономный режим"}</span></div>
        <p className="pf-muted">Роли: владелец и администратор — полный доступ; агроном, инженер, экономист — рабочие разделы; наблюдатель — только просмотр. Сервер не публикуется в интернете автоматически.</p>
        {notice ? <Notice tone="ok" onClose={() => setNotice("")}>{notice}</Notice> : null}
        {error ? <Notice tone="error" onClose={() => setError("")}>{error}</Notice> : null}
        {users.length ? <div className="pf-table-wrap"><table className="pf-table"><thead><tr><th>Логин</th><th>Имя</th><th>Роль</th><th>Статус</th><th /></tr></thead><tbody>{users.map((u) => <tr key={u.id}><td className="mono">{u.username}</td><td>{u.display_name}</td><td>{u.role_label || roles[u.role] || u.role}</td><td>{u.active ? "активен" : "отключён"}</td><td><button type="button" className="pf-btn is-small is-ghost" onClick={() => { void pl.deleteUser(u.id).then(load).catch((exc) => setError(friendlyError(exc))); }}>Удалить</button></td></tr>)}</tbody></table></div> : <p className="pf-muted">Локальных пользователей ещё нет.</p>}
        <h3>Новый пользователь</h3>
        <div className="pf-form-grid">
          <label className="pf-field"><span>Логин</span><input value={form.username} onChange={(event) => setForm({ ...form, username: event.target.value })} /></label>
          <label className="pf-field"><span>Отображаемое имя</span><input value={form.display_name} onChange={(event) => setForm({ ...form, display_name: event.target.value })} /></label>
          <label className="pf-field"><span>Пароль (от 6 символов)</span><input type="password" value={form.password} onChange={(event) => setForm({ ...form, password: event.target.value })} /></label>
          <label className="pf-field"><span>Роль</span><select value={form.role} onChange={(event) => setForm({ ...form, role: event.target.value })}>{Object.entries(roles).map(([key, label]) => <option key={key} value={key}>{label}</option>)}</select></label>
        </div>
        <div className="pf-actions"><button type="button" className="pf-btn is-primary" onClick={() => void create()}>Создать пользователя</button></div>
      </section>
    </div>
  );
}

export function BoxOpsPanel({ ctx }: { ctx: PlatformCtx }) {
  const [status, setStatus] = useState<Record<string, any> | null>(null);
  const [events, setEvents] = useState<Array<Record<string, any>>>([]);
  const [schedule, setSchedule] = useState({ enabled: false, interval_hours: 24, keep: 10 });
  const [restoreName, setRestoreName] = useState("");
  const [newName, setNewName] = useState("");
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");
  const load = () => {
    Promise.all([pl.boxStatus(), pl.boxEvents(ctx.enterpriseId)]).then(([st, ev]) => {
      setStatus(st as any); setEvents(ev.items);
      const sc = (st as any).backup_schedule;
      if (sc) setSchedule({ enabled: Boolean(sc.enabled), interval_hours: Number(sc.interval_hours || 24), keep: Number(sc.keep || 10) });
    }).catch((exc) => setError(friendlyError(exc)));
  };
  useEffect(() => { void load(); }, [ctx.enterpriseId, ctx.version]);
  const saveSchedule = async () => {
    setBusy(true); setError("");
    try { await pl.boxSchedule(schedule); setNotice("Расписание резервного копирования сохранено."); load(); } catch (exc) { setError(friendlyError(exc)); } finally { setBusy(false); }
  };
  const verify = async (name: string) => {
    setBusy(true); setError("");
    try { const res = await pl.boxVerify(name); setNotice(res.ok ? `Проверка «${name}»: целостность подтверждена, файлов ${res.checked_files}.` : `Проверка не пройдена: ${(res.errors || []).join("; ")}`); } catch (exc) { setError(friendlyError(exc)); } finally { setBusy(false); }
  };
  const restore = async () => {
    if (!restoreName || !newName.trim()) { setError("Выберите копию и укажите название нового предприятия."); return; }
    setBusy(true); setError("");
    try { const res = await pl.boxRestore(restoreName, newName); setNotice(`Восстановлено в новое предприятие «${res.name}» (${res.total} записей). Рабочие данные не перезаписаны.`); setNewName(""); await ctx.reloadBoot(); ctx.bump(); } catch (exc) { setError(friendlyError(exc)); } finally { setBusy(false); }
  };
  return (
    <div className="pf-box-ops">
      <section className="pf-panel">
        <div className="pf-panel-head"><h2>Расписание, проверка и восстановление</h2><span className="pf-muted">локальные резервные копии; восстановление только в новое предприятие</span></div>
        <div className="pf-form-grid">
          <label className="pf-check"><input type="checkbox" checked={schedule.enabled} onChange={(event) => setSchedule({ ...schedule, enabled: event.target.checked })} /><span>Автоматическая копия при запуске</span></label>
          <label className="pf-field"><span>Интервал, часов</span><input type="number" min={1} max={720} value={schedule.interval_hours} onChange={(event) => setSchedule({ ...schedule, interval_hours: Number(event.target.value) })} /></label>
          <label className="pf-field"><span>Хранить копий</span><input type="number" min={1} max={100} value={schedule.keep} onChange={(event) => setSchedule({ ...schedule, keep: Number(event.target.value) })} /></label>
        </div>
        <div className="pf-actions"><button type="button" className="pf-btn" disabled={busy} onClick={() => void saveSchedule()}>Сохранить расписание</button></div>
        {status ? <p className="pf-muted">Последняя копия: {status.last_backup?.name ? `${status.last_backup.name} · ${formatBytes(status.last_backup.bytes)}` : "ещё не создавалась"} · свободно на диске: {formatBytes(Number(status.storage?.disk_free_bytes || 0))}</p> : null}
        {notice ? <Notice tone="ok" onClose={() => setNotice("")}>{notice}</Notice> : null}
        {error ? <Notice tone="error" onClose={() => setError("")}>{error}</Notice> : null}
      </section>
      <section className="pf-panel">
        <div className="pf-panel-head"><h2>Резервные копии</h2><span className="pf-muted">ZIP + manifest + SHA-256 + platform-backup.json</span></div>
        {(status?.backups || []).length ? <div className="pf-table-wrap"><table className="pf-table"><thead><tr><th>Копия</th><th /></tr></thead><tbody>{(status?.backups || []).map((name: string) => <tr key={name}><td className="mono">{name}</td><td><button type="button" className="pf-btn is-small" disabled={busy} onClick={() => void verify(name)}>Проверить целостность</button></td></tr>)}</tbody></table></div> : <p className="pf-muted">Резервных копий пока нет.</p>}
        <div className="pf-form-grid">
          <label className="pf-field"><span>Копия для восстановления</span><select value={restoreName} onChange={(event) => setRestoreName(event.target.value)}><option value="">— выберите —</option>{(status?.backups || []).map((name: string) => <option key={name} value={name}>{name}</option>)}</select></label>
          <label className="pf-field"><span>Название нового предприятия</span><input value={newName} onChange={(event) => setNewName(event.target.value)} placeholder="Восстановленное хозяйство" /></label>
        </div>
        <div className="pf-actions"><button type="button" className="pf-btn" disabled={busy} onClick={() => void restore()}>Восстановить в новое предприятие</button></div>
        {(status?.readiness) ? <p className="pf-muted">{status.readiness.summary}</p> : null}
      </section>
      <section className="pf-panel">
        <div className="pf-panel-head"><h2>Журнал системных событий</h2><span className="pf-muted">последние {events.length}</span></div>
        {events.length ? <div className="pf-table-wrap"><table className="pf-table"><thead><tr><th>Время</th><th>Событие</th><th>Детали</th></tr></thead><tbody>{events.slice(0, 20).map((ev) => <tr key={ev.id}><td>{String(ev.created_at || "").slice(0, 16).replace("T", " ")}</td><td><b>{ev.title}</b><small> · {ev.category}</small></td><td>{ev.detail}</td></tr>)}</tbody></table></div> : <p className="pf-muted">Событий пока нет.</p>}
      </section>
    </div>
  );
}
