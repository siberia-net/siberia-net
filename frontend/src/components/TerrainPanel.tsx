import { useEffect, useRef, useState, type DragEvent } from "react";
import { deleteTerrainModel, getTerrainModels, uploadTerrainModel, type TerrainModel } from "../lib/api";
import { TerrainViewer } from "./TerrainViewer";

const FALLBACK_FORMATS = ["las", "laz", "ply", "obj", "glb", "gltf"];

function formatBytes(bytes: number): string {
  if (!Number.isFinite(bytes) || bytes <= 0) return "0 Б";
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} КБ`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} МБ`;
}

function formatCount(value: number | null | undefined): string {
  return value == null ? "—" : value.toLocaleString("ru-RU");
}

function formatDate(value: string): string {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return date.toLocaleDateString("ru-RU", { day: "2-digit", month: "2-digit", year: "numeric" });
}

export function TerrainPanel() {
  const [items, setItems] = useState<TerrainModel[]>([]);
  const [formats, setFormats] = useState<string[]>(FALLBACK_FORMATS);
  const [maxMb, setMaxMb] = useState(300);
  const [selectedId, setSelectedId] = useState("");
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [progress, setProgress] = useState(0);
  const [drag, setDrag] = useState(false);
  const [name, setName] = useState("");
  const [source, setSource] = useState("");
  const [error, setError] = useState("");
  const inputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    let cancelled = false;
    getTerrainModels()
      .then((library) => {
        if (cancelled) return;
        setItems(library.items);
        setFormats(library.formats);
        setMaxMb(library.max_mb);
        setSelectedId((current) => current || library.items[0]?.id || "");
      })
      .catch((exc: unknown) => {
        if (!cancelled) setError(exc instanceof Error ? exc.message : String(exc));
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  const upload = async (file: File) => {
    const extension = file.name.split(".").pop()?.toLowerCase() ?? "";
    if (!formats.includes(extension)) {
      setError(`Формат .${extension || "?"} не поддерживается. Нужен один из: ${formats.map((item) => `.${item}`).join(", ")}.`);
      return;
    }
    if (file.size > maxMb * 1024 * 1024) {
      setError(`Файл больше ${maxMb} МБ.`);
      return;
    }
    setError("");
    setBusy(true);
    setProgress(0);
    try {
      const record = await uploadTerrainModel(file, { name, source }, setProgress);
      setItems((current) => [record, ...current.filter((item) => item.id !== record.id)]);
      setSelectedId(record.id);
      setName("");
      setSource("");
    } catch (exc: unknown) {
      setError(exc instanceof Error ? exc.message : String(exc));
    } finally {
      setBusy(false);
      setProgress(0);
      if (inputRef.current) inputRef.current.value = "";
    }
  };

  const remove = async (item: TerrainModel) => {
    const accepted = window.confirm(`Удалить «${item.name}» из библиотеки? Файл будет удалён с диска.`);
    if (!accepted) return;
    try {
      await deleteTerrainModel(item.id);
      setItems((current) => current.filter((entry) => entry.id !== item.id));
      setSelectedId((current) => (current === item.id ? "" : current));
    } catch (exc: unknown) {
      setError(exc instanceof Error ? exc.message : String(exc));
    }
  };

  const onDrop = (event: DragEvent<HTMLDivElement>) => {
    event.preventDefault();
    setDrag(false);
    if (busy) return;
    const file = event.dataTransfer.files?.[0];
    if (file) void upload(file);
  };

  const selected = items.find((item) => item.id === selectedId) ?? null;

  return (
    <div className="terrain-layout">
      <aside className="terrain-side">
        <div
          className={`terrain-import${drag ? " is-drag" : ""}${busy ? " is-busy" : ""}`}
          onDragOver={(event) => {
            event.preventDefault();
            if (!busy) setDrag(true);
          }}
          onDragLeave={() => setDrag(false)}
          onDrop={onDrop}
        >
          <input
            ref={inputRef}
            id="terrain-file"
            className="terrain-file-input"
            type="file"
            accept=".las,.laz,.ply,.obj,.glb,.gltf"
            disabled={busy}
            onChange={(event) => {
              const file = event.target.files?.[0];
              if (file) void upload(file);
            }}
          />
          <label htmlFor="terrain-file" className={`btn btn-primary terrain-pick${busy ? " is-disabled" : ""}`} aria-disabled={busy}>
            {busy ? `Загрузка ${progress}%` : "Импортировать файл"}
          </label>
          <p className="terrain-drop-hint">или перетащите сюда · {formats.map((item) => `.${item}`).join(" ")} · до {maxMb} МБ</p>
          {busy && (
            <div className="terrain-progress" role="progressbar" aria-valuemin={0} aria-valuemax={100} aria-valuenow={progress}>
              <span style={{ transform: `scaleX(${progress / 100})` }} />
            </div>
          )}
          <details className="terrain-details">
            <summary>Название и источник</summary>
            <input
              value={name}
              onChange={(event) => setName(event.target.value)}
              placeholder="Название съёмки (необязательно)"
              maxLength={120}
              disabled={busy}
            />
            <input
              value={source}
              onChange={(event) => setSource(event.target.value)}
              placeholder="Источник: дрон, сканер, дата"
              maxLength={160}
              disabled={busy}
            />
          </details>
          {error ? <p className="workspace-alert" role="alert">{error}</p> : null}
        </div>

        {loading ? (
          <p className="terrain-list-status">Загружаем библиотеку…</p>
        ) : items.length === 0 ? (
          <p className="terrain-list-status">Сохранённых съёмок пока нет.</p>
        ) : (
          <ul className="terrain-list" aria-label="Библиотека 3D-данных">
            {items.map((item) => (
              <li key={item.id} className={item.id === selectedId ? "is-active" : ""}>
                <button
                  type="button"
                  className="terrain-item"
                  aria-pressed={item.id === selectedId}
                  onClick={() => setSelectedId(item.id)}
                >
                  <span className="terrain-item-top">
                    <b>{item.name}</b>
                    {item.is_demo ? <i className="terrain-badge">демо</i> : null}
                  </span>
                  <span className="terrain-item-meta mono">
                    {item.format.toUpperCase()} · {formatBytes(item.size)}
                    {item.points != null ? ` · ${formatCount(item.points)} тт.` : ""} · {formatDate(item.imported_at)}
                  </span>
                </button>
                <button
                  type="button"
                  className="terrain-remove"
                  aria-label={`Удалить ${item.name}`}
                  title="Удалить из библиотеки"
                  onClick={() => void remove(item)}
                >
                  ×
                </button>
              </li>
            ))}
          </ul>
        )}
      </aside>

      <div className="terrain-stage">
        {selected ? (
          <TerrainViewer key={selected.id} model={selected} />
        ) : (
          <div className="terrain-empty">
            <p className="terrain-empty-title">Просмотр сельскохозяйственных 3D-данных</p>
            <p>
              Импортируйте облако точек LiDAR (LAS, LAZ, PLY) или трёхмерную модель участка (OBJ, GLB, GLTF).
              Файлы сохраняются локально в библиотеке проекта.
            </p>
            <p className="terrain-empty-note">
              Демонстрационная местность не подставляется: без данных показывается этот экран импорта.
              Облака точек LAS и LAZ прореживаются для просмотра, исходный файл остаётся неизменным.
            </p>
            <ul className="terrain-formats" aria-label="Поддерживаемые форматы">
              {formats.map((item) => (
                <li key={item} className="mono">
                  .{item}
                </li>
              ))}
            </ul>
          </div>
        )}
      </div>
    </div>
  );
}
