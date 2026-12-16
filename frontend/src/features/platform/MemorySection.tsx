import { useEffect, useRef, useState } from "react";
import { friendlyError, formatDate } from "../../lib/format";
import { MEMORY_CATEGORY_LABELS, MEMORY_KIND_LABELS, pl, type MemoryEntry, type PlatformDocument } from "../../lib/platformApi";
import { EmptyState, LoadingBlock, Notice, PageHeader } from "../shared";
import { FieldLabel, KindPill, useLoad, type PlatformCtx } from "./common";
import { BatchImportPanel, HandoverPanel } from "./GenesisPanels";

type Tab = "entries" | "documents" | "import" | "handover";

export function MemorySection({ ctx }: { ctx: PlatformCtx }) {
  const [tab, setTab] = useState<Tab>(ctx.tab === "documents" ? "documents" : ctx.tab === "import" ? "import" : ctx.tab === "handover" ? "handover" : "entries");
  const [query, setQuery] = useState("");
  const [kind, setKind] = useState("");
  const [category, setCategory] = useState("");
  const [status, setStatus] = useState("active");
  const [author, setAuthor] = useState("");
  const [dateFrom, setDateFrom] = useState("");
  const [dateTo, setDateTo] = useState("");
  const [selectedId, setSelectedId] = useState(ctx.tab === "entries" ? ctx.item : "");
  const [detail, setDetail] = useState<MemoryEntry | null>(null);
  const [showCreate, setShowCreate] = useState(false);
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [form, setForm] = useState({ title: "", body: "", kind: "observation", category: "field", author: "", observed_at: new Date().toISOString().slice(0, 10), tags: "", entity_type: "", entity_id: "", problem: "", materials: "", outcome: "" });
  const overviewLoad = useLoad(() => pl.overview(ctx.enterpriseId), [ctx.enterpriseId, ctx.version]);
  const memoryLoad = useLoad(() => pl.memory({ enterprise_id: ctx.enterpriseId, query, kind, category, status, author, date_from: dateFrom, date_to: dateTo }), [ctx.enterpriseId, query, kind, category, status, author, dateFrom, dateTo, ctx.version]);
  const insightsLoad = useLoad(() => pl.knowledgeInsights(ctx.enterpriseId), [ctx.enterpriseId, ctx.version]);
  const insights = insightsLoad.data?.items || [];
  const entries = memoryLoad.data?.items || [];
  const fields = overviewLoad.data?.fields || [];
  const parcels = overviewLoad.data?.parcels || [];
  const equipment = overviewLoad.data?.equipment || [];
  const departments = overviewLoad.data?.departments || [];

  useEffect(() => { if (ctx.tab === "documents" || ctx.tab === "import" || ctx.tab === "handover") setTab(ctx.tab); else if (ctx.tab === "entries" || !ctx.tab) setTab("entries"); }, [ctx.tab]);
  useEffect(() => { if (!selectedId && entries[0]) setSelectedId(entries[0].id); }, [entries, selectedId]);
  useEffect(() => {
    if (!selectedId || tab !== "entries") { setDetail(null); return; }
    let cancelled = false;
    pl.memoryDetail(selectedId).then((data) => { if (!cancelled) setDetail(data); }).catch(() => { if (!cancelled) setDetail(null); });
    return () => { cancelled = true; };
  }, [selectedId, tab, ctx.version]);

  const createMemory = async () => {
    if (!form.title.trim() || !form.body.trim()) { setError("Заполните заголовок и текст записи."); return; }
    setBusy("create"); setError(""); setNotice("");
    try {
      const linked = form.entity_type && form.entity_id ? [{ entity_type: form.entity_type, entity_id: form.entity_id }] : [];
      const context = form.problem || form.materials ? { problem: form.problem, materials: form.materials.split(/[;\n]/).map((item) => item.trim()).filter(Boolean) } : {};
      const outcome = form.outcome ? { note: form.outcome } : {};
      const created = await pl.memoryCreate({ enterprise_id: ctx.enterpriseId, title: form.title, body: form.body, kind: form.kind, category: form.category, author: form.author || "Специалист предприятия", observed_at: form.observed_at, tags: form.tags.split(",").map((t) => t.trim()).filter(Boolean), linked, context, outcome });
      setShowCreate(false); setSelectedId(created.id); setForm({ title: "", body: "", kind: "observation", category: "field", author: "", observed_at: new Date().toISOString().slice(0, 10), tags: "", entity_type: "", entity_id: "", problem: "", materials: "", outcome: "" });
      setNotice("Запись памяти сохранена с автором, датой, источником и историей изменений."); memoryLoad.reload(); ctx.bump();
    } catch (exc) { setError(friendlyError(exc)); } finally { setBusy(""); }
  };

  const archive = async (id: string, restore = false) => {
    setBusy("archive"); setError("");
    try { await (restore ? pl.memoryRestore(id) : pl.memoryArchive(id)); setNotice(restore ? "Запись восстановлена из архива." : "Запись перемещена в архив; история сохранена."); memoryLoad.reload(); ctx.bump(); setDetail(await pl.memoryDetail(id)); } catch (exc) { setError(friendlyError(exc)); } finally { setBusy(""); }
  };

  const linkLabel = (type: string, id: string) => {
    if (type === "field") return fields.find((f) => f.id === id)?.name || "Поле";
    if (type === "equipment") return equipment.find((e) => e.id === id)?.name || "Оборудование";
    if (type === "parcel") return parcels.find((p) => p.id === id)?.name || "Земельный участок";
    if (type === "department") return departments.find((d) => d.id === id)?.name || "Подразделение";
    if (type === "document") return "Документ";
    return type;
  };

  return (
    <div className="pf-view">
      <PageHeader
        meta="KARDON Memory"
        title="Память"
        description="Знания, решения, документы и опыт специалистов. Поиск работает локально и различает наблюдения, предположения и подтверждённые факты."
        actions={
          <>
            <button type="button" className="pf-btn is-primary" onClick={() => { setTab("entries"); setShowCreate((v) => !v); }}>{showCreate ? "Закрыть форму" : "+ Запись"}</button>
            <details className="pf-menu">
              <summary className="pf-btn">Экспорт</summary>
              <div className="pf-menu-list">
                <a href={pl.memoryExport(ctx.enterpriseId, "json")}>Экспорт JSON</a>
                <a href={pl.memoryExport(ctx.enterpriseId, "csv")}>Экспорт CSV</a>
              </div>
            </details>
          </>
        }
      />
      {notice ? <Notice tone="ok" onClose={() => setNotice("")}>{notice}</Notice> : null}
      {error ? <Notice tone="error" onClose={() => setError("")}>{error}</Notice> : null}
      <div className="pf-tabs" role="tablist" aria-label="Разделы памяти">
        <button type="button" role="tab" aria-selected={tab === "entries"} className={tab === "entries" ? "is-active" : ""} onClick={() => setTab("entries")}>Записи</button>
        <button type="button" role="tab" aria-selected={tab === "documents"} className={tab === "documents" ? "is-active" : ""} onClick={() => setTab("documents")}>Документы и OCR</button>
        <button type="button" role="tab" aria-selected={tab === "import"} className={tab === "import" ? "is-active" : ""} onClick={() => setTab("import")}>Импорт</button>
        <button type="button" role="tab" aria-selected={tab === "handover"} className={tab === "handover" ? "is-active" : ""} onClick={() => setTab("handover")}>Передача опыта</button>
      </div>

      {tab === "entries" ? (
        <>
          {showCreate ? (
            <section className="pf-panel">
              <div className="pf-panel-head"><h2>Новая запись корпоративной памяти</h2><span className="pf-muted">Тип записи влияет на интерпретацию: наблюдение ≠ подтверждённый факт</span></div>
              <div className="pf-form-grid is-3">
                <FieldLabel label="Тип записи"><select value={form.kind} onChange={(e) => setForm({ ...form, kind: e.target.value })}>{Object.entries(MEMORY_KIND_LABELS).map(([id, label]) => <option key={id} value={id}>{label}</option>)}</select></FieldLabel>
                <FieldLabel label="Категория"><select value={form.category} onChange={(e) => setForm({ ...form, category: e.target.value })}>{Object.entries(MEMORY_CATEGORY_LABELS).map(([id, label]) => <option key={id} value={id}>{label}</option>)}</select></FieldLabel>
                <FieldLabel label="Дата наблюдения"><input type="date" value={form.observed_at} onChange={(e) => setForm({ ...form, observed_at: e.target.value })} /></FieldLabel>
                <FieldLabel label="Автор"><input value={form.author} onChange={(e) => setForm({ ...form, author: e.target.value })} placeholder="Специалист / должность" /></FieldLabel>
                <FieldLabel label="Теги (через запятую)"><input value={form.tags} onChange={(e) => setForm({ ...form, tags: e.target.value })} placeholder="переувлажнение, 2022" /></FieldLabel>
                <FieldLabel label="Связанный объект">
                  <div className="pf-linked-picker">
                    <select value={form.entity_type} onChange={(e) => setForm({ ...form, entity_type: e.target.value, entity_id: "" })}><option value="">Без привязки</option><option value="field">Поле</option><option value="parcel">Земельный участок</option><option value="equipment">Оборудование</option><option value="department">Подразделение</option></select>
                    <select value={form.entity_id} onChange={(e) => setForm({ ...form, entity_id: e.target.value })} disabled={!form.entity_type}>
                      <option value="">Выберите объект</option>
                      {form.entity_type === "field" ? fields.map((f) => <option key={f.id} value={f.id}>{f.name}</option>) : null}
                      {form.entity_type === "parcel" ? parcels.map((p) => <option key={p.id} value={p.id}>{p.name}</option>) : null}
                      {form.entity_type === "equipment" ? equipment.map((eq) => <option key={eq.id} value={eq.id}>{eq.name}</option>) : null}
                      {form.entity_type === "department" ? departments.map((d) => <option key={d.id} value={d.id}>{d.name}</option>) : null}
                    </select>
                  </div>
                </FieldLabel>
              </div>
              <FieldLabel label="Заголовок *"><input value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} placeholder="Например, переувлажнение после сильных дождей" /></FieldLabel>
              <FieldLabel label="Текст записи *"><textarea rows={4} value={form.body} onChange={(e) => setForm({ ...form, body: e.target.value })} placeholder="Опишите опыт, наблюдение, решение или рекомендацию" /></FieldLabel>
              <div className="pf-form-grid is-3">
                <FieldLabel label="Контекст решения: проблема"><input value={form.problem} onChange={(e) => setForm({ ...form, problem: e.target.value })} placeholder="Что произошло и почему приняли решение" /></FieldLabel>
                <FieldLabel label="Материалы (через ;)"><input value={form.materials} onChange={(e) => setForm({ ...form, materials: e.target.value })} placeholder="акт обследования; схема дренажа" /></FieldLabel>
                <FieldLabel label="Результат позже"><input value={form.outcome} onChange={(e) => setForm({ ...form, outcome: e.target.value })} placeholder="Можно заполнить при обновлении записи" /></FieldLabel>
              </div>
              <div className="pf-actions"><button type="button" className="pf-btn is-primary" disabled={busy === "create"} onClick={() => void createMemory()}>{busy === "create" ? "Сохраняем…" : "Сохранить в память"}</button><button type="button" className="pf-btn is-ghost" onClick={() => setShowCreate(false)}>Отмена</button></div>
            </section>
          ) : null}

          <section className="pf-panel pf-memory-search">
            <div className="pf-memory-search-row">
              <input className="pf-search" value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Поиск по знаниям…" aria-label="Поиск по корпоративной памяти" />
              <details className="pf-menu">
                <summary className="pf-btn is-small">Фильтры</summary>
                <div className="pf-menu-list pf-filter-panel">
                  <label className="pf-field"><span>Тип</span><select value={kind} onChange={(e) => setKind(e.target.value)}><option value="">Все типы</option>{Object.entries(MEMORY_KIND_LABELS).map(([id, label]) => <option key={id} value={id}>{label}</option>)}</select></label>
                  <label className="pf-field"><span>Категория</span><select value={category} onChange={(e) => setCategory(e.target.value)}><option value="">Все категории</option>{Object.entries(MEMORY_CATEGORY_LABELS).map(([id, label]) => <option key={id} value={id}>{label}</option>)}</select></label>
                  <label className="pf-field"><span>Статус</span><select value={status} onChange={(e) => setStatus(e.target.value)}><option value="active">Активные</option><option value="archived">Архив</option><option value="all">Все</option></select></label>
                  <label className="pf-field"><span>Автор</span><input value={author} onChange={(event) => setAuthor(event.target.value)} placeholder="агроном, инженер…" /></label>
                  <label className="pf-field"><span>Дата от</span><input type="date" value={dateFrom} onChange={(event) => setDateFrom(event.target.value)} /></label>
                  <label className="pf-field"><span>Дата до</span><input type="date" value={dateTo} onChange={(event) => setDateTo(event.target.value)} /></label>
                  <button type="button" className="pf-btn is-ghost is-small" onClick={() => { setAuthor(""); setDateFrom(""); setDateTo(""); setQuery(""); setKind(""); setCategory(""); setStatus("active"); }}>Сбросить</button>
                </div>
              </details>
            </div>
            <p className="pf-muted pf-small">{memoryLoad.data ? `Найдено: ${memoryLoad.data.total} · ${memoryLoad.data.mode === "hybrid" ? "гибридный поиск" : "полнотекстовый поиск"}` : ""}</p>
          </section>

          {insights.length ? (
            <section className="pf-panel pf-insights">
              <div className="pf-panel-head"><h2>Что стоит проверить</h2><span className="pf-muted">{insights.length} наблюдений по сохранённым записям</span></div>
              <ul className="pf-insight-list">
                {insights.slice(0, 3).map((item) => (
                  <li key={item.id}>
                    <span className={`pf-kind is-${item.kind === "contradiction" ? "assumption" : item.kind === "recurring" ? "decision" : "observation"}`}>{item.kind === "contradiction" ? "противоречие" : item.kind === "recurring" ? "повторяется" : "не хватает данных"}</span>
                    <div>
                      <b>{item.title}</b>
                      <p>{item.statement}</p>
                      <small>{item.evidence.map((ev) => `${ev.type}: ${String(ev.title || ev.id || "")}${ev.date ? ` (${String(ev.date).slice(0, 10)})` : ""}`).join(" · ")}</small>
                    </div>
                    {item.route ? <button type="button" className="pf-link" onClick={() => ctx.go(item.route!.section as Parameters<typeof ctx.go>[0], { tab: item.route!.tab, item: item.route!.item })}>Открыть источник</button> : null}
                  </li>
                ))}
              </ul>
              {insights.length > 3 ? (
                <details className="pf-details">
                  <summary>Показать все наблюдения ({insights.length})</summary>
                  <ul className="pf-insight-list">
                    {insights.slice(3).map((item) => (
                      <li key={item.id}>
                        <span className={`pf-kind is-${item.kind === "contradiction" ? "assumption" : item.kind === "recurring" ? "decision" : "observation"}`}>{item.kind === "contradiction" ? "противоречие" : item.kind === "recurring" ? "повторяется" : "не хватает данных"}</span>
                        <div><b>{item.title}</b><p>{item.statement}</p></div>
                        {item.route ? <button type="button" className="pf-link" onClick={() => ctx.go(item.route!.section as Parameters<typeof ctx.go>[0], { tab: item.route!.tab, item: item.route!.item })}>Открыть</button> : null}
                      </li>
                    ))}
                  </ul>
                </details>
              ) : null}
              <p className="pf-muted pf-small">{insightsLoad.data?.note}</p>
            </section>
          ) : null}
          <div className="pf-split">
            <div className="pf-memory-list">
              {memoryLoad.loading && !entries.length ? <LoadingBlock label="Ищем в памяти предприятия…" /> : null}
              {entries.map((entry) => (
                <button key={entry.id} type="button" className={`pf-memory-entry${entry.id === selectedId ? " is-active" : ""}`} onClick={() => setSelectedId(entry.id)}>
                  <div className="pf-memory-card-top"><KindPill kind={entry.kind} label={entry.kind_label} /><span className="pf-muted">{entry.observed_at}</span></div>
                  <b>{entry.title}</b>
                  <p>{entry.body}</p>
                  <small>{entry.category_label} · {entry.author || "автор не указан"}{entry.tags.length ? ` · ${entry.tags.slice(0, 3).join(", ")}` : ""}</small>
                </button>
              ))}
              {!memoryLoad.loading && !entries.length ? <EmptyState icon="info" title="Записей не найдено" text="Измените запрос или добавьте знание специалиста в память предприятия." /> : null}
            </div>
            <div className="pf-main">
              {detail ? (
                <section className="pf-panel">
                  <div className="pf-panel-head">
                    <div className="pf-memory-card-top"><KindPill kind={detail.kind} label={detail.kind_label} /><span className="pf-muted">{detail.category_label} · {formatDate(detail.observed_at)}</span></div>
                    <div className="pf-actions">
                      {detail.status === "archived" ? <button type="button" className="pf-btn is-small" onClick={() => void archive(detail.id, true)}>Восстановить</button> : <button type="button" className="pf-btn is-ghost is-small" onClick={() => void archive(detail.id)}>В архив</button>}
                    </div>
                  </div>
                  <h2>{detail.title}</h2>
                  <p className="pf-memory-fulltext">{detail.body}</p>
                  {(detail.context?.problem || (detail.context?.materials || []).length || detail.outcome?.note || detail.outcome?.status) ? (
                    <div className="pf-doc-row">
                      <h3>Контекст и результат решения</h3>
                      {detail.context?.problem ? <p><b>Проблема:</b> {String(detail.context.problem)}</p> : null}
                      {(detail.context?.materials || []).length ? <p><b>Материалы:</b> {(detail.context?.materials || []).join(", ")}</p> : null}
                      {detail.outcome?.note || detail.outcome?.status ? <p><b>Результат:</b> {String(detail.outcome?.note || detail.outcome?.status)}</p> : null}
                    </div>
                  ) : null}
                  <dl className="pf-dl">
                    <div><dt>Автор</dt><dd>{detail.author || "—"}</dd></div>
                    <div><dt>Дата наблюдения</dt><dd>{formatDate(detail.observed_at)}</dd></div>
                    <div><dt>Теги</dt><dd>{detail.tags.join(", ") || "—"}</dd></div>
                    <div><dt>Статус</dt><dd>{detail.status === "archived" ? "в архиве" : "активна"}</dd></div>
                  </dl>
                  {(detail.links || []).length || (detail.linked || []).length ? (
                    <>
                      <h3>Связанные объекты</h3>
                      <div className="pf-capabilities">{(detail.links?.length ? detail.links : detail.linked).map((link, index) => <span key={index}>{linkLabel(link.entity_type, link.entity_id)}</span>)}</div>
                    </>
                  ) : null}
                  {detail.document ? (
                    <div className="pf-doc-row"><h3>Источник — документ</h3><b>{detail.document.title}</b><p>{(detail.document.ocr_text || "").slice(0, 500)}</p><button type="button" className="pf-btn is-ghost is-small" onClick={() => setTab("documents")}>Открыть документы</button></div>
                  ) : null}
                  <h3>История изменений</h3>
                  <ul className="pf-list">{(detail.history || []).slice().reverse().map((h) => <li key={h.id}><span className="pf-dot" /><b>{h.action === "created" ? "Создана" : h.action === "updated" ? "Изменена" : h.action}</b><small>{formatDate(h.changed_at)} · {h.actor || "—"} · {h.note}</small></li>)}</ul>
                </section>
              ) : <EmptyState icon="info" title="Выберите запись памяти" text="Слева — хронология знаний предприятия. Новый сотрудник может изучить историю поля, оборудования и принятых решений." />}
            </div>
          </div>
        </>
      ) : null}

      {tab === "documents" ? <DocumentsPanel ctx={ctx} /> : null}
      {tab === "import" ? <><ImportPanel ctx={ctx} onImported={() => ctx.bump()} /><BatchImportPanel ctx={ctx} onDone={() => ctx.bump()} /></> : null}
      {tab === "handover" ? <HandoverPanel ctx={ctx} /> : null}
    </div>
  );
}

