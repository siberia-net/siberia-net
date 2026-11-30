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
import { ResultView } from "./ResultView";

type Props = {
  onNavigate: (path: string) => void;
};

type Status = "idle" | "selected" | "working";

const ACCEPT = ".jpg,.jpeg,.png,.webp,.bmp,.tif,.tiff";
const EXTENSIONS = ["jpg", "jpeg", "png", "webp", "bmp", "tif", "tiff"];
const MAX_BYTES = 20 * 1024 * 1024;

export function AnalyzerPage({ onNavigate }: Props) {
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
  const working = status === "working";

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

  const run = async (demo = false) => {
    setError(null);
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
      if (window.matchMedia("(max-width: 820px)").matches) {
        window.setTimeout(() => {
          document.getElementById("result-panel")?.scrollIntoView({ behavior: "smooth" });
        }, 120);
      }
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Не удалось выполнить анализ.");
      setStatus(file ? "selected" : "idle");
    }
  };

  const openItem = async (item: ArchiveItem) => {
    setError(null);
    setStatus("working");
    try {
      const result = await getAnalysis(item.analysis_id);
      setAnalysis(result);
      setFile(null);
      setFileName(result.source_id || "архивный кадр");
      setPreviewUrl(null);
      setStatus("idle");
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Не удалось открыть запись.");
      setStatus("idle");
    }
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
      <aside className="side" aria-label="Загрузка и архив">
        <div className="side-section">
          <div className="side-title mono">
            <span>Новый кадр</span>
            <b>локально</b>
          </div>

          <label
            className={`drop ${dragging ? "is-over" : ""}`}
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
            <input
              type="file"
              accept={ACCEPT}
              onChange={(event) => {
                const selected = event.target.files?.[0];
                if (selected) acceptFile(selected);
              }}
            />
            <strong>Перетащите фотографию</strong>
            <span>JPG · PNG · WEBP · TIFF / до 20 МБ</span>
          </label>

          {preview && (
            <div className="preview">
              <img src={preview} alt="Выбранный кадр" />
              <div className="preview-meta">
                <span>{fileName}</span>
                <span>готов к анализу</span>
              </div>
            </div>
          )}

          <div className="side-actions">
            <button
              className="btn btn-primary"
              onClick={() => run(false)}
              disabled={!file || working}
            >
              {working ? "Анализ идёт" : "Проанализировать"}
            </button>
            <button className="btn" onClick={() => run(true)} disabled={working}>
              Демонстрационный кадр
            </button>
          </div>
        </div>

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
            <div className="mono muted">Локальная инференция</div>
            <div className="scan-line" />
            <div className="loading-steps">
              <span>Кадр принят и проверен</span>
              <span>Модели выполняются на CPU</span>
              <span>Собирается отчёт и аннотация</span>
            </div>
            <p className="muted" style={{ fontSize: 12, maxWidth: 460, margin: 0 }}>
              Время зависит от размера кадра и доступных моделей. Изображение не
              покидает компьютер.
            </p>
          </div>
        )}

        {!working && analysis && <ResultView analysis={analysis} />}

        {!working && !analysis && status === "selected" && preview && (
          <div className="result-empty">
            <div>
              <h1 className="display display-lg" style={{ marginBottom: 18 }}>
                Готов к <em>анализу</em>
              </h1>
              <p>
                Запустите модели или выберите другой кадр. Результат появится здесь
                вместе с рамками, вероятностями и отчётом.
              </p>
              <button className="btn btn-primary" onClick={() => run(false)}>
                Запустить анализ
              </button>
            </div>
          </div>
        )}

        {!working && !analysis && status !== "selected" && (
          <div className="result-empty">
            <div>
              <h1 className="display display-lg" style={{ marginBottom: 18 }}>
                Один кадр.
                <br />
                <em>Без облака.</em>
              </h1>
              <p>
                Загрузите фотографию или откройте демонстрационный кадр. KARDON
                покажет заключение, реальные рамки, растительность и ограничения
                моделей.
              </p>
              <button className="btn btn-primary" onClick={() => run(true)}>
                Открыть демонстрационный кадр
              </button>
            </div>
          </div>
        )}

        <footer className="footer" style={{ marginTop: 36 }}>
          <span>
            <span className="brand-word">KARDON</span> · локальный анализ изображений
          </span>
          <button className="btn btn-ghost" onClick={() => onNavigate("/")}>
            О проекте
          </button>
        </footer>
      </section>
    </main>
  );
}
