import { useEffect, useRef, useState } from "react";
import {
  analyzeDemo,
  analyzeFile,
  getAnalysis,
  getArchive,
  getHealth,
  type Analysis,
  type ArchiveItem,
} from "../lib/api";
import { CATEGORY_RU, percent, shortDate } from "../lib/format";
import { DEMO_IMAGES } from "../lib/layers";
import { ResultView } from "./ResultView";

type Props = Record<string, never>;

type WorkingTask = "photo" | "demo" | "archive";

type Status = "idle" | "selected" | "working";

const ACCEPT = ".jpg,.jpeg,.png,.webp,.bmp,.tif,.tiff";
const EXTENSIONS = ["jpg", "jpeg", "png", "webp", "bmp", "tif", "tiff"];
const MAX_BYTES = 20 * 1024 * 1024;

export function AnalyzerPage(_props: Props) {
  const [archive, setArchive] = useState<ArchiveItem[]>([]);
  const [analysis, setAnalysis] = useState<Analysis | null>(null);
  const [status, setStatus] = useState<Status>("idle");
  const [error, setError] = useState<string | null>(null);
  const [apiOffline, setApiOffline] = useState(false);
  const [modelsMissing, setModelsMissing] = useState(false);
  const [fileName, setFileName] = useState("");
  const [preview, setPreview] = useState<string | null>(null);
  const [dragging, setDragging] = useState(false);
  const [search, setSearch] = useState("");
  const [category, setCategory] = useState("all");
  const [file, setFile] = useState<File | null>(null);
  const previewRef = useRef<string | null>(null);
  const fileInput = useRef<HTMLInputElement | null>(null);
  const working = status === "working";

  const focusResult = () => {
    if (!window.matchMedia("(max-width: 820px)").matches) return;
    const reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    window.setTimeout(() => {
      const panel = document.getElementById("result-panel");
      panel?.scrollIntoView({ behavior: reduced ? "auto" : "smooth", block: "start" });
      const heading = panel?.querySelector<HTMLElement>(".result-head h1, .result-empty h1");
      heading?.focus({ preventScroll: true });
    }, 80);
  };

  const refreshArchive = async () => {
    try {
      const response = await getArchive();
      setArchive(response.items);
    } catch {
      // the explicit API error banner covers this
    }
  };

  useEffect(() => {
    let cancelled = false;
    Promise.allSettled([getHealth(), getArchive()]).then(([health, archiveResult]) => {
      if (cancelled) return;
      if (health.status === "fulfilled") {
        setModelsMissing(!health.value.models_present);
      } else {
        setApiOffline(true);
      }
      if (archiveResult.status === "fulfilled") setArchive(archiveResult.value.items);
    });
    return () => {
      cancelled = true;
      if (previewRef.current) URL.revokeObjectURL(previewRef.current);
    };
  }, []);

  const setPreviewUrl = (url: string | null) => {
    if (previewRef.current) URL.revokeObjectURL(previewRef.current);
    previewRef.current = url;
    setPreview(url);
  };

  const acceptFile = (candidate: File) => {
    setError(null);
    if (candidate.size > MAX_BYTES) {
      setError("Файл больше 20 МБ. Уменьшите кадр и попробуйте снова.");
      return;
    }
    const extension = (candidate.name.split(".").pop() || "").toLowerCase();
    if (!candidate.type.startsWith("image/") && !EXTENSIONS.includes(extension)) {
      setError("Поддерживаются JPG, PNG, WEBP, BMP и TIFF.");
      return;
    }
    setFile(candidate);
    setFileName(candidate.name);
    setAnalysis(null);
    setStatus("selected");
    setPreviewUrl(URL.createObjectURL(candidate));
  };

  const [workingTask, setWorkingTask] = useState<WorkingTask>("photo");
  const workingPhoto = workingTask === "demo" ? DEMO_IMAGES.original : workingTask === "photo" ? preview : null;

  const run = async (demo = false) => {
    setError(null);
    setWorkingTask(demo ? "demo" : "photo");
    setStatus("working");
    try {
      const result = demo ? await analyzeDemo() : file ? await analyzeFile(file) : null;
      if (!result) {
        setError("Сначала выберите кадр.");
        setStatus("idle");
        return;
      }
      setAnalysis(result);
      setStatus("idle");
      if (demo) {
        setFileName("Демонстрационный кадр D-Fire");
        setPreviewUrl(null);
      }
      await refreshArchive();
      focusResult();
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Не удалось выполнить анализ.");
      setStatus(file ? "selected" : "idle");
    }
  };

  const openItem = async (item: ArchiveItem) => {
    setError(null);
    setWorkingTask("archive");
    setStatus("working");
    try {
      const result = await getAnalysis(item.analysis_id);
      setAnalysis(result);
      setFile(null);
      setFileName(result.source_id || "архивный кадр");
      setPreviewUrl(null);
      setStatus("idle");
      focusResult();
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Не удалось открыть запись.");
      setStatus("idle");
    }
  };

  const resetToEmpty = () => {
    setAnalysis(null);
    setFile(null);
    setFileName("");
    setError(null);
    setStatus("idle");
    setPreviewUrl(null);
  };

  const categories = Array.from(new Set(archive.map((item) => item.category)));
  const filtered = archive.filter((item) => {
    if (category !== "all" && item.category !== category) return false;
    if (!search.trim()) return true;
    const haystack = `${item.source_id} ${item.analysis_id} ${CATEGORY_RU[item.category] || ""}`;
    return haystack.toLowerCase().includes(search.trim().toLowerCase());
  });

  return (
    <main className="app-shell" id="analyzer">
      <input
        ref={fileInput}
        id="analyzer-file"
        type="file"
        accept={ACCEPT}
        hidden
        onChange={(event) => {
          const selected = event.target.files?.[0];
          if (selected) acceptFile(selected);
        }}
      />
      <aside className="side" aria-label="Архив">
        <div className="side-section">
          <div className="side-title mono">
            <span>Архив</span>
            <b>{archive.length}</b>
          </div>
          <div className="archive-search">
            <input
              className="input"
              placeholder="Поиск по кадру"
              value={search}
              onChange={(event) => setSearch(event.target.value)}
              aria-label="Поиск в архиве"
            />
            <select
              className="select"
              value={category}
              onChange={(event) => setCategory(event.target.value)}
              aria-label="Фильтр по заключению"
            >
              <option value="all">Все</option>
              {categories.map((value) => (
                <option key={value} value={value}>
                  {CATEGORY_RU[value] || value}
                </option>
              ))}
            </select>
          </div>

          {filtered.length === 0 ? (
            <p className="empty-small">
              {archive.length === 0
                ? "Записей пока нет. Первый анализ появится здесь."
                : "По фильтру ничего не найдено."}
            </p>
          ) : (
            <div className="archive-list">
              {filtered.map((item) => (
                <button
                  key={item.analysis_id}
                  className={`archive-item ${analysis?.analysis_id === item.analysis_id ? "is-active" : ""}`}
                  onClick={() => openItem(item)}
                >
                  <img src={item.image_url} alt="" loading="lazy" />
                  <span className="meta">
                    <b>{CATEGORY_RU[item.category] || item.category}</b>
                    <span>
                      {shortDate(item.created_at)} · {item.source_id || "кадр"}
                    </span>
                  </span>
                  <span className="conf">{percent(item.confidence, 0)}</span>
                </button>
              ))}
            </div>
          )}
        </div>

        <p className="side-note">
          Изображения обрабатываются на этом компьютере. Сеть нужна только для
          загрузки страницы.
        </p>
      </aside>

      <section className="main-panel" id="result-panel" aria-label="Результат анализа">
        {apiOffline && (
          <div className="error-box" style={{ marginBottom: 22 }}>
            <b>Сервер анализа не запущен.</b> Запустите{" "}
            <code>START_WEB.bat</code> и обновите страницу. Интерфейс открывается,
            но инференция недоступна.
          </div>
        )}
        {modelsMissing && (
          <div className="error-box" style={{ marginBottom: 22 }}>
            <b>ML-модели не найдены.</b> Доступен только индексный анализ
            растительности. Запустите <code>python tools/fetch_model.py --all</code>.
          </div>
        )}
        {error && (
          <div className="error-box" role="alert" style={{ marginBottom: 22 }}>
            <b>Не получилось.</b> {error}
          </div>
        )}

        {working && (
          <div className="result-loading" role="status" aria-live="polite">
            <p>{workingTask === "archive" ? "Открываем запись…" : "Анализируем фото…"}</p>
            {workingPhoto && (
              <div className="analysis-working-photo" aria-hidden="true">
                <img src={workingPhoto} alt="" />
              </div>
            )}
          </div>
        )}

        {!working && analysis && (
          <div className="result-toolbar">
            <span className="mono">{fileName || analysis.source_id || "архивный кадр"}</span>
            <button className="btn btn-small" onClick={resetToEmpty}>
              Новый кадр
            </button>
          </div>
        )}

        {!working && analysis && <ResultView analysis={analysis} />}

        {!working && !analysis && status === "selected" && preview && (
          <div className="result-empty analyzer-empty">
            <div className="analyzer-empty-copy">
              <h1 tabIndex={-1} className="display display-lg">
                Фото готово
              </h1>
              <p>
                Запустите анализ. Результат откроется здесь вместе со слоями и
                отчётом.
              </p>
              <div className="analyzer-empty-actions">
                <button className="btn btn-primary" onClick={() => run(false)} disabled={working}>
                  Анализировать фото
                </button>
                <button className="btn" onClick={() => fileInput.current?.click()}>
                  Другой кадр
                </button>
              </div>
            </div>
            <figure className="analyzer-plate">
              <img src={preview} alt="Выбранный кадр" />
              <figcaption className="mono">{fileName}</figcaption>
            </figure>
          </div>
        )}

        {!working && !analysis && status !== "selected" && (
          <div className="result-empty analyzer-empty analyzer-idle">
            <div className="analyzer-empty-copy">
              <h1 tabIndex={-1} className="display display-lg">
                Анализ фотографий
              </h1>
              <p>Проверьте, где на кадре видны дым, огонь и растительность.</p>
              <div className="analyzer-entry">
                <label
                  htmlFor="analyzer-file"
                  className={`drop analyzer-drop ${dragging ? "is-over" : ""}`}
                  onDragOver={(event) => {
                    event.preventDefault();
                    setDragging(true);
                  }}
                  onDragLeave={() => setDragging(false)}
                  onDrop={(event) => {
                    event.preventDefault();
                    setDragging(false);
                    const dropped = event.dataTransfer.files[0];
                    if (dropped) acceptFile(dropped);
                  }}
                >
                  <svg viewBox="0 0 24 24" width="26" height="26" fill="none" stroke="currentColor" strokeWidth="1.5" aria-hidden="true">
                    <path d="M12 16V4m-5 5 5-5 5 5M4 16v4h16v-4" />
                  </svg>
                  <strong>Выбрать фото</strong>
                  <span>Можно перетащить сюда. JPG, PNG, WebP, BMP, TIFF · до 20 МБ</span>
                </label>
                <button className="analyzer-demo-preview" onClick={() => run(true)} disabled={working}>
                  <span className="analyzer-demo-image" aria-hidden="true">
                    <img src={DEMO_IMAGES.original} alt="" width="1280" height="960" />
                    <img className="analyzer-demo-overlay" src={DEMO_IMAGES.frames} alt="" width="1280" height="960" />
                  </span>
                  <span className="analyzer-demo-label">
                    <span>Открыть пример<small>Дым на склоне</small></span>
                    <svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor"><path d="M4 12h15m-6-6 6 6-6 6" /></svg>
                  </span>
                </button>
              </div>
              <small>Анализ выполняется на вашем компьютере.</small>
            </div>
          </div>
        )}

        <footer className="footer" style={{ marginTop: 36 }}>
          <span>
            <span className="brand-word">KARDON</span> · локальный анализ изображений
          </span>
        </footer>
      </section>
    </main>
  );
}
