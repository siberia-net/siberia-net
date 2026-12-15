import { useEffect, useState } from "react";
import { friendlyError, formatDate } from "../../lib/format";
import { pl } from "../../lib/platformApi";
import { Notice, PageHeader } from "../shared";
import { FieldLabel, useLoad, type PlatformCtx } from "./common";
import { AdaptersPanel, OneCProfilesPanel } from "./GenesisPanels";

type Tab = "postgres" | "1c" | "format" | "profiles" | "adapters";

export function IntegrationsSection({ ctx }: { ctx: PlatformCtx }) {
  const initial: Tab = ctx.tab === "1c" ? "1c" : ctx.tab === "format" ? "format" : ctx.tab === "profiles" ? "profiles" : ctx.tab === "adapters" ? "adapters" : "postgres";
  const [tab, setTab] = useState<Tab>(initial);
  useEffect(() => { if (["1c", "format", "postgres", "profiles", "adapters"].includes(ctx.tab)) setTab(ctx.tab as Tab); }, [ctx.tab]);
  return (
    <div className="pf-view">
      <PageHeader
        meta="Интеграции · корпоративное хранение и обмен хозяйственными данными"
        title="Интеграции"
        description="PostgreSQL — дополнительный корпоративный режим хранения платформенных данных. 1С — документированный обмен справочниками, записями, расходами, документами и обслуживанием через учебный стенд или настроенный OData. Открытые форматы KARDON доступны для экспорта."
      />
      <div className="pf-tabs" role="tablist" aria-label="Интеграции">
        <button type="button" role="tab" aria-selected={tab === "postgres"} className={tab === "postgres" ? "is-active" : ""} onClick={() => setTab("postgres")}>PostgreSQL</button>
        <button type="button" role="tab" aria-selected={tab === "1c"} className={tab === "1c" ? "is-active" : ""} onClick={() => setTab("1c")}>1С и обмен</button>
        <button type="button" role="tab" aria-selected={tab === "profiles"} className={tab === "profiles" ? "is-active" : ""} onClick={() => setTab("profiles")}>Профили 1С</button>
        <button type="button" role="tab" aria-selected={tab === "adapters"} className={tab === "adapters" ? "is-active" : ""} onClick={() => setTab("adapters")}>Адаптеры</button>
        <button type="button" role="tab" aria-selected={tab === "format"} className={tab === "format" ? "is-active" : ""} onClick={() => setTab("format")}>Открытые форматы</button>
      </div>
      {tab === "postgres" ? <PostgresPanel ctx={ctx} /> : null}
      {tab === "1c" ? <OneCPanel ctx={ctx} /> : null}
      {tab === "profiles" ? <OneCProfilesPanel ctx={ctx} /> : null}
      {tab === "adapters" ? <AdaptersPanel ctx={ctx} /> : null}
      {tab === "format" ? <FormatPanel ctx={ctx} /> : null}
    </div>
  );
}

