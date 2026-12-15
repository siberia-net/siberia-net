import { useCallback, useEffect, useRef, useState, type FormEvent } from "react";
import {
  apiUrl,
  deleteDocument,
  getCapabilities,
  getDocument,
  getEngineTemplates,
  listDocuments,
  renderDocumentReport,
  runDocumentOcr,
  searchHybrid,
  uploadDocument,
  type Capabilities,
  type HybridSearchResponse,
  type KardonDocument,
} from "../lib/api";
import { friendlyError, formatDate } from "../lib/format";
import { Disclosure, EmptyState, Icon, LoadingBlock, Notice } from "./shared";

const ENGINE_RU: Record<string, string> = {
  "pdf-text": "текстовый слой PDF",
  ollama: "локальный OCR",
  rapidocr: "RapidOCR",
};

function engineLabel(engine: string): string {
  if (!engine) return "текст не распознан";
  return engine
    .split(",")
    .filter(Boolean)
    .map((item) => ENGINE_RU[item] ?? item)
    .join(" · ");
}

function requisites(document: KardonDocument): Array<[string, string]> {
  const fields = document.meta.fields ?? {};
  const titles: Record<string, string> = {
    dates: "Даты",
    numbers: "Номера",
    inn: "ИНН",
    organizations: "Организации",
    signers: "Подписанты",
  };
  return Object.entries(fields)
    .filter(([, value]) => Array.isArray(value) && value.length > 0)
    .map(([key, value]) => [titles[key] ?? key, (value as string[]).join(", ")]);
}

