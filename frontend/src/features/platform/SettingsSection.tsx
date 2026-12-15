import { useEffect, useState } from "react";
import { friendlyError } from "../../lib/format";
import { pl, type BoxStatus, type PlantModelInfo } from "../../lib/platformApi";
import { Notice, PageHeader } from "../shared";
import { useLoad, type PlatformCtx } from "./common";
import { BoxOpsPanel, UsersPanel } from "./GenesisPanels";

type Tab = "enterprise" | "models" | "users" | "box" | "about";

export function BoxPanel({ ctx }: { ctx: PlatformCtx }) {
  const statusLoad = useLoad<BoxStatus>(() => pl.boxStatus(), [ctx.version]);
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const data = statusLoad.data;
  const backup = async () => {
    setBusy("backup"); setError(""); setNotice("");
    try {
      const res = await pl.boxBackup();
      setNotice(`Резервная копия создана: ${res.name} (${Math.round(res.bytes / 1024)} КБ).`); statusLoad.reload();
    } catch (exc) { setError(friendlyError(exc)); } finally { setBusy(""); }
  };
  useEffect(() => { const t = window.setInterval(() => statusLoad.reload(), 15000); return () => window.clearInterval(t); }, []);
  if (!data) return <div className="pf-panel">{error ? <Notice tone="error">{error}</Notice> : <p className="pf-muted">Проверяем сервисы KARDON BOX…</p>}</div>;
  return (
    <div className="pf-box-view">
      {error ? <Notice tone="error" onClose={() => setError("")}>{error}</Notice> : null}
      {notice ? <Notice tone="ok" onClose={() => setNotice("")}>{notice}</Notice> : null}
      <Notice tone="warn">{data.concept_note}</Notice>
      <div className="pf-box-hero">
        <div className="pf-box-device" aria-hidden="true">
          <span className="pf-box-led" />
          <b>KARDON BOX</b>
          <small className="mono">software edition · v{data.version}</small>
          <div className="pf-box-ports"><i /><i /><i /><i /></div>
          <em>Физический корпус — концепт. Сейчас это программная редакция на этом компьютере.</em>
        </div>
        <div className="pf-panel">
          <div className="pf-panel-head"><h2>Состояние сервисов</h2><span className="pf-kind is-confirmed_fact">{data.edition === "box" ? "BOX-режим" : "Desktop / это же ядро"}</span></div>
          <table className="pf-table"><thead><tr><th>Сервис</th><th>Состояние</th><th>Детали</th></tr></thead><tbody>{data.services.map((svc) => <tr key={svc.id}><td><b>{svc.label}</b></td><td><span className={`pf-kind ${svc.ok ? "is-confirmed_fact" : "is-assumption"}`}>{svc.ok ? "работает" : "недоступно"}</span></td><td>{svc.detail}</td></tr>)}</tbody></table>
          <div className="pf-actions"><button type="button" className="pf-btn is-primary" disabled={busy === "backup"} onClick={() => void backup()}>{busy === "backup" ? "Архивируем…" : "Создать резервную копию"}</button><button type="button" className="pf-btn" onClick={() => statusLoad.reload()}>Обновить статус</button></div>
        </div>
      </div>
      <figure className="pf-box-concept">
        <img src="/box-concept.svg" alt="Концепт аппаратной линейки KARDON BOX: Start, Pro, Enterprise. Физическое устройство не изготовлено." loading="lazy" />
        <figcaption>Концепт будущей аппаратной линейки. Физические устройства не изготовлены; сейчас доступна программная редакция BOX. Подробнее — docs/BOX_CONCEPT.md.</figcaption>
      </figure>
      <div className="pf-grid-2">
        <section className="pf-panel">
          <div className="pf-panel-head"><h2>Накопленные данные</h2><span className="pf-muted">{Math.round(data.storage.bytes / 1048576 * 10) / 10} МБ в каталоге данных</span></div>
          <div className="pf-mini-facts">
            <div><span>Предприятия</span><b>{data.counts.enterprises ?? 0}</b></div>
            <div><span>Поля</span><b>{data.counts.fields ?? 0}</b></div>
            <div><span>Оборудование</span><b>{data.counts.equipment ?? 0}</b></div>
            <div><span>Записи памяти</span><b>{data.counts.memory_entries ?? 0}</b></div>
            <div><span>Документы</span><b>{data.counts.documents ?? 0}</b></div>
            <div><span>Производственные записи</span><b>{data.counts.production_records ?? 0}</b></div>
          </div>
          <p className="pf-muted pf-small">База данных: {data.backend === "postgres" ? "PostgreSQL (корпоративный режим)" : "SQLite (локальный файл)"} · комплект моделей: {data.pack.components} компонентов ({Math.round(data.pack.bytes / 1048576 * 10) / 10} МБ).</p>
        </section>
        <section className="pf-panel">
          <div className="pf-panel-head"><h2>Резервные копии и запуск BOX</h2></div>
          {data.backups.length ? <ul className="pf-list">{data.backups.slice(0, 6).map((name) => <li key={name}><span className="pf-dot" /><b>{name}</b></li>)}</ul> : <p className="pf-muted">Резервных копий пока нет.</p>}
          <p className="pf-muted pf-small">KARDON BOX использует то же ядро, что и Desktop, и может работать без окна Tauri: локальный backend отдаёт веб-интерфейс по адресу компьютера. Запуск серверной редакции из исходников: <code>pwsh -File tools\start_box.ps1</code>; установленный sidecar также можно запустить с <code>KARDON_BOX=1</code>.</p>
        </section>
      </div>
    </div>
  );
}