function PostgresPanel({ ctx }: { ctx: PlatformCtx }) {
  const statusLoad = useLoad(() => pl.pgStatus(), [ctx.version]);
  const [form, setForm] = useState({ host: "127.0.0.1", port: "5432", dbname: "kardon", user: "kardon", password: "", sslmode: "" });
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const status = statusLoad.data;

  useEffect(() => {
    if (status) setForm((prev) => ({ ...prev, host: status.host || prev.host, port: String(status.port || 5432), dbname: status.dbname || prev.dbname, user: status.user || prev.user, sslmode: status.sslmode || "" }));
  }, [status?.host, status?.port, status?.dbname, status?.user, status?.sslmode]);

  const act = async (kind: "test" | "save" | "sqlite" | "migrate" | "backup") => {
    setBusy(kind); setError(""); setNotice("");
    try {
      if (kind === "test") {
        const res = await pl.pgTest({ ...form, port: Number(form.port) || 5432 });
        if (res.ok) setNotice(`Подключение успешно: ${res.detail || res.version || "PostgreSQL доступен"}.`); else setError(res.error || "PostgreSQL недоступен.");
      } else if (kind === "save") {
        const res = await pl.pgSave({ ...form, port: Number(form.port) || 5432, activate: true });
        setNotice(`Параметры сохранены (пароль зашифрован), активный режим: ${res.mode}. Данные платформы теперь читаются из PostgreSQL.`);
        statusLoad.reload(); ctx.reloadBoot();
      } else if (kind === "sqlite") {
        await pl.pgSwitch("sqlite");
        setNotice("Активный режим переключён на SQLite (автономная desktop-редакция). Данные PostgreSQL сохранены.");
        statusLoad.reload(); ctx.reloadBoot();
      } else if (kind === "migrate") {
        const res = await pl.pgMigrate();
        setNotice(`Перенос SQLite → PostgreSQL выполнен аддитивно: ${res.total} строк в ${Object.keys(res.tables || {}).length} таблицах. ${res.note || ""}`);
      } else {
        const res = await pl.pgBackup();
        setNotice(`Резервная копия платформы создана: ${res.name} (${Math.round(Number(res.bytes || 0) / 1024)} КБ)`);
      }
    } catch (exc) { setError(friendlyError(exc)); } finally { setBusy(""); }
  };

  return (
    <>
      {error ? <Notice tone="error" onClose={() => setError("")}>{error}</Notice> : null}
      {notice ? <Notice tone="ok" onClose={() => setNotice("")}>{notice}</Notice> : null}
      <div className="pf-grid-2">
        <section className="pf-panel">
          <div className="pf-panel-head"><h2>Режим хранения платформы</h2><span className={`pf-kind ${status?.mode === "postgres" ? "is-confirmed_fact" : "is-observation"}`}>{status?.mode === "postgres" ? "PostgreSQL активен" : "SQLite активен"}</span></div>
          <p className="pf-muted">{status?.note || "SQLite используется по умолчанию; PostgreSQL не требуется обычному пользователю."}</p>
          <dl className="pf-dl">
            <div><dt>Драйвер psycopg</dt><dd>{status?.psycopg_installed ? "установлен" : "не установлен"}</dd></div>
            <div><dt>Параметры PostgreSQL</dt><dd>{status?.configured ? `${status.host}:${status.port}/${status.dbname} · пользователь ${status.user} · пароль ${status.password_set ? "сохранён (зашифрован)" : "не задан"}` : "ещё не настроены"}</dd></div>
            <div><dt>Резервное копирование</dt><dd>JSON-архив платформенных таблиц в каталог backups</dd></div>
          </dl>
          <div className="pf-actions">
            <button type="button" className="pf-btn" disabled={busy !== "" || status?.mode === "sqlite"} onClick={() => void act("sqlite")}>Вернуться на SQLite</button>
            <button type="button" className="pf-btn" disabled={busy !== "" || !status?.configured} onClick={() => void act("migrate")}>Перенести данные SQLite → PostgreSQL</button>
            <button type="button" className="pf-btn is-ghost" disabled={busy !== ""} onClick={() => void act("backup")}>Резервная копия платформы</button>
          </div>
          <p className="pf-muted pf-small">Перенос выполняется вручную и аддитивно; автоматической двусторонней синхронизации нет. При недоступности PostgreSQL платформа сообщает об ошибке и не удаляет данные.</p>
        </section>
        <section className="pf-panel">
          <div className="pf-panel-head"><h2>Параметры подключения PostgreSQL</h2><span className="pf-muted">Для корпоративной редакции</span></div>
          <div className="pf-form-grid">
            <FieldLabel label="Хост"><input value={form.host} onChange={(e) => setForm({ ...form, host: e.target.value })} /></FieldLabel>
            <FieldLabel label="Порт"><input value={form.port} onChange={(e) => setForm({ ...form, port: e.target.value })} /></FieldLabel>
            <FieldLabel label="База данных"><input value={form.dbname} onChange={(e) => setForm({ ...form, dbname: e.target.value })} /></FieldLabel>
            <FieldLabel label="Пользователь"><input value={form.user} onChange={(e) => setForm({ ...form, user: e.target.value })} /></FieldLabel>
            <FieldLabel label="Пароль (не отображается после сохранения)"><input type="password" value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} placeholder="Введите пароль" /></FieldLabel>
            <FieldLabel label="SSL mode"><input value={form.sslmode} onChange={(e) => setForm({ ...form, sslmode: e.target.value })} placeholder="prefer / require / disable" /></FieldLabel>
          </div>
          <div className="pf-actions">
            <button type="button" className="pf-btn" disabled={busy !== ""} onClick={() => void act("test")}>{busy === "test" ? "Проверяем…" : "Проверить подключение"}</button>
            <button type="button" className="pf-btn is-primary" disabled={busy !== ""} onClick={() => void act("save")}>{busy === "save" ? "Сохраняем…" : "Сохранить и использовать PostgreSQL"}</button>
          </div>
          <p className="pf-muted pf-small">Пароль хранится в зашифрованном виде локальным ключом; API не возвращает его. Обычному пользователю PostgreSQL не требуется.</p>
        </section>
      </div>
    </>
  );
}

