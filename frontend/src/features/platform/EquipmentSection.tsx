import { useEffect, useMemo, useState } from "react";
import { LineChart } from "../../charts/core";
import { friendlyError, formatDate } from "../../lib/format";
import { CATEGORY_LABELS, STATE_LABELS, pl, type ContextEvent, type Equipment, type HealthDetail, type DemoOperation } from "../../lib/platformApi";
import { EmptyState, LoadingBlock, Notice, PageHeader } from "../shared";
import { FieldLabel, StatePill, useLoad, type PlatformCtx } from "./common";
import { ContextTimeline } from "./GenesisPanels";

type EquipmentListItem = Equipment & { health_reasons?: string[] };

function fmtDate(v: string) { return formatDate(v || ""); }

function SafetyDemo({ equipment, onChanged }: { equipment: Equipment; onChanged: () => void }) {
  const [operation, setOperation] = useState<DemoOperation | null>(equipment.operation || null);
  const [health, setHealth] = useState<HealthDetail | null>(equipment.health || null);
  const [incident, setIncident] = useState<any>(null);
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [confirmedBy, setConfirmedBy] = useState(equipment.responsible || "");
  const [confirmChecked, setConfirmChecked] = useState(false);
  const [conclusion, setConclusion] = useState("Осмотр выполнен, критичных замечаний нет; учебная операция может быть возобновлена.");

  useEffect(() => {
    setOperation(equipment.operation || null);
    setHealth(equipment.health || null);
    setConfirmedBy(equipment.responsible || "");
    setIncident(null);
    setError(""); setNotice("");
  }, [equipment.id, equipment.responsible]);

  const act = async (kind: "start" | "fault" | "resume" | "reset") => {
    setBusy(kind); setError(""); setNotice("");
    try {
      if (kind === "start") {
        const op = await pl.safetyStart(equipment.id);
        setOperation(op); setNotice("Учебная программная операция запущена. Это симуляция, не связанная с физическими аппаратами.");
      } else if (kind === "fault") {
        const res = await pl.safetyFault(equipment.id);
        setOperation(res.operation); setHealth(res.health); setIncident(res.incident);
        setNotice("Внесена синтетическая запись о неисправности: KARDON приостановил учебную операцию и сформировал карточку инцидента. Ответственный специалист уведомлён.");
      } else if (kind === "resume") {
        if (!confirmChecked || !confirmedBy.trim()) { setError("Подтвердите проверку и укажите ответственного специалиста."); setBusy(""); return; }
        const res = await pl.safetyResume(equipment.id, confirmedBy.trim(), conclusion.trim());
        setOperation(res.operation); setHealth(res.health); setIncident(null);
        setNotice("Возобновление подтверждено ответственным специалистом. Синтетические показатели после проверки внесены, инцидент закрыт.");
      } else {
        await pl.safetyReset(equipment.id);
        setOperation(null); setIncident(null); setNotice("Учебный сценарий сброшен: оборудование возвращено в исходное учебное состояние.");
      }
      onChanged();
    } catch (exc) { setError(friendlyError(exc)); } finally { setBusy(""); }
  };

  const stepState = (() => {
    if (operation?.state === "awaiting_confirmation") return health?.state === "fault" ? "confirmed" : "paused";
    if (operation?.state === "running") return operation.confirmed_by ? "resumed" : "running";
    if (health?.state === "check" || health?.state === "fault") return "detected";
    return "idle";
  })();
  const steps = [
    { id: "idle", label: "Исправно", hint: "Оборудование в учебном нормальном состоянии" },
    { id: "running", label: "Учебная операция", hint: "Программная симуляция запущена" },
    { id: "detected", label: "Обнаружена запись", hint: "KARDON Health видит неисправность / отклонение" },
    { id: "paused", label: "Операция приостановлена", hint: "Предупреждение, инцидент и уведомление специалисту" },
    { id: "confirmed", label: "Проверка специалиста", hint: "Инцидент подтверждён; возобновление только вручную" },
    { id: "resumed", label: "Возобновлено", hint: "Подтверждение ответственного получено" },
  ];
  const activeIndex = Math.max(0, steps.findIndex((s) => s.id === stepState));
  const incidents = health?.incidents || [];
  const openIncident = incident || incidents.find((i) => !["closed", "rejected"].includes(i.verification_status));

  return (
    <div className="pf-safety">
      <Notice tone="warn">
        Демонстрационный защитный механизм: только синтетические записи и программная симуляция. KARDON не отключает двигатели, не подаёт аварийные команды и не вмешивается в реальные системы управления; физические аварийные процедуры относятся к системам безопасности производителя.
      </Notice>
      <div className="pf-panel">
        <div className="pf-panel-head">
          <div><h2>Сценарий: обнаружение неисправности и безопасная пауза</h2><p className="pf-muted">Учебное оборудование: <b>{equipment.name}</b> · ответственный: {equipment.responsible || "не назначен"}</p></div>
          <StatePill state={equipment.health_state || "insufficient_data"} label={equipment.health_label || STATE_LABELS[equipment.health_state || "insufficient_data"]} />
        </div>
        <div className="pf-state-flow" aria-label="Переходы состояний демонстрационной операции">
          {steps.map((step, index) => (
            <div key={step.id} className={`pf-flow-step${index === activeIndex ? " is-active" : ""}${index < activeIndex ? " is-done" : ""}`}>
              <span className="mono">{String(index + 1).padStart(2, "0")}</span>
              <b>{step.label}</b>
              <small>{step.hint}</small>
            </div>
          ))}
        </div>
        {error ? <Notice tone="error" onClose={() => setError("")}>{error}</Notice> : null}
        {notice ? <Notice tone="ok" onClose={() => setNotice("")}>{notice}</Notice> : null}
        <div className="pf-actions">
          <button type="button" className="pf-btn is-primary" disabled={busy !== "" || operation?.state === "running"} onClick={() => void act("start")}>{busy === "start" ? "Запуск…" : "1. Запустить учебную операцию"}</button>
          <button type="button" className="pf-btn" disabled={busy !== "" || !operation || operation.state !== "running"} onClick={() => void act("fault")}>{busy === "fault" ? "Вносим запись…" : "2. Внести учебную неисправность"}</button>
          <button type="button" className="pf-btn is-ghost" disabled={busy !== ""} onClick={() => void act("reset")}>{busy === "reset" ? "Сброс…" : "Сбросить учебный сценарий"}</button>
        </div>
        {operation ? (
          <div className="pf-safety-status">
            <div><span>Состояние учебной операции</span><b>{operation.state === "running" ? "Выполняется" : operation.state === "awaiting_confirmation" ? "Приостановлена — требуется подтверждение" : operation.state}</b></div>
            <div><span>Причина</span><b>{operation.reason || "—"}</b></div>
            <div><span>Подтверждение</span><b>{operation.confirmed_by ? `${operation.confirmed_by} · ${fmtDate(operation.confirmed_at)}` : "ещё не подтверждено"}</b></div>
          </div>
        ) : null}
        {operation?.state === "awaiting_confirmation" ? (
          <div className="pf-confirm-card">
            <h3>Возобновление требует подтверждения ответственного специалиста</h3>
            <FieldLabel label="Ответственный специалист (ФИО / роль)"><input value={confirmedBy} onChange={(e) => setConfirmedBy(e.target.value)} placeholder="Кто проверил оборудование" /></FieldLabel>
            <FieldLabel label="Заключение"><input value={conclusion} onChange={(e) => setConclusion(e.target.value)} /></FieldLabel>
            <label className="pf-check"><input type="checkbox" checked={confirmChecked} onChange={(e) => setConfirmChecked(e.target.checked)} /><span>Я подтверждаю, что это учебная демонстрация; проверка зафиксирована, возобновление учебной операции разрешено.</span></label>
            <button type="button" className="pf-btn is-primary" disabled={busy !== "" || !confirmChecked || !confirmedBy.trim()} onClick={() => void act("resume")}>{busy === "resume" ? "Подтверждаем…" : "3. Подтвердить и возобновить учебную операцию"}</button>
          </div>
        ) : null}
        {openIncident ? (
          <div className="pf-incident-card">
            <div className="pf-panel-head"><h3>Карточка технического инцидента</h3><span className="pf-kind is-assumption">{openIncident.verification_status === "reported" ? "ожидает проверки" : openIncident.verification_status === "confirmed" ? "подтверждён" : openIncident.verification_status}</span></div>
            <dl className="pf-dl">
              <div><dt>Оборудование</dt><dd>{equipment.name}</dd></div>
              <div><dt>Дата</dt><dd>{fmtDate(openIncident.date)}</dd></div>
              <div><dt>Источник</dt><dd>{openIncident.source}</dd></div>
              <div><dt>Описание</dt><dd>{openIncident.description}</dd></div>
              <div><dt>Ответственный</dt><dd>{openIncident.responsible || "не назначен"}</dd></div>
              <div><dt>Заключение</dt><dd>{openIncident.conclusion || "будет внесено после проверки"}</dd></div>
            </dl>
          </div>
        ) : null}
        {operation?.log?.length ? (
          <details className="pf-details"><summary>Журнал учебной операции ({operation.log.length})</summary><ul className="pf-list">{operation.log.slice().reverse().map((entry, index) => <li key={index}><span className="pf-dot" /><b>{entry.state}</b><small>{fmtDate(entry.at)} · {entry.actor} · {entry.reason}</small></li>)}</ul></details>
        ) : null}
        {health ? <p className="pf-muted pf-small">{health.method_note}</p> : null}
      </div>
    </div>
  );
}

