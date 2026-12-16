import { lazy, Suspense, useMemo, useState } from "react";
import { HBarChart, LineChart } from "../../charts/core";
import { friendlyError } from "../../lib/format";
import { CATEGORY_LABELS, STATE_LABELS, pl, type Overview, type ProductionRecord } from "../../lib/platformApi";
import { EmptyState, LoadingBlock, Notice, PageHeader } from "../shared";
import { FieldLabel, KindPill, Rub, StatePill, useLoad, type PlatformCtx } from "./common";
import { DemoScenarioBar } from "./GenesisPanels";

const LivingField = lazy(() => import("../../components/LivingField").then((module) => ({ default: module.LivingField })));

function shortDate(value: string): string {
  return (value || "").slice(0, 10);
}

function seriesByKind(records: ProductionRecord[], kind: string) {
  return records
    .filter((item) => item.kind === kind && item.quantity)
    .slice()
    .sort((a, b) => a.record_date.localeCompare(b.record_date))
    .map((item) => ({ x: new Date(item.record_date).getTime(), y: Number(item.quantity), meta: `${shortDate(item.record_date)} · ${item.unit || ""}` }));
}

export function FarmSection({ ctx, createRequested, onCreateDone }: { ctx: PlatformCtx; createRequested?: boolean; onCreateDone?: () => void }) {
  const [form, setForm] = useState({ name: "", region: "", description: "", profile: "mixed" });
  const [busy, setBusy] = useState("");
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const { data, loading, error: loadError, reload } = useLoad<Overview>(() => pl.overview(ctx.enterpriseId), [ctx.enterpriseId, ctx.version]);
  const isDemo = Boolean(ctx.enterprise?.is_demo);

  const createEnterprise = async () => {
    if (!form.name.trim()) { setError("Укажите название хозяйства."); return; }
    setBusy("create"); setError(""); setMessage("");
    try {
      const created = await pl.createEnterprise(form);
      setMessage(`Хозяйство «${created.name}» создано.`);
      setForm({ name: "", region: "", description: "", profile: "mixed" });
      await ctx.reloadBoot();
      ctx.setEnterpriseId(created.id);
      onCreateDone?.();
      reload();
    } catch (exc) { setError(friendlyError(exc)); } finally { setBusy(""); }
  };

  const openDemo = async () => {
    setBusy("demo"); setError("");
    try { await ctx.openDemo(); reload(); } catch (exc) { setError(friendlyError(exc)); } finally { setBusy(""); }
  };

  const profile = ctx.enterprise?.profile || "mixed";
  const showCrop = ["mixed", "crop", "education"].includes(profile);
  const showLivestock = ["mixed", "livestock", "education"].includes(profile);
  const showPoultry = ["mixed", "poultry", "education"].includes(profile);
  const dynamics = useMemo(() => data?.production_series || [], [data]);
  const milk = useMemo(() => showLivestock ? seriesByKind(dynamics, "livestock_milk") : [], [dynamics, showLivestock]);
  const eggs = useMemo(() => showPoultry ? seriesByKind(dynamics, "poultry_eggs") : [], [dynamics, showPoultry]);
  const gain = useMemo(() => showPoultry ? seriesByKind(dynamics, "poultry_gain") : [], [dynamics, showPoultry]);
  const harvest = useMemo(() => showCrop ? dynamics.filter((item) => item.kind === "harvest").map((item) => ({ id: item.id, label: item.title.replace(" (учебный объём)", ""), value: item.quantity, color: "chlorophyll" as const })) : [], [dynamics, showCrop]);

  if (loading && !data) return <div className="pf-view"><LoadingBlock label="Загружаем состояние хозяйства…" /></div>;
  if (loadError && !data) return <div className="pf-view"><Notice tone="error" action={<button type="button" className="pf-btn" onClick={reload}>Повторить</button>}>{loadError}</Notice></div>;
  if (!data) return null;

  const stateCounts = data.equipment_state_counts || {};
  const alerts = data.incidents.filter((item) => !["closed", "rejected"].includes(item.verification_status));
  const dangerEquipment = data.equipment.filter((item) => ["check", "fault", "attention"].includes(String(item.health_state)));
  const noMetrics = data.equipment.filter((item) => item.health_state === "insufficient_data");
  const recentMemory = data.memory.slice(0, 4);
  const recentDocs = data.documents.slice(0, 4);
  const lastRecords = data.production_records.filter((item) => item.kind !== "expense").slice(0, 5);

  return (
    <div className="pf-view">
      <PageHeader
        meta={isDemo ? "Учебное хозяйство · синтетические демонстрационные данные" : data.enterprise.region || "Рабочее пространство предприятия"}
        title={data.enterprise.name}
        description={data.enterprise.description || "Единый обзор предприятия: подразделения, земля, оборудование, производство, расходы и накопленные знания."}
        actions={
          <>
            {!ctx.enterprises.some((item) => item.is_demo) || !isDemo ? (
              <button type="button" className="pf-btn is-primary" disabled={busy === "demo"} onClick={() => void openDemo()}>
                {busy === "demo" ? "Готовим демо-хозяйство…" : ctx.enterprises.some((item) => item.is_demo) ? "Открыть демо-хозяйство" : "Создать демо-хозяйство"}
              </button>
            ) : null}
            <a className="pf-btn" href={pl.enterprisePassportPdfUrl(ctx.enterpriseId)} target="_blank" rel="noreferrer">Паспорт PDF</a>
            <a className="pf-btn" href={pl.enterprisePassportUrl(ctx.enterpriseId)} target="_blank" rel="noreferrer">Паспорт JSON</a>
            <a className="pf-btn is-ghost" href={pl.reportEnterpriseUrl(ctx.enterpriseId)} target="_blank" rel="noreferrer">Отчёт PDF</a>
            <a className="pf-btn is-ghost" href={pl.exportUrl(ctx.enterpriseId, "json")}>Экспорт JSON</a>
          </>
        }
      />
      <div className="pf-farm-scene" aria-hidden="true">
        <Suspense fallback={null}><LivingField compact /></Suspense>
      </div>
      {isDemo ? (
        <Notice tone="warn">
          Демонстрационное хозяйство: все поля, показатели, оборудование, документы, наблюдения и записи памяти синтетические и явно помечены. Они не являются данными реального предприятия.
        </Notice>
      ) : null}
      {isDemo || !data.fields.length ? <DemoScenarioBar ctx={ctx} onDone={reload} /> : null}
      {message ? <Notice tone="ok" onClose={() => setMessage("")}>{message}</Notice> : null}
      {error ? <Notice tone="error" onClose={() => setError("")}>{error}</Notice> : null}
      {createRequested ? (
        <section className="pf-panel">
          <div className="pf-panel-head"><h2>Новое хозяйство</h2><span className="pf-muted">Название и регион можно изменить позже</span></div>
          <div className="pf-form-grid">
            <FieldLabel label="Название предприятия"><input value={form.name} onChange={(event) => setForm({ ...form, name: event.target.value })} placeholder="Например, КФХ «Северное»" /></FieldLabel>
            <FieldLabel label="Регион"><input value={form.region} onChange={(event) => setForm({ ...form, region: event.target.value })} placeholder="Регион или район" /></FieldLabel>
            <FieldLabel label="Описание"><input value={form.description} onChange={(event) => setForm({ ...form, description: event.target.value })} placeholder="Краткое описание хозяйства" /></FieldLabel>
            <FieldLabel label="Профиль предприятия"><select value={form.profile} onChange={(event) => setForm({ ...form, profile: event.target.value })}><option value="mixed">Смешанное хозяйство</option><option value="crop">Растениеводческое</option><option value="livestock">Животноводческое</option><option value="poultry">Птицеводческое</option><option value="education">Научно-образовательное</option></select></FieldLabel>
          </div>
          <div className="pf-actions">
            <button type="button" className="pf-btn is-primary" disabled={busy === "create"} onClick={() => void createEnterprise()}>{busy === "create" ? "Создаём…" : "Создать хозяйство"}</button>
            <button type="button" className="pf-btn is-ghost" onClick={onCreateDone}>Отмена</button>
          </div>
        </section>
      ) : null}

      <div className="pf-summary-strip">
        <div><span>Подразделения</span><b>{data.departments.length}</b><small>{data.departments.map((d) => d.name).slice(0, 2).join(" · ") || "Добавьте подразделения"}</small></div>
        <div><span>Земля</span><b>{data.fields.length} полей · {data.parcels.filter((p) => p.status === "candidate").length} участок на оценке</b><small>{data.fields.reduce((sum, item) => sum + Number(item.area_ha || 0), 0).toFixed(1)} га в полях</small></div>
        <div><span>Оборудование</span><b>{data.equipment.length} единиц</b><small>Исправно: {stateCounts.operational || 0} · требуют внимания: {(stateCounts.attention || 0) + (stateCounts.check || 0)} · неисправность: {stateCounts.fault || 0}</small></div>
        <div><span>Расходы</span><b><Rub value={data.expenses.total} /></b><small>{data.expenses.count} записей · учебные/импортированные данные</small></div>
      </div>

      {(alerts.length > 0 || dangerEquipment.length > 0 || noMetrics.length > 0) ? (
        <section className="pf-panel pf-attention">
          <div className="pf-panel-head"><h2>Требует внимания</h2><span className="pf-muted">Источник: журналы оборудования и производственные записи</span></div>
          <ul className="pf-list">
            {alerts.map((item) => (
              <li key={item.id}>
                <span className="pf-dot is-bad" />
                <button type="button" className="pf-link" onClick={() => ctx.go("equipment", { item: item.equipment_id, tab: "equipment" })}>{item.equipment_name || "Оборудование"}: {item.title}</button>
                <small>{shortDate(item.date)} · статус проверки: {item.verification_status} · ответственный: {item.responsible || "не назначен"}</small>
              </li>
            ))}
            {dangerEquipment.filter((item) => !alerts.some((a) => a.equipment_id === item.id)).map((item) => (
              <li key={item.id}>
                <span className="pf-dot is-warn" />
                <button type="button" className="pf-link" onClick={() => ctx.go("equipment", { item: item.id, tab: "equipment" })}>{item.name}</button>
                <small>{item.health_label || STATE_LABELS[String(item.health_state)]} · {(item.health_reasons || [])[0] || "проверьте показатели"}</small>
              </li>
            ))}
            {noMetrics.map((item) => (
              <li key={item.id}>
                <span className="pf-dot" />
                <button type="button" className="pf-link" onClick={() => ctx.go("equipment", { item: item.id, tab: "equipment" })}>{item.name}</button>
                <small>Недостаточно данных: импортируйте диагностические измерения</small>
              </li>
            ))}
          </ul>
        </section>
      ) : null}

      <div className="pf-grid-2">
        <section className="pf-panel">
          <div className="pf-panel-head"><h2>Производственная динамика</h2><span className="pf-muted">Учебные агрегированные показатели по датам</span></div>
          {milk.length > 1 ? (
            <LineChart title="Надой молока" subtitle="Агрегированный учебный показатель, кг/сутки" yLabel="кг/сутки" series={[{ id: "milk", name: "Надой, кг/сутки", color: "pollen", points: milk }]} formatX={(x) => shortDate(new Date(x).toISOString())} name="pf-milk" />
          ) : null}
          {eggs.length > 1 ? (
            <LineChart title="Сбор яйца" subtitle="Агрегированный учебный показатель, шт/сутки" yLabel="шт/сутки" series={[{ id: "eggs", name: "Яйцо, шт/сутки", color: "steel", points: eggs }]} formatX={(x) => shortDate(new Date(x).toISOString())} name="pf-eggs" />
          ) : null}
          {gain.length > 1 ? (
            <LineChart title="Средний привес птицы" subtitle="Учебный агрегированный показатель, г/сутки" yLabel="г/сутки" series={[{ id: "gain", name: "Привес, г/сутки", color: "chlorophyll", points: gain }]} formatX={(x) => shortDate(new Date(x).toISOString())} name="pf-gain" />
          ) : null}
          {harvest.length ? (
            <HBarChart title="Учебные объёмы уборки" subtitle="Не фактические данные хозяйства" rows={harvest} formatValue={(value) => `${value.toLocaleString("ru-RU", { maximumFractionDigits: 1 })} т`} unit="т" name="pf-harvest" />
          ) : null}
          {!milk.length && !eggs.length && !harvest.length ? <EmptyState icon="info" title="Производственных записей пока нет" text="Добавьте записи в разделе «Производство» или откройте демонстрационное хозяйство." action={<button type="button" className="pf-btn is-small" onClick={() => ctx.go("production")}>Перейти в производство</button>} /> : null}
        </section>

        <section className="pf-panel">
          <div className="pf-panel-head"><h2>Расходы по категориям</h2><span className="pf-muted">Всего: <Rub value={data.expenses.total} /></span></div>
          {Object.keys(data.expenses.by_category).length ? (
            <HBarChart
              rows={Object.entries(data.expenses.by_category).sort((a, b) => b[1] - a[1]).map(([label, value], index) => ({ id: label, label, value, color: (["pollen", "chlorophyll", "steel", "clay", "violet"] as const)[index % 5] }))}
              formatValue={(value) => `${Math.round(value).toLocaleString("ru-RU")} ₽`}
              unit="₽"
              name="pf-expenses"
              footnote="Учебные и импортированные записи; не бухгалтерский отчёт. Детализация — в производственных записях."
            />
          ) : <EmptyState icon="info" title="Расходов пока нет" text="Импортируйте исторические расходы или добавьте записи в разделе «Производство»." />}
          <div className="pf-mini-facts">
            <div><span>Поля</span><b>{data.fields.length}</b></div>
            <div><span>Участки</span><b>{data.parcels.length}</b></div>
            <div><span>Документы</span><b>{data.documents_count}</b></div>
            <div><span>Записи памяти</span><b>{data.memory.length}</b></div>
          </div>
        </section>
      </div>

      <div className="pf-grid-2">
        <section className="pf-panel">
          <div className="pf-panel-head"><h2>Оборудование</h2><button type="button" className="pf-link" onClick={() => ctx.go("equipment")}>Вся техника</button></div>
          {data.equipment.length ? (
            <table className="pf-table">
              <thead><tr><th>Оборудование</th><th>Категория</th><th>Состояние</th></tr></thead>
              <tbody>
                {data.equipment.slice(0, 7).map((item) => (
                  <tr key={item.id} onClick={() => ctx.go("equipment", { item: item.id, tab: "equipment" })}>
                    <td><b>{item.name}</b><small>{item.manufacturer} {item.model}</small></td>
                    <td>{CATEGORY_LABELS[item.category] || item.category_label || item.category}</td>
                    <td><StatePill state={String(item.health_state)} label={item.health_label || STATE_LABELS[String(item.health_state)]} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          ) : <EmptyState icon="info" title="Оборудование не учтено" text="Добавьте информационные паспорта оборудования или откройте демо-хозяйство." />}
        </section>
        <section className="pf-panel">
          <div className="pf-panel-head"><h2>Последние записи предприятия</h2><button type="button" className="pf-link" onClick={() => ctx.go("memory")}>Память предприятия</button></div>
          {lastRecords.length ? (
            <ul className="pf-list">
              {lastRecords.map((item) => (
                <li key={item.id}><span className="pf-dot" /><b>{item.title}</b><small>{shortDate(item.record_date)} · {item.quantity ? `${item.quantity} ${item.unit}` : "—"} · {item.department_name || "предприятие"}</small></li>
              ))}
            </ul>
          ) : null}
          <div className="pf-two-col">
            <div>
              <h3>Знания и наблюдения</h3>
              {recentMemory.slice(0, 4).map((item) => (
                <button key={item.id} type="button" className="pf-memory-row" onClick={() => ctx.go("memory", { item: item.id })}>
                  <KindPill kind={item.kind} label={item.kind_label} />
                  <span>{item.title}</span><small>{item.observed_at} · {item.author}</small>
                </button>
              ))}
              {!recentMemory.length ? <p className="pf-muted">Записей памяти пока нет.</p> : null}
            </div>
            <div>
              <h3>Документы</h3>
              {recentDocs.slice(0, 4).map((doc) => (
                <button key={doc.id} type="button" className="pf-memory-row" onClick={() => ctx.go("memory", { item: doc.id, tab: "documents" })}>
                  <span>{doc.title}</span><small>{doc.doc_date} · {doc.engine || "без OCR"} · {doc.source}</small>
                </button>
              ))}
              {!recentDocs.length ? <p className="pf-muted">Документов пока нет.</p> : null}
            </div>
          </div>
        </section>
      </div>

      {data.departments.length ? (
        <section className="pf-panel">
          <div className="pf-panel-head"><h2>Подразделения</h2><span className="pf-muted">Растениеводство, животноводство и птицеводство используют общие сущности</span></div>
          <div className="pf-department-grid">
            {data.departments.map((dep) => (
              <button key={dep.id} type="button" className="pf-department-card" onClick={() => ctx.go("production", { tab: dep.kind === "livestock" ? "livestock" : dep.kind === "poultry" ? "poultry" : "crop" })}>
                <span className="pf-muted mono">{dep.kind}</span>
                <b>{dep.name}</b>
                <small>{dep.head || "Ответственный не указан"}</small>
                <p>{dep.notes || "—"}</p>
              </button>
            ))}
          </div>
        </section>
      ) : null}
    </div>
  );
}