function OneCPanel({ ctx }: { ctx: PlatformCtx }) {
  const statusLoad = useLoad(() => pl.oneCStatus(ctx.enterpriseId), [ctx.enterpriseId, ctx.version]);
  const journalLoad = useLoad(() => pl.journal(ctx.enterpriseId), [ctx.enterpriseId, ctx.version]);
  const [config, setConfig] = useState({ mode: "stand", base_url: "", username: "", password: "", timeout: "12", enabled: true });
  const [entity, setEntity] = useState("equipment");
  const [format, setFormat] = useState("json");
  const [exportPreview, setExportPreview] = useState<any>(null);
  const [importPreview, setImportPreview] = useState<any>(null);
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const status = statusLoad.data;

  useEffect(() => {
    if (status) setConfig((prev) => ({ ...prev, mode: status.mode || "stand", base_url: status.base_url || "", username: status.username || "", timeout: String(status.timeout || 12), enabled: Boolean(status.enabled) }));
  }, [status?.mode, status?.base_url, status?.username, status?.timeout, status?.enabled]);

  const refresh = () => { statusLoad.reload(); journalLoad.reload(); ctx.bump(); };
  const act = async (kind: string) => {
    setBusy(kind); setError(""); setNotice("");
    try {
      if (kind === "save") {
        await pl.oneCConfig({ ...config, timeout: Number(config.timeout) || 12, enterprise_id: ctx.enterpriseId });
        setNotice("Настройки 1С сохранены (пароль зашифрован)."); refresh();
      } else if (kind === "test") {
        const res = await pl.oneCTest(ctx.enterpriseId);
        if (res.ok) setNotice(res.detail); else setError(res.detail);
      } else if (kind === "seed") {
        const res = await pl.oneCStandSeed(ctx.enterpriseId);
        setNotice(`${res.note} Записей: ${res.rows}.`); refresh();
      } else if (kind === "export-preview") {
        const res = await pl.oneCExport(ctx.enterpriseId, entity, format, false);
        setExportPreview(res); setNotice(`Предпросмотр выгрузки «${entity}»: ${res.rows_total} строк. Подтвердите выгрузку вручную.`);
      } else if (kind === "export-confirm") {
        const res = await pl.oneCExport(ctx.enterpriseId, entity, format, true);
        if (res.ok) { setNotice(res.note || `Выгружено строк: ${res.rows}.`); setExportPreview(null); } else setError(res.error || "Ошибка выгрузки в 1С.");
        refresh();
      } else if (kind === "import-preview") {
        const res = await pl.oneCImportPreview(ctx.enterpriseId, entity);
        setImportPreview(res); setNotice(`Предпросмотр импорта «${entity}»: новых ${res.new}, дублей ${res.duplicates}. Импорт выполняется только после подтверждения.`);
      } else if (kind === "import-confirm") {
        if (!importPreview?.preview_id) return;
        const res = await pl.oneCImportConfirm(ctx.enterpriseId, importPreview.preview_id);
        setNotice(res.message || "Импорт подтверждён."); setImportPreview(null); refresh();
      }
    } catch (exc) { setError(friendlyError(exc)); } finally { setBusy(""); }
  };

  const entities = Object.entries((status?.entities || {}) as Record<string, { label: string }>);
  const journal = journalLoad.data?.items || [];

  return (
    <>
      {error ? <Notice tone="error" onClose={() => setError("")}>{error}</Notice> : null}
      {notice ? <Notice tone="ok" onClose={() => setNotice("")}>{notice}</Notice> : null}
      <Notice tone="warn">
        {status?.mode === "odata" ? "Режим OData использует указанные вами реквизиты внешней 1С; подключение к неизвестным системам не выполняется без настроенного адреса." : "Активен учебный стенд 1С — локальная имитация для проверки обмена. Это не реальная 1С и не внедрение на предприятии."}
      </Notice>
      <div className="pf-grid-2">
        <section className="pf-panel">
          <div className="pf-panel-head"><h2>Настройка подключения 1С</h2><span className="pf-kind is-observation">{status?.mode === "odata" ? "OData" : "учебный стенд"}</span></div>
          <div className="pf-form-grid is-3">
            <FieldLabel label="Режим"><select value={config.mode} onChange={(e) => setConfig({ ...config, mode: e.target.value })}><option value="stand">Учебный стенд (имитация)</option><option value="odata">OData 1С (по реквизитам)</option></select></FieldLabel>
            <FieldLabel label="Базовый URL OData"><input value={config.base_url} onChange={(e) => setConfig({ ...config, base_url: e.target.value })} placeholder="http://host/base" disabled={config.mode === "stand"} /></FieldLabel>
            <FieldLabel label="Пользователь"><input value={config.username} onChange={(e) => setConfig({ ...config, username: e.target.value })} /></FieldLabel>
            <FieldLabel label="Пароль"><input type="password" value={config.password} onChange={(e) => setConfig({ ...config, password: e.target.value })} placeholder={status?.password_set ? "сохранён" : "не задан"} /></FieldLabel>
            <FieldLabel label="Таймаут, с"><input value={config.timeout} onChange={(e) => setConfig({ ...config, timeout: e.target.value })} /></FieldLabel>
            <label className="pf-check pf-align-end"><input type="checkbox" checked={config.enabled} onChange={(e) => setConfig({ ...config, enabled: e.target.checked })} /><span>Интеграция включена</span></label>
          </div>
          <div className="pf-actions">
            <button type="button" className="pf-btn is-primary" disabled={busy !== ""} onClick={() => void act("save")}>{busy === "save" ? "Сохраняем…" : "Сохранить настройки"}</button>
            <button type="button" className="pf-btn" disabled={busy !== ""} onClick={() => void act("test")}>{busy === "test" ? "Проверяем…" : "Проверить доступность"}</button>
            <button type="button" className="pf-btn is-ghost" disabled={busy !== ""} onClick={() => void act("seed")}>{busy === "seed" ? "Заполняем…" : "Заполнить учебный стенд 1С"}</button>
          </div>
          <p className="pf-muted pf-small">Сущности: справочник оборудования, производственные записи, расходы, документы, обслуживание, справочники хозяйства. Формат OData: /odata/standard.odata/&lt;Entity&gt;?$format=json.</p>
        </section>
        <section className="pf-panel">
          <div className="pf-panel-head"><h2>Обмен данными</h2><span className="pf-muted">Предпросмотр → ручное подтверждение</span></div>
          <div className="pf-form-grid is-3">
            <FieldLabel label="Сущность"><select value={entity} onChange={(e) => { setEntity(e.target.value); setExportPreview(null); setImportPreview(null); }}>{entities.length ? entities.map(([id, meta]) => <option key={id} value={id}>{meta.label}</option>) : <option value="equipment">Справочник оборудования</option>}</select></FieldLabel>
            <FieldLabel label="Формат файла"><select value={format} onChange={(e) => setFormat(e.target.value)}><option value="json">JSON</option><option value="xml">XML</option><option value="csv">CSV</option></select></FieldLabel>
          </div>
          <div className="pf-actions">
            <button type="button" className="pf-btn" disabled={busy !== ""} onClick={() => void act("export-preview")}>Предпросмотр выгрузки</button>
            <button type="button" className="pf-btn is-primary" disabled={busy !== "" || !exportPreview} onClick={() => void act("export-confirm")}>Подтвердить выгрузку</button>
          </div>
          {exportPreview ? (
            <details className="pf-details" open><summary>Выгрузка: {exportPreview.rows_total} строк · {exportPreview.format} · режим {exportPreview.mode} · hash {String(exportPreview.hash || "").slice(0, 12)}…</summary><pre className="pf-ocr-text">{String(exportPreview.content || "").slice(0, 1800)}</pre></details>
          ) : null}
          <hr className="pf-hr" />
          <div className="pf-actions">
            <button type="button" className="pf-btn" disabled={busy !== ""} onClick={() => void act("import-preview")}>Предпросмотр импорта из 1С</button>
            <button type="button" className="pf-btn is-primary" disabled={busy !== "" || !importPreview} onClick={() => void act("import-confirm")}>Подтвердить импорт</button>
          </div>
          {importPreview ? (
            <div className="pf-import-preview">
              <p className="pf-muted pf-small">{importPreview.note} {importPreview.stand_warning}</p>
              <table className="pf-table"><thead><tr><th>Внешний ID</th><th>Наименование</th><th>Статус</th></tr></thead><tbody>{(importPreview.rows || []).map((row: any, index: number) => <tr key={index}><td>{String(row.normalized?.external_id || "—")}</td><td>{String(row.normalized?.name || row.normalized?.title || "—")}</td><td><span className={`pf-kind ${row.status === "duplicate" ? "is-assumption" : "is-confirmed_fact"}`}>{row.status === "duplicate" ? "дубль — будет пропущен" : "новая запись"}</span></td></tr>)}</tbody></table>
            </div>
          ) : null}
        </section>
      </div>
      <section className="pf-panel">
        <div className="pf-panel-head"><h2>Журнал обмена</h2><span className="pf-muted">{journal.length} записей · учебный стенд: {Object.entries(status?.stand_counts || {}).map(([k, v]) => `${k}: ${v}`).join(", ") || "пуст"}</span></div>
        {journal.length ? (
          <table className="pf-table"><thead><tr><th>Время</th><th>Направление</th><th>Сущность</th><th>Режим</th><th>Статус</th><th>Строк</th><th>Сообщение</th></tr></thead><tbody>{journal.map((row) => <tr key={row.id}><td>{formatDate(row.created_at)}</td><td>{row.direction === "export" ? "Выгрузка" : "Импорт"}</td><td>{row.entity}</td><td>{row.mode}</td><td>{row.status}</td><td className="is-num">{row.rows}</td><td>{row.message}</td></tr>)}</tbody></table>
        ) : <p className="pf-muted">Журнал обмена пока пуст. Выполните предпросмотр и подтверждение операции.</p>}
      </section>
    </>
  );
}