export function SettingsSection({ ctx, initialTab }: { ctx: PlatformCtx; initialTab?: string }) {
  const [tab, setTab] = useState<Tab>(initialTab === "box" || ctx.section === "box" ? "box" : initialTab === "models" ? "models" : initialTab === "users" ? "users" : initialTab === "about" ? "about" : "enterprise");
  useEffect(() => { if (ctx.section === "box") setTab("box"); else if (initialTab === "models" || initialTab === "users" || initialTab === "about" || initialTab === "enterprise" || initialTab === "box") setTab(initialTab); }, [initialTab, ctx.section]);
  const [form, setForm] = useState({ name: "", region: "", description: "", profile: "mixed" });
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const modelsLoad = useLoad<PlantModelInfo>(() => pl.plantModel(), [ctx.version]);
  const model = modelsLoad.data;

  const create = async () => {
    if (!form.name.trim()) { setError("Укажите название хозяйства."); return; }
    setBusy("create"); setError("");
    try { const created = await pl.createEnterprise(form); setForm({ name: "", region: "", description: "", profile: "mixed" }); await ctx.reloadBoot(); ctx.setEnterpriseId(created.id); setNotice(`Хозяйство «${created.name}» создано и выбрано текущим.`); }
    catch (exc) { setError(friendlyError(exc)); } finally { setBusy(""); }
  };
  const resetDemo = async () => {
    setBusy("reset"); setError(""); setNotice("");
    try { await pl.resetDemo(); await ctx.reloadBoot(); setNotice("Демонстрационное хозяйство сброшено и восстановлено из встроенных материалов."); ctx.bump(); }
    catch (exc) { setError(friendlyError(exc)); } finally { setBusy(""); }
  };
  const selectModel = async (id: string) => {
    setBusy("model"); setError("");
    try { await pl.selectPlantModel(id); setNotice(`Активная модель диагностики растений: ${id}.`); modelsLoad.reload(); }
    catch (exc) { setError(friendlyError(exc)); } finally { setBusy(""); }
  };

  return (
    <div className="pf-view">
      <PageHeader meta="Настройки · отдельно от рабочих разделов" title="Настройки" description="Хозяйства, локальные модели растений, KARDON BOX и сведения о системе." />
      {error ? <Notice tone="error" onClose={() => setError("")}>{error}</Notice> : null}
      {notice ? <Notice tone="ok" onClose={() => setNotice("")}>{notice}</Notice> : null}
      <div className="pf-tabs" role="tablist" aria-label="Настройки">
        <button type="button" role="tab" aria-selected={tab === "enterprise"} className={tab === "enterprise" ? "is-active" : ""} onClick={() => setTab("enterprise")}>Хозяйства</button>
        <button type="button" role="tab" aria-selected={tab === "models"} className={tab === "models" ? "is-active" : ""} onClick={() => setTab("models")}>Модели растений</button>
        <button type="button" role="tab" aria-selected={tab === "users"} className={tab === "users" ? "is-active" : ""} onClick={() => setTab("users")}>Пользователи</button>
        <button type="button" role="tab" aria-selected={tab === "box"} className={tab === "box" ? "is-active" : ""} onClick={() => setTab("box")}>KARDON BOX</button>
        <button type="button" role="tab" aria-selected={tab === "about"} className={tab === "about" ? "is-active" : ""} onClick={() => setTab("about")}>О системе</button>
      </div>
      {tab === "enterprise" ? (
        <div className="pf-grid-2">
          <section className="pf-panel">
            <div className="pf-panel-head"><h2>Хозяйства</h2><span className="pf-muted">SQLite по умолчанию; PostgreSQL — в «Интеграциях»</span></div>
            <div className="pf-memory-list">
              {ctx.enterprises.map((ent) => (
                <button key={ent.id} type="button" className={`pf-memory-entry${ent.id === ctx.enterpriseId ? " is-active" : ""}`} onClick={() => { ctx.setEnterpriseId(ent.id); ctx.go("farm"); }}>
                  <b>{ent.name}</b><small>{ent.is_demo ? "учебное демонстрационное хозяйство" : ent.region || "рабочее предприятие"}</small>
                  <p>{ent.description || "—"}</p>
                </button>
              ))}
            </div>
          </section>
          <section className="pf-panel">
            <div className="pf-panel-head"><h2>Создать хозяйство</h2></div>
            <div className="pf-form-grid">
              <label className="pf-field"><span>Название</span><input value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} placeholder="Название предприятия" /></label>
              <label className="pf-field"><span>Регион</span><input value={form.region} onChange={(e) => setForm({ ...form, region: e.target.value })} /></label>
              <label className="pf-field"><span>Профиль</span><select value={form.profile} onChange={(e) => setForm({ ...form, profile: e.target.value })}><option value="mixed">Смешанное хозяйство</option><option value="crop">Растениеводческое</option><option value="livestock">Животноводческое</option><option value="poultry">Птицеводческое</option><option value="education">Научно-образовательное</option></select></label>
            </div>
            <label className="pf-field"><span>Описание</span><input value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} /></label>
            <div className="pf-actions"><button type="button" className="pf-btn is-primary" disabled={busy === "create"} onClick={() => void create()}>{busy === "create" ? "Создаём…" : "Создать хозяйство"}</button></div>
            <hr className="pf-hr" />
            <h3>Демонстрационное хозяйство</h3>
            <p className="pf-muted">Учебное хозяйство KARDON создаётся из встроенных материалов (поля, оборудование, документы, память, показатели). Сброс затрагивает только демо-хозяйство.</p>
            <div className="pf-actions"><button type="button" className="pf-btn" disabled={busy === "reset"} onClick={() => void resetDemo()}>{busy === "reset" ? "Готовим…" : "Сбросить и восстановить демо-хозяйство"}</button></div>
          </section>
        </div>
      ) : null}
      {tab === "models" ? (
        <section className="pf-panel">
          <div className="pf-panel-head"><h2>Локальная диагностика растений</h2><span className="pf-muted">Только нужные продукту модели; тяжёлые универсальные детекторы исключены из поставки</span></div>
          {model ? (
            <>
              <p className="pf-muted">Активная модель: <b className="mono">{model.active}</b> · {model.metrics.dataset ? String(model.metrics.dataset) : ""} · accuracy {typeof model.metrics.test_accuracy === "number" ? `${(Number(model.metrics.test_accuracy) * 100).toFixed(1)}%` : "—"} · macro-F1 {typeof model.metrics.test_macro_f1 === "number" ? `${(Number(model.metrics.test_macro_f1) * 100).toFixed(1)}%` : "—"}</p>
              <table className="pf-table"><thead><tr><th>Модель</th><th>Классов</th><th>Размер</th><th>Назначение</th><th /></tr></thead><tbody>{model.models.map((m) => <tr key={m.id}><td className="mono">{m.id}</td><td>{m.classes}</td><td>{m.size_mb} МБ</td><td>{m.id.includes("plantdoc") ? "Полевая диагностика (PlantDoc Clean)" : "Лабораторная альтернатива (PlantVillage Clean)"}</td><td><button type="button" className="pf-btn is-small" disabled={busy !== "" || m.id === model.active} onClick={() => void selectModel(m.id)}>{m.id === model.active ? "активна" : "Выбрать"}</button></td></tr>)}</tbody></table>
              <p className="pf-muted pf-small">Уверенность модели — предположение, не диагноз. PlantVillage — только лабораторные условия; PlantDoc — черновой полевой помощник, проверка специалистом обязательна. Модели не переобучались в этой версии.</p>
            </>
          ) : <p className="pf-muted">Загружаем сведения о моделях…</p>}
        </section>
      ) : null}
      {tab === "users" ? <UsersPanel ctx={ctx} /> : null}
      {tab === "box" ? <><BoxPanel ctx={ctx} /><BoxOpsPanel ctx={ctx} /></> : null}
      {tab === "about" ? (
        <section className="pf-panel">
          <h2>KARDON 3.0 — открытая локальная операционная платформа для сельскохозяйственного предприятия</h2>
          <p>Одна система — всё хозяйство: единая модель предприятия (подразделения, поля, земельные участки, оборудование, производственные записи, наблюдения, документы, память) и локальные инструменты анализа растений и OCR.</p>
          <ul className="pf-reasons">
            <li>Desktop-редакция работает автономно на SQLite; KARDON BOX — та же платформа без обязательной оболочки Tauri.</li>
            <li>Корпоративный режим PostgreSQL и обмен с 1С доступны в разделе «Интеграции».</li>
            <li>Анализ одиночных изображений — гражданский, без управления БПЛА и трекинга людей/транспорта.</li>
            <li>Демонстрационное хозяйство и все синтетические показатели явно помечены.</li>
          </ul>
          <p className="pf-muted pf-small">Полная документация: README, docs/ARCHITECTURE.md, docs/FORMATS.md, docs/BOX.md, docs/DEFENSE_GUIDE.md.</p>
        </section>
      ) : null}
    </div>
  );
}
