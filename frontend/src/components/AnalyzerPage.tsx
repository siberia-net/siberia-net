import { useEffect, useRef, useState } from "react";
import { ContourBand } from "./ContourBand";
import {
  analyzeDemo,
  analyzeFile,
  analyzeObjectsDemo,
  analyzeObjectsFile,
  getAnalysis,
  getArchive,
  getHealth,
  type Analysis,
  type ArchiveItem,
} from "../lib/api";
import { CATEGORY_RU, percent, shortDate } from "../lib/format";
import { DEMO_IMAGES, type LayerMode } from "../lib/layers";
import { revealMedia } from "../lib/reveal";
import { ObjectWorkspace } from "./ObjectWorkspace";
import { ResultView } from "./ResultView";
import "../styles/kardon/analyzer.css";

type Mode = "fire" | "vegetation" | "objects";

type Props = {
  initialExample?: string | null;
};

type WorkingTask = "photo" | "demo" | "archive";

type Status = "idle" | "selected" | "working";

const ACCEPT = ".jpg,.jpeg,.png,.webp,.bmp,.tif,.tiff";
const EXTENSIONS = ["jpg", "jpeg", "png", "webp", "bmp", "tif", "tiff"];
const MAX_BYTES = 20 * 1024 * 1024;
const OBJECTS_DEMO = "/media/objects-street.webp";

const MODES: { id: Mode; label: string; hint: string }[] = [
  { id: "fire", label: "Дым и огонь", hint: "классификатор и рамки" },
  { id: "vegetation", label: "Растительность", hint: "RGB-индексы" },
  { id: "objects", label: "Объекты", hint: "люди и транспорт" },
];

function modeFromExample(example?: string | null): Mode {
  if (example === "objects") return "objects";
  if (example === "vegetation") return "vegetation";
  return "fire";
}

