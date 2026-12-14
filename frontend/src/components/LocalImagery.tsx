import { useRef, useState, type FormEvent } from "react";
import { deleteImagery, updateImagery, uploadImagery, type ImageryItem } from "../lib/api";

function formatBytes(bytes: number): string {
  if (!Number.isFinite(bytes) || bytes <= 0) return "0 Б";
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(0)} КБ`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} МБ`;
}

type Corners = { south: string; west: string; north: string; east: string };

function parseCorners(values: Corners): number[] | null | "invalid" {
  const parts = [values.south, values.west, values.north, values.east].map((value) => value.trim());
  if (!parts.some(Boolean)) return null;
  if (!parts.every(Boolean)) return "invalid";
  const numbers = parts.map((part) => Number(part.replace(",", ".")));
  if (numbers.some((value) => !Number.isFinite(value))) return "invalid";
  return numbers;
}

const EMPTY_CORNERS: Corners = { south: "", west: "", north: "", east: "" };

function CornerInputs({
  values,
  onChange,
  disabled,
}: {
  values: Corners;
  onChange: (next: Corners) => void;
  disabled?: boolean;
}) {
  return (
    <div className="imagery-bounds-grid">
      <label>
        <span>Юг, широта</span>
        <input
          value={values.south}
          onChange={(event) => onChange({ ...values, south: event.target.value })}
          placeholder="55.70"
          inputMode="decimal"
          disabled={disabled}
        />
      </label>
      <label>
        <span>Запад, долгота</span>
        <input
          value={values.west}
          onChange={(event) => onChange({ ...values, west: event.target.value })}
          placeholder="37.50"
          inputMode="decimal"
          disabled={disabled}
        />
      </label>
      <label>
        <span>Север, широта</span>
        <input
          value={values.north}
          onChange={(event) => onChange({ ...values, north: event.target.value })}
          placeholder="55.80"
          inputMode="decimal"
          disabled={disabled}
        />
      </label>
      <label>
        <span>Восток, долгота</span>
        <input
          value={values.east}
          onChange={(event) => onChange({ ...values, east: event.target.value })}
          placeholder="37.70"
          inputMode="decimal"
          disabled={disabled}
        />
      </label>
    </div>
  );
}

type Props = {
  projectId: string;
  items: ImageryItem[];
  visible: Record<string, boolean>;
  onToggle: (id: string, value: boolean) => void;
  onChanged: () => Promise<void> | void;
};