function DocumentsPanel({ ctx }: { ctx: PlatformCtx }) {
  const [query, setQuery] = useState("");
  const [selectedId, setSelectedId] = useState(ctx.tab === "documents" ? ctx.item : "");
  const [docsVersion, setDocsVersion] = useState(0);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [form, setForm] = useState({ title: "", source: "загрузка", doc_date: new Date().toISOString().slice(0, 10), ocr: true, entity_type: "", entity_id: "" });
  const fileRef = useRef<HTMLInputElement>(null);
  const docsLoad = useLoad(() => pl.documents(ctx.enterpriseId, query), [ctx.enterpriseId, query, ctx.version, docsVersion]);
  const overviewLoad = useLoad(() => pl.overview(ctx.enterpriseId), [ctx.enterpriseId, ctx.version]);
  const docs = docsLoad.data?.items || [];
  const selected = docs.find((d) => d.id === selectedId) || null;
  const fields = overviewLoad.data?.fields || [];
  const equipment = overviewLoad.data?.equipment || [];
  const parcels = overviewLoad.data?.parcels || [];

  const upload = async () => {
    const file = fileRef.current?.files?.[0];
    if (!file) { setError("Выберите файл PDF, скан или изображение."); return; }
    setBusy(true); setError(""); setNotice("");
    try {
      const created = await pl.uploadDocument(ctx.enterpriseId, file, { title: form.title || file.name, source: form.source, doc_date: form.doc_date, ocr: form.ocr, entity_type: form.entity_type, entity_id: form.entity_id });
      setSelectedId(created.id); setNotice(form.ocr ? `Документ загружен, OCR выполнен (${created.engine || "—"}); текст доступен для поиска и памяти.` : "Документ загружен без OCR.");
      if (fileRef.current) fileRef.current.value = "";
      setDocsVersion((v) => v + 1); ctx.bump();
    } catch (exc) { setError(friendlyError(exc)); } finally { setBusy(false); }
  };

  const toMemory = async (doc: PlatformDocument) => {
    setBusy(true); setError("");
    try {
      const entry = await pl.documentToMemory(doc.id, { title: doc.title, body: (doc.ocr_text || doc.title).slice(0, 3000), kind: "confirmed_fact", category: "documents", author: "Память предприятия" });
      setNotice(`Создана запись памяти «${entry.title}» на основе OCR-документа.`); ctx.bump();
    } catch (exc) { setError(friendlyError(exc)); } finally { setBusy(false); }
  };

  return (
    <>
      {notice ? <Notice tone="ok" onClose={() => setNotice("")}>{notice}</Notice> : null}
      {error ? <Notice tone="error" onClose={() => setError("")}>{error}</Notice> : null}
      <section className="pf-panel">
        <div className="pf-panel-head"><h2>Документы, сканы и OCR</h2><span className="pf-muted">Оригинал сохраняется; распознанный текст доступен для поиска</span></div>
        <div className="pf-form-grid is-3">
          <FieldLabel label="Файл PDF / скан / изображение / TXT / CSV"><input ref={fileRef} type="file" accept=".pdf,.png,.jpg,.jpeg,.webp,.tif,.tiff,.txt,.csv" /></FieldLabel>
          <FieldLabel label="Название"><input value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} placeholder="Например, Акт обследования" /></FieldLabel>
          <FieldLabel label="Источник"><input value={form.source} onChange={(e) => setForm({ ...form, source: e.target.value })} /></FieldLabel>
          <FieldLabel label="Дата документа"><input type="date" value={form.doc_date} onChange={(e) => setForm({ ...form, doc_date: e.target.value })} /></FieldLabel>
          <FieldLabel label="Связать с объектом"><select value={form.entity_type} onChange={(e) => setForm({ ...form, entity_type: e.target.value, entity_id: "" })}><option value="">Без привязки</option><option value="field">Поле</option><option value="equipment">Оборудование</option><option value="parcel">Земельный участок</option></select></FieldLabel>
          <FieldLabel label="Объект"><select value={form.entity_id} disabled={!form.entity_type} onChange={(e) => setForm({ ...form, entity_id: e.target.value })}><option value="">—</option>{form.entity_type === "field" ? fields.map((f) => <option key={f.id} value={f.id}>{f.name}</option>) : null}{form.entity_type === "equipment" ? equipment.map((eq) => <option key={eq.id} value={eq.id}>{eq.name}</option>) : null}{form.entity_type === "parcel" ? parcels.map((p) => <option key={p.id} value={p.id}>{p.name}</option>) : null}</select></FieldLabel>
        </div>
        <div className="pf-actions">
          <label className="pf-check"><input type="checkbox" checked={form.ocr} onChange={(e) => setForm({ ...form, ocr: e.target.checked })} /><span>Выполнить OCR (RapidOCR / PP-OCRv5 Cyrillic, работает без Ollama)</span></label>
          <button type="button" className="pf-btn is-primary" disabled={busy} onClick={() => void upload()}>{busy ? "Обрабатываем…" : "Загрузить и распознать"}</button>
        </div>
      </section>
      <div className="pf-split">
        <aside className="pf-side">
          <input className="pf-search" value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Поиск по документам и OCR-тексту…" aria-label="Поиск документов" />
          <div className="pf-equipment-list">
            {docs.map((doc) => (
              <button key={doc.id} type="button" className={`pf-equipment-row${doc.id === selectedId ? " is-active" : ""}`} onClick={() => setSelectedId(doc.id)}>
                <b>{doc.title}</b><small>{doc.doc_date} · {doc.engine || "без OCR"} · {doc.source}</small>
              </button>
            ))}
            {!docs.length ? <p className="pf-muted">Документов пока нет.</p> : null}
          </div>
        </aside>
        <div className="pf-main">
          {selected ? (
            <section className="pf-panel">
              <div className="pf-panel-head"><div><span className="pf-eyebrow mono">документ · {selected.status}</span><h2>{selected.title}</h2><p className="pf-muted">{selected.filename} · {formatDate(selected.doc_date)} · {selected.source}</p></div><a className="pf-btn is-small" href={`/api/platform/documents/${selected.id}/file`} target="_blank" rel="noreferrer">Оригинал</a></div>
              {selected.linked?.length ? <div className="pf-capabilities">{selected.linked.map((link, index) => <span key={index}>{link.entity_type}: {link.entity_id}</span>)}</div> : null}
              <h3>Распознанный текст</h3>
              <pre className="pf-ocr-text">{selected.ocr_text || "Текст ещё не распознан."}</pre>
              <div className="pf-actions"><button type="button" className="pf-btn is-primary" disabled={busy || !selected.ocr_text} onClick={() => void toMemory(selected)}>Создать запись памяти из документа</button></div>
              <p className="pf-muted pf-small">Оригинал и источник сохраняются. Созданная запись памяти связывается с документом; поиск работает по FTS без LLM.</p>
            </section>
          ) : <EmptyState icon="info" title="Выберите документ" text="Загрузите PDF или скан, KARDON сохранит оригинал, выполнит OCR и позволит связать документ с полем, оборудованием и памятью предприятия." />}
        </div>
      </div>
    </>
  );
}