export function Documents() {
  const [items, setItems] = useState<KardonDocument[] | null>(null);
  const [activeId, setActiveId] = useState("");
  const [document, setDocument] = useState<KardonDocument | null>(null);
  const [page, setPage] = useState(0);
  const [capabilities, setCapabilities] = useState<Capabilities | null>(null);
  const [templates, setTemplates] = useState<Array<{ id: string; name: string }>>([]);
  const [templateId, setTemplateId] = useState("doc-standard");
  const [query, setQuery] = useState("");
  const [search, setSearch] = useState<HybridSearchResponse | null>(null);
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [ocrOnUpload, setOcrOnUpload] = useState(false);
  const input = useRef<HTMLInputElement>(null);

  const refresh = useCallback(async () => {
    try {
      const response = await listDocuments();
      setItems(response.documents);
      return response.documents;
    } catch (exc) {
      setError(friendlyError(exc));
      return [];
    }
  }, []);

  const open = useCallback(async (id: string) => {
    setActiveId(id);
    setPage(0);
    setNotice("");
    try {
      setDocument(await getDocument(id));
    } catch (exc) {
      setError(friendlyError(exc));
    }
  }, []);

  useEffect(() => {
    void refresh().then((list) => {
      if (list.length) void open(list[0].id);
    });
    getCapabilities().then(setCapabilities).catch(() => undefined);
    getEngineTemplates()
      .then((response) => setTemplates(response.templates.filter((item) => !item.source)))
      .catch(() => undefined);
  }, [open, refresh]);

  const addFiles = async (files: FileList | File[]) => {
    const list = Array.from(files);
    if (!list.length) return;
    setError("");
    setNotice("");
    let last = "";
    for (const [index, file] of list.entries()) {
      setBusy(`Загрузка ${index + 1} из ${list.length}: ${file.name}`);
      try {
        const created = await uploadDocument(file, file.name, ocrOnUpload);
        last = created.id;
      } catch (exc) {
        setError(friendlyError(exc));
      }
    }
    setBusy("");
    await refresh();
    if (last) {
      await open(last);
      setNotice("Документ добавлен. Текст доступен для поиска, реквизиты — ниже.");
    }
  };

  const ocr = async () => {
    if (!document) return;
    setBusy("Распознаём страницы…");
    setError("");
    try {
      const result = await runDocumentOcr(document.id, null, 3);
      setDocument(await getDocument(document.id));
      setNotice(
        result.processed > 0
          ? `Распознано страниц: ${result.processed}. Осталось: ${result.remaining}.`
          : result.results[0]?.reason || "OCR-движок недоступен на этом компьютере.",
      );
      await refresh();
    } catch (exc) {
      setError(friendlyError(exc));
    } finally {
      setBusy("");
    }
  };

  const report = async () => {
    if (!document) return;
    setBusy("Собираем отчёт…");
    setError("");
    try {
      const result = await renderDocumentReport(document.id, templateId);
      setNotice(`Отчёт готов: ${result.engine === "typst" ? "Typst" : "встроенный PDF"}, ${(result.bytes / 1024).toFixed(0)} КБ.`);
      window.open(result.pdf, "_blank", "noopener");
    } catch (exc) {
      setError(friendlyError(exc));
    } finally {
      setBusy("");
    }
  };

  const remove = async () => {
    if (!document) return;
    if (!window.confirm(`Удалить «${document.title}» вместе с распознанным текстом?`)) return;
    setBusy("Удаляем…");
    try {
      await deleteDocument(document.id);
      setDocument(null);
      setActiveId("");
      const list = await refresh();
      if (list.length) await open(list[0].id);
      setNotice("Документ удалён.");
    } catch (exc) {
      setError(friendlyError(exc));
    } finally {
      setBusy("");
    }
  };

  const runSearch = async (event: FormEvent) => {
    event.preventDefault();
    const text = query.trim();
    if (!text) {
      setSearch(null);
      return;
    }
    setBusy("Ищем по документам…");
    setError("");
    try {
      setSearch(await searchHybrid(text, 20));
    } catch (exc) {
      setError(friendlyError(exc));
    } finally {
      setBusy("");
    }
  };

  const current = document?.content?.[page];
  const pending = document?.content?.filter((item) => item.status === "pending").length ?? 0;
  const modeLabel = search
    ? search.mode === "hybrid"
      ? "слова и смысл"
      : search.degraded
        ? "только слова: модель смысла недоступна"
        : "только слова"
    : "";

  return (
    <>
      {error ? <Notice tone="error" onClose={() => setError("")}>{error}</Notice> : null}
      {notice ? <Notice tone="ok" onClose={() => setNotice("")}>{notice}</Notice> : null}
      <section className="k2-block">
        <div className="k2-block-head">
          <div>
            <h2>Документы и OCR</h2>
            <p>Сканы актов, журналов и пояснительных записок: распознанный текст, реквизиты, поиск по словам и смыслу, отчёт по шаблону. Всё локально.</p>
          </div>
          {capabilities ? (
            <span className="k2-tag">
              OCR: {capabilities.ocr.available ? capabilities.ocr.model || capabilities.ocr.engine : "недоступен"}
            </span>
          ) : null}
        </div>
        <div className="k2-link-row k2-docs-upload">
          <input
            ref={input}
            type="file"
            accept=".pdf,.png,.jpg,.jpeg,.webp,.tif,.tiff,.bmp"
            multiple
            hidden
            onChange={(event) => {
              if (event.target.files) void addFiles(event.target.files);
              event.target.value = "";
            }}
          />
          <button type="button" className="k2-btn is-primary" disabled={Boolean(busy)} onClick={() => input.current?.click()}>
            <Icon name="upload" size={16} /> Загрузить PDF или скан
          </button>
          <label className="k2-check-inline">
            <input type="checkbox" checked={ocrOnUpload} onChange={(event) => setOcrOnUpload(event.target.checked)} />
            Распознать первые страницы сразу
          </label>
          <span className="k2-fine">PDF, JPG, PNG, WebP, TIFF до 60 МБ; до 300 страниц.</span>
        </div>
        {busy ? <p className="k2-fine" role="status">{busy}</p> : null}
        {capabilities ? (
          <Disclosure summary="Доступность распознавания, поиска и моделей">
            <dl className="k2-facts is-two">
              <div><dt>OCR</dt><dd>{capabilities.ocr.available ? `${capabilities.ocr.model || capabilities.ocr.engine}` : "недоступен"}</dd></div>
              <div><dt>Смысловой поиск</dt><dd>{capabilities.search.model_present ? capabilities.search.model : "только слова"}</dd></div>
              <div><dt>Модели</dt><dd>{capabilities.models.present} из {capabilities.models.tracked}{capabilities.models.mismatch > 0 ? ` · ${capabilities.models.mismatch} расхождений` : capabilities.models.ok > 0 ? ` · проверено ${capabilities.models.ok}` : ""}</dd></div>
              <div><dt>Документы для поиска</dt><dd>{capabilities.documents}</dd></div>
            </dl>
          </Disclosure>
        ) : null}
      </section>

      <div className="k2-docs-layout">
        <section className="k2-block" aria-label="Список документов и поиск">
          <form className="k2-docs-search" onSubmit={(event) => void runSearch(event)} role="search">
            <input
              value={query}
              onChange={(event) => setQuery(event.target.value)}
              placeholder="Найти по тексту или смыслу"
              aria-label="Поиск по документам"
            />
            <button className="k2-btn is-small" type="submit">Найти</button>
          </form>
          {search ? (
            <div className="k2-docs-hits">
              <p className="k2-fine">{modeLabel} · найдено {search.results.length}</p>
              {search.results.length === 0 ? <p className="k2-empty-inline">Ничего не найдено.</p> : (
                <ul className="k2-simple-list">
                  {search.results.map((hit, index) => {
                    const docId = hit.doc_id?.split("#")[0] ?? "";
                    const known = items?.some((item) => item.id === docId);
                    return (
                      <li key={`${hit.doc_id}-${index}`}>
                        {known ? (
                          <button type="button" className="k2-simple-row" onClick={() => void open(docId)}>
                            <span>
                              <b>{hit.title || docId}</b>
                              {hit.snippet ? <small>{hit.snippet}</small> : null}
                            </span>
                            <Icon name="forward" size={15} />
                          </button>
                        ) : (
                          <a href={hit.url || "#"}>{hit.title || hit.doc_id}</a>
                        )}
                      </li>
                    );
                  })}
                </ul>
              )}
              <button type="button" className="k2-link" onClick={() => { setQuery(""); setSearch(null); }}>Сбросить поиск</button>
            </div>
          ) : !items ? (
            <LoadingBlock label="Загружаем документы…" />
          ) : items.length === 0 ? (
            <EmptyState icon="reports" title="Документов пока нет" text="Загрузите PDF или скан — KARDON сохранит его локально и подготовит текст." />
          ) : (
            <ul className="k2-simple-list">
              {items.map((item) => (
                <li key={item.id}>
                  <button
                    type="button"
                    className={`k2-simple-row${item.id === activeId ? " is-active" : ""}`}
                    onClick={() => void open(item.id)}
                  >
                    <span>
                      <b>{item.title}</b>
                      <small>{item.pages} стр. · {item.text_chars.toLocaleString("ru-RU")} симв. · {engineLabel(item.engine)} · {formatDate(item.created_at)}</small>
                    </span>
                    <Icon name="forward" size={15} />
                  </button>
                </li>
              ))}
            </ul>
          )}
        </section>

        <section className="k2-block" aria-live="polite">
          {!document ? (
            <p className="k2-empty-inline">Выберите документ слева или загрузите новый.</p>
          ) : (
            <>
              <div className="k2-block-head">
                <div>
                  <h2>{document.title}</h2>
                  <p>{document.filename} · {document.pages} стр. · {engineLabel(document.engine)}</p>
                </div>
              </div>
              <div className="k2-link-row k2-docs-actions">
                <button type="button" className="k2-btn is-small" onClick={() => void ocr()} disabled={Boolean(busy)}>
                  {pending > 0 ? `Распознать (${pending})` : "Распознать заново"}
                </button>
                <select value={templateId} onChange={(event) => setTemplateId(event.target.value)} aria-label="Шаблон отчёта">
                  {templates.map((template) => <option key={template.id} value={template.id}>{template.name}</option>)}
                </select>
                <button type="button" className="k2-btn is-small" onClick={() => void report()} disabled={Boolean(busy)}>Отчёт PDF</button>
                <a className="k2-btn is-ghost is-small" href={apiUrl(`/api/documents/${document.id}/text`)} download={`${document.id}.txt`}>Текст</a>
                <button type="button" className="k2-btn is-ghost is-small" onClick={() => void remove()} disabled={Boolean(busy)}>Удалить</button>
              </div>
              {requisites(document).length ? (
                <dl className="k2-facts is-two">
                  {requisites(document).map(([key, value]) => <div key={key}><dt>{key}</dt><dd>{value}</dd></div>)}
                </dl>
              ) : null}
              <div className="k2-docs-viewer">
                <figure className="k2-docs-page">
                  <img src={apiUrl(`/api/documents/${document.id}/pages/${page}`)} alt={`Страница ${page + 1} документа «${document.title}»`} loading="lazy" />
                  <figcaption>
                    <button type="button" className="k2-btn is-ghost is-small" onClick={() => setPage((value) => Math.max(0, value - 1))} disabled={page === 0}>Назад</button>
                    <span>стр. {page + 1} из {document.pages}</span>
                    <button type="button" className="k2-btn is-ghost is-small" onClick={() => setPage((value) => Math.min(document.pages - 1, value + 1))} disabled={page >= document.pages - 1}>Далее</button>
                  </figcaption>
                </figure>
                <div className="k2-docs-text-panel">
                  <span className="k2-label">{engineLabel(current?.engine ?? "")}{typeof current?.confidence === "number" ? ` · уверенность ${Math.round(current.confidence * 100)}%` : ""}</span>
                  {current?.text ? (
                    <pre className="k2-docs-text">{current.text}</pre>
                  ) : (
                    <div className="k2-empty-inline">
                      <p>На этой странице нет текстового слоя.</p>
                      <button type="button" className="k2-btn is-small" onClick={() => void ocr()} disabled={Boolean(busy)}>Распознать страницу</button>
                    </div>
                  )}
                </div>
              </div>
            </>
          )}
        </section>
      </div>
    </>
  );
}