function FormatPanel({ ctx }: { ctx: PlatformCtx }) {
  return (
    <div className="pf-grid-2">
      <section className="pf-panel">
        <div className="pf-panel-head"><h2>Открытый формат KARDON Open Farm 1.0</h2><span className="pf-kind is-confirmed_fact">JSON · GeoJSON · CSV</span></div>
        <p>Экспорт предприятия содержит подразделения, поля, земельные участки, оборудование, обслуживание, измерения, инциденты, производственные записи, наблюдения, память и метаданные документов. Формат документирован в <code>docs/FORMATS.md</code>; примеры импорта оборудования — в <code>docs/formats/equipment.example.json</code> и <code>equipment.example.csv</code>.</p>
        <div className="pf-actions">
          <a className="pf-btn is-primary" href={pl.exportUrl(ctx.enterpriseId, "json")}>Скачать экспорт хозяйства JSON</a>
          <a className="pf-btn" href={pl.exportUrl(ctx.enterpriseId, "geojson")}>GeoJSON полей и участков</a>
        </div>
        <p className="pf-muted pf-small">Публичные интерфейсы предназначены для обмена хозяйственными сведениями и историческими записями. Интерфейсов дистанционного управления физическими аппаратами нет.</p>
      </section>
      <section className="pf-panel">
        <div className="pf-panel-head"><h2>Совместимость и открытые ориентиры</h2></div>
        <ul className="pf-reasons">
          <li>JSON / GeoJSON / CSV / XML — обмен с информационными системами и 1С.</li>
          <li>PostgreSQL + psycopg для корпоративного хранения платформенных таблиц.</li>
          <li>OData-совместимый обмен 1С (справочники, документы, обслуживание).</li>
          <li>Изучены farmOS, AgGateway ADAPT, FIWARE Smart Data Models, OGC SensorThings API, STAC: используются идеи разделения сущностей, GeoJSON, метаданных и истории измерений без добавления тяжёлых зависимостей.</li>
        </ul>
        <pre className="pf-ocr-text">{`{
  "schema": "kardon.open-farm/1.0",
  "enterprise": {"name": "..."},
  "departments": [],
  "fields": [],
  "land_parcels": [],
  "equipment": [],
  "maintenance": [],
  "metrics": [],
  "incidents": [],
  "production_records": [],
  "observations": [],
  "memory": [],
  "documents": []
}`}</pre>
      </section>
    </div>
  );
}
