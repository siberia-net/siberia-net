import { useEffect, useMemo, useRef, useState } from "react";
import { diagnoseBatch, getAgroModel, type AgroBatchItem } from "../lib/api";
import { friendlyError, percent } from "../lib/format";
import { Disclosure, EmptyState, Icon, Notice, Spinner, type GoFn } from "./shared";
import { agroModelLabel, getFieldCards, type FieldCard } from "./workApi";

export function BatchAnalysis({ go, initialFieldId }: { go: GoFn; initialFieldId?: string }) {
  const [fields, setFields] = useState<FieldCard[]>([]);
  const [fieldId, setFieldId] = useState(initialFieldId || "");
  const [modelName, setModelName] = useState("");
  const [files, setFiles] = useState<File[]>([]);
  const [items, setItems] = useState<AgroBatchItem[] | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [dragging, setDragging] = useState(false);
  const input = useRef<HTMLInputElement>(null);

  useEffect(() => {
    getFieldCards()
      .then((data) => setFields(data.items.filter((card) => card.kind === "field" && !card.is_demo)))
      .catch(() => undefined);
    getAgroModel()
      .then((info) => setModelName(info.model))
      .catch(() => undefined);
  }, []);

  const addFiles = (incoming: FileList | File[] | null) => {
    if (!incoming) return;
    const accepted = Array.from(incoming).filter((file) => file.type.startsWith("image/"));
    setError("");
    setItems(null);
    setFiles((current) => {
      const seen = new Set(current.map((file) => `${file.name}:${file.size}`));
      const merged = [...current, ...accepted.filter((file) => !seen.has(`${file.name}:${file.size}`))];
      if (merged.length > 20) setError("За один раз можно обработать до 20 фотографий. Лишние файлы не добавлены.");
      return merged.slice(0, 20);
    });
  };

  const run = async () => {
    if (!files.length) {
      setError("Выберите хотя бы одну фотографию листа.");
      return;
    }
    setBusy(true);
    setError("");
    try {
      const response = await diagnoseBatch(files, fieldId || undefined);
      setItems(response.items);
      if (response.errors) setError(`Обработано с ошибками: ${response.errors} из ${response.total}. Подробности в таблице.`);
    } catch (exc) {
      setError(friendlyError(exc));
    } finally {
      setBusy(false);
    }
  };

  const summary = useMemo(() => {
    if (!items) return null;
    const ok = items.filter((item) => item.diagnosis);
    const bands = { low: 0, medium: 0, high: 0 };
    const top = new Map<string, number>();
    for (const item of ok) {
      const band = item.diagnosis?.guidance?.band || "medium";
      bands[band] += 1;
      if (band !== "low" && item.diagnosis) {
        const key = `${item.diagnosis.crop || "—"} · ${item.diagnosis.disease}`;
        top.set(key, (top.get(key) || 0) + 1);
      }
    }
    return {
      ok: ok.length,
      bands,
      top: [...top.entries()].sort((a, b) => b[1] - a[1]).slice(0, 4),
    };
  }, [items]);

  return (
    <>
      {error ? <Notice tone="error" onClose={() => setError("")}>{error}</Notice> : null}

      <section className="k2-block">
        <div className="k2-block-head">
          <div>
            <h2>Фотографии для проверки</h2>
            <p>Активная модель: <b>{agroModelLabel(modelName)}</b>. Результат — предположение модели, а не диагноз.</p>
          </div>
          <button type="button" className="k2-link" onClick={() => go("settings", { tab: "models" })}>Сменить модель</button>
        </div>
        <div className="k2-form-grid is-two">
          <label className="k2-field">
            <span>Привязать наблюдения к полю (необязательно)</span>
            <select value={fieldId} onChange={(event) => setFieldId(event.target.value)}>
              <option value="">Без привязки к полю</option>
              {fields.map((field) => (
                <option key={field.field_id} value={field.field_id}>{field.name} · {field.crop || "культура не указана"}</option>
              ))}
            </select>
          </label>
          <div className="k2-field">
            <span>Пакет</span>
            <div className="k2-link-row">
              <button type="button" className="k2-btn" disabled={busy} onClick={() => input.current?.click()}>
                <Icon name="upload" size={16} /> Выбрать фото
              </button>
              {files.length ? (
                <button type="button" className="k2-btn is-ghost is-small" disabled={busy} onClick={() => { setFiles([]); setItems(null); }}>Очистить</button>
              ) : null}
            </div>
          </div>
        </div>
        <div
          className={`k2-batch-drop${dragging ? " is-over" : ""}`}
          onDragOver={(event) => { event.preventDefault(); setDragging(true); }}
          onDragLeave={() => setDragging(false)}
          onDrop={(event) => {
            event.preventDefault();
            setDragging(false);
            addFiles(event.dataTransfer.files);
          }}
        >
          <input
            ref={input}
            type="file"
            multiple
            accept="image/jpeg,image/png,image/webp"
            hidden
            onChange={(event) => { addFiles(event.target.files); event.target.value = ""; }}
          />
          <p className="k2-fine">
            Перетащите JPG, PNG или WebP сюда. Один лист на снимок; до 10 МБ на файл. Повторные снимки одного листа не считаются независимыми наблюдениями.
          </p>
          {files.length ? (
            <ul className="k2-batch-files">
              {files.map((file) => (
                <li key={`${file.name}:${file.size}`}>
                  <span>{file.name}</span>
                  <small>{Math.round(file.size / 1024)} КБ</small>
                  <button type="button" className="k2-icon-btn" aria-label={`Убрать ${file.name}`} onClick={() => setFiles((current) => current.filter((item) => item !== file))}>
                    <Icon name="close" size={14} />
                  </button>
                </li>
              ))}
            </ul>
          ) : null}
          <div className="k2-form-actions">
            <button type="button" className="k2-btn is-primary" disabled={busy || !files.length} onClick={() => void run()}>
              {busy ? <Spinner label="Обрабатываем пакет…" /> : `Проанализировать (${files.length})`}
            </button>
            <span className="k2-fine">Каждое фото сохраняется в журнал наблюдений; проверка специалистом обязательна для всех полос уверенности.</span>
          </div>
        </div>
      </section>

      {items ? (
        <section className="k2-block">
          <div className="k2-block-head">
            <div>
              <h2>Результат пакета</h2>
              {summary ? (
                <p>
                  Успешно: {summary.ok} из {items.length} · низкая уверенность {summary.bands.low} · предположение {summary.bands.medium} · более уверенно {summary.bands.high}.
                  {" "}Проверка специалистом нужна для каждого наблюдения.
                </p>
              ) : null}
            </div>
            <div className="k2-link-row">
              <button type="button" className="k2-btn is-small" onClick={() => go("tasks", { tab: "queue" })}>Очередь проверки</button>
            </div>
          </div>
          {summary?.top.length ? (
            <Disclosure summary="Частые предположения модели в пакете" open>
              <ul className="k2-limits">
                {summary.top.map(([label, count]) => <li key={label}>{label}: {count}</li>)}
              </ul>
              <p className="k2-fine">Частота в пакете не означает подтверждённую вспышку болезни: похожие классы могут путаться.</p>
            </Disclosure>
          ) : null}
          <div className="k2-table-wrap">
            <table className="k2-table">
              <thead>
                <tr>
                  <th>Файл</th>
                  <th>Предположение модели</th>
                  <th className="is-num">Уверенность</th>
                  <th>Полоса</th>
                  <th>Действие</th>
                </tr>
              </thead>
              <tbody>
                {items.map((item, index) => (
                  <tr key={`${item.file}-${index}`}>
                    <td><b>{item.file}</b>{item.observation_id ? <small className="k2-table-sub k2-mono">{item.observation_id.slice(0, 14)}…</small> : null}</td>
                    {item.diagnosis ? (
                      <>
                        <td>{item.diagnosis.crop || "—"} · {item.diagnosis.disease}</td>
                        <td className="is-num">{percent(item.diagnosis.confidence)}</td>
                        <td>
                          <span className={`k2-tag${item.diagnosis.guidance?.band === "low" ? " is-warn" : item.diagnosis.guidance?.band === "high" ? " is-ok" : ""}`}>
                            {item.diagnosis.guidance?.title || "Предположение модели"}
                          </span>
                        </td>
                        <td>
                          {item.observation_id ? (
                            <button
                              type="button"
                              className="k2-link"
                              onClick={() => go("tasks", { item: `agro:${item.observation_id}` })}
                            >
                              Проверить
                            </button>
                          ) : "—"}
                        </td>
                      </>
                    ) : (
                      <td colSpan={4}><span className="k2-muted">{item.error || "Не удалось обработать файл."}</span></td>
                    )}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      ) : (
        <EmptyState icon="leaf" title="Пакет ещё не запущен" text="Добавьте фотографии листьев и нажмите «Проанализировать» — результаты появятся здесь одной таблицей." />
      )}
    </>
  );
}