export function LocalImagery({ projectId, items, visible, onToggle, onChanged }: Props) {
  const [file, setFile] = useState<File | null>(null);
  const [name, setName] = useState("");
  const [corners, setCorners] = useState<Corners>(EMPTY_CORNERS);
  const [busy, setBusy] = useState(false);
  const [progress, setProgress] = useState(0);
  const [error, setError] = useState("");
  const [bindingId, setBindingId] = useState("");
  const [bind, setBind] = useState<Corners>(EMPTY_CORNERS);
  const [bindError, setBindError] = useState("");
  const [removingId, setRemovingId] = useState("");
  const inputRef = useRef<HTMLInputElement>(null);

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    if (busy) return;
    if (!file) {
      setError("Выберите файл снимка (JPG, PNG или WebP).");
      return;
    }
    const bounds = parseCorners(corners);
    if (bounds === "invalid") {
      setError("Для привязки заполните все четыре угла числами или оставьте поля пустыми.");
      return;
    }
    setBusy(true);
    setProgress(0);
    setError("");
    try {
      await uploadImagery(file, { projectId, name, bounds }, setProgress);
      setFile(null);
      setName("");
      setCorners(EMPTY_CORNERS);
      if (inputRef.current) inputRef.current.value = "";
      await onChanged();
    } catch (exc) {
      setError(exc instanceof Error ? exc.message : String(exc));
    } finally {
      setBusy(false);
      setProgress(0);
    }
  };

  const startBind = (item: ImageryItem) => {
    setBindingId(item.id);
    setBindError("");
    if (item.bounds && item.bounds.length === 4) {
      setBind({
        south: String(item.bounds[0]),
        west: String(item.bounds[1]),
        north: String(item.bounds[2]),
        east: String(item.bounds[3]),
      });
    } else {
      setBind(EMPTY_CORNERS);
    }
  };

  const saveBind = async (item: ImageryItem, clear = false) => {
    const bounds = clear ? null : parseCorners(bind);
    if (bounds === "invalid") {
      setBindError("Заполните все четыре угла числами.");
      return;
    }
    try {
      await updateImagery(item.id, { bounds });
      setBindingId("");
      await onChanged();
    } catch (exc) {
      setBindError(exc instanceof Error ? exc.message : String(exc));
    }
  };

  const remove = async (item: ImageryItem) => {
    if (!window.confirm(`Удалить снимок «${item.name}» из проекта? Файл будет удалён с диска.`)) return;
    setRemovingId(item.id);
    try {
      await deleteImagery(item.id);
      await onChanged();
    } catch (exc) {
      setError(exc instanceof Error ? exc.message : String(exc));
    } finally {
      setRemovingId("");
    }
  };

  return (
    <section className="imagery" aria-labelledby="imagery-title">
      <div className="imagery-head">
        <h3 id="imagery-title">Локальные снимки угодий</h3>
        <p>
          Собственные спутниковые или аэрофотоснимки (JPG, PNG, WebP до 40 МБ). С привязкой к углам карты
          накладываются на спутниковую подложку; без привязки остаются в библиотеке проекта.
        </p>
      </div>

      <form className="imagery-form" onSubmit={(event) => void submit(event)}>
        <div className="imagery-form-row">
          <input
            ref={inputRef}
            id="imagery-file"
            className="imagery-file"
            type="file"
            accept=".jpg,.jpeg,.png,.webp,image/jpeg,image/png,image/webp"
            disabled={busy}
            onChange={(event) => setFile(event.target.files?.[0] ?? null)}
          />
          <label htmlFor="imagery-file" className={`btn imagery-pick${file ? " has-file" : ""}`}>
            {file ? file.name : "Выбрать снимок"}
          </label>
          <input
            value={name}
            onChange={(event) => setName(event.target.value)}
            placeholder="Название (необязательно)"
            maxLength={120}
            disabled={busy}
            aria-label="Название снимка"
          />
        </div>
        <details className="imagery-bounds">
          <summary>Привязка к карте: юг, запад, север, восток (необязательно)</summary>
          <CornerInputs values={corners} onChange={setCorners} disabled={busy} />
        </details>
        {busy && (
          <div className="imagery-progress" role="progressbar" aria-valuemin={0} aria-valuemax={100} aria-valuenow={progress}>
            <span style={{ transform: `scaleX(${progress / 100})` }} />
          </div>
        )}
        {error ? (
          <p className="workspace-alert" role="alert">
            {error}
          </p>
        ) : null}
        <div className="imagery-form-actions">
          <span className="mono">до 40 МБ · jpg png webp</span>
          <button type="submit" className="btn btn-primary" disabled={busy || !file}>
            {busy ? `Загрузка ${progress}%` : "Импортировать снимок"}
          </button>
        </div>
      </form>

      {items.length === 0 ? (
        <p className="imagery-empty">Локальных снимков в проекте пока нет.</p>
      ) : (
        <ul className="imagery-list">
          {items.map((item) => {
            const bound = Array.isArray(item.bounds) && item.bounds.length === 4;
            const shown = visible[item.id] !== false;
            return (
              <li key={item.id} className="imagery-item">
                <div className="imagery-item-main">
                  <div className="imagery-item-title">
                    <b>{item.name}</b>
                    <span className={`imagery-badge${bound ? " is-bound" : ""}`}>
                      {bound
                        ? `На карте · ${item.bounds!.map((value) => value.toFixed(3)).join(", ")}`
                        : "Без привязки к карте"}
                    </span>
                  </div>
                  <span className="mono imagery-item-meta">
                    {item.width}×{item.height} · {formatBytes(item.size)} ·{" "}
                    {new Date(item.imported_at).toLocaleDateString("ru-RU")}
                  </span>
                  {bound ? (
                    <label className="imagery-toggle">
                      <input type="checkbox" checked={shown} onChange={(event) => onToggle(item.id, event.target.checked)} />
                      Показывать на спутнике
                    </label>
                  ) : null}
                  {bindingId === item.id ? (
                    <div className="imagery-bind">
                      <CornerInputs values={bind} onChange={setBind} />
                      {bindError ? (
                        <p className="workspace-alert" role="alert">
                          {bindError}
                        </p>
                      ) : null}
                      <div className="imagery-bind-actions">
                        <button type="button" className="btn btn-primary" onClick={() => void saveBind(item)}>
                          Сохранить привязку
                        </button>
                        {bound ? (
                          <button type="button" className="btn" onClick={() => void saveBind(item, true)}>
                            Снять привязку
                          </button>
                        ) : null}
                        <button type="button" className="btn ghost" onClick={() => setBindingId("")}>
                          Отмена
                        </button>
                      </div>
                    </div>
                  ) : null}
                </div>
                <div className="imagery-item-actions">
                  <a className="btn" href={item.url} target="_blank" rel="noreferrer">
                    Открыть
                  </a>
                  <button type="button" className="btn" onClick={() => startBind(item)}>
                    {bound ? "Изменить привязку" : "Задать углы"}
                  </button>
                  <button
                    type="button"
                    className="btn ghost"
                    disabled={removingId === item.id}
                    onClick={() => void remove(item)}
                  >
                    {removingId === item.id ? "Удаляем…" : "Удалить"}
                  </button>
                </div>
              </li>
            );
          })}
        </ul>
      )}
    </section>
  );
}
