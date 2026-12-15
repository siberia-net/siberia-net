import { useCallback, useEffect, useRef, useState } from "react";
import { ContourBand } from "./ContourBand";
import {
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
  type KardonDocument,
  type SearchHit,
} from "../lib/api";
import { shortDate } from "../lib/format";
import "../styles/kardon/documents.css";

const ENGINE_RU: Record<string, string> = {
  "pdf-text": "текстовый слой PDF",
  ollama: "локальный OCR",
  rapidocr: "RapidOCR",
};

function engineLabel(engine: string) {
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

export function DocumentsPage() {
  const [items, setItems] = useState<KardonDocument[]>([]);
  const [activeId, setActiveId] = useState("");
  const [document, setDocument] = useState<KardonDocument | null>(null);
  const [page, setPage] = useState(0);
  const [capabilities, setCapabilities] = useState<Capabilities | null>(null);
  const [templates, setTemplates] = useState<Array<{ id: string; name: string }>>([]);
  const [templateId, setTemplateId] = useState("doc-standard");
  const [query, setQuery] = useState("");
  const [hits, setHits] = useState<SearchHit[] | null>(null);
  const [searchMode, setSearchMode] = useState("");
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [ocrOnUpload, setOcrOnUpload] = useState(false);
  const [dragOver, setDragOver] = useState(false);
  const input = useRef<HTMLInputElement>(null);

  const refresh = useCallback(async () => {
    try {
      const response = await listDocuments();
      setItems(response.documents);
      return response.documents;
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Не удалось получить список документов.");
      return [];
    }
  }, []);

  const open = useCallback(async (id: string) => {
    setActiveId(id);
    setPage(0);
    setNotice("");
    try {
      setDocument(await getDocument(id));
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Документ не открылся.");
    }
  }, []);

  useEffect(() => {
    void refresh().then((list) => {
      if (list.length > 0) void open(list[0].id);
    });
    void getCapabilities()
      .then(setCapabilities)
      .catch(() => undefined);
    void getEngineTemplates()
      .then((response) => setTemplates(response.templates.filter((item) => !item.source)))
      .catch(() => undefined);
  }, [open, refresh]);

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if (!document || event.target instanceof HTMLInputElement || event.target instanceof HTMLTextAreaElement) return;
      if (event.key === "ArrowLeft" && page > 0) setPage((value) => value - 1);
      if (event.key === "ArrowRight" && page < document.pages - 1) setPage((value) => value + 1);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [document, page]);

  async function addFiles(files: FileList | File[]) {
    const list = Array.from(files);
    if (list.length === 0) return;
    setError("");
    setNotice("");
    let last = "";
    for (const [index, file] of list.entries()) {
      setBusy(`Загрузка ${index + 1} из ${list.length}: ${file.name}`);
      try {
        const created = await uploadDocument(file, file.name, ocrOnUpload);
        last = created.id;
      } catch (cause) {
        setError(cause instanceof Error ? cause.message : `Файл ${file.name} не принят.`);
      }
    }
    setBusy("");
    await refresh();
    if (last) {
      await open(last);
      setNotice("Документ добавлен. Текст ищется поиском, обрезанные реквизиты видно ниже.");
    }
  }

  async function ocr() {
    if (!document) return;
    setBusy("Распознавание страниц…");
    setError("");
    try {
      const result = await runDocumentOcr(document.id, null, 3);
      const updated = await getDocument(document.id);
      setDocument(updated);
      if (result.processed > 0) {
        setNotice(`Распознано страниц: ${result.processed}. Осталось: ${result.remaining}.`);
      } else {
        setNotice(result.results[0]?.reason || "OCR-движок недоступен на этом компьютере.");
      }
      await refresh();
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "OCR не выполнился.");
    } finally {
      setBusy("");
    }
  }

  async function report() {
    if (!document) return;
    setBusy("Сборка отчёта…");
    setError("");
    try {
      const result = await renderDocumentReport(document.id, templateId);
      setNotice(`Отчёт готов: ${result.engine === "typst" ? "Typst" : "встроенный PDF"}, ${(result.bytes / 1024).toFixed(0)} КБ.`);
      window.open(result.pdf, "_blank", "noopener");
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Отчёт не собрался.");
    } finally {
      setBusy("");
    }
  }

  async function remove() {
    if (!document) return;
    if (!window.confirm(`Удалить «${document.title}» вместе с распознанным текстом?`)) return;
    setBusy("Удаление…");
    try {
      await deleteDocument(document.id);
      setDocument(null);
      setActiveId("");
      const list = await refresh();
      if (list.length > 0) await open(list[0].id);
      setNotice("Документ удалён.");
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Удаление не выполнилось.");
    } finally {
      setBusy("");
    }
  }

  async function search(event: React.FormEvent) {
    event.preventDefault();
    const text = query.trim();
    if (!text) {
      setHits(null);
      setSearchMode("");
      return;
    }
    setBusy("Поиск…");
    setError("");
    try {
      const response = await searchHybrid(text, 20);
      setHits(response.results);
      setSearchMode(
        response.mode === "hybrid"
          ? "слова и смысл"
          : response.degraded
            ? "только слова: модель смысла недоступна"
            : "только слова",
      );
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Поиск не выполнился.");
    } finally {
      setBusy("");
    }
  }

  const current = document?.content?.[page];
  const pending = document?.content?.filter((item) => item.status === "pending").length ?? 0;

  return (
    <main className="docs" id="documents-main">
      <div className="docs-shell">
        <header className="docs-head instrument-rise">
          <ContourBand tone="steel" className="docs-head-band" seed={5} flip />
          <div>
            <p className="docs-kicker">Офлайн · без облака</p>
            <h1>Документы</h1>
            <p className="docs-lead">
              Сканы актов, журналов и пояснительных записок становятся текстом: поиск по словам и смыслу,
              реквизиты, страница рядом с распознанным фрагментом и отчёт по шаблону.
            </p>
          </div>
          {capabilities && (
            <dl className="docs-status">
              <div>
                <dt>OCR</dt>
                <dd>{capabilities.ocr.available ? capabilities.ocr.model || capabilities.ocr.engine : "недоступен"}</dd>
              </div>
              <div>
                <dt>Смысловой поиск</dt>
                <dd>{capabilities.search.model_present ? capabilities.search.model : "только слова"}</dd>
              </div>
              <div>
                <dt>Модели</dt>
                <dd>
                  {capabilities.models.present} из {capabilities.models.tracked}
                  {capabilities.models.mismatch > 0
                    ? ` · ${capabilities.models.mismatch} расхождений`
                    : capabilities.models.ok > 0
                      ? ` · проверено ${capabilities.models.ok}`
                      : " · хэши не проверены"}
                </dd>
              </div>
            </dl>
          )}
        </header>

        <div
          className={`docs-drop${dragOver ? " is-over" : ""}`}
          onDragOver={(event) => {
            event.preventDefault();
            setDragOver(true);
          }}
          onDragLeave={() => setDragOver(false)}
          onDrop={(event) => {
            event.preventDefault();
            setDragOver(false);
            void addFiles(event.dataTransfer.files);
          }}
        >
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
          <button type="button" className="docs-pick" onClick={() => input.current?.click()}>
            Выбрать PDF или скан
          </button>
          <p>или перетащите файлы сюда. Лимит 60 МБ на файл, до 300 страниц.</p>
          <label className="docs-check">
            <input type="checkbox" checked={ocrOnUpload} onChange={(event) => setOcrOnUpload(event.target.checked)} />
            Распознать первые страницы сразу
          </label>
        </div>

        {busy && <p className="docs-busy" role="status">{busy}</p>}
        {error && <p className="docs-error" role="alert">{error}</p>}
        {notice && <p className="docs-notice" role="status">{notice}</p>}

        <div className="docs-body">
          <aside className="docs-list" aria-label="Документы">
            <form className="docs-search" onSubmit={search} role="search">
              <input
                type="search"
                value={query}
                onChange={(event) => setQuery(event.target.value)}
                placeholder="Найти по тексту или смыслу"
                aria-label="Поиск по документам"
              />
              <button type="submit">Найти</button>
            </form>
            {hits !== null ? (
              <div className="docs-hits">
                <p className="docs-hits-mode">{searchMode}</p>
                {hits.length === 0 && <p className="docs-hint">Ничего не найдено.</p>}
                <ul>
                  {hits.map((hit, index) => {
                    const docId = hit.doc_id?.split("#")[0] ?? "";
                    const known = items.some((item) => item.id === docId);
                    return (
                      <li key={`${hit.doc_id}-${index}`}>
                        {known ? (
                          <button type="button" onClick={() => void open(docId)}>
                            <strong>{hit.title || docId}</strong>
                            {hit.snippet && <span>{hit.snippet}</span>}
                          </button>
                        ) : (
                          <a href={hit.url || "#"}>{hit.title || hit.doc_id}</a>
                        )}
                      </li>
                    );
                  })}
                </ul>
                <button
                  type="button"
                  className="docs-clear"
                  onClick={() => {
                    setQuery("");
                    setHits(null);
                  }}
                >
                  Сбросить поиск
                </button>
              </div>
            ) : (
              <ul className="docs-items">
                {items.length === 0 && <li className="docs-hint">Пока пусто. Добавьте первый скан.</li>}
                {items.map((item) => (
                  <li key={item.id}>
                    <button
                      type="button"
                      className={item.id === activeId ? "is-active" : ""}
                      onClick={() => void open(item.id)}
                      aria-current={item.id === activeId ? "true" : undefined}
                    >
                      <strong>{item.title}</strong>
                      <span>
                        {item.pages} стр. · {item.text_chars.toLocaleString("ru-RU")} симв.
                      </span>
                      <span className="docs-item-meta">
                        {engineLabel(item.engine)} · {shortDate(item.created_at)}
                      </span>
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </aside>

          <section className="docs-detail" aria-live="polite">
            {!document ? (
              <p className="docs-placeholder">Выберите документ слева или добавьте новый.</p>
            ) : (
              <>
                <div className="docs-detail-head">
                  <div>
                    <h2>{document.title}</h2>
                    <p>
                      {document.filename} · {document.pages} стр. · {engineLabel(document.engine)}
                    </p>
                  </div>
                  <div className="docs-actions">
                    <button type="button" onClick={() => void ocr()} disabled={Boolean(busy)}>
                      {pending > 0 ? `Распознать (${pending})` : "Распознать заново"}
                    </button>
                    <select value={templateId} onChange={(event) => setTemplateId(event.target.value)} aria-label="Шаблон отчёта">
                      {templates.map((template) => (
                        <option key={template.id} value={template.id}>
                          {template.name}
                        </option>
                      ))}
                    </select>
                    <button type="button" onClick={() => void report()} disabled={Boolean(busy)}>
                      Отчёт PDF
                    </button>
                    <a href={`/api/documents/${document.id}/text`} download={`${document.id}.txt`}>
                      Текст
                    </a>
                    <button type="button" className="docs-remove" onClick={() => void remove()} disabled={Boolean(busy)}>
                      Удалить
                    </button>
                  </div>
                </div>

                {requisites(document).length > 0 && (
                  <dl className="docs-requisites">
                    {requisites(document).map(([key, value]) => (
                      <div key={key}>
                        <dt>{key}</dt>
                        <dd>{value}</dd>
                      </div>
                    ))}
                  </dl>
                )}

                <div className="docs-viewer">
                  <figure className="docs-page">
                    <img
                      src={`/api/documents/${document.id}/pages/${page}`}
                      alt={`Страница ${page + 1} документа «${document.title}»`}
                      loading="lazy"
                    />
                    <figcaption>
                      <button type="button" onClick={() => setPage((value) => Math.max(0, value - 1))} disabled={page === 0}>
                        ←
                      </button>
                      <span>
                        стр. {page + 1} из {document.pages}
                      </span>
                      <button
                        type="button"
                        onClick={() => setPage((value) => Math.min(document.pages - 1, value + 1))}
                        disabled={page >= document.pages - 1}
                      >
                        →
                      </button>
                    </figcaption>
                  </figure>

                  <div className="docs-text-panel">
                    <div className="docs-text-head">
                      <span>{engineLabel(current?.engine ?? "")}</span>
                      {typeof current?.confidence === "number" && (
                        <span>уверенность {(current.confidence * 100).toFixed(0)}%</span>
                      )}
                    </div>
                    {current?.text ? (
                      <pre className="docs-text">{current.text}</pre>
                    ) : (
                      <div className="docs-unrecognized">
                        <p>На этой странице нет текстового слоя.</p>
                        <button type="button" onClick={() => void ocr()} disabled={Boolean(busy)}>
                          Распознать страницу
                        </button>
                      </div>
                    )}
                  </div>
                </div>
              </>
            )}
          </section>
        </div>
      </div>
    </main>
  );
}