function ImportPanel({ ctx, onImported }: { ctx: PlatformCtx; onImported: () => void }) {
  const [entity, setEntity] = useState("equipment");
  const [file, setFile] = useState<File | null>(null);
  const [preview, setPreview] = useState<any>(null);
  const [mapping, setMapping] = useState<Record<string, string>>({});
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const inputRef = useRef<HTMLInputElement>(null);
  const targetLabels: Record<string, string> = { "": "Не импортировать", name: "Название", category: "Категория", manufacturer: "Производитель", model: "Модель", serial: "Серийный номер", inventory_no: "Инвентарный номер", acquired_at: "Дата приобретения", responsible: "Ответственный", location: "Расположение", notes: "Примечание", external_id: "Внешний ID (защита от дублей)", title: "Название записи", record_date: "Дата", kind: "Тип", quantity: "Количество", unit: "Единица", value_rub: "Сумма, ₽", description: "Описание", category_expense: "Категория расходов", field_id: "ID поля", department_id: "ID подразделения" };

  const doPreview = async () => {
    if (!file) { setError("Выберите файл CSV, JSON или XLSX."); return; }
    setBusy("preview"); setError(""); setNotice("");
    try {
      const res = await pl.previewTableImport(ctx.enterpriseId, entity, file);
      setPreview(res); setMapping(res.suggested_mapping || {});
    } catch (exc) { setError(friendlyError(exc)); } finally { setBusy(""); }
  };
  const doConfirm = async () => {
    if (!file || !preview) return;
    setBusy("confirm"); setError("");
    try {
      const res = await pl.confirmTableImport(ctx.enterpriseId, entity, file, mapping);
      setNotice(`Импорт выполнен: ${JSON.stringify(res)}. Существующие записи не перезаписывались; источник и дата сохранены.`);
      setPreview(null); setFile(null); if (inputRef.current) inputRef.current.value = ""; onImported();
    } catch (exc) { setError(friendlyError(exc)); } finally { setBusy(""); }
  };

  return (
    <>
      {notice ? <Notice tone="ok" onClose={() => setNotice("")}>{notice}</Notice> : null}
      {error ? <Notice tone="error" onClose={() => setError("")}>{error}</Notice> : null}
      <section className="pf-panel">
        <div className="pf-panel-head"><h2>Импорт исторических данных предприятия</h2><span className="pf-muted">CSV, JSON, Excel (.xlsx), а также PDF/сканы через «Документы и OCR»</span></div>
        <Notice tone="info">Импорт только добавляет новые записи и не перезаписывает существующие. Дубли определяются по внешнему ID/хэшу. Для PDF и сканов используйте «Документы», для фото растений — «Хозяйство → Производство».</Notice>
        <div className="pf-form-grid is-3">
          <FieldLabel label="Что импортируем"><select value={entity} onChange={(e) => { setEntity(e.target.value); setPreview(null); }}><option value="equipment">Справочник оборудования</option><option value="production">Производственные записи</option><option value="expense">Расходы</option></select></FieldLabel>
          <FieldLabel label="Файл (CSV / JSON / XLSX)"><input ref={inputRef} type="file" accept=".csv,.json,.xlsx,.txt" onChange={(e) => { setFile(e.target.files?.[0] || null); setPreview(null); }} /></FieldLabel>
          <div className="pf-actions pf-align-end"><button type="button" className="pf-btn is-primary" disabled={busy === "preview" || !file} onClick={() => void doPreview()}>{busy === "preview" ? "Читаем файл…" : "Предпросмотр и сопоставление колонок"}</button></div>
        </div>
        {preview ? (
          <>
            <h3>Сопоставление колонок ({preview.filename} · строк: {preview.total_rows})</h3>
            <p className="pf-muted pf-small">{preview.warning}</p>
            <table className="pf-table"><thead><tr><th>Колонка файла</th><th>Поле KARDON</th><th>Пример значения</th></tr></thead><tbody>{preview.columns.map((col: string) => (
              <tr key={col}><td><b>{col}</b></td><td><select className="pf-select" value={mapping[col] || ""} onChange={(e) => setMapping({ ...mapping, [col]: e.target.value })}>{Object.entries(targetLabels).map(([id, label]) => <option key={id} value={id}>{label}</option>)}</select></td><td>{String(preview.preview?.[0]?.[col] ?? "—")}</td></tr>
            ))}</tbody></table>
            <details className="pf-details"><summary>Первые строки файла</summary><div className="pf-ocr-text">{preview.preview?.slice(0, 5).map((row: any, index: number) => <div key={index}>{JSON.stringify(row)}</div>)}</div></details>
            <div className="pf-actions"><button type="button" className="pf-btn is-primary" disabled={busy === "confirm"} onClick={() => void doConfirm()}>{busy === "confirm" ? "Импортируем…" : "Подтвердить импорт"}</button></div>
          </>
        ) : null}
      </section>
    </>
  );
}