export function AnalyzerPage({ initialExample = null }: Props) {
  const [archive, setArchive] = useState<ArchiveItem[]>([]);
  const [archiveReady, setArchiveReady] = useState(false);
  const [analysis, setAnalysis] = useState<Analysis | null>(null);
  const [status, setStatus] = useState<Status>("idle");
  const [error, setError] = useState<string | null>(null);
  const [apiOffline, setApiOffline] = useState(false);
  const [modelsMissing, setModelsMissing] = useState(false);
  const [objectsMissing, setObjectsMissing] = useState(false);
  const [healthReady, setHealthReady] = useState(false);
  const [mode, setMode] = useState<Mode>(() => modeFromExample(initialExample));
  const [fileName, setFileName] = useState("");
  const [preview, setPreview] = useState<string | null>(null);
  const [dragging, setDragging] = useState(false);
  const [search, setSearch] = useState("");
  const [category, setCategory] = useState("all");
  const [file, setFile] = useState<File | null>(null);
  const [workingTask, setWorkingTask] = useState<WorkingTask>("photo");
  const previewRef = useRef<string | null>(null);
  const fileInput = useRef<HTMLInputElement | null>(null);
  const autoRan = useRef(false);
  const working = status === "working";

  const focusResult = () => {
    if (!window.matchMedia("(max-width: 820px)").matches) return;
    const reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    window.setTimeout(() => {
      const panel = document.getElementById("result-panel");
      panel?.scrollIntoView({ behavior: reduced ? "auto" : "smooth", block: "start" });
      const heading = panel?.querySelector<HTMLElement>(".result-head h1, .result-empty h1, .objects-head h1");
      heading?.focus({ preventScroll: true });
    }, 80);
  };

  const refreshArchive = async () => {
    try {
      const response = await getArchive();
      setArchive(response.items);
    } catch {
      // the explicit API error banner covers this
    } finally {
      setArchiveReady(true);
    }
  };

  useEffect(() => {
    let cancelled = false;
    Promise.allSettled([getHealth(), getArchive()]).then(([health, archiveResult]) => {
      if (cancelled) return;
      if (health.status === "fulfilled") {
        setModelsMissing(!health.value.models_present);
        setObjectsMissing(health.value.objects_model_present === false);
      } else {
        setApiOffline(true);
      }
      setHealthReady(true);
      if (archiveResult.status === "fulfilled") setArchive(archiveResult.value.items);
      setArchiveReady(true);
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

  const workingPhoto = workingTask === "demo"
    ? mode === "objects" ? OBJECTS_DEMO : DEMO_IMAGES.original
    : workingTask === "photo" ? preview : null;

  const run = async (demo = false) => {
    setError(null);
    setWorkingTask(demo ? "demo" : "photo");
    setStatus("working");
    try {
      let result: Analysis | null = null;
      if (mode === "objects") {
        if (!file && !demo) {
          setError("Сначала выберите кадр.");
          setStatus("idle");
          return;
        }
        result = demo ? await analyzeObjectsDemo() : await analyzeObjectsFile(file as File);
      } else {
        result = demo ? await analyzeDemo() : file ? await analyzeFile(file) : null;
      }
      if (!result) {
        setError("Сначала выберите кадр.");
        setStatus("idle");
        return;
      }
      const showResult = () => {
        setAnalysis(result);
        setStatus("idle");
        if (demo) {
          setFileName(mode === "objects" ? "Пример: улица с людьми и транспортом" : "Демонстрационный кадр D-Fire");
          setPreviewUrl(null);
        }
      };
      if (document.querySelector(".analysis-working-photo")) await revealMedia("analysis", showResult);
      else showResult();
      await refreshArchive();
      focusResult();
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Не удалось выполнить анализ.");
      setStatus(file ? "selected" : "idle");
    }
  };

  useEffect(() => {
    if (!initialExample || autoRan.current || !healthReady) return;
    autoRan.current = true;
    if (initialExample === "objects" && objectsMissing) return;
    void run(true);
    // run once for the deep link that opened this screen
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [initialExample, healthReady]);

  const openItem = async (item: ArchiveItem) => {
    setError(null);
    setWorkingTask("archive");
    setStatus("working");
    try {
      const result = await getAnalysis(item.analysis_id);
      setAnalysis(result);
      setFile(null);
      setMode(result.category === "objects" ? "objects" : "fire");
      setFileName(result.source_id || "архивный кадр");
      setPreviewUrl(null);
      setStatus("idle");
      focusResult();
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Не удалось открыть запись.");
      setStatus("idle");
    }
  };

  const chooseMode = (next: Mode) => {
    if (next === mode) return;
    setMode(next);
    setError(null);
    setAnalysis(null);
    if (file) {
      setStatus("selected");
    } else {
      setStatus("idle");
      setFileName("");
      setPreviewUrl(null);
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

  const resultLayer: LayerMode | undefined = mode === "vegetation" ? "vegetation" : undefined;
  const objectsDemo = "/media/objects-street.webp";
  const demoOverlay = mode === "objects"
    ? null
    : mode === "vegetation" ? DEMO_IMAGES.vegetation : DEMO_IMAGES.frames;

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
            <b>{archiveReady ? archive.length : "—"}</b>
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
              {!archiveReady
                ? "Загрузка архива…"
                : archive.length === 0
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
                  <img src={item.thumb_url || item.image_url} alt="" loading="lazy" decoding="async" />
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

      </aside>

      <section className="main-panel" id="result-panel" aria-label="Результат анализа">
        <div className="analyzer-modes" role="group" aria-label="Режим анализа">
          <span className="mono analyzer-modes-label">Режим</span>
          {MODES.map((item) => (
            <button
              type="button"
              key={item.id}
              className={mode === item.id ? "is-active" : ""}
              aria-pressed={mode === item.id}
              onClick={() => chooseMode(item.id)}
            >
              <b>{item.label}</b>
              <small>{item.hint}</small>
            </button>
          ))}
        </div>

        {apiOffline && (
          <div className="error-box" style={{ marginBottom: 22 }}>
            <b>Сервер анализа не запущен.</b> Запустите{" "}
            <code>START_WEB.bat</code> и обновите страницу. Интерфейс открывается,
            но инференция недоступна.
          </div>
        )}
        {modelsMissing && mode !== "objects" && (
          <div className="error-box" style={{ marginBottom: 22 }}>
            <b>ML-модели не найдены.</b> Доступен только индексный анализ
            растительности. Запустите <code>python tools/fetch_model.py --all</code>.
          </div>
        )}
        {objectsMissing && mode === "objects" && (
          <div className="error-box" style={{ marginBottom: 22 }}>
            <b>Детектор объектов недоступен.</b> Не найдены веса{" "}
            <code>models/yolos_tiny.onnx</code>. Остальные режимы работают.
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
          analysis.category === "objects" ? (
            <ObjectWorkspace
              analysis={analysis}
              source={fileName || analysis.source_id}
              onReset={resetToEmpty}
            />
          ) : (
            <ResultView
              analysis={analysis}
              source={fileName || analysis.source_id}
              onReset={resetToEmpty}
              initialLayer={resultLayer}
            />
          )
        )}

        {!working && !analysis && status === "selected" && preview && (
          <div className="result-empty analyzer-empty">
            <div className="analyzer-empty-copy">
              <h1 tabIndex={-1} className="display display-lg">
                {mode === "objects" ? "Кадр готов" : "Фото готово"}
              </h1>
              <p>
                {mode === "objects"
                  ? "Запустите детектор: он найдёт людей и транспорт и построит рамки. Результат откроется здесь."
                  : "Запустите анализ. Результат откроется здесь вместе со слоями и отчётом."}
              </p>
              <div className="analyzer-empty-actions">
                <button className="btn btn-primary" onClick={() => run(false)} disabled={working}>
                  {mode === "objects" ? "Найти объекты" : "Анализировать фото"}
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
          <div className="result-empty analyzer-empty analyzer-idle instrument-rise">
            <ContourBand tone="pollen" className="analyzer-idle-band" seed={17} />
            <div className="analyzer-empty-copy analyzer-entry">
              <div className="analyzer-entry-copy">
                <h1 tabIndex={-1} className="display display-lg">
                  {mode === "objects" ? "Люди и транспорт" : "Анализ фотографий"}
                </h1>
                <p>
                  {mode === "objects"
                    ? "Загрузите отдельное гражданское фото или откройте подготовленный пример. Детектор покажет рамки и уверенность для каждого класса."
                    : mode === "vegetation"
                      ? "Проверьте, какую часть кадра занимает растительность по RGB-индексам."
                      : "Проверьте, где на кадре видны дым, огонь и растительность."}
                </p>
                <button
                  type="button"
                  onClick={() => fileInput.current?.click()}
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
                </button>
                <small>Анализ выполняется на вашем компьютере.</small>
              </div>
              <button
                className="analyzer-demo-preview"
                onClick={() => run(true)}
                disabled={working || (mode === "objects" && objectsMissing)}
              >
                <span className="analyzer-demo-image" aria-hidden="true">
                  <img
                    src={mode === "objects" ? objectsDemo : DEMO_IMAGES.original}
                    alt=""
                    width={mode === "objects" ? 1600 : 1280}
                    height={mode === "objects" ? 929 : 960}
                  />
                  {demoOverlay && (
                    <img className="analyzer-demo-overlay" src={demoOverlay} alt="" width="1280" height="960" />
                  )}
                </span>
                <span className="analyzer-demo-label">
                  <span>
                    Открыть пример
                    <small>
                      {mode === "objects" ? "Улица: люди и транспорт" : mode === "vegetation" ? "Растительность по RGB" : "Дым на склоне"}
                    </small>
                  </span>
                  <svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor"><path d="M4 12h15m-6-6 6 6-6 6" /></svg>
                </span>
              </button>
            </div>
          </div>
        )}

      </section>
    </main>
  );
}