export function EquipmentSection({ ctx }: { ctx: PlatformCtx }) {
  const [selectedId, setSelectedId] = useState(ctx.item || "");
  const [activeTab, setActiveTab] = useState(ctx.tab === "safety" ? "safety" : "equipment");
  const [filter, setFilter] = useState("");
  const [category, setCategory] = useState("");
  const [showForm, setShowForm] = useState(false);
  const [showMaintenance, setShowMaintenance] = useState(false);
  const [busy, setBusy] = useState("");
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [form, setForm] = useState({ name: "", category: "other", manufacturer: "", model: "", serial: "", inventory_no: "", acquired_at: "", responsible: "", location: "", notes: "" });
  const [maintenance, setMaintenance] = useState({ date: new Date().toISOString().slice(0, 10), kind: "maintenance", description: "", cost: "0", hours: "1", responsible: "" });
  const listLoad = useLoad<{ items: EquipmentListItem[]; categories: Record<string, string>; states: Record<string, string> }>(() => pl.equipment(ctx.enterpriseId, category), [ctx.enterpriseId, category, ctx.version]);
  const list = listLoad.data?.items || [];
  const effectiveId = selectedId || list[0]?.id || "";
  useEffect(() => { if (!selectedId && list[0]?.id) setSelectedId(list[0].id); }, [list, selectedId]);
  const detailLoad = useLoad<Equipment & { timeline?: ContextEvent[] }>(() => effectiveId ? pl.equipmentDetail(effectiveId) : Promise.resolve({} as Equipment & { timeline?: ContextEvent[] }), [effectiveId, ctx.version]);
  const detail = detailLoad.data && detailLoad.data.id ? detailLoad.data : null;
  const safetyEquipment = list.find((item) => item.id === (list.find((x) => x.category === "agri_drone")?.id || effectiveId)) || list[0];
  const reloadAll = () => { listLoad.reload(); detailLoad.reload(); ctx.bump(); if (activeTab === "safety") listLoad.reload(); };

  useEffect(() => {
    if (ctx.item) setSelectedId(ctx.item);
    if (ctx.tab) setActiveTab(ctx.tab === "safety" ? "safety" : "equipment");
  }, [ctx.item, ctx.tab]);

  const filtered = useMemo(() => {
    const q = filter.trim().toLowerCase();
    return q ? list.filter((item) => `${item.name} ${item.manufacturer} ${item.model} ${item.inventory_no} ${item.responsible} ${item.location}`.toLowerCase().includes(q)) : list;
  }, [list, filter]);

  const create = async () => {
    if (!form.name.trim()) { setError("Укажите название оборудования."); return; }
    setBusy("create"); setError(""); setMessage("");
    try {
      const created = await pl.createEquipment(ctx.enterpriseId, { ...form, source: "manual" });
      setShowForm(false); setForm({ name: "", category: "other", manufacturer: "", model: "", serial: "", inventory_no: "", acquired_at: "", responsible: "", location: "", notes: "" });
      setMessage("Информационный паспорт оборудования создан.");
      listLoad.reload(); ctx.bump(); setSelectedId(created.id);
    } catch (exc) { setError(friendlyError(exc)); } finally { setBusy(""); }
  };

  const addMaintenance = async () => {
    if (!detail) return;
    setBusy("maint"); setError("");
    try {
      await pl.addMaintenance(detail.id, { ...maintenance, cost: Number(maintenance.cost) || 0, hours: Number(maintenance.hours) || 0 });
      setShowMaintenance(false); setMaintenance({ date: new Date().toISOString().slice(0, 10), kind: "maintenance", description: "", cost: "0", hours: "1", responsible: "" });
      setMessage("Запись обслуживания добавлена; состояние пересчитано."); reloadAll();
    } catch (exc) { setError(friendlyError(exc)); } finally { setBusy(""); }
  };

  const metricSeries = useMemo(() => {
    if (!detail?.metrics?.length) return [];
    const byMetric = new Map<string, Array<{ x: number; y: number; meta?: string }>>();
    for (const row of detail.metrics) {
      const arr = byMetric.get(row.metric) || [];
      arr.push({ x: new Date(row.recorded_at).getTime(), y: Number(row.value), meta: `${fmtDate(row.recorded_at)} · ${row.source || ""}` });
      byMetric.set(row.metric, arr);
    }
    const colors = ["pollen", "chlorophyll", "steel", "clay"] as const;
    return Array.from(byMetric.entries()).slice(0, 4).map(([metric, points], index) => ({ metric, points: points.sort((a, b) => a.x - b.x), color: colors[index % colors.length], label: metric }));
  }, [detail]);

  return (
    <div className="pf-view">
      <PageHeader
        meta="KARDON Health · информационные паспорта и техническое состояние"
        title="Оборудование"
        description="Единый формат для беспилотников, наземной техники, оборудования животноводства, птицеводства, систем кормления, датчиков и прочей техники. Только учёт, импортированные журналы и обслуживание — без управления физическими аппаратами."
        actions={
          <>
            <button type="button" className="pf-btn" onClick={() => setShowForm((v) => !v)}>+ Оборудование</button>
            <button type="button" className={`pf-btn${activeTab === "safety" ? " is-primary" : ""}`} onClick={() => setActiveTab("safety")}>Учебный инцидент</button>
          </>
        }
      />
      {message ? <Notice tone="ok" onClose={() => setMessage("")}>{message}</Notice> : null}
      {error ? <Notice tone="error" onClose={() => setError("")}>{error}</Notice> : null}
      {showForm ? (
        <section className="pf-panel">
          <div className="pf-panel-head"><h2>Новый информационный паспорт оборудования</h2><span className="pf-muted">Открытый формат также доступен для импорта JSON/CSV</span></div>
          <div className="pf-form-grid is-3">
            <FieldLabel label="Название *"><input value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} placeholder="Например, АгроДрон-2" /></FieldLabel>
            <FieldLabel label="Категория"><select value={form.category} onChange={(e) => setForm({ ...form, category: e.target.value })}>{Object.entries(CATEGORY_LABELS).map(([id, label]) => <option key={id} value={id}>{label}</option>)}</select></FieldLabel>
            <FieldLabel label="Производитель"><input value={form.manufacturer} onChange={(e) => setForm({ ...form, manufacturer: e.target.value })} /></FieldLabel>
            <FieldLabel label="Модель"><input value={form.model} onChange={(e) => setForm({ ...form, model: e.target.value })} /></FieldLabel>
            <FieldLabel label="Серийный номер"><input value={form.serial} onChange={(e) => setForm({ ...form, serial: e.target.value })} /></FieldLabel>
            <FieldLabel label="Инвентарный номер"><input value={form.inventory_no} onChange={(e) => setForm({ ...form, inventory_no: e.target.value })} /></FieldLabel>
            <FieldLabel label="Дата приобретения"><input type="date" value={form.acquired_at} onChange={(e) => setForm({ ...form, acquired_at: e.target.value })} /></FieldLabel>
            <FieldLabel label="Ответственный"><input value={form.responsible} onChange={(e) => setForm({ ...form, responsible: e.target.value })} /></FieldLabel>
            <FieldLabel label="Расположение"><input value={form.location} onChange={(e) => setForm({ ...form, location: e.target.value })} /></FieldLabel>
          </div>
          <FieldLabel label="Примечание"><input value={form.notes} onChange={(e) => setForm({ ...form, notes: e.target.value })} /></FieldLabel>
          <div className="pf-actions"><button type="button" className="pf-btn is-primary" disabled={busy === "create"} onClick={() => void create()}>{busy === "create" ? "Сохраняем…" : "Создать паспорт"}</button><button type="button" className="pf-btn is-ghost" onClick={() => setShowForm(false)}>Отмена</button></div>
        </section>
      ) : null}

      <div className="pf-tabs" role="tablist">
        <button type="button" role="tab" aria-selected={activeTab === "equipment"} className={activeTab === "equipment" ? "is-active" : ""} onClick={() => setActiveTab("equipment")}>Паспорта и KARDON Health</button>
        <button type="button" role="tab" aria-selected={activeTab === "safety"} className={activeTab === "safety" ? "is-active" : ""} onClick={() => setActiveTab("safety")}>Демонстрация защитного механизма</button>
      </div>

      {activeTab === "safety" ? (
        safetyEquipment ? <SafetyDemo equipment={safetyEquipment as Equipment} onChanged={() => { listLoad.reload(); detailLoad.reload(); ctx.bump(); }} /> : <Notice tone="info">Откройте демонстрационное хозяйство или добавьте оборудование, чтобы запустить учебный сценарий.</Notice>
      ) : (
        <div className="pf-split">
          <aside className="pf-side">
            <input className="pf-search" value={filter} onChange={(e) => setFilter(e.target.value)} placeholder="Поиск по паспортам…" aria-label="Поиск оборудования" />
            <select className="pf-select" value={category} onChange={(e) => setCategory(e.target.value)} aria-label="Категория оборудования">
              <option value="">Все категории</option>
              {Object.entries(CATEGORY_LABELS).map(([id, label]) => <option key={id} value={id}>{label}</option>)}
            </select>
            {listLoad.loading && !list.length ? <LoadingBlock label="Загружаем оборудование…" /> : null}
            <div className="pf-equipment-list">
              {filtered.map((item) => (
                <button key={item.id} type="button" className={`pf-equipment-row${item.id === effectiveId ? " is-active" : ""}`} onClick={() => setSelectedId(item.id)}>
                  <span className="pf-equipment-row-top"><b>{item.name}</b><StatePill state={String(item.health_state)} label={item.health_label} /></span>
                  <small>{CATEGORY_LABELS[item.category] || item.category_label}</small>
                  <small>{item.manufacturer || "—"} {item.model || ""} · {item.inventory_no || "без инв. №"}</small>
                </button>
              ))}
              {!listLoad.loading && !filtered.length ? <p className="pf-muted">Оборудование не найдено. Добавьте паспорт или откройте демо-хозяйство.</p> : null}
            </div>
          </aside>
          <div className="pf-main">
            {detailLoad.loading && !detail ? <LoadingBlock label="Открываем карточку оборудования…" /> : null}
            {detail && detail.health ? (
              <>
                <section className="pf-panel">
                  <div className="pf-panel-head">
                    <div><span className="pf-eyebrow mono">{CATEGORY_LABELS[detail.category] || detail.category}</span><h2>{detail.name}</h2><p className="pf-muted">{detail.manufacturer || "Производитель не указан"} · {detail.model || "модель не указана"} · {detail.location || "расположение не указано"}</p></div>
                    <div className="pf-actions">
                      <StatePill state={detail.health.state} label={detail.health.label} />
                      <a className="pf-btn is-small" href={pl.reportEquipmentUrl(detail.id)} target="_blank" rel="noreferrer">Карточка PDF</a>
                    </div>
                  </div>
                  <dl className="pf-dl is-3">
                    <div><dt>Инвентарный №</dt><dd>{detail.inventory_no || "—"}</dd></div>
                    <div><dt>Серийный №</dt><dd>{detail.serial || "—"}</dd></div>
                    <div><dt>Дата приобретения</dt><dd>{detail.acquired_at ? fmtDate(detail.acquired_at) : "—"}</dd></div>
                    <div><dt>Ответственный</dt><dd>{detail.responsible || "не назначен"}</dd></div>
                    <div><dt>Подразделение</dt><dd>{detail.department_name || "—"}</dd></div>
                    <div><dt>Источник записи</dt><dd>{detail.source || "—"}</dd></div>
                  </dl>
                  <div className="pf-health-box">
                    <h3>Состояние: {detail.health.label}</h3>
                    <ul className="pf-reasons">{detail.health.reasons.map((reason, index) => <li key={index}>{reason}</li>)}</ul>
                    <p className="pf-muted pf-small">{detail.health.method_note}</p>
                  </div>
                </section>

                <div className="pf-grid-2">
                  <section className="pf-panel">
                    <div className="pf-panel-head"><h2>Технические показатели</h2><span className="pf-muted">{detail.metrics?.length || 0} измерений</span></div>
                    {metricSeries.length ? (
                      <div className="pf-charts-stack">
                        {metricSeries.map((series) => (
                          <LineChart key={series.metric} title={series.label} subtitle={`Импортированные значения · ${series.points.length} точек`} series={[{ id: series.metric, name: series.label, color: series.color, points: series.points }]} formatX={(x) => fmtDate(new Date(x).toISOString())} height={210} name={`pf-metric-${series.metric}`} />
                        ))}
                      </div>
                    ) : <EmptyState icon="info" title="Нет импортированных измерений" text="Состояние «Недостаточно данных» честно отражает отсутствие измерений. Импортируйте журнал или добавьте показатель." />}
                    <details className="pf-details"><summary>Таблица измерений</summary><table className="pf-table"><thead><tr><th>Дата</th><th>Показатель</th><th>Значение</th><th>Источник</th></tr></thead><tbody>{(detail.metrics || []).slice(-20).reverse().map((row) => <tr key={row.id}><td>{fmtDate(row.recorded_at)}</td><td>{row.metric}</td><td>{row.value} {row.unit}</td><td>{row.source}</td></tr>)}</tbody></table></details>
                  </section>
                  <section className="pf-panel">
                    <div className="pf-panel-head"><h2>История состояния</h2><span className="pf-muted">Переходы фиксируются автоматически</span></div>
                    {detail.health.history?.length ? (
                      <ol className="pf-timeline">
                        {detail.health.history.map((entry) => (
                          <li key={entry.id}><span className={`pf-timeline-dot is-${entry.new_state}`} /><b>{STATE_LABELS[entry.new_state] || entry.new_state}</b><small>{fmtDate(entry.changed_at)} · {entry.reason || "—"} · источник: {entry.source}</small></li>
                        ))}
                      </ol>
                    ) : <p className="pf-muted">История появится после первого измерения или инцидента.</p>}
                    <h3>Инциденты</h3>
                    {(detail.health.incidents || []).length ? (
                      <ul className="pf-list">
                        {detail.health.incidents.map((inc) => (
                          <li key={inc.id}><span className={`pf-dot ${["closed", "rejected"].includes(inc.verification_status) ? "" : "is-warn"}`} /><b>{inc.title}</b><small>{fmtDate(inc.date)} · статус: {inc.verification_status} · ответственный: {inc.responsible || "—"}{inc.conclusion ? ` · ${inc.conclusion}` : ""}</small></li>
                        ))}
                      </ul>
                    ) : <p className="pf-muted">Зарегистрированных инцидентов нет.</p>}
                  </section>
                </div>

                <section className="pf-panel">
                  <div className="pf-panel-head"><h2>Обслуживание и регламентные работы</h2><button type="button" className="pf-btn is-small" onClick={() => setShowMaintenance((v) => !v)}>+ Запись обслуживания</button></div>
                  {showMaintenance ? (
                    <div className="pf-form-grid is-3">
                      <FieldLabel label="Дата"><input type="date" value={maintenance.date} onChange={(e) => setMaintenance({ ...maintenance, date: e.target.value })} /></FieldLabel>
                      <FieldLabel label="Вид"><select value={maintenance.kind} onChange={(e) => setMaintenance({ ...maintenance, kind: e.target.value })}><option value="maintenance">ТО</option><option value="repair">Ремонт</option><option value="inspection">Осмотр</option></select></FieldLabel>
                      <FieldLabel label="Стоимость, ₽"><input type="number" value={maintenance.cost} onChange={(e) => setMaintenance({ ...maintenance, cost: e.target.value })} /></FieldLabel>
                      <FieldLabel label="Часы"><input type="number" value={maintenance.hours} onChange={(e) => setMaintenance({ ...maintenance, hours: e.target.value })} /></FieldLabel>
                      <FieldLabel label="Ответственный"><input value={maintenance.responsible} onChange={(e) => setMaintenance({ ...maintenance, responsible: e.target.value })} placeholder={detail.responsible || "Ответственный"} /></FieldLabel>
                      <FieldLabel label="Описание"><input value={maintenance.description} onChange={(e) => setMaintenance({ ...maintenance, description: e.target.value })} placeholder="Что сделано" /></FieldLabel>
                    </div>
                  ) : null}
                  {showMaintenance ? <div className="pf-actions"><button type="button" className="pf-btn is-primary is-small" disabled={busy === "maint" || !maintenance.description.trim()} onClick={() => void addMaintenance()}>{busy === "maint" ? "Сохраняем…" : "Добавить"}</button><button type="button" className="pf-btn is-ghost is-small" onClick={() => setShowMaintenance(false)}>Отмена</button></div> : null}
                  {(detail.maintenance || []).length ? (
                    <table className="pf-table"><thead><tr><th>Дата</th><th>Вид</th><th>Описание</th><th className="is-num">Стоимость</th><th>Ответственный</th></tr></thead><tbody>{detail.maintenance?.map((row) => <tr key={row.id}><td>{fmtDate(row.date)}</td><td>{row.kind}</td><td>{row.description}</td><td className="is-num">{Number(row.cost || 0).toLocaleString("ru-RU")} ₽</td><td>{row.responsible || "—"}</td></tr>)}</tbody></table>
                  ) : <p className="pf-muted">Записей обслуживания нет. Добавьте плановое ТО или импортируйте историю.</p>}
                </section>

                <div className="pf-grid-2">
                  <section className="pf-panel">
                    <div className="pf-panel-head"><h2>Документы оборудования</h2></div>
                    {(detail.documents || []).length ? <ul className="pf-list">{detail.documents?.map((doc) => <li key={doc.id}><span className="pf-dot" /><b>{doc.title}</b><small>{doc.doc_date} · {doc.source}</small></li>)}</ul> : <p className="pf-muted">Документы не привязаны. Привяжите документ в разделе «Память → Документы».</p>}
                  </section>
                  <section className="pf-panel">
                    <div className="pf-panel-head"><h2>Знания о оборудовании</h2><button type="button" className="pf-link" onClick={() => ctx.go("memory", { tab: "entries" })}>Память предприятия</button></div>
                    {(detail.memory || []).length ? <ul className="pf-list">{detail.memory?.map((entry) => <li key={entry.id}><span className="pf-dot" /><b>{entry.title}</b><small>{entry.observed_at} · {entry.kind_label} · {entry.author}</small></li>)}</ul> : <p className="pf-muted">Записей памяти об этом оборудовании пока нет.</p>}
                  </section>
                </div>
                <ContextTimeline timeline={detail.timeline} ctx={ctx} title="Хронология оборудования" />
              </>
            ) : null}
          </div>
        </div>
      )}
    </div>
  );
}
