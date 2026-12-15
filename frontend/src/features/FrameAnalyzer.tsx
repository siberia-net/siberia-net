import { useEffect, useMemo, useRef, useState } from "react";
import {
  analyzeDemo,
  analyzeFile,
  analyzeObjectsDemo,
  analyzeObjectsFile,
  getArchive,
  type Analysis,
  type ArchiveItem,
} from "../lib/api";
import { friendlyError, formatDate, percent } from "../lib/format";
import { Disclosure, EmptyState, Icon, Notice, Spinner, type GoFn } from "./shared";

type Mode = "fire" | "vegetation" | "objects";
const MODES: Array<{ id: Mode; label: string; hint: string }> = [
  { id: "fire", label: "Дым и огонь", hint: "признаки на кадре" },
  { id: "vegetation", label: "Растительность", hint: "RGB-индексы, не NDVI" },
  { id: "objects", label: "Объекты", hint: "гражданские находки" },
];
const CATEGORY_LABEL: Record<string, string> = {
  fire_and_smoke: "Признаки огня и дыма",
  fire: "Признаки огня",
  smoke: "Признаки дыма",
  vegetation: "Растительность по RGB",
  objects: "Находки в кадре",
  clear: "Признаков не обнаружено",
  uncertain: "Неопределённый результат",
  unavailable: "Анализ недоступен",
};

function num(value: unknown): number | null {
  return typeof value === "number" && Number.isFinite(value) ? value : null;
}

export function FrameAnalyzer({ go, fieldId }: { go: GoFn; fieldId?: string }) {
  const [mode, setMode] = useState<Mode>("fire");
  const [archive, setArchive] = useState<ArchiveItem[]>([]);
  const [search, setSearch] = useState("");
  const [analysis, setAnalysis] = useState<Analysis | null>(null);
  const [preview, setPreview] = useState("");
  const [fileName, setFileName] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [dragging, setDragging] = useState(false);
  const input = useRef<HTMLInputElement>(null);
  const previewRef = useRef("");

  useEffect(() => {
    getArchive().then((data) => setArchive(data.items.slice(0, 30))).catch(() => undefined);
    return () => {
      if (previewRef.current) URL.revokeObjectURL(previewRef.current);
    };
  }, []);

  const setPreviewUrl = (url: string) => {
    if (previewRef.current) URL.revokeObjectURL(previewRef.current);
    previewRef.current = url;
    setPreview(url);
  };

  const pick = (candidate: File | undefined) => {
    if (!candidate) return;
    if (!candidate.type.startsWith("image/")) {
      setError("Нужен файл изображения: JPG, PNG, WebP, BMP или TIFF.");
      return;
    }
    if (candidate.size > 20 * 1024 * 1024) {
      setError("Файл больше 20 МБ. Уменьшите кадр.");
      return;
    }
    setFile(candidate);
    setFileName(candidate.name);
    setAnalysis(null);
    setError("");
    setPreviewUrl(URL.createObjectURL(candidate));
  };

  const chooseMode = (next: Mode) => {
    setMode(next);
    setAnalysis(null);
    setError("");
  };

  const run = async (demo: boolean) => {
    if (!demo && !file) {
      setError("Сначала выберите кадр.");
      return;
    }
    setBusy(true);
    setError("");
    try {
      let result: Analysis;
      if (mode === "objects") {
        result = demo ? await analyzeObjectsDemo() : await analyzeObjectsFile(file as File);
      } else {
        result = demo ? await analyzeDemo() : await analyzeFile(file as File);
      }
      setAnalysis(result);
      if (demo) {
        setFileName(mode === "objects" ? "Учебный кадр: городская сцена" : "Учебный кадр: дым на склоне");
        setFile(null);
        setPreviewUrl("");
      }
      getArchive().then((data) => setArchive(data.items.slice(0, 30))).catch(() => undefined);
    } catch (exc) {
      setError(friendlyError(exc));
    } finally {
      setBusy(false);
    }
  };

  const openArchive = (item: ArchiveItem) => {
    go("analysis", { analysis: item.analysis_id, ...(fieldId ? { field: fieldId } : {}) });
  };

  const filteredArchive = useMemo(() => {
    const text = search.trim().toLowerCase();
    if (!text) return archive;
    return archive.filter((item) => `${item.source_id} ${item.analysis_id} ${CATEGORY_LABEL[item.category] || item.category}`.toLowerCase().includes(text));
  }, [archive, search]);

  const vegetation = (analysis?.vegetation || {}) as Record<string, unknown>;
  const quality = (analysis?.quality || {}) as Record<string, unknown>;
  const imageSrc = analysis?.annotation_url || analysis?.image_url || preview;

  return (
    <>
      {error ? <Notice tone="error" onClose={() => setError("")}>{error}</Notice> : null}
      <section className="k2-block">
        <div className="k2-block-head">
          <div>
            <h2>Анализ отдельного кадра</h2>
            <p>Локальный анализ фотографии: признаки дыма и огня, растительность по RGB-индексам или гражданские объекты. Результат не является заключением специалиста.</p>
          </div>
        </div>
        <div className="k2-tabs" role="tablist" aria-label="Режим анализа кадра">
          {MODES.map((item) => (
            <button
              key={item.id}
              type="button"
              role="tab"
              aria-selected={mode === item.id}
              className={mode === item.id ? "is-active" : ""}
              onClick={() => chooseMode(item.id)}
            >
              {item.label}
            </button>
          ))}
        </div>
        <div
          className={`k2-batch-drop${dragging ? " is-over" : ""}`}
          onDragOver={(event) => { event.preventDefault(); setDragging(true); }}
          onDragLeave={() => setDragging(false)}
          onDrop={(event) => {
            event.preventDefault();
            setDragging(false);
            pick(event.dataTransfer.files?.[0]);
          }}
        >
          <input
            ref={input}
            type="file"
            accept="image/jpeg,image/png,image/webp,image/bmp,image/tiff"
            hidden
            onChange={(event) => { pick(event.target.files?.[0]); event.target.value = ""; }}
          />
          <div className="k2-link-row">
            <button type="button" className="k2-btn" disabled={busy} onClick={() => input.current?.click()}>
              <Icon name="upload" size={16} /> {file ? "Другой кадр" : "Выбрать кадр"}
            </button>
            <button type="button" className="k2-btn is-primary" disabled={busy || !file} onClick={() => void run(false)}>
              {busy ? <Spinner label="Анализируем…" /> : "Анализировать фото"}
            </button>
            <button type="button" className="k2-btn is-ghost" disabled={busy} onClick={() => void run(true)}>
              Открыть учебный пример
            </button>
          </div>
          <span className="k2-fine">
            {fileName ? `Выбран: ${fileName}. ` : ""}JPG, PNG, WebP, BMP, TIFF до 20 МБ. Режим: {MODES.find((item) => item.id === mode)?.label}.
          </span>
        </div>
        {preview && !analysis ? <img className="k2-frame-preview" src={preview} alt="Выбранный кадр" /> : null}
      </section>

      {analysis ? (
        <section className="k2-block" aria-live="polite">
          <div className="k2-block-head">
            <div>
              <span className="k2-label">Результат анализа кадра</span>
              <h2>{CATEGORY_LABEL[analysis.category] || analysis.category}</h2>
              <p>
                {fileName || analysis.source_id} · модель <span className="k2-mono">{analysis.model.model_id}</span>
                {num(analysis.confidence) != null ? ` · уверенность ${percent(num(analysis.confidence))}` : ""} · статус {analysis.status}
              </p>
            </div>
            <div className="k2-link-row">
              <button
                type="button"
                className="k2-btn is-small"
                onClick={() => go("analysis", { analysis: analysis.analysis_id, ...(fieldId ? { field: fieldId } : {}) })}
              >
                Доказательная карточка кадра
              </button>
              {analysis.pdf_url ? <a className="k2-btn is-ghost is-small" href={analysis.pdf_url} target="_blank" rel="noreferrer">PDF</a> : null}
            </div>
          </div>
          {imageSrc ? (
            <figure className="k2-frame-result-media">
              <img src={imageSrc} alt={`Результат анализа: ${CATEGORY_LABEL[analysis.category] || analysis.category}`} />
            </figure>
          ) : null}
          <div className="k2-facts is-two">
            {num(quality.score) != null ? (
              <div><dt>Качество кадра</dt><dd>{percent(num(quality.score), 0)} · {String(quality.status || "оценка эвристическая")}</dd></div>
            ) : null}
            {num(vegetation.vegetation_fraction) != null ? (
              <div><dt>Доля растительности</dt><dd>{percent(num(vegetation.vegetation_fraction), 1)} (RGB-индекс, не NDVI)</dd></div>
            ) : null}
            {num(vegetation.exg_mean) != null ? <div><dt>ExG / VARI / GLI</dt><dd className="k2-mono">{Number(vegetation.exg_mean).toFixed(3)} / {Number(vegetation.vari_mean ?? 0).toFixed(3)} / {Number(vegetation.gli_mean ?? 0).toFixed(3)}</dd></div> : null}
            <div><dt>SHA-256</dt><dd className="k2-mono k2-break">{analysis.image_sha256 ? `${analysis.image_sha256.slice(0, 16)}…` : "—"}</dd></div>
          </div>
          {analysis.detections?.length ? (
            <div className="k2-table-wrap">
              <table className="k2-table">
                <thead>
                  <tr>
                    <th>Класс</th>
                    <th className="is-num">Уверенность</th>
                    <th className="is-num">Область</th>
                  </tr>
                </thead>
                <tbody>
                  {analysis.detections.map((detection, index) => (
                    <tr key={`${detection.class_name}-${index}`}>
                      <td>{detection.class_name}</td>
                      <td className="is-num">{percent(detection.confidence)}</td>
                      <td className="is-num k2-mono">
                        {[detection.x1, detection.y1, detection.x2, detection.y2].map((value) => Math.round(Number(value))).join(", ")}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : null}
          {analysis.limitations?.length || analysis.warnings?.length ? (
            <Disclosure summary="Ограничения и предупреждения">
              <ul className="k2-limits">
                {Array.from(new Set([...(analysis.warnings || []), ...(analysis.limitations || [])])).map((line) => <li key={line}>{line}</li>)}
              </ul>
              {typeof vegetation.disclaimer === "string" ? <p className="k2-fine">{vegetation.disclaimer}</p> : null}
            </Disclosure>
          ) : null}
        </section>
      ) : null}

      <section className="k2-block">
        <div className="k2-block-head">
          <div>
            <h2>Архив кадров</h2>
            <p>Последние проанализированные кадры. Откройте запись, чтобы увидеть доказательную карточку и решения специалиста.</p>
          </div>
          <label className="k2-compact-field">
            <span>Поиск</span>
            <input value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Файл или класс" />
          </label>
        </div>
        {filteredArchive.length === 0 ? (
          <EmptyState icon="surveys" title="Архив пуст" text="Проанализируйте первый кадр — он появится здесь." />
        ) : (
          <div className="k2-table-wrap">
            <table className="k2-table">
              <thead>
                <tr>
                  <th>Кадр</th>
                  <th>Результат</th>
                  <th className="is-num">Уверенность</th>
                  <th>Дата</th>
                  <th />
                </tr>
              </thead>
              <tbody>
                {filteredArchive.slice(0, 12).map((item) => (
                  <tr key={item.analysis_id}>
                    <td>
                      <div className="k2-frame-archive-cell">
                        {item.thumb_url || item.image_url ? <img src={item.thumb_url || item.image_url} alt="" loading="lazy" /> : null}
                        <b>{item.source_id || item.analysis_id}</b>
                      </div>
                    </td>
                    <td>{CATEGORY_LABEL[item.category] || item.category}</td>
                    <td className="is-num">{num(item.confidence) != null ? percent(item.confidence) : "—"}</td>
                    <td>{formatDate(item.created_at, true)}</td>
                    <td><button type="button" className="k2-link" onClick={() => openArchive(item)}>Открыть</button></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </>
  );
}
